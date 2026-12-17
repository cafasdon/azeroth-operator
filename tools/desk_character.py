"""Read-only character status, cross-alt stock, sibling add-ons and instance cues for Player Desk."""
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import stat

from tools import build_search as wire
from tools.account_inventory import AccountInventory, account, bank_observation
from tools.sync_exports import ordinary

ROOT = Path(__file__).resolve().parents[1]
INSTANCE_CUES_PATH = ROOT / 'clients/forever/instance-cues.json'
# Set to the 64-char hex SHA-256 once clients/forever/instance-cues.json is committed.
INSTANCE_CUES_SHA256 = '60864474377e44e0e448dda5ad42cc0c86b68e26239f3d62d704a5cf0d24ad4f'
INSTANCE_CUES_MAX_BYTES = 256 * 1024
ADDONS_TXT_MAX_BYTES = 128 * 1024
ADDONS_TXT_MAX_LINES = 4096

STANDING_LABELS = {
    1: 'Hated',
    2: 'Hostile',
    3: 'Unfriendly',
    4: 'Neutral',
    5: 'Friendly',
    6: 'Honored',
    7: 'Revered',
    8: 'Exalted',
}

SLOT_NAMES = {
    1: 'Head', 2: 'Neck', 3: 'Shoulders', 4: 'Shirt', 5: 'Chest',
    6: 'Waist', 7: 'Legs', 8: 'Feet', 9: 'Wrists', 10: 'Hands',
    11: 'Ring 1', 12: 'Ring 2', 13: 'Trinket 1', 14: 'Trinket 2',
    15: 'Back', 16: 'Main hand', 17: 'Off hand', 18: 'Ranged', 19: 'Tabard',
}

ENCHANTABLE_SLOTS = (5, 7, 8, 9, 10, 15, 16, 17)

_ITEM_TYPE_SLOTS = {
    1: (1,), 3: (3,), 4: (15,), 5: (5,), 6: (9,),
    7: (10,), 8: (6,), 9: (7,), 10: (8,), 14: (18,),
}

_HAND_SLOTS = {'main_hand': 16, 'off_hand': 17, 'ranged': 18}

SIBLING_ADDONS = (
    ('Questie', ('Questie',)),
    ('DBM', ('DBM-Core', 'DBM-Classic')),
    ('BigWigs', ('BigWigs',)),
    ('Baganator', ('Baganator',)),
    ('Bagnon', ('Bagnon',)),
    ('Auctionator', ('Auctionator',)),
    ('TomTom', ('TomTom',)),
    ('Plater', ('Plater',)),
    ('AtlasLootClassic', ('AtlasLootClassic',)),
    ('OpenMap', ('OpenMap',)),
)

_LINK_RE = re.compile(r'(?:\|c(?:[0-9a-fA-F]{8}|nIQ[0-9]+:))?\|H(item:[0-9:-]+)\|h[^\r\n]*\|h(?:\|r)?')
_ITEM_STRING_RE = re.compile(r'item:([0-9]+)(?::(?:-?[0-9]+)?)*')
_ADDONS_LINE_RE = re.compile(r'^([A-Za-z0-9_.\- +!]{1,128}?)\s*:\s*(enabled|disabled)$', re.IGNORECASE)
_CUE_ID_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$')
_CUE_ROLES = frozenset({'all', 'tank', 'healer', 'dps'})
_CUE_KINDS = frozenset({'dungeon', 'raid'})
_UNSET = object()


def _reject_constant(_):
    raise ValueError('Invalid JSON constant')


def _parse_utc(value):
    if not isinstance(value, str) or not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        return None
    if dt.tzinfo is None:
        return None
    return dt.astimezone(timezone.utc)


def _iso_utc(dt):
    return dt.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z')


def _clean_text(value, maximum=256):
    if (type(value) is not str or not value.strip() or len(value.encode('utf-8')) > maximum
            or any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in value)):
        return None
    return value


def enchant_name_map(catalogue):
    """Extract unambiguous slot-scoped permanent and temporary enchant names from catalogue."""
    if not isinstance(catalogue, dict):
        return {'by_slot': {}, 'permanent': {}, 'temporary': {}}
    slot_names = defaultdict(set)
    perm_names = defaultdict(set)
    for entry in catalogue.get('enchants') or ():
        if not isinstance(entry, dict):
            continue
        eid = entry.get('effectId')
        name = _clean_text(entry.get('name'), 128)
        if type(eid) is not int or eid <= 0 or name is None:
            continue
        perm_names[eid].add(name)
        types = [entry.get('type')]
        extra = entry.get('extraTypes')
        if isinstance(extra, list):
            types.extend(extra)
        enchant_type = entry.get('enchantType')
        for item_type in types:
            if item_type == 13:
                if enchant_type == 1:
                    slots = (16,)
                elif enchant_type in (2, 5):
                    slots = (17,)
                else:
                    slots = (16, 17)
            else:
                slots = _ITEM_TYPE_SLOTS.get(item_type, ())
            for slot in slots:
                slot_names[(slot, eid)].add(name)
    temp_names = defaultdict(set)
    for item in catalogue.get('consumables') or ():
        if not isinstance(item, dict):
            continue
        te = item.get('temporaryEnchant')
        name = _clean_text(item.get('name'), 128)
        if isinstance(te, dict) and type(te.get('effectId')) is int and te['effectId'] > 0 and name is not None:
            temp_names[te['effectId']].add(name)
    return {
        'by_slot': {k: next(iter(v)) for k, v in slot_names.items() if len(v) == 1},
        'permanent': {k: next(iter(v)) for k, v in perm_names.items() if len(v) == 1},
        'temporary': {k: next(iter(v)) for k, v in temp_names.items() if len(v) == 1},
    }


