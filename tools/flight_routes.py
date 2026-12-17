"""Advisory Classic/Forever flight-master hub suggestions from pinned world records.

Read-only helper. Uses only verified NPC records from forever-world.jsonl and
manual TomTom waypoint formatting; never touches the game or network.
"""
import math

from tools.tomtom_route import prepare_route, safe_text

# QuestieDB Forever src/corrections/enum/expansions.lua (Forever.npcFlags):
# FLIGHT_MASTER = 8 (0x08). Note: 0x2000 (8192) is STABLEMASTER in Classic/Forever
# and only became FLIGHT_MASTER in TBC+.
FLIGHT_MASTER_FLAG = 0x08
ADVISORY_LABEL = 'Advisory flight-path suggestion; verify discovered flight points in game'
# Moonglade Druid-only taxi NPCs (Bunthen Plainswind / Silva Fil'naveth) carry
# friendlyToFaction='AH' in QuestieDB even though non-Druids cannot use them;
# Moonglade has dedicated faction flight masters (10897 Sindrayl, 12740 Faustron).
CLASS_RESTRICTED_FLIGHT_MASTERS = frozenset({11798, 11800})
MAX_LEGS = 16

# Verified Classic/Forever area-ID adjacency (zones.lua) for zones without a
# same-faction flight master. Every target area has at least one verified
# FLIGHT_MASTER_FLAG NPC for that faction in forever-world.jsonl on the same
# continent.
NEARBY_HUB_AREAS = {
    ('A', 1): (1537, 38, 11),      # Dun Morogh -> Ironforge, Loch Modan, Wetlands
    ('A', 3): (38, 51, 46),        # Badlands -> Loch Modan, Searing Gorge, Burning Steppes
    ('A', 8): (4, 10, 44),         # Swamp of Sorrows -> Blasted Lands, Duskwood, Redridge
    ('A', 12): (1519, 40, 44, 10), # Elwynn Forest -> Stormwind, Westfall, Redridge, Duskwood
    ('A', 14): (17, 331),          # Durotar -> The Barrens (Ratchet), Ashenvale
    ('A', 36): (267, 28, 45),      # Alterac Mountains -> Hillsbrad, WPL, Arathi
    ('A', 41): (10, 4, 44),        # Deadwind Pass -> Duskwood, Blasted Lands, Redridge
    ('A', 85): (28, 267),          # Tirisfal Glades -> WPL, Hillsbrad
    ('A', 130): (267, 28),         # Silverpine Forest -> Hillsbrad, WPL
    ('A', 215): (17, 357, 406),    # Mulgore -> The Barrens (Ratchet), Feralas, Stonetalon
    ('A', 400): (440, 357, 15),    # Thousand Needles -> Tanaris, Feralas, Dustwallow
    ('A', 1497): (28, 267),        # Undercity -> WPL, Hillsbrad
    ('A', 1637): (17, 16, 331),    # Orgrimmar -> The Barrens (Ratchet), Azshara, Ashenvale
    ('A', 1638): (17, 357, 406),   # Thunder Bluff -> The Barrens (Ratchet), Feralas, Stonetalon
    ('A', 1657): (141, 148),       # Darnassus -> Teldrassil (Rut'theran), Darkshore
    ('H', 1): (3, 51, 45),         # Dun Morogh -> Badlands, Searing Gorge, Arathi
    ('H', 4): (8, 33),             # Blasted Lands -> Swamp of Sorrows, STV
    ('H', 10): (33, 8),            # Duskwood -> STV, Swamp of Sorrows
    ('H', 11): (45, 3, 51),        # Wetlands -> Arathi, Badlands, Searing Gorge
    ('H', 12): (33, 46, 8),        # Elwynn Forest -> STV, Burning Steppes, Swamp of Sorrows
    ('H', 14): (1637, 17),         # Durotar -> Orgrimmar, The Barrens
    ('H', 28): (1497, 139, 267),   # Western Plaguelands -> Undercity, EPL, Hillsbrad
    ('H', 36): (267, 1497, 45),    # Alterac Mountains -> Hillsbrad, Undercity, Arathi
    ('H', 38): (3, 51),            # Loch Modan -> Badlands, Searing Gorge
    ('H', 40): (33, 8),            # Westfall -> STV, Swamp of Sorrows
    ('H', 41): (8, 33),            # Deadwind Pass -> Swamp of Sorrows, STV
    ('H', 44): (46, 8),            # Redridge -> Burning Steppes, Swamp of Sorrows
    ('H', 85): (1497, 130, 267),   # Tirisfal Glades -> Undercity, Silverpine, Hillsbrad
    ('H', 141): (331, 361),        # Teldrassil -> Ashenvale, Felwood
    ('H', 148): (331, 361),        # Darkshore -> Ashenvale, Felwood
    ('H', 215): (1638, 17),        # Mulgore -> Thunder Bluff, The Barrens
    ('H', 1519): (33, 46, 8),      # Stormwind -> STV, Burning Steppes, Swamp of Sorrows
    ('H', 1537): (3, 51),          # Ironforge -> Badlands, Searing Gorge
    ('H', 1657): (331, 361),       # Darnassus -> Ashenvale, Felwood
}

