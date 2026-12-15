"""Checks for the isolated main-hand scenario model."""
from copy import deepcopy
import unittest

from tools.companion_sim import simulate


CASE = dict(duration_seconds=10, attack_power=140, miss_percent=0, crit_percent=0,
            mitigation_percent=0, trials=64, seed=123)
BASE = dict(item_id=1, low=10, high=10, speed=2)
OTHER = dict(item_id=2, low=40, high=40, speed=4)


class SwingTests(unittest.TestCase):
    def test_fixed_damage_oracle(self):
        # 5 * (10 + 20) and 3 * (40 + 40) per ten seconds.
        for scenario, multiplier in [({}, 1), ({'crit_percent':100}, 2),
                                     ({'miss_percent':100}, 0), ({'mitigation_percent':75}, .25)]:
            a, b = simulate([BASE, OTHER], CASE | scenario)['results']
            self.assertEqual((a['swings'], b['swings']), (5, 3))
            self.assertEqual(a['mean_dps'], 15 * multiplier)
            self.assertEqual(b['mean_dps'], 24 * multiplier)
            self.assertEqual(b['expected_delta_dps'], 9 * multiplier)
            self.assertEqual(b['delta_dps'], 9 * multiplier)
            self.assertEqual(b['paired_standard_error'], 0)

    def test_decimal_boundary(self):
        w = BASE | dict(speed=1.4)
        a, b = simulate([w, OTHER], CASE | dict(duration_seconds=7))['results']
        self.assertEqual((a['swings'], b['swings']), (5, 2))

    def test_replay_shared_rolls_and_analytic_mean(self):
        case = CASE | dict(duration_seconds=90, trials=512, miss_percent=15, crit_percent=25,
                           mitigation_percent=20)
        weapon = BASE | dict(high=30)
        weapons = [weapon, OTHER, weapon | dict(item_id=3)]
        original = deepcopy((weapons, case))
        output = simulate(weapons, case)
        self.assertEqual((weapons, case), original)
        self.assertEqual(output, simulate(weapons, case))
        a, b, c = output['results']
        self.assertEqual(c['paired_standard_error'], 0)
        self.assertEqual(c['delta_dps'], 0)
        self.assertAlmostEqual(a['expected_dps'], 45 * 40 * 1.1 * .8 / 90)
        self.assertAlmostEqual(b['expected_dps'], 23 * 80 * 1.1 * .8 / 90)
        self.assertGreater(b['paired_standard_error'], 0)
        self.assertLess(abs(b['delta_dps'] - b['expected_delta_dps']), 5 * b['paired_standard_error'])
        self.assertEqual(b, simulate([weapon, OTHER], case)['results'][1])
        self.assertNotEqual(b['mean_dps'], simulate(weapons, case | dict(seed=124))['results'][1]['mean_dps'])

    def test_strict_inputs(self):
        for patch in [dict(speed=0), dict(speed=float('nan')), dict(high=float('inf')),
                      dict(low=-1), dict(low=11), dict(item_id=True), dict(id=99)]:
            with self.assertRaises(ValueError):
                simulate([BASE, BASE | patch], CASE)
        for patch in [dict(miss_percent=91, crit_percent=10), dict(attacker=22), dict(trials=1),
                      dict(seed=True), dict(seed=-1), dict(attack_power=1.0), dict(mitigation_percent=101),
                      dict(duration_seconds=301), dict(trials=1025)]:
            with self.assertRaises(ValueError):
                simulate([BASE, OTHER], CASE | patch)
        for weapons in [[], [BASE], [BASE]*14, None]:
            with self.assertRaises(ValueError):
                simulate(weapons, CASE)
        with self.assertRaises(ValueError):
            simulate([BASE, OTHER], {})
