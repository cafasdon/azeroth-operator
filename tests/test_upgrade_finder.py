import unittest
from pathlib import Path
from tools import upgrade_finder as u

PATH=Path(__file__).resolve().parents[1]/'local-data/forever/catalogue.json'
SCENARIO=dict(duration_seconds=60,attack_power=0,miss_percent=5,crit_percent=5,mitigation_percent=0,trials=32,seed=42)


class FinderTests(unittest.TestCase):
    @unittest.skipUnless(PATH.exists(), 'Needs the pinned Forever catalogue')
    def test_quest_preview_uses_matching_guide_levels_without_changing_normal_finder(self):
        from types import SimpleNamespace
        from tools.spell_gear import quest_previews
        stats={'class':'MAGE','level':22,'faction':'Alliance','race':'Gnome'}
        snapshot=dict(sections=dict(stats=stats,equipment={}))
        item=dict(name='Seal of Wrynn',requiredLevel=0,questRewards={'1':396})
        quest=dict(name='An Audience with the King',requiredRaces=4294967373,requiredLevel=16,questLevel=31)
        world=SimpleNamespace(records={('quest',396):({'fields':quest},),
                                       ('item',2933):({'fields':item},)})
        def run(**kw):
            return [x for g in quest_previews(snapshot,world,**kw) for x in g['options']]
        self.assertEqual([(x['slot'],x['mana']) for x in run()],[(11,60),(12,60)])
        self.assertEqual(u.find(snapshot,PATH,dict(item_ids=[2933]),u.PRESETS['caster'])
                         ['unmatched_items'],{'2933':'unknown_level'})
        self.assertFalse(run(completed={396}))
        self.assertFalse(run(captured={'id':396}))
        for k,v in [('requiredSkill',{'1':197,'2':230}),('requiredMaxRep',{'1':529}),('requiredMinRep',{}),
                    ('exclusiveTo',{'1':10}),('requiredClasses',16)]:
            quest[k]=v
            self.assertFalse(run())
            del quest[k]
        for k,v in [('name','Other'),('requiredLevel',23),('questRewards',{'1':999})]:
            orig=item[k]
            item[k]=v
            self.assertFalse(run())
            item[k]=orig
        saved=dict(title=quest['name'],item_choices={},item_rewards={})
        snapshot['sections']['quests']={'396':saved}
        self.assertFalse(run())
        saved['item_rewards']['1']={'item_id':2933}
        self.assertEqual(len(run()),2)
        snapshot['sections']['bags']={'0':{'1':dict(item_id=2933,count=1)}}
        self.assertFalse(run())

    @unittest.skipUnless(PATH.exists(), 'Needs the pinned Forever catalogue')
    def test_spent_reward_is_not_a_new_upgrade_but_owned_copy_remains(self):
        snapshot=dict(sections=dict(stats={'class':'MAGE','level':60,'faction':'Alliance'},equipment={}))
        def missing(done):
            return u.find(snapshot,PATH,dict(item_ids=[6789]),u.PRESETS['caster'],
                          completed=done)['unmatched_items']
        self.assertFalse(missing(set()))
        self.assertEqual(missing({1381}),{'6789':'source'})
        snapshot['sections']['bags']={'0':{'1':dict(item_id=6789)}}
        self.assertFalse(missing({1381}))

    @unittest.skipUnless(PATH.exists(), 'Needs the pinned Forever catalogue')
    def test_desktop_keeps_later_dungeon_sources_without_expanding_public_response(self):
        snapshot=dict(sections=dict(stats={'class':'DRUID','level':60,'faction':'Alliance'},
                                    equipment={'1':dict(item_id=252514,native_stats={})}))
        def sources(**kwargs):
            view=u.find(snapshot,PATH,dict(item_ids=[252514]),u.PRESETS['caster'],**kwargs)
            return view['slots'][0]['choices'][0]['sources']
        full=sources(full_sources=True)
        self.assertEqual(sources(),full[:3])
        self.assertEqual([s['detail']['zoneId'] for s in full if s['kind']=='drop'],[717,491,719,721])

    @unittest.skipUnless(PATH.exists(), 'Needs the pinned Forever catalogue')
    def test_jewellery_sources_slots_and_trinket_power(self):
        from tools.spell_gear import jewellery
        slots={'11':dict(item_id=1319,native_stats={'ITEM_MOD_INTELLECT_SHORT':2})}
        snapshot=dict(sections=dict(stats={'class':'MAGE','level':22,'faction':'Alliance'},equipment=slots))
        groups,uses=jewellery(snapshot,None)
        self.assertIsNone(uses)
        rings=[x for g in groups for x in g['options'] if x['id']==1156]
        self.assertEqual([(x['slot'],x['mana'],x['replaces']) for x in rings],[(11,60,1319),(12,90,None)])
        self.assertEqual(rings[0]['sources'][0]['npc'],'Gilnid')
        slots['11']['item_id']=1156
        snapshot['sections']['stats']['level']=60
        groups,uses=jewellery(snapshot,None)
        self.assertEqual(uses['effects']['18820']['power'],175)
        self.assertFalse(any(x['id']==1156 for g in groups for x in g['options']))
        self.assertEqual([g['slot'] for g in groups if any(x['id']==18820 for x in g['options'])],[13,14])

    def setUp(self):
        self.s=dict(sections=dict(stats={'level':22,'class':'SHAMAN','faction':'Alliance'},equipment={
            '10':dict(item_id=4253,native_stats={'ITEM_MOD_AGILITY_SHORT':6}),
            '8':dict(item_id=3057,native_stats={'ITEM_MOD_STRENGTH_SHORT':4,'RESISTANCE0_NAME':58}),
            '16':dict(item_id=13016,native_stats={u.DPS:21.71875},equip_location='INVTYPE_2HWEAPON')}))

    def find(self,**kwargs):
        return u.find(self.s,PATH,kwargs,u.PRESETS['balanced'])

    def test_replay_filters_before_candidate_limit(self):
        snapshot=dict(sections=dict(stats={'class':'WARRIOR','level':20,'faction':'Alliance'},
                                    equipment={'16':dict(item_id=2140,native_stats={},equip_location='INVTYPE_WEAPON')}))
        view=u.find(snapshot,PATH,dict(slot=16,scenario=SCENARIO),u.PRESETS['melee'],replay_pool=True)
        sim=view['simulation']
        self.assertTrue(all(r['two_hand'] for r in sim['results'][1:]))
        self.assertTrue(sim['matched_weapons'])
        self.assertTrue(all(not r['two_hand'] for r in sim['matched_weapons']))

    def test_exact_compare_filter_and_acquisition(self):
        r=self.find(slot=8,item_ids=[252439,10402,6459,99999999])
        self.assertEqual(r['unmatched_items'],{'6459':'unconfirmed_armour','99999999':'not_in_catalogue'})
        boots,runners=r['slots'][0]['choices']
        self.assertEqual(boots['delta'],103)
        self.assertEqual(boots['sources'][0]['detail']['spellId'],1255121)
        self.assertEqual(runners['sources'][0]['zone'],'The Deadmines')
        self.assertEqual(self.find(source='drop',slot=8,item_ids=[252439])['unmatched_items']['252439'],'source')

    def test_opposite_faction_vendor_is_not_reintroduced_by_pvp_tag(self):
        self.s['sections']['stats']['faction']='Horde'
        self.assertEqual(self.find(item_ids=[20444])['unmatched_items']['20444'],'source')

    def test_level_preview_and_missing(self):
        self.s['sections']['stats']['level']=16
        self.assertEqual(self.find(slot=8,item_ids=[252439])['unmatched_items']['252439'],'above_target')
        del self.s['sections']['equipment']['8']['native_stats']
        c=self.find(target_level=17,slot=8,item_ids=[252439])['slots'][0]['choices'][0]
        self.assertTrue(c['future'])
        self.assertIsNone(c['delta'])
        with self.assertRaises(ValueError): self.find(target_level=15)
        with self.assertRaises(ValueError): self.find(scenario=SCENARIO,slot=8)
        with self.assertRaises(ValueError): self.find(scenario=dict(SCENARIO,miss_percent=100),item_ids=[13016])

    def test_physical_scenario_uses_actual_baseline_and_excludes_outlier(self):
        r=self.find(slot=16,item_ids=[872,3191,279480],scenario=SCENARIO)
        self.assertEqual(r['unmatched_items']['279480'],'outside_level_band')
        self.assertEqual(r['simulation']['baseline_item_id'],13016)
        self.assertEqual({v['item_id'] for v in r['simulation']['results']},{13016,872,3191})
        self.assertAlmostEqual(r['simulation']['results'][0]['expected_dps'],19*69.5/60)
        self.assertFalse(r['source_availability_verified'])

    def test_weapon_projection_matches_damage_range(self):
        self.s['sections']['stats'].update({'level':60,'class':'MAGE'})
        self.s['sections']['equipment']['16']=dict(item_id=21126,native_stats={u.DPS:66.38889})
        opts=dict(slot=16,item_ids=[22589],scenario=dict(SCENARIO,duration_seconds=261))
        result=u.find(self.s,PATH,opts,{u.DPS:1})
        row=result['slots'][0]['choices'][0]
        self.assertAlmostEqual(row['score'],result['simulation']['results'][1]['expected_dps'],places=5)
        self.assertLess(row['delta'],0)
        self.assertEqual(u.find(self.s,PATH,opts,{'ITEM_MOD_SPELL_POWER_SHORT':1})['status'],'unavailable')

    @unittest.skipUnless(PATH.exists(), 'Needs the pinned Forever catalogue')
    def test_equipped_effects_unscored_flags_item_effects_and_sets(self):
        self.s['sections']['equipment'].update({
            '5':dict(item_id=6473,native_stats={'ITEM_MOD_AGILITY_SHORT':5}),
            '13':dict(item_id=744,native_stats={}),
        })
        view=self.find()
        by_slot={row['slot']:row['equipped'] for row in view['slots']}
        self.assertTrue(by_slot[5]['effects_unscored'])
        self.assertTrue(by_slot[13]['effects_unscored'])
        self.assertFalse(by_slot[10]['effects_unscored'])
        self.assertNotIn('effects_unscored',by_slot[1])
