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

    def test_opener_exact_ids_and_completion_clock(self):
        casts={'3':dict(id=403,ms=2600),'1':dict(id=777,ms=0),
               '2':dict(id=915,ms=2500),'4':dict(id=8052,ms=3300)}
        result=js('castSequence','spellTalents',"""(()=>{
            const f={mana:1000,seconds:8,mp5:0,distance:10,power:0,buff:0,
                     vulnerability:0,crit:0,miss:0,gap:0};
            const trace=castSequence(d.spells.filter(s=>s.id===915),f,{},
                {nextPull:9000,lastEnd:8000});
            return castOpener(d.fight,d.spells,trace)
        })()""",dict(fight=dict(casts=casts),spells=self.spells))
        self.assertEqual([s['id'] for s in result['priority']],[915,8052])
        self.assertEqual([p['same'] for p in result['pairs']],[True,False,False])
        self.assertEqual([p['ms'] for p in result['pairs']],[2500,5000,7500])
        self.assertEqual(result['observed'][0]['id'],777)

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

    def sequence(self,second):
        rows=[dict(second,finished=110,duration_ms=3000),dict(self.fight,finished=100,duration_ms=3000)]
        return js('castSequence','spellTalents',"""(()=>{
            const plan=recordedPlans(d.rows)[0],setup=recordedSetup(plan,d.rows,d.spells);
            if(!setup)return null;
            const f={mana:120,mp5:0,distance:0,crit:0,miss:0,buff:0,vulnerability:0,power:setup.base};
            useRecordedPlan(f,plan);
            f.mix.forEach((row,i)=>row.offset=setup.offsets[i]);
            const t=talentEffects({},{}),order=d.spells.filter(s=>s.id===915);
            const run=pullSequence(order,f,t,true);
            const gear=compareSpells(order,f,t,[[{mana:0,mp5:0,intellect:0,power:4}]]).rows[0];
            return {...setup,damage:run.pulls.map(p=>p.total),mana:run.pulls.map(p=>p.mana),top:gear.dps}
        })()""",dict(rows=rows,spells=self.spells))

    def replay(self,fights):
        return js('castSequence','spellTalents',"""replayHits(d.fights,d.spells,{mods:{}},
            {mods:{'Lightning Bolt':{direct:1.1,criticalBonus:100},
                   'Flame Shock':{periodic:1.2}}},[0,20,-1])""",
            dict(fights=fights,spells=self.spells))

    def test_hit_replay_compares_same_events_across_pulls(self):
        other=dict(self.fight,duration_ms=3500,start=dict(power={'8':50}),
                   hits={'915':dict(direct=dict(count=1,critical=0,damage=100))})
        result=self.replay([self.fight,other])
        self.assertEqual((result['seconds'],result['actual'],result['outside']),(20,355,100))
        trial,gear,invalid=result['sets']
        self.assertIsNone(invalid)
        bolt=next(p for p in gear['parts'] if p['s']['id']==915)
        self.assertEqual((bolt['count'],bolt['critical']),(3,1))
        self.assertAlmostEqual(bolt['base'],(74+.714*10)*2.5+74+.714*50,places=5)
        self.assertAlmostEqual(bolt['damage'],1.1*((74+.714*30)*3+74+.714*70),places=5)
        dot=next(p for p in gear['parts'] if p['type']=='periodic')
        effect=next(s for s in self.spells if s['id']==8052)['dot']
        self.assertAlmostEqual(dot['damage'],(12+20*effect['coef'])*3.5*1.2)
        self.assertAlmostEqual(trial['gear'],0)
        self.assertAlmostEqual(gear['delta'],result['talents']+gear['gear'])

    def test_unchanged_stats_have_exactly_zero_effect(self):
        result=js('castSequence','spellTalents',"""(()=>{
            const spells=[{id:1,name:'Bolt',school:8,direct:{base:74,coef:.714}},
                          {id:2,name:'Shock',school:4,direct:{base:55,coef:.4}}];
            const hit={direct:{count:1,critical:0,damage:70}};
            const fights=[10,1].map(n=>({duration_ms:5000,start:{power:{4:n,8:n}},hits:{1:hit,2:hit}}));
            return replayHits(fights,spells,{mods:{}},{mods:{}},[0])
        })()""",{})
        self.assertEqual(result['talents'],0)
        self.assertEqual(result['sets'][0]['gear'],0)
        self.assertEqual(result['sets'][0]['delta'],0)

    def test_hit_replay_missing_coverage(self):
        self.assertIsNone(self.replay([self.fight,dict(self.fight,hits=None)]))
        self.assertIsNone(self.replay([dict(self.fight,start={})]))
        result=self.replay([dict(self.fight,start=dict(power={'8':10}))])
        self.assertEqual((result['actual'],result['outside']),(210,145))

    def test_sequence_uses_each_school_and_preserves_mana(self):
        second=dict(self.fight,start=dict(power={'4':35,'8':60}),
                    hits={'403':dict(direct=dict(count=2,critical=0,damage=250)),
                          '8052':dict(periodic=dict(count=3,critical=0,damage=300))})
        result=self.sequence(second)
        self.assertEqual([s['id'] for s in result['priority']],[403,8052])
        self.assertEqual((result['matched'],result['outside']),(805,100))
        self.assertEqual(result['offsets'],[{'4':0,'8':10},{'4':35,'8':60}])
        self.assertEqual(result['mana'],[60,0])
        for damage,power in zip(result['damage'],[10,60]):
            self.assertAlmostEqual(damage,74+.714*power,places=5)
        self.assertAlmostEqual(result['top'],(148+.714*(14+64))/6,places=5)

    def test_sequence_rejects_incomplete_power_or_hit_records(self):
        self.assertIsNone(self.sequence(dict(self.fight,start=dict(power={'8':50}))))
        self.assertIsNone(self.sequence(dict(self.fight,hits=None)))
        self.fight['hits']={'777':dict(direct=dict(count=1,critical=0,damage=10))}
        self.assertIsNone(self.sequence(self.fight))

    def test_recorded_school_offsets_apply_to_upgrades(self):
        r=simulate([915],seconds=2.5,schoolOffset={'8':10,'4':30},power=5,
                   groups=[[dict(power=4,mana=0,mp5=0,intellect=0)]])
        self.assertAlmostEqual(r['current']['dps'],(74+.714*15)/2.5,places=5)
        self.assertAlmostEqual(r['rows'][0]['dps'],(74+.714*19)/2.5,places=5)
