import unittest
from types import SimpleNamespace
from tools.quest_guide import guide, itinerary


class Journal(unittest.TestCase):
    def setUp(self):
        self.quest = dict(title='Find  things', objectives={'1':dict(fulfilled=2,required=3,kind='item')})
        self.snapshot = dict(sections=dict(quests={'1':self.quest},player_map_position=dict(map_id=44)))
        self.fields = dict(name='Find things',objectivesText={'1':'Bring three.'},
                           objectives={'3':{'1':{'1':2}}})
        self.mob = dict(name='Boar',spawns={'7':{'1':{'1':2,'2':3},'2':{'1':4,'2':5}},
                                           '8':{'1':{'1':6,'2':7}}})
        self.world = SimpleNamespace(records={
            ('quest',1):({'fields':self.fields},None,'find things'),
            ('item',2):({'fields':dict(name='Tusk',npcDrops={'1':3})},),
            ('npc',3):({'fields':self.mob},),
        })

    def read(self):
        return guide(self.snapshot,self.world,{7:(33,'Away'),8:(44,'Here')})

    def test_route_requires_known_open_quest_and_objective(self):
        counter = self.quest['objectives']['1']
        counter.update(finished=False)
        def route():
            return itinerary(self.snapshot,*self.read())['steps']
        self.assertFalse(route())
        self.quest.update(ready_for_turn_in=False)
        step, = route()
        self.assertEqual(step['quests'][0]['remaining'],1)
        self.assertEqual(step['quests'][0]['categoryCount'],1)
        self.assertIn('/tway #44',step['command'])
        counter.update(fulfilled=3)
        self.assertFalse(route())
        for count in (0,1):
            counter.update(required=0,fulfilled=count)
            self.assertFalse(route())
        counter.update(required=3)
        counter.update(finished=True)
        self.assertFalse(route())
        counter.update(finished=False,fulfilled=1)
        self.quest.update(failed=True)
        self.assertFalse(route())

    def test_mixed_counters_cannot_be_bound_by_position(self):
        self.quest.update(ready_for_turn_in=False)
        self.fields['objectives']['3']['2']={'1':4}
        self.world.records['item',4]=({'fields':dict(name='Hide',npcDrops={'1':3})},)
        self.quest['objectives']['1'].update(finished=False)
        self.quest['objectives']['2']=dict(kind='item',finished=True)
        rows,pins=self.read()
        self.assertEqual([t['state'] for t in rows[0]['targets']],['check','check'])
        self.assertFalse(itinerary(self.snapshot,rows,pins)['steps'])
        self.quest['objectives']['2']['finished']=False
        self.assertEqual(len(self.read()[1]),1)
        step,=itinerary(self.snapshot,*self.read())['steps']
        self.assertEqual(len(step['quests']),2)
        self.assertEqual([(q['category'], q['categoryCount']) for q in step['quests']],
                         [('item', 2), ('item', 2)])
        self.assertIsNone(step['quests'][0]['remaining'])

    def test_distinct_named_counts_do_not_depend_on_row_order(self):
        self.quest.update(ready_for_turn_in=False,objectives={
            '1':dict(kind='monster',finished=False,required=12,fulfilled=4),
            '2':dict(kind='monster',finished=True,required=6,fulfilled=6)})
        self.fields.update(objectivesText={'1':'Slay 12 Boars and destroy 6 Eggs in the forest.'},
                           objectives={'2':{'1':{'1':4}},'5':{'1':{'1':{'1':3}}}})
        self.world.records['object',4]=({'fields':dict(self.mob,name='Egg')},)
        rows,pins=self.read()
        egg,boar=rows[0]['targets']
        self.assertEqual((egg['state'],boar['state']),('done','open'))
        step,=itinerary(self.snapshot,rows,pins)['steps']
        target,=step['quests']
        self.assertEqual((target['target'],target['requiredCount'],target['remaining']),('Boar',12,8))
        for text in ['Find 12 Boar Tusks and 6 Eggs.', 'Slay 12 Boars and find Eggs.',
                     'Find 12 Boars and 12 Eggs.', 'Slay 12 Boars, 12 Boars and 6 Eggs.']:
            self.fields['objectivesText']['1']=text
            self.assertFalse(itinerary(self.snapshot,*self.read())['steps'],text)
        self.fields['objectivesText']['1']='Slay 12 Boars and destroy 6 Eggs.'
        for change in [dict(required=12),dict(fulfilled=5),dict(fulfilled=None)]:
            self.quest['objectives']['2']=dict(dict(kind='monster',finished=True,required=6,fulfilled=6),**change)
            self.assertFalse(itinerary(self.snapshot,*self.read())['steps'])

    def test_alternative_mobs_are_one_stop(self):
        self.quest.update(ready_for_turn_in=False,objectives={'1':dict(kind='monster',finished=False)})
        self.fields['objectives']={'5':{'1':{'1':{'1':4,'2':3}}}}
        self.world.records['npc',4]=({'fields':dict(name='Bear',spawns={'7':self.mob['spawns']['7']})},)
        step,=itinerary(self.snapshot,*self.read())['steps']
        self.assertEqual(step['label'],'Boar')
        self.assertEqual(step['quests'][0]['target'],'Bear or Boar')
        self.assertEqual(step['quests'][0]['category'],'monster')
        self.assertEqual(step['quests'][0]['categoryCount'],1)

    def test_open_target_precedes_completed_pins_and_export_fits(self):
        quests=self.snapshot['sections']['quests']
        for i in range(2,145):
            quests[str(i)]=dict(title='Find things',ready_for_turn_in=False,
                                objectives={'1':dict(kind='monster',finished=i<=70)})
            task=dict(name='Find things',objectives={'1':{'1':{'1':i+200}}})
            self.world.records['quest',i]=({'fields':task},None,'find things')
            self.world.records['npc',i+200]=({'fields':dict(self.mob,name=('1.1 '+str(i)).ljust(80,'x'))},)
        entries,pins=self.read()
        self.assertEqual(len(pins),120)
        trip=itinerary(self.snapshot,entries,pins)
        self.assertTrue(0<len(trip['steps'])<=64)
        self.assertEqual(len(trip['steps'])+trip['extra'],74)

    def test_zone_planner_origin_requires_both_coordinates(self):
        position=self.snapshot['sections']['player_map_position']
        position.update(x=.25,y=.75)
        self.assertEqual(itinerary(self.snapshot,*self.read())['origin'],(25,75))
        position['x']=False
        self.assertIsNone(itinerary(self.snapshot,*self.read())['origin'])

    def test_item_and_current_zone(self):
        rows,pins=self.read()
        self.assertFalse(rows[0]['readiness_known'])
        self.assertEqual(rows[0]['progress'][0]['fulfilled'],2)
        self.assertEqual(rows[0]['targets'][0]['name'],'Tusk')
        self.assertEqual(pins['quest0']['zone'],'Here')
        self.assertIn('/tway #44 6.00000 7.00000',pins['quest0']['command'])

    def test_nearby_source_beyond_six_and_separate_search_pins(self):
        self.snapshot['sections']['player_map_position'].update(x=.25,y=.25)
        self.quest.update(ready_for_turn_in=False)
        self.quest['objectives']['1'].update(finished=False)
        item=self.world.records['item',2][0]['fields']
        item['vendors']={str(i):i for i in range(10,17)}
        for i in item['vendors'].values():
            self.world.records['npc',i]=({'fields':dict(name='Vendor '+str(i),
                spawns={'7':self.mob['spawns']['7']})},)
        self.mob['spawns']['8']={str(i):{'1':x,'2':y} for i,(x,y) in
                                enumerate([(25,25),(26,25),(25,26),(25.1,25.1)])}
        rows,pins=self.read()
        sources=rows[0]['targets'][0]['sources']
        self.assertEqual(len(sources),6)
        self.assertEqual(sources[0]['label'],'Loot from · Boar')
        step,=itinerary(self.snapshot,rows,pins)['steps']
        self.assertIn('/tway #44 25.00000 25.00000',step['command'])
        self.assertEqual({(p['x_percent'],p['y_percent']) for p in step['alternatives']},
                         {(26,25),(25,26)})
        for other in step['alternatives']:
            self.assertIn('/tway #44 ',other['command'])
            self.assertNotIn(other['command'],step['command'])

    def test_shared_stop_does_not_mix_different_spawn_groups(self):
        self.quest.update(ready_for_turn_in=False)
        self.quest['objectives']['1'].update(finished=False)
        self.mob['spawns']['8']['2']={'1':18,'2':23}
        rows,pins=self.read()
        point=dict(pins['quest0'],spots=[(30,40)])
        pins['other']=point
        target=dict(rows[0]['targets'][0],sources=[dict(pin='other')])
        rows[0]['targets'].append(target)
        step,=itinerary(self.snapshot,rows,pins)['steps']
        self.assertEqual(step['alternatives'],[])

    def test_reward_and_container(self):
        self.world.records['item',2][0]['fields'].update(npcDrops={},questRewards={'1':4},itemDrops={'1':5})
        self.world.records['quest',4] = ({'fields':dict(name='Earlier quest')},)
        self.world.records['item',5] = ({'fields':dict(name='Box')},)
        rows,pins=self.read()
        self.assertFalse(pins)
        self.assertEqual([s['label'] for s in rows[0]['targets'][0]['sources']],
                         ['Quest reward · Earlier quest','Open · Box'])

    def test_conflict_failed_and_ready(self):
        self.quest['title']='Mismatch'
        rows,pins=self.read()
        self.assertFalse(rows[0]['matched'] or rows[0]['targets'] or pins)
        self.quest.update(title='Find things',ready_for_turn_in=True)
        self.assertEqual(self.read(),([],{}))
        self.quest['failed']=True
        self.assertTrue(self.read()[0][0]['failed'])
        self.assertFalse(self.read()[1])

    def test_group_invalid_and_missing_reference(self):
        self.fields['objectives']={'5':{'1':{'1':{'1':3,'2':3}}}}
        self.assertEqual(len(self.read()[1]),1)
        self.mob['spawns']={'7':{'1':{'1':-1,'2':3},'2':{'1':6,'2':7,'3':1}}}
        self.assertFalse(self.read()[1])
        self.world=None
        self.assertFalse(self.read()[0][0]['matched'])
