import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from companion import Companion
from install import install_plugin
from release_support import PLUGIN_FILES, atomic_write, find_ardia


class ReleaseTests(unittest.TestCase):
    def test_clean_install_and_upgrade_preserve_generated_data(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, destination = root / 'source', root / 'installed'
            for name in PLUGIN_FILES:
                path = source / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('release code')
            (source / 'page/history-domains.json').write_text('PRIVATE SOURCE HISTORY')
            install_plugin(source, destination)
            self.assertFalse((destination / 'page/history-domains.json').exists())
            snapshot = destination / 'page/history-domains.json'
            snapshot.write_text('EXISTING USER HISTORY')
            snapshot.chmod(0o644)
            icons = destination / 'page/icons'
            icons.mkdir(mode=0o755)
            icon = icons / 'legacy.png'
            icon.write_bytes(b'icon')
            icon.chmod(0o644)
            (source / 'page/app.js').write_text('updated release code')
            install_plugin(source, destination)
            self.assertEqual(snapshot.stat().st_mode & 0o777, 0o600)
            self.assertEqual(icon.stat().st_mode & 0o777, 0o600)
            self.assertEqual(icons.stat().st_mode & 0o777, 0o700)
            self.assertEqual(snapshot.read_text(), 'EXISTING USER HISTORY')
            self.assertEqual((destination / 'page/app.js').read_text(), 'updated release code')

    def test_atomic_write_replaces_link_without_touching_referent(self):
        with tempfile.TemporaryDirectory() as folder:
            original = Path(folder) / 'original'
            original.write_bytes(b'original')
            marker = Path(folder) / 'auto-launch.json'
            marker.symlink_to(original)
            atomic_write(marker, b'marker')
            self.assertEqual(original.read_bytes(), b'original')
            self.assertEqual(marker.read_bytes(), b'marker')
            self.assertFalse(marker.is_symlink())
            self.assertEqual(marker.stat().st_mode & 0o777, 0o600)

    def test_finder_install_finds_cli_without_login_path(self):
        with tempfile.TemporaryDirectory() as folder:
            cli = Path(folder) / '.local/bin/ardia'
            cli.parent.mkdir(parents=True)
            cli.write_text('installed CLI')
            with patch('release_support.shutil.which', return_value=None), patch('release_support.Path.home', return_value=Path(folder)):
                self.assertEqual(find_ardia(), str(cli))

    def test_invalid_state_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder) / 'state.json'
            state.write_text('[]')
            with self.assertRaises(ValueError):
                Companion('unused', state)
            self.assertEqual(state.read_text(), '[]')

    def test_history_scan_operation_does_not_change_native_searches(self):
        with tempfile.TemporaryDirectory() as folder:
            client = Companion('unused', Path(folder) / 'state.json')
            with patch.object(client, 'scan_history', return_value={'ok': True, 'refreshDomains': True}) as scan, patch.object(client, 'call') as native:
                result = client.execute({'id': 'scan-test', 'action': 'scan', 'data': {}})
                self.assertTrue(result['refreshDomains'])
                self.assertTrue(client.execute({'id': 'scan-test', 'action': 'scan', 'data': {}})['ok'])
                scan.assert_called_once()
                native.assert_not_called()

    def test_bridge_rejects_malformed_payloads(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('release_helper', Path(__file__).parents[1] / 'ardia-search/helper.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        sent = []
        bridge = module.Bridge(sent.append)
        bridge.handle({'call': 'c1', 'tool': 'poll', 'caller': {'kind': 'cli'}, 'input': {}})
        bridge.handle({'pageMessage': {'action': 'add', 'data': []}, 'view': 'v1'})
        self.assertFalse(bridge.queue)
        self.assertFalse(sent[-1]['params']['message']['ok'])
        for action in ('edit', 'remove'):
            bridge.handle({'pageMessage': {'action': action, 'data': {'id': []}}})
            self.assertFalse(bridge.queue)
            self.assertFalse(sent[-1]['params']['message']['ok'])
