"""Strictly read-only, bounded Auctionator SavedVariables (v8 CBOR) price reader."""
import hashlib
import math
import os
from pathlib import Path
import re
import stat
import struct
import time

from tools.sync_exports import ordinary

MAX_BYTES = 16 * 1024 * 1024
MAX_DEPTH = 8
MAX_ENTRIES = 200_000
MAX_SKIP_NODES = 2_000_000
MAX_REALMS = 256
MAX_COPPER = 9_999_999_999_999
MAX_DAY = 100_000
SCAN_DAY_0 = 1577836800  # 2020-01-01T00:00:00Z (Auctionator.Constants.SCAN_DAY_0 UTC baseline)
REGIONAL_RULESETS = ('RPPvP', 'PvP', 'RP', 'HC', 'PvE')
_UNSET = object()

_LUA_SIMPLE_ESCAPES = {
    ord('a'): 7, ord('b'): 8, ord('f'): 12, ord('n'): 10,
    ord('r'): 13, ord('t'): 9, ord('v'): 11,
    ord('\\'): 92, ord('"'): 34, ord("'"): 39,
}
_DB_ASSIGN = re.compile(rb'(?m)^AUCTIONATOR_PRICE_DATABASE\s*=\s*\{')


def unescape_lua_string(raw: bytes, start: int) -> tuple[bytes, int]:
    """Parse a double-quoted Lua string literal at raw[start] without evaluating Lua."""
    n = len(raw)
    if start >= n or raw[start] != 34:
        raise ValueError('Expected Lua string literal')
    pos = start + 1
    out = bytearray()
    while pos < n:
        b = raw[pos]
        if b == 34:
            return bytes(out), pos + 1
        if b in (10, 13):
            raise ValueError('Unterminated Lua string literal')
        if b == 92:
            pos += 1
            if pos >= n:
                raise ValueError('Truncated Lua escape')
            esc = raw[pos]
            if 48 <= esc <= 57:
                end = pos + 1
                while end < n and end < pos + 3 and 48 <= raw[end] <= 57:
                    end += 1
                val = int(raw[pos:end])
                if val > 255:
                    raise ValueError('Lua decimal escape out of range')
                out.append(val)
                pos = end
            elif esc in _LUA_SIMPLE_ESCAPES:
                out.append(_LUA_SIMPLE_ESCAPES[esc])
                pos += 1
            elif esc == 10:
                out.append(10)
                pos += 1
            elif esc == 13:
                out.append(10)
                pos += 2 if pos + 1 < n and raw[pos + 1] == 10 else 1
            else:
                raise ValueError('Unsupported Lua escape sequence')
        else:
            out.append(b)
            pos += 1
    raise ValueError('Unterminated Lua string literal')


def _skip_lua_ws(raw: bytes, pos: int) -> int:
    n = len(raw)
    while pos < n:
        b = raw[pos]
        if b in (9, 10, 13, 32):
            pos += 1
        elif b == 45 and pos + 1 < n and raw[pos + 1] == 45:
            nl = raw.find(b'\n', pos + 2)
            pos = n if nl == -1 else nl + 1
        else:
            break
    return pos


def _skip_lua_table(raw: bytes, pos: int, max_depth: int = 4) -> int:
    if pos >= len(raw) or raw[pos] != 123:
        raise ValueError('Expected Lua table')
    depth = 0
    n = len(raw)
    while pos < n:
        pos = _skip_lua_ws(raw, pos)
        if pos >= n:
            break
        b = raw[pos]
        if b == 123:
            depth += 1
            if depth > max_depth:
                raise ValueError('Lua table nesting limit exceeded')
            pos += 1
        elif b == 125:
            depth -= 1
            pos += 1
            if depth == 0:
                return pos
        elif b == 34:
            _, pos = unescape_lua_string(raw, pos)
        else:
            pos += 1
    raise ValueError('Unterminated Lua table')


