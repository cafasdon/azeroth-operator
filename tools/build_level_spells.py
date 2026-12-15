"""Extract unmodified single-target mana spell ranks from the pinned Forever ZIP."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import zipfile

if __package__:
    from .build_forever_talent_map import REVISION, SOURCE_SHA
else:
    from build_forever_talent_map import REVISION, SOURCE_SHA


# Only these ladders have been checked for flat mana costs and a single hit
# and/or uniform ticks. No channels, charges, reagents, procs or talent changes.
LADDERS = {
    'shaman': ('LightningBolt', 'EarthShock', 'FlameShock', 'FrostShock'),
    'mage': ('Fireball', 'Frostbolt', 'FireBlast', 'Scorch', 'Pyroblast'),
    'priest': ('Smite', 'ShadowWordPain', 'MindBlast', 'HolyFire'),
    'warlock': ('ShadowBolt', 'Immolate', 'Corruption', 'SearingPain'),
    'druid': ('Wrath', 'Starfire', 'Moonfire', 'InsectSwarm'),
}


def numbers(line):
    # Go omits zero fields. Match whole field names (CooldownMs is distinct
    # from CategoryCooldownMs), and retain the widened float32 coefficients.
    return {key: json.loads(value) for key, value in re.findall(
        r'\b([A-Za-z]\w*): (-?\d+(?:\.\d+)?(?:e[+-]?\d+)?)(?=[,}])', line)}


def spell(block, spell_id, ladder, rank):
    header, *body = block.splitlines()
    identity = re.match(r'\t\{ID: (\d+), Name: "([^"]+)", Rank: "Rank (\d+)",', header)
    if (not identity or identity[1] != spell_id or int(identity[3]) != rank
            or re.sub('[ :]', '', identity[2]) != ladder):
        raise ValueError(f'Check rank identity for {ladder} #{rank}')
    mana = re.fullmatch(r'\s*Powers: \[\]Power\{\{Cost: ([1-9]\d*)\}\}\},', body[-1])
    if not mana or re.search(r'\b(?:\w*Charge\w*|Channel\w*|MinDuration|Reagents):', block):
        raise ValueError(f'Unsupported cost or timing for {spell_id}')
    fields = numbers(header)
    result = dict(name=identity[2], rank=rank, level=fields['SpellLevel'], cost=int(mana[1]),
                  cast=max(0, fields.get('CastTimeMs', 0)), gcd=fields['GCDMs'],
                  cd=fields.get('CooldownMs', 0), category=fields.get('Category', 0),
                  shared=fields.get('CategoryCooldownMs', 0), speed=fields.get('Speed', 0),
                  range=fields['MaxRange'], duration=fields.get('DurationMs', 0),
                  direct=None, dot=None, period=0, school=fields['School'])
    for line in body:
        if 'Type: dbcenums.E_SCHOOL_DAMAGE,' in line:
            key = 'direct'
        elif 'Aura: dbcenums.A_PERIODIC_DAMAGE,' in line:
            flag = re.search(r'(?<!\d)8: (0x[0-9a-f]+)', header)
            if not flag or not int(flag[1], 16) & 0x200:
                raise ValueError(f'Check periodic crit rule for {spell_id}')
            key = 'dot'
        else:
            continue  # E.g. Frostbolt slow or Earth Shock interrupt.
        effect = numbers(line)
        if (effect['SpellID'] != int(spell_id) or result[key] is not None
                or 'Target: [2]dbcenums.ImplicitTarget{6, 0}' not in line):
            raise ValueError(f'Check damage targets for {spell_id}')
        result[key] = dict(base=effect['BasePoints'], ppl=effect.get('PPL', 0),
                           start=effect['BaseLevel'], cap=effect.get('MaxLevel', 0),
                           coef=effect.get('SPCoef', 0))
        if key == 'dot':
            result['period'] = effect['PeriodMs']
            if result['period'] <= 0 or result['duration'] <= 0 or result['duration'] % result['period']:
                raise ValueError(f'Check tick timing for {spell_id}')
    if not (result['direct'] or result['dot']):
        raise ValueError(f'Missing damage for {spell_id}')
    return result


def build(source):
    with source.open('rb') as handle:
        if hashlib.file_digest(handle, 'sha256').hexdigest() != SOURCE_SHA:
            raise ValueError('Pinned source ZIP checksum mismatch')
        with zipfile.ZipFile(handle) as archive:
            def read(path):
                return archive.read(f'forever-{REVISION}/sim/{path}.go').decode()

            records = read('core/spelldata/spells_auto_gen')
            blocks = {match[1]: match[0] for match in re.finditer(
                r'(?m)^\t\{ID: (\d+),.*(?:\n\t\t.*)*', records)}
            classes = {}
            for cls, ladders in LADDERS.items():
                declarations = read(f'{cls}/spell_data_auto_gen')
                rows = classes[cls] = {}
                for ladder in ladders:
                    match = re.findall(rf'(?m)^\t{ladder}:\s+spelldata\.Ranked\(([\d, ]+)\),$', declarations)
                    if len(match) != 1:
                        raise ValueError(f'Check ladder for {cls}.{ladder}')
                    for rank, spell_id in enumerate(match[0].split(', '), 1):
                        if spell_id in rows:
                            raise ValueError(f'Duplicate rank ID {spell_id}')
                        rows[spell_id] = spell(blocks[spell_id], spell_id, ladder, rank)
    data = {'revision': REVISION, 'classes': classes}
    return (json.dumps(data, sort_keys=True, separators=(',', ':')) + '\n').encode('ascii')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-zip', type=Path, required=True)
    dest = parser.add_mutually_exclusive_group(required=True)
    dest.add_argument('--check', type=Path)
    dest.add_argument('--output', type=Path)
    args = parser.parse_args()
    data = build(args.source_zip)
    if args.output:
        args.output.write_bytes(data)
    elif args.check.read_bytes() != data:
        parser.exit(1, 'Bundled level spells differ from pinned source.\n')
    print(hashlib.sha256(data).hexdigest())


if __name__ == '__main__':
    main()
