"""Explain the last saved profession schematics and their uses for carried items."""
from collections import Counter, defaultdict
from functools import lru_cache
import json
import re


def shop_place(place):
    if type(place) is not dict or set(place)!={'map','x','y'}:
        return None
    if not all(type(v) is int for v in place.values()):
        return None
    x,y=place['x'],place['y']
    if 1<=place['map']<2**32 and 0<=x<=1000000 and 0<=y<=1000000 and (x or y):
        return place


WIRE_LIMIT = 4 * 1024 * 1024 * 2 + 32768


def payload_mark(data):
    """Compact 124-bit export-binding digest shared with addon/Core.lua, never authorisation."""
    a, b, c, d = 17, 31, 47, 61
    for n in data:
        a = (a * 257 + n) % 2147483647
        b = (b * 263 + n) % 2147483629
        c = (c * 269 + n) % 2147483587
        d = (d * 271 + n) % 2147483579
    return f'{a:08x}{b:08x}{c:08x}{d:08x}'


def read_export_mark(export_path, snapshot):
    """Read AzerothOperatorExport as data and return its mark when it matches snapshot."""
    from datetime import datetime
    from tools.fight_meter import check, mapping
    from tools.sync_exports import ordinary
    try:
        path = ordinary(export_path)
        if not path.is_file() or path.stat().st_nlink != 1:
            return None
        with path.open('rb') as stream:
            raw = stream.read(WIRE_LIMIT + 1)
        check(len(raw) <= WIRE_LIMIT)
        remaining = raw.decode('utf-8-sig')
        export_hex = None
        ops_seen = False
        while remaining.strip():
            left, sep, rest = remaining.lstrip().partition('=')
            check(sep == '=')
            name = left.strip()
            rest = rest.lstrip()
            if name == 'AzerothOperatorOperations' and rest.startswith('nil'):
                tail = rest[3:]
                check(not ops_seen and (not tail or tail[0].isspace()))
                ops_seen = True
                remaining = tail
                continue
            check(rest.startswith('"'))
            value, quote, tail = rest[1:].partition('"')
            check(quote == '"' and (not tail or tail[0].isspace()))
            if name == 'AzerothOperatorExport':
                check(export_hex is None)
                export_hex = value
            elif name == 'AzerothOperatorOperations':
                check(not ops_seen and len(value) <= 16384)
                ops_seen = True
            else:
                raise ValueError('Unexpected SavedVariables entry')
            remaining = tail
        check(export_hex is not None and len(export_hex) % 2 == 0
              and 2 <= len(export_hex) <= 8 * 1024 * 1024
              and bool(re.fullmatch(r'[a-f0-9]+', export_hex)))
        payload = bytes.fromhex(export_hex)
        def reject_constant(_):
            raise ValueError('Invalid JSON constant')
        exported = json.loads(payload.decode('utf-8'), object_pairs_hook=mapping, parse_constant=reject_constant)
        check(type(exported) is dict and type(exported.get('captured_at')) is str
              and type(snapshot.get('captured_at')) is str)
        stamp = datetime.fromisoformat(snapshot['captured_at'].replace('Z', '+00:00'))
        check(datetime.fromisoformat(exported['captured_at'].replace('Z', '+00:00')) == stamp)
        check(dict(exported, captured_at=None, unavailable=exported.get('unavailable', {}))
              == dict(snapshot, captured_at=None, unavailable=snapshot.get('unavailable', {})))
        return payload_mark(payload)
    except (OSError, ValueError, KeyError, TypeError, RecursionError, UnicodeError):
        return None


