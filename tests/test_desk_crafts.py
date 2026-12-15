import json
import unittest
from copy import deepcopy

from tools.desk_crafts import guide
from tools.forever_world import World


class DeskCraftsTest(unittest.TestCase):
    def setUp(self):
        self.world = World.__new__(World)
        self.world.records = {
            ('item', 1): ({'fields': {'name': 'Thread', 'vendors': {'1': 9},
                                      'npcDrops': {'1': 8, '2': 109}}}, '', ''),
            ('item', 3): ({'fields': {'name': 'Jacket'}}, '', ''),
            ('npc', 8): ({'fields': {'name': 'Imp'}}, '', ''),
            ('npc', 9): ({'fields': {'name': 'Tailor'}}, '', ''),
        }
        self.row = dict(status='fixed_items', reagents={'1': 2, '2': 3},
                        reported_craftable_count=4, output_item_id=3)
        self.view = dict(profession_id=10, entries={'11': dict(name='Coat', can_skill_up=True,
                                                             skill_ups_reported=2, learned=True)})
        self.mat = dict(profession_id=10, entries={'11': self.row})
        self.sections = dict(
            profession_recipe_view=self.view, profession_recipe_materials=self.mat,
            bags={'0': {'1': dict(item_id=1, count=4, guid='private')},
                  '1': {'1': dict(item_id=1, count=3), '2': dict(item_id=2, count=6)}},
            character_bank={'7': {'1': dict(item_id=1, count=50)}})

    def run_guide(self):
        return guide({'sections': self.sections}, self.world)

    def test_vendor_faction_before_limit(self):
        self.world.records['item',1][0]['fields']['vendors'] = {str(i):9 for i in range(1,36)}
        self.world.records['item',1][0]['fields']['vendors']['36'] = 10
        self.world.records['npc',10] = ({'fields':dict(name='Neutral',friendlyToFaction='AH')},'','')
        for faction,opposite in [('Horde','A'),('Alliance','H')]:
            self.sections['stats'] = dict(faction=faction)
            self.world.records['npc',9][0]['fields']['friendlyToFaction'] = opposite
            self.assertEqual(self.run_guide()['recipes'][0]['materials'][0]['sources'],
                             ['Buy from · Neutral','Loot from · Imp'])

    def test_stock_and_sources(self):
        before = deepcopy(self.sections)
        result = self.run_guide()
        self.assertEqual(self.sections, before)
        self.assertNotIn('private', json.dumps(result))
        recipe, = result['recipes']
        self.assertTrue(recipe['ready'])
        self.assertEqual(recipe['crafts_from_bags'], 2)
        self.assertEqual(recipe['reported_craftable_count'], 4)
        self.assertEqual(recipe['skill_ups_reported'], 2)
        self.assertEqual(recipe['materials'][0]['sources'], ['Buy from · Tailor', 'Loot from · Imp'])
        self.assertEqual(recipe['materials'][1]['name'], 'Item #2')
        self.assertEqual(result['uses'][0], dict(id=1, name='Thread', have=7, recipes=['Coat']))

    def test_unknown_is_not_zero(self):
        del self.sections['bags']
        recipe, = self.run_guide()['recipes']
        self.assertIsNone(recipe['ready'])
        self.assertIsNone(recipe['materials'][0]['have'])
        self.assertIsNone(recipe['materials'][0]['missing'])
        self.assertIsNone(recipe['crafts_from_bags'])
        self.sections['bags'] = {}
        recipe, = self.run_guide()['recipes']
        self.assertIs(recipe['ready'], False)
        self.assertEqual(recipe['materials'][0]['missing'], 2)
        self.assertEqual(recipe['crafts_from_bags'], 0)

    def test_restrictions_and_charges(self):
        self.row['reported_craftable_count'] = 0
        self.assertIs(self.run_guide()['recipes'][0]['ready'], False)
        del self.row['reported_craftable_count']
        self.assertIsNone(self.run_guide()['recipes'][0]['ready'])
        self.row.update(reported_craftable_count=1, cooldown={'remaining_seconds': 10})
        self.assertIs(self.run_guide()['recipes'][0]['ready'], False)
        self.row['cooldown'].update(charges=1, max_charges=2)
        self.assertTrue(self.run_guide()['recipes'][0]['ready'])

    def test_profession_mismatch_and_partial_data(self):
        self.view['profession_id'] = 20
        recipe, = self.run_guide()['recipes']
        self.assertEqual(recipe['name'], 'Jacket')
        self.assertIsNone(recipe['can_skill_up'])
        self.view['profession_id'] = 10
        self.view['entries']['11']['learned'] = False
        self.mat['entries']['12'] = {'status': 'unsupported_required_slots'}
        self.assertEqual(self.run_guide()['recipes'], [])
        self.assertEqual(guide({'sections': {}}, self.world)['status'], 'no_schematics')

    def test_prioritises_ready_skill_up_and_bounds_whole_recipes(self):
        self.mat['entries'].update({str(i): self.row for i in range(100, 300)})
        self.mat['entries']['99'] = dict(self.row, reagents={'3': 2})
        result = self.run_guide()
        self.assertEqual(result['recipes'][0]['name'], 'Coat')
        self.assertTrue(result['truncated'])
        self.assertEqual(len(result['recipes']), 48)
        self.assertTrue(all(len(r['materials']) == 2 for r in result['recipes']))
        self.assertEqual(len(result['uses'][0]['recipes']), 12)
