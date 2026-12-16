"""Independent caster swaps against the exact saved equipment at this level."""
from collections import Counter
import json
from pathlib import Path
import re

from tools import run_forever_sim as adapter, upgrade_finder
from tools.level_gear import SLOTS as targets
from tools.owned_build_optimizer import locations
from tools.sync_exports import ordinary


CATALOGUE = Path(__file__).resolve().parents[1] / 'local-data/forever/catalogue.json'
SLOTS = (1, 2, 3, 15, 5, 9, 10, 6, 7, 8)


def _mark(*parts):
    """Compact stale-data check shared with ForeverGear.lua, never authorisation."""
    a,b=17,31
    for n in '\x1f'.join(map(str,parts)).encode('utf-8'):
        a=(a*257+n)%2147483647
        b=(b*263+n)%2147483629
    return f'{a:08x}{b:08x}'


def review_marks(snapshot, options):
    """Only export opaque comparison marks. A missing instance disables handoff."""
    def instance(item):
        if not item.get('guid') or not item.get('link'):
            raise ValueError('Unidentified copy')
        return _mark(item['item_id'],item['guid'],item['link'])
    try:
        actor,client,s=snapshot['character'],snapshot['client'],snapshot['sections']
        if (client['family'],client['variant'],client['interface'])!=('forever','live',16001):
            return None
        worn=s['equipment']
        marks=[instance(worn[str(i)]) if str(i) in worn else '-' for i in range(1,20)]
        counts=Counter(item['item_id'] for group in (worn,*s['bags'].values()) for item in group.values())
        copies={}
        for x in options:
            item=s['bags'][str(x['bag'])][str(x['index'])]
            if (item['item_id']==x['id'] and counts[x['id']]==1 and item.get('count')==1
                    and item.get('guid') and item.get('link')):
                copies[f"{x['bag']}/{x['index']}"]=instance(item)
        return dict(actor=_mark(actor['name'],actor['realm'],client['build'],s['stats']['level']),
                    worn=marks,copies=copies)
    except (KeyError,TypeError,ValueError):
        return None


def _observed(stats):
    # WoWSims Forever sim/core/mana.go. Assume both totals exceed 20 Intellect.
    mana = stats.get('ITEM_MOD_MANA_SHORT', 0) + 15 * stats.get('ITEM_MOD_INTELLECT_SHORT', 0)
    power = stats.get('ITEM_MOD_SPELL_POWER_SHORT', 0) + stats.get('ITEM_MOD_SPELL_DAMAGE_DONE_SHORT', 0)
    return mana, power, stats.get('ITEM_MOD_MANA_REGENERATION_SHORT', 0)


def _valid_baseline(slot, worn, copies):
    if worn.get('count', 1) != 1 or worn.get('guid') and copies[worn['guid']] != 1:
        return False
    location = worn.get('equip_location')
    return (location is None or
            location.startswith('INVTYPE_') and slot in targets.get(location[8:], ()))


def _quest_ids(item):
    # Check all catalogue quests before pairing, even when the view filters sources.
    return [source['quest'].get('id') for source in item.get('sources', []) if 'quest' in source]


def _unmodelled(item, effects=()):
    return bool(item and (item.get('setId') or item.get('itemEffects') and str(item.get('id')) not in effects))


