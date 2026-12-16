"""Unit and integration tests for Wave 2B: character status, cross-alt stock, sibling add-ons and instance cues."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from shared.snapshots import SnapshotStore
from tools import desk_character as dc
from tools import player_desk as desk
from tools.account_inventory import AccountInventory

ROOT = Path(__file__).resolve().parents[1]


def _base_snapshot(name='Pilot', realm='Home', day=1, *, faction='Alliance', bank=False, extra_sections=None):
    snap = {
        'schema_version': 1,
        'source': 'addon',
        'captured_at': f'2026-01-{day:02d}T12:00:00Z',
        'client': {'family': 'forever', 'variant': 'live', 'build': '70938', 'interface': 16001},
        'character': {'name': name, 'realm': realm},
        'sections': {
            'stats': {'level': 60, 'class': 'MAGE', 'faction': faction},
            'equipment': {},
            'bags': {'0': {'1': {'item_id': 2589, 'count': 4}}},
        },
    }
    if bank:
        snap['sections']['character_bank'] = {'6': {'1': {'item_id': 2589, 'count': 20}}}
    if extra_sections:
        snap['sections'].update(extra_sections)
    return snap


class CharacterSectionsTests(unittest.TestCase):
    def test_saved_instances_projects_utc_resets_and_sorts_lockouts(self):
        snap = _base_snapshot(extra_sections={
            'saved_instances': {
                'coverage': 'updated_cache',
                'update_age_seconds': 15,
                'entries': {
                    '1': {'name': 'Stratholme', 'reset_seconds': 600, 'difficulty_id': 1,
                          'locked': False, 'extended': False, 'is_raid': False, 'max_players': 5},
                    '2': {'name': 'Molten Core', 'reset_seconds': 3600, 'difficulty_id': 9,
                          'difficulty_name': '40 Player', 'locked': True, 'extended': True,
                          'is_raid': True, 'max_players': 40, 'encounter_total': 10,
                          'reported_encounter_progress': 7, 'reported_extension_disabled': False},
                    '3': {'name': 'Blackrock Depths', 'reset_seconds': -1, 'difficulty_id': 1,
                          'locked': True, 'extended': False, 'is_raid': False, 'max_players': 5},
                    '4': {'name': 'Onyxia', 'reset_seconds': 0, 'difficulty_id': 9,
                          'locked': True, 'extended': False, 'is_raid': True, 'max_players': 40},
                },
            },
            'saved_world_bosses': {
                'coverage': 'updated_cache',
                'update_age_seconds': 15,
                'entries': {
                    '1': {'name': 'Azuregos', 'reset_seconds': 1800},
                    '2': {'name': 'Kazzak', 'reset_seconds': -1},
                },
            },
        })
        out = dc.saved_instances_summary(snap)
        self.assertTrue(out['observed'])
        self.assertEqual(out['update_age_seconds'], 15)
        self.assertFalse(out['current_lockout_verified'])
        self.assertEqual([e['name'] for e in out['entries']], ['Onyxia', 'Molten Core', 'Blackrock Depths', 'Stratholme'])
        self.assertEqual(out['entries'][0]['resets_at'], '2026-01-01T12:00:00Z')
        self.assertEqual(out['entries'][1]['resets_at'], '2026-01-01T13:00:00Z')
        self.assertEqual((out['entries'][1]['encounter_progress'], out['entries'][1]['num_encounters']), (7, 10))
        self.assertEqual(out['entries'][1]['difficulty'], '40 Player')
        self.assertTrue(out['entries'][1]['extended'])
        self.assertIsNone(out['entries'][2]['resets_at'])
        self.assertEqual(out['entries'][2]['difficulty'], '5 Player')
        self.assertTrue(out['world_bosses_observed'])
        self.assertEqual(out['world_bosses'][0]['resets_at'], '2026-01-01T12:30:00Z')
        self.assertIsNone(out['world_bosses'][1]['resets_at'])

        absent = dc.saved_instances_summary(_base_snapshot())
        self.assertFalse(absent['observed'])
        self.assertEqual(absent['entries'], [])

    def test_reputation_labels_sorting_headers_and_special_kinds(self):
        snap = _base_snapshot(extra_sections={
            'reputation': {
                'coverage': 'visible_faction_rows_only',
                'entries': {
                    '10': {'name': 'Classic', 'header': True, 'reaction': 4, 'standing': 0, 'threshold': 0, 'next_threshold': 3000},
                    '11': {'name': 'Empty Header', 'is_header': True},
                    '72': {'name': 'Stormwind', 'kind': 'standard', 'account_wide': False,
                           'reaction': 6, 'standing': 15000, 'threshold': 9000, 'next_threshold': 21000},
                    '47': {'name': 'Ironforge', 'kind': 'standard', 'account_wide': False,
                           'reaction': 8, 'standing': 42000, 'threshold': 42000, 'next_threshold': 42000},
                    '529': {'name': 'Argent Dawn', 'kind': 'standard', 'account_wide': False,
                            'reaction': 5, 'standing': 6000, 'threshold': 3000, 'next_threshold': 9000,
                            'watched': True},
                    '87': {'name': 'Bloodsail Buccaneers', 'kind': 'standard', 'account_wide': False,
                           'reaction': 1, 'standing': -18000, 'threshold': -42000, 'next_threshold': -6000,
                           'at_war': True},
                    '999': {'name': 'Broken Range', 'kind': 'standard', 'account_wide': False,
                            'reaction': 4, 'standing': 5, 'threshold': 10, 'next_threshold': 5},
                },
            }
        })
        out = dc.reputation_summary(snap)
        self.assertTrue(out['observed'])
        names = [r['name'] for r in out['entries']]
        self.assertNotIn('Classic', names)
        self.assertNotIn('Empty Header', names)
        self.assertEqual(names, ['Argent Dawn', 'Ironforge', 'Stormwind', 'Broken Range', 'Bloodsail Buccaneers'])
        by_name = {r['name']: r for r in out['entries']}
        self.assertEqual(by_name['Ironforge']['standing_label'], 'Exalted')
        self.assertTrue(by_name['Ironforge']['capped'])
        self.assertEqual(by_name['Ironforge']['pct'], 100.0)
        self.assertEqual(by_name['Stormwind']['standing_label'], 'Honored')
        self.assertEqual(by_name['Stormwind']['pct'], 50.0)
        self.assertEqual(by_name['Bloodsail Buccaneers']['standing_label'], 'Hated')
        self.assertTrue(by_name['Bloodsail Buccaneers']['at_war'])
        self.assertAlmostEqual(by_name['Bloodsail Buccaneers']['pct'], 66.7, places=1)
        self.assertIsNone(by_name['Broken Range']['pct'])

    def test_mail_summary_funds_attachments_bounds_and_privacy(self):
        snap = _base_snapshot(extra_sections={
            'stats': {'level': 60, 'class': 'MAGE', 'faction': 'Alliance', 'new_mail_indicator': True},
            'mail_funds': {
                'coverage': 'loaded_inbox_funds',
                'loaded_messages': 3,
                'total_messages': 5,
                'messages': {
                    '1': {'status': 'reported', 'money_copper': 12500, 'cod_copper': 0},
                    '2': {'status': 'reported', 'money_copper': 500, 'cod_copper': 2000},
                    '3': {'status': 'unavailable'},
                },
            },
            'mail_attachments': {
                'coverage': 'loaded_inbox_attachments',
                'loaded_messages': 3,
                'total_messages': 5,
                'messages': {
                    '1': {str(i): {'kind': 'item', 'item_id': 2589, 'count': 2} for i in range(1, 17)},
                    '2': {str(i): {'kind': 'item', 'item_id': 4306, 'count': 1} for i in range(1, 17)},
                    '3': {
                        '1': {'kind': 'item', 'item_id': 4338, 'count': 5},
                        '2': {'kind': 'currency', 'currency_id': 100, 'count': 3},
                        '3': {'kind': 'unknown'},
                    },
                },
            },
        })
        out = dc.mail_summary(snap)
        self.assertTrue(out['new_mail_indicator'])
        self.assertFalse(out['available_stock'])
        self.assertEqual(out['funds'], {
            'observed': True, 'copper': 13000, 'cod_copper': 2000,
            'loaded_messages': 3, 'total_messages': 5, 'unloaded_messages': 2,
            'reported_messages': 2, 'unavailable_messages': 1,
        })
        att = out['attachments']
        self.assertTrue(att['observed'])
        self.assertEqual((att['item_slots'], att['item_quantity']), (33, 53))
        self.assertEqual((att['currency_slots'], att['unknown_attachments'], att['count']), (1, 1, 35))
        self.assertEqual(att['unloaded_messages'], 2)
        self.assertEqual(len(att['items']), 32)
        self.assertTrue(att['truncated'])
        self.assertNotIn('sender', att['items'][0])
        self.assertNotIn('days_left', att['items'][0])
        # Explicit sender/subject privacy check: raw mail sender and subject must never be surfaced.
        snap_priv = _base_snapshot(extra_sections={
            'mail_attachments': {
                'loaded_messages': 1, 'total_messages': 1,
                'messages': {'1': {'1': {'kind': 'item', 'item_id': 2589, 'count': 1, 'sender': 'PrivateAlt', 'subject': 'Secret'}}},
            },
        })
        blob_priv = json.dumps(dc.mail_summary(snap_priv))
        self.assertNotIn('PrivateAlt', blob_priv)
        self.assertNotIn('Secret', blob_priv)

    def test_durability_summary_percentages_damaged_and_repair_quote(self):
        snap = _base_snapshot(extra_sections={
            'equipment_durability': {
                'coverage': 'readable_equipped_slots_only',
                'entries': {
                    '1': {'current': 60, 'maximum': 60},
                    '5': {'current': 50, 'maximum': 100},
                    '16': {'current': 0, 'maximum': 80},
                },
            },
            'durability_alerts': {'main_hand': 'broken'},
            'repair_quote': {'copper': 42310},
        })
        out = dc.durability_summary(snap)
        self.assertTrue(out['observed'])
        self.assertEqual(out['observed_slots'], 3)
        self.assertEqual(out['lowest_pct'], 0.0)
        self.assertEqual(out['average_pct'], 50.0)
        self.assertEqual(out['broken_count'], 1)
        self.assertEqual([d['slot'] for d in out['damaged_slots']], [16, 5])
        self.assertTrue(out['damaged_slots'][0]['broken'])
        self.assertEqual(out['repair_quote_copper'], 42310)
        self.assertEqual(out['alerts'], {'main_hand': 'broken'})

    def test_enchants_audit_permanent_weapon_holdable_and_no_link_leak(self):
        catalogue = {
            'enchants': [
                {'effectId': 66, 'name': 'Enchant Boots - Minor Stamina', 'type': 10},
                {'effectId': 66, 'name': 'Enchant Bracer - Minor Stamina', 'type': 6},
                {'effectId': 1900, 'name': 'Enchant Weapon - Crusader', 'type': 13},
            ],
            'consumables': [
                {'id': 20749, 'name': 'Brilliant Wizard Oil', 'temporaryEnchant': {'effectId': 2628}},
            ],
        }
        names = dc.enchant_name_map(catalogue)
        snap = _base_snapshot(extra_sections={
            'equipment': {
                '5': {'item_id': 100, 'link': '|cff0070dd|Hitem:100:0:0:0:0:0:0:0:60|h[Plain Chest]|h|r', 'guid': 'SECRET_GUID'},
                '8': {'item_id': 101, 'link': '|cff0070dd|Hitem:101:66:0:0:0:0:0:0:60|h[Stam Boots]|h|r'},
                '9': {'item_id': 102, 'link': '|cnIQ3:|Hitem:102::0:0:0:0:0:0:60|h[Bare Wrists]|h|r'},
                '10': {'item_id': 103, 'link': 'item:103'},
                '15': {'item_id': 104},
                '16': {'item_id': 105, 'link': '|cffa335ee|Hitem:105:1900:0:0:0:0:0:0:60|h[Blade]|h|r'},
                '17': {'item_id': 106, 'equip_location': 'INVTYPE_HOLDABLE', 'link': '|cff0070dd|Hitem:106:0:0:0:0:0:0:0:60|h[Orb]|h|r'},
            },
            'weapon_enchants': {
                'coverage': 'public_weapon_enchant_lists',
                'hands': {
                    'main_hand': {'entries': {
                        '1': {'has_enchant': True, 'enchant_type': 'temporary', 'enchant_id': 2628,
                              'charges': 0, 'remaining_milliseconds': 1800000},
                        '2': {'has_enchant': False, 'enchant_type': 'none'},
                    }},
                    'off_hand': {'entries': {}},
                },
            },
        })
        out = dc.enchants_audit(snap, enchant_names=names)
        self.assertTrue(out['advisory_only'])
        self.assertFalse(out['bis_assumed'])
        serialized = json.dumps(out)
        self.assertNotIn('SECRET_GUID', serialized)
        self.assertNotIn('|Hitem:', serialized)
        perm = out['permanent_audit']
        self.assertEqual([e['slot'] for e in perm['enchanted']], [8, 16])
        self.assertEqual(perm['enchanted'][0]['name'], 'Enchant Boots - Minor Stamina')
        self.assertEqual(perm['enchanted'][1]['name'], 'Enchant Weapon - Crusader')
        self.assertEqual([m['slot'] for m in perm['missing']], [5, 9])
        self.assertEqual([u['slot'] for u in perm['unknown']], [10, 15])
        self.assertEqual([n['slot'] for n in perm['not_enchantable']], [17])
        we = out['weapon_enchants']
        self.assertTrue(we['observed'])
        self.assertTrue(we['hands']['main_hand']['observed'])
        self.assertFalse(we['hands']['ranged']['observed'])
        self.assertEqual(we['hands']['main_hand']['active'][0]['name'], 'Brilliant Wizard Oil')
        self.assertEqual(we['hands']['main_hand']['active'][0]['expires_at'], '2026-01-01T12:30:00Z')


class AccountStockTests(unittest.TestCase):
    def test_readonly_cross_alt_lookup_and_separated_last_character_bank(self):
        with TemporaryDirectory(dir=ROOT) as temp:
            base = Path(temp)
            store = SnapshotStore(base / 'snaps')
            db = base / 'inventory.sqlite'
            inv = AccountInventory(db)

            # Pilot day 1 with bank open, day 3 with bank closed (retains day 1 bank separately).
            p_bank = _base_snapshot('Pilot', 'Home', day=1, bank=True)
            p_bank['sections']['character_bank'] = {'6': {'1': {'item_id': 2589, 'count': 20, 'link': 'item:2589:0'}}}
            inv.ingest(store.root, 'owner', store.ingest(p_bank))

            p_now = _base_snapshot('Pilot', 'Home', day=3, bank=False)
            p_now_id = store.ingest(p_now)
            inv.ingest(store.root, 'owner', p_now_id)

            # Same-realm alt with bags, mail (item + currency + unknown), and historical bank.
            alt_bank = _base_snapshot('Mule', 'Home', day=1, bank=True)
            alt_bank['sections']['character_bank'] = {'6': {'1': {'item_id': 2589, 'count': 40}}}
            inv.ingest(store.root, 'owner', store.ingest(alt_bank))

            alt_now = _base_snapshot('Mule', 'Home', day=2, bank=False, extra_sections={
                'bags': {'0': {'1': {'item_id': 2589, 'count': 12}, '2': {'item_id': 99999, 'count': 5}}},
                'mail_attachments': {
                    'coverage': 'loaded_inbox_attachments', 'loaded_messages': 1, 'total_messages': 1,
                    'messages': {'1': {
                        '1': {'kind': 'item', 'item_id': 2589, 'count': 6},
                        '2': {'kind': 'currency', 'currency_id': 50, 'count': 1},
                        '3': {'kind': 'unknown'},
                    }},
                },
                'account_bank': {'13': {'1': {'item_id': 2589, 'count': 100}}},
            })
            inv.ingest(store.root, 'owner', store.ingest(alt_now))

            # Other account and other variant must never appear.
            other_acc = _base_snapshot('Stranger', 'Home', day=2)
            inv.ingest(store.root, 'other', store.ingest(other_acc))
            ptr = _base_snapshot('TestAlt', 'Home', day=2)
            ptr['client']['variant'] = 'ptr'
            inv.ingest(store.root, 'owner', store.ingest(ptr))

            before_bytes = db.read_bytes()
            fixed_now = datetime(2026, 1, 4, 12, 0, 0, tzinfo=timezone.utc)
            out = dc.account_stock(db, 'owner', p_now, p_now_id, relevant_ids=[2589], now=fixed_now)
            digest = dc.account_inventory_digest(db, 'owner')
            self.assertEqual(db.read_bytes(), before_bytes)
            self.assertEqual(len(digest), 32)
            self.assertNotEqual(digest, b'\x00' * 32)

            self.assertTrue(out['available'])
            self.assertFalse(out['live'])
            self.assertFalse(out['mail_is_available_stock'])
            self.assertEqual((out['character_count'], out['alt_count']), (2, 1))
            bank = out['lastCharacterBank']
            self.assertIsNotNone(bank)
            self.assertFalse(bank['current'])
            self.assertFalse(bank['available_stock'])
            self.assertFalse(bank['observed_in_latest_capture'])
            self.assertEqual(bank['captured_at'], '2026-01-01T12:00:00Z')
            self.assertEqual(bank['age_seconds'], 3 * 86400)
            self.assertEqual(bank['total_quantity'], 20)
            self.assertEqual(bank['items'][0]['id'], 2589)

            self.assertEqual(list(out['altStock'].keys()), ['2589'])
            rows = out['altStock']['2589']
            by_loc = {r['location']: r for r in rows}
            self.assertEqual(set(by_loc), {'bags', 'mail', 'last_observed_character_bank'})
            self.assertEqual(by_loc['bags']['count'], 12)
            self.assertTrue(by_loc['bags']['available_stock'])
            self.assertFalse(by_loc['bags']['historical'])
            self.assertEqual(by_loc['mail']['count'], 6)
            self.assertFalse(by_loc['mail']['available_stock'])
            self.assertEqual(by_loc['last_observed_character_bank']['count'], 40)
            self.assertTrue(by_loc['last_observed_character_bank']['historical'])
            self.assertFalse(by_loc['last_observed_character_bank']['available_stock'])
            self.assertEqual(by_loc['last_observed_character_bank']['captured_at'], '2026-01-01T12:00:00Z')
            self.assertEqual(out['sharedBankStock'], {'2589': 100})

            blob = json.dumps(out)
            self.assertNotIn('Stranger', blob)
            self.assertNotIn('TestAlt', blob)
            self.assertNotIn('item:2589', blob)
            self.assertNotIn(str(base), blob)

        # Non-Path / missing DB degrades cleanly.
        self.assertFalse(dc.account_stock(Mock(), 'owner', _base_snapshot(), 'a' * 64)['available'])
        self.assertEqual(dc.account_inventory_digest(Mock(), 'owner'), b'\x00' * 32)


class SiblingAddonsAndCuesTests(unittest.TestCase):
    def test_sibling_addons_folder_account_char_override_and_hardlink_rejection(self):
        with TemporaryDirectory(dir=ROOT) as temp:
            client = Path(temp) / '_forever_'
            addons = client / 'Interface' / 'AddOns'
            for folder in ('Questie', 'DBM-Core', 'DBM-Classic', 'Baganator', 'OpenMap'):
                (addons / folder).mkdir(parents=True)
            acc = client / 'WTF' / 'Account' / 'ACC'
            sv = acc / 'SavedVariables'
            sv.mkdir(parents=True)
            export = sv / 'AzerothOperator.lua'
            export.write_bytes(b'')
            snap = _base_snapshot('Pilot', 'Home')

            # 1. No AddOns.txt -> installed detected, enabled=None (never guessed True).
            no_txt = dc.detect_sibling_addons(export, snap)
            self.assertTrue(no_txt['available'])
            self.assertFalse(no_txt['addonsTxtObserved'])
            self.assertEqual(no_txt['installed'], ['Baganator', 'DBM', 'OpenMap', 'Questie'])
            self.assertEqual(no_txt['enabled'], [])
            self.assertIsNone(no_txt['detected']['Questie']['enabled'])
            self.assertNotIn(temp, json.dumps(no_txt))

            # 2. Account-level AddOns.txt + Forever numeric server folder character override.
            (acc / 'AddOns.txt').write_text(
                'Questie: enabled\nDBM-Core: enabled\nDBM-Classic: enabled\nBaganator: disabled\nBigWigs: enabled\n',
                encoding='utf-8',
            )
            char_dir = acc / '91' / 'Pilot-Home'
            char_dir.mkdir(parents=True)
            (char_dir / 'AddOns.txt').write_text(
                'DBM-Core: disabled\nBaganator: enabled\n',
                encoding='utf-8',
            )
            merged = dc.detect_sibling_addons(export, snap)
            self.assertTrue(merged['addonsTxtObserved'])
            self.assertEqual(merged['enabled'], ['Baganator', 'Questie'])
            self.assertFalse(merged['detected']['DBM']['enabled'])
            self.assertFalse(merged['detected']['BigWigs']['installed'])
            self.assertFalse(merged['detected']['BigWigs']['enabled'])
            self.assertIsNone(merged['detected']['OpenMap']['enabled'])

            # 3. Oversized (> 128 KiB) AddOns.txt fails closed.
            (acc / 'AddOns.txt').write_bytes(b'Questie: enabled\n' + b'#' * (128 * 1024 + 10))
            (char_dir / 'AddOns.txt').unlink()
            oversized = dc.detect_sibling_addons(export, snap)
            self.assertFalse(oversized['addonsTxtObserved'])
            self.assertEqual(oversized['enabled'], [])

            # 4. Hardlinked AddOns.txt fails closed.
            (acc / 'AddOns.txt').write_text('Questie: enabled\n', encoding='utf-8')
            os.link(acc / 'AddOns.txt', Path(temp) / 'hardlink.txt')
            hardlinked = dc.detect_sibling_addons(export, snap)
            self.assertFalse(hardlinked['addonsTxtObserved'])

            # 5. Symlink/reparse rejection via ordinary().
            with patch.object(dc, 'ordinary', side_effect=ValueError('Linked paths are not supported')):
                blocked = dc.detect_sibling_addons(export, snap)
            self.assertFalse(blocked['available'])
            self.assertEqual(blocked['installed'], [])

    def test_instance_cues_loader_sha_pinning_and_validation(self):
        valid = {
            'schema_version': 1,
            'instances': {
                '2677': {
                    'name': 'Blackwing Lair',
                    'kind': 'raid',
                    'level_range': [60, 60],
                    'max_players': 40,
                    'cues': [
                        {
                            'id': 'bwl-nefarian-cloak',
                            'role': 'all',
                            'boss': 'Nefarian',
                            'action': 'Equip Onyxia Scale Cloak before Shadow Flame.',
                            'prep_item_ids': [15138],
                        }
                    ],
                }
            },
        }
        with TemporaryDirectory(dir=ROOT) as temp:
            cues_file = Path(temp) / 'instance-cues.json'
            raw = json.dumps(valid, sort_keys=True, separators=(',', ':')).encode('utf-8')
            cues_file.write_bytes(raw)
            sha = hashlib.sha256(raw).hexdigest()

            loaded = dc.instance_cues(cues_file, expected_sha256=sha)
            self.assertTrue(loaded['available'])
            self.assertEqual(loaded['sha256'], sha)
            self.assertEqual(loaded['instances']['2677']['name'], 'Blackwing Lair')
            self.assertEqual(dc.instance_cues_digest(cues_file, expected_sha256=sha), bytes.fromhex(sha))

            # Checksum mismatch fails closed.
            with self.assertRaisesRegex(ValueError, 'checksum'):
                dc.load_instance_cues(cues_file, expected_sha256='0' * 64)
            self.assertFalse(dc.instance_cues(cues_file, expected_sha256='0' * 64)['available'])
            self.assertEqual(dc.instance_cues_digest(cues_file, expected_sha256='0' * 64), b'\x00' * 32)

            # Invalid schema / duplicate keys / NaN / hardlink fail closed.
            bad = Path(temp) / 'bad.json'
            bad.write_text('{"schema_version":1,"instances":{"2677":{"name":"X","kind":"pvp","level_range":[60,60],"max_players":40,"cues":[]}}}', encoding='utf-8')
            with self.assertRaises(ValueError):
                dc.load_instance_cues(bad, expected_sha256=None)

            os.link(cues_file, Path(temp) / 'cues-hardlink.json')
            with self.assertRaises(ValueError):
                dc.load_instance_cues(cues_file, expected_sha256=None)

    def test_publish_cache_invalidates_on_siblings_cues_and_db_and_catches_toctou(self):
        with TemporaryDirectory(dir=ROOT) as temp:
            root = Path(temp)
            client = root / '_forever_'
            addons = client / 'Interface' / 'AddOns'
            (addons / 'Questie').mkdir(parents=True)
            acc = client / 'WTF' / 'Account' / 'ACC'
            sv = acc / 'SavedVariables'
            sv.mkdir(parents=True)
            export = sv / 'AzerothOperator.lua'
            export.write_bytes(b'')
            (acc / 'AddOns.txt').write_text('Questie: enabled\n', encoding='utf-8')

            store = SnapshotStore(root / 'snaps')
            db = root / 'inventory.sqlite'
            inv = AccountInventory(db)
            snap = _base_snapshot('Pilot', 'Home', day=1)
            snap_id = store.ingest(snap)
            inv.ingest(store.root, 'owner', snap_id)

            cues_file = root / 'instance-cues.json'
            cues_file.write_text(json.dumps({
                'schema_version': 1,
                'instances': {'2437': {'name': 'Ragefire Chasm', 'kind': 'dungeon', 'level_range': [13, 18],
                                       'max_players': 5, 'cues': [{'id': 'rfc-pull', 'role': 'tank', 'action': 'Pull patrols back.'}]}},
            }), encoding='utf-8')

            source = Mock(config={'account_key': 'owner'}, export=export, database=db, root=store.root)
            source.select.return_value = {'snapshot_id': snap_id, 'snapshot': snap}
            fake_report = lambda *a: {'crafts': {'recipes': [], 'components': [], 'offers': {}}}

            with patch.object(desk, 'OUTPUT', root / 'desk.html'), \
                    patch.object(desk.refresh_owned, '_private'), \
                    patch.object(desk, 'build', side_effect=fake_report) as build_mock, \
                    patch.object(desk, 'reference_state', return_value=b''), \
                    patch.object(desk.atlas_materials, 'reference', return_value=b''), \
                    patch.object(desk.fight_meter, 'read', return_value=b''), \
                    patch.object(desk.spell_gear, 'read_rewards', return_value=b''), \
                    patch.object(dc, 'INSTANCE_CUES_PATH', cues_file), \
                    patch.object(dc, 'INSTANCE_CUES_SHA256', None), \
                    patch('builtins.print'):
                self.assertEqual(desk.publish(source, True)['status'], 'updated')
                self.assertEqual(desk.publish(source, True)['status'], 'unchanged')
                self.assertEqual(build_mock.call_count, 1)

                # Changing AddOns.txt invalidates cache.
                (acc / 'AddOns.txt').write_text('Questie: disabled\n', encoding='utf-8')
                self.assertEqual(desk.publish(source, True)['status'], 'updated')
                self.assertEqual(build_mock.call_count, 2)

                # Changing instance-cues.json invalidates cache.
                cues_file.write_text(json.dumps({
                    'schema_version': 1,
                    'instances': {'2437': {'name': 'Ragefire Chasm', 'kind': 'dungeon', 'level_range': [13, 18],
                                           'max_players': 5, 'cues': [{'id': 'rfc-pull', 'role': 'tank', 'action': 'LoS casters around corners.'}]}},
                }), encoding='utf-8')
                self.assertEqual(desk.publish(source, True)['status'], 'updated')
                self.assertEqual(build_mock.call_count, 3)

                # Updating inventory.sqlite (new alt) invalidates cache.
                alt_snap = _base_snapshot('Mule', 'Home', day=2)
                inv.ingest(store.root, 'owner', store.ingest(alt_snap))
                self.assertEqual(desk.publish(source, True)['status'], 'updated')
                self.assertEqual(build_mock.call_count, 4)

                # TOCTOU: mutating AddOns.txt during build() aborts publication.
                def tamper(*a):
                    (acc / 'AddOns.txt').write_text('Questie: enabled\n', encoding='utf-8')
                    return fake_report(*a)
                with patch.object(desk, 'build', side_effect=tamper), self.assertRaisesRegex(ValueError, 'Capture changed'):
                    desk.publish(source, False)

    def test_sibling_addons_does_not_bleed_character_overrides_across_realms(self):
        with TemporaryDirectory(dir=ROOT) as temp:
            client = Path(temp) / '_forever_'
            (client / 'Interface' / 'AddOns' / 'Questie').mkdir(parents=True)
            acc = client / 'WTF' / 'Account' / 'ACC'
            sv = acc / 'SavedVariables'
            sv.mkdir(parents=True)
            export = sv / 'AzerothOperator.lua'
            export.write_bytes(b'')
            (acc / 'AddOns.txt').write_text('Questie: enabled\n', encoding='utf-8')
            # Same character name on a DIFFERENT realm has Questie disabled.
            other_char = acc / 'OtherRealm-PvP' / 'Pilot'
            other_char.mkdir(parents=True)
            (other_char / 'AddOns.txt').write_text('Questie: disabled\n', encoding='utf-8')
            out = dc.detect_sibling_addons(export, _base_snapshot('Pilot', 'Home', day=1))
            self.assertEqual(out['detected']['Questie']['enabled'], True)


if __name__ == '__main__':
    unittest.main()
