"""Build an offline, owner-private dashboard, optionally after indexing a saved export."""
import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from tools import upgrade_finder as finder, level_gear, refresh_owned, companion_routes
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


async def build(source,selected):
    path=LOCAL/'forever/catalogue.json'
    snapshot=selected['snapshot']
    engine=OwnedBuildOptimizer(source,path,LOCAL,LOCAL)
    result=await engine.prepare(companion={'per_slot':5,'scenario':SCENARIO})
    if result['snapshot_id']!=selected['snapshot_id'] or 'profile' not in result:
        raise ValueError('Saved character changed or incomplete')
    level=result['character_level']
    raw,_=locations(snapshot)
    views={}
    for preset,weights in finder.PRESETS.items():
        views[preset]=dict(owned=level_gear.optimise(raw,level,weights) if 'equipment' in snapshot['sections'] else {},
                           levels={})
        for target in sorted({level,min(60,level+5)}):
            view=finder.find(snapshot,path,dict(target_level=target,per_slot=5,scenario=SCENARIO),weights)
            views[preset]['levels'][str(target)]=view
    xp=snapshot['sections'].get('experience',{})
    pins=companion_routes.gear_pins([v for group in views.values() for v in group['levels'].values()],
        LOCAL/'world-reference/forever-world.jsonl',source.export.parents[4]/'Interface/AddOns')
    from tools import quest_guide, desk_crafts
    try:
        world=companion_routes.World(LOCAL/'world-reference/forever-world.jsonl')
    except (OSError,ValueError):
        world=None
    try:
        areas=companion_routes._areas(source.export.parents[4]/'Interface/AddOns/QuestieDB/support/Forever/Zones/uiMapIdToAreaId.lua')
    except (OSError,ValueError):
        areas={}
    quests,points=quest_guide.guide(snapshot,world,areas)
    pins.update(points)
    return dict(quests=quests,crafts=desk_crafts.guide(snapshot,world),captured_at=snapshot['captured_at'], profile=result['profile'],route=result['route'],pins=pins,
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
    checks = (lambda: check_cache(LOCAL/'world-reference/forever-world.jsonl'),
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
    for name in ('player_desk','upgrade_finder','companion_profile','companion_routes','companion_sim',
                 'quest_guide','desk_crafts','target_outfit','level_gear','level_talents','owned_build_optimizer'):
        key.update((ROOT/'tools'/(name+'.py')).read_bytes())
    key.update(TEMPLATE.read_bytes())
    addons=source.export.parents[4]/'Interface/AddOns'
    references=reference_state(addons)
    key.update(references)
    marker='<!-- saved:'+key.hexdigest()+' -->'
    if args.sync and ordinary(OUTPUT).exists():
        refresh_owned._private(OUTPUT)
        with OUTPUT.open('rb') as stream:
            content=stream.read(4*1024*1024)
            if marker.encode() in content[:180] and content.rstrip().endswith(b'</html>'):
                print('unchanged')
                return
    page=html(asyncio.run(build(source,selected)))
    if reference_state(addons)!=references or source.select()['snapshot_id']!=selected['snapshot_id']:
        raise ValueError('Capture changed')
    write(page.replace('<!doctype html>','<!doctype html>'+marker,1))
    print('updated')


if __name__=='__main__':
    try:
        main()
    except Exception:
        raise SystemExit('Dashboard refresh failed. Check the private saved export, index and local references.')
