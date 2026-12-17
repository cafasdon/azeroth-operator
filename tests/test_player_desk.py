import unittest
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from pathlib import Path
from tools import player_desk as desk
from tests.test_desk_models import js


class OwnedReviewTests(unittest.TestCase):
    def review(self,raw):
        swaps=[]
        views={goal:dict(owned=desk.level_gear.optimise(raw,22,weights,
                     direct_swaps=swaps if goal=='balanced' else None))
               for goal,weights in desk.finder.PRESETS.items()}
        report=desk.owned_review(raw,views,swaps)
        for goal,plan in report['plans'].items():
            self.assertAlmostEqual(plan['gains'][goal],views[goal]['owned']['gain'])
        return report

    def item(self,number,slot,**stats):
        return dict(item_id=number,required_level=22,equip_location='INVTYPE_'+slot,
                    native_stats={f'ITEM_MOD_{k}_SHORT':v for k,v in stats.items()}),1

    def test_bag_match_uses_best_unique_copy_without_bank_or_reuse(self):
        def piece(i,kind='FEET',**stats):
            row=self.item(i,kind,**stats)[0]
            row.update(count=1,guid='guid'+str(i),link='item:'+str(i))
            return row

        snap=dict(character=dict(name='Test',realm='Offline'),
                  client=dict(build='70938',family='forever',variant='live',interface=16001),
                  sections=dict(stats=dict(level=22),equipment={},
                      character_bank={'6':{'1':piece(1,AGILITY=20)}},
                      bags={'0':{'1':piece(2,AGILITY=15),'2':dict(piece(2,AGILITY=15),guid='other'),
                                 '3':piece(3,AGILITY=8),'4':piece(4,INTELLECT=7),
                                 '5':piece(5,'FINGER',AGILITY=12)}}))
        def review():
            raw,_=desk.locations(snap)
            swaps=[]
            views={k:dict(owned=desk.level_gear.optimise(raw,22,w,direct_swaps=swaps if k=='balanced' else None))
                   for k,w in desk.finder.PRESETS.items()}
            return desk.owned_review(raw,views,swaps,snap)
        report=review()
        self.assertEqual(report['plans']['balanced']['rows'][0]['after']['id'],1)
        self.assertEqual(report['carried']['balanced']['gains']['balanced'],200)
        self.assertEqual(report['carried']['caster']['rows'][0]['after']['id'],4)
        self.assertNotIn('survival',report['carried'])
        self.assertEqual(set(report['marks']['copies']),{'0/3','0/4','0/5'})
        reasons=js('reviewCodes','swapOrder','ownedMatch(d.plans.balanced,d.marks).manual',report)
        self.assertEqual(len(reasons),1)
        self.assertIn('Withdraw',reasons[0])
        snap['sections']['equipment']['11']=piece(9,'FINGER',AGILITY=5)
        snap['sections']['bags']['0']['6']=piece(6,'FINGER',AGILITY=6)
        pair=review()['carried']['balanced']
        self.assertEqual({r['slot']:r['after']['id'] for r in pair['rows']},{8:3,11:6,12:5})
        self.assertEqual(pair['gains']['balanced'],210)
        snap['sections']['equipment']['1']=piece(8,'HEAD',INTELLECT=3)
        del snap['sections']['equipment']['1']['guid']
        self.assertFalse(review()['carried'])

    def test_two_hand_swap_accounts_for_shield_and_role_losses(self):
        raw={('equipment',None,'16'):self.item(1,'WEAPON',STRENGTH=3),
             ('equipment',None,'17'):self.item(2,'SHIELD',STAMINA=5),
             ('character_bank','5','2'):self.item(3,'2HWEAPON',STRENGTH=7)}
        report=self.review(raw)
        swap,=report['swaps']
        self.assertEqual(swap,report['plans']['melee'])
        self.assertFalse(report['plans']['survival']['rows'])
        self.assertEqual(swap['gains'],dict(balanced=-10,melee=25,caster=-15,survival=-75,tank=-56,healer=0))
        self.assertEqual(swap['rows'][0]['after'],dict(id=3,storage='character_bank',container='5',slot='2'))
        self.assertIsNone(swap['rows'][1]['after'])

    def test_each_ring_copy_before_pruning_and_no_duplicate_ids(self):
        raw={('equipment',None,'11'):self.item(1,'FINGER',AGILITY=1),
             ('equipment',None,'12'):self.item(2,'FINGER',AGILITY=2)}
        for i,number in enumerate([1,3,3,4,5]):
            raw['bags','0',str(i)]=self.item(number,'FINGER',AGILITY=i+1)
        report=self.review(raw)
        rows=[swap['rows'][0] for swap in report['swaps']]
        self.assertEqual(len(rows),10)
        self.assertEqual([r['slot'] for r in rows if r['after']['id']==1],[11,12])
        self.assertEqual({r['after']['slot'] for r in rows if r['after']['id']==3},{'1','2'})
        self.assertEqual(report['plans']['melee']['gains']['melee'],48)
        swaps=[]
        views={goal:dict(owned=desk.level_gear.optimise(raw,22,weights,
                     direct_swaps=swaps if goal=='balanced' else None,unique={1}))
               for goal,weights in desk.finder.PRESETS.items()}
        unique_rows=[swap['rows'][0] for swap in desk.owned_review(raw,views,swaps)['swaps']]
        self.assertEqual(len(unique_rows),9)
        self.assertEqual([r['slot'] for r in unique_rows if r['after']['id']==1],[11])

    def test_level_gear_allows_dual_non_unique_and_blocks_unique(self):
        raw={('equipment',None,'11'):self.item(1,'FINGER',AGILITY=5),
             ('equipment',None,'12'):self.item(9,'FINGER',AGILITY=1),
             ('bags','0','1'):self.item(1,'FINGER',AGILITY=5)}
        self.assertEqual(desk.level_gear.optimise(raw,22,{'ITEM_MOD_AGILITY_SHORT':1})['gain'],4)
        self.assertEqual(desk.level_gear.optimise(raw,22,{'ITEM_MOD_AGILITY_SHORT':1},unique={1})['gain'],0)
        raw['bags','0','1'][0]['unique']=True
        self.assertEqual(desk.level_gear.optimise(raw,22,{'ITEM_MOD_AGILITY_SHORT':1})['gain'],0)

    def test_carried_bag_plan_enforces_limit_category_and_unique(self):
        def piece(i,kind='FEET',guid=None,**stats):
            row=self.item(i,kind,**stats)[0]
            row.update(count=1,guid=guid or ('guid'+str(i)),link='item:'+str(i))
            return row

        snap=dict(character=dict(name='Test',realm='Offline'),
                  client=dict(build='70938',family='forever',variant='live',interface=16001),
                  sections=dict(stats=dict(level=22),equipment={},
                      bags={'0':{'1':piece(10,'HEAD',AGILITY=12),'2':piece(11,'CHEST',AGILITY=8),
                                 '3':piece(12,'FEET',AGILITY=5)}}))
        def run(**kw):
            raw,_=desk.locations(snap)
            swaps=[]
            views={k:dict(owned=desk.level_gear.optimise(raw,22,w,direct_swaps=swaps if k=='balanced' else None))
                   for k,w in desk.finder.PRESETS.items()}
            return desk.owned_review(raw,views,swaps,snap,**kw)
        rev=run(limit_categories={10:7,11:7})
        self.assertEqual({r['slot']:r['after']['id'] for r in rev['carried']['balanced']['rows']},{1:10,8:12})
        snap['sections']['equipment']['7']=piece(13,'LEGS',AGILITY=1)
        rev=run(limit_categories={10:7,11:7,13:7})
        self.assertEqual({r['slot']:r['after']['id'] for r in rev['carried']['balanced']['rows']},{8:12})
        snap['sections']['bags']['0']['4']=piece(14,'LEGS',AGILITY=9)
        rev=run(limit_categories={10:7,11:7,13:7,14:7})
        self.assertEqual({r['slot']:r['after']['id'] for r in rev['carried']['balanced']['rows']},{7:14,8:12})
        snap['sections'].update(equipment={},bags={'0':{'1':piece(20,'FINGER','ga',AGILITY=10),
                                                        '2':piece(20,'FINGER','gb',AGILITY=8)}})
        fake_marks=dict(actor='a',worn=['-']*19,copies={'0/1':'m1','0/2':'m2'})
        with patch.object(desk.spell_gear,'review_marks',return_value=fake_marks):
            self.assertEqual(len(run(unique={20})['carried']['balanced']['rows']),1)
            self.assertEqual(len(run()['carried']['balanced']['rows']),2)

    def test_unknown_baseline_locks_group_and_above_level_excluded(self):
        raw={('equipment',None,'11'):(dict(item_id=1,equip_location='INVTYPE_FINGER'),1),
             ('bags','0','1'):self.item(2,'FINGER',INTELLECT=8),
             ('bags','0','2'):self.item(3,'HEAD',STAMINA=5)}
        raw['bags','0','2'][0]['required_level']=23
        self.assertEqual(self.review(raw),dict(plans={},swaps=[]))


