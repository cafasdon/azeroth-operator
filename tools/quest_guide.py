"""Resolve saved quest objectives against the pinned Forever reference."""
import re

from tools.tomtom_route import prepare_route


def _values(row, key):
    return (row.get(key) or {}).values()


def _origin(position):
    if all(type(position.get(k)) in (int,float) and 0<=position[k]<=1 for k in ('x','y')):
        return (100*position['x'],100*position['y'])


def _distance(point, origin):
    return (point[0]-origin[0])**2+(point[1]-origin[1])**2


def _spawn_groups(fields, areas):
    # Never send the player to a synthetic coordinate.
    for area, pairs in (fields.get('spawns') or {}).items():
        if int(area) not in areas:
            continue
        map_id, zone = areas[int(area)]
        points = [(p.get('1'), p.get('2')) for p in pairs.values() if not p.get('3')
                  and all(type(p.get(k)) in (int,float) and 0 < p[k] < 100 for k in ('1','2'))]
        if points:
            yield map_id, zone, points


def _pin(fields, areas, here, title='Quest objective', continents=None, *, position=None, atlas=None):
    groups = []
    regions = continents or {}
    home = regions.get(here)
    for map_id, zone, points in _spawn_groups(fields, areas):
        priority = 0 if map_id == here else 1 if home and regions.get(map_id) == home else 2
        groups.append((priority, -len(points), map_id, zone, points))
        if atlas is not None:
            atlas.setdefault(map_id, (zone, {}))[1].update(dict.fromkeys(points))
    if not groups:
        return
    _, _, map_id, zone, points = min(groups)
    cx, cy = (sum(axis)/len(points) for axis in zip(*points))
    origin = _origin(position) if position and map_id == here else None
    x, y = min(points, key=lambda p: _distance(p, origin or (cx,cy)))
    step = dict(label=fields['name'], ui_map_id=map_id, x_percent=x, y_percent=y)
    try:
        command = prepare_route(title, [step])['manual_import_text']
    except ValueError:
        return
    pin = dict(step, zone=zone, command=command)
    if position is not None:
        # Spread fallback points across the listed area, ignoring near duplicates.
        selected = [(x,y)]
        # Keep labels apart even when the inset spans twice the search radius.
        minimum = max(1, max(_distance(p,(x,y)) for p in points) * .04)
        for _ in range(3):
            distance, candidate = max((min(_distance(p,q) for q in selected),p) for p in points)
            if distance < minimum:
                break
            selected.append(candidate)
        pin['spots'] = selected[1:]
    return pin


def named_counters(entry, category, saved, total):
    """Match an entire category by distinct explicit quantities, never by row order."""
    targets = [t for t in entry['targets'] if t['category'] == category]
    if total < 2 or len(saved) != total or len(targets) != total:
        return {}
    by_count = {}
    for row in saved:
        need, have = row.get('required'), row.get('fulfilled')
        if (type(need) is not int or not 1 <= need <= 9999999 or need in by_count
                or type(have) is not int or not 0 <= have <= need
                or row.get('finished') is not (have == need)):
            return {}
        by_count[need] = row
    text = '\n'.join(entry['instructions']).casefold()
    result = {}
    for target in targets:
        name = target['name'].casefold()
        if not name or ' or ' in name:
            return {}
        # Require a complete noun phrase, not e.g. "6 Boar Tusks" for "Boar".
        pattern = (r'(?<![\w.,/+-])([1-9][0-9]{0,6})\s+' + re.escape(name)
                   + r's?(?=$|[,.;:!?]|\s+(?:and|or|in|at|for|to|from|near|within)\b)')
        matches = re.findall(pattern, text)
        if len(matches) != 1 or int(matches[0]) not in by_count:
            return {}
        result[name] = by_count.pop(int(matches[0]))
    return result


