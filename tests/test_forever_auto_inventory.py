"""Offline event fixture and strict export decoder for the staged Forever addon."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from tools.package_addon import render_entries
from tools.spell_gear import review_marks
from tools import player_desk as desk
from tests.test_desk_models import js
from tools.sync_exports import ordinary

ROOT = Path(__file__).resolve().parents[1]


class InventoryRefresh(unittest.TestCase):
    def test_session_refresh(self):
        lua = ordinary(ROOT/'local-data/world-reference/pinned-source/tools/lua-binary/lua.exe')
        pin = json.loads((ROOT/'clients/forever/world.lock.json').read_bytes())
        self.assertEqual(hashlib.sha256(lua.read_bytes()).hexdigest(), pin['source_files']['tools/lua-binary/lua.exe'])
        with tempfile.TemporaryDirectory(dir=ROOT/'local-data') as folder:
            stage = Path(folder)
            for name, data in render_entries('forever','live',16001,'0.91.0-dev').items():
                (stage/name).write_bytes(data)
            toc=(stage/'AzerothOperator.toc').read_text()
            self.assertIn('## SavedVariablesPerCharacter: AzerothOperatorAutoStart\n',toc)
            self.assertIn('## SavedVariables: AzerothOperatorExport\n',toc)
            self.assertNotIn(b'AzerothOperatorAutoStart',render_entries('forever','live',16000,'test')['AzerothOperator.toc'])
            (stage/'Store.lua').write_bytes((ROOT/'addon/meter/Store.lua').read_bytes())
            (stage/'ForeverFightEvents.lua').write_bytes((ROOT/'addon/ForeverFightEvents.lua').read_bytes())
            observer=subprocess.run([str(lua),str(ROOT/'tests/forever_fight_events.lua')],
                                    cwd=stage,env={'SystemRoot':os.environ['SystemRoot']},
                                    capture_output=True,timeout=10)
            self.assertEqual(observer.returncode,0,observer.stderr)
            search=js('questSearchRoute','questSearchPanel',"""(()=>{
                const target=(pin,requiredCount)=>({state:'open',name:pin,category:'monster',categoryCount:2,
                    requiredCount,sources:[{label:pin,pin}]});
                const quest={id:8,matched:true,readiness_known:true,targets:[target('Egg',6),target('Spider',12)]};
                const pin=(ui_map_id,spots)=>({ui_map_id,x_percent:1,y_percent:2,spots});
                const route=questSearchRoute(quest,{Egg:pin(44,[[6,7],[3,4]]),Spider:pin(55,[[8,9]])});
                return routeBookCode(route.steps,'objective')
            })()""",{},extra=[('routeBookCode','routeBook(')])
            self.assertTrue(search.startswith('AR4;5;'))
            (stage/'search.txt').write_text(search,encoding='ascii')
            fixture=stage/'menu_test.lua'
            fixture.write_bytes((ROOT/'tests/forever_auto_inventory.lua').read_bytes()+b'\n'+
                                (ROOT/'tests/forever_gear.lua').read_bytes()+b'\n'+
                                (ROOT/'tests/forever_achievements.lua').read_bytes()+b'\n'+
                                (ROOT/'tests/forever_routes.lua').read_bytes()+b'\n'+
                                (ROOT/'tests/forever_meter.lua').read_bytes())
            def copy(key,guid):
                return dict(item_id=key,guid=guid,link='item:'+str(key),count=1)
            snap=dict(character=dict(name='Synthetic',realm='Offline'),
                      client=dict(build='70938',family='forever',variant='live',interface=16001),
                      sections=dict(stats=dict(level=22),equipment={'8':copy(500,'target')},
                                    bags={'0':{'1':copy(600,'source'),'2':copy(601,'helm')}}))
            items=[dict(bag=0,index=1,slot=8,id=600),dict(bag=0,index=2,slot=1,id=601)]
            marks=review_marks(snap,items)
            code=js('reviewCodes','swapOrder','reviewCodes(d.marks,d.items)',dict(marks=marks,items=items))
            self.assertRegex(code,r'^AZ1-[a-f0-9]{16}-[a-f0-9]{16}$')
            # Feed the role planner's output to the same staged Lua menu.
            for group in [snap['sections']['equipment'],snap['sections']['bags']['0']]:
                for item in group.values():
                    item.update(required_level=1,equip_location='INVTYPE_HEAD' if item['item_id']==601 else 'INVTYPE_FEET',
                                native_stats=dict(ITEM_MOD_STAMINA_SHORT={500:1,600:4,601:1}[item['item_id']]))
            raw,_=desk.locations(snap)
            swaps=[]
            view=desk.level_gear.optimise(raw,22,direct_swaps=swaps)
            review=desk.owned_review(raw,{'balanced':dict(owned=view)},swaps,snap)
            plan_code=js('reviewCodes','swapOrder','''(()=>{
                const match=ownedMatch(d.carried.balanced,d.marks);
                return match.manual.length?null:reviewCodes(d.marks,match.items)
            })()''',review)
            self.assertEqual(plan_code,code)
            # All fourteen supported slots, with one ring and one trinket already worn.
            kinds='HEAD NECK SHOULDER CHEST WAIST LEGS FEET WRIST HAND FINGER FINGER TRINKET TRINKET CLOAK'.split()
            def gear(number,kind,points):
                return dict(copy(number,'copy'+str(number)),required_level=1,equip_location='INVTYPE_'+kind,
                            native_stats=dict(ITEM_MOD_STAMINA_SHORT=points))
            snap['sections'].update(equipment={'11':gear(800,'FINGER',1),'13':gear(801,'TRINKET',1)},
                                    bags={'0':{str(i):gear(700+i,k,40-2*i) for i,k in enumerate(kinds,1)}})
            raw,_=desk.locations(snap)
            swaps=[]
            view=desk.level_gear.optimise(raw,22,direct_swaps=swaps)
            review=desk.owned_review(raw,{'balanced':dict(owned=view)},swaps,snap)
            full=js('reviewCodes','swapOrder','''(()=>{
                const {manual,items}=ownedMatch(d.carried.balanced,d.marks);
                if(manual.length||reviewCodes(d.marks,[items[0],{...items[0],slot:2}]))return null;
                return reviewCodes(d.marks,items)
            })()''',review)
            self.assertEqual(len(full),241)
            reload = subprocess.run([str(lua),str(fixture),plan_code,full,'combat-reload'],
                                    cwd=stage,env={'SystemRoot':os.environ['SystemRoot']},
                                    capture_output=True,timeout=10)
            self.assertEqual(reload.returncode,0,reload.stderr)
            result = subprocess.run([str(lua),str(fixture),plan_code,full],
                                    cwd=stage,env={'SystemRoot':os.environ['SystemRoot']},
                                    capture_output=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stderr)
            export = stage/'AzerothOperator.lua'
            export.write_bytes(result.stdout)
            binary = Path(os.environ.get('AZEROTH_TEST_BINARY', ROOT/'target/debug/azeroth-operator.exe'))
            parsed = subprocess.run([str(binary),'decode-export',str(export)],capture_output=True,timeout=10)
            self.assertEqual(parsed.returncode,0,parsed.stderr)
            snapshot = json.loads(parsed.stdout)
            from tools.desk_crafts import read_export_mark, split_store
            final_mark=read_export_mark(export,snapshot)
            self.assertRegex(final_mark or '',r'^[a-f0-9]{32}$')
            mana_export=stage/'mana-export.lua'
            mana_parsed=subprocess.run([str(binary),'decode-export',str(mana_export)],capture_output=True,timeout=10)
            self.assertEqual(mana_parsed.returncode,0,mana_parsed.stderr)
            mana_snapshot=json.loads(mana_parsed.stdout)
            mark=read_export_mark(mana_export,mana_snapshot)
            self.assertRegex(mark or '',r'^[a-f0-9]{32}$')
            self.assertNotEqual(mark,final_mark)
            self.assertIsNone(read_export_mark(mana_export,dict(mana_snapshot,captured_at='stale')))
            mana=(stage/'mana.lua').read_bytes()
            def resource(raw, owner=mana_snapshot, export_mark=mark):
                values={}
                self.assertEqual(split_store(raw,owner,1735689600,resources=values,export_mark=export_mark),(b'',[]))
                return values
            self.assertEqual(resource(mana),{'mana':1472})
            # Same-second export with different equipment & mana maximum (SIM-MANA-01)
            alt_export=stage/'mana-alt-export.lua'
            alt_parsed=subprocess.run([str(binary),'decode-export',str(alt_export)],capture_output=True,timeout=10)
            self.assertEqual(alt_parsed.returncode,0,alt_parsed.stderr)
            alt_snapshot=json.loads(alt_parsed.stdout)
            alt_mark=read_export_mark(alt_export,alt_snapshot)
            self.assertRegex(alt_mark or '',r'^[a-f0-9]{32}$')
            self.assertEqual(alt_snapshot['captured_at'],mana_snapshot['captured_at'])
            self.assertEqual(alt_snapshot['character'],mana_snapshot['character'])
            self.assertNotEqual(alt_mark,mark)
            mana_alt=(stage/'mana-alt.lua').read_bytes()
            self.assertEqual(resource(mana_alt,alt_snapshot,alt_mark),{'mana':1100})
            self.assertEqual(resource(mana,alt_snapshot,alt_mark),{})
            self.assertEqual(resource(mana,snapshot,final_mark),{})
            self.assertEqual(resource(mana_alt,mana_snapshot,mark),{})
            self.assertEqual(resource(mana,mana_snapshot,None),{})
            unbound=json.loads(bytes.fromhex(mana.decode().split(':')[1].strip('"')))
            unbound.pop('export')
            unbound_raw=b'AzerothOperatorRewardsData = ":'+json.dumps(unbound).encode().hex().encode()+b'"'
            self.assertEqual(resource(unbound_raw,mana_snapshot,mark),{})
            history=(stage/'history.lua').read_bytes()
            self.assertEqual(resource(history),{'completed':{155,167,4294967295}})
            self.assertFalse(resource(history,dict(mana_snapshot,captured_at='stale')))
            self.assertFalse(resource(history,dict(mana_snapshot,character={})))
            for invalid in ('0','0001','4294967296','-1','167','a','1,'):
                self.assertFalse(resource(history.replace(b'155'.hex().encode(),invalid.encode().hex().encode())))
            ach_export=stage/'achievement-export.lua'
            ach_parsed=subprocess.run([str(binary),'decode-export',str(ach_export)],capture_output=True,timeout=10)
            self.assertEqual(ach_parsed.returncode,0,ach_parsed.stderr)
            ach_snapshot=json.loads(ach_parsed.stdout)
            ach_mark=read_export_mark(ach_export,ach_snapshot)
            tracked=(stage/'achievement.lua').read_bytes()
            self.assertEqual(resource(tracked,ach_snapshot,ach_mark),{'mana':1472,'labels':{
                '101:1':dict(name='Wolf',id=77,kind=0,asset=99)}})
            self.assertFalse(resource(tracked,mana_snapshot,mark))
            self.assertFalse(resource(tracked,dict(ach_snapshot,captured_at='stale'),ach_mark))
            self.assertFalse(resource(mana,dict(mana_snapshot,captured_at='stale')))
            self.assertFalse(resource(mana,dict(mana_snapshot,character={})))
            for kind in (0,1):
                sections=dict(mana_snapshot['sections'],player_resources={'primary_power':{'power_type':kind}})
                self.assertFalse(resource(mana,dict(mana_snapshot,sections=sections)))
            for value in ('true','-1','0','100001','1.5','"123"'):
                self.assertFalse(resource(mana.replace(b'1472'.hex().encode(),value.encode().hex().encode())))
            shops=(stage/'shops.lua').read_bytes()
            empty,visits=split_store(shops,mana_snapshot,1735689600,export_mark=mark)
            self.assertEqual(empty,b'')
            self.assertEqual([list(v) for _,v,_ in visits],[[22],[23],[24],[25]])
            self.assertEqual(visits[-1][2],dict(map=84,x=123456,y=780000))
            self.assertEqual(visits[-1][1][25],[dict(slot=1,price=75,size=3)])
            self.assertFalse(split_store(shops,mana_snapshot,1735689600,export_mark=alt_mark)[1])
            self.assertFalse(split_store(shops,dict(mana_snapshot,captured_at='stale'),1735689600,export_mark=mark)[1])
            self.assertFalse(split_store(shops,mana_snapshot,1735689599,export_mark=mark)[1])
            self.assertFalse(split_store(shops+b'print(1)',mana_snapshot,1735689600,export_mark=mark)[1])
            from tools.spell_gear import read_rewards, reward_choices
            saved=stage/'reward-export.lua'
            reward=subprocess.run([str(binary),'decode-export',str(saved)],capture_output=True,timeout=10)
            self.assertEqual(reward.returncode,0,reward.stderr)
            capture=json.loads(reward.stdout)
            reward_mark=read_export_mark(saved,capture)
            self.assertRegex(reward_mark or '',r'^[a-f0-9]{32}$')
            raw=read_rewards(saved)
            report=reward_choices(capture,raw)
            self.assertIsNotNone(report)
            mismatched_combined=raw.rstrip()[:-1]+shops.split(b'"')[1]+b'"'
            restored_mismatch,visits_mismatch=split_store(mismatched_combined,capture,1735689600,export_mark=reward_mark)
            self.assertEqual(reward_choices(capture,restored_mismatch),report)
            self.assertEqual(visits_mismatch,[])
            shop_obj=json.loads(bytes.fromhex(shops.decode().split(':')[1].strip('"')))
            shop_obj['export']=reward_mark
            combined=raw.rstrip()[:-1]+b':'+json.dumps(shop_obj).encode().hex().encode()+b'"'
            restored,visits=split_store(combined,capture,1735689600,export_mark=reward_mark)
            self.assertEqual(reward_choices(capture,restored),report)
            self.assertEqual(len(visits),4)
            self.assertEqual([(g['options'][0]['choice'],g['options'][0]['power'],g['options'][0]['mana'])
                              for g in report['groups']],[(1,8,0),(2,0,60)])
            self.assertIsNone(reward_choices(snapshot,raw))
            self.assertIsNone(reward_choices(capture,raw+b'print(1)'))
            self.assertEqual(report['groups'][0]['options'][0]['mp5'],1.5)
            capture['sections']['quests']['126']['item_choices']=None
            self.assertIsNone(reward_choices(capture,raw))
            self.assertEqual(snapshot['character'],{'name':'Synthetic','realm':'Offline'})
            self.assertEqual(snapshot['sections']['equipment']['16']['item_id'],701)
            self.assertEqual(snapshot['sections']['bags']['0']['1']['count'],6)
            self.assertNotIn('wallet',snapshot['sections'])
            self.assertNotIn('character_bank',snapshot['sections'])
            from tools.player_desk import tracked_inventory
            for filename in ('bank-export.lua','logout-bank.lua'):
                bank = subprocess.run([str(binary),'decode-export',str(stage/filename)],
                                      capture_output=True,timeout=10)
                self.assertEqual(bank.returncode,0,bank.stderr)
                captured=json.loads(bank.stdout)
                self.assertNotIn('wallet',captured['sections'])
                inv=tracked_inventory(captured,'synthetic')
                self.assertEqual(inv['character_bank'],[dict(container=7,slot=2,id=807,count=3)])
                self.assertEqual(inv['account_bank'],[dict(container=8,slot=2,id=808,count=3)])

            from tools import fight_meter
            raw=fight_meter.read(export)
            self.assertNotIn(b'private',bytes.fromhex(raw.split(b'"')[1].decode()).lower())
            self.assertEqual(snapshot['sections']['equipment']['16']['guid'],'instance')
            meter=fight_meter.report(raw,snapshot)
            self.assertEqual(meter['status'],'recorded')
            self.assertEqual(len(meter['fights']),20)
            sample=meter['fights'][0]
            self.assertEqual(sample['start'],dict(ap=140,speed_ms=2400,crit_bp=1225,power={'4':17,'8':0},
                                                  mana=dict(current=460,maximum=1200)))
            self.assertEqual(meter['fights'][2]['start']['mana'],dict(current=0,maximum=1200))
            for index in (1,3,4):
                self.assertNotIn('mana',meter['fights'][index]['start'])
            self.assertEqual(sample['casts'],{'1':dict(id=123,ms=500)})
            self.assertEqual(sample['hits'],{'123':{'direct':dict(count=1,critical=1,damage=40)}})
            self.assertEqual((sample['damage'],sample['dps'],sample['first_ms']),(90,9,500))
            self.assertEqual(sample['spells'],{'123':40})
            self.assertEqual(sample['failures'],{'915':{'RESIST':1}})
            self.assertEqual(sample['talent_ranks'],{'123':2})
            self.assertNotIn('talent_ranks',meter['fights'][1])
            self.assertNotIn('talent_ranks',meter['fights'][3])
            snapshot['sections']['talents']=dict(staged_changes_observed=False,observed_node_count=1,
                definition_allocation=dict(definitions={'123':dict(purchased_rank=2)}))
            matched=fight_meter.report(raw,snapshot)['fights']
            self.assertTrue(matched[0]['ranks_match'])
            self.assertFalse(matched[2]['ranks_match'])
            dense=fight_meter.report((stage/'dense-meter.lua').read_bytes(),snapshot)
            self.assertEqual(dense['status'],'recorded')
            self.assertLess(len(dense['fights']),20)
            latest=dense['fights'][0]
            self.assertEqual(latest['periodic_damage'],64*40)
            self.assertEqual(latest['hits']['2064']['periodic']['critical'],1)