def decode_cbor(data: bytes, *, max_depth: int = MAX_DEPTH, max_entries: int = MAX_ENTRIES,
                keep_top_keys=None):
    """Pure-Python RFC 8949 CBOR decoder with strict depth and entry budgets.

    When ``keep_top_keys`` is provided and the root value is a CBOR map, values
    for top-level keys that do not satisfy ``keep_top_keys(k)`` are validated
    in-place and skipped without allocating containers or consuming kept-entry
    budget (still bounded by ``MAX_SKIP_NODES``).
    """
    buf = memoryview(data)
    n = len(buf)
    pos = 0
    entries = 0
    skipped_nodes = 0

    def read_uint(ai: int) -> int:
        nonlocal pos
        if ai < 24:
            return ai
        if ai == 24:
            if pos + 1 > n:
                raise ValueError('Truncated CBOR uint8')
            val = buf[pos]
            pos += 1
            return val
        if ai == 25:
            if pos + 2 > n:
                raise ValueError('Truncated CBOR uint16')
            val, = struct.unpack_from('!H', buf, pos)
            pos += 2
            return val
        if ai == 26:
            if pos + 4 > n:
                raise ValueError('Truncated CBOR uint32')
            val, = struct.unpack_from('!I', buf, pos)
            pos += 4
            return val
        if ai == 27:
            if pos + 8 > n:
                raise ValueError('Truncated CBOR uint64')
            val, = struct.unpack_from('!Q', buf, pos)
            pos += 8
            return val
        raise ValueError('Invalid CBOR additional info')

    def skip_item(depth: int) -> None:
        nonlocal pos, skipped_nodes
        if pos >= n:
            raise ValueError('Unexpected end of CBOR payload')
        skipped_nodes += 1
        if skipped_nodes > MAX_SKIP_NODES:
            raise ValueError('CBOR skipped-node limit exceeded')
        ib = buf[pos]
        pos += 1
        major = ib >> 5
        ai = ib & 0x1F
        if major in (0, 1):
            read_uint(ai)
            return
        if major in (2, 3):
            if ai == 31:
                if depth >= max_depth:
                    raise ValueError('CBOR depth limit exceeded')
                while True:
                    if pos >= n:
                        raise ValueError('Unterminated indefinite CBOR string')
                    if buf[pos] == 0xFF:
                        pos += 1
                        return
                    skipped_nodes += 1
                    if skipped_nodes > MAX_SKIP_NODES:
                        raise ValueError('CBOR skipped-node limit exceeded')
                    cib = buf[pos]
                    pos += 1
                    if (cib >> 5) != major or (cib & 0x1F) == 31:
                        raise ValueError('Invalid indefinite CBOR string chunk')
                    length = read_uint(cib & 0x1F)
                    if length > n - pos:
                        raise ValueError('Truncated CBOR string chunk')
                    if major == 3:
                        bytes(buf[pos:pos + length]).decode('utf-8')
                    pos += length
            length = read_uint(ai)
            if length > n - pos:
                raise ValueError('Truncated CBOR string')
            if major == 3:
                bytes(buf[pos:pos + length]).decode('utf-8')
            pos += length
            return
        if major == 4:
            if depth >= max_depth:
                raise ValueError('CBOR depth limit exceeded')
            if ai == 31:
                while True:
                    if pos >= n:
                        raise ValueError('Unterminated indefinite CBOR array')
                    if buf[pos] == 0xFF:
                        pos += 1
                        return
                    skip_item(depth + 1)
            count = read_uint(ai)
            if count > n - pos or skipped_nodes + count > MAX_SKIP_NODES:
                raise ValueError('CBOR array exceeds bounds')
            for _ in range(count):
                skip_item(depth + 1)
            return
        if major == 5:
            if depth >= max_depth:
                raise ValueError('CBOR depth limit exceeded')
            if ai == 31:
                while True:
                    if pos >= n:
                        raise ValueError('Unterminated indefinite CBOR map')
                    if buf[pos] == 0xFF:
                        pos += 1
                        return
                    skip_item(depth + 1)
                    skip_item(depth + 1)
            count = read_uint(ai)
            if count > (n - pos) // 2 or skipped_nodes + count > MAX_SKIP_NODES:
                raise ValueError('CBOR map exceeds bounds')
            for _ in range(count):
                skip_item(depth + 1)
                skip_item(depth + 1)
            return
        if major == 6:
            if depth >= max_depth:
                raise ValueError('CBOR depth limit exceeded')
            read_uint(ai)
            skip_item(depth + 1)
            return
        if major == 7:
            if ai in (20, 21, 22, 23):
                return
            if ai in (25, 26, 27):
                fmt, size = {25: ('!e', 2), 26: ('!f', 4), 27: ('!d', 8)}[ai]
                if pos + size > n:
                    raise ValueError('Truncated CBOR float')
                val, = struct.unpack_from(fmt, buf, pos)
                pos += size
                if not math.isfinite(val):
                    raise ValueError('Non-finite CBOR float')
                return
            raise ValueError('Unsupported CBOR simple value')
        raise ValueError('Invalid CBOR major type')

    def decode_item(depth: int):
        nonlocal pos, entries
        if pos >= n:
            raise ValueError('Unexpected end of CBOR payload')
        ib = buf[pos]
        pos += 1
        major = ib >> 5
        ai = ib & 0x1F
        if major == 0:
            return read_uint(ai)
        if major == 1:
            return -1 - read_uint(ai)
        if major in (2, 3):
            if ai == 31:
                if depth >= max_depth:
                    raise ValueError('CBOR depth limit exceeded')
                chunks = bytearray()
                while True:
                    if pos >= n:
                        raise ValueError('Unterminated indefinite CBOR string')
                    if buf[pos] == 0xFF:
                        pos += 1
                        break
                    entries += 1
                    if entries > max_entries:
                        raise ValueError('CBOR entry limit exceeded')
                    cib = buf[pos]
                    pos += 1
                    if (cib >> 5) != major or (cib & 0x1F) == 31:
                        raise ValueError('Invalid indefinite CBOR string chunk')
                    length = read_uint(cib & 0x1F)
                    if length > n - pos:
                        raise ValueError('Truncated CBOR string chunk')
                    chunks.extend(buf[pos:pos + length])
                    pos += length
                raw_bytes = bytes(chunks)
            else:
                length = read_uint(ai)
                if length > n - pos:
                    raise ValueError('Truncated CBOR string')
                raw_bytes = bytes(buf[pos:pos + length])
                pos += length
            return raw_bytes if major == 2 else raw_bytes.decode('utf-8')
        if major == 4:
            if depth >= max_depth:
                raise ValueError('CBOR depth limit exceeded')
            out = []
            if ai == 31:
                while True:
                    if pos >= n:
                        raise ValueError('Unterminated indefinite CBOR array')
                    if buf[pos] == 0xFF:
                        pos += 1
                        break
                    entries += 1
                    if entries > max_entries:
                        raise ValueError('CBOR entry limit exceeded')
                    out.append(decode_item(depth + 1))
            else:
                count = read_uint(ai)
                if count > n - pos or entries + count > max_entries:
                    raise ValueError('CBOR array exceeds bounds')
                entries += count
                for _ in range(count):
                    out.append(decode_item(depth + 1))
            return out
        if major == 5:
            if depth >= max_depth:
                raise ValueError('CBOR depth limit exceeded')
            out = {}
            filtering = depth == 0 and keep_top_keys is not None
            seen_keys = set() if filtering else None
            if ai == 31:
                while True:
                    if pos >= n:
                        raise ValueError('Unterminated indefinite CBOR map')
                    if buf[pos] == 0xFF:
                        pos += 1
                        break
                    k = decode_item(depth + 1)
                    if type(k) not in (int, str, bytes, bool, type(None)):
                        raise ValueError('Unsupported CBOR map key type')
                    if filtering:
                        if k in seen_keys:
                            raise ValueError('Duplicate CBOR map key')
                        seen_keys.add(k)
                        if keep_top_keys(k):
                            entries += 1
                            if entries > max_entries:
                                raise ValueError('CBOR entry limit exceeded')
                            out[k] = decode_item(depth + 1)
                        else:
                            skip_item(depth + 1)
                    else:
                        entries += 1
                        if entries > max_entries:
                            raise ValueError('CBOR entry limit exceeded')
                        if k in out:
                            raise ValueError('Duplicate CBOR map key')
                        out[k] = decode_item(depth + 1)
            else:
                count = read_uint(ai)
                if count > (n - pos) // 2:
                    raise ValueError('CBOR map exceeds bounds')
                if not filtering:
                    if entries + count > max_entries:
                        raise ValueError('CBOR map exceeds bounds')
                    entries += count
                elif count > MAX_SKIP_NODES:
                    raise ValueError('CBOR map exceeds bounds')
                for _ in range(count):
                    k = decode_item(depth + 1)
                    if type(k) not in (int, str, bytes, bool, type(None)):
                        raise ValueError('Unsupported CBOR map key type')
                    if filtering:
                        if k in seen_keys:
                            raise ValueError('Duplicate CBOR map key')
                        seen_keys.add(k)
                        if keep_top_keys(k):
                            entries += 1
                            if entries > max_entries:
                                raise ValueError('CBOR entry limit exceeded')
                            out[k] = decode_item(depth + 1)
                        else:
                            skip_item(depth + 1)
                    else:
                        if k in out:
                            raise ValueError('Duplicate CBOR map key')
                        out[k] = decode_item(depth + 1)
            return out
        if major == 6:
            if depth >= max_depth:
                raise ValueError('CBOR depth limit exceeded')
            read_uint(ai)
            return decode_item(depth + 1)
        if major == 7:
            if ai == 20:
                return False
            if ai == 21:
                return True
            if ai in (22, 23):
                return None
            if ai in (25, 26, 27):
                fmt, size = {25: ('!e', 2), 26: ('!f', 4), 27: ('!d', 8)}[ai]
                if pos + size > n:
                    raise ValueError('Truncated CBOR float')
                val, = struct.unpack_from(fmt, buf, pos)
                pos += size
                if not math.isfinite(val):
                    raise ValueError('Non-finite CBOR float')
                return val
            raise ValueError('Unsupported CBOR simple value')
        raise ValueError('Invalid CBOR major type')

    result = decode_item(0)
    if pos != n:
        raise ValueError('Trailing bytes after CBOR root')
    return result


