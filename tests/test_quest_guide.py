import unittest
from types import SimpleNamespace
from tools.quest_guide import guide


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

    def test_item_and_current_zone(self):
        rows,pins=self.read()
        self.assertFalse(rows[0]['readiness_known'])
        self.assertEqual(rows[0]['progress'][0]['fulfilled'],2)
        self.assertEqual(rows[0]['targets'][0]['name'],'Tusk')
        self.assertEqual(pins['quest0']['zone'],'Here')
        self.assertIn('/tway #44 6.00000 7.00000',pins['quest0']['command'])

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
