"""Deterministic paired CRN physical combat kernel for Forever levels 1-60."""
import hashlib
import json
from math import isfinite, sqrt
from random import Random
from statistics import fmean, stdev

from tools import gear_builds

MODEL = 'physical_combat_v2'
BOUNDS = dict(
    duration_seconds=(1, 300),
    trials=(1, 512),
    seed=(0, 2**31 - 1),
    level=(1, 60),
    target_level=(1, 63),
    target_armor=(0, 25000),
)
CLASS_IDS = {
    'warrior': 1,
    'paladin': 2,
    'hunter': 3,
    'rogue': 4,
    'shaman': 7,
    'druid': 11,
}
CLASS_SPECS = {
    'warrior': {
        'arms': ('arms', 'dpsWarrior'),
        'fury': ('fury', 'dpsWarrior'),
        'dpswarrior': ('fury', 'dpsWarrior'),
        'protection': ('protection', 'protectionWarrior'),
        'protectionwarrior': ('protection', 'protectionWarrior'),
    },
    'rogue': {
        'rogue': ('rogue', 'rogue'),
        'combat': ('rogue', 'rogue'),
        'assassination': ('rogue', 'rogue'),
        'subtlety': ('rogue', 'rogue'),
    },
    'hunter': {
        'hunter': ('hunter', 'hunter'),
        'marksmanship': ('hunter', 'hunter'),
        'beast_mastery': ('hunter', 'hunter'),
        'survival': ('hunter', 'hunter'),
    },
    'paladin': {
        'retribution': ('retribution', 'retributionPaladin'),
        'retributionpaladin': ('retribution', 'retributionPaladin'),
        'protection': ('retribution', 'protectionPaladin'),
        'protectionpaladin': ('retribution', 'protectionPaladin'),
    },
    'shaman': {
        'enhancement': ('enhancement', 'enhancementShaman'),
        'enhancementshaman': ('enhancement', 'enhancementShaman'),
    },
    'druid': {
        'feral_cat': ('feral_cat', 'feralCatDruid'),
        'feralcatdruid': ('feral_cat', 'feralCatDruid'),
        'cat': ('feral_cat', 'feralCatDruid'),
        'feral_bear': ('feral_bear', 'feralBearDruid'),
        'feralbeardruid': ('feral_bear', 'feralBearDruid'),
        'bear': ('feral_bear', 'feralBearDruid'),
    },
}
DEFAULT_SPEC = {
    'warrior': 'fury',
    'rogue': 'rogue',
    'hunter': 'hunter',
    'paladin': 'retribution',
    'shaman': 'enhancement',
    'druid': 'feral_cat',
}
WEAPON_TYPES = {
    'axe': 1, 'dagger': 2, 'fist': 3, 'mace': 4, 'offhand': 5,
    'polearm': 6, 'shield': 7, 'staff': 8, 'sword': 9,
}
RANGED_TYPES = {
    'bow': 1, 'crossbow': 2, 'gun': 3, 'thrown': 4, 'wand': 5,
    'idol': 6, 'libram': 7, 'totem': 8, 'sigil': 9,
}
SCENARIO_REQUIRED = frozenset(('duration_seconds', 'trials', 'seed', 'class', 'level'))
SCENARIO_OPTIONAL = frozenset((
    'spec', 'target_level', 'target_armor', 'mitigation_percent',
    'in_front', 'execute_phase_percent', 'starting_rage',
))
LOADOUT_KEYS = frozenset((
    'id', 'item_id', 'name', 'main_hand', 'off_hand', 'ranged',
    'attack_power', 'ranged_attack_power', 'feral_attack_power',
    'hit_percent', 'crit_percent', 'haste_percent', 'armor_penetration',
    'weapon_skill_bonus', 'oh_damage_bonus_percent', 'crit_damage_multiplier',
    'spell_power', 'mana', 'mp5', 'ammo_dps', 'quiver_haste_percent',
))
WEAPON_KEYS = frozenset(('item_id', 'speed', 'low', 'high', 'weapon_type', 'hand_type', 'ranged_weapon_type'))
_RULES_CACHE = None


def _clamp(value, lo, hi):
    return lo if value < lo else hi if value > hi else value


def _int(value, lo, hi, label):
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError(f'Invalid {label}')
    return value


def _num(value, lo, hi, label):
    if type(value) not in (int, float) or not isfinite(value) or not lo <= value <= hi:
        raise ValueError(f'Invalid {label}')
    return float(value)


def load_gear_rules():
    """Load and SHA-256-verify clients/forever/gear-rules.json."""
    global _RULES_CACHE
    raw = gear_builds.RULES_PATH.read_bytes()
    if hashlib.sha256(raw).hexdigest() != gear_builds.RULES_SHA256:
        raise ValueError('Gear rules changed')
    if _RULES_CACHE is None or _RULES_CACHE[0] != raw:
        _RULES_CACHE = (raw, json.loads(raw))
    return _RULES_CACHE[1]


def resolve_class_spec(char_class, spec=None):
    if type(char_class) is not str:
        raise ValueError('Invalid class')
    cls = char_class.strip().lower()
    if cls not in CLASS_IDS:
        raise ValueError('Unsupported physical combat class')
    key = DEFAULT_SPEC[cls] if spec is None else (spec.strip().lower() if type(spec) is str else None)
    if key not in CLASS_SPECS[cls]:
        raise ValueError('Unsupported specialization for class')
    role, sim_spec = CLASS_SPECS[cls][key]
    return cls, role, sim_spec


def can_dual_wield(char_class, spec=None, rules=None):
    """Gate dual-wield eligibility by pinned gear-rules.json."""
    rules = load_gear_rules() if rules is None else rules
    _, _, sim_spec = resolve_class_spec(char_class, spec)
    return sim_spec in rules['dual_wield']


def armor_mitigation(target_armor, attacker_level, armor_penetration=0.0):
    """Classic 1-60 armor reduction fraction in [0.0, 0.75]."""
    _int(attacker_level, 1, 60, 'attacker_level')
    armor = _num(target_armor, 0, 25000, 'target_armor')
    arpen = _num(armor_penetration, 0, 25000, 'armor_penetration')
    eff = max(0.0, armor - arpen)
    if eff <= 0.0:
        return 0.0
    return min(0.75, eff / (eff + 400.0 + 85.0 * attacker_level))


def rage_conversion(level):
    """Classic / Forever rage conversion constant c(level) from sim/core/rage.go."""
    _int(level, 1, 60, 'level')
    lvl = float(level)
    return 0.0091107836 * lvl * lvl + 3.225598133 * lvl + 4.2652911


