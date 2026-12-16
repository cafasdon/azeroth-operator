"""Comprehensive regression tests for all 8-stream audit fixes in clients/forever/dashboard.html."""
import json
import subprocess
import unittest

from tools import level_spells, player_desk as desk
from tests.test_desk_models import js
from tests.test_level_spells import save


def run_node(script, payload=None, *, timeout=15):
    full = "const d=JSON.parse(" + json.dumps(json.dumps(payload)) + ");\n" + script
    proc = subprocess.run(['node', '-'], input=full.encode('utf-8'),
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=timeout, check=True)
    return json.loads(proc.stdout.decode('utf-8'))


def run_slices(slices, preamble, body, payload=None, *, async_body=False):
    text = desk.TEMPLATE.read_text(encoding='utf-8')
    parts = [text[text.index('function ' + a):text.index('function ' + b)] for a, b in slices]
    if async_body:
        runner = (f"(async()=>{{{body}}})().then(r=>console.log(JSON.stringify(r)))"
                  f".catch(e=>{{console.error(e);process.exit(1)}});")
    else:
        runner = f"console.log(JSON.stringify((()=>{{{body}}})()));"
    return run_node('\n'.join([preamble, *parts, runner]), payload)


def run_full_dashboard(report, body, *, storage=None, set_throws=False, async_body=False):
    text = desk.TEMPLATE.read_text(encoding='utf-8')
    script = text.split('<script>', 1)[1].split('</script>', 1)[0]
    script = script.replace('const data=/*REPORT*/null;', 'const data=d.report;', 1)
    preamble = """
const _els = {};
const _el = id => {
  if (!_els[id]) _els[id] = {
    id, innerHTML: '', textContent: '', value: '', childElementCount: 0,
    querySelectorAll: () => [], querySelector: () => null,
    scrollIntoView: () => {}, focus: () => {}, select: () => {},
    setAttribute: () => {}, removeAttribute: () => {},
    classList: { add: () => {}, toggle: () => {} },
    after: () => {}, prepend: () => {}
  };
  return _els[id];
};
for (const id of ['head', 'nav', 'view', 'foot']) _el(id);
const _winListeners = {};
const _docListeners = {};
const _store = new Map(Object.entries(d.storage || {}));
const _writes = [];
const _revoked = [];
globalThis.location = { protocol: 'https:' };
globalThis.localStorage = {
  getItem: k => _store.has(k) ? _store.get(k) : null,
  setItem: (k, v) => { _writes.push([k, v]); if (d.setThrows) throw new Error('QuotaExceededError'); _store.set(k, String(v)); },
  removeItem: k => { _writes.push([k, null]); _store.delete(k); }
};
globalThis.window = {
  addEventListener: (ev, fn) => { (_winListeners[ev] ??= []).push(fn); }
};
globalThis.document = {
  body: { classList: { add: () => {} } },
  getElementById: id => _els[id] || null,
  addEventListener: (ev, fn) => { (_docListeners[ev] ??= []).push(fn); },
  querySelectorAll: () => [],
  querySelector: () => null,
  createElement: () => ({ setAttribute: () => {}, textContent: '', dataset: {} })
};
globalThis.navigator = { clipboard: { writeText: async () => {} } };
globalThis.URL = {
  createObjectURL: () => 'blob:mock-' + Math.random(),
  revokeObjectURL: u => _revoked.push(u)
};
globalThis.requestAnimationFrame = fn => fn();
"""
    if async_body:
        tail = (f"(async()=>{{{body}}})().then(r=>console.log(JSON.stringify(r)))"
                f".catch(e=>{{console.error(e);process.exit(1)}});")
    else:
        tail = f"console.log(JSON.stringify((()=>{{{body}}})()));"
    return run_node(preamble + '\n' + script + '\n' + tail,
                    dict(report=report, storage=storage or {}, setThrows=set_throws))


