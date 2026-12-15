"""Resolve saved quest objectives against the pinned Forever reference."""
from tools.tomtom_route import prepare_route


def _values(row, key):
    return (row.get(key) or {}).values()


def _pin(fields, areas, here):
    # Use an actual listed point near the group centre, never a synthetic coordinate.
    groups = []
    for area, pairs in (fields.get('spawns') or {}).items():
        if int(area) not in areas:
            continue
        map_id, zone = areas[int(area)]
        points = [(p.get('1'), p.get('2')) for p in pairs.values() if not p.get('3')
                  and all(type(p.get(k)) in (int,float) and 0 < p[k] < 100 for k in ('1','2'))]
        if points:
            groups.append((map_id != here, -len(points), map_id, zone, points))
    if not groups:
        return
    _, _, map_id, zone, points = min(groups)
    cx, cy = (sum(axis)/len(points) for axis in zip(*points))
    x, y = min(points, key=lambda p: (p[0]-cx)**2+(p[1]-cy)**2)
    step = dict(label=fields['name'], ui_map_id=map_id, x_percent=x, y_percent=y)
    try:
        command = prepare_route('Quest objective', [step])['manual_import_text']
    except ValueError:
        return
    return dict(step, zone=zone, command=command)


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
        tasks = [(kind, r.get('1')) for k,kind in [('1','npc'),('2','object'),('3','item')]
                 for r in _values(objectives,k)]
        for group in _values(objectives,'5'):
            tasks.extend(('npc', i) for i in _values(group,'1'))
        for kind, entity in tasks[:12]:
            target = fields(kind,entity)
            if not target:
                continue
            row = next((r for r in entry['targets'] if r['name']==target['name'] and r['kind']==kind),None)
            if not row:
                row = dict(name=target['name'], kind=kind, sources=[])
                entry['targets'].append(row)
            for verb, src in leads(kind,entity):
                if not src or len(row['sources'])>=6:
                    continue
                point = None if verb in ('Quest reward','Open') else _pin(src, areas, here)
                label = verb+' · '+src['name']
                if any(r['label']==label and pins.get(r['pin'])==point for r in row['sources']):
                    continue
                pin = None
                if point and len(pins)<120:
                    pin = 'quest'+str(len(pins))
                    pins[pin] = point
                row['sources'].append(dict(label=label,pin=pin))
                if len(row['sources'])>=6:
                    break
    return sorted(result,key=lambda r:(not r['failed'],r['title'])), pins
