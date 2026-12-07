import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from search_companion.companion import Companion
from search_companion.export_arc import build_export, read_keywords, write_export


class ArcExportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.db = self.root / 'Default/Web Data'
        self.db.parent.mkdir()
        self.connection = sqlite3.connect(self.db)
        self.addCleanup(self.connection.close)
        self.connection.execute('PRAGMA journal_mode=WAL')
        self.connection.execute('CREATE TABLE keywords (short_name TEXT, keyword TEXT, url TEXT, is_active INTEGER, prepopulate_id INTEGER, starter_pack_id INTEGER, search_url_post_params TEXT)')
        self.connection.executemany('INSERT INTO keywords VALUES (?,?,?,?,?,?,?)', [
            ('GitHub users', 'github-user', 'https://github.com/search?q={searchTerms}&type=users', 1, 0, 0, ''),
            ('Bookmarks', '@bookmarks', 'chrome://bookmarks/?q={searchTerms}', 1, 0, 1, ''),
            ('Inactive', 'inactive', 'https://example.com/?q={searchTerms}', 0, 0, 0, ''),
            ('Google', 'google.com', '{google:baseURL}?q={searchTerms}', 0, 1, 0, ''),
            ('POST', 'post', 'https://example.com/search', 1, 0, 0, 'q={searchTerms}'),
        ])
        self.connection.commit()

    def test_live_wal_snapshot_and_selection(self):
        before = self.db.read_bytes()
        payload = build_export(self.root, ['Default'])
        self.assertEqual(len(payload['shortcuts']), 1)
        self.assertEqual(payload['shortcuts'][0]['url'], 'https://github.com/search?q=%s&type=users')
        self.assertEqual(payload['shortcuts'][0]['sourceUrl'], 'https://github.com/search?q={searchTerms}&type=users')
        self.assertEqual({e['keyword'] for e in payload['unsupported']}, {'@bookmarks', 'post'})
        self.assertEqual(self.db.read_bytes(), before)
        self.assertEqual(len(read_keywords(self.db)), 5)
        self.assertEqual(len(build_export(self.root, ['Default'], True, True)['shortcuts']), 2)

    def test_never_overwrites_and_output_is_private(self):
        target = self.root / 'exports/arc.json'
        write_export(target, {'shortcuts': []})
        self.assertEqual(target.stat().st_mode & 0o777, 0o600)
        with self.assertRaises(FileExistsError):
            write_export(target, {'changed': True})
        self.assertEqual(json.loads(target.read_text()), {'shortcuts': []})

    def test_schema_and_profile_fail_clearly(self):
        with self.assertRaises(ValueError):
            build_export(self.root, ['../Default'])
        self.connection.execute('ALTER TABLE keywords RENAME TO old_keywords')
        self.connection.commit()
        with self.assertRaisesRegex(ValueError, 'schema'):
            read_keywords(self.db)

    def test_queued_export_is_idempotent_and_does_not_modify_searches(self):
        client = Companion('unused', self.root / 'state.json')
        with patch('search_companion.export_arc.DEFAULT_DATA_DIR', self.root), patch('search_companion.companion.Path.home', return_value=self.root), patch.object(client, 'call') as native:
            operation = {'id': 'export-test', 'action': 'export-arc', 'data': {}}
            result = client.execute(operation)
            self.assertTrue(result['ok'])
            self.assertTrue(result['exportedArc'])
            self.assertEqual(client.execute(operation), result)
            self.assertEqual(len(list((self.root / 'Downloads').glob('*.json'))), 1)
            native.assert_not_called()

    def test_direct_import_and_repeat_skip_existing(self):
        client = Companion('unused', self.root / 'state.json')
        engines = []
        def native(method, value=None):
            if method == 'search.engines':
                return list(engines)
            self.assertEqual(method, 'search.add')
            engine = dict(value, id='github')
            engines.append(engine)
            return engine
        operation = {'id': 'one', 'action': 'import-arc', 'data': {}}
        with patch('search_companion.export_arc.DEFAULT_DATA_DIR', self.root), patch.object(client, 'call', side_effect=native):
            result = client.execute(operation)
            self.assertIn('Imported 1', result['message'])
            self.assertIn('2 unsupported', result['message'])
            self.assertEqual(client.execute(operation), result)
            engines[0]['keyword'] = 'GITHUB-USER'
            repeated = client.execute(dict(operation, id='two'))
            self.assertIn('1 existing', repeated['message'])
        self.assertEqual(len(engines), 1)
        self.assertEqual(engines[0]['url'], 'https://github.com/search?q=%s&type=users')
        self.assertIn('github', Companion('unused', client.path).state['managed'])
