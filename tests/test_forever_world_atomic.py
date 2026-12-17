"""Atomic forever_world rebuild, structural validation and pinned referenceHealth tests."""
import asyncio
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import AsyncMock, Mock, patch

from tools import companion_routes as planner
from tools import forever_world as world
from tools import player_desk as desk
from tools.sync_exports import exclusive


ROOT = Path(__file__).resolve().parents[1]


def _synthetic_jsonl(kinds=('quest', 'npc', 'object', 'item')):
    header = {'contract': 1, 'derived_passes': 0, 'static_corrections': 0}
    lines = [json.dumps(header, sort_keys=True, separators=(',', ':'))]
    counts = {}
    for index, kind in enumerate(kinds, 1):
        row = {'fields': {'name': f'Synthetic {kind} {index}'}, 'id': index, 'kind': kind}
        lines.append(json.dumps(row, sort_keys=True, separators=(',', ':')))
        counts[kind] = 1
    payload = ('\r\n'.join(lines) + '\r\n').encode('ascii')
    pin = {
        'provider': 'Questie/QuestieDB',
        'revision': 'a' * 40,
        'source_files': {'src/config.lua': hashlib.sha256(b'return {}').hexdigest()},
        'cache_sha256': hashlib.sha256(payload).hexdigest(),
        'counts': counts,
        'generation': header,
    }
    return payload, pin


class ForeverWorldAtomicRebuildTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='forever-world-atomic-')
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.source = self.base / 'source'
        (self.source / 'src').mkdir(parents=True)
        (self.source / 'src/config.lua').write_bytes(b'return {}')
        self.payload, self.pin = _synthetic_jsonl()

    def _fake_export(self, output_bytes, *, error=None):
        def run(argv, *, stdout=None, **kwargs):
            if error is not None:
                raise error
            stdout.write(output_bytes)
            return subprocess.CompletedProcess(argv, 0)
        return run

    def test_atomic_rebuild_locks_fsyncs_validates_and_replaces_cache_and_meta(self):
        out_dir = self.base / 'cache_dir'
        out_dir.mkdir()
        cache = out_dir / 'forever-world.jsonl'
        meta = world.cache_meta_path(cache)
        cache.write_bytes(b'stale-previous-cache')
        meta.write_bytes(b'{"stale":true}\n')

        events = []
        locked = [False]
        real_fsync = world.os.fsync
        real_replace = world.os.replace

        @contextmanager
        def tracked_lock(path):
            locked[0] = True
            events.append(('lock', path))
            try:
                yield
            finally:
                locked[0] = False
                events.append(('unlock', path))

        def tracked_run(argv, *, stdout=None, **kwargs):
            self.assertTrue(locked[0])
            events.append(('export', locked[0]))
            stdout.write(self.payload)
            return subprocess.CompletedProcess(argv, 0)

        def tracked_fsync(fd):
            self.assertTrue(locked[0])
            events.append(('fsync', locked[0]))
            return real_fsync(fd)

        def tracked_replace(src, dst):
            self.assertTrue(locked[0])
            events.append(('replace', Path(dst).name))
            return real_replace(src, dst)

        with patch.object(world, 'PIN', self.pin), \
                patch.object(world, 'exclusive', side_effect=tracked_lock), \
                patch.object(world.subprocess, 'run', side_effect=tracked_run), \
                patch.object(world.os, 'fsync', side_effect=tracked_fsync), \
                patch.object(world.os, 'replace', side_effect=tracked_replace):
            result = world.rebuild(self.source, cache)

        self.assertEqual(result['status'], 'rebuilt')
        self.assertEqual(cache.read_bytes(), self.payload)
        with patch.object(world, 'PIN', self.pin):
            self.assertEqual(len(world.World(cache).records), 4)
        meta_text = meta.read_text(encoding='ascii')
        meta_obj = json.loads(meta_text)
        self.assertEqual(meta_obj['cache_sha256'], self.pin['cache_sha256'])
        self.assertEqual(meta_obj['counts'], self.pin['counts'])
        self.assertEqual(meta_obj['record_count'], 4)
        self.assertEqual(meta_obj['bytes'], len(self.payload))
        self.assertNotIn(str(self.base), meta_text)
        self.assertEqual(
            [kind for kind, _ in events],
            ['lock', 'export', 'fsync', 'fsync', 'replace', 'replace', 'unlock'],
        )
        self.assertEqual(
            [arg for kind, arg in events if kind == 'replace'],
            [cache.name, meta.name],
        )
        self.assertEqual([p.name for p in out_dir.glob('.world-build-*')], [])

        # Repeat rebuild with force=False returns unchanged without running Lua.
        with patch.object(world, 'PIN', self.pin), \
                patch.object(world.subprocess, 'run') as launch:
            repeat = world.rebuild(self.source, cache, force=False)
            launch.assert_not_called()
        self.assertEqual(repeat['status'], 'unchanged')

    def test_failed_rebuild_preserves_existing_cache_and_cleans_temp_files(self):
        out_dir = self.base / 'fail_dir'
        out_dir.mkdir()
        cache = out_dir / 'forever-world.jsonl'
        meta = world.cache_meta_path(cache)
        sentinel_cache = b'existing-live-cache-bytes'
        sentinel_meta = b'{"existing":true}\n'
        cache.write_bytes(sentinel_cache)
        meta.write_bytes(sentinel_meta)

        partial_payload, partial_pin = _synthetic_jsonl(kinds=('quest',))
        empty_pin = {**self.pin, 'cache_sha256': hashlib.sha256(b'').hexdigest()}

        cases = [
            ('lua_crash', self.pin, self._fake_export(b'', error=subprocess.CalledProcessError(1, ['lua'])),
             subprocess.CalledProcessError, None),
            ('corrupt_jsonl', self.pin, self._fake_export(b'{not-valid-json\n'), ValueError, None),
            ('empty_jsonl', empty_pin, self._fake_export(b''), ValueError, None),
            ('missing_required_kinds', partial_pin, self._fake_export(partial_payload), ValueError, None),
            ('fsync_failure', self.pin, self._fake_export(self.payload), OSError, OSError('disk full')),
        ]
        for label, pin, runner, exc_type, fsync_err in cases:
            with self.subTest(case=label):
                fsync_patch = (
                    patch.object(world.os, 'fsync', side_effect=fsync_err)
                    if fsync_err is not None
                    else patch.object(world.os, 'fsync', wraps=os.fsync)
                )
                with patch.object(world, 'PIN', pin), \
                        patch.object(world.subprocess, 'run', side_effect=runner), \
                        fsync_patch, \
                        self.assertRaises(exc_type):
                    world.rebuild(self.source, cache)
                self.assertEqual(cache.read_bytes(), sentinel_cache)
                self.assertEqual(meta.read_bytes(), sentinel_meta)
                self.assertEqual([p.name for p in out_dir.glob('.world-build-*')], [])

    def test_rebuild_respects_exclusive_lock_and_rejects_non_regular_targets(self):
        out_dir = self.base / 'locked_dir'
        out_dir.mkdir()
        cache = out_dir / 'forever-world.jsonl'
        cache.write_bytes(b'untouched')

        with exclusive(out_dir):
            with patch.object(world, 'PIN', self.pin), \
                    patch.object(world.subprocess, 'run') as launch, \
                    self.assertRaises(OSError):
                world.rebuild(self.source, cache)
            launch.assert_not_called()
        self.assertEqual(cache.read_bytes(), b'untouched')

        dir_target = self.base / 'dir_target' / 'forever-world.jsonl'
        dir_target.mkdir(parents=True)
        with patch.object(world, 'PIN', self.pin), \
                patch.object(world.subprocess, 'run') as launch, \
                self.assertRaisesRegex(ValueError, 'ordinary regular file'):
            world.rebuild(self.source, dir_target)
        launch.assert_not_called()

        with patch.object(world, 'PIN', self.pin), \
                self.assertRaisesRegex(ValueError, 'sibling'):
            world.rebuild(self.source, cache, meta_path=cache)
        with patch.object(world, 'PIN', self.pin), \
                self.assertRaisesRegex(ValueError, 'sibling'):
            world.rebuild(self.source, cache, meta_path=self.base / 'other.meta.json')
        with patch.object(world, 'PIN', self.pin), \
                self.assertRaisesRegex(ValueError, 'reserved'):
            world.rebuild(self.source, cache, meta_path=out_dir / 'sync.lock')
        with patch.object(world, 'PIN', self.pin), \
                self.assertRaisesRegex(ValueError, 'reserved'):
            world.rebuild(self.source, out_dir / 'sync.lock')
        with patch.object(world, 'PIN', self.pin), \
                self.assertRaisesRegex(ValueError, 'traversal'):
            world.rebuild(self.source, out_dir / '..' / 'escape.jsonl')
        for bad_target in (r'\/server/share/world.jsonl', r'/\server\share\world.jsonl'):
            with patch.object(world, 'PIN', self.pin), \
                    self.assertRaisesRegex(ValueError, 'UNC'):
                world.rebuild(self.source, bad_target)
        for alias in ('sync.lock.', 'sync.lock ', 'sync.lock::$DATA', cache.name + '.', cache.name + '::$DATA'):
            with patch.object(world, 'PIN', self.pin), \
                    self.assertRaisesRegex(ValueError, 'ordinary filename'):
                world.rebuild(self.source, cache, meta_path=out_dir / alias)

    def test_rebuild_rolls_back_cache_if_meta_replace_fails_and_handles_oversized_meta(self):
        out_dir = self.base / 'rollback_dir'
        out_dir.mkdir()
        cache = out_dir / 'forever-world.jsonl'
        meta = world.cache_meta_path(cache)
        sentinel = b'original-live-cache'
        cache.write_bytes(sentinel)
        meta.write_bytes(b'x' * 70000)  # oversized corrupt meta

        real_replace = world.os.replace
        calls = []

        def fail_second_replace(src, dst):
            calls.append(Path(dst).name)
            if len(calls) == 2:
                raise PermissionError('simulated meta lock')
            return real_replace(src, dst)

        with patch.object(world, 'PIN', self.pin), \
                patch.object(world.subprocess, 'run', side_effect=self._fake_export(self.payload)), \
                patch.object(world.os, 'replace', side_effect=fail_second_replace), \
                self.assertRaises(PermissionError):
            world.rebuild(self.source, cache)
        # Cache was rolled back atomically to the original bytes!
        self.assertEqual(cache.read_bytes(), sentinel)
        self.assertEqual(len(calls), 3)

        # Oversized corrupt meta with force=False triggers clean rebuild instead of crashing.
        cache.write_bytes(self.payload)
        with patch.object(world, 'PIN', self.pin), \
                patch.object(world.subprocess, 'run', side_effect=self._fake_export(self.payload)):
            res = world.rebuild(self.source, cache, force=False)
        self.assertEqual(res['status'], 'rebuilt')
        self.assertLess(meta.stat().st_size, 65536)

    def test_default_build_preserves_clean_dir_and_force_rebuilds(self):
        out_dir = self.base / 'clean_build'
        cache = out_dir / 'world.jsonl'
        with patch.object(world, 'PIN', self.pin), \
                patch.object(world.subprocess, 'run', side_effect=self._fake_export(self.payload)):
            self.assertEqual(world.build(self.source, cache)['status'], 'built')
        self.assertEqual(set(out_dir.iterdir()), {cache})
        with patch.object(world, 'PIN', self.pin):
            self.assertEqual(world.build(self.base / 'unused', cache)['status'], 'unchanged')

        bad = out_dir / 'corrupt.jsonl'
        bad.write_bytes(b'keep-me')
        with patch.object(world, 'PIN', self.pin), \
                self.assertRaisesRegex(ValueError, 'checksum'):
            world.build(self.source, bad)
        self.assertEqual(bad.read_bytes(), b'keep-me')

        with patch.object(world, 'PIN', self.pin), \
                patch.object(world.subprocess, 'run', side_effect=self._fake_export(self.payload)):
            self.assertEqual(world.build(self.source, bad, force=True)['status'], 'rebuilt')
        self.assertEqual(bad.read_bytes(), self.payload)
        self.assertTrue(world.cache_meta_path(bad).is_file())


