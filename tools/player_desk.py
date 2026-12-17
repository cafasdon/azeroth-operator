"""Build an offline, owner-private dashboard, optionally after indexing a saved export."""
import argparse
import asyncio
import hashlib
import json
import math
import os
import secrets
import stat
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from tempfile import NamedTemporaryFile

from tools import atlas_materials, auctionator_prices, level_spells, spell_gear, desk_crafts, desk_character
from tools import upgrade_finder as finder, fight_meter, level_gear, refresh_owned, companion_routes
from tools.owned_build_source import OwnedBuildSource, read_json
from tools.owned_build_optimizer import OwnedBuildOptimizer, locations
from tools.tomtom_route import prepare_route
from tools.sync_exports import ordinary, exclusive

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
    if (not template.startswith('<!doctype html>') or template.count('/*REPORT*/null')!=1
            or template.count("script-src 'unsafe-inline'")!=1 or template.count('<script>')!=1
            or not template.rstrip().endswith('</html>')):
        raise ValueError('Invalid dashboard template')
    nonce=secrets.token_urlsafe(24)
    return (template
            .replace("script-src 'unsafe-inline'",f"script-src 'nonce-{nonce}'",1)
            .replace('<script>',f'<script nonce="{nonce}">',1)
            .replace('/*REPORT*/null',payload,1))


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
        result['equippedStats'] = {str(slot): item['native_stats']
                                   for slot, item in sections['equipment'].items() if 'native_stats' in item}
    result['containers'] = [dict(bag=int(slot), id=bag['equipped_item']['item_id'])
                            for slot, bag in sections.get('bag_capacity', {}).items() if 'equipped_item' in bag]
    if 'bags' in sections:
        variants = {}
        result['bags'] = []
        for bag, slots in sections['bags'].items():
            for slot, item in slots.items():
                row = dict(bag=int(bag), slot=int(slot), id=item['item_id'], count=item['count'])
                if isinstance(item.get('equip_location'), str):
                    row['gear'] = item['equip_location'] not in ('', 'INVTYPE_NON_EQUIP_IGNORE')
                if 'sell_price_copper' in item:
                    row['price'] = item['sell_price_copper']
                limit = item.get('reported_stack_limit')
                if item.get('link') and limit and limit > 1 and limit >= item['count']:
                    key = (item['item_id'], item['link'])
                    row.update(limit=limit, variant=variants.setdefault(key, len(variants)+1))
                result['bags'].append(row)
        result['capacity'] = {bag: row['total_slots'] for bag, row in sections.get('bag_capacity', {}).items()
                              if 'total_slots' in row}
    for kind in ('character_bank', 'account_bank'):
        if kind in sections:
            result[kind] = [dict(container=int(container), slot=int(slot),
                                 id=item['item_id'], count=item['count'])
                            for container, slots in sections[kind].items() for slot, item in slots.items()]
    return result