class DashboardAuditFixesTests(unittest.TestCase):
    def test_script_parses_and_preserves_csp_and_script_markers(self):
        text = desk.TEMPLATE.read_text(encoding='utf-8')
        self.assertIn("script-src 'unsafe-inline'", text)
        self.assertIn('<script>', text)
        script = text.split('<script>', 1)[1].split('</script>', 1)[0]
        subprocess.run(['node', '--check', '-'], input=script.encode('utf-8'), check=True, timeout=10)

    def test_arm_targets_includes_all_jewellery_without_view_shortlist_gate(self):
        payload = dict(
            lab=dict(
                armoury=[dict(slot=5, options=[dict(id=10, slot=5, name='Listed Chest'),
                                               dict(id=11, slot=5, name='Unlisted Chest')])],
                jewellery=[
                    dict(slot=11, options=[dict(id=20, slot=11, name='Ring Not In Shortlist'),
                                           dict(id=21, slot=11, name='Listed Ring')]),
                    dict(slot=13, options=[dict(id=18820, slot=13, name='Talisman of Ephemeral Power')]),
                ],
            ),
            views=dict(
                balanced=dict(levels={60: dict(slots=[
                    dict(slot=5, choices=[dict(item_id=10, future=False, level=60)]),
                    dict(slot=11, choices=[dict(item_id=21, future=False, level=60)]),
                ])}),
                caster=dict(levels={60: dict(slots=[])}),
            ),
        )
        res = js('armTargets', 'bindManaBands', 'armTargets(d.lab, d.views, 60)', payload)
        self.assertEqual([(x['id'], x['goal']) for x in res],
                         [(10, 'balanced'), (20, 'caster'), (21, 'balanced'), (18820, 'caster')])

    def test_rank_crit_and_miss_family_fallback_prevents_rank_inversion(self):
        snap = save(403, 915, 8045)
        lab = level_spells.profile(snap)
        result = js('castSequence', 'spellTalents', """(()=>{
          const hits = {915: {direct: {count: 20, critical: 12}}};
          const failures = {915: {MISS: 0}};
          const fights = [{targets: 1, ranks_match: true, hits, failures}];
          const saved = {mods: {}};
          const crit = spellCriticals(fights, d.spells, saved);
          const out = spellOutcomes(fights, d.spells, saved);
          const f = {mana: 1000, seconds: 20, distance: 0, power: 0, buff: 0, vulnerability: 0,
                     crit: 5, miss: 30, mp5: 0, rankCrit: crit.rates, familyCrit: crit.byName,
                     rankMiss: out.rates, familyMiss: out.byName};
          const r1 = d.spells.find(s => s.id === 403);
          const r4 = d.spells.find(s => s.id === 915);
          const shock = d.spells.find(s => s.id === 8045);
          const r1Dps = castSequence([r1], f, saved).dps;
          const r1Default = castSequence([r1], {...f, rankCrit: {}, familyCrit: {}, rankMiss: {}, familyMiss: {}}, saved).dps;
          const shockDps = castSequence([shock], f, saved).dps;
          const shockDefault = castSequence([shock], {...f, rankCrit: {}, familyCrit: {}, rankMiss: {}, familyMiss: {}}, saved).dps;
          // rankForecast & rankManaBands without pre-populated familyCrit/familyMiss must still fall back by name
          const fOnlyRank = {...f, familyCrit: undefined, familyMiss: undefined};
          const job = rankForecast(d.forecast, [r4], 26, fOnlyRank, saved);
          let step; do { step = job.next(); } while (!step.done);
          const fc = step.value;
          const [r5, r4f] = rankChoices(d.forecast, [r4], 26)[0];
          const mb = rankManaBands([r4f], [r5], fOnlyRank, saved, 0);
          let ms; do { ms = mb.next(); } while (!ms.done);
          return {rates: crit.rates, byName: crit.byName, missRates: out.rates, missByName: out.byName,
                  r1Dps, r1Default, shockDps, shockDefault,
                  fcCurrent: fc.current.dps, fcHighest: fc.highest.dps, fcBestRank: fc.best.order[0].rank,
                  bandWinner: ms.value[0].winner};
        })()""", lab)
        self.assertEqual(result['rates'], {'915': {'direct': 60}})
        self.assertEqual(result['byName'], {'Lightning Bolt': {'direct': 60}})
        self.assertEqual(result['missRates'], {'915': 0})
        self.assertEqual(result['missByName'], {'Lightning Bolt': 0})
        self.assertGreater(result['r1Dps'], result['r1Default'])
        self.assertAlmostEqual(result['shockDps'], result['shockDefault'])
        self.assertGreater(result['fcHighest'], result['fcCurrent'])
        self.assertEqual(result['fcBestRank'], 5)
        self.assertEqual(result['bandWinner'], 1)

    def test_rank_advice_is_opt_in_async_chunked_and_supports_stop(self):
        spells = level_spells.profile(save(403, 915, 8045))['spells']
        result = run_slices(
            [('castSequence', 'spellTalents'), ('rankAdvice', 'auraLabel'), ('comparedItem', 'replayPanel')],
            """
            Object.assign(globalThis, {
              esc: s => String(s ?? ''),
              fmt: n => n == null ? '—' : Number(n.toFixed(2)).toLocaleString('en-GB'),
              signed: n => n == null ? 'Unknown' : (n > 0 ? '+' : '') + fmt(n),
              names: {1: 'Head'}
            });
            """,
            """
            const origFightScore = fightScore;
            let syncCalls = 0;
            globalThis.fightScore = (...args) => { syncCalls++; return origFightScore(...args); };
            const f = {mana: 500, seconds: 10, distance: 0, power: 0, buff: 0, vulnerability: 0, crit: 0, miss: 0, mp5: 0};
            const t = talentEffects({}, {});
            const row = {mana: 500, power: 0, mp5: 0, trinketActive: false, dps: 10, set: {items: []}};
            const html = rankAdvice(d.spells, [['Equipped', row]], f, t);
            const callsDuringRender = syncCalls;

            const btnEl = {textContent: 'Compare spell priorities', onclick: null};
            const outEl = {innerHTML: '', textContent: ''};
            const panel = {
              isConnected: true,
              querySelector: sel => sel === '[data-rank-advice]' ? btnEl : sel === '[data-rank-results]' ? outEl : null
            };
            const box = {querySelector: sel => sel === '#rankAdvice' ? panel : null};
            bindRankAdvice(box, d.spells, [['Equipped', row]], f, t);
            btnEl.onclick();
            const runningLabel = btnEl.textContent;
            for (let i = 0; i < 30 && btnEl.textContent !== 'Compare spell priorities'; i++) {
              await new Promise(r => setTimeout(r, 10));
            }
            const completedHtml = outEl.innerHTML;
            const afterCompleteLabel = btnEl.textContent;

            // Now test Stop cancels cleanly before completion
            outEl.innerHTML = ''; outEl.textContent = '';
            btnEl.onclick();
            btnEl.onclick();
            const stopLabel = btnEl.textContent;
            const stopText = outEl.textContent;
            await new Promise(r => setTimeout(r, 30));
            return {html, callsDuringRender, runningLabel, completedHtml, afterCompleteLabel,
                    stopLabel, stopText, afterStopHtml: outEl.innerHTML};
            """,
            dict(spells=spells),
            async_body=True,
        )
        self.assertEqual(result['callsDuringRender'], 0)
        self.assertIn('id="rankAdvice"', result['html'])
        self.assertIn('data-rank-advice', result['html'])
        self.assertIn('data-rank-results', result['html'])
        self.assertEqual(result['runningLabel'], 'Stop search')
        self.assertIn('data-rotation="', result['completedHtml'])
        self.assertEqual(result['afterCompleteLabel'], 'Compare spell priorities')
        self.assertEqual(result['stopLabel'], 'Compare spell priorities')
        self.assertEqual(result['stopText'], 'Search stopped.')
        self.assertNotIn('data-rotation="', result['afterStopHtml'])

    def test_from_encounter_ignores_uncast_spellbook_school(self):
        spells = level_spells.profile(save(915, 8052))['spells']
        result = js('castSequence', 'spellTalents', """(()=>{
          const bolt = d.spells.find(s => s.id === 915);
          const fightOnlyBolt = {targets: 1, duration_ms: 10000, start: {power: {8: 25}},
                                 hits: {915: {direct: {count: 2, critical: 0, damage: 150}}}};
          const fightMissingHitSchool = {targets: 1, duration_ms: 10000, start: {power: {8: 25}},
                                         hits: {915: {direct: {count: 2, critical: 0, damage: 150}},
                                                8052: {direct: {count: 1, critical: 0, damage: 55}}}};
          const shock = d.spells.find(s => s.id === 8052);
          const fightBothPower = {targets: 1, duration_ms: 10000, start: {power: {4: 40, 8: 25}},
                                  hits: {915: {direct: {count: 2, critical: 0, damage: 150}}}};
          const plan = [{number: 1}];
          return [fromEncounter(fightOnlyBolt, d.spells, [bolt]),
                  fromEncounter(fightMissingHitSchool, d.spells, [bolt]),
                  recordedSetup(plan, [fightOnlyBolt], d.spells, [shock]),
                  recordedSetup(plan, [fightBothPower], d.spells, [shock])?.offsets[0]];
        })()""", dict(spells=spells))
        self.assertEqual(result[0], dict(base=25, offset={'8': 0}))
        self.assertIsNone(result[1])
        self.assertIsNone(result[2])
        self.assertEqual(result[3], {'8': 0, '4': 15})

    def test_ancestral_knowledge_negative_int_quest_conflict_and_bigint_wide(self):
        spells = level_spells.profile(save(915))['spells']
        result = js('castSequence', 'spellTalents', """(()=>{
          const f = {mana: 1000, seconds: 10, distance: 0, power: 0, buff: 0, vulnerability: 0, crit: 0, miss: 0, mp5: 0};
          const negSet = [{mana: -150, intellect: -10, power: 0, mp5: 0, items: [{id: 1, slot: 1}], count: 1}];
          const posSet = [{mana: 150, intellect: 10, power: 0, mp5: 0, items: [{id: 2, slot: 1}], count: 1}];
          const mNoSaved0 = scoreSets(d.spells, f, {mods: {}, knowledge: 0}, negSet, new Map()).rows[0].mana;
          const mNoSaved5 = scoreSets(d.spells, f, {mods: {}, knowledge: 5}, negSet, new Map()).rows[0].mana;
          const mSaved3 = scoreSets(d.spells, {...f, savedKnowledge: 3}, {mods: {}, knowledge: 3}, negSet, new Map()).rows[0].mana;
          const mTrial5 = scoreSets(d.spells, {...f, savedKnowledge: 3}, {mods: {}, knowledge: 5}, negSet, new Map()).rows[0].mana;
          const mPos5 = scoreSets(d.spells, {...f, savedKnowledge: 3}, {mods: {}, knowledge: 5}, posSet, new Map()).rows[0].mana;

          // questIds exclusivity in combinations & wideSearch
          const a = {id: 1, slot: 1, power: 10, mana: 0, mp5: 0, intellect: 0, questIds: [52]};
          const b = {id: 2, slot: 1, power: 10, mana: 0, mp5: 0, intellect: 0, questIds: []};
          const c = {id: 3, slot: 5, power: 20, mana: 0, mp5: 0, intellect: 0, questIds: [52]};
          const combos = combinations([[a, b], [c]]);
          const hasIllegalCombo = combos.some(s => s.items.some(x => x.id === 1) && s.items.some(x => x.id === 3));
          const hasLegalCombo = combos.some(s => s.items.some(x => x.id === 2) && s.items.some(x => x.id === 3));
          const ws = wideSearch(d.spells, f, {mods: {}, knowledge: 0}, [],
                                [{slot: 1, options: [a, b]}, {slot: 5, options: [c]}], 'all');
          let step; do { step = ws.trials.next(); } while (!step.done);
          const wsBestIds = step.value.report.rows[0].set.items.map(x => x.id).sort((x, y) => x - y);

          // BigInt wideSearch progress on huge search space (101^20 > 2^53)
          const hugeGear = Array.from({length: 20}, (_, s) => ({
            slot: s + 1,
            options: Array.from({length: 100}, (_, j) => ({
              id: s * 100 + j + 1, slot: s + 1, power: j, mana: 0, mp5: 0, intellect: 0
            }))
          }));
          const big = wideSearch(d.spells, f, {mods: {}, knowledge: 0}, [], hugeGear, 'all');
          for (let i = 0; i < 5; i++) big.trials.next();
          return {mNoSaved0, mNoSaved5, mSaved3, mTrial5, mPos5,
                  hasIllegalCombo, hasLegalCombo, wsBestIds,
                  bigProgress: big.state.progress, bigFinite: Number.isFinite(big.state.progress)};
        })()""", dict(spells=spells))
        self.assertEqual(result['mNoSaved0'], 850)
        self.assertEqual(result['mNoSaved5'], 850)
        self.assertAlmostEqual(result['mSaved3'], 841)
        self.assertAlmostEqual(result['mTrial5'], 841)
        self.assertAlmostEqual(result['mPos5'], 1165)
        self.assertFalse(result['hasIllegalCombo'])
        self.assertTrue(result['hasLegalCombo'])
        self.assertEqual(result['wsBestIds'], [2, 3])
        self.assertTrue(result['bigFinite'])
        self.assertGreaterEqual(result['bigProgress'], 0)
        self.assertLessEqual(result['bigProgress'], 1)

    def test_owned_panel_blocks_bag_handoff_on_unscored_and_falls_back_cleanly(self):
        result = js('storageAvailability', 'route(', """(()=>{
          let handoffCalls = 0;
          Object.assign(globalThis, {
            esc: s => String(s ?? ''),
            fmt: n => n == null ? '—' : Number(n.toFixed(2)).toLocaleString('en-GB'),
            signed: n => n == null ? 'Unknown' : (n > 0 ? '+' : '') + fmt(n),
            bar: () => '<div class="bar"></div>',
            tag: v => `<span>${v}</span>`,
            btn: (l, a) => `<button data-act="${a}">${l}</button>`,
            opts: (rows, cur) => rows.map(([v, l]) => `<option value="${v}"${v === cur ? ' selected' : ''}>${l}</option>`).join(''),
            lookup: () => '',
            ownedMatch: () => ({items: [{slot: 5, id: 100}], manual: []}),
            bagHandoff: (_r, _m, h) => { handoffCalls++; return `<div data-handoff>${h}</div>`; },
            names: {5: 'Chest'},
            L: 60, preset: 'caster', ownedPick: '', book: {i100: {name: 'Proc Robe'}},
            inventory: {equipped: [], bags: []},
            data: {
              captured_at: '2026-12-16T10:00:00Z',
              views: {
                caster: {owned: {status: 'ranked', baseline_score: 10, gain: 50, changes: [1], locked_slots: []}},
                melee: {owned: {status: 'ranked', baseline_score: 10, gain: 20, changes: [1], locked_slots: []}}
              },
              ownedReview: {
                plans: {
                  caster: {rows: [{slot: 5, before: null, after: {id: 100, storage: 'bags', container: 0, slot: 1}}],
                           gains: {caster: 50}, stats: {}, unscored: true}
                },
                carried: {}, swaps: [], marks: null
              }
            }
          });
          const unscoredHtml = ownedPanel();
          const callsAfterUnscored = handoffCalls;
          data.ownedReview.plans.caster.unscored = false;
          const scoredHtml = ownedPanel();
          const callsAfterScored = handoffCalls;

          // Fallback to options[0][0] when current goal has no_matching_stats
          data.views.caster.owned = {status: 'no_matching_stats'};
          data.ownedReview.plans = {
            melee: {rows: [{slot: 5, before: null, after: {id: 100, storage: 'bags', container: 0, slot: 1}}],
                    gains: {melee: 20}, stats: {}, unscored: false}
          };
          const fallbackHtml = ownedPanel();

          // Omit empty Best owned plans optgroup when plans is empty
          data.ownedReview.plans = {};
          data.ownedReview.swaps = [{rows: [{slot: 5, before: null, after: {id: 100, storage: 'bags', container: 0, slot: 1}}],
                                     gains: {caster: 0}, stats: {}, unscored: false}];
          const emptyOptsHtml = ownedPanel();
          return {unscoredHtml, callsAfterUnscored, scoredHtml, callsAfterScored, fallbackHtml, emptyOptsHtml};
        })()""", {}, extra=[('quoteAge', 'formatQuoteDate')])
        self.assertEqual(result['callsAfterUnscored'], 0)
        self.assertIn('stat preview (effect unscored)', result['unscoredHtml'])
        self.assertIn('Review and equip manually in game.', result['unscoredHtml'])
        self.assertNotIn('data-handoff', result['unscoredHtml'])
        self.assertEqual(result['callsAfterScored'], 1)
        self.assertIn('data-handoff', result['scoredHtml'])
        self.assertIn('id="ownedPick"', result['fallbackHtml'])
        self.assertIn('value="melee" selected', result['fallbackHtml'])
        self.assertNotIn('label="Best owned plans"', result['emptyOptsHtml'])

    def test_aq40_zone_name_alias_across_loot_entrances_and_groups(self):
        loot_res = js('instancePrep', 'questPreviewButton', """(()=>{
          const views = {caster: {levels: {60: {slots: [{
            slot: 5, equipped: {item_id: 1, score: 10, empty: false, effects_unscored: false},
            choices: [
              {item_id: 21334, name: 'AQ Robe', level: 60, future: false, score: 90, delta: 80, displaced: [5],
               effects_unscored: false, sources: [{kind: 'drop', npc: "C'Thun", zone: "Ahn'Qiraj", detail: {zoneId: 3428}}]},
              {item_id: 21335, name: 'Missing Zone', level: 60, future: false, score: 95, delta: 85, displaced: [5],
               effects_unscored: false, sources: [{kind: 'drop', npc: 'Boss', detail: {zoneId: 3428}}]}
            ]
          }]}}}};
          return {
            aq: sameZoneName(3428, "Ahn'Qiraj", "Temple of Ahn'Qiraj"),
            rev: sameZoneName(3428, "Temple of Ahn'Qiraj", "Ahn'Qiraj"),
            other: sameZoneName(209, "Ahn'Qiraj", "Temple of Ahn'Qiraj"),
            missing: sameZoneName(3428, undefined, "Temple of Ahn'Qiraj"),
            lootIds: instanceLoot(3428, "Temple of Ahn'Qiraj", views, 60, 'caster', {equipped: [], bags: []}).map(x => x.item.item_id)
          };
        })()""", {}, extra=[('storageAvailability', 'ownedPanel')])
        self.assertTrue(loot_res['aq'])
        self.assertTrue(loot_res['rev'])
        self.assertFalse(loot_res['other'])
        self.assertFalse(loot_res['missing'])
        self.assertEqual(loot_res['lootIds'], [21334])

        group_res = js('supplyRoute', 'supplyPanel', """(()=>{
          const guide = {
            records: {i21334: {name: 'AQ Robe', level: 60}},
            entrances: {d3428_0: {area: 3428, name: "Temple of Ahn'Qiraj", spot: ['Silithus', 1451, 28, 92, 'pin']}}
          };
          const item = {id: 21334, name: 'AQ Robe', level: 60,
                        sources: [{kind: 'drop', npc: "C'Thun", zone: "Ahn'Qiraj", detail: {zoneId: 3428}}]};
          return {
            entrances: itemEntrances(item, guide).map(e => e.area),
            groups: instanceGroups([item], guide, 60, []).map(g => [g.area, g.items.map(x => x.id)])
          };
        })()""", {})
        self.assertEqual(group_res['entrances'], [3428])
        self.assertEqual(group_res['groups'], [[3428, [21334]]])

    def test_instance_prep_skip_contact_and_trip_order_and_ar2_turnin(self):
        result = run_slices(
            [('instancePrep', 'questPreviewButton'), ('routeBookCode', 'auctionRows')],
            """
            Object.assign(globalThis, {
              esc: s => String(s ?? ''),
              fmt: n => n == null ? '—' : Number(n.toFixed(2)).toLocaleString('en-GB')
            });
            """,
            """
            const guide = {
              records: {
                nSkip: {name: 'Enemy NPC', spot: ['Zone', 1440, 20, 20, 'pin'], skipContact: true},
                nFar:  {name: 'Far Pickup', spot: ['Ashenvale', 1440, 90, 90, 'pin']},
                nMid:  {name: 'Mid Pickup', spot: ['Ashenvale', 1440, 50, 50, 'pin']},
                nNear: {name: 'Near Pickup', spot: ['Ashenvale', 1440, 15, 15, 'pin']},
                nRetFar:  {name: 'Far Return', spot: ['Ashenvale', 1440, 85, 85, 'pin']},
                nRetNear: {name: 'Near Return', spot: ['Ashenvale', 1440, 12, 12, 'pin']},
                q1: {name: 'Mixed Faction Start', links: {'Start at': ['nSkip', 'nNear'], 'Return to': ['nRetFar']}},
                q2: {name: 'Enemy Only Start', links: {'Start at': ['nSkip']}},
                q3: {name: 'Far Start', links: {'Start at': ['nFar'], 'Return to': ['nRetNear']}},
                q4: {name: 'Mid Start', links: {'Start at': ['nMid']}}
              },
              instanceQuests: {719: ['q1', 'q2', 'q3', 'q4']},
              entrances: {d719: {area: 719, name: 'BFD', spot: ['Ashenvale', 1440, 10, 10, 'pin']}}
            };
            globalThis.library = guide;
            const prep = instancePrep(guide, 719, new Set(['q1', 'q3', 'q4']));
            const q1Row = prep.rows.find(r => r.key === 'q1');
            const q2Row = prep.rows.find(r => r.key === 'q2');
            const html = instanceTrip(719, new Set(['q1', 'q3', 'q4']), guide.entrances.d719);
            return {
              q1Pickup: q1Row.pickup, q1Contact: q1Row.contact?.name,
              q2Pickup: q2Row.pickup, q2Reason: q2Row.reason,
              html
            };
            """,
        )
        self.assertTrue(result['q1Pickup'])
        self.assertEqual(result['q1Contact'], 'Near Pickup')
        self.assertFalse(result['q2Pickup'])
        self.assertEqual(result['q2Reason'], 'Check faction')
        html = result['html']
        # Pickup order must end nearest gate: Far -> Mid -> Near -> Gate
        self.assertLess(html.index('Far Pickup'), html.index('Mid Pickup'))
        self.assertLess(html.index('Mid Pickup'), html.index('Near Pickup'))
        # Return order must start nearest gate: Near Return -> Far Return
        self.assertLess(html.index('Near Return'), html.index('Far Return'))
        # Return stops must export AR2 turn-in code
        self.assertIn('data-format="AR2"', html)
        self.assertIn('AR2;2;1440,1200,1200,T3,', html)

    def test_safe_pin_text_in_atlas_rares_and_auction(self):
        atlas_res = js('atlasIndex', 'atlasPage', """(()=>{
          const dirty = 'Bad\\x00\\nName\\u0085\\u2028\\u2029|cffff0000|Hitem:1|h';
          const longMulti = 'é'.repeat(60); // 120 UTF-8 bytes
          const capped = safePinText(longMulti, 80);
          const cmd = atlasCommand({ui_map_id: 1411, x_percent: 12.3, y_percent: 45.6, number: 1, label: dirty});
          const guide = {records: {n1: {name: dirty, rare: 1, spot: ['Durotar', 1411, 12.5, 45.5, 'pin']}}};
          const rares = nearbyRares({ui_map_id: 1411, x_percent: 12.3, y_percent: 45.6}, guide, 10);
          return {clean: safePinText(dirty, 80), cappedLen: Buffer.byteLength(capped, 'utf8'),
                  cappedChars: capped.length, cmd, rareCmd: rares[0].command};
        })()""", {})
        self.assertNotIn('|', atlas_res['clean'])
        self.assertNotIn('\n', atlas_res['clean'])
        self.assertNotIn('\u0085', atlas_res['clean'])
        self.assertNotIn('\u2028', atlas_res['clean'])
        self.assertNotIn('\u2029', atlas_res['clean'])
        self.assertLessEqual(atlas_res['cappedLen'], 80)
        self.assertEqual(atlas_res['cappedChars'], 40)
        self.assertNotIn('|', atlas_res['cmd'])
        self.assertNotIn('\u2028', atlas_res['cmd'])
        self.assertNotIn('|', atlas_res['rareCmd'])

        auc_res = run_slices(
            [('auctionRows', 'supplyPanel'), ('atlasIndex', 'atlasPage')],
            '',
            """
            const items = [
              {id: 1, name: 'Clean Silk', need: 2},
              {id: 2, name: 'Bad\\u0085Name', need: 2},
              {id: 3, name: 'Line\\u2028Sep', need: 2},
              {id: 4, name: 'Para\\u2029Sep', need: 2},
              {id: 5, name: 'A'.repeat(90), need: 2},
              {id: 6, name: 'Pipe|Item', need: 2}
            ];
            return auctionRows([], items).filter(r => r.term).map(r => r.id);
            """,
        )
        self.assertEqual(auc_res, [1])

    def test_quest_links_related_starts_and_bag_review_protected_cls(self):
        links = js('questStock', 'questItemPanel', """(()=>{
          const book = {
            q10: {name: 'Active Related', state: 'In log'},
            q11: {name: 'Inactive Related'},
            q12: {name: 'Uncompleted Starter'},
            q13: {name: 'Completed Starter', completed: true},
            i1: {links: {'Related quests': ['q10']}},
            i2: {links: {'Related quests': ['q11']}},
            i3: {links: {'Starts quest': ['q12']}},
            i4: {links: {'Starts quest': ['q13']}}
          };
          const res = questLinks(book, [], []);
          return Object.fromEntries([...res].map(([id, m]) => [id, [...m].map(([k, q]) => [k, q.state])]));
        })()""", {})
        self.assertEqual(links, {'1': [['q10', 'In log']], '3': [['q12', 'Starts quest']]})

        rows = js('bagReview(', 'bagReviewPanel', """(()=>{
          const classes = [0, 5, 7, 9, 12, 13, 15];
          const bags = classes.map((cls, i) => ({bag: 0, slot: i + 1, id: i + 1, gear: false, price: 50, count: 1}));
          const records = Object.fromEntries(classes.map((cls, i) => ['i' + (i + 1), {name: 'Item ' + cls, cls}]));
          return bagReview(bags, records, new Set(), new Set(), new Set(), new Set()).rows
            .map(r => ({id: r.id, review: r.review, reasons: r.reasons}));
        })()""", {})
        for row, expected_tag in zip(rows[:6], ['Consumable', 'Reagent', 'Trade goods', 'Recipe', 'Quest item', 'Key']):
            self.assertFalse(row['review'], row)
            self.assertIn(expected_tag, row['reasons'])
        self.assertTrue(rows[6]['review'])

    def test_material_plan_overflow_and_sync_craft_plan(self):
        overflow = js('materialPlan', 'gearMakers', """(()=>{
          const recipes = [{id: 1, learned: true, output_item_id: 10, yield_min: 1,
                            materials: [{id: 2, name: 'Dust', need: 1000000, have: 0}]}];
          const plan = materialPlan(recipes, new Map([[1, 1e12]]), true);
          return {overflow: Boolean(plan.overflow), steps: plan.steps.length, stockSize: plan.stock.size};
        })()""", {})
        self.assertEqual(overflow, dict(overflow=True, steps=0, stockSize=0))

        craft_res = js('readCraftPlan', 'craftStatus', """(()=>{
          const store = new Map([['k', JSON.stringify({orders: [[1, 10, 2]], parts: false, source: []})]]);
          Object.assign(globalThis, {
            localStorage: {
              getItem: k => store.has(k) ? store.get(k) : null,
              setItem: (k, v) => store.set(k, v),
              removeItem: k => store.delete(k)
            },
            data: {crafts: {recipes: [{id: 1, output_item_id: 10, learned: true, yield_min: 1, materials: []},
                                      {id: 2, output_item_id: 20, learned: true, yield_min: 1, materials: []}]}},
            inventory: {bags: []},
            basket: new Map([[1, 5]]),
            makeParts: false,
            sourceParts: new Set(),
            craftSave: {key: 'k', targets: new Map([[1, {target: 2, have: 0, count: 2}]]),
                        paused: [[2, 20, 3]], raw: 'stale-other-tab', last: null, error: '', conflict: ''}
          });
          // 1. Conflict check runs BEFORE mutating targets or paused
          syncCraftPlan(false);
          const conflictState = {
            conflict: craftSave.conflict,
            targetPreserved: craftSave.targets.has(1),
            pausedPreserved: craftSave.paused.length === 1
          };

          // 2. Without conflict, adding a paused recipe id into basket refuses to overwrite paused silently
          craftSave.conflict = '';
          craftSave.raw = store.get('k');
          basket.set(2, 1);
          syncCraftPlan(false);
          const pausedGuard = {
            error: craftSave.error,
            pausedStillThere: craftSave.paused.length === 1 && craftSave.paused[0][0] === 2,
            basketRemovedCollision: !basket.has(2)
          };
          return {conflictState, pausedGuard};
        })()""", {})
        self.assertIn('Another tab', craft_res['conflictState']['conflict'])
        self.assertTrue(craft_res['conflictState']['targetPreserved'])
        self.assertTrue(craft_res['conflictState']['pausedPreserved'])
        self.assertIn('paused', craft_res['pausedGuard']['error'].lower())
        self.assertTrue(craft_res['pausedGuard']['pausedStillThere'])
        self.assertTrue(craft_res['pausedGuard']['basketRemovedCollision'])

    def test_startup_normalisation_dynamic_arm_goal_l60_l1_copy_and_storage(self):
        # 1. Minimal/degenerate L60 snapshot with missing optional sections and custom views
        minimal_l60 = dict(
            level=60,
            captured_at=None,
            xp=[0, 0],
            profile=dict(progress=dict(class_token='MAGE', xp_to_level=0)),
            route=dict(status='no_quest_observation', ready_count=0, steps=[], unresolved=[]),
            talents=dict(points_spent=51, trees=[dict(name='Frost', nodes=[])]),
            views=dict(
                caster=dict(levels={60: dict(status='unavailable', reason='no_slots')}),
                healing=dict(levels={60: dict(status='unavailable', reason='no_slots')}),
            ),
            meter=dict(status='recorded', fights=[dict(
                utc='2026-12-16', duration_ms=5000, dps=10, damage=50, targets=1,
                swings=0, missed=0, critical=0, glancing=0,
                swing_damage=0, offhand_damage=0, ability_damage=50, periodic_damage=0, ranged_damage=0,
                start=dict(ap=0), spells={'915': 50}, failures={'915': dict(MISS=1)}, ranks_match=True
            )]),
            inventory=dict(scope='char1'),
            crafts=dict(profession_id=197, recipes=[], uses=[], limits=[]),
        )
        res60 = run_full_dashboard(minimal_l60, """
          const todayView = _els.view.innerHTML;
          const headHtml = _els.head.innerHTML;
          const niceNull = nice(null);
          tab = 1; render();
          const gearUnavailable = _els.view.innerHTML;
          tab = 4; render();
          const charHtml = _els.view.innerHTML;
          const historyHtml = combatHistory({status: 'unavailable'});
          await copy('/tway #1411 10 10 Test');
          // Verify storage event listener sets craftSave.conflict for craftSave.key
          craftSave.raw = 'initial';
          _store.set(craftSave.key, 'changed-by-other-tab');
          for (const fn of _winListeners.storage || []) fn({key: craftSave.key});
          return {todayView, headHtml, niceNull, gearUnavailable, charHtml, historyHtml,
                  craftConflict: craftSave.conflict};
        """, async_body=True)
        self.assertEqual(res60['niceNull'], '')
        self.assertIn('Max level', res60['todayView'])
        self.assertIn('All 51 points spent', res60['todayView'])
        self.assertIn('Bags not captured', res60['todayView'])
        self.assertNotIn('Gear comparison unavailable', res60['todayView'])
        self.assertIn('Gear comparison unavailable', res60['gearUnavailable'])
        self.assertIn('role="img"', res60['headHtml'])
        self.assertIn('All 51 points spent', res60['charHtml'])
        self.assertIn('value="caster"', res60['charHtml'])
        self.assertIn('value="healing"', res60['charHtml'])
        self.assertNotIn('value="melee"', res60['charHtml'])
        self.assertIn('Spell #915', res60['historyHtml'])
        self.assertIn('Another tab', res60['craftConflict'])

        # 2. Missing views & missing talents (L1)
        minimal_l1 = dict(
            level=1,
            profile=dict(progress=dict(class_token='WARRIOR', xp_to_level=400)),
            route=dict(status='empty', ready_count=0, steps=[], unresolved=[]),
        )
        res1 = run_full_dashboard(minimal_l1, "return {view: _els.view.innerHTML, head: _els.head.innerHTML};")
        self.assertIn('Talents unavailable', res1['view'])
        self.assertIn('Bags not captured', res1['view'])
        self.assertNotIn('Gear comparison unavailable', res1['view'])

    def test_idb_blocked_txerror_corrupt_clear_pagehide_and_talent_paths(self):
        # 1. IndexedDB onblocked, tx.onerror, corrupt recovery Clear saved layers, pagehide URL revoke
        idb_res = run_slices(
            [('route(', 'searchPlot')],
            """
            const _win = {}, _revoked = [];
            const _tabs = {innerHTML: ''}, _status = {textContent: ''};
            const _box = {
              dataset: {atlas: '1411'},
              querySelector: sel => sel === '[data-atlas-tabs]' ? _tabs : sel === '[role=status]' ? _status :
                sel === '.atlasView' ? {hidden: false, querySelector: () => ({src: '', removeAttribute: () => {}})} : null
            };
            Object.assign(globalThis, {
              esc: s => String(s ?? ''),
              window: {addEventListener: (ev, fn) => (_win[ev] ??= []).push(fn)},
              document: {
                addEventListener: () => {},
                querySelectorAll: () => [_box]
              },
              URL: {
                createObjectURL: () => 'blob:layer-1',
                revokeObjectURL: u => _revoked.push(u)
              },
              File: class FakeFile {}
            });
            """,
            """
            let mode = 'blocked', deletedKeys = [];
            globalThis.indexedDB = {
              open: () => {
                const req = {};
                setTimeout(() => {
                  if (mode === 'blocked') req.onblocked();
                  else if (mode === 'txerror') {
                    req.result = {
                      close: () => {},
                      transaction: () => {
                        const tx = {
                          error: new Error('disk_full'),
                          objectStore: () => ({get: () => ({})})
                        };
                        setTimeout(() => tx.onerror(), 0);
                        return tx;
                      }
                    };
                    req.onsuccess();
                  } else if (mode === 'corrupt') {
                    req.result = {
                      close: () => {},
                      transaction: () => {
                        const tx = {
                          objectStore: () => ({
                            get: () => ({result: {files: ['not-a-file'], index: 0}}),
                            delete: k => { deletedKeys.push(k); return {}; }
                          })
                        };
                        setTimeout(() => tx.oncomplete(), 0);
                        return tx;
                      }
                    };
                    req.onsuccess();
                  }
                }, 0);
                return req;
              }
            };
            let blockedErr = '', txErr = '';
            try { await atlasStore(1411); } catch (e) { blockedErr = e.message; }
            mode = 'txerror';
            try { await atlasStore(1411); } catch (e) { txErr = e.message; }
            mode = 'corrupt';
            await restoreAtlas(1411);
            const corruptTabs = _tabs.innerHTML;
            await writeAtlas(1411, true);
            const afterClearTabs = _tabs.innerHTML;
            setAtlas(1411, [new File()], 0, false);
            for (const fn of _win.pagehide || []) fn();
            return {blockedErr, txErr, corruptTabs, deletedKeys, afterClearTabs,
                    revokedCount: _revoked.length, mapCleared: localAtlas.size === 0};
            """,
            async_body=True,
        )
        self.assertEqual(idb_res['blockedErr'], 'blocked')
        self.assertEqual(idb_res['txErr'], 'disk_full')
        self.assertIn('Clear saved layers', idb_res['corruptTabs'])
        self.assertEqual(idb_res['deletedKeys'], [1411])
        self.assertEqual(idb_res['afterClearTabs'], '')
        self.assertEqual(idb_res['revokedCount'], 1)
        self.assertTrue(idb_res['mapCleared'])

        # 2. Talent paths: loadPaths() does not write under full quota; savePath(true) recovers from conflict
        from tools import talent_builds
        trees = talent_builds.rules()['classes']['shaman']
        t_data = dict(
            points_spent=0,
            rules_sha256=talent_builds.RULES_SHA256,
            trees=[dict(name='Tree ' + str(i), nodes=[dict(n, rank=0) for n in tree]) for i, tree in enumerate(trees)],
        )
        first_node = t_data['trees'][0]['nodes'][0]['definition_id']
        report = dict(
            level=20,
            profile=dict(progress=dict(class_token='SHAMAN', xp_to_level=100)),
            route=dict(status='ok', ready_count=0, steps=[], unresolved=[]),
            talents=t_data,
            inventory=dict(scope='shaman1'),
            views=dict(caster=dict(levels={20: dict(status='unavailable', reason='test')})),
        )
        path_res = run_full_dashboard(report, f"""
          const initWrites = _writes.length;
          const storeAliveOnQuota = pathStore;
          // Allow writes now, trigger conflict, then recover with savePath(true)
          d.setThrows = false;
          talentSteps = [{first_node}];
          _store.set(pathKey + '.0', 'other-tab-code');
          savePath(false);
          const conflictHit = {{issue: paths[0].issue, conflict: Boolean(paths[0].conflict)}};
          savePath(true);
          const recovered = {{issue: paths[0].issue, conflict: Boolean(paths[0].conflict),
                              stored: _store.get(pathKey + '.0')}};
          return {{initWrites, storeAliveOnQuota, conflictHit, recovered}};
        """, set_throws=True)
        self.assertEqual(path_res['initWrites'], 0)
        self.assertTrue(path_res['storeAliveOnQuota'])
        self.assertTrue(path_res['conflictHit']['conflict'])
        self.assertEqual(path_res['recovered']['issue'], '')
        self.assertFalse(path_res['recovered']['conflict'])
        self.assertTrue(path_res['recovered']['stored'].startswith('AT1;SHAMAN;'))

    def test_css_mobile_contrast_media_order_gather_pack_notice_and_a11y(self):
        text = desk.TEMPLATE.read_text(encoding='utf-8')
        # Mobile CSS & contrast & media order
        self.assertIn('.point>button:not(.pin){grid-column:2;justify-self:start}', text)
        self.assertNotIn('.point button{grid-column:2', text)
        self.assertIn('.hero .label{color:#4a220a', text)
        self.assertLess(text.rindex('@media(max-width:820px)'), text.rindex('@media(max-width:620px)'))
        # Gather by area does not clobber manual atlasChoices during craft focus
        self.assertIn('const inCraft=Boolean(atlasFocus?.craft);\n  if(!inCraft)atlasChoices.set(zone.id,keys);', text)
        # #pack notice inserted after .pair
        self.assertIn("$('pack').querySelector('.pair')", text)
        # IDB click guard
        self.assertIn('const layer=localAtlas.get(map);\n if(!layer)return;', text)
        # role="img" on chart SVGs and .emblem
        self.assertIn('<svg role="img" viewBox="-8 -8 116 116"', text)
        self.assertIn('<svg role="img" viewBox="-7 -7 114 114" aria-label="Zone coordinate plot">', text)
        self.assertIn('<svg role="img" viewBox="-7 -7 114 114" aria-label="Selected quest route, north at the top">', text)
        self.assertIn('<svg role="img" viewBox="-7 -7 114 114" aria-label="Locations in ', text)
        self.assertIn('<span class="emblem" role="img" aria-label="Level ', text)
        # aria-pressed on pathMode*, tree*, bagFilter*, pick* (and completed in pick aria-label)
        self.assertIn('data-act="pathMode${i}" aria-pressed="${i===pathMode}"', text)
        self.assertIn('data-act="tree${i}" aria-pressed="${i===treeIndex}"', text)
        self.assertIn('data-act="bagFilter${esc(key)}" aria-pressed="${key===bagFilter}"', text)
        self.assertIn('data-act="pick${i}" aria-pressed="${i===stop}" aria-label="View stop ${i+1}${done.has(i)?\' (completed)\':\'\'}"', text)


if __name__ == '__main__':
    unittest.main()
