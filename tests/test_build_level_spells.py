"""Check the bundled ranks even when the private reference archive is absent."""
import json
from pathlib import Path
import unittest

from tools import build_level_spells as builder

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'local-data/forever/reference.zip'
BUNDLE = ROOT / 'clients/forever/level-spells.json'


class LevelSpellsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = BUNDLE.read_bytes()
        cls.data = json.loads(cls.raw)
        cls.classes = cls.data['classes']

    @unittest.skipUnless(SOURCE.is_file(), 'local Forever source ZIP unavailable')
    def test_pinned_regeneration(self):
        self.assertEqual(builder.build(SOURCE), self.raw)

    def test_checksum_before_archive_parsing(self):
        with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
            builder.build(BUNDLE)

    def test_coverage(self):
        self.assertEqual(self.raw, (json.dumps(self.data, sort_keys=True, separators=(',', ':')) + '\n').encode('ascii'))
        self.assertEqual(self.data['revision'], builder.REVISION)
        self.assertEqual({name: len(rows) for name, rows in self.classes.items()},
                         dict(druid=30, mage=45, priest=33, shaman=27, warlock=31))
        ids = set()
        for cls, rows in self.classes.items():
            ranks = {}
            for spell_id, row in rows.items():
                self.assertEqual(str(int(spell_id)), spell_id)
                self.assertNotIn(spell_id, ids)
                ids.add(spell_id)
                ranks.setdefault(row['name'], []).append(row['rank'])
                self.assertGreater(row['cost'], 0)
                self.assertEqual(row['gcd'], 1500)
                self.assertTrue(row['direct'] or row['dot'])
                self.assertEqual(bool(row['dot']), row['period'] > 0)
                if row['dot']:
                    self.assertGreater(row['duration'], 0)
                    self.assertEqual(row['duration'] % row['period'], 0)
            self.assertEqual({name.replace(' ', '').replace(':', '') for name in ranks},
                             set(builder.LADDERS[cls]))
            for series in ranks.values():
                self.assertEqual(sorted(series), list(range(1, len(series) + 1)))

    def test_rank_four_bolt(self):
        self.assertEqual(self.classes['shaman']['915'], dict(
            name='Lightning Bolt', rank=4, level=20, cost=60, cast=2500, gcd=1500,
            cd=0, category=0, shared=0, speed=20, range=30, duration=0,
            direct=dict(base=73, ppl=0.5, start=20, cap=25, coef=0.7139999866485596),
            dot=None, period=0, school=8))

    def test_shared_shocks(self):
        rows = self.classes['shaman']
        for spell_id in ('8042', '8050', '8056'):
            row = rows[spell_id]
            self.assertEqual((row['category'], row['shared'], row['cd'], row['cast']),
                             (19, 6000, 0, 0))
            self.assertIsNotNone(row['direct'])
            self.assertEqual(row['dot'] is not None, spell_id == '8050')
        self.assertEqual(rows['8050']['dot']['base'], 7)
        self.assertEqual(rows['8050']['duration'] // rows['8050']['period'], 4)

    def test_tick_and_hit_order(self):
        pain = self.classes['priest']['589']
        self.assertIsNone(pain['direct'])
        self.assertEqual((pain['duration'], pain['period'], pain['dot']['base']), (18000, 3000, 5))
        immolate = self.classes['warlock']['348']
        self.assertEqual((immolate['direct']['base'], immolate['dot']['base']), (8, 3))
        for spell_id, expected in [('133', (1, 1500, 4000)), ('25306', (12, 3500, 8000))]:
            row = self.classes['mage'][spell_id]
            self.assertEqual((row['rank'], row['cast'], row['duration']), expected)