def split_store(raw, snapshot, now, *, resources=None, export_mark=None):
    """Read the optional character resource suffix without interpreting SavedVariables as code."""
    from shared.snapshots import MAX_FUTURE_SKEW
    from tools.fight_meter import check, integer, mapping
    if b':' not in raw:
        return raw, []
    rewards = b''
    try:
        check(len(raw)<=386560)
        match=re.fullmatch(r'\s*AzerothOperatorRewardsData\s*=\s*"([a-f0-9]{0,65536}):([a-f0-9]{2,320000})"\s*',
                           raw.decode('utf-8-sig'))
        check(match)
        if match[1]:
            rewards=f'AzerothOperatorRewardsData = "{match[1]}"'.encode()
        def reject_constant(_):
            raise ValueError('Invalid JSON constant')
        data=json.loads(bytes.fromhex(match[2]),object_pairs_hook=mapping,parse_constant=reject_constant)
        check(type(data) is dict and set(data)-{'mana','labels','completed','export'}=={'client','character','captured','visits'})
        client=snapshot['client']
        check((client['family'],client['variant'],client['interface'])==('forever','live',16001))
        check(data['client']==client and data['character']==snapshot['character']
              and data['captured']==snapshot['captured_at'])
        if 'export' in data:
            store_export=data['export']
            check(type(store_export) is str and bool(re.fullmatch(r'[a-f0-9]{32}',store_export)))
            check(type(export_mark) is str and store_export==export_mark)
        visits=data['visits']
        check(type(visits) is dict and len(visits)<=4 and (visits or 'mana' in data or 'labels' in data or 'completed' in data))
        result=[]
        for index in range(1,len(visits)+1):
            try:
                visit=visits[str(index)]
                check(type(visit) is dict and set(visit) in ({'at','entries'},{'at','entries','place'}))
                at=min(integer(visit['at'],0,now+MAX_FUTURE_SKEW),now)
                entries=visit['entries']
                check(type(entries) is dict and 1<=len(entries)<=256)
                offers=defaultdict(list)
                for key,row in entries.items():
                    check(key.isascii() and key.isdigit() and 1<=int(key)<=256 and str(int(key))==key)
                    check(type(row) is dict and set(row) in ({'id'},{'id','size','price'}))
                    item=integer(row['id'],1,4294967295)
                    group=offers[item]
                    if 'size' in row:
                        group.append(dict(slot=int(key),size=integer(row['size'],1,4294967295),
                                          price=integer(row['price'],0,9999999999999)))
                for group in offers.values():
                    group.sort(key=lambda offer:offer['slot'])
                result.append((at,dict(offers),shop_place(visit.get('place'))))
            except (ValueError,KeyError,TypeError,RecursionError):
                continue
        completed=data.get('completed')
        if resources is not None and type(completed) is str and completed.count(',')<16000:
            ids=completed.split(',')
            if (len(set(ids))==len(ids) and all(re.fullmatch(r'[1-9][0-9]{0,9}',key)
                                               and int(key)<=4294967295 for key in ids)):
                resources['completed']={int(key) for key in ids}
        if resources is not None and 'labels' in data:
            resources['labels']=data['labels']
        mana=data.get('mana')
        if (resources is not None and type(mana) is int and 1<=mana<=100000
                and 'export' in data
                and 'primary_power' not in snapshot['sections'].get('player_resources',{})):
            resources['mana']=mana
        return rewards,result
    except (ValueError,KeyError,TypeError,RecursionError):
        return rewards,[]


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


def merchant_offers(sections):
    """Match the native unlimited coin-only bundle planner."""
    offers = defaultdict(list)
    for slot, row in sorted(sections.get('merchant_stock', {}).items(), key=lambda pair: int(pair[0])):
        item = row.get('item_id')
        if (item and row.get('available') == -1 and row.get('extended_cost') is False
                and 'currency_id' not in row and type(row.get('bundle_size')) is int
                and row['bundle_size'] > 0 and type(row.get('price_copper')) is int and row['price_copper'] >= 0):
            offers[item].append(dict(slot=int(slot), size=row['bundle_size'], price=row['price_copper']))
    return dict(offers)


