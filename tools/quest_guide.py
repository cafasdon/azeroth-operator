"""Resolve saved quest objectives against the pinned Forever reference."""
from tools.tomtom_route import prepare_route


def _values(row, key):
    return (row.get(key) or {}).values()


def _pin(fields, areas, here, title='Quest objective', continents=None):
    # Use an actual listed point near the group centre, never a synthetic coordinate.
    groups = []
    regions = continents or {}
    home = regions.get(here)
    for area, pairs in (fields.get('spawns') or {}).items():
        if int(area) not in areas:
            continue
        map_id, zone = areas[int(area)]
        points = [(p.get('1'), p.get('2')) for p in pairs.values() if not p.get('3')
                  and all(type(p.get(k)) in (int,float) and 0 < p[k] < 100 for k in ('1','2'))]
        if points:
            priority = 0 if map_id == here else 1 if home and regions.get(map_id) == home else 2
            groups.append((priority, -len(points), map_id, zone, points))
    if not groups:
        return
    _, _, map_id, zone, points = min(groups)
    cx, cy = (sum(axis)/len(points) for axis in zip(*points))
    x, y = min(points, key=lambda p: (p[0]-cx)**2+(p[1]-cy)**2)
    step = dict(label=fields['name'], ui_map_id=map_id, x_percent=x, y_percent=y)
    try:
        command = prepare_route(title, [step])['manual_import_text']
    except ValueError:
        return
    return dict(step, zone=zone, command=command)


def classify(entry, categories):
    # Saved counters lack IDs. Only attach counts for one-to-one categories.
    for category in ('item', 'monster'):
        saved = [o for o in entry['progress'] if o.get('kind') == category]
        for target in entry['targets']:
            if target['category'] != category:
                continue
            if not saved or len(saved) != categories.count(category):
                continue
            if all(o.get('finished') is True for o in saved):
                target['state'] = 'done'
            elif all(o.get('finished') is False and
                     (o.get('required') is None or
                      (o.get('fulfilled') or 0) < o['required']) for o in saved):
                target['state'] = 'open'
                if len(saved) == 1:
                    o = saved[0]
                    if o.get('required') and o.get('fulfilled') is not None:
                        target['remaining'] = o['required'] - o['fulfilled']


def itinerary(snapshot, entries, pins, continents=None):
    # Select one candidate per unfinished objective.
    from tools.companion_routes import _order
    from tools.tomtom_route import MAX_STEPS
    position = snapshot['sections'].get('player_map_position', {})
    here = position.get('map_id')
    origin = None
    if all(type(position.get(k)) in (int,float) and 0<=position[k]<=1 for k in ('x','y')):
        origin = (100*position['x'],100*position['y'])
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
                return not local, distance
            pin = min(candidates,key=priority)
            key = tuple(pin[k] for k in ('ui_map_id','x_percent','y_percent','label'))
            step = grouped.setdefault(key, dict(pin, kind='objective',entity_id=len(grouped),quests=[]))
            step['quests'].append(dict(id=q['id'],title=q['title'],target=target['name'],
                                       remaining=target.get('remaining')))
    steps = list(_order(grouped.values(), position if origin else {}, continents or {}))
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
        break
    return dict(steps=route, extra=len(steps)-len(route), here=here)


def guide(snapshot, world, areas):
    sections = snapshot['sections']
    opposite = {'Horde':'A','Alliance':'H'}.get(sections.get('stats',{}).get('faction'))
    here = sections.get('player_map_position', {}).get('map_id')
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
        categories = ['item' if kind=='item' else 'monster' for kind,_ in tasks]
        for index,(kind,entities) in enumerate(tasks[:12]):
            targets = [(key,fields(kind,key)) for key in entities if fields(kind,key)]
            if not targets:
                continue
            name = ' or '.join(dict.fromkeys(src['name'] for _,src in targets))
            row = dict(name=name, kind=kind, sources=[], category=categories[index],
                       state='check', ids=[key for key,_ in targets])
            entry['targets'].append(row)
            for verb, src in (lead for entity,_ in targets for lead in leads(kind,entity)):
                if not src or len(row['sources'])>=6:
                    continue
                point = None if verb in ('Quest reward','Open') else _pin(src, areas, here)
                label = verb+' · '+src['name']
                if any(r['label']==label and r['point']==point for r in row['sources']):
                    continue
                row['sources'].append(dict(label=label,point=point))
                if len(row['sources'])>=6:
                    break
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
    return sorted(result,key=lambda r:(not r['failed'],r['title'])), pins
