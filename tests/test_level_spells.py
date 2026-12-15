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


class SpellTests(unittest.TestCase):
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
