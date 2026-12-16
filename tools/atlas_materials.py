"""Local AtlasLoot Classic Forever v1.3.5 gear recipes and their ingredients."""
from collections import Counter
import re

from tools.forever_world import bounded_read, digest


SHA = 'a38626708966f30e90603825ac7fe09cb8696d36ec586d81310be068cb068718'
# AtlasLoot PROFESSION_NAME to the Forever catalogue's WoWSims profession enum.
PROFESSIONS = {2: 2, 3: 8, 4: 1, 5: 5, 7: 9, 8: 11, 9: 4, 10: 3, 12: 10, 15: 6}
ROW = re.compile(
    r'\[(\d+)\] = \{ (\d+), (\d+), (\d+), \d+, \d+, '
    r'\{ (\d+(?:, \d+)*) \}, \{ (\d+(?:, \d+)*) \}(?:, (\d+))? \},?'
)


def reference(addons):
    try:
        raw = bounded_read(addons/'AtlasLootClassic/Data/Profession.lua', 512*1024)
    except (OSError, ValueError):
        return b''
    return raw if digest(raw) == SHA else b''


def recipes(raw, view, snapshot, world):
    return plan(raw, view, snapshot, world)[0]


def plan(raw, view, snapshot, world, saved=()):
    """Match gear by spell and components by unique output. Neither proves ownership."""
    if not raw or digest(raw) != SHA:
        return [], []
    # CLASSIC includes the Forever Classic additions. BCC and WRATH are separate.
    table = raw.decode('utf-8').split('PROFESSION_DATA.CLASSIC = {', 1)[1].split('\n}', 1)[0]
    rows = {}
    makers = {}
    for line in table.splitlines():
        line = line.strip()
        # Count even unsupported alternatives before accepting a unique maker.
        header = re.match(r'\[(\d+)\] = \{ (\d+),', line)
        if not header:
            continue
        spell, output = map(int, header.groups())
        makers[output] = None if output in makers else spell
        match = ROW.fullmatch(line)
        if not match:
            rows[spell] = None
            continue
        job, rank = int(match[3]), int(match[4])
        quantity = int(match[7] or 1)
        ids = list(map(int, match[5].split(', ')))
        counts = list(map(int, match[6].split(', ')))
        if (spell in rows or len(ids) != len(counts) or len(ids) != len(set(ids))
                or min(ids + counts) < 1 or job not in PROFESSIONS or quantity < 1):
            rows[spell] = None
            continue
        rows[spell] = output, PROFESSIONS[job], rank, dict(zip(ids, counts)), quantity

    bags = snapshot['sections'].get('bags')
    stock = Counter()
    for bag in (bags or {}).values():
        for stack in bag.values():
            stock[stack['item_id']] += stack['count']
    def item_name(key):
        record = world.records.get(('item', key)) if world else None
        return record[0]['fields']['name'] if record else f'Item #{key}'

    def recipe(spell, name):
        output, profession, rank, ingredients, _ = rows[spell]
        materials = [dict(id=key, name=item_name(key), need=need,
                          have=stock[key] if bags is not None else None)
                     for key, need in ingredients.items()]
        return dict(id=spell, output_item_id=output, name=name,
                    profession=profession, rank=rank, materials=materials)

    result = {}
    for slot in view.get('slots', []):
        for item in slot['choices']:
            for source in item.get('sources', []):
                if source['kind'] != 'crafted':
                    continue
                detail = source['detail']
                spell = detail.get('spellId')
                row = rows.get(spell)
                if not row or row[:2] != (item['item_id'], detail.get('profession')):
                    continue
                result[spell] = recipe(spell, item['name'])

    gear = list(result.values())
    pending = [m['id'] for r in [*gear, *saved] for m in r['materials']]
    seen = set()
    components = []
    budget = 256
    for key in pending:
        if key in seen:
            continue
        seen.add(key)
        spell = makers.get(key)
        row = rows.get(spell)
        if not row or len(row[3]) > budget:
            continue
        component = recipe(spell, item_name(key))
        component['yield_min'] = row[4]
        components.append(component)
        budget -= len(component['materials'])
        pending.extend(m['id'] for m in component['materials'])
    return gear, components
