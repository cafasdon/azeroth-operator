import unittest

from tools import level_spells
from tests.test_desk_models import js
from tests.test_level_spells import save, simulate


class MeasuredSpells(unittest.TestCase):
    def setUp(self):
        self.spells=level_spells.profile(save(915,8052,403))['spells']
        self.fight=dict(duration_ms=16500,targets=1,start=dict(power={'4':0,'8':10}),
                        hits={'915':dict(direct=dict(count=2,critical=1,damage=200)),
                              '8052':dict(periodic=dict(count=3,critical=1,damage=45)),
                              '403':dict(direct=dict(count=1,critical=0,damage=10)),
                              '777':dict(direct=dict(count=5,critical=0,damage=100))})

    def report(self,talents=True):
        payload=dict(f=self.fight,s=self.spells,t=talents,rules=level_spells.modifiers()['shaman'])
        return js('castSequence','spellTalents',
                  '''(()=>{
                   const t=d.t?talentEffects({'Elemental Fury':5,'Call of Flame':3},d.rules):null;
                   const r=measuredSpells(d.f,d.s,t);
                   return {...r,source:fromEncounter(d.f,d.s,r.priority)}
                  })()''',payload)

    def test_landed_power_crit_and_exact_rank(self):
        r=self.report()
        self.assertEqual(r['actual'],255)
        self.assertEqual(r['ignored'],{'Outside spell model':100})
        expected={row['s']['id']:row['expected'] for row in r['rows']}
        self.assertAlmostEqual(expected[915],(74+.714*10)*3,places=5)
        self.assertAlmostEqual(expected[8052],12*4*1.15)
        self.assertEqual([x['id'] for x in r['priority']],[915,8052])
        self.assertEqual(r['source'],dict(base=0,offset={'4':0,'8':10}))

    def test_family_damage_and_preferred_rank(self):
        self.fight['hits']['403']['direct']['damage']=50
        self.fight['hits']['8052']['periodic']['damage']=220
        self.assertEqual([x['id'] for x in self.report()['priority']],[915,8052])
        self.fight['hits']['403']['direct']['damage']=250
        self.assertEqual([x['id'] for x in self.report()['priority']],[403,8052])

    def test_incomplete_observations(self):
        self.assertFalse(self.report(False)['rows'])
        self.fight['start']['power'].pop('8')
        r=self.report()
        self.assertEqual(r['ignored']['Missing school power'],210)
        self.assertEqual(r['actual'],45)
        self.assertIsNone(r['source'])
        self.fight.pop('hits')
        self.assertFalse(self.report()['rows'])

    def test_unsupported_duration_and_groups(self):
        for k,v in [('duration_ms',999),('duration_ms',300001),('targets',2)]:
            with self.subTest(k=k,v=v):
                self.setUp()
                self.fight[k]=v
                self.assertIsNone(self.report()['source'])

    def test_recorded_school_offsets_apply_to_upgrades(self):
        r=simulate([915],seconds=2.5,schoolOffset={'8':10,'4':30},power=5,
                   groups=[[dict(power=4,mana=0,mp5=0,intellect=0)]])
        self.assertAlmostEqual(r['current']['dps'],(74+.714*15)/2.5,places=5)
        self.assertAlmostEqual(r['rows'][0]['dps'],(74+.714*19)/2.5,places=5)
