import unittest
from unittest.mock import patch

from tools import spell_gear


class SpellGear(unittest.TestCase):
    def setUp(self):
        observed = dict(ITEM_MOD_INTELLECT_SHORT=7, ITEM_MOD_SPELL_POWER_SHORT=2,
                        ITEM_MOD_MANA_REGENERATION_SHORT=1, ITEM_MOD_MANA_SHORT=10)
        self.equipment = {'1': dict(item_id=1, native_stats=observed)}
        self.snapshot = dict(sections=dict(stats=dict(level=22), equipment=self.equipment))
        self.option = dict(item_id=2, future=False, unique=False, limit_category=0,
                           effects_unscored=False, displaced=[1])
        self.row = dict(slot=1, equipped=dict(item_id=1), choices=[self.option])
        self.view = dict(status='compared', target_level=22, slots=[self.row])
        self.views = dict(caster=dict(levels={'22': self.view}))
        self.stats = {'3': 5, '4': 99, '5': 7, '31': 3, '30': 5}
        self.item = dict(id=2, name='Hat', reqLvl=22, scalingOptions={'0': dict(stats=self.stats)})
        loader = patch.object(spell_gear.upgrade_finder, 'load', return_value=(dict(items=[self.item]), {}))
        self.loader = loader.start()
        self.addCleanup(loader.stop)

    def choices(self):
        return spell_gear.choices(self.snapshot, self.views)

    def test_signed_deltas_and_no_healing_power(self):
        self.assertEqual(self.choices(), [dict(slot=1, current='Item #1', options=[
            dict(id=2, slot=1, name='Hat', intellect=-2, mana=-35, power=5, mp5=2)])])
        self.stats.update({'3': 7, '5': 2, '31': 1, '30': 10})
        self.assertEqual(self.choices(), [])

    def test_saved_crafts_outside_shortlist_use_equipped_baseline(self):
        recipes=[dict(learned=True,output_item_id=2),dict(learned=False,output_item_id=4),
                 dict(learned=None,output_item_id=5),dict(learned=True,output_item_id=2)]
        with patch.object(spell_gear.upgrade_finder,'recipe_outputs',return_value=self.view) as find:
            self.assertEqual(spell_gear.crafted_choices(self.snapshot,recipes),self.choices())
            self.assertEqual(find.call_args.args[2],[2])
            self.item['reqLvl']=23
            self.assertEqual(spell_gear.crafted_choices(self.snapshot,recipes),[])

    def test_unknown_is_not_empty(self):
        self.equipment['1'].pop('native_stats')
        self.assertEqual(self.choices(), [])
        self.equipment.clear()
        self.assertEqual(self.choices(), [])
        self.row['equipped'] = dict(empty=True)
        self.assertEqual(self.choices()[0]['options'][0]['mana'], 80)

    def test_excludes_incompatible_choices(self):
        for key, value in dict(future=True, unique=True, limit_category=2,
                               effects_unscored=True, displaced=[1, 17]).items():
            with patch.dict(self.option, {key: value}):
                self.assertEqual(self.choices(), [])
        with patch.dict(self.item, reqLvl=23):
            self.assertEqual(self.choices(), [])
        for slot in (11, 12, 13, 14, 16, 17, 18):
            with patch.dict(self.row, slot=slot, equipped=dict(empty=True)), patch.dict(self.option, displaced=[slot]):
                self.assertEqual(self.choices(), [])

    def test_missing_or_stale_reference(self):
        with patch.dict(self.view, target_level=27):
            self.assertEqual(self.choices(), [])
        with patch.dict(self.equipment['1'], item_id=3):
            self.assertEqual(self.choices(), [])
        self.loader.side_effect = ValueError('changed')
        with self.assertRaises(ValueError):
            self.choices()
