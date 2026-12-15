"""Bounded player overview from one validated Forever export, without free text."""


AREAS = {
    'progression': 'stats experience player_life_state player_resources player_auras',
    'equipment': 'equipment equipment_sets weapon_enchants equipment_durability durability_alerts repair_quote',
    'inventory': 'bags bag_capacity bag_item_cooldowns character_bank account_bank',
    'build': 'talents spellbook skill_lines trainer_services',
    'quests': 'quests quest_giver_references gossip_quests gossip_options',
    'professions': 'professions profession_spells profession_recipe_view profession_recipe_materials',
    'crafting': 'selected_recipe tracked_recipes recipe_item_sources',
    'travel': 'flight_map player_map_position',
    'reputation': 'reputation currencies currency_balances',
    'economy': 'wallet merchant_stock merchant_buyback owned_auctions player_trade_offer',
    'mail': 'mail_attachments mail_funds',
    'instances': 'saved_instances saved_world_bosses instance_context group_context loot_window',
    'pvp': 'player_pvp_progression player_pvp_flags battlefield_queue_slots',
    'achievements': 'achievements tracked_achievements',
    'collections': 'mount_collection toy_collection_view pet_collection_view',
    'pets': 'pet_care pet_action_bar',
    'controls': 'action_bar_observation action_bars bindings binding_state macros operation_receipts',
}

LOOKUPS = {
    'progression': ('character_summary', 'snapshot_id, include_workflow_coverage=true'),
    'items': ('get_forever_world_record', 'kind=item, provider entity_id, include_item_sources=true'),
    'inventory': ('find_snapshot_item', 'snapshot_id, item_id'),
    'equipment': ('review_equipment_selection', 'snapshot_id, selections with source, expected_item_id and target_slot'),
    'build': ('prepare_owned_build_search', 'saved export or explicit character, optional stat and talent weights'),
    'quests': ('walk_forever_quest_links', 'provider quest_id, static references only'),
    'professions': ('review_forever_recipe', 'snapshot_id and exactly one of crafts or target_output_quantity. Supply recipe_id for bulk materials only.'),
    'travel': ('prepare_tomtom_route', 'title, steps with label, ui_map_id and x_percent/y_percent'),
    'instances': ('character_summary', 'snapshot_id, saved_reset_reference_at with timezone and saved reset data'),
}


def profile(snapshot):
    """Project only public identifiers, numeric observations and fixed vocabulary."""
    if snapshot['client']['family'] != 'forever':
        raise ValueError('Expected a Forever capture')
    s = snapshot['sections']
    unavailable = snapshot.get('unavailable', {})
    areas = {}
    for area, keys in AREAS.items():
        areas[area] = {k: 'observed' if k in s else 'unavailable' if k in unavailable else 'not_recorded'
                       for k in keys.split()}

    def number(value):
        return value if type(value) is int and 0 <= value < 2**48 else None

    def entries(key):
        return len(s[key]['entries']) if key in s else None

    stats = s.get('stats', {})
    actor = stats.get('class')
    classes = 'DRUID HUNTER MAGE PALADIN PRIEST ROGUE SHAMAN WARLOCK WARRIOR'.split()
    xp = s.get('experience', {})
    current, threshold = xp.get('current_xp'), xp.get('level_threshold_xp')
    progress = dict(level=number(stats.get('level')), class_token=actor if actor in classes else None,
                    xp_status=xp.get('status'), xp_to_level=threshold-current if threshold else None,
                    rested_xp=xp.get('rested_xp'), xp_disabled=xp.get('xp_disabled'),
                    achievement_points=number(s.get('achievements', {}).get('total_points')))
    quests = None
    if 'quests' in s:
        rows = s['quests']
        ready = sorted(int(k) for k, v in rows.items() if v.get('ready_for_turn_in') is True and v.get('failed') is not True
                       and 1 <= len(k) <= 10 and k.isascii() and k.isdigit() and 1 <= int(k) < 2**32)
        quests = dict(recorded=len(rows), ready_count=len(ready), first_ready_ids=ready[:10],
                      failed=sum(v.get('failed') is True for v in rows.values()),
                      readiness_unknown=sum(type(v.get('ready_for_turn_in')) is not bool for v in rows.values()))
    professions = None
    if 'professions' in s:
        rows = s['professions']
        professions = dict(recorded=len(rows), first_ranks=[
            {k: number(v.get(k)) for k in ('skill_line', 'rank', 'max_rank')}
            for v in list(rows.values())[:12]])
    slots = None
    if 'equipment' in s:
        slots = {str(i): number(s['equipment'][str(i)].get('item_id'))
                 for i in range(1, 20) if str(i) in s['equipment']}
    bags = None
    if 'bag_capacity' in s:
        bags = {key: sum(b[key] for b in s['bag_capacity'].values()) for key in ('free_slots', 'total_slots')}
    instances = None
    if 'saved_instances' in s:
        locks = list(s['saved_instances']['entries'].values())
        instances = dict(recorded=len(locks), locked_raids=sum(v['locked'] and v['is_raid'] for v in locks),
                         locked_dungeons=sum(v['locked'] and not v['is_raid'] for v in locks),
                         cache_age_at_capture_seconds=s['saved_instances']['update_age_seconds'])
    pvp = s.get('player_pvp_progression', {})
    lookups = {k: dict(tool=t, needs=n) for k, (t, n) in LOOKUPS.items()}
    for area, parts in areas.items():
        observed = [k for k, state in parts.items() if state == 'observed']
        if observed:
            lookups.setdefault(area, dict(tool='inspect_snapshot', needs='snapshot_id and section',
                                          section=observed[0]))
    return dict(progress=progress, equipped_item_ids=slots, bag_capacity=bags, quests=quests,
                professions=professions, saved_instances=instances,
                pvp={k: number(pvp.get(k)) for k in ('rank', 'rank_points', 'next_rank_threshold')},
                recorded_entries={k: entries(k) for k in ('spellbook', 'reputation', 'tracked_achievements',
                    'saved_world_bosses', 'mount_collection', 'profession_recipe_view', 'equipment_durability')},
                coverage=areas, observed_sections=sum(v == 'observed' for a in areas.values() for v in a.values()),
                lookup_guide=lookups,
                section_lookup=dict(tool='inspect_snapshot', needs='snapshot_id and one observed section key'),
                limits=['Saved observations only. Null means unknown. Empty views may be filtered.',
                        'Bag totals include restricted bags. Lockouts may have expired.',
                        'Snapshot tools need the same capture in their own store. Provider IDs need confirmation.',
                        'No live market prices, automatic navigation, combat execution or eligibility checks.'],
                live=False, game_execution=False)
