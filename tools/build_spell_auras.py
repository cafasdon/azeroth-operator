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
LABELS = {
    'Ghost Wolf','Lightning Shield','Water Shield','Arcane Intellect','Arcane Brilliance',
    'Mark of the Wild','Gift of the Wild','Frost Armor','Mage Armor','Ice Armor',
    'Demon Armor','Demon Skin','Fel Armor','Power Word: Fortitude','Prayer of Fortitude',
    'Divine Spirit','Shadowform','Arcane Power','Blessing of Kings','Clearcasting',
    'Rejuvenation','Regrowth','Renew','Power Word: Shield','Thorns','Inner Fire',
    'Drink','Food','Well Fed','Moonkin Form','Cat Form','Bear Form','Travel Form',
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
    return (json.dumps(dict(groups=groups,labels=labels),sort_keys=True,separators=(',',':'))+'\n').encode('ascii')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--source-zip',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    data=build(args.source_zip)
    args.output.write_bytes(data)
    print(hashlib.sha256(data).hexdigest())