def owned_review(raw,views,swaps,snapshot=None,*,unscored=(),unique=(),limit_categories=None):
    """Score the same physical changes under each goal without exposing links or GUIDs."""
    def key(record):
        return (record['storage'],record['container'],record['slot']) if record else None

    def describe(location):
        if not location:
            return None
        storage,container,slot=location
        return dict(id=raw[location][0]['item_id'],storage=storage,container=container,slot=slot)

    def compare(changes):
        stats={}
        rows=[]
        has_unscored=False
        gains={goal:Decimal(0) for goal in finder.PRESETS}
        for slot,old,new in changes:
            rows.append(dict(slot=slot,before=describe(old),after=describe(new)))
            for location,sign in ((old,-1),(new,1)):
                if location:
                    if raw[location][0]['item_id'] in unscored:
                        has_unscored=True
                    native=raw[location][0]['native_stats']
                    for token,value in native.items():
                        stats[token]=stats.get(token,Decimal(0))+sign*Decimal(str(value))
                    for goal,weights in finder.PRESETS.items():
                        gains[goal]+=sign*level_gear.score_stats(native,weights)
        out=dict(rows=rows,gains={goal:float(v) for goal,v in gains.items()},stats={k:float(v) for k,v in sorted(stats.items()) if v})
        if has_unscored:
            out['unscored']=True
        return out

    plans={goal:compare((x['target_slot'],key(x['before']),key(x['after'])) for x in view['owned']['changes'])
           for goal,view in views.items() if view['owned'].get('status')=='ranked'}
    singles=[compare(changes) for changes in swaps]
    review=dict(plans=plans,swaps=singles)
    if snapshot is None:
        return review
    # Match plan accepts armour and jewellery. Keep all copies until
    # after identity checks so a bank item or duplicate cannot hide a fallback.
    candidates=[]
    for changes,preview in zip(swaps,singles):
        slot,_,location=changes[0]
        if len(changes)==1 and slot in (*spell_gear.SLOTS,11,12,13,14) and location[0]=='bags':
            candidates.append((changes[0],preview))
    options=[dict(id=raw[k][0]['item_id'],bag=int(k[1]),index=int(k[2]))
             for (_,_,k),_ in candidates]
    marks=spell_gear.review_marks(snapshot,options) if options else None
    review.update(marks=marks,carried={})
    if marks:
        unique_ids=set(unique)
        categories=dict(limit_categories or {})
        worn_ids={int(s):item['item_id'] for s,item in snapshot['sections'].get('equipment',{}).items()}
        for goal in plans:
            ranked=[]
            for change,preview in candidates:
                slot,_,k=change
                if f'{k[1]}/{k[2]}' not in marks['copies']:
                    continue
                gain=preview['gains'][goal]
                if gain>0:
                    ranked.append((gain,change))
            # Identified jewellery fits either paired slot. Its score is independent
            # of position, so assign the best copy to the weakest slot first.
            used=set()
            best={}
            active=dict(worn_ids)
            for _,change in sorted(ranked,key=lambda entry:(-entry[0],entry[1][0])):
                slot,_,k=change
                if slot in best or k in used:
                    continue
                item_id=raw[k][0]['item_id']
                category=categories.get(item_id,0)
                if any(other!=slot and ((item_id in unique_ids or other_id in unique_ids) and other_id==item_id
                                        or category and categories.get(other_id,0)==category)
                       for other,other_id in active.items()):
                    continue
                best[slot]=change
                used.add(k)
                active[slot]=item_id
            if best:
                review['carried'][goal]=compare(best.values())
    return review


