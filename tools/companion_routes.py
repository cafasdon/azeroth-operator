"""Saved turn-in leads from two pinned Forever references. Never drives the game."""
from collections import defaultdict
import math
from pathlib import Path
import re

from tools.forever_world import PIN, World, bounded_read, digest
from tools.tomtom_route import prepare_route, safe_text


# QuestieDB 1.0.13, Forever build 1.60.1.69893. Read the direct map table
# only. The separate override table includes non-native dungeon aliases.
MAP_SHA = '4964def0918a8cddef6c5f8292526a076b2afe73ea58f178f68a78e35bec39e3'
MAX_QUESTS = 32


# QuestieDB Forever uses the Era entrance table before expansion overrides.
DUNGEON_SHA = 'e2291c9f55d366957ca47cc4e7e744a7d1ab84ce421bc116417848b14039b5c9'
# Classic and Forever dungeon and raid area IDs from the pinned world zone enumeration.
INSTANCE_AREAS = {209,491,717,718,719,721,722,796,1176,1337,1477,1581,1583,1584,
                  1977,2017,2057,2100,2159,2437,2557,2677,2717,3428,3429,3456,
                  16544,16611,16732,16919}


def _dungeon_table(addons):
    data = bounded_read(addons/'QuestieDB/support/Forever/Zones/dungeons.lua', 64 * 1024)
    if digest(data) != DUNGEON_SHA:
        raise ValueError('Unexpected dungeon map')
    return data.decode().split('local dungeons = {', 1)[1].split('\n}', 1)[0]


def dungeon_entrances(addons, areas):
    """Read fixed outdoor approaches only. Never execute the add-on Lua."""
    try:
        table = _dungeon_table(addons)
    except (OSError, ValueError):
        return {}
    result = {}
    for row in table.splitlines():
        match = re.match(r'\s*\[(\d+)\] = \{"([^"]+)",(?:nil|\{[\d, ]*\}),\d+,\{(.+)\}\},', row)
        if not match or int(match[1]) not in INSTANCE_AREAS:
            continue
        area, name, points = match.groups()
        for index, (parent, x, y) in enumerate(re.findall(r'\{(\d+),\s*([\d.]+),\s*([\d.]+)\}', points)):
            if int(parent) not in areas:
                continue
            map_id, zone = areas[int(parent)]
            x, y = float(x), float(y)
            if not (0 < x < 100 and 0 < y < 100):
                continue
            point = dict(label=name, ui_map_id=map_id, x_percent=x, y_percent=y)
            command = prepare_route('Entrance', [point])['manual_import_text']
            result[f'd{area}_{index}'] = dict(area=int(area), name=name, spot=[zone,map_id,x,y,command])
    return result


def _areas(path):
    data = bounded_read(path, 64 * 1024)
    if digest(data) != MAP_SHA:
        raise ValueError('Unexpected zone map')
    direct = data.decode().split('ZoneDB.private.uiMapIdToAreaId = [[return {', 1)[1].split('}]]', 1)[0]
    rows = re.findall(r'\[(\d+)\] = (\d+), -- ([^\r\n]+)', direct)
    return {int(area): (int(map_id), name) for map_id, area, name in rows}


def _contact(records, areas, quest_id, title):
    record = records.get(('quest', quest_id))
    if not record or not title or record[2] != ' '.join(title.casefold().split()):
        return None, 'quest_id_or_title_mismatch'
    fields = record[0]['fields']
    finishers = fields.get('finishedBy') or {}
    targets = [(kind, target) for kind, values in finishers.items() for target in values.values()]
    if len(targets) != 1 or targets[0][0] not in ('1', '2'):
        return None, 'missing_or_multiple_contacts'
    kind, entity = targets[0]
    kind = 'npc' if kind == '1' else 'object'
    target = records.get((kind, entity))
    if not target or quest_id not in (target[0]['fields'].get('questEnds') or {}).values():
        return None, 'unconfirmed_contact'
    return _position(target,areas,kind,entity)


def _position(target,areas,kind,entity):
    contact = target[0]['fields']
    points = [(int(area), pair) for area, group in (contact.get('spawns') or {}).items()
              for pair in group.values()]
    if len(points) != 1 or points[0][0] not in areas:
        return None, 'ambiguous_or_unmapped_spawn'
    area, pair = points[0]
    x, y = pair.get('1'), pair.get('2')
    if pair.get('3') or not all(type(n) in (int, float) and 0 < n < 100 for n in (x, y)):
        return None, 'invalid_coordinates'
    map_id, zone = areas[area]
    try:
        label = safe_text(contact['name'])
    except ValueError:
        return None, 'unsupported_label'
    return dict(label=label, ui_map_id=map_id, zone=zone, x_percent=x, y_percent=y,
                kind=kind, entity_id=entity, quests=[]), None


def gear_pins(views,world_path,addon_root):
    """Cross-check exact catalogue and provider names, IDs and acquisition relation."""
    try:
        areas=_areas(addon_root/'QuestieDB/support/Forever/Zones/uiMapIdToAreaId.lua')
        records=World(world_path).records
    except (ValueError,OSError):
        return {}
    pins={}
    for view in views:
        for slot in view.get('slots',[]):
            for candidate in slot['choices']:
                item=records.get(('item',candidate['item_id']))
                if not item or item[0]['fields']['name']!=candidate['name']:
                    continue
                for entry in candidate['sources']:
                    relation={'drop':'npcDrops','soldBy':'vendors'}.get(entry['kind'])
                    npc=entry.get('detail',{}).get('npcId')
                    target=records.get(('npc',npc))
                    if not target or not relation or npc not in (item[0]['fields'].get(relation) or {}).values():
                        continue
                    if target[0]['fields']['name']!=(entry.get('npc') or entry['detail'].get('npcName')):
                        continue
                    if not (target[0]['fields'].get('spawns') or {}).get(str(entry['detail'].get('zoneId'))):
                        continue
                    spot,reason=_position(target,areas,'npc',npc)
                    if reason:
                        continue
                    step={k:spot[k] for k in ('label','ui_map_id','x_percent','y_percent')}
                    step['command']=prepare_route('Gear source',[step])['manual_import_text']
                    step['zone']=spot['zone']
                    pins[f"{candidate['item_id']}/{npc}"]=step
    return pins