def classify(entry, categories):
    obj_count = categories.count('object')
    npc_count = categories.count('monster')
    obj_saved = [o for o in entry['progress'] if o.get('kind') == 'object']
    monster_saved = [o for o in entry['progress'] if o.get('kind') == 'monster']
    if obj_count and not obj_saved and len(monster_saved) == npc_count + obj_count:
        categories = ['monster' if c == 'object' else c for c in categories]
        for target in entry['targets']:
            if target['category'] == 'object':
                target['category'] = 'monster'
    for category in ('item', 'monster', 'object'):
        saved = [o for o in entry['progress'] if o.get('kind') == category]
        named = named_counters(entry, category, saved, categories.count(category))
        for target in entry['targets']:
            if target['category'] != category:
                continue
            if not saved or len(saved) != categories.count(category):
                continue
            if named:
                counter = named[target['name'].casefold()]
                target.update(state='done' if counter['finished'] else 'open',
                              categoryCount=len(saved), requiredCount=counter['required'],
                              remaining=counter['required'] - counter['fulfilled'])
            elif all(o.get('finished') is True for o in saved):
                target['state'] = 'done'
            elif all(o.get('finished') is False and
                     (o.get('required') is None or
                      (o.get('fulfilled') or 0) < o['required']) for o in saved):
                target['state'] = 'open'
                # A live route can check the entire category, never a guessed counter index.
                target['categoryCount'] = len(saved)
                if len(saved) == 1:
                    o = saved[0]
                    if o.get('required') and o.get('fulfilled') is not None:
                        target['remaining'] = o['required'] - o['fulfilled']


def itinerary(snapshot, entries, pins, continents=None):
    # Select one candidate per unfinished objective.
    from tools.companion_routes import _order
    from tools.tomtom_route import MAX_STEPS
    position = snapshot['sections'].get('player_map_position') or {}
    here = position.get('map_id')
    origin = _origin(position)
    grouped = {}
    for q in entries:
        if not q['matched'] or q['failed'] or not q['readiness_known']:
            continue
        for target in q['targets']:
            if target['state'] != 'open':
                continue
            candidates = [pins[s['pin']] for s in target['sources'] if s['pin'] in pins]
            if not candidates:
                continue
            def priority(point):
                local = point['ui_map_id']==here
                distance = ((point['x_percent']-origin[0])**2+(point['y_percent']-origin[1])**2
                            if local and origin else 0)
                regions = continents or {}
                return not local, not (regions.get(here) and regions.get(point['ui_map_id'])==regions[here]), distance
            pin = min(candidates,key=priority)
            key = tuple(pin[k] for k in ('ui_map_id','x_percent','y_percent','label'))
            step = grouped.setdefault(key, dict(pin, kind='objective',entity_id=len(grouped),quests=[]))
            step['spots'] = [p for p in step.get('spots',[]) if p in pin.get('spots',[])]
            step['quests'].append(dict(id=q['id'],title=q['title'],target=target['name'],
                                       category=target.get('category'),categoryCount=target.get('categoryCount'),
                                       remaining=target.get('remaining'), requiredCount=target.get('requiredCount')))
    steps = list(_order(grouped.values(), position, continents or {}))
    route = steps[:MAX_STEPS]
    while route:
        points = [{k:s[k] for k in ('label','ui_map_id','x_percent','y_percent')} for s in route]
        try:
            text = prepare_route('Quest objectives', points, mode='all_pins')['manual_import_text']
        except ValueError as error:
            if 'transport budget' not in str(error):
                raise
            route.pop()
            continue
        for step, command in zip(route,text.splitlines(),strict=True):
            step['command'] = command
            step['alternatives'] = []
            spots = step.pop('spots', [])
            last = (step['x_percent'],step['y_percent'])
            while spots:
                last = min(spots,key=lambda p:_distance(p,last))
                spots.remove(last)
                other = dict(label=step['label'],ui_map_id=step['ui_map_id'],x_percent=last[0],y_percent=last[1])
                other['command'] = prepare_route('Quest search', [other])['manual_import_text']
                step['alternatives'].append(other)
        break
    return dict(steps=route, extra=len(steps)-len(route), here=here, origin=origin)


