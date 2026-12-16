"""Independent examples for the spell modifier and one-point comparison paths."""
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import level_spells, build_spell_talents
from tests.test_desk_models import js
from tests.test_level_spells import save, simulate

SOURCE = Path(__file__).resolve().parents[1]/'local-data/forever/reference.zip'


def spell(cls, key, ranks):
    payload=dict(s=level_spells.reference()[cls][key],ranks=ranks,rules=level_spells.modifiers()[cls])
    return js('talentEffects','spellTalents','modifiedSpell(d.s,talentEffects(d.ranks,d.rules))',payload)


class SpellTalents(unittest.TestCase):
    @unittest.skipUnless(SOURCE.is_file(),'local pinned source unavailable')
    def test_pinned_curve_and_mask_regeneration(self):
        self.assertEqual(build_spell_talents.build(SOURCE),
                         level_spells.TABLE.with_name('spell-talents.json').read_bytes())

    def test_search_through_prerequisite_and_manual_prefix(self):
        def node(i, name, prev=None):
            return dict(definition_id=i, name=name, row=0, rank=0, max_rank=1, prerequisite=prev)

        tree=dict(nodes=[node(1,'Small'),node(2,'Unlock'),node(3,'Large',1)])
        def search(prefix, depth, spent=0):
            return js('talentState','talents', """(()=>{
              const {result,search}=talentSearch(d.t,d.prefix,d.depth,{Small:1,Large:1},
                r=>(r.Small||0)+10*(r.Large||0));
              for(const _ of search){}
              return result
            })()""", dict(t=dict(points_spent=spent,trees=[tree]),prefix=prefix,depth=depth))

        self.assertEqual(search([],1)['best']['steps'],[1])
        result=search([],2)
        self.assertEqual(result['best']['steps'],[2,3])
        self.assertEqual(result['count'],4)  # Two first points and two distinct pairs
        self.assertFalse(result['best']['history'][0]['supported'])
        self.assertEqual(search([2],1)['best']['steps'],[2,3])
        self.assertEqual(search([],5,50)['best']['steps'],[1])
        self.assertIsNone(search([1],1)['best'])
        self.assertIsNone(search([],5,51)['best'])

    def test_outfit_path_respects_cost_and_recalculates_intellect_mana(self):
        nodes=[dict(name=name,rank=0,max_rank=1,row=0,definition_id=i)
               for i,name in enumerate(['Ancestral Knowledge','Concussion'],1)]
        spell=next(s for s in level_spells.profile(save(915))['spells'] if s['id']==915)
        base=dict(mana=0,power=0,mp5=0,intellect=0,items=[],count=1)
        sets=[base,dict(base,mana=75,intellect=5,items=[dict(id=1,slot=5)]),
              dict(base,power=1000,mana=75,intellect=5,items=[dict(id=1,slot=5),dict(id=2,slot=1)])]
        data=dict(tree=dict(trees=[dict(nodes=nodes)],points_spent=0),
                  rules=level_spells.modifiers()['shaman'],sets=sets,spells=[spell],
                  fight=dict(mana=44,power=0,mp5=0,seconds=10,distance=0,buff=0,vulnerability=0,crit=0,miss=0))
        result=js('castSequence','spellTalents',"""(()=>{
          const job=outfitTalentSearch(d.tree,[],2,d.rules,d.sets,1,d.spells,d.fight);
          for(const _ of job.search){}
          return job.result
        })()""",data,extra=[('talentState','talents')])
        self.assertEqual(result['best']['steps'],[1,2])
        self.assertEqual(result['base'],simulate([915],mana=119)['dps'])
        self.assertEqual(result['best']['dps'],simulate([915],mana=120.5,talent={'Concussion':1})['dps'])
        for step in result['best']['history']:
            self.assertTrue(step['supported'])
            self.assertEqual(step['items'],sets[1]['items'])

    def test_talent_can_unlock_an_item_limit_with_no_initial_gain(self):
        nodes=[dict(name=name,rank=0,max_rank=1,row=0,definition_id=i)
               for i,name in enumerate(['Ancestral Knowledge','Concussion'],1)]
        spell=next(s for s in level_spells.profile(save(915))['spells'] if s['id']==915)
        base=dict(mana=0,power=0,mp5=0,intellect=0,items=[],count=1)
        # Both outfits initially pay for one cast. Only the new piece gets
        # a second cast with the bonus on four additional intellect.
        sets=[base,dict(base,mana=59,intellect=4,items=[dict(id=1,slot=5)])]
        data=dict(tree=dict(trees=[dict(nodes=nodes)],points_spent=0),
                  rules=level_spells.modifiers()['shaman'],sets=sets,spells=[spell],
                  fight=dict(mana=60,power=0,mp5=0,seconds=10,distance=0,buff=0,vulnerability=0,crit=0,miss=0))
        result=js('castSequence','spellTalents',"""(()=>{
          function run(n,all){
            const job=outfitTalentSearch(d.tree,[],1,d.rules,d.sets,n,d.spells,d.fight,all);
            for(const _ of job.search){}
            return job.state
          }
          return [run(0,true),run(0,false),run(1,false)]
        })()""",data,extra=[('talentState','talents')])
        combined,bags,full=result
        self.assertEqual(combined['limits'],bags['limits']+full['limits'])
        self.assertEqual(combined['checked'],full['checked'])
        zero,one=combined['limits']
        self.assertEqual(zero['base'],one['base'])
        self.assertEqual(zero['best']['steps'],[2])
        self.assertEqual(one['best']['steps'],[1])
        self.assertEqual(one['best']['dps'],simulate([915],mana=120.2)['dps'])

    def test_reference_rejects_changed_bytes(self):
        with patch.object(Path,'read_bytes',return_value=b'{}'), self.assertRaises(ValueError):
            level_spells.modifiers()

    def test_shaman_cost_stacking_and_critical_bonus(self):
        ranks={'Shamanistic Focus':1,'Convection':5,'Elemental Alacrity':2}
        self.assertAlmostEqual(spell('shaman','8052',ranks)['cost'],95*.55*.90)
        bolt=spell('shaman','915',ranks)
        self.assertEqual((bolt['cost'],bolt['cast']),(54,2170))
        self.assertEqual(simulate([8052],crit=100,seconds=5,talent={'Elemental Fury':5})['total'],134)
        result=simulate([8052],seconds=19,talent={'Call of Flame':3})
        self.assertEqual(len(result['events']),1)
        self.assertAlmostEqual(result['total'],(55+6*12)*1.15)

    def test_mage_cooldown_range_and_crit(self):
        fire=spell('mage','2136',{'Improved Fire Blast':2,'Flame Throwing':1,
                                 'Critical Mass':2,'Incineration':3})
        self.assertEqual((fire['shared'],fire['range'],fire['mod']['crit']),(6000,38,10))
        frost=spell('mage','116',{'Improved Frostbolt':5,'Frost Channeling':2,'Arctic Reach':2})
        self.assertEqual((frost['cast'],frost['cost'],frost['range']),(1000,22.5,36))

    def test_exact_mana_after_two_reductions(self):
        ranks={'Improved Wrath':2,'Moonglow':3,'Genesis':3}
        snapshot={'sections':{'stats':{'level':60,'class':'DRUID'},
                              'spellbook':{'entries':{'1':{'spell_id':9912}}}}}
        payload=dict(spells=level_spells.profile(snapshot)['spells'], ranks=ranks,
                     rules=level_spells.modifiers()['druid'],
                     f=dict(seconds=2,distance=0,mana=72,mp5=0,power=0,buff=0,crit=0,miss=0,vulnerability=0))
        result=js('castSequence','spellTalents','castSequence(d.spells,d.f,talentEffects(d.ranks,d.rules))',payload)
        self.assertEqual((result['total'],result['mana']),(97,0))

    def test_global_bonuses(self):
        self.assertEqual(spell('mage','116',{'Arcane Instability':3})['mod']['crit'],3)
        self.assertEqual(spell('druid','5176',{"Nature's Reach":2})['mod']['hit'],4)

    def test_other_classes(self):
        wrath=spell('druid','5176',{'Improved Wrath':5,'Moonglow':2})
        self.assertEqual(wrath['cast'],1000)
        self.assertAlmostEqual(wrath['cost'],4.15)
        pain=spell('priest','589',{'Improved Shadow Word: Pain':2,'Shadow Focus':3})
        self.assertEqual((pain['duration'],pain['mod']['hit']),(24000,3))
        dot=spell('warlock','172',{'Improved Corruption':5,'Shadow Mastery':5})
        self.assertEqual(dot['cast'],0)
        self.assertAlmostEqual(dot['mod']['periodic'],1.21)

    def test_reallocation_preserves_rows_and_prerequisites(self):
        def node(name,row,rank,pre=None):
            return dict(name=name,row=row,rank=rank,prerequisite=pre,max_rank=5)
        nodes=[node('Required',0,5),node('Dependent',1,1,0),node('Target',0,0)]
        def options(free):
            return js('talentEffects','spellTalents','talentAlternatives(d.trees,d.free,{Target:[]})',
                      dict(trees=[dict(nodes=nodes)],free=free))
        self.assertEqual([x.get('from') for x in options(0)],['Dependent'])
        self.assertEqual([x.get('from') for x in options(1)],[None])
        nodes[1]['prerequisite']=None
        nodes[2]['row']=1
        self.assertEqual([x.get('from') for x in options(0)],['Dependent'])
        nodes[2]['row']=2
        self.assertEqual(options(0),[])

    def test_all_six_class_intellect_and_mana_talents_scale_generically(self):
        mods = level_spells.modifiers()
        for cls, name, kind, expected in [
            ('mage', 'Arcane Mind', 'intellectPct', [2, 4, 6, 8, 10]),
            ('druid', 'Heart of the Wild', 'intellectPct', [2, 4, 6, 8, 10]),
            ('priest', 'Mental Strength', 'intellectPct', [2, 4, 6, 8, 10]),
            ('paladin', 'Divine Intellect', 'intellectPct', [2, 4, 6, 8, 10]),
            ('shaman', 'Ancestral Knowledge', 'intellectPct', [2, 4, 6, 8, 10]),
            ('warlock', 'Fel Vitality', 'manaPct', [5, 10, 15]),
        ]:
            with self.subTest(cls=cls, name=name):
                entry = mods[cls][name]
                self.assertEqual(entry, [dict(kind=kind, ranks=expected, spells=[])])
        spells = level_spells.profile(save(915))['spells']
        result = js('castSequence', 'spellTalents', """(()=>{
          const mageEff = talentEffects({'Arcane Mind': 5}, d.mods.mage);
          const lockEff = talentEffects({'Fel Vitality': 3}, d.mods.warlock);
          const f = {mana: 1000, seconds: 10, distance: 0, power: 0, buff: 0, vulnerability: 0, crit: 0, miss: 0, mp5: 0};
          const pos = [{mana: 150, intellect: 10, power: 0, mp5: 0, items: [{id: 1, slot: 1}], count: 1}];
          const neg = [{mana: -150, intellect: -10, power: 0, mp5: 0, items: [{id: 2, slot: 1}], count: 1}];
          return {
            mageIntPct: mageEff.intellectPct,
            lockManaPct: lockEff.manaPct,
            magePos: scoreSets(d.spells, {...f, savedIntellectPct: 0}, mageEff, pos, new Map()).rows[0].mana,
            mageNeg: scoreSets(d.spells, {...f, savedIntellectPct: 10}, mageEff, neg, new Map()).rows[0].mana,
            lockPos: scoreSets(d.spells, {...f, savedManaPct: 15}, lockEff, pos, new Map()).rows[0].mana,
            lockTrial: scoreSets(d.spells, {...f, savedManaPct: 0}, lockEff, pos, new Map()).rows[0].mana,
          };
        })()""", dict(spells=spells, mods=mods))
        self.assertEqual(result['mageIntPct'], 10)
        self.assertEqual(result['lockManaPct'], 15)
        self.assertAlmostEqual(result['magePos'], 1165.0)
        self.assertAlmostEqual(result['mageNeg'], 835.0)
        self.assertAlmostEqual(result['lockPos'], 1172.5)
        self.assertAlmostEqual(result['lockTrial'], 1322.5)
