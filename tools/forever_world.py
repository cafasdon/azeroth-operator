"""Sync pinned public QuestieDB sources, build an offline cache and serve exact Forever world records."""
import argparse
from collections import Counter
from contextlib import contextmanager
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
from typing import Annotated, Literal

from tools.sync_exports import exclusive, ordinary
from tools.reference_sync import MARKER, ReferenceCache

ROOT = Path(__file__).resolve().parents[1]
PIN = json.loads((ROOT/'clients/forever/world.lock.json').read_text())
MAX_BYTES = 64 * 1024 * 1024
MAX_RESPONSE = 256 * 1024
Kind = Literal['quest', 'npc', 'object', 'item']
KINDS = ('quest', 'npc', 'object', 'item')
SOURCE_PATTERNS = ('/src/', '/generator/', '/data/Forever/', '/tools/export/',
                   '/tools/lua-binary/lua.exe', '/LICENSE.md', '/gpl-3.0.md', '/PROVENANCE.md')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def bounded_read(path, limit):
    path = ordinary(Path(path).absolute())
    if not path.is_file():
        raise ValueError('World input must be an ordinary file')
    with path.open('rb') as handle:
        data = handle.read(limit + 1)
    if len(data) > limit:
        raise ValueError('World input exceeds byte limit')
    return data


def _reject_non_finite(token):
    raise ValueError(f'Non-finite JSON constant: {token}')


def _fsync_dir(directory):
    if os.name == 'nt':
        return
    flags = os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0)
    try:
        fd = os.open(directory, flags)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def _validate_target_path(raw_path, label):
    raw_str = os.fspath(raw_path)
    if raw_str.startswith(('\\\\', '//', '\\/', '/\\')):
        raise ValueError(f'{label} must not be a UNC or network path')
    candidate = Path(raw_path)
    if '..' in candidate.parts:
        raise ValueError(f'{label} must not contain parent-directory traversal')
    abs_path = candidate.absolute()
    if abs_path.drive.startswith(('\\\\', '//')):
        raise ValueError(f'{label} must not be a UNC or network path')
    resolved = ordinary(abs_path)
    if ':' in resolved.name or resolved.name.endswith(('.', ' ')):
        raise ValueError(f'{label} must use an ordinary filename without trailing dots, spaces, or streams')
    name_cf = resolved.name.casefold()
    if name_cf == 'sync.lock' or name_cf.startswith('.world-build-'):
        raise ValueError(f'{label} must not target a reserved lock or staging name')
    return resolved


@contextmanager
def source_paths(source):
    """Keep a managed cache locked until all pinned source files are staged."""
    source = Path(source)
    if (source / MARKER).exists():
        with ReferenceCache(source.absolute()).snapshot(PIN) as paths:
            yield paths
    else:
        yield {name: source.joinpath(*name.split('/')) for name in PIN['source_files']}


def verify_source(source, destination=None):
    total = 0
    with source_paths(source) as paths:
        for name, expected in PIN['source_files'].items():
            # These are trusted repository lock entries, never caller-supplied paths.
            parts = name.split('/')
            if any(part in ('', '.', '..') or ':' in part or '\\' in part for part in parts):
                raise ValueError('Invalid world source pin')
            data = bounded_read(paths[name], MAX_BYTES - total)
            total += len(data)
            if digest(data) != expected:
                raise ValueError('World source checksum mismatch')
            if destination is not None:
                staged = destination.joinpath(*parts)
                staged.parent.mkdir(parents=True, exist_ok=True)
                staged.write_bytes(data)
    return total