def choices(snapshot, views, *, armoury=None, held_quests=None, completed=(), slots=SLOTS):
    """Use fixed base variants only. Leave rating, school bonuses and procs unmodelled."""
    sections = snapshot['sections']
    level = sections['stats']['level']
    levels = views.get('caster', {}).get('levels', {})
    view = levels.get(str(level), levels.get(level, {}))
    if (view.get('status') != 'compared' or view.get('target_level') != level
            or 'equipment' not in sections):
        return []
    # Retrieve the same pinned catalogue variant and use the proto/common.proto Stat numbers.
    # The finder already succeeded. A failed second read must abort publication.
    catalogue, _ = upgrade_finder.load(CATALOGUE)
    items = {item['id']: item for item in catalogue['items']}
    equipped = {int(k): v for k, v in sections['equipment'].items()}
    equipped_ids = {v['item_id'] for v in equipped.values()}
    effects = {}
    if any(s in (13, 14) for s in slots):
        uses = trinket_uses(snapshot, None, {k: v for k, v in items.items() if v.get('type') == 12})
        effects = (uses or {}).get('effects', {})
    if held_quests is not None:
        held = list(equipped.values()) + [x for bag in sections.get('bags', {}).values() for x in bag.values()]
        held_quests.update(q for x in held for q in _quest_ids(items.get(x['item_id'], {})) if q)
    copies = Counter(i['guid'] for i, _ in locations(snapshot)[0].values() if i.get('guid'))
    rows = []
    for row in view['slots']:
        slot, current = row['slot'], row['equipped']
        paired = slot in (11, 12, 13, 14)
        if slot not in slots or (not paired and current.get('limit_category')):
            continue
        worn = equipped.get(slot)
        if worn is None:
            if not current.get('empty'):
                continue
            label, stats = 'Empty', {}
        else:
            if current.get('item_id') != worn['item_id'] or 'native_stats' not in worn:
                continue
            slot_effects = effects if slot in (13, 14) else ()
            if (current.get('effects_unscored') and str(worn['item_id']) not in slot_effects
                    or _unmodelled(items.get(worn['item_id']), slot_effects)):
                continue
            if not _valid_baseline(slot, worn, copies):
                continue
            label = current.get('name') or f"Item #{worn['item_id']}"
            stats = worn['native_stats']
        mana, power, mp5 = _observed(stats)
        options = []
        # Keep the combinatorial search bounded to the caster shortlist.
        # Single-slot tests can also cover the other goals and neutral deltas.
        candidates = {x['item_id']: x for x in row['choices']}
        caster_ids = set(candidates)
        if armoury is not None:
            for preset in views.values():
                table = preset.get('levels', {})
                other = table.get(str(level), table.get(level, {}))
                if other.get('status') != 'compared' or other.get('target_level') != level:
                    continue
                for group in other['slots']:
                    if (group['slot'] == slot and group['equipped'].get('item_id') == current.get('item_id')
                            and group['equipped'].get('empty') == current.get('empty')):
                        for x in group['choices']:
                            candidates.setdefault(x['item_id'], x)
        singles = []
        for candidate in candidates.values():
            item = items.get(candidate['item_id'])
            slot_effects = effects if slot in (13, 14) else ()
            if (not item or item['id'] == current.get('item_id') or candidate['future']
                    or (paired and item['id'] in equipped_ids)
                    or (not paired and candidate['limit_category'])
                    or (candidate['effects_unscored'] and str(item['id']) not in slot_effects)
                    or _unmodelled(item, slot_effects)
                    or candidate['displaced'] != [slot] or item.get('reqLvl', 61) > level):
                continue
            base = item['scalingOptions']['0'].get('stats', {})
            delta = dict(intellect=base.get('3', 0) - stats.get('ITEM_MOD_INTELLECT_SHORT', 0),
                         mana=base.get('30', 0) + 15 * base.get('3', 0) - mana,
                         power=base.get('5', 0) - power, mp5=base.get('31', 0) - mp5)
            quest_ids = [q for q in _quest_ids(item) if q not in completed]
            swap = dict(id=item['id'], slot=slot, name=item['name'], questIds=quest_ids, **delta)
            if paired:
                swap.update(category=candidate['limit_category'], replaces=current.get('item_id'))
            singles.append(dict(swap, sources=candidate.get('sources', []),
                                replaces=current.get('item_id'), level=item['reqLvl']))
            if (any(delta.values()) or str(item['id']) in slot_effects) and item['id'] in caster_ids:
                options.append(swap)
        if armoury is not None and singles:
            armoury.append(dict(slot=slot, current=label, options=singles))
        if options:
            rows.append(dict(slot=slot, current=label, options=options))
    return rows


