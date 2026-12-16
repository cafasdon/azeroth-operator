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
    [201] = { 11, 8, 75, 100, 110, { 14 }, { 2 }, 3 },
    [202] = { 14, 7, 45, 60, 80, { 15 }, { 1 } },
    [203] = { 12, 3, 1, 0, 0, { 16 }, { 1 } },
    [204] = { 12, 3, 1, 0, 0, { 17 }, { 2 } },
    [205] = { 13, 3, 1, 0, 0, { 16 }, { 1 }, "1-2" },
    [206] = { 18, 3, 1, 0, 0, { 19 }, { 1 } },
    [207] = { 19, 3, 1, 0, 0, { 18 }, { 1 } },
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
            self.assertEqual(atlas.plan(DATA + b' ', {}, {}, None), ([], []))

    def test_nested_components_unique_output_fixed_yield_only(self):
        view = dict(slots=[dict(choices=[item(101, 22), item(102, 23, 8)])])
        snapshot = dict(sections=dict(bags={'0': {'1': dict(item_id=14, count=9)}}))
        world = SimpleNamespace(records={('item', 11): ({'fields': {'name': 'Bolt'}},)})
        gear, components = atlas.plan(DATA, view, snapshot, world)
        self.assertEqual([r['id'] for r in gear], [101, 102])
        bolt, ingot = components
        self.assertEqual(bolt, dict(id=201, output_item_id=11, name='Bolt', profession=11,
                                    rank=75, yield_min=3, materials=[
                                        dict(id=14, name='Item #14', need=2, have=9)]))
        self.assertEqual(ingot, dict(id=202, output_item_id=14, name='Item #14', profession=9,
                                     rank=45, yield_min=1, materials=[
                                         dict(id=15, name='Item #15', need=1, have=0)]))

    def test_saved_gear_only_deduplicates_cycles_and_skips_invalid_producers(self):
        saved = [dict(learned=True, output_item_id=99, materials=[
            dict(id=i) for i in (18, 18, 24, 25, 26)])]
        gear, components = atlas.plan(DATA, {}, dict(sections={}), None, saved)
        self.assertFalse(gear)
        self.assertEqual([c['output_item_id'] for c in components], [18, 19])
        self.assertIsNone(components[0]['materials'][0]['have'])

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
