import itertools
import random
import unittest
from pathlib import Path

from tools.target_outfit import plan
from tools.upgrade_finder import PRESETS, SLOTS, find, load


def item(identity, score, category=0, unique=False, two_hand=False):
    return dict(item_id=identity, name=f'Item {identity}', score=score,
                limit_category=category, unique=unique, two_hand=two_hand)


def compare(worn, choices):
    return dict(status='compared', target_level=27, slots=[
        dict(slot=s, equipped=worn.get(s, dict(empty=True, score=0)), choices=choices.get(s, []))
        for s in SLOTS])


class TargetOutfitTests(unittest.TestCase):
    def test_catalogue_and_compact_selection_match(self):
        path = Path(__file__).resolve().parents[1] / 'local-data/forever/catalogue.json'
        snapshot = dict(sections=dict(stats={'class': 'SHAMAN', 'level': 22, 'faction': 'Alliance'},
                                      equipment={'16': dict(item_id=13016, native_stats={},
                                                            equip_location='INVTYPE_2HWEAPON')}))
        view = find(snapshot, path, dict(per_slot=5), PRESETS['balanced'])
        result = plan(view)
        catalogue = {i['id']: i for i in load(path)[0]['items']}
        for row in view['slots']:
            for choice in row['choices']:
                raw = catalogue[choice['item_id']]
                self.assertEqual(choice['two_hand'], raw.get('handType') == 4)
                self.assertEqual(choice['unique'], bool(raw.get('unique')))
                self.assertEqual(choice['limit_category'], raw.get('limitCategory', 0))
        self.assertEqual(view['outfit']['status'], 'planned')
        self.assertGreater(result['gain'], 0)
        self.assertEqual([(r['slot'], r['item_id']) for r in view['outfit']['slots']],
                         [(r['slot'], r['target'].get('item_id')) for r in result['slots']])

    def test_unique_and_cross_slot_category_need_joint_decision(self):
        ring = item(1, 30, unique=True)
        view = compare({}, {11: [ring, item(2, 29)], 12: [ring, item(3, 1)],
                            1: [item(4, 15, 1), item(5, 14)], 18: [item(6, 10, 1)]})
        result = plan(view)
        self.assertEqual(result['score'], 83)
        self.assertEqual({x['slot']: x['target']['name'] for x in result['changes']},
                         {11: 'Item 2', 12: 'Item 1', 1: 'Item 5', 18: 'Item 6'})

    def test_two_hand_clears_offhand_once_and_competes_with_pair(self):
        worn = {16: item(1, 12), 17: item(2, 8)}
        big = dict(item(3, 40, two_hand=True), delta=20, displaced=[16, 17])
        small = item(4, 23)
        view = compare(worn, {16: [big, small], 17: [item(5, 16)]})
        result = plan(view)
        self.assertEqual((result['equipped_score'], result['score'], result['gain']), (20, 40, 20))
        main, off = result['changes']
        self.assertTrue(off['target']['empty'])
        self.assertNotIn('delta', main['target'])
        self.assertEqual(main['gain'] + off['gain'], 20)
        small['score'] = 25
        self.assertEqual(plan(view)['gain'], 21)

    def test_keep_worn_on_tie_same_id_or_unknown(self):
        worn = {1: item(1, 0.3), 3: item(2, 6), 17: item(3, None, 9)}
        view = compare(worn, {1: [item(4, 0.3)], 3: [item(2, 25)], 16: [item(5, 99, two_hand=True)],
                              17: [item(6, 50)], 18: [item(7, 44, 9)]})
        result = plan(view)
        self.assertEqual(result['changes'], [])
        self.assertEqual(result['unscored_slots'], [17])
        self.assertEqual(result['score'], 6.3)
        self.assertEqual(len(result['slots']), 17)

    def test_repeated_non_unique_copies_and_worn_two_hand(self):
        ring = item(1, 5)
        view = compare({16: item(2, 70, two_hand=True)}, {11: [ring], 12: [ring], 17: [item(3, 55)]})
        self.assertEqual(plan(view)['gain'], 10)

    def test_no_result_for_filtered_or_conflicting_input(self):
        self.assertEqual(plan(dict(status='unavailable', reason='missing'))['reason'], 'missing')
        view = compare({11: item(1, None, 1), 12: item(2, None, 1)}, {})
        self.assertEqual(plan(view)['reason'], 'no_compatible_outfit')
        view['slots'].pop()
        self.assertEqual(plan(view)['reason'], 'need_all_slots')

    def test_against_exhaustive_cartesian_product(self):
        rng = random.Random(8491)
        slots = [1, 11, 12, 16, 17, 18]
        for trial in range(50):
            worn = {s: item(s, rng.randrange(10)) for s in slots}
            choices = {s: [item(100*s+i, rng.randrange(16), rng.randrange(5), two_hand=s == 16 and i == 0)
                           for i in range(2)] for s in slots}
            ring = item(90, rng.randrange(16), unique=True)
            for s in (11, 12):
                choices[s].append(ring)
            domains = [[worn[s], *choices[s]] for s in slots]
            domains[4].append(dict(empty=True, score=0))
            best = (-1, 0)
            for combo in itertools.product(*domains):
                if combo[3]['two_hand'] != bool(combo[4].get('empty')):
                    continue
                if combo.count(ring) > 1:
                    continue
                categories = [i['limit_category'] for i in combo if i.get('limit_category')]
                if len(set(categories)) != len(categories):
                    continue
                score = sum(i['score'] for i in combo)
                swaps = sum(i != worn[s] for s, i in zip(slots, combo))
                best = max(best, (score, -swaps))
            result = plan(compare(worn, choices))
            self.assertEqual((result['score'], -len(result['changes'])), best, trial)

    def test_quest_reward_exclusivity_blocks_mutually_exclusive_rewards(self):
        quest = [dict(kind='quest', detail=dict(id=7782, name='The Lord of Blackrock'))]
        neck = dict(item(19383, 50), sources=quest)
        ring = dict(item(19384, 40), sources=quest)
        view = compare({}, {2: [neck, item(20001, 45)], 11: [ring, item(20002, 10)]})
        result = plan(view)
        self.assertEqual(result['score'], 85)
        self.assertEqual({c['slot']: c['target']['item_id'] for c in result['changes']},
                         {2: 20001, 11: 19384})
        owned_neck = dict(neck, owned=True)
        self.assertEqual(plan(compare({}, {2: [owned_neck], 11: [ring]}))['score'], 90)

    def test_worn_two_hand_only_pairs_offhand_when_switching_to_one_hand(self):
        worn = {16: item(1, 30, two_hand=True)}
        offhand = item(3, 18)
        view = compare(worn, {16: [item(2, 20, two_hand=False)], 17: [offhand]})
        result = plan(view)
        self.assertEqual((result['score'], result['gain']), (38, 8))
        self.assertEqual({c['slot']: c['target']['item_id'] for c in result['changes']}, {16: 2, 17: 3})
        offhand['score'] = 8
        kept = plan(view)
        self.assertEqual((kept['score'], kept['gain'], kept['changes']), (30, 0, []))
        path = Path(__file__).resolve().parents[1] / 'local-data/forever/catalogue.json'
        if path.exists():
            snapshot = dict(sections=dict(stats={'class': 'SHAMAN', 'level': 22, 'faction': 'Alliance'},
                                          equipment={'16': dict(item_id=13016, native_stats={},
                                                                equip_location='INVTYPE_2HWEAPON')}))
            live = find(snapshot, path, dict(per_slot=5), PRESETS['balanced'])
            slots = {r['slot']: r for r in live['slots']}
            self.assertTrue(slots[17]['choices'])
            planned = {r['slot']: r['target'] for r in plan(live)['slots']}
            self.assertEqual(bool(planned[16].get('two_hand')), bool(planned[17].get('empty')))