def quest_previews(snapshot, world, completed=(), captured=None):
    """Static, cross-referenced quest targets. Never add these to an equip plan."""
    if not world:
        return []
    from tools.desk_library import _instance_candidate, check_requirements
    sections=snapshot['sections']
    stats=sections['stats']
    equipment=sections.get('equipment',{})
    held=locations(snapshot)[0]
    copies=Counter(i['guid'] for i,_ in held.values() if i.get('guid'))
    owned={i['item_id'] for i,_ in held.values()}
    catalogue,_=upgrade_finder.load(CATALOGUE)
    items={i['id']:i for i in catalogue['items']}
    spent=set(completed)
    for key in owned:
        spent.update(_quest_ids(items.get(key,{})))
    if captured:
        spent.add(captured['id'])

    def fields(kind,key):
        row=world.records.get((kind,key))
        return row[0]['fields'] if row else {}

    levels={}
    matches={}
    for key,item in items.items():
        if (key in owned or item.get('itemEffects') or item.get('setId') or
                set(item.get('scalingOptions',{}))!={'0'} or not _quest_ids(item)):
            continue
        base=item['scalingOptions']['0'].get('stats',{})
        if not any(base.get(k) for k in ('3','5','30','31')):
            continue
        record=fields('item',key)
        minimum=record.get('requiredLevel')
        if record.get('name')!=item['name'] or type(minimum) is not int or not 0<=minimum<=stats['level']:
            continue
        for qid in _quest_ids(item):
            if not qid or qid in spent or qid not in (record.get('questRewards') or {}).values():
                continue
            q=fields('quest',qid)
            if not _instance_candidate(q,stats) or check_requirements(q):
                continue
            saved=sections.get('quests',{}).get(str(qid))
            if saved and (saved.get('failed') or saved.get('title')!=q['name']):
                continue
            if saved and isinstance(saved.get('item_rewards'),dict) and isinstance(saved.get('item_choices'),dict):
                offered={r['item_id'] for field in ('item_rewards','item_choices') for r in saved[field].values()}
                if key not in offered:
                    continue
            matches[key,qid]=q
            levels[key]=minimum
    if not levels:
        return []
    view=upgrade_finder._rank(snapshot,CATALOGUE,dict(item_ids=set(levels),source='quest'),
        upgrade_finder.PRESETS['caster'],alternatives_only=True,full_sources=True,quest_levels=levels)
    uses=trinket_uses(snapshot,None,{i['item_id']:items[i['item_id']] for s,i in equipment.items()
                                     if s in ('13','14') and i['item_id'] in items})
    effects=(uses or {}).get('effects',{})
    result=[]
    for group in view.get('slots',[]):
        slot=group['slot']
        if slot not in SLOTS+(11,12,13,14):
            continue
        old=equipment.get(str(slot))
        if old and ('native_stats' not in old or not _valid_baseline(slot,old,copies)
                    or _unmodelled(items.get(old['item_id']),effects if slot in (13,14) else ())):
            continue
        worn=old['native_stats'] if old else {}
        mana,power,mp5=_observed(worn)
        options=[]
        for choice in group['choices']:
            key=choice['item_id']
            base=items[key]['scalingOptions']['0']['stats']
            for source in choice['sources']:
                info=source['detail']
                qid=info.get('id')
                q=matches.get((key,qid))
                if not q or info.get('name')!=q['name']:
                    continue
                options.append(dict(id=key,name=choice['name'],slot=slot,quest=qid,
                    questLevel=q.get('questLevel'),level=max(levels[key],choice['level']),
                    category=choice['limit_category'],replaces=old['item_id'] if old else None,
                    intellect=base.get('3',0)-worn.get('ITEM_MOD_INTELLECT_SHORT',0),
                    mana=base.get('30',0)+15*base.get('3',0)-mana,
                    power=base.get('5',0)-power,mp5=base.get('31',0)-mp5))
        if options:
            result.append(dict(slot=slot,options=options))
    return result