def saved_instances_summary(snapshot):
    """Surface saved instance lockouts and world bosses with projected UTC reset timestamps."""
    sections = snapshot.get('sections') or {}
    captured = _parse_utc(snapshot.get('captured_at'))
    saved = sections.get('saved_instances')
    lockouts = []
    if isinstance(saved, dict) and isinstance(saved.get('entries'), dict):
        for key, row in list(saved['entries'].items())[:128]:
            if not isinstance(row, dict):
                continue
            try:
                slot_id = int(key)
            except (TypeError, ValueError):
                continue
            reset_seconds = row.get('reset_seconds')
            resets_at = None
            if captured is not None and type(reset_seconds) is int and reset_seconds >= 0:
                resets_at = _iso_utc(captured + timedelta(seconds=reset_seconds))
            diff_id = row.get('difficulty_id')
            max_players = row.get('max_players')
            diff_name = row.get('difficulty_name')
            if not isinstance(diff_name, str) or not diff_name:
                if type(max_players) is int and max_players > 0:
                    diff_name = f'{max_players} Player'
                elif type(diff_id) is int:
                    diff_name = f'Difficulty {diff_id}'
                else:
                    diff_name = None
            lockouts.append({
                'id': slot_id,
                'name': row.get('name', '') if isinstance(row.get('name'), str) else '',
                'difficulty_id': diff_id if type(diff_id) is int else None,
                'difficulty': diff_name,
                'reset_seconds': reset_seconds if type(reset_seconds) is int else None,
                'resets_at': resets_at,
                'locked': bool(row.get('locked', False)),
                'extended': bool(row.get('extended', False)),
                'is_raid': bool(row.get('is_raid', False)),
                'max_players': max_players if type(max_players) is int else None,
                'encounter_progress': row.get('reported_encounter_progress')
                    if type(row.get('reported_encounter_progress')) is int else None,
                'num_encounters': row.get('encounter_total')
                    if type(row.get('encounter_total')) is int else None,
                'extension_disabled': row.get('reported_extension_disabled')
                    if type(row.get('reported_extension_disabled')) is bool else None,
            })
    lockouts.sort(key=lambda r: (
        not r['locked'],
        not r['is_raid'],
        r['reset_seconds'] is None or r['reset_seconds'] < 0,
        r['reset_seconds'] if (r['reset_seconds'] is not None and r['reset_seconds'] >= 0) else 2**31,
        r['name'].casefold(),
        r['id'],
    ))

    bosses_raw = sections.get('saved_world_bosses')
    world_bosses = []
    if isinstance(bosses_raw, dict) and isinstance(bosses_raw.get('entries'), dict):
        for key, row in list(bosses_raw['entries'].items())[:128]:
            if not isinstance(row, dict):
                continue
            try:
                slot_id = int(key)
            except (TypeError, ValueError):
                continue
            reset_seconds = row.get('reset_seconds')
            resets_at = None
            if captured is not None and type(reset_seconds) is int and reset_seconds >= 0:
                resets_at = _iso_utc(captured + timedelta(seconds=reset_seconds))
            world_bosses.append({
                'id': slot_id,
                'name': row.get('name', '') if isinstance(row.get('name'), str) else '',
                'reset_seconds': reset_seconds if type(reset_seconds) is int else None,
                'resets_at': resets_at,
            })
        world_bosses.sort(key=lambda r: (
            r['reset_seconds'] is None or r['reset_seconds'] < 0,
            r['reset_seconds'] if (r['reset_seconds'] is not None and r['reset_seconds'] >= 0) else 2**31,
            r['name'].casefold(),
            r['id'],
        ))

    return {
        'observed': isinstance(saved, dict),
        'update_age_seconds': saved.get('update_age_seconds')
            if isinstance(saved, dict) and type(saved.get('update_age_seconds')) is int else None,
        'entries': lockouts,
        'world_bosses_observed': isinstance(bosses_raw, dict),
        'world_bosses': world_bosses,
        'current_lockout_verified': False,
    }


def reputation_summary(snapshot):
    """Surface visible factions sorted by watched/high standing first, omitting empty headers."""
    sections = snapshot.get('sections') or {}
    rep = sections.get('reputation')
    entries = []
    if isinstance(rep, dict) and isinstance(rep.get('entries'), dict):
        for key, row in list(rep['entries'].items())[:512]:
            if not isinstance(row, dict):
                continue
            try:
                faction_id = int(key)
            except (TypeError, ValueError):
                continue
            name = _clean_text(row.get('name'), 256)
            if name is None:
                continue
            is_header = bool(row.get('is_header', row.get('header', False)))
            has_header_rep = row.get('is_header_with_rep') is True
            standing_id = row.get('reaction') if type(row.get('reaction')) is int else (
                row.get('standing_id') if type(row.get('standing_id')) is int else None)
            current = row.get('standing') if type(row.get('standing')) is int else (
                row.get('current') if type(row.get('current')) is int else None)
            minimum = row.get('threshold') if type(row.get('threshold')) is int else (
                row.get('min') if type(row.get('min')) is int else None)
            maximum = row.get('next_threshold') if type(row.get('next_threshold')) is int else (
                row.get('max') if type(row.get('max')) is int else None)
            if is_header and not has_header_rep:
                if (row.get('is_header_with_rep') is False
                        or standing_id is None or current is None or minimum is None or maximum is None
                        or maximum <= minimum or (standing_id == 4 and current == minimum)):
                    continue
            kind = row.get('kind', 'standard')
            if kind not in ('standard', 'renown', 'friendship', 'paragon', 'unknown'):
                kind = 'unknown'
            span = (maximum - minimum) if (minimum is not None and maximum is not None and maximum > minimum) else None
            earned = (current - minimum) if (span is not None and current is not None and minimum <= current <= maximum) else None
            capped = (
                (kind == 'standard' and standing_id == 8)
                or (kind == 'renown' and isinstance(row.get('renown'), dict) and row['renown'].get('capped') is True)
                or (kind == 'friendship' and isinstance(row.get('friendship'), dict) and 'next_threshold' not in row['friendship'])
            )
            if earned is not None and span:
                pct = round((earned * 100.0) / span, 1)
            elif kind == 'standard' and standing_id == 8:
                pct = 100.0
            else:
                pct = None
            item = {
                'id': faction_id,
                'name': name,
                'kind': kind,
                'account_wide': bool(row.get('account_wide', False)),
                'standing_id': standing_id,
                'standing_label': STANDING_LABELS.get(standing_id, 'Unknown'),
                'current': current,
                'min': minimum,
                'max': maximum,
                'earned': earned,
                'span': span,
                'pct': pct,
                'capped': capped,
                'header': is_header,
                'at_war': bool(row.get('at_war', False)),
                'watched': bool(row.get('watched', False)),
            }
            for extra in ('renown', 'friendship', 'paragon'):
                if isinstance(row.get(extra), dict):
                    item[extra] = dict(row[extra])
            entries.append(item)
    entries.sort(key=lambda r: (
        not r['watched'],
        -(r['standing_id'] if r['standing_id'] is not None else 0),
        -(r['pct'] if r['pct'] is not None else -1.0),
        -(r['current'] if r['current'] is not None else -2**31),
        r['name'].casefold(),
        r['id'],
    ))
    return {
        'observed': isinstance(rep, dict),
        'coverage': rep.get('coverage') if isinstance(rep, dict) and isinstance(rep.get('coverage'), str) else None,
        'count': len(entries),
        'entries': entries,
    }