def parse_database_blobs(raw: bytes) -> dict[str, bytes]:
    """Extract {realm_key: raw_cbor_bytes} from AUCTIONATOR_PRICE_DATABASE (v8 only)."""
    if len(raw) > MAX_BYTES:
        raise ValueError('Auctionator database exceeds byte limit')
    if raw.startswith(b'\xef\xbb\xbf'):
        raw = raw[3:]
    matches = list(_DB_ASSIGN.finditer(raw))
    if len(matches) != 1:
        raise ValueError('Expected single AUCTIONATOR_PRICE_DATABASE table')
    pos = matches[0].end()
    n = len(raw)
    dbversion = None
    blobs: dict[str, bytes] = {}
    seen_keys: set[str] = set()
    while True:
        pos = _skip_lua_ws(raw, pos)
        if pos >= n:
            raise ValueError('Unterminated AUCTIONATOR_PRICE_DATABASE table')
        if raw[pos] == 125:
            break
        if raw[pos] != 91:
            raise ValueError('Expected bracketed Lua table key')
        pos = _skip_lua_ws(raw, pos + 1)
        key_bytes, pos = unescape_lua_string(raw, pos)
        key = key_bytes.decode('utf-8')
        if key in seen_keys:
            raise ValueError('Duplicate AUCTIONATOR_PRICE_DATABASE key')
        seen_keys.add(key)
        pos = _skip_lua_ws(raw, pos)
        if pos >= n or raw[pos] != 93:
            raise ValueError('Expected closing bracket for Lua key')
        pos = _skip_lua_ws(raw, pos + 1)
        if pos >= n or raw[pos] != 61:
            raise ValueError('Expected = after Lua key')
        pos = _skip_lua_ws(raw, pos + 1)
        if pos >= n:
            raise ValueError('Truncated AUCTIONATOR_PRICE_DATABASE entry')
        if key == '__dbversion':
            m = re.match(rb'[0-9]{1,4}\b', raw[pos:pos + 8])
            if not m:
                raise ValueError('Invalid __dbversion value')
            dbversion = int(m[0])
            pos += m.end()
        elif raw[pos] == 34:
            if len(blobs) >= MAX_REALMS:
                raise ValueError('Realm limit exceeded')
            blobs[key], pos = unescape_lua_string(raw, pos)
        elif raw[pos] == 123:
            pos = _skip_lua_table(raw, pos)
        else:
            raise ValueError('Unsupported AUCTIONATOR_PRICE_DATABASE value')
        pos = _skip_lua_ws(raw, pos)
        if pos < n and raw[pos] == 44:
            pos += 1
    if dbversion != 8:
        raise ValueError('Unsupported Auctionator database version')
    return blobs


