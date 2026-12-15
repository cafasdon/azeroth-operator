"""Optimise additional ranks under the pinned Forever rules, without a respec."""
from tools import talent_builds
from tools.forever_talent_identity import check_talent_identity


def _string(trees, ranks):
    return '-'.join(''.join(str(ranks[n['definition_id']]) for n in tree).rstrip('0')
                    for tree in trees)


def _capture(talents, name, level, source):
    observed = dict(talents)
    observed.pop('loadout_export', None)
    definitions = observed['definition_allocation']['definitions']
    # The pinned trees model independent nodes, not alternative entries of
    # the same node. Do not optimise a choice the reference cannot express.
    if (len({row['node_id'] for row in definitions.values()}) != len(definitions)
            or observed['observed_node_count'] != len(definitions)):
        raise ValueError('Incomplete or ambiguous talent nodes')
    ranks = {int(key): value['purchased_rank'] for key, value in definitions.items()}
    value = _string(source['classes'][name], ranks)
    check = check_talent_identity({'talentsString': value}, observed, name)
    if (check['staged_changes_observed'] is not False or check['missing_pinned_definition_count']
            or check['unmapped_definition_count'] or check['rank_limit_disagreement_count']
            or not talent_builds.validate(name, level, value, source)['valid']):
        raise ValueError('Invalid talent capture')
    return ranks


def _tree(tree, ranks, weights, budget):
    # For each prefix, retain only facts that can affect the remaining nodes.
    # Row gates count earlier rows. A prerequisite only needs a full-rank bit.
    states = {(0, 0, 0): (0, ())}
    base = 0
    for i, node in enumerate(tree):
        key, row, prereq = node['definition_id'], node['row'], node['prerequisite']
        future = {n['prerequisite'] for n in tree[i+1:]} - {None}
        mask = sum(1 << j for j in future)
        same_row = i + 1 < len(tree) and tree[i+1]['row'] == row
        following = {}
        for (spent, earlier, full), (score, order) in states.items():
            unlocked = earlier >= row * 5 and (prereq is None or full & (1 << prereq))
            cap = min(node['max_rank'] - ranks[key], budget - spent) if unlocked else 0
            for extra in range(cap + 1):
                bits = full | (1 << i) if ranks[key] + extra == node['max_rank'] else full
                total = spent + extra
                state = (total, earlier if same_row else base + ranks[key] + total, bits & mask)
                candidate = (score + weights.get(str(key), 0) * extra, order + (key,) * extra)
                if state not in following or candidate[0] > following[state][0]:
                    following[state] = candidate
        states = following
        base += ranks[key]
    return {spent: result for (spent, _, _), result in states.items()}


def _allocate(trees, ranks, weights, budget):
    combined = {0: (0, ())}
    for tree in trees:
        choices = _tree(tree, ranks, weights, budget)
        following = {}
        for spent, (score, order) in combined.items():
            for extra, (gain, additions) in choices.items():
                total = spent + extra
                if total <= budget and (total not in following or score + gain > following[total][0]):
                    following[total] = (score + gain, order + additions)
        combined = following
    # Leave unweighted points unspent unless they unlock a valuable rank.
    return max(combined.values(), key=lambda result: (result[0], -len(result[1])))


def optimise(snapshot, weights=None):
    sections = snapshot['sections']
    stats = sections.get('stats', {})
    level, name = stats.get('level'), stats.get('class')
    try:
        source = talent_builds.rules()
    except (OSError,ValueError):
        if weights is not None:
            raise
        return dict(status='unavailable',reason='missing_or_changed_talent_rules')
    if (type(level) is not int or not 1 <= level <= 60 or type(name) is not str
            or name.lower() not in source['classes']):
        return dict(status='unavailable', reason='unsupported_talent_context')
    name = name.lower()
    trees = source['classes'][name]
    ids = {str(n['definition_id']) for tree in trees for n in tree}
    if weights is not None and (type(weights) is not dict or not weights or not weights.keys() <= ids
                                or any(type(v) is not int or not 1 <= v <= 10000 for v in weights.values())):
        raise ValueError('Invalid talent weights')
    try:
        ranks = _capture(sections['talents'], name, level, source)
    except (KeyError, TypeError, ValueError, AttributeError, OSError):
        return dict(status='unavailable', reason='incomplete_or_invalid_talent_allocation')
    spent = sum(ranks.values())
    available = max(0, level - 9) - spent
    next_level = max(level, spent + 10)
    options = []
    if next_level <= 60:
        for key in sorted(ranks):
            value = _string(trees, {**ranks, key: ranks[key] + 1})
            if talent_builds.validate(name, next_level, value, source)['valid']:
                options.append(dict(definition_id=key, rank=ranks[key] + 1))
    result = dict(status='available', points_spent=spent, points_available=available,
                  next_point_level=next_level if options else None, next_rank_options=options,
                  rules_sha256=talent_builds.RULES_SHA256, native_legality_verified=False)
    if weights:
        gain, order = _allocate(trees, ranks, weights, available)
        for key in order:
            ranks[key] += 1
        target = talent_builds.validate(name, level, _string(trees, ranks), source)
        if not target['valid']:
            raise ValueError('Invalid reference allocation')
        result.update(score_gain=gain, added_definition_ids=list(order), truncated=False,
                      target_talents=target['talents_string'], points_remaining=available-len(order))
    return result