def mail_summary(snapshot, *, world=None):
    """Surface loaded inbox funds and attachments; mail is never treated as available stock."""
    sections = snapshot.get('sections') or {}
    stats = sections.get('stats') or {}
    new_mail = stats.get('new_mail_indicator') if type(stats.get('new_mail_indicator')) is bool else None

    funds_raw = sections.get('mail_funds')
    if isinstance(funds_raw, dict):
        loaded = funds_raw.get('loaded_messages') if type(funds_raw.get('loaded_messages')) is int else 0
        total = funds_raw.get('total_messages') if type(funds_raw.get('total_messages')) is int else loaded
        money_copper = 0
        cod_copper = 0
        reported = 0
        unavailable = 0
        for row in (funds_raw.get('messages') or {}).values():
            if not isinstance(row, dict):
                continue
            if row.get('status') == 'reported':
                reported += 1
                if type(row.get('money_copper')) is int and row['money_copper'] >= 0:
                    money_copper += row['money_copper']
                if type(row.get('cod_copper')) is int and row['cod_copper'] >= 0:
                    cod_copper += row['cod_copper']
            else:
                unavailable += 1
        funds = {
            'observed': True,
            'copper': money_copper,
            'cod_copper': cod_copper,
            'loaded_messages': loaded,
            'total_messages': total,
            'unloaded_messages': max(0, total - loaded),
            'reported_messages': reported,
            'unavailable_messages': unavailable,
        }
    else:
        funds = {
            'observed': False,
            'copper': None,
            'cod_copper': None,
            'loaded_messages': None,
            'total_messages': None,
            'unloaded_messages': None,
            'reported_messages': 0,
            'unavailable_messages': 0,
        }

    att_raw = sections.get('mail_attachments')
    if isinstance(att_raw, dict):
        loaded = att_raw.get('loaded_messages') if type(att_raw.get('loaded_messages')) is int else 0
        total = att_raw.get('total_messages') if type(att_raw.get('total_messages')) is int else loaded
        item_slots = 0
        item_quantity = 0
        currency_slots = 0
        unknown_attachments = 0
        sample_items = []
        sample_currencies = []
        truncated = False
        messages = att_raw.get('messages') or {}
        for msg_key in sorted(messages, key=lambda k: int(k) if str(k).isdigit() else 2**31):
            slots = messages[msg_key]
            if not isinstance(slots, dict):
                continue
            msg_num = int(msg_key) if str(msg_key).isdigit() else None
            for slot_key in sorted(slots, key=lambda k: int(k) if str(k).isdigit() else 2**31):
                row = slots[slot_key]
                if not isinstance(row, dict):
                    continue
                slot_num = int(slot_key) if str(slot_key).isdigit() else None
                kind = row.get('kind')
                if kind == 'item' and type(row.get('item_id')) is int and type(row.get('count')) is int:
                    item_slots += 1
                    item_quantity += row['count']
                    if len(sample_items) < 32:
                        item_id = row['item_id']
                        rec = world.records.get(('item', item_id)) if world else None
                        entry = {
                            'message': msg_num,
                            'slot': slot_num,
                            'item_id': item_id,
                            'count': row['count'],
                        }
                        if rec:
                            entry['name'] = rec[0]['fields']['name']
                        days = row.get('days_left')
                        if type(days) in (int, float) and math.isfinite(days) and days >= 0:
                            entry['days_left'] = round(float(days), 2)
                        sample_items.append(entry)
                    else:
                        truncated = True
                elif kind == 'currency' and type(row.get('currency_id')) is int and type(row.get('count')) is int:
                    currency_slots += 1
                    if len(sample_currencies) < 16:
                        sample_currencies.append({
                            'message': msg_num,
                            'slot': slot_num,
                            'currency_id': row['currency_id'],
                            'count': row['count'],
                        })
                    else:
                        truncated = True
                else:
                    unknown_attachments += 1
        attachments = {
            'observed': True,
            'count': item_slots + currency_slots + unknown_attachments,
            'item_slots': item_slots,
            'item_quantity': item_quantity,
            'currency_slots': currency_slots,
            'unknown_attachments': unknown_attachments,
            'loaded_messages': loaded,
            'total_messages': total,
            'unloaded_messages': max(0, total - loaded),
            'items': sample_items,
            'currencies': sample_currencies,
            'truncated': truncated,
        }
    else:
        attachments = {
            'observed': False,
            'count': None,
            'item_slots': 0,
            'item_quantity': 0,
            'currency_slots': 0,
            'unknown_attachments': 0,
            'loaded_messages': None,
            'total_messages': None,
            'unloaded_messages': None,
            'items': [],
            'currencies': [],
            'truncated': False,
        }

    return {
        'new_mail_indicator': new_mail,
        'available_stock': False,
        'funds': funds,
        'attachments': attachments,
    }


def durability_summary(snapshot):
    """Surface equipped durability percentages, damaged slots, alerts and merchant repair quote."""
    sections = snapshot.get('sections') or {}
    raw = sections.get('equipment_durability')
    repair = sections.get('repair_quote')
    alerts_raw = sections.get('durability_alerts')
    repair_copper = (repair['copper']
                     if isinstance(repair, dict) and type(repair.get('copper')) is int and repair['copper'] >= 0
                     else None)
    alerts = ({k: v for k, v in alerts_raw.items() if isinstance(k, str) and v in ('low', 'broken')}
              if isinstance(alerts_raw, dict) else None)
    if not isinstance(raw, dict) or not isinstance(raw.get('entries'), dict):
        return {
            'observed': False,
            'observed_slots': 0,
            'lowest_pct': None,
            'average_pct': None,
            'broken_count': 0,
            'damaged_slots': [],
            'repair_quote_copper': repair_copper,
            'alerts': alerts,
        }
    pcts = []
    damaged = []
    broken_count = 0
    for key, row in raw['entries'].items():
        if not isinstance(row, dict):
            continue
        try:
            slot = int(key)
        except (TypeError, ValueError):
            continue
        cur, maximum = row.get('current'), row.get('maximum')
        if type(cur) is not int or type(maximum) is not int or maximum <= 0 or not 0 <= cur <= maximum:
            continue
        pct = round((cur * 100.0) / maximum, 1)
        pcts.append(pct)
        if cur == 0:
            broken_count += 1
        if cur < maximum:
            damaged.append({
                'slot': slot,
                'slot_name': SLOT_NAMES.get(slot, f'Slot {slot}'),
                'current': cur,
                'maximum': maximum,
                'pct': pct,
                'broken': cur == 0,
            })
    damaged.sort(key=lambda r: (r['pct'], r['slot']))
    return {
        'observed': True,
        'observed_slots': len(pcts),
        'lowest_pct': min(pcts) if pcts else None,
        'average_pct': round(sum(pcts) / len(pcts), 1) if pcts else None,
        'broken_count': broken_count,
        'damaged_slots': damaged,
        'repair_quote_copper': repair_copper,
        'alerts': alerts,
    }


def _extract_permanent_enchant_id(item):
    """Parse enchantId segment from item:id:enchantId:... without exposing the raw item link."""
    link = item.get('link')
    item_id = item.get('item_id')
    if not isinstance(link, str) or type(item_id) is not int:
        return 'unknown', None
    match = _LINK_RE.fullmatch(link)
    payload = match[1] if match else link
    if not _ITEM_STRING_RE.fullmatch(payload):
        return 'unknown', None
    parts = payload.split(':')
    if len(parts) < 3 or parts[0] != 'item':
        return 'unknown', None
    try:
        parsed_id = int(parts[1])
    except ValueError:
        return 'unknown', None
    if parsed_id != item_id:
        return 'unknown', None
    raw_enchant = parts[2]
    if raw_enchant in ('', '0'):
        return 'missing', 0
    try:
        enchant_id = int(raw_enchant)
    except ValueError:
        return 'unknown', None
    if enchant_id > 0:
        return 'enchanted', enchant_id
    if enchant_id == 0:
        return 'missing', 0
    return 'unknown', None