def read_rewards(export):
    try:
        path=ordinary(export.with_name('AzerothOperatorRewards.lua'))
        if not path.is_file() or path.stat().st_nlink!=1:
            return b''
        with path.open('rb') as stream:
            return stream.read(386561)
    except (OSError,ValueError):
        return b''


def reward_choices(snapshot,raw):
    """Only static caster deltas from the same selected quest and capture."""
    from tools.fight_meter import check, integer, mapping
    if not raw or not raw.strip():
        return None
    try:
        check(len(raw)<=66560)
        match=re.fullmatch(r'\s*AzerothOperatorRewardsData\s*=\s*"([a-f0-9]{2,65536})"\s*',raw.decode('utf-8-sig'))
        check(match)
        def reject_constant(_):
            raise ValueError('Invalid JSON constant')
        data=json.loads(bytes.fromhex(match[1]).decode(),object_pairs_hook=mapping,parse_constant=reject_constant)
        check(type(data) is dict and set(data)=={'quest','captured','character','client','choices'})
        check(data['character']==snapshot['character'] and data['client']==snapshot['client']
              and data['captured']==snapshot['captured_at'])
        client=snapshot['client']
        check((client['family'],client['variant'],client['interface'])==('forever','live',16001))
        sections=snapshot['sections']
        qid=integer(data['quest'],1,4294967295)
        quest=sections['quests'][str(qid)]
        check(not quest.get('failed'))
        choices=quest['item_choices']
        check(type(choices) is dict)
        rows=data['choices']
        check(type(rows) is dict and 1<=len(rows)<=32 and rows.keys()<=choices.keys())
        equipment=sections['equipment']
        copies=Counter(i['guid'] for i,_ in locations(snapshot)[0].values() if i.get('guid'))
        catalogue,rules=upgrade_finder.load(CATALOGUE)
        items={i['id']:i for i in catalogue['items']}
        # Match the finder's restrictions without requiring a catalogue entry
        # for a reward whose stats came directly from the quest window.
        actor_stats=sections['stats']
        class_id=adapter.CLASS_IDS.get((actor_stats.get('class') or '').lower())
        actor=rules.get('classes',{}).get(str(class_id),{})
        faction={'Alliance':1,'Horde':2}.get(actor_stats.get('faction'))
        professions={adapter.PROFESSIONS[p['skill_line']][0]
                     for p in sections.get('professions',{}).values()
                     if p.get('skill_line') in adapter.PROFESSIONS}
        worn=[items.get(i['item_id'],{}).get('armorType',0)
              for s,i in equipment.items() if int(s) in (1,3,5,6,7,8,9,10)]
        armour=min(max([upgrade_finder.BASE_ARMOUR.get(class_id,1)]+worn),max(actor.get('armor',[1])))
        trinket_pool={i['item_id']:items[i['item_id']] for s,i in equipment.items()
                      if s in ('13','14') and i['item_id'] in items}
        for row in rows.values():
            rid=row.get('id') if type(row) is dict else None
            if type(rid) is int and rid in items and items[rid].get('type')==12:
                trinket_pool[rid]=items[rid]
        reward_uses=trinket_uses(snapshot,None,trinket_pool)
        reward_effects=(reward_uses or {}).get('effects',{})
        groups=[]
        for k,row in sorted(rows.items(),key=lambda pair:int(pair[0])):
            check(type(row) is dict and set(row)=={'id','name','level','location','mana','power','damage','mp5','intellect'})
            item=integer(row['id'],1,4294967295)
            check(item==choices[k]['item_id'])
            check(type(row['name']) is str and 0<len(row['name'])<=256)
            check(type(row['location']) is str)
            for stat in ('mana','power','damage','mp5','intellect'):
                check(type(row[stat]) in (int,float) and -100000<=row[stat]<=100000)
            slots=targets.get(row['location'].removeprefix('INVTYPE_'),())
            if (not row['location'].startswith('INVTYPE_') or not slots
                    or not all(s in SLOTS+(11,12,13,14) for s in slots)
                    or integer(row['level'],0,4294967295)>sections['stats']['level']):
                continue
            candidate=items.get(item,{})
            category=candidate.get('limitCategory')
            if (candidate.get('reqLvl',0)>sections['stats']['level']
                    or _unmodelled(candidate,reward_effects if all(s in (13,14) for s in slots) else ())
                    or candidate.get('classAllowlist') and class_id not in candidate['classAllowlist']
                    or candidate.get('factionRestriction') and candidate['factionRestriction']!=faction
                    or candidate.get('requiredProfession') and candidate['requiredProfession'] not in professions
                    or candidate.get('armorType',0)>armour):
                continue
            # Each destination is a separate one-upgrade trial, never a second reward.
            for slot in slots:
                if any(other['item_id']==item or
                       (category and int(s)!=slot and items.get(other['item_id'],{}).get('limitCategory')==category)
                       for s,other in equipment.items()):
                    continue
                old=equipment.get(str(slot))
                if old and (not _valid_baseline(slot,old,copies) or 'native_stats' not in old
                            or _unmodelled(items.get(old['item_id']),reward_effects if slot in (13,14) else ())):
                    continue
                stats=old['native_stats'] if old else {}
                mana,power,mp5=_observed(stats)
                option=dict(id=item,name=row['name'],slot=slot,choice=int(k),category=category,replaces=old['item_id'] if old else None,
                            mana=row['mana']+15*row['intellect']-mana,power=row['power']+row['damage']-power,
                            intellect=row['intellect']-stats.get('ITEM_MOD_INTELLECT_SHORT',0),mp5=row['mp5']-mp5)
                groups.append(dict(slot=slot,options=[option]))
        return dict(id=qid,count=len(choices),groups=groups)
    except (ValueError,KeyError,TypeError,RecursionError):
        return None


