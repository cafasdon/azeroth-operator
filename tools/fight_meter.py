"""Local Forever meter. Strictly project aggregate fights, never evaluate saved Lua."""
from datetime import datetime, timezone
import json
import re
import time

from tools.sync_exports import ordinary

LIMIT=135168
DAMAGE=('swing_damage','offhand_damage','ability_damage','periodic_damage','ranged_damage')
COUNTS=('swings','missed','critical','glancing','targets')
MISS_REASONS=frozenset({'MISS','DODGE','PARRY','BLOCK','EVADE','IMMUNE','DEFLECT','ABSORB','RESIST','REFLECT','MISFIRE'})
EXTENDED_PHYSICAL=frozenset({'swing_misses','dodge_parry_count','white_melee_damage','glancing_hits'})
OPTIONAL_FIELDS=frozenset({'hits','casts','cast_limit','failures','talent_ranks'})|EXTENDED_PHYSICAL


def read(export):
    try:
        path=ordinary(export.with_name('AzerothOperatorMeter.lua'))
        if not path.is_file() or path.stat().st_nlink!=1:
            return b''
        with path.open('rb') as stream:
            raw=stream.read(LIMIT+1)
        return raw if len(raw)<=LIMIT else b'invalid'
    except (OSError,ValueError):
        return b'invalid'


def check(condition):
    if not condition:
        raise ValueError('Invalid fight measurement')


def mapping(pairs):
    check(len(pairs)==len(dict(pairs)))
    return dict(pairs)


def integer(value,lo,hi):
    check(type(value) is int and lo<=value<=hi)
    return value


def _reject_constant(_):
    raise ValueError('Invalid fight measurement')


def decode(raw):
    match=re.fullmatch(rb'\s*AzerothOperatorMeterData\s*=\s*"([a-f0-9]{2,131072})"\s*',raw.decode('utf-8-sig').encode())
    check(match)
    parsed=json.loads(bytes.fromhex(match[1].decode()).decode(),object_pairs_hook=mapping,parse_constant=_reject_constant)
    check(type(parsed) is dict and set(parsed)=={'profile','fights'})
    return parsed


def expected(snapshot):
    client,actor,s=snapshot['client'],snapshot['character'],snapshot['sections']
    stats=s['stats']
    check(client['family']=='forever' and client['variant']=='live' and client['interface']==16001)
    worn={slot:dict(id=r['item_id'],guid=r['guid'],link=r['link']) for slot,r in s['equipment'].items()}
    return {'version':1,'build':client['build'],'interface':16001,'name':actor['name'],'realm':actor['realm'],
            'class':stats['class'],'race':stats['race'],'level':stats['level'],'worn':worn}


def check_hits(hits, row):
    spells=row['spells']
    check(type(hits) is dict and hits.keys()==spells.keys())
    categories={'direct':'ability_damage','periodic':'periodic_damage',
                'ranged':'ranged_damage','other':'ability_damage'}
    totals={key:0 for key in categories.values()}
    for key,parts in hits.items():
        check(type(parts) is dict and parts and parts.keys()<=categories.keys())
        subtotal=0
        for part,stats in parts.items():
            check(type(stats) is dict and set(stats)=={'count','critical','damage'})
            count=integer(stats['count'],1,10**6)
            integer(stats['critical'],0,count if part in ('direct','periodic') else 0)
            value=integer(stats['damage'],0,10**12)
            totals[categories[part]]+=value
            subtotal+=value
        check(subtotal==spells[key])
    check(all(value==row[key] for key,value in totals.items()))