def sync_source(destination):
    """Explicit network action; never invoked by build, get, search or serve."""
    destination = ordinary(destination.absolute())
    if destination.exists():
        return {'status': 'unchanged', 'source_bytes': verify_source(destination), **provenance()}
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.world-source-', dir=destination.parent) as folder:
        stage = Path(folder)
        checkout = stage/'checkout'
        env = {**os.environ, 'GIT_TERMINAL_PROMPT': '0', 'GIT_CONFIG_NOSYSTEM': '1',
               'GIT_CONFIG_GLOBAL': os.devnull}
        # Do not inherit caller Git directory overrides or command-line config.
        env = {key: value for key, value in env.items() if not key.startswith('GIT_') or key in
               ('GIT_TERMINAL_PROMPT', 'GIT_CONFIG_NOSYSTEM', 'GIT_CONFIG_GLOBAL')}
        def git(*args):
            subprocess.run(['git', '-c', 'credential.helper=', '-c', 'core.hooksPath=.git/no-hooks', *args],
                cwd=stage, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, timeout=60, check=True)
        git('init', str(checkout))
        git('-C', str(checkout), 'config', 'core.autocrlf', 'false')
        git('-C', str(checkout), 'remote', 'add', 'origin', f"https://github.com/{PIN['provider']}.git")
        git('-C', str(checkout), 'sparse-checkout', 'set', '--no-cone', *SOURCE_PATTERNS)
        git('-C', str(checkout), '-c', 'protocol.version=2', 'fetch', '--depth=1', '--filter=blob:none',
            'origin', PIN['revision'])
        git('-C', str(checkout), 'checkout', '--detach', PIN['revision'])
        verified = stage/'verified'
        total = verify_source(checkout, verified)
        # On the supported Windows host rename refuses an existing destination.
        if destination.exists():
            raise ValueError('World source destination changed')
        verified.rename(destination)
    return {'status': 'synced', 'source_bytes': total, **provenance()}


def provenance():
    return {'provider': PIN['provider'], 'source_revision': PIN['revision'],
            'cache_sha256': PIN['cache_sha256'], 'scope': 'pinned_public_forever_generation',
            'dynamic_character_corrections_applied': False, 'localization_applied': False,
            'complete_world_data_verified': False, 'native_availability_verified': False,
            'game_execution': False, 'live': False}


def check_cache(path):
    data = bounded_read(path, MAX_BYTES)
    if digest(data) != PIN['cache_sha256']:
        raise ValueError('World cache checksum mismatch')
    return data


def cache_meta_path(cache):
    cache = Path(cache)
    return cache.with_name(cache.name + '.meta.json')


def validate_world_cache(path, *, require_all_kinds=False):
    """Validate checksum, JSONL parse, header and non-empty record coverage."""
    world = World(path)
    counts = Counter(kind for kind, _ in world.records)
    if not world.records:
        raise ValueError('Empty world cache coverage')
    if require_all_kinds and any(counts.get(kind, 0) <= 0 for kind in KINDS):
        raise ValueError('World cache missing required entity kinds')
    return world


