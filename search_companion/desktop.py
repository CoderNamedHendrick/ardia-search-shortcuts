"""Handle a single local WebKit request using the existing shortcut ownership rules."""
import base64
import fcntl
import json
from pathlib import Path
import re
import subprocess
import sys
import uuid

from .companion import Companion
from .release_support import find_ardia


def dispatch(body, runtime, cli):
    action = body['action']
    folder = runtime / 'page'
    if action == 'snapshot':
        path = folder / 'history-domains.json'
        snapshot = json.loads(path.read_text()) if path.exists() else None
        if snapshot:
            icons = {}
            for domain in snapshot.get('icons', {}):
                if re.fullmatch('[a-zA-Z0-9.-]+', domain):
                    icon = folder / 'icons' / (domain + '.png')
                    if icon.is_file() and not icon.is_symlink():
                        icons[domain] = 'data:image/png;base64,' + base64.b64encode(icon.read_bytes()).decode()
            snapshot['icons'] = icons
        return {'snapshot': snapshot}
    if not cli:
        raise RuntimeError('Ardia CLI missing')
    with (runtime / 'companion.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        companion = Companion(cli, runtime / 'state.json')
        if action == 'refresh':
            return {'type': 'state', 'connected': True, 'pending': 0, 'engines': companion.rows()}
        if action not in ('add', 'edit', 'remove', 'import-arc', 'scan'):
            raise ValueError('Unknown action')
        companion.snapshot_folder = folder
        result = companion.execute({'id': str(uuid.uuid4()), 'action': action, 'data': body.get('data', {})})
        return {'type': 'result', **result}


def main():
    body = json.load(sys.stdin)
    try:
        reply = dispatch(body, Path.home() / "Library/Application Support/ArdiaSearchCompanion", find_ardia())
    except (RuntimeError, OSError, ValueError, KeyError, subprocess.SubprocessError):
        error = 'Check that Ardia is open with CLI control enabled and close any other running companion.'
        if body.get('action') == 'refresh':
            reply = {'type': 'state', 'connected': False, 'pending': 0, 'engines': [], 'error': error}
        else:
            reply = {'type': 'result', 'ok': False, 'error': error}
    print(json.dumps(reply))


if __name__ == '__main__':
    main()