def trinket_uses(snapshot, rewards, candidates=None):
    """Pinned Forever base variants with a flat, shared-category use effect."""
    sections = snapshot['sections']
    worn = {slot: item['item_id'] for slot, item in sections.get('equipment', {}).items()
            if slot in ('13', '14')}
    ids = set(worn.values())
    copies = Counter(i['guid'] for i, _ in locations(snapshot)[0].values() if i.get('guid'))
    if len(ids) != len(worn) or any(
            not _valid_baseline(int(slot), sections['equipment'][slot], copies) for slot in worn):
        return None
    ids.update(x['id'] for group in (rewards or {}).get('groups', [])
               if group['slot'] in (13, 14) for x in group['options'])
    if candidates is not None:
        ids.update(candidates)
    if not ids:
        return None
    pool = candidates.values() if candidates is not None else upgrade_finder.load(CATALOGUE)[0]['items']
    effects = {}
    for item in pool:
        if (item['id'] not in ids or item.get('type') != 12 or item.get('setId')
                or item.get('reqLvl', 0) > sections['stats']['level']
                or set(item.get('scalingOptions', {})) != {'0'}
                or len(item.get('itemEffects', [])) != 1):
            continue
        effect = item['itemEffects'][0]
        if set(effect) != {'buffId', 'buffName', 'effectDurationMs', 'scalingOptions', 'onUse'}:
            continue
        use = effect['onUse']
        scaling = effect['scalingOptions']
        if set(scaling) != {'0'} or use.get('categoryId') != 1141:
            continue
        # common.proto: 4 heals, 5 damages, 12 pierces (not simulated).
        stats = scaling['0'].get('stats', {})
        power = stats.get('5', 0)
        duration = effect['effectDurationMs']
        shared = use.get('categoryCooldownMs', 0)
        cooldown = use.get('cooldownMs', 0)
        if not (set(stats) <= {'4', '5', '12'} and power > 0 and 0 < duration <= shared <= cooldown):
            continue
        effects[str(item['id'])] = dict(name=item['name'], power=power, duration=duration,
                                        shared=shared, cooldown=cooldown, piercing='12' in stats)
    return dict(worn=worn, effects=effects) if effects else None