def enchants_audit(snapshot, *, enchant_names=None):
    """Advisory weapon-enchant summary and permanent-enchant audit without assuming BiS or leaking links."""
    sections = snapshot.get('sections') or {}
    captured = _parse_utc(snapshot.get('captured_at'))
    names = enchant_names if isinstance(enchant_names, dict) else {'by_slot': {}, 'permanent': {}, 'temporary': {}}
    by_slot = names.get('by_slot') or {}
    perm_names = names.get('permanent') or {}
    temp_names = names.get('temporary') or {}

    raw_we = sections.get('weapon_enchants')
    raw_hands = raw_we.get('hands') if isinstance(raw_we, dict) and isinstance(raw_we.get('hands'), dict) else {}
    hands_out = {}
    for hand in ('main_hand', 'off_hand', 'ranged'):
        hand_data = raw_hands.get(hand)
        if not isinstance(hand_data, dict) or not isinstance(hand_data.get('entries'), dict):
            hands_out[hand] = {'observed': False, 'active': []}
            continue
        active = []
        hand_slot = _HAND_SLOTS[hand]
        for key in sorted(hand_data['entries'], key=lambda k: int(k) if str(k).isdigit() else 2**31):
            row = hand_data['entries'][key]
            if not isinstance(row, dict) or row.get('has_enchant') is not True:
                continue
            etype = row.get('enchant_type')
            if etype not in ('none', 'permanent', 'temporary', 'imbue'):
                continue
            eid = row.get('enchant_id') if type(row.get('enchant_id')) is int else None
            charges = row.get('charges') if type(row.get('charges')) is int else None
            rem_ms = row.get('remaining_milliseconds') if type(row.get('remaining_milliseconds')) is int else None
            expires_at = None
            if captured is not None and rem_ms is not None and rem_ms > 0 and etype in ('temporary', 'imbue'):
                expires_at = _iso_utc(captured + timedelta(milliseconds=rem_ms))
            ename = None
            if eid is not None:
                if etype in ('temporary', 'imbue'):
                    ename = temp_names.get(eid)
                elif etype == 'permanent':
                    ename = by_slot.get((hand_slot, eid)) or perm_names.get(eid)
            entry = {
                'row': int(key) if str(key).isdigit() else None,
                'enchant_type': etype,
                'enchant_id': eid,
                'charges': charges,
                'remaining_milliseconds': rem_ms,
                'expires_at': expires_at,
            }
            if ename is not None:
                entry['name'] = ename
            active.append(entry)
        hands_out[hand] = {'observed': True, 'active': active}

    equipment = sections.get('equipment')
    enchanted, missing, unknown, not_enchantable = [], [], [], []
    if isinstance(equipment, dict):
        for slot in ENCHANTABLE_SLOTS:
            item = equipment.get(str(slot))
            if not isinstance(item, dict) or type(item.get('item_id')) is not int:
                continue
            slot_name = SLOT_NAMES[slot]
            if slot == 17 and item.get('equip_location') == 'INVTYPE_HOLDABLE':
                not_enchantable.append({
                    'slot': slot,
                    'slot_name': slot_name,
                    'item_id': item['item_id'],
                    'reason': 'off_hand_holdable',
                })
                continue
            status, eid = _extract_permanent_enchant_id(item)
            if status == 'enchanted':
                row = {
                    'slot': slot,
                    'slot_name': slot_name,
                    'item_id': item['item_id'],
                    'enchant_id': eid,
                }
                ename = by_slot.get((slot, eid)) or perm_names.get(eid)
                if ename is not None:
                    row['name'] = ename
                enchanted.append(row)
            elif status == 'missing':
                missing.append({
                    'slot': slot,
                    'slot_name': slot_name,
                    'item_id': item['item_id'],
                })
            else:
                unknown.append({
                    'slot': slot,
                    'slot_name': slot_name,
                    'item_id': item['item_id'],
                    'reason': 'missing_or_unparsed_link',
                })

    return {
        'advisory_only': True,
        'bis_assumed': False,
        'note': 'Advisory check from saved item links and weapon enchant lists only. Best-in-slot enchants and enchant availability are not assumed.',
        'weapon_enchants': {
            'observed': isinstance(raw_we, dict),
            'hands': hands_out,
        },
        'permanent_audit': {
            'observed': isinstance(equipment, dict),
            'checked_slots': list(ENCHANTABLE_SLOTS),
            'enchanted': enchanted,
            'missing': missing,
            'unknown': unknown,
            'not_enchantable': not_enchantable,
        },
    }


def owned_auctions_summary(snapshot):
    """Surface loaded player-owned auctions without inferring prices or sale outcomes."""
    sections = snapshot.get('sections') or {}
    raw = sections.get('owned_auctions')
    if not isinstance(raw, dict) or not isinstance(raw.get('entries'), dict):
        return {'observed': False, 'count': 0, 'total_quantity': 0, 'entries': [], 'truncated': False}
    entries = []
    total_qty = 0
    truncated = False
    for key in sorted(raw['entries'], key=lambda k: int(k) if str(k).isdigit() else 2**31):
        row = raw['entries'][key]
        if not isinstance(row, dict):
            continue
        qty, item_id, auction_id, status = (
            row.get('quantity'), row.get('item_id'), row.get('auction_id'), row.get('reported_status'))
        if not all(type(v) is int for v in (qty, item_id, auction_id, status)):
            continue
        total_qty += qty
        if len(entries) < 64:
            entries.append({
                'auction_id': auction_id,
                'item_id': item_id,
                'quantity': qty,
                'reported_status': status,
            })
        else:
            truncated = True
    return {
        'observed': True,
        'count': len(raw['entries']),
        'total_quantity': total_qty,
        'entries': entries,
        'truncated': truncated,
    }


