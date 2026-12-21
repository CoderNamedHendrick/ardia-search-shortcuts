import json
from pathlib import Path
import plistlib
import tempfile
import unittest
from install import FILES, ROOT, install, validate


class MigrationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.plugin = self.home / '.config/ardia/plugins/ardia-search'
        self.source = ROOT / 'ardia-search'

    def test_install_update_remove(self):
        for _ in range(2):
            install(self.home, self.source)
            self.assertEqual(sorted(str(p.relative_to(self.plugin)) for p in self.plugin.rglob('*') if p.is_file()), sorted(FILES))
            manifest = validate(self.plugin)
            self.assertEqual(manifest['contributes']['slots'][0]['key'], 'ardia-search/manage')
        install(self.home, self.source, uninstall=True)
        self.assertFalse(self.plugin.exists())

    def test_migration(self):
        self.plugin.mkdir(parents=True)
        (self.plugin / 'plugin.json').write_text(json.dumps({'manifest': 2, 'name': 'ardia-search'}))
        (self.plugin / 'private').write_text('snapshot')
        support = self.home / 'Library/Application Support/ArdiaSearchCompanion'
        support.mkdir(parents=True)
        (support / 'state.json').write_text('ownership')
        app = self.home / 'Applications/Ardia Search Shortcuts.app'
        (app / 'Contents').mkdir(parents=True)
        (app / 'Contents/Info.plist').write_bytes(plistlib.dumps({'CFBundleIdentifier':'local.ardia-search.manager'}))
        install(self.home, self.source)
        self.assertFalse(app.exists())
        self.assertEqual((support / 'state.json').read_text(), 'ownership')
        self.assertEqual(next(support.glob('previous-*/ardia-search/private')).read_text(), 'snapshot')
        validate(self.plugin)

    def test_unrelated_app_and_plugin(self):
        app = self.home / 'Applications/Ardia Search Shortcuts.app'
        (app / 'Contents').mkdir(parents=True)
        (app / 'Contents/Info.plist').write_bytes(plistlib.dumps({'CFBundleIdentifier':'another.app'}))
        install(self.home, self.source)
        self.assertTrue(app.exists())
        (self.plugin / 'plugin.json').write_text('{}')
        with self.assertRaises(ValueError):
            install(self.home, self.source)

    def test_linked_folder(self):
        self.plugin.parent.mkdir(parents=True)
        self.plugin.symlink_to(self.home)
        with self.assertRaises(ValueError):
            install(self.home, self.source)