def jewellery(snapshot, rewards, *, completed=()):
    """Independent placements with conflicts for the desk's pair search."""
    sections = snapshot['sections']
    if 'equipment' not in sections:
        return [], None
    catalogue, _ = upgrade_finder.load(CATALOGUE)
    all_items = {i['id']: i for i in catalogue['items']}
    items = {k: i for k, i in all_items.items() if i.get('type') in (11, 12)}
    uses = trinket_uses(snapshot, rewards, items)
    effects = (uses or {}).get('effects', {})
    raw = locations(snapshot)[0]
    owned = {i['item_id'] for (store, _, _), (i, _) in raw.items() if store == 'equipment'}
    copies = Counter(i['guid'] for i, _ in raw.values() if i.get('guid'))
    eligible = {}
    for key, item in items.items():
        if (key in owned or not item.get('sources') or item.get('setId') or set(item.get('scalingOptions', {})) != {'0'}
                or item.get('itemEffects') and str(key) not in effects):
            continue
        base = item['scalingOptions']['0'].get('stats', {})
        if str(key) in effects or any(base.get(k) for k in ('3','5','30','31')):
            eligible[key] = base
    view = upgrade_finder.caster_candidates(snapshot, CATALOGUE, list(eligible), completed=completed) if eligible else {}
    groups = []
    for row in view.get('slots', []):
        slot = row['slot']
        if slot not in (11,12,13,14):
            continue
        old = sections['equipment'].get(str(slot))
        if old and ('native_stats' not in old or not _valid_baseline(slot, old, copies)
                    or _unmodelled(all_items.get(old['item_id']), effects if slot in (13, 14) else ())):
            continue
        stats = old['native_stats'] if old else {}
        mana, power, mp5 = _observed(stats)
        options = []
        for choice in row['choices']:
            key = choice['item_id']
            base = eligible[key]
            options.append(dict(id=key, name=choice['name'], level=choice['level'], slot=slot, sources=choice['sources'],
                                category=choice['limit_category'], questIds=[q for q in _quest_ids(items[key]) if q not in completed],
                                replaces=old['item_id'] if old else None,
                                intellect=base.get('3',0)-stats.get('ITEM_MOD_INTELLECT_SHORT',0),
                                mana=base.get('30',0)+15*base.get('3',0)-mana,
                                power=base.get('5',0)-power, mp5=base.get('31',0)-mp5))
        if options:
            groups.append(dict(slot=slot,options=options))
    if uses:
        visible = set(owned)
        for group in groups + (rewards or {}).get('groups', []):
            visible.update(x['id'] for x in group['options'])
        uses['effects'] = {k:v for k,v in effects.items() if int(k) in visible}
    return groups, uses if uses and uses['effects'] else None


def crafted_choices(snapshot, recipes, *, completed=()):
    """Find saved recipe outputs independently of the regular per-slot shortlist."""
    level = snapshot['sections']['stats']['level']
    ids = sorted({r['output_item_id'] for r in recipes if r.get('learned') is True
                  and type(r.get('output_item_id')) is int and 0 < r['output_item_id'] <= 2147483647})
    if not ids:
        return []
    view = upgrade_finder.caster_candidates(snapshot, CATALOGUE, ids, completed=completed)
    return choices(snapshot, {'caster': {'levels': {level: view}}}, completed=completed, slots=SLOTS+(11, 12, 13, 14))