def collections_pvp_summary(snapshot):
    """Build bounded, path-free read-only summary of captured mount/toy/PvP/queue sections."""
    sections = snapshot.get('sections') or {}

    def _ascii_int(k):
        s = str(k)
        return int(s) if s.isascii() and s.isdigit() else None

    mounts_raw = sections.get('mount_collection')
    if isinstance(mounts_raw, dict) and isinstance(mounts_raw.get('entries'), dict):
        entries = []
        usable_count = 0
        favorite_count = 0
        for key, row in mounts_raw['entries'].items():
            if not isinstance(row, dict):
                continue
            name = _clean_text(row.get('name'), 256)
            if name is None:
                continue
            usable = row.get('usable') is True
            fav = row.get('favorite') is True
            if usable:
                usable_count += 1
            if fav:
                favorite_count += 1
            entries.append({
                'id': _ascii_int(key),
                'name': name,
                'usable': usable,
                'favorite': fav,
            })
        entries.sort(key=lambda r: (not r['favorite'], not r['usable'], r['name'].casefold()))
        cat_count = mounts_raw.get('catalogue_count')
        mounts = {
            'observed': True,
            'catalogue_count': cat_count if type(cat_count) is int and cat_count >= 0 else None,
            'collected_count': len(entries),
            'usable_count': usable_count,
            'favorite_count': favorite_count,
            'sample': entries[:32],
            'truncated': len(entries) > 32,
        }
    else:
        mounts = {'observed': False, 'catalogue_count': None, 'collected_count': 0, 'usable_count': 0,
                  'favorite_count': 0, 'sample': [], 'truncated': False}

    toys_raw = sections.get('toy_collection_view')
    if isinstance(toys_raw, dict) and isinstance(toys_raw.get('entries'), dict):
        collected = []
        favorite_count = 0
        for key, row in toys_raw['entries'].items():
            if not isinstance(row, dict):
                continue
            name = _clean_text(row.get('name'), 256)
            if name is None:
                continue
            if row.get('collected') is True:
                fav = row.get('favorite') is True
                if fav:
                    favorite_count += 1
                collected.append({
                    'id': _ascii_int(key),
                    'name': name,
                    'favorite': fav,
                })
        collected.sort(key=lambda r: (not r['favorite'], r['name'].casefold()))
        disp = toys_raw.get('displayed_count')
        toys = {
            'observed': True,
            'coverage': _clean_text(toys_raw.get('coverage'), 64) or 'filtered_journal',
            'displayed_count': disp if type(disp) is int and disp >= 0 else len(toys_raw['entries']),
            'collected_count': len(collected),
            'favorite_count': favorite_count,
            'sample': collected[:32],
            'truncated': len(collected) > 32,
        }
    else:
        toys = {'observed': False, 'coverage': None, 'displayed_count': 0, 'collected_count': 0,
                'favorite_count': 0, 'sample': [], 'truncated': False}

    pvp_raw = sections.get('player_pvp_progression')
    if isinstance(pvp_raw, dict) and type(pvp_raw.get('rank')) is int and pvp_raw['rank'] >= 0:
        def _opt_int(k):
            v = pvp_raw.get(k)
            return v if type(v) is int and v >= 0 else None
        pvp = {
            'observed': True,
            'rank': _opt_int('rank'),
            'rank_points': _opt_int('rank_points'),
            'next_rank_threshold': _opt_int('next_rank_threshold'),
            'max_rank': _opt_int('max_rank'),
            'current_week_max_rank': _opt_int('current_week_max_rank'),
            'previous_week_max_rank': _opt_int('previous_week_max_rank'),
            'reported_season_id': _opt_int('reported_season_id'),
        }
    else:
        pvp = {'observed': False}

    queues_raw = sections.get('battlefield_queue_slots')
    if isinstance(queues_raw, dict) and isinstance(queues_raw.get('entries'), dict):
        slots = []
        active_count = 0
        for key in sorted(queues_raw['entries'], key=lambda k: (_ascii_int(k) is None, _ascii_int(k) or 0)):
            row = queues_raw['entries'][key]
            if not isinstance(row, dict):
                continue
            status = row.get('reported_status')
            if status not in ('none', 'queued', 'confirm', 'active', 'locked'):
                continue
            if status != 'none':
                active_count += 1
            slots.append({'slot': _ascii_int(key), 'status': status})
        slot_count = queues_raw.get('reported_slot_count')
        battlefield_queues = {
            'observed': True,
            'reported_slot_count': slot_count if type(slot_count) is int and slot_count >= 0 else len(slots),
            'active_count': active_count,
            'slots': slots[:32],
        }
    else:
        battlefield_queues = {'observed': False, 'reported_slot_count': 0, 'active_count': 0, 'slots': []}

    return {
        'mounts': mounts,
        'toys': toys,
        'pvp': pvp,
        'battlefield_queues': battlefield_queues,
    }


def character_status(snapshot, *, world=None, enchant_names=None):
    """Build report['character'] from already-captured Forever snapshot sections."""
    sections = snapshot.get('sections') or {}
    wallet = sections.get('wallet')
    wallet_copper = (wallet['copper']
                     if isinstance(wallet, dict) and type(wallet.get('copper')) is int and wallet['copper'] >= 0
                     else None)
    return {
        'saved_instances': saved_instances_summary(snapshot),
        'reputation': reputation_summary(snapshot),
        'mail': mail_summary(snapshot, world=world),
        'durability': durability_summary(snapshot),
        'enchants': enchants_audit(snapshot, enchant_names=enchant_names),
        'owned_auctions': owned_auctions_summary(snapshot),
        'collections_pvp': collections_pvp_summary(snapshot),
        'wallet_copper': wallet_copper,
    }


def relevant_item_ids(snapshot, crafts=None, quests=None, *, limit=512):
    """Collect bounded item IDs relevant to crafts, quest item objectives and carried bags."""
    ordered = []
    seen = set()

    def add(value):
        if len(ordered) >= limit:
            return
        if type(value) is int and 1 <= value <= 4_294_967_295 and value not in seen:
            seen.add(value)
            ordered.append(value)

    if isinstance(crafts, dict):
        for group in ('recipes', 'components', 'referenceRecipes', 'referenceComponents'):
            for recipe in crafts.get(group) or ():
                if not isinstance(recipe, dict):
                    continue
                for mat in recipe.get('materials') or ():
                    if isinstance(mat, dict):
                        add(mat.get('id'))
                add(recipe.get('output_item_id'))
        for use in crafts.get('uses') or ():
            if isinstance(use, dict):
                add(use.get('id'))

    for quest in quests or ():
        if not isinstance(quest, dict):
            continue
        for target in quest.get('targets') or ():
            if isinstance(target, dict) and target.get('kind') == 'item':
                for item_id in target.get('ids') or ():
                    add(item_id)

    sections = snapshot.get('sections') or {}
    selected = sections.get('selected_recipe')
    if isinstance(selected, dict) and isinstance(selected.get('reagents'), dict):
        for item_key in selected['reagents']:
            if isinstance(item_key, str) and item_key.isdigit():
                add(int(item_key))

    bags = sections.get('bags')
    if isinstance(bags, dict):
        for slots in bags.values():
            if not isinstance(slots, dict):
                continue
            for item in slots.values():
                if isinstance(item, dict):
                    add(item.get('item_id'))

    mail = sections.get('mail_attachments')
    if isinstance(mail, dict) and isinstance(mail.get('messages'), dict):
        for slots in mail['messages'].values():
            if not isinstance(slots, dict):
                continue
            for row in slots.values():
                if isinstance(row, dict) and row.get('kind') == 'item':
                    add(row.get('item_id'))

    return ordered


def account_inventory_digest(database, account_key):
    """Read-only digest of account inventory rows for publish() cache invalidation and TOCTOU checks."""
    if not isinstance(database, Path):
        return b'\x00' * 32
    try:
        account(account_key)
        if not database.exists():
            return b'\x00' * 32
        inventory = AccountInventory(database)
        with closing(inventory._connect(write=False)) as conn:
            conn.execute('BEGIN')
            chars = [
                (f, v, r, n, st, sn, hashlib.sha256(data.encode('utf-8')).hexdigest())
                for f, v, r, n, st, sn, data in conn.execute(
                    'SELECT family,variant,realm,name,stamp,snapshot,data FROM characters '
                    'WHERE account=? ORDER BY family,variant,realm,name',
                    (account_key,),
                )
            ]
            banks = conn.execute(
                'SELECT family,variant,stamp,snapshot FROM shared_banks '
                'WHERE account=? ORDER BY family,variant',
                (account_key,),
            ).fetchall()
    except (OSError, ValueError, sqlite3.Error, KeyError, TypeError):
        return b'\x00' * 32
    encoded = json.dumps([chars, banks], sort_keys=True, separators=(',', ':')).encode('utf-8')
    return hashlib.sha256(encoded).digest()