_FACTION_CODES = {'Alliance': 'A', 'Horde': 'H'}


def _finite_percent(value):
    return type(value) in (int, float) and math.isfinite(value) and 0 < value < 100


def _origin_point(position):
    if not isinstance(position, dict):
        return None
    x, y = position.get('x'), position.get('y')
    if all(type(v) in (int, float) and math.isfinite(v) and 0 <= v <= 1 for v in (x, y)):
        return (x * 100.0, y * 100.0)
    return None


def _dist_sq(a, b):
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


def _map_index(areas):
    by_map = {}
    for area_id in sorted(areas or {}):
        map_id, zone = areas[area_id]
        entry = by_map.setdefault(map_id, ([], zone))
        entry[0].append(area_id)
    return by_map


def extract_flight_masters(records, areas, continents=None, *, faction=None):
    """Extract verified outdoor flight-master NPCs from World.records."""
    if not records or not areas:
        return []
    code = None
    if faction is not None:
        code = _FACTION_CODES.get(faction)
        if code is None:
            return []
    regions = continents or {}
    hubs = []
    for (kind, entity_id), entry in sorted(records.items()):
        if kind != 'npc' or entity_id in CLASS_RESTRICTED_FLIGHT_MASTERS:
            continue
        fields = entry[0]['fields']
        flags = fields.get('npcFlags')
        if type(flags) is not int or not (flags & FLIGHT_MASTER_FLAG):
            continue
        friendly = fields.get('friendlyToFaction')
        if friendly not in ('A', 'H', 'AH'):
            continue
        if code is not None and code not in friendly:
            continue
        spawns = fields.get('spawns')
        if not isinstance(spawns, dict):
            continue
        points = [(int(area), pair) for area, group in spawns.items()
                  if ((isinstance(area, str) and area.isascii() and area.isdigit())
                      or (type(area) is int and area > 0))
                  and isinstance(group, dict)
                  for pair in group.values() if isinstance(pair, dict)]
        if len(points) != 1 or points[0][0] not in areas:
            continue
        area_id, pair = points[0]
        x, y = pair.get('1'), pair.get('2')
        if pair.get('3') or not (_finite_percent(x) and _finite_percent(y)):
            continue
        try:
            name = safe_text(fields.get('name'))
        except ValueError:
            continue
        area_entry = areas[area_id]
        if not isinstance(area_entry, (tuple, list)) or len(area_entry) != 2:
            continue
        ui_map_id, zone = area_entry
        if type(ui_map_id) is not int or not (1 <= ui_map_id <= 4294967295) or not isinstance(zone, str):
            continue
        hubs.append({
            'npc_id': entity_id,
            'name': name,
            'area_id': area_id,
            'ui_map_id': ui_map_id,
            'zone': zone,
            'x_percent': float(x),
            'y_percent': float(y),
            'faction': friendly,
            'continent': regions.get(ui_map_id),
        })
    hubs.sort(key=lambda hub: (hub['ui_map_id'], hub['npc_id']))
    return hubs


def nearest_flight_master(hubs, ui_map_id, *, point=None, areas=None, continents=None, faction=None):
    """Return (hub, in_zone) for the nearest verified faction flight master, or (None, False)."""
    if not hubs or type(ui_map_id) is not int or ui_map_id <= 0:
        return None, False
    code = None
    if faction is not None:
        code = _FACTION_CODES.get(faction)
        if code is None:
            return None, False
        hubs = [h for h in hubs if isinstance(h.get('faction'), str) and code in h['faction']]
        if not hubs:
            return None, False
    local = [hub for hub in hubs if hub['ui_map_id'] == ui_map_id]
    if local:
        if (isinstance(point, tuple) and len(point) == 2
                and all(type(v) in (int, float) and math.isfinite(v) for v in point)):
            chosen = min(local, key=lambda h: (_dist_sq((h['x_percent'], h['y_percent']), point), h['npc_id']))
        else:
            chosen = min(local, key=lambda h: h['npc_id'])
        return chosen, True

    if code is None or not areas:
        return None, False
    regions = continents or {}
    home_continent = regions.get(ui_map_id)
    by_area = {}
    for hub in hubs:
        by_area.setdefault(hub['area_id'], []).append(hub)
    area_ids, _ = _map_index(areas).get(ui_map_id, ([], None))
    for area_id in area_ids:
        for neighbor_area in NEARBY_HUB_AREAS.get((code, area_id), ()):
            candidates = by_area.get(neighbor_area)
            if not candidates:
                continue
            if home_continent is not None:
                candidates = [h for h in candidates if h['continent'] == home_continent]
            if candidates:
                return min(candidates, key=lambda h: h['npc_id']), False
    return None, False