def feral_paw_weapon(level, form='feral_cat'):
    """Classic 1-60 level-scaled Feral paw weapon; ignores equipped weapon swing damage."""
    _int(level, 1, 60, 'level')
    if form == 'feral_cat':
        speed = 1.0
        base_dps = 0.90 * level + 1.0
    elif form == 'feral_bear':
        speed = 2.5
        base_dps = 0.85 * level + 1.0
    else:
        raise ValueError('Unsupported feral form')
    mean = base_dps * speed
    return dict(speed=speed, low=mean * 0.8, high=mean * 1.2, base_dps=base_dps, hand_type=1)


def normalized_speed(weapon, *, is_ranged=False):
    if is_ranged:
        return 2.8
    if weapon.get('hand_type') == 4:
        return 3.3
    if weapon.get('weapon_type') == 2:
        return 1.7
    return 2.4


def white_attack_table(level, target_level, *, hit_percent=0.0, crit_percent=5.0,
                       dual_wield=False, in_front=True, weapon_skill_bonus=0.0,
                       is_ranged=False):
    """Classic 1-60 1-roll white attack table with level-delta glancing penalty."""
    _int(level, 1, 60, 'level')
    _int(target_level, 1, 63, 'target_level')
    hit = _num(hit_percent, 0, 100, 'hit_percent') / 100.0
    crit = _num(crit_percent, 0, 100, 'crit_percent') / 100.0
    wskill = _num(weapon_skill_bonus, -50, 50, 'weapon_skill_bonus')
    if type(dual_wield) is not bool or type(in_front) is not bool or type(is_ranged) is not bool:
        raise ValueError('Invalid boolean attack table flag')
    delta = target_level - level
    skill_diff = 5.0 * delta - wskill
    base_skill_diff = 5.0 * delta - min(wskill, 0.0)
    base_miss = (0.05 + skill_diff * 0.002) if skill_diff > 10.0 else max(0.0, 0.05 + skill_diff * 0.001)
    if dual_wield and not is_ranged:
        base_miss += 0.19
    miss = _clamp(base_miss - hit, 0.0, 1.0)
    if is_ranged:
        dodge = parry = glancing = 0.0
        glance_min = glance_max = 1.0
    else:
        dodge = _clamp(0.05 + skill_diff * 0.001, 0.0, 1.0)
        if in_front:
            parry_raw = (0.05 + base_skill_diff * 0.006) if base_skill_diff > 10.0 else (0.05 + base_skill_diff * 0.001)
            parry = _clamp(parry_raw, 0.0, 1.0)
        else:
            parry = 0.0
        glancing = _clamp(0.10 + base_skill_diff * 0.02, 0.0, 1.0)
        glance_min = _clamp(1.30 - 0.05 * skill_diff, 0.01, 0.91)
        glance_max = _clamp(1.20 - 0.03 * skill_diff, 0.20, 0.99)
        if glance_min > glance_max:
            glance_min = glance_max
    crit_suppression = (base_skill_diff * 0.002) if base_skill_diff > 0.0 else 0.0
    raw_crit = _clamp(crit - crit_suppression, 0.0, 1.0)
    rem = 1.0
    p_miss = min(rem, miss); rem -= p_miss
    p_dodge = min(rem, dodge); rem -= p_dodge
    p_parry = min(rem, parry); rem -= p_parry
    p_glance = min(rem, glancing); rem -= p_glance
    p_crit = min(rem, raw_crit); rem -= p_crit
    p_hit = max(0.0, rem)
    return dict(
        miss=p_miss, dodge=p_dodge, parry=p_parry, glancing=p_glance,
        crit=p_crit, hit=p_hit,
        crit_cap=max(0.0, 1.0 - p_miss - p_dodge - p_parry - p_glance),
        glance_min=glance_min, glance_max=glance_max,
        glance_avg=(glance_min + glance_max) / 2.0,
    )


def yellow_attack_table(level, target_level, *, hit_percent=0.0, crit_percent=5.0,
                        in_front=True, weapon_skill_bonus=0.0, is_ranged=False):
    """Classic 1-60 2-roll yellow ability table (Roll 1: avoid, Roll 2: crit/hit)."""
    _int(level, 1, 60, 'level')
    _int(target_level, 1, 63, 'target_level')
    hit = _num(hit_percent, 0, 100, 'hit_percent') / 100.0
    crit = _num(crit_percent, 0, 100, 'crit_percent') / 100.0
    wskill = _num(weapon_skill_bonus, -50, 50, 'weapon_skill_bonus')
    if type(in_front) is not bool or type(is_ranged) is not bool:
        raise ValueError('Invalid boolean attack table flag')
    delta = target_level - level
    skill_diff = 5.0 * delta - wskill
    base_skill_diff = 5.0 * delta - min(wskill, 0.0)
    base_miss = (0.05 + skill_diff * 0.002) if skill_diff > 10.0 else max(0.0, 0.05 + skill_diff * 0.001)
    miss = _clamp(base_miss - hit, 0.0, 1.0)
    if is_ranged:
        dodge = parry = 0.0
    else:
        dodge = _clamp(0.05 + skill_diff * 0.001, 0.0, 1.0)
        if in_front:
            parry_raw = (0.05 + base_skill_diff * 0.006) if base_skill_diff > 10.0 else (0.05 + base_skill_diff * 0.001)
            parry = _clamp(parry_raw, 0.0, 1.0)
        else:
            parry = 0.0
    rem = 1.0
    p_miss = min(rem, miss); rem -= p_miss
    p_dodge = min(rem, dodge); rem -= p_dodge
    p_parry = min(rem, parry); rem -= p_parry
    p_land = max(0.0, rem)
    crit_suppression = (base_skill_diff * 0.002) if base_skill_diff > 0.0 else 0.0
    p_crit_on_land = _clamp(crit - crit_suppression, 0.0, 1.0)
    return dict(
        miss=p_miss, dodge=p_dodge, parry=p_parry, land=p_land,
        crit_on_land=p_crit_on_land,
        effective_crit=p_land * p_crit_on_land,
        effective_hit=p_land * (1.0 - p_crit_on_land),
    )


def _parse_enum(value, mapping, label):
    if type(value) is int:
        if value not in mapping.values():
            raise ValueError(f'Invalid {label}')
        return value
    if type(value) is str:
        key = value.strip().lower()
        if key not in mapping:
            raise ValueError(f'Invalid {label}')
        return mapping[key]
    raise ValueError(f'Invalid {label}')


