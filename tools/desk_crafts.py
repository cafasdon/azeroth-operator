"""Explain the last saved profession schematics and their uses for carried items."""
from collections import Counter, defaultdict
from functools import lru_cache


def _sources(world, fields, opposite):
    """Round-robin source types so a long drop table cannot hide a vendor."""
    if opposite and fields.get('vendors'):
        vendors = {}
        for key, npc in fields['vendors'].items():
            row = world.records.get(('npc', npc))
            if row and row[0]['fields'].get('friendlyToFaction') != opposite:
                vendors[key] = npc
        fields = dict(fields, vendors=vendors)
    groups = world.item_sources(fields, 0)
    leads = []
    for field, label in (('vendors', 'Buy from'), ('questRewards', 'Quest reward'),
                         ('objectDrops', 'Gather from'), ('npcDrops', 'Loot from'),
                         ('itemDrops', 'Open')):
        rows = groups.get(field, {}).get('references', {}).values()
        names = [row['record']['name'] for row in rows if row.get('record')]
        if names:
            leads.append([f'{label} · {name}' for name in dict.fromkeys(names)])
    return [group[i] for i in range(3) for group in leads if i < len(group)][:3]


def guide(snapshot, world):
    sections = snapshot['sections']
    opposite = {'Horde':'A','Alliance':'H'}.get(sections.get('stats',{}).get('faction'))
    materials = sections.get('profession_recipe_materials', {})
    profession = materials.get('profession_id')
    view = sections.get('profession_recipe_view', {})
    if profession != view.get('profession_id'):
        view = {}
    professions = sections.get('professions')
    rows = professions.values() if isinstance(professions, dict) else ()
    profession_name = next((p['name'] for p in rows if profession and isinstance(p, dict)
                            and p.get('skill_line') == profession and isinstance(p.get('name'), str)
                            and 0 < len(p['name']) <= 128), None)
    bags = sections.get('bags')
    stock = Counter()
    if bags is not None:
        for bag in bags.values():
            for stack in bag.values():
                stock[stack['item_id']] += stack['count']

    @lru_cache(maxsize=512)
    def item_info(item):
        record = world.records.get(('item', item)) if world else None
        if not record:
            return f'Item #{item}', []
        fields = record[0]['fields']
        return fields['name'], _sources(world, fields, opposite)

    plans = []
    skipped = 0
    for key, row in materials.get('entries', {}).items():
        observed = view.get('entries', {}).get(key, {})
        if row['status'] != 'fixed_items' or observed.get('learned') is False:
            skipped += 1
            continue
        reagents = row['reagents']
        crafts = missing = None
        if bags is not None and reagents:
            crafts = min(stock[int(i)] // n for i, n in reagents.items())
            missing = sum(max(0, n - stock[int(i)]) for i, n in reagents.items())
        reported = row.get('reported_craftable_count')
        cooldown = row.get('cooldown', {})
        blocked = (cooldown.get('charges') == 0 or
                   ('charges' not in cooldown and cooldown.get('remaining_seconds', 0) > 0))
        ready = None
        if blocked or reported == 0 or crafts == 0:
            ready = False
        elif reported and (crafts or not reagents):
            ready = True
        output = row.get('output_item_id')
        name = observed.get('name')
        if not name and world and ('item', output) in world.records:
            name = world.summary(('item', output))['name']
        recipe = dict(id=int(key), name=name or f'Recipe #{key}', output_item_id=output,
                      can_skill_up=observed.get('can_skill_up'),
                      relative_difficulty=observed.get('relative_difficulty'),
                      skill_ups_reported=observed.get('skill_ups_reported'),
                      crafts_from_bags=crafts, reported_craftable_count=reported,
                      cooldown=cooldown or None, ready=ready, materials=[])
        priority = (ready is not True, missing if missing is not None else float('inf'),
                    recipe['can_skill_up'] is not True, recipe['name'].casefold(), int(key))
        plans.append((priority, recipe, reagents))

    recipes, uses = [], []
    consumers = defaultdict(list)
    budget = 256
    for _, recipe, reagents in sorted(plans):
        if len(recipes) == 48 or len(reagents) > budget:
            break
        budget -= len(reagents)
        for key, need in reagents.items():
            item = int(key)
            name, leads = item_info(item)
            have = stock[item] if bags is not None else None
            missing = max(0, need - have) if have is not None else None
            recipe['materials'].append(dict(id=item, name=name, need=need, have=have,
                                            missing=missing, sources=leads))
            consumers[item].append(recipe['name'])
        recipes.append(recipe)
    truncated = len(recipes) < len(plans) or len(consumers) > 96
    for item in sorted(consumers, key=lambda i: (-stock[i], item_info(i)[0], i))[:96]:
        names = consumers[item]
        truncated |= len(names) > 12
        uses.append(dict(id=item, name=item_info(item)[0],
                         have=stock[item] if bags is not None else None, recipes=names[:12]))
    limits = ['Each recipe uses the same saved bags independently. Bank stock is excluded.',
              'Check tools and stations in game. Skill gains and reference sources are not guaranteed.']
    if bags is None:
        limits.append('Bag contents were not saved. Material shortfalls are unknown.')
    if skipped:
        limits.append(f'{skipped} recipes lack fixed materials or have conflicting learned status.')
    if not recipes:
        limits.append('Open a profession in game and save a fresh snapshot to see its recipes.')
    if truncated:
        limits.append('Only the first ranked recipes and their most common materials are shown.')
    return dict(status='ready' if recipes else 'no_schematics', profession_id=profession,
                profession_name=profession_name, rank=view.get('rank_observation'),
                recipes=recipes, uses=uses, truncated=truncated, limits=limits)