def fight(row,now):
    check(type(row) is dict and set(row)-OPTIONAL_FIELDS==set(DAMAGE+COUNTS+('duration_ms','first_ms','start','finished','spells')))
    for k in DAMAGE:
        integer(row[k],0,10**12)
    for k in COUNTS:
        integer(row[k],0,10**6)
    duration=integer(row['duration_ms'],1,600000)
    integer(row['first_ms'],0,duration)
    check(row['swings']>=row['missed']+row['critical']+row['glancing'])
    check(row['swings'] or not (row['first_ms'] or row['swing_damage']))
    check(0<row['targets']<=4096 and (row['missed']<row['swings'] or not row['swing_damage']))
    finished=integer(row['finished'],1,now+300)
    start=row['start']
    limits=dict(ap=100000,speed_ms=10000,crit_bp=10000)
    check(type(start) is dict and set(start)-{'power','mana'}<=set(limits))
    for k,v in start.items():
        if k=='mana':
            check(type(v) is dict and set(v)=={'current','maximum'})
            integer(v['current'],0,integer(v['maximum'],1,100000))
        elif k=='power':
            check(type(v) is dict and v and v.keys()<={'2','4','8','16','32','64'})
            for power in v.values():
                integer(power,0,100000)
        else:
            integer(v,0,limits[k])
    spells=row['spells']
    check(type(spells) is dict and len(spells)<=64)
    for key,value in spells.items():
        check(re.fullmatch('[1-9][0-9]{0,9}',key) and int(key)<2**32)
        integer(value,0,10**12)
    check(sum(spells.values())==sum(row[k] for k in DAMAGE[2:]))
    if 'hits' in row:
        check_hits(row['hits'],row)
    if 'talent_ranks' in row:
        ranks=row['talent_ranks']
        check(type(ranks) is dict and 1<=len(ranks)<=128)
        for key,rank in ranks.items():
            check(re.fullmatch('[1-9][0-9]{0,9}',key) and int(key)<=2147483647)
            integer(rank,0,9)
    if 'failures' in row:
        failures=row['failures']
        check('hits' in row and type(failures) is dict and len(failures)<=64)
        for key,counts in failures.items():
            check(re.fullmatch('[1-9][0-9]{0,9}',key) and int(key)<=2147483647)
            check(type(counts) is dict and counts and counts.keys()<=MISS_REASONS)
            for count in counts.values():
                integer(count,1,10**6)
    if 'swing_misses' in row:
        misses=row['swing_misses']
        check(type(misses) is dict and misses and misses.keys()<=MISS_REASONS)
        for count in misses.values():
            integer(count,1,10**6)
    if 'dodge_parry_count' in row:
        dp_count=integer(row['dodge_parry_count'],0,10**6)
        min_dp=0
        if 'swing_misses' in row:
            min_dp+=row['swing_misses'].get('DODGE',0)+row['swing_misses'].get('PARRY',0)
        if 'failures' in row:
            for counts in row['failures'].values():
                min_dp+=counts.get('DODGE',0)+counts.get('PARRY',0)
        check(dp_count>=min_dp)
    if 'white_melee_damage' in row:
        check(integer(row['white_melee_damage'],0,2*10**12)==row['swing_damage']+row['offhand_damage'])
    if 'glancing_hits' in row:
        check(integer(row['glancing_hits'],0,10**6)==row['glancing'])
    if 'casts' in row:
        casts=row['casts']
        check(type(casts) is dict and len(casts)<=64)
        previous=0
        for index in range(1,len(casts)+1):
            event=casts.get(str(index))
            check(type(event) is dict and set(event)=={'id','ms'})
            integer(event['id'],1,2147483647)
            previous=integer(event['ms'],previous,duration)
    if 'cast_limit' in row:
        check(row['cast_limit'] is True and len(row.get('casts',{}))==64)
    total=sum(row[k] for k in DAMAGE)
    out=dict(row,damage=total,dps=1000*total/duration,
             utc=datetime.fromtimestamp(finished,timezone.utc).strftime('%Y-%m-%d %H:%M UTC'))
    if EXTENDED_PHYSICAL & row.keys():
        out['physical']=physical_breakdown(row)
    return out


def report(raw,snapshot,now=None):
    if not raw or re.fullmatch(rb'(?:\xef\xbb\xbf)?\s*(?:AzerothOperatorMeterData\s*=\s*nil)?\s*',raw):
        return dict(status='no_sample')
    try:
        data=decode(raw)
        if json.dumps(data['profile'],sort_keys=True)!=json.dumps(expected(snapshot),sort_keys=True):
            return dict(status='different_character_build_or_gear')
        rows=data['fights']
        check(type(rows) is dict and 1<=len(rows)<=20)
        now=int(time.time()) if now is None else now
        fights=[fight(rows[str(i)],now) for i in range(1,len(rows)+1)]
        check(all(a['finished']<=b['finished'] for a,b in zip(fights,fights[1:])))
        talents=snapshot['sections'].get('talents') or {}
        if talents.get('staged_changes_observed') is False:
            defs=talents.get('definition_allocation',{}).get('definitions',{})
            for row in fights:
                ranks=row.get('talent_ranks')
                if ranks and ranks.keys()==defs.keys() and len(ranks)==talents.get('observed_node_count'):
                    row['ranks_match']=all(type(defs[k].get('purchased_rank')) is int and
                                           defs[k]['purchased_rank']==v for k,v in ranks.items())
        return dict(status='recorded',fights=fights[::-1])
    except (ValueError,TypeError,KeyError,OverflowError,RecursionError,OSError):
        return dict(status='unavailable')


def replay(fights,simulation):
    """Estimate only the effect of replacing base weapon DPS, holding other damage fixed."""
    rows=(simulation or {}).get('results',[])
    if not rows:
        return []
    base=rows[0]
    samples=[f for f in fights if 'ap' in f['start'] and f['swings']]
    if not any(f['swing_damage'] for f in samples):
        return []
    def rate(w):
        return (w['low']+w['high'])/(2*w['speed'])
    seconds=sum(f['duration_ms'] for f in samples)/1000
    observed=sum(f['damage'] for f in samples)/seconds
    result=[]
    for w in simulation.get('matched_weapons',rows[1:]):
        if w['two_hand']!=base['two_hand']:
            continue
        change=sum(f['swing_damage']*(rate(w)-rate(base))/(rate(base)+f['start']['ap']/14)
                   for f in samples)/seconds
        result.append(dict(name=w['name'],item_id=w['item_id'],observed=observed,
                           projected=observed+change,delta=change,fights=len(samples)))
    return sorted(result,key=lambda r:-r['delta'])


