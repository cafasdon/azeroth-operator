"""One private saved-export refresh. No discovery, transport or game access."""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import tempfile

from shared.snapshots import MAX_BYTES, MAX_FUTURE_SKEW, SnapshotStore
from tools.account_inventory import AccountInventory
from tools.owned_build_source import DECODER_SHA256, OwnedBuildSource, client_matches, read_json
from tools.simulation_cache import private_windows_path
from tools.sync_exports import absolute, ordinary, exclusive


ERROR = 'Private saved export unavailable, changed or invalid'


def _private(path, directory=False):
    info = ordinary(path).stat()
    if not (path.is_dir() if directory else path.is_file() and info.st_nlink == 1):
        raise ValueError(ERROR)
    if not (private_windows_path(path) if os.name == 'nt' else
            info.st_uid == os.getuid() and not info.st_mode & 0o077):
        raise ValueError(ERROR)


def _check_reader(source):
    reader = ordinary(source.reader)
    try:
        info = reader.stat()
    except OSError:
        raise ValueError(ERROR) from None
    if not reader.is_file() or info.st_nlink != 1 or info.st_size > 512 * 1024 * 1024:
        raise ValueError(ERROR)
    with reader.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != DECODER_SHA256:
            raise ValueError(ERROR)


def _private_destination(directory):
    _private(directory, directory=True)
    # A private folder can still lack an inheritable owner-only ACL. Check
    # a new empty sibling before writing snapshot or rollback-journal bytes.
    with tempfile.NamedTemporaryFile(dir=directory, prefix='.acl-') as probe:
        _private(Path(probe.name))


def _pending(source, snapshot):
    stamp = datetime.fromisoformat(snapshot['captured_at'].replace('Z', '+00:00'))
    if (snapshot['source'] != 'addon' or not client_matches(snapshot['client'], source.config['client'])
            or stamp > datetime.now(timezone.utc) + timedelta(seconds=MAX_FUTURE_SKEW)
            or not {'equipment', 'bags', 'stats'} <= snapshot['sections'].keys()):
        raise ValueError(ERROR)
    # The inventory key excludes build and interface. Check all versions of
    # this character so an old build cannot silently replace a newer entry.
    inventory = AccountInventory(source.database)
    for offset in range(0, 1024, 100):
        page = inventory.query(source.config['account_key'], offset=offset, limit=100)
        for row in page['characters']:
            if (any(row['client'][k].casefold() != snapshot['client'][k].casefold() for k in ('family','variant'))
                    or any(row['character'][k].casefold() != snapshot['character'][k].casefold() for k in ('name','realm'))):
                continue
            previous = datetime.fromisoformat(row['captured_at'])
            if stamp < previous:
                raise ValueError(ERROR)
            if stamp == previous:
                # Reuse the real selector's timestamp and absent-map equivalences.
                _private(source.root / (row['snapshot_id']+'.json'))
                if source.select()['snapshot_id'] != row['snapshot_id']:
                    raise ValueError(ERROR)
                return False
            return True
        if not page['has_more']:
            return True
    raise ValueError(ERROR)


def _recover_journal(source):
    journal = ordinary(Path(str(source.database) + '-journal'))
    if not journal.exists():
        return False
    _private(journal)
    return AccountInventory(source.database).recover()


def refresh(config_path: Path) -> bool:
    path = ordinary(absolute(config_path))
    _private(path)
    source = OwnedBuildSource(read_json(path, 65536))
    _private(source.database)
    _private(source.database.parent,directory=True)
    _private(source.root,directory=True)
    _check_reader(source)
    snapshot = source._export_snapshot()
    journal = ordinary(Path(str(source.database) + '-journal'))
    if journal.exists():
        _private_destination(source.database.parent)
        lock = ordinary(source.database.parent / 'sync.lock')
        if lock.exists():
            _private(lock)
        with exclusive(source.database.parent):
            _recover_journal(source)
    if not _pending(source, snapshot):
        return False
    _private(source.database)
    _private_destination(source.database.parent)
    _private_destination(source.root)
    lock = ordinary(source.database.parent / 'sync.lock')
    if lock.exists():
        _private(lock)
    with exclusive(source.database.parent):
        _check_reader(source)
        _recover_journal(source)
        if source._export_snapshot() != snapshot:
            raise ValueError(ERROR)
        if not _pending(source, snapshot):
            return False
        raw = json.dumps(snapshot, ensure_ascii=False, sort_keys=True, allow_nan=False).encode()
        if len(raw) > MAX_BYTES:
            raise ValueError(ERROR)
        target = ordinary(source.root / (hashlib.sha256(raw).hexdigest() + '.json'))
        if target.exists():
            _private(target)
        else:
            # Keep the immutable store bounded without deleting any historic captures.
            remaining = 512 * 1024 * 1024 - len(raw)
            with os.scandir(source.root) as entries:
                for index, entry in enumerate(entries):
                    remaining -= entry.stat(follow_symlinks=False).st_size
                    if index >= 4095 or remaining < 0:
                        raise ValueError(ERROR)
        identifier = SnapshotStore(source.root).ingest(snapshot)
        _private(target)
        if identifier != target.stem:
            raise ValueError(ERROR)
        status = AccountInventory(source.database).ingest(source.root, source.config['account_key'], identifier)
        if status['character_status'] != 'updated' or source.select(snapshot['character'])['snapshot_id'] != identifier:
            raise ValueError(ERROR)
        return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    args = parser.parse_args()
    try:
        print('updated' if refresh(args.source) else 'unchanged')
    except Exception:
        parser.exit(1, ERROR + '\n')


if __name__ == '__main__':
    main()