def _hub_summary(hub, *, in_zone):
    return {
        'npcId': hub['npc_id'],
        'name': hub['name'],
        'areaId': hub['area_id'],
        'ui_map_id': hub['ui_map_id'],
        'zone': hub['zone'],
        'x_percent': hub['x_percent'],
        'y_percent': hub['y_percent'],
        'continent': hub['continent'],
        'inZone': in_zone,
    }


def _flight_pin(hub):
    prefixed = f"Flight Master - {hub['name']}"
    try:
        label = safe_text(prefixed)
    except ValueError:
        label = safe_text(hub['name'])
    step = {
        'label': label,
        'ui_map_id': hub['ui_map_id'],
        'x_percent': hub['x_percent'],
        'y_percent': hub['y_percent'],
    }
    command = prepare_route('Flight master', [step])['manual_import_text']
    return {
        'npcId': hub['npc_id'],
        'name': hub['name'],
        'zone': hub['zone'],
        'ui_map_id': hub['ui_map_id'],
        'x_percent': hub['x_percent'],
        'y_percent': hub['y_percent'],
        'command': command,
    }


def suggest_flight_legs(origin_position, stops, records, areas, continents=None, *, faction=None):
    """Build advisory cross-zone flight-leg suggestions along an ordered route."""
    if _FACTION_CODES.get(faction) is None or not stops or not records or not areas:
        return []
    hubs = extract_flight_masters(records, areas, continents, faction=faction)
    if not hubs:
        return []
    regions = continents or {}
    by_map = _map_index(areas)

    nodes = []
    pos = origin_position if isinstance(origin_position, dict) else {}
    here = pos.get('map_id')
    if type(here) is int and here > 0:
        here_zone = by_map.get(here, ([], None))[1]
        nodes.append((here, _origin_point(pos), here_zone))
    for stop in stops:
        if not isinstance(stop, dict):
            continue
        map_id = stop.get('ui_map_id')
        if type(map_id) is not int or map_id <= 0:
            continue
        x, y = stop.get('x_percent'), stop.get('y_percent')
        pt = (float(x), float(y)) if (_finite_percent(x) and _finite_percent(y)) else None
        raw_zone = stop.get('zone')
        zone = raw_zone if (isinstance(raw_zone, str) and raw_zone.strip()) else by_map.get(map_id, ([], None))[1]
        nodes.append((map_id, pt, zone))

    legs = []
    for (orig_map, orig_pt, orig_zone), (dest_map, dest_pt, dest_zone) in zip(nodes, nodes[1:]):
        if orig_map == dest_map:
            continue
        orig_hub, orig_in_zone = nearest_flight_master(
            hubs, orig_map, point=orig_pt, areas=areas, continents=regions, faction=faction
        )
        dest_hub, dest_in_zone = nearest_flight_master(
            hubs, dest_map, point=dest_pt, areas=areas, continents=regions, faction=faction
        )
        if not orig_hub or not dest_hub or orig_hub['npc_id'] == dest_hub['npc_id']:
            continue
        orig_cont = regions.get(orig_map) or orig_hub['continent']
        dest_cont = regions.get(dest_map) or dest_hub['continent']
        continent_match = (orig_cont == dest_cont) if (orig_cont and dest_cont) else None
        legs.append({
            'advisory': True,
            'label': ADVISORY_LABEL,
            'faction': faction,
            'originZone': orig_zone or orig_hub['zone'],
            'destinationZone': dest_zone or dest_hub['zone'],
            'originHub': _hub_summary(orig_hub, in_zone=orig_in_zone),
            'destinationHub': _hub_summary(dest_hub, in_zone=dest_in_zone),
            'continentMatch': continent_match,
            'originContinent': orig_cont,
            'destinationContinent': dest_cont,
            'mapPin': _flight_pin(orig_hub),
        })
        if len(legs) >= MAX_LEGS:
            break
    return legs


def suggest_flight(origin_position, stops, records, areas, continents=None, *, faction=None):
    """Return the first actionable advisory cross-zone flight suggestion, or None."""
    legs = suggest_flight_legs(
        origin_position, stops, records, areas, continents, faction=faction
    )
    return legs[0] if legs else None
