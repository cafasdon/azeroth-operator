"""Rank fixed, level-gated catalogue variants against a saved Forever loadout."""
from collections import Counter
import hashlib
import json
from math import isfinite

from tools import gear_builds as gear, run_forever_sim as adapter, level_gear, companion_sim
from tools.sync_exports import absolute, ordinary

SLOTS = (1,2,3,15,5,9,10,6,7,8,11,12,13,14,16,17,18)
STATS = {str(i): 'ITEM_MOD_'+name+'_SHORT' for i,name in {
    0:'STRENGTH',1:'AGILITY',2:'STAMINA',3:'INTELLECT',4:'SPELL_HEALING_DONE',
    5:'SPELL_POWER',13:'SPIRIT',14:'ATTACK_POWER',15:'RANGED_ATTACK_POWER',
    16:'FERAL_ATTACK_POWER',17:'HIT_RATING',18:'CRIT_RATING',19:'HASTE_RATING',
    22:'DEFENSE_SKILL_RATING',23:'BLOCK_RATING',24:'BLOCK_VALUE',
    25:'DODGE_RATING',26:'PARRY_RATING',29:'HEALTH',30:'MANA',
    31:'MANA_REGENERATION'}.items()}
STATS['27']='RESISTANCE0_NAME'
DPS = 'ITEM_MOD_DAMAGE_PER_SECOND_SHORT'
BASE_ARMOUR = {1:3, 2:3, 3:2, 4:2, 5:1, 7:2, 8:1, 9:1, 11:2}
SOURCES = ('drop','quest','crafted','soldBy','rep','pvp','unknown')
PRESETS = {
    'balanced':level_gear.DEFAULT,
    'melee':{'ITEM_MOD_STRENGTH_SHORT':10,'ITEM_MOD_AGILITY_SHORT':8,'ITEM_MOD_STAMINA_SHORT':3,
             'ITEM_MOD_ATTACK_POWER_SHORT':5,DPS:55},
    'caster':{'ITEM_MOD_SPELL_POWER_SHORT':18,'ITEM_MOD_MANA_REGENERATION_SHORT':15,
              'ITEM_MOD_INTELLECT_SHORT':10,'ITEM_MOD_SPIRIT_SHORT':6,'ITEM_MOD_STAMINA_SHORT':3},
    'survival':{'ITEM_MOD_STAMINA_SHORT':15,'ITEM_MOD_HEALTH_SHORT':1,'RESISTANCE0_NAME':1},
    'tank':{'ITEM_MOD_STAMINA_SHORT':16,'RESISTANCE0_NAME':1,'ITEM_MOD_DEFENSE_SKILL_RATING_SHORT':14,
            'ITEM_MOD_DODGE_RATING_SHORT':14,'ITEM_MOD_PARRY_RATING_SHORT':12,
            'ITEM_MOD_BLOCK_VALUE_SHORT':6,'ITEM_MOD_BLOCK_RATING_SHORT':8,
            'ITEM_MOD_STRENGTH_SHORT':6,'ITEM_MOD_AGILITY_SHORT':9,'ITEM_MOD_HIT_RATING_SHORT':10},
    'healer':{'ITEM_MOD_SPELL_HEALING_DONE_SHORT':20,
              'ITEM_MOD_MANA_REGENERATION_SHORT':18,'ITEM_MOD_INTELLECT_SHORT':11,
              'ITEM_MOD_SPIRIT_SHORT':9,'ITEM_MOD_CRIT_RATING_SHORT':10},
}


def load(path):
    with ordinary(absolute(str(path))).open('rb') as stream:
        data=stream.read(gear.MAX_BYTES+1)
    gear.verify(data)
    rules=gear.RULES_PATH.read_bytes()
    if hashlib.sha256(rules).hexdigest()!=gear.RULES_SHA256:
        raise ValueError('Gear rules changed')
    return json.loads(data), json.loads(rules)