async def build(source,selected,meter_raw=b'',spell_table=None,modifiers=None,auras=None,rewards_raw=b'',atlas=None,display_mana=None,completed=()):
    path=LOCAL/'forever/catalogue.json'
    snapshot=selected['snapshot']
    engine=OwnedBuildOptimizer(source,path,LOCAL,LOCAL)
    result=await engine.prepare(companion={'per_slot':5,'scenario':SCENARIO})
    if result['snapshot_id']!=selected['snapshot_id'] or 'profile' not in result:
        raise ValueError('Saved character changed or incomplete')
    level=result['character_level']
    raw,_=locations(snapshot)
    completed=set(completed).difference(int(key) for key in snapshot['sections'].get('quests',{}))
    meter=fight_meter.report(meter_raw,snapshot)
    fights=meter.get('fights',[])
    catalogue,_=finder.load(path)
    unscored={item['id'] for item in catalogue['items'] if item.get('itemEffects') or item.get('setId')}
    unique_ids={item['id'] for item in catalogue['items'] if item.get('unique')}
    limit_categories={item['id']:item['limitCategory'] for item in catalogue['items'] if item.get('limitCategory')}
    enchant_names=desk_character.enchant_name_map(catalogue)
    if fights:
        ids={int(key) for f in fights for key in f['spells']}
        ids.update(int(key) for f in fights for key in f.get('failures',{}))
        ids.update(c['id'] for f in fights for c in f.get('casts',{}).values())
        meter['names']={str(s['id']):s['name'] for s in catalogue['spellIcons'] if s['id'] in ids and s.get('name')}
        meter['physicalSummary']=fight_meter.physical_summary(fights)
    del catalogue
    views={}
    swaps=[]
    for preset,weights in finder.PRESETS.items():
        views[preset]=dict(owned=level_gear.optimise(raw,level,weights,direct_swaps=swaps if preset=="balanced" else None,unique=unique_ids) if 'equipment' in snapshot['sections'] else {},
                           levels={})
        for target in sorted({level,min(60,level+5)}):
            view=finder.find(snapshot,path,dict(target_level=target,per_slot=5,scenario=SCENARIO),weights,
                             replay_pool=bool(fights and target==level),full_sources=True,completed=completed)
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
        if lab.get('mana') is None and display_mana is not None:
            lab.update(mana=display_mana,manaSource='display')
        lab['rewards']=spell_gear.reward_choices(snapshot,rewards_raw)
        lab['jewellery'],lab['trinkets']=spell_gear.jewellery(snapshot,lab['rewards'],completed=completed)
        pin_views.append(dict(slots=[dict(choices=[dict(item_id=x['id'],name=x['name'],sources=x['sources'])
            for x in g['options']]) for g in lab['jewellery']]))
    pins=companion_routes.gear_pins(pin_views,
        LOCAL/'world-reference/forever-world.jsonl',source.export.parents[4]/'Interface/AddOns')
    from tools import quest_guide, desk_library, flight_routes
    world_path=LOCAL/'world-reference/forever-world.jsonl'
    addons=source.export.parents[4]/'Interface/AddOns'
    world_warning=None
    try:
        world=companion_routes.World(world_path)
    except (OSError,ValueError) as error:
        world=None
        world_warning=companion_routes._classify_read_error(
            world_path,error,'world_cache',mismatch='world_cache_invalid_or_changed')
    area_path=addons/companion_routes.MAP_REL
    area_warning=None
    try:
        areas=companion_routes._areas(area_path)
        if not areas:
            area_warning='area_table_empty'
    except (OSError,ValueError) as error:
        areas={}
        area_warning=companion_routes._classify_read_error(area_path,error,'area_table')
    continents=companion_routes._continents(world_path,areas)
    quests,points=quest_guide.guide(snapshot,world,areas,continents)
    trip=quest_guide.itinerary(snapshot,quests,points,continents)
    if world is not None and trip.get('steps'):
        stats=snapshot['sections'].get('stats')
        trip_flight=flight_routes.suggest_flight(
            snapshot['sections'].get('player_map_position') or {},
            trip['steps'],world.records,areas,continents,
            faction=stats.get('faction') if isinstance(stats,dict) else None)
        if trip_flight is not None:
            trip['flightSuggestion']=trip_flight
    pins.update(points)
    compare=(lambda recipes: spell_gear.crafted_choices(snapshot,recipes,completed=completed)) if lab.get('spells') else None
    crafts=desk_crafts.guide(snapshot,world,compare=compare)
    if atlas is None:
        atlas=atlas_materials.reference(source.export.parents[4]/'Interface/AddOns')
    gear_ids={x['id'] for group in crafts['crafted'] for x in group['options']}
    saved=[r for r in crafts['recipes'] if r['learned'] is True and r['output_item_id'] in gear_ids]
    caster_view=views['caster']['levels'][str(level)]
    if lab.get('jewellery'):
        atlas_view=dict(slots=[*caster_view.get('slots',[]),
                               *(dict(choices=[dict(item_id=x['id'],name=x['name'],sources=x['sources'])
                                               for x in g['options']]) for g in lab['jewellery'])])
    else:
        atlas_view=caster_view
    crafts['referenceRecipes'],crafts['referenceComponents']=atlas_materials.plan(
        atlas,atlas_view,snapshot,world,saved)
    if lab.get('spells'):
        if modifiers is None:
            modifiers=level_spells.modifiers()
        lab['modifiers']=modifiers.get(snapshot['sections']['stats']['class'].lower(),{})
        lab['effects']=level_spells.aura_setup(snapshot,auras if auras is not None else level_spells.aura_table())
        lab['questPreviews']=spell_gear.quest_previews(snapshot,world,completed,lab['rewards'])
        lab['armoury']=[]
        held_quests=set()
        lab['gear']=spell_gear.choices(snapshot,views,armoury=lab['armoury'],held_quests=held_quests,completed=completed)
        lab['heldQuests']=sorted(held_quests)
        lab['crafted']=crafts.pop('crafted')
        lab['bags']=spell_gear.bag_choices(snapshot,raw,lab['trinkets'])
        if lab['bags']['options']:
            lab['review']=spell_gear.review_marks(snapshot,lab['bags']['options'])
    library=desk_library.build(snapshot,world,areas,continents)
    library['entrances']=companion_routes.dungeon_entrances(addons,areas)
    health=companion_routes.reference_health(
        world_path,addons,world=world,areas=areas,
        world_warning=world_warning,area_warning=area_warning)
    relevant_ids=desk_character.relevant_item_ids(snapshot,crafts,quests)
    character=desk_character.character_status(snapshot,world=world,enchant_names=enchant_names)
    account_stock=desk_character.account_stock(getattr(source,'database',None),source.config['account_key'],snapshot,selected['snapshot_id'],relevant_ids=relevant_ids)
    sibling_addons=desk_character.detect_sibling_addons(source.export,snapshot)
    cues=desk_character.instance_cues()
    tank_raw={}
    healer_raw={}
    for item in (snapshot['sections'].get('equipment') or {}).values():
        if not isinstance(item,dict):
            continue
        native=item.get('native_stats') or {}
        if not isinstance(native,dict):
            continue
        item_heal=0.0
        item_sp=0.0
        item_crit=0.0
        item_scrit=0.0
        for sk,sv in native.items():
            if type(sk) is not str or type(sv) not in (int,float) or not math.isfinite(sv):
                continue
            val=float(sv)
            tank_raw[sk]=tank_raw.get(sk,0.0)+val
            if sk=='ITEM_MOD_SPELL_HEALING_DONE_SHORT':
                item_heal+=val
            elif sk in ('ITEM_MOD_SPELL_POWER_SHORT','ITEM_MOD_SPELL_DAMAGE_DONE_SHORT'):
                item_sp=max(item_sp,val)
            elif sk=='ITEM_MOD_CRIT_RATING_SHORT':
                item_crit+=val
            elif sk=='ITEM_MOD_SPELL_CRIT_RATING_SHORT':
                item_scrit+=val
            else:
                healer_raw[sk]=healer_raw.get(sk,0.0)+val
        eff_heal=max(item_heal,item_sp)
        if eff_heal:
            healer_raw['ITEM_MOD_SPELL_HEALING_DONE_SHORT']=healer_raw.get('ITEM_MOD_SPELL_HEALING_DONE_SHORT',0.0)+eff_heal
        eff_crit=max(item_crit,item_scrit)
        if eff_crit:
            healer_raw['ITEM_MOD_CRIT_RATING_SHORT']=healer_raw.get('ITEM_MOD_CRIT_RATING_SHORT',0.0)+eff_crit
    tank_stats={k:max(0.0,v) for k,v in tank_raw.items() if v>0.0}
    healer_stats={k:max(0.0,v) for k,v in healer_raw.items() if v>0.0}
    role_metrics=dict(
        tank=finder.tank_metrics(tank_stats,level),
        healer=finder.healer_metrics(healer_stats,level),
    )
    return dict(inventory=tracked_inventory(snapshot,source.config["account_key"]),trip=trip,lab=lab,meter=meter,library=library,quests=quests,crafts=crafts,captured_at=snapshot['captured_at'], profile=result['profile'],route=result['route'],pins=pins,
                referenceHealth=health,roleMetrics=role_metrics,
                xp=[xp['current_xp'],xp['level_threshold_xp']] if xp.get('level_threshold_xp') and 'current_xp' in xp else None,
                talents=result['talents'],views=views,level=level,
                ownedReview=owned_review(raw,views,swaps,snapshot,unscored=unscored,unique=unique_ids,limit_categories=limit_categories),
                character=character,accountStock=account_stock,siblingAddons=sibling_addons,instanceCues=cues)