def select_realm(blobs: dict[str, bytes], realm: str | None, faction: str | None = None) -> str | None:
    if not realm or type(realm) is not str:
        return None
    by_cf: dict[str, list[str]] = {}
    for k in blobs:
        by_cf.setdefault(k.casefold(), []).append(k)

    def match_tier(candidates: list[str]) -> tuple[str | None, bool]:
        matched: list[str] = []
        seen_cf: set[str] = set()
        for cand in candidates:
            cf = cand.casefold()
            if cf in seen_cf:
                continue
            seen_cf.add(cf)
            keys = by_cf.get(cf)
            if not keys:
                continue
            if len(keys) > 1:
                return None, True
            matched.append(keys[0])
        if len(matched) > 1:
            return None, True
        return (matched[0], False) if matched else (None, False)

    def has_faction_split(base: str) -> bool:
        for sep in (' ', '_', '-'):
            for fac in ('Horde', 'Alliance'):
                if f'{base}{sep}{fac}'.casefold() in by_cf:
                    return True
        return False

    compact = realm.replace(' ', '')
    bases = [realm] if compact == realm else [realm, compact]

    if faction in ('Horde', 'Alliance'):
        tier1 = [f'{b}{sep}{faction}' for b in bases for sep in (' ', '_', '-')]
        hit, ambiguous = match_tier(tier1)
        if ambiguous or hit is not None:
            return None if ambiguous else hit

    # Refuse fallback to bare or regional keys when faction-split keys exist for this realm.
    if any(has_faction_split(b) for b in bases):
        return None

    hit, ambiguous = match_tier(bases)
    if ambiguous or hit is not None:
        return None if ambiguous else hit

    # Forever uses RegionalUniqueNamesEnabled() so Auctionator keys its shared AH
    # by regional ruleset (RPPvP, PvP, RP, HC, PvE) matching the realm's suffix.
    tokens = realm.strip().split()
    ruleset = None
    if tokens:
        tail = tokens[-1]
        for rs in REGIONAL_RULESETS:
            if tail.casefold() == rs.casefold():
                ruleset = rs
                break
    if ruleset is None:
        return None
    if faction in ('Horde', 'Alliance'):
        rs_tier = [f'{ruleset}{sep}{faction}' for sep in (' ', '_', '-')]
        hit, ambiguous = match_tier(rs_tier)
        if ambiguous or hit is not None:
            return None if ambiguous else hit
    if has_faction_split(ruleset):
        return None
    hit, ambiguous = match_tier([ruleset])
    return None if ambiguous else hit