def guide(snapshot, world, *, compare=None):
    sections = snapshot['sections']
    opposite = {'Horde':'A','Alliance':'H'}.get(sections.get('stats',{}).get('faction'))
    materials = sections.get('profession_recipe_materials', {})
    selected = sections.get('selected_recipe') or {}
    selected_id = selected.get('recipe_id')
    selected_profession = (selected.get('profession') or {}).get('profession_id')
    if not materials and selected.get('learned') is True and selected.get('requirements') == 'fixed_items':
        # A filtered profession can leave only the open schematic in the save.
        materials = dict(profession_id=selected_profession,
                         entries={str(selected_id): dict(selected, status='fixed_items')})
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
    # The profession UI can be filtered. The fixed schematic collector independently
    # checks that each recipe is learned, even when the UI omits it.
    known = True if materials.get('coverage') == 'reported_known_spell_schematics' else None
    outputs = Counter(row.get('output_item_id') for key, row in materials.get('entries', {}).items()
                      if view.get('entries', {}).get(key, {}).get('learned',known) is True)
    for key, row in materials.get('entries', {}).items():
        observed = view.get('entries', {}).get(key, {})
        if row['status'] != 'fixed_items' or observed.get('learned') is False:
            skipped += 1
            continue
        reagents = row['reagents']
        opened = (selected_id == int(key) and selected.get('learned') is True
                  and selected.get('requirements') == 'fixed_items' and selected.get('reagents') == reagents
                  and selected_profession in (None, profession)
                  and all(selected.get(k) is None or row.get(k) is None or selected[k] == row[k]
                          for k in ('output_item_id', 'base_output_quantity')))
        if opened:
            observed = {**selected, **observed}
        unmet = [c['name'] for c in (selected.get('crafting_conditions') or {}).values()
                 if opened and not c['met']]
        crafts = missing = None
        if bags is not None and reagents:
            crafts = min(stock[int(i)] // n for i, n in reagents.items())
            missing = sum(max(0, n - stock[int(i)]) for i, n in reagents.items())
        reported = row.get('reported_craftable_count')
        cooldown = row.get('cooldown') or {}
        other = (selected.get('cooldown') or {}) if opened else {}
        # The two collectors can observe different stages of a cooldown.
        blocked = next((cd for cd in (cooldown, other) if cd.get('charges') == 0 or
                        (cd.get('charges') is None and (cd.get('remaining_seconds') or 0) > 0)), None)
        cooldown = blocked or cooldown or other
        ready = None
        if unmet or blocked or reported == 0 or crafts == 0:
            ready = False
        elif reported and (crafts or not reagents):
            ready = True
        output = row.get('output_item_id')
        name = observed.get('name')
        if not name and world and ('item', output) in world.records:
            name = world.summary(('item', output))['name']
        recipe = dict(id=int(key), name=name or f'Recipe #{key}', output_item_id=output,
                      learned=observed.get('learned',known),
                      ambiguous_output=bool(output and outputs[output] > 1),
                      yield_min=(row.get('base_output_quantity') or {}).get('minimum'),
                      can_skill_up=observed.get('can_skill_up'),
                      relative_difficulty=observed.get('relative_difficulty'),
                      skill_ups_reported=observed.get('skill_ups_reported'),
                      crafts_from_bags=crafts, reported_craftable_count=reported,
                      cooldown=cooldown or None, ready=ready, materials=[])
        if opened:
            recipe.update(opened=True, unmet=unmet)
        priority = (ready is not True, missing if missing is not None else float('inf'),
                    recipe['can_skill_up'] is not True, recipe['name'].casefold(), int(key))
        plans.append((priority, recipe, reagents))

    recipes, uses = [], []
    gear = compare([recipe for _,recipe,_ in plans]) if compare else []
    preferred = {x['id'] for group in gear for x in group['options']}
    consumers = defaultdict(list)
    def attach_materials(recipe, reagents):
        for key, need in reagents.items():
            item = int(key)
            name, leads = item_info(item)
            have = stock[item] if bags is not None else None
            missing = max(0, need - have) if have is not None else None
            recipe['materials'].append(dict(id=item, name=name, need=need, have=have,
                                            missing=missing, sources=leads))
            consumers[item].append(recipe['name'])

    budget = 256
    for _, recipe, reagents in sorted(plans,key=lambda p:(not p[1].get('opened'),p[1]['output_item_id'] not in preferred,p[0])):
        if len(recipes) == 48 or len(reagents) > budget:
            continue
        budget -= len(reagents)
        attach_materials(recipe, reagents)
        recipes.append(recipe)
    # Follow only dependencies of visible recipes. Keep a separate bounded
    # budget so adding a component cannot evict a requested end product.
    makers = {r['output_item_id']: (r, reagents) for _, r, reagents in plans
              if r['learned'] is True and r['output_item_id'] and not r['ambiguous_output']
              and r['yield_min'] and r['yield_min'] > 0 and reagents}
    components = []
    pending = list(consumers)
    seen = {r['id'] for r in recipes}
    budget = 256
    incomplete = False
    for item in pending:
        if item not in makers:
            continue
        recipe, reagents = makers[item]
        if recipe['id'] in seen:
            continue
        seen.add(recipe['id'])
        if len(reagents) > budget:
            incomplete = True
            continue
        budget -= len(reagents)
        attach_materials(recipe, reagents)
        components.append(recipe)
        pending.extend(m['id'] for m in recipe['materials'])
    shown = {r['output_item_id'] for r in recipes if r['learned']}
    crafted = []
    for group in gear:
        options = [x for x in group['options'] if x['id'] in shown]
        if options:
            crafted.append(dict(group,options=options))
    truncated = len(recipes) < len(plans) or len(consumers) > 96
    for item in sorted(consumers, key=lambda i: (-stock[i], item_info(i)[0], i))[:96]:
        names = consumers[item]
        truncated |= len(names) > 12
        uses.append(dict(id=item, name=item_info(item)[0],
                         have=stock[item] if bags is not None else None, recipes=names[:12]))
    limits = ['Individual recipe counts use saved bags only. Each recipe uses the same stock independently.',
              'Check tools and stations in game. Skill gains and reference sources are not guaranteed.']
    if bags is None:
        limits.append('Bag contents were not saved. Material shortfalls are unknown.')
    if skipped:
        limits.append(f'{skipped} recipes lack fixed materials or have conflicting learned status.')
    if not recipes:
        limits.append('Open a profession in game and save a fresh snapshot to see its recipes.')
    if len(recipes)<len(plans):
        limits.append(f'Showing {len(recipes)} of {len(plans)} recipes. The open recipe and supported gear take priority.')
    if components:
        limits.append(f'Make missing parts also checks {len(components)} additional learned component recipes.')
    if incomplete:
        limits.append('Some component recipes exceed the planning limit. Check remaining materials in game.')
    if preferred-shown:
        limits.append(f'{len(preferred-shown)} supported gear outputs exceed the display limit and are omitted from Sim.')
    if len(consumers)>96 or any(len(names)>12 for names in consumers.values()):
        limits.append('Some material uses are omitted.')
    # Same eligibility as cheapest_merchant_bundle_mix. Never infer a buy
    # price from the amount a merchant would pay for the player's item.
    offers = {k:v for k,v in merchant_offers(sections).items() if k in consumers}
    return dict(status='ready' if recipes else 'no_schematics', profession_id=profession, offers=dict(offers),
                profession_name=profession_name, rank=view.get('rank_observation'),
                recipes=recipes, components=components, uses=uses, truncated=truncated, limits=limits, crafted=crafted)
