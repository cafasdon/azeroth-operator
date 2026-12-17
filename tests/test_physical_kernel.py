"""Tests for physical_combat_v2 kernel, tank/healer presets & metrics, and meter physical replay."""
from copy import deepcopy
import json
from pathlib import Path
import time
import unittest
from unittest.mock import patch

from tools import fight_meter as fm, level_gear, physical_kernel as pk, upgrade_finder as u

CATALOGUE = Path(__file__).resolve().parents[1] / 'local-data/forever/catalogue.json'


class AttackTableAndArmorTests(unittest.TestCase):
    def test_armor_mitigation_classic_formula_and_cap(self):
        self.assertEqual(pk.armor_mitigation(0, 60), 0.0)
        # 400 + 85*60 = 5500 -> exact 50% mitigation at 5500 armor.
        self.assertAlmostEqual(pk.armor_mitigation(5500, 60), 0.5)
        self.assertAlmostEqual(pk.armor_mitigation(5500, 60, armor_penetration=5500), 0.0)
        self.assertAlmostEqual(pk.armor_mitigation(25000, 1), 0.75)
        for bad in [(-1, 60, 0), (1000, 0, 0), (1000, 61, 0), (1000, 60, -1), (float('nan'), 60, 0)]:
            with self.assertRaises(ValueError):
                pk.armor_mitigation(*bad)

    def test_white_one_roll_table_glancing_by_level_delta_and_crit_cap(self):
        t0 = pk.white_attack_table(60, 60, hit_percent=0, crit_percent=20, in_front=False)
        t1 = pk.white_attack_table(60, 61, hit_percent=0, crit_percent=20, in_front=False)
        t2 = pk.white_attack_table(60, 62, hit_percent=0, crit_percent=20, in_front=False)
        t3 = pk.white_attack_table(60, 63, hit_percent=0, crit_percent=20, in_front=False)
        tm = pk.white_attack_table(60, 57, hit_percent=0, crit_percent=20, in_front=False)
        self.assertAlmostEqual(tm['glancing'], 0.0)
        self.assertAlmostEqual(t0['glancing'], 0.10)
        self.assertAlmostEqual(t1['glancing'], 0.20)
        self.assertAlmostEqual(t2['glancing'], 0.30)
        self.assertAlmostEqual(t3['glancing'], 0.40)
        self.assertAlmostEqual(t0['glance_avg'], 0.95)
        self.assertAlmostEqual(t3['glance_avg'], 0.65)
        # +5 weapon skill vs +3 boss reduces glancing penalty from 35% to 15%.
        t3_ws = pk.white_attack_table(60, 63, hit_percent=0, crit_percent=20, in_front=False, weapon_skill_bonus=5)
        self.assertAlmostEqual(t3_ws['glance_avg'], 0.85)
        # Dual-wield adds +19% white miss penalty and enforces Classic 1-roll crit cap.
        dw = pk.white_attack_table(60, 63, hit_percent=0, crit_percent=60, dual_wield=True, in_front=False)
        self.assertAlmostEqual(dw['miss'], 0.27)
        self.assertAlmostEqual(dw['crit_cap'], 1.0 - 0.27 - 0.065 - 0.40)
        self.assertAlmostEqual(dw['crit'], dw['crit_cap'])
        self.assertAlmostEqual(dw['hit'], 0.0)
        # Frontal positioning adds parry; rear positioning has 0 parry.
        front = pk.white_attack_table(60, 63, in_front=True)
        self.assertAlmostEqual(front['parry'], 0.14)
        self.assertEqual(t3['parry'], 0.0)
        for tbl in (t0, t1, t2, t3, tm, dw, front):
            self.assertAlmostEqual(tbl['miss'] + tbl['dodge'] + tbl['parry'] + tbl['glancing'] + tbl['crit'] + tbl['hit'], 1.0)

    def test_yellow_two_roll_table_has_no_dw_penalty_or_glancing(self):
        y = pk.yellow_attack_table(60, 63, hit_percent=0, crit_percent=30, in_front=False)
        self.assertAlmostEqual(y['miss'], 0.08)
        self.assertAlmostEqual(y['dodge'], 0.065)
        self.assertAlmostEqual(y['parry'], 0.0)
        self.assertAlmostEqual(y['land'], 0.855)
        self.assertAlmostEqual(y['crit_on_land'], 0.27)  # 30% - 3% boss crit suppression
        self.assertAlmostEqual(y['effective_crit'], y['land'] * y['crit_on_land'])
        self.assertAlmostEqual(y['effective_hit'], y['land'] * (1.0 - y['crit_on_land']))
        yr = pk.yellow_attack_table(60, 63, hit_percent=5, crit_percent=20, in_front=True, is_ranged=True)
        self.assertEqual((yr['dodge'], yr['parry']), (0.0, 0.0))
        self.assertAlmostEqual(yr['miss'], 0.03)


