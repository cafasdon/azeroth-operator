import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.test_desk_models import js
from tools.package_addon import render_entries
from tools.sync_exports import ordinary

ROOT = Path(__file__).resolve().parents[1]


class RouteBookTests(unittest.TestCase):
    def test_zone_route_reorders_and_selects_alternates_without_losing_counters(self):
        result=js('zoneItinerary','zonePlanner',"""(()=>{
          const step=(id,x,map=1)=>({ui_map_id:map,label:'Spot',x_percent:x,y_percent:0,
            quests:[{id,target:'Boar',category:'monster',categoryCount:2,requiredCount:6}]});
          const steps=[step(1,70),step(2,90),step(3,10),step(4,30),step(5,1,2)];
          steps[1].alternatives=[step(2,40),step(2,20,2)];
          steps[0].quests.push(...step(6,70).quests);
          const trip={here:1,origin:[0,0],steps};
          const route=zoneItinerary(trip,1,new Set([3]),new Set([6]));
          const away=zoneItinerary(trip,2,new Set(),new Set());
          const none=zoneItinerary(trip,2,new Set(),new Set([5]));
          return [route.steps.map(s=>s.index),route.distance,route.baseline,route.exact,
                  routeBookCode(route.steps,'objective'),away.origin,away.distance,none.steps,
                  steps[0].quests.length,steps[1].x_percent]
        })()""",{},extra=[('routeBookCode','routeBook(')])
        self.assertEqual(result[:4],[[2,1,0],70,170,True])
        self.assertTrue(result[4].startswith('AR4;3;1,1000,0,M3:2:6,'))
        self.assertIn(';1,4000,0,M2:2:6,',result[4])
        self.assertNotIn('M6:',result[4])
        self.assertEqual(result[5:],[None,0,[],2,90])

    def test_zone_route_large_fallback_cannot_lengthen_the_original(self):
        result=js('zoneItinerary','zonePlanner',"""(()=>{
          const steps=[1,70,25,60,2,20,7,8,80,65,90].map((x,id)=>({
            ui_map_id:3,x_percent:x,y_percent:2,quests:[{id:id+1}]}));
          const r=zoneItinerary({steps},3,new Set(),new Set());
          return [r.exact,r.distance<=r.baseline,new Set(r.steps.map(p=>p.index)).size]
        })()""",{})
        self.assertEqual(result,[False,True,11])

    def test_search_routes_reserve_all_targets_and_skip_uncertain_counters(self):
        result=js('questSearchRoute','questSearchPanel',"""(()=>{
          const pins={},targets=[];
          for(let i=0;i<12;i++){
            const sources=[];
            for(let j=0;j<6;j++){
              const pin=i+'-'+j;
              pins[pin]={ui_map_id:84,x_percent:10+i,y_percent:10+j,spots:[[30,30],[30,30],[31,31]]};
              sources.push({pin,label:pin})
            }
            targets.push({sources,name:'Target '+i,state:'open',category:'item',categoryCount:12,requiredCount:i+1})
          }
          const q={matched:true,readiness_known:true,id:15,targets};
          targets[0].sources.push({pin:"0-0",label:"Alternative"});
          const route=questSearchRoute(q,pins);
          if(!route.steps[0].sources.has("Alternative"))return false;
          const sizes=route.groups.map(g=>g.length);
          targets[0].state='done';targets[1].state='check';targets[2].sources=[];
          for(const t of targets)delete t.requiredCount;
          const grouped=questSearchRoute(q,pins);
          return [route.steps.length,route.omitted,sizes,grouped.steps.length,grouped.missing,grouped.grouped,
                  questSearchRoute({...q,failed:true},pins),questSearchRoute({...q,matched:false},pins),
                  questSearchRoute({...q,readiness_known:false},pins)]
        })()""",{})
        self.assertEqual(result,[64,32,[6]*4+[5]*8,9,1,True,None,None,None])

    def test_bad_point_blocks_entire_route(self):
        valid = dict(ui_map_id=84, x_percent=5, y_percent=39, label='Trader')
        rows = [[], [valid]*65] + [[valid, dict(valid, **patch)] for patch in
            (dict(ui_map_id=0), dict(ui_map_id=1000000), dict(x_percent=-1),
             dict(y_percent=None), dict(y_percent=101), dict(x_percent='5'))]
        self.assertEqual(js('routeBookCode','routeBook(', 'd.map(steps=>routeBookCode(steps))', rows), ['']*len(rows))

    def test_desktop_to_packaged_lua(self):
        steps = [
            dict(ui_map_id=1440,x_percent=39.61,y_percent=36.31,label="Dal Bloodclaw",
                 quests=[dict(target="Dal Bloodclaw's Skull")]),
            dict(name='Élodie;|',spot=['City',84,12.34,98,'ignored'],
                 items=[dict(name='Silk',need=3,method='Buy from'),dict(name='Oil')]),
        ] + [dict(name='X'*100,spot=['Zone',999999,100,100,'ignored'])]*62
        code = js('routeBookCode','routeBook(', 'routeBookCode(d)', steps)
        quest = dict(ui_map_id=84,x_percent=1,y_percent=2,label='Trail')
        routes = js('routeBookCode','routeBook(', '''[
            routeBookCode([d.a],"objective"),routeBookCode([d.b],"turnin"),
            routeBookCode([d.c],"supply"), routeBookCode([d.d],"hunt"),routeBookCode([d.e],"objective")
        ]''',dict(a=dict(quest,quests=[dict(id=21,category='item',categoryCount=2),
                                      dict(id=21,category='monster',categoryCount=1),
                                      dict(id=22,category='object',categoryCount=3,requiredCount=4)]),
                  b=dict(quest,quests=[dict(id=3),dict(id=4)]),
                  c=dict(quest,items=[dict(id=1,goal=12,need=4),dict(id=2,goal=6)]),
                  d=dict(quest,items=[dict(id=123,goal=1)]),
                  e=dict(quest,quests=[dict(id=98386,category='monster',categoryCount=2,requiredCount=n)
                                       for n in (6,12)])))
        checklist=js('bagListCode','bagListPanel','bagListCode(new Map(d.map(m=>[m.id,m])))',[
            dict(id=2318,total=100,made=0,have=75),
            dict(id=12,total=10,made=4,have=6),
            dict(id=14,total=2,made=3,have=0),
            dict(id=15,total=20,made=0,have=None)])
        self.assertEqual(checklist,'AC1;3;B2318:100+B12:6+B15:20;END')
        routes.append(checklist)
        from tools import talent_builds
        cases=[]
        for token,trees in talent_builds.rules()['classes'].items():
            t=dict(trees=[dict(nodes=[dict(n,rank=0) for n in tree]) for tree in trees],
                   points_spent=0,rules_sha256=talent_builds.RULES_SHA256)
            cases.append(dict(token=token.upper(),t=t))
        paths=js('talentState','talents(','''d.map(({token,t})=>{
          const steps=[];
          for(let i=0;i<51;i++){
            const node=talentState(t,steps).flatMap(tree=>tree.nodes).find(n=>!n.lock);
            steps.push(node.definition_id)
          }
          return talentPathCode(t,steps,token)
        })''',cases)
        self.assertEqual(len(paths),9)
        routes.extend(paths)
        lua = ordinary(ROOT/'local-data/world-reference/pinned-source/tools/lua-binary/lua.exe')
        pin = json.loads((ROOT/'clients/forever/world.lock.json').read_bytes())
        self.assertEqual(hashlib.sha256(lua.read_bytes()).hexdigest(),pin['source_files']['tools/lua-binary/lua.exe'])
        with tempfile.TemporaryDirectory(dir=ROOT/'local-data') as folder:
            stage = Path(folder)
            adapter = render_entries('forever','live',16001,'0.91.0-dev')['Adapter.lua']
            (stage/'Adapter.lua').write_bytes(adapter)
            (stage/'route.txt').write_bytes(code.encode('ascii'))
            (stage/'quest.txt').write_bytes(('\n'.join(routes)).encode('ascii'))
            cases=[]
            for price,size in [(5,1),(8,3),(0,4),(9,5),(24,8)]:
                offers=[dict(slot=1,size=2,price=7),dict(slot=2,size=size,price=price),
                        dict(slot=3,size=7,price=19),dict(slot=4,size=2,price=7)]
                cases.extend(dict(need=n,offers=offers) for n in [*range(1,51),1000])
            quotes=js('purchaseQuote','shoppingCost','d.map(c=>purchaseQuote(c.need,c.offers))',cases)
            with (stage/'prices.lua').open('w',encoding='ascii') as checks:
                for case,q in zip(cases,quotes):
                    offers=','.join('{item_id=1,available=-1,extended_cost=false,bundle_size=%d,price_copper=%d}' %
                                    (o['size'],o['price']) for o in case['offers'])
                    slots={b['slot']:b['n'] for b in q['bundles']}
                    counts=','.join(str(slots.get(i,0)) for i in range(1,5))
                    print("check(%d,{%s},%d,%d,{%s})" % (case['need'],offers,q['cost'],q['units'],counts),file=checks)
            (stage/'test.lua').write_text('''
local AO={}
assert(loadfile("Adapter.lua"))("AzerothOperator",AO)
local code=assert(io.open("route.txt","rb")):read("*a")
local rows=assert(AO.ParseRouteBook(code))
assert(#rows==64 and rows[1].map==1440 and rows[1].x==0.3961 and rows[1].y==0.3631)
assert(rows[1].label=="Dal Bloodclaw / Dal Bloodclaw's Skull")
assert(rows[2].map==84 and rows[2].label=="Buy - Elodie / 3x Silk +1")
assert(rows[64].x==1 and rows[64].y==1 and #rows[64].label==60)
assert(not AO.ParseRouteBook(code:sub(1,-2)))
local quests=assert(io.open("quest.txt","r"))
local a=assert(AO.ParseRouteBook(quests:read("*l")))[1].checks
local b=assert(AO.ParseRouteBook(quests:read("*l")))[1].checks
assert(#a==3 and a[1].kind=="item" and a[1].count==2 and a[2].kind=="monster" and a[2].id==21)
assert(a[3].kind=="object" and a[3].id==22 and a[3].count==3 and a[3].goal==4)
assert(#b==2 and b[1].kind==nil and b[1].id==3 and b[2].id==4)
local c=assert(AO.ParseRouteBook(quests:read("*l")))[1].checks
local d=assert(AO.ParseRouteBook(quests:read("*l")))[1].checks
assert(#c==2 and c[1].kind=="supply" and c[1].count==12 and c[2].count==6)
assert(#d==1 and d[1].kind=="hunt" and d[1].id==123 and d[1].count==1)
local e=assert(AO.ParseRouteBook(quests:read("*l")))[1].checks
assert(#e==2 and e[1].goal==6 and e[2].goal==12 and e[1].count==2)
local list=assert(AO.ParseRouteBook(quests:read("*l")))[1]
assert(list.checklist and not list.map and #list.checks==3)
assert(list.checks[1].id==2318 and list.checks[1].count==100)
InCombatLockdown=function() return false end
UnitLevel=function() return 60 end
for j=1,9 do
    local path=assert(AO.ParseTalentPath(quests:read("*l")))
    assert(#path.steps==51)
    local defs={}
    for i,node in ipairs(path.nodes) do
        defs[tostring(node.id)]={node_id=i,max_rank=node.cap,purchased_rank=0}
    end
    UnitClass=function() return "",path.token end
    AO.collectors={talents=function() return {definition_allocation={definitions=defs},
        staged_changes_observed=false,observed_node_count=#path.nodes} end}
    for i,step in ipairs(path.steps) do
        assert(AO.ReadTalentPath(path)==i-1)
        defs[tostring(path.nodes[step.index].id)].purchased_rank=step.rank
    end
    assert(AO.ReadTalentPath(path)==51)
    UnitClass=function() return "","OTHER" end
    assert(not AO.ReadTalentPath(path))
end
AO.CarriedCounts=function() return {} end
function check(need,offers,cost,units,counts)
    AO.collectors={merchant_stock=function() return offers end}
    local report=AO.ShopChecklist({{id=1,count=need}})
    local q=assert(report.lines[1])
    assert(q.cost==cost and report.cost==cost and q.units==units)
    for slot,n in ipairs(counts) do assert((q.slots[slot] or 0)==n) end
end
assert(loadfile("prices.lua"))()
assert(#AO.ShopChecklist({{id=1,count=1001}}).lines==0)
''',encoding='ascii')
            result = subprocess.run([str(lua),'test.lua'],cwd=stage,timeout=10,
                                    env={'SystemRoot':os.environ['SystemRoot']},capture_output=True)
            self.assertEqual(result.returncode,0,result.stderr)
