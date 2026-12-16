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
            dict(id=2, slot=1, name='Hat', questIds=[], intellect=-2, mana=-35, power=5, mp5=2)])])
        self.item['sources'] = [{'quest': {'id': 7782}}, {'quest': {'id': 99}}]
        self.assertEqual(spell_gear.choices(self.snapshot, self.views, completed={99})[0]['options'][0]['questIds'], [7782])
        self.item.pop('sources')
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
        for key, value in dict(future=True, limit_category=2,
                               effects_unscored=True, displaced=[1, 17]).items():
            with patch.dict(self.option, {key: value}):
                self.assertEqual(self.choices(), [])
        with patch.dict(self.option, unique=True), patch.dict(self.row['equipped'], unique=True):
            self.assertEqual(len(self.choices()), 1)
        with patch.dict(self.row['equipped'], limit_category=2):
            self.assertEqual(self.choices(), [])
        with patch.dict(self.item, reqLvl=23):
            self.assertEqual(self.choices(), [])
        for slot in (11, 12, 13, 14, 16, 17, 18):
            with patch.dict(self.row, slot=slot, equipped=dict(empty=True)), patch.dict(self.option, displaced=[slot]):
                self.assertEqual(self.choices(), [])

    def test_equipped_unmodelled_effects_and_sets_block_recommendations(self):
        from types import SimpleNamespace
        catalogue, _ = self.loader.return_value
        worn_set = dict(id=1, setId=10, scalingOptions={'0': dict(stats={'3': 2})})
        catalogue['items'].append(worn_set)
        self.assertEqual(self.choices(), [])
        worn_set.pop('setId')
        worn_set['itemEffects'] = [{'proc': 1}]
        self.assertEqual(self.choices(), [])
        catalogue['items'].remove(worn_set)
        with patch.dict(self.row['equipped'], effects_unscored=True):
            self.assertEqual(self.choices(), [])

        effect = dict(buffId=3, buffName='Use', effectDurationMs=15000,
                      scalingOptions={'0': dict(stats={'5': 50})},
                      onUse=dict(categoryId=1141, categoryCooldownMs=15000, cooldownMs=90000))
        catalogue['items'] = [
            dict(id=10, type=11, setId=5, scalingOptions={'0': dict(stats={})}),
            dict(id=20, type=12, itemEffects=[{'proc': 1}], scalingOptions={'0': dict(stats={})}),
            dict(id=21, name='Modelled Use', type=12, reqLvl=22, scalingOptions={'0': dict(stats={})}, itemEffects=[effect]),
            dict(id=30, name='Ring', type=11, reqLvl=22, sources=[{'drop': {}}], scalingOptions={'0': dict(stats={'3': 6})}),
            dict(id=31, name='Charm', type=12, reqLvl=22, sources=[{'drop': {}}], scalingOptions={'0': dict(stats={'5': 12})}),
        ]
        snap = dict(sections=dict(stats=dict(level=22), equipment={
            '11': dict(item_id=10, native_stats={}),
            '13': dict(item_id=20, native_stats={}),
            '14': dict(item_id=21, native_stats={}),
        }))
        fake_view = dict(slots=[
            dict(slot=11, choices=[dict(item_id=30, name='Ring', level=22, sources=[], limit_category=0)]),
            dict(slot=12, choices=[dict(item_id=30, name='Ring', level=22, sources=[], limit_category=0)]),
            dict(slot=13, choices=[dict(item_id=31, name='Charm', level=22, sources=[], limit_category=0)]),
            dict(slot=14, choices=[dict(item_id=31, name='Charm', level=22, sources=[], limit_category=0)]),
        ])
        with patch.object(spell_gear.upgrade_finder, 'caster_candidates', return_value=fake_view):
            groups, uses = spell_gear.jewellery(snap, None)
        self.assertEqual([g['slot'] for g in groups], [12, 14])
        self.assertIn('21', uses['effects'])

        catalogue['items'] = [
            dict(id=1, setId=77, scalingOptions={'0': dict(stats={'3': 2})}),
            dict(id=2, name='Quest Hat', reqLvl=20, type=1, armorType=1,
                 sources=[{'quest': {'id': 90}}], scalingOptions={'0': dict(stats={'3': 8})}),
        ]
        world = SimpleNamespace(records={
            ('quest', 90): ({'fields': dict(name='Trial', requiredRaces=4294967373, requiredLevel=16, questLevel=20)},),
            ('item', 2): ({'fields': dict(name='Quest Hat', requiredLevel=20, questRewards={'1': 90})},),
        })
        qsnap = dict(sections=dict(stats={'class': 'MAGE', 'level': 22, 'faction': 'Alliance', 'race': 'Gnome'},
                                   equipment={'1': dict(item_id=1, native_stats={'ITEM_MOD_INTELLECT_SHORT': 2})}))
        qview = dict(slots=[dict(slot=1, choices=[dict(item_id=2, name='Quest Hat', level=20, limit_category=0,
                                                       sources=[dict(kind='quest', detail=dict(id=90, name='Trial'))])])])
        with patch.object(spell_gear.upgrade_finder, '_rank', return_value=qview):
            self.assertEqual(spell_gear.quest_previews(qsnap, world), [])
            qsnap['sections']['equipment'].clear()
            self.assertEqual(len(spell_gear.quest_previews(qsnap, world)), 1)

        bsnap = dict(sections=dict(stats=dict(level=22),
                                   equipment={'1': dict(item_id=1, native_stats={'ITEM_MOD_INTELLECT_SHORT': 1})},
                                   bags={'0': {'1': dict(item_id=2, required_level=22, equip_location='INVTYPE_HEAD',
                                                         count=1, native_stats={'ITEM_MOD_INTELLECT_SHORT': 5})}}))
        bview = dict(slots=[dict(slot=1, equipped=dict(item_id=1, effects_unscored=True, unique=False, limit_category=0),
                                 choices=[dict(item_id=2, name='Hat', unique=False, limit_category=0, effects_unscored=False)])])
        with patch.object(spell_gear.upgrade_finder, 'find', return_value=bview):
            res = spell_gear.bag_choices(bsnap, spell_gear.locations(bsnap)[0])
        self.assertEqual(res['options'], [])
        self.assertEqual(res['excluded'][0]['reason'], 'unique, limited or special effect')
        tsnap = dict(sections=dict(stats=dict(level=22),
                                   equipment={'13': dict(item_id=21, native_stats={})},
                                   bags={'0': {'1': dict(item_id=22, required_level=22, equip_location='INVTYPE_TRINKET',
                                                         count=1, native_stats={'ITEM_MOD_SPELL_POWER_SHORT': 5})}}))
        tview = dict(slots=[dict(slot=13, equipped=dict(item_id=21, effects_unscored=True, unique=False, limit_category=0),
                                 choices=[dict(item_id=22, name='Charm', unique=False, limit_category=0, effects_unscored=False)])])
        with patch.object(spell_gear.upgrade_finder, 'find', return_value=tview):
            self.assertEqual(spell_gear.bag_choices(tsnap, spell_gear.locations(tsnap)[0])['options'], [])
            allowed = spell_gear.bag_choices(tsnap, spell_gear.locations(tsnap)[0],
                                             uses=dict(worn={'13': 21}, effects={'21': dict(power=50)}))
        self.assertEqual([o['id'] for o in allowed['options']], [22])

    def test_reward_choices_filters_effects_sets_and_rejects_json_constants(self):
        self.item['itemEffects'] = [{'proc': 1}]
        self.assertEqual(self.reward('HEAD'), [])
        effect = dict(buffId=3, buffName='Use', effectDurationMs=15000,
                      scalingOptions={'0': dict(stats={'5': 50})},
                      onUse=dict(categoryId=1141, categoryCooldownMs=15000, cooldownMs=90000))
        self.item.update(type=12, itemEffects=[effect])
        self.assertEqual([r['slot'] for r in self.reward('TRINKET')], [13, 14])
        self.item.pop('type')
        del self.item['itemEffects']
        self.item['setId'] = 12
        self.assertEqual(self.reward('HEAD'), [])
        del self.item['setId']
        self.loader.return_value[0]['items'].append(dict(id=1, setId=12))
        self.assertEqual(self.reward('HEAD'), [])
        self.loader.return_value[0]['items'].pop()
        bsnap = dict(sections=dict(stats=dict(level=22),
                                   equipment={'1': dict(item_id=1, native_stats={'ITEM_MOD_INTELLECT_SHORT': 1})},
                                   bags={'0': {'1': dict(item_id=2, required_level=22, equip_location='INVTYPE_HEAD',
                                                         count=1, native_stats={'ITEM_MOD_INTELLECT_SHORT': 5})}}))
        bview = dict(slots=[dict(slot=1, equipped=dict(item_id=1, effects_unscored=False, unique=True, limit_category=0),
                                 choices=[dict(item_id=2, name='Unique Hat', unique=True, limit_category=0, effects_unscored=False)])])
        with patch.object(spell_gear.upgrade_finder, 'find', return_value=bview):
            res = spell_gear.bag_choices(bsnap, spell_gear.locations(bsnap)[0])
        self.assertEqual([o['id'] for o in res['options']], [2])
        self.snapshot.update(client=dict(family='forever', variant='live', interface=16001),
                             character=dict(name='Fixture', realm='Test'), captured_at='now')
        self.snapshot['sections']['quests'] = {'8': dict(item_choices={'2': dict(item_id=2)})}
        payload = ('{"quest":8,"captured":"now","character":{"name":"Fixture","realm":"Test"},'
                   '"client":{"family":"forever","variant":"live","interface":16001},'
                   '"choices":{"2":{"id":2,"name":"R","level":22,"location":"INVTYPE_HEAD",'
                   '"mana":0,"intellect":5,"power":NaN,"damage":0,"mp5":0}}}')
        raw = b'AzerothOperatorRewardsData = "' + payload.encode().hex().encode() + b'"'
        self.assertIsNone(spell_gear.reward_choices(self.snapshot, raw))

    def test_crafted_choices_includes_learned_jewellery(self):
        catalogue, _ = self.loader.return_value
        catalogue['items'].append(dict(id=20, name='Arcane Band', reqLvl=22, type=11, unique=True,
                                       limitCategory=5, scalingOptions={'0': dict(stats={'3': 5, '5': 10})}))
        self.equipment['11'] = dict(item_id=10, native_stats={'ITEM_MOD_INTELLECT_SHORT': 2})
        opt = lambda s: dict(item_id=20, future=False, unique=True, limit_category=5,
                             effects_unscored=False, displaced=[s])
        view = dict(status='compared', target_level=22, slots=[
            dict(slot=11, equipped=dict(item_id=10), choices=[opt(11)]),
            dict(slot=12, equipped=dict(empty=True), choices=[opt(12)]),
        ])
        recipes = [dict(learned=True, output_item_id=20)]
        with patch.object(spell_gear.upgrade_finder, 'caster_candidates', return_value=view):
            result = spell_gear.crafted_choices(self.snapshot, recipes)
        self.assertEqual([g['slot'] for g in result], [11, 12])
        self.assertEqual(result[0]['options'][0], dict(
            id=20, slot=11, name='Arcane Band', questIds=[], intellect=3, mana=45, power=10, mp5=0,
            category=5, replaces=10))
        self.assertEqual(result[1]['options'][0]['replaces'], None)
        self.equipment['11']['item_id'] = 20
        with patch.object(spell_gear.upgrade_finder, 'caster_candidates', return_value=view):
            self.assertEqual(spell_gear.crafted_choices(self.snapshot, recipes), [])

    def test_missing_or_stale_reference(self):
        with patch.dict(self.view, target_level=27):
            self.assertEqual(self.choices(), [])
        with patch.dict(self.equipment['1'], item_id=3):
            self.assertEqual(self.choices(), [])
        self.loader.side_effect = ValueError('changed')
        with self.assertRaises(ValueError):
            self.choices()
