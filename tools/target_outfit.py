"""Best compatible outfit among the upgrade finder's shortlisted choices."""
from tools.upgrade_finder import SLOTS


def _limits(item):
    keys = set()
    if item.get('unique'):
        keys.add(('unique', item['item_id']))
    if item.get('limit_category'):
        keys.add(('category', item['limit_category']))
    if not item.get('owned'):
        qids = item.get('quest_ids')
        if qids is not None:
            for qid in qids:
                if qid:
                    keys.add(('quest', qid))
        else:
            for source in item.get('sources', ()):
                if source.get('kind') == 'quest':
                    qid = (source.get('detail') or {}).get('id')
                    if qid:
                        keys.add(('quest', qid))
    return keys


def _points(item):
    # Finder scores have five decimal places. Compare sums exactly for ties.
    return round((item['score'] or 0) * 100000)


def plan(view):
    """Optimise only the rows supplied. Never trade away unscored equipment."""
    if view.get('status') != 'compared':
        return dict(status='unavailable', reason=view.get('reason', 'missing_comparison'))
    rows = {row['slot']: row for row in view['slots']}
    if set(rows) != set(SLOTS) or len(view['slots']) != len(SLOTS):
        return dict(status='unavailable', reason='need_all_slots')
    worn = {s: rows[s]['equipped'] for s in SLOTS}
    unknown = [s for s in SLOTS if worn[s]['score'] is None]
    options = {}
    for s in SLOTS:
        options[s] = [worn[s]]
        if s not in unknown:
            options[s].extend(item for item in rows[s]['choices']
                              if item['item_id'] != worn[s].get('item_id') and item['score'] is not None)

    # Two partial outfits with the same restrictions on future slots have
    # identical continuations. Keep the best score, then the fewest changes.
    needed = {}
    future = set()
    for s in reversed(SLOTS):
        needed[s] = future.copy()
        for item in options[s]:
            future.update(_limits(item))
    states = {(frozenset(), False): (0, 0, ())}
    for s in SLOTS:
        next_states = {}
        for (used, two_hand), (score, retained, outfit) in states.items():
            if s == 17 and two_hand:
                if s in unknown:
                    continue
                choices = [dict(empty=True, score=0)]
            else:
                choices = options[s]
            for item in choices:
                limits = _limits(item)
                if used & limits:
                    continue
                key = ((used | limits) & needed[s], s == 16 and item.get('two_hand', False))
                keep = item.get('item_id') == worn[s].get('item_id')
                rank = (score + _points(item), retained + keep)
                if key not in next_states or rank > next_states[key][:2]:
                    next_states[key] = (*rank, outfit + (item,))
        states = next_states
    if not states:
        return dict(status='unavailable', reason='no_compatible_outfit')
    total, _, outfit = states[(frozenset(), False)]
    baseline = sum(map(_points, worn.values()))
    slots = []
    for s, item in zip(SLOTS, outfit):
        # A finder's standalone delta can include BOTH hands. Each row here
        # accounts for exactly one slot, including the cleared off hand.
        target = {k: v for k, v in item.items() if k not in ('delta', 'displaced')}
        slots.append(dict(slot=s, equipped=worn[s], target=target,
                          changed=item.get('item_id') != worn[s].get('item_id'),
                          gain=(_points(item) - _points(worn[s])) / 100000))
    exclusions = [
        'Best weighted base stats within the listed choices. The finder filters against current gear.',
        'Training, item effects, set bonuses, availability and extra copies are unverified.',
    ]
    if unknown:
        exclusions.append('Unscored slots stay equipped and are outside both totals: ' + ', '.join(map(str, unknown)))
    return dict(status='planned', target_level=view['target_level'], slots=slots,
                changes=[row for row in slots if row['changed']], exclusions=exclusions,
                equipped_score=baseline / 100000, score=total / 100000, gain=(total - baseline) / 100000,
                unscored_slots=unknown)
