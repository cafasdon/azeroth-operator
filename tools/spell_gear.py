"""Independent caster swaps against the exact saved equipment at this level."""
from pathlib import Path

from tools import upgrade_finder


CATALOGUE = Path(__file__).resolve().parents[1] / 'local-data/forever/catalogue.json'
SLOTS = (1, 2, 3, 15, 5, 9, 10, 6, 7, 8)


def _observed(stats):
    # WoWSims Forever sim/core/mana.go. Assume both totals exceed 20 Intellect.
    mana = stats.get('ITEM_MOD_MANA_SHORT', 0) + 15 * stats.get('ITEM_MOD_INTELLECT_SHORT', 0)
    power = stats.get('ITEM_MOD_SPELL_POWER_SHORT', 0) + stats.get('ITEM_MOD_SPELL_DAMAGE_DONE_SHORT', 0)
    return mana, power, stats.get('ITEM_MOD_MANA_REGENERATION_SHORT', 0)


def choices(snapshot, views):
    """Use fixed base variants only. Leave rating, school bonuses and procs unmodelled."""
    sections = snapshot['sections']
    level = sections['stats']['level']
    levels = views.get('caster', {}).get('levels', {})
    view = levels.get(str(level), levels.get(level, {}))
    if (view.get('status') != 'compared' or view.get('target_level') != level
            or 'equipment' not in sections):
        return []
    # Finder scores do not include spell damage or MP5. Retrieve the same
    # pinned catalogue variant and use the proto/common.proto Stat numbers.
    # The finder already succeeded. A failed second read must abort publication.
    catalogue, _ = upgrade_finder.load(CATALOGUE)
    items = {item['id']: item for item in catalogue['items']}
    equipped = {int(k): v for k, v in sections['equipment'].items()}
    rows = []
    for row in view['slots']:
        slot, current = row['slot'], row['equipped']
        if slot not in SLOTS or current.get('unique') or current.get('limit_category'):
            continue
        worn = equipped.get(slot)
        if worn is None:
            if not current.get('empty'):
                continue
            label, stats = 'Empty', {}
        else:
            if current.get('item_id') != worn['item_id'] or 'native_stats' not in worn:
                continue
            label = current.get('name') or f"Item #{worn['item_id']}"
            stats = worn['native_stats']
        mana, power, mp5 = _observed(stats)
        options = []
        for candidate in row['choices']:
            item = items.get(candidate['item_id'])
            if (not item or item['id'] == current.get('item_id') or candidate['future']
                    or candidate['unique'] or candidate['limit_category'] or candidate['effects_unscored']
                    or candidate['displaced'] != [slot] or item.get('reqLvl', 61) > level):
                continue
            base = item['scalingOptions']['0'].get('stats', {})
            delta = dict(intellect=base.get('3', 0) - stats.get('ITEM_MOD_INTELLECT_SHORT', 0),
                         mana=base.get('30', 0) + 15 * base.get('3', 0) - mana,
                         power=base.get('5', 0) - power, mp5=base.get('31', 0) - mp5)
            if any(delta.values()):
                options.append(dict(id=item['id'], name=item['name'], **delta))
        if options:
            rows.append(dict(slot=slot, current=label, options=options))
    return rows
