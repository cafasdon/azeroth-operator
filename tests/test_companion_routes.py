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

    def test_forever_custom_instances_in_instance_areas(self):
        self.assertTrue({16732, 16611, 16544, 16919}.issubset(planner.INSTANCE_AREAS))
        raw = b'''local dungeons = {
    [16732] = {"Excavation Site",nil,11,{{11, 45.2, 60.1}}},
    [16611] = {"Ruins of Lordaeron",nil,85,{{85, 61.8, 65.4}}},
}'''
        areas = {11: (1437, 'Wetlands'), 85: (1420, 'Tirisfal Glades')}
        with patch.object(planner, 'bounded_read', return_value=raw), \
             patch.object(planner, 'DUNGEON_SHA', planner.digest(raw)):
            points = planner.dungeon_entrances(Path('addons'), areas)
        self.assertEqual(set(points), {'d16732_0', 'd16611_0'})

    def test_partial_or_nonfinite_player_position_preserves_zone_and_continent_order(self):
        for bad_pos in (
            dict(map_id=100),
            dict(map_id=100, x=0.8),
            dict(map_id=100, x=None, y=0.4),
            dict(map_id=100, x=True, y=0.4),
            dict(map_id=100, x=float('nan'), y=0.4),
            dict(map_id=100, x=float('inf'), y=0.4),
        ):
            s = saved()
            s['sections']['player_map_position'] = bad_pos
            result = self.plan(s, records())
            self.assertEqual(result['status'], 'draft', bad_pos)
            self.assertEqual([x['entity_id'] for x in result['steps']], [20, 30, 50, 40], bad_pos)
        s = saved()
        s['sections']['player_map_position'] = None
        result = self.plan(s, records())
        self.assertEqual(result['status'], 'draft')

    def test_unknown_home_continent_does_not_invert_sorting(self):
        def stop(ui_map_id, entity_id):
            return dict(ui_map_id=ui_map_id, x_percent=50, y_percent=50,
                        kind='npc', entity_id=entity_id, quests=[dict(id=entity_id, title='Q')])
        continents = {200: 'Eastern Kingdoms', 300: 'Kalimdor'}
        for position in ({}, dict(map_id=999)):
            ordered = list(planner._order([stop(400, 1), stop(300, 2), stop(200, 3)], position, continents))
            self.assertEqual([s['ui_map_id'] for s in ordered], [200, 300, 400], position)
        at_unknown = list(planner._order([stop(400, 1), stop(300, 2), stop(200, 3)], dict(map_id=400), continents))
        self.assertEqual([s['ui_map_id'] for s in at_unknown], [400, 200, 300])

    def test_continents_maps_forever_outdoor_zones(self):
        world_path = Path(__file__).resolve().parents[1] / 'local-data/world-reference/forever-world.jsonl'
        if not (world_path.parent / 'pinned-source/src/corrections/enum/zones.lua').is_file():
            self.skipTest('pinned-source zones.lua unavailable')
        areas = {
            12: (1429, 'Elwynn Forest'),
            14: (1411, 'Durotar'),
            16593: (2521, 'Zephras Isle'),
            16591: (2548, 'Riverglades'),
            16651: (2652, "Shen'dralas"),
            16606: (2524, 'Darkspear Islands'),
            616: (2482, 'Mount Hyjal'),
        }
        continents = planner._continents(world_path, areas)
        self.assertEqual(continents, {
            1429: 'Eastern Kingdoms',
            1411: 'Kalimdor',
            2521: 'Zephras Isle',
            2548: 'Eastern Kingdoms',
            2652: 'Kalimdor',
            2524: 'Kalimdor',
            2482: 'Kalimdor',
        })
