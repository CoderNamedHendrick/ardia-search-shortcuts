#!/usr/bin/env python3
"""Install, update, check or remove Ardia Search Shortcuts Manager on macOS."""
import argparse
import install_desktop
import json
import os
from pathlib import Path
import plistlib
import subprocess
import sys
import tempfile
import time

from search_companion.discover import protect_history
from search_companion.release_support import atomic_write, PLUGIN_FILES, find_ardia, version_tuple

ROOT = Path(__file__).resolve().parent
MIN_PYTHON = (3, 9)


def run(args, **kwargs):
    return subprocess.run(args, check=True, text=True, **kwargs)


def install_plugin(source, destination):
    """Update code in place; never copy, erase or overwrite generated user data."""
    if destination.is_symlink() or (destination / 'page').is_symlink():
        raise ValueError('Refusing to install into a linked plugin directory.')
    protect_history(destination / 'page')
    for name in PLUGIN_FILES:
        if not (source / name).is_file() or (source / name).is_symlink():
            raise ValueError(f'Missing or linked release file: {name}')
    # Publish the manifest last, after every referenced asset is present.
    for name in [n for n in PLUGIN_FILES if n != 'plugin.json'] + ['plugin.json']:
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.is_symlink():
            raise ValueError(f'Refusing to overwrite a linked installed file: {target}')
        atomic_write(target, (source / name).read_bytes(), 0o644)


def preflight(cli):
    if sys.platform != 'darwin':
        raise ValueError('This release supports macOS only.')
    if sys.version_info < MIN_PYTHON:
        raise ValueError('Python 3.9 or newer is required.')
    if os.environ.get('ARDIA_DATA_DIR'):
        raise ValueError('This release supports the standard Ardia installation; unset ARDIA_DATA_DIR first.')
    if not cli:
        raise ValueError('Install Command Line from Ardia Settings → Plugins first.')
    app_info = Path('/Applications/Ardia.app/Contents/Info.plist')
    if not app_info.is_file():
        raise ValueError('This release expects Ardia.app in /Applications.')
    manifest = json.loads((ROOT / 'ardia-search/plugin.json').read_text())
    installed_version = plistlib.loads(app_info.read_bytes())['CFBundleShortVersionString']
    if version_tuple(installed_version) < version_tuple(manifest['requires']):
        raise ValueError(f'Ardia {manifest["requires"]} or newer is required; found {installed_version}.')
    run(['/usr/bin/python3', '-c', 'import sys; sys.exit(0 if sys.version_info >= (3,9) else 1)'], capture_output=True)
    native = supports_plugins(cli)
    if native:
        run([cli, 'plugins', 'check', str(ROOT / 'ardia-search')], capture_output=True, timeout=15)
    else:
        run(['/usr/bin/swiftc', '--version'], capture_output=True, timeout=30)
        print('This Ardia build lacks plugin control. Using the local Mac app.')
    print(f'Checks passed: macOS, Ardia {installed_version}, Python {sys.version.split()[0]} and CLI control.', flush=True)
    return native


def supports_plugins(cli):
    probe = subprocess.run([cli, 'call', 'plugins', '--json'], capture_output=True, text=True, timeout=15)
    if probe.returncode == 0:
        return True
    detail = (probe.stderr or probe.stdout).strip()
    if 'no method plugins' not in detail.lower() and 'unknown method' not in detail.lower():
        raise ValueError(f'Open Ardia and enable CLI control. {detail}')
    result = run([cli, 'call', 'search.engines', '--json'], capture_output=True, timeout=15)
    if not isinstance(json.loads(result.stdout), list):
        raise ValueError('Ardia returned an unsupported search engine list.')
    return False


def scan(folder=None):
    print('Scanning local history for reusable search URLs…', flush=True)
    try:
        options = ['--output-dir', str(folder)] if folder else []
        run([sys.executable, '-m', 'search_companion.discover', *options], cwd=ROOT)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        print('Installation succeeded, but history scanning failed. Retry with Scan history in the manager.', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Check requirements without installing')
    parser.add_argument('--uninstall', action='store_true', help='Remove launcher and ask Ardia to remove the plugin')
    parser.add_argument('--skip-scan', action='store_true', help='Leave history scanning to the Scan history button')
    args = parser.parse_args()
    cli = find_ardia()
    try:
        if args.uninstall:
            if install_desktop.uninstall():
                return
            run([sys.executable, str(ROOT / 'install_companion.py'), '--uninstall'])
            if cli:
                run([cli, 'plugins', 'remove', 'ardia-search'])
            print('Launcher removed. Complete any removal prompt in Ardia. Native shortcuts and ownership data are retained.')
            return
        native = preflight(cli)
        if args.check:
            return
        if not native:
            version = json.loads((ROOT / 'ardia-search/plugin.json').read_text())['version']
            install_desktop.install(version)
            if not args.skip_scan:
                scan(install_desktop.RUNTIME / 'page')
            return
        plugins = Path(subprocess.check_output([cli, 'plugins', 'path'], text=True).strip())
        if (plugins / 'ardia-search').exists():
            pending = subprocess.run([cli, 'plugins', 'call', 'ardia-search', 'diagnostics', '{}'], capture_output=True, text=True, timeout=15)
            if pending.returncode == 0 and json.loads(pending.stdout).get('pending'):
                raise ValueError('A shortcut change is pending. Wait for it to finish before updating.')
            install_plugin(ROOT / 'ardia-search', plugins / 'ardia-search')
        else:
            # A checkout can also contain generated history, icons or bytecode.
            # Stage only release files before Ardia copies the whole directory.
            with tempfile.TemporaryDirectory(prefix='ardia-plugin-install-') as staging:
                source = Path(staging) / 'ardia-search'
                install_plugin(ROOT / 'ardia-search', source)
                run([cli, 'plugins', 'install', str(source)])
        print('Plugin installed. Enable Search Shortcuts in Ardia’s approval sheet if prompted.', flush=True)
        run([cli, 'plugins', 'enable', 'ardia-search'])
        deadline = time.monotonic() + 120
        plugin_home = Path.home() / 'Library/Application Support/com.ardia.browser/PluginData/ardia-search/home'
        while True:
            states = json.loads(subprocess.check_output([cli, 'call', 'plugins', '--json'], text=True))
            enabled = any(p.get('name') == 'ardia-search' and p.get('enabled') and not p.get('needsReview') for p in states)
            if enabled and plugin_home.is_dir():
                break
            if time.monotonic() >= deadline:
                raise ValueError('Enable the plugin in Ardia, then run Install.command again to finish setup.')
            time.sleep(0.5)
        run([sys.executable, str(ROOT / 'install_companion.py')])
        if not args.skip_scan:
            scan()
        print('Ready. Open ardia://ardia-search. When updating, restart Search Shortcuts in Ardia Settings → Plugins once.', flush=True)
    except (ValueError, OSError, KeyError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
        detail = getattr(exc, 'stderr', None)
        print(f'Setup stopped: {detail.strip() if detail else exc}', file=sys.stderr)
        raise SystemExit(1)


if __name__ == '__main__':
    main()
