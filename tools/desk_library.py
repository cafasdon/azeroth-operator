"""Bounded, offline cross-references for the private Forever player desk."""
from collections import Counter
from tools.quest_guide import _pin
from tools.companion_routes import INSTANCE_AREAS

KINDS = {'item':'i','quest':'q','npc':'n','object':'o'}

SUB_INSTANCE_AREAS = {
    1585: 1584,
    10000: 2100,
    10001: 2017,
    10003: 1583, 10004: 1583, 10005: 1583, 10006: 1583, 10007: 1583,
    10008: 796, 10009: 796, 10010: 796,
    10011: 2057, 10012: 2057, 10013: 2057,
    10014: 209, 10015: 209, 10016: 209, 10017: 209, 10018: 209, 10019: 209,
    10020: 719, 10021: 719,
    10022: 2557, 10023: 2557, 10024: 2557, 10025: 2557, 10026: 2557, 10027: 2557,
    10029: 1581,
    10030: 721, 10031: 721, 10032: 721,
    10033: 1337,
    10040: 3428, 10041: 3428,
    10062: 3456, 10063: 3456, 10064: 3456, 10065: 3456, 10066: 3456,
}


# QuestieDB Forever src/corrections/enum/expansions.lua. Skyborne uses
# bits 32/33, so evaluate race masks before exporting the browser view.
_FACTIONS = {'Alliance': 4294967373, 'Horde': 8589934770}
_RACES = {'HUMAN':1, 'ORC':2, 'DWARF':4, 'NIGHTELF':8, 'NIGHT_ELF':8, 'SCOURGE':16,
          'UNDEAD':16, 'TAUREN':32, 'GNOME':64, 'TROLL':128, 'GOBLIN':256,
          'SKYBORNE_ALLIANCE':4294967296, 'HIGHORDERSKYBORNE':4294967296, 'HIGH_ORDER_SKYBORNE':4294967296,
          'SKYBORNE_HORDE':8589934592, 'WINDSHAPERSKYBORNE':8589934592, 'WINDSHAPER_SKYBORNE':8589934592}
_CLASSES = {'WARRIOR':1, 'PALADIN':2, 'HUNTER':4, 'ROGUE':8, 'PRIEST':16,
            'SHAMAN':64, 'MAGE':128, 'WARLOCK':256, 'DRUID':1024}


def check_requirements(fields):
    # Empty reputation records can still require Exalted (Forever quest 9240).
    if 'requiredMinRep' in fields or 'requiredMaxRep' in fields:
        return True
    return any(fields.get(k) for k in ('requiredSkill','requiredRanks','exclusiveTo',
        'disabledByQuest','inGroupWith','availableUntilCompleted',
        'requiredSpell','requiredMaxLevel','requiredSpecialization',
        'parentQuest','availableStartingWith'))


def _instance_candidate(fields, stats):
    level = fields.get('requiredLevel')
    races = fields.get('requiredRaces')
    classes = fields.get('requiredClasses', 0)
    if not all(type(n) is int and n >= 0 for n in (level, races, classes, stats.get('level'))):
        return False
    if level > stats['level'] or classes and not classes & _CLASSES.get(stats.get('class'), 0):
        return False
    faction_name = stats.get('faction')
    faction = _FACTIONS.get(faction_name, 0)
    race_name = str(stats.get('race', '')).strip().upper().replace(' ', '_')
    if race_name == 'SKYBORNE':
        race = {'Alliance': 4294967296, 'Horde': 8589934592}.get(faction_name, 0)
    else:
        race = _RACES.get(race_name, 0)
    faction_races = faction | (256 if faction_name == 'Horde' else 0)
    return not races or bool(faction and (races & faction == faction or races & faction_races & race))


def achievements(sections):
    observed=sections.get('tracked_achievements')
    entries=[]
    for key, row in (observed or {}).get('entries',{}).items():
        criteria=row.get('criteria',{})
        todo=[]
        for index in sorted(criteria,key=int):
            c=criteria[index]
            if not c['completed']:
                have,need=c.get('quantity'),c.get('required')
                if have is None or need is None or not 0<=have<need:
                    have=need=None
                todo.append(dict(index=int(index),id=c.get('criterion_id'),have=have,need=need))
        entries.append(dict(id=int(key),name=row['name'],points=row['points'],
                            account=row['account_wide'],earned=row['earned_by_character'],
                            complete=row['completed'],total=len(criteria),todo=todo))
    entries.sort(key=lambda a:(a['complete'],len(a['todo']) or 129,a['name']))
    return dict(available=observed is not None,entries=entries,
                points=sections.get('achievements',{}).get('total_points'))