def bag_choices(snapshot, raw, uses=None):
    """Check each saved physical copy against the same rules as potential gear."""
    sections = snapshot['sections']
    report = dict(observed='bags' in sections, options=[], excluded=[])
    copies = Counter(i['guid'] for i, _ in raw.values() if i.get('guid'))
    pending = []
    effects = (uses or {}).get('effects', {})
    equipped_ids = {row['item_id'] for row in sections.get('equipment', {}).values()}
    for (storage, bag, index), (item, count) in sorted(raw.items()):
        if storage != 'bags':
            continue
        location = item.get('equip_location')
        if location == 'INVTYPE_NON_EQUIP_IGNORE':
            continue
        slots = targets.get((location or '').removeprefix('INVTYPE_'), ())
        entry = dict(id=item['item_id'], bag=int(bag), index=int(index))
        if not slots or slots[0] not in SLOTS+(11,12,13,14) or not (location or '').startswith('INVTYPE_'):
            reason = 'unsupported or unknown slot'
        elif type(entry['id']) is not int or not 1 <= entry['id'] <= 2147483647:
            reason = 'outside catalogue ID range'
        elif count != 1 or (item.get('guid') and copies[item['guid']] != 1):
            reason = 'uncertain item count or duplicate copy'
        elif type(item.get('required_level')) is not int or item['required_level'] > sections['stats']['level']:
            reason = 'above level or unknown requirement'
        elif 'native_stats' not in item or 'equipment' not in sections:
            reason = 'missing item or equipment data'
        else:
            pending.extend((entry, slot, item['native_stats']) for slot in slots)
            continue
        report['excluded'].append(dict(entry, reason=reason))

    ids = sorted({entry['id'] for entry, _, _ in pending})
    checked, missing = {}, {}
    for start in range(0, len(ids), 12):
        view = upgrade_finder.find(snapshot, CATALOGUE, dict(item_ids=ids[start:start+12]),
                                   upgrade_finder.PRESETS['caster'])
        missing.update(view.get('unmatched_items', {}))
        for row in view.get('slots', []):
            for option in row['choices']:
                checked[row['slot'], option['item_id']] = (row['equipped'], option)
    for entry, slot, stats in pending:
        pair = checked.get((slot, entry['id']))
        worn = sections['equipment'].get(str(slot))
        paired = slot in (11,12,13,14)
        if paired and entry['id'] in equipped_ids:
            reason = 'same jewellery ID already equipped'
        elif not pair:
            reason = missing.get(str(entry['id']), 'unconfirmed eligibility or slot').replace('_', ' ')
        elif (not paired and any(x.get('limit_category') for x in pair)
              or pair[0].get('effects_unscored') and not (slot in (13, 14) and str(pair[0].get('item_id')) in effects)
              or pair[1]['effects_unscored'] and not (slot in (13, 14) and str(entry['id']) in effects)):
            reason = 'unique, limited or special effect'
        elif worn is not None and 'native_stats' not in worn:
            reason = 'missing equipped stats'
        elif worn is not None and not _valid_baseline(slot, worn, copies):
            reason = 'conflicting equipped slot or copy'
        else:
            before = worn['native_stats'] if worn else {}
            mana, power, regen = _observed(stats)
            old_mana, old_power, old_regen = _observed(before)
            intellect = 'ITEM_MOD_INTELLECT_SHORT'
            delta = dict(mana=mana-old_mana, power=power-old_power, mp5=regen-old_regen,
                         intellect=stats.get(intellect, 0)-before.get(intellect, 0))
            if paired or any(delta.values()):
                if paired:
                    delta.update(category=pair[1]['limit_category'],replaces=worn['item_id'] if worn else None)
                report['options'].append(dict(entry, slot=slot, name=pair[1]['name'], **delta))
                continue
            reason = 'no change to modelled stats'
        report['excluded'].append(dict(entry, slot=slot, reason=reason))
    return report
