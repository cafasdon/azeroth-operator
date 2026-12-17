"""Offline Classic/Forever flight-master hub and cross-zone travel leg tests."""
from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from tools import companion_routes as planner
from tools import flight_routes as flights
from tools.forever_world import World


ROOT = Path(__file__).resolve().parents[1]
WORLD_CACHE = ROOT / 'local-data/world-reference/forever-world.jsonl'


def _npc(name, area_id, x, y, *, flags=11, friendly='A', extra=None):
    pair = {'1': x, '2': y}
    if extra:
        pair.update(extra)
    fields = {'name': name, 'npcFlags': flags, 'friendlyToFaction': friendly,
              'spawns': {str(area_id): {'1': pair}}}
    return ({'fields': fields}, '', name.casefold())


class FlightRoutesTests(unittest.TestCase):
    def test_extract_uses_forever_flag_8_and_filters_stable_druid_and_invalid(self):
        areas = {12: (1429, 'Elwynn Forest'), 1519: (1453, 'Stormwind City'),
                 17: (1413, 'The Barrens'), 493: (1450, 'Moonglade')}
        continents = {1429: 'Eastern Kingdoms', 1453: 'Eastern Kingdoms',
                      1413: 'Kalimdor', 1450: 'Kalimdor'}
        records = {
            ('npc', 352): _npc('Dungar Longdrink', 1519, 71.29, 72.23, flags=11, friendly='A'),
            ('npc', 16227): _npc('Bragok', 17, 63.08, 37.16, flags=11, friendly='AH'),
            ('npc', 3615): _npc('Devrak', 17, 51.5, 30.34, flags=11, friendly='H'),
            # Classic/Forever bit 0x2000 (8192) is STABLEMASTER, never a flight master.
            ('npc', 6749): _npc('Erma', 12, 42.85, 65.95, flags=8193, friendly='A'),
            # Moonglade Druid-only taxi NPCs are excluded even though friendlyToFaction='AH'.
            ('npc', 11798): _npc('Bunthen Plainswind', 493, 44.28, 45.87, flags=11, friendly='AH'),
            ('npc', 11800): _npc("Silva Fil'naveth", 493, 44.15, 45.23, flags=11, friendly='AH'),
            ('npc', 10897): _npc('Sindrayl', 493, 48.1, 67.34, flags=11, friendly='A'),
            # Invalid synthetic / out-of-range / unsafe-label entries must be rejected.
            ('npc', 9001): _npc('Synthetic FM', 1519, 50.0, 50.0, flags=11, friendly='A', extra={'3': 1}),
            ('npc', 9002): _npc('Bad|Label', 1519, 50.0, 50.0, flags=11, friendly='A'),
            ('npc', 9003): _npc('OutOfBounds', 1519, 100.0, 50.0, flags=11, friendly='A'),
            ('npc', 9004): _npc('BoolFlag', 1519, 50.0, 50.0, flags=True, friendly='A'),
        }
        alliance = flights.extract_flight_masters(records, areas, continents, faction='Alliance')
        horde = flights.extract_flight_masters(records, areas, continents, faction='Horde')
        self.assertEqual([h['npc_id'] for h in alliance], [16227, 10897, 352])
        self.assertEqual([h['npc_id'] for h in horde], [3615, 16227])
        self.assertEqual(flights.extract_flight_masters(records, areas, continents, faction='Neutral'), [])

    def test_real_forever_world_flight_masters_and_cross_zone_suggestions(self):
        if not WORLD_CACHE.is_file():
            self.skipTest('forever-world.jsonl unavailable')
        world = World(WORLD_CACHE)
        areas = {
            12: (1429, 'Elwynn Forest'),
            1519: (1453, 'Stormwind City'),
            40: (1436, 'Westfall'),
            10: (1431, 'Duskwood'),
            14: (1411, 'Durotar'),
            1637: (1454, 'Orgrimmar'),
            17: (1413, 'The Barrens'),
            148: (1439, 'Darkshore'),
            493: (1450, 'Moonglade'),
        }
        continents = planner._continents(WORLD_CACHE, areas)
        alliance_ids = {h['npc_id'] for h in flights.extract_flight_masters(world.records, areas, continents, faction='Alliance')}
        horde_ids = {h['npc_id'] for h in flights.extract_flight_masters(world.records, areas, continents, faction='Horde')}
        self.assertTrue({352, 523, 2409, 3841, 10897, 16227}.issubset(alliance_ids))
        self.assertTrue({3310, 3615, 10378, 12740, 16227}.issubset(horde_ids))
        for excluded in (6749, 11798, 11800):
            self.assertNotIn(excluded, alliance_ids)
            self.assertNotIn(excluded, horde_ids)

        # 1. Elwynn Forest -> Westfall (Alliance): adjacent hub Stormwind -> in-zone Westfall
        elwynn_to_westfall = flights.suggest_flight(
            {'map_id': 1429, 'x': 0.42, 'y': 0.65},
            [{'ui_map_id': 1436, 'zone': 'Westfall', 'x_percent': 56.0, 'y_percent': 52.0}],
            world.records, areas, continents, faction='Alliance',
        )
        self.assertIsNotNone(elwynn_to_westfall)
        self.assertTrue(elwynn_to_westfall['advisory'])
        self.assertEqual(elwynn_to_westfall['label'], flights.ADVISORY_LABEL)
        self.assertEqual(elwynn_to_westfall['originHub']['npcId'], 352)
        self.assertFalse(elwynn_to_westfall['originHub']['inZone'])
        self.assertEqual(elwynn_to_westfall['destinationHub']['npcId'], 523)
        self.assertTrue(elwynn_to_westfall['destinationHub']['inZone'])
        self.assertTrue(elwynn_to_westfall['continentMatch'])
        self.assertTrue(elwynn_to_westfall['mapPin']['command'].startswith('/tway #1453 71.29000 72.23000 '))

        # 2. Elwynn Forest -> Stormwind City shares the same hub (Dungar Longdrink) -> None
        self.assertIsNone(flights.suggest_flight(
            {'map_id': 1429, 'x': 0.42, 'y': 0.65},
            [{'ui_map_id': 1453, 'zone': 'Stormwind City', 'x_percent': 50.0, 'y_percent': 50.0}],
            world.records, areas, continents, faction='Alliance',
        ))

        # 3. Elwynn -> Stormwind -> Westfall skips trivial Elwynn->Stormwind and suggests Stormwind -> Westfall
        multi = flights.suggest_flight(
            {'map_id': 1429, 'x': 0.42, 'y': 0.65},
            [
                {'ui_map_id': 1453, 'zone': 'Stormwind City', 'x_percent': 60.0, 'y_percent': 60.0},
                {'ui_map_id': 1436, 'zone': 'Westfall', 'x_percent': 56.0, 'y_percent': 52.0},
            ],
            world.records, areas, continents, faction='Alliance',
        )
        self.assertEqual((multi['originHub']['npcId'], multi['originHub']['inZone']), (352, True))
        self.assertEqual((multi['destinationHub']['npcId'], multi['destinationHub']['inZone']), (523, True))

        # 4. Horde Barrens picks nearest in-zone flight master (Crossroads vs Taurajo vs Ratchet)
        for (px, py), expected_npc in [((0.51, 0.30), 3615), ((0.45, 0.59), 10378), ((0.63, 0.37), 16227)]:
            leg = flights.suggest_flight(
                {'map_id': 1413, 'x': px, 'y': py},
                [{'ui_map_id': 1454, 'zone': 'Orgrimmar', 'x_percent': 50.0, 'y_percent': 50.0}],
                world.records, areas, continents, faction='Horde',
            )
            self.assertEqual(leg['originHub']['npcId'], expected_npc)
            self.assertEqual(leg['destinationHub']['npcId'], 3310)
            self.assertTrue(leg['continentMatch'])

        # 5. Cross-continent Alliance route (Stormwind -> Darkshore) sets continentMatch=False
        cross = flights.suggest_flight(
            {'map_id': 1453, 'x': 0.5, 'y': 0.5},
            [{'ui_map_id': 1439, 'zone': 'Darkshore', 'x_percent': 37.0, 'y_percent': 44.0}],
            world.records, areas, continents, faction='Alliance',
        )
        self.assertFalse(cross['continentMatch'])
        self.assertEqual((cross['originContinent'], cross['destinationContinent']),
                         ('Eastern Kingdoms', 'Kalimdor'))
        self.assertEqual((cross['originHub']['npcId'], cross['destinationHub']['npcId']), (352, 3841))

        # 6. Horde Durotar -> The Barrens uses Orgrimmar as adjacent origin hub
        durotar = flights.suggest_flight(
            {'map_id': 1411, 'x': 0.52, 'y': 0.42},
            [{'ui_map_id': 1413, 'zone': 'The Barrens', 'x_percent': 52.0, 'y_percent': 31.0}],
            world.records, areas, continents, faction='Horde',
        )
        self.assertEqual((durotar['originHub']['npcId'], durotar['originHub']['inZone']), (3310, False))
        self.assertEqual((durotar['destinationHub']['npcId'], durotar['destinationHub']['inZone']), (3615, True))
        self.assertTrue(durotar['continentMatch'])

    def test_same_zone_unknown_faction_and_partial_coords_handling(self):
        areas = {40: (1436, 'Westfall'), 10: (1431, 'Duskwood')}
        continents = {1436: 'Eastern Kingdoms', 1431: 'Eastern Kingdoms'}
        records = {
            ('npc', 523): _npc('Thor', 40, 56.55, 52.64, flags=11, friendly='A'),
            ('npc', 2409): _npc('Felicia Maline', 10, 77.49, 44.29, flags=11, friendly='A'),
        }
        same_zone = flights.suggest_flight(
            {'map_id': 1436, 'x': 0.5, 'y': 0.5},
            [{'ui_map_id': 1436, 'zone': 'Westfall', 'x_percent': 30.0, 'y_percent': 40.0}],
            records, areas, continents, faction='Alliance',
        )
        self.assertIsNone(same_zone)
        self.assertIsNone(flights.suggest_flight(
            {'map_id': 1436, 'x': 0.5, 'y': 0.5},
            [{'ui_map_id': 1431, 'zone': 'Duskwood', 'x_percent': 75.0, 'y_percent': 45.0}],
            records, areas, continents, faction=None,
        ))
        # Partial or non-finite player coordinates still resolve cleanly by zone.
        for bad_pos in ({'map_id': 1436}, {'map_id': 1436, 'x': float('nan'), 'y': 0.5},
                        {'map_id': 1436, 'x': True, 'y': 0.5}):
            leg = flights.suggest_flight(
                bad_pos,
                [{'ui_map_id': 1431, 'zone': 'Duskwood', 'x_percent': 75.0, 'y_percent': 45.0}],
                records, areas, continents, faction='Alliance',
            )
            self.assertEqual((leg['originHub']['npcId'], leg['destinationHub']['npcId']), (523, 2409))

        # Unknown continents produce continentMatch=None (never misleading False / Cross-continent).
        no_cont = flights.suggest_flight(
            {'map_id': 1436, 'x': 0.5, 'y': 0.5},
            [{'ui_map_id': 1431, 'zone': 'Duskwood', 'x_percent': 75.0, 'y_percent': 45.0}],
            records, areas, continents={}, faction='Alliance',
        )
        self.assertIsNone(no_cont['continentMatch'])

        # nearest_flight_master filters unfiltered hubs strictly by faction (never returns opposite faction).
        mixed_records = {
            ('npc', 2389): _npc('Zarise', 267, 60.1, 18.6, flags=11, friendly='H'),
            ('npc', 2432): _npc('Darla Harris', 267, 49.3, 52.3, flags=11, friendly='A'),
        }
        mixed_areas = {267: (1424, 'Hillsbrad Foothills'), 130: (1421, 'Silverpine Forest')}
        mixed_cont = {1424: 'Eastern Kingdoms', 1421: 'Eastern Kingdoms'}
        unfiltered = flights.extract_flight_masters(mixed_records, mixed_areas, mixed_cont)
        hub_a, in_a = flights.nearest_flight_master(unfiltered, 1424, areas=mixed_areas, continents=mixed_cont, faction='Alliance')
        self.assertEqual((hub_a['npc_id'], in_a), (2432, True))
        hub_adj_a, in_adj_a = flights.nearest_flight_master(unfiltered, 1421, areas=mixed_areas, continents=mixed_cont, faction='Alliance')
        self.assertEqual((hub_adj_a['npc_id'], in_adj_a), (2432, False))
        hub_h, in_h = flights.nearest_flight_master(unfiltered, 1424, areas=mixed_areas, continents=mixed_cont, faction='Horde')
        self.assertEqual((hub_h['npc_id'], in_h), (2389, True))

    def test_companion_routes_attaches_advisory_flight_suggestion_without_paths(self):
        areas = {40: (1436, 'Westfall'), 10: (1431, 'Duskwood')}
        continents = {1436: 'Eastern Kingdoms', 1431: 'Eastern Kingdoms'}
        records = {
            ('quest', 1): ({'fields': {'name': 'Quest Westfall', 'finishedBy': {'1': {'1': 200}}}}, '', 'quest westfall'),
            ('quest', 2): ({'fields': {'name': 'Quest Duskwood', 'finishedBy': {'1': {'1': 201}}}}, '', 'quest duskwood'),
            ('npc', 200): ({'fields': {'name': 'Gryan', 'spawns': {'40': {'1': {'1': 56.0, '2': 47.0}}}, 'questEnds': {'1': 1}}}, '', ''),
            ('npc', 201): ({'fields': {'name': 'Althea', 'spawns': {'10': {'1': {'1': 73.0, '2': 46.0}}}, 'questEnds': {'1': 2}}}, '', ''),
            ('npc', 523): _npc('Thor', 40, 56.55, 52.64, flags=11, friendly='A'),
            ('npc', 2409): _npc('Felicia Maline', 10, 77.49, 44.29, flags=11, friendly='A'),
        }
        snapshot = {
            'client': {'family': 'forever'},
            'sections': {
                'stats': {'faction': 'Alliance'},
                'player_map_position': {'map_id': 1436, 'x': 0.55, 'y': 0.50},
                'quests': {
                    '1': {'title': 'Quest Westfall', 'ready_for_turn_in': True},
                    '2': {'title': 'Quest Duskwood', 'ready_for_turn_in': True},
                },
            },
        }
        original = deepcopy(snapshot)
        with patch.object(planner, 'World') as world_cls, \
                patch.object(planner, '_areas', return_value=areas), \
                patch.object(planner, '_continents', return_value=continents):
            world_cls.return_value.records = records
            result = planner.routes(snapshot, Path('/secret/local/cache.jsonl'))
        self.assertEqual(snapshot, original)
        self.assertEqual(result['status'], 'draft')
        self.assertIn('flightSuggestion', result)
        suggestion = result['flightSuggestion']
        self.assertTrue(suggestion['advisory'])
        self.assertEqual(suggestion['label'], 'Advisory flight-path suggestion; verify discovered flight points in game')
        self.assertEqual(suggestion['originHub']['npcId'], 523)
        self.assertEqual(suggestion['destinationHub']['npcId'], 2409)
        self.assertTrue(suggestion['continentMatch'])
        self.assertTrue(suggestion['mapPin']['command'].startswith('/tway #1436 56.55000 52.64000 '))
        self.assertNotIn('secret', json.dumps(result).lower())

        # Same-zone route omits flightSuggestion.
        single_zone = deepcopy(snapshot)
        del single_zone['sections']['quests']['2']
        with patch.object(planner, 'World') as world_cls, \
                patch.object(planner, '_areas', return_value=areas), \
                patch.object(planner, '_continents', return_value=continents):
            world_cls.return_value.records = records
            local_only = planner.routes(single_zone, Path('/secret/local/cache.jsonl'))
        self.assertEqual(local_only['status'], 'draft')
        self.assertNotIn('flightSuggestion', local_only)


if __name__ == '__main__':
    unittest.main()