class MerchantHistoryTests(unittest.TestCase):
    def setUp(self):
        self.snapshot=dict(character=dict(name='Pilot',realm='Home'),
            client=dict(family='forever',variant='live',build=1),captured_at='2026-01-01T00:00:00Z',
            sections=dict(stats={'class':'MAGE','faction':'Alliance'}))
        self.section=self.snapshot['sections']
        self.start=1767225600
        self.scope=desk.quote_scope(self.snapshot,'owner')
        self.offer=dict(item_id=10,bundle_size=3,price_copper=50,extended_cost=False,available=-1)
        self.section['merchant_stock']={'1':self.offer,'2':dict(self.offer,item_id=11)}

    def history(self,previous=None,elapsed=0):
        return desk.quote_history(self.snapshot,self.scope,previous,self.start+elapsed)

    def test_quote_replacement_and_expiry(self):
        first=self.history()
        self.snapshot['captured_at']='2026-01-02T00:00:00Z'
        self.section['merchant_stock']={'1':dict(self.offer,bundle_size=5,price_copper=100)}
        second=self.history(first,86400)
        self.assertEqual(second['rows']['10'],[self.start+86400,dict(slot=1,size=5,price=100)])
        self.assertEqual(second['rows']['11'],first['rows']['11'])
        del self.section['merchant_stock']
        self.assertEqual(set(self.history(second,7*86400+1)['rows']),{'10'})
        self.assertFalse(self.history(second,8*86400+1)['rows'])
        self.section['merchant_stock']={'1':dict(self.offer,available=0)}
        self.assertNotIn('10',self.history(second,86400)['rows'])

    def test_scope_and_material_filters(self):
        self.snapshot['client']['interface']=16001
        self.scope=desk.quote_scope(self.snapshot,'owner')
        first=self.history()
        del self.section['merchant_stock']
        self.assertNotEqual(self.scope,desk.quote_scope(self.snapshot,'other'))
        self.snapshot['client']['build']=2
        self.assertEqual(self.scope,desk.quote_scope(self.snapshot,'owner'))
        self.assertEqual(self.history(first)['rows'],first['rows'])
        self.snapshot['client']['interface']=16002
        self.scope=desk.quote_scope(self.snapshot,'owner')
        self.assertFalse(self.history(first)['rows'])
        crafts=dict(recipes=[],components=[dict(materials=[dict(id=10)])],offers={})
        self.assertEqual(list(desk.previous_quotes(crafts,first)),['10'])
        crafts['offers'][10]=[dict(slot=1,size=1,price=9)]
        self.assertFalse(desk.previous_quotes(crafts,first))

    def test_empty_visits_preserve_newer_quotes_and_supersede_evicted_offers(self):
        place=dict(map=84,x=123456,y=780000)
        newer=dict(slot=1,size=1,price=80)
        saved=desk.quote_history(self.snapshot,self.scope,{},self.start+5,[(self.start+5,{10:[newer]},place)])
        kept=desk.quote_history(self.snapshot,self.scope,saved,self.start+20,())
        self.assertEqual(kept['rows']['10'],[self.start+5,newer])
        self.assertEqual(kept['places']['10'],place)
        offers={10:[dict(slot=1,size=3,price=50)]}
        desk.remove_superseded(offers,self.start,(),kept)
        self.assertNotIn(10,offers)
        crafts=dict(recipes=[dict(materials=[dict(id=10)])],components=[],offers=offers)
        crafts['previousOffers']=desk.previous_quotes(crafts,kept)
        self.assertEqual(crafts['previousOffers']['10'],[self.start+5,newer])
        pins=desk.shop_pins(crafts,kept)
        self.assertEqual(pins['10']['at'],self.start+5)

    def test_shops_after_inventory_update_replace_and_invalidate_separately(self):
        price=dict(slot=3,size=2,price=30)
        visits=[(self.start+1,{10:[price]},None),(self.start+2,{11:[]},None)]
        history=desk.quote_history(self.snapshot,self.scope,{},self.start+3,visits)
        self.assertEqual(history['rows'],{'10':[self.start+1,price]})
        self.assertEqual(desk.quote_history(self.snapshot,self.scope,history,self.start+3,visits),history)

    def test_shop_pin_follows_latest_offer_and_expires(self):
        place=dict(map=84,x=123456,y=780000)
        price=dict(slot=1,size=3,price=50)
        visits=[(self.start+1,{10:[price]},place)]
        saved=desk.quote_history(self.snapshot,self.scope,{},self.start+1,visits)
        del self.section['merchant_stock']
        self.snapshot['captured_at']='2026-01-02T00:00:00Z'
        fresh=self.history(saved,86400)
        crafts=dict(offers={},previousOffers={'10':fresh['rows']['10']})
        crafts['shopPins']=desk.shop_pins(crafts,fresh)
        self.assertTrue(crafts['shopPins']['10']['spot'][4].startswith('/tway #84 12.34560 78.00000 '))
        states=js('pricedCrafts','materialPrices',"""[true,false].map(enabled=>
            [1767225601,1767830402].map(now=>Object.keys(pricedCrafts(d,enabled,now).shops)))""",crafts)
        self.assertEqual(states,[[['10'],[]],[[],[]]])
        self.assertFalse(self.history(saved,7*86400+2)['places'])
        self.section['merchant_stock']={'1':self.offer}
        self.assertFalse(self.history(saved,86400)['places'])
        for bad in [dict(place,x=True),dict(place,map=0),dict(place,y=1000001),dict(place,x=0,y=0)]:
            self.assertIsNone(desk.desk_crafts.shop_place(bad))

    def test_latest_same_second_visit_preserves_current_bundles(self):
        import json
        self.snapshot['client']['interface']=16001
        entries={'10':dict(id=10,size=3,price=50),'2':dict(id=10,size=1,price=20)}
        data=dict(client=self.snapshot['client'],character=self.snapshot['character'],
                  captured=self.snapshot['captured_at'],
                  visits={str(i):dict(at=self.start,entries=rows)
                          for i,rows in enumerate([entries,{'1':dict(id=10)},entries],1)})
        raw=b'AzerothOperatorRewardsData = ":'+json.dumps(data).encode().hex().encode()+b'"'
        _,visits=desk.desk_crafts.split_store(raw,self.snapshot,self.start)
        self.assertEqual(len(visits),3)
        current={10:[dict(slot=2,size=1,price=20),dict(slot=10,size=3,price=50)]}
        desk.remove_superseded(current,self.start,visits)
        self.assertIn(10,current)
        desk.remove_superseded(current,self.start,visits[:2])
        self.assertFalse(current)

    def test_invalid_cached_prices_are_ignored(self):
        first=self.history()
        del self.section['merchant_stock']
        first['rows']['10'][1]['price']=-5
        first['rows']['11'][1]['slot']='bad'
        self.assertFalse(self.history(first)['rows'])

    def test_desk_toggle_and_old_open_page(self):
        result=js('pricedCrafts','materialPrices','''[true,false].map(enabled=>
            [0,604801].map(age=>pricedCrafts(d,enabled,age).offers))''',
            dict(offers={'11':['current']},previousOffers={'10':[0,'old'],'11':[0,'prior']}))
        self.assertEqual(result[0][0],{'10':['old'],'11':['current']})
        self.assertEqual(result[0][1],{'11':['current']})
        self.assertEqual(result[1],[{'11':['current']}]*2)

    def test_publish_repairs_missing_history_even_with_matching_page(self):
        source=Mock(config={'account_key':'owner'},export=desk.ROOT/'a/b/c/d/e.lua')
        self.snapshot['captured_at']=desk.datetime.now(desk.timezone.utc).isoformat()
        selected=dict(snapshot_id='a'*64,snapshot=self.snapshot)
        source.select.return_value=selected
        def report(*args):
            return dict(crafts=dict(recipes=[dict(materials=[dict(id=10)])],components=[],
                                    offers=desk.desk_crafts.merchant_offers(self.section)))
        with TemporaryDirectory(dir=desk.ROOT) as temp, \
                patch.object(desk,'OUTPUT',Path(temp)/'test.html'), \
                patch.object(desk.refresh_owned,'_private'), \
                patch.object(desk,'build',side_effect=report) as build, \
                patch.object(desk,'reference_state',return_value=b''), \
                patch.object(desk.fight_meter,'read',return_value=b''), \
                patch.object(desk.spell_gear,'read_rewards',return_value=b''), \
                patch('builtins.print'):
            desk.publish(source,True)
            path,=Path(temp).glob('quotes-*.json')
            path.unlink()
            desk.publish(source,True)
            self.assertTrue(path.exists())
            desk.publish(source,True)
            self.assertEqual(build.call_count,2)
            del self.section['merchant_stock']
            selected['snapshot_id']='b'*64
            desk.publish(source,True)
            self.assertIn('"previousOffers":{"10":[',desk.OUTPUT.read_text(encoding='utf8'))

    def test_publish_rejects_same_second_mismatched_mana_in_sim(self):
        import json
        captured=desk.datetime.now(desk.timezone.utc).replace(microsecond=0).isoformat().replace('+00:00','Z')
        base_client=dict(family='forever',variant='live',build='70938',interface=16001)
        actor=dict(name='SameSec',realm='Offline')
        snap_a=dict(schema_version=1,source='addon',captured_at=captured,client=base_client,character=actor,
                    sections=dict(stats={'level':22,'class':'SHAMAN'},equipment={'16':dict(item_id=700)}))
        snap_b=dict(schema_version=1,source='addon',captured_at=captured,client=base_client,character=actor,
                    sections=dict(stats={'level':22,'class':'SHAMAN'},equipment={'16':dict(item_id=702)}))
        payload_a=json.dumps(snap_a,sort_keys=True,separators=(',',':')).encode()
        payload_b=json.dumps(snap_b,sort_keys=True,separators=(',',':')).encode()
        mark_a=desk.desk_crafts.payload_mark(payload_a)
        mark_b=desk.desk_crafts.payload_mark(payload_b)
        self.assertNotEqual(mark_a,mark_b)
        def store_bytes(mark,mana):
            store=dict(client=base_client,character=actor,captured=captured,export=mark,visits={},mana=mana)
            return b'AzerothOperatorRewardsData = ":'+json.dumps(store,separators=(',',':')).encode().hex().encode()+b'"\n'
        seen_mana=[]
        def fake_build(source,selected,meter_raw=b'',spell_table=None,modifiers=None,auras=None,rewards_raw=b'',atlas=None,display_mana=None,completed=()):
            lab=dict(spells=[dict(id=403,name='Lightning Bolt',rank=1)],mana=None)
            if lab.get('spells') and lab.get('mana') is None and display_mana is not None:
                lab.update(mana=display_mana,manaSource='display')
            seen_mana.append((lab.get('mana'),lab.get('manaSource')))
            return dict(crafts=dict(recipes=[],components=[],offers={}),lab=lab)
        with TemporaryDirectory(dir=desk.ROOT) as temp:
            root=Path(temp)/'WTF/Account/ACC/SavedVariables'
            root.mkdir(parents=True)
            export_file=root/'AzerothOperator.lua'
            rewards_file=root/'AzerothOperatorRewards.lua'
            export_file.write_bytes(b'AzerothOperatorExport = "'+payload_b.hex().encode()+b'"\n')
            # Mixed same-second files: export B with earlier capture A's mana maximum (1472)
            rewards_file.write_bytes(store_bytes(mark_a,1472))
            source=Mock(config={'account_key':'owner'},export=export_file)
            source.select.return_value=dict(snapshot_id='b'*64,snapshot=snap_b)
            with patch.object(desk,'OUTPUT',Path(temp)/'out.html'), \
                    patch.object(desk.refresh_owned,'_private'), \
                    patch.object(desk,'build',side_effect=fake_build), \
                    patch.object(desk,'reference_state',return_value=b''), \
                    patch.object(desk.atlas_materials,'reference',return_value=b''), \
                    patch.object(desk.fight_meter,'read',return_value=b''), \
                    patch('builtins.print'):
                desk.publish(source,True)
                # Matched same-second files: export B with capture B's mana maximum (1100) rebuilds even with sync=True
                rewards_file.write_bytes(store_bytes(mark_b,1100))
                desk.publish(source,True)
                # TOCTOU: mutating AzerothOperator.lua during build() aborts publication
                def tamper_build(*args,**kwargs):
                    export_file.write_bytes(b'AzerothOperatorExport = "'+payload_a.hex().encode()+b'"\n')
                    return fake_build(*args,**kwargs)
                with patch.object(desk,'build',side_effect=tamper_build),self.assertRaisesRegex(ValueError,'Export changed'):
                    desk.publish(source,False)
                # Tampered AzerothOperator.lua (code injection / extra statement) must fail closed
                export_file.write_bytes(b'AzerothOperatorExport = "'+payload_b.hex().encode()+b'" print(1)\n')
                self.assertIsNone(desk.desk_crafts.read_export_mark(export_file,snap_b))
                # Valid BOM + AzerothOperatorOperations = nil or quoted receipt string still yield exact mark
                export_file.write_bytes(b'\xef\xbb\xbfAzerothOperatorOperations = nil\nAzerothOperatorExport = "'+payload_b.hex().encode()+b'"\r\n')
                self.assertEqual(desk.desk_crafts.read_export_mark(export_file,snap_b),mark_b)
                export_file.write_bytes(b'AzerothOperatorOperations = "'+b'a'*64+b':applied:move;"\nAzerothOperatorExport = "'+payload_b.hex().encode()+b'"\n')
                self.assertEqual(desk.desk_crafts.read_export_mark(export_file,snap_b),mark_b)
                # Duplicate AzerothOperatorExport, odd hex, uppercase hex, or non-string captured_at fail closed
                export_file.write_bytes(b'AzerothOperatorExport = "'+payload_b.hex().encode()+b'"\nAzerothOperatorExport = "'+payload_b.hex().encode()+b'"\n')
                self.assertIsNone(desk.desk_crafts.read_export_mark(export_file,snap_b))
                export_file.write_bytes(b'AzerothOperatorExport = "'+payload_b.hex()[:-1].encode()+b'"\n')
                self.assertIsNone(desk.desk_crafts.read_export_mark(export_file,snap_b))
                export_file.write_bytes(b'AzerothOperatorExport = "'+payload_b.hex().upper().encode()+b'"\n')
                self.assertIsNone(desk.desk_crafts.read_export_mark(export_file,snap_b))
                bad_snap=json.dumps(dict(snap_b,captured_at=123),separators=(',',':')).encode()
                export_file.write_bytes(b'AzerothOperatorExport = "'+bad_snap.hex().encode()+b'"\n')
                self.assertIsNone(desk.desk_crafts.read_export_mark(export_file,snap_b))
        self.assertEqual(seen_mana[:2],[(None,None),(1100,'display')])


