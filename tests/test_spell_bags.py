import unittest
from tools import spell_gear, level_spells
from tools.owned_build_optimizer import locations
from tests.test_desk_models import js


def item(**changes):
    copy = dict(item_id=4320, required_level=20, equip_location='INVTYPE_FEET', count=1,
                native_stats={'ITEM_MOD_INTELLECT_SHORT': 4, 'ITEM_MOD_SPELL_POWER_SHORT': 3})
    copy.update(changes)
    return copy


class GearScopeTests(unittest.TestCase):
    def scope(self,locked=(),skip=()):
        def placement(slot,index):
            return dict(id=42,slot=slot,bag=0,index=index)
        groups=[dict(slot=slot,options=[dict(slot=slot,id=i) for i in (42,43)]) for slot in (11,12)]
        lab=dict(bags=dict(options=[placement(s,i) for i in (1,2) for s in (11,12)],observed=True),
                 gear=groups,armoury=groups,jewellery=groups,crafted=groups,rewards=dict(groups=groups))
        return js('gearScope','scopeLabel',"""(()=>{
          const narrowed=gearScope(d.lab,new Set(d.locked),new Set(d.skip));
          const restored=gearScope(d.lab,new Set(),new Set());
          return [narrowed,restored]
        })()""",dict(lab=lab,locked=locked,skip=skip))

    def test_slot_locks_apply_to_saved_rewards_crafts_and_catalogue(self):
        scoped,restored=self.scope([12],['0/1'])
        self.assertEqual(scoped['bags']['options'],[dict(id=42,slot=11,bag=0,index=2)])
        for key in ('gear','crafted','jewellery','armoury'):
            self.assertEqual(scoped[key],[dict(slot=11,options=[dict(slot=11,id=43)])])
        self.assertEqual([x['id'] for x in scoped['rewards']['groups'][0]['options']],[42,43])
        self.assertEqual(len(scoped['rewards']['groups']),1)
        self.assertEqual(len(restored['bags']['options']),4)
        self.assertEqual(len(restored['gear']),2)
        self.assertEqual(len(restored['gear'][0]['options']),2)

    def test_skip_both_placements_and_lock_all(self):
        scoped,_=self.scope(skip=['0/1','0/2'])
        self.assertFalse(scoped['bags']['options'])
        self.assertTrue(scoped['bags']['observed'])
        self.assertEqual([x['id'] for g in scoped['jewellery'] for x in g['options']],[43,43])
        locked,_=self.scope([11,12])
        self.assertFalse(locked['bags']['options'])
        self.assertFalse(locked['rewards']['groups'])
        self.assertFalse(locked['crafted'])

    def test_search_bound_counts_keep_option_and_large_totals(self):
        result=js('gearScope','scopeLabel',"""(()=>{
          const options=Array.from({length:14},(_,slot)=>Array.from({length:20},()=>({slot}))).flat();
          return [[],options.slice(0,21),options].map(a=>bagSearchBound(a).toString())
        })()""",{})
        self.assertEqual(result,['1','42',str(21**14)])

    def test_large_bag_search_recovers_after_lock(self):
        result=js('castSequence','spellTalents',"""(()=>{
          const items=[1,2,3,5,6].flatMap((slot,i)=>Array.from({length:7},(_,n)=>({
            slot,bag:i,index:n+1,id:i*7+n+1,power:(n+1)*8**i,mana:0,mp5:0,intellect:0
          })));
          const all=combinations(poolGroups(items,[]));
          const limited=combinations(poolGroups(items.filter(x=>x.slot!==6),[]));
          return [all,limited.length,limited.every(set=>set.items.every(x=>x.slot!==6))]
        })()""",{})
        self.assertEqual(result,[None,4096,True])


