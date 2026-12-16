"""Build an offline, owner-private dashboard, optionally after indexing a saved export."""
import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from tools import level_spells, spell_gear
from tools import upgrade_finder as finder, fight_meter, level_gear, refresh_owned, companion_routes
from tools.owned_build_source import OwnedBuildSource, read_json
from tools.owned_build_optimizer import OwnedBuildOptimizer, locations
from tools.sync_exports import ordinary

ROOT=Path(__file__).resolve().parents[1]
LOCAL=ROOT/'local-data'
CONFIG=LOCAL/'owned-build-config.json'
OUTPUT=LOCAL/'player-desk'/'Azeroth.html'
TEMPLATE=ROOT/'clients/forever/dashboard.html'
SCENARIO=dict(duration_seconds=60, attack_power=0, miss_percent=5, crit_percent=5,
              mitigation_percent=0, trials=256, seed=42)


def html(data):
    payload=json.dumps(data,ensure_ascii=True,separators=(',',':'),allow_nan=False).replace('<',r'\u003c')
    template=TEMPLATE.read_text(encoding='utf-8-sig')
    if not template.startswith('<!doctype html>') or template.count('/*REPORT*/null')!=1 or not template.rstrip().endswith('</html>'):
        raise ValueError('Invalid dashboard template')
    return template.replace('/*REPORT*/null',payload)


LABELS=ROOT/'clients/forever/talent-labels.json'
LABEL_SHA='80d381a1104aa54b2b85fd80a421c67942cbf928ce26bdcefa7157b093004e93'


def talent_labels():
    raw=LABELS.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=LABEL_SHA:
        raise ValueError('Talent names changed')
    return json.loads(raw)


def talent_trees(snapshot):
    from tools import level_talents, talent_builds
    sections=snapshot['sections']
    name=sections['stats']['class'].lower()
    rules=talent_builds.rules()
    ranks=level_talents._capture(sections['talents'],name,sections['stats']['level'],rules)
    labels=talent_labels()[name]
    return [dict(name=t['name'],nodes=[dict(node,name=t['labels'][str(node['definition_id'])],
                 rank=ranks[node['definition_id']]) for node in tree])
            for tree,t in zip(rules['classes'][name],labels,strict=True)]


def tracked_inventory(snapshot, account_key):
    """Scope browser targets without publishing the owner or item links."""
    client, actor = snapshot['client'], snapshot['character']
    identity = [account_key, client['family'], client['variant'],
                actor['realm'].casefold(), actor['name'].casefold(), snapshot['sections']['stats']['class']]
    scope = hashlib.sha256(json.dumps(identity, separators=(',', ':')).encode()).hexdigest()
    result = dict(scope=scope)
    sections = snapshot['sections']
    if 'equipment' in sections:
        result['equipped'] = [dict(slot=int(slot), id=item['item_id'])
                              for slot, item in sections['equipment'].items()]
    result['containers'] = [dict(bag=int(slot), id=bag['equipped_item']['item_id'])
                            for slot, bag in sections.get('bag_capacity', {}).items() if 'equipped_item' in bag]
    if 'bags' in sections:
        result['bags'] = [dict(bag=int(bag), slot=int(slot), id=item['item_id'])
                          for bag, slots in sections['bags'].items() for slot, item in slots.items()]
    for kind in ('character_bank', 'account_bank'):
        if kind in sections:
            result[kind] = [dict(container=int(container), slot=int(slot),
                                 id=item['item_id'], count=item['count'])
                            for container, slots in sections[kind].items() for slot, item in slots.items()]
    return result


