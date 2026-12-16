"""Compile passive spell modifiers from the pinned Forever source and talent trees."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile

from tools import level_spells, talent_builds
from tools.build_forever_talent_map import REVISION, SOURCE_SHA
from tools.player_desk import talent_labels

# Spell IDs refer to passive talent rows, never activated buffs or procs.
PASSIVES = {
    'druid': (16814, 1223081, 16845, 1223083, 16819, 16821, 16909, 16850, 17003),
    'mage': (15058, 11115, 11100, 11069, 18459, 11078, 16757, 11160, 11207, 11070, 11232),
    'paladin': (20257,),
    'priest': (14520, 1225132, 1309957, 27789, 18530, 14889, 17322, 15275, 15273, 15260, 18551),
    'shaman': (16120, 28999, 16089, 16040, 16038, 16578, 16035, 16039, 1223030, 17485),
    'warlock': (18271, 427712, 18218, 17810, 17927, 17959, 18119, 17778, 17788, 18731),
}
OPS = {
    'FLAT': {1:'duration', 5:'yards', 7:'crit', 10:'cast', 11:'cooldown', 16:'hit'},
    'PCT': {0:'direct', 5:'reach', 14:'cost', 15:'criticalBonus', 22:'periodic'},
}


def flags(line):
    match = re.search(r'Mask: \[4\]uint32\{([^}]*)', line)
    return {int(i):int(n) for i,n in re.findall(r'(\d): (\d+)', match[1])} if match else {}


def field(line, key):
    m = re.search(r'\b'+key+r': (-?\d+)', line)
    return int(m[1]) if m else 0


def build(path):
    with path.open('rb') as handle:
        if hashlib.file_digest(handle,'sha256').hexdigest() != SOURCE_SHA:
            raise ValueError('Pinned source ZIP checksum mismatch')
        with ZipFile(handle) as archive:
            def read(name):
                return archive.read(f'forever-{REVISION}/sim/{name}.go').decode()
            source = read('core/spelldata/spells_auto_gen')
            declarations = {c:read(f'{c}/spell_data_auto_gen') for c in PASSIVES}
    blocks = {int(m[1]):m[0].splitlines() for m in re.finditer(r'(?m)^\t\{ID: (\d+),.*(?:\n\t\t.*)*',source)}
    curves = {int(m[1]):json.loads(m[2].replace('{','[').replace('}',']'))
              for m in re.finditer(r'(?m)^\s*(\d+):\s*(\{\{[-\d., {}]+\}\}),$',source)}
    trees = talent_builds.rules()['classes']
    labels = talent_labels()
    reference = level_spells.reference()
    result = {}
    for cls, idents in PASSIVES.items():
        spells = reference.get(cls, {})
        rules = result[cls] = {}
        ranks = {label['labels'][str(n['definition_id'])]:n['max_rank']
                 for tree,label in zip(trees[cls],labels[cls],strict=True) for n in tree}
        masks = {sid:flags(blocks[int(sid)][0]) for sid in spells}
        for ident in idents:
            header,*body = blocks[ident]
            name = re.search(r'Name: "([^"]+)"',header)[1]
            maximum = ranks[name]
            if not re.search(r'spelldata\.(?:Talent|Ranked)\('+str(ident)+r'(?:, '+str(maximum)+r')?\)',declarations[cls]):
                raise ValueError(f'Check talent identity for {name}')
            effects = rules[name] = []
            curve = curves.get(ident,[])
            for index,line in enumerate(x for x in body if 'SpellID:' in x):
                op = re.search(r'Aura: dbcenums.A_ADD_(FLAT|PCT)_MODIFIER',line)
                if not op:
                    aura = re.search(r'Aura: dbcenums.A_(\w+)',line)
                    aura_name = aura[1] if aura else None
                    # These two passives also affect all spell schools.
                    global_stat = {(16819,'MOD_SPELL_HIT_CHANCE'):'hit', (15058,'MOD_CRIT_PCT'):'crit'}
                    kind = global_stat.get((ident,aura_name))
                    if kind:
                        values = curve[index] if index < len(curve) else [field(line,'BasePoints')]*maximum
                        if len(values) != maximum:
                            raise ValueError(f'Check curve for {name}')
                        effects.append(dict(kind=kind, ranks=values,
                                            spells=sorted({s['name'] for s in spells.values()})))
                        continue
                    stat_kind = None
                    if aura_name == 'MOD_TOTAL_STAT_PERCENTAGE':
                        misc2 = field(line,'Misc2')
                        if misc2 == 8 or (misc2 == 0 and field(line,'Misc') == 3):
                            stat_kind = 'intellectPct'
                    elif aura_name == 'MOD_MAX_POWER_PCT' and field(line,'Misc') == 0:
                        stat_kind = 'manaPct'
                    if stat_kind:
                        values = curve[index] if index < len(curve) else [field(line,'BasePoints')]*maximum
                        if len(values) != maximum or any(v <= 0 for v in values):
                            raise ValueError(f'Check curve for {name}')
                        effects.append(dict(kind=stat_kind, ranks=values, spells=[]))
                    continue
                mask = flags(line)
                targets = {spells[k]['name'] for k,m in masks.items() if any(v & m.get(i,0) for i,v in mask.items())}
                if not targets:
                    continue
                if any(not any(v & m.get(i,0) for i,v in mask.items())
                       for k,m in masks.items() if spells[k]['name'] in targets):
                    raise ValueError(f'Rank-dependent spell mask for {name}')
                values = curve[index] if index < len(curve) else [field(line,'BasePoints')]*maximum
                if len(values) != maximum:
                    raise ValueError(f'Check curve for {name}')
                effects.append(dict(kind=OPS[op[1]][field(line,'Misc')], ranks=values, spells=sorted(targets)))
            if not effects:
                raise ValueError(f'No spell modifiers for {name}')
    return (json.dumps(result,sort_keys=True,separators=(',',':'))+'\n').encode('ascii')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source-zip',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    data = build(args.source_zip)
    args.output.write_bytes(data)
    print(hashlib.sha256(data).hexdigest())