class BagSimulation(unittest.TestCase):
    def setUp(self):
        self.sections = dict(stats={'level':22, 'class':'SHAMAN', 'faction':'Alliance'},
                             equipment={'8':dict(item_id=3057, native_stats={'ITEM_MOD_INTELLECT_SHORT':1})},
                             bags={'0':{'7':item()}})

    def report(self):
        snapshot = dict(sections=self.sections)
        return spell_gear.bag_choices(snapshot, locations(snapshot)[0])

    def test_observed_values_instead_of_base_variant(self):
        self.assertEqual(self.report()['options'], [
            dict(id=4320, name='Spidersilk Boots', bag=0, index=7, slot=8, mana=45, power=3, mp5=0, intellect=3)])
        del self.sections['equipment']['8']['native_stats']
        self.assertFalse(self.report()['options'])
        self.sections['equipment'].clear()
        self.assertEqual(self.report()['options'][0]['mana'],60)

    def test_missing_and_exclusions(self):
        self.sections['bags']['0'] = {
            '1':item(required_level=23), '2':item(count=2), '3':item(item_id=9999999),
            '4':item(equip_location='INVTYPE_HEAD'), '5':item(item_id=6459),
            '6':item(guid='shared'), '7':item(guid='shared'),
            '9':item(item_id=4294967295),
            '8':item(native_stats={'ITEM_MOD_INTELLECT_SHORT':1}),
        }
        result=self.report()
        self.assertFalse(result['options'])
        self.assertEqual(len(result['excluded']),9)
        self.assertNotIn('shared',str(result))
        del self.sections['bags']
        self.assertFalse(self.report()['observed'])

    def test_conflicting_worn_baseline(self):
        worn=self.sections['equipment']['8']
        worn['equip_location']='INVTYPE_HEAD'
        self.assertFalse(self.report()['options'])
        worn.update(equip_location='INVTYPE_FEET',guid='dup')
        self.sections['equipment']['10']=dict(item_id=4253,guid='dup')
        self.assertFalse(self.report()['options'])

    def test_batches_and_two_copies(self):
        self.sections['bags']['0'].update({str(i):item(item_id=3000000+i) for i in range(20,33)})
        self.sections['bags']['1']={'1':item()}
        result=self.report()
        self.assertEqual(len(result['excluded']),13)
        self.assertEqual(len(result['options']),2)
        groups=js('poolGroups','bestPriority','poolGroups(d,[{slot:8,options:[{id:4320},{id:8}]}])',result['options'])
        self.assertEqual([[i['id'] for i in g] for g in groups],[[4320,4320,8]])

    def test_ring_uses_both_saved_baselines_without_reusing_a_copy(self):
        self.sections['equipment']['11']=item(item_id=1076,equip_location='INVTYPE_FINGER',
                                             native_stats={'ITEM_MOD_INTELLECT_SHORT':1})
        self.sections['bags']['0']={'1':item(item_id=1156,equip_location='INVTYPE_FINGER')}
        options=self.report()['options']
        self.assertEqual([(x['slot'],x['mana']) for x in options],[(11,45),(12,60)])
        result=js('castSequence','spellTalents','combinations(poolGroups(d,[]))',options)
        self.assertEqual(len(result),3)
        self.assertTrue(all(len(x['items'])<=1 for x in result))
        self.sections['equipment']['12']=self.sections['bags']['0']['1']
        self.assertFalse(self.report()['options'])

    def test_carried_ring_is_not_a_farm_target_even_on_zero_delta(self):
        self.sections['equipment']['11']=item(item_id=1076,equip_location='INVTYPE_FINGER')
        self.sections['bags']['0']={'1':item(item_id=1156,equip_location='INVTYPE_FINGER')}
        options=self.report()['options']
        self.assertEqual([(x['slot'],x['mana'],x['power']) for x in options],[(11,0,0),(12,60,3)])
        result=js('castSequence','spellTalents',"""(()=>{
          const t=talentEffects({},{}),f={mana:60,seconds:10,power:0,mp5:0};
          const target={...d[0],mana:60,bag:null,sources:[]};
          const bags=[d[1]],owned=compareSpells([],f,t,poolGroups(bags,[]));
          return oneUpgrade([],f,t,bags,[{slot:11,options:[target]}],owned,true).targets
        })()""",options)
        self.assertEqual(result,[])

    def test_trinket_activation_without_stat_gain(self):
        self.sections['stats']['level']=60
        self.sections['bags']['0']={'1':item(item_id=18820,equip_location='INVTYPE_TRINKET',native_stats={})}
        snap=dict(sections=self.sections)
        _,uses=spell_gear.jewellery(snap,None)
        self.assertFalse(self.report()['options'])
        options=spell_gear.bag_choices(snap,locations(snap)[0],uses)['options']
        self.assertEqual([x['slot'] for x in options],[13,14])
        self.assertTrue(all(x['power']==0 for x in options))

    def test_review_codes_only_identified_bag_copies(self):
        snap=dict(character=dict(name='Example',realm='Offline'),
                  client=dict(family='forever',variant='live',interface=16001,build='70000'),
                  sections=self.sections)
        options=self.report()['options']
        self.assertIsNone(spell_gear.review_marks(snap,options))
        self.sections['equipment']['8'].update(guid='private-old',link='item:3057')
        self.assertFalse(spell_gear.review_marks(snap,options)['copies'])
        self.sections['bags']['0']['7'].update(guid='private-new',link='item:4320')
        marks=spell_gear.review_marks(snap,options)
        for text in ('private','item:', 'Example','Offline'):
            self.assertNotIn(text,str(marks))
        def code(items):
            return js('reviewCodes','swapOrder','reviewCodes(d.marks,d.items)',dict(marks=marks,items=items))
        self.assertRegex(code(options),r'^AZ1-[0-9a-f]{16}$')
        self.assertFalse(code(options+options))
        self.assertFalse(code([dict(options[0],bag=None)]))
        self.sections['bags']['0']['8']=item(guid='second')
        self.assertFalse(spell_gear.review_marks(snap,options)['copies'])
        del self.sections['bags']['0']['8']
        self.sections['equipment']['8']['item_id']=4320
        self.assertFalse(spell_gear.review_marks(snap,options)['copies'])
        snap['client']['interface']=16002
        self.assertIsNone(spell_gear.review_marks(snap,options))

    def test_priority_search_matches_exhaustive_reference(self):
        from itertools import permutations
        ids=[403,915,8052,8045]
        self.sections['spellbook']=dict(entries={str(i):dict(spell_id=i) for i in ids})
        spells=level_spells.profile(dict(sections=self.sections))['spells']
        orders=[[s for s in p] for n in range(1,4) for p in permutations(spells,n)
                if len({s['name'] for s in p})==n]
        payload=dict(spells=spells,orders=orders,row=dict(mana=95,power=0,mp5=0),
                     f=dict(seconds=12,distance=0,buff=0,vulnerability=0,crit=0,miss=0),
                     t=dict(discount=0,reverb=0,knowledge=0,damage=0))
        result=js('castSequence','spellTalents',
                  '[bestPriority(d.spells,d.row,d.f,d.t),Math.max(...d.orders.map(p=>castSequence(p,{...d.f,...d.row},d.t).dps))]',
                  payload)
        self.assertEqual(result[0]['count'],len(orders))
        self.assertEqual(result[0]['dps'],result[1])
        self.assertGreater(result[1],0)
