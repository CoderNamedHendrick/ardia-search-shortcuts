import Cocoa
import WebKit

final class Manager: NSObject, NSApplicationDelegate, WKScriptMessageHandler, WKNavigationDelegate {
    let window = NSWindow(contentRect: NSMakeRect(0, 0, 1040, 740),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable],
                          backing: .buffered, defer: false)
    let runtime = Bundle.main.resourceURL!
    var view: WKWebView!
    var refreshing = false
    let worker = DispatchQueue(label: "local.ardia-search.manager")
    var testing: Bool { CommandLine.arguments.contains("--check") }

    func applicationDidFinishLaunching(_ notification: Notification) {
        let menu = NSMenu()
        let application = NSMenu()
        menu.addItem(withTitle: "", action: nil, keyEquivalent: "").submenu = application
        application.addItem(withTitle: "Quit Search Shortcuts", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        let edit = NSMenu(title: "Edit")
        menu.addItem(withTitle: "", action: nil, keyEquivalent: "").submenu = edit
        for (name, key) in [("Cut","x"), ("Copy","c"), ("Paste","v"), ("Select All","a")] {
            let selector = name == "Select All" ? "selectAll:" : name.lowercased() + ":"
            edit.addItem(withTitle: name, action: NSSelectorFromString(selector), keyEquivalent: key)
        }
        NSApp.mainMenu = menu
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .nonPersistent()
        let scripts = config.userContentController
        scripts.add(self, name: "manager")
        let bridge = """
        window.ardia = new EventTarget();
        window.ardia.send = message => window.webkit.messageHandlers.manager.postMessage(message);
        window.ardia.snapshot = () => new Promise((resolve, reject) => {
          window.ardia.addEventListener('snapshot', event => event.detail ? resolve(event.detail) : reject(), {once:true});
          window.ardia.send({action:'snapshot'});
        });
        """
        scripts.addUserScript(WKUserScript(source: bridge, injectionTime: .atDocumentStart, forMainFrameOnly: true))
        view = WKWebView(frame: .zero, configuration: config)
        view.navigationDelegate = self
        window.contentView = view
        window.isReleasedWhenClosed = false
        window.title = "Ardia Search Shortcuts"
        window.center()
        if !testing {
            window.makeKeyAndOrderFront(nil)
            NSApp.activate(ignoringOtherApps: true)
        } else {
            DispatchQueue.main.asyncAfter(deadline: .now() + 30) { exit(1) }
        }
        let page = Bundle.main.resourceURL!.appendingPathComponent("page")
        do {
            func read(_ file: String) throws -> String {
                try String(contentsOf: page.appendingPathComponent(file), encoding: .utf8)
            }
            var html = try read("index.html")
            for file in ["style.css", "history.css"] {
                html = try html.replacingOccurrences(of: "<link rel=\"stylesheet\" href=\"\(file)\">",
                                                     with: "<style>\(read(file))</style>")
            }
            html = html.replacingOccurrences(of: "<script src=\"app.js\" defer></script>", with: "")
            scripts.addUserScript(try WKUserScript(source: read("app.js"), injectionTime: .atDocumentEnd, forMainFrameOnly: true))
            view.loadHTMLString(html, baseURL: nil)
        } catch {
            print("Could not load manager files: \(error)")
            exit(1)
        }
    }

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {

        decisionHandler(action.request.url?.absoluteString == "about:blank" && action.targetFrame?.isMainFrame == true ? .allow : .cancel)
    }

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        guard message.frameInfo.isMainFrame, let body = message.body as? [String:Any],
              let action = body["action"] as? String, JSONSerialization.isValidJSONObject(body),
              let request = try? JSONSerialization.data(withJSONObject: body) else { return }
        if testing && action != "refresh" { return }
        if action == "refresh" {
            if refreshing { return }
            refreshing = true
        }
        worker.async {
            let process = Process(), input = Pipe(), output = Pipe()
            process.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
            process.arguments = ["-B", "-E", "-s", "-m", "search_companion.desktop"]
            process.currentDirectoryURL = self.runtime
            process.standardInput = input
            process.standardOutput = output
            var result: Any = action == "refresh"
                ? ["type":"state", "connected":false, "engines":[], "pending":0, "error":"Open Ardia and check CLI control."]
                : ["type":"result", "ok":false, "error":"Check the companion and try again."]
            do {
                try process.run()
                try input.fileHandleForWriting.write(contentsOf: request)
                try input.fileHandleForWriting.close()
                let data = output.fileHandleForReading.readDataToEndOfFile()
                process.waitUntilExit()
                result = try JSONSerialization.jsonObject(with: data)
            } catch { }
            let reply = result
            DispatchQueue.main.async {
                if action == "refresh" { self.refreshing = false }
                let script = action == "snapshot"
                    ? "window.ardia.dispatchEvent(new CustomEvent('snapshot', {detail:reply.snapshot}))"
                    : "window.ardia.dispatchEvent(new MessageEvent('message', {data:reply})); return document.querySelector('#connection').classList.contains('online')"
                self.view.callAsyncJavaScript(script, arguments: ["reply":reply], in: nil, in: .page) { status in
                    if self.testing && action == "refresh" {
                        if case .success(let online) = status, online as? Bool == true {
                            print("Manager connected to Ardia.")
                            exit(0)
                        }
                        exit(1)
                    }
                }
            }
        }
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
}

let app = NSApplication.shared
let manager = Manager()
app.delegate = manager
app.setActivationPolicy(.regular)
app.run()