def account_stock(database, account_key, snapshot, selected_snapshot_id, *, relevant_ids=(), now=None):
    """Strictly read-only cross-alt lookup and separated last_observed_character_bank projection."""
    unavailable = {
        'available': False,
        'live': False,
        'transfers_reconciled': False,
        'mail_is_available_stock': False,
        'character_count': 0,
        'alt_count': 0,
        'lastCharacterBank': None,
        'altStock': {},
        'alts': [],
        'sharedBank': None,
        'sharedBankStock': {},
        'truncated': False,
    }
    if not isinstance(database, Path):
        return unavailable
    try:
        account(account_key)
        if not database.exists():
            return unavailable
        inventory = AccountInventory(database)
        with closing(inventory._connect(write=False)) as conn:
            conn.execute('BEGIN')
            characters = [json.loads(row[0]) for row in conn.execute(
                'SELECT data FROM characters WHERE account=? ORDER BY family,variant,realm,name',
                (account_key,),
            )]
            shared_banks = [json.loads(row[0]) for row in conn.execute(
                'SELECT data FROM shared_banks WHERE account=? ORDER BY family,variant',
                (account_key,),
            )]
    except (OSError, ValueError, sqlite3.Error, KeyError, TypeError):
        return unavailable

    ref_now = now.astimezone(timezone.utc) if isinstance(now, datetime) else datetime.now(timezone.utc)
    cur_client = snapshot['client']
    cur_family = str(cur_client['family']).casefold()
    cur_variant = str(cur_client['variant']).casefold()
    cur_realm = str(snapshot['character']['realm']).casefold()
    cur_name = str(snapshot['character']['name']).casefold()
    cur_faction = (snapshot.get('sections') or {}).get('stats', {}).get('faction')
    relevant_set = {i for i in (relevant_ids or ()) if type(i) is int and 1 <= i <= 4_294_967_295}

    matching = [
        row for row in characters
        if isinstance(row, dict)
        and isinstance(row.get('client'), dict)
        and str(row['client'].get('family', '')).casefold() == cur_family
        and str(row['client'].get('variant', '')).casefold() == cur_variant
        and isinstance(row.get('character'), dict)
        and isinstance(row.get('storage'), dict)
    ]

    last_char_bank = None
    alts_all = []
    alt_matches = defaultdict(list)

    for row in matching:
        actor = row['character']
        name = actor.get('name', '')
        realm = actor.get('realm', '')
        is_current = (realm.casefold(), name.casefold()) == (cur_realm, cur_name)
        storage = row['storage']
        retained_bank = row.get('last_observed_character_bank') or bank_observation(row)

        if is_current:
            if retained_bank is not None:
                bank_dt = _parse_utc(retained_bank.get('captured_at'))
                bank_iso = _iso_utc(bank_dt) if bank_dt else retained_bank.get('captured_at')
                bank_age = max(0, round((ref_now - bank_dt).total_seconds())) if bank_dt else None
                raw_items = retained_bank.get('storage', {}).get('character_bank', {}).get('items', [])
                grouped = defaultdict(lambda: {'count': 0, 'stacks': 0, 'locations': []})
                total_qty = 0
                for item in raw_items:
                    if not isinstance(item, dict):
                        continue
                    iid, cnt = item.get('item_id'), item.get('count')
                    if type(iid) is not int or type(cnt) is not int or cnt <= 0:
                        continue
                    total_qty += cnt
                    entry = grouped[iid]
                    entry['count'] += cnt
                    entry['stacks'] += 1
                    if len(entry['locations']) < 16:
                        entry['locations'].append({
                            'container': str(item.get('container', '')),
                            'slot': str(item.get('slot', '')),
                            'count': cnt,
                        })
                ranked_ids = sorted(grouped, key=lambda i: (i not in relevant_set, -grouped[i]['count'], i))
                bank_items_out = [
                    {
                        'id': iid,
                        'count': grouped[iid]['count'],
                        'stacks': grouped[iid]['stacks'],
                        'locations': grouped[iid]['locations'],
                    }
                    for iid in ranked_ids[:256]
                ]
                last_char_bank = {
                    'observed': True,
                    'captured_at': bank_iso,
                    'age_seconds': bank_age,
                    'current': False,
                    'available_stock': False,
                    'observed_in_latest_capture': retained_bank.get('snapshot_id') == selected_snapshot_id,
                    'matches_latest_client_metadata': retained_bank.get('client') == row.get('client'),
                    'total_quantity': total_qty,
                    'stack_count': len(raw_items),
                    'distinct_items': len(grouped),
                    'items': bank_items_out,
                    'truncated': len(grouped) > 256,
                }
            continue

        alt_dt = _parse_utc(row.get('captured_at'))
        alt_iso = _iso_utc(alt_dt) if alt_dt else row.get('captured_at')
        alt_age = max(0, round((ref_now - alt_dt).total_seconds())) if alt_dt else None
        same_realm = realm.casefold() == cur_realm
        alt_faction = (row.get('stats') or {}).get('faction')
        same_faction = (alt_faction == cur_faction) if (alt_faction and cur_faction) else None

        def scope_total(scope_name):
            saved = storage.get(scope_name)
            if not isinstance(saved, dict):
                return None
            return sum(
                i['count'] for i in saved.get('items', ())
                if isinstance(i, dict) and type(i.get('item_id')) is int and type(i.get('count')) is int
            )

        alt_bank_iso = None
        alt_bank_age = None
        alt_bank_qty = None
        if retained_bank is not None:
            bdt = _parse_utc(retained_bank.get('captured_at'))
            alt_bank_iso = _iso_utc(bdt) if bdt else retained_bank.get('captured_at')
            alt_bank_age = max(0, round((ref_now - bdt).total_seconds())) if bdt else None
            alt_bank_qty = sum(
                i['count'] for i in retained_bank.get('storage', {}).get('character_bank', {}).get('items', ())
                if isinstance(i, dict) and type(i.get('item_id')) is int and type(i.get('count')) is int
            )

        alts_all.append({
            'character': name,
            'realm': realm,
            'faction': alt_faction,
            'same_realm': same_realm,
            'same_faction': same_faction,
            'captured_at': alt_iso,
            'age_seconds': alt_age,
            'bags_observed': 'bags' in storage,
            'bags_items': scope_total('bags'),
            'bank_observed': 'character_bank' in storage,
            'bank_items': scope_total('character_bank'),
            'last_bank_captured_at': alt_bank_iso,
            'last_bank_age_seconds': alt_bank_age,
            'last_bank_items': alt_bank_qty,
            'mail_observed': 'mail_attachments' in storage,
            'mail_items': scope_total('mail_attachments'),
        })

        if not relevant_set:
            continue

        def collect_scope(items, location, captured_at, age_seconds, *, historical, available):
            counts = defaultdict(int)
            for item in items:
                if not isinstance(item, dict):
                    continue
                if location == 'mail' and item.get('kind') != 'item':
                    continue
                iid, cnt = item.get('item_id'), item.get('count')
                if type(iid) is int and iid in relevant_set and type(cnt) is int and cnt > 0:
                    counts[iid] += cnt
            for iid, cnt in counts.items():
                alt_matches[iid].append({
                    'character': name,
                    'realm': realm,
                    'faction': alt_faction,
                    'same_realm': same_realm,
                    'same_faction': same_faction,
                    'location': location,
                    'count': cnt,
                    'captured_at': captured_at,
                    'age_seconds': age_seconds,
                    'historical': historical,
                    'available_stock': available,
                })

        for scope_name, loc, avail in (
            ('bags', 'bags', True),
            ('equipment', 'equipment', False),
            ('character_bank', 'character_bank', True),
            ('mail_attachments', 'mail', False),
        ):
            saved = storage.get(scope_name)
            if isinstance(saved, dict):
                collect_scope(saved.get('items', ()), loc, alt_iso, alt_age, historical=False, available=avail)
        if 'character_bank' not in storage and retained_bank is not None:
            collect_scope(
                retained_bank.get('storage', {}).get('character_bank', {}).get('items', ()),
                'last_observed_character_bank',
                alt_bank_iso,
                alt_bank_age,
                historical=True,
                available=False,
            )

    alts_all.sort(key=lambda r: (
        not r['same_realm'],
        r['same_faction'] is not True,
        r['age_seconds'] if r['age_seconds'] is not None else 2**31,
        r['realm'].casefold(),
        r['character'].casefold(),
    ))

    alt_stock = {}
    truncated = len(alts_all) > 32
    for iid in sorted(alt_matches)[:256]:
        rows = alt_matches[iid]
        rows.sort(key=lambda r: (
            not r['same_realm'],
            r['same_faction'] is not True,
            r['historical'],
            r['location'] == 'mail',
            -r['count'],
            r['realm'].casefold(),
            r['character'].casefold(),
        ))
        if len(rows) > 16:
            truncated = True
        alt_stock[str(iid)] = rows[:16]
    if len(alt_matches) > 256:
        truncated = True

    shared_summary = None
    shared_stock = {}
    for bank_row in shared_banks:
        if not isinstance(bank_row, dict) or not isinstance(bank_row.get('client'), dict):
            continue
        if (str(bank_row['client'].get('family', '')).casefold() != cur_family
                or str(bank_row['client'].get('variant', '')).casefold() != cur_variant):
            continue
        items = bank_row.get('storage', {}).get('account_bank', {}).get('items', [])
        s_dt = _parse_utc(bank_row.get('captured_at'))
        s_iso = _iso_utc(s_dt) if s_dt else bank_row.get('captured_at')
        s_age = max(0, round((ref_now - s_dt).total_seconds())) if s_dt else None
        counts = defaultdict(int)
        total_qty = 0
        for item in items:
            if not isinstance(item, dict):
                continue
            iid, cnt = item.get('item_id'), item.get('count')
            if type(iid) is int and type(cnt) is int and cnt > 0:
                total_qty += cnt
                if iid in relevant_set:
                    counts[iid] += cnt
        shared_summary = {
            'observed': True,
            'captured_at': s_iso,
            'age_seconds': s_age,
            'available_stock': False,
            'total_quantity': total_qty,
            'stack_count': len(items),
        }
        shared_stock = {str(iid): counts[iid] for iid in sorted(counts)[:256]}
        break

    return {
        'available': True,
        'live': False,
        'transfers_reconciled': False,
        'mail_is_available_stock': False,
        'character_count': len(matching),
        'alt_count': len(alts_all),
        'lastCharacterBank': last_char_bank,
        'altStock': alt_stock,
        'alts': alts_all[:32],
        'sharedBank': shared_summary,
        'sharedBankStock': shared_stock,
        'truncated': truncated,
    }


