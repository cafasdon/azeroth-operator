"""Hardening regression tests for sync, clock-skew, SQLite recovery, MCP, and packaging."""
import asyncio
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from shared.snapshots import MAX_BYTES, MAX_FUTURE_SKEW, SnapshotStore
from tests import test_owned_build_source as fixtures
from tools import desk_crafts, fight_meter, owned_build_mcp, sync_exports
from tools.account_inventory import AccountInventory
from tools.owned_build_source import OwnedBuildSource
from tools.package_addon import package, render_entries
from tools.refresh_owned import refresh
from tools.verify_installed_addon import FILES, OPERATION_FILES, verify

ROOT = Path(__file__).resolve().parents[1]


def _make_private_dir(path):
    if os.name == 'nt':
        owner = os.environ['USERDOMAIN'] + '\\' + os.environ['USERNAME']
        subprocess.run(
            ['icacls', str(path), '/inheritance:r', '/grant:r', owner + ':(OI)(CI)F'],
            check=True, timeout=10, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    else:
        os.chmod(path, 0o700)


def _create_hot_journal(db_path):
    crash_script = """
import os, sqlite3, sys
connection = sqlite3.connect(sys.argv[1])
connection.execute('PRAGMA cache_size=1')
connection.execute('BEGIN IMMEDIATE')
connection.execute("UPDATE characters SET data=?", ('UNCOMMITTED-' * 5000,))
assert os.path.exists(sys.argv[1] + '-journal')
os._exit(23)
"""
    child = subprocess.run(
        [sys.executable, '-c', crash_script, str(db_path)],
        capture_output=True, text=True, timeout=20,
    )
    if child.returncode != 23:
        raise AssertionError(f'Expected crash exit 23, got {child.returncode}: {child.stderr}')


class PipelineHardeningTests(unittest.TestCase):
    def _private_source_fixture(self):
        f = fixtures.OwnedBuildSourceTests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        _make_private_dir(f.root)
        return f

    @unittest.skipUnless(os.name == 'nt', 'Windows private account store')
    def test_hot_journal_recovery_unblocks_refresh_owned(self):
        f = self._private_source_fixture()
        cfg = f.root / 'source.json'
        cfg.write_text(json.dumps(f.config), encoding='utf-8')
        initial = f.sample(minutes=10)
        f.ingest(initial)
        f.save_export(initial)

        _create_hot_journal(f.database)
        journal = Path(str(f.database) + '-journal')
        self.assertTrue(journal.exists())
        with self.assertRaises(sqlite3.OperationalError):
            f.inventory.query('accountA')

        self.assertFalse(refresh(cfg))
        self.assertFalse(journal.exists())
        self.assertEqual(f.inventory.query('accountA')['character_count'], 1)

        _create_hot_journal(f.database)
        self.assertTrue(journal.exists())
        newer = f.sample(minutes=5)
        newer['sections']['equipment']['1']['item_id'] = 99
        f.save_export(newer)
        self.assertTrue(refresh(cfg))
        self.assertFalse(journal.exists())
        self.assertEqual(f.source().select()['snapshot']['sections']['equipment']['1']['item_id'], 99)

    def test_account_inventory_rejects_hardlinked_snapshot_and_sanitizes_cli_errors(self):
        with tempfile.TemporaryDirectory(dir=ROOT / 'local-data') as folder:
            root = Path(folder)
            store = SnapshotStore(root / 'store')
            db = root / 'inventory.sqlite'
            inventory = AccountInventory(db)
            snap = {
                'schema_version': 1, 'source': 'addon', 'captured_at': '2025-01-01T00:00:00Z',
                'client': {'family': 'forever', 'variant': 'live', 'build': '70862', 'interface': 16001},
                'character': {'name': 'Alice', 'realm': 'Test'},
                'sections': {'equipment': {}, 'bags': {}},
            }
            key = store.ingest(snap)
            os.link(store.root / (key + '.json'), root / 'hardlink.json')
            with self.assertRaisesRegex(ValueError, 'Invalid snapshot file'):
                inventory.ingest(store.root, 'accountA', key)

            result = subprocess.run(
                [sys.executable, '-B', '-m', 'tools.account_inventory', 'get',
                 '--database', str(root / 'missing.sqlite'), '--account-key', 'accountA'],
                cwd=ROOT, capture_output=True, text=True, timeout=20,
            )
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, '')
            self.assertEqual(result.stderr.strip(), 'Private account inventory unavailable or query invalid')
            self.assertNotIn(str(root), result.stderr)

    def test_clock_skew_300s_tolerance_and_clamping(self):
        with tempfile.TemporaryDirectory() as folder:
            store = SnapshotStore(Path(folder))
            now = datetime.now(timezone.utc).replace(microsecond=0)
            base = {
                'schema_version': 1, 'source': 'addon',
                'client': {'family': 'forever', 'variant': 'live', 'build': '70862', 'interface': 16001},
                'character': {'name': 'Skew', 'realm': 'Test'},
                'sections': {'equipment': {}},
            }
            within = dict(base, captured_at=(now + timedelta(seconds=MAX_FUTURE_SKEW - 30)).isoformat().replace('+00:00', 'Z'))
            key = store.ingest(within)
            self.assertEqual(store.inspect(key)['age_seconds'], 0)

            beyond = dict(base, captured_at=(now + timedelta(seconds=MAX_FUTURE_SKEW + 30)).isoformat().replace('+00:00', 'Z'))
            with self.assertRaises(ValueError):
                store.ingest(beyond)

    def test_desk_crafts_clock_skew_isolation_and_json_constants(self):
        now = 1767225600
        snapshot = {
            'captured_at': '2026-01-01T00:00:00Z',
            'client': {'family': 'forever', 'variant': 'live', 'build': '70938', 'interface': 16001},
            'character': {'name': 'Pilot', 'realm': 'Home'},
            'sections': {},
        }
        mark = 'a' * 32
        payload = {
            'client': snapshot['client'],
            'character': snapshot['character'],
            'captured': snapshot['captured_at'],
            'export': mark,
            'completed': '10,20',
            'labels': {'101:1': {'name': 'Wolf'}},
            'mana': 1234,
            'visits': {
                '1': {'at': now + 120, 'entries': {'1': {'id': 10, 'size': 1, 'price': 50}}},
                '2': {'at': now + 600, 'entries': {'1': {'id': 11, 'size': 1, 'price': 60}}},
                '3': {'at': now - 10, 'entries': {'1': {'id': 12, 'size': 1, 'price': 70}}},
            },
        }
        raw = b'AzerothOperatorRewardsData = ":' + json.dumps(payload).encode().hex().encode() + b'"'
        resources = {}
        rewards, visits = desk_crafts.split_store(raw, snapshot, now, resources=resources, export_mark=mark)
        self.assertEqual(rewards, b'')
        self.assertEqual([at for at, _, _ in visits], [now, now - 10])
        self.assertEqual([list(offers) for _, offers, _ in visits], [[10], [12]])
        self.assertEqual(resources, {'completed': {10, 20}, 'labels': {'101:1': {'name': 'Wolf'}}, 'mana': 1234})

        nan_json = (
            '{"client":{"family":"forever","variant":"live","build":"70938","interface":16001},'
            '"character":{"name":"Pilot","realm":"Home"},"captured":"2026-01-01T00:00:00Z",'
            '"visits":{},"mana":NaN,"export":"' + mark + '"}'
        )
        nan_raw = b'AzerothOperatorRewardsData = ":' + nan_json.encode().hex().encode() + b'"'
        nan_res = {}
        _, nan_visits = desk_crafts.split_store(nan_raw, snapshot, now, resources=nan_res, export_mark=mark)
        self.assertEqual(nan_visits, [])
        self.assertEqual(nan_res, {})

        meter_nan = b'AzerothOperatorMeterData = "' + b'{"profile":{},"fights":{"1":{"duration_ms":Infinity}}}'.hex().encode() + b'"'
        with self.assertRaises(ValueError):
            fight_meter.decode(meter_nan)
        self.assertEqual(fight_meter.report(meter_nan, snapshot)['status'], 'unavailable')

    def test_owned_build_source_zero_temp_spill_bounded_pipe_and_reader_checks(self):
        f = fixtures.OwnedBuildSourceTests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        val = f.sample()
        f.ingest(val)
        f.save_export(val)
        source = f.source()

        def forbid_temp(*args, **kwargs):
            raise AssertionError('Must not spill decoded snapshot to %TEMP%')

        with patch('tempfile.TemporaryFile', side_effect=forbid_temp), \
                patch('tempfile.NamedTemporaryFile', side_effect=forbid_temp):
            decoded = source._export_snapshot()
        self.assertEqual(decoded['character'], val['character'])

        with self.assertRaises(ValueError):
            source._run_bounded([sys.executable, '-c', 'import sys; sys.stdout.buffer.write(b"x" * 2048)'], 1024, 10)

        with self.assertRaises(ValueError):
            source._run_bounded([sys.executable, '-c', 'import time; time.sleep(30)'], MAX_BYTES, 0.3)

        fake = f.root / 'fake.exe'
        fake.write_bytes(b'not the pinned decoder')
        bad_cfg = deepcopy(f.config)
        bad_cfg['reader'] = str(fake)
        with self.assertRaises(ValueError):
            OwnedBuildSource(bad_cfg)._export_snapshot()

        copied = f.root / 'reader-copy.exe'
        shutil.copy2(f.config['reader'], copied)
        os.link(copied, f.root / 'reader-hardlink.exe')
        link_cfg = deepcopy(f.config)
        link_cfg['reader'] = str(copied)
        with self.assertRaises(ValueError):
            OwnedBuildSource(link_cfg)._export_snapshot()

        if os.name == 'nt':
            shared_dir = f.root / 'shared-reader'
            shared_dir.mkdir()
            shared_reader = shared_dir / 'azeroth-operator.exe'
            shutil.copy2(f.config['reader'], shared_reader)
            subprocess.run(
                ['icacls', str(shared_reader), '/grant', 'Users:R'],
                check=True, timeout=10, stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            shared_cfg = deepcopy(f.config)
            shared_cfg['reader'] = str(shared_reader)
            with self.assertRaises(ValueError):
                OwnedBuildSource(shared_cfg, require_private_reader=True)._export_snapshot()

    @unittest.skipUnless(os.name == 'nt', 'Windows private account store')
    def test_client_build_optional_matching_survives_hotfix_bumps(self):
        f = self._private_source_fixture()
        hotfix_cfg = deepcopy(f.config)
        del hotfix_cfg['client']['build']
        cfg_path = f.root / 'source.json'
        cfg_path.write_text(json.dumps(hotfix_cfg), encoding='utf-8')

        alice_old = f.sample('Alice', minutes=10)
        bob_old = f.sample('Bob', minutes=8)
        f.ingest(alice_old)
        f.ingest(bob_old)

        alice_hotfix = f.sample('Alice', minutes=2)
        alice_hotfix['client']['build'] = '70999'
        f.save_export(alice_hotfix)
        self.assertTrue(refresh(cfg_path))

        source = OwnedBuildSource(hotfix_cfg)
        rows = source.list_characters()['characters']
        self.assertEqual({r['character']['name'] for r in rows}, {'Alice', 'Bob'})
        selected = source.select()
        self.assertEqual(selected['snapshot']['client']['build'], '70999')

        wrong_if = f.sample('Alice', minutes=1)
        wrong_if['client']['interface'] = 16002
        f.save_export(wrong_if)
        with self.assertRaises(ValueError):
            refresh(cfg_path)

    def test_sync_exports_unc_dotdot_exclusive_hardlink_and_fsync(self):
        for bad in (r'\\server\share\file', '//server/share/file', r'\\?\C:\foo', r'C:\foo\..\bar', 'relative/path'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                sync_exports.absolute(bad)

        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder) / 'state'
            state.mkdir()
            lock = state / 'sync.lock'
            lock.write_bytes(b'0')
            os.link(lock, Path(folder) / 'lock-link')
            with self.assertRaisesRegex(ValueError, 'Invalid lock file'):
                with sync_exports.exclusive(state):
                    pass

            if os.name == 'nt':
                import msvcrt
                state3 = Path(folder) / 'state3'
                state3.mkdir()
                lock3 = state3 / 'sync.lock'
                lock3.write_bytes(b'')
                with lock3.open('a+b') as held:
                    held.seek(0)
                    msvcrt.locking(held.fileno(), msvcrt.LK_NBLCK, 1)
                    try:
                        with self.assertRaises(OSError):
                            with sync_exports.exclusive(state3):
                                pass
                        self.assertEqual(lock3.stat().st_size, 0)
                    finally:
                        held.seek(0)
                        msvcrt.locking(held.fileno(), msvcrt.LK_UNLCK, 1)
                lock3.write_bytes(b'00')
                with sync_exports.exclusive(state3):
                    pass

            state2 = Path(folder) / 'state2'
            cfg_path = Path(folder) / 'sync.json'
            cfg = {
                'binary': str(Path(folder) / 'bin.exe'),
                'ssh_config': str(Path(folder) / 'ssh_config'),
                'state': str(state2),
                'clients': [{'family': 'retail', 'accounts': str(Path(folder) / 'empty')}],
            }
            cfg_path.write_text(json.dumps(cfg), encoding='utf-8')
            with patch.object(sys, 'argv', ['sync_exports', '--config', str(cfg_path)]), \
                    patch('tools.sync_exports.os.fsync', wraps=os.fsync) as mock_fsync, \
                    patch('builtins.print'):
                rc = sync_exports.main()
            self.assertEqual(rc, 0)
            mock_fsync.assert_called()
            self.assertTrue((state2 / 'status.json').is_file())

    def test_package_addon_interface_guard_and_verify_installed_addon_restrictions(self):
        for bad_iface in (16000, 16002):
            with self.assertRaises(ValueError):
                render_entries('forever', 'live', bad_iface, '0.1.0-dev')
        entries = render_entries('forever', 'live', 16001, '0.1.0-dev')
        self.assertIn(b'AzerothOperatorAutoStart', entries['AzerothOperator.toc'])
        self.assertIn(b'local pathRules={', entries['Adapter.lua'])
        self.assertIn(b'Local Forever gear review', entries['Adapter.lua'])

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            forever_client = root / 'forever'
            forever_client.mkdir()
            (forever_client / '.flavor.info').write_text('Product Flavor!STRING:0\nwowf\n', encoding='utf-8')
            archive, receipt = package('forever', 'live', 16001, '0.1.0-dev', root / 'pkg')
            manifest = archive.with_suffix('.manifest.json')
            self.assertEqual(verify(str(forever_client), str(manifest))['status'], 'not_installed')

            tampered = deepcopy(receipt)
            for extra in OPERATION_FILES - FILES:
                tampered['files'][extra] = 'a' * 64
            bad_manifest = root / 'bad-forever.manifest.json'
            bad_manifest.write_text(json.dumps(tampered), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'Invalid file hashes'):
                verify(str(forever_client), str(bad_manifest))

            classic_client = root / 'classic'
            classic_client.mkdir()
            (classic_client / '.flavor.info').write_text('Product Flavor!STRING:0\nwow_classic\n', encoding='utf-8')
            c_archive, _ = package('classic', 'era', 11500, '0.1.0-dev', root / 'pkg')
            c_manifest = c_archive.with_suffix('.manifest.json')
            self.assertEqual(verify(str(classic_client), str(c_manifest))['status'], 'not_installed')
            (classic_client / '.flavor.info').write_text('Product Flavor!STRING:0\nwow_classic_era\n', encoding='utf-8')
            self.assertEqual(verify(str(classic_client), str(c_manifest))['status'], 'not_installed')
            (classic_client / '.flavor.info').write_text('Product Flavor!STRING:0\nwow\n', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'Product mismatch'):
                verify(str(classic_client), str(c_manifest))


class OwnedBuildMcpHardeningTests(unittest.IsolatedAsyncioTestCase):
    async def test_timeout_cancels_child_and_releases_busy(self):
        f = fixtures.OwnedBuildSourceTests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        _make_private_dir(f.root)
        val = f.sample()
        f.ingest(val)
        f.save_export(val)
        source = OwnedBuildSource(deepcopy(f.config))

        child = subprocess.Popen(
            [sys.executable, '-c', 'import time; time.sleep(30)'],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0,
        )
        self.addCleanup(lambda: (child.kill(), child.wait()) if child.poll() is None else None)
        with source._children_lock:
            source._children.add(child)

        cancelled = threading.Event()

        class HangingOptimizer:
            def __init__(self, src):
                self.source = src

            async def prepare(self, **kwargs):
                try:
                    await asyncio.sleep(30)
                except asyncio.CancelledError:
                    cancelled.set()
                    raise

        runner = owned_build_mcp.ToolRunner(HangingOptimizer(source), timeout=0.25)
        with self.assertRaises(TimeoutError):
            await runner.call('prepare_owned_build_search', {})
        self.assertFalse(runner.in_flight)
        self.assertTrue(cancelled.is_set())
        self.assertIsNotNone(child.wait(timeout=5))

        listed = await runner.call('list_owned_build_characters', {})
        self.assertEqual(listed['character_count'], 1)

    @unittest.skipUnless(os.name == 'nt', 'Windows ACL enforcement')
    async def test_mcp_rejects_non_private_root_or_database(self):
        f = fixtures.OwnedBuildSourceTests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        subprocess.run(
            ['icacls', str(f.root), '/grant', 'Users:(OI)(CI)(R)'],
            check=True, timeout=10, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        val = f.sample()
        f.ingest(val)
        f.save_export(val)
        source = OwnedBuildSource(deepcopy(f.config))

        class StubOptimizer:
            def __init__(self, src):
                self.source = src

        runner = owned_build_mcp.ToolRunner(StubOptimizer(source), timeout=5)
        with self.assertRaises(ValueError):
            await runner.call('list_owned_build_characters', {})


if __name__ == '__main__':
    unittest.main()