class QuestComparisonTests(unittest.TestCase):
    def setUp(self):
        self.counter=dict(finished=False,kind='item',required=3,fulfilled=1)
        self.quest=dict(title='Synthetic title',ready_for_turn_in=False,failed=False,
                        objectives={'1':self.counter})
        self.snapshot=dict(captured_at='2026-01-01T00:00:00Z',sections=dict(quests={'23':self.quest}))

    def test_independent_objectives_survive_sibling_progress(self):
        sibling=dict(self.counter,required=5)
        self.quest['objectives']['2']=sibling
        first=desk.quest_history(self.snapshot,'a',{})
        sibling.update(fulfilled=5,finished=True)
        self.snapshot['captured_at']='2026-01-01T00:02:00Z'
        second=desk.quest_history(self.snapshot,'a',first)
        self.assertEqual(desk.quest_comparisons(second),{})
        self.assertEqual(desk.quest_comparisons(second,'objectives'),
                         {'23:item:3':dict(saves=2,since='2026-01-01 00:00:00 UTC')})
        self.assertEqual(desk.quest_history(self.snapshot,'a',second),second)
        self.assertNotIn(self.quest['title'],str(second))
        self.assertFalse(desk.quest_comparisons(desk.quest_history(self.snapshot,'b',first),'objectives'))
        self.quest['title']='Different'
        self.assertFalse(desk.quest_comparisons(desk.quest_history(self.snapshot,'a',first),'objectives'))
        sibling.update(required=3,fulfilled=3)
        self.assertFalse(desk.quest_history(self.snapshot,'a',first)['objectives'])

    def test_only_named_counter_gets_a_focused_route(self):
        result=js('questSearchRoute','questWatch',"""(()=>{
          const q={id:23,matched:true,readiness_known:true,
            progress:[6,12].map(required=>({kind:'monster',required,fulfilled:0,finished:false})),
            targets:[12,6].map(requiredCount=>({category:'monster',categoryCount:2,
              requiredCount,remaining:requiredCount,name:'Target '+requiredCount,
              state:'open',sources:[{pin:'a',label:'First'}]}))};
          const find=()=>stalledTargets(q,{'23:monster:6':{saves:3}});
          const [{t}]=find();
          const route=questSearchRoute({...q,targets:[t]},
            {a:{ui_map_id:1,x_percent:10,y_percent:20,spots:[[30,40]]}});
          q.failed=true;
          const failed=find();
          q.failed=false;q.targets[1].requiredCount=null;
          return [route.steps.map(s=>s.quests[0]),failed,find()]
        })()""",{})
        self.assertEqual(result,[[dict(id=23,category='monster',categoryCount=2,
                                       requiredCount=6,target='Target 6')]*2,[],[]])

    def test_focused_item_conflict_suppresses_route(self):
        markup=js('objectiveHelp','questSearchPanel',"""(()=>{
          Object.assign(globalThis,{data:{pins:{}},prof:{},esc:String,
            questPlan:()=>({carried:2,plans:[]}),questSearchPanel:()=>'ROUTE',
            questItemPanel:(q,id,stock)=>stock.mismatch?'CHECK ITEM':'OK'});
          const focused=[{index:0,t:{kind:'item',ids:[1]},o:{fulfilled:1},same:{saves:2}}];
          return objectiveHelp({id:23,title:'Quest'},focused)
        })()""",{})
        self.assertIn('CHECK ITEM',markup)
        self.assertNotIn('ROUTE',markup)

    def test_distinct_saves_and_resets(self):
        first=desk.quest_history(self.snapshot,'a',{})
        self.assertFalse(desk.quest_comparisons(first))
        self.assertNotIn('Synthetic title',str(first))
        self.assertEqual(desk.quest_history(self.snapshot,'a',first),first)
        self.snapshot['captured_at']='2026-01-01T00:03:00Z'
        second=desk.quest_history(self.snapshot,'a',first)
        self.assertEqual(desk.quest_comparisons(second),{'23':dict(saves=2,since='2026-01-01 00:00:00 UTC')})
        self.assertEqual(desk.quest_history(self.snapshot,'a',second),second)
        self.assertFalse(desk.quest_comparisons(desk.quest_history(self.snapshot,'b',first)))
        self.counter['fulfilled']=2
        self.assertFalse(desk.quest_comparisons(desk.quest_history(self.snapshot,'a',first)))
        self.counter['fulfilled']=1
        self.snapshot['captured_at']='2025-12-31T23:59:00Z'
        self.assertFalse(desk.quest_comparisons(desk.quest_history(self.snapshot,'a',first)))

    def test_publish_persists_only_distinct_observations(self):
        self.snapshot.update(character=dict(name='Pilot',realm='Home'),
                             client=dict(family='forever',variant='live',build=1))
        self.snapshot['sections']['stats']={'class':'MAGE','faction':'Alliance'}
        source=Mock(config={'account_key':'owner'},export=desk.ROOT/'a/b/c/d/e.lua')
        selected=dict(snapshot_id='a'*64,snapshot=self.snapshot)
        source.select.return_value=selected
        with (TemporaryDirectory(dir=desk.ROOT) as temp,
              patch.object(desk,'OUTPUT',Path(temp)/'test.html'),
              patch.object(desk.refresh_owned,'_private'),
              patch.object(desk,'build',return_value=dict(crafts=dict(recipes=[],components=[],offers={}))),
              patch.object(desk,'reference_state',return_value=b''),
              patch.object(desk.fight_meter,'read',return_value=b''),
              patch.object(desk.spell_gear,'read_rewards',return_value=b''),
              patch('builtins.print')):
            desk.publish(source,True)
            path,=Path(temp).glob('quest-progress-*.json')
            self.assertNotIn('Synthetic title',path.read_text())
            self.snapshot['captured_at']='2026-01-01T00:02:00Z'
            selected['snapshot_id']='b'*64
            desk.publish(source,True)
            desk.publish(source,False)
            self.assertIn('"saves":2',desk.OUTPUT.read_text(encoding='utf8'))
            self.counter['fulfilled']=2
            self.snapshot['captured_at']='2026-01-01T00:03:00Z'
            selected['snapshot_id']='c'*64
            desk.publish(source,True)
            self.assertIn('"unchangedQuests":{}',desk.OUTPUT.read_text(encoding='utf8'))

    def test_skip_incomplete_and_terminal_states(self):
        for key in ('ready_for_turn_in','failed'):
            self.quest[key]=True
            self.assertFalse(desk.quest_history(self.snapshot,'a',{})['rows'])
            del self.quest[key]
            self.assertFalse(desk.quest_history(self.snapshot,'a',{})['rows'])
            self.quest[key]=False
        for obj in ({},dict(self.counter,finished=True),dict(self.counter,fulfilled=3),
                    dict(finished=False,kind='item',required=3)):
            self.quest['objectives']={'1':obj}
            self.assertFalse(desk.quest_history(self.snapshot,'a',{})['rows'])

    def test_quest_links_only_matching_stops(self):
        markup=js('questSearch','journal',"""(()=>{
            Object.assign(globalThis,{data:{unchangedQuests:{23:{saves:2,since:'then'}}},
                prof:{bag_capacity:{free_slots:0}},esc:String,btn:(label,key)=>key+' '+label});
            const step={quests:[{id:23,target:'Tusk',remaining:2}],zone:'West',label:'Boar',alternatives:[{}]};
            return questSearch({id:23,readiness_known:true,targets:[{kind:'item',state:'open'}]},
                [{quests:[{id:42}]},step])
        })()""",{})
        self.assertIn('Free a bag slot',markup)
        self.assertIn('questStop1',markup)
        self.assertIn('Tusk × 2',markup)
        self.assertNotIn('questStop0',markup)