def quote_scope(snapshot, account_key):
    client = snapshot['client']
    identity = [tracked_inventory(snapshot,account_key)['scope'],
                [client.get('family'), client.get('variant'), client.get('interface')],
                snapshot['sections']['stats'].get('faction')]
    return hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()


def quest_history(snapshot, scope, previous):
    """Track equal objective counters across distinct saves without keeping quest text."""
    stamp=int(datetime.fromisoformat(snapshot['captured_at'].replace('Z','+00:00')).timestamp())
    rows={}
    prior={}
    last=None
    if (isinstance(previous,dict) and previous.get('scope')==scope
            and type(previous.get('stamp')) is int and 0<=previous['stamp']<=stamp
            and isinstance(previous.get('rows'),dict)):
        prior=previous['rows']
        last=previous['stamp']
    def advance(old,signature):
        since,count=stamp,1
        if (isinstance(old,list) and len(old)==3 and old[0]==signature
                and type(old[1]) is int and type(old[2]) is int
                and 0<=old[1]<=last and 1<=old[2]<=last-old[1]+1):
            since,count=old[1],old[2]+int(stamp>last)
        return [signature,since,count]

    objectives={}
    earlier=previous.get('objectives') if last is not None else None
    if not isinstance(earlier,dict):
        earlier={}
    for key,q in snapshot['sections'].get('quests',{}).items():
        if q.get('ready_for_turn_in') is not False or q.get('failed') is not False:
            continue
        counters=q.get('objectives',{})
        if not any(o.get('finished') is False and o.get('required',0)>0
                   and o.get('fulfilled',o['required'])<o['required'] for o in counters.values()):
            continue
        signature=hashlib.sha256(json.dumps([q.get('title'),counters],sort_keys=True).encode()).hexdigest()
        rows[key]=advance(prior.get(key),signature)
        # A sibling's progress must not restart another target's timer.
        # Keep the entire objective layout in the identity, excluding only progress.
        layout={i:{k:v for k,v in o.items() if k not in ('finished','fulfilled')}
                for i,o in counters.items()}
        context=hashlib.sha256(json.dumps([q.get('title'),layout],sort_keys=True).encode()).hexdigest()
        for index,o in counters.items():
            kind,need,have=o.get('kind'),o.get('required'),o.get('fulfilled')
            if (kind not in ('item','monster','object') or o.get('finished') is not False
                    or type(need) is not int or type(have) is not int or not 0<=have<need
                    or len(objectives)>=512):
                continue
            if sum(other.get('kind')==kind and other.get('required')==need
                   for other in counters.values())!=1:
                continue
            ref=f'{key}:{kind}:{need}'
            digest=hashlib.sha256(f'{context}:{index}:{have}'.encode()).hexdigest()
            objectives[ref]=advance(earlier.get(ref),digest)
    return dict(scope=scope,stamp=stamp,rows=rows,objectives=objectives)


