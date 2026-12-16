"""Public synthetic route checks. The live game never receives commands."""
from copy import deepcopy
from pathlib import Path
import unittest
from unittest.mock import patch

from tools import companion_routes as planner


def saved():
    quests = {str(n): dict(title=f'Quest {n}', ready_for_turn_in=True) for n in range(1, 6)}
    return dict(client=dict(family='forever'), sections=dict(quests=quests,
        player_map_position=dict(map_id=100, x=.8, y=.4)))


def records():
    rows = {}
    for n, (target, area, x) in enumerate([(20, 1, 10), (20, 1, 10), (30, 1, 82), (40, 2, 10), (50, 3, 10)], 1):
        fields = dict(name=f'Quest {n}', finishedBy={'1': {'1': target}})
        rows['quest', n] = ({'fields': fields}, '', fields['name'].casefold())
        npc = dict(name=f'Person {target}', spawns={str(area): {'1': {'1': x, '2': 40}}}, questEnds={})
        row = rows.setdefault(('npc', target), ({'fields': npc}, '', ''))
        row[0]['fields']['questEnds'][str(n)] = n
    return rows


class RouteTests(unittest.TestCase):
    def test_only_pinned_classic_entrances_on_known_outdoor_maps(self):
        raw=b'''local dungeons = {
    [209] = {"Shadowfang Keep",{10014,10015},130,{{130, 44.8, 67.8}}},
    [1337] = {"Uldaman",nil,3,{{3, 44.6, 12.1},{3, 65.2, 43.5}}},
    [206] = {"Other",nil,130,{{130, 10, 20}}},
    [717] = {"Unmapped",nil,1519,{{1519, 55, 67}}},
    [718] = {"Bad",nil,3,{{3, 120, 12}}},
}
dungeons[209][4] = {{130, 1, 2}}'''
        areas={130:(1421,'Silverpine Forest'),3:(1418,'Badlands')}
        with patch.object(planner,'bounded_read',return_value=raw):
            self.assertEqual(planner.dungeon_entrances(Path('addons'),areas),{})
            with patch.object(planner,'DUNGEON_SHA',planner.digest(raw)):
                points=planner.dungeon_entrances(Path('addons'),areas)
        self.assertEqual(set(points),{'d209_0','d1337_0','d1337_1'})
        self.assertEqual(points['d209_0']['spot'][:4],['Silverpine Forest',1421,44.8,67.8])
        self.assertIn('/tway #1421',points['d209_0']['spot'][4])

    def test_item_source_requires_matching_names_links_and_uniquely_mapped_contact(self):
        source=dict(kind='soldBy',npc='Person 20',detail=dict(npcId=20,zoneId=1))
        view=dict(slots=[dict(choices=[dict(item_id=4,name='Boots',sources=[source])])])
        data=records()
        relation={'1':20}
        data['item',4]=({'fields':dict(name='Boots',vendors=relation)},'','')
        def pins():
            return planner.gear_pins([view],Path('world'),Path('addons'))
        with patch.object(planner,'World') as world,patch.object(planner,'_areas',return_value={1:(100,'One')}):
            world.return_value.records=data
            self.assertIn('/tway #100',pins()['4/20']['command'])
            source['detail']['zoneId']=2
            self.assertEqual(pins(),{})
            data['npc',20][0]['fields']['spawns']['2']={}
            self.assertEqual(pins(),{})
            source['detail']['zoneId']=1
            relation['1']=999
            self.assertEqual(pins(),{})
            relation['1']=20
            source['npc']='Another'
            self.assertEqual(pins(),{})
            source['npc']='Person 20'
            data['npc',20][0]['fields']['spawns']['1']['1']['3']=1
            self.assertEqual(pins(),{})

    def plan(self, snapshot, data):
        areas = {1: (100, 'One'), 2: (200, 'Two'), 3: (300, 'Three')}
        with patch.object(planner, 'World') as world, patch.object(planner, '_areas', return_value=areas), \
             patch.object(planner, '_continents', return_value={100: 'West', 200: 'East', 300: 'West'}):
            world.return_value.records = data
            return planner.routes(snapshot, Path('cache'))

    def test_group_and_route_within_map_only(self):
        s = saved()
        original = deepcopy(s)
        result = self.plan(s, records())
        self.assertEqual(result['ready_count'], 5)
        self.assertEqual([x['entity_id'] for x in result['steps']], [30, 20, 50, 40])
        self.assertEqual(len(result['steps'][1]['quests']), 2)
        self.assertEqual(result['manual_import_text'].splitlines(), [x['command'] for x in result['steps']])
        self.assertTrue(result['steps'][0]['command'].startswith('/tway #100 82.00000 40.00000 '))
        self.assertTrue(result['draft_only'])
        self.assertFalse(result['native_coordinates_verified'])
        self.assertEqual(s, original)

    def test_no_unknown_or_failed_or_unmatched_quests(self):
        s = saved()
        quests = s['sections']['quests']
        quests['1']['failed'] = True
        del quests['2']['ready_for_turn_in']
        quests['3']['ready_for_turn_in'] = False
        quests['4']['title'] = 'PRIVATE'
        data = records()
        data['npc', 50][0]['fields']['questEnds'] = {}
        result = self.plan(s, data)
        self.assertEqual(result['steps'], [])
        self.assertEqual(result['ready_count'], 2)
        self.assertEqual([x['reason'] for x in result['unresolved']], ['quest_id_or_title_mismatch', 'unconfirmed_contact'])
        self.assertNotIn('PRIVATE', str(result))

    def test_no_ambiguous_or_unmapped_waypoints(self):
        data = records()
        data['npc', 20][0]['fields']['spawns']['1']['2'] = {'1': 50, '2': 50}
        data['npc', 30][0]['fields']['spawns'] = {'100': {'1': {'1': 10, '2': 30}}}
        data['npc', 40][0]['fields']['spawns']['2']['1']['2'] = -1
        data['quest', 5][0]['fields']['finishedBy']['1']['2'] = 20
        result = self.plan(saved(), data)
        self.assertEqual(result['manual_import_text'], '')
        self.assertEqual(len(result['unresolved']), 5)

    def test_missing_sources_and_wrong_client(self):
        s = saved()
        self.assertEqual(planner.routes(s, Path('missing'))['status'], 'zone_map_missing_or_changed')
        with patch.object(planner, '_areas', return_value={}):
            self.assertEqual(planner.routes(s, Path('missing'))['status'], 'world_missing_or_changed')
        s['sections'].pop('quests')
        self.assertEqual(planner.routes(s, Path('missing'))['status'], 'no_quest_observation')
        s['client']['family'] = 'retail'
        self.assertEqual(planner.routes(s, Path('missing'))['status'], 'unsupported_client')

    def test_zone_table_is_hash_bound(self):
        with self.assertRaises(ValueError):
            planner._areas(Path(__file__))

    def test_saved_finisher_conflict(self):
        s = saved()
        group = dict(entries={'999':True},distinct_id_count=1,truncated=False)
        s['sections']['quest_giver_references'] = dict(entries={'1':dict(status='reported',finished_by={'npcs':group})})
        self.assertEqual(self.plan(s,records())['unresolved'],[dict(id=1,reason='saved_finisher_conflict')])
        group['entries']={'20':True}
        self.assertEqual(self.plan(s,records())['unresolved'],[])