def _is_ordinary_dir(path):
    try:
        checked = ordinary(path)
        return checked.is_dir()
    except (OSError, ValueError):
        return False


def _read_addons_txt(path):
    try:
        checked = ordinary(path)
        with checked.open('rb') as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                    or getattr(info, 'st_file_attributes', 0) & 0x400):
                return None
            raw = stream.read(ADDONS_TXT_MAX_BYTES + 1)
        if len(raw) > ADDONS_TXT_MAX_BYTES:
            return None
        text = raw.decode('utf-8-sig')
    except (OSError, ValueError, UnicodeDecodeError):
        return None
    lines = text.splitlines()
    if len(lines) > ADDONS_TXT_MAX_LINES:
        return None
    states = {}
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith('#'):
            continue
        match = _ADDONS_LINE_RE.fullmatch(stripped)
        if match:
            states[match[1].strip().casefold()] = match[2].lower() == 'enabled'
    return states


def _safe_component(value):
    if (type(value) is not str or not 1 <= len(value) <= 128
            or value in ('.', '..') or any(c in value for c in '/\\:\x00')
            or any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in value)):
        return None
    return value


def _find_character_addons_txt(account_dir, snapshot):
    """Locate character-level AddOns.txt (Realm/Name or Forever ServerID/Name-Realm) when uniquely matched."""
    if not isinstance(snapshot, dict) or not _is_ordinary_dir(account_dir):
        return None
    actor = snapshot.get('character')
    if not isinstance(actor, dict):
        return None
    name = _safe_component(actor.get('name'))
    realm = _safe_component(actor.get('realm'))
    if not name or not realm:
        return None
    direct = account_dir / realm / name / 'AddOns.txt'
    try:
        if ordinary(direct).is_file():
            return direct
    except (OSError, ValueError):
        return None
    realm_names = {realm.casefold(), realm.replace(' ', '').casefold()}
    qualified_targets = {
        f'{name}-{realm}'.casefold(),
        f'{name}-{realm.replace(" ", "")}'.casefold(),
    }
    first_token = realm.split()[0] if realm.split() else ''
    if first_token:
        qualified_targets.add(f'{name}-{first_token}'.casefold())
    targets = qualified_targets | {name.casefold()}
    numeric_targets = qualified_targets | ({name.casefold()} if '-' in name else set())
    matches = []
    try:
        with os.scandir(account_dir) as top:
            for idx, entry in enumerate(top):
                if idx >= 64:
                    break
                if entry.name.casefold() == 'savedvariables':
                    continue
                is_realm_dir = entry.name.casefold() in realm_names
                is_numeric_dir = entry.name.isdigit()
                # Only inspect matching realm directories or Forever numeric realm-ID folders.
                if not is_realm_dir and not is_numeric_dir:
                    continue
                sub = Path(entry.path)
                if not _is_ordinary_dir(sub):
                    continue
                allowed = targets if is_realm_dir else numeric_targets
                with os.scandir(sub) as inner:
                    for j, child in enumerate(inner):
                        if j >= 64:
                            break
                        if child.name.casefold() not in allowed:
                            continue
                        candidate = Path(child.path) / 'AddOns.txt'
                        try:
                            if ordinary(candidate).is_file():
                                matches.append(candidate)
                        except (OSError, ValueError):
                            continue
    except OSError:
        return None
    return matches[0] if len(matches) == 1 else None


