import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from install import supports_plugins
from search_companion.desktop import dispatch


class DesktopTests(unittest.TestCase):
    @patch('install.subprocess.run')
    def test_missing_plugin_method_uses_search_api(self, run):
        run.side_effect = [subprocess.CompletedProcess([], 1, '', "There's no method plugins."),
                           subprocess.CompletedProcess([], 0, '[]', '')]
        self.assertFalse(supports_plugins('ardia'))
        self.assertEqual(run.call_args.args[0], ['ardia', 'call', 'search.engines', '--json'])

    @patch('install.subprocess.run')
    def test_unreachable_is_not_a_missing_method(self, run):
        run.return_value = subprocess.CompletedProcess([], 2, '', 'connection refused')
        with self.assertRaisesRegex(ValueError, 'connection refused'):
            supports_plugins('ardia')

    @patch('install.subprocess.run')
    def test_native_path(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, '[]', '')
        self.assertTrue(supports_plugins('ardia'))

    def test_manager_uses_existing_ownership(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            state = path / 'state.json'
            state.write_text(json.dumps({'managed': {'abc': {}}, 'operations': {}}))
            before = state.read_bytes()
            with patch('search_companion.desktop.Companion.call', return_value=[{'id':'abc'}, {'id':'other'}]) as call:
                reply = dispatch({'action':'refresh'}, path, 'ardia')
                self.assertEqual([row['managed'] for row in reply['engines']], [True, False])
                call.assert_called_once_with('search.engines')
                self.assertEqual(before, state.read_bytes())
                with self.assertRaises(ValueError):
                    dispatch({'action':'export-arc'}, path, 'ardia')

    def test_local_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            (path / 'page/icons').mkdir(parents=True)
            (path / 'page/icons/example.org.png').write_bytes(b'icon')
            (path / 'page/history-domains.json').write_text(json.dumps({'icons': {'example.org':'icons/example.org.png'}}))
            reply = dispatch({'action':'snapshot'}, path, None)
            self.assertEqual(reply['snapshot']['icons']['example.org'], 'data:image/png;base64,aWNvbg==')