def attach_history(library, completed, active_quests=None):
    """Positive quest IDs only. A matching active log entry takes precedence."""
    records=library['records']
    active={int(k[1:]) for k,q in records.items() if k.startswith('q') and k[1:].isdigit() and q.get('state')}
    if active_quests:
        active.update(active_quests)
    completed_set={n for n in completed if n not in active}
    done=set()
    for identity in completed_set:
        key='q'+str(identity)
        q=records.get(key)
        if q and not q.get('state') and not q.get('titleMismatch'):
            done.add(key)
            q['completed']=True
    library['completedCount']=len(done)
    for key,q in records.items():
        if not key.startswith('q') or key in done:
            continue
        if not q.get('state'):
            blocker=next((n for n in q.get('conflicts',[]) if n in completed_set),None)
            if blocker:
                q['completedConflict']=blocker
        if q.get('incompleteEarlier'):
            continue
        links=q.get('links',{})
        group=links.get('Earlier quests - group',[])
        options=links.get('Earlier quests - alternatives',[])
        if done.intersection(group) or done.intersection(options):
            q['pendingEarlier']=dict(group=[k for k in group if k not in done],
                                     options=[] if done.intersection(options) else options)


def attach_criteria(library, labels):
    """Require the same achievement, criterion index and ID as the decoded save."""
    if type(labels) is not dict or len(labels)>128:
        return
    for entry in library['achievements']['entries']:
        for criterion in entry['todo']:
            row=labels.get(f"{entry['id']}:{criterion['index']}")
            if (type(row) is not dict or type(row.get('id')) is not int
                    or row['id']!=criterion.get('id')):
                continue
            name=row.get('name')
            if not isinstance(name,str) or not name.strip() or not name.isprintable() or '|' in name or len(name)>256:
                continue
            criterion['name']=name
            kind,asset=row.get('kind'),row.get('asset')
            if type(kind) is not int or type(asset) is not int or not 0<asset<2**32:
                continue
            prefix={0:'n',27:'q',36:'i',42:'i'}.get(kind)
            if not prefix:
                continue
            key=prefix+str(asset)
            record=library['records'].get(key)
            if record and not record.get('titleMismatch') and record['name'].strip().casefold()==name.strip().casefold():
                criterion.update(key=key,kind=kind)