class QuestStockTests(unittest.TestCase):
    def setUp(self):
        self.q=dict(matched=True,readiness_known=True,failed=False,
                    targets=[dict(kind='item',ids=[43],state='open',remaining=7)],
                    progress=[dict(kind='item',fulfilled=3,required=10,finished=False)])
        self.inv=dict(bags=[dict(id=43,count=1),dict(id=43,count=2),dict(id=42,count=5)],
                      character_bank=[dict(id=43,count=2),dict(id=43,count=1)],
                      account_bank=[dict(id=43,count=9)])
        self.recipes=[dict(id=50,output_item_id=43,learned=True,yield_min=2),
                      dict(id=51,output_item_id=43,learned=False,yield_min=1),
                      dict(id=52,output_item_id=43,learned=True,yield_min=None)]

    def stock(self):
        return js('questStock','questItemPanel','questStock(d.q,43,d.inv,d.recipes)',
                  dict(q=self.q,inv=self.inv,recipes=self.recipes))

    def batch(self,skip=(),reuse=(),bank=True):
        first=dict(self.q,id=1)
        second=dict(self.q,id=2,progress=[dict(self.q['progress'][0],required=8)],
                    targets=[dict(self.q['targets'][0],remaining=5)])
        return js(
            'questStock','questItemPanel',"""(()=>{
                globalThis.bankLocation=r=>'Bank slot '+r.slot;
                return questBatch(d.q,d.inv,d.recipes,new Set(d.skip),new Set(d.reuse),d.bank)
            })()""",dict(q=[first,second],inv=self.inv,recipes=self.recipes,skip=skip,reuse=reuse,bank=bank))

    def multi(self, patch='', reuse=()):
        return js('questStock','questItemPanel',"""(()=>{
          globalThis.bankLocation=()=> 'bank';
          const q=d.q;
          const second={...q,id:2,targets:[{kind:'item',ids:[42],name:'Hide',remaining:3,state:'open'}],
            progress:[{kind:'item',finished:false,fulfilled:5,required:8}]};
          """+patch+"""
          return questBatch([q,second],d.inv,d.recipes,new Set(),new Set(d.reuse),true)
        })()""",dict(q=dict(self.q,id=1,targets=[
            dict(kind='item',name='Hide',ids=[42],state='done',remaining=0,requiredCount=4),
            dict(self.q['targets'][0],name='Cloth',requiredCount=10)],
            progress=self.q['progress']+[dict(kind='item',finished=True,fulfilled=4,required=4)]),
            inv=self.inv,recipes=self.recipes,reuse=reuse))

    def test_named_items_reserve_completed_hand_ins_before_shared_orders(self):
        result=self.multi()
        hide,cloth=result['items']
        self.assertEqual([q['id'] for q in result['eligible']],[1,2])
        self.assertEqual((hide['required'],hide['carried'],hide['left']),(12,5,7))
        self.assertEqual((cloth['required'],cloth['left']),(10,4))
        self.assertEqual(result['orders'][0]['count'],2)
        self.assertEqual(self.multi(reuse=[42])['items'][0]['left'],3)

    def test_ambiguous_or_inconsistent_item_rejects_whole_quest(self):
        for patch in ['delete q.targets[0].requiredCount;', 'q.targets[0].ids=[43];',
                      'q.progress[1].fulfilled=3;', 'q.progress[0].required=4;',
                      'q.targets[1].ids.push(99);','q.progress[0].fulfilled=4;']:
            result=self.multi(patch)
            self.assertEqual([q['id'] for q in result['uncertain']],[1],patch)
            self.assertEqual([x['id'] for x in result['items']],[42])
            self.assertFalse(result['orders'])

    def test_ready_quest_item_blocks_nested_recipe_but_not_unrelated_ingredients(self):
        result=js('questStock','questItemPanel',"""(()=>{
          const links=questLinks({q9:{state:'Ready',links:{'Quest item':['i44'],
              Objectives:['n7','i44'],'Required items':['i45']}},q2:{titleMismatch:true}},
              [{id:2,matched:false}],['q9']);
          const part={learned:true,output_item_id:50,materials:[{id:44}]};
          d.r[0].materials=[{id:50}];
          const run=()=>questBatch([d.q],d.inv,d.r,new Set(),new Set(),false,[part],links);
          const blocked=run();
          part.materials=[{id:46}];
          return [[...links.keys()],blocked.items[0].conflict,blocked.orders.length,run().orders.length]
        })()""",dict(q=self.q,inv=self.inv,r=self.recipes))
        self.assertEqual(result,[[44,45],True,0,1])

    def test_consumed_items_reserve_each_stack_once(self):
        result=self.batch()
        item,=result['items']
        self.assertEqual((item['required'],item['carried'],item['left']),(18,3,12))
        self.assertEqual([x['take'] for x in item['banks']],[2,1])
        self.assertEqual(result['orders'][0]['count'],6)
        self.assertEqual(self.batch(bank=False)['orders'][0]['count'],8)
        self.assertEqual(self.batch(reuse=[43])['orders'][0]['count'],2)
        self.assertEqual(self.batch(skip=[1])['orders'][0]['count'],1)
        self.assertFalse(self.batch(skip=[1,2])['lines'])

    def test_excludes_direct_and_nested_quest_ingredient_conflicts(self):
        cloth=dict(self.q,id=1)
        bandage=dict(self.q,id=2,progress=[dict(kind='item',finished=False,required=1,fulfilled=0)],
                     targets=[dict(kind='item',ids=[44],state='open',remaining=1,name='Bandage')])
        for ingredient in (43,45):
            recipes=[dict(id=55,output_item_id=44,learned=True,yield_min=1,materials=[dict(id=ingredient)])]
            parts=[dict(id=56,output_item_id=45,learned=True,yield_min=1,materials=[dict(id=43)])]
            result=js('questStock','questItemPanel',"""(()=>{
                globalThis.bankLocation=()=> 'bank';
                return questBatch(d.q,d.inv,d.r,new Set(),new Set(),true,d.parts)
            })()""",dict(q=[cloth,bandage],inv=self.inv,r=recipes,parts=parts))
            self.assertFalse(result['orders'])
            self.assertTrue(result['items'][1]['conflict'])
            self.assertIn('Collect 1 × Bandage (#44)',result['lines'])

    def test_batch_hides_unsafe_orders(self):
        self.recipes[0]['ambiguous_output']=True
        self.assertFalse(self.batch()['orders'])
        self.inv['character_bank'][0]['count']=20
        self.assertEqual(self.batch()['items'][0]['banks'][0]['take'],15)
        self.assertEqual(len(self.batch()['lines']),1)
        self.inv['bags']=[]
        result=self.batch()
        self.assertEqual(len(result['uncertain']),2)
        self.assertFalse(result['items'])

    def test_remaining_is_already_net_of_bags(self):
        result=self.stock()
        self.assertEqual((result['carried'],result['need'],result['left']),(3,7,4))
        self.assertEqual([r.get('take') for r in result['banks']],[2,1,None])
        plan,=result['plans']
        self.assertEqual((plan['count'],plan['afterBank']),(4,2))
        self.inv['character_bank'][0]['count']=10
        result=self.stock()
        self.assertEqual([r.get('take') for r in result['banks']],[7,None,None])
        self.assertEqual(result['plans'][0]['afterBank'],0)

    def test_uncertain_counts_suppress_quantity_advice(self):
        del self.inv['bags']
        self.assertIsNone(self.stock()['need'])
        self.inv['bags']=[]
        result=self.stock()
        self.assertTrue(result['mismatch'])
        self.assertFalse(result['plans'])
        self.inv['bags']=[dict(id=43,count=3)]
        self.q['targets'][0]['state']='check'
        self.assertIsNone(self.stock()['need'])
        self.q['targets'][0]['state']='open'
        self.q['progress']*=2
        self.assertFalse(self.stock()['plans'])


class ArmouryTests(unittest.TestCase):
    def test_two_hand_replacement_and_missing_stats(self):
        snapshot=dict(character=dict(name='Pilot',realm='Home'),client=dict(family='forever',variant='live'),
                      sections=dict(stats={'class':'MAGE'},equipment={
                          '16':dict(item_id=1,native_stats=dict(power=4),link='private'),
                          '17':dict(item_id=2,native_stats=dict(power=2,armour=11))}))
        inv=desk.tracked_inventory(snapshot,'owner')
        self.assertNotIn('private',str(inv))
        view=dict(slots=[dict(slot=16,equipped=dict(item_id=1),
                              choices=[dict(item_id=3,level=22,displaced=[16,17],stats=dict(power=8))]),
                         dict(slot=17,equipped=dict(item_id=2),choices=[])])
        results=js('armouryModel','armouryPanel',"""(()=>{
          const compare=()=>armouryModel(d.view,d.inv,22,16,0).changes;
          const full=compare();delete d.inv.equippedStats[17];return [full,compare()]
        })()""",dict(view=view,inv=inv))
        self.assertEqual(results,[[['power',2],['armour',-11]],None])

    def test_duplicate_rings_are_distinct_and_require_matching_save(self):
        rows=js('armouryModel','armouryPanel',"""(()=>{
          const inv={equipped:[{id:7,slot:11},{id:7,slot:12}],equippedStats:{11:{power:2},12:{power:5}}};
          const view={slots:[11,12].map(slot=>({slot,equipped:{item_id:7},choices:
            [7,8,9,10].map(item_id=>({item_id,level:item_id===9?23:22,stats:{power:6},displaced:[slot]}))}))};
          const read=s=>{const x=armouryModel(view,inv,22,s,10);
            return [x.active.choices.map(c=>c.item_id),x.choice?.item_id,x.changes]};
          const both=[read(11),read(12)];inv.equipped[1].id=1;
          return [...both,read(12),read(19)]
        })()""",{})
        self.assertEqual(rows,[[[8,10],10,[['power',4]]],[[8,10],10,[['power',1]]],
                               [[],None,[]],[[],None,[]]])


