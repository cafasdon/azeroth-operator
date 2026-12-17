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

    def forecast(self,fights):
        return js('castSequence','spellTalents',"""spellBacktest(d.fights,d.spells,{mods:{}},1000)""",
                  dict(spells=self.spells,fights=fights))

    def test_backtest_predictions_never_use_current_or_later_outcomes(self):
        def pull(n,damage,seconds):
            return dict(targets=1,ranks_match=True,duration_ms=seconds*1000,start=dict(power={'4':0,'8':0}),
                        hits={'915':dict(direct=dict(count=n,critical=0,damage=damage))},failures={})
        warm=[pull(7,400,20),pull(7,300,10),pull(6,100,10)]
        current=pull(3,200,10)
        alt=dict(current,hits={'403':dict(direct=dict(count=9,critical=9,damage=900))},
                 failures={'915':dict(MISS=40)})
        first=self.forecast([current,*warm])
        second=self.forecast([pull(3,300,10),alt,*warm])
        a=first['tests'][0]
        b,c=second['tests']
        self.assertEqual((a['prediction'],a['reference']),(b['prediction'],b['reference']))
        self.assertEqual((a['actual'],b['actual'],c['actual']),(20,90,30))
        self.assertEqual((a['reference'],c['reference']),(20,34))
        self.assertEqual((a['rankMiss'],a['rankCrit']),({'915':0},{'915':{'direct':0}}))
        self.assertEqual(c['priority'][0]['id'],403)
        self.assertEqual(a['prediction'],simulate([915],distance=10)['dps'])
        self.assertAlmostEqual(second['model'],(abs(b['prediction']-90)+abs(c['prediction']-30))/2)
        self.assertEqual(second['reference'],37)

    def test_backtest_uses_zero_entry_mana_and_pairs_errors_only_on_partial_pulls(self):
        f=dict(self.fight,ranks_match=True)
        def entry(now):
            return dict(f,start=dict(f['start'],mana=dict(current=now,maximum=1000)))
        r=self.forecast([entry(0),entry(1000),f,f,f,f])
        old,full,empty=r['tests']
        self.assertNotIn('entry',old)
        self.assertEqual(old['prediction'],full['prediction'])
        self.assertEqual((empty['casts'],empty['prediction'],r['partial']),(0,0,1))
        self.assertGreater(empty['full'],0)
        self.assertAlmostEqual(r['entryError'],empty['actual'])
        self.assertAlmostEqual(r['fullError'],abs(empty['full']-empty['actual']))

    def test_backtest_keeps_failed_spells_and_skips_unrelated_fights(self):
        f=dict(self.fight,ranks_match=True)
        miss=dict(f,hits={},failures={'915':dict(RESIST=2)})
        cast=dict(f,hits={},casts={'1':dict(id=915,ms=1000)})
        skipped=[dict(f,targets=2),dict(f,ranks_match=False),self.fight,dict(f,start={}),
                 dict(f,duration_ms=900),dict(f,hits={}),dict(f,hits={'777':f['hits']['777']})]
        result=self.forecast([f,*skipped,cast,miss,f,f,f])
        self.assertEqual((result['eligible'],sum(result['skipped'].values())),(6,7))
        self.assertEqual([x['i'] for x in result['tests']],[9,8,0])
        self.assertEqual([x['actual'] for x in result['tests'][:2]],[0,0])
        self.assertEqual(result['tests'][-1]['outside'],100)
        self.assertIsNone(self.forecast([miss]*5)['model'])
        self.assertIsNone(self.forecast([f]*3)['model'])

    def test_outfit_evidence_uses_earlier_rates_and_entry_fraction(self):
        def pull(seconds,now,hits=10,crits=5,misses=2):
            start=dict(self.fight['start'])
            if now is not None:
                start.update(mana=dict(current=now,maximum=1000))
            casts={'1':dict(id=915,ms=0),'2':dict(id=915,ms=3000)}
            return dict(self.fight,start=start,ranks_match=True,duration_ms=seconds*1000,
                        hits={'915':dict(direct=dict(count=hits,critical=crits,damage=hits*100))},
                        failures={'915':dict(MISS=misses)} if misses else {},casts=casts)
        fights=[pull(30,500),pull(10,0),pull(20,None)]+[pull(15,1000)]*3
        expression="""(()=>{
            const saved={mods:{},knowledge:5};
            const tests=spellBacktest(d.fights,d.spells,saved,1000).tests;
            const compare=changes=>historicalGear(tests,{power:0,intellect:0,mana:0,mp5:0,...changes},saved);
            const last=tests.at(-1);
            const defaultRate=castSequence(last.priority,{...last.setup,power:last.setup.power+15,
                rankCrit:{},rankMiss:{},castGap:0,mana:1000,startPercent:50},saved).dps;
            return [compare({}),compare({power:15}),compare({mana:850,intellect:100}),
                compare({power:-11}),compare({power:-1}),compare({mp5:-1}),compare({mp5:40}),
                compare({mana:-1200}),compare({mana:-51,intellect:34}),
                castSequence(last.priority,{...last.setup,mana:1000},saved).dps,
                last.rankCrit,last.rankMiss,last.pace,defaultRate]
        })()"""
        (same,power,capacity,bad,minor_drop,regen,boost,drop,cancel,expected,
         rank_crit,rank_miss,pace,default_rate)=js('castSequence','spellTalents',expression,
            dict(fights=fights,spells=self.spells))
        self.assertEqual((same['gain'],same['wins'],same['losses']),(0,0,0))
        self.assertEqual([r['i'] for r in power['rows']],[2,1,0])
        self.assertEqual(power['rows'][1]['trial'],0)
        self.assertEqual([r['assumedMana'] for r in power['rows']],[1000,None,None])
        self.assertGreater(power['gain'],0)
        self.assertAlmostEqual(power['gain'],sum(r['delta']*r['seconds'] for r in power['rows'])/60)
        self.assertAlmostEqual(power['error'],sum(abs(r['predicted']-r['observed'])*r['seconds']
                                                   for r in power['rows'])/60)
        self.assertAlmostEqual(rank_crit['915']['direct'],50)
        self.assertAlmostEqual(rank_miss['915'],100*2/12)
        self.assertEqual(pace,500)
        self.assertNotAlmostEqual(power['rows'][-1]['trial'],default_rate)
        self.assertEqual(capacity['skipped'],{'Missing entry mana':1})
        self.assertEqual(capacity['rows'][0]['trial'],0)
        self.assertAlmostEqual(capacity['rows'][1]['trial'],expected)
        self.assertIsNone(bad['gain'])
        self.assertIsNone(bad['error'])
        self.assertEqual(bad['skipped'],{'Negative school power':3})
        self.assertEqual(minor_drop['skipped'],{})
        self.assertEqual(len(minor_drop['rows']),3)
        self.assertLess(minor_drop['gain'],0)
        self.assertEqual(regen['skipped'],{'Unknown base regeneration':3})
        self.assertEqual(boost['skipped'],{'Missing entry mana':1})
        self.assertEqual(boost['wins'],1)
        self.assertGreater(boost['rows'][1]['casts'],0)
        self.assertGreater(boost['rows'][1]['delta'],0)
        self.assertEqual(drop['skipped'],{'Missing entry mana':1,'Invalid mana capacity':2})
        self.assertEqual((cancel['skipped'],cancel['gain'],len(cancel['rows'])),({},0,3))

    def test_outfit_evidence_mixed_tradeoff_and_invalid_capacity(self):
        def pull(seconds,now,power):
            return dict(self.fight,ranks_match=True,duration_ms=seconds*1000,
                        start=dict(power={'4':power,'8':power},mana=dict(current=now,maximum=1000)))
        fights=[pull(45,400,20),pull(10,1000,20)]+[pull(15,1000,20)]*3
        expression="""(()=>{
            const saved={mods:{},knowledge:0};
            const tests=spellBacktest(d.fights,d.spells,saved,1000).tests;
            const trade=historicalGear(tests,{power:-10,intellect:0,mana:1000,mp5:0},saved);
            const empty=historicalGear(tests,{power:0,intellect:0,mana:-1000,mp5:0},saved);
            return [trade,empty]
        })()"""
        trade,empty=js('castSequence','spellTalents',expression,
                       dict(fights=fights,spells=self.spells))
        self.assertEqual((trade['wins'],trade['losses']),(1,1))
        self.assertLess(trade['rows'][0]['delta'],0)
        self.assertGreater(trade['rows'][1]['delta'],0)
        self.assertEqual(empty['skipped'],{'Invalid mana capacity':2})
        self.assertIsNone(empty['gain'])

    def test_gear_evidence_panel_guards_escaping_and_warnings(self):
        def pull(seconds,now,damage,targets=1):
            start=dict(self.fight['start'])
            if now is not None:
                start.update(mana=dict(current=now,maximum=1000))
            return dict(self.fight,start=start,ranks_match=True,targets=targets,
                        duration_ms=seconds*1000,
                        hits={'915':dict(direct=dict(count=2,critical=0,damage=damage))})
        one_test=[pull(20,None,200)]+[pull(15,1000,200)]*3
        ineligible=[pull(15,1000,200,targets=2),pull(15,1000,200)]
        expression="""(()=>{
            Object.assign(globalThis,{
                esc:s=>String(s??'').replace(/[&<>\"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),
                fmt:n=>n==null?'—':Number(n.toFixed(2)).toLocaleString('en-GB'),
                signed:n=>n==null?'Unknown':(n>0?'+':'')+fmt(n),
                bar:(n,color='var(--mint)')=>`<div class="bar"><i style="width:${n}%;background:${color}"></i></div>`,
                tag:v=>`<span class="tag">${esc(v)}</span>`,
                names:{5:'Chest'},
                data:{talents:{trees:[]},lab:{spells:d.spells,mana:null},meter:{status:'no_sample'}}
            });
            const saved={mods:{},knowledge:0};
            const leaders=[['Equipped',{set:{items:[]}}],
                ['Target alternative',{set:{power:15,mana:0,intellect:0,mp5:0,
                    items:[{name:'<img src=x onerror=alert(1)>',slot:5}]}}]];
            const single=gearEvidence([leaders[0]],saved);
            const noFights=gearEvidence(leaders,saved);
            data.meter={status:'different_character_build_or_gear'};
            const mismatch=gearEvidence(leaders,saved);
            data.meter={status:'unavailable'};
            const invalid=gearEvidence(leaders,saved);
            data.talents={};
            const noTalents=gearEvidence(leaders,saved);
            data.talents={trees:[]};
            data.meter={status:'recorded',fights:d.ineligible};
            const tooFew=gearEvidence(leaders,saved);
            data.meter={status:'recorded',fights:d.oneTest};
            const rendered=gearEvidence(leaders,saved);
            return {single,noFights,mismatch,invalid,noTalents,tooFew,rendered}
        })()"""
        res=js('castSequence','spellTalents',expression,
               dict(spells=self.spells,oneTest=one_test,ineligible=ineligible),
               extra=[('comparedItem','replayPanel'),('difference','upgradeBoard'),
                      ('gearEvidence','spellBacktestPanel')])
        self.assertEqual(res['single'],'')
        self.assertIn('Start bags + fights',res['noFights'])
        self.assertIn('local meter and saved character differ',res['mismatch'])
        self.assertIn('local sample failed validation',res['invalid'])
        self.assertIn('validated talent data',res['noTalents'])
        self.assertIn('1 of 2 recorded fights eligible',res['tooFew'])
        self.assertIn('Multiple targets · 1',res['tooFew'])
        self.assertNotIn('<img ',res['rendered'])
        self.assertIn('&lt;img src=x onerror=alert(1)&gt;',res['rendered'])
        self.assertIn('Entry mana unknown in 1 of 1 fight.',res['rendered'])
        self.assertIn('Compare 1 recorded fight</summary>',res['rendered'])
        self.assertIn('data-history-fight="0">Fight #4 · 20 s</button>',res['rendered'])
        self.assertIn('The average error exceeds the estimated change.',res['rendered'])

    def test_gear_evidence_trinket_tag_mana_source_and_wiring(self):
        from pathlib import Path
        def pull(seconds,now,damage):
            start=dict(self.fight['start'])
            if now is not None:
                start.update(mana=dict(current=now,maximum=1000))
            return dict(self.fight,start=start,ranks_match=True,targets=1,
                        duration_ms=seconds*1000,
                        hits={'915':dict(direct=dict(count=2,critical=0,damage=damage))})
        one_test=[pull(20,None,200)]+[pull(15,1000,200)]*3
        expression="""(()=>{
            Object.assign(globalThis,{
                esc:s=>String(s??'').replace(/[&<>\"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),
                fmt:n=>n==null?'—':Number(n.toFixed(2)).toLocaleString('en-GB'),
                signed:n=>n==null?'Unknown':(n>0?'+':'')+fmt(n),
                bar:(n,color='var(--mint)')=>`<div class="bar"><i style="width:${n}%;background:${color}"></i></div>`,
                tag:v=>`<span class="tag">${esc(v)}</span>`,
                names:{13:'Trinket 1'},
                spellTalents:()=>({mods:{},knowledge:0}),
                data:{talents:{trees:[]},lab:{spells:d.spells,mana:1200,manaSource:'saved'},
                      meter:{status:'recorded',fights:d.oneTest}}
            });
            const saved={mods:{},knowledge:0};
            const item={name:'Charm',slot:13};
            const swap={power:15,mana:0,intellect:0,mp5:0,items:[item]};
            const autoDrop=gearEvidence([['Equipped',{set:{items:[]},trinketActive:'11'}],['Drop',{set:swap,trinketActive:''}]],saved);
            const autoKeep=gearEvidence([['Equipped',{set:{items:[]},trinketActive:'11'}],['Keep',{set:swap,trinketActive:'11'}]],saved);
            const autoReplace=gearEvidence([['Equipped',{set:{items:[]},trinketActive:'11'}],['Replace',{set:swap,trinketActive:'22'}]],saved);
            const autoAdd=gearEvidence([['Equipped',{set:{items:[]},trinketActive:''}],['Add',{set:swap,trinketActive:'22'}]],saved);
            const manualDrop=gearEvidence([['Equipped',{set:{items:[]},trinketActive:true}],['Drop',{set:swap,trinketActive:false}]],saved);
            const manualKeep=gearEvidence([['Equipped',{set:{items:[]},trinketActive:true}],['Keep',{set:swap,trinketActive:true}]],saved);
            const manualAdd=gearEvidence([['Equipped',{set:{items:[]},trinketActive:false}],['Add',{set:swap,trinketActive:true}]],saved);
            const backtestSaved=spellBacktestPanel(d.oneTest);
            data.lab.manaSource='display';
            const displayMax=gearEvidence([['Equipped',{set:{items:[]}}],['Swap',{set:swap}]],saved);
            const backtestDisplay=spellBacktestPanel(d.oneTest);
            return {autoDrop,autoKeep,autoReplace,autoAdd,manualDrop,manualKeep,manualAdd,backtestSaved,displayMax,backtestDisplay}
        })()"""
        res=js('castSequence','spellTalents',expression,
               dict(spells=self.spells,oneTest=one_test),
               extra=[('comparedItem','replayPanel'),('difference','upgradeBoard'),
                      ('gearEvidence','savedSpellHistory')])
        for key in ('autoDrop','autoReplace','autoAdd','manualDrop','manualAdd'):
            self.assertIn('On-use effect not modelled',res[key],key)
        for key in ('autoKeep','manualKeep'):
            self.assertNotIn('On-use effect not modelled',res[key],key)
        self.assertIn('(saved mana)',res['autoDrop'])
        self.assertIn('(saved mana)',res['backtestSaved'])
        self.assertIn('(saved maximum)',res['displayMax'])
        self.assertIn('(saved maximum)',res['backtestDisplay'])
        self.assertIn('duration-weighted',res['displayMax'])
        html=Path('clients/forever/dashboard.html').read_text(encoding='utf-8')
        p_start=html.index('function present(')
        present_body=html[p_start:html.index('\nfunction ',p_start+1)]
        a_start=html.index('function armResults(')
        arm_body=html[a_start:html.index('\nfunction ',a_start+1)]
        self.assertIn('gearEvidence(leaders,saved)',present_body)
        self.assertIn('gearEvidence(leaders,saved)',arm_body)

    def history(self, damage):
        return js('castSequence','spellTalents',"""(()=>{
          const fights=d.damage.map(n=>({targets:1,ranks_match:true,start:{power:{8:0}},hits:{
            915:{direct:{count:1,critical:0,damage:n}},
            403:{direct:{count:1,critical:0,damage:10}},
            8052:{periodic:{count:1,critical:0,damage:8}}
          }}));
          fights.push({targets:2}, {targets:1});
          const result=spellHistory(fights,d.spells,{mods:{}});
          const s=d.spells.find(x=>x.id===915);
          const trial=historyPriority([s],result.rows)[0];
          return {...result,base:s.direct.base,modified:trial.direct.base,
            coef:s.direct.coef,adjusted:trial.direct.coef}
        })()""",dict(spells=self.spells,damage=damage))

    def test_history_uses_only_earlier_fights_and_separate_ranks(self):
        r=self.history([100,80,80,80,80,80])
        g=next(x for x in r['rows'] if x['s']['id']==915)
        self.assertEqual((r['matched'],r['multiple'],r['older'],r['excluded']),(6,1,1,48))
        self.assertEqual((g['tests'],g['tested'],g['count']),(3,3,6))
        self.assertEqual([e['i'] for e in g['events']],[5,4,3,2,1,0])
        self.assertEqual([e.get('prior') for e in g['events']],[None]*3+[80]*3)
        self.assertEqual((g['rawError'],g['priorError']),(38,20))
        self.assertEqual(r['base'],74)
        self.assertAlmostEqual(r['modified'],500/6)
        self.assertAlmostEqual(r['adjusted'],r['coef']*500/444)

    def test_history_keeps_model_for_short_or_worse_series(self):
        for observations in ([80]*5,[74,74,74,200,200,200],[74]*6):
            result=self.history(observations)
            self.assertEqual(result['base'],result['modified'])
            self.assertEqual(result['coef'],result['adjusted'])

    def test_history_keeps_periodic_and_direct_effects_separate(self):
        result=js('castSequence','spellTalents',"""(()=>{
          const f={targets:1,ranks_match:true,start:{power:{4:0}},hits:{8052:{
            direct:{count:1,critical:0,damage:55},periodic:{count:2,critical:1,damage:24}}}};
          const r=spellHistory(Array(6).fill(f),d,{mods:{}});
          const s=d.find(x=>x.id===8052);
          const trial=historyPriority([s],r.rows)[0];
          return [trial.direct.base,trial.dot.base,s.dot.base,r.rows[0].tested]
        })()""",self.spells)
        self.assertEqual(result[0],55)
        self.assertAlmostEqual(result[1],9.6)
        self.assertEqual(result[2:],[12,6])

    def test_history_rejects_mismatched_or_unknown_ranks(self):
        result=js('castSequence','spellTalents',"""(()=>{
          const base={targets:1,start:{power:{8:0}},hits:{915:{direct:{count:1,critical:0,damage:80}}}};
          return spellHistory([{...base,ranks_match:false},base],d,{mods:{}})
        })()""",self.spells)
        self.assertEqual((result['matched'],result['mismatched'],result['rows']),(0,2,[]))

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
        matched=dict(self.fight,ranks_match=True)
        other=dict(matched,duration_ms=3500,start=dict(power={'8':50}),
                   hits={'915':dict(direct=dict(count=1,critical=0,damage=100))})
        result=self.replay([matched,other])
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
            const fights=[10,1].map(n=>({duration_ms:5000,ranks_match:true,start:{power:{4:n,8:n}},hits:{1:hit,2:hit}}));
            return replayHits(fights,spells,{mods:{}},{mods:{}},[0])
        })()""",{})
        self.assertEqual(result['talents'],0)
        self.assertEqual(result['sets'][0]['gear'],0)
        self.assertEqual(result['sets'][0]['delta'],0)

    def test_hit_replay_missing_coverage(self):
        matched=dict(self.fight,ranks_match=True)
        self.assertIsNone(self.replay([matched,dict(matched,hits=None)]))
        self.assertIsNone(self.replay([dict(matched,start={})]))
        self.assertIsNone(self.replay([dict(self.fight,ranks_match=False)]))
        self.assertIsNone(self.replay([self.fight]))
        result=self.replay([dict(matched,start=dict(power={'8':10}))])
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