def quest_comparisons(history,section='rows'):
    return {key:dict(since=datetime.fromtimestamp(since,timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC'),
                     saves=count)
            for key,(_,since,count) in history[section].items() if count>1}


def quote_history(snapshot, scope, previous, now, visits=()):
    """Keep one complete offer group per item. Never mix shops or refresh an old date."""
    stamp = int(datetime.fromisoformat(snapshot['captured_at'].replace('Z','+00:00')).timestamp())
    cutoff = now - 7*86400
    latest = max([stamp]+[at for at,_,_ in visits])
    rows,places = {},{}
    if isinstance(previous,dict) and previous.get('scope') == scope and isinstance(previous.get('rows'),dict):
        for key, group in previous['rows'].items():
            if not (key.isascii() and key.isdigit() and len(key)<=10 and 0<int(key)<2**32
                    and isinstance(group,list) and 2<=len(group)<=257
                    and type(group[0]) is int and cutoff<=group[0]<=max(latest,now)):
                continue
            if all(type(x) is dict and set(x)=={'slot','size','price'}
                   and all(type(n) is int for n in x.values()) and 1<=x['slot']<=256
                   and 1<=x['size']<2**32 and 0<=x['price']<=9999999999999 for x in group[1:]):
                rows[key] = group
                saved = previous.get('places')
                if type(saved) is dict and desk_crafts.shop_place(saved.get(key)):
                    places[key] = saved[key]
    sections = snapshot['sections']
    # A new limited, empty or token-only listing supersedes the old quote too.
    current = {r['item_id']:[] for r in sections.get('merchant_stock',{}).values() if 'item_id' in r}
    current.update(desk_crafts.merchant_offers(sections))
    for at,stock,place in sorted([(stamp,current,None),*visits],key=lambda pair:pair[0]):
        if not cutoff<=at<=now:
            continue
        for item,offers in stock.items():
            key=str(item)
            if key in rows and rows[key][0]>at:
                continue
            places.pop(key,None)
            if offers:
                if place:
                    places[key]=place
                rows[key]=[at,*offers]
            else:
                rows.pop(key,None)
    recent = sorted(rows,key=lambda k:(rows[k][0],int(k)),reverse=True)
    kept = {}
    budget = 2048
    for key in recent[:1024]:
        if len(rows[key])-1 > budget:
            break
        kept[key] = rows[key]
        budget -= len(rows[key])-1
    return dict(scope=scope,rows=kept,places={k:places[k] for k in kept if k in places})


def shop_pins(crafts,history):
    pins={}
    for item,place in history['places'].items():
        if item not in crafts['previousOffers'] and int(item) not in crafts['offers']:
            continue
        zone,x,y=place['map'],place['x']/10000,place['y']/10000
        step=dict(ui_map_id=zone,x_percent=x,y_percent=y,label='Player position')
        command=prepare_route('Shop visit',[step])['manual_import_text']
        pins[item]=dict(at=history['rows'][item][0],spot=[f'Map {zone}',zone,x,y,command])
    return pins


def remove_superseded(offers, stamp, visits, history=None):
    latest = {}
    for at, stock, _ in sorted(visits, key=lambda pair:pair[0]):
        if at >= stamp:
            latest.update({item:(at, group) for item, group in stock.items()})
    for item, (at, group) in latest.items():
        if at > stamp or group != offers.get(item):
            offers.pop(item, None)
    if history:
        rows = history.get('rows', {})
        for item in list(offers):
            group = rows.get(str(item))
            if group and group[0] > stamp:
                offers.pop(item, None)


def previous_quotes(crafts, history):
    ids = {str(m['id']) for key in ('recipes','components','referenceRecipes','referenceComponents')
           for r in crafts.get(key,[]) for m in r['materials']}
    return {k:v for k,v in history['rows'].items() if k in ids and int(k) not in crafts['offers']}


def write(data, destination=None):
    destination = destination or OUTPUT
    refresh_owned._private(destination.parent,directory=True)
    if ordinary(destination).exists():
        refresh_owned._private(destination)
    pending=None
    try:
        with NamedTemporaryFile(dir=destination.parent,delete=False) as temp:
            pending=Path(temp.name)
            refresh_owned._private(pending)
            temp.write(data.encode('utf8'))
            temp.flush()
            os.fsync(temp.fileno())
        os.replace(pending,destination)
    finally:
        if pending:
            pending.unlink(missing_ok=True)


def _reference_digest(path):
    try:
        path = ordinary(path)
        if not path.is_file() or path.stat().st_nlink != 1:
            return b'\x00' * 32
        with path.open('rb') as stream:
            return hashlib.file_digest(stream, 'sha256').digest()
    except (OSError, ValueError):
        return b'\x00' * 32


def reference_state(addons):
    from tools.forever_world import check_cache
    from tools import talent_builds, forever_talent_identity
    checks = (talent_labels,talent_builds.rules,forever_talent_identity.talent_map,lambda: check_cache(LOCAL/'world-reference/forever-world.jsonl'),
              lambda: companion_routes._areas(addons/'QuestieDB/support/Forever/Zones/uiMapIdToAreaId.lua'),
              lambda: companion_routes._dungeon_table(addons))
    state = bytearray()
    for check in checks:
        try:
            check()
            state.append(1)
        except (OSError,ValueError):
            state.append(0)
    state.extend(_reference_digest(LOCAL/'forever/catalogue.json'))
    state.extend(_reference_digest(ROOT/'clients/forever/gear-rules.json'))
    return bytes(state)


def _optional_file_digest(path, limit=4 * 1024 * 1024):
    try:
        target=ordinary(path.absolute())
        try:
            target.lstat()
        except FileNotFoundError:
            return b'\x00'*32
        with target.open('rb') as handle:
            info=os.fstat(handle.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_nlink!=1
                    or getattr(info,'st_file_attributes',0)&0x400):
                return b'\xff'*32
            raw=handle.read(limit+1)
        if len(raw)>limit:
            return b'\xff'*32
        return hashlib.sha256(raw).digest()
    except (OSError,ValueError):
        return b'\xff'*32


def _extra_reference_digest(addons):
    """Digest world.lock.json, zones.lua, world cache, and optional QuestieDB tables for publish() invalidation."""
    h=hashlib.sha256()
    h.update(_optional_file_digest(ROOT/'clients/forever/world.lock.json'))
    h.update(_optional_file_digest(LOCAL/'world-reference/pinned-source/src/corrections/enum/zones.lua'))
    h.update(_optional_file_digest(LOCAL/'world-reference/forever-world.jsonl',limit=64*1024*1024))
    h.update(_optional_file_digest(addons/companion_routes.MAP_REL,limit=64*1024))
    h.update(_optional_file_digest(addons/companion_routes.DUNGEON_REL,limit=64*1024))
    return h.digest()


def _write_status(status, error_code=None, snapshot_id=None):
    if (snapshot_id is not None and
            (type(snapshot_id) is not str or len(snapshot_id)!=64
             or any(c not in '0123456789abcdef' for c in snapshot_id))):
        snapshot_id=None
    payload=dict(checked_at=datetime.now(timezone.utc).isoformat().replace('+00:00','Z'),
                 status=status,error_code=error_code,snapshot_id=snapshot_id)
    write(json.dumps(payload,sort_keys=True,separators=(',',':')),ordinary(OUTPUT.parent/'status.json'))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--sync',action='store_true')
    args=parser.parse_args()
    stage='config'
    refresh_owned._private(CONFIG)
    refresh_owned._private(OUTPUT.parent,directory=True)
    source=OwnedBuildSource(read_json(CONFIG,65536))
    refresh_owned._private(source.database)
    refresh_owned._private(source.database.parent,directory=True)
    refresh_owned._private(source.root,directory=True)
    refresh_owned._check_reader(source)
    if source.database.parent.resolve()==OUTPUT.parent.resolve():
        raise ValueError('Player desk and inventory database cannot share a lock directory')
    lock=ordinary(OUTPUT.parent/'sync.lock')
    if lock.exists():
        refresh_owned._private(lock)
    stage='lock'
    with exclusive(OUTPUT.parent):
        try:
            if args.sync:
                stage='sync'
                refresh_owned.refresh(CONFIG)
            stage='publish'
            outcome=publish(source,args.sync) or {}
            _write_status(outcome.get('status','updated'),snapshot_id=outcome.get('snapshot_id'))
        except Exception:
            try:
                _write_status('failed',error_code=f'{stage}_failed')
            except Exception:
                pass
            raise


def publish(source,sync):
    if isinstance(getattr(source,'database',None),Path):
        refresh_owned._private(source.database)
        refresh_owned._private(source.database.parent,directory=True)
    if isinstance(getattr(source,'root',None),Path):
        refresh_owned._private(source.root,directory=True)
    selected=source.select()
    if isinstance(getattr(source,'root',None),Path):
        refresh_owned._private(source.root/(selected['snapshot_id']+'.json'))
    snapshot=selected['snapshot']
    scope=quote_scope(snapshot,source.config['account_key'])
    path=ordinary(OUTPUT.parent/('quotes-'+scope+'.json'))
    previous={}
    if path.exists():
        refresh_owned._private(path)
        try:
            previous=read_json(path,256*1024)
        except (ValueError,RecursionError):
            previous={}
    quest_path=ordinary(OUTPUT.parent/('quest-progress-'+scope+'.json'))
    prior_quests={}
    if quest_path.exists():
        refresh_owned._private(quest_path)
        try:
            prior_quests=read_json(quest_path,128*1024)
        except (ValueError,RecursionError):
            prior_quests={}
    quests=quest_history(snapshot,scope,prior_quests)
    save_quests=bool(quests['rows'] or prior_quests) and quests!=prior_quests
    quest_json=json.dumps(quests,sort_keys=True,separators=(',',':'))
    now=int(datetime.now(timezone.utc).timestamp())
    stores_raw=spell_gear.read_rewards(source.export)
    export_mark=desk_crafts.read_export_mark(source.export,snapshot)
    resources={}
    rewards_raw,visits=desk_crafts.split_store(stores_raw,snapshot,now,resources=resources,export_mark=export_mark)
    history=quote_history(snapshot,scope,previous,now,visits)
    save_history=bool(history['rows'] or previous) and history!=previous
    encoded=json.dumps(history,sort_keys=True,separators=(',',':'))
    key=hashlib.sha256(selected['snapshot_id'].encode())
    key.update(encoded.encode())
    key.update(quest_json.encode())
    key.update(source.config['account_key'].encode())
    for name in ('player_desk','atlas_materials','auctionator_prices','level_spells','spell_gear','fight_meter','upgrade_finder','companion_profile','companion_routes','companion_sim','flight_routes','physical_kernel',
                 'talent_builds','forever_talent_identity','quest_guide','desk_library','forever_world','tomtom_route','desk_crafts','desk_character','target_outfit','level_gear','level_talents','owned_build_optimizer'):
        key.update((ROOT/'tools'/(name+'.py')).read_bytes())
    meter_raw=fight_meter.read(source.export)
    auction_raw,auction_mtime=auctionator_prices.read_raw(source.export)
    auction_digest=b'invalid' if auction_raw is None else (hashlib.sha256(auction_raw).digest() if auction_raw else b'')
    key.update(hashlib.sha256(stores_raw).digest())
    if export_mark:
        key.update(export_mark.encode())
    key.update(hashlib.sha256(meter_raw).digest())
    key.update(auction_digest)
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
    atlas=atlas_materials.reference(addons)
    key.update(hashlib.sha256(atlas).digest())
    references=reference_state(addons)
    key.update(references)
    extra_refs=_extra_reference_digest(addons)
    key.update(extra_refs)
    siblings=desk_character.detect_sibling_addons(source.export,snapshot)
    key.update(desk_character.sibling_addons_digest(siblings))
    cues_digest=desk_character.instance_cues_digest()
    key.update(cues_digest)
    stock_digest=desk_character.account_inventory_digest(getattr(source,'database',None),source.config['account_key'])
    key.update(stock_digest)
    marker='<!-- saved:'+key.hexdigest()+' -->'
    if sync and not save_history and not save_quests and ordinary(OUTPUT).exists():
        refresh_owned._private(OUTPUT)
        with OUTPUT.open('rb') as stream:
            start=stream.read(180)
            if stream.seek(0,os.SEEK_END)>=180:
                stream.seek(-180,os.SEEK_END)
            if marker.encode() in start and stream.read(180).rstrip().endswith(b'</html>'):
                print('unchanged')
                return dict(status='unchanged',snapshot_id=selected['snapshot_id'])
    report=asyncio.run(build(source,selected,meter_raw,spell_table,modifiers,auras,rewards_raw,atlas,resources.get('mana'),resources.get('completed',())))
    if 'completed' in resources:
        from tools import desk_library
        active={int(key) for key in snapshot['sections'].get('quests',{})}
        desk_library.attach_history(report['library'],set(resources['completed'])-active)
    if 'labels' in resources:
        from tools import desk_library
        desk_library.attach_criteria(report['library'],resources['labels'])
    stamp=int(datetime.fromisoformat(snapshot['captured_at'].replace('Z','+00:00')).timestamp())
    remove_superseded(report['crafts']['offers'],stamp,visits,history)
    report['crafts']['previousOffers']=previous_quotes(report['crafts'],history)
    report['crafts']['shopPins']=shop_pins(report['crafts'],history)
    craft_ids={m['id'] for group in ('recipes','components','referenceRecipes','referenceComponents')
               for r in report['crafts'].get(group,[]) for m in r['materials']}
    craft_ids.update(r['output_item_id'] for group in ('recipes','components','referenceRecipes','referenceComponents')
                     for r in report['crafts'].get(group,[]) if type(r.get('output_item_id')) is int)
    if auction_raw:
        auction=auctionator_prices.read_prices(
            source.export,snapshot.get('character',{}).get('realm'),
            snapshot['sections'].get('stats',{}).get('faction'),
            now=now,item_ids=craft_ids,raw=auction_raw,observed_at=auction_mtime)
        if auction['status']=='ready':
            report['crafts']['auctionPrices']=dict(
                realm=auction['realm_key'],
                observed_at=auction['observed_at'],
                items={str(k):v for k,v in auction['prices'].items()})
    report['unchangedQuests']=quest_comparisons(quests)
    report['unchangedObjectives']=quest_comparisons(quests,'objectives')
    page=html(report)
    if spell_gear.read_rewards(source.export)!=stores_raw:
        raise ValueError("Quest choices changed")
    if desk_crafts.read_export_mark(source.export,snapshot)!=export_mark:
        raise ValueError("Export changed")
    if fight_meter.read(source.export)!=meter_raw:
        raise ValueError("Fight sample changed")
    if auctionator_prices.file_digest(source.export)!=auction_digest:
        raise ValueError("Auctionator prices changed")
    if (reference_state(addons)!=references or _extra_reference_digest(addons)!=extra_refs
            or atlas_materials.reference(addons)!=atlas
            or desk_character.detect_sibling_addons(source.export,snapshot)!=siblings
            or desk_character.instance_cues_digest()!=cues_digest
            or desk_character.account_inventory_digest(getattr(source,'database',None),source.config['account_key'])!=stock_digest
            or source.select()['snapshot_id']!=selected['snapshot_id']):
        raise ValueError('Capture changed')
    if save_history:
        write(encoded,path)
    if save_quests:
        write(quest_json,quest_path)
    write(page.replace('<!doctype html>','<!doctype html>'+marker,1))
    print('updated')
    return dict(status='updated',snapshot_id=selected['snapshot_id'])


if __name__=='__main__':
    try:
        main()
    except Exception:
        raise SystemExit('Dashboard refresh failed. Check the private saved export, index and local references.')
