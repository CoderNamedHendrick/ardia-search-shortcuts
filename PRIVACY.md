# Local data and access

Ardia Search Shortcuts Manager does not send telemetry or use an external server. It does not fetch website icons from third-party services. Icons come from Ardia's existing local cache.

When you select Scan history, or run the initial installer scan, the companion reads up to 20,000 entries from Ardia's default profile. Original URLs are processed in memory. The saved snapshot contains domains, inferred URL templates with search terms replaced by `%s`, local icon paths and scan metadata. Unrelated query parameters and fragments are removed. Conservative inference excludes unknown or personal path patterns. A candidate is not a guarantee of a functioning search endpoint.

Selecting **Import from Arc** reads active site-search definitions from a temporary snapshot of Arc’s Default profile. The database copy can include other Web Data tables. It stays in a private temporary directory and is deleted after reading. Compatible names, shorthands and URL templates are saved directly in Ardia and recorded in the companion’s private state. URL templates can contain personal account paths. The import skips existing shorthands and creates no file in Downloads.

On Ardia builds without plugin control, the installer builds `~/Applications/Ardia Search Shortcuts.app` locally. It loads the bundled page in a private WebKit view and invokes the companion through local pipes. No HTTP server or new launch agent runs. The app uses the existing ownership state and stores its discovery snapshot and icons in `~/Library/Application Support/ArdiaSearchCompanion/page/`. Uninstalling the app retains that data and any earlier plugin installation.

For the native plugin, data stays on your Mac:

- The plugin's `page/history-domains.json` and `page/icons/` hold the generated discovery snapshot and icons.
- `~/Library/Application Support/ArdiaSearchCompanion/` holds companion code, ownership state, operation receipts, an update backup and the local log.
- Ardia's private plugin store, `PluginData/ardia-search/storage.json`, holds the view heartbeat timestamp. The launcher watches this file.
- `~/Library/LaunchAgents/local.ardia-search.companion.plist` registers on-demand startup.

The native plugin helper stays inside Ardia's sandbox. The companion is deliberately a separate, normal user process. While Ardia's CLI control is enabled, a process running as you can access Ardia's full control API. This companion implements history reads, cached icon reads, native shortcut management, local Arc shortcut imports and the gear icon on manager tabs. The installer does not enable CLI control silently, request administrator privileges or modify shell startup files.

Opening the view refreshes its local heartbeat. macOS starts the companion on demand; it exits after approximately 12 seconds without a fresh heartbeat. No separate watcher process is kept running.

Uninstall.command removes automatic startup and asks Ardia to remove the plugin. It retains native shortcuts and companion ownership data so you can recover or reinstall. Remove unwanted native shortcuts through the manager before uninstalling, or through Ardia Settings afterward. To remove retained companion data, delete `~/Library/Application Support/ArdiaSearchCompanion/` after uninstalling; this also removes the ownership record needed to manage those shortcuts through a future installation.
