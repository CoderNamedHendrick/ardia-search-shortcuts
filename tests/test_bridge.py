"""Exercise the shipped JavaScript bundle inside Ardia's JavaScriptCore host."""
import json
import os
from pathlib import Path
import socket
import subprocess
import unittest

HOST = Path('/Applications/Ardia.app/Contents/Helpers/ArdiaPluginHost')
PLUGIN = Path(__file__).resolve().parents[1] / 'ardia-search'


@unittest.skipUnless(HOST.is_file(), 'ArdiaPluginHost is required')
class BridgeTests(unittest.TestCase):
    def setUp(self):
        manifest = json.loads((PLUGIN / 'plugin.json').read_text())
        client, child = socket.socketpair()
        self.addCleanup(client.close)
        client.settimeout(3)
        with child:
            process = subprocess.Popen(
                [str(HOST), '--entry', manifest['main']], cwd=PLUGIN,
                env={**os.environ, 'ARDIA_PLUGIN_FD': str(child.fileno()), 'ARDIA_PLUGIN_NAME': manifest['name']},
                pass_fds=(child.fileno(),))
        self.addCleanup(process.wait, 3)
        self.addCleanup(process.terminate)
        self.stream = client.makefile('rwb', buffering=0)
        self.addCleanup(self.stream.close)
        self.request('hello', {'protocol': 2, 'plugin': manifest['name']})
        self.request('ready')

    def send(self, data):
        self.stream.write(json.dumps(data).encode() + b'\n')

    def request(self, method, reply=None):
        message = json.loads(self.stream.readline())
        self.assertEqual(message['method'], method)
        self.send({'id': message['id'], 'result': {} if reply is None else reply})
        return message['params']

    def call(self, tool, data=None, kind='cli'):
        self.send({'call': 'test', 'tool': tool, 'input': data or {}, 'caller': {'kind': kind}})

    def page(self, action, data=None):
        self.send({'pageMessage': {'action': action, 'data': data}, 'view': 'v1'})

    def test_wake_queue_replay_and_complete(self):
        self.page('refresh')
        heartbeat = self.request('storage.set')
        self.assertEqual(heartbeat['key'], 'viewHeartbeat')
        self.assertGreater(heartbeat['value'], 0)
        self.assertFalse(self.request('page.post')['message']['connected'])
        self.page('add', {})
        self.assertFalse(self.request('page.post')['message']['ok'])
        self.call('poll', kind='plugin')
        self.assertIn('error', self.request('result'))
        self.call('poll')
        self.assertTrue(self.request('page.post')['message']['connected'])
        self.assertIsNone(self.request('result')['result']['operation'])
        self.page('scan', {})
        queued = self.request('page.post')
        self.assertEqual(queued['view'], 'v1')
        op_id = queued['message']['id']
        for _ in range(2):
            self.call('poll')
            self.request('page.post')
            self.assertEqual(self.request('result')['result']['operation']['id'], op_id)
        self.call('complete', {'id': op_id, 'ok': True})
        self.assertTrue(self.request('page.post')['message']['ok'])
        self.assertTrue(self.request('result')['result']['ok'])
        self.call('diagnostics')
        self.assertEqual(self.request('result')['result']['pending'], 0)

    def test_rejects_malformed_payloads(self):
        self.call('poll')
        self.request('page.post')
        self.request('result')
        for action, data in [('add', []), ('edit', {'id': []}), ('remove', {'id': {}})]:
            self.page(action, data)
            self.assertFalse(self.request('page.post')['message']['ok'])
        self.call('diagnostics')
        self.assertEqual(self.request('result')['result']['operations'], [])