class PinnedReferenceHealthTests(unittest.TestCase):
    def test_world_lock_pins_optional_support_files_matching_companion_routes(self):
        lock = json.loads((ROOT / 'clients/forever/world.lock.json').read_text(encoding='utf-8'))
        support = lock.get('optional_support_files', {})
        self.assertEqual(support.get(planner.MAP_REL), planner.MAP_SHA)
        self.assertEqual(support.get(planner.DUNGEON_REL), planner.DUNGEON_SHA)

    def test_reference_health_reports_healthy_missing_and_mismatch_without_paths(self):
        with tempfile.TemporaryDirectory(prefix='ref-health-') as folder:
            base = Path(folder)
            payload, pin = _synthetic_jsonl()
            cache = base / 'forever-world.jsonl'
            cache.write_bytes(payload)
            addons = base / 'AddOns'
            zones = addons / 'QuestieDB/support/Forever/Zones'
            zones.mkdir(parents=True)
            map_bytes = (
                b'ZoneDB.private.uiMapIdToAreaId = [[return {\n'
                b'  [1421] = 130, -- Silverpine Forest\n'
                b'  [1418] = 3, -- Badlands\n'
                b'}]]\n'
            )
            dungeon_bytes = (
                b'local dungeons = {\n'
                b'    [209] = {"Shadowfang Keep",{10014},130,{{130, 44.8, 67.8}}},\n'
                b'    [1337] = {"Uldaman",nil,3,{{3, 44.6, 12.1},{3, 65.2, 43.5}}},\n'
                b'}\n'
            )
            (zones / 'uiMapIdToAreaId.lua').write_bytes(map_bytes)
            (zones / 'dungeons.lua').write_bytes(dungeon_bytes)

            with patch.object(world, 'PIN', pin), \
                    patch.object(planner, 'MAP_SHA', planner.digest(map_bytes)), \
                    patch.object(planner, 'DUNGEON_SHA', planner.digest(dungeon_bytes)):
                healthy = planner.reference_health(cache, addons)
            self.assertEqual(healthy, {
                'worldCacheOk': True,
                'areaTableOk': True,
                'dungeonTableOk': True,
                'areaCount': 2,
                'dungeonCount': 2,
                'warnings': [],
            })

            # Missing optional QuestieDB addon files degrade explicitly without raising or leaking paths.
            empty_addons = base / 'NoAddOns'
            empty_addons.mkdir()
            with patch.object(world, 'PIN', pin):
                missing = planner.reference_health(cache, empty_addons)
            self.assertEqual(missing, {
                'worldCacheOk': True,
                'areaTableOk': False,
                'dungeonTableOk': False,
                'areaCount': 0,
                'dungeonCount': 0,
                'warnings': ['area_table_missing', 'dungeon_table_missing'],
            })
            self.assertNotIn(str(base), json.dumps(missing))

            # Tampered files produce explicit checksum/mismatch warnings with zero local paths.
            cache.write_bytes(b'corrupt-world')
            (zones / 'uiMapIdToAreaId.lua').write_bytes(b'changed-map')
            (zones / 'dungeons.lua').write_bytes(b'changed-dungeons')
            with patch.object(world, 'PIN', pin):
                mismatch = planner.reference_health(cache, addons)
            self.assertEqual(mismatch, {
                'worldCacheOk': False,
                'areaTableOk': False,
                'dungeonTableOk': False,
                'areaCount': 0,
                'dungeonCount': 0,
                'warnings': [
                    'world_cache_invalid_or_changed',
                    'area_table_checksum_or_format_mismatch',
                    'dungeon_table_checksum_or_format_mismatch',
                ],
            })
            self.assertNotIn(str(base), json.dumps(mismatch))

            # Empty parsed tables report explicit empty warnings.
            empty_map = b'ZoneDB.private.uiMapIdToAreaId = [[return {\n}]]\n'
            empty_dungeons = b'local dungeons = {\n}\n'
            cache.write_bytes(payload)
            (zones / 'uiMapIdToAreaId.lua').write_bytes(empty_map)
            (zones / 'dungeons.lua').write_bytes(empty_dungeons)
            with patch.object(world, 'PIN', pin), \
                    patch.object(planner, 'MAP_SHA', planner.digest(empty_map)), \
                    patch.object(planner, 'DUNGEON_SHA', planner.digest(empty_dungeons)):
                emptied = planner.reference_health(cache, addons)
            self.assertEqual(emptied, {
                'worldCacheOk': True,
                'areaTableOk': False,
                'dungeonTableOk': False,
                'areaCount': 0,
                'dungeonCount': 0,
                'warnings': ['area_table_empty', 'dungeon_table_empty'],
            })

            # Format mismatch (pin matches but Lua table marker missing) degrades cleanly without IndexError.
            bad_fmt = b'-- no table here\n'
            (zones / 'uiMapIdToAreaId.lua').write_bytes(bad_fmt)
            (zones / 'dungeons.lua').write_bytes(bad_fmt)
            with patch.object(world, 'PIN', pin), \
                    patch.object(planner, 'MAP_SHA', planner.digest(bad_fmt)), \
                    patch.object(planner, 'DUNGEON_SHA', planner.digest(bad_fmt)):
                malformed = planner.reference_health(cache, addons)
            self.assertEqual(malformed['warnings'], [
                'area_table_checksum_or_format_mismatch',
                'dungeon_table_checksum_or_format_mismatch',
            ])

    def test_player_desk_build_exposes_path_free_reference_health(self):
        snapshot = {
            'character': {'name': 'Pilot', 'realm': 'Home'},
            'client': {'family': 'forever', 'variant': 'live', 'build': '1', 'interface': 16001},
            'captured_at': '2026-01-01T00:00:00Z',
            'sections': {'stats': {'level': 22, 'class': 'MAGE', 'faction': 'Alliance'}, 'equipment': {}},
        }
        selected = {'snapshot_id': 'a' * 64, 'snapshot': snapshot}
        source = Mock(config={'account_key': 'owner'}, export=ROOT / 'secret-client/WTF/Account/ACC/SavedVariables/AzerothOperator.lua')
        view = {'status': 'compared', 'target_level': 22, 'slots': []}
        with patch.object(desk, 'OwnedBuildOptimizer') as opt_cls, \
                patch.object(desk.finder, 'load', return_value=({'items': [], 'spellIcons': []}, {})), \
                patch.object(desk.finder, 'find', return_value=view), \
                patch.object(desk.level_spells, 'profile', return_value={'spells': []}), \
                patch.object(desk.companion_routes, 'gear_pins', return_value={}), \
                patch.object(desk.companion_routes, 'World', side_effect=FileNotFoundError), \
                patch.object(desk.companion_routes, '_areas', side_effect=FileNotFoundError), \
                patch.object(desk.companion_routes, '_dungeon_table', side_effect=FileNotFoundError), \
                patch.object(desk.companion_routes, '_continents', return_value={}), \
                patch.object(desk.companion_routes, 'dungeon_entrances', return_value={}), \
                patch('tools.quest_guide.guide', return_value=([], {})), \
                patch('tools.quest_guide.itinerary', return_value={}), \
                patch('tools.desk_library.build', return_value={'records': {}}), \
                patch.object(desk.atlas_materials, 'plan', return_value=([], [])):
            opt_cls.return_value.prepare = AsyncMock(return_value={
                'snapshot_id': 'a' * 64, 'character_level': 22, 'profile': {}, 'route': {}, 'talents': {},
            })
            report = asyncio.run(desk.build(source, selected, modifiers={}, auras={}, atlas=b''))
        self.assertIn('referenceHealth', report)
        health = report['referenceHealth']
        self.assertEqual(health, {
            'worldCacheOk': False,
            'areaTableOk': False,
            'dungeonTableOk': False,
            'areaCount': 0,
            'dungeonCount': 0,
            'warnings': ['world_cache_missing', 'area_table_missing', 'dungeon_table_missing'],
        })
        self.assertNotIn('secret-client', json.dumps(health))


if __name__ == '__main__':
    unittest.main()