def detect_sibling_addons(export_path, snapshot=None):
    """Zero-schema-break probe of Interface/AddOns folders and WTF AddOns.txt without leaking paths."""
    detected = {
        canonical: {'installed': False, 'enabled': False, 'folders': []}
        for canonical, _ in SIBLING_ADDONS
    }
    if not isinstance(export_path, (str, Path)):
        return {
            'available': False,
            'addonsTxtObserved': False,
            'installed': [],
            'enabled': [],
            'detected': detected,
        }
    path = Path(export_path)
    parents = path.parents
    addons_dir = (parents[4] / 'Interface' / 'AddOns') if len(parents) >= 5 else None
    account_dir = parents[1] if len(parents) >= 2 else None
    addons_available = bool(addons_dir is not None and _is_ordinary_dir(addons_dir))

    merged_states = {}
    addons_txt_observed = False
    if account_dir is not None and _is_ordinary_dir(account_dir):
        acc_states = _read_addons_txt(account_dir / 'AddOns.txt')
        if acc_states is not None:
            merged_states.update(acc_states)
            addons_txt_observed = True
        char_txt = _find_character_addons_txt(account_dir, snapshot)
        if char_txt is not None:
            char_states = _read_addons_txt(char_txt)
            if char_states is not None:
                merged_states.update(char_states)
                addons_txt_observed = True

    if addons_available:
        for canonical, folders in SIBLING_ADDONS:
            present = [folder for folder in folders if _is_ordinary_dir(addons_dir / folder)]
            is_installed = bool(present)
            if not is_installed:
                is_enabled = False
            elif not addons_txt_observed:
                is_enabled = None
            else:
                folder_states = {folder: merged_states.get(folder.casefold()) for folder in present}
                if canonical == 'DBM' and folder_states.get('DBM-Core') is False:
                    is_enabled = False
                elif any(state is True for state in folder_states.values()):
                    is_enabled = True
                elif all(state is False for state in folder_states.values()):
                    is_enabled = False
                else:
                    is_enabled = None
            detected[canonical] = {
                'installed': is_installed,
                'enabled': is_enabled,
                'folders': present,
            }

    return {
        'available': addons_available,
        'addonsTxtObserved': addons_txt_observed,
        'installed': sorted(name for name, info in detected.items() if info['installed']),
        'enabled': sorted(name for name, info in detected.items() if info['enabled'] is True),
        'detected': detected,
    }


def sibling_addons_digest(result):
    """Deterministic 32-byte digest of siblingAddons state for publish() cache invalidation."""
    encoded = json.dumps(result, sort_keys=True, separators=(',', ':')).encode('utf-8')
    return hashlib.sha256(encoded).digest()


def _validate_instance_cues(data):
    if type(data) is not dict or set(data) != {'schema_version', 'instances'}:
        raise ValueError('Invalid instance cues envelope')
    if data['schema_version'] != 1 or type(data['instances']) is not dict or len(data['instances']) > 128:
        raise ValueError('Invalid instance cues version or size')
    cleaned = {}
    for area_key, inst in data['instances'].items():
        if (type(area_key) is not str or not area_key.isascii() or not area_key.isdecimal()
                or str(int(area_key)) != area_key or not 1 <= int(area_key) <= 4_294_967_295):
            raise ValueError('Invalid instance area ID')
        if type(inst) is not dict or set(inst) != {'name', 'kind', 'level_range', 'max_players', 'cues'}:
            raise ValueError('Invalid instance cue fields')
        name = _clean_text(inst['name'], 128)
        kind = inst['kind']
        level_range = inst['level_range']
        max_players = inst['max_players']
        cues = inst['cues']
        if (name is None or kind not in _CUE_KINDS
                or type(level_range) is not list or len(level_range) != 2
                or any(type(v) is not int or not 1 <= v <= 60 for v in level_range)
                or level_range[0] > level_range[1]
                or type(max_players) is not int or not 1 <= max_players <= 40
                or type(cues) is not list or not 1 <= len(cues) <= 16):
            raise ValueError('Invalid instance cue metadata')
        seen_ids = set()
        clean_cues = []
        for cue in cues:
            if (type(cue) is not dict
                    or not {'id', 'role', 'action'} <= cue.keys()
                    or set(cue) - {'id', 'role', 'action', 'boss', 'prep_item_ids'}):
                raise ValueError('Invalid cue entry')
            cid = cue['id']
            role = cue['role']
            action = _clean_text(cue['action'], 140)
            if (type(cid) is not str or not _CUE_ID_RE.fullmatch(cid) or cid in seen_ids
                    or role not in _CUE_ROLES or action is None):
                raise ValueError('Invalid cue values')
            seen_ids.add(cid)
            row = {'id': cid, 'role': role, 'action': action}
            if 'boss' in cue and cue['boss'] is not None:
                boss = _clean_text(cue['boss'], 80)
                if boss is None:
                    raise ValueError('Invalid cue boss')
                row['boss'] = boss
            if 'prep_item_ids' in cue:
                items = cue['prep_item_ids']
                if (type(items) is not list or len(items) > 16
                        or any(type(i) is not int or not 1 <= i <= 4_294_967_295 for i in items)):
                    raise ValueError('Invalid cue prep_item_ids')
                row['prep_item_ids'] = list(items)
            clean_cues.append(row)
        cleaned[area_key] = {
            'name': name,
            'kind': kind,
            'level_range': list(level_range),
            'max_players': max_players,
            'cues': clean_cues,
        }
    return {'schema_version': 1, 'instances': cleaned}


def load_instance_cues(path=None, expected_sha256=_UNSET):
    """Load, schema-validate and optionally SHA-256-verify clients/forever/instance-cues.json."""
    target = ordinary(Path(path) if path is not None else INSTANCE_CUES_PATH)
    with target.open('rb') as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                or getattr(info, 'st_file_attributes', 0) & 0x400):
            raise ValueError('Instance cues file must be an ordinary single-link file')
        raw = stream.read(INSTANCE_CUES_MAX_BYTES + 1)
    if len(raw) > INSTANCE_CUES_MAX_BYTES:
        raise ValueError('Instance cues exceed byte limit')
    sha = hashlib.sha256(raw).hexdigest()
    pin = INSTANCE_CUES_SHA256 if expected_sha256 is _UNSET else expected_sha256
    if pin is not None and sha != pin:
        raise ValueError('Instance cues checksum mismatch')
    parsed = json.loads(raw.decode('utf-8'), object_pairs_hook=wire.unique_object, parse_constant=_reject_constant)
    return _validate_instance_cues(parsed), sha


def instance_cues(path=None, expected_sha256=_UNSET):
    """Return report['instanceCues'] cleanly without leaking paths; unavailable when absent/invalid."""
    try:
        validated, sha = load_instance_cues(path=path, expected_sha256=expected_sha256)
    except (OSError, ValueError, TypeError, UnicodeDecodeError, RecursionError):
        return {'available': False, 'schema_version': None, 'sha256': None, 'instances': {}}
    return {
        'available': True,
        'schema_version': validated['schema_version'],
        'sha256': sha,
        'instances': validated['instances'],
    }


def instance_cues_digest(path=None, expected_sha256=_UNSET):
    """Return 32-byte digest of validated instance cues for publish() cache key and TOCTOU check."""
    try:
        _, sha = load_instance_cues(path=path, expected_sha256=expected_sha256)
        return bytes.fromhex(sha)
    except (OSError, ValueError, TypeError, UnicodeDecodeError, RecursionError):
        return b'\x00' * 32