class TrackedItemsTests(unittest.TestCase):
    def test_bag_projection_uses_local_variant_numbers_without_links(self):
        base=dict(item_id=7,count=2,link='private',sell_price_copper=30,
                  reported_stack_limit=5,equip_location='INVTYPE_NON_EQUIP_IGNORE')
        snapshot=dict(character=dict(name='Pilot',realm='Home'),client=dict(family='forever',variant='live'),
                      sections=dict(stats={'class':'MAGE'},bag_capacity={'0':dict(total_slots=16)},
                                    bags={'0':{'1':base,'2':dict(base,count=3),
                                               '3':dict(base,link='other',equip_location='INVTYPE_FEET')}}))
        inv=desk.tracked_inventory(snapshot,'owner')
        self.assertEqual(inv['capacity'],{'0':16})
        self.assertEqual([x['variant'] for x in inv['bags']],[1,1,2])
        self.assertEqual([x['gear'] for x in inv['bags']],[False,False,True])
        self.assertNotIn('private',str(inv))
        self.assertNotIn('other',str(inv))

    def test_review_excludes_quests_gear_tracked_recipes_and_unknowns(self):
        rows=js('bagReview(','bagReviewPanel',"""(()=>{
          const items=d.map((x,i)=>({bag:0,slot:i+1,id:i+1,gear:false,price:18,count:2,...x}));
          const records=Object.fromEntries(items.slice(0,-1).map(x=>['i'+x.id,{name:'Item'}]));
          return bagReview(items,records,new Set([2]),new Set([3]),new Set([4]),new Set([5])).rows
        })()""",
        [{},{},{},{},{},dict(gear=True),dict(gear=None),dict(price=0),dict(price=2**53),{}])
        self.assertEqual([r['id'] for r in rows if r['review']],[1])
        self.assertEqual(rows[0]['value'],36)

    def test_stack_moves_keep_variants_and_limits_separate(self):
        rows=[dict(bag=0,slot=i,id=7,count=n,limit=10,variant=1) for i,n in enumerate([7,6,4,3],1)]
        rows+=[dict(rows[0],slot=5,variant=2),dict(rows[0],slot=6,variant=2,limit=20)]
        plan=js('bagReview(','bagReviewPanel',"""bagReview(d,{},new Set(),new Set(),new Set(),new Set()).merges""",rows)
        group,=plan
        self.assertEqual(group['freed'],2)
        self.assertEqual(group['moves'],[{'from':'0_4','to':'0_1','count':3},
                                         {'from':'0_3','to':'0_2','count':4}])


    def test_actor_scope_survives_level_and_build_changes(self):
        snapshot=dict(character=dict(name='Pilot',realm='Home'),client=dict(family='forever',variant='live',build=1),
                      sections=dict(stats={'class':'MAGE','level':12},
                                    equipment={'1':dict(item_id=9,guid='private')},
                                    bag_capacity={'1':dict(equipped_item=dict(item_id=11,inventory_slot=20))},
                                    bags={'0':{'3':dict(item_id=10,count=4,link='private')}}))
        inv=desk.tracked_inventory(snapshot,'owner')
        self.assertEqual(inv['equipped'],[dict(slot=1,id=9)])
        self.assertEqual(inv['containers'],[dict(bag=1,id=11)])
        self.assertEqual(inv['bags'],[dict(bag=0,slot=3,id=10,count=4)])
        self.assertNotIn('private',str(inv))
        snapshot['sections']['stats']['level']=13
        snapshot['client']['build']=2
        del snapshot['sections']['bags']
        changed=desk.tracked_inventory(snapshot,'owner')
        self.assertNotIn('bags',changed)
        self.assertEqual(inv['scope'],changed['scope'])
        self.assertNotEqual(inv['scope'],desk.tracked_inventory(snapshot,'other')['scope'])
        snapshot['character']['realm']='Away'
        self.assertNotEqual(inv['scope'],desk.tracked_inventory(snapshot,'owner')['scope'])

    def test_bank_coverage_and_ownership(self):
        snapshot=dict(character=dict(name='Pilot',realm='Home'),client=dict(family='forever',variant='live'),
                      sections=dict(stats={'class':'MAGE'},bags={},equipment={}))
        self.assertNotIn('character_bank',desk.tracked_inventory(snapshot,'owner'))
        snapshot['sections'].update(character_bank={'7':{'2':dict(item_id=42,count=5,link='private')}},
                                    account_bank={'8':{'1':dict(item_id=43,count=3)}})
        inventory=desk.tracked_inventory(snapshot,'owner')
        self.assertEqual(inventory['character_bank'],[dict(container=7,slot=2,id=42,count=5)])
        result=js('readTargets','loadTargets',"""[targetStatus(42,d),targetStatus(43,d),
            [...bankRows(d,new Set(['account_bank'])).keys()],
            trackedOptions([42,43],{gear:[{slot:1,options:[{id:42},{id:43}]}]},d)]""",inventory)
        self.assertTrue(result[0]['found'])
        self.assertIn('container 7, slot 2',result[0]['label'])
        self.assertEqual(result[1],dict(found=False,label='Shared stock recorded'))
        self.assertEqual(result[2:],[ [43], [dict(slot=1,options=[dict(id=43)])] ])

    def test_storage_accepts_bounded_item_ids_only(self):
        result=js('readTargets','loadTargets','d.map(readTargets)',
                  ['[1,1,2,0,-5,3.2,4294967295,4294967296,true,null,"9"]','bad','{}',str(list(range(129)))])
        self.assertEqual(result,[[1,2,4294967295],[],[],[]])

    def test_observations_and_pool(self):
        result=js('readTargets','loadTargets','''(()=>{
            globalThis.names=['','Head'];
            const inv={containers:[{bag:2,id:7}],equipped:[{id:1,slot:1}],bags:[{id:2,bag:0,slot:4}]};
            const gear=[{slot:1,options:[{id:1},{id:2},{id:3},{id:4}]}];
            const crafted=[{slot:1,options:[{id:3},{id:5}]}];
            return [targetStatus(7,inv).label,targetStatus(1,inv).label,targetStatus(2,inv).label,targetStatus(3,{}).label,
                    trackedOptions([1,2,3,5],{gear,crafted},inv)]
        })()''',{})
        self.assertEqual(result,['Equipped bag 2','Equipped · Head','Bag 0 · slot 4','Inventory incomplete',
                                 [dict(slot=1,options=[dict(id=3),dict(id=5)])]])

    def test_item_storage_badges_and_capture_age_by_location(self):
        inv=dict(
            equipped=[dict(id=1,slot=1)],
            containers=[dict(id=7,bag=2)],
            bags=[dict(id=1,bag=0,slot=6),dict(id=2,bag=0,slot=4,gear=True),dict(id=5,bag=1,slot=2,gear=True),
                  dict(id=6,bag=0,slot=1),dict(id=6,bag=0,slot=2),dict(id=6,bag=0,slot=3),dict(id=8,bag=0,slot=5,gear=True)],
            character_bank=[dict(id=1,container=7,slot=1),dict(id=3,container=7,slot=2),
                            dict(id=5,container=7,slot=3),dict(id=7,container=7,slot=4),dict(id=9,container=7,slot=5)],
            account_bank=[dict(id=4,container=13,slot=1)],
        )
        now=1797422400
        captured='2026-12-16T09:00:00Z'
        result=js('storageAvailability','ownedPanel',"""(()=>{
            Object.assign(globalThis,{
                esc:s=>String(s??'').replace(/[&<>\"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),
                fmt:n=>n==null?'—':Number(n.toFixed(2)).toLocaleString('en-GB'),
                signed:n=>n==null?'Unknown':(n>0?'+':'')+fmt(n),
                bar:()=>'',
                tag:v=>`<span class="tag">${esc(v)}</span>`,
                btn:(l,a)=>`<button data-act="${a}">${esc(l)}</button>`,
                opts:(rows,cur)=>rows.map(([v,l])=>`<option value="${esc(v)}"${v===cur?' selected':''}>${esc(l)}</option>`).join(''),
                lookup:(k,l)=>`<button>${esc(l)}</button>`,
                src:()=>'Drop',mappedLead:()=>null,mappedSource:()=>'',targetButton:()=>'',pinButtons:()=>'',
                recipeActions:()=>'',trackedRoute:()=>'',targetSummary:()=>'0/0',rewardPaths:()=>'',
                bankDetail:()=>'',ownedMatch:()=>({items:[],manual:[]}),bagHandoff:()=>'',
                trackedOptions:()=>[],
                outfit:()=>'',controls:()=>'',nice:s=>s,
                names:{1:'Head'},L:22,preset:'caster',slot:0,method:'',query:'',ownedPick:'',
                canSave:true,trackedIds:[8,9,3],allBanks:new Map(),book:{i8:{name:'Crafted Cap',level:20},i9:{name:'Future Cap',level:25},i3:{name:'Herb'}},
                inventory:d.inv,
                data:{
                    captured_at:d.captured,
                    lab:{crafted:[{slot:1,options:[{id:8,name:'Crafted Cap'}]}],bags:{options:[]},jewellery:[]},
                    views:{caster:{
                        owned:{status:'ranked',baseline_score:10,gain:5,changes:[1],locked_slots:[]},
                        levels:{
                            22:{slots:[{slot:1,equipped:{item_id:1,name:'Worn',score:10},eligible_count:1,choices:[
                                {item_id:2,name:'Now Helm',level:20,future:false,score:20,delta:10,stats:{},displaced:[],sources:[]},
                                {item_id:9,name:'Future Cap',level:25,future:true,score:30,delta:20,stats:{},displaced:[],sources:[]}
                            ]}],weights:{},catalogue_size:10},
                            27:{slots:[{slot:1,equipped:{item_id:1,name:'Worn',score:10},eligible_count:1,choices:[
                                {item_id:9,name:'Future Cap',level:25,future:true,score:30,delta:20,stats:{},displaced:[],sources:[]}
                            ]}],weights:{},catalogue_size:10}
                        }
                    }},
                    ownedReview:{
                        plans:{caster:{rows:[
                            {slot:1,before:{id:1},after:{id:2,storage:'bags',container:0,slot:4}},
                            {slot:1,before:{id:1},after:{id:3,storage:'character_bank',container:7,slot:2}},
                            {slot:1,before:{id:1},after:{id:1,storage:'equipment',container:0,slot:1}}
                        ],gains:{caster:5},stats:{}}},
                        swaps:[],carried:{},marks:null
                    }
                }
            });
            const gearHtml=gear(data.views.caster.levels[22]);
            const ownedHtml=ownedPanel();
            const trackedHtml=targetPanel();
            const prevBags=inventory.bags;
            inventory.bags=undefined;
            const noBagsHtml=bagReviewPanel();
            inventory.bags=prevBags;
            return {
                avail:[1,2,3,4,5,7,99].map(id=>storageAvailability(id,d.inv)),
                gearBadges:[1,2,3,4,5,6,7,99].map(id=>itemStorageBadges(id,d.inv,true)),
                nonGearBag:itemStorageBadges(2,d.inv,false),
                nonGearBank:itemStorageBadges(3,d.inv,false),
                statusFull:storageCaptureStatus(d.inv,d.captured,d.now),
                statusPartial:storageCaptureStatus({equipped:[],bags:[{id:2,bag:0,slot:1}]},d.captured,d.now),
                statusUnderHour:storageCaptureStatus({equipped:[]},'2026-12-16T11:45:00Z',d.now),
                statusDays:storageCaptureStatus({equipped:[]},'2026-12-14T09:00:00Z',d.now),
                statusFuture:storageCaptureStatus({equipped:[]},'2026-12-16T15:00:00Z',d.now),
                statusBad:[null,'','not-a-date','1969-12-31T23:59:59Z'].map(x=>storageCaptureStatus({equipped:[]},x,d.now)[0].text),
                statusNullInv:storageCaptureStatus(null,d.captured,d.now)[0].text,
                line:storageCaptureLine(d.inv,d.captured,d.now),
                gearHtml,ownedHtml,trackedHtml,noBagsHtml
            }
        })()""",dict(inv=inv,captured=captured,now=now),extra=[
            ('bankLabel','gearHuntItems'),('targetPanel','quickMana'),('ownedPanel','route('),
            ('quoteAge','formatQuoteDate'),('bagReviewPanel','redrawBags')
        ])
        self.assertEqual((result['avail'][0]['worn'],result['avail'][0]['ready'],result['avail'][0]['bankTrip']),(True,False,False))
        self.assertEqual((result['avail'][1]['ready'],result['avail'][1]['bankTrip']),(True,False))
        self.assertEqual((result['avail'][2]['ready'],result['avail'][2]['bankTrip']),(False,True))
        self.assertEqual((result['avail'][4]['ready'],result['avail'][4]['bankTrip']),(True,False))
        self.assertEqual((result['avail'][5]['worn'],result['avail'][5]['bankTrip']),(True,False))
        self.assertIn('Equipped · Head',result['gearBadges'][0])
        self.assertIn('Spare in bags · Bag 0, slot 6',result['gearBadges'][0])
        self.assertIn('Spare in bank · Container 7, slot 1',result['gearBadges'][0])
        self.assertNotIn('Equip now',result['gearBadges'][0])
        self.assertNotIn('Needs bank trip',result['gearBadges'][0])
        self.assertIn('Equip now · Bag 0, slot 4',result['gearBadges'][1])
        self.assertIn('Needs bank trip · Container 7, slot 2',result['gearBadges'][2])
        self.assertIn('Shared bank · check access',result['gearBadges'][3])
        self.assertIn('Equip now · Bag 1, slot 2',result['gearBadges'][4])
        self.assertIn('Also in bank · Container 7, slot 3',result['gearBadges'][4])
        self.assertIn('+1 more',result['gearBadges'][5])
        self.assertIn('Equipped bag 2',result['gearBadges'][6])
        self.assertIn('Spare in bank · Container 7, slot 4',result['gearBadges'][6])
        self.assertNotIn('Needs bank trip',result['gearBadges'][6])
        self.assertEqual(result['gearBadges'][7],'')
        self.assertIn('In bags · Bag 0, slot 4',result['nonGearBag'])
        self.assertNotIn('Equip now',result['nonGearBag'])
        self.assertIn('In bank · Container 7, slot 2',result['nonGearBank'])
        self.assertNotIn('Needs bank trip',result['nonGearBank'])
        self.assertEqual([s['text'] for s in result['statusFull']],[
            'Equipment · 1 equipped · 2026-12-16 09:00 UTC (3h old)',
            'Bags · 7 stacks · 2026-12-16 09:00 UTC (3h old)',
            'Character bank · 5 stacks · 2026-12-16 09:00 UTC (3h old)',
            'Account bank · 1 stack · 2026-12-16 09:00 UTC (3h old)',
        ])
        self.assertEqual([s['text'] for s in result['statusPartial']],[
            'Equipment · 0 equipped · 2026-12-16 09:00 UTC (3h old)',
            'Bags · 1 stack · 2026-12-16 09:00 UTC (3h old)',
            'Character bank · not captured in this save',
            'Account bank · not captured in this save',
        ])
        self.assertIn('(under 1h old)',result['statusUnderHour'][0]['text'])
        self.assertIn('(2d old)',result['statusDays'][0]['text'])
        self.assertEqual(result['statusFuture'][0]['text'],'Equipment · 0 equipped · 2026-12-16 15:00 UTC')
        self.assertEqual(result['statusBad'],['Equipment · 0 equipped · captured']*4)
        self.assertEqual(result['statusNullInv'],'Equipment · not captured in this save')
        self.assertIn('data-storage-age',result['line'])
        self.assertIn('Equip now · Bag 0, slot 4',result['gearHtml'])
        self.assertIn('In bank · Container 7, slot 5',result['gearHtml'])
        self.assertNotIn('Needs bank trip · Container 7, slot 5',result['gearHtml'])
        self.assertIn('<span class="tag mint">Equip now</span>',result['ownedHtml'])
        self.assertIn('<span class="tag gold">Needs bank trip</span>',result['ownedHtml'])
        self.assertIn('<span class="tag">Move equipped</span>',result['ownedHtml'])
        self.assertIn('Equip now · Bag 0, slot 5',result['trackedHtml'])
        self.assertIn('In bank · Container 7, slot 5',result['trackedHtml'])
        self.assertIn('In bank · Container 7, slot 2',result['trackedHtml'])
        self.assertNotIn('Needs bank trip',result['trackedHtml'])
        self.assertIn('data-storage-age',result['noBagsHtml'])
        self.assertIn('Bags · not captured in this save',result['noBagsHtml'])

    def test_unscored_effects_hide_weighted_gains_and_sim_pairs_baseline_length_worst(self):
        view=dict(
            target_level=22,weights={},catalogue_size=20,
            slots=[
                dict(slot=1,equipped=dict(item_id=10,name='Plain Cap',score=10,empty=False,effects_unscored=False),
                     eligible_count=2,choices=[
                         dict(item_id=11,name='Proc Hood',level=20,future=False,score=40,delta=30,stats={},
                              displaced=[1],sources=[],effects_unscored=True),
                         dict(item_id=12,name='Solid Hood',level=20,future=False,score=25,delta=15,stats={},
                              displaced=[1],sources=[],effects_unscored=False),
                     ]),
                dict(slot=16,equipped=dict(item_id=20,name='Plain Mace',score=12,empty=False,effects_unscored=False),
                     eligible_count=1,choices=[
                         dict(item_id=22,name='Two-Hand Staff',level=20,future=False,score=60,delta=38,stats={},
                              displaced=[16,17],sources=[],effects_unscored=False),
                     ]),
                dict(slot=17,equipped=dict(item_id=21,name='Set Off-Hand',score=10,empty=False,effects_unscored=True),
                     eligible_count=0,choices=[]),
                dict(slot=5,equipped=dict(item_id=30,name='Plain Vest',score=10,empty=False,effects_unscored=False),
                     eligible_count=1,choices=[
                         dict(item_id=31,name='Better Vest',level=20,future=False,score=30,delta=20,stats={},
                              displaced=[5],sources=[],effects_unscored=False),
                     ]),
            ],
            outfit=dict(status='planned',target_level=22,equipped_score=42,score=100,gain=58,exclusions=['Test.'],
                        slots=[
                            dict(slot=1,item_id=11,changed=True,gain=30),
                            dict(slot=5,item_id=31,changed=True,gain=20),
                        ]),
        )
        inv=dict(
            equipped=[dict(slot=1,id=10),dict(slot=5,id=30),dict(slot=16,id=20),dict(slot=17,id=21)],
            equippedStats={1:{},5:{},16:{},17:{}},
            bags=[],character_bank=[],account_bank=[],
        )
        result=js('outfit(','pinButtons',"""(()=>{
            Object.assign(globalThis,{
                esc:s=>String(s??'').replace(/[&<>\"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),
                fmt:n=>n==null?'—':Number(n.toFixed(2)).toLocaleString('en-GB'),
                signed:n=>n==null?'Unknown':(n>0?'+':'')+fmt(n),
                bar:(w,c)=>`<div class="bar" data-c="${c||''}" style="width:${w}"></div>`,
                tag:v=>`<span class="tag">${esc(v)}</span>`,
                btn:(l,a)=>`<button data-act="${a}">${esc(l)}</button>`,
                opts:(rows,cur)=>rows.map(([v,l])=>`<option value="${esc(v)}"${v===cur?' selected':''}>${esc(l)}</option>`).join(''),
                lookup:(k,l)=>`<button>${esc(l)}</button>`,
                src:()=>'Drop',mappedLead:()=>null,mappedSource:()=>'',targetButton:()=>'',pinButtons:()=>'',
                recipeActions:()=>'',ownedPanel:()=>'',controls:()=>'',nice:s=>s,armTargets:()=>[],
                names:{1:'Head',2:'Neck',3:'Shoulders',4:'Shirt',5:'Chest',6:'Waist',7:'Legs',8:'Feet',9:'Wrists',
                       10:'Hands',11:'Ring 1',12:'Ring 2',13:'Trinket 1',14:'Trinket 2',15:'Back',16:'Main hand',
                       17:'Off hand',18:'Ranged',19:'Tabard'},
                armSeal:'',p:{class_token:'SHAMAN'},L:22,preset:'caster',slot:0,method:'',query:'',
                armSlot:1,armPick:11,armGoal:'caster',book:{},inventory:d.inv,
                data:{views:{caster:{owned:{status:'ranked',gain:0},levels:{22:d.view}}},lab:{spells:[]}}
            });
            const outfitHtml=outfit(d.view);
            slot=0;
            const gearAll=gear(d.view);
            slot=16;
            const gearMainHandOnly=gear(d.view);
            armSlot=1;armPick=11;
            const armProc=armouryPanel();
            armSlot=16;armPick=22;
            const armDisplaced=armouryPanel();
            armSlot=5;armPick=31;
            const armClean=armouryPanel();
            const fSingle={multi:0,seconds:60,mix:[]};
            const fOneMix={multi:1,seconds:60,mix:[{seconds:60,count:3}]};
            const fMulti={multi:1,seconds:60,mix:[{seconds:12,count:1},{seconds:60,count:1},{seconds:180,count:1}]};
            const fChain={multi:2,seconds:60,mix:[{seconds:20,count:2},{seconds:60,count:1}]};
            const eq={dps:20,set:{items:[]},samples:[{dps:25},{dps:20},{dps:15}]};
            const own={dps:21,set:{items:[{id:50,name:'Bag Charm',slot:1,bag:0,index:1}]},samples:[{dps:25},{dps:21},{dps:16}]};
            const ownLong={dps:20.8,set:{items:[{id:51,name:'Long Charm',slot:1,bag:0,index:2}]},samples:[{dps:24},{dps:20.5},{dps:17}]};
            const cand={dps:22.5,set:{items:[{id:60,name:'Star Wand',slot:18}]},samples:[{dps:27},{dps:23},{dps:15.5}]};
            const tieCand={dps:21,set:{items:[{id:61,name:'Tie Wand',slot:18}]},samples:[{dps:26},{dps:20},{dps:15}]};
            const tinyCand={dps:20.001,set:{items:[]},samples:[{dps:25.001},{dps:20.002},{dps:15.003}]};
            const report={
                current:eq,rows:[cand,own,eq],pairCount:1,pairs:[{dps:23,set:{items:[{id:60,name:'Star Wand',slot:18},{id:61,name:'Tie Wand',slot:11}]},samples:[{dps:27.5},{dps:23.5},{dps:16.2}]}],
                targets:[{item:{id:60,name:'Star Wand',sources:[]},slot:18,winner:cand,delta:1.5}]
            };
            const owned={current:eq,rows:[own,eq],byTime:[own,own,ownLong]};
            Object.assign(globalThis,{comparedItem:x=>x.name,rewardDestination:()=>''});
            return {
                outfitHtml,gearAll,gearMainHandOnly,armProc,armDisplaced,armClean,
                spans:[fightSpanLabel(fSingle),fightSpanLabel(fOneMix),fightSpanLabel(fMulti),fightSpanLabel(fChain)],
                worstSingle:worstDurationDelta(cand,eq,fSingle),
                worstChain:worstDurationDelta(cand,eq,fChain),
                worstEq:worstDurationDelta(cand,eq,fMulti),
                worstOwned:worstDurationDelta(cand,own,fMulti,owned.byTime),
                worstTie:worstDurationDelta(tieCand,own,fMulti),
                metaSingle:compactGainMeta(cand,eq,'equipped',fSingle),
                metaMulti:compactGainMeta(cand,own,'best owned',fMulti,owned.byTime),
                metaEscape:compactGainMeta(tinyCand,eq,'<bad>',fMulti),
                boardHtml:upgradeBoard(report,owned,{observed:true,excluded:[]},fMulti)
            }
        })()""",dict(view=view,inv=inv),extra=[
            ('storageAvailability','ownedPanel'),('gear(','route('),
            ('armouryModel','refreshArmoury'),('difference','bagHandoff')
        ])
        self.assertIn('Gain hidden · effect unscored',result['outfitHtml'])
        self.assertNotIn('+58 pts',result['outfitHtml'])
        self.assertIn('<span class="tag">Effect unscored</span>',result['outfitHtml'])
        self.assertIn('<span class="tag">+20 pts</span>',result['outfitHtml'])
        self.assertIn('Gain hidden · effect unscored',result['gearAll'])
        self.assertNotIn('+30 pts',result['gearAll'])
        self.assertIn('+15 pts',result['gearAll'])
        self.assertIn('+20 pts',result['gearAll'])
        self.assertIn('Gain hidden · effect unscored',result['gearMainHandOnly'])
        self.assertIn('equipped effect or set excluded',result['gearMainHandOnly'])
        self.assertNotIn('+38 pts',result['gearMainHandOnly'])
        self.assertIn('Gain hidden · effect or set bonus unscored',result['armProc'])
        self.assertIn('Proc Hood · gain hidden (effect unscored)',result['armProc'])
        self.assertIn('Solid Hood · +15 pts',result['armProc'])
        self.assertNotIn('+30</b>',result['armProc'])
        self.assertNotIn('+38</b>',result['armProc'])
        self.assertIn('+20</b>',result['armProc'])
        self.assertIn('Gain hidden · effect or set bonus unscored',result['armDisplaced'])
        self.assertIn('Two-Hand Staff · gain hidden (effect unscored)',result['armDisplaced'])
        self.assertIn('+20 weighted points',result['armClean'])
        self.assertEqual(result['spans'],['60 s fight','3 × 60 s','12s / 60s / 180s','3 chained pulls (100 s combat)'])
        self.assertIsNone(result['worstSingle'])
        self.assertIsNone(result['worstChain'])
        self.assertEqual(result['worstEq']['seconds'],180)
        self.assertAlmostEqual(result['worstEq']['delta'],0.5)
        self.assertFalse(result['worstEq']['perDuration'])
        self.assertEqual(result['worstOwned']['seconds'],180)
        self.assertAlmostEqual(result['worstOwned']['delta'],-1.5)
        self.assertTrue(result['worstOwned']['perDuration'])
        self.assertEqual(result['worstTie']['seconds'],60)
        self.assertIn('vs equipped (20 DPS) · 60 s fight',result['metaSingle'])
        self.assertNotIn('worst',result['metaSingle'])
        self.assertIn('vs best owned (21 DPS) · 12s / 60s / 180s · worst -1.5 DPS at 180 s vs best owned there',result['metaMulti'])
        self.assertIn('vs &lt;bad&gt; (20 DPS)',result['metaEscape'])
        self.assertIn('worst +&lt;0.005 DPS at 12 s',result['metaEscape'])
        self.assertIn('data-gain-meta',result['boardHtml'])
        self.assertIn('worst -1.5 at 180 s',result['boardHtml'])
        self.assertIn('worst -0.8 at 180 s',result['boardHtml'])

    def test_today_outfit_owned_single_swaps_and_preview_quests_pawn_rules(self):
        # 1. Python owned_review propagates catalogue unscored flags for both equipped and alternative items.
        raw={
            ('equipment','0','5'):(dict(item_id=6473,required_level=18,equip_location='INVTYPE_CHEST',
                                        native_stats={'ITEM_MOD_AGILITY_SHORT':5}),1),
            ('bags','0','1'):(dict(item_id=4253,required_level=18,equip_location='INVTYPE_CHEST',
                                   native_stats={'ITEM_MOD_AGILITY_SHORT':12}),1),
            ('bags','0','2'):(dict(item_id=744,required_level=18,equip_location='INVTYPE_TRINKET',
                                   native_stats={'ITEM_MOD_INTELLECT_SHORT':9}),1),
        }
        swaps=[]
        views={goal:dict(owned=desk.level_gear.optimise(raw,22,weights,
                     direct_swaps=swaps if goal=='balanced' else None))
               for goal,weights in desk.finder.PRESETS.items()}
        rev=desk.owned_review(raw,views,swaps,unscored={6473,744})
        self.assertTrue(rev['plans']['balanced']['unscored'])
        self.assertTrue(rev['plans']['caster']['unscored'])
        self.assertTrue(all(s.get('unscored') for s in rev['swaps']))
        clean_rev=desk.owned_review(raw,views,swaps,unscored=set())
        self.assertNotIn('unscored',clean_rev['plans']['balanced'])

        # 2. JS checks for today(v), outfit(v) 2H+OH, ownedPanel, gear header, armouryPanel missing OH,
        #    singleSwaps, previewQuests, and exact-DPS tie in worstDurationDelta.
        view=dict(
            status='compared',target_level=22,weights={},catalogue_size=20,
            slots=[
                dict(slot=1,equipped=dict(item_id=10,name='Plain Cap',score=10,empty=False,effects_unscored=False),
                     eligible_count=2,choices=[
                         dict(item_id=11,name='Proc Hood',level=20,future=False,score=40,delta=30,stats={},
                              displaced=[1],sources=[dict(kind='drop')],effects_unscored=True),
                         dict(item_id=12,name='Solid Hood',level=20,future=False,score=25,delta=15,stats={},
                              displaced=[1],sources=[dict(kind='drop')],effects_unscored=False),
                     ]),
                dict(slot=16,equipped=dict(item_id=20,name='Plain Mace',score=12,empty=False,effects_unscored=False),
                     eligible_count=1,choices=[
                         dict(item_id=22,name='Two-Hand Staff',level=20,future=False,score=60,delta=38,stats={},
                              displaced=[16,17],sources=[dict(kind='drop')],effects_unscored=False),
                     ]),
                dict(slot=17,equipped=dict(item_id=21,name='Set Off-Hand',score=10,empty=False,effects_unscored=True),
                     eligible_count=0,choices=[]),
            ],
            outfit=dict(status='planned',target_level=22,equipped_score=32,score=70,gain=38,exclusions=['Test.'],
                        slots=[
                            dict(slot=16,item_id=22,changed=True,gain=48),
                            dict(slot=17,item_id=None,changed=True,gain=-10),
                        ]),
        )
        inv_missing_oh=dict(
            equipped=[dict(slot=1,id=10),dict(slot=16,id=20)],
            equippedStats={1:{},16:{}},
            bags=[],character_bank=[],account_bank=[],
        )
        result=js('today(','pinButtons',"""(()=>{
            Object.assign(globalThis,{
                esc:s=>String(s??'').replace(/[&<>\"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),
                fmt:n=>n==null?'—':Number(n.toFixed(2)).toLocaleString('en-GB'),
                signed:n=>n==null?'Unknown':(n>0?'+':'')+fmt(n),
                bar:(w,c)=>`<div class="bar" data-c="${c||''}" style="width:${w}"></div>`,
                tag:v=>`<span class="tag">${esc(v)}</span>`,
                btn:(l,a)=>`<button data-act="${a}">${esc(l)}</button>`,
                opts:(rows,cur)=>rows.map(([v,l])=>`<option value="${esc(v)}"${v===cur?' selected':''}>${esc(l)}</option>`).join(''),
                lookup:(k,l)=>`<button>${esc(l)}</button>`,
                src:()=>'Drop',mappedLead:()=>null,mappedSource:()=>'',targetButton:()=>'',pinButtons:()=>'',
                recipeActions:()=>'',controls:()=>'',nice:s=>s,armTargets:()=>[],
                ownedMatch:()=>({items:[{slot:5,id:4253}],manual:[]}),
                bagHandoff:(_r,_m,heading)=>`<div data-handoff>${esc(heading)}</div>`,
                quickOutfitCard:()=>'',questWatch:()=>'',craftOrderCount:()=>0,targetSummary:()=>'0/0',
                questSteps:()=>'',questPath:()=>({path:[]}),limitMessage:(_b,m)=>{_b.innerHTML=m},
                hills:'',compass:'',stops:[],done:new Set(),R:{status:'ok',ready_count:0},
                prof:{bag_capacity:{free_slots:4,total_slots:16}},p:{xp_to_level:100,class_token:'SHAMAN'},
                armSeal:'',trackedIds:[],armSkipped:new Map(),
                names:{1:'Head',2:'Neck',3:'Shoulders',4:'Shirt',5:'Chest',6:'Waist',7:'Legs',8:'Feet',9:'Wrists',
                       10:'Hands',11:'Ring 1',12:'Ring 2',13:'Trinket 1',14:'Trinket 2',15:'Back',16:'Main hand',
                       17:'Off hand',18:'Ranged',19:'Tabard'},
                L:22,preset:'caster',slot:0,method:'',query:'',ownedPick:'',armSlot:16,armPick:22,armGoal:'caster',
                book:{q99:{name:'Cave Trial',level:18},i900:{name:'Quest Staff'}},
                inventory:d.inv,
                data:{
                    captured_at:'2026-12-16T09:00:00Z',xp:null,talents:{points_spent:10,next_rank_options:[]},
                    quests:[],crafts:{recipes:[]},lab:{spells:[]},
                    views:{caster:{owned:{status:'ranked',baseline_score:10,gain:70,changes:[1],locked_slots:[]},levels:{22:d.view}}},
                    ownedReview:{
                        plans:{caster:{rows:[{slot:5,before:{id:6473},after:{id:4253,storage:'bags',container:0,slot:1}}],
                                       gains:{caster:70},stats:{ITEM_MOD_AGILITY_SHORT:7},unscored:true}},
                        carried:{caster:{rows:[{slot:5,before:{id:6473},after:{id:4253,storage:'bags',container:0,slot:1}}],
                                         gains:{caster:70},stats:{ITEM_MOD_AGILITY_SHORT:7},unscored:true}},
                        swaps:[{rows:[{slot:5,before:{id:6473},after:{id:4253,storage:'bags',container:0,slot:1}}],
                                gains:{caster:70},stats:{ITEM_MOD_AGILITY_SHORT:7},unscored:true}],
                        marks:null
                    }
                }
            });
            const todayHtml=today(d.view);
            const outfitHtml=outfit(d.view);
            const ownedHtml=ownedPanel();
            const gearHtml=gear(d.view);
            const armMissingOh=armouryPanel();
            const fMulti={multi:1,seconds:60,mix:[{seconds:12,count:1},{seconds:60,count:1},{seconds:180,count:1}]};
            const eq={dps:20,set:{items:[]},samples:[{dps:25},{dps:20},{dps:16}]};
            const bagA={dps:21,set:{items:[{id:50,name:'Bag A',slot:1,bag:0,index:1}]},samples:[{dps:26},{dps:21},{dps:16}]};
            const cand={dps:22,set:{items:[{id:900,name:'Quest Staff',slot:16}]},samples:[{dps:28},{dps:23},{dps:15.5}]};
            const worstTieDps=worstDurationDelta(cand,bagA,fMulti,[bagA,bagA,eq]);
            const tinyAlt={dps:20.002,set:{items:[{id:55,name:'Tiny Charm',slot:13,bag:0,index:2}]},samples:[{dps:25.002},{dps:20.002},{dps:15.5}]};
            globalThis.compareSpells=()=>({current:eq,rows:[tinyAlt,eq],skipped:0});
            const singleHtml=singleSwaps([{id:55,name:'Tiny Charm',slot:13,bag:0,index:2}],{},fMulti,{});
            const box={innerHTML:''};
            globalThis.runWide=(_b,_job,cb)=>cb(
                {current:eq,rows:[eq],byTime:[eq,eq,eq]},
                {current:eq,rows:[cand,eq],targets:[{item:{id:900,name:'Quest Staff',slot:16,quest:99,questLevel:20,level:18},slot:16,winner:cand,delta:2}]}
            );
            globalThis.wideSearch=()=>null;
            previewQuests(box,{questPreviews:[{slot:16,options:[{id:900,name:'Quest Staff',slot:16,quest:99,questLevel:20,level:18}]}],bags:{observed:false,options:[]}},[{name:'Lightning Bolt',rank:4}],fMulti,{});
            return {todayHtml,outfitHtml,ownedHtml,gearHtml,armMissingOh,worstTieDps,singleHtml,previewHtml:box.innerHTML}
        })()""",dict(view=view,inv=inv_missing_oh),extra=[
            ('storageAvailability','route('),('singleSwaps','rankAdvice'),
            ('difference','upgradeBoard'),('previewQuests','armResults'),
            ('armouryModel','refreshArmoury'),('quoteAge','formatQuoteDate')
        ])
        self.assertIn('Solid Hood',result['todayHtml'])
        self.assertIn('+15',result['todayHtml'])
        self.assertNotIn('Proc Hood',result['todayHtml'])
        self.assertNotIn('Two-Hand Staff',result['todayHtml'])
        self.assertIn('Gain hidden · effect unscored',result['outfitHtml'])
        self.assertNotIn('+48 pts',result['outfitHtml'])
        self.assertNotIn('-10 pts',result['outfitHtml'])
        self.assertNotIn('<h3 class="mint">Two-Hand Staff</h3>',result['outfitHtml'])
        self.assertIn('Weighted gains hidden',result['ownedHtml'])
        self.assertIn('gain hidden (effect unscored)',result['ownedHtml'])
        self.assertIn('stat preview (effect unscored)',result['ownedHtml'])
        self.assertNotIn('+70 pts',result['ownedHtml'])
        self.assertIn('Owned gain hidden · effect unscored',result['gearHtml'])
        self.assertNotIn('+70 owned points',result['gearHtml'])
        self.assertIn('Gain hidden · effect or set bonus unscored',result['armMissingOh'])
        self.assertNotIn('+38 weighted points',result['armMissingOh'])
        self.assertFalse(result['worstTieDps']['perDuration'])
        self.assertIn('(+&lt;0.005)',result['singleHtml'])
        self.assertIn('vs equipped (20 DPS) · 12s / 60s / 180s · worst -0.5 DPS at 180 s',result['singleHtml'])
        self.assertIn('worst -0.5 at 180 s',result['previewHtml'])
        self.assertIn('vs equipped (20 DPS) · 12s / 60s / 180s · worst -0.5 DPS at 180 s',result['previewHtml'])
        self.assertIn('Gain over equipped',result['previewHtml'])
        self.assertNotIn('vs best owned',result['previewHtml'])