def options_schema():
    scenario={k:dict(type='integer',minimum=a,maximum=b) for k,(a,b) in companion_sim.BOUNDS.items()}
    return dict(type='object',additionalProperties=False,properties=dict(
        target_level=dict(type='integer',minimum=1,maximum=60),
        slot=dict(type='integer',enum=list(SLOTS)),source=dict(type='string',enum=list(SOURCES)),
        preset=dict(type='string',enum=list(PRESETS)),per_slot=dict(type='integer',minimum=1,maximum=5),
        item_ids=dict(type='array',uniqueItems=True,minItems=1,maxItems=12,items=dict(type='integer',minimum=1,maximum=2147483647)),
        scenario=dict(type='object',properties=scenario,required=list(scenario),additionalProperties=False)),
        description='Saved profile, level upgrade finder and turn-in route. Optional physical main-hand swing scenario.')


def weapon(item):
    base=item['scalingOptions']['0']
    if (item.get('type')==13 and item.get('handType') in (1,2,4) and not item.get('spellSchool')
            and item.get('weaponSpeed') and base.get('weaponDamageMin') and base.get('weaponDamageMax')):
        return dict(item_id=item['id'],speed=item['weaponSpeed'],low=base['weaponDamageMin'],high=base['weaponDamageMax'])


def find(snapshot, path, options, weights, *, replay_pool=False, full_sources=False, completed=()):
    from jsonschema import validate
    validate(options,options_schema())
    if 'scenario' in options:
        scenario=options['scenario']
        if any(type(v) is not int for v in scenario.values()) or scenario['miss_percent']+scenario['crit_percent']>100:
            raise ValueError('Invalid scenario')
    return _rank(snapshot,path,options,weights,replay_pool=replay_pool,full_sources=full_sources,completed=completed)


def caster_candidates(snapshot,path,ids,*,completed=()):
    """Local recipe and jewellery comparisons without the public shortlist or outfit optimiser."""
    if not ids or len(ids)>4096 or any(type(i) is not int or not 1<=i<=2147483647 for i in ids):
        raise ValueError('Invalid saved outputs')
    return _rank(snapshot,path,dict(item_ids=set(ids)),PRESETS['caster'],alternatives_only=True,full_sources=True,completed=completed)


