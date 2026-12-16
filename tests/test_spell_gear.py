import json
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

    def test_trinket_use_excludes_healing_stacks_and_wrong_level(self):
        self.equipment['13']=dict(item_id=2)
        effect=dict(buffId=3,buffName='Test',effectDurationMs=15000,
                    scalingOptions={'0':dict(stats={'4':350,'5':50,'12':100})},
                    onUse=dict(categoryId=1141,categoryCooldownMs=15000,cooldownMs=90000))
        self.item.update(type=12,itemEffects=[effect])
        def read():
            return spell_gear.trinket_uses(self.snapshot,None)
        self.assertEqual(read()['effects']['2']['power'],50)
        self.assertTrue(read()['effects']['2']['piercing'])
        self.equipment['14']=dict(item_id=2)
        self.assertIsNone(read())
        self.equipment['13']['guid']='same'
        self.equipment['14']=dict(item_id=3,guid='same')
        self.assertIsNone(read())
        del self.equipment['14']
        self.item['reqLvl']=23
        self.assertIsNone(read())
        self.item['reqLvl']=22
        effect['stackProc']={}
        self.assertIsNone(read())
        del effect['stackProc']
        del effect['scalingOptions']['0']['stats']['5']
        self.assertIsNone(read())

    def reward(self,location):
        self.snapshot.update(client=dict(family='forever',variant='live',interface=16001),
                             character=dict(name='Fixture',realm='Test'),captured_at='now')
        self.snapshot['sections']['quests']={'8':dict(item_choices={'2':dict(item_id=2)})}
        item=dict(id=2,name='Reward',location='INVTYPE_'+location,level=22,
                  mana=0,intellect=5,power=10,damage=0,mp5=2)
        data=dict(quest=8,choices={'2':item},captured='now',client=self.snapshot['client'],
                  character=self.snapshot['character'])
        raw=b'AzerothOperatorRewardsData = "'+json.dumps(data).encode().hex().encode()+b'"'
        result=spell_gear.reward_choices(self.snapshot,raw)
        self.assertEqual(result['count'],1)
        return [g['options'][0] for g in result['groups']]

    def test_known_reward_restrictions_and_uncatalogued_choices(self):
        sections=self.snapshot['sections']
        sections['stats'].update({'class':'MAGE','faction':'Alliance'})
        catalogue,rules=self.loader.return_value
        rules['classes']={'8':dict(armor=[1]),'1':dict(armor=[1,2,3,4])}
        self.item.update(classAllowlist=[1],armorType=4)
        self.assertEqual(self.reward('HEAD'),[])
        self.item['armorType']=1
        self.assertEqual(self.reward('HEAD'),[])  # Class alone excludes it.
        self.item.update(classAllowlist=[8],factionRestriction=2)
        self.assertEqual(self.reward('HEAD'),[])
        self.item.update(factionRestriction=1,requiredProfession=4)
        self.assertEqual(self.reward('HEAD'),[])
        sections['professions']={'1':dict(skill_line=202)}
        self.assertEqual(self.reward('HEAD')[0]['power'],8)
        catalogue['items'].clear()
        self.assertEqual(self.reward('HEAD')[0]['power'],8)

    def test_reward_needs_both_class_and_worn_armour_support(self):
        sections=self.snapshot['sections']
        sections['stats']['class']='Warrior'
        catalogue,rules=self.loader.return_value
        rules['classes']={'8':dict(armor=[1]),'1':dict(armor=[1,2,3,4])}
        self.item['armorType']=4
        self.assertEqual(self.reward('HEAD'),[])
        catalogue['items'].append(dict(id=1,armorType=4))
        self.assertEqual(self.reward('HEAD')[0]['power'],8)
        sections['stats']['class']='Mage'
        self.assertEqual(self.reward('HEAD'),[])

    def test_both_ring_slots_use_their_own_baseline(self):
        self.equipment['11']=dict(item_id=10,equip_location='INVTYPE_FINGER',
                                  native_stats={'ITEM_MOD_INTELLECT_SHORT':8})
        self.equipment['12']=dict(item_id=11,equip_location='INVTYPE_FINGER',
                                  native_stats={'ITEM_MOD_SPELL_POWER_SHORT':6})
        rows=self.reward('FINGER')
        self.assertEqual([(r['slot'],r['replaces'],r['mana'],r['power'],r['choice']) for r in rows],
                         [(11,10,-45,10,2),(12,11,75,4,2)])
        del self.equipment['11']['native_stats']
        self.assertEqual(self.reward('FINGER'),rows[1:])
        self.equipment['11']['item_id']=2
        self.assertEqual(self.reward('FINGER'),[])

    def test_trinket_limit_category_and_empty_destination(self):
        self.equipment['13']=dict(item_id=10,native_stats={'ITEM_MOD_MANA_REGENERATION_SHORT':3})
        first,second=self.reward('TRINKET')
        self.assertEqual((first['mp5'],second['mp5'],second['replaces']),(-1,2,None))
        self.item['limitCategory']=17
        self.loader.return_value[0]['items'].append(dict(id=10,limitCategory=17))
        self.assertEqual(self.reward('TRINKET'),[dict(first,category=17)])
        self.item['reqLvl']=23
        self.assertEqual(self.reward('TRINKET'),[])
        self.assertEqual(self.reward('WEAPON'),[])

    def test_signed_deltas_and_no_healing_power(self):
        self.assertEqual(self.choices(), [dict(slot=1, current='Item #1', options=[
            dict(id=2, slot=1, name='Hat', intellect=-2, mana=-35, power=5, mp5=2)])])
        self.stats.update({'3': 7, '5': 2, '31': 1, '30': 10})
        self.assertEqual(self.choices(), [])

    def test_saved_crafts_outside_shortlist_use_equipped_baseline(self):
        recipes=[dict(learned=True,output_item_id=2),dict(learned=False,output_item_id=4),
                 dict(learned=None,output_item_id=5),dict(learned=True,output_item_id=2)]
        with patch.object(spell_gear.upgrade_finder,'caster_candidates',return_value=self.view) as find:
            self.assertEqual(spell_gear.crafted_choices(self.snapshot,recipes),self.choices())
            self.assertEqual(find.call_args.args[2],[2])
            self.item['reqLvl']=23
            self.assertEqual(spell_gear.crafted_choices(self.snapshot,recipes),[])

    def test_armoury_union_keeps_neutral_swaps_out_of_combination_search(self):
        catalogue, _ = self.loader.return_value
        neutral = dict(self.item, id=3, scalingOptions={'0':dict(stats={'3':7,'5':2,'31':1,'30':10})})
        neutral['sources']=[{'drop':{}}]*3+[{'quest':{'id':52}}]
        catalogue['items'].extend([neutral,dict(self.item,id=4),dict(self.item,id=5)])
        row = dict(self.row, equipped=dict(item_id=1,score=500), choices=[
            self.option,dict(self.option,item_id=3),dict(self.option,item_id=4,effects_unscored=True)])
        self.views['balanced']=dict(levels={'22':dict(self.view,slots=[row])})
        stale=dict(row,equipped=dict(item_id=99),choices=[dict(self.option,item_id=5)])
        self.views['melee']=dict(levels={'22':dict(self.view,slots=[stale])})
        armoury=[]
        caster=spell_gear.choices(self.snapshot,self.views,armoury=armoury)
        self.assertEqual([x['id'] for x in caster[0]['options']],[2])
        self.assertEqual([x['id'] for x in armoury[0]['options']],[2,3])
        self.assertEqual(armoury[0]['options'][1]['mana'],0)
        self.assertEqual(armoury[0]['options'][1]['questIds'],[52])

    def test_held_reward_quests_include_skipped_bags_and_equipped_items(self):
        catalogue,_=self.loader.return_value
        catalogue['items'].extend([dict(id=1,sources=[{'quest':{'id':12}}]),
                                   dict(id=5,sources=[{'drop':{}}]*3+[{'quest':{'id':8802}}])])
        self.snapshot['sections']['bags']={'0':{'3':dict(item_id=5)}}
        held=set()
        spell_gear.choices(self.snapshot,self.views,held_quests=held)
        self.assertEqual(held,{12,8802})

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
