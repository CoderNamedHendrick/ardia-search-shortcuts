#!/usr/bin/env python3
"""Install or remove the current user's on-demand Ardia search companion."""
import argparse
import json
import os
from pathlib import Path
import plistlib
import subprocess
import sys
from release_support import atomic_write, find_ardia, private_directory

ROOT = Path(__file__).resolve().parent
LABEL = 'local.ardia-search.companion'


def launch_config(python, script, cli, runtime, signal):
    return {'Label': LABEL,
            'ProgramArguments': [str(python), str(script), '--ardia', str(cli), '--state-dir', str(runtime),
                                 '--activation-file', str(signal)],
            'WatchPaths': [str(signal)], 'RunAtLoad': False, 'KeepAlive': False,
            'ThrottleInterval': 3, 'ProcessType': 'Background',
            'StandardOutPath': str(runtime / 'companion.log'),
            'StandardErrorPath': str(runtime / 'companion.log')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--uninstall', action='store_true')
    args = parser.parse_args()
    if sys.platform != 'darwin':
        parser.error('Automatic launch currently supports macOS only.')
    home = Path.home()
    runtime = home / 'Library/Application Support/ArdiaSearchCompanion'
    plugin_home = home / 'Library/Application Support/com.ardia.browser/PluginData/ardia-search/home'
    marker, signal = plugin_home / 'auto-launch.json', plugin_home / 'companion-wake'
    plist = home / 'Library/LaunchAgents' / (LABEL + '.plist')
    service = f'gui/{os.getuid()}/{LABEL}'
    if args.uninstall:
        subprocess.run(['launchctl', 'bootout', service], capture_output=True)
        plist.unlink(missing_ok=True)
        marker.unlink(missing_ok=True)
        print('Automatic launch removed. Saved shortcuts and companion state are retained.')
        return
    cli = find_ardia()
    if not cli or not plugin_home.is_dir():
        parser.error('Install and enable the Search Shortcuts and Command Line plugins first.')
    probe = subprocess.run([cli, 'plugins', 'call', 'ardia-search', 'diagnostics', '{}'], capture_output=True, text=True, timeout=15)
    if probe.returncode == 0 and json.loads(probe.stdout).get('pending'):
        parser.error('A shortcut change is pending. Wait for it to finish before updating the companion.')
    if plist.exists():
        existing = plistlib.loads(plist.read_bytes())
        if existing.get('Label') != LABEL:
            parser.error('A different launch configuration occupies the target path.')
        # Stop the old process before backing up state or replacing its modules.
        subprocess.run(['launchctl', 'bootout', service], capture_output=True)
    private_directory(runtime)
    plist.parent.mkdir(parents=True, exist_ok=True)
    script = runtime / 'companion.py'
    if (runtime / 'state.json').exists():
        atomic_write(runtime / 'state.backup.json', (runtime / 'state.json').read_bytes())
    for name in ('companion.py', 'discover.py', 'release_support.py', 'export_arc.py'):
        atomic_write(runtime / name, (ROOT / name).read_bytes())
    prior_state = ROOT / '.runtime/state.json'
    if prior_state.exists() and not (runtime / 'state.json').exists():
        atomic_write(runtime / 'state.json', prior_state.read_bytes())
    atomic_write(signal, b'')
    config = launch_config(sys.executable, script, cli, runtime, signal)
    atomic_write(plist, plistlib.dumps(config))
    subprocess.run(['launchctl', 'bootstrap', f'gui/{os.getuid()}', str(plist)], check=True)
    atomic_write(marker, (json.dumps({'label': LABEL, 'idleTimeout': 12}) + '\n').encode())
    # A new signal wakes the already registered job. No permanent polling process.
    atomic_write(signal, b'')
    print('Automatic companion launch installed. The view heartbeat starts it; 12 idle seconds stops it.')


if __name__ == '__main__':
    main()