async def build(source,selected,meter_raw=b'',spell_table=None,modifiers=None,auras=None,rewards_raw=b''):
    path=LOCAL/'forever/catalogue.json'
    snapshot=selected['snapshot']
    engine=OwnedBuildOptimizer(source,path,LOCAL,LOCAL)
    result=await engine.prepare(companion={'per_slot':5,'scenario':SCENARIO})
    if result['snapshot_id']!=selected['snapshot_id'] or 'profile' not in result:
        raise ValueError('Saved character changed or incomplete')
    level=result['character_level']
    raw,_=locations(snapshot)
    meter=fight_meter.report(meter_raw,snapshot)
    fights=meter.get('fights',[])
    if fights:
        ids={int(key) for f in fights for key in f['spells']}
        catalogue,_=finder.load(path)
        meter['names']={str(s['id']):s['name'] for s in catalogue['spellIcons'] if s['id'] in ids and s.get('name')}
        del catalogue
    views={}
    for preset,weights in finder.PRESETS.items():
        views[preset]=dict(owned=level_gear.optimise(raw,level,weights) if 'equipment' in snapshot['sections'] else {},
                           levels={})
        for target in sorted({level,min(60,level+5)}):
            view=finder.find(snapshot,path,dict(target_level=target,per_slot=5,scenario=SCENARIO),weights,
                             replay_pool=bool(fights and target==level))
            if fights and target==level:
                view['replay']=fight_meter.replay(fights,view.get('simulation'))
                view['backtest']=fight_meter.backtest(fights,view.get('simulation'))
            views[preset]['levels'][str(target)]=view
    if result['talents'].get('status')=='available':
        try:
            result['talents']['trees']=talent_trees(snapshot)
        except (OSError,ValueError):
            result['talents']=dict(status='unavailable',reason='missing_or_changed_talent_reference')
    xp=snapshot['sections'].get('experience',{})
    lab=level_spells.profile(snapshot,spell_table)
    pin_views=[v for group in views.values() for v in group['levels'].values()]
    if lab.get('spells'):
        lab['rewards']=spell_gear.reward_choices(snapshot,rewards_raw)
        lab['jewellery'],lab['trinkets']=spell_gear.jewellery(snapshot,lab['rewards'])
        pin_views.append(dict(slots=[dict(choices=[dict(item_id=x['id'],name=x['name'],sources=x['sources'])
            for x in g['options']]) for g in lab['jewellery']]))
    pins=companion_routes.gear_pins(pin_views,
        LOCAL/'world-reference/forever-world.jsonl',source.export.parents[4]/'Interface/AddOns')
    from tools import quest_guide, desk_crafts, desk_library
    try:
        world=companion_routes.World(LOCAL/'world-reference/forever-world.jsonl')
    except (OSError,ValueError):
        world=None
    try:
        areas=companion_routes._areas(source.export.parents[4]/'Interface/AddOns/QuestieDB/support/Forever/Zones/uiMapIdToAreaId.lua')
    except (OSError,ValueError):
        areas={}
    continents=companion_routes._continents(LOCAL/'world-reference/forever-world.jsonl',areas)
    quests,points=quest_guide.guide(snapshot,world,areas,continents)
    trip=quest_guide.itinerary(snapshot,quests,points,continents)
    pins.update(points)
    compare=(lambda recipes: spell_gear.crafted_choices(snapshot,recipes)) if lab.get('spells') else None
    crafts=desk_crafts.guide(snapshot,world,compare=compare)
    if lab.get('spells'):
        if modifiers is None:
            modifiers=level_spells.modifiers()
        lab['modifiers']=modifiers.get(snapshot['sections']['stats']['class'].lower(),{})
        lab['effects']=level_spells.aura_setup(snapshot,auras if auras is not None else level_spells.aura_table())
        lab['gear']=spell_gear.choices(snapshot,views)
        lab['crafted']=crafts.pop('crafted')
        lab['bags']=spell_gear.bag_choices(snapshot,raw)
        if lab['bags']['options']:
            lab['review']=spell_gear.review_marks(snapshot,lab['bags']['options'])
    return dict(inventory=tracked_inventory(snapshot,source.config["account_key"]),trip=trip,lab=lab,meter=meter,library=desk_library.build(snapshot,world,areas,continents),quests=quests,crafts=crafts,captured_at=snapshot['captured_at'], profile=result['profile'],route=result['route'],pins=pins,
                xp=[xp['current_xp'],xp['level_threshold_xp']] if xp.get('level_threshold_xp') and 'current_xp' in xp else None,
                talents=result['talents'],views=views,level=level)


