import unittest
from unittest.mock import patch

from tools import level_spells
from tests.test_desk_models import js


def save(*ids):
    return dict(sections=dict(stats=dict(level=22, **{'class':'SHAMAN'}),
                              spellbook=dict(entries={str(i):dict(spell_id=i) for i in ids})))


def simulate(ids, *, talent=None, groups=None, **options):
    snapshot=save(*ids)
    if 133 in ids:
        snapshot['sections']['stats']['class']='MAGE'
    by_id={s['id']:s for s in level_spells.profile(snapshot)['spells']}
    f=dict(mana=1000,seconds=10,distance=0,power=0,buff=0,vulnerability=0,crit=0,miss=0,mp5=0)
    t={}
    t.update(talent or {})
    f.update(options)
    expr='castSequence(d.s,d.f,d.t)' if groups is None else 'compareSpells(d.s,d.f,d.t,d.groups)'
    rules=level_spells.modifiers()[snapshot['sections']['stats']['class'].lower()]
    return js('castSequence','spellTalents',expr.replace('d.t','talentEffects(d.t,d.rules)'),
              dict(s=[by_id[i] for i in ids],f=f,t=t,rules=rules,groups=groups))


def chain(ids=(915,), **options):
    spells={s['id']:s for s in level_spells.profile(save(*ids))['spells']}
    f=dict(multi=2,seconds=3,mainCount=2,shortCount=0,longCount=0,gap=0,mana=60,
           distance=0,power=0,buff=0,vulnerability=0,crit=0,miss=0,mp5=0)
    f.update(options)
    return js('castSequence','spellTalents','''(()=>{
        d.f.mix=fightMix(d.f);
        return pullSequence(d.s,d.f,talentEffects({},d.rules),true)
    })()''',dict(f=f,s=[spells[i] for i in ids],rules=level_spells.modifiers()['shaman']))


class StartingManaTests(unittest.TestCase):
    def test_partial_pool_changes_the_best_gear(self):
        gear=[[dict(id=1,slot=1,mana=120,power=0,mp5=0,intellect=0),
               dict(id=2,slot=1,mana=0,power=20,mp5=0,intellect=0)]]
        def winner(percent):
            result=simulate([915],mana=120,seconds=5,startPercent=percent,groups=gear)
            return result['rows'][0]['set']['items']
        self.assertEqual(winner(100),[gear[0][1]])
        self.assertEqual(winner(50),[gear[0][0]])
        self.assertEqual(winner(0),[])

    def test_first_pull_only_and_regeneration_uses_capacity(self):
        pulls=chain(mana=120,startPercent=50)['pulls']
        self.assertEqual([x['initial'] for x in pulls],[60,0])
        self.assertEqual([len(x['events']) for x in pulls],[1,0])
        rested=chain(mana=120,startPercent=50,gap=10,restMana=20)['pulls']
        self.assertEqual(rested[1]['initial'],120)
        self.assertGreater(simulate([915],mana=120,startPercent=0,mp5=60)['dps'],0)

    def test_history_keeps_each_reading_and_import_resets_missing_values(self):
        result=js('castSequence','spellTalents',"""(()=>{
          const f={mana:600,startPercent:50,seconds:10};
          const row={targets:1,duration_ms:10000,ranks_match:true,start:{power:{8:0}}};
          const hit={...row,start:{...row.start,mana:{current:0,maximum:740}}};
          const samples=encounterSamples(f,[hit,row],[{school:8}],null);
          return [samples.map(x=>[x.setup.mana,x.setup.startPercent]),entrySettings(row,1000),
                  entrySettings(hit,1000)]
        })()""",{})
        self.assertEqual(result,[[[600,50],[740,0],[600,50]],dict(mana=1000,startPercent=100),
                                 dict(mana=740,startPercent=0)])