def _rank(snapshot,path,options,weights,*,replay_pool=False,alternatives_only=False,full_sources=False,completed=(),quest_levels=None):
    data,rules=load(path)
    sections=snapshot['sections']
    stats=sections['stats']
    level=options.get('target_level',stats['level'])
    if (type(level) is not int or level<stats['level'] or
            any(type(n) is not int for n in options.get('item_ids',[])) or
            any(type(options[k]) is not int for k in ('per_slot','slot') if k in options) or
            ('scenario' in options and options.get('slot',16)!=16)):
        raise ValueError('Invalid level or item selection')
    class_id=adapter.CLASS_IDS.get(stats.get('class','').lower())
    actor=rules['classes'].get(str(class_id))
    faction={'Alliance':1,'Horde':2}.get(stats.get('faction'))
    if not actor or 'equipment' not in sections:
        return dict(status='unavailable',reason='missing_class_or_equipment')
    unsupported=sorted(set(weights)-set(STATS.values())-{DPS})
    if unsupported:
        return dict(status='unavailable',reason='unsupported_catalogue_weights',unsupported=unsupported)
    profs={adapter.PROFESSIONS.get(p.get('skill_line'),(None,))[0] for p in sections.get('professions',{}).values()}
    items={i['id']:i for i in data['items']}
    npcs={i['id']:i['name'] for i in data['npcs']}
    zones={i['id']:i['name'] for i in data['zones']}
    equipped={int(k):v for k,v in sections['equipment'].items()}
    worn={s:items.get(v['item_id'],{}) for s,v in equipped.items()}
    armour=max([BASE_ARMOUR.get(class_id,1)]+[v.get('armorType',0) for s,v in worn.items() if s in (1,3,5,6,7,8,9,10)])
    def score(values):
        total=sum(values.get(k,0)*n for k,n in weights.items())
        if ('ITEM_MOD_SPELL_POWER_SHORT' in weights
                and 'ITEM_MOD_SPELL_DAMAGE_DONE_SHORT' not in weights
                and 'ITEM_MOD_SPELL_DAMAGE_DONE_SHORT' in values):
            total+=values['ITEM_MOD_SPELL_DAMAGE_DONE_SHORT']*weights['ITEM_MOD_SPELL_POWER_SHORT']
        if ('ITEM_MOD_SPELL_HEALING_DONE_SHORT' in weights
                and 'ITEM_MOD_SPELL_POWER_SHORT' not in weights):
            heal=values.get('ITEM_MOD_SPELL_HEALING_DONE_SHORT',0)
            sp=values.get('ITEM_MOD_SPELL_POWER_SHORT',0)
            if sp>heal:
                total+=(sp-heal)*weights['ITEM_MOD_SPELL_HEALING_DONE_SHORT']
        if ('ITEM_MOD_CRIT_RATING_SHORT' in weights
                and 'ITEM_MOD_SPELL_CRIT_RATING_SHORT' not in weights
                and 'ITEM_MOD_SPELL_CRIT_RATING_SHORT' in values):
            crit=values.get('ITEM_MOD_CRIT_RATING_SHORT',0)
            scrit=values['ITEM_MOD_SPELL_CRIT_RATING_SHORT']
            if scrit>crit:
                total+=(scrit-crit)*weights['ITEM_MOD_CRIT_RATING_SHORT']
        return round(total,5)
    def quest_ids(item):
        src=item.get('sources',[])
        return sorted({s['quest']['id'] for s in src if 'quest' in s and s['quest'].get('id')}) if src and all('quest' in s for s in src) else []
    def restrictions(item):
        return dict(unique=bool(item.get('unique')),limit_category=item.get('limitCategory',0),
                    two_hand=item.get('handType')==4,quest_ids=quest_ids(item))
    def current(slot):
        row=equipped.get(slot)
        if not row:
            return dict(score=0,empty=True)
        flags=restrictions(worn[slot])
        if row.get('equip_location')=='INVTYPE_2HWEAPON': flags['two_hand']=True
        return dict(item_id=row['item_id'],name=worn[slot].get('name'),empty=False,**flags,
                    effects_unscored=bool(worn[slot].get('itemEffects') or worn[slot].get('setId')),
                    score=score(row['native_stats']) if 'native_stats' in row else None)
    owned={r['item_id'] for r in equipped.values()}
    if completed:
        owned.update(r['item_id'] for kind in ('bags','character_bank')
                     for slots in sections.get(kind,{}).values() for r in slots.values())
    def sources(item):
        rows=[]
        vendors=[s['soldBy'] for s in item.get('sources',[]) if 'soldBy' in s]
        for entry in item.get('sources',[]):
            kind,info=next(iter(entry.items()))
            if kind=='quest' and info.get('id') in completed and item['id'] not in owned:
                continue
            if kind=='pvp' and vendors and all(v.get('faction') and v['faction']!=faction for v in vendors):
                continue
            if info.get('faction') and info['faction']!=faction:
                continue
            if options.get('source',kind)!=kind:
                continue
            rows.append(dict(kind=kind,detail=info,npc=npcs.get(info.get('npcId')),zone=zones.get(info.get('zoneId'))))
        if not item.get('sources') and options.get('source','unknown')=='unknown':
            rows.append(dict(kind='unknown'))
        return rows
    def exclude(i):
        if 'reqLvl' not in i: return 'unknown_level'
        if i['reqLvl']>level: return 'above_target'
        # Quarantine implausible levelling records such as reqLvl 1 / ilvl 48.
        if level<60 and i['scalingOptions']['0'].get('ilvl',999)>level+10: return 'outside_level_band'
        if i.get('classAllowlist') and class_id not in i['classAllowlist']: return 'class'
        if i.get('factionRestriction') and i['factionRestriction']!=faction: return 'faction'
        if i.get('requiredProfession') and i['requiredProfession'] not in profs: return 'profession'
        if i.get('randomSuffixOptions'): return 'random_variant'
        if i.get('type')==13:
            if str(i.get('weaponType')) not in actor['weapons']: return 'weapon'
            if i.get('handType')==4 and not actor['weapons'][str(i['weaponType'])]: return 'two_hand'
        elif i.get('type')==14:
            if i.get('rangedWeaponType') not in actor['ranged']: return 'ranged'
        elif i.get('armorType',0)>min(armour,max(actor['armor'])): return 'unconfirmed_armour'
        if not sources(i): return 'source'
    chosen=options.get('item_ids',[])
    missing={str(i):'not_in_catalogue' for i in chosen if i not in items}
    slots={s:[] for s in SLOTS if s==options.get('slot',s)}
    counts=Counter()
    for i in data['items']:
        if chosen and i['id'] not in chosen: continue
        # Only the independent quest preview supplies verified Guide item levels.
        if quest_levels and i['id'] in quest_levels and 'reqLvl' not in i:
            i=dict(i,reqLvl=quest_levels[i['id']])
        reason=exclude(i)
        if reason:
            counts[reason]+=1
            if chosen: missing[str(i['id'])]=reason
            continue
        base=i['scalingOptions']['0']
        raw_stats=base.get('stats',{})
        values={STATS[k]:v for k,v in raw_stats.items() if k in STATS}
        if '28' in raw_stats:
            values['RESISTANCE0_NAME']=values.get('RESISTANCE0_NAME',0)+raw_stats['28']
        if i.get('weaponSpeed') and 'weaponDamageMin' in base and 'weaponDamageMax' in base:
            values[DPS]=(base['weaponDamageMin']+base['weaponDamageMax'])/(2*i['weaponSpeed'])
        grade=score(values)
        indices=(rules['hand_slots'].get(str(i.get('handType')),[]) if i.get('type')==13
                 else rules['slots'].get(str(i.get('type')),[]))
        accepted=False
        for index in indices:
            slot=SLOTS[index]
            if slot not in slots: continue
            if slot==17:
                if i.get('weaponType') not in (5,7) and equipped.get(17,{}).get('equip_location') not in ('INVTYPE_WEAPON','INVTYPE_WEAPONOFFHAND'): continue
            displaced=[slot]
            if slot==16 and i.get('handType')==4 and 17 in equipped: displaced.append(17)
            if slot==17 and equipped.get(16,{}).get('equip_location')=='INVTYPE_2HWEAPON': displaced.append(16)
            if any(s not in displaced and (bool(i.get('unique')) and equipped[s]['item_id']==i['id'] or
                   i.get('limitCategory') and r.get('limitCategory')==i['limitCategory']) for s,r in worn.items()): continue
            old=[current(s)['score'] for s in displaced]
            delta=None if None in old else round(grade-sum(old),5)
            if current(slot).get('item_id')==i['id']: delta=0
            slots[slot].append(dict(item_id=i['id'],name=i['name'],level=i['reqLvl'],quality=i['quality'],**restrictions(i),
                score=grade,delta=delta,stats=values,displaced=displaced,sources=sources(i) if full_sources else sources(i)[:3],
                effects_unscored=bool(i.get('itemEffects') or i.get('setId')),future=i['reqLvl']>stats['level']))
            accepted=True
        if not accepted and chosen: missing[str(i['id'])]='slot_or_conflict'
    result=[]
    simulation=None
    for slot,rows in slots.items():
        rows.sort(key=lambda r:(r['delta'] is None,-(r['delta'] or 0),-r['score'],r['item_id']))
        limit=len(chosen) or options.get('per_slot',3)
        result.append(dict(slot=slot,equipped=current(slot),eligible_count=len(rows),choices=rows[:limit]))
        if slot==16 and 'scenario' in options:
            start=weapon(worn[16]) if worn.get(16) else None
            others=[w for r in rows if r['item_id']!=current(16).get('item_id') and (w:=weapon(items[r['item_id']]))]
            simulation=(companion_sim.simulate([start]+others[:12],options['scenario']) if start and others else
                        dict(status='unavailable',reason='need_catalogued_physical_main_hand_and_alternative'))
            for row in simulation.get('results',[]):
                item=items[row['item_id']]
                row.update(weapon(item),name=item['name'],two_hand=item.get('handType')==4)
            if replay_pool and simulation.get('results'):
                baseline=simulation['results'][0]
                simulation['matched_weapons']=[]
                for w in others:
                    item=items[w['item_id']]
                    if (item.get('handType')==4)==baseline['two_hand']:
                        simulation['matched_weapons'].append(dict(w,name=item['name'],two_hand=baseline['two_hand']))
                        if len(simulation['matched_weapons'])==12:
                            break
    from tools.target_outfit import plan
    view=dict(status='compared',target_level=level,weights=weights,slots=result,simulation=simulation,
        excluded=dict(counts),unmatched_items=missing,armour_ceiling=armour,catalogue_size=len(items),
        catalogue_sha256=gear.CATALOGUE_SHA256,source_availability_verified=False,
        scope='Independent slot alternatives against saved gear. Base stats only. Training, effects, sets, availability and BiS unverified.')

    if alternatives_only:
        return view
    outfit=plan(view)
    if outfit['status']=='planned':
        # Item data already travels with the alternatives. Send only the selection.
        del outfit['changes']
        outfit['slots']=[dict(slot=r['slot'],item_id=r['target'].get('item_id'),
                              changed=r['changed'],gain=r['gain']) for r in outfit['slots']]
    view['outfit']=outfit
    return view