def write(data):
    refresh_owned._private(OUTPUT.parent,directory=True)
    if ordinary(OUTPUT).exists():
        refresh_owned._private(OUTPUT)
    pending=None
    try:
        with NamedTemporaryFile(dir=OUTPUT.parent,delete=False) as temp:
            pending=Path(temp.name)
            refresh_owned._private(pending)
            temp.write(data.encode('utf8'))
        os.replace(pending,OUTPUT)
    finally:
        if pending:
            pending.unlink(missing_ok=True)


def reference_state(addons):
    from tools.forever_world import check_cache
    from tools import talent_builds, forever_talent_identity
    checks = (talent_labels,talent_builds.rules,forever_talent_identity.talent_map,lambda: check_cache(LOCAL/'world-reference/forever-world.jsonl'),
              lambda: companion_routes._areas(addons/'QuestieDB/support/Forever/Zones/uiMapIdToAreaId.lua'))
    state = bytearray()
    for check in checks:
        try:
            check()
            state.append(1)
        except (OSError,ValueError):
            state.append(0)
    return bytes(state)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--sync',action='store_true')
    args=parser.parse_args()
    refresh_owned._private(CONFIG)
    refresh_owned._private(OUTPUT.parent,directory=True)
    source=OwnedBuildSource(read_json(CONFIG,65536))
    refresh_owned._check_reader(source)
    if args.sync:
        refresh_owned.refresh(CONFIG)
    selected=source.select()
    key=hashlib.sha256(selected['snapshot_id'].encode())
    key.update(source.config['account_key'].encode())
    for name in ('player_desk','level_spells','spell_gear','fight_meter','upgrade_finder','companion_profile','companion_routes','companion_sim',
                 'talent_builds','forever_talent_identity','quest_guide','desk_library','forever_world','tomtom_route','desk_crafts','target_outfit','level_gear','level_talents','owned_build_optimizer'):
        key.update((ROOT/'tools'/(name+'.py')).read_bytes())
    meter_raw=fight_meter.read(source.export)
    rewards_raw=spell_gear.read_rewards(source.export)
    key.update(hashlib.sha256(rewards_raw).digest())
    key.update(hashlib.sha256(meter_raw).digest())
    key.update(TEMPLATE.read_bytes())
    try:
        spell_table=level_spells.reference()
        modifiers=level_spells.modifiers()
        key.update(b'spells')
    except (ValueError,OSError):
        spell_table=modifiers={}
    try:
        auras=level_spells.aura_table()
        key.update(b'auras')
    except (ValueError,OSError):
        auras={}
    addons=source.export.parents[4]/'Interface/AddOns'
    references=reference_state(addons)
    key.update(references)
    marker='<!-- saved:'+key.hexdigest()+' -->'
    if args.sync and ordinary(OUTPUT).exists():
        refresh_owned._private(OUTPUT)
        with OUTPUT.open('rb') as stream:
            start=stream.read(180)
            if stream.seek(0,os.SEEK_END)>=180:
                stream.seek(-180,os.SEEK_END)
            if marker.encode() in start and stream.read(180).rstrip().endswith(b'</html>'):
                print('unchanged')
                return
    page=html(asyncio.run(build(source,selected,meter_raw,spell_table,modifiers,auras,rewards_raw)))
    if spell_gear.read_rewards(source.export)!=rewards_raw:
        raise ValueError("Quest choices changed")
    if fight_meter.read(source.export)!=meter_raw:
        raise ValueError("Fight sample changed")
    if reference_state(addons)!=references or source.select()['snapshot_id']!=selected['snapshot_id']:
        raise ValueError('Capture changed')
    write(page.replace('<!doctype html>','<!doctype html>'+marker,1))
    print('updated')


if __name__=='__main__':
    try:
        main()
    except Exception:
        raise SystemExit('Dashboard refresh failed. Check the private saved export, index and local references.')
