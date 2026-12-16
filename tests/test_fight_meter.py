"""Check saved measurement identity and the assumptions behind projections."""
import json
import unittest
from copy import deepcopy

from tools import fight_meter as m


class MeterTests(unittest.TestCase):
    def setUp(self):
        self.s=dict(character=dict(name='Test',realm='Here'),client=dict(family='forever',variant='live',
                    build='70938',interface=16001),sections=dict(stats={'class':'MAGE','race':'Human','level':3},
                    equipment={'16':dict(item_id=11,guid='abc',link='item:11')}))
        self.row=dict(duration_ms=10000,first_ms=125,finished=1000,targets=1,swings=5,critical=1,
                      glancing=1,missed=1,swing_damage=100,ability_damage=25,offhand_damage=0,
                      periodic_damage=15,ranged_damage=0,spells={'123':40},start=dict(ap=140))
        self.data=dict(profile=m.expected(self.s),fights={'1':self.row})

    def raw(self):
        return b'\xef\xbb\xbf\nAzerothOperatorMeterData = "'+json.dumps(self.data).encode().hex().encode()+b'"\r\n'

    def test_conflicts(self):
        raw=self.raw()
        for section,k,v in [('character','realm','There'),('client','build','2')]:
            other=deepcopy(self.s)
            other[section][k]=v
            self.assertNotIn('fights',m.report(raw,other))
        for k,v in [('guid','another'),('link','item:11:22'),('item_id',True)]:
            other=deepcopy(self.s)
            other['sections']['equipment']['16'][k]=v
            self.assertNotIn('fights',m.report(raw,other))
        self.s['sections']['stats']['level']=4
        self.assertNotIn('fights',m.report(raw,self.s))

    def test_malformed(self):
        for raw in (self.raw()*2,b'bad',self.raw()+b'print(1)',b'AzerothOperatorMeterData = "ff"'):
            self.assertEqual(m.report(raw,self.s)['status'],'unavailable')
        for k,v in [('targets',0),('duration_ms',0),('critical',4),('missed',True),('secret',1),
                    ('start',dict(ap=-1)),('finished',1600),('spells',{'123':41}),('first_ms',12000)]:
            self.data['fights']['1']=dict(self.row,**{k:v})
            self.assertEqual(m.report(self.raw(),self.s,1000)['status'],'unavailable',k)

    def test_optional_entry_mana_requires_a_complete_pair(self):
        for value in ({},dict(current=5),dict(maximum=10),dict(current=True,maximum=50),
                      dict(current=0,maximum=0),dict(current=10,maximum=9),
                      dict(current=1,maximum=100001),dict(current=1,maximum=10,extra=0)):
            self.row['start']['mana']=value
            self.assertEqual(m.report(self.raw(),self.s)['status'],'unavailable',value)
        self.row['start']['mana']=dict(current=0,maximum=50)
        self.assertEqual(m.report(self.raw(),self.s)['status'],'recorded')

    def test_cast_order_and_limits(self):
        first=dict(id=915,ms=2500)
        self.row['casts']={'1':first,'2':dict(id=403,ms=2500)}
        self.assertEqual(m.report(self.raw(),self.s)['status'],'recorded')
        for bad in [{'2':first},{'1':dict(first,id=True)},{'1':dict(first,ms=10001)},
                    {'1':first,'2':dict(first,ms=2499)},{'1':dict(first,target='x')},
                    {str(i):first for i in range(1,66)}]:
            self.row['casts']=bad
            self.assertEqual(m.report(self.raw(),self.s)['status'],'unavailable')
        self.row.update(cast_limit=True,casts={str(i):first for i in range(1,65)})
        self.assertEqual(m.report(self.raw(),self.s)['status'],'recorded')
        self.row['casts'].pop('64')
        self.assertEqual(m.report(self.raw(),self.s)['status'],'unavailable')

    def test_optional_spell_failures(self):
        self.row['failures']={'915':dict(MISS=1,RESIST=2,IMMUNE=3)}
        self.assertEqual(m.report(self.raw(),self.s)['status'],'unavailable')
        self.row['hits']={'123':dict(direct=dict(count=2,critical=1,damage=25),
                                     periodic=dict(count=3,critical=0,damage=15))}
        result=m.report(self.raw(),self.s)['fights'][0]
        self.assertEqual(result['failures'],self.row['failures'])
        self.assertEqual(result['damage'],140)
        for bad in [[],{'1':{}},{'0':{'MISS':1}},{'1':{'user':1}},{'1':{'MISS':True}},
                    {'1':{'RESIST':0}},{str(i):{'MISS':1} for i in range(1,66)}]:
            self.row['failures']=bad
            self.assertEqual(m.report(self.raw(),self.s)['status'],'unavailable')

    def test_detailed_measurement(self):
        self.row['start']['power']={'4':0,'8':25}
        self.row['hits']={'123':dict(direct=dict(count=2,critical=1,damage=25),
                                     periodic=dict(count=3,critical=0,damage=15))}
        self.assertEqual(m.report(self.raw(),self.s)['status'],'recorded')
        for target,key,value in [
            (self.row['hits']['123']['direct'],'critical',3),
            (self.row['hits']['123']['periodic'],'count',False),
            (self.row['hits']['123'],'extra',{}),
            (self.row['hits'],'124',{}),
            (self.row['start']['power'],'10',8),
            (self.row['start']['power'],'4',True),
            (self.row['start'],'power',{}),
        ]:
            before=target.copy()
            target[key]=value
            self.assertEqual(m.report(self.raw(),self.s)['status'],'unavailable')
            target.clear()
            target.update(before)
        self.row['hits']['123']['direct']['damage']=30
        self.row['hits']['123']['periodic']['damage']=10
        self.assertEqual(m.report(self.raw(),self.s)['status'],'unavailable')

    def test_duration_weighted_projection(self):
        self.data['fights']['2']=dict(self.row,duration_ms=20000,start=dict(ap=0))
        rows=m.report(self.raw(),self.s)['fights']
        base=dict(name='Baseline',item_id=11,speed=2,low=10,high=30,two_hand=False)
        choice=dict(base,name='Choice',item_id=12,low=30,high=50)
        sim=dict(results=[base,choice,dict(choice,two_hand=True)])
        result,=m.replay(rows,sim)
        # 10 to 20 weapon DPS. With AP=140 this adds 50, with AP=0 it adds 100.
        self.assertAlmostEqual(result['observed'],280/30)
        self.assertEqual(result['delta'],5)
        self.assertAlmostEqual(result['projected'],430/30)
        self.assertEqual(m.replay([dict(self.row,start={})],sim),[])
        self.assertEqual(m.replay(rows,None),[])
        self.assertNotIn('guid',str(rows))

    def test_walk_forward(self):
        base=dict(speed=2,low=10,high=30)
        sim=dict(results=[base])
        past=[self.row]*3
        latest=dict(self.row,start=dict(ap=0),swing_damage=80)
        self.assertIsNone(m.backtest([dict(latest,targets=2)]+past,sim))
        self.assertIsNone(m.backtest(past,sim))
        check=m.backtest([latest]+past,sim)
        self.assertEqual(check,dict(trials=1,actual=8,predicted=5,mae=3))
        self.assertEqual(m.backtest([dict(latest,swing_damage=0)]+past,sim)['predicted'],5)
