import json
import unittest
from copy import deepcopy

from tools.desk_crafts import guide
from tools.forever_world import World
from tests.test_desk_models import js


class CraftSaveTests(unittest.TestCase):
    def test_restore_only_current_recipes_with_matching_output(self):
        plan = dict(orders=[[1, 20, 4], [2, 30, 1], [3, None, 2], [4, 40, 1]],
                    parts=True, source=[91])
        result = js('readCraftPlan', 'craftSnapshot', """readCraftPlan(JSON.stringify(d),[
          {id:1,output_item_id:20},{id:2,output_item_id:21},{id:4,output_item_id:40,learned:false}
        ])""", plan)
        self.assertEqual(result, dict(active=[[1, 4]], targets=[], paused=plan['orders'][1:],
                                      parts=True, source=[91]))

    def test_bag_targets_follow_stack_totals_yield_and_missing_captures(self):
        plan = dict(orders=[[1, 20, 10, 'bags'], [2, 30, 4]], parts=True, source=[])
        rows = js('readCraftPlan', 'craftSnapshot', """(()=>{
          const r={id:1,output_item_id:20,learned:true,yield_min:3};
          const run=(bags,patch={})=>readCraftPlan(JSON.stringify(d),[{...r,...patch},
            {id:2,output_item_id:30}],bags);
          return [run([{id:20,count:3},{id:20,count:2},{id:30,count:90}]),
            run([{id:20,count:12}]),run([]),run(null),run([],{yield_min:null}),
            run([],{ambiguous_output:true}),run([],{learned:null}),run([{id:20,count:-1}])]
        })()""", plan)
        self.assertEqual(rows[0]['active'], [[1, 2], [2, 4]])
        self.assertEqual(rows[1]['active'], [[2, 4]])
        self.assertEqual(rows[1]['targets'], [[1, dict(target=10, have=12, count=0)]])
        self.assertEqual(rows[2]['active'], [[1, 4], [2, 4]])
        for row in rows[3:]:
            self.assertEqual(row['active'], [[2, 4]])
            self.assertEqual(row['paused'], plan['orders'][:1])

    def test_restore_rejects_unsafe_combined_material_count(self):
        plan = dict(orders=[[1, None, 5000000], [2, None, 5000000]], parts=False, source=[])
        self.assertIsNone(js('readCraftPlan', 'craftSnapshot',
                             """readCraftPlan(JSON.stringify(d),[1,2].map(id=>({
                               id,materials:[{id:20,need:1000000000}]
                             })))""", plan))

    def test_invalid_storage_rejects_the_entire_list(self):
        plan = dict(orders=[[1, 20, 2]], parts=False, source=[])
        bad = [dict(plan, orders=[plan['orders'][0], row]) for row in
               ([1, 20, 3], [0, 10, 1], [2, -1, 1], [2, None, 0],
                [2, 10, 10000000], [2, 10, 1.5], [2, 10, '1'], [2, 10, 1, 'other'], [2, None, 1, 'bags'])]
        bad.extend([dict(plan, parts=1), dict(plan, source=['3']), dict(plan, source=[1, 1])])
        self.assertTrue(js('readCraftPlan', 'craftSnapshot',
                           """['{','null',' '.repeat(65537),...d.map(x=>JSON.stringify(x))]
                           .every(raw=>readCraftPlan(raw,[])===null)""", bad))


class GearComponentTests(unittest.TestCase):
    def plan(self, expression):
        return js('materialPlan','routeBookCode',"""(()=>{
          const mat=(id,need,have=0)=>({id,name:'Part '+id,need,have});
          const recipe=(id,materials,yield_min=1)=>({id:id+100,output_item_id:id,materials,yield_min});
          const a=recipe(1,[mat(3,2,1)],2), b=recipe(2,[mat(4,3)]);
          const crafts={recipes:[],referenceComponents:[a,b]};
          const guide={records:{i3:{links:{'Buy from':['n1']}},n1:{name:'Shop',spot:['Town',1,1,1,'pin']}}};
          const state={fill:true,make:new Set(),source:new Set(),avoid:new Set()};
          const banks=new Map([[3,[{count:2}]]]);
          const run=()=>gearParts([recipe(10,[mat(1,5,2),mat(2,1),mat(3,1,1)])],
                                 gearMakers(crafts),banks,state,guide,22,{});
          """+expression+"})()",{})

    def test_fill_uses_yield_and_counts_shared_stock_once(self):
        steps,raw,skipped,avoided=self.plan("""
          const p=run();
          state.source.add(1);
          const skipped=run().steps;
          state.source.clear();state.avoid.add('n1');
          return [p.steps.map(s=>s.count),p.stock.get(3),skipped,run().steps]
        """)
        self.assertEqual(steps,[2])
        self.assertEqual((raw['total'],raw['have'],raw['withdrawals'][0]['take']),(5,3,2))
        self.assertEqual(skipped,[])
        # The direct order has enough of item 3. Expansion would add a new gap.
        self.assertEqual(avoided,[])

    def test_nested_manual_steps_cycles_and_saved_conflict(self):
        self.assertEqual(self.plan("""
          state.fill=false;state.make=new Set([2,4]);
          const child=recipe(4,[mat(5,1)]);
          crafts.referenceComponents.push(child);
          const result=run().steps.map(s=>s.recipe.output_item_id);
          child.materials=[mat(2,1)];
          const cycle=run().steps;
          crafts.recipes=[{...a,learned:true,yield_min:5}];
          const saved=gearMakers(crafts).get(1).yield_min;
          crafts.recipes.push({...a,learned:true});
          return [result,cycle,saved,gearMakers(crafts).has(1)]
        """),[[4,2],[],5,False])


