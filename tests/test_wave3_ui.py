"""Regression tests for Wave 3 UI panels and Collections/PvP character summary."""
import json
import unittest

from tests.test_desk_models import js
from tools import desk_character as dc, upgrade_finder as u


class Wave3CollectionsPvpAndUiTests(unittest.TestCase):
    def test_collections_pvp_summary_bounds_and_privacy(self):
        snap = dict(
            captured_at='2026-01-01T12:00:00Z',
            character=dict(name='Pilot', realm='Home'),
            client=dict(family='forever', variant='live', build='70938', interface=16001),
            sections=dict(
                stats={'level': 40, 'class': 'WARRIOR', 'faction': 'Alliance'},
                mount_collection=dict(
                    catalogue_count=4,
                    entries={
                        '1': dict(name='Brown Horse <img src=x onerror=1>', spell_id=458, usable=True, favorite=True),
                        '2': dict(name='Swift Steed', spell_id=23229, usable=False, favorite=False),
                    },
                ),
                toy_collection_view=dict(
                    coverage='filtered_journal',
                    displayed_count=2,
                    entries={
                        '10': dict(name='Toy A', collected=True, favorite=True),
                        '11': dict(name='Toy B', collected=False, favorite=False),
                    },
                ),
                player_pvp_progression=dict(
                    coverage='reported_pvp_rank_faction',
                    faction_id=2800,
                    rank=4,
                    rank_points=250,
                    next_rank_threshold=1000,
                    max_rank=14,
                    current_week_max_rank=6,
                    reported_season_id=2,
                ),
                battlefield_queue_slots=dict(
                    coverage='reported_battlefield_queue_slots',
                    reported_slot_count=3,
                    entries={
                        '1': dict(reported_status='queued'),
                        '2': dict(reported_status='none'),
                        '3': dict(reported_status='active'),
                    },
                ),
            ),
        )
        summary = dc.collections_pvp_summary(snap)
        self.assertTrue(summary['mounts']['observed'])
        self.assertEqual(summary['mounts']['collected_count'], 2)
        self.assertEqual(summary['mounts']['usable_count'], 1)
        self.assertEqual(summary['mounts']['favorite_count'], 1)
        self.assertTrue(summary['toys']['observed'])
        self.assertEqual((summary['toys']['collected_count'], summary['toys']['displayed_count']), (1, 2))
        self.assertTrue(summary['pvp']['observed'])
        self.assertEqual((summary['pvp']['rank'], summary['pvp']['current_week_max_rank']), (4, 6))
        self.assertTrue(summary['battlefield_queues']['observed'])
        self.assertEqual(summary['battlefield_queues']['active_count'], 2)

        # Absent sections degrade cleanly with observed=False.
        empty = dc.collections_pvp_summary(dict(sections={}))
        self.assertFalse(empty['mounts']['observed'])
        self.assertFalse(empty['toys']['observed'])
        self.assertFalse(empty['pvp']['observed'])
        self.assertFalse(empty['battlefield_queues']['observed'])

        # Edge cases: Unicode digit key, 200-byte mount name, negative PvP rank.
        long_name = 'A' * 200
        edge = dc.collections_pvp_summary(dict(sections=dict(
            mount_collection=dict(catalogue_count=1, entries={'²': dict(name=long_name, spell_id=1, usable=True, favorite=False)}),
            player_pvp_progression=dict(rank=-1),
            battlefield_queue_slots=dict(reported_slot_count=1, entries={'²': dict(reported_status='queued')}),
        )))
        self.assertEqual(edge['mounts']['sample'][0]['name'], long_name)
        self.assertIsNone(edge['mounts']['sample'][0]['id'])
        self.assertFalse(edge['pvp']['observed'])
        self.assertIsNone(edge['battlefield_queues']['slots'][0]['slot'])

    def test_wave3_ui_helpers_escape_xss_and_hide_when_empty(self):
        payload = dict(
            healthy=dict(worldCacheOk=True, areaTableOk=True, dungeonTableOk=True, warnings=[]),
            degraded=dict(worldCacheOk=False, areaTableOk=True, dungeonTableOk=False,
                          warnings=['world_cache_missing', 'dungeon_table_checksum_or_format_mismatch']),
            flight=dict(
                advisory=True,
                label='Advisory flight-path suggestion; verify discovered flight points in game',
                originZone='Elwynn <script>',
                destinationZone='Westfall',
                originHub=dict(npcId=352, name='Dungar <img onerror=1>', zone='Stormwind City', inZone=False),
                destinationHub=dict(npcId=523, name='Thor', zone='Westfall', inZone=True),
                continentMatch=True,
                mapPin=dict(command='/tway #1453 71.29 72.23 Flight Master'),
            ),
            roleMetrics=dict(
                tank=u.tank_metrics({'ITEM_MOD_STAMINA_SHORT': 100, 'RESISTANCE0_NAME': 2000}, 40),
                healer=u.healer_metrics({'ITEM_MOD_SPELL_HEALING_DONE_SHORT': 150, 'ITEM_MOD_MANA_REGENERATION_SHORT': 20}, 40),
            ),
            collections_pvp=dc.collections_pvp_summary(dict(sections=dict(
                mount_collection=dict(catalogue_count=2, entries={'1': dict(name='Horse <b>', spell_id=1, usable=True, favorite=True)}),
                player_pvp_progression=dict(rank=3, rank_points=50, next_rank_threshold=200, max_rank=14),
                battlefield_queue_slots=dict(reported_slot_count=2, entries={'1': dict(reported_status='queued'), '2': dict(reported_status='none')}),
            ))),
        )
        res = js('referenceHealthBanner', 'character()', """(()=>{
          globalThis.L = 40;
          globalThis.esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
          globalThis.fmt = n => n == null ? '—' : String(Number(Number(n).toFixed(2)));
          globalThis.tag = v => `<span>${esc(v)}</span>`;
          globalThis.btn = (l, a) => `<button data-act="${a}">${esc(l)}</button>`;
          globalThis.referenceWarningText = {
            world_cache_missing: 'Pinned world cache is missing.',
            dungeon_table_checksum_or_format_mismatch: 'Optional QuestieDB dungeon table checksum changed.',
          };
          globalThis.data = {referenceHealth: d.healthy, roleMetrics: d.roleMetrics, character: {collections_pvp: d.collections_pvp}};
          const bannerHealthy = referenceHealthBanner();
          data.referenceHealth = d.degraded;
          const bannerDegraded = referenceHealthBanner();
          const flightHtml = flightSuggestionCard(d.flight, 'copyFlightRoute');
          const tankHtml = roleMetricsCard('tank');
          const healerHtml = roleMetricsCard('healer');
          const meleeHtml = roleMetricsCard('melee');
          const colHtml = collectionsPvpPanel();
          return {bannerHealthy, bannerDegraded, flightHtml, tankHtml, healerHtml, meleeHtml, colHtml};
        })()""", payload)
        self.assertEqual(res['bannerHealthy'], '')
        self.assertIn('Reference data warning', res['bannerDegraded'])
        self.assertIn('Pinned world cache is missing', res['bannerDegraded'])
        self.assertIn('Elwynn &lt;script&gt;', res['flightHtml'])
        self.assertNotIn('<script>', res['flightHtml'])
        self.assertNotIn('<img', res['flightHtml'])
        self.assertIn('Same continent', res['flightHtml'])
        self.assertIn('copyFlightRoute', res['flightHtml'])
        self.assertIn('data-flight-cmd', res['flightHtml'])
        self.assertIn('data-flight-status', res['flightHtml'])

        # Unknown continent and prototype-key safety in referenceHealthBanner.
        edge_ui = js('referenceHealthBanner', 'character()', """(()=>{
          globalThis.L = 40;
          globalThis.esc = s => String(s ?? '');
          globalThis.fmt = n => String(n);
          globalThis.tag = v => `<span>${v}</span>`;
          globalThis.btn = (l, a) => `<button data-act="${a}">${l}</button>`;
          globalThis.referenceWarningText = {world_cache_missing: 'Missing'};
          globalThis.data = {referenceHealth: {warnings: ['toString']}};
          const protoSafe = referenceHealthBanner();
          const unknownCont = flightSuggestionCard({
            originZone: 'A', destinationZone: 'B',
            originHub: {name: 'H1', zone: 'A', inZone: true},
            destinationHub: {name: 'H2', zone: 'B', inZone: true},
            continentMatch: null,
          });
          return {protoSafe, unknownCont};
        })()""", {})
        self.assertIn('toString', edge_ui['protoSafe'])
        self.assertNotIn('[native code]', edge_ui['protoSafe'])
        self.assertIn('Continent unknown', edge_ui['unknownCont'])
        self.assertIn('Effective health', res['tankHtml'])
        self.assertIn('Model assumptions', res['tankHtml'])
        self.assertIn('Effective HPS index', res['healerHtml'])
        self.assertEqual(res['meleeHtml'], '')
        self.assertIn('Horse &lt;b&gt;', res['colHtml'])
        self.assertNotIn('<b>Horse', res['colHtml'])
        self.assertIn('PvP Rank 3', res['colHtml'])
        self.assertIn('Slot 1 · queued', res['colHtml'])


if __name__ == '__main__':
    unittest.main()
