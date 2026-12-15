"""Read-only projections of one saved player's progression and activities."""
from copy import deepcopy
import json
import unittest

from shared.snapshots import SECTIONS
from tools.companion_profile import profile


def saved(**sections):
    return dict(client=dict(family='forever'), sections=sections, character=dict(name='PRIVATE', realm='PRIVATE'),
                unavailable={'character_bank': 'PRIVATE'})


class CompanionProfileTests(unittest.TestCase):
    def test_each_section_once_and_unknown_empty_distinct(self):
        report = profile(saved(quests={}, bags={}, saved_instances=dict(entries={}, update_age_seconds=0)))
        keys = [key for area in report['coverage'].values() for key in area]
        self.assertCountEqual(keys, SECTIONS)
        self.assertEqual(report['observed_sections'], 3)
        inventory = report['coverage']['inventory']
        self.assertEqual(inventory['character_bank'], 'unavailable')
        self.assertEqual(inventory['account_bank'], 'not_recorded')
        self.assertEqual(inventory['bags'], 'observed')
        self.assertIsNone(report['bag_capacity'])
        self.assertIsNone(report['progress']['level'])
        self.assertEqual(report['saved_instances']['locked_raids'], 0)
        self.assertEqual(report['quests']['ready_count'], 0)
        self.assertIsNone(profile(saved())['quests'])
        with self.assertRaises(ValueError):
            profile(dict(client=dict(family='retail'), sections={}))

    def test_saved_progress_and_private_text(self):
        snapshot = saved(stats={'level':22, 'class':'SHAMAN', 'map_name':'PRIVATE'},
            quests={'1':dict(title='PRIVATE', ready_for_turn_in=True), '4':dict(failed=True,ready_for_turn_in=True),
                    '6':dict(ready_for_turn_in=False)},
            experience=dict(status='progress', current_xp=30, level_threshold_xp=50, rested_xp=5),
            bag_capacity={'0':dict(free_slots=2,total_slots=12), '1':dict(free_slots=1,total_slots=8)},
            professions={'1':dict(name='PRIVATE', skill_line=1, rank=0, max_rank=75)},
            equipment={'11':dict(item_id=606, guid='PRIVATE', link='PRIVATE')},
            achievements=dict(total_points=0), macros={'1':dict(body='PRIVATE')},
            saved_instances=dict(update_age_seconds=12, entries={
                '1':dict(locked=True, is_raid=True, name='PRIVATE'),
                '2':dict(locked=False, is_raid=True), '3':dict(locked=True, is_raid=False)}),
            player_pvp_progression=dict(rank=0, rank_points=30, next_rank_threshold=100))
        before = deepcopy(snapshot)
        result = profile(snapshot)
        self.assertEqual(snapshot, before)
        self.assertNotIn('PRIVATE', json.dumps(result))
        self.assertEqual(result['progress']['xp_to_level'], 20)
        self.assertEqual(result['progress']['class_token'], 'SHAMAN')
        self.assertEqual(result['progress']['achievement_points'], 0)
        self.assertEqual(result['equipped_item_ids'], {'11':606})
        self.assertEqual(result['quests'], dict(recorded=3, ready_count=1, first_ready_ids=[1],
                                               failed=1, readiness_unknown=0))
        self.assertEqual(result['bag_capacity'], dict(free_slots=3,total_slots=20))
        self.assertEqual(result['professions']['first_ranks'][0]['rank'], 0)
        self.assertEqual(result['saved_instances']['locked_raids'], 1)
        self.assertEqual(result['saved_instances']['locked_dungeons'], 1)
        self.assertEqual(result['pvp']['rank'], 0)
        self.assertEqual(result['lookup_guide']['pvp']['section'], 'player_pvp_progression')
        self.assertEqual(result['lookup_guide']['quests']['tool'], 'walk_forever_quest_links')
        self.assertFalse(result['live'] or result['game_execution'])

    def test_limits_and_capped_experience(self):
        result = profile(saved(stats={'class':'PRIVATE'}, experience=dict(status='level_capped'),
            quests={str(i):dict(ready_for_turn_in=True) for i in range(4096,0,-1)},
            professions={str(i):dict(skill_line=i, rank=12, max_rank=75) for i in range(1,1001)}))
        self.assertIsNone(result['progress']['xp_to_level'])
        self.assertEqual(result['quests']['first_ready_ids'], list(range(1,11)))
        self.assertEqual(result['quests']['ready_count'], 4096)
        self.assertEqual(len(result['professions']['first_ranks']), 12)
        self.assertLess(len(json.dumps(result)), 8192)
        self.assertNotIn('PRIVATE', json.dumps(result))
