"""Unit and live-smoke tests for the read-only Auctionator v8 CBOR price reader."""
import os
from pathlib import Path
import struct
import tempfile
import unittest

from tools import auctionator_prices as ap


def _cbor_uint(major: int, value: int) -> bytes:
    prefix = major << 5
    if value < 24:
        return bytes([prefix | value])
    if value < 0x100:
        return bytes([prefix | 24, value])
    if value < 0x10000:
        return bytes([prefix | 25]) + struct.pack('!H', value)
    if value < 0x100000000:
        return bytes([prefix | 26]) + struct.pack('!I', value)
    return bytes([prefix | 27]) + struct.pack('!Q', value)


def _cbor_encode(obj, *, use_bytes_keys=False) -> bytes:
    if obj is None:
        return b'\xf6'
    if obj is False:
        return b'\xf4'
    if obj is True:
        return b'\xf5'
    if type(obj) is int:
        if obj >= 0:
            return _cbor_uint(0, obj)
        return _cbor_uint(1, -1 - obj)
    if type(obj) is float:
        return b'\xfb' + struct.pack('!d', obj)
    if type(obj) is bytes:
        return _cbor_uint(2, len(obj)) + obj
    if type(obj) is str:
        raw = obj.encode('utf-8')
        return _cbor_uint(2 if use_bytes_keys else 3, len(raw)) + raw
    if type(obj) is list:
        return _cbor_uint(4, len(obj)) + b''.join(_cbor_encode(x, use_bytes_keys=use_bytes_keys) for x in obj)
    if type(obj) is dict:
        out = bytearray(_cbor_uint(5, len(obj)))
        for k, v in obj.items():
            out.extend(_cbor_encode(k, use_bytes_keys=use_bytes_keys))
            out.extend(_cbor_encode(v, use_bytes_keys=use_bytes_keys))
        return bytes(out)
    raise TypeError(type(obj))


def _lua_escape(raw: bytes) -> bytes:
    out = bytearray(b'"')
    for b in raw:
        if b == 92:
            out.extend(b'\\\\')
        elif b == 34:
            out.extend(b'\\"')
        elif b == 10:
            out.extend(b'\\n')
        elif b == 13:
            out.extend(b'\\r')
        elif b < 32:
            out.extend(f'\\{b:03d}'.encode('ascii'))
        else:
            out.append(b)
    out.append(34)
    return bytes(out)