class RankForecastTests(unittest.TestCase):
    def test_reference_scaling_for_all_supported_ranks(self):
        spells=[s for table in level_spells.reference().values() for s in table.values()]
        cases=[(s,level) for s in spells for level in range(s['level'],61)]
        # Generate cases in JS too so the input stays small on Windows.
        result=js('rankAtLevel','rankChoices',"""d.flatMap(s=>Array.from({length:61-s.level},(_,i)=>{
          const r=rankAtLevel(s,s.level+i);
          return [r.direct,r.dot]
        }))""",spells)
        self.assertEqual(result,[[level_spells.at_level(s[k],level) for k in ('direct','dot')]
                                 for s,level in cases])

    def test_only_observed_families_and_genuinely_future_ranks(self):
        snapshot=save(915,943)
        lab=level_spells.profile(snapshot)
        self.assertEqual([x['id'] for x in lab['spells']],[915])
        self.assertEqual({x['name'] for x in lab['forecast']},{'Lightning Bolt'})
        self.assertEqual([x['id'] for x in lab['forecast'] if x['learned']],[915])
        self.assertEqual(lab['forecast'][1]['id'],943)
        snapshot['sections']['stats']['level']=60
        self.assertEqual({x['id'] for x in level_spells.profile(snapshot)['forecast']},{915,943})
        self.assertEqual(level_spells.profile(save())['forecast'],[])

    def test_mana_bands_cover_every_point_including_reversals(self):
        lab=level_spells.profile(save(915))
        result=js('castSequence','spellTalents',"""(()=>{
          const t=talentEffects({'Ancestral Knowledge':2},{});
          const f={seconds:60,mana:116,distance:0,power:0,buff:0,vulnerability:0,crit:0,miss:0,mp5:0};
          const [high,low]=rankChoices(d.forecast,d.spells,26)[0];
          const job=rankManaBands([low],[high],f,t);
          let step;do{step=job.next()}while(!step.done);
          return [step.value,projectedMana(116,20,10,t),low.direct.base,high.direct.base]
        })()""",lab)
        bands,mana,low,high=result
        self.assertEqual(mana,292)
        # No regeneration, no movement and enough time to exhaust all 716 mana.
        self.assertGreater(len(bands),3)
        actual=[band['winner'] for band in bands for _ in range(band['start'],band['end']+1)]
        delta=[n//85*high-n//60*low for n in range(116,717)]
        self.assertEqual(actual,[(x>0)-(x<0) for x in delta])

    def test_rank_cost_can_reverse_winner(self):
        lab=level_spells.profile(save(915))
        rows=js('castSequence','spellTalents',"""[25,26,26].map((level,i)=>{
          const f={seconds:10,mana:i===2?1000:120,distance:0,power:0,buff:0,vulnerability:0,crit:0,miss:0,mp5:0};
          const job=rankForecast(d.forecast,d.spells,level,f,talentEffects({},{}));
          let step;do{step=job.next()}while(!step.done);
          const r=step.value;
          return [r.count,r.current.order[0].rank,r.highest.order[0].rank,r.best.order[0].rank]
        })""",lab)
        self.assertEqual(rows,[[1,4,4,4],[2,4,5,4],[2,4,5,5]])


class ArmourySimTests(unittest.TestCase):
    def test_routine_tier_threshold_roundoff(self):
        self.assertEqual(js('castSequence','spellTalents',"""(()=>{
          const rows=[{share:(20.9-20)*100},{share:99.9999999999},{share:100}];
          return [routineTier(rows,90),routineTier(rows,100)]
        })()""",{}),[0,2])

    def test_routine_upgrade_limits_skip_plateaus_and_compare_with_best_owned(self):
        result=js('castSequence','spellTalents',"""(()=>{
          const item=slot=>({slot,id:slot});
          const bag={...item(8),bag:0,index:1};
          const pool=[[],[bag],[item(1)],[item(1),item(2)],[item(3),bag],
                      [item(1),item(2),item(3)]].map(items=>({items}));
          const cases=[{setup:{seconds:5}},{setup:{seconds:10}}];
          const samples=[{equipped:{dps:10}},{equipped:{dps:10}}];
          const scores=[[10,20,25,25,30,40],[10,20,22,30,21,30]];
          function compare(repeats,first=0){
            const result=routineWinner(pool.slice(first),scores.map(s=>s.slice(first)),cases,samples,repeats);
            return result.upgrades.map(x=>[x.cost,x.index+first,x.gain,x.share])
          }
          return [compare([1,0]),compare([0,1]),compare([1,0],2)]
        })()""",{})
        self.assertEqual(result[0],[[1,4,10,50],[3,5,20,100]])
        self.assertEqual(result[1],[[1,2,2,20],[2,3,10,100]])
        self.assertEqual(result[2][0][:3],[1,4,20])
        self.assertAlmostEqual(result[2][0][3],100*20/30)

    def test_routine_owned_swaps_exclude_catalogue_and_follow_route_order(self):
        result=js('castSequence','spellTalents',"""(()=>{
          const a={slot:8,id:1,bag:0,index:1,power:3,mana:0,intellect:0,mp5:0};
          const b={...a,id:2,slot:10,index:2,power:30};
          const target={...a,id:3,bag:null,power:60};
          const pool=combinations([[a,target],[b]]);
          const cases=[{setup:d.f},{setup:{...d.f,seconds:8}}];
          const t=talentEffects({},{}),job=scenarioOutfits(d.s,t,pool,1,cases);
          let step;do{step=job.next()}while(!step.done);
          const best=step.value.rank([1,3]),marks={actor:'sample',worn:Array(19).fill('-'),
            copies:{'0/1':'a','0/2':'b'}};
          const plan=acquisitionOrder(best.owned.set.items,d.s,{...d.f,routine:best.routine},t);
          const order=plan.steps.map(x=>x.item);
          return [best.set.items.map(x=>x.id),order.map(x=>x.id),best.owned.dps,plan.steps.at(-1).dps,
                  reviewCodes(marks,order),reviewCodes(marks,[b,a]),reviewCodes(marks,best.set.items)]
        })()""",dict(s=level_spells.profile(save(915))['spells'],
                     f=dict(mana=1000,seconds=10,distance=0,power=0,buff=0,vulnerability=0,crit=0,miss=0,mp5=0)))
        self.assertEqual(result[:2],[[3,2],[2,1]])
        self.assertAlmostEqual(result[2],result[3])
        self.assertRegex(result[4],r'^AZ1-[0-9a-f]{16}-[0-9a-f]{16}$')
        self.assertEqual(result[4],result[5])
        self.assertFalse(result[6])

    def test_routine_owned_changes_with_repeats_and_respects_pins(self):
        result=js('castSequence','spellTalents',"""(()=>{
          const pool=[{items:[]},{items:[{id:1,slot:8,bag:0}]},{items:[{id:2,slot:8}]}];
          const cases=[{setup:{seconds:10}},{setup:{seconds:10}}];
          const samples=[{equipped:{dps:20}},{equipped:{dps:10}}];
          const rank=counts=>routineWinner(pool,[[20,10,40],[10,20,40]],cases,samples,counts).owned.index;
          return [rank([1,2]),rank([1,1]),rank([2,1]),
             routineWinner([pool[2]],[[40],[40]],cases,samples,[1,1]).owned]
        })()""",{})
        self.assertEqual(result,[1,0,0,None])

    def test_routine_counts_use_combat_time_and_ignore_skipped_fights(self):
        rows=js('castSequence','spellTalents',"""(()=>{
          const pool=[{items:[]},{items:[{id:2,slot:1}]},{items:[{id:3,slot:1}]}];
          const cases=[{setup:{mix:[{seconds:3,count:2,gap:500},{seconds:4,count:1}]}},
                       {setup:{seconds:60}}];
          const samples=[{equipped:{dps:10}},{equipped:{dps:15}}];
          const scores=[[10,30,-Infinity],[15,10,25]];
          return [[1,1],[2,1],[0,1],[0,0],[101,1],[-1,1],[1.5,1],[1]].map(counts=>
           routineWinner(pool,scores,cases,samples,counts))
        })()""",{})
        self.assertEqual([r['index'] for r in rows[:3]],[0,1,2])
        self.assertEqual(rows[1]['seconds'],80)
        self.assertEqual(rows[1]['baseline'],1100/80)
        self.assertEqual(rows[1]['dps'],1200/80)
        self.assertEqual(rows[3:],[None]*5)

    def test_routine_can_skip_fight_without_valid_pinned_gear(self):
        result=js('castSequence','spellTalents',"""(()=>{
          const pinned={items:[{id:1,slot:1}],mana:0,power:-15,mp5:0,intellect:0,count:1};
          const cases=[{setup:d.f},{setup:{...d.f,power:0}}];
          const job=scenarioOutfits(d.spells,talentEffects({},{}),[pinned],1,cases);
          let step;do{step=job.next()}while(!step.done);
          const r=step.value;
          return [r.stable,r.samples[1].best,r.rank([1,1]),r.rank([1,0]).dps]
        })()""",dict(spells=level_spells.profile(save(915))['spells'],
                     f=dict(mana=120,seconds=10,distance=0,power=40,buff=0,vulnerability=0,crit=0,miss=0,mp5=0)))
        self.assertEqual(result[:3],[None]*3)
        self.assertAlmostEqual(result[3],simulate([915],power=25,mana=120)['dps'])

    def test_routine_route_uses_each_fights_power_and_repeats(self):
        spells=level_spells.profile(save(915))['spells']
        items=[dict(id=1,slot=1,mana=100,power=0,mp5=0,intellect=0),
               dict(id=2,slot=2,mana=0,power=35,mp5=0,intellect=0)]
        result=js('castSequence','spellTalents',"""(()=>{
          const sets=combinations(d.items.map(x=>[x]));
          const cases=[{setup:d.f},{setup:{...d.f,power:25,seconds:4}}];
          const t=talentEffects({},{}),job=scenarioOutfits(d.spells,t,sets,2,cases);
          let step;do{step=job.next()}while(!step.done);
          const best=step.value.rank([1,7]),f={...d.f,routine:best.routine};
          const plan=acquisitionOrder(best.set.items,d.spells,f,t);
          const after=acquisitionOrder(best.set.items,d.spells,f,t,new Set([plan.steps[0].index]));
          return [best,plan,after]
        })()""",dict(spells=spells,items=items,f=dict(mana=120,seconds=30,distance=0,
                         power=0,buff=0,vulnerability=0,crit=0,miss=0,mp5=0)))
        best,plan,after=result
        def average(mana,power):
            return (simulate([915],seconds=30,mana=mana,power=power)['total']+
                    7*simulate([915],seconds=4,mana=mana,power=25+power)['total'])/58
        self.assertAlmostEqual(plan['baseline'],average(120,0))
        self.assertAlmostEqual(plan['steps'][-1]['dps'],average(220,35))
        self.assertEqual(plan['steps'][-1]['dps'],best['dps'])
        self.assertEqual(plan['steps'][0]['dps'],after['baseline'])

    def test_encounter_outfit_matches_independent_fights(self):
        spell=next(x for x in level_spells.profile(save(915))['spells'] if x['id']==915)
        base=dict(mana=0,power=0,mp5=0,intellect=0,items=[],count=1)
        sets=[base,dict(base,mana=100,items=[dict(id=1,slot=1)]),
              dict(base,power=35,items=[dict(id=2,slot=1)]),
              dict(base,power=500,items=[dict(id=3,slot=1),dict(id=4,slot=2)])]
        result=js('castSequence','spellTalents',"""(()=>{
          const cases=encounterSamples(d.f,[],[],[4,10,30]);
          const job=scenarioOutfits(d.s,talentEffects({},{}),d.sets,1,cases);
          let step;do{step=job.next()}while(!step.done);
          return step.value
        })()""",dict(s=[spell],sets=sets,f=dict(mana=120,seconds=10,distance=0,
                     power=0,buff=0,vulnerability=0,crit=0,miss=0,mp5=0)))
        matrix=[[simulate([915],seconds=seconds,mana=120+s['mana'],power=s['power'])['dps']
                 for seconds in [10,4,30]] for s in sets[:3]]
        peaks=list(map(max,zip(*matrix)))
        losses=[max(best-dps for best,dps in zip(peaks,row)) for row in matrix]
        self.assertEqual(result['checked'],9)
        self.assertEqual([s['equipped']['dps'] for s in result['samples']],matrix[0])
        self.assertEqual([s['best']['dps'] for s in result['samples']],peaks)
        self.assertEqual(result['stable']['loss'],min(losses))
        self.assertGreater(min(losses),0)
        self.assertEqual(result['stable']['dps'],matrix[losses.index(min(losses))])

    def test_recent_encounters_require_matching_ranks_and_preserve_original_chain(self):
        result=js('castSequence','spellTalents',"""(()=>{
          const f={multi:2,mix:[{seconds:5,offset:{8:7}}],power:42,seconds:5,mana:220};
          const row={targets:1,duration_ms:7123,ranks_match:true,start:{power:{8:25,4:10}}};
          const history=[{...row,targets:2},{...row,ranks_match:false},{...row,start:{}},
            {...row,duration_ms:301000},...Array(6).fill(row)];
          return [encounterSamples(f,history,[{school:4},{school:8}],null),
                  encounterSamples(f,[],[],[5,5,7]),encounterSamples(f,[],[],[0])]
        })()""",{})
        history,custom,invalid=result
        self.assertEqual(len(history),6)
        self.assertEqual(history[0]['setup']['multi'],2)
        self.assertIn('Fight #6 ',history[1]['label'])
        self.assertEqual(history[1]['setup'],dict(multi=0,mix=[],seconds=7.123,mana=220,
                         power=10,schoolOffset={'4':0,'8':15}))
        self.assertEqual(len(custom),3)
        self.assertEqual(custom[1]['setup']['schoolOffset'],{'8':7})
        self.assertEqual(invalid,[])

    def test_mana_limit_available_without_current_gain(self):
        spell=next(x for x in level_spells.profile(save(915))['spells'] if x['id']==915)
        result=js('castSequence','spellTalents',"""(()=>{
          function finish(job){let step;do{step=job.next()}while(!step.done);return step.value}
          const sets=[],t=talentEffects({},{}),item={id:1,slot:1,mana:20,power:0,mp5:0,intellect:0,questIds:[]};
          const gear=finish(armOutfits(d.s,d.f,t,[item],null,80000,sets));
          const caps=manaLimits(sets);
          const range=finish(manaOutfits(d.s,d.f,t,sets,caps.at(-1),manaSamples(100,140,120)));
          return [gear.budgets.map(b=>b.cost),caps,range.stable.set.items.map(x=>x.id),range.stable.loss]
        })()""",dict(s=[spell],f=dict(mana=120,seconds=10,distance=0,power=0,buff=0,
                                      vulnerability=0,crit=0,miss=0,mp5=0)))
        self.assertEqual(result,[[0],[0,1],[1],0])

    def test_outfit_mana_range_against_individual_fights(self):
        spell=next(x for x in level_spells.profile(save(915))['spells'] if x['id']==915)
        base=dict(mana=0,power=0,mp5=0,intellect=0,items=[],count=1)
        sets=[base,dict(base,mana=20,items=[dict(id=1,slot=1)]),
              dict(base,power=18,items=[dict(id=2,slot=1)]),
              dict(base,power=1000,items=[dict(id=3,slot=1),dict(id=4,slot=2)])]
        report=js('castSequence','spellTalents',"""(()=>{
          const values=manaSamples(100,140,120);
          function run(pool){
            const job=manaOutfits(d.s,d.f,talentEffects({},{}),pool,1,values);
            let step;do{step=job.next()}while(!step.done);
            return step.value
          }
          return [run(d.sets),run([{...d.sets[1],mana:-100}]),
                  manaSamples(120,120,120),manaSamples(121,140,120)]
        })()""",dict(s=[spell],sets=sets,f=dict(mana=120,seconds=10,distance=0,
                     power=0,buff=0,vulnerability=0,crit=0,miss=0,mp5=0)))
        result,invalid,exact,outside=report
        self.assertEqual(exact,[120])
        self.assertEqual(outside,[])
        self.assertIn('error',invalid)
        self.assertEqual(result['checked'],15)
        matrix=[[simulate([915],mana=m+s['mana'],power=s['power'])['dps']
                 for m in [100,110,120,130,140]] for s in sets[:3]]
        peaks=list(map(max,zip(*matrix)))
        self.assertEqual([row['best']['dps'] for row in result['samples']],peaks)
        self.assertEqual([row['equipped']['dps'] for row in result['samples']],matrix[0])
        self.assertGreater(len({row['best']['set']['items'][0]['id'] for row in result['samples']}),1)
        losses=[max(a-b for a,b in zip(peaks,scores)) for scores in matrix]
        self.assertAlmostEqual(result['stable']['loss'],min(losses))
        self.assertEqual(result['stable']['set'],sets[losses.index(min(losses))])

    def outfit(self,targets,pin=None,limit=80000,**extra):
        spell=next(x for x in level_spells.profile(save(915))['spells'] if x['id']==915)
        return js('castSequence','spellTalents',"""(()=>{
          const job=armOutfits(d.s,d.f,talentEffects({},{}),d.targets,d.targets[d.pin],d.limit);
          let step;
          do{step=job.next()}while(!step.done);
          const r=step.value;
          return {...r,valid:String(r.valid),invalid:String(r.invalid)}
        })()""",dict(s=[spell],targets=targets,pin=pin,limit=limit,
                     f=dict(mana=1000,seconds=10,distance=0,power=0,buff=0,vulnerability=0,
                            crit=0,miss=0,mp5=0,**extra)))

    def test_instance_quest_competes_with_drops_and_other_rewards_from_same_quest(self):
        spell=next(x for x in level_spells.profile(save(915))['spells'] if x['id']==915)
        result=js('castSequence','spellTalents',"""(()=>{
          const item=(id,slot,power,quest)=>({id,slot,power,mana:0,intellect:0,mp5:0,
                                              quest,questIds:quest?[quest]:[]});
          const reward=item(3,1,16,9);
          const group={name:'Keep',items:[item(1,1,8),item(2,3,6)],
                        rewards:[reward,item(4,4,10,9)]};
          const run=pin=>{
            const job=instanceOutfits([d.spell],d.f,talentEffects({},{}),[group],[],pin);
            let step;
            do{step=job.next()}while(!step.done);
            return step.value
          };
          const ids=(report,n,quests)=>rankInstances(report,n,quests)
            .map(r=>r.row.set.items.map(x=>x.id).sort());
          const all=run(),pin=run(reward);
          return [ids(all,1,true),ids(all,3,true),ids(all,3,false),ids(pin,2,true),ids(pin,2,false)]
        })()""",dict(spell=spell,f=dict(mana=1000,seconds=10,distance=0,power=0,buff=0,
                                        vulnerability=0,crit=0,miss=0,mp5=0)))
        self.assertEqual(result,[[[3]],[[1,2,4]],[[1,2]],[[2,3]],[]])

    def test_workshop_reoptimises_bag_swaps_for_the_weakest_duration(self):
        spell=next(x for x in level_spells.profile(save(915))['spells'] if x['id']==915)
        result=js('castSequence','spellTalents',"""(()=>{
         const bag={id:1,slot:1,bag:0,index:1,power:15,mana:0,intellect:0,mp5:0};
         const other={...bag,id:2,index:2,power:0,mana:250};
         const gear=[{slot:3,options:[{id:3,slot:3,recipe:3,power:20,mana:0,intellect:0,mp5:0}]}];
         const job=wideSearch([d.spell],d.f,talentEffects({},{}),[bag,other],gear,'workshop');
         let step;do{step=job.trials.next()}while(!step.done);
         const {report,owned}=step.value;
         return [owned.count,report.count,...[...owned.byTime,...report.crafts,...report.steady].map(r=>[r.set.items.map(x=>x.id),r.samples.map(x=>x.dps),r.dps,r.floor])]
        })()""",dict(spell=spell,f=dict(mana=500,seconds=10,distance=0,power=0,buff=0,vulnerability=0,crit=0,miss=0,mp5=0,multi=1,mix=[dict(seconds=10,count=10),dict(seconds=90,count=1)])))
        owned_count,total,short,long,fast,steady=result
        self.assertEqual((owned_count,total),(3,6))
        self.assertEqual((short[0],long[0]),([1],[2]))
        self.assertEqual((fast[0],steady[0]),([1,3],[2,3]))
        self.assertGreater(fast[2],steady[2])
        self.assertLess(fast[3],0)
        self.assertGreater(steady[3],0)
        for row in (fast,steady):
            self.assertAlmostEqual(row[3],min(row[1][0]-short[1][0],row[1][1]-long[1][1]))
            self.assertAlmostEqual(row[2],(100*row[1][0]+90*row[1][1])/190)

    def test_workshop_keeps_equal_stat_recipes_and_best_bag_swap_per_set(self):
        spell=next(x for x in level_spells.profile(save(915))['spells'] if x['id']==915)
        result=js('castSequence','spellTalents',"""(()=>{
          const item=(id,slot,power)=>({id,slot,power,mana:0,intellect:0,mp5:0,questIds:[],recipe:id});
          const bag={...item(1,1,8),bag:0,index:1,recipe:null};
          const groups=[{slot:1,options:[item(2,1,16)]},{slot:3,options:[item(3,3,9),item(4,3,9)]}];
          const job=wideSearch([d.spell],d.f,talentEffects({},{}),[bag],groups,'workshop');
          let step;
          do{step=job.trials.next()}while(!step.done);
          const {owned,report}=step.value;
          return [owned.rows[0].dps,report.crafts.map(r=>[r.set.power,r.set.items.map(x=>x.id).sort()])]
        })()""",dict(spell=spell,f=dict(mana=1000,seconds=10,distance=0,power=0,buff=0,
                                        vulnerability=0,crit=0,miss=0,mp5=0)))
        self.assertEqual(result[0],simulate([915],power=8)['dps'])
        self.assertEqual([r[0] for r in result[1]],[25,25,17,17,16])
        self.assertCountEqual([r[1] for r in result[1]],[[2,3],[2,4],[1,3],[1,4],[2]])

    def test_instance_ranking_uses_best_bags_and_reoptimises_for_each_drop_limit(self):
        spell=next(x for x in level_spells.profile(save(915))['spells'] if x['id']==915)
        result=js('castSequence','spellTalents',"""(()=>{
          const item=(id,slot,power)=>({id,slot,power,mana:0,intellect:0,mp5:0,questIds:[]});
          const bag={...item(1,1,8),bag:0,index:1};
          const groups=[{name:'Keep',items:[item(2,1,16),item(3,3,9)]},
            {name:'Caves',items:[item(4,3,12)]},{name:'No gain',items:[item(5,1,7)]}];
          const run=(pin=null,limit=100)=>{
            const job=instanceOutfits([d.spell],d.f,talentEffects({},{}),groups,[bag],pin,limit);
            let step;
            do{step=job.next()}while(!step.done);
            return step.value
          };
          const report=run();
          const rank=(r,n)=>rankInstances(r,n).map(x=>[x.name,x.cost,x.row.set.power]);
          return [report.base.dps,rank(report,1),rank(report,2),rank(run(groups[0].items[0]),1),run(null,1).error]
        })()""",dict(spell=spell,f=dict(mana=1000,seconds=10,distance=0,power=0,buff=0,
                                        vulnerability=0,crit=0,miss=0,mp5=0)))
        self.assertEqual(result[0],simulate([915],power=8)['dps'])
        self.assertEqual(result[1],[['Caves',1,20],['Keep',1,17]])
        self.assertEqual(result[2],[['Keep',2,25],['Caves',1,20]])
        self.assertEqual(result[3],[['Keep',1,16]])
        self.assertIn('Too many',result[4])

    def test_equivalent_partial_outfits_retain_future_quest_and_ring_conflicts(self):
        item=dict(slot=1,id=10,mana=0,power=10,intellect=0,mp5=0,questIds=[52])
        other=dict(item,id=11,questIds=[])
        chest=dict(item,id=12,slot=5,power=20)
        ring=dict(other,id=13,slot=11,power=5,category=4)
        targets=[item,other,chest,dict(chest,id=14,power=0,questIds=[]),
                 ring,dict(ring,slot=12),dict(ring,slot=12,id=16)]
        result=self.outfit(targets)
        # Nine helm/chest combinations minus one quest clash, four legal ring placements.
        self.assertEqual(result['valid'],'32')
        self.assertEqual(result['best']['dps'],simulate([915],power=35)['dps'])
        self.assertEqual({x['id'] for x in result['best']['set']['items']},{11,12,13})
        pinned=self.outfit(targets,pin=0)
        self.assertEqual(pinned['valid'],'8')
        self.assertEqual({x['id'] for x in pinned['best']['set']['items']},{10,13})
        self.assertIn('error',self.outfit(targets,limit=1))

    def test_saved_outfit_filters_reject_bad_ids_unknown_activities_and_duplicates(self):
        result=js('readOutfitFilters','loadOutfitFilters',"""(()=>{
          globalThis.activityNames={crafted:'Crafting',soldBy:'Vendors'};
          const valid={known:false,excluded:['soldBy'],skipped:[99,101]};
          const read=x=>readOutfitFilters(JSON.stringify({...valid,...x}));
          const bad=[{known:0},{mapped:'yes'},{mapped:null},{excluded:['constructor']},{excluded:['soldBy','soldBy']},
             {excluded:['other']},{skipped:[0]},{skipped:[3,3]},{skipped:[2**32]},
             {skipped:['5']},{skipped:[1.5]},{skipped:Array.from({length:2049},(_,i)=>i+1)}];
          return [readOutfitFilters(null),read({}),bad.every(x=>read(x)===null),
                   readOutfitFilters('{'),readOutfitFilters(' '.repeat(33000))]
        })()""",{})
        self.assertEqual(result,[dict(known=True,excluded=[],skipped=[]),
            dict(known=False,excluded=['soldBy'],skipped=[99,101]),True,None,None])

    def test_saved_outfit_filters_rebind_to_fresh_character_catalogue(self):
        result=js('readOutfitFilters','outfitFilterConflict',"""(()=>{
          globalThis.activityNames={drop:'Drops'};
          globalThis.armSkipped=new Map([[1,'Old']]);
          globalThis.excludedActivities=new Set(['old']);
          globalThis.data={lab:{jewellery:[{options:[{id:2,name:'New name'}]}]}};
          globalThis.outfitSave={key:'owner'};
          globalThis.localStorage={getItem:key=>key==='owner'?
            JSON.stringify({known:true,mapped:true,excluded:['drop'],skipped:[2,3]}):null};
          loadOutfitFilters();
          const first=[[...armSkipped],[...excludedActivities],outfitSave.mapped];
          outfitSave.key='other';
          loadOutfitFilters();
          return [first,armSkipped.size,excludedActivities.size,outfitSave.mapped]
        })()""",{})
        self.assertEqual(result,[[[[2,'New name'],[3,'Item']],['drop'],True],0,0,False])

    def test_outfit_changes_include_new_slots_restored_slots_and_bag_variants(self):
        rows=js('outfitChanges','manaLimits',"""(()=>{
          const keep={id:1,slot:5},bag={id:3,slot:6,bag:0,index:1};
          return outfitChanges([keep,bag,{slot:3,id:2}],[keep,{...bag,index:2},{slot:11,id:4}])
            .map(x=>[x.slot,x.old?.id,x.next?.id])
        })()""",{})
        self.assertEqual(rows,[[6,3,3],[3,2,None],[11,None,4]])

    def test_vendor_requirements_are_not_alternative_acquisition_routes(self):
        rows=js('castSequence','spellTalents',"""(()=>{
          const item=(id,...kinds)=>({id,slot:1,sources:kinds.map(kind=>({kind}))});
          const targets=[item(20068,'rep','soldBy'),item(16341,'pvp','soldBy'),
            item(3,'rep','pvp','soldBy'),item(4,'pvp'),item(5,'rep','soldBy','drop')];
          return ['rep','pvp','soldBy','crafted'].map(kind=>
            outfitStock(targets,[],{},true,[],new Set(),new Set([kind])).map(x=>[x.id,x.sourceKinds]))
        })()""",{})
        self.assertEqual(rows[0],[[16341,['pvp','soldBy']],[4,['pvp']]])
        self.assertEqual(rows[1],[[20068,['rep','soldBy']],[5,['rep','soldBy','drop']]])
        self.assertEqual(rows[2],[[4,['pvp']],[5,['rep','drop']]])
        self.assertEqual(rows[3][2],[3,['rep','pvp','soldBy']])

    def test_outfit_activities_filter_sources_without_relaxing_quest_conflicts(self):
        rows=js('castSequence','spellTalents',"""(()=>{
          const item=(id,kinds,questIds=[])=>({id,slot:id,sources:kinds.map(kind=>({kind})),questIds});
          const targets=[item(1,['quest','soldBy'],[7]),item(2,['drop','crafted']),
                         item(3,['crafted','unknown']),item(4,['unknown']),item(5,['quest','drop'],[8])];
          const bags=[{id:6,slot:6,bag:0,index:1}];
          const run=sourced=>outfitStock(targets,bags,{},sourced,[8],new Set(),new Set(['quest','crafted']));
          return [run(true),run(false).map(x=>x.id),targets[0].sources.length]
        })()""",{})
        known,all_ids,original=rows
        self.assertEqual([x['id'] for x in known],[6,1,2])
        self.assertEqual(known[1]['questIds'],[7])
        self.assertEqual(known[1]['sources'],[dict(kind='soldBy')])
        self.assertEqual(known[2]['sourceKinds'],['drop'])
        self.assertEqual(all_ids,[6,1,2,4])
        self.assertEqual(original,2)

    def test_skip_before_profile_grouping_keeps_equal_alternatives_and_owned_items(self):
        result=js('castSequence','spellTalents',"""(()=>{
          const item=(id,slot)=>({id,slot,power:12,intellect:0,mana:0,mp5:0,
                                  questIds:[],sources:[{kind:'drop'}]});
          const targets=[item(1,11),item(1,12),item(2,11),item(2,12)];
          const skipped=new Map([[1,'first'],[3,'bag']]);
          const bags=[{...item(3,8),bag:0,index:1}];
          const run=()=>{
            const stock=outfitStock(targets,bags,{},true,[],skipped);
            const job=armOutfits(d.spells,d.f,talentEffects({},{}),stock);
            let step;do{step=job.next()}while(!step.done);
            return [stock.map(x=>x.id),step.value.best.set.items.map(x=>x.id).sort()]
          };
          const without=run();
          skipped.clear();
          return [without,run()]
        })()""",dict(spells=level_spells.profile(save(915))['spells'],
                     f=dict(mana=1000,seconds=10,distance=0,power=0,buff=0,vulnerability=0,crit=0,miss=0,mp5=0)))
        self.assertEqual(result,[[[3,2,2],[2,3]],[[3,1,1,2,2],[1,2,3]]])

    def test_owned_stats_replace_catalogue_and_hidden_copies_stay_hidden(self):
        items=js('castSequence','spellTalents',"""(()=>{
          const targets=[1,2,3,4,5].map(id=>({id,slot:id,power:100,sources:[{kind:id===5?'unknown':'drop'}]}));
          const bags=[{id:1,slot:1,bag:0,index:3,power:7}];
          const stock={bags:[{id:1},{id:2}],equipped:[{id:3}]};
          return [true,false].map(filter=>outfitStock(targets,bags,stock,filter).map(x=>[x.id,x.power]))
        })()""",{})
        self.assertEqual(items,[[[1,7],[4,100]],[[1,7],[4,100],[5,100]]])

    def test_owned_rewards_can_coexist_but_block_new_quest_choices(self):
        result=js('castSequence','spellTalents',"""(()=>{
          const bags=[{id:1,slot:11,questIds:[8802]},{id:2,slot:12,questIds:[8802]}];
          const targets=[8802,51,52].map(q=>({id:q,slot:2,questIds:[q]}));
          return outfitStock(targets,bags,{},false,[51]).map(x=>[x.id,x.questIds])
        })()""",{})
        self.assertEqual(result,[[1,[]],[2,[]],[52,[52]]])

    def test_budget_levels_prefer_owned_equivalents_and_allow_alternate_copies(self):
        bag=dict(slot=1,id=1,mana=0,power=10,intellect=0,mp5=0,questIds=[],bag=0,index=3)
        new=dict(slot=1,id=2,mana=0,power=10,intellect=0,mp5=0,questIds=[])
        targets=[bag,dict(bag,index=4,power=2),new,dict(new,id=3,slot=5,power=11),
                 dict(new,id=4,slot=7,power=20)]
        for pin in [None,1]:
            result=self.outfit(targets,pin=pin)
            self.assertEqual([b['cost'] for b in result['budgets']],[0,1,2])
            for b,power in zip(result['budgets'],[10,30,41]):
                self.assertEqual(b['row']['dps'],simulate([915],power=power)['dps'])
                self.assertIn(bag,b['row']['set']['items'])
            self.assertEqual(result['valid'],'8' if pin else '16')

    def test_outfit_keeps_trinket_effects_and_large_equivalent_counts(self):
        item=dict(slot=13,id=10,mana=0,power=0,intellect=0,mp5=0,questIds=[])
        result=self.outfit([item,dict(item,id=11)],autoUses=dict(worn={},effects={
            '11':dict(power=175,duration=15000,shared=15000,cooldown=90000)}))
        self.assertEqual(result['best']['trinketActive'],'11')
        identical=[dict(item,slot=s,id=100*s+i) for s in [1,2,3,5,6,7,8,9,10,11,12,15] for i in range(24)]
        result=self.outfit(identical)
        self.assertEqual(result['valid'],str(25**12))
        self.assertEqual(result['best']['set']['items'],[])
        self.assertEqual(result['profiles'],1)

    def test_pairs_filter_shared_rewards_categories_slots_and_ids(self):
        item=dict(slot=11,id=10,mana=0,power=12,intellect=0,mp5=0,questIds=[52],category=3)
        second=dict(item,id=11,slot=12,category=0,questIds=[])
        targets=[item,second,dict(second,id=12,slot=11),dict(second,id=10),
                 dict(second,id=14,category=3),dict(second,id=15,questIds=[52]),
                 dict(second,id=16,questIds=[None])]
        spell=next(x for x in level_spells.profile(save(915))['spells'] if x['id']==915)
        result=js('castSequence','spellTalents',"""(()=>{
          const t=talentEffects({},{}),{rows}=armScores(d.s,d.f,t,d.targets);
          const job=armPairSearch(d.s,d.f,t,rows,rows.find(r=>r.set.items[0]===d.targets[0]));
          for(const _ of job.trials){}
          return job.state
        })()""",dict(s=[spell],targets=targets,
                     f=dict(mana=1000,seconds=10,distance=0,power=0,buff=0,vulnerability=0,crit=0,miss=0,mp5=0)))
        self.assertEqual((result['total'],result['tested'],result['excluded']),(6,1,5))
        pair,=result['top']
        self.assertEqual(pair['set']['items'],[item,second])
        self.assertEqual(pair['dps'],simulate([915],power=24)['dps'])
        self.assertEqual(pair['singles'],[simulate([915],power=12)['dps']]*2)

    def test_swaps_match_separate_runs_and_preserve_equal_stats(self):
        item=dict(slot=1,id=10,mana=0,power=12,intellect=0,mp5=0)
        targets=[item,dict(item,id=11),dict(item,id=12,power=0),dict(item,id=13,power=-1)]
        spell=next(x for x in level_spells.profile(save(915))['spells'] if x['id']==915)
        result=js('castSequence','spellTalents',
                  'armScores(d.s,d.f,talentEffects({},d.rules),d.targets)',
                  dict(s=[spell],rules=level_spells.modifiers()['shaman'],targets=targets,
                       f=dict(mana=1000,seconds=10,distance=0,power=0,buff=0,vulnerability=0,crit=0,miss=0,mp5=0)))
        solo=simulate([915],groups=[[item]])
        self.assertEqual(result['current']['dps'],solo['current']['dps'])
        self.assertEqual([row['set']['items'][0]['id'] for row in result['rows']],[10,11,12])
        self.assertEqual([row['dps'] for row in result['rows']],
                         [solo['rows'][0]['dps']]*2+[solo['current']['dps']])
        self.assertEqual(result['invalid'],[targets[-1]])


class TrinketTests(unittest.TestCase):
    auto=dict(worn={'13':1,'14':2},effects={
        '1':dict(power=175,duration=15000,shared=15000,cooldown=90000),
        '2':dict(power=130,duration=20000,shared=20000,cooldown=120000)})

    def test_automatic_use_shared_timer_and_repeat(self):
        run=simulate([915],autoUses=self.auto,seconds=95,mana=4000)
        self.assertEqual([e['usePower'] for e in run['events']],
                         [175]*5+[130]*8+[0]*22+[175]*3)
        edge=simulate([915],autoUses=self.auto,seconds=15)
        self.assertEqual(edge['events'][-1]['usePower'],130)

    def test_automatic_rest_delays_use_but_preserves_active_effect(self):
        run=chain(mana=500,gap=5,mainCount=4,autoUses=self.auto)
        self.assertEqual([p['events'][0]['usePower'] for p in run['pulls']],[175,175,130,130])
        run=chain(mana=500,gap=40,autoUses=self.auto)
        self.assertEqual([p['events'][0]['usePower'] for p in run['pulls']],[175,130])

    def test_automatic_reward_replaces_only_its_slot(self):
        keys=js('castSequence','spellTalents',"""[[],[{slot:13,id:9}],[{slot:14,id:9}]]
            .map(items=>trinketKey(d,items))""",self.auto)
        self.assertEqual(keys,['1,2','2','1'])

    def test_finish_boundaries_and_reuse(self):
        run=simulate([915],useSource=13,useAt=2.5,useFor=2.5,useEvery=5,usePower=100)
        normal=simulate([915])['events'][0]['amount']
        boosted=simulate([915],power=100)['events'][0]['amount']
        self.assertGreater(boosted,normal)
        self.assertEqual([e['amount'] for e in run['events']],[boosted,normal]*2)
        run=simulate([915],useSource=13,useAt=.93,useFor=4.07,usePower=100)
        self.assertEqual([e['usePower'] for e in run['events']],[100,0,0,0])

    def test_linked_pulls_share_the_clock(self):
        run=chain(mana=500,gap=2,useSource=14,useAt=7.5,useFor=1,usePower=100)
        self.assertEqual([p['events'][0]['usePower'] for p in run['pulls']],[0,100])

    def test_same_stats_different_source(self):
        f=dict(mana=1000,seconds=10,distance=0,power=0,buff=0,vulnerability=0,crit=0,
               miss=0,mp5=0,useFor=10,usePower=100)
        items=[dict(id=100+i,choice=i,slot=slot,power=0,mana=0,mp5=0,intellect=0)
               for i,slot in [(1,13),(1,14),(2,13)]]
        result=js('castSequence','spellTalents','''[13,-2].map(useSource=>{
            const t=talentEffects({},{}),f={...d.f,useSource};
            const owned=compareSpells(d.s,f,t,[]);
            const report=oneUpgrade(d.s,f,t,[],d.items.map(x=>({slot:x.slot,options:[x]})),owned);
            const search=jointSearch(d.s,f,t,report,owned);
            for(const step of search.trials){}
            if(useSource<0&&search.state.best.row.set.items[0]?.choice!==2)throw Error('lost source');
            return d.items.map(x=>report.targets.find(y=>y.item===x).delta)
        })''',dict(s=level_spells.profile(save(915))['spells'],f=f,items=items))
        worn,choice=result
        self.assertLess(worn[0],0)
        self.assertEqual(worn,[worn[0],0,worn[0]])
        self.assertEqual(choice,[0,0,-worn[0]])


class JewelleryPairTests(unittest.TestCase):
    def test_shared_quest_outside_visible_sources(self):
        first=dict(id=21,power=15,questIds=[1,2,3,4],
                   sources=[dict(kind='quest',detail=dict(id=i)) for i in (1,2,3)])
        second=dict(id=22,power=10,sources=[dict(kind='quest',detail=dict(id=4))])
        self.assertFalse(self.compare([first,second])['count'])
        self.assertTrue(self.compare([dict(first,questIds=[1,2,3,5]),second])['count'])
        self.assertFalse(self.compare([dict(first,questIds=[None]),second])['count'])

    def compare(self, options, **setup):
        f=dict(mana=1000,seconds=25,distance=0,power=0,buff=0,vulnerability=0,crit=0,miss=0,mp5=0)
        f.update(setup)
        gear=[dict(slot=slot,options=[dict(dict(slot=slot,power=0,mana=0,mp5=0,intellect=0,sources=[]),**x)
                                      for x in options]) for slot in (13,14)]
        bag=dict(id=10,slot=1,bag=0,index=1,power=2,mana=0,mp5=0,intellect=0)
        return js('castSequence','spellTalents','''(()=>{
            const t=talentEffects({},{}),owned=compareSpells(d.s,d.f,t,poolGroups(d.bags,[]));
            const report=oneUpgrade(d.s,d.f,t,d.bags,d.gear,owned,true);
            const search=jointSearch(d.s,d.f,t,report,owned);
            for(const step of search.trials){}
            return {count:report.pairCount,top:report.rows[0],pairs:report.pairs,
                    joint:search.state.best.row.set.items}
        })()''',dict(s=level_spells.profile(save(915))['spells'],f=f,bags=[bag],gear=gear))

    def test_conflicts_and_bag_swaps(self):
        quest=[dict(kind='quest',detail=dict(id=100))]
        result=self.compare([dict(id=1,power=15,category=3),dict(id=2,power=14,category=3),
                             dict(id=3,power=13,sources=quest),dict(id=4,power=12,sources=quest)])
        self.assertEqual(result['count'],4)
        self.assertEqual([x['id'] for x in result['top']['set']['items']],[1,3,10])
        for row in result['pairs']:
            a,b,bag=row['set']['items']
            self.assertNotEqual(a['id'],b['id'])
            self.assertNotEqual(a['slot'],b['slot'])
            self.assertEqual(bag['bag'],0)

    def test_slot_order_affects_timed_damage(self):
        auto=dict(TrinketTests.auto,worn={})
        result=self.compare([dict(id=2),dict(id=1)],autoUses=auto)
        self.assertEqual(result['count'],1)
        self.assertEqual(result['top']['trinketActive'],'1,2')
        self.assertEqual([x['id'] for x in result['joint']],[1,2,10])

    def test_bag_pairs_retain_activation_order_and_exclude_conflicting_targets(self):
        bags=[dict(id=i,slot=slot,bag=0,index=i,category=10+i,power=0,mana=0,mp5=0,intellect=0)
              for slot in (13,14) for i in (2,1)]
        f=dict(mana=1000,seconds=25,distance=0,power=0,buff=0,vulnerability=0,
               crit=0,miss=0,mp5=0,autoUses=dict(TrinketTests.auto,worn={}))
        result=js('castSequence','spellTalents',"""(()=>{
            const t=talentEffects({},{}),owned=compareSpells(d.s,d.f,t,poolGroups(d.bags,[]));
            const gear=[13,14].map(slot=>({slot,options:[1,2,3].map(id=>({
              slot,id,category:id===3?11:id+10,power:50,intellect:0,mp5:0,mana:0,sources:[]
            }))}));
            const report=oneUpgrade(d.s,d.f,t,d.bags,gear,owned,true);
            const reward={...gear[0].options[2],choice:1};
            const choices=oneUpgrade(d.s,d.f,t,d.bags,[{slot:13,options:[reward]}],owned);
            return [owned.rows.map(x=>x.trinketActive),report.targets.map(x=>x.item.id),
                    report.pairCount,[...report.profiles.values()].map(x=>x.set.items.map(i=>i.id)),
                    [...choices.profiles.values()].map(x=>x.set.items.map(i=>i.id))]
        })()""",dict(s=level_spells.profile(save(915))['spells'],bags=bags,f=f))
        active,targets,count,profiles,rewards=result
        self.assertEqual(active[0],'1,2')
        self.assertIn('2,1',active)
        self.assertEqual(len(active),7)
        self.assertEqual(targets,[3,3])
        self.assertEqual(count,0)
        for rows in (profiles,rewards):
            self.assertIn([3,2],rows)
            self.assertNotIn([3,1],rows)

    def test_pair_overflow_keeps_complete_single_search(self):
        result=js('castSequence','spellTalents','''(()=>{
            const f={seconds:3,mana:1000,power:0,mp5:0,distance:0,crit:0,miss:0,buff:0,vulnerability:0};
            const t=talentEffects({},{});
            const bags=[1,2,3,5,6,7,8,9].map((slot,i)=>({slot,id:slot,bag:0,index:i,
                power:2**i,mana:0,mp5:0,intellect:0}));
            const gear=[11,12].map(slot=>({slot,options:Array.from({length:14},(_,i)=>({
                slot,id:100+i,mana:i+1,mp5:i*i,power:0,intellect:0,sources:[]}))}));
            const owned=compareSpells(d,f,t,poolGroups(bags,[]));
            const report=oneUpgrade(d,f,t,bags,gear,owned,true);
            return [report.pairLimit,report.pairCount,report.count,report.profiles.size,report.targets.length]
        })()''',level_spells.profile(save(915))['spells'])
        self.assertEqual(result,[True,0,29*256,14*256,28])


class AcquisitionTests(unittest.TestCase):
    def plan(self, items, checked=(), effort=(), **options):
        f=dict(mana=60,seconds=10,distance=0,power=0,buff=0,vulnerability=0,crit=0,miss=0,mp5=0)
        f.update(options)
        return js('castSequence','spellTalents',
                  'acquisitionOrder(d.items,d.spells,d.f,talentEffects({},{}),new Set(d.checked),d.effort)',
                  dict(items=items,checked=checked,effort=effort,spells=level_spells.profile(save(915))['spells'],f=f))

    @staticmethod
    def item(slot,mana=0,power=0,**rest):
        return dict(id=slot,slot=slot,mana=mana,power=power,mp5=0,intellect=0,**rest)

    def test_bulk_craft_respects_activity_filters_even_for_known_recipes(self):
        result=js('trailRecipes','gearChecklist',"""(()=>{
            globalThis.data={crafts:{recipes:d}};
            globalThis.gearTrail={checked:new Set(),steps:[
              {item:{id:11,sourceKinds:['drop']}},{item:{id:12,sourceKinds:['crafted']}},
              {item:{id:13,sourceKinds:[]}},{item:{id:14}}]};
            return trailRecipes()
        })()""",[dict(id=i,learned=True,output_item_id=i+10) for i in range(1,5)])
        self.assertEqual(result,[2,4])

    def test_bulk_craft_skips_hidden_alternatives_owned_and_collected(self):
        recipes=[dict(id=i,learned=True,output_item_id=i+10,ambiguous_output=i==1)
                 for i in range(1,5)]
        result=js('trailRecipes','gearChecklist',"""(()=>{
            globalThis.data={crafts:{recipes:d}};globalThis.gearTrail={checked:new Set([2]),
                steps:[{item:{id:11}},{item:{id:12,bag:0}},{item:{id:13}},{item:{id:14}}]};
            return trailRecipes()
        })()""",recipes)
        self.assertEqual(result,[4])

    def test_two_mana_changes_beat_greedy_power_first(self):
        power=self.item(1,power=8)
        mana=self.item(2,mana=30)
        bag=self.item(3,mana=30,bag=0,index=4)
        result=self.plan([power,mana,bag])
        steps=result['steps']
        self.assertEqual([s['item'] for s in steps],[bag,mana,power])
        self.assertEqual([result['baseline'],steps[0]['dps'],steps[1]['dps']],[7.4,7.4,14.8])
        self.assertAlmostEqual(steps[-1]['dps'],simulate([915],mana=120,power=8)['dps'])
        self.assertAlmostEqual(sum(s['gain'] for s in steps),steps[-1]['dps']-7.4)

    def test_bulk_craft_opens_first_recipe_in_revised_order(self):
        result=js('trailRecipes','gearChecklist',"""(()=>{
            const steps=d.map(r=>({item:{id:r.output_item_id}}));
            globalThis.data={crafts:{recipes:d}};
            globalThis.gearTrail={checked:new Set([0]),steps,plan:{steps:[steps[2],steps[1]]}};
            return trailRecipes()
        })()""",[dict(id=i,learned=True,output_item_id=i+10) for i in range(1,4)])
        self.assertEqual(result,[3,2])

    def test_time_weighted_order_and_immediate_swap(self):
        items=[self.item(1,power=20),self.item(2,power=5)]
        self.assertEqual(self.plan(items)['steps'][0]['index'],0)
        for effort in ([10,1],[2,0]):
            plan=self.plan(items,effort=effort)
            self.assertEqual([s['index'] for s in plan['steps']],[1,0])
            self.assertEqual(plan['steps'][-1]['dps'],self.plan(items)['steps'][-1]['dps'])

    def test_instant_bags_first_and_strongest_swap_breaks_tie(self):
        items=[self.item(1,power=100),self.item(2,power=5,bag=1),self.item(3,power=20,bag=0)]
        plan=self.plan(items,effort=[2,0,0])
        self.assertEqual([step['index'] for step in plan['steps']],[2,1,0])
        self.assertEqual(self.plan(items,effort=[2,2,2])['steps'][0]['index'],0)

    def test_route_plan_only_offers_profitable_prefix_from_original_save(self):
        result=js('trailBagSteps','gearChecklist',"""(()=>{
            const steps=[11,10,14,13,20,40].map((dps,i)=>({dps,item:{id:i,bag:i===4?null:0}}));
            const take=(steps,checked=[],baseline=10)=>trailBagSteps({steps,baseline},new Set(checked)).map(s=>s.item.id);
            return [take(steps),take(steps,[0]),take(steps,[],14),take(steps.slice(4)),trailBagSteps(null,new Set())]
        })()""",{})
        self.assertEqual(result,[[0,1,2],[],[],[],[]])

    def test_collection_changes_baseline_and_keeps_original_indexes(self):
        items=[self.item(1,power=8),self.item(2,mana=30),self.item(3,mana=30)]
        plan=self.plan(items,checked=[2])
        self.assertEqual(plan['baseline'],7.4)
        self.assertEqual([s['index'] for s in plan['steps']],[1,0])
        self.assertEqual(plan['steps'][0]['dps'],14.8)
        complete=self.plan(items,checked=[1,2,0])
        self.assertEqual(complete,dict(baseline=plan['steps'][-1]['dps'],steps=[]))
        invalid=[self.item(1,power=-5),self.item(2,power=8)]
        self.assertIsNone(self.plan(invalid,checked=[0]))
        self.assertEqual(self.plan(invalid,checked=[1])['steps'][0]['index'],0)

    def test_trail_keeps_quest_source_without_guide(self):
        result=js('trailRecipes','bindJointSearch',"""(()=>{
            globalThis.data={views:{},crafts:{recipes:[]},lab:{rewards:{id:126}}};
            globalThis.gearTrail={steps:[{item:d}],priority:[],checked:new Set(),effort:[]};
            Object.assign(globalThis,{book:{},names:{11:'Ring 1'},L:22,
                esc:String,signed:String,btn:()=>'',tag:String,opts:()=>'',recipeActions:()=>''});
            return gearChecklist()
        })()""",self.item(11,name='Test Band',choice=2,replaces=1319))
        self.assertIn('Quest #126 · choice 2',result)
        self.assertIn('Ring 1 · Replaces Item #1319',result)
        self.assertNotIn('Source unknown',result)

    def test_ten_bag_swaps_and_one_ring_reward(self):
        items=[self.item(i,power=1,bag=0) for i in (1,2,3,15,5,9,10,6,7,8)]
        items.append(self.item(11,power=1,choice=2))
        steps=self.plan(items)['steps']
        self.assertEqual(sorted(step['index'] for step in steps),list(range(11)))
        self.assertIsNone(self.plan(items+[self.item(12,power=1)]))
        items[-1]=self.item(11,power=1)
        items.append(self.item(12,power=1))
        self.assertEqual(len(self.plan(items)['steps']),12)
        items.extend([self.item(13,power=1,bag=0),self.item(14,power=1,bag=0)])
        self.assertEqual(len(self.plan(items)['steps']),14)
        self.assertIsNone(self.plan(items+[self.item(16,power=1)]))

    def test_invalid_prefix_does_not_hide_valid_path(self):
        first=self.item(1,power=-4,mana=60)
        second=self.item(2,power=5)
        result=self.plan([first,second])
        self.assertEqual([s['item'] for s in result['steps']],[second,first])
        self.assertIsNone(self.plan([first,self.item(2,power=5,mana=-60)]))
        self.assertIsNone(self.plan([first,self.item(1,power=10)]))


class WideSearchTests(unittest.TestCase):
    def test_paths_use_equal_prefixes_and_independent_gear_and_orders(self):
        result=js('castSequence','spellTalents',"""(()=>{
          const f={mana:120,seconds:12,distance:0,power:0,buff:0,vulnerability:0,crit:0,miss:0,mp5:0};
          const tree={points_spent:0,trees:[{nodes:['Focus','Shock'].map((name,i)=>({
            name,definition_id:i+1,rank:0,row:0,max_rank:5,prerequisite:null}))}]};
          const plans=[{steps:[1,1]},{steps:[]},{steps:[2]}];
          const rules={Focus:[{kind:'cost',ranks:[-50,-99],spells:['Lightning Bolt']}],
                       Shock:[{kind:'direct',ranks:[200],spells:['Earth Shock']}]};
          const item=(id,power,mana)=>({id,slot:1,power,mana,mp5:0,intellect:0,sources:[]});
          const bags=[item(1,25,0),item(2,0,120)].map(x=>({...x,bag:0,index:x.id}));
          const targets=[{slot:1,options:[item(3,60,0)]}];
          const pool=(order,t)=>wideSearch(order,f,t,bags,targets,'single');
          const run=n=>pathGearSearch(tree,plans,n,rules,d,f,{count:4,skipped:0},pool);
          try{run(2);return null}catch(e){if(!e.message.includes('budget'))throw e}
          const {state,trials}=run(1);
          for(const _ of trials){}
          return state.results.map((r,i)=>{
            const t=talentEffects([{}, {Focus:1}, {Shock:1}][i],rules);
            const scores=[...spellOrders(d)].map(order=>{
              const owned=compareSpells(order,f,t,poolGroups(bags,[]));
              const all=oneUpgrade(order,f,t,bags,targets,owned);
              return [owned.current.dps,owned.rows[0].dps,all.rows[0].dps]
            });
            return [r.i,r.steps,['equipped','owned','best'].map(k=>r[k].dps),
                    [0,1,2].map(j=>Math.max(...scores.map(s=>s[j])))]
          })
        })()""",level_spells.profile(save(915,8045))['spells'],extra=[('talentState','talentSearch')])
        self.assertEqual([r[:2] for r in result],[[-1,[]],[0,[1]],[2,[2]]])
        for _,_,actual,expected in result:
            self.assertEqual(actual,expected)
        self.assertEqual(len({r[2][2] for r in result}),3)

    def test_all_pools_match_quick_search(self):
        result=js('castSequence','spellTalents',"""(()=>{
          const f={mana:120,seconds:10,distance:0,power:0,buff:0,vulnerability:0,
            crit:0,miss:0,mp5:0,mix:[{seconds:3,count:2},{seconds:10,count:1}]};
          const t=talentEffects({},{}),item=(id,slot,power,mana=0)=>({id,slot,power,mana,mp5:0,intellect:0,sources:[]});
          const bags=[item(1,1,5),item(2,1,0,120),item(3,8,10,-160),item(4,11,1),item(4,12,1)]
            .map(x=>({...x,bag:0,index:x.id}));
          const owned=compareSpells(d,f,t,poolGroups(bags,[]));
          const jewels=[11,12].map(slot=>({slot,options:[item(23,slot,12),item(21,slot,20),item(4,slot,25)]}));
          const gear=[{slot:1,options:[item(8,1,7)]},{slot:5,options:[item(9,5,8)]}];
          const ids=r=>r.set.items.map(x=>[x.id,x.slot]);
          const summary=r=>[r.count,r.skipped,r.rows[0].dps,ids(r.rows[0]),r.byTime.map(ids),
            r.targets?.map(x=>[x.item.id,x.slot,x.delta]),r.pairCount||0,r.pairs?.map(ids)||[]];
          return ['bags','all','single','pairs'].map(mode=>{
            const targets=mode==='pairs'?jewels:gear;
            const quick=mode==='bags'?owned:mode==='all'?compareSpells(d,f,t,poolGroups(bags,gear)):
              oneUpgrade(d,f,t,bags,targets,owned,mode==='pairs');
            const {trials}=wideSearch(d,f,t,bags,targets,mode);
            let n;do{n=trials.next()}while(!n.done);
            function joint(report,carried,stream){
              const {state,trials}=jointSearch(d,f,t,report,carried,stream);
              for(const _ of trials){}
              return ['best','owned','equipped'].map(k=>{
                const r=state[k];
                return [r.dps,r.order.map(x=>x.id),ids(r.row)]
              })
            }
            const full=n.value;
            return [summary(quick),summary(full.report),summary(owned),summary(full.owned),
              joint(quick,owned),joint(full.report,full.owned,(order,t)=>wideSearch(order,f,t,bags,targets,mode))]
          })
        })()""",level_spells.profile(save(915,8045))['spells'])
        for quick,wide,owned,carried,small,stream in result:
            self.assertEqual(small,stream)
            self.assertEqual(quick,wide)
            self.assertEqual(owned,carried)

    def test_full_search_beyond_profile_limit(self):
        result=js('castSequence','spellTalents',"""(()=>{
          const f={mana:60,seconds:3,distance:0,power:0,buff:0,vulnerability:0,crit:0,miss:0,mp5:0};
          const bags=[1,2,3,5,6].flatMap((slot,i)=>Array.from({length:7},(_,j)=>({
            id:i*7+j+1,slot,bag:i,index:j+1,power:(j+1)*8**i,mp5:0,intellect:0,mana:0
          })));
          const t=talentEffects({},{}),{state,trials}=wideSearch(d,f,t,bags,[],'bags');
          let n;do{n=trials.next()}while(!n.done);
          const {owned}=n.value;
          return [state.checked,owned.count,owned.rows[0].power,owned.rows[0].set.items.map(x=>x.index),
                  owned.rows.length,owned.current.power]
        })()""",level_spells.profile(save(915))['spells'])
        self.assertEqual(result,[32768,32768,32767,[7]*5,2,0])


class JointSearchTests(unittest.TestCase):
    def search(self, *, tie=False, multi=0):
        data=dict(s=level_spells.profile(save(403,915,8042))['spells'],
                  f=dict(mana=60,seconds=10,distance=0,power=0,buff=0,vulnerability=0,
                         crit=0,miss=0,mp5=0,multi=multi,shortCount=0,longCount=0,mainCount=2,gap=0),
                  bags=[dict(id=1,slot=8,bag=0,power=8,mana=0,mp5=0,intellect=0),
                        dict(id=2,slot=8,bag=0,power=0,mana=120,mp5=0,intellect=0)],
                  gear=[dict(slot=1,options=[dict(id=3,power=0 if tie else 10,mana=0,mp5=0,intellect=0)])])
        return js('castSequence','spellTalents','''(()=>{
            d.f.mix=fightMix(d.f);
            const t=talentEffects({},{}),priority=d.s.filter(s=>s.id===8042);
            const owned=compareSpells(priority,d.f,t,poolGroups(d.bags,[]));
            const report=oneUpgrade(priority,d.f,t,d.bags,d.gear,owned);
            const {state,trials}=jointSearch(d.s,d.f,t,report,owned);
            for(const _ of trials){}
            // Independent enumeration of the six sets and seven legal orders.
            const spells=Object.fromEntries(d.s.map(s=>[s.id,s]));
            let expected=0;
            for(const bag of [null,...d.bags])for(const target of [null,...d.gear[0].options]){
                for(const ids of [[403],[915],[8042],[403,8042],[915,8042],[8042,403],[8042,915]]){
                    const f={...d.f,mana:60+(bag?.mana||0),power:(bag?.power||0)+(target?.power||0)};
                    expected=Math.max(expected,fightScore(ids.map(id=>spells[id]),f,t).dps)
                }
            }
            const view=x=>[x.row.set.items.map(i=>i.id),x.order.map(s=>s.id),x.dps];
            return {done:state.done,expected,best:view(state.best),owned:view(state.owned),
                    equipped:view(state.equipped),initial:report.rows[0].set.items.map(i=>i.id)}
        })()''',data)

    def test_joint_talents_match_exhaustive_gear_and_rank_search(self):
        payload=dict(s=level_spells.profile(save(403,915))['spells'],
                     rules=level_spells.modifiers()['shaman'],
                     f=dict(mana=60,seconds=10,distance=0,power=0,buff=0,
                            vulnerability=0,crit=0,miss=0,mp5=0),
                     bag=dict(id=1,slot=8,bag=0,power=0,mana=120,mp5=0,intellect=0),
                     target=dict(id=2,slot=1,power=10,mana=0,mp5=0,intellect=0))
        result=js('castSequence','spellTalents',"""(()=>{
          const t=talentEffects({},d.rules),choices=[{ranks:{Concussion:1}},{ranks:{}}];
          const bags=[d.bag],owned=compareSpells(d.s.slice(0,1),d.f,t,[bags]);
          const report=oneUpgrade(d.s.slice(0,1),d.f,t,bags,[{slot:1,options:[d.target]}],owned);
          const {state,trials}=jointBuildSearch(d.s,d.f,t,report,owned,choices,d.rules);
          for(const _ of trials){}
          const expected=[0,0,0];
          for(const mana of [60,180])for(const power of [0,10])for(const s of d.s){
            for(const build of [t,...choices.map(c=>talentEffects(c.ranks,d.rules))]){
              const score=fightScore([s],{...d.f,mana,power},build).dps;
              if(!power&&mana===60)expected[0]=Math.max(expected[0],score);
              if(!power)expected[1]=Math.max(expected[1],score);
              expected[2]=Math.max(expected[2],score)
            }
          }
          return {done:state.done,expected,actual:[state.equipped,state.owned,state.best].map(r=>r.dps),
            index:state.best.index,gain:state.best.dps-state.saved.best.dps}
        })()""",payload)
        self.assertEqual(result['done'],24)
        self.assertEqual(result['actual'],result['expected'])
        self.assertEqual(result['index'],0)
        self.assertGreater(result['gain'],0)

    def test_talent_transfer_rebuilds_intellect_and_keeps_saved_on_ties(self):
        payload=dict(s=level_spells.profile(save(915))['spells'],
                     rules=level_spells.modifiers()['shaman'],
                     f=dict(mana=29,seconds=3,distance=0,power=0,buff=0,
                            vulnerability=0,crit=0,miss=0,mp5=0),
                     bag=dict(id=1,slot=8,bag=0,power=0,mana=30,mp5=0,intellect=2))
        result=js('castSequence','spellTalents',"""(()=>{
          const t=talentEffects({'Ancestral Knowledge':2},d.rules);
          const options=[{ranks:{'Ancestral Knowledge':1,Concussion:1}}];
          const evaluate=build=>compareSpells(d.s,d.f,build,[[d.bag]]);
          const owned=evaluate(t);
          function run(fail,stream){
            const {state,trials}=jointBuildSearch(d.s,d.f,t,owned,owned,options,d.rules,build=>{
              const rows=evaluate(build);
              return fail?null:{owned:rows,report:rows}
            },stream?(order,build)=>wideSearch(order,d.f,build,[d.bag],[],'bags'):null);
            for(const _ of trials){}
            return [state.best.index,state.equipped.index,state.best.dps,state.error]
          }
          return [run(false),run(true),run(true,true)]
        })()""",payload)
        self.assertEqual(result[0],result[2])
        self.assertEqual(result[0][:2],[-1,-1])
        self.assertAlmostEqual(result[0][2],74/3)
        self.assertIn('limit',result[1][3])

    def test_joint_tie_does_not_track_a_hidden_swap(self):
        payload=dict(s=level_spells.profile(save(915))['spells'],
                     rules=level_spells.modifiers()['shaman'],
                     f=dict(mana=1177,seconds=50,distance=0,power=0,buff=0,
                            vulnerability=0,crit=0,miss=0,mp5=0),
                     item=dict(id=1,slot=8,power=0,mana=30,mp5=0,intellect=2))
        result=js('castSequence','spellTalents',"""(()=>{
          const t=talentEffects({},d.rules);
          return [false,true].map(inBag=>{
            const owned=compareSpells(d.s,d.f,t,inBag?[[{...d.item,bag:0}]]:[]);
            const report=inBag?owned:compareSpells(d.s,d.f,t,[[d.item]]);
            const {state,trials}=jointBuildSearch(d.s,d.f,t,report,owned,[{ranks:{Convection:1}}],d.rules);
            for(const _ of trials){}
            return [state.saved.best.dps,state.best.dps,state.best.index,state.best.row.set.items]
          })
        })()""",payload)
        self.assertEqual(result,[[29.6,29.6,0,[]]]*2)

    def test_lower_rank_search_recovers_discarded_bag_pair(self):
        result=self.search()
        self.assertEqual(result['initial'],[3,1])
        self.assertEqual(result['done'],42)
        self.assertEqual(result['best'][:2],[[3,2],[915]])
        self.assertEqual(result['owned'],[[2],[915],22.2])
        self.assertEqual(result['equipped'],[[],[915],7.4])
        self.assertEqual(result['best'][2],result['expected'])

    def test_use_priority_keeps_the_recommended_copy(self):
        data=dict(s=level_spells.profile(save(915,8045))['spells'],
                  f=dict(mana=60,seconds=3,distance=0,power=0,buff=0,vulnerability=0,crit=0,miss=0,mp5=0),
                  bags=[dict(id=i+1,bag=0,index=i+1,slot=8,power=10,mana=30*i,intellect=2*i,mp5=0) for i in range(2)])
        result=js('castSequence','spellTalents','''(()=>{
            const t=talentEffects({},{}),groups=poolGroups(d.bags,[]);
            const owned=compareSpells(d.s.filter(s=>s.id===8045),d.f,t,groups);
            const {state,trials}=jointSearch(d.s,d.f,t,owned,owned);
            for(const _ of trials){}
            const repeat=compareSpells(state.best.order,d.f,t,groups);
            return [state.best.row.set.items[0].index,repeat.rows[0].set.items[0].index]
        })()''',data)
        self.assertEqual(result,[1,1])

    def test_ties_prefer_owned_and_share_profiles(self):
        for mode in (0,1,2):
            result=self.search(tie=True,multi=mode)
            self.assertEqual(result['done'],21)
            self.assertEqual(result['best'],result['owned'])
            self.assertEqual(result['best'][2],result['expected'])


class CastPaceTests(unittest.TestCase):
    def test_delay_changes_gear_winner_at_projectile_deadline(self):
        groups=[[dict(id=i,slot=8,power=p,mana=m,mp5=0,intellect=0)
                 for i,p,m in [(1,10,0),(2,0,60)]]]
        def winner(ms):
            result=simulate([915],groups=groups,mana=60,seconds=5.6,distance=10,castGap=ms)
            return result['rows'][0]['set']['items'][0]['id']
        self.assertEqual(winner(100),2)
        self.assertEqual(winner(101),1)

    def test_global_cooldown_and_rest_overlap(self):
        result=simulate([8042,915],castGap=250,seconds=5)
        self.assertEqual([e['time'] for e in result['events']],[0,1750])
        for gap,start in [(0,2750),(.1,2750),(.5,3000)]:
            pulls=chain(mana=120,seconds=2.75 if gap==0 else 2.5,gap=gap,castGap=250)['pulls']
            if gap==.1:
                self.assertFalse(pulls[1]['events'])
            else:
                self.assertEqual(pulls[1]['events'][0]['time'],start)

    def test_recorded_pace_uses_adjacent_successes_and_saved_cast_time(self):
        def fight(times,targets=1,ranks_match=True):
            row=dict(targets=targets,casts=[dict(id=915 if t>=0 else 999,ms=abs(t)) for t in times])
            if ranks_match is not None:
                row['ranks_match']=ranks_match
            return row
        data=dict(spells=level_spells.profile(save(915))['spells'],
                  rules=level_spells.modifiers()['shaman'],
                  fights=[fight([100,2200,4400,6700,8600,14000]),
                          fight([0,2100,4200,6300],2),fight([0,-900,2100,4500]),
                          fight([100,2200,4400,6700],1,False),
                          fight([100,2200,4400,6700],1,None)])
        result=js('castSequence','spellTalents',"""(()=>{
          const t=talentEffects({'Elemental Alacrity':3},d.rules);
          return [recordedPace(d.fights,d.spells,t),recordedPace(d.fights.slice(1),d.spells,t),
                  recordedPace(d.fights.slice(3),d.spells,t)]
        })()""",data)
        self.assertEqual(result,[dict(ms=250,count=4,pulls=2),dict(ms=None,count=1,pulls=1),
                                 dict(ms=None,count=0,pulls=0)])

    def test_shared_cooldown_absorbs_gap(self):
        result=simulate([8042],castGap=300,seconds=7)
        self.assertEqual([e['time'] for e in result['events']],[0,6000])


class DamageTrialTests(unittest.TestCase):
    def sample(self, spell, **options):
        snapshot=save(spell)
        if spell==133:
            snapshot['sections']['stats']['class']='MAGE'
        spells=[s for s in level_spells.profile(snapshot)['spells'] if s['id']==spell]
        f=dict(mana=1000,seconds=2.5,distance=0,power=0,buff=0,vulnerability=0,crit=0,miss=0,mp5=0)
        f.update(options)
        return js('castSequence','spellTalents',"""(()=>{
          const {s,f}=d,t=talentEffects({},{});
          const plan=damageRolls(s,f,t),draw=damageTrials(plan,0x51a7e);
          const values=Array.from({length:20000},draw);
          return {expected:fightScore(s,f,t).dps,...trialSummary(values),
            same:damageTrials(plan,0x51a7e)()===values[0],casts:plan.rolls.length,
            zero:values.filter(v=>!v).length,seconds:plan.seconds}
        })()""",dict(s=spells,f=f))

    def test_direct_and_tick_criticals_use_independent_rates(self):
        for direct,periodic in [(0,100),(100,0),(0,0)]:
            result=self.sample(8052,seconds=9,crit=30,rankCrit={
                '8052':dict(direct=direct,periodic=periodic)})
            expected=(55*(1+direct/200)+36*(1+periodic/200))/9
            self.assertAlmostEqual(result['expected'],expected)
            self.assertAlmostEqual(result['mean'],expected)
        fire=self.sample(133,seconds=12,miss=30,crit=80,rankCrit={'133':dict(direct=10,periodic=95)})
        self.assertAlmostEqual(fire['mean'],fire['expected'],delta=.08)

    def test_one_cast_distribution(self):
        result=self.sample(915,miss=25,crit=50)
        self.assertTrue(result['same'])
        self.assertEqual([result[k] for k in ('low','median','high')],[0,74/2.5,111/2.5])
        self.assertAlmostEqual(result['mean'],74*.75*1.25/2.5,delta=.4)

    def test_periodic_ticks_share_a_hit_roll_and_keep_timed_modifiers(self):
        result=self.sample(8052,seconds=9,miss=50,crit=20,phaseAt=3,phaseFor=3,phaseTaken=200,
                           effects=dict(infusion=dict(value=20,mask=4,duration=6000)))
        self.assertAlmostEqual(result['zero']/20000,.5,delta=.015)
        self.assertAlmostEqual(result['mean'],(55*1.2+12*2*1.2+12*2)*.5*1.1/9,delta=.2)

    def test_fireball_replacement_is_local_to_each_independent_pull(self):
        result=self.sample(133,miss=50,phaseAt=3.5,phaseFor=1,phaseTaken=200,
                           multi=1,mix=[dict(seconds=4,count=3)])
        self.assertEqual(result['seconds'],12)
        self.assertEqual(result['casts'],6)
        self.assertAlmostEqual(result['mean'],19.3/4,delta=.06)
        self.assertAlmostEqual(result['expected'],19.3/4,places=5)

    def test_chain_keeps_mana_and_rest_across_pulls(self):
        for recovery,casts in [(0,1),(60,2)]:
            result=self.sample(915,multi=2,mana=60,mix=[dict(seconds=3,count=2,gap=1)],restMana=recovery)
            self.assertEqual(result['casts'],casts)
            self.assertAlmostEqual(result['median'],74*casts/6)
            self.assertEqual(result['median'],result['expected'])


class RecordedAccuracyTests(unittest.TestCase):
    def test_critical_rates_match_rank_effect_and_saved_talents(self):
        result=js('castSequence','spellTalents',"""(()=>{
          const hits={8052:{direct:{count:20,critical:0},periodic:{count:19,critical:19}},
                      915:{direct:{count:10,critical:3}}};
          const a={targets:1,hits,ranks_match:true};
          const fights=[a,{...a,targets:2},{...a,ranks_match:false},{targets:1,hits},
                        {...a,hits:{915:{direct:{count:10,critical:1}}}}];
          const saved={mods:{'Flame Shock':{crit:5},'Lightning Bolt':{crit:2}}};
          const {rates}=spellCriticals(fights,d,saved);
          const score=(id,crit,moonkin=0)=>{
            const f={mana:1000,seconds:id===915?3:9,distance:0,power:0,buff:0,vulnerability:0,
                     crit:10,miss:0,mp5:0,rankCrit:rates,effects:{moonkin:{value:moonkin}}};
            const spell=d.find(s=>s.id===id);
            return castSequence([spell],f,{mods:{[spell.name]:{crit}}}).total
          };
          return [rates,score(8052,5),score(8052,0),score(915,2),score(915,5,3),
                  spellCriticals(fights,d,null).rates]
        })()""",level_spells.profile(save(915,8052))['spells'])
        self.assertEqual(result[0],{'8052':{'direct':-5},'915':{'direct':18}})
        self.assertAlmostEqual(result[1],55+36*1.075)
        self.assertAlmostEqual(result[2],55+36*1.05)
        self.assertAlmostEqual(result[3],74*1.10)
        self.assertAlmostEqual(result[4],74*1.13)
        self.assertEqual(result[5],{})


    def test_only_matched_single_target_events_adjust_hit_talents(self):
        result=js('castSequence','spellTalents',"""(()=>{
          const hits={915:{direct:{count:17,critical:2},periodic:{count:8,critical:0}},
                      8045:{direct:{count:19,critical:1}}};
          const failures={915:{MISS:1,RESIST:2,IMMUNE:6,ABSORB:1}};
          const fights=[{targets:1,hits,failures,ranks_match:true},{targets:2,hits,failures,ranks_match:true},
                        {targets:1,hits},{targets:1,hits,failures,ranks_match:false},{targets:1,hits,failures}];
          const saved={mods:{'Lightning Bolt':{hit:3}}};
          const {rows,rates}=spellOutcomes(fights,d,saved);
          const score=(hit,id=915)=>{
            const f={mana:1000,seconds:3,distance:0,power:0,buff:0,vulnerability:0,
                     crit:0,miss:40,mp5:0,rankMiss:rates};
            return castSequence(d.filter(s=>s.id===id),f,{mods:{'Lightning Bolt':{hit}}}).total
          };
          return [rates,rows.find(r=>r.s.id===915).sample,score(3),score(5),score(0,8045),
                  spellOutcomes(fights,d,null).rates]
        })()""",level_spells.profile(save(915,8045))['spells'])
        self.assertEqual(result[:2],[{'915':18},20])
        self.assertAlmostEqual(result[2],74*.85)
        self.assertAlmostEqual(result[3],74*.87)
        self.assertAlmostEqual(result[4],71.5*.6)
        self.assertEqual(result[5],{})


class TargetAbsenceTests(unittest.TestCase):
    def test_flight_movement_and_instant_fallback(self):
        result=simulate([915],awayAt=3,awayFor=1,distance=10,motion=1,moveAt=5,moveFor=1)
        self.assertEqual([e['time'] for e in result['events']],[6000])
        self.assertEqual(result['mana'],940)
        result=simulate([915,8045],awayAt=2.5,awayFor=1)
        self.assertEqual([(e['id'],e['time']) for e in result['events']][:2],[(8045,0),(915,3500)])

    def test_ticks_keep_their_original_schedule(self):
        result=simulate([8052],seconds=9,awayAt=3,awayFor=3,phaseAt=3,phaseFor=4,phaseTaken=200,rolls=[])
        self.assertEqual(result['total'],55+12*2+12)
        self.assertEqual(result['events'][0]['lostTicks'],1)
        self.assertEqual(result['events'][0]['phaseTicks'],1)
        fire=simulate([133],seconds=4,miss=50,awayAt=3.5,awayFor=.5,rolls=[])
        self.assertAlmostEqual(fire['total'],18.8,places=5)

    def test_resets_per_pull_and_respects_merged_windows(self):
        pulls=chain(gap=1,mana=120,seconds=4,awayAt=0,awayFor=1.5)
        self.assertEqual([p['total'] for p in pulls['pulls']],[74,74])
        result=simulate([915],awayAt=0,awayFor=2,awayEvery=1)
        self.assertEqual((result['events'],result['mana']),([],1000))
        self.assertEqual(simulate([915],awayAt=10,awayFor=1)['total'],222)
        self.assertEqual(simulate([915],awayAt=2.5,awayFor=0)['total'],296)

    def test_downtime_switches_best_gear_from_mana_to_power(self):
        items=[AcquisitionTests.item(1,power=8),AcquisitionTests.item(2,mana=60)]
        def winner(duration):
            report=simulate([915],groups=[items],mana=60,awayAt=4,awayFor=duration)
            return report['rows'][0]['set']['items'][0]['id']
        self.assertEqual([winner(0),winner(6)],[2,1])

    def test_openings_match_discrete_clock(self):
        # All boundaries are on the 100 ms grid. Exhaust every possible start time.
        result=js('castSequence','spellTalents',"""(()=>{
          const end=10000,begin=1300;
          for(const every of [0,2,3,5])for(const length of [1,2,3])
          for(const cast of [0,1000,2500])for(const flight of [0,500])
          for(const from of [0,1700,3200,4000,6200]){
            const away=absencePlan({awayAt:2,awayFor:length,awayEvery:every});
            const move=movementPlan({motion:2,moveAt:1,moveFor:1,moveEvery:4});
            const answer=targetOpening(begin+from,{cast,flight},begin,begin+end,move,away);
            let expected=Infinity;
            for(let start=from;start+cast+flight<=end;start+=100){
              let legal=true;
              for(let at=start;at<=start+cast+flight;at+=100){
                const gone=at>=2000&&(at-2000)%(every*1000||Infinity)<length*1000;
                const moving=at>=1000&&(at-1000)%4000<1000;
                if(gone||moving&&at<start+cast){legal=false;break}
              }
              if(legal){expected=start+begin;break}
            }
            if(answer!==expected)return [every,length,cast,flight,from,answer,expected]
          }
          return true
        })()""",{})
        self.assertIs(result,True)


class TargetPhaseTests(unittest.TestCase):
    def test_flight_and_half_open_repeat_window(self):
        # Cast ends at 2.5s, then travels 10 yards in 0.5s.
        plan=dict(phaseAt=3,phaseFor=2.5,phaseTaken=150,phaseEvery=5)
        result=simulate([915],distance=10,**plan)
        self.assertEqual([e['amount'] for e in result['events']],[111,74,111])
        self.assertEqual([e['phaseHit'] for e in result['events']],[True,False,True])
        self.assertEqual(simulate([915],**plan)['total'],74*5)
        self.assertEqual(simulate([915],**dict(plan,phaseFor=0))['total'],296)

    def test_tick_overlap_with_caster_buff_and_zero_damage(self):
        plan=dict(phaseAt=3,phaseFor=3,phaseTaken=200,phaseEvery=0)
        result=simulate([8052],seconds=9,effects=dict(infusion=dict(value=20,mask=4,duration=6000)),**plan)
        self.assertAlmostEqual(result['total'],55*1.2+12*2*1.2+12*2)
        self.assertEqual(result['events'][0]['phaseTicks'],1)
        shield=simulate([8052],seconds=9,phaseAt=0,phaseFor=1,phaseTaken=0)
        self.assertEqual(shield['total'],36)
        self.assertEqual(shield['mana'],result['mana'])

    def test_refresh_and_repeated_pulls(self):
        fire=simulate([133],seconds=4,miss=50,phaseAt=3.5,phaseFor=1,phaseTaken=200)
        self.assertAlmostEqual(fire['total'],18.8+.5,places=5)
        self.assertEqual(fire['events'][0]['phaseTicks'],1)
        pulls=chain(gap=1,mana=120,phaseAt=2.5,phaseFor=1,phaseTaken=50)
        self.assertEqual([p['total'] for p in pulls['pulls']],[37,37])

    def test_shield_changes_winner_without_refunding_mana(self):
        power=AcquisitionTests.item(1,power=8)
        mana=AcquisitionTests.item(2,mana=60)
        def winner(**plan):
            report=simulate([915],groups=[[power,mana]],mana=60,**plan)
            return report['rows'][0]['set']['items'][0]['id']
        self.assertEqual(winner(),2)
        self.assertEqual(winner(phaseAt=5,phaseFor=2,phaseEvery=1,phaseTaken=0),1)


class MovementTests(unittest.TestCase):
    def test_only_active_movement_fields_can_block_submission(self):
        disabled=js('toggleMovement','toggleMix',"""(()=>{
            const fields={motion:{},moveAt:{},moveFor:{},moveEvery:{value:''}};
            return ['2','1','0','2'].map(value=>{
                fields.motion.value=value;
                toggleMovement({elements:{namedItem:k=>fields[k]}});
                return [fields.moveAt.disabled,fields.moveFor.disabled,fields.moveEvery.disabled]
            })
        })()""",{})
        self.assertEqual(disabled,[[False,False,False],[False,False,True],
                                   [True,True,True],[False,False,False]])

    def test_finish_on_boundary_and_fill_with_instant_spells(self):
        plan=dict(motion=2,moveAt=2.5,moveFor=2.5,moveEvery=5)
        result=simulate([915,8045],**plan)
        self.assertEqual([(e['name'],e['time']) for e in result['events']],[
            ('Lightning Bolt',0),('Earth Shock',2500),
            ('Lightning Bolt',5000),('Earth Shock',8500)])
        # Bolt has a 2.5 s cast. Already launched projectiles still land.
        self.assertEqual(simulate([915],distance=10,**plan)['total'],148)
        self.assertEqual(simulate([915],motion=1,moveAt=2.4,moveFor=3)['events'][0]['time'],5400)

    def test_short_gaps_continuous_movement_and_periodic_ticks(self):
        plan=dict(motion=2,moveAt=0,moveFor=2,moveEvery=4)
        self.assertEqual(simulate([915],**plan)['events'],[])
        self.assertEqual(simulate([915,8052],**plan)['total'],simulate([8052])['total'])
        plan.update(moveAt=2.5,moveFor=5)
        self.assertEqual(simulate([915],**plan)['total'],74)

    def test_movement_resets_per_pull_and_mana_still_recovers(self):
        plan=dict(motion=1,moveAt=0,moveFor=1)
        pulls=chain(seconds=4,gap=1,mana=120,**plan)['pulls']
        self.assertEqual([p['events'][0]['time'] for p in pulls],[1000,6000])
        result=simulate([915],motion=1,moveAt=2.5,moveFor=5,mp5=60,mana=60)
        self.assertEqual([e['time'] for e in result['events']],[0,7500])

    def test_movement_can_change_best_gear(self):
        power=AcquisitionTests.item(1,power=8)
        mana=AcquisitionTests.item(2,mana=60)
        def winner(**plan):
            report=simulate([915],groups=[[power,mana]],mana=60,**plan)
            return report['rows'][0]['set']['items'][0]['id']
        self.assertEqual(winner(),2)
        self.assertEqual(winner(motion=1,moveAt=2.5,moveFor=7.5),1)


class RecordedPlanTests(unittest.TestCase):
    @staticmethod
    def rows(*entries):
        return [dict(finished=end,duration_ms=ms,targets=targets,utc='test')
                for end,ms,targets in reversed(entries)]

    def test_quick_scenario_uses_only_compatible_fights(self):
        spells=level_spells.profile(save(915))['spells']
        result=js('castSequence','spellTalents',"""(()=>{
          const fight={duration_ms:12000,targets:1,ranks_match:true,start:{power:{8:31}},
                       hits:{915:{direct:{count:11,critical:2,damage:700}}},failures:{915:{MISS:1}},
                       casts:{1:{id:915,ms:2500},2:{id:915,ms:5200},3:{id:915,ms:7900}}};
          const fights=[{...fight,finished:500,ranks_match:false},{...fight,finished:480},
                        {...fight,finished:60},{...fight,finished:40}];
          const quick=(rows,saved={mods:{}})=>quickScenario(rows,d,saved);
          const group=quick(fights),one=quick(fights.slice(0,2));
          return [group.selected.index,group.selected.pull,group.selected.source.base,
                  group.pace.ms,group.misses.length,group.criticals.length,
                  one.selected.pull,one.pace.ms,one.misses.length,one.criticals.length,
                  quick(fights,null).selected,quick([{...fight,start:{}}]).selected,
                  quick([{...fight,targets:2}]).selected,quick([]).selected]
        })()""",[s for s in spells if s['id']==915])
        self.assertEqual(result,[1,-2,31,200,1,1,1,None,0,0,None,None,None,None])

    def test_segments_and_rounding(self):
        rows=self.rows((10,1000,1),(11,1500,1),(12,1000,2),(16,3000,1),
                       (319,3000,1),(623,3000,1),(625,3000,1),(628,3000,1),
                       (630,999,1),(635,300001,1))
        groups=js('recordedPlans','fightMix','recordedPlans(d)',rows)
        self.assertEqual([[r['number'] for r in g] for g in groups],[[7,8],[4,5],[1,2]])
        self.assertEqual([g[0]['gap'] for g in groups],[0,300,0])
        self.assertEqual(js('recordedPlans','fightMix','recordedPlans()',{}),[])

    def test_rounding_does_not_grant_repeated_recovery(self):
        rows=self.rows(*[(100+int(i*1.5),1500,1) for i in range(1,21)])
        plan,=js('recordedPlans','fightMix','recordedPlans(d)',rows)
        self.assertEqual(len(plan),20)
        self.assertEqual(sum(p['gap'] for p in plan),0.5)
        impossible=self.rows((100,1500,1),(101,1500,1),(102,1500,1),(104,1500,1))
        groups=js('recordedPlans','fightMix','recordedPlans(d)',impossible)
        self.assertEqual([[p['number'] for p in g] for g in groups],[[3,4],[1,2]])

    def test_carryover_with_different_rests_and_gear(self):
        rows=self.rows((100,3000,1),(104,3000,1),(114,4000,1))
        payload=dict(rows=rows,spells=level_spells.profile(save(915))['spells'],
                     f=dict(mana=60,restMana=10,mp5=0,power=0,distance=0,buff=0,
                            vulnerability=0,crit=0,miss=0,gap=6),
                     gear=[[AcquisitionTests.item(1,power=8),AcquisitionTests.item(2,mana=60)]])
        results=js('castSequence','spellTalents',"""[0,1].map(fixedRest=>{
            const f={...d.f,fixedRest};
            useRecordedPlan(f,recordedPlans(d.rows)[0]);
            const run=pullSequence(d.spells,f,{},true);
            const best=compareSpells(d.spells,f,talentEffects({},{}),d.gear).rows[0];
            return [run.pulls.map(p=>p.begin),run.damage,run.elapsed,f.seconds,
                    best.set.items[0].id,best.dps]
        })""",payload)
        self.assertEqual(results[0],[[0,4000,13000],148,17,4,2,22.2])
        self.assertEqual(results[1][:5],[[0,9000,18000],222,22,4,1])


class PullTests(unittest.TestCase):
    def test_rest_frontier_preserves_recorded_plan_and_shortest_ties(self):
        spells=level_spells.profile(save(915))['spells']
        f=dict(mana=60,restMana=20,mp5=0,power=0,distance=0,buff=0,
               vulnerability=0,crit=0,miss=0,gap=15,
               mix=[dict(seconds=3,count=1,gap=1,number=1),
                    dict(seconds=3,count=1,gap=0,number=2)])
        result=js('castSequence','spellTalents',"""(()=>{
            const rows=Array.from({length:301},(_,gap)=>restTrial(d.spells,d.f,{},gap));
            return [rows,restLeaders(rows.reverse()),d.f]
        })()""",dict(spells=spells,f=f))
        rows,leaders,original=result
        self.assertEqual(original,f)
        for row in rows:
            gap=row['gap']
            self.assertEqual(row['elapsed'],6+gap)
            self.assertEqual(row['empty'],int(gap<3))
            self.assertEqual(row['rate'],(74 if gap<3 else 148)/(6+gap))
        self.assertEqual(leaders['pace']['gap'],3)
        self.assertEqual(leaders['damage']['gap'],3)

    def test_recovery_only_between_pulls_and_capped(self):
        empty=chain()
        self.assertEqual(empty['damage'],74)
        self.assertEqual(empty['pulls'][1]['initial'],0)
        almost=chain(gap=5,restMana=11)
        self.assertEqual(almost['pulls'][1]['initial'],55)
        full=chain(gap=5,restMana=100)
        self.assertEqual(full['pulls'][1]['initial'],60)
        self.assertEqual(full['elapsed'],11)
        self.assertEqual(full['dps'],148/6)

    def test_mana_tick_phase_and_cast_payment(self):
        # The tick at 5 s occurs 400 ms into pull two. It funds a 2.5 s cast.
        for timing in (0,1):
            result=chain(gap=1.6,manaTiming=timing,effects=dict(wisdom=dict(period=5000,value=60)))
            second=result['pulls'][1]
            self.assertEqual(second['initial'],0 if not timing else 25.2)
            if timing:
                self.assertFalse(second['events'])
            else:
                self.assertEqual(second['events'][0]['time'],5000)
        self.assertEqual(chain(gap=2,mp5=120,manaTiming=1)['damage'],148)
        self.assertEqual(chain(gap=4,mp5=8,mana=112,manaTiming=0)['damage'],148)
        self.assertEqual(chain(gap=3.999,mp5=8,mana=112,manaTiming=0)['damage'],74)
        fractional=chain(shortCount=1,shortTime=32.3,gap=.2,seconds=2.5,mainCount=1,mp5=10,manaTiming=1)
        self.assertEqual(fractional['pulls'][1]['initial'],60)

    def test_new_target_drops_burn_but_keeps_shared_cooldown(self):
        result=chain([8052,8045],seconds=2,mainCount=4,mana=900)
        self.assertEqual([len(p['events']) for p in result['pulls']],[1,0,0,1])
        self.assertEqual(result['damage'],110)
        self.assertEqual(result['pulls'][3]['events'][0]['name'],'Flame Shock')

    def test_global_cooldown_delays_next_pull(self):
        result=chain([8045,915],shortTime=1,shortCount=1,seconds=3,mainCount=1,mana=900)
        self.assertEqual(result['pulls'][1]['events'][0]['time'],1500)

    def test_infusion_does_not_restart(self):
        result=chain(gap=12,mana=120,effects=dict(infusion=dict(mask=8,duration=15000,value=20)))
        self.assertEqual([p['events'][0]['boosted'] for p in result['pulls']],[True,False])
        self.assertAlmostEqual(result['damage'],74*2.2)

    def test_gear_and_break_search_replays_hidden_profiles_and_owned_alternatives(self):
        spells=level_spells.profile(save(915))['spells']
        result=js('castSequence','spellTalents',"""(()=>{
          const f={mana:60,seconds:3,multi:2,gap:0,restMana:12,distance:0,power:0,buff:0,
            vulnerability:0,crit:0,miss:0,mp5:0,mix:[{seconds:3,count:2,gap:0}]};
          const item=(id,slot,mana,power)=>({id,slot,mana,power,intellect:0,mp5:0});
          const bags=[item(1,1,60,0),item(2,1,0,10)].map(x=>({...x,bag:0,index:x.id}));
          const gear=[{slot:5,options:[item(3,5,0,20),item(4,5,0,20)]}];
          const t=talentEffects({},{}),owned=compareSpells(d,f,t,poolGroups(bags,[]));
          const report=oneUpgrade(d,f,t,bags,gear,owned);
          const ids=row=>row.set.items.map(x=>x.id);
          const check=stream=>{
            const {trials,state}=restGearSearch(d,f,t,report,owned,stream);
            for(const _ of trials){}
            return [state.best,state.carried].map(rows=>rows.map(r=>[ids(r.row),r.rate]))
          };
          const quick=check(null),full=check(wideSearch(d,f,t,bags,gear,'single'));
          const replay=Array.from({length:301},(_,gap)=>{
            const plan={...f,gap,mix:[{seconds:3,count:2}]};
            const bag=compareSpells(d,plan,t,poolGroups(bags,[]));
            const all=oneUpgrade(d,plan,t,bags,gear,bag);
            return [all,bag].map(r=>[ids(r.rows[0]),r.rows[0].dps*6/(6+gap)])
          });
          return [report.rows.map(ids),quick,full,replay]
        })()""",spells)
        visible,quick,full,replay=result
        self.assertNotIn([3,2],visible)
        self.assertEqual(quick,full)
        self.assertEqual(quick[0][0][0],[3,1])
        self.assertEqual(quick[0][5][0],[3,2])
        for gap,expected in enumerate(replay):
            for group,(items,rate) in enumerate(expected):
                self.assertEqual(quick[group][gap][0],items)
                self.assertAlmostEqual(quick[group][gap][1],rate)

    def test_rest_changes_the_optimal_set(self):
        power=dict(id=1,power=10,mana=0,mp5=0,intellect=0)
        mana=dict(id=2,power=0,mana=60,mp5=0,intellect=0)
        for rate,expected in [(0,mana),(12,power)]:
            plan=simulate([915],groups=[[power,mana]],mana=60,multi=2,gap=5,restMana=rate,
                          mix=[dict(seconds=3,count=2)])
            self.assertEqual(plan['rows'][0]['set']['items'],[expected])


class SpellTests(unittest.TestCase):
    def test_duration_form_restores_main_time_and_disables_skipped_fights(self):
        fields=dict(multi='0',seconds='3',planSeconds='10',shortCount='5',longCount='0',
                    shortTime='3',longTime='')
        result=js('toggleMix','durationPanel','''(()=>{
            const fields=Object.fromEntries(Object.entries(d).map(([k,value])=>[k,{value}]));
            const panel={}, form={elements:{namedItem:k=>fields[k]}};
            globalThis.$=id=>id==='mixFields'?panel:{};
            toggleMix(form);
            const single=[panel.disabled,fields.seconds.value];
            fields.multi.value='1';
            toggleMix(form);
            const mix=[panel.disabled,fields.seconds.value,fields.planSeconds.value,
                fields.shortTime.disabled,fields.longTime.disabled];
            fields.longCount.value='1';
            toggleMix(form);
            return [single,mix,fields.longTime.disabled]
        })()''',fields)
        self.assertEqual(result,[[True,'3'],[False,'10','',False,True],False])

    def test_duration_counts_merge_identical_fights(self):
        f=dict(multi=1,seconds=60,mainCount=2,shortTime=10,shortCount=0,longTime=60,longCount=4)
        self.assertEqual(js('fightMix','fightScore','fightMix(d)',f),[dict(seconds=60,count=6)])
        f['multi']=0
        self.assertEqual(js('fightMix','fightScore','fightMix(d)',f),[])

    def test_same_set_over_independent_fights(self):
        power=dict(id=1,power=10,mana=0,mp5=0,intellect=0)
        mana=dict(id=2,power=0,mana=60,mp5=0,intellect=0)
        plan=[dict(seconds=3,count=5),dict(seconds=10,count=1)]
        result=simulate([915],groups=[[power,mana]],mana=60,mix=plan)
        # One cast at 3s. At 10s, the mana set can cast twice.
        self.assertEqual([r['set']['items'][0]['id'] for r in result['byTime']],[1,2])
        winner=result['rows'][0]
        self.assertEqual(winner['set']['items'],[mana])
        self.assertEqual([r['casts'] for r in winner['samples']],[1,2])
        self.assertAlmostEqual(winner['dps'],(5*74+148)/25)
        plan[0]['count']=12
        changed=simulate([915],groups=[[power,mana]],mana=60,mix=plan)
        self.assertEqual(changed['rows'][0]['set']['items'],[power])
        self.assertAlmostEqual(changed['rows'][0]['dps'],13*(74+7.14)/46)

    def test_reward_choices_never_stack_across_slots(self):
        f=dict(mana=60,seconds=10,distance=0,power=0,buff=0,vulnerability=0,crit=0,miss=0,mp5=0)
        def item(slot, **kw):
            return dict(dict(id=slot,slot=slot,power=0,mana=0,mp5=0,intellect=0),**kw)
        rewards=[item(1,choice=1,mana=60),item(8,choice=2,power=8)]
        bags=[item(8,bag=0,id=3,power=4)]
        data=dict(s=level_spells.profile(save(915))['spells'],f=f,bags=bags,
                  gear=[dict(slot=x['slot'],options=[x]) for x in rewards])
        result=js('castSequence','spellTalents','''(()=>{
            const t=talentEffects({},{});
            const owned=compareSpells(d.s,d.f,t,poolGroups(d.bags,[]));
            const report=oneUpgrade(d.s,d.f,t,d.bags,d.gear,owned);
            return [...report.profiles.values()].map(r=>r.set.items.map(i=>i.id))
        })()''',data)
        self.assertCountEqual(result,[[1],[1,3],[8]])

    def test_duration_winner_can_need_a_different_bag_swap_for_same_target(self):
        f=dict(mana=60,seconds=10,distance=0,power=0,buff=0,vulnerability=0,crit=0,miss=0,mp5=0,
               mix=[dict(seconds=3,count=1),dict(seconds=10,count=1)])
        bags=[dict(id=1,slot=8,bag=0,power=8,mana=0,mp5=0,intellect=0),
              dict(id=2,slot=8,bag=0,power=0,mana=60,mp5=0,intellect=0)]
        gear=[dict(slot=1,options=[dict(id=3,power=10,mana=0,mp5=0,intellect=0)])]
        data=dict(s=level_spells.profile(save(915))['spells'],f=f,bags=bags,gear=gear,
                  rules=level_spells.modifiers()['shaman'])
        result=js('castSequence','spellTalents','''(()=>{
            const t=talentEffects({},d.rules);
            const owned=compareSpells(d.s,d.f,t,poolGroups(d.bags,[]));
            return oneUpgrade(d.s,d.f,t,d.bags,d.gear,owned)
        })()''',data)
        self.assertEqual([[x['id'] for x in r['set']['items']] for r in result['byTime']],[[3,1],[3,2]])
        self.assertEqual(result['rows'][0],result['byTime'][1])

    def compare_drops(self, powers, mana=120, boots=None, **changes):
        def item(key,power,**kw):
            return dict(id=key,mana=0,power=power,intellect=0,mp5=0,**kw)
        bags=[item(1,10,slot=1,bag=0,index=4),item(2,3,slot=8,bag=0,index=5)]
        options=[item(i,p) for i,p in powers.items()]
        f=dict(mana=mana,seconds=10,distance=0,power=0,buff=0,vulnerability=0,crit=0,miss=0,mp5=0)
        f.update(changes)
        data=dict(s=level_spells.profile(save(915))['spells'],f=f,bags=bags,
                  gear=[dict(slot=1,options=options)],rules=level_spells.modifiers()['shaman'])
        if boots is not None:
            data['bags'].pop(0)
            data['gear'].append(dict(slot=8,options=[item(8,boots)]))
        return js('castSequence','spellTalents','''(()=>{
            const t=talentEffects({},d.rules);
            const owned=compareSpells(d.s,d.f,t,poolGroups(d.bags,[]));
            return oneUpgrade(d.s,d.f,t,d.bags,d.gear,owned)
        })()''',data)

    def test_drop_must_beat_free_swaps(self):
        result=self.compare_drops({1:99,3:5,4:12,5:10,6:12,7:-4})
        self.assertEqual(result['count'],12)  # four owned + four valid drops with/without boots
        self.assertEqual(result['skipped'],2)
        best,duplicate,tie,weaker,invalid=result['targets']
        self.assertEqual([r['item']['id'] for r in result['targets']],[4,6,5,3,7])
        self.assertEqual([i['id'] for i in best['winner']['set']['items']],[4,2])
        self.assertAlmostEqual(best['delta'],(12-10)*.714*2/10)
        self.assertEqual(duplicate['delta'],best['delta'])
        self.assertEqual(tie['delta'],0)
        self.assertLess(weaker['delta'],0)
        self.assertGreater(weaker['winner']['dps'],result['current']['dps'])
        self.assertIsNone(invalid['delta'])

    def test_bag_swap_can_restore_valid_stats(self):
        result=self.compare_drops({7:-1})
        self.assertEqual(result['skipped'],1)
        self.assertEqual(result['targets'][0]['winner']['power'],2)

    def test_tied_targets_prefer_fewer_swaps(self):
        result=self.compare_drops({3:7},boots=10)
        self.assertEqual([r['delta'] for r in result['targets']],[result['targets'][0]['delta']]*2)
        self.assertEqual(result['targets'][0]['item']['id'],8)
        self.assertEqual(result['rows'][0],result['targets'][0]['winner'])

    def test_tie_keeps_free_gear_and_uses_same_fight(self):
        result=self.compare_drops({3:10})
        self.assertEqual([i['id'] for i in result['rows'][0]['set']['items']],[1,2])
        missed=self.compare_drops({4:100},miss=100)
        self.assertEqual(missed['rows'][0],missed['current'])
        self.assertEqual(missed['targets'][0]['delta'],0)

    def test_identity(self):
        snapshot=save(915,8045,8052,8056,99999,403)
        book=snapshot['sections']['spellbook']['entries']
        book['8045']['level_learned']=15
        book['8052']['off_spec']=True
        book['8056']['passive']=True
        snapshot['sections']['stats']['level']=19
        self.assertEqual([x['id'] for x in level_spells.profile(snapshot)['spells']],[403])
        self.assertIsNone(level_spells.profile(snapshot)['mana'])
        table=level_spells.reference()
        with patch.object(level_spells,'DIGEST','bad'):
            self.assertEqual(level_spells.profile(snapshot, {})['spells'],[])
            self.assertEqual(len(level_spells.profile(snapshot, table)['spells']),1)
            with self.assertRaises(ValueError):
                level_spells.profile(snapshot)

    def test_impact_and_range(self):
        self.assertEqual(simulate([915])['total'],296)
        self.assertEqual(simulate([915],distance=10)['total'],222)
        self.assertEqual(simulate([915],distance=31)['total'],0)
        self.assertEqual(simulate([915],mana=59)['total'],0)
        self.assertEqual(simulate([915],mana=60,mp5=60,seconds=8)['total'],74)
        self.assertEqual(simulate([915],mana=60,mp5=60)['total'],148)

    def test_shocks_and_ticks(self):
        self.assertEqual(simulate([8052,8045],seconds=12)['total'],55+4*12+71.5)
        self.assertEqual(simulate([8052],seconds=5)['total'],67)
        self.assertEqual(simulate([8045],seconds=6,talent={'Reverberation':5})['total'],143)
        self.assertEqual(simulate([8052],miss=100)['total'],0)
        self.assertEqual(simulate([8052],seconds=5,crit=100)['total'],100.5)

    def test_fireball_refresh(self):
        # Four impacts at 1.5, 3, 4.5 and 6. Only the last burn ticks by 8
        # when all land, so stop at 7 to exclude a fifth impact.
        result=simulate([133],seconds=7)
        self.assertEqual(len(result['events']),4)
        self.assertAlmostEqual(result['total'],18.8*4,places=5)
        # At 4s only the first tick can land, and only if impact two misses.
        self.assertAlmostEqual(simulate([133],seconds=4,miss=50)['total'],18.8+.25,places=5)

    def test_modifiers(self):
        r=simulate([915],mana=54,buff=10,crit=100,miss=20,vulnerability=10,talent={'Convection':5,'Concussion':5})
        self.assertAlmostEqual(r['total'],(74+7.14)*1.5*.8*1.10*1.05,places=5)

    def test_equivalent_sets_and_baseline(self):
        item=dict(mana=15,intellect=1,power=0,mp5=0)
        result=simulate([915],mana=89,groups=[[item,item],[item]],talent={'Ancestral Knowledge':2})
        self.assertEqual(result['count'],6)
        self.assertEqual(len(result['rows']),3)
        self.assertEqual(result['current']['dps'],7.4)
        self.assertEqual(result['rows'][0]['dps'],14.8)
        self.assertEqual(result['rows'][0]['set']['count'],2)