class SupplyRouteTests(unittest.TestCase):
    def route(self, stock, records, **options):
        guide=dict(records=records,here=1,origin=[10,10],continents={1:3,2:3,3:4})
        return js('supplyRoute','supplyPanel',"""
            supplyRoute(new Map(d.stock.map(m=>[m.id,m])),d.guide,22,
                        new Set(d.skip),new Set(d.done),d.vendorsOnly,d.shops)
            """,dict(stock=stock,guide=guide,**options))

    def test_quest_ingredients_share_bags_bank_and_stop(self):
        result=js('questRouteStock','supplyPanel',"""(()=>{
          const orders=[1,2].map(id=>({recipe:{id,materials:[
            {id:7,name:'Thread',need:3,have:4}]},count:2}));
          const batch={orders,items:[1,2,3].map(id=>({id,name:'Item '+id,
            required:5,left:2,banks:[{id,take:1}],order:orders[id-1]}))};
          const banks=new Map([[7,[{id:7,count:2}]]]);
          const stock=questRouteStock(batch,true,banks);
          const guide={records:{n1:{spot:['Map',1,1,1,'pin']},
            i7:{links:{'Buy from':['n1']}},i3:{links:{'Buy from':['n1']}}}};
          return [supplyRoute(stock,guide,22),stock.get(7).withdrawals,
            supplyRoute(questRouteStock(batch,false,banks),guide,22),
            supplyRoute(stock,guide,22,new Set(['n1']),new Set([3]))]
        })()""",{})
        trip,withdrawals,finished,avoided=result
        self.assertEqual(len(trip['steps']),1)
        self.assertEqual({m['id']:m['need'] for m in trip['steps'][0]['items']},{7:6,3:2})
        self.assertEqual({m['id']:m['goal'] for m in trip['steps'][0]['items']},{7:12,3:5})
        code=js('routeBookCode','routeBook(', "routeBookCode(d,'supply')",trip['steps'])
        self.assertIn(',B7:12+B3:5,',code)
        self.assertEqual([r['take'] for r in withdrawals],[2])
        self.assertEqual([m['id'] for m in finished['unmapped']],[1,2])
        self.assertEqual([m['id'] for m in avoided['unmapped']],[7])
        self.assertIn('avoided',avoided['unmapped'][0]['reason'])

    def test_supply_route_explains_filters(self):
        stock=[dict(id=1,total=1,have=0,made=0)]
        records={'i1':{'links':{'Loot from':['n1','n2']}},
                 'n1':dict(minLevel=38,spot=['Map',1,1,1,'pin']),
                 'n2':dict(minLevel=26,spot=['Map',1,2,2,'pin'])}
        self.assertIn('level 26',self.route(stock,records)['unmapped'][0]['reason'])
        self.assertIn('vendor',self.route(stock,records,vendorsOnly=True)['unmapped'][0]['reason'])

    def test_shop_pins_share_a_stop_and_fall_back_to_guide(self):
        stock=[dict(id=i,name='Thread',total=4,have=1,made=0) for i in (1,2)]
        shops={i:dict(at=123,spot=['Away',2,15,20,'shop pin']) for i in (1,2)}
        records={'i1':dict(links={'Buy from':['n1']}),'n1':dict(name='Trader',spot=['Here',1,2,3,'guide'])}
        route=self.route(stock,records,shops=shops,vendorsOnly=True)
        self.assertEqual(len(route['steps']),1)
        visit=route['steps'][0]
        self.assertEqual(visit['spot'][4],'shop pin')
        self.assertEqual([m['need'] for m in visit['items']],[3,3])
        fallback=self.route(stock,records,shops=shops,skip=[visit['key']],done=[2])
        self.assertEqual(fallback['steps'][0]['spot'][4],'guide')
        self.assertFalse(fallback['unmapped'])

    def test_auctionator_exact_quantities_for_gaps_and_mapped_supplies(self):
        result=js('supplyRoute','supplyPanel',"""(()=>{
          const stock=new Map(d.map(([id,name,total,have,made])=>[id,{id,name,total,have,made}]));
          const guide={records:{i1:{links:{'Buy from':['n1']}},n1:{spot:['Town',1,1,1,'pin']}}};
          const {steps,unmapped}=supplyRoute(stock,guide,10,new Set(),new Set([3]));
          const rows=auctionRows(steps,unmapped);
          return [rows.map(m=>m.gap),auctionCode('Quest',rows.map(m=>m.term)),
                  auctionCode('Quest',[])]
        })()""",[[1,"Spider's Silk",7,3,0],[2,'Salt',10,1,2],[3,'Done',4,0,0],
                 [4,'Unknown',4,None,0],[5,'Crafted',3,0,3],[6,'Owned',3,3,0]])
        self.assertEqual(result[0],[True,False])
        title,*terms=result[1].split('^')
        self.assertRegex(title,r'^AO Quest [0-9a-f]{8}$')
        self.assertEqual([t.split(';') for t in terms],[
            ['"Salt"']+['']*10+['#','','7'],
            ['"Spider\'s Silk"']+['']*10+['#','','4']])
        self.assertEqual(result[2],'')

    def test_auctionator_skips_placeholders_ambiguous_names_and_delimiters(self):
        terms=js('auctionRows','supplyPanel',"""
          auctionRows([],d.map((name,id)=>({id,name,need:2}))).filter(m=>m.term).map(m=>m.name)
        """,['Item #543','Bad^List','Two\nLists','X;Y','"Quoted"','|Hitem','Silk',' silk ','Étoffe'])
        self.assertEqual(terms,['Étoffe'])

    def test_saved_stop_controls_and_paste_text(self):
        page=js('supplyRoute','bankPlan',"""(()=>{
          Object.assign(globalThis,{library:{records:{}},L:10,esc:String,fmt:String,tag:String,lookup:()=>'',btn:(label,key)=>key});
          return supplyPanel(new Map([[23,{id:23,name:'Silk',total:4,have:1,made:0}]]),d)
        })()""",{'23':dict(at=123,spot=['Map 84',84,12,78,'/tway #84 12 78 Shop'])})
        for token in ('vendorShop23','avoidSupplyshop_84_12_78','gotSupply23',
                      '3 × Silk','1970-01-01 00:02 UTC','/tway #84 12 78 Shop',
                      'Copy supply route','AR3;1;84,1200,7800,B23:4,Saved shop visit / Silk;END',
                      'Withdraw planned bank stock first','AR1;1;84,1200,7800,Saved shop visit / 3x Silk;END'):
            self.assertIn(token,page)

    def test_collection_route_rejects_ambiguous_or_oversized_goals(self):
        result=js('routeBookCode','supplyPanel',"""(()=>{
          const stop=(...items)=>({spot:['Map',1,2,3],name:'Shop',items});
          const item={id:7,goal:3},one=stop(item),many=n=>stop(...Array.from({length:n},(_,i)=>({id:i+1,goal:1})));
          const huge=Array.from({length:64},(_,i)=>stop(...Array.from({length:32},(_,j)=>({id:i*32+j+1,goal:1}))));
          const mixed={...one,quests:[{id:1}]};
          const bad=[[one,one],[stop(item,item)],[many(33)],[stop()],[mixed],huge,
            ...[0,-1,1.1,4294967296,'2'].map(id=>[stop({...item,id})]),
            ...[0,-1,1.1,10000000,'2',undefined,null].map(goal=>[stop({...item,goal})])];
          globalThis.esc=String;
          return [bad.every(steps=>!routeBookCode(steps,'supply')),
            !routeBookCode([mixed],'turnin')&&!routeBookCode([one],'hunt'),
            routeBookCode([many(32)],'supply').startsWith('AR3;'),
            routeBookCode([stop({id:4294967295,goal:9999999})],'supply'),
            routeBook([many(33)],'supply')]
        })()""",{})
        self.assertEqual(result[:3],[True,True,True])
        self.assertIn('B4294967295:9999999',result[3])
        self.assertIn('Copy ordered route',result[4])
        self.assertNotIn('AR3;',result[4])

    def test_trail_prioritises_first_upgrade_and_groups_shared_sources(self):
        result=js('supplyRoute','supplyPanel',"""(()=>{
          const guide={here:1,records:{
            n1:{name:'Local',spot:['Here',1,4,5,'pin']},
            n2:{name:'Away',spot:['Away',2,10,20,'pin']},
            i1:{name:'Boots',links:{'Loot from':['n2']}},
            i2:{name:'Ring',links:{'Buy from':['n1']}},
            i3:{name:'Hat',links:{'Buy from':['n2']}}}};
          const items=[1,2,3].map(id=>({id}));
          const route=(order,skip=[],vendors=false)=>itemRoute(items,guide,22,new Set(skip),vendors,order);
          return [route(true).steps.map(s=>s.items.map(i=>i.id)),route(false).steps[0].key,
            route(true,['n2']).unmapped.map(m=>m.id),route(true,[],true).unmapped.map(m=>m.id),
            routeBookCode(route(true).steps,'hunt')]
        })()""",{})
        self.assertEqual(result[:4],[[[1,3],[2]],'n1',[1,3],[1]])
        self.assertIn('AR3;2;2,1000,2000,H1:1+H3:1,',result[4])

    def test_trail_filters_stock_and_preserves_step_identity(self):
        result=js('targetStatus','loadTargets',"""(()=>{
          globalThis.names={};globalThis.bankLocation=String;const steps=Array.from({length:8},(_,i)=>({
            index:7-i,item:{id:i+1,bag:i===3?0:null,choice:i===4?1:null}}));
          const stock={bags:[{id:1}],equipped:[{id:2}],character_bank:[{id:3}],
            containers:[{id:6}],account_bank:[{id:7}]};
          return gearHuntItems(steps,stock).map(m=>[m.id,m.rank,m.index])
        })()""",{})
        self.assertEqual(result,[[7,7,1],[8,8,0]])

    def test_gear_order_prefers_saved_recipe_and_omits_ambiguous_outputs(self):
        result=js('gearOrderRecipes','trailMaterials',"""(()=>{
          const items=[1,2,3,4,5].map(id=>({id,name:'Item '+id,ids:[100+id]}));
          const referenceRecipes=items.map(i=>({id:i.ids[0],name:i.name,output_item_id:i.id,materials:[{need:5}]}));
          referenceRecipes[3].name='Mismatch';
          referenceRecipes[4].output_item_id=77;
          const recipes=[{...referenceRecipes[0],learned:true,materials:[{need:7}]},
                         {...referenceRecipes[1],learned:true,ambiguous_output:true}];
          const {orders,unresolved}=gearOrderRecipes(new Map([['Tailoring',items]]),{recipes,referenceRecipes});
          return [orders.map(o=>[o.item.id,o.saved,o.recipe.materials[0].need]),unresolved.map(i=>i.id)]
        })()""",{})
        self.assertEqual(result,[[[1,True,7],[3,False,5]],[2,4,5]])

    def test_trail_craft_sources_match_exact_item_and_slot(self):
        result=js('trailCraftGroups','trailCraftPanel',"""(()=>{
          globalThis.craftJobs={11:'Tailoring'};
          const items=[1,2,3,4].map(id=>({id,slot:id,name:'Silk'}));
          const sources=[{kind:'crafted',detail:{spellId:17,profession:11}}];
          const choices=[1,2,3].map(item_id=>({item_id,sources,name:item_id===2?'Different':'Silk'}));
          const view={slots:[{slot:1,choices},{slot:2,choices}]};
          const recipes=[{output_item_id:4,id:33,learned:true}];
          return [...trailCraftGroups(items,view,recipes)].map(([name,rows])=>[name,rows.map(m=>[m.id,m.ids])])
        })()""",{})
        self.assertEqual(result,[['Tailoring',[[1,[17]]]],['Saved recipes',[[4,[33]]]]])

    def test_mapped_source_uses_entrance_index_only_for_approaches(self):
        result=js('mappedSource','trailCraftGroups',"""(()=>{
          globalThis.esc=String;globalThis.fmt=String;globalThis.btn=(text,act)=>act;
          const lead={spot:['Forest',1,10,15],name:'Entrance',items:[{method:'Inside'}]};
          return [mappedSource({...lead,key:'d209_0',entrance:true}),mappedSource({...lead,key:'n15'})]
        })()""",{})
        self.assertIn('vendorGated209_0',result[0])
        self.assertIn('vendorRefn15',result[1])

    def test_entrances_group_verified_drops_and_keep_direct_stops_first(self):
        result=js('supplyRoute','supplyPanel',"""(()=>{
          const guide={records:{n1:{name:'Direct',spot:['Town',1,3,4,'pin']}},
            entrances:{d209_0:{area:209,name:'Keep',spot:['Forest',1421,44.8,67.8,'pin']}}};
          const items=[1,2,3,4,5,6,7].map(id=>{
            guide.records['i'+id]={name:'Item '+id,links:id===3?{'Loot from':['n1']}:{}};
            return {id,name:id===4?'Mismatch':'Item '+id,sourceKinds:[id===5?'crafted':'drop'],
             sources:[{kind:'drop',zone:id===6?'Wrong':'Keep',npc:'Boss',detail:{zoneId:id===7?19:209}}]}
          });
          const run=(skip=[],vendors=false)=>itemRoute(items,guide,22,new Set(skip),vendors,true);
          const route=run();
          return [route.steps.map(s=>[s.key,s.items.map(x=>x.id)]),route.unmapped.length,
            routeBookCode(route.steps,'hunt'),run(['d209_0']).steps.length,run([],true).steps.length,
            run(['n1']).steps[0].items.length]
        })()""",{})
        self.assertEqual(result[0],[['d209_0',[1,2]],['n1',[3]]])
        self.assertEqual(result[1],4)
        self.assertIn('AR3;2;1421,4480,6780,H1:1+H2:1,Entrance Keep',result[2])
        self.assertEqual(result[3:],[1,0,3])

    def test_hunt_respects_source_choices_for_each_item(self):
        result=js('supplyRoute','supplyPanel',"""(()=>{
          const items=['drop','soldBy','crafted','quest'].map((kind,i)=>({id:i+1,sourceKinds:[kind]}));
          const shop={name:'Shop',spot:['Home',1,10,10,'pin']};
          const records={n1:shop,n2:{...shop,name:'Drop'},n3:{...shop,name:'Node'}};
          for(const item of items)records['i'+item.id]={name:'Item '+item.id,
              links:{'Buy from':['n1'],'Loot from':['n2'],'Gather from':['n3']}};
          const route=itemRoute(items,{records},22);
          return [route.steps.flatMap(s=>s.items.map(x=>[x.id,x.method])).sort(),route.unmapped.map(x=>x.id)]
        })()""",{})
        self.assertEqual(result,[[[1,'Loot from'],[2,'Buy from']],[3,4]])

    def test_instance_groups_are_exact_and_do_not_multiply_alternate_entrances(self):
        result=js('supplyRoute','supplyPanel',"""(()=>{
          const point={area:209,name:'Keep',spot:['Map',1,10,10,'pin']};
          const guide={records:{},entrances:{a:point,b:point,c:{...point,area:7,name:'Cave'}}};
          const sources=[{kind:'drop',detail:{zoneId:209},zone:'Keep'},
             {kind:'drop',detail:{zoneId:7},zone:'Cave'},{kind:'soldBy'}];
          const stock=Array.from({length:9},(_,i)=>{
            guide.records['i'+i]={name:'Item',level:i===4?23:22};
            return {id:i,name:'Item',sources}
          });
          stock[0].bag=0;stock[1].sourceKinds=['soldBy'];stock[2].level=23;stock[3].name='Wrong';
          stock[5].sources=[{...sources[0],zone:'Cave'}];
          stock[6].sources=[sources[2]];
          return instanceGroups(stock,guide,22,[{id:7}]).map(g=>[g.name,g.entrances.length,
            g.items.map(x=>[x.id,x.sources.map(s=>s.zone)])])
        })()""",{})
        self.assertEqual(result,[['Keep',2,[[8,['Keep']]]],['Cave',1,[[8,['Cave']]]]])

    def test_mapped_outfit_keeps_bags_and_matches_source_and_level(self):
        result=js('supplyRoute','supplyPanel',"""(()=>{
          const spot=['Forest',1,10,15,'pin'];
          const guide={records:{n1:{spot,minLevel:27},n2:{spot,skipLoot:true},
            i1:{name:'Mantle',links:{'Loot from':['n1','n2']}},
            i2:{name:'Pads'},i3:{name:'Ring',links:{'Buy from':['n1']}}},
            entrances:{d209_0:{area:209,name:'Keep',spot}}};
          const items=[{id:1,name:'Mantle'},{id:2,name:'Pads',sources:[
            {kind:'drop',zone:'Keep',detail:{zoneId:209}}]},
            {id:3,name:'Ring',sourceKinds:['drop']},{id:4,bag:0}];
          return [[22],[27],[22,[{id:1}]]].map(([level,bank])=>
            mappedOutfitStock(items,guide,level,bank).map(x=>x.id))
        })()""",{})
        self.assertEqual(result,[[2,4],[1,2,4],[1,2,4]])

    def test_item_hunt_exact_variant_level_and_alternate_stops(self):
        def point(name,**kw):
            return dict(name=name,spot=['Home',1,10,10,name],**kw)

        drops={'Loot from':['n1','n2','n3','n4']}
        records={'i1':dict(name='Choker',level=60,links=drops),
                 'i2':dict(name='Choker',level=1,links=drops),
                 'i3':dict(name='Other',links=drops),
                 'i4':dict(name='Boots',links=drops),
                 'i5':dict(name='Belt',links={'Buy from':['n3']}),
                 'n1':point('Friendly',skipLoot=True),'n2':point('Too high',minLevel=23),
                 'n3':point('Shared'),'n4':point('Alternate')}
        items=[dict(id=i,name='Choker') for i in (1,2,3,6)]
        items.extend([dict(id=4,name='Boots',level=23),dict(id=5)])
        def route(skip=(),vendors=False):
            return js('supplyRoute','supplyPanel',
                      'itemRoute(d.items,d.guide,22,new Set(d.skip),d.vendors)',
                      dict(items=items,guide=dict(records=records),skip=skip,vendors=vendors))

        r=route()
        self.assertEqual([s['key'] for s in r['steps']],['n3'])
        self.assertEqual([m['id'] for m in r['steps'][0]['items']],[2,5])
        page=js('routeBookCode','supplyPanel',"""(()=>{
          globalThis.esc=String;
          return routeBook(d,'hunt')
        })()""",r['steps'])
        self.assertIn('Copy hunt route',page)
        self.assertIn('AR3;1;1,1000,1000,H2:1+H5:1,',page)
        self.assertIn('AR1;1;',page)
        self.assertEqual({m['id']:m['reason'] for m in r['unmapped']},
                         {1:'Guide level 60',3:'Guide name differs',4:'Catalogue level 23',6:'No Guide record'})
        self.assertEqual(route(['n3'])['steps'][0]['key'],'n4')
        self.assertEqual([m['id'] for m in route(vendors=True)['steps'][0]['items']],[5])

    def test_shortfalls_and_shared_stops(self):
        stock=[dict(id=i,total=5,have=1,made=2) for i in range(1,6)]
        stock[2]['have']=None
        stock[3]['made']=4
        records={'i1':{'links':{'Buy from':['n1','n2']}},
                 'i2':{'links':{'Loot from':['n2','n3','n4','n5']}},
                 'n1':dict(spot=['Home',1,10,10,'near']),
                 'n2':dict(spot=['Home',1,60,40,'shared']),
                 'n3':dict(spot=['Home',1,10,10,'friendly'],skipLoot=True),
                 'n4':dict(spot=['Home',1,10,10,'high'],minLevel=23),
                 'n5':dict(spot=['Home',1,99,99,''])}
        result=self.route(stock,records)
        self.assertEqual([s['key'] for s in result['steps']],['n2'])
        self.assertEqual([i['need'] for i in result['steps'][0]['items']],[2,2])
        self.assertEqual([i['goal'] for i in result['steps'][0]['items']],[3,3])
        self.assertEqual(result['unknown'],[stock[2]])
        self.assertEqual([m['id'] for m in result['unmapped']],[5])
        for options in [dict(skip=['n2']),dict(vendorsOnly=True)]:
            r=self.route(stock,records,done=[5],**options)
            self.assertEqual([s['key'] for s in r['steps']],['n1'])
            self.assertEqual([m['id'] for m in r['unmapped']],[2])

    def test_map_then_distance_then_continent(self):
        stock=[dict(id=1,total=1,have=0,made=0)]
        records={'i1':{'links':{'Buy from':['n1','n2','n3','n4','n5']}}}
        for i,zone in enumerate([3,2,1,1,1],1):
            records['n'+str(i)]=dict(spot=['Zone',zone,15-i,10,'pin'],skipVendor=i==5)
        self.assertEqual(self.route(stock,records)['steps'][0]['key'],'n4')
        self.assertEqual(self.route(stock,records,skip=['n3','n4'])['steps'][0]['key'],'n2')


