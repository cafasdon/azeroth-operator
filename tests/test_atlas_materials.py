import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tools import atlas_materials as atlas


DATA = b"""PROFESSION_DATA.CLASSIC = {
    [101] = { 22, 8, 125, 150, 180, { 11, 12 }, { 2, 4 } },
    -- Forever Classic
    [102] = { 23, 3, 110, 0, 0, { 13 }, { 3 } },
    [103] = { 24, 8, 110, 0, 0, { 11, 12 }, { 3 } },
    [104] = { 25, 8, 110, 0, 0, { 12 }, { 3 } },
    [104] = { 25, 8, 110, 0, 0, { 13 }, { 4 } },
}
PROFESSION_DATA.BCC = {
    [105] = { 26, 8, 110, 0, 0, { 12 }, { 1 } },
}
"""


def item(spell, output, job=11):
    return dict(item_id=output, name='Gear', sources=[
        dict(kind='crafted', detail=dict(spellId=spell, profession=job))])


class AtlasMaterials(unittest.TestCase):
    def setUp(self):
        pin = patch.object(atlas, 'SHA', atlas.digest(DATA))
        pin.start()
        self.addCleanup(pin.stop)

    def test_missing_and_drifted_file(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]) as folder:
            addons = Path(folder)
            path = addons/'AtlasLootClassic/Data/Profession.lua'
            self.assertEqual(atlas.reference(addons), b'')
            path.parent.mkdir(parents=True)
            path.write_bytes(DATA)
            self.assertEqual(atlas.reference(addons), DATA)
            path.write_bytes(DATA + b' ')
            self.assertEqual(atlas.reference(addons), b'')
            self.assertEqual(atlas.recipes(DATA + b' ', {}, {}, None), [])

    def test_exact_spell_output_profession_and_classic_only(self):
        choices = [item(100, 22), item(101, 23), item(101, 22, 8),
                   item(103, 24), item(104, 25), item(105, 26)]
        view = dict(slots=[dict(choices=choices)])
        self.assertEqual(atlas.recipes(DATA, view, dict(sections={}), None), [])
        choices.extend([item(102, 23, 8)] * 2)
        row, = atlas.recipes(DATA, view, dict(sections={}), None)
        self.assertEqual(row, dict(id=102, output_item_id=23, name='Gear', profession=8, rank=110,
                                   materials=[dict(id=13, name='Item #13', need=3, have=None)]))

    def test_live_bag_stacks_only_and_reference_name(self):
        view = dict(slots=[dict(choices=[item(101, 22)])])
        world = SimpleNamespace(records={('item', 11): ({'fields': {'name': 'Silk'}},)})
        snapshot = dict(sections=dict(bags={'0': {'2': dict(item_id=11, count=5)},
                                           '2': {'1': dict(item_id=11, count=3)}},
                                      character_bank={'1': {'3': dict(item_id=12, count=10)}}))
        row, = atlas.recipes(DATA, view, snapshot, world)
        self.assertEqual(row['materials'], [dict(id=11, name='Silk', need=2, have=8),
                                            dict(id=12, name='Item #12', need=4, have=0)])
