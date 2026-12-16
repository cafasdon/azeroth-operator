import unittest
from pathlib import Path
from unittest.mock import patch

from tools import build_spell_auras, level_spells
from tests.test_level_spells import simulate

SOURCE = Path(__file__).resolve().parents[1]/'local-data/forever/reference.zip'


def effects(**selected):
    data = level_spells.aura_table()['groups']
    return {group:next(x for x in data[group] if x['id']==ident) for group,ident in selected.items()}


def snapshot(*ids):
    entries = {str(i):dict(spell_id=k) for i,k in enumerate(ids)}
    return dict(sections=dict(player_auras=dict(groups=dict(helpful=dict(entries=entries)))))


class AuraTests(unittest.TestCase):
    @unittest.skipUnless(SOURCE.is_file(),'pinned source unavailable')
    def test_reference(self):
        self.assertEqual(build_spell_auras.build(SOURCE),
                         level_spells.TABLE.with_name('spell-auras.json').read_bytes())

    def test_pin(self):
        with patch.object(Path,'read_bytes',return_value=b'{}'), self.assertRaises(ValueError):
            level_spells.aura_table()

    def test_detection(self):
        data=level_spells.aura_table()
        saved=snapshot(2645,99999999,24907,24907,440892,10060,19742,19850,5677)
        result=level_spells.aura_setup(saved,data)
        self.assertEqual(result['selected'],dict(moonkin=24907,spring=5677))
        self.assertEqual(len(result['seen']),8)
        self.assertEqual(result['seen'][0]['name'],'Ghost Wolf')
        self.assertIsNone(result['seen'][-1]['name'])
        self.assertTrue(level_spells.aura_setup(snapshot(),data)['captured'])
        self.assertFalse(level_spells.aura_setup(dict(sections={}),data)['captured'])

    def test_mana_ticks(self):
        # First 2s tick is wasted at full mana. Then +4 at 4s, +12 at 5s.
        buffs=effects(wisdom=19742,spring=5677)
        result=simulate([915],mana=104,seconds=7.5,effects=buffs)
        self.assertEqual([e['time'] for e in result['events']],[0,5000])
        self.assertEqual(result['mana'],4)
        self.assertEqual(simulate([915],mana=104,seconds=7.49,effects=buffs)['total'],74)
        self.assertEqual(simulate([915],mana=59,seconds=60,effects=buffs)['total'],0)

    def test_normalised_mana(self):
        buffs=effects(wisdom=19742,spring=5677)
        # 4.4 per second. At 6.1 s only 15.84 mana recovered after first cast.
        r=simulate([915],mana=104,seconds=7.5,effects=buffs,manaTiming=1)
        self.assertEqual(r['total'],74)
        r=simulate([915],mana=104,seconds=8.7,effects=buffs,manaTiming=1)
        self.assertEqual([x['time'] for x in r['events']],[0,6200])
        self.assertEqual(r['total'],148)

    def test_schools_and_target(self):
        result=simulate([915],seconds=2.5,effects=effects(school=7844,moonkin=24907,curse=440892))
        self.assertAlmostEqual(result['total'],74*1.015*1.04)
        result=simulate([915],seconds=2.5,effects=effects(school=1250972,elixir=11390))
        self.assertAlmostEqual(result['total'],74+60*.714,places=5)

    def test_infusion_window(self):
        result=simulate([915],seconds=17.5,infusionStart=2.5,effects=effects(infusion=10060))
        self.assertEqual([x['boosted'] for x in result['events']],[True]*6+[False])
        self.assertAlmostEqual(result['total'],74*(6*1.2+1))
        burn=simulate([133],seconds=5,mana=30,effects=effects(infusion=10060))
        self.assertAlmostEqual(burn['total'],(18.8+1)*1.2,places=5)

    def test_independent_tick_windows(self):
        buff=effects(infusion=10060)
        burn=simulate([133],seconds=6,mana=30,distance=20,effects=buff,infusionStart=2)
        self.assertAlmostEqual(burn['total'],20,places=5)
        self.assertFalse(burn['events'][0]['boosted'])
        self.assertEqual(burn['events'][0]['boostedTicks'],1)
        shock=simulate([8052],seconds=21,mana=95,effects=buff,talent={'Call of Flame':3})
        self.assertAlmostEqual(shock['total'],1.15*(55*1.2+12*(4*1.2+3)))
        self.assertEqual(shock['events'][0]['boostedTicks'],4)

    def test_world_buffs_never_auto_selected_and_model_when_enabled(self):
        data=level_spells.aura_table()
        wb=data['world_buffs']
        self.assertEqual(set(wb),{'slipkik','sayge','dragonslayer','warchief','zandalar','songflower','fengus','moldar'})
        saved=snapshot(22820,23768,355363,15366)
        setup=level_spells.aura_setup(saved,data)
        self.assertEqual(setup['selected'],{})
        self.assertEqual(setup['observed_world_buffs'],['dragonslayer','sayge','slipkik','songflower'])
        self.assertTrue(all(x['name'] and not x['selected'] for x in setup['seen']))
        base=simulate([915],seconds=2.5,crit=0,miss=0)
        sayge=dict(wb['sayge'],worldBuff=True)
        boosted=simulate([915],seconds=2.5,crit=0,miss=0,effects=dict(wb_sayge=sayge))
        self.assertAlmostEqual(boosted['total'],base['total']*1.10,places=5)
        warchief=dict(wb['warchief'],worldBuff=True)
        no_regen=simulate([915],mana=104,seconds=13.5)
        regen=simulate([915],mana=104,seconds=13.5,effects=dict(wb_warchief=warchief))
        self.assertEqual((len(no_regen['events']),len(regen['events'])),(1,2))