def guide(snapshot, world, areas, continents=None):
    sections = snapshot['sections']
    opposite = {'Horde':'A','Alliance':'H'}.get(sections.get('stats',{}).get('faction'))
    position = sections.get('player_map_position') or {}
    here = position.get('map_id')
    origin = _origin(position)
    regions = continents or {}
    def priority(source):
        point = source['point']
        if not point:
            return (3,0)
        zone = point['ui_map_id']
        if zone == here:
            return (0,_distance((point['x_percent'],point['y_percent']),origin) if origin else 0)
        return (1 if regions.get(here) and regions.get(zone)==regions[here] else 2,0)
    def fields(kind, key):
        row = world.records.get((kind, key)) if world else None
        return row[0]['fields'] if row else {}

    def leads(kind, key):
        target = fields(kind, key)
        if kind != 'item':
            yield 'Look for', target
            return
        for rel, verb, source in (('objectDrops','Gather from','object'),('vendors','Buy from','npc'),
                                  ('questRewards','Quest reward','quest'),('itemDrops','Open','item'),
                                  ('npcDrops','Loot from','npc')):
            for entity in _values(target, rel):
                src = fields(source, entity)
                if rel!='vendors' or not opposite or src.get('friendlyToFaction')!=opposite:
                    yield verb, src

    result = []
    pins = {}
    for key, q in sections.get('quests', {}).items():
        if q.get('ready_for_turn_in') and not q.get('failed'):
            continue
        ref = world.records.get(('quest', int(key))) if world else None
        match = bool(ref and ref[2] and ref[2] == ' '.join(q.get('title','').casefold().split()))
        record = ref[0]['fields'] if match else {}
        entry = dict(id=int(key), readiness_known=type(q.get("ready_for_turn_in")) is bool, title=record.get('name', 'Quest #'+key), failed=bool(q.get('failed')),
                     instructions=list(_values(record,'objectivesText'))[:4], targets=[],
                     progress=[{k:o[k] for k in ('kind','fulfilled','required','finished') if k in o}
                               for o in _values(q,'objectives')], matched=match)
        result.append(entry)
        if q.get('failed'):
            continue
        objectives = record.get('objectives') or {}
        tasks = [(kind,[r.get('1')]) for k,kind in [('1','npc'),('2','object'),('3','item')]
                 for r in _values(objectives,k)]
        for group in _values(objectives,'5'):
            tasks.append(('npc',list(_values(group,'1'))))
        categories = ['item' if kind=='item' else 'object' if kind=='object' else 'monster' for kind,_ in tasks]
        for index,(kind,entities) in enumerate(tasks[:12]):
            targets = [(key,fields(kind,key)) for key in entities if fields(kind,key)]
            if not targets:
                continue
            name = ' or '.join(dict.fromkeys(src['name'] for _,src in targets))
            row = dict(name=name, kind=kind, sources=[], category=categories[index],
                       state='check', ids=[key for key,_ in targets])
            entry['targets'].append(row)
            seen = set()
            for verb, src in (lead for entity,_ in targets for lead in leads(kind,entity)):
                if not src:
                    continue
                point = None if verb in ('Quest reward','Open') else _pin(src, areas, here, continents=continents, position=position)
                label = verb+' · '+src['name']
                marker = (label,point and point['command'])
                if marker in seen:
                    continue
                seen.add(marker)
                row['sources'].append(dict(label=label,point=point))
            row['sources'].sort(key=priority)
            del row['sources'][6:]
        classify(entry, categories)
    # Give each open target a mapped lead before spending pins on alternatives.
    pending = []
    for entry in result:
        for target in entry['targets']:
            alternative = 0
            for source in target['sources']:
                point = source.pop('point')
                source['pin'] = None
                if point:
                    active = entry['readiness_known'] and target['state']=='open'
                    pending.append((not active, alternative, source, point))
                    alternative += 1
    by_command = {}
    for _, _, source, point in sorted(pending,key=lambda row:row[:2]):
        command = point['command']
        if command not in by_command and len(pins)<120:
            key = 'quest'+str(len(pins))
            by_command[command] = key
            pins[key] = point
        source['pin'] = by_command.get(command)
        if source['pin']:
            shared = pins[source['pin']]
            shared['spots'] = [p for p in shared['spots'] if p in point['spots']]
    return sorted(result,key=lambda r:(not r['failed'],r['title'])), pins
