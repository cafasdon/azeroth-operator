import unittest
from types import SimpleNamespace
from tools.desk_library import build


class GuideTests(unittest.TestCase):
    def setUp(self):
        self.sections=dict(stats=dict(faction='Alliance'),bags={'0':{
            '1':dict(item_id=1,count=2,sell_price_copper=5,link='private'),
            '2':dict(item_id=1,count=3,sell_price_copper=5)}},
            quests={'2':dict(title='A test',ready_for_turn_in=False)})
        self.records={}
        self.add('item',1,'Thread',vendors={'1':3,'2':4},questRewards={'1':2},
                 npcDrops={'1':4},itemDrops={'1':8,'2':1})
        self.add('quest',2,'A test',startedBy={'1':{'1':3}},
                 preQuestSingle={'1':5},objectives={'3':{'1':{'1':1}}},
                 nextQuestInChain=2,sourceItemId=8,requiredSourceItems={'1':1})
        self.add('quest',5,'Earlier')
        self.add('npc',3,'Smith',friendlyToFaction='A',spawns={'9':{'1':{'1':10,'2':20}}})
        self.add('npc',4,'Trader',friendlyToFaction='H')
        self.add('item',8,'Box')

    def add(self,kind,i,name,**fields):
        self.records[kind,i]=({'fields':dict(fields,name=name)},None,name.casefold())

    def read(self):
        return build(dict(sections=self.sections),SimpleNamespace(records=self.records),{9:(42,'Zone')})

    def test_sources_chains_and_stock(self):
        r=self.read()['records']
        self.assertEqual(r['i1']['links']['Buy from'],['n3'])
        self.assertEqual(r['i1']['links']['Loot from'],['n4'])
        self.assertEqual(r['i1']['links']['Open'],['i8'])
        self.assertEqual(r['n3']['links']['Sells'],['i1'])
        self.assertEqual(r['q2']['links']['Possible rewards'],['i1'])
        self.assertEqual(r['q2']['links']['Earlier quests - alternatives'],['q5'])
        self.assertNotIn('Next in chain',r['q2']['links'])
        self.assertIn('/tway #42',r['n3']['spot'][4])
        self.assertEqual(r['i1']['links']['Quest objective for'],['q2'])
        self.assertEqual(r['i8']['links']['Provided for quest'],['q2'])
        self.assertEqual(r['i1']['links']['Required for quest'],['q2'])
        self.assertEqual(r['q2']['state'],'In log')
        self.assertEqual((r['i1']['count'],r['i1']['price']),(5,5))
        self.assertNotIn('private',str(r))

    def test_uncertain_records(self):
        self.sections['quests']['2']['title']='Different'
        self.sections['bags']['0']['2']['sell_price_copper']=6
        self.sections['bags']['0']['3']=dict(item_id=123,count=3)
        r=self.read()['records']
        self.assertNotIn('state',r['q2'])
        self.assertNotIn('price',r['i1'])
        self.assertEqual(r['i123']['count'],3)
        self.assertFalse(self.read()['achievements']['available'])

    def test_achievement_without_world(self):
        self.sections['tracked_achievements']=dict(entries={'17':dict(name='Explore',points=5,
            completed=False,account_wide=True,earned_by_character=False,criteria={
            '1':dict(completed=True),'2':dict(completed=False,quantity=0,required=4),
            '3':dict(completed=False),'4':dict(completed=False,quantity=2,required=2),
            '5':dict(completed=False,quantity=3,required=2)})})
        a=build(dict(sections=self.sections),None,{})['achievements']
        self.assertTrue(a['available'])
        row,=a['entries']
        self.assertEqual(row['total'],5)
        self.assertEqual([c['have'] for c in row['todo']],[0,None,None,None])
        self.assertFalse(row['earned'])
        self.assertTrue(row['account'])
