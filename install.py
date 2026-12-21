#!/usr/bin/env python3
"""Install the native Ardia Manifest 3 plugin on macOS."""
import argparse
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
FILES = ('model.ts', 'arc.ts', 'arc.py', 'service.ts', 'manager.tsx', 'main.ts', 'plugin.json')
PLUGIN = 'ardia-search'
ROUTE = 'ardia://plugin/ardia-search/manage'


def validate(folder):
    manifest = json.loads((folder / 'plugin.json').read_text())
    if manifest.get('manifest') != 3 or manifest.get('id') != PLUGIN:
        raise ValueError('Expected the Search Shortcuts Manifest 3 package.')
    for name in FILES:
        path = folder / name
        if not path.is_file() or path.is_symlink():
            raise ValueError(f'Missing or linked plugin source: {name}')
    return manifest


def retire_legacy(home):
    label = 'local.ardia-search.companion'
    agent = home / 'Library/LaunchAgents' / (label + '.plist')
    if agent.is_file() and not agent.is_symlink() and plistlib.loads(agent.read_bytes()).get('Label') == label:
        subprocess.run(['launchctl', 'bootout', f'gui/{os.getuid()}/{label}'], capture_output=True)
        agent.unlink()
    app = home / 'Applications/Ardia Search Shortcuts.app'
    info = app / 'Contents/Info.plist'
    if not app.is_symlink() and info.is_file() and plistlib.loads(info.read_bytes()).get('CFBundleIdentifier') == 'local.ardia-search.manager':
        shutil.rmtree(app)
        print('Removed the standalone Search Shortcuts app.')


def install(home, source, uninstall=False):
    parent = home / '.config/ardia/plugins'
    dest = parent / PLUGIN
    if dest.is_symlink():
        raise ValueError(f'Refusing to replace a linked folder at {dest}')
    legacy = False
    if dest.exists():
        old = json.loads((dest / 'plugin.json').read_text())
        legacy = old.get('manifest') == 2 and old.get('name') == PLUGIN
        if not legacy and not (old.get('manifest') == 3 and old.get('id') == PLUGIN):
            raise ValueError(f'Another plugin occupies {dest}')
    if not uninstall:
        validate(source)
        parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and (legacy or uninstall):
        backups = home / 'Library/Application Support/ArdiaSearchCompanion'
        if backups.is_symlink():
            raise ValueError('The plugin backup folder is a symlink.')
        backups.mkdir(mode=0o700, parents=True, exist_ok=True)
        backup = Path(tempfile.mkdtemp(prefix='previous-', dir=backups)) / PLUGIN
        snapshot = dest / 'page/history-domains.json'
        if legacy and snapshot.is_file() and not snapshot.is_symlink() and not (dest / 'page').is_symlink():
            with tempfile.NamedTemporaryFile(dir=backups, delete=False) as temp:
                temp.write(snapshot.read_bytes())
            os.replace(temp.name, backups / 'legacy-snapshot.json')
        dest.rename(backup)
        print(f'Previous plugin saved at {backup}')
    if not uninstall:
        dest.mkdir(mode=0o700, exist_ok=True)
        for name in FILES:
            path = dest / name
            if path.is_symlink():
                raise ValueError(f'Linked plugin file: {path}')
            data = (source / name).read_bytes()
            if path.exists() and path.read_bytes() == data:
                continue
            with tempfile.NamedTemporaryFile(dir=dest, delete=False) as temp:
                temp.write(data)
            os.replace(temp.name, path)
        validate(dest)
    retire_legacy(home)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument('--check', action='store_true')
    options.add_argument('--uninstall', action='store_true')
    parser.add_argument('--skip-scan', action='store_true', help='Compatibility flag. Scans are always manual.')
    args = parser.parse_args()
    if sys.platform != 'darwin' or os.environ.get('ARDIA_DATA_DIR'):
        parser.error('Use the standard macOS Ardia installation.')
    source = ROOT / PLUGIN
    if not args.uninstall:
        info = Path('/Applications/Ardia.app/Contents/Info.plist')
        if not info.exists():
            parser.error('Install Ardia in Applications first.')
        version = plistlib.loads(info.read_bytes())['CFBundleShortVersionString']
        if tuple(map(int, version.split('-')[0].split('.')[:3])) < (0, 2, 52):
            parser.error('Update Ardia to 0.2.52 or newer.')
        print('Ardia', version, '• Search Shortcuts', validate(source)['version'])
    if args.check:
        return
    install(Path.home(), source, args.uninstall)
    if args.uninstall:
        print('Removed Search Shortcuts. Restart Ardia. Native shortcuts and saved data are retained.')
    else:
        print('Installed. Enable Search Shortcuts in Ardia Settings → Plugins. Restart Ardia if necessary.')
        print('Open', ROUTE)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, plistlib.InvalidFileException) as exc:
        sys.exit(f'Setup stopped: {exc}')
