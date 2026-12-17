"""Offline additive stat objective over observed equipment and owned alternatives."""
from collections import Counter, defaultdict
from decimal import Decimal
from itertools import product

from tools import build_search as wire


TOKEN = r'(?:ITEM_MOD_[A-Z0-9_]+_SHORT|RESISTANCE[0-6]_NAME|EMPTY_SOCKET_[A-Z_]+)'
DEFAULT = {f'ITEM_MOD_{name}_SHORT': 10 for name in
           ('STRENGTH', 'AGILITY', 'STAMINA', 'INTELLECT', 'SPIRIT', 'DAMAGE_PER_SECOND')}
DEFAULT['RESISTANCE0_NAME'] = 1
SLOTS = {name: (index,) for index, name in enumerate(
    ('HEAD', 'NECK', 'SHOULDER', 'BODY', 'CHEST', 'WAIST', 'LEGS', 'FEET', 'WRIST', 'HAND'), 1)}
SLOTS.update(ROBE=(5,), FINGER=(11, 12), TRINKET=(13, 14), CLOAK=(15,), WEAPONMAINHAND=(16,),
             WEAPON=(16,), **{'2HWEAPON': (16,)}, WEAPONOFFHAND=(17,), SHIELD=(17,), HOLDABLE=(17,),
             RANGED=(18,), RANGEDRIGHT=(18,), THROWN=(18,), RELIC=(18,))
GROUPS = [(i,) for i in (1, 2, 3, 5, 6, 7, 8, 9, 10, 15, 18)] + [(11, 12), (13, 14), (16, 17)]


def score_stats(stats, weights):
    """Score one item's stat dict with consistent Spell Power, Healing, and Spell Crit folding."""
    total = sum((Decimal(str(stats[k])) * Decimal(str(weights[k])) for k in stats.keys() & weights.keys()), Decimal(0))
    if ('ITEM_MOD_SPELL_POWER_SHORT' in weights
            and 'ITEM_MOD_SPELL_DAMAGE_DONE_SHORT' not in weights
            and 'ITEM_MOD_SPELL_DAMAGE_DONE_SHORT' in stats):
        total += Decimal(str(stats['ITEM_MOD_SPELL_DAMAGE_DONE_SHORT'])) * Decimal(str(weights['ITEM_MOD_SPELL_POWER_SHORT']))
    if ('ITEM_MOD_SPELL_HEALING_DONE_SHORT' in weights
            and 'ITEM_MOD_SPELL_POWER_SHORT' not in weights):
        heal = Decimal(str(stats.get('ITEM_MOD_SPELL_HEALING_DONE_SHORT', 0)))
        sp = Decimal(str(stats.get('ITEM_MOD_SPELL_POWER_SHORT', 0)))
        if sp > heal:
            total += (sp - heal) * Decimal(str(weights['ITEM_MOD_SPELL_HEALING_DONE_SHORT']))
    if ('ITEM_MOD_CRIT_RATING_SHORT' in weights
            and 'ITEM_MOD_SPELL_CRIT_RATING_SHORT' not in weights
            and 'ITEM_MOD_SPELL_CRIT_RATING_SHORT' in stats):
        crit = Decimal(str(stats.get('ITEM_MOD_CRIT_RATING_SHORT', 0)))
        scrit = Decimal(str(stats['ITEM_MOD_SPELL_CRIT_RATING_SHORT']))
        if scrit > crit:
            total += (scrit - crit) * Decimal(str(weights['ITEM_MOD_CRIT_RATING_SHORT']))
    return total