def _validate_metric_inputs(stats, level):
    if type(stats) is not dict:
        raise ValueError('Stats must be a dict')
    if type(level) is not int or not 1 <= level <= 60:
        raise ValueError('Level must be an integer from 1 to 60')
    for key, value in stats.items():
        if type(key) is not str:
            raise ValueError('Stat keys must be strings')
        if type(value) not in (int, float) or not isfinite(value) or value < 0:
            raise ValueError(f'Invalid stat value for {key}')


def _stat_sum(stats, keys):
    return sum(float(stats[k]) for k in keys if k in stats)


def _stat_max(stats, keys):
    return max((float(stats[k]) for k in keys if k in stats), default=0.0)


def tank_metrics(stats, level):
    """Pure 1-60 tank evaluation metrics with explicit Classic/Forever model assumptions."""
    _validate_metric_inputs(stats, level)
    sta = _stat_sum(stats, ('ITEM_MOD_STAMINA_SHORT', 'stamina'))
    hp_flat = _stat_sum(stats, ('ITEM_MOD_HEALTH_SHORT', 'health'))
    armor = _stat_sum(stats, ('RESISTANCE0_NAME', 'armor'))
    agi = _stat_sum(stats, ('ITEM_MOD_AGILITY_SHORT', 'agility'))
    strength = _stat_sum(stats, ('ITEM_MOD_STRENGTH_SHORT', 'strength'))
    defense = _stat_sum(stats, ('ITEM_MOD_DEFENSE_SKILL_RATING_SHORT', 'defense'))
    dodge_r = _stat_sum(stats, ('ITEM_MOD_DODGE_RATING_SHORT', 'dodge'))
    parry_r = _stat_sum(stats, ('ITEM_MOD_PARRY_RATING_SHORT', 'parry'))
    block_r = _stat_sum(stats, ('ITEM_MOD_BLOCK_RATING_SHORT', 'block_rating'))
    block_v = _stat_sum(stats, ('ITEM_MOD_BLOCK_VALUE_SHORT', 'block_value'))
    hit_r = _stat_sum(stats, ('ITEM_MOD_HIT_RATING_SHORT', 'hit'))
    crit_r = _stat_sum(stats, ('ITEM_MOD_CRIT_RATING_SHORT', 'crit'))
    ap = _stat_sum(stats, ('ITEM_MOD_ATTACK_POWER_SHORT', 'attack_power'))
    dps = _stat_sum(stats, ('ITEM_MOD_DAMAGE_PER_SECOND_SHORT', 'dps'))

    total_hp = 60.0 + level * 26.0 + sta * 10.0 + hp_flat
    total_armor = armor + agi * 2.0
    mitigation = min(0.75, total_armor / (total_armor + 400.0 + 85.0 * level)) if total_armor > 0 else 0.0
    effective_health = total_hp / (1.0 - mitigation)
    # Forever pinned rating conversions: Defense 1/lvl (0.16% table coverage), Dodge 12/%, Parry 15/%, Block 5/%.
    avoidance = min(102.4, 10.0 + agi / 20.0 + defense * 0.16 + dodge_r / 12.0 + parry_r / 15.0 + block_r / 5.0)
    ap_equiv = strength * 2.0 + ap + agi * 0.5
    base_dps = (5.0 + level * 1.2) + dps + ap_equiv / 14.0
    hit_mult = 1.0 + min(0.09, hit_r / 1000.0)
    crit_mult = 1.0 + min(0.50, (crit_r / 14.0 + agi / 20.0) / 100.0)
    tps_index = (base_dps * hit_mult * crit_mult + block_v * 0.35) * 1.3
    return dict(
        effective_health=round(effective_health, 2),
        mitigation_pct=round(mitigation * 100.0, 2),
        avoidance_pct=round(avoidance, 2),
        tps_index=round(tps_index, 2),
        assumptions=[
            'Health uses level baseline (60 + 26*level) + 10*Stamina + flat Health.',
            'Armor mitigation uses Classic armor / (armor + 400 + 85*level) vs equal-level attacker with 2 Armor/Agility, capped at 75%.',
            'Avoidance tracks Classic combat-table coverage (5% base miss + 5% base parry + Agi/20 dodge + Defense*0.16% + Dodge/12 + Parry/15 + Block/5), capped at 102.4%.',
            'TPS index models Defensive Stance (1.3x) baseline melee threat plus Block Value Shield Slam contribution; unverified against live combat logs.',
        ],
    )