def _exact_int(value, lo: int, hi: int) -> int | None:
    if type(value) is int and lo <= value <= hi:
        return value
    if type(value) is float and math.isfinite(value) and value.is_integer():
        iv = int(value)
        if lo <= iv <= hi:
            return iv
    return None


def _item_id(key) -> int | None:
    if type(key) is int and 1 <= key < 2**32:
        return key
    if type(key) is bytes:
        try:
            key = key.decode('ascii')
        except UnicodeDecodeError:
            return None
    if type(key) is str and key.isascii() and re.fullmatch(r'[1-9][0-9]{0,9}', key):
        iv = int(key)
        if iv < 2**32:
            return iv
    return None


def _map_get(mapping: dict, name: str):
    bname = name.encode('ascii')
    has_str = name in mapping
    has_bytes = bname in mapping
    if has_str and has_bytes:
        raise ValueError('Duplicate CBOR field key')
    if has_str:
        return mapping[name]
    if has_bytes:
        return mapping[bname]
    return None


def _day_number(day_key) -> int | None:
    if type(day_key) is int and 0 <= day_key <= MAX_DAY:
        return day_key
    if type(day_key) is bytes:
        try:
            day_key = day_key.decode('ascii')
        except UnicodeDecodeError:
            return None
    if type(day_key) is str and day_key.isascii() and day_key.isdigit() and len(day_key) <= 6:
        iv = int(day_key)
        if iv <= MAX_DAY:
            return iv
    return None