class AuctionatorPricesTests(unittest.TestCase):
    def test_lua_unescape_handles_decimal_simple_and_raw_high_bytes(self):
        literal = b'"\\000\\010\\255\\\\\\"\\n\\r\\t\xb9\x80\xff"'
        val, end = ap.unescape_lua_string(literal, 0)
        self.assertEqual(end, len(literal))
        self.assertEqual(val, b'\x00\n\xff\\"\n\r\t\xb9\x80\xff')
        for bad in (b'"\\256"', b'"\\x41"', b'"unterminated', b'"line\nbreak"'):
            with self.assertRaises(ValueError):
                ap.unescape_lua_string(bad, 0)

    def test_cbor_major_types_indefinite_containers_and_bounds(self):
        sample = {'a': [1, -5, True, False, None, 1.5, b'raw'], 'k': 'text'}
        self.assertEqual(ap.decode_cbor(_cbor_encode(sample)), sample)
        # Indefinite array + indefinite map + indefinite byte string
        indef = b'\xbf\x61k\x5f\x42hi\x41!\xff\x61a\x9f\x01\x02\xff\xff'
        self.assertEqual(ap.decode_cbor(indef), {'k': b'hi!', 'a': [1, 2]})
        # Reject depth > MAX_DEPTH, duplicate keys, NaN, trailing bytes, fake huge length
        deep = b'\x81' * (ap.MAX_DEPTH + 1) + b'\x00'
        with self.assertRaises(ValueError):
            ap.decode_cbor(deep)
        dup_map = b'\xa2\x61a\x01\x61a\x02'
        with self.assertRaises(ValueError):
            ap.decode_cbor(dup_map)
        nan_val = b'\xf9\x7e\x00'
        with self.assertRaises(ValueError):
            ap.decode_cbor(nan_val)
        with self.assertRaises(ValueError):
            ap.decode_cbor(b'\x01\x02')
        fake_huge = b'\x9a\x10\x00\x00\x00\x01'
        with self.assertRaises(ValueError):
            ap.decode_cbor(fake_huge)

    def test_parse_v8_dbversion_after_realm_bytes_and_str_cbor_and_regional_ruleset(self):
        realm_payload = {
            '2589': {'m': 450, 'h': {'2507': 500}, 'l': [], 'a': {'2507': 12}},
            '4306': {'m': 1200, 'h': {'2502': 1200}},
            'g:2589:1': {'m': 99999, 'h': {'2507': 99999}},  # suffixed key must be skipped
        }
        for use_bytes in (True, False):
            with self.subTest(use_bytes=use_bytes):
                blob = _cbor_encode(realm_payload, use_bytes_keys=use_bytes)
                lua = (
                    b'\xef\xbb\xbfAUCTIONATOR_CONFIG = { ["x"] = true }\n'
                    b'AUCTIONATOR_PRICE_DATABASE = {\n'
                    b'  ["PvE"] = ' + _lua_escape(blob) + b',\n'
                    b'  ["PvP"] = ' + _lua_escape(_cbor_encode({'2589': {'m': 999}})) + b',\n'
                    b'  ["__dbversion"] = 8,\n'
                    b'}\n'
                )
                now = ap.SCAN_DAY_0 + 2510 * 86400 + 3600
                res = ap.read_prices(Path('unused'), 'CAMWOW US1 Realm 5 PvE', 'Alliance',
                                     now=now, item_ids={2589, 4306}, raw=lua, observed_at=now)
                self.assertEqual(res['status'], 'ready')
                self.assertEqual(res['realm_key'], 'PvE')
                self.assertEqual(res['prices'], {
                    2589: {'min_copper': 450, 'age_days': 3, 'last_day': 2507},
                    4306: {'min_copper': 1200, 'age_days': 8, 'last_day': 2502},
                })
                # Wrong realm/ruleset never falls back to PvP or another faction
                miss = ap.read_prices(Path('unused'), 'UnrelatedRealm', 'Horde',
                                      now=now, raw=lua, observed_at=now)
                self.assertEqual(miss['status'], 'missing_realm')

    def test_non_v8_hardlink_and_oversized_files_fail_closed(self):
        lua_v7 = b'AUCTIONATOR_PRICE_DATABASE = { ["__dbversion"] = 7, ["PvE"] = {} }\n'
        self.assertEqual(ap.read_prices(Path('unused'), 'PvE', raw=lua_v7)['status'], 'unavailable')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            export = root / 'AzerothOperator.lua'
            export.write_bytes(b'')
            self.assertEqual(ap.read_prices(export, 'PvE')['status'], 'missing')
            self.assertEqual(ap.file_digest(export), b'')

            auct = root / 'Auctionator.lua'
            blob = _cbor_encode({'10': {'m': 50, 'h': {'2500': 50}}}, use_bytes_keys=True)
            auct.write_bytes(b'AUCTIONATOR_PRICE_DATABASE = { ["__dbversion"] = 8, ["PvE"] = ' + _lua_escape(blob) + b' }\n')
            self.assertEqual(ap.read_prices(export, 'Realm PvE')['prices'][10]['min_copper'], 50)
            self.assertEqual(len(ap.file_digest(export)), 32)

            # Hardlink fails closed
            os.link(auct, root / 'auct_link.lua')
            self.assertEqual(ap.read_prices(export, 'Realm PvE')['status'], 'unavailable')
            self.assertEqual(ap.file_digest(export), b'invalid')

            # Explicit raw=None (invalid pre-read) must NOT fall back to re-reading disk.
            os.unlink(root / 'auct_link.lua')
            self.assertEqual(ap.read_prices(export, 'Realm PvE', raw=None)['status'], 'unavailable')

    def test_select_realm_rejects_faction_leak_and_case_or_separator_ambiguity(self):
        # Faction-split realm must never leak bare or opposite-faction blob.
        blobs = {'Faerlina-Alliance': b'a', 'Faerlina': b'b'}
        self.assertEqual(ap.select_realm(blobs, 'Faerlina', 'Alliance'), 'Faerlina-Alliance')
        self.assertIsNone(ap.select_realm(blobs, 'Faerlina', 'Horde'))
        self.assertIsNone(ap.select_realm(blobs, 'Faerlina', None))

        # Case-colliding realm keys must fail closed even when one casing matches literally.
        self.assertIsNone(ap.select_realm({'PvE': b'a', 'pve': b'b'}, 'Realm PvE', 'Alliance'))
        self.assertIsNone(ap.select_realm({'Faerlina-Horde': b'a', 'faerlina-horde': b'b'}, 'Faerlina', 'Horde'))

        # Competing separators in the same precedence tier must fail closed.
        self.assertIsNone(ap.select_realm({'Faerlina Horde': b'a', 'Faerlina-Horde': b'b'}, 'Faerlina', 'Horde'))

        # Regional ruleset with faction split refuses bare fallback for missing/other faction.
        self.assertIsNone(ap.select_realm({'PvE-Alliance': b'a', 'PvE': b'b'}, 'Realm PvE', 'Horde'))
        self.assertEqual(ap.select_realm({'PvE-Alliance': b'a', 'PvE': b'b'}, 'Realm PvE', 'Alliance'), 'PvE-Alliance')

    def test_duplicate_mixed_str_bytes_keys_and_skipped_first_duplicate_item_ids_fail_closed(self):
        # Mixed str + bytes field key inside one item entry raises.
        with self.assertRaises(ValueError):
            ap.extract_prices({'10': {'m': 100, b'm': 200}}, now=ap.SCAN_DAY_0 + 100 * 86400)
        # Duplicate item ID where first copy had invalid m still raises.
        with self.assertRaises(ValueError):
            ap.extract_prices({10: {'m': 0}, '10': {'m': 500}}, now=ap.SCAN_DAY_0 + 100 * 86400)

    def test_filtered_streaming_cbor_handles_large_populated_database(self):
        # 3,500 items x 21 days x 3 buckets (>220k scalar entries) must parse cleanly when filtered to item_ids.
        days = {str(2500 + d): 100 + d for d in range(21)}
        db = {str(1000 + i): {'m': 100 + i, 'h': days, 'l': days, 'a': days} for i in range(3500)}
        blob = _cbor_encode(db, use_bytes_keys=True)
        raw = b'AUCTIONATOR_PRICE_DATABASE = { ["__dbversion"] = 8, ["PvE"] = ' + _lua_escape(blob) + b' }\n'
        with tempfile.TemporaryDirectory() as temp:
            export = Path(temp) / 'AzerothOperator.lua'
            res = ap.read_prices(
                export, 'CAMWOW US1 Realm 5 PvE', 'Alliance',
                now=ap.SCAN_DAY_0 + 2525 * 86400,
                item_ids={1005, 4499},
                raw=raw, observed_at=ap.SCAN_DAY_0 + 2525 * 86400,
            )
            self.assertEqual(res['status'], 'ready')
            self.assertEqual(set(res['prices']), {1005, 4499})
            self.assertEqual(res['prices'][1005]['min_copper'], 105)
            self.assertEqual(res['prices'][4499]['age_days'], 5)


if __name__ == '__main__':
    unittest.main()