def _validate_weapon(weapon, slot, actor):
    if type(weapon) is not dict or not {'speed', 'low', 'high'} <= weapon.keys() or set(weapon) - WEAPON_KEYS:
        raise ValueError(f'Invalid {slot} weapon record')
    if 'item_id' in weapon:
        _int(weapon['item_id'], 1, 2**31 - 1, f'{slot}.item_id')
    speed = _num(weapon['speed'], 0.5, 10.0, f'{slot}.speed')
    low = _num(weapon['low'], 0.0, 1_000_000.0, f'{slot}.low')
    high = _num(weapon['high'], low, 1_000_000.0, f'{slot}.high')
    wtype = htype = rtype = None
    if slot == 'ranged':
        if 'weapon_type' in weapon or 'hand_type' in weapon:
            raise ValueError('Ranged weapon cannot declare melee weapon_type or hand_type')
        if 'ranged_weapon_type' in weapon:
            rtype = _parse_enum(weapon['ranged_weapon_type'], RANGED_TYPES, 'ranged_weapon_type')
            if rtype not in actor['ranged'] or rtype not in (1, 2, 3, 4):
                raise ValueError('Class cannot equip physical ranged weapon type')
    else:
        if 'ranged_weapon_type' in weapon:
            raise ValueError('Melee weapon cannot declare ranged_weapon_type')
        if 'hand_type' in weapon:
            htype = _int(weapon['hand_type'], 1, 4, f'{slot}.hand_type')
            if slot == 'main_hand' and htype == 3:
                raise ValueError('Off-hand weapon cannot occupy main_hand')
            if slot == 'off_hand' and htype not in (2, 3):
                raise ValueError('Off-hand slot requires one-hand or off-hand weapon')
            if htype == 4 and not any(actor['weapons'].values()):
                raise ValueError('Class cannot equip two-hand weapon')
        if 'weapon_type' in weapon:
            wtype = _parse_enum(weapon['weapon_type'], WEAPON_TYPES, f'{slot}.weapon_type')
            if str(wtype) not in actor['weapons'] or wtype in (5, 7):
                raise ValueError('Class cannot equip melee weapon type')
            if htype == 4 and not actor['weapons'][str(wtype)]:
                raise ValueError('Class cannot equip two-hand weapon type')
    return dict(speed=speed, low=low, high=high, weapon_type=wtype, hand_type=htype, ranged_weapon_type=rtype)


def _validate_scenario(scenario):
    if type(scenario) is not dict:
        raise ValueError('Scenario must be a dict')
    if (set(scenario) - SCENARIO_REQUIRED - SCENARIO_OPTIONAL) or (SCENARIO_REQUIRED - set(scenario)):
        raise ValueError('Invalid scenario fields')
    duration = _int(scenario['duration_seconds'], *BOUNDS['duration_seconds'], 'duration_seconds')
    trials = _int(scenario['trials'], *BOUNDS['trials'], 'trials')
    seed = _int(scenario['seed'], *BOUNDS['seed'], 'seed')
    level = _int(scenario['level'], *BOUNDS['level'], 'level')
    cls, role, sim_spec = resolve_class_spec(scenario['class'], scenario.get('spec'))
    target_level = _int(scenario.get('target_level', level), *BOUNDS['target_level'], 'target_level')
    if not -15 <= target_level - level <= 10:
        raise ValueError('target_level delta out of range')
    has_mit = 'mitigation_percent' in scenario
    target_armor = _num(scenario.get('target_armor', 0), *BOUNDS['target_armor'], 'target_armor')
    if has_mit and scenario.get('target_armor', 0) != 0:
        raise ValueError('Specify either target_armor or mitigation_percent, not both')
    mit_override = _num(scenario['mitigation_percent'], 0.0, 100.0, 'mitigation_percent') / 100.0 if has_mit else None
    in_front = scenario.get('in_front', True)
    if type(in_front) is not bool:
        raise ValueError('Invalid in_front flag')
    exec_pct = _num(scenario.get('execute_phase_percent', 20.0), 0.0, 100.0, 'execute_phase_percent')
    start_rage = _num(scenario.get('starting_rage', 0.0), 0.0, 100.0, 'starting_rage')
    return dict(
        duration_seconds=duration, trials=trials, seed=seed, level=level,
        target_level=target_level, char_class=cls, role=role, sim_spec=sim_spec,
        target_armor=target_armor, mit_override=mit_override, in_front=in_front,
        execute_phase_percent=exec_pct, starting_rage=start_rage,
    )


def _validate_loadout(raw, scen, actor, rules):
    if type(raw) is not dict or set(raw) - LOADOUT_KEYS:
        raise ValueError('Invalid loadout record')
    if 'id' in raw and 'item_id' in raw and raw['id'] != raw['item_id']:
        raise ValueError('Conflicting id and item_id in loadout')
    ident = _int(raw.get('id', raw.get('item_id')), 1, 2**31 - 1, 'loadout id')
    name = raw.get('name')
    if name is not None and (type(name) is not str or not 1 <= len(name) <= 128):
        raise ValueError('Invalid loadout name')
    mh = _validate_weapon(raw['main_hand'], 'main_hand', actor) if raw.get('main_hand') is not None else None
    oh = _validate_weapon(raw['off_hand'], 'off_hand', actor) if raw.get('off_hand') is not None else None
    ranged = _validate_weapon(raw['ranged'], 'ranged', actor) if raw.get('ranged') is not None else None
    if oh is not None:
        if scen['sim_spec'] not in rules['dual_wield']:
            raise ValueError('Class/specialization cannot dual-wield')
        if mh is None:
            raise ValueError('Off-hand weapon requires a main_hand weapon')
        if mh['hand_type'] == 4:
            raise ValueError('Two-hand main-hand weapon cannot pair with an off-hand weapon')
    if scen['char_class'] == 'hunter':
        if ranged is None and mh is None:
            raise ValueError('Hunter loadout requires a ranged or main_hand weapon')
    elif scen['char_class'] != 'druid' and mh is None:
        raise ValueError('Melee class requires a main_hand weapon')
    ap = _num(raw.get('attack_power', 0.0), 0.0, 100_000.0, 'attack_power')
    rap = _num(raw.get('ranged_attack_power', ap), 0.0, 100_000.0, 'ranged_attack_power')
    fap = _num(raw.get('feral_attack_power', 0.0), 0.0, 100_000.0, 'feral_attack_power')
    hit = _num(raw.get('hit_percent', 0.0), 0.0, 100.0, 'hit_percent')
    crit = _num(raw.get('crit_percent', 5.0), 0.0, 100.0, 'crit_percent')
    haste = _num(raw.get('haste_percent', 0.0), 0.0, 200.0, 'haste_percent')
    arpen = _num(raw.get('armor_penetration', 0.0), 0.0, 25_000.0, 'armor_penetration')
    wskill = _num(raw.get('weapon_skill_bonus', 0.0), -50.0, 50.0, 'weapon_skill_bonus')
    oh_bonus = _num(raw.get('oh_damage_bonus_percent', 0.0), 0.0, 100.0, 'oh_damage_bonus_percent')
    crit_mult = _num(raw.get('crit_damage_multiplier', 2.0), 1.5, 3.0, 'crit_damage_multiplier')
    sp = _num(raw.get('spell_power', 0.0), 0.0, 20_000.0, 'spell_power')
    default_mana = max(180.0, 90.0 + scen['level'] * 48.0)
    mana = _num(raw.get('mana', default_mana), 0.0, 100_000.0, 'mana')
    mp5 = _num(raw.get('mp5', 0.0), 0.0, 5_000.0, 'mp5')
    ammo_dps = _num(raw.get('ammo_dps', 0.0), 0.0, 200.0, 'ammo_dps')
    quiver_haste = _num(raw.get('quiver_haste_percent', 0.0), 0.0, 30.0, 'quiver_haste_percent')
    return dict(
        id=ident, name=name, main_hand=mh, off_hand=oh, ranged=ranged,
        attack_power=ap, ranged_attack_power=rap, feral_attack_power=fap,
        hit_percent=hit, crit_percent=crit, haste_percent=haste,
        armor_penetration=arpen, weapon_skill_bonus=wskill,
        oh_damage_bonus_percent=oh_bonus, crit_damage_multiplier=crit_mult,
        spell_power=sp, mana=mana, mp5=mp5, ammo_dps=ammo_dps,
        quiver_haste_percent=quiver_haste,
    )


