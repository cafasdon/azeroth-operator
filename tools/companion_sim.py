"""Paired, offline physical main-hand comparisons using explicit scenario assumptions."""
from fractions import Fraction
from math import ceil, sqrt
from random import Random
from statistics import fmean, stdev

from tools.build_search import exact


BOUNDS = dict(duration_seconds=(1, 300), attack_power=(0, 100000), miss_percent=(0, 100),
              crit_percent=(0, 100), mitigation_percent=(0, 100), trials=(2, 1024), seed=(0, 2**31-1))


def simulate(weapons, scenario):
    """Compare against the first weapon, with shared rolls for matching trial and swing indices."""
    exact(scenario, BOUNDS)
    for key, (lo, hi) in BOUNDS.items():
        if type(scenario[key]) is not int or not lo <= scenario[key] <= hi:
            raise ValueError('Invalid swing scenario')
    if scenario['miss_percent'] + scenario['crit_percent'] > 100:
        raise ValueError('Miss and critical outcomes must fit one roll')
    if type(weapons) is not list or not 2 <= len(weapons) <= 13:
        raise ValueError('Expected a baseline and one to twelve alternatives')
    for w in weapons:
        exact(w, ('item_id', 'speed', 'low', 'high'))
        if (type(w['item_id']) is not int or not 1 <= w['item_id'] < 2**31
                or any(type(w[k]) not in (int, float) for k in ('speed', 'low', 'high'))
                or not 0.5 <= w['speed'] <= 10 or not 0 <= w['low'] <= w['high'] <= 1_000_000):
            raise ValueError('Invalid weapon record')
    duration, trials = scenario['duration_seconds'], scenario['trials']
    miss, crit = scenario['miss_percent'] / 100, scenario['crit_percent'] / 100
    scale = (1 - scenario['mitigation_percent'] / 100) / duration
    # Pinned WoWSims Forever 9dc32ac, sim/core/constants.go, DefaultAttackPowerPerDPS.
    ap = scenario['attack_power'] / 14
    rows = []
    for w in weapons:
        # Restart each trial stream for every weapon. Changing the list or a
        # swing speed must never shift the next trial's shared random numbers.
        swings = ceil(duration / Fraction(str(w['speed'])))
        low, width = w['low'] + w['speed'] * ap, w['high'] - w['low']
        expected = swings * (low + width / 2) * (1 - miss + crit) * scale
        samples = []
        for trial in range(trials):
            random = Random((scenario['seed'] << 10) + trial).random
            total = 0.
            for _ in range(swings):
                outcome, damage = random(), low + width * random()
                if outcome >= miss:
                    total += damage * (2 if outcome < miss + crit else 1)
            samples.append(total * scale)
        if not rows:
            baseline = samples
            base_expected = expected
        paired = [value - base for value, base in zip(samples, baseline)]
        rows.append(dict(item_id=w['item_id'], swings=swings, expected_dps=expected,
                         expected_delta_dps=expected-base_expected, mean_dps=fmean(samples),
                         delta_dps=fmean(paired), paired_standard_error=stdev(paired) / sqrt(trials)))
    return dict(model='physical_main_hand_v1', baseline_item_id=weapons[0]['item_id'],
                scenario=dict(scenario), results=rows, game_execution=False, simulation_model_verified=False,
                assumptions=['Immediate first swing, then fixed speed before the duration ends.',
                             'Uniform damage plus speed times attack power / 14. One roll for miss, normal or double damage.',
                             'Identical scenario for each weapon. No class, level, rotation, gear bonuses, procs or off-hand.',
                             'DPS covers these swings only. Paired standard error estimates sampling noise, not model accuracy.'])