def healer_metrics(stats, level):
    """Pure 1-60 healer evaluation metrics with explicit Classic/Forever model assumptions."""
    _validate_metric_inputs(stats, level)
    heal = _stat_sum(stats, ('ITEM_MOD_SPELL_HEALING_DONE_SHORT', 'healing_power'))
    sp = _stat_max(stats, ('ITEM_MOD_SPELL_POWER_SHORT', 'ITEM_MOD_SPELL_DAMAGE_DONE_SHORT', 'spell_power'))
    mp5 = _stat_sum(stats, ('ITEM_MOD_MANA_REGENERATION_SHORT', 'mp5'))
    intellect = _stat_sum(stats, ('ITEM_MOD_INTELLECT_SHORT', 'intellect'))
    spirit = _stat_sum(stats, ('ITEM_MOD_SPIRIT_SHORT', 'spirit'))
    crit_r = _stat_max(stats, ('ITEM_MOD_CRIT_RATING_SHORT', 'ITEM_MOD_SPELL_CRIT_RATING_SHORT', 'spell_crit', 'crit'))
    mana_flat = _stat_sum(stats, ('ITEM_MOD_MANA_SHORT', 'mana'))

    mana_pool = 120.0 + level * 42.0 + intellect * 15.0 + mana_flat
    mp5_effective = mp5 + spirit * 0.1875
    # Avoid double-counting catalogue +Spell Damage and Healing items that carry both stat 4 and stat 5.
    heal_power = max(heal, sp)
    base_heal = 45.0 + level * 22.0
    crit_chance = min(0.75, 0.05 + intellect / 5950.0 + crit_r / 1400.0)
    avg_heal = (base_heal + heal_power * (2.5 / 3.5)) * (1.0 + 0.5 * crit_chance)
    effective_hps_index = avg_heal / 2.5
    burn_per_sec = (25.0 + level * 5.2) / 2.5
    net_burn = burn_per_sec - mp5_effective / 5.0
    seconds_to_oom_index = 3600.0 if net_burn <= 0.1 else min(3600.0, mana_pool / net_burn)
    return dict(
        effective_hps_index=round(effective_hps_index, 2),
        mana_pool=round(mana_pool, 2),
        mp5_effective=round(mp5_effective, 2),
        seconds_to_oom_index=round(seconds_to_oom_index, 2),
        assumptions=[
            'Mana pool uses level baseline (120 + 42*level) + 15*Intellect + flat Mana.',
            'Effective MP5 blends direct MP5 with 30% in-combat Spirit regeneration (0.1875 MP5 per Spirit).',
            'Effective HPS index models a canonical 2.5s direct heal (2.5/3.5 coefficient, 1.5x crit, max(+Healing, +SpellPower) to prevent double-counting).',
            'Seconds-to-OOM index divides mana pool by net burn rate, capped at 3600s when sustainable; does not model overhealing or cooldowns.',
        ],
    )
