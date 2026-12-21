#!/usr/bin/env python3
"""Explicit local CLI companion for Ardia's sandboxed search manager page."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import time
from urllib.parse import urlsplit
from .release_support import atomic_write, find_ardia, private_directory

RECEIPT_LIMIT = 128

ROOT = Path(__file__).resolve().parents[1]


def activation_is_fresh(path, timeout=12):
    try:
        age = time.time() - path.stat().st_mtime
        return -5 <= age < timeout
    except OSError:
        return False


def fields(data):
    if not isinstance(data, dict):
        raise ValueError('Search details must be an object.')
    result = {k: str(data.get(k, "")).strip() for k in ("name", "keyword", "url")}
    if not result["name"] or len(result["name"]) > 60 or any(ord(c) < 32 for c in result["name"]):
        raise ValueError("Enter a site name (1–60 characters).")
    if len(result["keyword"]) > 32 or not re.fullmatch(r"@?[A-Za-z0-9][A-Za-z0-9_.-]{0,31}", result["keyword"]):
        raise ValueError("Use 1–32 letters, numbers, dots, dashes or underscores, optionally starting with @.")
    result["url"] = result["url"].replace("{query}", "%s")
    url = result["url"]
    parts = urlsplit(url)
    if (parts.scheme not in ("http", "https") or not parts.hostname or parts.username is not None
            or url.count("%s") != 1 or len(url) > 2000 or any(c.isspace() or ord(c) < 32 for c in url)
            or "\\" in url or "%s" in parts.netloc or parts.port is not None and not 1 <= parts.port <= 65535):
        raise ValueError("Enter an HTTP(S) search URL with exactly one %s or {query}, outside the hostname.")
    return result


def signature(engine):
    return {k: engine.get(k) for k in ("name", "keyword", "url")}


class Companion:
    def __init__(self, cli, state_path):
        self.cli = cli
        self.path = state_path
        self.state = json.loads(state_path.read_text()) if state_path.exists() else {"managed": {}, "operations": {}}
        if not isinstance(self.state, dict) or not isinstance(self.state.get('managed'), dict) or not isinstance(self.state.get('operations'), dict):
            raise ValueError('Companion state is invalid. Restore its backup; the existing file has not been changed.')
        self.next_icon_check = 0
        self.snapshot_folder = None

    def save(self):
        atomic_write(self.path, (json.dumps(self.state, indent=2) + "\n").encode())

    def finish(self, op_id, result):
        operations = self.state['operations']
        operations.pop(op_id, None)
        operations[op_id] = {'result': result}
        # The helper serves one FIFO head until acknowledged. Earlier operations
        # cannot still be queued once a different head has finished.
        for old_id in list(operations)[:-RECEIPT_LIMIT]:
            del operations[old_id]
        self.save()
        return result

    def call(self, method, params=None):
        return self.command(["call", method, "--params", json.dumps(params or {}), "--json"])

    def tool(self, name, data=None):
        return self.command(["plugins", "call", "ardia-search", name, json.dumps(data or {})])

    def command(self, args):
        proc = subprocess.run([self.cli, *args], capture_output=True, text=True, timeout=35)
        if proc.returncode:
            raise RuntimeError((proc.stderr or proc.stdout).strip()[-1500:])
        return json.loads(proc.stdout)

    def rows(self):
        return [{**row, "managed": row["id"] in self.state["managed"]} for row in self.call("search.engines")]

    def ensure_manager_icons(self):
        for tab in self.command(['tabs', '--flat', '--json']):
            if (tab.get('url') or '').split('?')[0].rstrip('/') == 'ardia://ardia-search' and tab.get('icon') != 'symbol:gearshape':
                self.command(['tabs', 'icon', tab['id'], 'symbol:gearshape', '--json'])

    def scan_history(self):
        from .discover import scan, cached_icons, publish
        snapshot = scan(self.call)
        icons = cached_icons(snapshot['domains'], self.call)
        snapshot['icons'] = {domain: 'icons/' + domain + '.png' for domain in icons}
        folder = self.snapshot_folder
        if folder is None:
            plugins = Path(subprocess.check_output([self.cli, 'plugins', 'path'], text=True).strip())
            folder = plugins / 'ardia-search/page'
        if not folder.is_dir():
            raise ValueError('The installed manager page could not be found.')
        publish(snapshot, folder, icons)
        return {'ok': True, 'message': 'History scan complete.', 'refreshDomains': True}

    def import_arc(self, op_id):
        from .export_arc import DEFAULT_DATA_DIR, build_export

        progress = self.state['operations'].get(op_id)
        if progress is None:
            payload = build_export(DEFAULT_DATA_DIR, ['Default'])
            entries = []
            unsupported = len(payload['unsupported'])
            for entry in payload['shortcuts']:
                try:
                    if entry['kind'] != 'site-search':
                        unsupported += 1
                        continue
                    entries.append(fields(entry))
                except ValueError:
                    unsupported += 1
            progress = {'entries': entries, 'index': 0, 'imported': 0,
                        'existing': 0, 'unsupported': unsupported}
            self.state['operations'][op_id] = progress
            self.save()

        keywords = {row['keyword'].casefold() for row in self.call('search.engines')}
        for index in range(progress['index'], len(progress['entries'])):
            value = progress['entries'][index]
            keyword = value['keyword'].casefold()
            if keyword in keywords:
                progress['existing'] += 1
            else:
                engine = self.call('search.add', value)
                self.state['managed'][engine['id']] = signature(engine)
                keywords.add(keyword)
                progress['imported'] += 1
            progress['index'] = index + 1
            self.save()
        return {'ok': True, 'importedArc': True,
                'message': f"Imported {progress['imported']} into Ardia. "
                           f"Skipped {progress['existing']} existing shorthands and "
                           f"{progress['unsupported']} unsupported shortcuts."}

    def execute(self, operation):
        op_id = operation["id"]
        saved = self.state["operations"].get(op_id)
        if saved and "result" in saved:
            return saved["result"]
        if operation.get('action') == 'import-arc':
            try:
                result = self.import_arc(op_id)
            except (ValueError, OSError, RuntimeError, subprocess.SubprocessError):
                count = self.state['operations'].get(op_id, {}).get('imported', 0)
                result = {'ok': False, 'error': f'Import stopped. {count} shortcuts added. '
                          'Check Arc’s Default profile and the Ardia connection, then retry.'}
            return self.finish(op_id, result)
        if operation.get('action') == 'export-arc':
            try:
                from .export_arc import DEFAULT_DATA_DIR, build_export, write_export
                import hashlib
                token = hashlib.sha256(op_id.encode()).hexdigest()[:16]
                destination = Path.home() / 'Downloads' / ('Arc Search Shortcuts-' + token + '.json')
                if destination.exists():
                    raise ValueError('An export with this operation ID already exists in Downloads.')
                payload = build_export(DEFAULT_DATA_DIR, ['Default'])
                write_export(destination, payload)
                result = {'ok': True, 'exportedArc': True,
                          'message': f'Exported {len(payload["shortcuts"])} Arc shortcuts to Downloads/{destination.name}. Browser-specific definitions are listed separately.'}
            except (ValueError, OSError):
                result = {'ok': False, 'error': 'Arc export failed. Check that Arc is installed and Downloads is writable. If Arc is busy, close it and try again.'}
            return self.finish(op_id, result)
        if operation.get('action') == 'scan':
            try:
                result = self.scan_history()
            except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
                result = {'ok': False, 'error': 'History scan failed. Check the browser connection and try again.'}
            return self.finish(op_id, result)
        try:
            action, data = operation["action"], operation["data"]
            if not isinstance(data, dict):
                raise ValueError("Search details must be an object.")
            if action in ("edit", "remove") and not isinstance(data.get("id"), str):
                raise ValueError("Search ID must be a string.")
            rows = self.call("search.engines")
            if action == "add":
                value = fields(data)
                if any(r["keyword"].lower() == value["keyword"].lower() for r in rows):
                    if saved:
                        raise ValueError("An interrupted add left a matching shorthand. Review it in Ardia Settings.")
                    raise ValueError("That shorthand already exists. Choose another one.")
                self.state["operations"][op_id] = {"adding": True}
                self.save()
                engine = self.call("search.add", value)
                self.state["managed"][engine["id"]] = signature(engine)
                result = {"ok": True, "message": "Search added. Type its shorthand, Space, then your query in the omnibar."}
            elif action in ("edit", "remove"):
                engine_id = data.get("id")
                if engine_id not in self.state["managed"]:
                    raise ValueError("Only searches added by this manager can be changed here.")
                current = next((r for r in rows if r["id"] == engine_id), None)
                expected = data.get("expected")
                desired = fields(data) if action == "edit" else None
                if current and (not current.get("custom") or current.get("default")):
                    raise ValueError("This search is built in or is now the default. Change it in Ardia Settings.")
                if current and signature(current) != expected:
                    if action != "edit" or signature(current) != desired:
                        raise ValueError("This search changed elsewhere. Refresh the page before changing it.")
                if action == "edit":
                    if not current:
                        raise ValueError("This search was removed elsewhere. Refresh the page.")
                    if any(r["id"] != engine_id and r["keyword"].lower() == desired["keyword"].lower() for r in rows):
                        raise ValueError("That shorthand already exists. Choose another one.")
                    if signature(current) != desired:
                        self.call("search.update", {"id": engine_id, **desired})
                    self.state["managed"][engine_id] = desired
                    result = {"ok": True, "message": "Search updated in Ardia."}
                else:
                    if current:
                        self.call("search.remove", {"id": engine_id})
                    del self.state["managed"][engine_id]
                    result = {"ok": True, "message": "Search removed from Ardia."}
            else:
                raise ValueError("Unknown action.")
        except (ValueError, RuntimeError) as exc:
            result = {"ok": False, "error": str(exc)}
        return self.finish(op_id, result)

    def tick(self):
        if time.monotonic() >= self.next_icon_check:
            self.next_icon_check = time.monotonic() + 10
            try:
                self.ensure_manager_icons()
            except RuntimeError:
                pass  # A cosmetic update must not prevent shortcut operations.
        operation = self.tool("poll", {"engines": self.rows()}).get("operation")
        if operation:
            result = self.execute(operation)
            self.tool("complete", {"id": operation["id"], **result})
            self.tool("poll", {"engines": self.rows()})
            print(result.get("message", result.get("error")), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ardia", default=find_ardia())
    parser.add_argument("--state-dir", type=Path, default=ROOT / ".runtime")
    parser.add_argument("--activation-file", type=Path, help="Run only while this view heartbeat stays fresh")
    parser.add_argument("--idle-timeout", type=float, default=12)
    args = parser.parse_args()
    if not args.ardia:
        parser.error("Install Ardia's Command Line plugin first.")
    if args.state_dir == ROOT / ".runtime":
        private_directory(args.state_dir)
    else:
        args.state_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        if args.state_dir.is_symlink() or args.state_dir.stat().st_mode & 0o077:
            parser.error("Choose an owner-only state directory (mode 0700).")
    lock_fd = os.open(args.state_dir / "companion.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    lock = os.fdopen(lock_fd, "r+")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        if args.activation_file:
            return
        parser.error("A companion is already running for this state directory.")
    companion = Companion(args.ardia, args.state_dir / "state.json")
    print("Search companion started for the manager view." if args.activation_file else
          "Search companion running. Keep this terminal open; Ctrl+C stops it.", flush=True)
    previous_error = None
    try:
        while True:
            if args.activation_file and not activation_is_fresh(args.activation_file, args.idle_timeout):
                print("Manager view inactive; companion stopped.", flush=True)
                return
            try:
                companion.tick()
                previous_error = None
            except (RuntimeError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
                if str(exc) != previous_error:
                    print("Waiting for Ardia / Search Shortcuts: " + str(exc), flush=True)
                    previous_error = str(exc)
            time.sleep(0.6)
    except KeyboardInterrupt:
        print("Search companion stopped.")


if __name__ == "__main__":
    main()