def backtest(fights,simulation):
    """Predict each later fight from earlier swings only. Fights arrive newest first."""
    weapons=(simulation or {}).get('results',[])
    if not weapons:
        return
    base=weapons[0]
    rate=(base['low']+base['high'])/(2*base['speed'])
    totals={}
    errors=[]
    for f in reversed(fights):
        if 'ap' not in f['start'] or not f['swings']:
            continue
        bucket=f['targets']
        count,damage,exposure=totals.get(bucket,(0,0,0))
        scale=rate+f['start']['ap']/14
        seconds=f['duration_ms']/1000
        if count>=3:
            predicted=scale*damage/exposure
            actual=f['swing_damage']/seconds
            errors.append(abs(predicted-actual))
        totals[bucket]=count+1,damage+f['swing_damage'],exposure+seconds*scale
    if errors:
        return dict(trials=len(errors),mae=sum(errors)/len(errors),actual=actual,predicted=predicted)


def physical_breakdown(row):
    """Extract physical combat breakdown from a legacy or extended fight record."""
    check(type(row) is dict)
    swing=integer(row.get('swing_damage',0),0,10**12)
    offhand=integer(row.get('offhand_damage',0),0,10**12)
    if 'white_melee_damage' in row:
        white=integer(row['white_melee_damage'],0,2*10**12)
        if 'swing_damage' in row or 'offhand_damage' in row:
            check(white==swing+offhand)
    else:
        white=swing+offhand
    ability=integer(row.get('ability_damage',0),0,10**12)
    ranged=integer(row.get('ranged_damage',0),0,10**12)
    if 'glancing_hits' in row:
        glancing=integer(row['glancing_hits'],0,10**6)
        if 'glancing' in row:
            check(glancing==integer(row['glancing'],0,10**6))
    else:
        glancing=integer(row.get('glancing',0),0,10**6)
    if 'dodge_parry_count' in row:
        dp=integer(row['dodge_parry_count'],0,10**6)
        min_dp=0
        if 'swing_misses' in row:
            sm=row['swing_misses']
            check(type(sm) is dict and sm.keys()<=MISS_REASONS)
            min_dp+=integer(sm.get('DODGE',0),0,10**6)+integer(sm.get('PARRY',0),0,10**6)
        failures=row.get('failures')
        if failures is not None:
            check(type(failures) is dict)
            for counts in failures.values():
                check(type(counts) is dict)
                min_dp+=integer(counts.get('DODGE',0),0,10**6)+integer(counts.get('PARRY',0),0,10**6)
        check(dp>=min_dp)
    else:
        dp=0
        if 'swing_misses' in row:
            sm=row['swing_misses']
            check(type(sm) is dict and sm.keys()<=MISS_REASONS)
            dp+=integer(sm.get('DODGE',0),0,10**6)+integer(sm.get('PARRY',0),0,10**6)
        failures=row.get('failures')
        if failures is not None:
            check(type(failures) is dict)
            for counts in failures.values():
                check(type(counts) is dict)
                dp+=integer(counts.get('DODGE',0),0,10**6)+integer(counts.get('PARRY',0),0,10**6)
    return dict(white_melee_damage=white,ability_damage=ability,ranged_damage=ranged,
                glancing_hits=glancing,dodge_parry_count=dp)


def physical_summary(fights):
    """Aggregate physical breakdown metrics across fights for non-caster accuracy checks."""
    check(type(fights) in (list,tuple))
    if not fights:
        return None
    duration_ms=white=mh=oh=ability=periodic=ranged=0
    swings=missed=critical=glancing=dp=0
    for row in fights:
        check(type(row) is dict)
        duration_ms+=integer(row['duration_ms'],1,600000)
        part=physical_breakdown(row)
        white+=part['white_melee_damage']
        mh+=integer(row.get('swing_damage',0),0,10**12)
        oh+=integer(row.get('offhand_damage',0),0,10**12)
        ability+=part['ability_damage']
        periodic+=integer(row.get('periodic_damage',0),0,10**12)
        ranged+=part['ranged_damage']
        swings+=integer(row.get('swings',0),0,10**6)
        missed+=integer(row.get('missed',0),0,10**6)
        critical+=integer(row.get('critical',0),0,10**6)
        glancing+=part['glancing_hits']
        dp+=part['dodge_parry_count']
    seconds=duration_ms/1000
    total=white+ability+periodic+ranged
    return dict(
        fights=len(fights),duration_seconds=seconds,total_damage=total,total_dps=total/seconds,
        white_melee_damage=white,mainhand_damage=mh,offhand_damage=oh,
        ability_damage=ability,periodic_damage=periodic,ranged_damage=ranged,
        white_melee_dps=white/seconds,ability_dps=ability/seconds,ranged_dps=ranged/seconds,
        white_melee_share=white/total if total else 0.0,
        ability_share=ability/total if total else 0.0,
        ranged_share=ranged/total if total else 0.0,
        swings=swings,missed_swings=missed,critical_swings=critical,
        glancing_hits=glancing,dodge_parry_count=dp,
        glancing_rate=glancing/swings if swings else 0.0,
        crit_rate=critical/swings if swings else 0.0,
        miss_rate=missed/swings if swings else 0.0,
    )