def extract_prices(realm_data, *, now: int | None = None, observed_at: int | None = None,
                   item_ids: set[int] | None = None) -> dict[int, dict]:
    if type(realm_data) is not dict:
        raise ValueError('Expected CBOR map for realm price database')
    ref_ts = now if now is not None else (observed_at if observed_at is not None else int(time.time()))
    current_day = (int(ref_ts) - SCAN_DAY_0) // 86400
    prices: dict[int, dict] = {}
    seen_ids: set[int] = set()
    for raw_key, entry in realm_data.items():
        iid = _item_id(raw_key)
        if iid is None:
            continue
        if iid in seen_ids:
            raise ValueError('Duplicate item ID in price database')
        seen_ids.add(iid)
        if item_ids is not None and iid not in item_ids:
            continue
        if type(entry) is not dict:
            continue
        min_copper = _exact_int(_map_get(entry, 'm'), 1, MAX_COPPER)
        if min_copper is None:
            continue
        days = []
        for bucket_name in ('h', 'l', 'a'):
            bucket = _map_get(entry, bucket_name)
            if type(bucket) is not dict:
                continue
            for day_key in bucket:
                day = _day_number(day_key)
                if day is not None:
                    days.append(day)
        last_day = max(days) if days else None
        age_days = max(0, current_day - last_day) if last_day is not None else None
        prices[iid] = dict(min_copper=min_copper, age_days=age_days, last_day=last_day)
    return prices


def read_file_raw(path: Path) -> tuple[bytes | None, int | None]:
    """Read an Auctionator.lua path strictly bounded; (b'', None) if absent, (None, None) if invalid."""
    try:
        path = ordinary(Path(path))
        if not path.exists():
            return b'', None
        with path.open('rb') as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                    or getattr(info, 'st_file_attributes', 0) & 0x400):
                return None, None
            raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            return None, None
        return raw, int(info.st_mtime)
    except (OSError, ValueError):
        return None, None


def read_raw(export_path: Path) -> tuple[bytes | None, int | None]:
    """Read sibling SavedVariables/Auctionator.lua for an AzerothOperator export path."""
    return read_file_raw(Path(export_path).with_name('Auctionator.lua'))


def file_digest(export_path: Path) -> bytes:
    """Bounded SHA-256 digest for cache-key and TOCTOU verification."""
    raw, _ = read_raw(export_path)
    if raw is None:
        return b'invalid'
    return hashlib.sha256(raw).digest() if raw else b''


def read_prices(export_path: Path, realm: str | None, faction: str | None = None, *,
                now: int | None = None, item_ids: set[int] | None = None,
                raw: bytes | None | object = _UNSET, observed_at: int | None = None) -> dict:
    if raw is _UNSET:
        raw, observed_at = read_raw(export_path)
    if raw is None:
        return dict(status='unavailable', prices={})
    if not raw:
        return dict(status='missing', prices={})
    try:
        blobs = parse_database_blobs(raw)
        key = select_realm(blobs, realm, faction)
        if key is None:
            return dict(status='missing_realm', observed_at=observed_at, prices={})
        keep = (lambda k: _item_id(k) in item_ids) if item_ids is not None else None
        decoded = decode_cbor(
            blobs[key], max_depth=MAX_DEPTH, max_entries=MAX_ENTRIES, keep_top_keys=keep,
        )
        prices = extract_prices(decoded, now=now, observed_at=observed_at, item_ids=item_ids)
        return dict(status='ready', realm_key=key, observed_at=observed_at, prices=prices)
    except (ValueError, UnicodeError, RecursionError):
        return dict(status='unavailable', prices={})
