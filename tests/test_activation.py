import os
from pathlib import Path
import tempfile
import time
import unittest

from companion import activation_is_fresh
from install_companion import launch_config


class ActivationTests(unittest.TestCase):
    def test_view_heartbeat_expires(self):
        with tempfile.TemporaryDirectory() as folder:
            signal = Path(folder) / 'wake'
            self.assertFalse(activation_is_fresh(signal))
            signal.touch()
            self.assertTrue(activation_is_fresh(signal))
            old = time.time() - 20
            os.utime(signal, (old, old))
            self.assertFalse(activation_is_fresh(signal))

    def test_launcher_is_on_demand_and_has_no_shell(self):
        config = launch_config('/usr/bin/python3', '/tmp/companion.py', '/tmp/ardia', Path('/tmp/runtime'), Path('/tmp/wake'))
        self.assertFalse(config['KeepAlive'])
        self.assertFalse(config['RunAtLoad'])
        self.assertEqual(config['WatchPaths'], ['/tmp/wake'])
        self.assertIn('--activation-file', config['ProgramArguments'])
        self.assertNotIn('/bin/sh', config['ProgramArguments'])