class GearRulesAndProficiencyTests(unittest.TestCase):
    def test_dual_wield_gated_by_gear_rules(self):
        for cls in ('warrior', 'rogue', 'hunter'):
            self.assertTrue(pk.can_dual_wield(cls), cls)
        for cls in ('paladin', 'shaman', 'druid'):
            self.assertFalse(pk.can_dual_wield(cls), cls)
        one_h = dict(speed=2.4, low=40, high=80, weapon_type='mace', hand_type=2)
        for cls in ('paladin', 'shaman', 'druid'):
            with self.assertRaises(ValueError):
                pk.simulate_combat([dict(id=1, main_hand=one_h, off_hand=one_h)],
                                   {'duration_seconds': 30, 'trials': 8, 'seed': 1, 'class': cls, 'level': 40})
        # Two-hand MH + OH rejected even for Warrior.
        two_h = dict(speed=3.5, low=120, high=180, weapon_type='axe', hand_type=4)
        with self.assertRaises(ValueError):
            pk.simulate_combat([dict(id=1, main_hand=two_h, off_hand=one_h)],
                               {'duration_seconds': 30, 'trials': 8, 'seed': 1, 'class': 'warrior', 'level': 40})

    def test_weapon_proficiency_and_rules_digest_enforced(self):
        # Rogue cannot equip 2H sword; Druid cannot equip sword; Paladin cannot equip dagger; Hunter cannot equip wand.
        bad_cases = [
            ('rogue', dict(id=1, main_hand=dict(speed=3.4, low=80, high=120, weapon_type='sword', hand_type=4))),
            ('druid', dict(id=1, main_hand=dict(speed=2.4, low=40, high=80, weapon_type='sword', hand_type=2))),
            ('paladin', dict(id=1, main_hand=dict(speed=1.8, low=30, high=60, weapon_type='dagger', hand_type=2))),
            ('hunter', dict(id=1, ranged=dict(speed=1.8, low=30, high=60, ranged_weapon_type='wand'))),
            ('warrior', dict(id=1, main_hand=dict(speed=2.5, low=40, high=80, weapon_type='dagger', hand_type=4))),
        ]
        for cls, loadout in bad_cases:
            with self.assertRaises(ValueError, msg=cls):
                pk.simulate_combat([loadout], {'duration_seconds': 20, 'trials': 4, 'seed': 7, 'class': cls, 'level': 40})
        # Rogue cannot equip hand_type=4 even when weapon_type is omitted.
        with self.assertRaises(ValueError):
            pk.simulate_combat(
                [dict(id=1, main_hand=dict(speed=3.5, low=150, high=220, hand_type=4))],
                {'duration_seconds': 20, 'trials': 4, 'seed': 7, 'class': 'rogue', 'level': 60},
            )
        with patch.object(Path, 'read_bytes', return_value=b'{}'), self.assertRaises(ValueError):
            pk.load_gear_rules()


