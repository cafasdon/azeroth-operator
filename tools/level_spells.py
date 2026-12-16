"""Bind a level-scaled spell model to learned ranks in one save."""
import hashlib
import json
import struct
from pathlib import Path

TABLE = Path(__file__).resolve().parents[1]/'clients/forever/level-spells.json'
DIGEST = '823dacc77a69ee46b9e0634fefa0eb131b46aa8a3379f088e81132c5a31941fa'


def aura_table():
    raw = TABLE.with_name('spell-auras.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != '92f9c6e89c04cc811d508ab0d51bc20b75a7ca917518be4ab2337ce1130445b1':
        raise ValueError('Changed aura reference')
    return json.loads(raw)


def aura_setup(snapshot, table):
    groups = table.get('groups', {})
    world_buffs = table.get('world_buffs', {})
    helpful = snapshot['sections'].get('player_auras', {}).get('groups', {}).get('helpful', {})
    observed = {row['spell_id'] for row in helpful.get('entries', {}).values()
                if type(row.get('spell_id')) is int}
    names = {int(k):v for k,v in table.get('labels', {}).items()}
    names.update({x['id']:x['name'] for x in world_buffs.values()})
    selected = {}
    for group, choices in groups.items():
        names.update({x['id']:x['name'] for x in choices})
        matches = [x['id'] for x in choices if x['id'] in observed]
        # A snapshot cannot establish remaining cooldown uptime or enemy auras.
        if len(matches)==1 and group not in ('curse','infusion'):
            selected[group] = matches[0]
    # World buffs are never auto-selected so active sheet stats are never double-counted.
    observed_world = sorted(k for k, v in world_buffs.items() if v['id'] in observed)
    seen = [dict(id=k,name=names.get(k),selected=k in selected.values()) for k in sorted(observed)]
    return dict(groups=groups, world_buffs=world_buffs, observed_world_buffs=observed_world,
                selected=selected, seen=seen, captured='entries' in helpful)


def modifiers():
    raw = TABLE.with_name('spell-talents.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != 'df8225661813501f3350c90401c40675a50a170366fa72b4ef0553787bca4496':
        raise ValueError('Changed talent modifier reference')
    return json.loads(raw)


def reference():
    raw = TABLE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError('Changed spell reference')
    return json.loads(raw)['classes']


def f32(n):
    return struct.unpack('f', struct.pack('f', n))[0]


def at_level(effect, level):
    if not effect:
        return None
    gain = max(0, min(level, effect['cap'] or level) - effect['start'])
    return dict(base=f32(effect['base'] + f32(gain * effect['ppl'])), coef=effect['coef'])


def profile(snapshot, table=None):
    sections = snapshot['sections']
    stats = sections['stats']
    level, name = stats['level'], stats['class'].lower()
    if type(level) is not int or not 1 <= level <= 60:
        return {}
    known = (reference() if table is None else table).get(name, {})
    spells = {}
    for entry in sections.get('spellbook', {}).get('entries', {}).values():
        key = str(entry.get('spell_id'))
        spell = known.get(key)
        if not spell or spell['level'] > level or entry.get('passive') or entry.get('off_spec'):
            continue
        if entry.get('level_learned') not in (None, 0, spell['level']):
            continue
        spells[key] = dict(spell, id=int(key), direct=at_level(spell['direct'], level),
                           dot=at_level(spell['dot'], level))
    power = sections.get('player_resources', {}).get('primary_power', {})
    mana = power.get('maximum') if power.get('power_type') == 0 else None
    if type(mana) is not int or not 0 < mana <= 100000:
        mana = None
    # Keep projections separate. Only observed spell families can gain ranks.
    highest = {}
    for spell in spells.values():
        highest[spell['name']] = max(highest.get(spell['name'], 0), spell['rank'])
    forecast = [dict(row, id=int(key), learned=key in spells) for key, row in known.items()
                if key in spells or (row['name'] in highest and level < row['level'] <= 60
                                     and row['rank'] > highest[row['name']])]
    return dict(spells=sorted(spells.values(), key=lambda x: (x['name'], -x['rank'])),
                forecast=sorted(forecast, key=lambda x: (x['level'], x['name'], x['rank'])),
                mana=mana)