def _continents(world_path, areas):
    rel = 'src/corrections/enum/zones.lua'
    try:
        data = bounded_read(world_path.parent / 'pinned-source' / rel, 128 * 1024)
    except (OSError, ValueError):
        return {}
    if digest(data) != PIN['source_files'][rel]:
        return {}
    text = data.decode()
    continents = {}
    sections = (
        ('-- Eastern Kingdoms: outdoor zones', 'Eastern Kingdoms'),
        ('-- Kalimdor: outdoor zones', 'Kalimdor'),
        ('-- Forever: Riverglades', 'Eastern Kingdoms'),
        ('-- Forever: Zephras Isle', 'Zephras Isle'),
        ("-- Forever: Darkspear Islands and Shen'dralas", 'Kalimdor'),
        ('-- Forever: Mount Hyjal subareas', 'Kalimdor'),
    )
    for marker, name in sections:
        if marker in text:
            block = text.split(marker, 1)[1].split('--', 1)[0]
            for area in re.findall(r'= (\d+),', block):
                if int(area) in areas:
                    continents[areas[int(area)][0]] = name
    if 616 in areas:
        continents[areas[616][0]] = 'Kalimdor'
    return continents


def _order(stops, position, continents):
    zones = defaultdict(list)
    for stop in stops:
        stop['continent'] = continents.get(stop['ui_map_id'])
        zones[stop['ui_map_id']].append(stop)
    pos = position if isinstance(position, dict) else {}
    here = pos.get('map_id')
    home = continents.get(here)
    x, y = pos.get('x'), pos.get('y')
    origin = (x * 100, y * 100) if all(
        isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
        for v in (x, y)
    ) else None
    def zone_priority(z):
        region = continents.get(z)
        return (z != here, not (home and region == home), region is None,
                region or '', -sum(len(s['quests']) for s in zones[z]), z)
    for zone in sorted(zones, key=zone_priority):
        point = origin if zone == here else None
        remaining = zones[zone]
        while remaining:
            def priority(s):
                distance = ((s['x_percent'] - point[0])**2 + (s['y_percent'] - point[1])**2
                            if point else 0)
                return distance, -len(s['quests']), s['kind'], s['entity_id']
            selected = min(remaining, key=priority)
            remaining.remove(selected)
            point = selected['x_percent'], selected['y_percent']
            yield selected


def routes(snapshot, world_path, addon_root=None):
    sections = snapshot['sections']
    quests = sections.get('quests', {})
    ready = sorted((int(k), q) for k, q in quests.items()
                   if q.get('ready_for_turn_in') is True and q.get('failed') is not True)
    result = dict(status='no_ready_quests' if 'quests' in sections else 'no_quest_observation',
                  ready_count=len(ready), truncated=len(ready) > MAX_QUESTS, steps=[], unresolved=[],
                  manual_import_text='', draft_only=True, native_coordinates_verified=False,
                  world_sha256=PIN['cache_sha256'], map_sha256=MAP_SHA,
                  ordering='Saved zone first. Group by known continent and turn-in count. Approximate nearest stop within each zone.',
                  instructions='Review each pin before manual /ttpaste. Travel, availability and arrow order are unverified.')
    if snapshot.get('client', {}).get('family') != 'forever':
        return dict(result, status='unsupported_client')
    if not ready:
        return result
    world_path = Path(world_path)
    root = Path(addon_root) / 'QuestieDB' if addon_root else world_path.parent / 'pinned-source'
    try:
        areas = _areas(root / 'support/Forever/Zones/uiMapIdToAreaId.lua')
    except (ValueError, OSError):
        return dict(result, status='zone_map_missing_or_changed')
    try:
        world = World(world_path)
    except (ValueError, OSError):
        return dict(result, status='world_missing_or_changed')
    grouped = {}
    saved = sections.get('quest_giver_references', {}).get('entries', {})
    for quest_id, quest in ready[:MAX_QUESTS]:
        contact, reason = _contact(world.records, areas, quest_id, quest.get('title'))
        finishers = saved.get(str(quest_id), {}).get('finished_by')
        if contact and finishers is not None:
            observed = {(kind, int(key)) for kind, group in finishers.items() for key in group['entries']}
            if observed != {(contact['kind']+'s', contact['entity_id'])}:
                reason = 'saved_finisher_conflict'
        if reason:
            result['unresolved'].append(dict(id=quest_id, reason=reason))
            continue
        key = contact['kind'], contact['entity_id']
        grouped.setdefault(key, contact)['quests'].append(dict(id=quest_id, title=world.records['quest', quest_id][0]['fields']['name']))
    stops = list(_order(grouped.values(), sections.get('player_map_position') or {}, _continents(world_path, areas)))
    if not stops:
        return dict(result, status='no_verified_reference')
    pins = [{key: s[key] for key in ('label', 'ui_map_id', 'x_percent', 'y_percent')} for s in stops]
    draft = prepare_route('Quest turn-ins', pins, mode='all_pins')
    for step, command in zip(stops, draft['manual_import_text'].splitlines(), strict=True):
        step['command'] = command
    return dict(result, status='draft', steps=stops, manual_import_text=draft['manual_import_text'])