class PhysicalKernelSimulationTests(unittest.TestCase):
    def test_crn_determinism_pairing_and_no_mutation(self):
        scen = {'duration_seconds': 60, 'trials': 64, 'seed': 99, 'class': 'WARRIOR', 'spec': 'fury',
                'level': 60, 'target_level': 63, 'target_armor': 3731, 'in_front': False}
        mh1 = dict(speed=2.6, low=90, high=168, weapon_type='sword', hand_type=2)
        mh2 = dict(speed=2.6, low=115, high=214, weapon_type='sword', hand_type=2)
        oh = dict(speed=1.8, low=55, high=102, weapon_type='dagger', hand_type=2)
        loads = [
            dict(id=1, name='Base', main_hand=mh1, off_hand=oh, attack_power=900, hit_percent=6, crit_percent=22),
            dict(id=2, name='Upgrade', main_hand=mh2, off_hand=oh, attack_power=900, hit_percent=6, crit_percent=22),
            dict(id=3, name='Twin', main_hand=mh1, off_hand=oh, attack_power=900, hit_percent=6, crit_percent=22),
        ]
        snap = deepcopy((loads, scen))
        out1 = pk.simulate_combat(loads, scen)
        out2 = pk.simulate_combat(loads, scen)
        self.assertEqual((loads, scen), snap)
        self.assertEqual(out1, out2)
        self.assertEqual(out1['model'], 'physical_combat_v2')
        self.assertFalse(out1['game_execution'])
        self.assertFalse(out1['simulation_model_verified'])
        base, upg, twin = out1['results']
        self.assertEqual((twin['delta_dps'], twin['paired_standard_error']), (0.0, 0.0))
        self.assertGreater(upg['delta_dps'], 0.0)
        self.assertTrue(base['dual_wield'])
        self.assertGreater(base['breakdown']['white_oh_dps'], 0.0)
        self.assertGreater(base['breakdown']['ability_dps'], 0.0)
        self.assertGreater(base['breakdown']['glancing_hits'], 0.0)
        # Reordering alternatives preserves exact stats for the same alternative.
        self.assertEqual(upg, pk.simulate_combat([loads[0], loads[1]], scen)['results'][1])
        # Different seed shifts stochastic estimate.
        other = pk.simulate_combat(loads[:2], scen | {'seed': 100})['results'][0]
        self.assertNotEqual(base['mean_dps'], other['mean_dps'])
        # Single trial edge case succeeds with zero SE/stdev.
        one = pk.simulate_combat([loads[0]], scen | {'trials': 1})['results'][0]
        self.assertEqual((one['dps_stdev'], one['paired_standard_error']), (0.0, 0.0))

    def test_warrior_arms_vs_low_level_and_execute(self):
        scen = {'duration_seconds': 60, 'trials': 64, 'seed': 12, 'class': 'warrior', 'spec': 'arms',
                'level': 60, 'target_level': 60, 'target_armor': 3000, 'starting_rage': 25}
        axe = dict(speed=3.5, low=180, high=270, weapon_type='axe', hand_type=4)
        res = pk.simulate_combat([dict(id=1, main_hand=axe, attack_power=850, crit_percent=20)], scen)['results'][0]
        self.assertFalse(res['dual_wield'])
        self.assertEqual(res['breakdown']['white_oh_dps'], 0.0)
        self.assertGreater(res['breakdown']['ability_casts'], 5.0)
        self.assertGreater(res['breakdown']['ability_dps'], 0.0)
        # Pre-Execute Mortal Strike must fire even when starting_rage=0 and execute_phase_percent=0.
        scen_zero = {'duration_seconds': 60, 'trials': 32, 'seed': 12, 'class': 'warrior', 'spec': 'arms',
                     'level': 60, 'target_level': 60, 'target_armor': 3000, 'starting_rage': 0, 'execute_phase_percent': 0}
        res_zero = pk.simulate_combat([dict(id=1, main_hand=axe, attack_power=850, crit_percent=20)], scen_zero)['results'][0]
        # With 3.5s axe over 60s (18 swings max), >18 total swings+casts proves MS fired off-swing!
        self.assertGreater(res_zero['breakdown']['white_swings'] + res_zero['breakdown']['ability_casts'], 20.0)
        # Execute must not be dropped when t < exec_start < next_cd and rage >= 30.
        slow = dict(speed=9.0, low=100, high=100, weapon_type='axe', hand_type=4)
        base_ex = {'duration_seconds': 6, 'trials': 4, 'seed': 1, 'class': 'warrior', 'spec': 'arms',
                   'level': 60, 'target_level': 60, 'target_armor': 0, 'execute_phase_percent': 50, 'in_front': False}
        r59 = pk.simulate_combat([dict(id=1, main_hand=slow, hit_percent=100, crit_percent=0)], base_ex | {'starting_rage': 59})['results'][0]
        r60 = pk.simulate_combat([dict(id=1, main_hand=slow, hit_percent=100, crit_percent=0)], base_ex | {'starting_rage': 60})['results'][0]
        self.assertGreaterEqual(r60['mean_dps'], r59['mean_dps'])
        self.assertEqual(r60['breakdown']['ability_casts'], 2.0)

    def test_rogue_energy_sinister_strike_eviscerate_and_slice_and_dice(self):
        mh = dict(speed=2.6, low=70, high=130, weapon_type='sword', hand_type=2)
        oh = dict(speed=1.7, low=40, high=75, weapon_type='sword', hand_type=2)
        base = dict(id=1, main_hand=mh, off_hand=oh, attack_power=700, hit_percent=6, crit_percent=22)
        lvl60 = pk.simulate_combat([base], {'duration_seconds': 60, 'trials': 64, 'seed': 21, 'class': 'rogue', 'level': 60, 'in_front': False})['results'][0]
        lvl5 = pk.simulate_combat([base], {'duration_seconds': 60, 'trials': 64, 'seed': 21, 'class': 'rogue', 'level': 5, 'in_front': False})['results'][0]
        # Slice and Dice (+30% speed at level >= 10) produces significantly more white swings over 60s.
        self.assertGreater(lvl60['breakdown']['white_swings'], lvl5['breakdown']['white_swings'] * 1.15)
        self.assertGreater(lvl60['breakdown']['ability_dps'], 0.0)

    def test_hunter_ranged_ammo_dps_and_quiver_haste(self):
        bow = dict(speed=2.9, low=80, high=150, ranged_weapon_type='bow')
        scen = {'duration_seconds': 60, 'trials': 64, 'seed': 33, 'class': 'hunter', 'level': 60, 'target_armor': 3000}
        loads = [
            dict(id=1, ranged=bow, ranged_attack_power=800, ammo_dps=0, quiver_haste_percent=0, crit_percent=20, mana=3000, mp5=20),
            dict(id=2, ranged=bow, ranged_attack_power=800, ammo_dps=17.5, quiver_haste_percent=0, crit_percent=20, mana=3000, mp5=20),
            dict(id=3, ranged=bow, ranged_attack_power=800, ammo_dps=17.5, quiver_haste_percent=15, crit_percent=20, mana=3000, mp5=20),
        ]
        r0, r1, r2 = pk.simulate_combat(loads, scen)['results']
        self.assertGreater(r0['breakdown']['ranged_dps'], 0.0)
        self.assertEqual((r0['breakdown']['glancing_hits'], r0['breakdown']['dodge_parry_count']), (0.0, 0.0))
        self.assertGreater(r1['mean_dps'], r0['mean_dps'])
        self.assertGreater(r2['mean_dps'], r1['mean_dps'])
        self.assertGreater(r2['breakdown']['white_swings'], r1['breakdown']['white_swings'])
        # Melee Hunter fallback works when no ranged weapon is supplied.
        melee_h = pk.simulate_combat(
            [dict(id=4, main_hand=dict(speed=2.8, low=60, high=100, weapon_type='axe', hand_type=2), attack_power=400)],
            {'duration_seconds': 30, 'trials': 16, 'seed': 33, 'class': 'hunter', 'level': 35},
        )['results'][0]
        self.assertGreater(melee_h['breakdown']['white_mh_dps'], 0.0)
        self.assertGreater(melee_h['breakdown']['ability_dps'], 0.0)

    def test_feral_druid_paw_ignores_weapon_swing_damage_and_scales_with_fap(self):
        weak_mace = dict(speed=2.0, low=5, high=10, weapon_type='mace', hand_type=4)
        huge_mace = dict(speed=3.8, low=300, high=500, weapon_type='mace', hand_type=4)
        scen_cat = {'duration_seconds': 60, 'trials': 64, 'seed': 44, 'class': 'druid', 'spec': 'feral_cat', 'level': 60, 'in_front': False}
        c1, c2, c3 = pk.simulate_combat([
            dict(id=1, main_hand=weak_mace, attack_power=700, feral_attack_power=100, crit_percent=25),
            dict(id=2, main_hand=huge_mace, attack_power=700, feral_attack_power=100, crit_percent=25),
            dict(id=3, main_hand=weak_mace, attack_power=700, feral_attack_power=350, crit_percent=25),
        ], scen_cat)['results']
        self.assertEqual((c2['delta_dps'], c2['paired_standard_error']), (0.0, 0.0))
        self.assertGreater(c3['delta_dps'], 0.0)
        # Level 25 Cat (before Ferocious Bite at 32) continues casting Claw.
        c25 = pk.simulate_combat([dict(id=1, attack_power=220, crit_percent=12)], scen_cat | {'level': 25, 'target_level': 25})['results'][0]
        self.assertGreater(c25['breakdown']['ability_casts'], 10.0)
        # Bear Form also ignores weapon swing damage and casts Maul.
        scen_bear = {'duration_seconds': 45, 'trials': 32, 'seed': 44, 'class': 'druid', 'spec': 'feral_bear', 'level': 40}
        b1, b2 = pk.simulate_combat([
            dict(id=1, main_hand=weak_mace, attack_power=400, feral_attack_power=50),
            dict(id=2, main_hand=huge_mace, attack_power=400, feral_attack_power=50),
        ], scen_bear)['results']
        self.assertEqual((b2['delta_dps'], b2['paired_standard_error']), (0.0, 0.0))
        self.assertGreater(b1['breakdown']['ability_casts'], 0.0)

    def test_paladin_and_enhancement_shaman_rotations(self):
        two_h = dict(speed=3.5, low=120, high=180, weapon_type='mace', hand_type=4)
        pal = pk.simulate_combat(
            [dict(id=1, main_hand=two_h, attack_power=550, crit_percent=15, mana=2000, mp5=15)],
            {'duration_seconds': 60, 'trials': 32, 'seed': 55, 'class': 'paladin', 'level': 45},
        )['results'][0]
        self.assertGreater(pal['breakdown']['white_mh_dps'], 0.0)
        self.assertGreater(pal['breakdown']['ability_dps'], 0.0)
        sha = pk.simulate_combat(
            [dict(id=1, main_hand=two_h, attack_power=600, crit_percent=16, mana=2200, mp5=15)],
            {'duration_seconds': 60, 'trials': 32, 'seed': 55, 'class': 'shaman', 'level': 50},
        )['results'][0]
        self.assertGreater(sha['breakdown']['white_mh_dps'], 0.0)
        self.assertGreater(sha['breakdown']['ability_dps'], 0.0)
        self.assertLessEqual(sha['breakdown']['glancing_hits'], sha['breakdown']['white_swings'] + 1e-9)

        # Low mana_pool (< spell cost) with high mp5 must not spin-truncate the fight or blow latency.
        for cls, low_mana in (('paladin', 115.0), ('shaman', 175.0)):
            t0 = time.perf_counter()
            out = pk.simulate_combat(
                [dict(id=1, main_hand=two_h, attack_power=600, crit_percent=15, mana=low_mana, mp5=500)],
                {'duration_seconds': 60, 'trials': 64, 'seed': 55, 'class': cls, 'level': 60},
            )['results'][0]
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            self.assertGreaterEqual(out['breakdown']['white_swings'], 16.0, cls)
            self.assertLess(elapsed_ms, 50.0, f'{cls} low-mana took {elapsed_ms:.1f}ms')

    def test_crn_stays_synchronized_on_hit_comparisons(self):
        bow = dict(speed=2.9, low=80, high=150, ranged_weapon_type='bow')
        scen = {'duration_seconds': 60, 'trials': 64, 'seed': 77, 'class': 'hunter', 'level': 60, 'target_level': 63, 'target_armor': 3000}
        loads = [
            dict(id=1, ranged=bow, ranged_attack_power=800, hit_percent=0, crit_percent=20, mana=3000, mp5=20),
            dict(id=2, ranged=bow, ranged_attack_power=800, hit_percent=2, crit_percent=20, mana=3000, mp5=20),
        ]
        r0, r1 = pk.simulate_combat(loads, scen)['results']
        self.assertGreater(r1['delta_dps'], 0.0)
        # Fixed 3-draw CRN keeps paired SE dramatically below unpaired stdev / sqrt(64).
        unpaired_se = r0['dps_stdev'] / 8.0
        self.assertLess(r1['paired_standard_error'], unpaired_se)

    def test_strict_input_validation(self):
        base_s = {'duration_seconds': 30, 'trials': 8, 'seed': 1, 'class': 'warrior', 'level': 40}
        base_l = dict(id=1, main_hand=dict(speed=2.6, low=50, high=90))
        for bad_s in [
            dict(base_s, duration_seconds=0), dict(base_s, duration_seconds=301), dict(base_s, duration_seconds=True),
            dict(base_s, trials=0), dict(base_s, trials=513), dict(base_s, trials=False),
            dict(base_s, seed=-1), dict(base_s, seed=True), dict(base_s, seed=2**31),
            dict(base_s, level=0), dict(base_s, level=61), dict(base_s, **{'class': 'mage'}),
            dict(base_s, spec='frost'), dict(base_s, target_armor=1000, mitigation_percent=10),
            dict(base_s, in_front=1), dict(base_s, extra=1),
        ]:
            with self.assertRaises(ValueError, msg=bad_s):
                pk.simulate_combat([base_l], bad_s)
        for bad_loads in [[], [base_l] * 14, 'not-a-list', [dict(base_l, attack_power=float('nan'))],
                          [dict(base_l, hit_percent=-1)], [dict(base_l, extra=1)], [dict(id=1)]]:
            with self.assertRaises(ValueError):
                pk.simulate_combat(bad_loads, base_s)

    def test_bounded_runtime_under_50ms(self):
        scen = {'duration_seconds': 60, 'trials': 64, 'seed': 42, 'class': 'warrior', 'spec': 'fury',
                'level': 60, 'target_level': 63, 'target_armor': 3731, 'in_front': False}
        loads = [
            dict(id=1, main_hand=dict(speed=2.6, low=90, high=168, weapon_type='sword', hand_type=2),
                 off_hand=dict(speed=1.8, low=55, high=102, weapon_type='dagger', hand_type=2),
                 attack_power=900, hit_percent=6, crit_percent=22),
            dict(id=2, main_hand=dict(speed=2.6, low=115, high=214, weapon_type='sword', hand_type=2),
                 off_hand=dict(speed=1.8, low=70, high=130, weapon_type='dagger', hand_type=2),
                 attack_power=960, hit_percent=6, crit_percent=24),
        ]
        pk.load_gear_rules()
        t0 = time.perf_counter()
        pk.simulate_combat(loads, scen)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        self.assertLess(elapsed_ms, 50.0, f'Expected <= 50ms, took {elapsed_ms:.2f}ms')


