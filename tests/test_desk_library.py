import unittest
from types import SimpleNamespace
from tools.desk_library import build
from tests.test_desk_models import js


class GuideTests(unittest.TestCase):
    def test_atlas_roles_maps_and_pages(self):
        links={'Sells':['i1'],'Ends':['q1'],'Starts':['q1'],'Possible drops':['i2']}
        records={'q1':dict(name='First',state='Ready'),'q2':dict(name='Next',state='In log'),'q3':dict(name='Last',state='Failed'),
                 'n1':dict(name='Guard',spot=['Keep',2,10,10],links=links,skipContact=True),
                 'n2':dict(name='Trader',spot=['Keep',2,70,70],links=links,skipLoot=True),
                 'n3':dict(name='Inn',spot=['Keep',2,20,20],links={'Ends':['q2']}),
                 'n4':dict(name='Scout',spot=['Keep',2,30,30],links={'Ends':['q3']}),
                 'n5':dict(name='Outside',spot=['Keep',3,-1,1],links=links),
                 'n6':dict(name='Blocked',spot=['Keep',3,1,1],links={'Sells':['i1']},skipVendor=True)}
        records['o99']=dict(name='Sign',spot=['Keep',1,5,5])
        for i in range(13):
            records['o'+str(i)]=dict(name='Ore',spot=['Keep',1,i,0],links={'Possible contents':['i1']})
        fixture=dict(records=records,here=2,entrances={'a':dict(name='Gate',spot=['Keep',1,0,0])})
        result=js('atlasIndex','atlasPage',"""(()=>{
            const zones=atlasIndex(d),[a,b]=zones;
            const keys=(kind,query='')=>atlasResults(a,kind,query,[20,20],0).points.map(p=>p.key);
            const last=atlasResults(b,'Gathering','ORE',[0,0],12);
            return [zones.map(z=>z.id),keys('My returns'),keys('Ready to turn in'),keys('Loot'),
                    keys('Vendors'),keys('Quest givers','2'),keys('Loot','absent'),
                    last.total,last.points.map(p=>[p.key,p.number]),atlasResults(b,'Entrances','',null,0).total,
                    atlasResults(b,'Objects','Sign',null,0).total]
        })()""",fixture)
        self.assertEqual(result,[[2,1],['n3','n2'],['n2'],['n1'],['n2'],['n2'],[],13,[['o12',1]],1,1])

    def test_rare_atlas_layer_and_nearby_detours(self):
        self.add('npc',20,'Rare Wolf',rank=4,minLevel=21,maxLevel=23,spawns={'9':{'1':{'1':30,'2':40}}})
        self.add('npc',21,'Rare Guard',rank=2,minLevel=25,maxLevel=25,friendlyToFaction='A',spawns={'9':{'1':{'1':31,'2':40}}})
        self.add('npc',22,'Normal Wolf',rank=0,minLevel=20,spawns={'9':{'1':{'1':30,'2':40}}})
        self.add('npc',23,'Spawnless Rare',rank=2,minLevel=40,maxLevel=42)
        self.add('npc',24,'Horde Rare',rank=4,minLevel=22,friendlyToFaction='H',spawns={'9':{'1':{'1':32,'2':40}}})
        self.add('npc',25,'Bad Types',rank=4.0,minLevel=None,maxLevel=60,spawns={'9':{'1':{'1':33,'2':40}}})
        self.add('npc',26,'Missing Min',rank=4,minLevel=0,maxLevel=60,spawns={'9':{'1':{'1':34,'2':40}}})
        self.add('npc',27,'Bool Min',rank=4,minLevel=True,maxLevel=25,spawns={'9':{'1':{'1':35,'2':40}}})
        built=self.read()['records']
        self.assertEqual((built['n20']['rare'],built['n20']['minLevel'],built['n20']['maxLevel']),(1,21,23))
        self.assertNotIn('skipLoot',built['n20'])
        self.assertEqual((built['n21']['rare'],built['n21']['skipLoot']),(2,True))
        self.assertNotIn('maxLevel',built['n21'])
        self.assertNotIn('rare',built['n22'])
        self.assertEqual((built['n23']['rare'],built['n23']['minLevel'],built['n23']['maxLevel']),(2,40,42))
        self.assertEqual(built['n24']['rare'],1)
        self.assertNotIn('skipLoot',built['n24'])
        self.assertNotIn('rare',built['n25'])
        self.assertNotIn('minLevel',built['n25'])
        self.assertEqual(built['n26']['rare'],1)
        self.assertNotIn('minLevel',built['n26'])
        self.assertNotIn('maxLevel',built['n26'])
        self.assertNotIn('minLevel',built['n27'])
        no_areas=build(dict(sections=self.sections),SimpleNamespace(records=self.records),{})['records']
        self.assertEqual((no_areas['n20']['rare'],no_areas['n20']['minLevel']),(1,21))
        fixture=dict(records={
            'i50':dict(name='Tracked Ring'),
            'i51':dict(name='Common Pelt'),
            'q10':dict(name='Rare Quest'),
            'n1':dict(name='Close Rare',rare=1,minLevel=22,spot=['Zone',9,32,40],
                      links={'Possible drops':['i51'],'Starts':['q10']}),
            'n2':dict(name='Tracked Rare Elite\u0000\u2028|Bad',rare=2,minLevel=30,maxLevel=32,spot=['Other',10,10,10],
                      locations=[['Other',10,[[10,10]]],['Zone',9,[[90,90],[37,40]]]],
                      links={'Possible drops':['i50']}),
            'n3':dict(name='Friendly Rare',rare=1,minLevel=20,skipLoot=True,spot=['Zone',9,30,40],
                      links={'Possible drops':['i50']}),
            'n4':dict(name='High Untracked',rare=1,minLevel=30,spot=['Zone',9,30.5,40],
                      links={'Possible drops':['i51']}),
            'n5':dict(name='Mid High Rare',rare=1,minLevel=25,spot=['Zone',9,31,40],
                      links={'Possible drops':['i51']}),
            'n6':dict(name='Exact Boundary',rare=1,minLevel=22,spot=['Zone',9,40,40],
                      links={'Possible drops':['i50']}),
            'n7':dict(name='Just Outside',rare=1,minLevel=22,spot=['Zone',9,40.01,40],
                      links={'Possible drops':['i51']}),
            'n8':dict(name='Cap A',rare=1,minLevel=22,spot=['Zone',9,33,40]),
            'n9':dict(name='Cap B',rare=1,minLevel=22,spot=['Zone',9,34,40]),
            'n10':dict(name='Cap C',rare=1,minLevel=22,spot=['Zone',9,35,40]),
            'n11':dict(name='Cap D',rare=1,minLevel=22,spot=['Zone',9,36,40]),
            'n12':dict(rare=1,minLevel=22,spot=['Zone',9,35,40]),
            'n13':dict(name='<Bad>',rare=1,minLevel='20<img src=x onerror=1>',maxLevel=15,spot=['Zone',9,80,80])
        })
        result=js('atlasIndex','atlasPage',"""(()=>{
            const zone=atlasIndex(d).find(z=>z.id===9);
            const allRares=atlasResults(zone,'Rares','',null,0).points.map(p=>p.key);
            const dropByName=atlasResults(zone,'Rares','Tracked Ring',null,0).points.map(p=>p.key);
            const dropById=atlasResults(zone,'Rares','i50',null,0).points.map(p=>p.key);
            const questNoMatch=atlasResults(zone,'Rares','q10',null,0).points.map(p=>p.key);
            const byNpcId=atlasResults(zone,'Rares','n2',null,0).points.map(p=>p.key);
            const focusRoute=atlasResults(zone,'Rares','',null,0,'n2').points.map(p=>[p.x_percent,p.y_percent]);
            const nearby=nearbyRares({ui_map_id:9,x_percent:30,y_percent:40},d,22,new Set([50]));
            const untracked=nearbyRares({ui_map_id:9,x_percent:30,y_percent:40},d,22,new Set());
            const outOfBounds=nearbyRares({ui_map_id:9,x_percent:-5,y_percent:40},d,22,new Set([50]));
            const invalid=nearbyRares({ui_map_id:0,x_percent:30,y_percent:40},d,22,new Set([50]));
            Object.assign(globalThis,{
                esc:s=>String(s??'').replace(/[&<>\"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),
                fmt:n=>n==null?'—':Number(n.toFixed(2)).toLocaleString('en-GB'),
                tag:v=>`<span class="tag">${esc(v)}</span>`,
                btn:(l,a)=>`<button data-act="${a}">${esc(l)}</button>`,
                lookup:(k,l)=>`<button data-act="openRef${k}">${esc(l)}</button>`,
                names:{},library:d,L:22,trackedIds:[50],
                inventory:{equipped:[],bags:[{id:50,bag:0,slot:1}]}
            });
            const ownedPanel=nearbyRaresPanel({ui_map_id:9,x_percent:30,y_percent:40});
            inventory.bags=[];
            const unownedPanel=nearbyRaresPanel({ui_map_id:9,x_percent:30,y_percent:40});
            const labels=[rareLabel({rare:1,minLevel:20,maxLevel:25}),rareLabel({rare:2,minLevel:25,maxLevel:20}),
                          rareLabel({rare:1,minLevel:'20<img src=x>',maxLevel:30}),rareLabel({rare:1,minLevel:null,maxLevel:60})];
            return {allRares,dropByName,dropById,questNoMatch,byNpcId,focusRoute,nearby,untracked,
                    outOfBounds,invalid,ownedPanel,unownedPanel,labels,
                    badPoint:zone.points.find(p=>p.key==='n13')}
        })()""",fixture,extra=[('orderMapStops','zonePlanner'),('targetStatus','gearHuntItems'),('rareLabel','trailPanel')])
        self.assertNotIn('n3',result['allRares'])
        self.assertEqual(set(result['dropByName']),{'n2','n6'})
        self.assertEqual(set(result['dropById']),{'n2','n6'})
        self.assertEqual(result['questNoMatch'],[])
        self.assertEqual(result['byNpcId'],['n2'])
        self.assertEqual(len(result['focusRoute']),2)
        self.assertEqual(len(result['nearby']),5)
        self.assertEqual([r['key'] for r in result['nearby'][:2]],['n6','n2'])
        self.assertEqual(result['nearby'][1]['x_percent'],37)
        self.assertEqual(result['nearby'][1]['high'],True)
        self.assertEqual(result['nearby'][1]['trackedDrops'],[dict(key='i50',name='Tracked Ring')])
        self.assertNotIn('\u0000',result['nearby'][1]['command'])
        self.assertNotIn('\u2028',result['nearby'][1]['command'])
        self.assertNotIn('|',result['nearby'][1]['command'])
        self.assertIn('/tway #9 37.00000 40.00000 Rare Elite - Tracked Rare Elite Bad',result['nearby'][1]['command'])
        self.assertNotIn('n7',[r['key'] for r in result['nearby']])
        self.assertNotIn('n2',[r['key'] for r in result['untracked']])
        self.assertEqual(result['outOfBounds'],[])
        self.assertEqual(result['invalid'],[])
        self.assertNotIn('drops tracked item',result['ownedPanel'])
        self.assertNotIn('Tracked Rare Elite',result['ownedPanel'])
        self.assertIn('drops tracked item',result['unownedPanel'])
        self.assertIn('open><summary>',result['unownedPanel'])
        self.assertEqual(result['labels'],['Rare · L20–25','Rare Elite · L25','Rare','Rare'])
        self.assertIsNone(result['badPoint']['minLevel'])
        self.assertIsNone(result['badPoint']['maxLevel'])

    def test_criterion_identity_and_sources(self):
        from tools.desk_library import attach_criteria
        todo=[dict(id=8,index=i) for i in range(1,6)]
        guide=dict(achievements=dict(entries=[dict(id=5,todo=todo)]),
                   records={'i1':dict(name='Thread',links={'Buy from':['n2'],'Loot from':['n3']}),
                            'n2':dict(name='Shop',spot=['A',1,30,40,'pin']),
                            'n3':dict(name='Wolf',spot=['B',2,30,40,'pin'],minLevel=10)})
        row=dict(id=8,name='Thread',kind=42,asset=1)
        attach_criteria(guide,{'5:1':row,'5:2':dict(row,id=7),'5:3':dict(row,name='Other'),
                               '5:4':dict(row,kind=36),'5:5':dict(row,kind=0,name='Wolf',asset=3)})
        self.assertEqual([c.get('key') for c in todo],['i1',None,None,'i1','n3'])
        self.assertNotIn('name',todo[1])
        self.assertEqual(todo[2]['name'],'Other')
        self.assertEqual(js('achievementLead','achievementTasks',
            '[9,10].map(l=>d.achievements.entries[0].todo.map(c=>achievementLead(c,d,l)?.key))',
            guide,extra=[('supplyRoute','resetSupplies')]),
            [[None,None,None,'n2',None],['n3',None,None,'n2','n3']])

    def test_shared_achievement_merchant(self):
        script="""(()=>{
            Object.assign(globalThis,{library:d,book:d.records,L:10,esc:String,fmt:String,btn:()=>'',lookup:()=>''});
            globalThis.routeBook=steps=>routeBookCode(steps);
            return achievementTasks({todo:[{key:'i1',kind:36},{key:'i2',kind:36}]})
        })()"""
        guide=dict(records={'i1':dict(name='One',links={'Buy from':['n3']}),
                            'i2':dict(name='Two',links={'Buy from':['n3']}),
                            'n3':dict(name='Shop',spot=['A',1,30,40,'pin'])})
        # The extracted functions need the same lexical scope as the dashboard.
        result=js('achievementLead','milestones',script,guide,
                  extra=[('supplyRoute','resetSupplies'),('routeBookCode','routeBook(')])
        self.assertIn('AR1;1;1,3000,4000,Buy - Shop / One +1;END',result)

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

    def test_supply_source_prefers_home_continent_before_spawn_count(self):
        self.sections['player_map_position']=dict(map_id=1,x=.1,y=.2)
        spot={'1':20,'2':40}
        self.add('object',9,'Deposit',spawns={'2':{'1':spot},'3':{'1':spot,'2':spot}})
        areas={2:(2,'Near'),3:(3,'Far')}
        report=build(dict(sections=self.sections),SimpleNamespace(records=self.records),
                     areas,{1:'West',2:'West',3:'East'})
        self.assertEqual(report['records']['o9']['spot'][:2],['Near',2])

    def test_atlas_target_matches_are_specific_to_method_and_quest(self):
        records={'i1':dict(name='Ore',links={'Quest objective for':['q6']}),'i2':dict(name='Bar',links={'Quest objective for':['q7']}),
                 'q6':dict(name='Supply'),'q7':dict(name='Iron'),'q3':dict(name='Trip',state='Ready'),
                 'q4':dict(name='Journey',state='In log'),'q5':dict(name='Lost',state='Failed'),
                 'n8':dict(name='Dealer',spot=['A',1,10,20],skipLoot=True,
                           links={'Sells':['i1'],'Possible drops':['i2'],'Ends':['q3','q4','q5']}),
                 'o7':dict(name='Deposit',spot=['B',2,11,11],links={'Possible contents':['i1','i1']},
                           locations=[['B',2,[[11,11],[12,12]]],['A',1,[[20,20]]]])}
        result=js('atlasIndex','atlasPage',"""(()=>{
            const zones=atlasIndex(d);
            const find=(kind,q)=>atlasResults(zones[0],kind,q,null,0).points.map(p=>p.key);
            return [find('Vendors','ore'),find('Gathering','i1'),find('','#i2'),find('','Bar'),
                    find('Ready to turn in','q4'),find('My returns','Journey'),find('My returns','q5'),
                    find('Ready to turn in','Trip'),atlasOptions(zones,'i1',1).map(r=>[r.id,r.count]),
                    atlasOptions(zones,'i2',1),find('Quest items','q6'),find('Quest items','q7'),
                    atlasResults(zones[0],'Quest items','Supply',null,0).points[0].target.via]
        })()""",dict(records=records,here=1))
        self.assertEqual(result,[['n8'],['o7'],[],[],[],['n8'],[],['n8'],[[1,1],[1,1],[2,2]],[],['n8','o7'],[],'Vendors · Ore'])

    def test_craft_trips_rank_coverage_then_home_and_deduplicate(self):
        result=js('atlasIndex','atlasPage',"""(()=>{
            const stock=new Map([1,2,3,4,5,6].map(id=>[id,{id,name:'Item '+id,
                total:5,have:id===6?null:1,made:1}]));
            const p=(key,x,...ids)=>({key,kinds:['Gathering'],places:[[x,10]],
              targets:ids.map(id=>({kind:'Gathering',key:'i'+id}))});
            const zones=[
                {id:1,name:'Home',points:[p('a',1,1),p('b',2,3),p('c',3,4,5,6)]},
                {id:2,name:'Coast',points:[p('d',1,1,2),p('e',1,2),p('f',2,4)]},
                {id:3,name:'East',points:[p('g',1,2,3),p('h',2,3),p('i',3,3)]}];
            const run=avoid=>craftTrips(zones,stock,new Set([5]),avoid,1);
            const {trips,left,areas,needs}=run(new Set(['c','f']));
            return [trips.map(t=>[t.zone.id,[...t.items],[...t.keys],t.spots]),
              [...left],areas.map(a=>a.zone.id),needs.get('i1'),run(new Set()).trips[0].zone.id]
        })()""",{})
        self.assertEqual(result,[[[1,['i1','i3'],['a','b'],2],[2,['i2'],['d','e'],1]],
                                 ['i4'],[1,3,2],'3 × Item 1',1])

    def test_mixed_atlas_materials_and_shared_stops(self):
        result=js('atlasIndex','atlasPage',"""(()=>{
            const stock=new Map([[1,{id:1,name:'Ore',total:8,have:3,made:1}],
                [2,{id:2,name:'Hide',total:4,have:3,made:1}],
                [3,{id:3,name:'Herb',total:5,have:null,made:0}],
                [4,{id:4,name:'Dust',total:7,have:0,made:0}]]);
            const source=(key,id,places,kind='Gathering')=>({key,label:key.repeat(15),ui_map_id:id,
                places,kinds:[kind],targets:[1,2,3,4].map(i=>({kind,key:'i'+i}))});
            const zone={id:1,points:[source('o1',1,[[10,10],[40,40]]),source('o2',1,[[40,40],[70,70]]),
                source('n3',1,[[25,25]],'Loot'),source('o4',1,[[40,40]])]};
            const choices=atlasMaterials(zone,stock,new Set([4]),new Set(['o2']));
            zone.points.push(source('o5',2,[[10,10]]));
            const route=atlasCombined(zone,new Set(['o1','o2','o4','n3','o5']),[0,0]);
            return [choices.map(r=>r.suggest),choices[0].items,route.map(p=>p.x_percent),
                route[1].sources.map(p=>p.key),routeBookCode(route).includes('+2 more'),
                atlasCombined(zone,new Set(),null).length]
        })()""",{},extra=[('orderMapStops','zonePlanner'),('routeBookCode','routeBook(')])
        self.assertEqual(result,[[True,True,False],['4 × Ore'],[10,40,70],['o1','o2','o4'],True,0])

    def test_atlas_continuous_walk_across_export_sizes(self):
        result=js('atlasIndex','atlasPage',"""(()=>{
            const coords=Array.from({length:131},(_,i)=>[(i*17)%83+1,(i*19)%89+1]);
            const zone=atlasIndex({records:{o1:{name:'Ore',spot:['Cave',5,1,1],
                        locations:[['Cave',5,coords]]}}})[0];
            const places=zone.points[0].places,original=JSON.stringify(places);
            const exportParts=size=>{
                const parts=[];
                for(let i=0;i<places.length;i+=size){
                    const rows=atlasResults(zone,'Objects','Ore',[0,0],i,'o1',size).points;
                    if(rows.some((p,j)=>p.number!==j+1))throw Error('incorrect pin');
                    parts.push(routeBookCode(rows))
                }
                return parts
            };
            const full=exportParts(64),small=exportParts(10);
            const rows=parts=>parts.flatMap(code=>code.split(';').slice(2,-1));
            const length=points=>points.reduce((sum,[x,y],i)=>{
                const [a,b]=points[i-1]||[0,0];return sum+Math.hypot(x-a,y-b)
            },0);
            const path=atlasWalk(places,[0,0]);
            return [full.map(c=>c.split(';')[1]),new Set(rows(full)).size,
                JSON.stringify(rows(full))===JSON.stringify(rows(small)),
                length(path)<length(places),original===JSON.stringify(places),
                atlasWalk(places,[0,0])===path,atlasWalk(places,null)!==path]
        })()""",{},extra=[('orderMapStops','zonePlanner'),('routeBookCode','routeBook(')])
        self.assertEqual(result,[['64','64','3'],131,True,True,True,True,True])

    def test_atlas_all_maps_and_route(self):
        self.sections['player_map_position']=dict(map_id=42,x=.2,y=.2)
        def point(x,y):
            return {'1':x,'2':y}
        self.add('item',17,'Ore',objectDrops={'1':9})
        self.add('object',9,'Vein',spawns={
            '9':{'1':point(35,20),'2':point(21,20),'3':point(15,20),
                 '4':point(21,20),'5':point(21.001,20),'6':point(0,20),
                 '7':dict(point(2,3),**{'3':True})},
            '6':{'1':point(70,50)},'2':{'1':point(99,99)}})
        guide=build(dict(sections=self.sections),SimpleNamespace(records=self.records),
                    {9:(42,'Forest'),6:(55,'Forest')})
        self.assertEqual(len(guide['records']['o9']['locations']),2)
        result=js('atlasIndex','atlasPage',"""(()=>{
            const [home,away]=atlasIndex(d);
            const nearest=atlasResults(home,'Gathering','Vein',d.origin,0).points[0];
            const {points}=atlasResults(home,'Gathering','Vein',d.origin,0,'o9');
            const far=atlasResults(away,'Gathering','',null,0).points[0];
            return [nearest.x_percent,points.map(p=>p.x_percent),atlasCommand(far),routeBookCode(points)]
        })()""",guide,extra=[('orderMapStops','zonePlanner'),('routeBookCode','routeBook(')])
        self.assertEqual(result[:3],[21,[15,21,35],'/tway #55 70.00000 50.00000 Atlas 1 - Vein'])
        self.assertEqual(result[3],'AR1;3;42,1500,2000,Vein;42,2100,2000,Vein;42,3500,2000,Vein;END')

    def test_origin_and_faction(self):
        self.sections['player_map_position']=dict(map_id=42,x=.5,y=.25)
        report=self.read()
        self.assertEqual(report['origin'],[50,25])
        self.assertTrue(report['records']['n3']['skipLoot'])
        self.sections['player_map_position']['x']=3
        self.sections['stats']={}
        report=self.read()
        self.assertNotIn('origin',report)
        self.assertTrue(report['records']['n3']['skipVendor'])

    def test_instance_matches_use_forever_race_class_level_and_saved_identity(self):
        self.sections['stats']=dict(level=22,faction='Alliance',race='Gnome',**{'class':'MAGE'})
        base=dict(zoneOrSort=1581,requiredLevel=22,requiredRaces=4294967373,requiredClasses=128)
        for i,change in enumerate([{},dict(requiredLevel=23),dict(requiredRaces=8589934770),
                 dict(requiredClasses=64),dict(requiredRaces=64),dict(requiredRaces=1),
                 dict(requiredRaces=0),dict(zoneOrSort=-1581),dict(requiredRaces=None),
                 dict(requiredLevel=30),dict(requiredMinRep={'1':12})],10):
            self.add('quest',i,'Mission',**{**base,**change})
        self.sections['quests'].update({'19':dict(title='Mission'),'16':dict(title='Other')})
        report=self.read()
        self.assertEqual(report['instanceQuests'],{'1581':['q10','q14','q19','q20']})
        self.assertTrue(report['records']['q20']['checkRequirements'])
        self.assertEqual(report['records']['q19']['state'],'In log')
        self.sections['stats'].update(race='Unknown',faction='Horde')
        self.assertEqual(self.read()['instanceQuests'],{'1581':['q12','q19']})

    def test_dungeon_rewards_require_a_known_start_or_active_quest(self):
        result=js('instancePrep','instanceTrip',"""(()=>{
          const records={n1:{instance:719},n2:{spot:['Town',1,10,20,'pin']}};
          const quests=[{}, {state:'In log'}, {state:'Ready'}, {state:'Failed'}, {completed:true},
            {incompleteEarlier:true}, {checkRequirements:true}, {completedConflict:8},
            {links:{'Start at':['n2']}}, {level:23}, {titleMismatch:true}, {}];
          const options=quests.map((q,i)=>{
            records['i'+i]={name:'Item'};
            records['q'+(i+1)]={name:'Quest',links:{'Start at':['n1']},...q};
            return {id:i,name:'Item',quest:i+1,level:10}
          });
          const guide={records,instanceQuests:{719:quests.map((_,i)=>'q'+(i+1))},
            entrances:{d719_0:{area:719,name:'Cave',spot:['Forest',1,3,4,'pin']}}};
          const run=()=>withInstanceRewards([], [{options}],guide,22,new Set([11]))[0]
              .rewards.map(x=>x.questIds[0]).sort((a,b)=>a-b);
          const first=run();
          records.n1.skipContact=true;
          return [first,run()]
        })()""",{})
        self.assertEqual(result,[[1,2,9],[2,9]])

    def test_instance_trip_skips_uncertain_starts_and_groups_shared_contacts(self):
        records={'n1':dict(name='Wilder',spot=['Town',1,10,20,'pin']),
                 'n2':dict(name='Other',spot=['Camp',2,1,2,'pin'],skipContact=True),
                 'n3':dict(name='Second',spot=['Post',1,30,40,'pin'])}
        for i,change in enumerate([{},dict(links={'Start at':['n2']}),dict(state='Failed'),
              dict(links={'Start at':['n1'],'Earlier quests - alternatives':['q7']}),
              dict(checkRequirements=True),dict(titleMismatch=True),dict(incompleteEarlier=True),
              dict(links={'Start at':['n1','n2']}),dict(state='Ready'),{},{},dict(introduction=True),
              dict(links={'Start at':['n1','n3']})],1):
            records['q'+str(i)]={'name':'Test '+str(i),'links':{'Start at':['n1']},**change}
        guide=dict(records=records,instanceQuests={'1581':['q'+str(i) for i in range(1,14)]})
        result=js('instancePrep','instanceTrip',"""(()=>{
          const keys=d.instanceQuests[1581].slice(0,10);
          const {rows,steps}=instancePrep(d,1581,new Set(keys));
          const multi=rows.find(r=>r.key==='q13');
          return [rows.length,rows.filter(r=>r.pickup).length,steps.length,steps[0].quests.map(q=>q.id),
                  multi?.pickup,instancePrep(d,1581,new Set()).steps]
        })()""",guide)
        self.assertEqual(result,[12,4,1,[1,8,10],False,[]])

    def test_quest_history_resolves_groups_and_alternatives_without_overriding_log(self):
        from tools.desk_library import attach_history
        self.add('quest',6,'Alternative')
        self.add('quest',7,'First')
        self.add('quest',8,'Second')
        self.add('quest',9,'Target',preQuestSingle={'1':5,'2':6},preQuestGroup={'1':7,'2':8},
                 startedBy={'1':{'1':3}},zoneOrSort=1581,requiredRaces=0,requiredLevel=1)
        self.sections['stats'].update(level=22)
        self.sections['quests']['6']={'title':'Different'}
        def check(done):
            guide=self.read()
            attach_history(guide,done)
            path=js('questPath','questSteps',"questPath('q9',d.records)",guide)
            pickup=js('instancePrep','instanceTrip',
                      "instancePrep(d,1581,new Set(['q9'])).steps.length",guide)
            return guide,path['path'],pickup
        guide,path,pickup=check({2,5,6,7,999})
        self.assertEqual(guide['completedCount'],2)
        self.assertNotIn('completed',guide['records']['q2'])
        self.assertNotIn('completed',guide['records']['q6'])
        self.assertEqual((path,pickup),(['q8','q9'],0))
        self.assertEqual(check({5,7,8})[1:],(['q9'],1))
        self.assertEqual(check({9})[1:],(['q9'],0))

    def test_completed_later_quest_blocks_intro_even_when_prerequisite_is_done(self):
        from tools.desk_library import attach_history
        self.add('quest',960,'Intro',availableUntilCompleted=949,preQuestSingle={'1':5})
        guide=self.read()
        attach_history(guide,{5,949})
        path=js('questPath','questSteps',"questPath('q960',d)",guide['records'])
        self.assertIn('#949',path['warning'])

    def test_instance_quest_contact_and_starting_drop_need_matching_entrances(self):
        self.add('npc',639,'Edwin',zoneID=1581,spawns={'1581':{}},minLevel=21)
        self.add('npc',4787,'Guard',zoneID=719,spawns={'719':{}},friendlyToFaction='AH')
        self.add('item',2874,'Letter',npcDrops={'1':639})
        guide=self.read()
        guide['entrances']={str(area):dict(area=area,spot=['Map',1,10,20,'pin']) for area in (719,1581)}
        result=js('questApproach','questSteps',"""(()=>{
          const run=(key,level=22)=>questApproach(key,d,level).map(x=>[x.gateKey,x.npc]);
          const rows=[run('n4787'),run('i2874'),run('i2874',20)];
          d.records.n639.skipLoot=true;
          d.records.n4787.skipContact=true;
          return [...rows,run('n4787'),run('i2874')]
        })()""",guide)
        self.assertEqual(result,[[['719',None]],[['1581','Edwin']],[],[],[]])

    def test_quest_path_preserves_saved_state_and_branches(self):
        def path():
            return js('questPath','questSteps',"questPath('q2',d)",self.read()['records'])

        self.assertEqual(path(),dict(path=['q2']))
        self.sections['quests']={}
        self.records['quest',5][0]['fields']['preQuestSingle']={'1':6}
        self.add('quest',6,'First')
        self.assertEqual(path(),dict(path=['q6','q5','q2']))
        self.add('quest',7,'Other')
        self.add('quest',8,'Extra')
        self.records['quest',5][0]['fields']['preQuestGroup']={'1':7,'2':8}
        self.assertEqual(path(),dict(path=['q5','q2'],group=['q7','q8'],options=['q6']))
        self.sections['quests']['5']=dict(title='Earlier',ready_for_turn_in=True)
        self.assertEqual(path(),dict(path=['q5','q2']))
        self.assertEqual(self.read()['records']['q5']['state'],'Ready')
        self.assertEqual(self.read()['readyQuests'],['q5'])
        self.sections['quests']['5']['failed']=True
        self.assertEqual(self.read()['records']['q5']['state'],'Failed')
        self.assertNotIn('readyQuests',self.read())

    def test_quest_path_stops_on_missing_or_circular_links(self):
        self.sections['quests']={}
        for earlier in (5,2,99,-2):
            self.records['quest',5][0]['fields']['preQuestSingle']={'1':earlier}
            result=js('questPath','questSteps',"questPath('q2',d)",self.read()['records'])
            self.assertEqual(result['path'],['q5','q2'])
            self.assertIn('warning',result)
        records=self.read()['records']
        self.assertTrue(records['n4']['skipContact'])
        self.assertNotIn('skipContact',records['n3'])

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
        self.assertIn('title',js('questPath','questSteps',"questPath('q2',d)",r)['warning'])
        self.assertNotIn('price',r['i1'])
        self.assertEqual(r['i123']['count'],3)
        self.assertFalse(self.read()['achievements']['available'])

    def test_bank_ids_without_world_records(self):
        self.sections['character_bank']={'7':{'1':dict(item_id=1,count=50)}}
        self.sections['account_bank']={'13':{'4':dict(item_id=43,count=3)}}
        for report in (self.read(),build(dict(sections=self.sections),None,{})):
            self.assertEqual(report['records']['i1']['count'],5)
            self.assertEqual(report['records']['i43'],dict(name='Item #43'))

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

    def test_dungeon_run_bundle_includes_entrance_prereqs_returns_and_loot(self):
        guide=dict(
            records=dict(
                n1=dict(name='Sentinel Aluwyn',spot=['Darnassus',1457,64.2,24.4,'/tway #1457 64.2 24.4']),
                n2=dict(name='Argent Guard Thaelrid',instance=719),
                n3=dict(name='Horde Scout',spot=['Orgrimmar',1454,50,50,'/tway #1454 50 50'],skipContact=True),
                n4=dict(name='Second Contact',spot=['Ironforge',1455,40,40,'/tway #1455 40 40']),
                q10=dict(name='Earlier Step',state='In log'),
                q11=dict(name='Blackfathom Villainy',level=18,links={
                    'Start at':['n1'],'Return to':['n1','n3'],
                }),
                q12=dict(name='Deep Chain',level=20,links={
                    'Start at':['n1'],'Return to':['n4'],'Earlier quests - alternatives':['q10'],
                }),
                q13=dict(name='In Search of Thaelrid',level=19,state='In log',links={
                    'Start at':['n1'],'Return to':['n2'],
                }),
                q14=dict(name='Logged Outdoor Return',level=20,state='In log',links={
                    'Start at':['n1'],'Return to':['n4'],
                }),
                q15=dict(name='Failed Quest',level=20,state='Failed',links={
                    'Start at':['n1'],'Return to':['n1'],
                }),
                q16=dict(name='Ambiguous Return',level=20,state='In log',links={
                    'Start at':['n1'],'Return to':['n1','n4'],
                }),
                i501=dict(name='Scored Robe'),
                i502=dict(name='Proc Dagger'),
                i503=dict(name='SFK Shoulders'),
            ),
            instanceQuests={'719':['q11','q12','q13','q14','q15','q16']},
            entrances=dict(
                d719_0=dict(area=719,name='Blackfathom Deeps',
                            spot=['Ashenvale',1440,14.5,14.2,'/tway #1440 14.5 14.2']),
                d209_0=dict(area=209,name='Shadowfang Keep',
                            spot=['Silverpine Forest',1421,44.8,67.8,'/tway #1421 44.8 67.8']),
            ),
        )
        views=dict(
            caster=dict(levels={22:dict(slots=[
                dict(slot=5,equipped=dict(item_id=1,score=10,effects_unscored=False),choices=[
                    dict(item_id=501,name='Scored Robe',level=20,future=False,score=40,delta=30,
                         displaced=[5],effects_unscored=False,
                         sources=[dict(kind='drop',npc='Kelris',zone='Blackfathom Deeps',detail=dict(zoneId=719))]),
                ]),
                dict(slot=16,equipped=dict(item_id=2,score=10,effects_unscored=False),choices=[
                    dict(item_id=502,name='Proc Dagger',level=20,future=False,score=50,delta=40,
                         displaced=[16],effects_unscored=True,
                         sources=[dict(kind='drop',npc='Aku-Mai',zone='Blackfathom Deeps',detail=dict(zoneId=719))]),
                ]),
                dict(slot=3,equipped=dict(item_id=3,score=10,effects_unscored=False),choices=[
                    dict(item_id=503,name='SFK Shoulders',level=22,future=False,score=35,delta=25,
                         displaced=[3],effects_unscored=False,
                         sources=[dict(kind='drop',npc='Arugal',zone='Shadowfang Keep',detail=dict(zoneId=209))]),
                ]),
            ])}),
        )
        inv=dict(equipped=[],bags=[dict(id=501,bag=0,slot=2,gear=True)],character_bank=[],account_bank=[])
        result=js('instancePrep','questPreviewButton',"""(()=>{
            Object.assign(globalThis,{
                esc:s=>String(s??'').replace(/[&<>\"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),
                fmt:n=>n==null?'—':Number(n.toFixed(2)).toLocaleString('en-GB'),
                signed:n=>n==null?'Unknown':(n>0?'+':'')+fmt(n),
                tag:v=>`<span class="tag">${esc(v)}</span>`,
                btn:(l,a)=>`<button data-act="${a}">${esc(l)}</button>`,
                opts:(rows,cur)=>rows.map(([v,l])=>`<option value="${esc(v)}"${v===cur?' selected':''}>${esc(l)}</option>`).join(''),
                lookup:(k,l)=>`<button data-ref="${k}">${esc(l)}</button>`,
                targetButton:id=>`<button data-act="watchItem${id}">Track</button>`,
                routeBook:steps=>`<div data-rb="${steps.length}">${steps.map(s=>s.name).join('|')}</div>`,
                names:{3:'Shoulders',5:'Chest',16:'Main hand'},L:22,preset:'caster',
                library:d.guide,book:d.guide.records,inventory:d.inv,
                data:{views:d.views,quests:[]}
            });
            const prepNone=instancePrep(d.guide,719,new Set());
            const prepPicked=instancePrep(d.guide,719,new Set(['q11']));
            const bfdLoot=instanceLoot(719,'Blackfathom Deeps',d.views,22,'caster',d.inv);
            const sfkLoot=instanceLoot(209,'Shadowfang Keep',d.views,22,'caster',d.inv);
            const dirHtml=instanceDirectory(true);
            const simJournal=instanceJournal(719,[{key:'d719_0',...d.guide.entrances.d719_0}]);
            const pickedTrip=instanceTrip(719,new Set(['q11']),d.guide.entrances.d719_0);
            return {prepNone,prepPicked,bfdLoot,sfkLoot,dirHtml,simJournal,pickedTrip}
        })()""",dict(guide=guide,views=views,inv=inv),extra=[('storageAvailability','ownedPanel')])
        # Return stops: Logged Outdoor Return (n4) is active immediately; Failed (q15), inside-only (q13 -> n2),
        # and ambiguous 2-contact return (q16 -> n1+n4) stay out of returnStops; skipContact (n3) is filtered out.
        self.assertEqual([s['name'] for s in result['prepNone']['returnStops']],['Second Contact'])
        # Picking q11 adds Sentinel Aluwyn (n1, since Horde Scout n3 was filtered out as skipContact)
        self.assertEqual([s['name'] for s in result['prepPicked']['returnStops']],['Sentinel Aluwyn','Second Contact'])
        self.assertEqual([r['item']['item_id'] for r in result['bfdLoot']],[502,501])  # unowned 502 before owned 501
        self.assertTrue(result['bfdLoot'][0]['unscored'])
        self.assertIsNone(result['bfdLoot'][0]['delta'])
        self.assertEqual(result['bfdLoot'][1]['delta'],30)
        self.assertEqual([r['item']['item_id'] for r in result['sfkLoot']],[503])
        # Directory bundles BOTH Blackfathom Deeps (quests+loot) and Shadowfang Keep (loot-only)
        self.assertIn('Blackfathom Deeps',result['dirHtml'])
        self.assertIn('Shadowfang Keep',result['dirHtml'])
        self.assertIn('vendorGated719_0',result['dirHtml'])
        self.assertIn('vendorGated209_0',result['dirHtml'])
        self.assertIn('Prerequisite quests (any one)',result['dirHtml'])
        self.assertIn('Earlier Step · In log',result['dirHtml'])
        self.assertIn('Argent Guard Thaelrid (inside dungeon)',result['dirHtml'])
        self.assertNotIn('Horde Scout',result['dirHtml'])
        self.assertIn('After the run · 1 return contact',result['dirHtml'])
        self.assertIn('Gain hidden · effect unscored',result['dirHtml'])
        self.assertNotIn('+40 pts',result['dirHtml'])
        self.assertIn('+30 pts',result['dirHtml'])
        self.assertIn('Equip now · Bag 0, slot 2',result['dirHtml'])
        self.assertIn('+25 pts',result['dirHtml'])
        # Sim journal omits duplicate entrance & loot sections while keeping prereqs & return contacts
        self.assertNotIn('vendorGated719_0',result['simJournal'])
        self.assertNotIn('Relevant loot',result['simJournal'])
        self.assertIn('Prerequisite quests (any one)',result['simJournal'])
        self.assertIn('After the run · 1 return contact',result['simJournal'])
        # Ticking q11 produces both Before the entrance and After the run routes
        self.assertIn('Before the entrance · 1 pickup stop',result['pickedTrip'])
        self.assertIn('After the run · 2 return contacts',result['pickedTrip'])

    def test_dungeon_prep_goal_switch_dedup_sort_equipped_and_prereq_edges(self):
        guide=dict(
            records=dict(
                n1=dict(name='Scout',spot=['Town',1421,20,20,'/tway #1421 20 20']),
                q1=dict(name='Prereq'),
                q2=dict(name='Ready Quest',state='Ready',links={'Earlier quests - group':['q1']}),
                q3=dict(name='No Gate Pickup',links={'Start at':['n1']}),
            ),
            instanceQuests={'719':['q2'],'209':['q3'],'999':['qMissing']},
            entrances=dict(
                d209_0=dict(area=209,name='Shadowfang Keep',
                            spot=['Silverpine Forest',1421,44.8,67.8,'/tway #1421 44.8 67.8']),
                d999_0=dict(area=999,name='Missing Quest Cave',
                            spot=['Nowhere',1411,10,10,'/tway #1411 10 10']),
            ),
        )
        src=lambda npc='Boss': [dict(kind='drop',npc=npc,zone='Shadowfang Keep',detail=dict(zoneId=209))]
        views=dict(
            caster=dict(levels={22:dict(slots=[
                # Multi-slot proc trinket: Trinket 1 occupied (-30) vs Trinket 2 empty (+10)
                # Plus plain stat drop 608: confirmed +35 on plain slot 13 beats unscored +40 on proc slot 14!
                dict(slot=13,equipped=dict(item_id=12,score=5,empty=False,effects_unscored=False),choices=[
                    dict(item_id=603,name='Proc Trinket',level=20,future=False,score=10,delta=-30,
                         displaced=[13],effects_unscored=True,sources=src()),
                    dict(item_id=608,name='Stat Trinket',level=20,future=False,score=40,delta=35,
                         displaced=[13],effects_unscored=False,sources=src()),
                ]),
                dict(slot=14,equipped=dict(item_id=13,score=0,empty=False,effects_unscored=True),choices=[
                    dict(item_id=603,name='Proc Trinket',level=20,future=False,score=10,delta=10,
                         displaced=[14],effects_unscored=True,sources=src()),
                    dict(item_id=608,name='Stat Trinket',level=20,future=False,score=40,delta=40,
                         displaced=[14],effects_unscored=False,sources=src()),
                ]),
                # Missing native_stats (delta: null, unscored: false, tier 1) vs negative downgrade (-40, tier 2)
                dict(slot=1,equipped=dict(item_id=19,score=None,empty=False,effects_unscored=False),choices=[
                    dict(item_id=609,name='Unknown-Base Ring',level=20,future=False,score=40,delta=None,
                         displaced=[1],effects_unscored=False,sources=src()),
                ]),
                dict(slot=11,equipped=dict(item_id=10,score=5,empty=False,effects_unscored=True),choices=[
                    dict(item_id=601,name='Plain Ring',level=20,future=False,score=40,delta=35,
                         displaced=[11],effects_unscored=False,sources=src()),
                ]),
                dict(slot=12,equipped=dict(item_id=11,score=80,empty=False,effects_unscored=False),choices=[
                    dict(item_id=601,name='Plain Ring',level=20,future=False,score=40,delta=-40,
                         displaced=[12],effects_unscored=False,sources=src()),
                    dict(item_id=602,name='Weak Ring',level=20,future=False,score=50,delta=-30,
                         displaced=[12],effects_unscored=False,sources=src()),
                    dict(item_id=609,name='Unknown-Base Ring',level=20,future=False,score=40,delta=-40,
                         displaced=[12],effects_unscored=False,sources=src()),
                ]),
                # 2H weapon displacing unscored off-hand
                dict(slot=16,equipped=dict(item_id=15,score=10,empty=False,effects_unscored=False),choices=[
                    dict(item_id=604,name='Plain Staff',level=20,future=False,score=50,delta=30,
                         displaced=[16,17],effects_unscored=False,sources=src()),
                ]),
                dict(slot=17,equipped=dict(item_id=16,score=10,empty=False,effects_unscored=True),choices=[]),
                # Already-equipped item in slot 5 (unscored self) + positive scored drop in slot 3
                dict(slot=5,equipped=dict(item_id=605,score=25,empty=False,effects_unscored=True),choices=[
                    dict(item_id=605,name='Worn Set Chest',level=20,future=False,score=25,delta=0,
                         displaced=[5],effects_unscored=True,sources=src()),
                ]),
                dict(slot=3,equipped=dict(item_id=18,score=10,empty=False,effects_unscored=False),choices=[
                    dict(item_id=606,name='Best Shoulders',level=20,future=False,score=35,delta=25,
                         displaced=[3],effects_unscored=False,sources=src()),
                    # Missing s.zone must not bypass zone name cross-check
                    dict(item_id=607,name='Unresolved Zone Drop',level=20,future=False,score=90,delta=80,
                         displaced=[3],effects_unscored=False,sources=[dict(kind='drop',npc='Mystery',detail=dict(zoneId=209))]),
                ]),
            ])}),
            melee=dict(levels={22:dict(slots=[])}),
        )
        inv=dict(equipped=[dict(slot=5,id=605)],bags=[],character_bank=[],account_bank=[])
        result=js('instancePrep','questPreviewButton',"""(()=>{
            Object.assign(globalThis,{
                esc:s=>String(s??'').replace(/[&<>\"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),
                fmt:n=>n==null?'—':Number(n.toFixed(2)).toLocaleString('en-GB'),
                signed:n=>n==null?'Unknown':(n>0?'+':'')+fmt(n),
                tag:v=>`<span class="tag">${esc(v)}</span>`,
                btn:(l,a)=>`<button data-act="${a}">${esc(l)}</button>`,
                opts:(rows,cur)=>rows.map(([v,l])=>`<option value="${esc(v)}"${v===cur?' selected':''}>${esc(l)}</option>`).join(''),
                lookup:(k,l)=>`<button data-ref="${k}">${esc(l)}</button>`,
                targetButton:id=>`<button data-act="watchItem${id}">Track</button>`,
                routeBook:steps=>`<div data-rb="${steps.length}"></div>`,
                names:{1:'Head',3:'Shoulders',5:'Chest',11:'Ring 1',12:'Ring 2',13:'Trinket 1',14:'Trinket 2',16:'Main hand',17:'Off hand'},
                L:22,preset:'melee',library:d.guide,book:d.guide.records,inventory:d.inv,
                data:{views:d.views,quests:[]}
            });
            // Default preset melee has 0 drops (and strip q3 for initial collapsed empty-goal check)
            const savedQ=d.guide.instanceQuests['209'];
            delete d.guide.instanceQuests['209'];
            instanceGoal='melee';
            const dirEmptyCollapsed=instanceDirectory(false);
            const dirEmptyGoal=instanceDirectory(true);
            d.guide.instanceQuests['209']=savedQ;
            instanceGoal='caster';
            const dirCaster=instanceDirectory(true);
            const loot=instanceLoot(209,'Shadowfang Keep',d.views,22,'caster',d.inv);
            const prepReady=instancePrep(d.guide,719,new Set());
            const noGateTrip=instanceTrip(209,new Set(['q3']),undefined);
            return {dirEmptyCollapsed,dirEmptyGoal,dirCaster,loot,prepReady,noGateTrip}
        })()""",dict(guide=guide,views=views,inv=inv),extra=[('storageAvailability','ownedPanel')])
        # Empty goal keeps #instanceDirectory and #instanceGoal selector alive (both collapsed and open), and omits missing-record area 999
        self.assertIn('id="instanceDirectory"',result['dirEmptyCollapsed'])
        self.assertIn('id="instanceGoal"',result['dirEmptyCollapsed'])
        self.assertIn('id="instanceDirectory"',result['dirEmptyGoal'])
        self.assertIn('id="instanceGoal"',result['dirEmptyGoal'])
        self.assertIn('No dungeon quests or shortlisted melee drops',result['dirEmptyGoal'])
        self.assertNotIn('Missing Quest Cave',result['dirEmptyGoal'])
        self.assertNotIn('Missing Quest Cave',result['dirCaster'])
        # Deduplication & sort order:
        # 608 (+35 confirmed on slot 13 beats +40 unscored on slot 14!), 606 (+25 scored) ->
        # unscored/unknown items (601 slot 11, 604 slot 16, 603 slot 14, 609 slot 11) -> 602 (-30 scored) -> 605 (equipped)
        # 607 excluded because s.zone is missing
        ids=[r['item']['item_id'] for r in result['loot']]
        self.assertNotIn(607,ids)
        self.assertEqual(ids[:2],[608,606])
        self.assertEqual(ids[-2:],[602,605])
        by_id={r['item']['item_id']:r for r in result['loot']}
        self.assertEqual((by_id[608]['slot'],by_id[608]['unscored'],by_id[608]['delta']),(13,False,35))
        self.assertEqual((by_id[609]['slot'],by_id[609]['unscored'],by_id[609]['delta']),(1,False,None))
        self.assertIn('Score unavailable',result['dirCaster'])
        self.assertEqual(by_id[601]['slot'],11)
        self.assertTrue(by_id[601]['unscored'])
        self.assertEqual(by_id[603]['slot'],14)
        self.assertTrue(by_id[604]['unscored'])
        self.assertTrue(by_id[605]['wornInSlot'])
        # Already-equipped item omits Inspect button and shows Equipped instead of unscored warning
        self.assertNotIn('inspectArm-caster-5-605',result['dirCaster'])
        self.assertIn('<strong class="mint">Equipped</strong>',result['dirCaster'])
        # Ready quest does NOT show stale Prerequisite quests when Rewards history is absent
        self.assertEqual(result['prepReady']['rows'][0]['prereqs'],[])
        self.assertIn('No mapped outdoor entrance for this pickup route.',result['noGateTrip'])

    def test_sub_instance_areas_sunken_temple_and_forever_instances(self):
        self.sections['stats']=dict(level=60,faction='Alliance',race='Human',**{'class':'WARRIOR'})
        self.add('npc',101,'Shadowforge Guard',zoneID=1585,spawns={'1585':{'1':{'1':-1,'2':-1}}},minLevel=52)
        self.add('object',102,'Shadowforge Brazier',zoneID=1584,spawns={'1585':{'1':{'1':-1,'2':-1}}})
        self.add('npc',103,'Gordok Brute',zoneID=10022,spawns={'10022':{'1':{'1':-1,'2':-1}}},minLevel=58)
        self.add('npc',104,'Outdoor Only',zoneID=1585,spawns={'46':{'1':{'1':10,'2':20}}})
        self.add('npc',105,'Excavation Boss',zoneID=16732,spawns={'16732':{'1':{'1':-1,'2':-1}}})
        self.add('quest',201,'Into the Temple',zoneOrSort=1417,requiredLevel=45,requiredRaces=0)
        self.add('quest',202,'Excavation Delve',zoneOrSort=16732,requiredLevel=25,requiredRaces=0)
        self.add('quest',203,'Lordaeron Crypt',zoneOrSort=16611,requiredLevel=20,requiredRaces=0)
        self.add('quest',204,'Dalaran Siege',zoneOrSort=16544,requiredLevel=30,requiredRaces=0)
        self.add('quest',205,'Thane Hall',zoneOrSort=16919,requiredLevel=35,requiredRaces=0)
        report=self.read()
        self.assertEqual(report['records']['n101']['instance'],1584)
        self.assertEqual(report['records']['o102']['instance'],1584)
        self.assertEqual(report['records']['n103']['instance'],2557)
        self.assertNotIn('instance',report['records']['n104'])
        self.assertEqual(report['records']['n105']['instance'],16732)
        self.assertNotIn('1417',report.get('instanceQuests',{}))
        self.assertIn('q201',report['instanceQuests']['1477'])
        for area,qkey in [('16732','q202'),('16611','q203'),('16544','q204'),('16919','q205')]:
            self.assertIn(qkey,report['instanceQuests'][area])

    def test_skyborne_goblin_night_elf_races_check_requirements_and_item_cls(self):
        from tools.desk_library import _instance_candidate, check_requirements
        base=dict(requiredLevel=10,requiredClasses=0)
        sky_a=dict(level=20,faction='Alliance',race='Skyborne',**{'class':'MAGE'})
        sky_h=dict(level=20,faction='Horde',race='Skyborne',**{'class':'MAGE'})
        self.assertTrue(_instance_candidate({**base,'requiredRaces':4294967296},sky_a))
        self.assertTrue(_instance_candidate({**base,'requiredRaces':4294967373},sky_a))
        self.assertFalse(_instance_candidate({**base,'requiredRaces':8589934592},sky_a))
        self.assertFalse(_instance_candidate({**base,'requiredRaces':77},sky_a))
        self.assertTrue(_instance_candidate({**base,'requiredRaces':8589934592},sky_h))
        self.assertTrue(_instance_candidate({**base,'requiredRaces':8589934770},sky_h))
        self.assertFalse(_instance_candidate({**base,'requiredRaces':4294967296},sky_h))
        self.assertTrue(_instance_candidate({**base,'requiredRaces':4294967296},dict(sky_a,race='SKYBORNE_ALLIANCE')))
        self.assertFalse(_instance_candidate({**base,'requiredRaces':4294967296},dict(sky_h,race='SKYBORNE_ALLIANCE')))
        self.assertTrue(_instance_candidate({**base,'requiredRaces':8589934592},dict(sky_h,race='SKYBORNE_HORDE')))
        goblin=dict(level=20,faction='Horde',race='Goblin',**{'class':'ROGUE'})
        orc=dict(level=20,faction='Horde',race='Orc',**{'class':'ROGUE'})
        self.assertTrue(_instance_candidate({**base,'requiredRaces':256},goblin))
        self.assertTrue(_instance_candidate({**base,'requiredRaces':8589934770},goblin))
        self.assertFalse(_instance_candidate({**base,'requiredRaces':256},orc))
        for ne_name in ('NIGHT_ELF','Night Elf','NightElf'):
            self.assertTrue(_instance_candidate({**base,'requiredRaces':8},
                dict(level=20,faction='Alliance',race=ne_name,**{'class':'DRUID'})))
        for field in ('requiredSpell','requiredMaxLevel','requiredSpecialization',
                      'parentQuest','availableStartingWith'):
            self.assertTrue(check_requirements({field:42}),field)
            self.assertFalse(check_requirements({field:0}),field)
        self.add('item',301,'Potion',**{'class':0})
        self.add('item',302,'Quest Letter',**{'class':12})
        self.add('item',303,'Boundary',**{'class':20})
        self.add('item',304,'Too High',**{'class':21})
        self.add('item',305,'Negative',**{'class':-1})
        self.add('item',306,'Bool Class',**{'class':True})
        self.add('item',307,'Float Class',**{'class':12.0})
        records=self.read()['records']
        self.assertEqual((records['i301']['cls'],records['i302']['cls'],records['i303']['cls']),(0,12,20))
        for key in ('i304','i305','i306','i307'):
            self.assertNotIn('cls',records[key])

    def test_attach_history_completed_conflict_with_incomplete_earlier_and_active_sibling(self):
        from tools.desk_library import attach_history
        self.add('quest',501,'Broken Prereq Conflict',preQuestSingle={'1':99999},availableUntilCompleted=949)
        self.add('quest',502,'Active Sibling')
        self.add('quest',503,'Other Sibling',exclusiveTo={'1':502})
        self.add('quest',504,'Explicit Active')
        self.add('quest',505,'Explicit Sibling',exclusiveTo={'1':504})
        self.sections['quests']['502']=dict(title='Active Sibling',ready_for_turn_in=False)
        guide=self.read()
        self.assertTrue(guide['records']['q501']['incompleteEarlier'])
        attach_history(guide,{949,502,504},active_quests={504})
        self.assertEqual(guide['records']['q501']['completedConflict'],949)
        self.assertNotIn('pendingEarlier',guide['records']['q501'])
        self.assertNotIn('completed',guide['records']['q502'])
        self.assertNotIn('completedConflict',guide['records']['q503'])
        self.assertNotIn('completed',guide['records']['q504'])
        self.assertNotIn('completedConflict',guide['records']['q505'])

    def test_forever_world_real_dungeons_sunken_temple_skyborne_and_item_cls(self):
        from pathlib import Path
        from tools.desk_library import SUB_INSTANCE_AREAS, _instance_candidate
        from tools.forever_world import World
        world_path=Path(__file__).resolve().parents[1]/'local-data/world-reference/forever-world.jsonl'
        if not world_path.is_file():
            self.skipTest('forever-world.jsonl unavailable')
        world=World(world_path)
        stats=dict(level=60,faction='Alliance',race='Human',**{'class':'WARRIOR'})
        report=build(dict(sections=dict(stats=stats,bags={},quests={})),world,{})
        records=report['records']
        brd_1585=[(k,eid) for (k,eid),(r,_,_) in world.records.items()
                  if k in ('npc','object') and r['fields'].get('zoneID')==1585
                  and any(str(s).isdigit() and SUB_INSTANCE_AREAS.get(int(s),int(s))==1584
                          for s in (r['fields'].get('spawns') or {}))]
        self.assertGreaterEqual(len(brd_1585),50)
        for k,eid in brd_1585:
            self.assertEqual(records[('n' if k=='npc' else 'o')+str(eid)].get('instance'),1584)
        dm_sub=[(k,eid) for (k,eid),(r,_,_) in world.records.items()
                if k in ('npc','object') and r['fields'].get('zoneID') in ({2557}|set(range(10022,10028)))
                and any(str(s) in {'10022','10023','10024','10025','10026','10027'}
                        for s in (r['fields'].get('spawns') or {}))]
        self.assertGreaterEqual(len(dm_sub),50)
        for k,eid in dm_sub:
            self.assertEqual(records[('n' if k=='npc' else 'o')+str(eid)].get('instance'),2557)
        st_1417=[eid for (k,eid),(r,_,_) in world.records.items()
                 if k=='quest' and r['fields'].get('zoneOrSort')==1417]
        self.assertGreaterEqual(len(st_1417),9)
        self.assertNotIn('1417',report.get('instanceQuests',{}))
        expected_st=['q'+str(eid) for eid in st_1417
                     if _instance_candidate(world.records['quest',eid][0]['fields'],stats)]
        self.assertTrue(expected_st)
        self.assertTrue(set(expected_st).issubset(set(report['instanceQuests'].get('1477',[]))))
        sky_a_quests=[r['fields'] for (k,_),(r,_,_) in world.records.items()
                      if k=='quest' and r['fields'].get('requiredRaces')==4294967296]
        if sky_a_quests:
            for race in ('Skyborne','HighOrderSkyborne','HIGH_ORDER_SKYBORNE'):
                self.assertTrue(_instance_candidate(sky_a_quests[0],dict(level=60,faction='Alliance',race=race,**{'class':'MAGE'})))
            self.assertFalse(_instance_candidate(sky_a_quests[0],dict(level=60,faction='Horde',race='WindshaperSkyborne',**{'class':'MAGE'})))
            self.assertFalse(_instance_candidate(sky_a_quests[0],dict(level=60,faction='Alliance',race='Human',**{'class':'MAGE'})))
        self.assertTrue(_instance_candidate(dict(requiredLevel=1,requiredRaces=8589934592),dict(level=60,faction='Horde',race='WindshaperSkyborne',**{'class':'MAGE'})))
        self.assertFalse(_instance_candidate(dict(requiredLevel=1,requiredRaces=8589934592),dict(level=60,faction='Alliance',race='HighOrderSkyborne',**{'class':'MAGE'})))
        for cls_id in (0,5,7,9,12,13):
            sample_item=next(eid for (k,eid),(r,_,_) in world.records.items()
                             if k=='item' and r['fields'].get('class')==cls_id)
            self.assertEqual(records['i'+str(sample_item)].get('cls'),cls_id)