class PlayerDeskTests(unittest.TestCase):
    def test_reference_change_invalidates_report(self):
        with patch('tools.forever_world.check_cache',side_effect=[True,ValueError(),True]), \
                patch.object(desk.companion_routes,'_areas',side_effect=[{}, {}, OSError()]), \
                patch.object(desk.companion_routes,'_dungeon_table',side_effect=['', OSError(), '']):
            states=[desk.reference_state(Path('addons')) for _ in range(3)]
            self.assertEqual([s[:6] for s in states],
                             [bytes([1,1,1,1,1,1]),bytes([1,1,1,0,1,0]),bytes([1,1,1,1,0,1])])
            self.assertTrue(all(len(s)==70 for s in states))
        with patch.object(desk,'_reference_digest',side_effect=[b'a'*32,b'b'*32,b'c'*32,b'b'*32,b'c'*32,b'd'*32]), \
                patch('tools.forever_world.check_cache',return_value=True), \
                patch.object(desk.companion_routes,'_areas',return_value={}), \
                patch.object(desk.companion_routes,'_dungeon_table',return_value=''):
            s1,s2,s3=(desk.reference_state(Path('addons')) for _ in range(3))
            self.assertNotEqual(s1,s2)
            self.assertNotEqual(s2,s3)

    def test_talent_references_invalidate_report(self):
        with patch('tools.forever_talent_identity.talent_map',side_effect=[OSError(),{}]), \
                patch('tools.talent_builds.rules',side_effect=[{},ValueError()]), \
                patch('tools.forever_world.check_cache',return_value=True):
            self.assertEqual(desk.reference_state(Path('addons'))[:3],bytes([1,1,0]))
            self.assertEqual(desk.reference_state(Path('addons'))[:3],bytes([1,0,1]))

    def test_payload_does_not_escape(self):
        import re
        page=desk.html(dict(title='</script><script>alert(1)</script>'))
        self.assertEqual(page.count('</script>'),1)
        self.assertNotIn('/*REPORT*/null',page)
        self.assertIn(r'\u003c/script>',page)
        self.assertIn("default-src 'none'",page)
        self.assertNotIn("script-src 'unsafe-inline'",page)
        match=re.search(r"script-src 'nonce-([A-Za-z0-9_-]{32})'",page)
        self.assertIsNotNone(match)
        self.assertIn(f'<script nonce="{match[1]}">',page)
        self.assertNotIn(match[1],desk.html(dict(title='other')))

    def test_malformed_template_fails(self):
        for bad in ('','<!doctype html></html>','<!doctype html>/*REPORT*/null','<!doctype html>/*REPORT*/null/*REPORT*/null</html>'):
            with patch.object(Path,'read_text',return_value=bad),self.assertRaises(ValueError):
                desk.html({})

    def test_temp_acl_before_write_and_cleanup(self):
        with patch.object(desk,'NamedTemporaryFile') as new,patch.object(desk,'OUTPUT',Path('missing.html')), \
                patch.object(desk.refresh_owned,'_private',side_effect=[None,ValueError()]), \
                patch.object(Path,'unlink') as unlink,patch.object(desk.os,'replace') as replace:
            handle=new.return_value.__enter__.return_value
            handle.name='synthetic.pending'
            with self.assertRaises(ValueError):desk.write('sensitive')
            handle.write.assert_not_called()
            replace.assert_not_called()
            unlink.assert_called_once()

    def test_write_flushes_and_fsyncs_before_replace(self):
        events=[]
        real_replace=desk.os.replace
        with TemporaryDirectory(dir=desk.ROOT) as temp:
            dest=Path(temp)/'out.json'
            with patch.object(desk.refresh_owned,'_private'), \
                    patch.object(desk.os,'fsync',side_effect=lambda fd: events.append(('fsync',fd))) as fsync, \
                    patch.object(desk.os,'replace',side_effect=lambda a,b: (events.append(('replace',str(b))),real_replace(a,b))):
                desk.write('{"ok":true}',dest)
            self.assertEqual(dest.read_text(encoding='utf8'),'{"ok":true}')
        fsync.assert_called_once()
        self.assertEqual([e[0] for e in events],['fsync','replace'])

    def test_main_holds_lock_over_sync_checks_private_and_writes_status(self):
        import json
        from contextlib import contextmanager
        with TemporaryDirectory(dir=desk.ROOT) as temp:
            out_dir=Path(temp)/'desk'
            out_dir.mkdir()
            db_dir=Path(temp)/'db'
            db_dir.mkdir()
            db=db_dir/'inv.sqlite'
            db.write_bytes(b'')
            snap_root=Path(temp)/'snaps'
            snap_root.mkdir()
            events=[]
            locked=[False]
            @contextmanager
            def fake_lock(path):
                locked[0]=True
                events.append(('lock',path))
                try:
                    yield
                finally:
                    locked[0]=False
                    events.append(('unlock',path))
            fake_source=Mock(database=db,root=snap_root)
            with patch.object(desk,'OUTPUT',out_dir/'Azeroth.html'), \
                    patch.object(desk,'CONFIG',Path(temp)/'cfg.json'), \
                    patch.object(desk,'read_json',return_value={}), \
                    patch.object(desk,'OwnedBuildSource',return_value=fake_source), \
                    patch.object(desk,'exclusive',side_effect=fake_lock), \
                    patch.object(desk.refresh_owned,'_private') as priv, \
                    patch.object(desk.refresh_owned,'_check_reader'), \
                    patch.object(desk.refresh_owned,'refresh') as sync_fn, \
                    patch.object(desk,'publish',side_effect=lambda s,sy: (events.append(('publish',locked[0])),dict(status='unchanged',snapshot_id='a'*64))[1]), \
                    patch('sys.argv',['player_desk.py']):
                desk.main()
            sync_fn.assert_not_called()
            checked=[c.args[0] for c in priv.call_args_list]
            self.assertIn(db,checked)
            self.assertIn(snap_root,checked)
            status=json.loads((out_dir/'status.json').read_text(encoding='utf8'))
            self.assertEqual((status['status'],status['error_code'],status['snapshot_id']),('unchanged',None,'a'*64))
            self.assertNotIn(temp,json.dumps(status))
            events.clear()
            with patch.object(desk,'OUTPUT',out_dir/'Azeroth.html'), \
                    patch.object(desk,'CONFIG',Path(temp)/'cfg.json'), \
                    patch.object(desk,'read_json',return_value={}), \
                    patch.object(desk,'OwnedBuildSource',return_value=fake_source), \
                    patch.object(desk,'exclusive',side_effect=fake_lock), \
                    patch.object(desk.refresh_owned,'_private'), \
                    patch.object(desk.refresh_owned,'_check_reader'), \
                    patch.object(desk.refresh_owned,'refresh',side_effect=lambda c: events.append(('sync',locked[0]))), \
                    patch.object(desk,'publish',side_effect=lambda s,sy: (events.append(('publish',locked[0])),dict(status='updated',snapshot_id='b'*64))[1]), \
                    patch('sys.argv',['player_desk.py','--sync']):
                desk.main()
            self.assertEqual([(e[0],e[1]) for e in events if e[0] in ('sync','publish')],[('sync',True),('publish',True)])
            status=json.loads((out_dir/'status.json').read_text(encoding='utf8'))
            self.assertEqual((status['status'],status['error_code'],status['snapshot_id']),('updated',None,'b'*64))
            with patch.object(desk,'OUTPUT',out_dir/'Azeroth.html'), \
                    patch.object(desk,'CONFIG',Path(temp)/'cfg.json'), \
                    patch.object(desk,'read_json',return_value={}), \
                    patch.object(desk,'OwnedBuildSource',return_value=fake_source), \
                    patch.object(desk,'exclusive',side_effect=fake_lock), \
                    patch.object(desk.refresh_owned,'_private'), \
                    patch.object(desk.refresh_owned,'_check_reader'), \
                    patch.object(desk,'publish',side_effect=ValueError(f'secret path {temp}')), \
                    patch('sys.argv',['player_desk.py']), \
                    self.assertRaises(ValueError):
                desk.main()
            status=json.loads((out_dir/'status.json').read_text(encoding='utf8'))
            self.assertEqual((status['status'],status['error_code'],status['snapshot_id']),('failed','publish_failed',None))
            self.assertNotIn(temp,json.dumps(status))
            self.assertNotIn('secret',json.dumps(status))

    def test_publish_strips_active_quests_and_cache_uses_reference_digests(self):
        snapshot=dict(character=dict(name='Pilot',realm='Home'),
                      client=dict(family='forever',variant='live',build='1',interface=16001),
                      captured_at='2026-01-01T00:00:00Z',
                      sections=dict(stats={'class':'MAGE','faction':'Alliance'},
                                    quests={'101':dict(title='Active',ready_for_turn_in=False,failed=False,objectives={})}))
        source=Mock(config={'account_key':'owner'},export=desk.ROOT/'a/b/c/d/e/f.lua')
        source.select.return_value=dict(snapshot_id='c'*64,snapshot=snapshot)
        digests={'catalogue.json':b'1'*32,'gear-rules.json':b'a'*32}
        def fake_split(raw,snap,now,*,resources=None,export_mark=None):
            if resources is not None:
                resources['completed']={101,202}
            return b'',[]
        with TemporaryDirectory(dir=desk.ROOT) as temp, \
                patch.object(desk,'OUTPUT',Path(temp)/'desk.html'), \
                patch.object(desk.refresh_owned,'_private'), \
                patch.object(desk,'build',side_effect=lambda *a,**k: dict(crafts=dict(recipes=[],components=[],offers={}),library=dict(records={}))) as build, \
                patch('tools.forever_world.check_cache',return_value=True), \
                patch.object(desk.companion_routes,'_areas',return_value={}), \
                patch.object(desk.companion_routes,'_dungeon_table',return_value=''), \
                patch('tools.forever_talent_identity.talent_map',return_value={}), \
                patch('tools.talent_builds.rules',return_value={}), \
                patch.object(desk,'_reference_digest',side_effect=lambda p: digests[p.name]), \
                patch.object(desk.atlas_materials,'reference',return_value=b''), \
                patch.object(desk.fight_meter,'read',return_value=b''), \
                patch.object(desk.spell_gear,'read_rewards',return_value=b''), \
                patch.object(desk.desk_crafts,'split_store',side_effect=fake_split), \
                patch('tools.desk_library.attach_history') as attach, \
                patch('builtins.print'):
            self.assertEqual(desk.publish(source,True)['status'],'updated')
            attach.assert_called_once()
            self.assertEqual(attach.call_args.args[1],{202})
            self.assertEqual(desk.publish(source,True)['status'],'unchanged')
            self.assertEqual(build.call_count,1)
            digests['catalogue.json']=b'2'*32
            self.assertEqual(desk.publish(source,True)['status'],'updated')
            self.assertEqual(build.call_count,2)
            digests['gear-rules.json']=b'b'*32
            self.assertEqual(desk.publish(source,True)['status'],'updated')
            self.assertEqual(build.call_count,3)

    def test_quest_history_counts_object_objectives_and_rejects_shared_lock_dir(self):
        snap=dict(character=dict(name='Pilot',realm='Home'),
                  client=dict(family='forever',variant='live',build='1',interface=16001),
                  captured_at='2026-01-01T00:00:00Z',
                  sections=dict(quests={'101':dict(title='Relics',ready_for_turn_in=False,failed=False,
                                                   objectives={'1':dict(kind='object',fulfilled=1,required=3,finished=False)})}))
        hist=desk.quest_history(snap,'scope',{})
        self.assertIn('101:object:3',hist['objectives'])
        raw={('equipment',None,'8'):(dict(item_id=10,native_stats={'ITEM_MOD_SPELL_DAMAGE_DONE_SHORT':5}),1),
             ('bags','0','1'):(dict(item_id=11,native_stats={'ITEM_MOD_SPELL_DAMAGE_DONE_SHORT':9}),1)}
        swaps=[[(8,('equipment',None,'8'),('bags','0','1'))]]
        rev=desk.owned_review(raw,{},swaps)
        self.assertAlmostEqual(rev['swaps'][0]['gains']['caster'],4*desk.finder.PRESETS['caster']['ITEM_MOD_SPELL_POWER_SHORT'])
        with TemporaryDirectory(dir=desk.ROOT) as temp:
            shared=Path(temp)/'shared'
            shared.mkdir()
            db=shared/'inv.sqlite'
            db.write_bytes(b'')
            fake_source=Mock(database=db,root=Path(temp)/'snaps')
            with patch.object(desk,'OUTPUT',shared/'Azeroth.html'), \
                    patch.object(desk,'CONFIG',Path(temp)/'cfg.json'), \
                    patch.object(desk,'read_json',return_value={}), \
                    patch.object(desk,'OwnedBuildSource',return_value=fake_source), \
                    patch.object(desk.refresh_owned,'_private'), \
                    patch.object(desk.refresh_owned,'_check_reader'), \
                    patch('sys.argv',['player_desk.py']), \
                    self.assertRaises(ValueError):
                desk.main()
            self.assertFalse((shared/'status.json').exists())