def build(snapshot,world,areas,continents=None):
    sections=snapshot['sections']
    results={}
    position=sections.get('player_map_position') or {}
    report=dict(records=results,achievements=achievements(sections),
                bags='bags' in sections,here=position.get('map_id'))
    report['continents']=continents or {}
    if report['here'] and all(type(position.get(k)) in (int,float) and 0<=position[k]<=1 for k in ('x','y')):
        report['origin']=[100*position['x'],100*position['y']]
    stock=Counter()
    prices={}
    for slots in sections.get('bags',{}).values():
        for row in slots.values():
            item=row['item_id']
            stock[item]+=row['count']
            prices.setdefault(item,set()).add(row.get('sell_price_copper'))
    for kind in ('character_bank','account_bank'):
        for slots in sections.get(kind,{}).values():
            for row in slots.values():
                item=row['item_id']
                results.setdefault('i'+str(item),dict(name='Item #'+str(item)))
    for item,count in stock.items():
        results['i'+str(item)]=dict(name='Item #'+str(item),count=count)
    if not world:
        report['inventoryOnly']=True
        return report
    faction=sections.get('stats',{}).get('faction')
    opposite={'Alliance':'H','Horde':'A'}.get(faction)
    for (kind,identity),(record,_,normal) in world.records.items():
        key=KINDS[kind]+str(identity)
        fields=record['fields']
        entry=results[key]=dict(name=fields['name'])
        if kind in ('npc','object'):
            atlas={}
            point=_pin(fields,areas,report['here'],'Guide',continents,atlas=atlas) if areas else None
            if kind=='npc':
                contact=fields.get('friendlyToFaction')
                if isinstance(contact,dict) or contact in ('A','H') and (not opposite or contact==opposite):
                    entry['skipContact']=True
                rank=fields.get('rank')
                min_lvl=fields.get('minLevel')
                if type(rank) is int and rank in (2,4):
                    entry['rare']=2 if rank==2 else 1
                    if type(min_lvl) is int and min_lvl>0:
                        entry['minLevel']=min_lvl
                        max_lvl=fields.get('maxLevel')
                        if type(max_lvl) is int and max_lvl>min_lvl:
                            entry['maxLevel']=max_lvl
            zone=fields.get('zoneID')
            if type(zone) is int:
                parent=SUB_INSTANCE_AREAS.get(zone,zone)
                if parent in INSTANCE_AREAS and any(
                        str(k).isdigit() and SUB_INSTANCE_AREAS.get(int(k),int(k))==parent
                        for k in (fields.get('spawns') or {})):
                    entry['instance']=parent
            if point:
                entry['spot']=[point[k] for k in ('zone','ui_map_id','x_percent','y_percent','command')]
                if len(atlas)>1 or len(atlas[point['ui_map_id']][1])>1:
                    entry['locations']=[[zone,mid,list(points)] for mid,(zone,points) in atlas.items()]
            if kind=='npc' and (point or entry.get('instance')):
                friendly=fields.get('friendlyToFaction')
                if friendly and (not opposite or friendly!=opposite):
                    entry['skipLoot']=True
                if (friendly in ('A','H') and not opposite) or isinstance(friendly,dict):
                    entry['skipVendor']=True
                min_lvl=fields.get('minLevel')
                if type(min_lvl) is int and min_lvl>0:
                    entry['minLevel']=min_lvl
        if kind in ('item','quest') and fields.get('requiredLevel',0)>0:
            entry['level']=fields['requiredLevel']
        if kind=='item':
            item_class=fields.get('class')
            if type(item_class) is int and 0<=item_class<=20:
                entry['cls']=item_class
            if stock[identity]:
                entry['count']=stock[identity]
                if len(prices[identity])==1 and None not in prices[identity]:
                    entry['price']=next(iter(prices[identity]))
        if kind=='quest':
            if fields.get('objectivesText'):
                entry['text']=' '.join(fields['objectivesText'].values())
            earlier=[qid for field in ('preQuestSingle','preQuestGroup')
                     for qid in (fields.get(field) or {}).values()]
            if any(type(qid) is not int or qid<=0 or qid==identity or ('quest',qid) not in world.records
                   for qid in earlier):
                entry['incompleteEarlier']=True
            saved=sections.get('quests',{}).get(str(identity))
            if saved and normal and normal==' '.join(saved.get('title','').casefold().split()):
                entry['state']='Failed' if saved.get('failed') else (
                    'Ready' if saved.get('ready_for_turn_in') else 'In log')
                if entry['state']=='Ready':
                    report.setdefault('readyQuests',[]).append(key)
            elif saved is not None:
                entry['titleMismatch']=True
            conflicts=[fields.get('availableUntilCompleted'),fields.get('disabledByQuest'),
                       *(fields.get('exclusiveTo') or {}).values()]
            conflicts=[n for n in conflicts if type(n) is int and n>0 and n!=identity]
            if conflicts:
                entry['conflicts']=conflicts
            area=fields.get('zoneOrSort')
            if type(area) is int:
                if area==1417:
                    area=1477
                if area in INSTANCE_AREAS and not entry.get('titleMismatch'):
                    if entry.get('state') or _instance_candidate(fields, sections.get('stats',{})):
                        report.setdefault('instanceQuests',{}).setdefault(str(area),[]).append(key)
                        if fields.get('breadcrumbForQuestId'):
                            entry['introduction']=True
            if check_requirements(fields):
                entry['checkRequirements']=True

    for (kind,identity),(record,_,_) in world.records.items():
        if kind not in ('item','quest'):
            continue
        key=KINDS[kind]+str(identity)
        fields=record['fields']

        def connect(label,prefix,ids,reverse=None):
            seen=set()
            for target in ids:
                if type(target) is not int or target<=0 or target in seen:
                    continue
                seen.add(target)
                dest=prefix+str(target)
                if dest not in results or dest==key:
                    continue
                if label=='Buy from' and opposite:
                    vendor=world.records['npc',target][0]['fields']
                    if vendor.get('friendlyToFaction')==opposite:
                        continue
                results[key].setdefault('links',{}).setdefault(label,[]).append(dest)
                if reverse:
                    results[dest].setdefault('links',{}).setdefault(reverse,[]).append(key)

        def values(name):
            return (fields.get(name) or {}).values()

        if kind=='item':
            connect('Starts quest','q',[fields.get('startQuest')])
            connect('Related quests','q',values('relatedQuests'))
            connect('Quest reward','q',values('questRewards'),'Possible rewards')
            connect('Buy from','n',values('vendors'),'Sells')
            connect('Loot from','n',values('npcDrops'),'Possible drops')
            connect('Gather from','o',values('objectDrops'),'Possible contents')
            connect('Open','i',values('itemDrops'),'Possible contents')
        else:
            connect('Earlier quests - alternatives','q',values('preQuestSingle'))
            connect('Earlier quests - group','q',values('preQuestGroup'))
            for label,field,reverse in [('Start at','startedBy','Starts'),('Return to','finishedBy','Ends')]:
                for code,prefix in [('1','n'),('2','o'),('3','i')]:
                    connect(label,prefix,(fields.get(field,{}).get(code) or {}).values(),reverse)
            for code,prefix in [('1','n'),('2','o'),('3','i')]:
                group=(fields.get('objectives',{}).get(code) or {}).values()
                connect('Objectives',prefix,(r.get('1') for r in group),'Quest objective for')
            for group in (fields.get('objectives',{}).get('5') or {}).values():
                connect('Alternative NPCs','n',(group.get('1') or {}).values(),'Quest objective for')
            connect('Quest item','i',[fields.get('sourceItemId')],'Provided for quest')
            connect('Required items','i',values('requiredSourceItems'),'Required for quest')
            connect('Next in chain','q',[fields.get('nextQuestInChain')])
    return report