def _roll_white(rng_rand, t_miss, t_parry, t_glance, t_crit,
                g_min, g_span, low, width, armor_mult, crit_mult):
    """Single-roll white outcome -> (damage, is_miss, is_dp, is_glance, is_crit).

    Always draws a fixed 3 uniform variates so hit/weapon-skill comparisons stay
    CRN-synchronised across every swing.
    """
    u = rng_rand()
    u_dmg = rng_rand()
    u_gl = rng_rand()
    if u < t_miss:
        return 0.0, 1, 0, 0, 0
    if u < t_parry:
        return 0.0, 0, 1, 0, 0
    dmg = (low + width * u_dmg) * armor_mult
    if u < t_glance:
        return dmg * (g_min + g_span * u_gl), 0, 0, 1, 0
    if u < t_crit:
        return dmg * crit_mult, 0, 0, 0, 1
    return dmg, 0, 0, 0, 0


def _roll_yellow(rng_rand, y_miss, y_parry, y_crit, low, width, dmg_mult, crit_mult):
    """Two-roll yellow outcome -> (damage, landed, is_miss, is_dp, is_crit).

    Always draws a fixed 3 uniform variates to preserve CRN stream alignment.
    """
    u1 = rng_rand()
    u_dmg = rng_rand()
    u2 = rng_rand()
    if u1 < y_miss:
        return 0.0, False, 1, 0, 0
    if u1 < y_parry:
        return 0.0, False, 0, 1, 0
    dmg = (low + width * u_dmg) * dmg_mult
    if u2 < y_crit:
        return dmg * crit_mult, True, 0, 0, 1
    return dmg, True, 0, 0, 0


