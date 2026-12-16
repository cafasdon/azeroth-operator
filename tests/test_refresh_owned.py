"""Exercise the native decoder, private store and SQLite without personal data."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from tests import test_owned_build_source as fixtures
from tools.owned_build_source import OwnedBuildSource
from tools.refresh_owned import refresh, ERROR


@unittest.skipUnless(os.name == 'nt', 'Windows private account store')
class RefreshTests(unittest.TestCase):
    def setUp(self):
        self.f = f = fixtures.OwnedBuildSourceTests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        owner = os.environ['USERDOMAIN'] + '\\' + os.environ['USERNAME']
        subprocess.run(['icacls',str(f.root),'/inheritance:r','/grant:r',owner+':(OI)(CI)F'],
                       check=True, timeout=10, capture_output=True)
        self.config = f.root/'source.json'
        self.config.write_text(json.dumps(f.config))
        self.initial = f.sample()
        self.first = f.ingest(self.initial)
        f.save_export(self.initial)

    def test_idempotent_and_character_switch(self):
        f = self.f
        self.assertFalse(refresh(self.config))
        newer = f.sample(minutes=1)
        newer['sections']['equipment']['1']['item_id'] = 42
        f.save_export(newer)
        self.assertTrue(refresh(self.config))
        self.assertFalse(refresh(self.config))
        self.assertEqual(f.source().select()['snapshot']['sections'], newer['sections'])
        f.save_export(f.sample('Bob'))
        self.assertTrue(refresh(self.config))
        self.assertEqual(len(f.source().list_characters()['characters']), 2)
        self.assertEqual(f.source().select()['snapshot']['character']['name'], 'Bob')

    def test_old_future_collision_partial_and_client_mismatch(self):
        f = self.f
        collision = f.sample()
        collision['sections']['equipment'] = {}
        partial = f.sample(minutes=1)
        del partial['sections']['bags']
        other = f.sample(minutes=1)
        other['client']['build'] = '99999'
        for value in (f.sample(minutes=12), f.sample(minutes=-6), collision, partial, other):
            f.save_export(value)
            with self.assertRaises(ValueError):
                refresh(self.config)
        self.assertEqual(len(list(f.store.root.glob('*.json'))), 1)
        self.assertEqual(f.source().select(self.initial['character'])['snapshot_id'], self.first)
        skewed = f.sample(minutes=-4)
        f.save_export(skewed)
        # Rust decoder clock-skew (+300s) lands in Wave 2A; verify Python +300s skew acceptance now.
        with patch.object(OwnedBuildSource, '_export_snapshot', return_value=skewed):
            self.assertTrue(refresh(self.config))
            selected = f.source().select()
        self.assertEqual(selected['snapshot']['captured_at'], skewed['captured_at'])
        self.assertEqual(selected['age_seconds'], 0)

    def test_only_configured_account_and_export(self):
        f = self.f
        other = f.ingest(f.sample(minutes=8), account='accountB')
        f.save_export(f.sample(minutes=2))
        self.assertTrue(refresh(self.config))
        self.assertEqual(f.inventory.query('accountB')['characters'][0]['snapshot_id'], other)
        f.export.write_text('AzerothOperatorExport = "invalid"')
        bad = subprocess.run([sys.executable,'-B','-m','tools.refresh_owned','--source',str(self.config)],
                             timeout=20, capture_output=True, text=True)
        self.assertEqual((bad.returncode,bad.stdout,bad.stderr.strip()), (1,'',ERROR))

    def test_unsafe_config_or_reader(self):
        f = self.f
        fake = f.root/'untrusted.exe'
        fake.write_bytes(b'not executable')
        self.config.write_text(json.dumps(dict(f.config, reader=str(fake))))
        with self.assertRaises(ValueError):
            refresh(self.config)
        self.config.write_text(json.dumps(f.config))
        os.link(self.config, f.root/'copy')
        with self.assertRaises(ValueError):
            refresh(self.config)


if __name__ == '__main__':
    unittest.main()
