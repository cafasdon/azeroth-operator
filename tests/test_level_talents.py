"""Offline rank allocation against the pinned class trees."""
from copy import deepcopy
import unittest

from tools import level_talents as planner, talent_builds


def capture(level, name='shaman', purchased=None):
    definitions, nodes = {}, {}
    for tree in talent_builds.rules()['classes'][name]:
        for node in tree:
            key = node['definition_id']
            rank = (purchased or {}).get(key, 0)
            row = dict(entry_id=key, tree_id=1, max_rank=node['max_rank'], purchased_rank=rank)
            definitions[str(key)] = dict(row, node_id=key)
            if rank:
                nodes[str(key)] = dict(row, definition_id=key, rank=rank)
    count = len(definitions)
    allocation = dict(coverage='queried_config_tree_entries', queried_node_count=count,
                      queried_entry_count=count, definitions=definitions)
    talents = dict(nodes=nodes, config_id=1, observed_node_count=count, observed_tree_ids={'1': True},
                   staged_changes_observed=False, definition_allocation=allocation)
    return dict(sections=dict(stats={'level': level, 'class': name.upper()}, talents=talents))


class LevelTalentTests(unittest.TestCase):
    def test_every_budget(self):
        for level in range(1, 61):
            result = planner.optimise(capture(level), {'134234': 2})
            self.assertEqual(result['points_available'], max(0, level-9))
            self.assertEqual(result['score_gain'], 2 * min(5, max(0, level-9)))
            self.assertEqual(result['next_point_level'], max(10, level))
            self.assertFalse(result['truncated'])

    def test_row_gate_and_invested_points(self):
        snapshot = capture(15, purchased={134234: 4})
        original = deepcopy(snapshot)
        plan = planner.optimise(snapshot, {'134234': 2, '134230': 10})
        self.assertEqual(plan['added_definition_ids'], [134234, 134230])
        self.assertEqual(plan['score_gain'], 12)
        self.assertNotIn(134230, [r['definition_id'] for r in plan['next_rank_options']])
        self.assertEqual(snapshot, original)
        self.assertEqual(planner.optimise(capture(14, purchased={134234: 5}))['next_point_level'], 15)

    def test_prerequisite_chain(self):
        plan = planner.optimise(capture(35), {'134227': 100})
        order = plan['added_definition_ids']
        self.assertEqual(len(order), 26)
        self.assertEqual(order.count(134232), 3)
        self.assertEqual(order.count(134220), 3)
        self.assertEqual(order[-1], 134227)
        self.assertEqual(plan['score_gain'], 100)

    def test_independent_small_search_oracle(self):
        # Exhaust all reachable states for six points. Deduplicate rank vectors.
        source = talent_builds.rules()
        trees = source['classes']['shaman']
        ids = [n['definition_id'] for tree in trees for n in tree if n['row'] <= 1]
        weights = {str(k): k % 19 + 1 for k in ids}
        reachable = {()}
        for _ in range(6):
            following = set()
            for state in reachable:
                for key in ids:
                    trial = tuple(sorted((*state, key)))
                    ranks = {n['definition_id']: trial.count(n['definition_id']) for tree in trees for n in tree}
                    if talent_builds.validate('shaman', 15, planner._string(trees, ranks), source)['valid']:
                        following.add(trial)
            reachable = following
        expected = max(sum(weights[str(k)] for k in state) for state in reachable)
        self.assertEqual(planner.optimise(capture(15), weights)['score_gain'], expected)

    def test_all_classes_order_and_cap(self):
        source = talent_builds.rules()
        for name, trees in source['classes'].items():
            ranks = {n['definition_id']: 0 for tree in trees for n in tree}
            result = planner.optimise(capture(60, name), {str(k): 1 for k in ranks})
            self.assertEqual(result['score_gain'], 51)
            for level, key in enumerate(result['added_definition_ids'], 10):
                ranks[key] += 1
                self.assertTrue(talent_builds.validate(name, level, planner._string(trees, ranks), source)['valid'])
            full = planner.optimise(capture(60, name, ranks))
            self.assertIsNone(full['next_point_level'])
            self.assertEqual(full['next_rank_options'], [])

    def test_missing_conflicting_or_invalid_allocations(self):
        current = capture(20, purchased={134234: 1})
        self.assertEqual(planner.optimise(capture(9, purchased={134234: 1}))['status'], 'unavailable')
        self.assertEqual(planner.optimise(capture(20, purchased={134230: 1}))['status'], 'unavailable')
        for field in ('definition_allocation', 'staged_changes_observed', 'nodes'):
            snapshot = deepcopy(current)
            del snapshot['sections']['talents'][field]
            self.assertEqual(planner.optimise(snapshot)['status'], 'unavailable')
        ambiguous = deepcopy(current)
        definitions = ambiguous['sections']['talents']['definition_allocation']['definitions']
        definitions['134230']['node_id'] = definitions['134233']['node_id']
        self.assertEqual(planner.optimise(ambiguous)['status'], 'unavailable')
        current['sections']['talents']['nodes']['134234']['purchased_rank'] = 2
        self.assertEqual(planner.optimise(current)['status'], 'unavailable')

    def test_reject_unrecognised_and_bad_weights(self):
        for weights in ({}, {'134234': True}, {'134234': 10001}, {'134234': 0}, {'1': 1}):
            with self.assertRaises(ValueError):
                planner.optimise(capture(19), weights)