class TankAndHealerPresetAndMetricTests(unittest.TestCase):
    def test_existing_four_presets_untouched_and_new_presets_valid(self):
        self.assertEqual(u.PRESETS['balanced'], level_gear.DEFAULT)
        self.assertEqual(u.PRESETS['melee'], {'ITEM_MOD_STRENGTH_SHORT': 10, 'ITEM_MOD_AGILITY_SHORT': 8,
                                              'ITEM_MOD_STAMINA_SHORT': 3, 'ITEM_MOD_ATTACK_POWER_SHORT': 5, u.DPS: 55})
        self.assertEqual(u.PRESETS['caster'], {'ITEM_MOD_SPELL_POWER_SHORT': 18, 'ITEM_MOD_MANA_REGENERATION_SHORT': 15,
                                               'ITEM_MOD_INTELLECT_SHORT': 10, 'ITEM_MOD_SPIRIT_SHORT': 6,
                                               'ITEM_MOD_STAMINA_SHORT': 3})
        self.assertEqual(u.PRESETS['survival'], {'ITEM_MOD_STAMINA_SHORT': 15, 'ITEM_MOD_HEALTH_SHORT': 1,
                                                 'RESISTANCE0_NAME': 1})
        self.assertIn('tank', u.PRESETS)
        self.assertIn('healer', u.PRESETS)
        self.assertIn('tank', u.options_schema()['properties']['preset']['enum'])
        self.assertIn('healer', u.options_schema()['properties']['preset']['enum'])
        # Both presets pass level_gear.optimise strict validation.
        raw = {('equipment', None, '1'): (dict(item_id=1, equip_location='INVTYPE_HEAD', native_stats={}), 1)}
        for preset in ('tank', 'healer'):
            self.assertIn(level_gear.optimise(raw, 60, u.PRESETS[preset])['status'], ('ranked', 'no_matching_stats'))

    def test_tank_and_healer_presets_rank_catalogue_items(self):
        rules = dict(
            classes={'1': dict(armor=[4, 3, 2, 1], weapons={'7': False}, ranged=[]),
                     '5': dict(armor=[1], weapons={}, ranged=[])},
            slots={'5': [4], '11': [10, 11]},
            hand_slots={'3': [15]},
        )
        data = dict(npcs=[], zones=[], items=[
            dict(id=10, name='Tank Ring', reqLvl=55, quality=3, type=11,
                 scalingOptions={'0': dict(ilvl=60, stats={'2': 12, '22': 8, '25': 12, '28': 110})}),
            dict(id=11, name='Plain Ring', reqLvl=55, quality=2, type=11,
                 scalingOptions={'0': dict(ilvl=60, stats={'2': 6})}),
            dict(id=20, name='Healer Robe', reqLvl=55, quality=3, type=5, armorType=1,
                 scalingOptions={'0': dict(ilvl=60, stats={'4': 45, '5': 15, '31': 8, '3': 12, '13': 10, '18': 14})}),
            dict(id=21, name='Basic Robe', reqLvl=55, quality=2, type=5, armorType=1,
                 scalingOptions={'0': dict(ilvl=60, stats={'3': 10})}),
        ])
        war = dict(sections=dict(stats={'class': 'WARRIOR', 'level': 60, 'faction': 'Alliance'}, equipment={}))
        pri = dict(sections=dict(stats={'class': 'PRIEST', 'level': 60, 'faction': 'Alliance'}, equipment={}))
        with patch.object(u, 'load', return_value=(data, rules)):
            tv = u.find(war, CATALOGUE, dict(slot=11, per_slot=2), u.PRESETS['tank'])
            hv = u.find(pri, CATALOGUE, dict(slot=5, per_slot=2), u.PRESETS['healer'])
        self.assertEqual(tv['status'], 'compared')
        self.assertEqual([c['item_id'] for c in tv['slots'][0]['choices']], [10, 11])
        self.assertEqual(tv['slots'][0]['choices'][0]['stats']['RESISTANCE0_NAME'], 110)
        self.assertEqual(hv['status'], 'compared')
        self.assertEqual([c['item_id'] for c in hv['slots'][0]['choices']], [20, 21])
        self.assertEqual(hv['slots'][0]['choices'][0]['stats']['ITEM_MOD_SPELL_HEALING_DONE_SHORT'], 45)

        # Healer preset must NOT double-count Stat 4 + Stat 5 on dual-stat +Spell Damage & Healing items.
        heal_items = dict(npcs=[], zones=[], items=[
            dict(id=30, name='Dedicated Heal Robe', reqLvl=55, quality=3, type=5, armorType=1,
                 scalingOptions={'0': dict(ilvl=60, stats={'4': 48, '5': 16})}),
            dict(id=31, name='Hybrid DPS Robe', reqLvl=55, quality=3, type=5, armorType=1,
                 scalingOptions={'0': dict(ilvl=60, stats={'4': 40, '5': 40})}),
        ])
        with patch.object(u, 'load', return_value=(heal_items, rules)):
            h_rank = u.find(pri, CATALOGUE, dict(slot=5, per_slot=2), u.PRESETS['healer'])
        self.assertEqual([c['item_id'] for c in h_rank['slots'][0]['choices']], [30, 31])
        self.assertEqual(h_rank['slots'][0]['choices'][0]['score'], 48 * 20)
        self.assertEqual(h_rank['slots'][0]['choices'][1]['score'], 40 * 20)
        # Parity with level_gear.score_stats for SP-only equipped and spell-crit items.
        self.assertEqual(float(level_gear.score_stats({'ITEM_MOD_SPELL_POWER_SHORT': 60}, u.PRESETS['healer'])), 60 * 20)
        self.assertEqual(float(level_gear.score_stats({'ITEM_MOD_SPELL_CRIT_RATING_SHORT': 14}, u.PRESETS['healer'])), 14 * 10)

    def test_tank_and_healer_metrics_helpers(self):
        t0 = u.tank_metrics({}, 60)
        t1 = u.tank_metrics({
            'ITEM_MOD_STAMINA_SHORT': 200, 'RESISTANCE0_NAME': 5500,
            'ITEM_MOD_DEFENSE_SKILL_RATING_SHORT': 50, 'ITEM_MOD_DODGE_RATING_SHORT': 24,
            'ITEM_MOD_PARRY_RATING_SHORT': 30, 'ITEM_MOD_BLOCK_RATING_SHORT': 20,
            'ITEM_MOD_BLOCK_VALUE_SHORT': 100, 'ITEM_MOD_STRENGTH_SHORT': 80, 'ITEM_MOD_HIT_RATING_SHORT': 30,
        }, 60)
        self.assertEqual(set(t0), {'effective_health', 'mitigation_pct', 'avoidance_pct', 'tps_index', 'assumptions'})
        self.assertAlmostEqual(t1['mitigation_pct'], 50.0)
        self.assertGreater(t1['effective_health'], t0['effective_health'])
        self.assertGreater(t1['avoidance_pct'], t0['avoidance_pct'])
        self.assertGreater(t1['tps_index'], t0['tps_index'])
        self.assertEqual(u.tank_metrics({'armor': 500000, 'dodge': 5000}, 60)['mitigation_pct'], 75.0)
        self.assertEqual(u.tank_metrics({'armor': 500000, 'dodge': 5000}, 60)['avoidance_pct'], 102.4)

        h0 = u.healer_metrics({}, 60)
        h1 = u.healer_metrics({
            'ITEM_MOD_SPELL_HEALING_DONE_SHORT': 400, 'ITEM_MOD_SPELL_POWER_SHORT': 150,
            'ITEM_MOD_MANA_REGENERATION_SHORT': 45, 'ITEM_MOD_INTELLECT_SHORT': 220,
            'ITEM_MOD_SPIRIT_SHORT': 180, 'ITEM_MOD_CRIT_RATING_SHORT': 56,
        }, 60)
        self.assertEqual(set(h0), {'effective_hps_index', 'mana_pool', 'mp5_effective', 'seconds_to_oom_index', 'assumptions'})
        self.assertGreater(h1['effective_hps_index'], h0['effective_hps_index'])
        self.assertGreater(h1['mana_pool'], h0['mana_pool'])
        self.assertGreater(h1['mp5_effective'], h0['mp5_effective'])
        self.assertGreater(h1['seconds_to_oom_index'], h0['seconds_to_oom_index'])
        # Equal healing & spell power does not double-count.
        eq_both = u.healer_metrics({'ITEM_MOD_SPELL_HEALING_DONE_SHORT': 100, 'ITEM_MOD_SPELL_POWER_SHORT': 100}, 60)
        eq_one = u.healer_metrics({'ITEM_MOD_SPELL_HEALING_DONE_SHORT': 100}, 60)
        self.assertEqual(eq_both['effective_hps_index'], eq_one['effective_hps_index'])
        # Huge MP5 caps seconds_to_oom_index cleanly at 3600.0 (never inf).
        self.assertEqual(u.healer_metrics({'mp5': 10000}, 60)['seconds_to_oom_index'], 3600.0)
        for fn in (u.tank_metrics, u.healer_metrics):
            for bad in [(None, 60), ({}, 0), ({}, 61), ({}, True), ({'stamina': -1}, 60),
                        ({'stamina': True}, 60), ({'stamina': float('nan')}, 60)]:
                with self.assertRaises(ValueError):
                    fn(*bad)


