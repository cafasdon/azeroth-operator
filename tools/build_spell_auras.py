"""Extract named combat effects and aura labels from the pinned Forever spell store."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile

from tools.build_forever_talent_map import REVISION, SOURCE_SHA

# One selection per group. Only the indicated effect of each row is modelled.
GROUPS = {
    'wisdom': ('PERIODIC_ENERGIZE', (19742,19850,19852,19853,19854,25290,25894,25918)),
    'spring': ('PERIODIC_ENERGIZE', (5677,10491,10493,10494)),
    'moonkin': ('MOD_CRIT_PCT', (24907,)),
    'elixir': ('MOD_DAMAGE_DONE', (1245244,439959,1250971,11390,17539)),
    'school': ('MOD_DAMAGE_DONE', (7844,21920,11474,1250972)),
    'food': ('MOD_DAMAGE_DONE', (27721,29333,1225780)),
    'infusion': ('MOD_DAMAGE_PERCENT_DONE', (10060,)),
    'curse': ('MOD_DAMAGE_PERCENT_TAKEN', (440892,1311676,1311677,1311680)),
}
# Independent multi-effect world buffs. Never auto-selected by aura_setup().
WORLD_BUFFS = {
    'slipkik': (22820, ((0, 'DUMMY', 'spellCritPct'),)),
    'sayge': (23768, ((0, 'MOD_DAMAGE_PERCENT_DONE', 'damagePct'),)),
    'dragonslayer': (355363, (
        (0, 'MOD_SPELL_CRIT_CHANCE', 'spellCritPct'),
        (1, 'MOD_ATTACK_POWER', 'attackPower'),
        (2, 'MOD_WEAPON_CRIT_PERCENT', 'meleeCritPct'),
        (3, 'MOD_RANGED_ATTACK_POWER', 'rangedAttackPower'),
    )),
    'warchief': (355366, (
        (0, 'MOD_INCREASE_HEALTH', 'health'),
        (1, 'MOD_MELEE_HASTE_3', 'meleeHastePct'),
        (2, 'MOD_POWER_REGEN', 'mp5'),
    )),
    'zandalar': (355365, (
        (0, 'MOD_INCREASE_SPEED', 'speedPct'),
        (2, 'MOD_TOTAL_STAT_PERCENTAGE', 'allStatsPct'),
    )),
    'songflower': (15366, (
        (0, 'DUMMY', 'critPct'),
        (1, 'DUMMY', 'allStats'),
    )),
    'fengus': (22817, ((0, 'DUMMY', 'attackPower'),)),
    'moldar': (22818, ((0, 'DUMMY', 'staminaPct'),)),
}
LABELS = {
    'Ghost Wolf','Lightning Shield','Water Shield','Arcane Intellect','Arcane Brilliance',
    'Mark of the Wild','Gift of the Wild','Frost Armor','Mage Armor','Ice Armor',
    'Demon Armor','Demon Skin','Fel Armor','Power Word: Fortitude','Prayer of Fortitude',
    'Divine Spirit','Shadowform','Arcane Power','Blessing of Kings','Clearcasting',
    'Rejuvenation','Regrowth','Renew','Power Word: Shield','Thorns','Inner Fire',
    'Drink','Food','Well Fed','Moonkin Form','Cat Form','Bear Form','Travel Form',
    "Slip'kik's Savvy","Sayge's Dark Fortune of Damage",'Rallying Cry of the Dragonslayer',
    "Warchief's Blessing",'Spirit of Zandalar','Songflower Serenade',
    "Fengus' Ferocity","Mol'dar's Moxie",
}


def number(line, key):
    match = re.search(r'\b'+key+r': (-?\d+)',line)
    return int(match[1]) if match else 0


def build(path):
    with path.open('rb') as handle:
        if hashlib.file_digest(handle,'sha256').hexdigest()!=SOURCE_SHA:
            raise ValueError('Pinned source ZIP checksum mismatch')
        with ZipFile(handle) as archive:
            source=archive.read(f'forever-{REVISION}/sim/core/spelldata/spells_auto_gen.go').decode()
    records={int(m[1]):m[0].splitlines() for m in re.finditer(r'(?m)^\t\{ID: (\d+),.*(?:\n\t\t.*)*',source)}
    labels={}
    for key,lines in records.items():
        match=re.search(r'Name: "([^"]+)"',lines[0])
        if match and match[1] in LABELS:
            labels[key]=match[1]
    groups={}
    for group,(effect,ids) in GROUPS.items():
        group_rows=groups[group]=[]
        for key in ids:
            header,*body=records[key]
            row,=[x for x in body if f'Aura: dbcenums.A_{effect},' in x]
            name=re.search(r'Name: "([^"]+)"',header)[1]
            value=number(row,'BasePoints')
            period=number(row,'PeriodMs')
            if value<=0 or 'PointsPerLevel:' in row or (effect=='PERIODIC_ENERGIZE' and period<=0):
                raise ValueError(f'Unsupported effect scaling for {key}')
            group_rows.append(dict(id=key,name=name,value=value,mask=number(row,'Misc'),
                                   period=period,duration=number(header,'DurationMs')))
    world_buffs={}
    for slug,(key,specs) in WORLD_BUFFS.items():
        header,*body=records[key]
        name=re.search(r'Name: "([^"]+)"',header)[1]
        duration=number(header,'DurationMs')
        if duration<=0:
            raise ValueError(f'Unsupported world buff duration for {key}')
        effects=[]
        for idx,aura,kind in specs:
            row,=[x for x in body if f'Aura: dbcenums.A_{aura},' in x and number(x,'Index')==idx]
            value=number(row,'BasePoints')
            if value<=0 or 'PointsPerLevel:' in row:
                raise ValueError(f'Unsupported world buff effect scaling for {key}#{idx}')
            mask=number(row,'Misc2') if 'Misc2:' in row else max(0,number(row,'Misc'))
            effects.append(dict(kind=kind,value=value,mask=mask))
        world_buffs[slug]=dict(id=key,name=name,duration=duration,effects=effects)
    return (json.dumps(dict(groups=groups,labels=labels,world_buffs=world_buffs),
                       sort_keys=True,separators=(',',':'))+'\n').encode('ascii')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--source-zip',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    data=build(args.source_zip)
    args.output.write_bytes(data)
    print(hashlib.sha256(data).hexdigest())