def _cache_meta_bytes(world, size_bytes):
    payload = {
        'schema_version': 1,
        'provider': PIN['provider'],
        'revision': PIN['revision'],
        'cache_sha256': PIN['cache_sha256'],
        'generation': dict(world.header),
        'counts': dict(PIN['counts']),
        'record_count': len(world.records),
        'bytes': size_bytes,
    }
    return (json.dumps(payload, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode('ascii')


def _require_regular_if_exists(path, label):
    ordinary(path)
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    if (stat.S_ISLNK(info.st_mode)
            or getattr(info, 'st_file_attributes', 0) & 0x400
            or not stat.S_ISREG(info.st_mode)):
        raise ValueError(f'{label} must be an ordinary regular file')
    return True


def _export_staged(source, stage):
    verify_source(source, stage)
    allow = stage / 'allowed.txt'
    allow.write_text('\n'.join(sorted(PIN['source_files'])) + '\n', encoding='ascii')
    output = stage / 'world.jsonl'
    # No inherited LUA_INIT, PATH, user credentials or provider installation paths.
    env = {key: os.environ[key] for key in ('SystemRoot',) if key in os.environ}
    with output.open('wb') as handle:
        subprocess.run(
            [str(stage / 'tools/lua-binary/lua.exe'),
             str(ROOT / 'tools/export_forever_world.lua'), str(allow)],
            cwd=stage, env=env, stdin=subprocess.DEVNULL, stdout=handle,
            stderr=subprocess.DEVNULL, timeout=45, check=True,
        )
        handle.flush()
        os.fsync(handle.fileno())
    return output


def rebuild(source, cache, *, force=True, write_meta=True, meta_path=None, require_all_kinds=True):
    """Atomically rebuild and replace the pinned world cache and checksum metadata under lock."""
    cache = _validate_target_path(cache, 'World cache destination')
    meta = None
    if write_meta:
        meta = _validate_target_path(
            meta_path if meta_path is not None else cache_meta_path(cache),
            'World cache metadata destination',
        )
        if meta == cache or meta.parent != cache.parent:
            raise ValueError('World cache metadata must be a distinct sibling file')
    cache.parent.mkdir(parents=True, exist_ok=True)
    with exclusive(cache.parent):
        existed = _require_regular_if_exists(cache, 'World cache destination')
        if write_meta:
            _require_regular_if_exists(meta, 'World cache metadata destination')
        if existed and not force:
            validated = validate_world_cache(cache, require_all_kinds=require_all_kinds)
            expected_meta = _cache_meta_bytes(validated, validated.size_bytes)
            meta_matches = not write_meta
            if write_meta:
                try:
                    meta_matches = bounded_read(meta, 65536) == expected_meta
                except (OSError, ValueError):
                    meta_matches = False
            if meta_matches:
                return {'status': 'unchanged', **provenance()}
        staged_world = None
        staged_meta = None
        prev_cache = None
        with tempfile.TemporaryDirectory(prefix='.world-build-', dir=cache.parent) as folder:
            stage = Path(folder)
            try:
                staged_world = _export_staged(source, stage)
                validated = validate_world_cache(staged_world, require_all_kinds=require_all_kinds)
                if write_meta:
                    staged_meta = stage / 'world.jsonl.meta.json'
                    meta_bytes = _cache_meta_bytes(validated, validated.size_bytes)
                    with staged_meta.open('wb') as meta_handle:
                        meta_handle.write(meta_bytes)
                        meta_handle.flush()
                        os.fsync(meta_handle.fileno())
                existed = _require_regular_if_exists(cache, 'World cache destination')
                if write_meta:
                    _require_regular_if_exists(meta, 'World cache metadata destination')
                    if existed:
                        prev_cache = stage / 'prev.jsonl'
                        os.link(cache, prev_cache)
                os.replace(staged_world, cache)
                staged_world = None
                if write_meta:
                    try:
                        os.replace(staged_meta, meta)
                        staged_meta = None
                    except OSError:
                        if prev_cache is not None and prev_cache.exists():
                            os.replace(prev_cache, cache)
                            prev_cache = None
                        elif not existed:
                            cache.unlink(missing_ok=True)
                        raise
                _fsync_dir(cache.parent)
            finally:
                if staged_world is not None:
                    staged_world.unlink(missing_ok=True)
                if staged_meta is not None:
                    staged_meta.unlink(missing_ok=True)
                if prev_cache is not None:
                    prev_cache.unlink(missing_ok=True)
    return {'status': 'rebuilt' if existed else 'built', **provenance()}


def build(source, cache, *, force=False, write_meta=None):
    """Build cache if absent (single-writer, non-overwriting); delegate force/meta builds to locked rebuild()."""
    if force or write_meta:
        return rebuild(source, cache, force=force, write_meta=True if write_meta is None else write_meta)
    cache = _validate_target_path(cache, 'World cache destination')
    if _require_regular_if_exists(cache, 'World cache destination'):
        check_cache(cache)
        return {'status': 'unchanged', **provenance()}
    cache.parent.mkdir(parents=True, exist_ok=True)
    staged_world = None
    with tempfile.TemporaryDirectory(prefix='.world-build-', dir=cache.parent) as folder:
        stage = Path(folder)
        try:
            staged_world = _export_staged(source, stage)
            validate_world_cache(staged_world, require_all_kinds=False)
            # Same-volume atomic publication without overwrite, even if a caller races us.
            os.link(staged_world, cache)
            _fsync_dir(cache.parent)
        finally:
            if staged_world is not None:
                staged_world.unlink(missing_ok=True)
    return {'status': 'built', **provenance()}


def encoded(value):
    data = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)
    if len(data.encode()) > MAX_RESPONSE:
        raise ValueError('World response exceeds byte limit')
    return data


class World:
    def __init__(self, cache):
        raw = check_cache(cache)
        self.size_bytes = len(raw)
        lines = raw.splitlines()
        if len(lines) < 2:
            raise ValueError('Invalid pinned world coverage')
        self.header = json.loads(lines[0], parse_constant=_reject_non_finite)
        self.records = {}
        counts = Counter()
        for line in lines[1:]:
            row = json.loads(line, parse_constant=_reject_non_finite)
            if not isinstance(row, dict) or not isinstance(row.get('fields'), dict):
                raise ValueError('Invalid pinned world record')
            kind, identity, name = row.get('kind'), row.get('id'), row['fields'].get('name')
            key = (kind, identity)
            if (kind not in KINDS or type(identity) is not int or not 1 <= identity <= 2**32-1
                    or type(name) is not str or key in self.records):
                raise ValueError('Invalid pinned world record')
            self.records[key] = (row, digest(line), ' '.join(name.casefold().split()))
            counts[kind] += 1
        if dict(counts) != PIN['counts'] or self.header != PIN['generation']:
            raise ValueError('Invalid pinned world coverage')

    def metadata(self):
        return {**provenance(), 'generation': dict(self.header), 'record_counts': dict(PIN['counts'])}

    def summary(self, key):
        row, sha, _ = self.records[key]
        return {'kind': key[0], 'id': key[1], 'record_key': f'questiedb:{key[0]}:{key[1]}',
                'name': row['fields']['name'], 'record_sha256': sha}

    def get(self, kind, entity_id, *, include_quest_links=False, include_item_sources=False,
            item_source_offset=0):
        if kind not in KINDS or type(entity_id) is not int or not 1 <= entity_id <= 2**32-1:
            raise ValueError('Invalid world record key')
        key = (kind, entity_id)
        row = None if key not in self.records else {
            **self.summary(key), 'fields': deepcopy(self.records[key][0]['fields'])}
        result = {**self.metadata(), 'found': row is not None, 'record': row}
        if include_quest_links:
            fields = None if row is None else row['fields']
            result['quest_links'] = None if fields is None else self.quest_links(
                fields, kind=kind)
            if kind == 'quest':
                result['quest_contacts'] = None if fields is None else self.quest_contacts(fields)
                result['quest_objective_targets'] = None if fields is None else self.quest_objective_targets(fields)
        if (type(item_source_offset) is not int or not 0 <= item_source_offset <= 2**32-1
                or item_source_offset and not include_item_sources):
            raise ValueError('Invalid item source offset')
        if include_item_sources:
            if kind == 'item':
                result['item_sources'] = None if row is None else self.item_sources(row['fields'], item_source_offset)
            result['sourced_items'] = None if row is None else self.sourced_items(kind, entity_id, item_source_offset)
        encoded(result)
        return result

    def sourced_items(self, kind, entity_id, offset):
        fields = {
            'npc': ('npcDrops', 'vendors'),
            'object': ('objectDrops',),
            'quest': ('questRewards',),
            'item': ('itemDrops',),
        }[kind]
        matches = {field: [] for field in fields}
        for key, (row, _, _) in self.records.items():
            if key[0] != 'item':
                continue
            for field in fields:
                entries = row['fields'].get(field)
                if isinstance(entries, dict) and any(
                    type(value) is int and value == entity_id for value in entries.values()
                ):
                    matches[field].append(key)
        return {
            field: {'count': len(keys), 'offset': offset, 'has_more': offset + 32 < len(keys),
                    'items': [self.summary(key) for key in sorted(keys)[offset:offset+32]]}
            for field, keys in matches.items()
        }

    def item_sources(self, fields, offset):
        sources = {}
        for field, kind in (
            ('npcDrops', 'npc'), ('objectDrops', 'object'), ('itemDrops', 'item'),
            ('questRewards', 'quest'), ('vendors', 'npc'),
        ):
            entries = fields.get(field)
            if not isinstance(entries, dict):
                continue
            references = {}
            page = sorted(entries.items(), key=lambda entry: int(entry[0]))[offset:offset+32]
            for position, identity in page:
                if type(identity) is not int or not 1 <= identity <= 2**32-1:
                    references[position] = {'status': 'unsupported_reference'}
                    continue
                key = (kind, identity)
                references[position] = {
                    'entity_id': identity,
                    'record': self.summary(key) if key in self.records else None,
                }
            sources[field] = {'kind': kind, 'references': references, 'count': len(entries),
                              'offset': offset, 'has_more': offset+32 < len(entries)}
        return sources

    def quest_objective_targets(self, fields):
        objectives = fields.get('objectives', {})
        targets = {}
        groups = [(position, kind, objectives.get(position), True)
                  for position, kind in (('1', 'npc'), ('2', 'object'), ('3', 'item'))]
        if 'sourceItemId' in fields:
            groups.append(('sourceItemId', 'item', {'1': fields['sourceItemId']}, False))
        groups.append(('requiredSourceItems', 'item', fields.get('requiredSourceItems'), False))
        for position, kind, group, tuple_entries in groups:
            if not isinstance(group, dict):
                continue
            references = {}
            for slot, objective in group.items():
                identity = objective
                if tuple_entries:
                    identity = objective.get('1') if isinstance(objective, dict) else None
                if type(identity) is not int or not 1 <= identity <= 2**32-1:
                    references[slot] = {'status': 'unsupported_reference'}
                    continue
                key = (kind, identity)
                references[slot] = {
                    'entity_id': identity,
                    'record': self.summary(key) if key in self.records else None,
                }
            targets[position] = {'kind': kind, 'references': references}
        return targets

    def quest_links(self, fields, *, kind='quest'):
        links = {}
        scalar_fields = {
            'item': ('startQuest',),
            'quest': ('nextQuestInChain', 'parentQuest', 'breadcrumbForQuestId',
                      'availableUntilCompleted', 'availableStartingWith', 'disabledByQuest'),
        }.get(kind, ())
        if kind == 'item':
            relationship_fields = ('startQuest', 'relatedQuests')
        elif kind == 'quest':
            relationship_fields = ('preQuestGroup', 'preQuestSingle', 'childQuests',
                                   'inGroupWith', 'exclusiveTo', 'breadcrumbs') + scalar_fields
        else:
            relationship_fields = ('questStarts', 'questEnds')
        for field in relationship_fields:
            entries = fields.get(field)
            if field in scalar_fields and field in fields:
                entries = {'1': entries}
            if not isinstance(entries, dict):
                continue
            links[field] = {}
            for position, identity in entries.items():
                if type(identity) is not int or not 1 <= identity <= 2**32-1:
                    links[field][position] = {'status': 'unsupported_reference'}
                    continue
                key = ('quest', identity)
                links[field][position] = {
                    'quest_id': identity,
                    'record': self.summary(key) if key in self.records else None,
                }
        return links

    def quest_contacts(self, fields):
        contacts = {}
        kinds = {'1': 'npc', '2': 'object', '3': 'item'}
        for field in ('startedBy', 'finishedBy'):
            groups = fields.get(field)
            if not isinstance(groups, dict):
                continue
            contacts[field] = {}
            for position, entries in groups.items():
                kind = kinds.get(position)
                if kind is None or not isinstance(entries, dict):
                    contacts[field][position] = {'status': 'unsupported_reference'}
                    continue
                references = {}
                for slot, identity in entries.items():
                    if type(identity) is not int or not 1 <= identity <= 2**32-1:
                        references[slot] = {'status': 'unsupported_reference'}
                        continue
                    key = (kind, identity)
                    references[slot] = {
                        'entity_id': identity,
                        'record': self.summary(key) if key in self.records else None,
                    }
                contacts[field][position] = {'kind': kind, 'references': references}
        return contacts

    def walk_quest_links(self, quest_id, depth=3, node_budget=64, edge_budget=128):
        """Traverse recorded outgoing relationships with no prerequisite evaluation or quest route."""
        for value, maximum in ((quest_id, 2**32-1), (depth, 8),
                               (node_budget, 128), (edge_budget, 256)):
            if type(value) is not int or not 1 <= value <= maximum:
                raise ValueError('Invalid quest link walk bound or quest ID')
        nodes, edges, frontier = {}, [], []

        def add_node(identity, hops):
            key = ('quest', identity)
            found = key in self.records
            node = {**(self.summary(key) if found else {
                'kind': 'quest', 'id': identity, 'record_key': f'questiedb:quest:{identity}',
                'name': None, 'record_sha256': None}), 'depth': hops, 'found': found,
                'status': 'pending' if found else 'missing', 'recorded_link_count': 0,
                'expanded_link_count': 0, 'omitted_link_count': 0}
            nodes[identity] = node
            return node

        add_node(quest_id, 0)
        queue = [quest_id]
        unsupported = 0
        for identity in queue:
            node = nodes[identity]
            if not node['found']:
                continue
            fields = self.records[('quest', identity)][0]['fields']
            links = self.quest_links(fields)
            # A malformed relationship group is a data gap, not an empty group.
            for field in ('preQuestGroup', 'preQuestSingle', 'childQuests',
                          'inGroupWith', 'exclusiveTo', 'breadcrumbs'):
                if field in fields and not isinstance(fields[field], dict):
                    links[field] = {None: {'status': 'unsupported_reference'}}
            omitted = Counter()
            for field in sorted(links):
                for position in sorted(links[field], key=lambda value: '' if value is None else value):
                    reference = links[field][position]
                    target = reference.get('quest_id')
                    node['recorded_link_count'] += 1
                    reason = ('depth_limit' if node['depth'] == depth else
                              'edge_budget' if len(edges) == edge_budget else
                              'node_budget' if target is not None and target not in nodes
                              and len(nodes) == node_budget else None)
                    if reason:
                        omitted[reason] += 1
                        continue
                    if target is not None and target not in nodes:
                        add_node(target, node['depth'] + 1)
                        queue.append(target)
                    status = ('unsupported' if target is None else
                              'found' if nodes[target]['found'] else 'missing')
                    unsupported += status == 'unsupported'
                    edges.append({'source_quest_id': identity, 'target_quest_id': target,
                                  'field': field, 'position': position, 'status': status})
                    node['expanded_link_count'] += 1
            node['omitted_link_count'] = sum(omitted.values())
            node['status'] = ('stopped' if omitted else 'expanded' if node['recorded_link_count']
                              else 'no_recorded_links')
            frontier.extend({'quest_id': identity, 'depth': node['depth'], 'reason': reason,
                             'omitted_link_count': count} for reason, count in sorted(omitted.items()))
        missing = sum(not node['found'] for node in nodes.values())
        result = {**self.metadata(), 'quest_id': quest_id, 'found': nodes[quest_id]['found'],
                  'status': 'walked' if nodes[quest_id]['found'] else 'root_not_found',
                  'depth': depth, 'node_budget': node_budget, 'edge_budget': edge_budget,
                  'nodes': list(nodes.values()), 'edges': edges, 'frontier': frontier,
                  'node_count': len(nodes), 'edge_count': len(edges),
                  'missing_node_count': missing, 'unsupported_reference_count': unsupported,
                  'omitted_link_count': sum(node['omitted_link_count'] for node in nodes.values()),
                  'stored_graph_complete': not (missing or unsupported or frontier),
                  'graph_coverage_scope': 'reachable_recorded_outgoing_quest_links',
                  'character_state_checked': False, 'quest_eligibility_verified': False,
                  'route_generated': False}
        encoded(result)
        return result

    def search(self, query, kind=None, limit=10, offset=0, *, spawn_area_id=None,
               quest_zone_or_sort=None, max_required_level=None, min_item_level=None,
               item_class=None, item_subclass=None):
        item_filter = any(value is not None for value in (min_item_level, item_class, item_subclass))
        if item_subclass is not None and item_class is None:
            raise ValueError('Item subclass requires an item class')
        for value in (item_class, item_subclass):
            if value is not None and (type(value) is not int or not 0 <= value <= 255):
                raise ValueError('Invalid item class filter')
        if min_item_level is not None and (type(min_item_level) is not int or not 1 <= min_item_level <= 65535):
            raise ValueError('Invalid minimum item level filter')
        if item_filter:
            if (kind not in (None, 'item') or spawn_area_id is not None
                    or quest_zone_or_sort is not None or max_required_level is not None):
                raise ValueError('Incompatible item filters')
            kind = 'item'
        if max_required_level is not None:
            if (type(max_required_level) is not int or not 1 <= max_required_level <= 255
                    or kind not in (None, 'quest') or spawn_area_id is not None):
                raise ValueError('Invalid quest required level filter')
            kind = 'quest'
        if quest_zone_or_sort is not None:
            if (type(quest_zone_or_sort) is not int or not -32768 <= quest_zone_or_sort <= 32767
                    or quest_zone_or_sort == 0 or kind not in (None, 'quest') or spawn_area_id is not None):
                raise ValueError('Invalid quest zone or sort filter')
            kind = 'quest'
        if (spawn_area_id is not None and
                (type(spawn_area_id) is not int or not 1 <= spawn_area_id <= 2**32-1
                 or kind not in (None, 'npc', 'object'))):
            raise ValueError('Invalid spawn area filter')
        if (type(query) is not str or len(query.encode()) > 128
                or not query.strip() and spawn_area_id is None and quest_zone_or_sort is None
                and max_required_level is None and not item_filter
                or kind is not None and kind not in KINDS or type(limit) is not int or not 1 <= limit <= 20
                or type(offset) is not int or not 0 <= offset <= 2**32-1):
            raise ValueError('Invalid world name query')
        words = query.casefold().split()
        phrase = ' '.join(words)
        area_key = None if spawn_area_id is None else str(spawn_area_id)
        hits = []
        for key, (row, _, name) in self.records.items():
            if item_class is not None and row['fields'].get('class') != item_class:
                continue
            if item_subclass is not None and row['fields'].get('subClass') != item_subclass:
                continue
            if min_item_level is not None:
                item_level = row['fields'].get('itemLevel')
                if type(item_level) is not int or not min_item_level <= item_level <= 65535:
                    continue
            if max_required_level is not None:
                level = row['fields'].get('requiredLevel')
                if type(level) is not int or not 0 <= level <= max_required_level:
                    continue
            if quest_zone_or_sort is not None and row['fields'].get('zoneOrSort') != quest_zone_or_sort:
                continue
            if area_key is not None:
                spawns = row['fields'].get('spawns')
                points = spawns.get(area_key) if isinstance(spawns, dict) else None
                if key[0] not in ('npc', 'object') or not isinstance(points, dict) or not points:
                    continue
            if (kind is None or key[0] == kind) and all(word in name for word in words):
                hits.append((0 if name == phrase else 1 if name.startswith(phrase) else 2, name, key))
        hits.sort()
        result = {**self.metadata(), 'match_count': len(hits), 'offset': offset, 'limit': limit,
            'has_more': offset+limit < len(hits), 'results': [self.summary(key) for _, _, key in hits[offset:offset+limit]]}
        if spawn_area_id is not None:
            result['spawn_area_id'] = spawn_area_id
        if quest_zone_or_sort is not None:
            result['quest_zone_or_sort'] = quest_zone_or_sort
        if max_required_level is not None:
            result['max_required_level'] = max_required_level
        if min_item_level is not None:
            result['min_item_level'] = min_item_level
        if item_class is not None:
            result['item_class'] = item_class
        if item_subclass is not None:
            result['item_subclass'] = item_subclass
        encoded(result)
        return result


def serve(world):
    from mcp.server.fastmcp import FastMCP
    from mcp.types import ToolAnnotations
    from pydantic import Field, StrictBool, StrictInt
    server = FastMCP('Azeroth Forever World References')
    readonly = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)

    @server.tool(annotations=readonly)
    def walk_forever_quest_links(quest_id: Annotated[StrictInt, Field(ge=1, le=4294967295)],
            depth: Annotated[StrictInt, Field(ge=1, le=8)] = 3,
            node_budget: Annotated[StrictInt, Field(ge=1, le=128)] = 64,
            edge_budget: Annotated[StrictInt, Field(ge=1, le=256)] = 128) -> dict:
        """Walk bounded outgoing quest relationships in the pinned offline records.

        Fields and positions retain their source meaning, not universal prerequisites.
        Root depth is zero. Frontier counts name limits that omit recorded links.
        Completeness covers this stored reachable graph only, never the whole world.
        This does not check character eligibility, native availability or generate a route.
        """
        return world.walk_quest_links(quest_id, depth, node_budget, edge_budget)

    @server.tool(annotations=readonly)
    def get_forever_world_record(kind: Kind, entity_id: Annotated[StrictInt, Field(ge=1, le=4294967295)],
                                 include_quest_links: StrictBool = False,
                                 include_item_sources: StrictBool = False,
                                 item_source_offset: Annotated[StrictInt, Field(ge=0, le=4294967295)] = 0) -> dict:
        """Read an exact record from the pinned local QuestieDB Forever export.

        Enable include_quest_links for related quests and for quest contacts and objective targets.
        Enable include_item_sources for acquisition sources, container contents, quest rewards,
        or items from NPCs and objects. Advance item_source_offset by 32 to page those results.
        Records describe static world data. Live availability and character eligibility are unknown.
        """
        return world.get(kind, entity_id, include_quest_links=include_quest_links,
                         include_item_sources=include_item_sources, item_source_offset=item_source_offset)

    @server.tool(annotations=readonly)
    def search_forever_world_records(query: str = '', kind: Kind | None = None,
            limit: Annotated[StrictInt, Field(ge=1, le=20)] = 10,
            offset: Annotated[StrictInt, Field(ge=0, le=4294967295)] = 0,
            spawn_area_id: Annotated[StrictInt, Field(ge=1, le=4294967295)] | None = None,
            quest_zone_or_sort: Annotated[StrictInt, Field(ge=-32768, le=32767)] | None = None,
            max_required_level: Annotated[StrictInt, Field(ge=1, le=255)] | None = None,
            min_item_level: Annotated[StrictInt, Field(ge=1, le=65535)] | None = None,
            item_class: Annotated[StrictInt, Field(ge=0, le=255)] | None = None,
            item_subclass: Annotated[StrictInt, Field(ge=0, le=255)] | None = None) -> dict:
        """Search local Forever names by literal terms and optionally filter by cached spawn area ID.

        Omit the name query to list NPCs and objects with spawn entries in that area.
        Area IDs use the provider namespace. Results have stable pages and exact record keys.
        Use quest_zone_or_sort to list quests by positive area ID or negative category ID.
        Use max_required_level to filter by the recorded minimum player level.
        Use min_item_level to list items at or above their recorded item level.
        Use item_class and optional item_subclass to match recorded numeric item categories.
        """
        try:
            return world.search(query, kind, limit, offset, spawn_area_id=spawn_area_id,
                                quest_zone_or_sort=quest_zone_or_sort, max_required_level=max_required_level,
                                min_item_level=min_item_level, item_class=item_class, item_subclass=item_subclass)
        except ValueError:
            raise ValueError('Invalid or oversized world name query') from None
    server.run(transport='stdio')


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('action', choices=('sync-source','build','rebuild','get','search','quest-links','serve'))
    cli.add_argument('--source', type=Path)
    cli.add_argument('--cache', type=Path)
    cli.add_argument('--force', action='store_true', help='Atomically rebuild an existing world cache')
    cli.add_argument('--kind', choices=KINDS)
    cli.add_argument('--entity-id', type=int)
    cli.add_argument('--depth', type=int, help='Quest link hops, from 1 to 8; root depth is zero')
    cli.add_argument('--node-budget', type=int, help='Quest link node limit, from 1 to 128')
    cli.add_argument('--edge-budget', type=int, help='Quest link edge limit, from 1 to 256')
    cli.add_argument('--query')
    cli.add_argument('--spawn-area-id', type=int, help='Filter search by a cached NPC or object spawn area ID')
    cli.add_argument('--quest-zone-or-sort', type=int, help='Filter quests by area ID or negative category ID')
    cli.add_argument('--max-required-level', type=int, help='Filter quests by their recorded minimum player level')
    cli.add_argument('--min-item-level', type=int, help='Filter items by minimum recorded item level')
    cli.add_argument('--item-class', type=int, help='Filter by recorded numeric item class')
    cli.add_argument('--item-subclass', type=int, help='Filter by recorded numeric item subclass within a class')
    cli.add_argument('--limit', type=int, default=10)
    cli.add_argument('--offset', type=int, default=0)
    cli.add_argument('--include-quest-links', action='store_true', help='Include related quests, contacts and targets in get')
    cli.add_argument('--include-item-sources', action='store_true', help='Include acquisition sources or sourced items in get')
    cli.add_argument('--item-source-offset', type=int, default=0, help='Offset for each item source group in get')
    args = cli.parse_args(argv)
    try:
        if args.action != 'quest-links' and any(value is not None for value in
                (args.depth, args.node_budget, args.edge_budget)):
            raise ValueError('Quest walk bounds require quest-links')
        if args.action != 'search' and any(value is not None for value in
                (args.spawn_area_id, args.quest_zone_or_sort, args.max_required_level,
                 args.min_item_level, args.item_class, args.item_subclass)):
            raise ValueError('Area and quest filters require search')
        if args.action != 'get' and (args.include_quest_links or args.include_item_sources or args.item_source_offset):
            raise ValueError('Record enrichment options require get')
        if args.action not in ('build', 'rebuild') and args.force:
            raise ValueError('--force requires build or rebuild')
        if args.action == 'sync-source' and args.source is not None:
            result = sync_source(args.source)
        elif args.action == 'build' and args.source is not None and args.cache is not None:
            result = rebuild(args.source, args.cache, force=True) if args.force else build(args.source, args.cache)
        elif args.action == 'rebuild' and args.source is not None and args.cache is not None:
            result = rebuild(args.source, args.cache, force=True)
        elif args.action in ('get','search','quest-links','serve') and args.cache is not None:
            world = World(args.cache)
            if args.action == 'serve':
                serve(world)
                return
            if args.action == 'quest-links':
                result = world.walk_quest_links(args.entity_id,
                    3 if args.depth is None else args.depth,
                    64 if args.node_budget is None else args.node_budget,
                    128 if args.edge_budget is None else args.edge_budget)
            elif args.action == 'get':
                result = world.get(args.kind, args.entity_id, include_quest_links=args.include_quest_links,
                                   include_item_sources=args.include_item_sources,
                                   item_source_offset=args.item_source_offset)
            else:
                result = world.search(args.query if args.query is not None else '',
                                      args.kind, args.limit, args.offset, spawn_area_id=args.spawn_area_id,
                                      quest_zone_or_sort=args.quest_zone_or_sort,
                                      max_required_level=args.max_required_level, min_item_level=args.min_item_level,
                                      item_class=args.item_class, item_subclass=args.item_subclass)
        else:
            raise ValueError('Required explicit paths unavailable')
        print(encoded(result))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        cli.exit(1, 'Forever world operation stopped: invalid, unavailable or over-budget pinned inputs.\n')


if __name__ == '__main__':
    main()
