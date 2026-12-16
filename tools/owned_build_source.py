"""Read one owner's saved active export and account-scoped character snapshots."""
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import threading

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from shared.snapshots import MAX_BYTES, MAX_FUTURE_SKEW, SnapshotStore, validate_snapshot
from tools import build_search as wire
from tools.account_inventory import AccountInventory, account, text
from tools.simulation_cache import private_windows_path
from tools.sync_exports import absolute, ordinary

DECODER_SHA256 = '8daf5c8ae0fcdd69b0e5b30b3b95cc199a4eccd98a8acbea06a8b15323cf08c9'
ERROR = 'Owned character source unavailable, changed or invalid'


def _reject_constant(_):
    raise ValueError(ERROR)


def _private_path(path, directory=False):
    try:
        info = ordinary(path).stat()
    except OSError:
        raise ValueError(ERROR) from None
    if not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode) and info.st_nlink == 1):
        raise ValueError(ERROR)
    if not (private_windows_path(path) if os.name == 'nt' else
            info.st_uid == os.getuid() and not info.st_mode & 0o077):
        raise ValueError(ERROR)


def client_matches(actual, expected):
    if not isinstance(actual, dict) or not isinstance(expected, dict):
        return False
    if any(actual.get(key) != expected.get(key) for key in ('family', 'variant', 'interface')):
        return False
    try:
        text(actual.get('build'))
    except ValueError:
        return False
    pinned = expected.get('build')
    return pinned is None or actual['build'] == pinned


def read_json(path, maximum):
    path = ordinary(absolute(str(path)))
    if not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError(ERROR)
    with path.open('rb') as stream:
        raw = stream.read(maximum + 1)
    if len(raw) > maximum:
        raise ValueError(ERROR)
    return json.loads(raw, object_pairs_hook=wire.unique_object, parse_constant=_reject_constant)


