"""Local AtlasLoot Classic Forever v1.3.5 ingredients for catalogue gear only."""
from collections import Counter
import re

from tools.forever_world import bounded_read, digest


SHA = 'a38626708966f30e90603825ac7fe09cb8696d36ec586d81310be068cb068718'
# AtlasLoot PROFESSION_NAME to the Forever catalogue's WoWSims profession enum.
PROFESSIONS = {2: 2, 3: 8, 4: 1, 5: 5, 7: 9, 8: 11, 9: 4, 10: 3, 12: 10, 15: 6}
ROW = re.compile(
    r'\[(\d+)\] = \{ (\d+), (\d+), (\d+), \d+, \d+, '
    r'\{ (\d+(?:, \d+)*) \}, \{ (\d+(?:, \d+)*) \}(?:, \d+)? \},?'
)


def reference(addons):
    try:
        raw = bounded_read(addons/'AtlasLootClassic/Data/Profession.lua', 512*1024)
    except (OSError, ValueError):
        return b''
    return raw if digest(raw) == SHA else b''


def recipes(raw, view, snapshot, world):
    """One craft per output. Reference rows never establish learned status."""
    if not raw or digest(raw) != SHA:
        return []
    # CLASSIC includes the Forever Classic additions. BCC and WRATH are separate.
    table = raw.decode('utf-8').split('PROFESSION_DATA.CLASSIC = {', 1)[1].split('\n}', 1)[0]
    rows = {}
    for line in table.splitlines():
        match = ROW.fullmatch(line.strip())
        if not match:
            continue
        spell, output, job, rank = map(int, match.groups()[:4])
        ids = list(map(int, match[5].split(', ')))
        counts = list(map(int, match[6].split(', ')))
        if (spell in rows or len(ids) != len(counts) or len(ids) != len(set(ids))
                or min(ids + counts) < 1 or job not in PROFESSIONS):
            rows[spell] = None
            continue
        rows[spell] = output, PROFESSIONS[job], rank, dict(zip(ids, counts))

    bags = snapshot['sections'].get('bags')
    stock = Counter()
    for bag in (bags or {}).values():
        for stack in bag.values():
            stock[stack['item_id']] += stack['count']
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
                output, profession, rank, ingredients = row
                materials = []
                for key, need in ingredients.items():
                    record = world.records.get(('item', key)) if world else None
                    name = record[0]['fields']['name'] if record else f'Item #{key}'
                    materials.append(dict(id=key, name=name, need=need,
                                          have=stock[key] if bags is not None else None))
                result[spell] = dict(id=spell, output_item_id=output, name=item['name'],
                                     profession=profession, rank=rank, materials=materials)
    return list(result.values())
