import copy
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from companion import Companion, RECEIPT_LIMIT, fields, signature

spec = importlib.util.spec_from_file_location('helper', Path(__file__).parents[1] / 'ardia-search/helper.py')
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)


class CompanionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.client = Companion('unused', Path(self.tmp.name) / 'state.json')
        self.rows = [{"id": "google", "name": "Google", "keyword": "google", "url": "https://google.com/?q=%s", "custom": False}]
        self.mutations = []

        def call(method, data=None):
            if method == 'search.engines':
                return copy.deepcopy(self.rows)
            self.mutations.append((method, data))
            if method == 'search.add':
                row = {"id": "new", "custom": True, "default": False, **data}
                self.rows.append(row)
                return row
            row = next(r for r in self.rows if r['id'] == data['id'])
            if method == 'search.update':
                row.update(data)
                return row
            if method == 'search.remove':
                self.rows.remove(row)
                return {"ok": True}
            raise AssertionError(method)
        self.client.call = call
        self.value = {"name": "pub.dev", "keyword": "pub", "url": "https://pub.dev/packages?q=%s"}

    def op(self, action, data, id='one'):
        return self.client.execute({"id": id, "action": action, "data": data})

    def test_gear_applies_to_new_manager_tabs_only(self):
        self.client.command = Mock(side_effect=[[
            {'id': 'new-manager', 'url': 'ardia://ardia-search', 'icon': None},
            {'id': 'correct-manager', 'url': 'ardia://ardia-search', 'icon': 'symbol:gearshape'},
            {'id': 'unrelated', 'url': 'https://example.com', 'title': 'Search Shortcuts', 'icon': None},
        ], {'ok': True}])
        self.client.ensure_manager_icons()
        self.assertEqual(self.client.command.call_count, 2)
        self.client.command.assert_called_with(['tabs', 'icon', 'new-manager', 'symbol:gearshape', '--json'])

    def test_full_flow_and_replayed_add(self):
        self.assertTrue(self.op('add', self.value)['ok'])
        self.assertTrue(self.op('add', self.value)['ok'])
        self.assertEqual(len(self.rows), 2)
        edited = {**self.value, "keyword": "pub2", "url": "https://pub.dev/packages?q=%s&sort=updated"}
        self.assertTrue(self.op('edit', {"id": "new", "expected": self.value, **edited}, 'two')['ok'])
        self.assertEqual(self.rows[-1]['keyword'], 'pub2')
        self.assertTrue(self.op('remove', {"id": "new", "expected": edited}, 'three')['ok'])
        self.assertEqual(len(self.rows), 1)
        self.assertFalse(self.client.state['managed'])

    def test_duplicate_and_unmanaged_mutations_refused(self):
        self.assertFalse(self.op('add', {**self.value, 'keyword': 'GOOGLE'})['ok'])
        self.assertFalse(self.op('remove', {'id': 'google'}, 'two')['ok'])
        self.assertEqual(self.mutations, [])

    def test_external_edit_and_default_are_protected(self):
        self.op('add', self.value)
        self.rows[-1]['name'] = 'External change'
        self.assertFalse(self.op('remove', {'id': 'new', 'expected': self.value}, 'two')['ok'])
        self.rows[-1]['default'] = True
        self.assertFalse(self.op('remove', {'id': 'new', 'expected': signature(self.rows[-1])}, 'three')['ok'])
        self.assertEqual(len(self.rows), 2)

    def test_crash_recovery_does_not_add_twice(self):
        operation = {"id": 'one', "action": 'add', "data": self.value}
        self.client.state['operations']['one'] = {'before': copy.deepcopy(self.rows)}
        self.client.call('search.add', self.value)
        self.assertFalse(self.client.execute(operation)['ok'])
        self.assertFalse(self.client.state["managed"])
        self.assertEqual(len(self.rows), 2)
        self.assertEqual(len(self.mutations), 1)

    def test_bad_ids_complete_and_next_operation_runs(self):
        for action, bad in [('edit', []), ('remove', {})]:
            result = self.op(action, {'id': bad}, action)
            self.assertFalse(result['ok'])
            self.assertEqual(self.client.state['operations'][action]['result'], result)
        self.assertTrue(self.op('add', self.value)['ok'])

    def test_receipts_bounded_after_upgrade_and_latest_replayable(self):
        self.client.state['operations'] = {
            str(i): {'result': {'ok': True}} for i in range(RECEIPT_LIMIT + 10)
        }
        self.op('add', self.value)
        self.assertEqual(len(self.client.state['operations']), RECEIPT_LIMIT)
        self.assertTrue(self.op('add', self.value)['ok'])
        self.assertEqual(len(self.mutations), 1)

    def test_state_persists_ownership(self):
        self.op('add', self.value)
        reloaded = Companion('unused', self.client.path)
        self.assertIn('new', reloaded.state['managed'])

    def test_url_validation(self):
        self.assertEqual(fields({**self.value, 'url': 'https://pub.dev/?q={query}'})['url'], 'https://pub.dev/?q=%s')
        for url in ['javascript:alert(1)', 'https://%s.example.com/', 'https://example.com/', 'https://user:pass@example.com/?q=%s', 'https://example.com/?q=%s&x=%s']:
            with self.subTest(url=url), self.assertRaises(ValueError):
                fields({**self.value, 'url': url})

    def test_arc_shorthands_keep_domains_and_at_prefixes(self):
        for keyword in ['amazon.com', 'music.apple.com', '@tw', '@hackingswift', 'github-user']:
            self.assertEqual(fields({**self.value, 'keyword': keyword})['keyword'], keyword)
        for keyword in ['two words', '@', 'bad/shortcut', 'bad:shortcut']:
            with self.assertRaises(ValueError):
                fields({**self.value, 'keyword': keyword})

    def test_bridge_requires_companion_and_cli_caller(self):
        sent = []
        bridge = helper.Bridge(sent.append)
        bridge.handle({'pageMessage': {'action': 'add', 'data': self.value}, 'view': 'v1'})
        self.assertFalse(bridge.queue)
        self.assertFalse(sent[-1]['params']['message']['ok'])
        bridge.handle({'call': 'c1', 'tool': 'poll', 'caller': {'kind': 'plugin'}, 'input': {}})
        self.assertIn('error', sent[-1]['params'])
        bridge.handle({'call': 'c2', 'tool': 'poll', 'caller': {'kind': 'cli'}, 'input': {'engines': []}})
        bridge.handle({'pageMessage': {'action': 'add', 'data': self.value}, 'view': 'v1'})
        self.assertEqual(len(bridge.queue), 1)


if __name__ == '__main__':
    unittest.main()