class MaterialPlanTests(unittest.TestCase):
    def test_mixed_bundles_and_incremental_cost(self):
        result=js('materialPlan','workshop','''(()=>{
            const offers={1:[{size:5,price:40,slot:3},{size:3,price:27,slot:2}]};
            const demand=n=>new Map([[1,{id:1,total:n,have:0,made:0}]]);
            const cost=(n,old=0)=>shoppingCost(demand(n),offers,new Map(),demand(old)).total;
            const mixed=shoppingCost(demand(8),offers);
            const manual=shoppingCost(demand(8),offers,new Map([[1,4]]));
            return [mixed.total,mixed.lines[0].quote.bundles.length,cost(5,4),cost(8,5),
                    manual.total,shoppingCost(demand(8),{}).unknown,cost(3),shoppingCost(demand(1001),offers).unknown]
        })()''',{})
        self.assertEqual(result,[67,2,0,27,32,1,27,1])

    def test_prefer_cost_uses_complete_quotes_and_component_alternatives(self):
        coat=dict(self.recipe(1,101,[(10,1,0)]),can_skill_up=True,relative_difficulty='optimal')
        vest=dict(self.recipe(2,102,[(11,1,0)]),can_skill_up=True,relative_difficulty='medium')
        missing=dict(self.recipe(3,103,[(9,1,0)]),can_skill_up=True,relative_difficulty='optimal')
        part=self.recipe(4,10,[(12,2,0)])
        result=js('materialPlan','workshop','''[false,true].map(mode=>
            skillOptions(d,new Map(),false,new Map(),new Set(),new Map([[10,120],[11,25],[12,20]]),mode)
              .map(x=>[x.recipe.id,x.cost,x.parts]))''',dict(recipes=[coat,vest,missing],components=[part]))
        self.assertEqual(result[0][0],[1,120,False])
        self.assertEqual(result[1],[[2,25,False],[1,40,True],[3,None,False]])

    def skills(self, recipes, orders=(), expand=False, banks=(), components=(), source=(), rank=None):
        return js('materialPlan','workshop',
                  'skillOptions(d.c,new Map(d.orders),d.expand,new Map(d.banks),new Set(d.source))',
                  dict(c=dict(recipes=recipes,components=components,rank=rank),
                       orders=orders,expand=expand,banks=banks,source=source))

    def training(self, recipes, attempts, orders=(), banks=(), offers=None, protected=(), components=(),
                 prices=(), rank=None, level=2, expand=False):
        return js('materialPlan','workshop',"""(()=>{
          const {state,trials}=trainingSearch(d.c,new Map(d.orders),d.expand,new Map(d.banks),
            new Set(),new Map(d.prices),new Set(d.protected),d.attempts,d.level);
          for(const _ of trials){}
          for(const row of new Set(Object.values(state.best)))row.add=row.add.map(([r,n])=>[r.id,n]);
          return state
        })()""",dict(c=dict(recipes=recipes,components=components,rank=rank,offers=offers or {}),
                     orders=orders,expand=expand,banks=banks,prices=prices,protected=protected,
                     attempts=attempts,level=level))

    def test_training_charges_shared_stock_and_merchant_bundles(self):
        a=dict(self.recipe(1,101,[(10,2,2),(11,1,3)]),can_skill_up=True,relative_difficulty='optimal')
        b=dict(self.recipe(2,102,[(10,1,2),(12,1,2)]),can_skill_up=True,relative_difficulty='medium')
        # Reserve one A. Its 2 units of stock are already spent. Withdraw 1 more unit.
        result=self.training([a,b],5,orders=[[1,1]],banks=[[10,[dict(count=1)]]],
                             offers={10:[dict(size=5,price=7,slot=1)]},prices=[[11,3],[12,10]])
        self.assertEqual(result['valid'],6)
        best=result['best']
        variants=[]
        for n in range(6):
            leather=2*n+(5-n)-1
            thread=max(n-2,0)
            cord=max(5-n-2,0)
            variants.append((7*((leather+4)//5)+thread*3+cord*10,leather+thread+cord,-n))
        self.assertEqual(best['price']['cost'],min(variants)[0])
        self.assertEqual(best['price']['add'],[[1,3],[2,2]])
        self.assertEqual(best['price']['withdraw'],1)
        self.assertEqual(best['supplies']['units'],min(x[1] for x in variants))
        self.assertEqual(best['difficulty']['add'],[[1,5]])

    def test_training_excludes_unsafe_or_blocked_combinations(self):
        a=dict(self.recipe(1,101,[(10,1,6)]),can_skill_up=True,relative_difficulty='optimal')
        b=dict(self.recipe(2,102,[(11,1,3)]),can_skill_up=True,relative_difficulty='medium')
        for patch in (dict(learned=False),dict(unmet=['Anvil']),dict(cooldown=dict(charges=2)),
                      dict(reported_craftable_count=2),dict(cooldown=dict(remaining_seconds=10)),
                      dict(relative_difficulty='trivial'),dict(skill_ups_reported=0)):
            self.assertFalse(self.training([dict(a,**patch)],3)['valid'])
        limited=dict(a,reported_craftable_count=2)
        self.assertFalse(self.training([limited],7)['valid'])
        self.assertTrue(self.skills([limited],orders=[[1,6]])[0]['limits'])
        self.assertFalse(self.training([a,b],3,protected=[10],level=0)['valid'])
        self.assertFalse(self.training([a,b],3,rank=dict(rank=75,max_rank=75))['valid'])
        self.assertFalse(self.training([a,b],21)['valid'])
        best=self.training([dict(a,cooldown=dict(charges=2)),b],3)['best']
        self.assertEqual(best['difficulty']['add'],[[1,2],[2,1]])

    def test_training_components_respect_yield_limits_and_quest_stock(self):
        a=dict(self.recipe(1,101,[(10,1,0)]),can_skill_up=True,relative_difficulty='optimal')
        component=dict(self.recipe(3,10,[(11,2,6)],2),cooldown=dict(charges=3))
        result=self.training([a],5,components=[component])
        row=result['best']['supplies']
        self.assertTrue(row['parts'])
        self.assertEqual((row['make'],row['units'],row['cost']),(3,0,0))
        result=self.training([a],5,components=[component],protected=[11])
        self.assertNotIn('price',result['best'])
        self.assertFalse(result['best']['supplies']['parts'])
        self.assertFalse(self.training([a],7,components=[component],expand=True)['valid'])

    def test_skill_ranking_changes_when_stock_is_reserved(self):
        easy=dict(self.recipe(1,101,[(10,1,1)]),can_skill_up=True,relative_difficulty='easy')
        optimal=dict(self.recipe(2,102,[(11,1,0)]),can_skill_up=True,relative_difficulty='optimal')
        recipes=[optimal,easy]
        self.assertEqual(self.skills(recipes)[0]['recipe']['id'],1)
        self.assertEqual(self.skills(recipes,orders=[[1,1]])[0]['recipe']['id'],2)
        result=self.skills(recipes,orders=[[1,1]],banks=[[11,[dict(count=2,slot=3)]]])
        self.assertEqual(result[0]['withdraw'][0]['count'],1)
        self.assertEqual(result[0]['tier'],1)
        self.assertEqual(self.skills(recipes,rank=dict(rank=75,max_rank=75)),[])

    def test_skill_plan_considers_hidden_parts_and_cooldown(self):
        coat=dict(self.recipe(1,101,[(10,3,0)]),can_skill_up=True,relative_difficulty='medium')
        part=dict(self.recipe(2,10,[(12,1,6)],2),name='Thread')
        result,=self.skills([coat],components=[part])
        self.assertEqual(result['make'],[dict(name='Thread',count=2)])
        self.assertTrue(result['parts'])
        self.assertEqual(result['tier'],1)
        part['reported_craftable_count']=0
        conflict,=self.skills([dict(coat,reported_craftable_count=0)],components=[part])
        self.assertEqual(conflict['limits'],['Thread'])
        self.assertEqual(conflict['tier'],2)
        part['cooldown']=dict(charges=1)
        direct,=self.skills([coat],components=[part])
        self.assertFalse(direct['parts'])
        expanded,=self.skills([coat],expand=True,components=[part])
        self.assertEqual(expanded['blocked'],['Thread'])
        manual,=self.skills([coat],expand=True,components=[part],source=[10])
        self.assertEqual(manual['units'],3)

    def test_skill_options_exclude_conflicting_or_unknown_records(self):
        r=dict(self.recipe(1,101,[(10,1,1)]),can_skill_up=True,relative_difficulty='optimal')
        for change in (dict(learned=False),dict(can_skill_up=False),dict(relative_difficulty='trivial'),
                       dict(relative_difficulty=None),dict(skill_ups_reported=0),
                       dict(materials=[dict(id=10,need=1,have=None)])):
            self.assertEqual(self.skills([dict(r,**change)]),[])

    def plan(self, recipes, orders, expand=True, banks=(), source=()):
        return js('materialPlan','workshop','''(()=>{
            const p=materialPlan(d.recipes,new Map(d.orders),d.expand,new Map(d.banks),new Set(d.source));
            return {steps:p.steps.map(x=>[x.recipe.id,x.count]),stock:Object.fromEntries(p.stock)}
        })()''', dict(recipes=recipes,orders=orders,expand=expand,banks=banks,source=source))

    def test_recipe_preview_separates_raw_game_counts_from_reserved_stock(self):
        recipe=dict(self.recipe(1,100,[(10,1,4),(11,1,2)]),crafts_from_bags=2,reported_craftable_count=2)
        held,free=js('recipePreview','workshop',
                     '[recipePreview(d,new Set([10])),recipePreview(d,new Set())]',recipe)
        self.assertEqual(held['crafts_from_bags'],0)
        self.assertEqual(held['reported_craftable_count'],2)
        self.assertEqual(held['materials'][0]['reserved'],4)
        self.assertEqual([m['have'] for m in held['materials']],[0,2])
        self.assertEqual(free,recipe)

    def test_skill_choice_skips_extra_demand_for_reserved_materials(self):
        recipe=dict(self.recipe(1,100,[(10,1,4)]),can_skill_up=True,relative_difficulty='optimal')
        result=js('materialPlan','workshop',"""[new Set([10]),new Set()].map(keep=>
           skillOptions(d,new Map(),false,new Map(),new Set(),new Map(),false,keep).map(r=>r.recipe.id))""",
                  dict(recipes=[recipe]))
        self.assertEqual(result,[[],[1]])

    def test_workshop_prices_shared_stock_once_and_preserves_orders(self):
        recipes=[dict(self.recipe(i,100+i,[(10,3,4)]),reported_craftable_count=1) for i in (1,2)]
        result=js('materialPlan','workshop',"""(()=>{
          const orders=new Map([[1,2]]),items=[{recipe:1},{recipe:2}];
          const plan=(list,active=new Map(),banks=new Map(),keep=new Set())=>
            craftSetPlan(list,{recipes:d},active,false,banks,new Set(),keep,new Map([[10,5]]));
          const both=plan(items),more=plan(items,orders),first=()=>plan(items.slice(0,1)).state;
          const states=[first(),both.state,plan(items,new Map(),new Map([[10,[{count:2}]]])).state];
          const copy={id:10,bag:0};
          states.push(both.conflicts([copy]),plan(items.slice(0,1)).conflicts([copy]));
          d[0].learned=null;states.push(first());d[0].learned=true;
          d[0].cooldown={remaining_seconds:120};
          states.push(first());
          d[0].cooldown=null;d[0].reported_craftable_count=null;
          states.push(first());
          return [states,both.units,both.price,more.units,[...orders],plan(items,new Map(),new Map(),new Set([10])).units]
        })()""",recipes)
        self.assertEqual(result,[['Ready in bags','Materials needed','Withdraw first',True,False,'Check in game','Blocked','Check in game'],
                                 2,10,5,[[1,2]],6])

    def test_workshop_reports_bundle_quotes_missing_prices_and_quote_age(self):
        recipes=[dict(self.recipe(1,101,[(10,7,1),(11,2,0),(12,3,0),(13,1,0)]),reported_craftable_count=0)]
        for m,label in zip(recipes[0]['materials'],('Coarse Thread','Light Hide','<Whelp Scale>','Salt')):
            m['name']=label
        now=1767500000
        raw=dict(recipes=recipes,offers={'10':[dict(slot=2,size=5,price=400)]},
                 previousOffers={'11':[now-3*86400-120,dict(slot=4,size=2,price=250)],
                                 '13':[now-4000,dict(slot=1,size=1,price=50)]})
        result=js('materialPlan','workshop',"""(()=>{
          Object.assign(globalThis,{
            esc:s=>String(s??'').replace(/[&<>\"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),
            fmt:n=>n==null?'—':Number(n.toFixed(2)).toLocaleString('en-GB'),
            tag:v=>`<span class="tag">${esc(v)}</span>`,
            btn:(l,a)=>`<button data-act="${a}">${esc(l)}</button>`,
            manualPrices:new Map(),preferCost:false,basket:new Map([[1,1]])
          });
          const withHist=pricedCrafts(d.raw,true,d.now);
          const curOnly=pricedCrafts(d.raw,false,d.now);
          const planH=craftSetPlan([{recipe:1}],withHist,new Map(),false,new Map(),new Set(),new Set(),new Map());
          const planC=craftSetPlan([{recipe:1}],curOnly,new Map(),false,new Map(),new Set(),new Set(),new Map());
          const manual=craftSetPlan([{recipe:1}],withHist,new Map(),false,new Map(),new Set(),new Set(),new Map([[11,99],[12,10],[13,5]]));
          const rev=pricedCrafts({...d.raw,recipes:[{...d.raw.recipes[0],materials:[...d.raw.recipes[0].materials].reverse()}]},true,d.now);
          const planRev=craftSetPlan([{recipe:1}],rev,new Map(),false,new Map(),new Set(),new Set(),new Map());
          const overRecipe={...d.raw.recipes[0],id:2,materials:[{id:10,name:'Coarse Thread',need:1005,have:0}]};
          const overPlan=craftSetPlan([{recipe:2}],{...withHist,recipes:[overRecipe]},new Map(),false,new Map(),new Set(),new Set(),new Map());
          const overflowRecipe={...d.raw.recipes[0],id:3,materials:[{id:20,name:'Gem A',need:600,have:0},{id:21,name:'Gem B',need:600,have:0},{id:12,name:'<Whelp Scale>',need:1,have:0}]};
          const overflowPlan=craftSetPlan([{recipe:3}],{...withHist,recipes:[overflowRecipe]},new Map(),false,new Map(),new Set(),new Set(),new Map([[20,9000000000000],[21,9000000000000]]));
          const singleOver=shoppingCost(new Map([[20,{id:20,name:'Gem A',total:1000000,have:0,made:0}]]),{},new Map([[20,9999999999999]]));
          const nullManual=shoppingCost(new Map([[12,{id:12,name:'Scale',total:1,have:0,made:0}]]),{},new Map([[12,null]]));
          const unknownStock=shoppingCost(new Map([[10,{id:10,total:2,have:null,made:0}]]),withHist.offers);
          const panel=materialPrices(withHist,materialPlan(withHist.recipes,basket,false,new Map(),new Set()).stock);
          const panelCur=materialPrices(curOnly,materialPlan(curOnly.recipes,basket,false,new Map(),new Set()).stock);
          const panelNoAges=materialPrices({recipes:d.raw.recipes,offers:{11:[{slot:4,size:2,price:250}]},dates:{11:'2026-01-01 00:00 UTC'},historyEnabled:true},
            materialPlan(d.raw.recipes,basket,false,new Map(),new Set()).stock);
          const sumH=craftPriceSummary([{plan:planH}],withHist);
          const sumC=craftPriceSummary([{plan:planC}],curOnly);
          const sumOver=craftPriceSummary([{plan:overPlan}],withHist);
          const sumFullNoHist=craftPriceSummary([{plan:manual}],curOnly);
          return {
            priceH:planH.price,subtotalH:planH.bill.total,
            unpricedH:planH.bill.unpriced,
            datedCountH:planH.dated.length,oldestH:planH.oldest,
            datedIdsRev:planRev.dated.map(x=>x.id),oldestRev:planRev.oldest,
            note10:quoteSource(planH.priced.get(10).quote,10,withHist,6),
            note11:quoteSource(planH.priced.get(11).quote,11,withHist,2),
            subtotalC:planC.bill.total,unpricedC:planC.bill.unpriced,datedC:planC.dated,
            priceM:manual.price,datedM:manual.dated,
            noteM11:quoteSource(manual.priced.get(11).quote,11,withHist,2),
            headerH:craftPriceHeader(planH),headerM:craftPriceHeader(manual),
            headerOver:craftPriceHeader(overPlan),headerOverflow:craftPriceHeader(overflowPlan),
            sumH,sumC,sumOver,sumFullNoHist,
            singleOver:singleOver.unpriced,nullManual:nullManual.unpriced,unknownStock:unknownStock.unpriced,
            panel,panelCur,panelNoAges,
            ages:[quoteAge(0),quoteAge(3599),quoteAge(3600),quoteAge(86399),quoteAge(86400),quoteAge(3*86400+120),quoteAge(-1),quoteAge(NaN)]
          }
        })()""",dict(raw=raw,now=now))
        self.assertIsNone(result['priceH'])
        self.assertEqual(result['subtotalH'],800+250+50)
        self.assertEqual(result['unpricedH'],[dict(id=12,name='<Whelp Scale>',count=3,reason='no price')])
        self.assertEqual(result['datedCountH'],2)
        self.assertEqual(result['oldestH']['id'],11)
        self.assertEqual(result['datedIdsRev'],[13,11])
        self.assertEqual(result['oldestRev']['id'],11)
        self.assertEqual(result['oldestH']['age'],3*86400+120)
        self.assertIn('2 × bundle of 5 (slot 2) · 4 spare · current save',result['note10'])
        self.assertIn('1 × bundle of 2 (slot 4) · 0 spare · ',result['note11'])
        self.assertIn('(3d old)',result['note11'])
        self.assertEqual(result['subtotalC'],800)
        self.assertEqual([u['id'] for u in result['unpricedC']],[11,12,13])
        self.assertEqual(result['datedC'],[])
        self.assertEqual(result['priceM'],800+198+30+5)
        self.assertEqual(result['datedM'],[])
        self.assertEqual(result['noteM11'],'2 at your unit price')
        self.assertIn('Known subtotal 11s 0c · 1 unpriced · oldest quote',result['headerH'])
        self.assertIn('(3d old)',result['headerH'])
        self.assertEqual(result['headerM'],'Shopping list · 12 units · 10s 33c')
        self.assertEqual(result['headerOver'],'Shopping list · 1,005 units · Incomplete prices (1 unpriced)')
        self.assertEqual(result['headerOverflow'],'Shopping list · 1,201 units · Total too large · 1 unpriced')
        self.assertTrue(result['sumH']['needPrices'])
        self.assertIn('Missing prices: &lt;Whelp Scale&gt;',result['sumH']['note'])
        self.assertIn('(3d old)',result['sumH']['note'])
        self.assertIn('2 saved shop quotes excluded in Craft',result['sumC']['note'])
        self.assertTrue(result['sumOver']['needPrices'])
        self.assertIn('Unpriced: Coarse Thread (over 1,000 units)',result['sumOver']['note'])
        self.assertFalse(result['sumFullNoHist']['needPrices'])
        self.assertNotIn('excluded in Craft',result['sumFullNoHist']['note'])
        self.assertEqual(result['singleOver'],[dict(id=20,name='Gem A',count=1000000,reason='total too large')])
        self.assertEqual(result['nullManual'],[dict(id=12,name='Scale',count=1,reason='no price')])
        self.assertEqual(result['unknownStock'],[dict(id=10,name='Item #10',count=None,reason='unknown stock')])
        self.assertNotIn('<Whelp Scale>',result['panel'])
        self.assertIn('&lt;Whelp Scale&gt; (no price)',result['panel'])
        self.assertIn('Basket uses 2 saved shop quotes · oldest ',result['panel'])
        self.assertIn('(3d old)',result['panel'])
        self.assertNotIn('Basket uses ',result['panelCur'])
        self.assertIn('2 saved shop quotes · up to seven days old · excluded',result['panelCur'])
        self.assertNotIn('()',result['panelNoAges'])
        self.assertIn('2026-01-01 00:00 UTC',result['panelNoAges'])
        self.assertEqual(result['ages'],['under 1h old','under 1h old','1h old','23h old','1d old','3d old','',''])

    def test_workshop_excludes_held_skipped_and_unconfirmed_recipes(self):
        recipes=[self.recipe(i,100+i,[(10,3,4)]) for i in range(1,8)]
        result=js('materialPlan','workshop',"""(()=>{
          const options=d.map(r=>({id:r.output_item_id}));
          d[3].ambiguous_output=true;d[4].learned=false;d[5].yield_min=null;
          d.push({...d[6],id:8});
          return craftSetTargets([{slot:1,options}],d,new Set([102]),new Set([103]))
        })()""",recipes)
        self.assertEqual(result,[dict(slot=1,options=[dict(id=101,recipe=1)])])

    def test_quest_reserve_covers_shared_ingredients_and_live_counts(self):
        recipes=[self.recipe(1,100,[(10,3,4),(11,1,0)]),
                 self.recipe(2,11,[(10,2,4)])]
        result=js('materialPlan','workshop',"""(()=>{
          const banks=new Map([[10,[{count:4}]]]),orders=new Map([[1,1]]);
          const guide={records:{i10:{links:{'Buy from':['n1']}},n1:{name:'Shop',spot:['A',1,5,5,'pin']}}};
          const keep=new Set([10]);
          const stock=materialPlan(d,orders,true,banks,new Set(),null,keep).stock;
          const route=supplyRoute(stock,guide,22);
          const released=materialPlan(d,orders,true,banks).stock;
          const gear=gearParts([d[0]],new Map([[11,d[1]]]),banks,{make:new Set([11])},guide,22,{},keep);
          const bill=shoppingCost(stock,{},new Map([[10,12]]));
          return [stock.get(10),route.steps[0].items[0].need,routeBookCode(route.steps,'supply'),
                  bagListCode(stock),released.get(10),gear.stock.get(10),bill.total]
        })()""",recipes)
        row,need,code,checklist,released,gear,cost=result
        self.assertEqual(row,gear)
        self.assertEqual((row['reserved'],row['have'],row['withdrawals']),(4,0,[]))
        self.assertEqual((need,cost),(5,60))
        self.assertIn('B10:9',code)
        self.assertEqual(checklist,'AC1;1;B10:9;END')
        self.assertEqual((released['have'],released['withdrawals'][0]['take']),(5,1))

    def test_reserved_component_overproduction_and_unknown_inventory(self):
        recipes=[self.recipe(1,100,[(10,1,3)]),self.recipe(2,10,[(12,2,0)],4)]
        result=js('materialPlan','workshop',"""(()=>{
          const plan=()=>materialPlan(d,new Map([[1,1]]),true,new Map(),new Set(),null,new Set([10]));
          const known=plan();
          d[0].materials[0].have=null;
          const unknown=plan();
          return [bagListCode(known.stock),known.steps[0].count,bagListCode(unknown.stock),
                  unknown.stock.get(10).have]
        })()""",recipes)
        self.assertEqual(result,['AC1;2;B10:3+B12:2;END',1,'',None])

    def test_source_one_part_keeps_other_crafts_and_shared_stock(self):
        recipes=[self.recipe(1,100,[(10,3,1),(11,4,0)]),
                 self.recipe(2,10,[(12,3,1)]),self.recipe(3,11,[(12,1,1)],2)]
        result=self.plan(recipes,[[1,1]],source=[10])
        self.assertEqual(result['steps'],[[3,2]])
        self.assertEqual(result['stock']['12']['total'],2)
        self.assertEqual(result['stock']['10']['made'],0)
        self.assertEqual(self.plan(recipes,[[1,1]])['stock']['12']['total'],8)

    def recipe(self,key,output,materials,yield_min=1):
        return dict(id=key,output_item_id=output,yield_min=yield_min,learned=True,
                    materials=[dict(id=i,need=n,have=h) for i,n,h in materials])

    def test_bank_withdrawals_across_nested_and_direct_demand(self):
        recipes=[self.recipe(1,101,[(10,2,1),(11,2,0)]),
                 self.recipe(2,11,[(10,2,1)]),self.recipe(3,10,[(12,2,0)])]
        banks=[[10,[dict(count=2,slot=3),dict(count=8,slot=5)]],
               [11,[dict(count=1,slot=1)]]]
        result=self.plan(recipes,[[1,1]],banks=banks)
        self.assertEqual(result['steps'],[[2,1]])
        leather=result['stock']['10']
        self.assertEqual((leather['total'],leather['carried'],leather['have']),(4,1,4))
        self.assertEqual([(w['slot'],w['take']) for w in leather['withdrawals']],[(3,2),(5,1)])
        self.assertNotIn('12',result['stock'])
        self.assertEqual(self.plan(recipes,[[1,1]])['stock']['12']['total'],10)

    def test_unknown_bags_never_infer_withdrawal(self):
        result=self.plan([self.recipe(1,101,[(10,3,None)])],[[1,1]],banks=[[10,[dict(count=20)]]])
        self.assertIsNone(result['stock']['10']['have'])
        self.assertEqual(result['stock']['10']['withdrawals'],[])

    def test_shared_stock_and_nested_production(self):
        recipes=[self.recipe(1,101,[(10,2,1),(11,1,0)]),self.recipe(2,102,[(10,1,1)]),
                 self.recipe(3,10,[(12,3,2)],2),self.recipe(4,11,[(10,2,1)])]
        orders=[[1,2],[2,1]]
        result=self.plan(recipes,orders)
        # Demand 4 + 1 + 4. One already owned, four batches yield eight.
        self.assertEqual(result['steps'],[[3,4],[4,2]])
        self.assertEqual(result['stock']['10']['made'],8)
        self.assertEqual(result['stock']['12']['total'],12)
        direct=self.plan(recipes,orders,False)
        self.assertFalse(direct['steps'])
        self.assertEqual(direct['stock']['10']['total'],5)

    def test_ambiguous_unknown_and_cyclic_stay_manual(self):
        base=self.recipe(1,101,[(10,3,0)])
        maker=self.recipe(2,10,[(12,1,0)])
        for alternatives in ([maker,dict(maker,id=3)], [dict(maker,yield_min=None)], [dict(maker,ambiguous_output=True)],
                             [maker,self.recipe(3,12,[(10,2,0)])],[dict(maker,learned=None)]):
            self.assertFalse(self.plan([base,*alternatives],[[1,1]])['steps'])
        base['materials'][0]['have']=None
        self.assertFalse(self.plan([base,maker],[[1,1]])['steps'])

    def test_cycle_does_not_block_a_separate_component(self):
        recipes=[self.recipe(1,101,[(10,1,1),(11,1,0)]),self.recipe(2,10,[(11,1,0),(12,1,0)]),
                 self.recipe(3,12,[(10,1,1)]),self.recipe(4,11,[(13,2,0)])]
        self.assertEqual(self.plan(recipes,[[1,1]])['steps'],[[4,1]])


class DeskCraftsTest(unittest.TestCase):
    def setUp(self):
        self.world = World.__new__(World)
        self.world.records = {
            ('item', 1): ({'fields': {'name': 'Thread', 'vendors': {'1': 9},
                                      'npcDrops': {'1': 8, '2': 109}}}, '', ''),
            ('item', 3): ({'fields': {'name': 'Jacket'}}, '', ''),
            ('npc', 8): ({'fields': {'name': 'Imp'}}, '', ''),
            ('npc', 9): ({'fields': {'name': 'Tailor'}}, '', ''),
        }
        self.row = dict(status='fixed_items', reagents={'1': 2, '2': 3},
                        reported_craftable_count=4, output_item_id=3)
        self.view = dict(profession_id=10, entries={'11': dict(name='Coat', can_skill_up=True,
                                                             skill_ups_reported=2, learned=True)})
        self.mat = dict(profession_id=10, entries={'11': self.row})
        self.sections = dict(
            profession_recipe_view=self.view, profession_recipe_materials=self.mat,
            bags={'0': {'1': dict(item_id=1, count=4, guid='private')},
                  '1': {'1': dict(item_id=1, count=3), '2': dict(item_id=2, count=6)}},
            character_bank={'7': {'1': dict(item_id=1, count=50)}})

    def run_guide(self):
        return guide({'sections': self.sections}, self.world)

    def test_open_recipe_cooldown_from_either_read(self):
        selected=dict(recipe_id=11,learned=True,requirements='fixed_items',reagents=self.row['reagents'])
        self.sections['selected_recipe']=selected
        waiting=dict(remaining_seconds=60,charges=0,max_charges=1)
        for a,b in [(None,waiting), (waiting,dict(charges=1)), (dict(charges=1),waiting)]:
            self.row['cooldown'],selected['cooldown']=a,b
            recipe,=self.run_guide()['recipes']
            self.assertFalse(recipe['ready'])
            self.assertEqual(recipe['cooldown'],waiting)
        selected['cooldown']=dict(remaining_seconds=15,charges=None,max_charges=None)
        self.assertFalse(self.run_guide()['recipes'][0]['ready'])
        del self.sections['profession_recipe_materials']
        selected['cooldown']=None
        self.assertIsNone(self.run_guide()['recipes'][0]['ready'])

    def test_open_recipe_priority_and_conditions(self):
        self.mat['entries'].update({str(i):self.row for i in range(20,80)})
        selected=dict(recipe_id=99,name='Lining',learned=True,requirements='fixed_items',
                      reagents={'1':4},profession=dict(profession_id=10),
                      crafting_conditions={'1':dict(name='Needle',met=False)})
        self.sections['selected_recipe']=selected
        self.mat['entries']['99']=dict(status='fixed_items',reagents={'1':4},reported_craftable_count=1)
        result=self.run_guide()
        self.assertEqual(len(result['recipes']),48)
        first=result['recipes'][0]
        self.assertTrue(first['opened'] and first['learned'])
        self.assertEqual((first['id'],first['crafts_from_bags'],first['unmet'],first['ready']),(99,1,['Needle'],False))
        selected['reagents']={'1':5}
        self.assertFalse(any(r.get('opened') for r in self.run_guide()['recipes']))
        del self.sections['profession_recipe_materials']
        only,=self.run_guide()['recipes']
        self.assertTrue(only['opened'])
        self.assertEqual(only['materials'][0]['need'],5)
        selected['learned']=False
        self.assertFalse(self.run_guide()['recipes'])

    def test_vendor_faction_before_limit(self):
        self.world.records['item',1][0]['fields']['vendors'] = {str(i):9 for i in range(1,36)}
        self.world.records['item',1][0]['fields']['vendors']['36'] = 10
        self.world.records['npc',10] = ({'fields':dict(name='Neutral',friendlyToFaction='AH')},'','')
        for faction,opposite in [('Horde','A'),('Alliance','H')]:
            self.sections['stats'] = dict(faction=faction)
            self.world.records['npc',9][0]['fields']['friendlyToFaction'] = opposite
            self.assertEqual(self.run_guide()['recipes'][0]['materials'][0]['sources'],
                             ['Buy from · Neutral','Loot from · Imp'])

    def test_stock_and_sources(self):
        before = deepcopy(self.sections)
        result = self.run_guide()
        self.assertEqual(self.sections, before)
        self.assertNotIn('private', json.dumps(result))
        recipe, = result['recipes']
        self.assertTrue(recipe['ready'])
        self.assertEqual(recipe['crafts_from_bags'], 2)
        self.assertEqual(recipe['reported_craftable_count'], 4)
        self.assertEqual(recipe['skill_ups_reported'], 2)
        self.assertEqual(recipe['materials'][0]['sources'], ['Buy from · Tailor', 'Loot from · Imp'])
        self.assertEqual(recipe['materials'][1]['name'], 'Item #2')
        self.assertEqual(result['uses'][0], dict(id=1, name='Thread', have=7, recipes=['Coat']))

    def test_merchant_prices_only_unlimited_coin_materials(self):
        offer=dict(item_id=1,available=-1,extended_cost=False,bundle_size=5,price_copper=75)
        self.sections['merchant_stock']={'1':offer,'2':dict(offer,available=1),
            '3':dict(offer,extended_cost=True),'4':dict(offer,item_id=33),
            '5':dict(offer,currency_id=9),'6':dict(offer,bundle_size=0)}
        self.assertEqual(self.run_guide()['offers'],{1:[dict(size=5,price=75,slot=1)]})

    def test_unknown_is_not_zero(self):
        del self.sections['bags']
        recipe, = self.run_guide()['recipes']
        self.assertIsNone(recipe['ready'])
        self.assertIsNone(recipe['materials'][0]['have'])
        self.assertIsNone(recipe['materials'][0]['missing'])
        self.assertIsNone(recipe['crafts_from_bags'])
        self.sections['bags'] = {}
        recipe, = self.run_guide()['recipes']
        self.assertIs(recipe['ready'], False)
        self.assertEqual(recipe['materials'][0]['missing'], 2)
        self.assertEqual(recipe['crafts_from_bags'], 0)

    def test_restrictions_and_charges(self):
        self.row['reported_craftable_count'] = 0
        self.assertIs(self.run_guide()['recipes'][0]['ready'], False)
        del self.row['reported_craftable_count']
        self.assertIsNone(self.run_guide()['recipes'][0]['ready'])
        self.row.update(reported_craftable_count=1, cooldown={'remaining_seconds': 10})
        self.assertIs(self.run_guide()['recipes'][0]['ready'], False)
        self.row['cooldown'].update(charges=1, max_charges=2)
        self.assertTrue(self.run_guide()['recipes'][0]['ready'])

    def test_profession_mismatch_and_partial_data(self):
        self.view['profession_id'] = 20
        recipe, = self.run_guide()['recipes']
        self.assertEqual(recipe['name'], 'Jacket')
        self.assertIsNone(recipe['can_skill_up'])
        self.view['profession_id'] = 10
        self.view['entries']['11']['learned'] = False
        self.mat['entries']['12'] = {'status': 'unsupported_required_slots'}
        self.assertEqual(self.run_guide()['recipes'], [])
        self.assertEqual(guide({'sections': {}}, self.world)['status'], 'no_schematics')

    def test_filtered_known_output_beats_display_limit(self):
        self.mat['coverage']='reported_known_spell_schematics'
        self.mat['entries'].update({str(i):self.row for i in range(100,148)})
        self.mat['entries']['99']=dict(self.row,reagents={'3':4},output_item_id=42)
        self.view['entries']['11']['learned']=False
        def compare(rows):
            self.assertEqual(len(rows),49)
            self.assertTrue(all(r['learned'] for r in rows))
            return [dict(slot=1,options=[dict(id=42)])]
        result=guide({'sections':self.sections},self.world,compare=compare)
        self.assertEqual(result['recipes'][0]['id'],99)
        self.assertEqual(len(result['recipes']),48)
        self.assertEqual(result['crafted'][0]['options'],[dict(id=42)])

    def test_hidden_learned_parts_feed_visible_recipe(self):
        self.mat['coverage']='reported_known_spell_schematics'
        self.mat['entries'].update({str(i):self.row for i in range(100,147)})
        def maker(output,ingredient):
            return dict(status='fixed_items',output_item_id=output,reagents={str(ingredient):2},
                        base_output_quantity={'minimum':2})
        self.mat['entries'].update({'201':maker(1,4),'202':maker(4,5),'203':maker(9,6)})
        result=self.run_guide()
        self.assertEqual(len(result['recipes']),48)
        self.assertEqual([r['id'] for r in result['components']],[201,202])
        uses={m['id']:m['recipes'] for m in result['uses']}
        self.assertEqual(uses[5],['Recipe #202'])
        plan=MaterialPlanTests().plan(result['recipes']+result['components'],[[11,5]])
        self.assertEqual(plan['steps'],[[202,2],[201,2]])
        self.assertEqual(plan['stock']['5']['total'],4)
        self.mat['entries']['204']=maker(1,7)
        self.assertEqual(self.run_guide()['components'],[])

    def test_prioritises_ready_skill_up_and_bounds_whole_recipes(self):
        self.view['entries']['11']['learned']=True
        self.view['entries']['99']=dict(learned=True)
        self.mat['entries'].update({str(i): self.row for i in range(100, 300)})
        self.mat['entries']['99'] = dict(self.row, reagents={'3': 2})
        result = self.run_guide()
        self.assertEqual(result['recipes'][0]['name'], 'Coat')
        self.assertTrue(result['truncated'])
        self.assertTrue(result['recipes'][0]['ambiguous_output'])
        self.assertNotIn(99,[r['id'] for r in result['recipes']])
        self.assertEqual(len(result['recipes']), 48)
        self.assertTrue(all(len(r['materials']) == 2 for r in result['recipes']))
        self.assertEqual(len(result['uses'][0]['recipes']), 12)

    def test_crafted_jewellery_reaches_desk_crafts_and_atlas_plan(self):
        import asyncio
        from unittest.mock import AsyncMock, Mock, patch
        from tools import player_desk as desk, spell_gear

        # 1. Learned crafted ring enters desk_crafts guide via spell_gear.crafted_choices.
        self.sections.update(stats={'level': 22, 'class': 'MAGE', 'faction': 'Alliance'}, equipment={})
        self.mat['coverage'] = 'reported_known_spell_schematics'
        self.mat['entries']['5555'] = dict(status='fixed_items', reagents={'1': 2},
                                           reported_craftable_count=1, output_item_id=200)
        cat_ring = dict(id=200, name='Crafted Ring', reqLvl=22, type=11, unique=True, limitCategory=0,
                        scalingOptions={'0': dict(stats={'3': 4, '5': 9})})
        opt = lambda s: dict(item_id=200, future=False, unique=True, limit_category=0,
                             effects_unscored=False, displaced=[s])
        view = dict(status='compared', target_level=22, slots=[
            dict(slot=11, equipped=dict(empty=True), choices=[opt(11)]),
            dict(slot=12, equipped=dict(empty=True), choices=[opt(12)]),
        ])
        with patch.object(spell_gear.upgrade_finder, 'load', return_value=(dict(items=[cat_ring]), {})), \
                patch.object(spell_gear.upgrade_finder, 'caster_candidates', return_value=view):
            result = guide({'sections': self.sections}, self.world,
                           compare=lambda r: spell_gear.crafted_choices({'sections': self.sections}, r))
        self.assertEqual([g['slot'] for g in result['crafted']], [11, 12])
        self.assertEqual(result['crafted'][0]['options'][0]['id'], 200)

        # 2. player_desk.build passes lab.jewellery alongside views['caster'] into atlas_materials.plan.
        snapshot = dict(character=dict(name='Pilot', realm='Home'),
                        client=dict(family='forever', variant='live', build='1', interface=16001),
                        captured_at='2026-01-01T00:00:00Z',
                        sections=dict(stats={'level': 22, 'class': 'MAGE', 'faction': 'Alliance'}, equipment={}))
        selected = dict(snapshot_id='a'*64, snapshot=snapshot)
        source = Mock(config={'account_key': 'owner'}, export=desk.ROOT/'a/b/c/d/e/f.lua')
        caster_view = dict(status='compared', target_level=22, slots=[
            dict(slot=1, equipped=dict(empty=True), choices=[dict(item_id=100, name='Silk Hat', sources=[])])])
        jewel = [dict(slot=11, options=[dict(id=200, name='Crafted Ring',
                                             sources=[dict(kind='crafted', detail=dict(spellId=5555, profession=2))])])]
        with patch.object(desk, 'OwnedBuildOptimizer') as opt_cls, \
                patch.object(desk.finder, 'load', return_value=(dict(items=[], spellIcons=[]), {})), \
                patch.object(desk.finder, 'find', return_value=caster_view), \
                patch.object(desk.level_spells, 'profile', return_value=dict(spells=[dict(id=403, name='Bolt', rank=1)], mana=500)), \
                patch.object(desk.level_spells, 'aura_setup', return_value={}), \
                patch.object(desk.spell_gear, 'reward_choices', return_value=None), \
                patch.object(desk.spell_gear, 'jewellery', return_value=(jewel, None)), \
                patch.object(desk.spell_gear, 'crafted_choices', return_value=[]), \
                patch.object(desk.spell_gear, 'quest_previews', return_value=[]), \
                patch.object(desk.spell_gear, 'choices', return_value=[]), \
                patch.object(desk.spell_gear, 'bag_choices', return_value=dict(observed=False, options=[], excluded=[])), \
                patch.object(desk.companion_routes, 'gear_pins', return_value={}), \
                patch.object(desk.companion_routes, 'World', side_effect=OSError), \
                patch.object(desk.companion_routes, '_areas', return_value={}), \
                patch.object(desk.companion_routes, '_continents', return_value={}), \
                patch.object(desk.companion_routes, 'dungeon_entrances', return_value={}), \
                patch('tools.quest_guide.guide', return_value=([], {})), \
                patch('tools.quest_guide.itinerary', return_value={}), \
                patch('tools.desk_library.build', return_value=dict(records={})), \
                patch.object(desk.atlas_materials, 'plan', return_value=([], [])) as atlas_plan:
            opt_cls.return_value.prepare = AsyncMock(return_value=dict(
                snapshot_id='a'*64, character_level=22, profile={}, route={}, talents={}))
            asyncio.run(desk.build(source, selected, modifiers={}, auras={}, atlas=b''))
        passed_ids = [c['item_id'] for s in atlas_plan.call_args.args[1]['slots'] for c in s['choices']]
        self.assertEqual(passed_ids, [100, 200])