class OwnedBuildSource:
    def __init__(self, config, *, require_private_reader=False):
        wire.exact(config, ('reader','snapshots','active_export','inventory_database','account_key','client'))
        self.config = config
        self._require_private_reader = bool(require_private_reader)
        self._children_lock = threading.Lock()
        self._children = set()
        self.reader, self.root, self.export, self.database = (
            ordinary(absolute(config[key])) for key in ('reader','snapshots','active_export','inventory_database'))
        account(config['account_key'])
        client = config['client']
        if (not isinstance(client, dict) or not {'family', 'variant', 'interface'} <= client.keys()
                or set(client) - {'family', 'variant', 'interface', 'build'}):
            raise ValueError(ERROR)
        if client['family'] != 'forever' or type(client['interface']) is not int or client['interface'] < 1:
            raise ValueError(ERROR)
        text(client['variant'])
        if client.get('build') is not None:
            text(client['build'])

    def terminate_children(self):
        with self._children_lock:
            children = list(self._children)
        for child in children:
            try:
                child.kill()
            except OSError:
                pass

    def _verify_reader(self):
        reader = ordinary(self.reader)
        try:
            info = reader.stat()
        except OSError:
            raise ValueError(ERROR) from None
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 512 * 1024 * 1024:
            raise ValueError(ERROR)
        if self._require_private_reader:
            _private_path(reader)
            _private_path(reader.parent, directory=True)
        try:
            with reader.open('rb') as stream:
                if hashlib.file_digest(stream, 'sha256').hexdigest() != DECODER_SHA256:
                    raise ValueError(ERROR)
        except OSError:
            raise ValueError(ERROR) from None

    def _run_bounded(self, argv, max_bytes, timeout):
        try:
            child = subprocess.Popen(
                argv,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0,
            )
        except OSError:
            raise ValueError(ERROR) from None
        with self._children_lock:
            self._children.add(child)
        chunks = []
        total = 0
        oversized = False
        read_failed = False

        def drain():
            nonlocal total, oversized, read_failed
            try:
                while True:
                    chunk = child.stdout.read(min(65536, max_bytes + 1 - total))
                    if not chunk:
                        break
                    chunks.append(chunk)
                    total += len(chunk)
                    if total > max_bytes:
                        oversized = True
                        try:
                            child.kill()
                        except OSError:
                            pass
                        break
            except (OSError, ValueError):
                read_failed = True
            finally:
                try:
                    child.stdout.close()
                except OSError:
                    pass

        thread = threading.Thread(target=drain, daemon=True)
        thread.start()
        try:
            code = child.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                child.kill()
            except OSError:
                pass
            try:
                child.wait(timeout=5)
            except subprocess.SubprocessError:
                pass
            thread.join(timeout=2)
            if not thread.is_alive():
                try:
                    child.stdout.close()
                except OSError:
                    pass
            raise ValueError(ERROR) from None
        except BaseException:
            try:
                child.kill()
            except OSError:
                pass
            try:
                child.wait(timeout=5)
            except subprocess.SubprocessError:
                pass
            thread.join(timeout=2)
            raise
        finally:
            with self._children_lock:
                self._children.discard(child)
        thread.join(timeout=5)
        if thread.is_alive() or read_failed or oversized or code != 0:
            if child.poll() is None:
                try:
                    child.kill()
                    child.wait(timeout=5)
                except (OSError, subprocess.SubprocessError):
                    pass
            raise ValueError(ERROR)
        return b''.join(chunks)

    def list_characters(self):
        inventory, rows, offset = AccountInventory(self.database), [], 0
        while True:
            page = inventory.query(self.config['account_key'], offset=offset, limit=100)
            rows.extend(row for row in page['characters'] if client_matches(row['client'], self.config['client']))
            if not page['has_more']:
                break
            offset += 100
            if offset > 1000:
                raise ValueError(ERROR)
        return dict(characters=rows, live=False, active_character_verified=False)

    def _export_snapshot(self):
        self._verify_reader()
        ordinary(self.export)
        if not self.export.is_file() or self.export.stat().st_nlink != 1:
            raise ValueError(ERROR)
        raw = self._run_bounded([str(self.reader),'decode-export',str(self.export)], MAX_BYTES, 15)
        return validate_snapshot(json.loads(raw, object_pairs_hook=wire.unique_object, parse_constant=_reject_constant))

    def select(self, character=None):
        exported = None
        if character is None:
            exported = self._export_snapshot()
            character = exported['character']
            if not client_matches(exported['client'], self.config['client']):
                raise ValueError(ERROR)
        wire.exact(character, ('name','realm'))
        identity = tuple(text(character[key]).casefold() for key in ('name','realm'))
        rows = [row for row in self.list_characters()['characters']
                if tuple(row['character'][key].casefold() for key in ('name','realm')) == identity]
        if len(rows) != 1:
            raise ValueError(ERROR)
        row = rows[0]
        path = ordinary(self.root / (wire.text(row['snapshot_id'],wire.HASH_PATTERN,64)+'.json'))
        if not path.is_file() or path.stat().st_nlink != 1:
            raise ValueError(ERROR)
        snapshot = SnapshotStore(self.root).read(row['snapshot_id'])
        stamp = datetime.fromisoformat(snapshot['captured_at'].replace('Z','+00:00'))
        if (snapshot['source'] != 'addon' or not client_matches(snapshot['client'], self.config['client'])
                or snapshot['character'] != row['character']
                or stamp != datetime.fromisoformat(row['captured_at'])):
            raise ValueError(ERROR)
        if exported is not None and (stamp != datetime.fromisoformat(exported['captured_at'].replace('Z','+00:00'))
                or dict(snapshot,captured_at=None,unavailable=snapshot.get('unavailable',{}))
                    != dict(exported,captured_at=None,unavailable=exported.get('unavailable',{}))):
            raise ValueError(ERROR)
        age = (datetime.now(timezone.utc)-stamp).total_seconds()
        if age < -MAX_FUTURE_SKEW:
            raise ValueError(ERROR)
        return dict(snapshot_id=row['snapshot_id'],snapshot=snapshot,
                    selection_basis='saved_active_export' if exported is not None else 'explicit_saved_character',
                    age_seconds=max(0, round(age)),live=False,active_character_verified=False)

    @asynccontextmanager
    async def session(self, catalogue_path=None):
        self._verify_reader()
        ordinary(self.root); ordinary(self.database)
        environment = dict(os.environ, AZEROTH_DATA_DIR=str(self.root))
        environment.pop('AZEROTH_FOREVER_CATALOGUE', None)
        if catalogue_path is not None:
            environment['AZEROTH_FOREVER_CATALOGUE'] = str(ordinary(absolute(str(catalogue_path))))
        with open(os.devnull, 'w', encoding='utf-8') as errors:
            async with stdio_client(StdioServerParameters(command=str(self.reader),env=environment),errlog=errors) as (read,write):
                async with ClientSession(read,write) as session:
                    await session.initialize()
                    yield session


async def saved_call(session, name, arguments):
    reply = await session.call_tool(name, arguments)
    if reply.isError or len(reply.content) != 1 or reply.content[0].type != 'text' or len(reply.content[0].text.encode()) > 256*1024:
        raise ValueError(ERROR)
    return json.loads(reply.content[0].text, object_pairs_hook=wire.unique_object, parse_constant=_reject_constant)