class FightMeterPhysicalReplayTests(unittest.TestCase):
    def setUp(self):
        self.snap = dict(
            character=dict(name='Tanky', realm='Here'),
            client=dict(family='forever', variant='live', build='70938', interface=16001),
            sections=dict(stats={'class': 'WARRIOR', 'race': 'Human', 'level': 40},
                          equipment={'16': dict(item_id=11, guid='abc', link='item:11')}),
        )
        self.row = dict(
            duration_ms=10000, first_ms=100, finished=1000, targets=1,
            swings=10, critical=2, glancing=3, missed=2,
            swing_damage=500, offhand_damage=200, ability_damage=300,
            periodic_damage=0, ranged_damage=0, spells={'78': 300}, start=dict(ap=400),
        )

    def _encode(self, fights):
        payload = dict(profile=fm.expected(self.snap), fights=fights)
        return b'AzerothOperatorMeterData = "' + json.dumps(payload).encode().hex().encode() + b'"\n'

    def test_legacy_and_extended_physical_records(self):
        legacy = fm.report(self._encode({'1': self.row}), self.snap, 1000)
        self.assertEqual(legacy['status'], 'recorded')
        self.assertNotIn('physical', legacy['fights'][0])

        ext_row = dict(
            self.row,
            hits={'78': dict(direct=dict(count=3, critical=1, damage=300))},
            failures={'78': dict(PARRY=1)},
            swing_misses=dict(MISS=1, DODGE=1),
            white_melee_damage=700,
            glancing_hits=3,
            dodge_parry_count=2,
        )
        ext = fm.report(self._encode({'1': ext_row}), self.snap, 1000)
        self.assertEqual(ext['status'], 'recorded')
        self.assertEqual(ext['fights'][0]['physical'], dict(
            white_melee_damage=700, ability_damage=300, ranged_damage=0,
            glancing_hits=3, dodge_parry_count=2,
        ))
        # Inconsistent extended fields fail closed.
        for bad in [
            dict(ext_row, white_melee_damage=699),
            dict(ext_row, glancing_hits=4),
            dict(ext_row, swing_misses={'BOGUS': 1}),
            dict(ext_row, swing_misses={}),
            dict(ext_row, dodge_parry_count=0),
            dict(ext_row, dodge_parry_count=1),  # less than swing DODGE(1) + failure PARRY(1) = 2
            dict(ext_row, dodge_parry_count=True),
        ]:
            self.assertEqual(fm.report(self._encode({'1': bad}), self.snap, 1000)['status'], 'unavailable')

    def test_physical_summary_aggregates_melee_and_ranged_fights(self):
        ranged_row = dict(
            self.row, duration_ms=10000, first_ms=0, swings=0, critical=0, glancing=0, missed=0,
            swing_damage=0, offhand_damage=0, ability_damage=0, periodic_damage=0, ranged_damage=1000,
            spells={'19434': 1000},
        )
        melee_row = dict(self.row, swing_misses=dict(DODGE=1, PARRY=2))
        rep = fm.report(self._encode({'1': melee_row, '2': ranged_row}), self.snap, 1000)
        self.assertEqual(rep['status'], 'recorded')
        summary = fm.physical_summary(rep['fights'])
        self.assertEqual(summary['fights'], 2)
        self.assertEqual(summary['duration_seconds'], 20.0)
        self.assertEqual(summary['white_melee_damage'], 700)
        self.assertEqual(summary['ability_damage'], 300)
        self.assertEqual(summary['ranged_damage'], 1000)
        self.assertEqual(summary['glancing_hits'], 3)
        self.assertEqual(summary['dodge_parry_count'], 3)
        self.assertAlmostEqual(summary['total_dps'], 100.0)
        self.assertAlmostEqual(summary['white_melee_share'], 0.35)
        self.assertAlmostEqual(summary['ranged_share'], 0.50)
        self.assertAlmostEqual(summary['glancing_rate'], 0.30)
        self.assertIsNone(fm.physical_summary([]))
        for bad_arg in ('bad', '', {}, 0, False):
            with self.assertRaises(ValueError):
                fm.physical_summary(bad_arg)


if __name__ == '__main__':
    unittest.main()