def _run_loadout(cfg, scen):
    duration = float(scen['duration_seconds'])
    trials = scen['trials']
    seed_base = scen['seed'] << 12
    level = scen['level']
    target_level = scen['target_level']
    cls = scen['char_class']
    role = scen['role']
    in_front = scen['in_front']
    mit = (scen['mit_override'] if scen['mit_override'] is not None
           else armor_mitigation(scen['target_armor'], level, cfg['armor_penetration']))
    armor_mult = 1.0 - mit
    crit_mult = cfg['crit_damage_multiplier']
    base_haste = 1.0 + cfg['haste_percent'] / 100.0
    is_feral = cls == 'druid'
    is_ranged_hunter = cls == 'hunter' and cfg['ranged'] is not None
    dual_wield = (not is_feral) and (not is_ranged_hunter) and (cfg['off_hand'] is not None)

    if is_feral:
        mh_w = feral_paw_weapon(level, role)
        eff_ap = cfg['attack_power'] + cfg['feral_attack_power']
    else:
        mh_w = cfg['main_hand']
        eff_ap = cfg['attack_power']
        if cls == 'shaman' and level < 30:
            eff_ap += 50.0 + level * 6.5

    oh_w = cfg['off_hand'] if dual_wield else None
    r_w = cfg['ranged'] if is_ranged_hunter else None

    white_mh_tbl = white_attack_table(
        level, target_level, hit_percent=cfg['hit_percent'], crit_percent=cfg['crit_percent'],
        dual_wield=dual_wield, in_front=in_front, weapon_skill_bonus=cfg['weapon_skill_bonus'],
        is_ranged=is_ranged_hunter,
    )
    white_oh_tbl = white_mh_tbl if dual_wield else None
    yellow_tbl = yellow_attack_table(
        level, target_level, hit_percent=cfg['hit_percent'], crit_percent=cfg['crit_percent'],
        in_front=in_front, weapon_skill_bonus=cfg['weapon_skill_bonus'],
        is_ranged=is_ranged_hunter,
    )

    wm = white_mh_tbl['miss']
    wp = wm + white_mh_tbl['dodge'] + white_mh_tbl['parry']
    wg = wp + white_mh_tbl['glancing']
    wc = wg + white_mh_tbl['crit']
    g_min = white_mh_tbl['glance_min']
    g_span = white_mh_tbl['glance_max'] - g_min

    ym = yellow_tbl['miss']
    yp = ym + yellow_tbl['dodge'] + yellow_tbl['parry']
    yc = yellow_tbl['crit_on_land']

    if mh_w is not None:
        mh_speed = mh_w['speed']
        mh_low = mh_w['low'] + mh_speed * (eff_ap / 14.0)
        mh_width = mh_w['high'] - mh_w['low']
        norm_spd = mh_speed if is_feral else normalized_speed(mh_w)
        mh_norm_low = mh_w['low'] + norm_spd * (eff_ap / 14.0)
        mh_norm_width = mh_width
        mh_interval = mh_speed / base_haste
    else:
        mh_speed = mh_low = mh_width = mh_norm_low = mh_norm_width = mh_interval = 0.0

    if oh_w is not None:
        oh_speed = oh_w['speed']
        oh_mult = 0.50 * (1.0 + cfg['oh_damage_bonus_percent'] / 100.0)
        oh_low = (oh_w['low'] + oh_speed * (eff_ap / 14.0)) * oh_mult
        oh_width = (oh_w['high'] - oh_w['low']) * oh_mult
        oh_interval = oh_speed / base_haste
    else:
        oh_speed = oh_low = oh_width = oh_interval = 0.0

    if r_w is not None:
        r_haste = base_haste * (1.0 + cfg['quiver_haste_percent'] / 100.0)
        r_speed = r_w['speed']
        r_interval = max(0.5, r_speed / r_haste)
        r_ap_bonus = r_speed * (cfg['ranged_attack_power'] / 14.0 + cfg['ammo_dps'])
        r_low = r_w['low'] + r_ap_bonus
        r_width = r_w['high'] - r_w['low']
        r_norm_low = r_w['low'] + 2.8 * (cfg['ranged_attack_power'] / 14.0) + r_speed * cfg['ammo_dps']
        r_norm_width = r_width
        aimed_cast = max(0.5, 3.0 / r_haste)
        aimed_cost = 75.0 + max(0, level - 20) * 5.9
        aimed_flat = 70.0 + max(0, level - 20) * 13.25
        multi_cost = 100.0 + max(0, level - 18) * 3.1
        multi_flat = max(0, level - 18) * 3.57
    else:
        r_interval = r_low = r_width = r_norm_low = r_norm_width = aimed_cast = 0.0
        aimed_cost = aimed_flat = multi_cost = multi_flat = 0.0

    rage_c = rage_conversion(level)
    hs_flat = 11.0 + (level - 1) * 2.48
    ms_flat = 85.0 + max(0, level - 40) * 3.75
    bt_dmg = 0.45 * eff_ap
    exec_base = 125.0 + max(0, level - 24) * 13.2
    exec_per_rage = 3.0 + max(0, level - 24) * 0.33
    exec_start = duration * (1.0 - scen['execute_phase_percent'] / 100.0)
    ss_flat = 3.0 + (level - 1) * 1.1
    evis_per_cp = 10.0 + (level - 1) * 2.9
    claw_flat = 27.0 + max(0, level - 20) * 2.2
    fb_per_cp = 28.0 + max(0, level - 32) * 3.8
    maul_flat = 18.0 + max(0, level - 10) * 2.2
    judgement_dmg = 25.0 + level * 2.5 + 0.43 * cfg['spell_power']
    judgement_cost = 20.0 + level * 1.6
    sor_dmg = 0.03 * level * mh_speed * 1.2 + 0.10 * cfg['spell_power']
    soc_chance = min(1.0, 7.0 * mh_speed / 60.0)
    shock_dmg = 20.0 + level * 8.2 + 0.386 * cfg['spell_power']
    shock_cost = 30.0 + level * 5.0
    ss_shaman_cost = 60.0 + level * 2.0
    wf_bonus_ap = 46.0 + max(0, level - 30) * 9.6
    wf_low = mh_low + mh_speed * (wf_bonus_ap / 14.0)
    raptor_flat = 5.0 + (level - 1) * 2.3
    raptor_cost = 15.0 + level * 1.2
    mana_pool = cfg['mana']
    mp5_per_sec = cfg['mp5'] / 5.0
    start_rage = scen['starting_rage']
    need_proc = cls in ('paladin', 'shaman')
    INF = 1e18

    samples = []
    sum_mh = sum_oh = sum_ab = sum_rg = 0.0
    sum_swings = sum_casts = sum_glances = sum_dp = sum_miss = sum_crit = 0

    for trial in range(trials):
        tb = seed_base + (trial << 2)
        r_mh = Random(tb).random
        r_yl = Random(tb + 1).random
        r_oh = Random(tb + 2).random if dual_wield else None
        r_pr = Random(tb + 3).random if need_proc else None

        mh_dmg = oh_dmg = ab_dmg = rg_dmg = 0.0
        swings = casts = glances = dp = misses = crits = 0

        if cls == 'warrior':
            rage = start_rage
            next_mh = 0.0
            next_oh = 0.0 if dual_wield else INF
            gcd_ready = 0.0
            next_cd = 0.0
            has_primary = level >= 40 and role in ('arms', 'fury')
            hs_thresh = 45.0 if has_primary else 15.0
            next_act = 0.0 if rage >= 15.0 else INF
            steps = 0
            while steps < 10000:
                steps += 1
                t = next_mh if next_mh <= next_oh else next_oh
                if next_act < t:
                    t = next_act
                if t >= duration:
                    break
                if next_act <= t:
                    casted = False
                    if level >= 24 and t >= exec_start and rage >= 15.0:
                        spent = rage
                        rage = 0.0
                        raw_d = exec_base + (spent - 15.0) * exec_per_rage
                        d, ok, m, dpc, c = _roll_yellow(r_yl, ym, yp, yc, raw_d, 0.0, armor_mult, crit_mult)
                        ab_dmg += d; casts += 1; misses += m; dp += dpc; crits += c
                        if not ok:
                            rage = min(100.0, rage + 12.0)
                        gcd_ready = t + 1.5
                        casted = True
                    elif has_primary and t >= next_cd and rage >= 30.0:
                        rage -= 30.0
                        if role == 'arms':
                            d, ok, m, dpc, c = _roll_yellow(r_yl, ym, yp, yc, mh_norm_low + ms_flat, mh_norm_width, armor_mult, crit_mult)
                        else:
                            d, ok, m, dpc, c = _roll_yellow(r_yl, ym, yp, yc, bt_dmg, 0.0, armor_mult, crit_mult)
                        ab_dmg += d; casts += 1; misses += m; dp += dpc; crits += c
                        if not ok:
                            rage = min(100.0, rage + 24.0)
                        next_cd = t + 6.0
                        gcd_ready = t + 1.5
                        casted = True
                    next_act = INF
                    if level >= 24 and exec_start < duration and rage >= 15.0:
                        c = exec_start if exec_start >= gcd_ready else gcd_ready
                        if c < t:
                            c = t
                        if c < next_act:
                            next_act = c
                    if has_primary and rage >= 30.0:
                        c = next_cd if next_cd >= gcd_ready else gcd_ready
                        if c < t:
                            c = t
                        if c < next_act:
                            next_act = c
                elif next_mh <= next_oh:
                    use_hs = rage >= (55.0 if (level >= 24 and t >= exec_start) else hs_thresh)
                    if use_hs:
                        rage -= 15.0
                        d, ok, m, dpc, c = _roll_yellow(r_yl, ym, yp, yc, mh_low + hs_flat, mh_width, armor_mult, crit_mult)
                        ab_dmg += d; casts += 1; misses += m; dp += dpc; crits += c
                        if not ok:
                            rage = min(100.0, rage + 12.0)
                    else:
                        d, m, dpc, g, c = _roll_white(r_mh, wm, wp, wg, wc, g_min, g_span, mh_low, mh_width, armor_mult, crit_mult)
                        mh_dmg += d; swings += 1; misses += m; dp += dpc; glances += g; crits += c
                        if d > 0.0:
                            gain = 7.5 * d / rage_c
                            rage = 100.0 if rage + gain >= 100.0 else rage + gain
                            if level >= 24 and exec_start < duration and rage >= 15.0:
                                c = exec_start if exec_start >= gcd_ready else gcd_ready
                                if c < t:
                                    c = t
                                if c < next_act:
                                    next_act = c
                            if has_primary and rage >= 30.0:
                                c = next_cd if next_cd >= gcd_ready else gcd_ready
                                if c < t:
                                    c = t
                                if c < next_act:
                                    next_act = c
                    next_mh += mh_interval
                else:
                    d, m, dpc, g, c = _roll_white(r_oh, wm, wp, wg, wc, g_min, g_span, oh_low, oh_width, armor_mult, crit_mult)
                    oh_dmg += d; swings += 1; misses += m; dp += dpc; glances += g; crits += c
                    if d > 0.0:
                        gain = 7.5 * d / rage_c
                        rage = 100.0 if rage + gain >= 100.0 else rage + gain
                        if level >= 24 and exec_start < duration and rage >= 15.0:
                            c = exec_start if exec_start >= gcd_ready else gcd_ready
                            if c < t:
                                c = t
                            if c < next_act:
                                next_act = c
                        if has_primary and rage >= 30.0:
                            c = next_cd if next_cd >= gcd_ready else gcd_ready
                            if c < t:
                                c = t
                            if c < next_act:
                                next_act = c
                    next_oh += oh_interval

        elif cls == 'rogue':
            energy = 100.0
            cp = 0
            snd_end = -1.0
            next_mh = 0.0
            next_oh = 0.0 if dual_wield else INF
            next_tick = 2.0
            gcd_ready = 0.0
            next_act = 0.0
            steps = 0
            while steps < 10000:
                steps += 1
                t = next_mh if next_mh <= next_oh else next_oh
                if next_tick < t:
                    t = next_tick
                if next_act < t:
                    t = next_act
                if t >= duration:
                    break
                if next_tick <= t:
                    energy = 100.0 if energy + 20.0 >= 100.0 else energy + 20.0
                    next_tick += 2.0
                    if next_act == INF:
                        next_act = gcd_ready if gcd_ready > t else t
                elif next_act <= t:
                    if level >= 10 and t >= snd_end and ((cp >= 2) or (cp >= 1 and t < 6.0)) and (duration - t) >= 5.0 and energy >= 25.0:
                        energy -= 25.0
                        snd_end = t + 6.0 + 3.0 * cp
                        cp = 0
                        casts += 1
                        gcd_ready = t + 1.0
                        next_act = gcd_ready
                    elif energy >= 35.0 and (cp >= 5 or (cp >= 3 and (duration - t) <= 3.0)):
                        energy -= 35.0
                        raw_d = cp * evis_per_cp + 0.03 * cp * eff_ap
                        d, ok, m, dpc, c = _roll_yellow(r_yl, ym, yp, yc, raw_d, 0.0, armor_mult, crit_mult)
                        ab_dmg += d; casts += 1; misses += m; dp += dpc; crits += c
                        if ok:
                            cp = 0
                        else:
                            energy = min(100.0, energy + 28.0)
                        gcd_ready = t + 1.0
                        next_act = gcd_ready
                    elif energy >= 45.0 and cp < 5:
                        energy -= 45.0
                        d, ok, m, dpc, c = _roll_yellow(r_yl, ym, yp, yc, mh_norm_low + ss_flat, mh_norm_width, armor_mult, crit_mult)
                        ab_dmg += d; casts += 1; misses += m; dp += dpc; crits += c
                        if ok:
                            cp = 5 if cp >= 4 else cp + 1
                        else:
                            energy = min(100.0, energy + 36.0)
                        gcd_ready = t + 1.0
                        next_act = gcd_ready
                    else:
                        next_act = INF
                elif next_mh <= next_oh:
                    d, m, dpc, g, c = _roll_white(r_mh, wm, wp, wg, wc, g_min, g_span, mh_low, mh_width, armor_mult, crit_mult)
                    mh_dmg += d; swings += 1; misses += m; dp += dpc; glances += g; crits += c
                    spd_mult = base_haste * (1.30 if t < snd_end else 1.0)
                    next_mh = t + mh_speed / spd_mult
                else:
                    d, m, dpc, g, c = _roll_white(r_oh, wm, wp, wg, wc, g_min, g_span, oh_low, oh_width, armor_mult, crit_mult)
                    oh_dmg += d; swings += 1; misses += m; dp += dpc; glances += g; crits += c
                    spd_mult = base_haste * (1.30 if t < snd_end else 1.0)
                    next_oh = t + oh_speed / spd_mult

        elif is_ranged_hunter:
            mana = mana_pool
            last_t = 0.0
            next_auto = 0.0
            aimed_cd = 0.0
            multi_cd = 0.0
            gcd_ready = 0.0
            cast_end = INF
            pending = 0
            steps = 0
            while steps < 10000:
                steps += 1
                t = next_auto if next_auto <= cast_end else cast_end
                if t >= duration:
                    break
                if mp5_per_sec > 0.0 and t > last_t:
                    mana = min(mana_pool, mana + (t - last_t) * mp5_per_sec)
                last_t = t
                if cast_end <= next_auto:
                    if pending == 1:
                        mana = max(0.0, mana - aimed_cost)
                        d, _, m, dpc, c = _roll_yellow(r_yl, ym, yp, yc, r_norm_low + aimed_flat, r_norm_width, armor_mult, crit_mult)
                        rg_dmg += d; casts += 1; misses += m; dp += dpc; crits += c
                        aimed_cd = t + 6.0
                    else:
                        mana = max(0.0, mana - multi_cost)
                        d, _, m, dpc, c = _roll_yellow(r_yl, ym, yp, yc, r_norm_low + multi_flat, r_norm_width, armor_mult, crit_mult)
                        rg_dmg += d; casts += 1; misses += m; dp += dpc; crits += c
                        multi_cd = t + 10.0
                    cast_end = INF
                    pending = 0
                else:
                    d, m, dpc, g, c = _roll_white(r_mh, wm, wp, wg, wc, g_min, g_span, r_low, r_width, armor_mult, crit_mult)
                    rg_dmg += d; swings += 1; misses += m; dp += dpc; glances += g; crits += c
                    next_auto = t + r_interval
                    if pending == 0 and t >= gcd_ready:
                        if level >= 20 and t >= aimed_cd and mana + 1e-9 >= aimed_cost and t + aimed_cast < duration:
                            cast_end = t + aimed_cast
                            pending = 1
                            gcd_ready = t + 1.5
                            if cast_end > next_auto:
                                next_auto = cast_end + 0.05
                        elif level >= 18 and t >= multi_cd and mana + 1e-9 >= multi_cost and t + 0.5 < duration:
                            cast_end = t + 0.5
                            pending = 2
                            gcd_ready = t + 1.5
                            if cast_end > next_auto:
                                next_auto = cast_end + 0.05

        elif cls == 'hunter':
            mana = mana_pool
            last_t = 0.0
            next_mh = 0.0
            next_oh = 0.0 if dual_wield else INF
            raptor_cd = 0.0
            steps = 0
            while steps < 10000:
                steps += 1
                t = next_mh if next_mh <= next_oh else next_oh
                if t >= duration:
                    break
                if mp5_per_sec > 0.0 and t > last_t:
                    mana = min(mana_pool, mana + (t - last_t) * mp5_per_sec)
                last_t = t
                if next_mh <= next_oh:
                    if t >= raptor_cd and mana + 1e-9 >= raptor_cost:
                        mana = max(0.0, mana - raptor_cost)
                        d, _, m, dpc, c = _roll_yellow(r_yl, ym, yp, yc, mh_low + raptor_flat, mh_width, armor_mult, crit_mult)
                        ab_dmg += d; casts += 1; misses += m; dp += dpc; crits += c
                        raptor_cd = t + 6.0
                    else:
                        d, m, dpc, g, c = _roll_white(r_mh, wm, wp, wg, wc, g_min, g_span, mh_low, mh_width, armor_mult, crit_mult)
                        mh_dmg += d; swings += 1; misses += m; dp += dpc; glances += g; crits += c
                    next_mh += mh_interval
                else:
                    d, m, dpc, g, c = _roll_white(r_oh, wm, wp, wg, wc, g_min, g_span, oh_low, oh_width, armor_mult, crit_mult)
                    oh_dmg += d; swings += 1; misses += m; dp += dpc; glances += g; crits += c
                    next_oh += oh_interval

        elif cls == 'paladin':
            mana = mana_pool
            last_t = 0.0
            next_mh = 0.0
            next_judge = 0.0 if level >= 4 else INF
            use_soc = level >= 20
            steps = 0
            while steps < 10000:
                steps += 1
                t = next_mh if next_mh <= next_judge else next_judge
                if t >= duration:
                    break
                if mp5_per_sec > 0.0 and t > last_t:
                    mana = min(mana_pool, mana + (t - last_t) * mp5_per_sec)
                last_t = t
                if next_judge < next_mh:
                    if mana + 1e-9 >= judgement_cost:
                        mana = max(0.0, mana - judgement_cost)
                        d, _, m, dpc, c = _roll_yellow(r_yl, ym, ym, yc, judgement_dmg, 0.0, 1.0, 1.5)
                        ab_dmg += d; casts += 1; misses += m; dp += dpc; crits += c
                        next_judge = t + 8.0
                    elif mp5_per_sec <= 0.0 or mana_pool + 1e-9 < judgement_cost:
                        next_judge = INF
                    else:
                        wait = (judgement_cost - mana) / mp5_per_sec
                        next_judge = t + (wait if wait > 1e-4 else 1e-4)
                else:
                    d, m, dpc, g, c = _roll_white(r_mh, wm, wp, wg, wc, g_min, g_span, mh_low, mh_width, armor_mult, crit_mult)
                    mh_dmg += d; swings += 1; misses += m; dp += dpc; glances += g; crits += c
                    if d > 0.0:
                        if use_soc:
                            if r_pr() < soc_chance:
                                pd, _, pm, pdp, pc = _roll_yellow(r_pr, ym, yp, yc, mh_low * 0.70, mh_width * 0.70, 1.0, crit_mult)
                                ab_dmg += pd; misses += pm; dp += pdp; crits += pc
                        else:
                            ab_dmg += sor_dmg
                    next_mh += mh_interval

        elif cls == 'shaman':
            mana = mana_pool
            last_t = 0.0
            next_mh = 0.0
            next_ss = 0.0 if level >= 40 else INF
            next_shock = 0.0 if level >= 4 else INF
            gcd_ready = 0.0
            wf_icd_end = -1.0
            use_wf = level >= 30
            steps = 0
            while steps < 10000:
                steps += 1
                t_cast = next_ss if next_ss <= next_shock else next_shock
                t = next_mh if next_mh <= t_cast else t_cast
                if t >= duration:
                    break
                if mp5_per_sec > 0.0 and t > last_t:
                    mana = min(mana_pool, mana + (t - last_t) * mp5_per_sec)
                last_t = t
                if next_ss <= next_mh and next_ss <= next_shock:
                    if t < gcd_ready:
                        next_ss = gcd_ready
                    elif mana + 1e-9 >= ss_shaman_cost:
                        mana = max(0.0, mana - ss_shaman_cost)
                        d, _, m, dpc, c = _roll_yellow(r_yl, ym, yp, yc, mh_norm_low, mh_norm_width, armor_mult, crit_mult)
                        ab_dmg += d; casts += 1; misses += m; dp += dpc; crits += c
                        gcd_ready = t + 1.5
                        next_ss = t + 10.0
                    elif mp5_per_sec <= 0.0 or mana_pool + 1e-9 < ss_shaman_cost:
                        next_ss = INF
                    else:
                        wait = (ss_shaman_cost - mana) / mp5_per_sec
                        next_ss = t + (wait if wait > 1e-4 else 1e-4)
                elif next_shock < next_mh:
                    if t < gcd_ready:
                        next_shock = gcd_ready
                    elif mana + 1e-9 >= shock_cost:
                        mana = max(0.0, mana - shock_cost)
                        d, _, m, dpc, c = _roll_yellow(r_yl, ym, ym, yc, shock_dmg, 0.0, 1.0, 1.5)
                        ab_dmg += d; casts += 1; misses += m; dp += dpc; crits += c
                        gcd_ready = t + 1.5
                        next_shock = t + 6.0
                    elif mp5_per_sec <= 0.0 or mana_pool + 1e-9 < shock_cost:
                        next_shock = INF
                    else:
                        wait = (shock_cost - mana) / mp5_per_sec
                        next_shock = t + (wait if wait > 1e-4 else 1e-4)
                else:
                    d, m, dpc, g, c = _roll_white(r_mh, wm, wp, wg, wc, g_min, g_span, mh_low, mh_width, armor_mult, crit_mult)
                    mh_dmg += d; swings += 1; misses += m; dp += dpc; glances += g; crits += c
                    if use_wf and d > 0.0 and t >= wf_icd_end and r_pr() < 0.20:
                        wf_icd_end = t + 3.0
                        for _ in range(2):
                            wdmg, wm2, wdp2, wg2, wc2 = _roll_white(r_pr, wm, wp, wg, wc, g_min, g_span, wf_low, mh_width, armor_mult, crit_mult)
                            ab_dmg += wdmg; swings += 1; misses += wm2; dp += wdp2; glances += wg2; crits += wc2
                    next_mh += mh_interval

        elif cls == 'druid' and role == 'feral_cat':
            energy = 100.0
            cp = 0
            next_mh = 0.0
            next_tick = 2.0
            gcd_ready = 0.0
            next_act = 0.0 if level >= 20 else INF
            steps = 0
            while steps < 10000:
                steps += 1
                t = next_mh if next_mh <= next_tick else next_tick
                if next_act < t:
                    t = next_act
                if t >= duration:
                    break
                if next_tick <= t:
                    energy = 100.0 if energy + 20.0 >= 100.0 else energy + 20.0
                    next_tick += 2.0
                    if level >= 20 and next_act == INF:
                        next_act = gcd_ready if gcd_ready > t else t
                elif next_act <= t:
                    if level >= 32 and energy >= 35.0 and (cp >= 5 or (cp >= 3 and (duration - t) <= 3.0)):
                        extra = min(30.0, energy - 35.0)
                        energy -= (35.0 + extra)
                        raw_d = cp * fb_per_cp + 0.03 * cp * eff_ap + extra * (1.2 + level * 0.04)
                        d, ok, m, dpc, c = _roll_yellow(r_yl, ym, yp, yc, raw_d, 0.0, armor_mult, crit_mult)
                        ab_dmg += d; casts += 1; misses += m; dp += dpc; crits += c
                        if ok:
                            cp = 0
                        else:
                            energy = min(100.0, energy + 28.0)
                        gcd_ready = t + 1.0
                        next_act = gcd_ready
                    elif level >= 20 and energy >= 40.0 and (cp < 5 or level < 32):
                        energy -= 40.0
                        d, ok, m, dpc, c = _roll_yellow(r_yl, ym, yp, yc, mh_low + claw_flat, mh_width, armor_mult, crit_mult)
                        ab_dmg += d; casts += 1; misses += m; dp += dpc; crits += c
                        if ok:
                            cp = 5 if cp >= 4 else cp + 1
                        else:
                            energy = min(100.0, energy + 32.0)
                        gcd_ready = t + 1.0
                        next_act = gcd_ready
                    else:
                        next_act = INF
                else:
                    d, m, dpc, g, c = _roll_white(r_mh, wm, wp, wg, wc, g_min, g_span, mh_low, mh_width, armor_mult, crit_mult)
                    mh_dmg += d; swings += 1; misses += m; dp += dpc; glances += g; crits += c
                    next_mh += mh_interval

        else:  # Feral Bear
            rage = start_rage
            next_mh = 0.0
            steps = 0
            while steps < 10000:
                steps += 1
                t = next_mh
                if t >= duration:
                    break
                if level >= 10 and rage >= 15.0:
                    rage -= 15.0
                    d, ok, m, dpc, c = _roll_yellow(r_yl, ym, yp, yc, mh_low + maul_flat, mh_width, armor_mult, crit_mult)
                    ab_dmg += d; casts += 1; misses += m; dp += dpc; crits += c
                    if not ok:
                        rage = min(100.0, rage + 12.0)
                else:
                    d, m, dpc, g, c = _roll_white(r_mh, wm, wp, wg, wc, g_min, g_span, mh_low, mh_width, armor_mult, crit_mult)
                    mh_dmg += d; swings += 1; misses += m; dp += dpc; glances += g; crits += c
                    if d > 0.0:
                        rage = min(100.0, rage + 7.5 * d / rage_c)
                next_mh += mh_interval

        total = mh_dmg + oh_dmg + ab_dmg + rg_dmg
        samples.append(total / duration)
        sum_mh += mh_dmg
        sum_oh += oh_dmg
        sum_ab += ab_dmg
        sum_rg += rg_dmg
        sum_swings += swings
        sum_casts += casts
        sum_glances += glances
        sum_dp += dp
        sum_miss += misses
        sum_crit += crits

    denom = trials * duration
    return samples, dict(
        id=cfg['id'],
        name=cfg['name'],
        mean_dps=fmean(samples),
        dps_stdev=stdev(samples) if trials >= 2 else 0.0,
        dual_wield=dual_wield,
        armor_mitigation_pct=round(mit * 100.0, 2),
        attack_table=dict(
            white_mh=white_mh_tbl,
            white_oh=white_oh_tbl,
            yellow=yellow_tbl,
            ranged=white_mh_tbl if is_ranged_hunter else None,
        ),
        breakdown=dict(
            white_mh_dps=sum_mh / denom,
            white_oh_dps=sum_oh / denom,
            ability_dps=sum_ab / denom,
            ranged_dps=sum_rg / denom,
            white_swings=sum_swings / trials,
            ability_casts=sum_casts / trials,
            glancing_hits=sum_glances / trials,
            dodge_parry_count=sum_dp / trials,
            miss_count=sum_miss / trials,
            crit_count=sum_crit / trials,
        ),
    )