def optimise(raw, level, weights=None, *, direct_swaps=None, unique=()):
    wire.integer(level, 60)
    if weights is None:
        weights = DEFAULT.copy()
    if type(weights) is not dict or not 1 <= len(weights) <= 32:
        raise ValueError('Expected 1 to 32 native stat weights')
    for token, weight in weights.items():
        wire.text(token, TOKEN, 96)
        wire.integer(weight, 10000)
    guids = Counter(item['guid'] for item, _ in raw.values() if item.get('guid'))
    current, options, ignored = {}, defaultdict(list), Counter()
    locked, observed, alternatives = set(), set(), []
    for key, (item, count) in sorted(raw.items()):
        equipped = key[0] == 'equipment'
        slot = int(key[2])
        location = item.get('equip_location', '')
        location = location[8:] if location.startswith('INVTYPE_') else ''
        targets = SLOTS.get(location)
        stats = item.get('native_stats')
        required = item.get('required_level')
        if equipped and slot in (4, 19):
            continue
        if equipped:
            current[slot] = key
        reason = None
        if not targets or (equipped and slot not in targets and not (slot == 17 and location == 'WEAPON')):
            reason = 'unknown_or_non_equipment_slot'
        elif count != 1 or (item.get('guid') and guids[item['guid']] > 1):
            reason = 'ambiguous_copy'
        elif not equipped and (type(required) is not int or required > level):
            reason = 'unknown_required_level' if type(required) is not int else 'above_level'
        elif stats is None:
            reason = 'no_observed_stats'
        if reason:
            ignored[reason] += 1
            if equipped:
                locked.add(slot)
            continue
        if not equipped:
            alternatives.append(key)
            for target in targets:
                options[target].append(key)

    def row(key):
        return raw[key][0] if key else {}

    # A generic weapon in the off hand needs evidence of dual wield.
    if row(current.get(17)).get('equip_location') in ('INVTYPE_WEAPON', 'INVTYPE_WEAPONOFFHAND'):
        for key in options[16] + [current.get(16), current.get(17)]:
            if row(key).get('equip_location') == 'INVTYPE_WEAPON':
                if key != current.get(17):
                    options[17].append(key)
                else:
                    options[16].append(key)

    tokens = sorted(weights)

    def score(key):
        return score_stats(row(key).get('native_stats', {}), weights)

    def describe(key):
        if not key:
            return None
        return dict(item_id=row(key)['item_id'], storage=key[0], container=key[1], slot=key[2],
                    observed_values=[row(key)['native_stats'].get(k) for k in tokens],
                    score=float(score(key)))

    def two_hand(key):
        return row(key).get('equip_location') == 'INVTYPE_2HWEAPON'

    unique_ids = set(unique)

    def is_unique(key):
        item = row(key)
        return bool(item.get('unique') or item.get('item_id') in unique_ids)

    # With two slots, retain the two best distinct copies per hand type
    # (deduplicating by item_id only when the item is unique), plus unchanged equipment.
    def choices(slot, before):
        yield before
        seen = defaultdict(list)
        for key in sorted(options[slot], key=score, reverse=True):
            bucket = seen[two_hand(key)]
            item_id = row(key)['item_id']
            if len(bucket) < 2 and (not is_unique(key) or item_id not in bucket):
                bucket.append(item_id)
                yield key
        if slot == 17 and before:
            yield None

    def compatible(group, before, pair):
        if len(group) == 2 and pair[0] and pair[1]:
            if pair[0] == pair[1]:
                return False
            if (row(pair[0])['item_id'] == row(pair[1])['item_id']
                    and (is_unique(pair[0]) or is_unique(pair[1]))):
                return False
        if group == (16, 17):
            if two_hand(pair[0]) and pair[1] or not pair[0] and pair[1]:
                return False
            if before[1] and not pair[1] and not two_hand(pair[0]):
                return False
        return True

    before_total = after_total = Decimal(0)
    changes, compared, comparisons = [], 0, []
    for group in GROUPS:
        if locked.intersection(group):
            continue
        before = tuple(current.get(slot) for slot in group)
        for slot in group:
            for key in options[slot]:
                observed.update(row(key)['native_stats'])
        for key in before:
            observed.update(row(key).get('native_stats', {}))
        # The desk also compares each spare copy, before best-per-ID pruning.
        if direct_swaps is not None:
            for i, slot in enumerate(group):
                for key in options[slot]:
                    if key[0] == 'equipment':
                        continue
                    pair = list(before)
                    pair[i] = key
                    if slot == 16 and two_hand(key):
                        pair[1] = None
                    if compatible(group, before, pair):
                        direct_swaps.append([(s, old, new) for s, old, new in zip(group, before, pair)
                                             if old != new])
        best = before
        best_score = sum(map(score, before))
        initial = best_score
        before_total += best_score
        for pair in product(*(choices(slot, old) for slot, old in zip(group, before))):
            if pair == before:
                continue
            if not compatible(group, before, pair):
                continue
            compared += 1
            value = sum(map(score, pair))
            if len(comparisons) < 20:
                comparisons.append(dict(slots=list(group), before=[describe(k) for k in before],
                                        candidate=[describe(k) for k in pair], delta=float(value-initial)))
            if value > best_score:
                best, best_score = pair, value
        after_total += best_score
        for slot, old, new in zip(group, before, best):
            if old != new:
                changes.append(dict(target_slot=slot, before=describe(old), after=describe(new)))
    folded = set()
    for t in observed:
        if t == 'ITEM_MOD_SPELL_DAMAGE_DONE_SHORT' and t not in weights and 'ITEM_MOD_SPELL_POWER_SHORT' in weights:
            folded.add('ITEM_MOD_SPELL_POWER_SHORT')
        elif t == 'ITEM_MOD_SPELL_POWER_SHORT' and t not in weights and 'ITEM_MOD_SPELL_HEALING_DONE_SHORT' in weights:
            folded.add('ITEM_MOD_SPELL_HEALING_DONE_SHORT')
        elif t == 'ITEM_MOD_SPELL_CRIT_RATING_SHORT' and t not in weights and 'ITEM_MOD_CRIT_RATING_SHORT' in weights:
            folded.add('ITEM_MOD_CRIT_RATING_SHORT')
        else:
            folded.add(t)
    relevant = sorted(folded.intersection(weights))
    return dict(status='ranked' if relevant else 'no_matching_stats', weights=weights, value_order=tokens,
                missing_terms='Null means unobserved. Only reported values contribute points.',
                observed_weighted_stats=relevant, unweighted_stat_count=len(folded-set(weights)),
                locked_slots=sorted(locked), excluded_locations=dict(ignored),
                candidate_locations=len(alternatives), comparisons=comparisons,
                compared_group_variants=compared, baseline_score=float(before_total), selected_score=float(after_total),
                gain=float(after_total-before_total), changes=changes, eligibility_verified=False,
                scope='Observed stat points only. Locked groups excluded. Class, proficiency, unique groups, effects and sets unverified.')