def simulate_combat(loadouts, scenario):
    """Run deterministic paired CRN physical combat across 1..13 loadouts."""
    rules = load_gear_rules()
    scen = _validate_scenario(scenario)
    if type(loadouts) is not list or not 1 <= len(loadouts) <= 13:
        raise ValueError('Expected one to thirteen loadouts')
    actor = rules['classes'][str(CLASS_IDS[scen['char_class']])]
    validated = [_validate_loadout(row, scen, actor, rules) for row in loadouts]
    trials = scen['trials']
    rows = []
    baseline = None
    for cfg in validated:
        samples, row = _run_loadout(cfg, scen)
        if baseline is None:
            baseline = samples
        paired = [v - b for v, b in zip(samples, baseline)]
        row['delta_dps'] = fmean(paired)
        row['paired_standard_error'] = (stdev(paired) / sqrt(trials)) if trials >= 2 else 0.0
        rows.append(row)
    return dict(
        model=MODEL,
        baseline_id=validated[0]['id'],
        scenario={
            'duration_seconds': scen['duration_seconds'],
            'trials': scen['trials'],
            'seed': scen['seed'],
            'class': scen['char_class'],
            'spec': scen['role'],
            'level': scen['level'],
            'target_level': scen['target_level'],
            'target_armor': scen['target_armor'],
            'in_front': scen['in_front'],
        },
        results=rows,
        game_execution=False,
        simulation_model_verified=False,
        assumptions=[
            '1-roll white melee attack table (miss, dodge, parry, glancing by level delta, crit, hit) and 2-roll yellow ability table.',
            'Dual-wield eligibility and weapon proficiencies gated by pinned clients/forever/gear-rules.json; off-hand deals 50% base damage and adds +19% white miss penalty.',
            'Armor mitigation uses Classic 1-60 formula armor / (armor + 400 + 85 * attacker_level), capped at 75%.',
            'Feral Druid forms use level-scaled paw DPS + (AP + Feral AP)/14, ignoring equipped weapon swing damage.',
            'Independent paired CRN streams per (seed, trial, channel) isolate weapon/stat deltas; paired SE measures Monte Carlo noise, not model accuracy.',
        ],
    )
