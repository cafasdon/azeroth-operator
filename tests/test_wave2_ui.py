"""Regression tests for Wave 2D dashboard features: world buffs, Auctionator prices, DBM cues, BigWigs prefs, Plater verbs and Character panels."""
import unittest

from tests.test_desk_models import js


class Wave2UITests(unittest.TestCase):
    def test_priced_crafts_auctionator_fallback_precedence_and_labels(self):
        crafts = dict(
            offers={'10': [dict(slot=1, size=1, price=100)]},
            previousOffers={'11': [1700000000, dict(slot=2, size=1, price=200)]},
            auctionPrices=dict(
                realm='PvE',
                observed_at=1700086400,
                items={
                    '10': dict(min_copper=50, age_days=2),
                    '11': dict(min_copper=90, age_days=4),
                    '12': dict(min_copper=300, age_days=5),
                },
            ),
        )
        result = js('pricedCrafts', 'materialPrices', """(()=>{
          globalThis.coins = n => n + 'c';
          const off = pricedCrafts(d, true, 1700086400, false);
          const on = pricedCrafts(d, true, 1700086400, true);
          return {
            offKeys: Object.keys(off.offers).sort(),
            onKeys: Object.keys(on.offers).sort(),
            item10: on.offers['10'][0].price,
            item11: on.offers['11'][0].price,
            item12: on.offers['12'][0],
            availKeys: Object.keys(off.auctionOffers).sort(),
            src12: quoteSource({bundles: [{slot:0, size:1, price:300, auction:true, ageDays:5}], units: 2}, '12', on, 2),
          };
        })()""", crafts, extra=[('quoteSource', 'basketQuoteSummary')])
        self.assertEqual(result['offKeys'], ['10', '11'])
        self.assertEqual(result['onKeys'], ['10', '11', '12'])
        # Merchant quotes always win over Auctionator scan fallback.
        self.assertEqual(result['item10'], 100)
        self.assertEqual(result['item11'], 200)
        self.assertTrue(result['item12']['auction'])
        self.assertEqual(result['availKeys'], ['12'])
        self.assertIn('Auctionator scan', result['src12'])
        self.assertIn('5d old', result['src12'])
        self.assertIn('PvE', result['src12'])
        self.assertIn('reference only', result['src12'])

    def test_sibling_addons_dangling_else_fix_and_character_panels_xss_safe(self):
        payload = dict(
            captured_at='2026-01-01T12:00:00Z',
            siblingAddons=dict(
                available=True,
                detected=dict(
                    Questie=dict(installed=True, enabled=None),
                    DBM=dict(installed=True, enabled=True),
                    Plater=dict(installed=True, enabled=False),
                    BigWigs=dict(installed=False, enabled=False),
                ),
            ),
            character=dict(
                saved_instances=dict(
                    observed=True,
                    entries=[dict(
                        id=1, name='Molten Core <img src=x onerror=1>', is_raid=True,
                        max_players=40, locked=True, extended=False,
                        resets_at='2026-01-02T12:00:00Z', difficulty='40 Player',
                        encounter_progress=6, num_encounters=10,
                    )],
                    world_bosses=[],
                ),
                reputation=dict(
                    observed=True,
                    entries=[dict(
                        id=47, name='Ironforge <b>', standing_id=8, standing_label='Exalted',
                        current=42000, min=42000, max=42000, earned=0, span=0, pct=100.0,
                        capped=True, watched=True, at_war=False, account_wide=False,
                    )],
                ),
                mail=dict(
                    new_mail_indicator=True,
                    funds=dict(observed=True, copper=15000, cod_copper=0, loaded_messages=2, total_messages=2, unavailable_messages=0),
                    attachments=dict(observed=True, items=[dict(item_id=2589, name='Linen Cloth <script>', count=10)], currencies=[], unknown_attachments=0, loaded_messages=2, total_messages=2),
                ),
                durability=dict(
                    observed=True, lowest_pct=20.0, average_pct=60.0, broken_count=0,
                    damaged_slots=[dict(slot=5, slot_name='Chest', current=20, maximum=100, pct=20.0, broken=False)],
                    repair_quote_copper=5000,
                ),
                enchants=dict(
                    advisory_only=True,
                    weapon_enchants=dict(observed=True, hands=dict(main_hand=dict(observed=True, active=[dict(enchant_type='temporary', enchant_id=2628, name='Wizard Oil', remaining_milliseconds=600000)]))),
                    permanent_audit=dict(observed=True, missing=[dict(slot=8, slot_name='Feet', item_id=101)]),
                ),
                owned_auctions=dict(observed=False, entries=[]),
            ),
            accountStock=dict(
                available=True,
                lastCharacterBank=dict(
                    observed=True, captured_at='2025-12-30T10:00:00Z', age_seconds=86400,
                    observed_in_latest_capture=False, total_quantity=25, stack_count=2,
                    items=[dict(id=2589, count=25, stacks=2, locations=[dict(container='6', slot='1', count=25)])],
                ),
                alts=[dict(character='BankAlt <x>', realm='Home', same_realm=True, captured_at='2026-01-01T10:00:00Z', age_seconds=7200, bags_items=12, last_bank_items=40)],
                altStock={'2589': [dict(character='BankAlt <x>', realm='Home', location='bags', count=12, historical=False)]},
                sharedBank=None,
            ),
        )
        result = js('siblingAddonRows', 'character()', """(()=>{
          globalThis.data = d;
          globalThis.inventory = {scope: 'test', equipped: []};
          globalThis.book = {i2589: {name: 'Linen Cloth'}, i101: {name: 'Simple Boots'}};
          globalThis.names = {5: 'Chest', 8: 'Feet'};
          globalThis.esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
          globalThis.fmt = n => n == null ? '—' : String(Number(Number(n).toFixed(2)));
          globalThis.tag = v => `<span>${esc(v)}</span>`;
          globalThis.bar = (p, c) => `<div data-bar="${p}"></div>`;
          globalThis.btn = (l, a) => `<button data-act="${a}">${esc(l)}</button>`;
          globalThis.coins = n => `${n}c`;
          globalThis.nice = s => String(s || '');
          globalThis.lookup = (k, l) => `<a data-k="${k}">${esc(l)}</a>`;
          globalThis.quoteAge = s => `${Math.floor(s/3600)}h`;
          globalThis.opts = rows => rows.map(([v, l]) => `<option value="${v}">${esc(l)}</option>`).join('');
          globalThis.companionPrefs = {v:1, activity:'all', audio:false, hints:{quest_routes:true,instance_cues:true,rare_detours:true,ah_quotes:true,bank_splits:true}, suppress_override:{}};
          globalThis.activityScopes = [['all','All activities'],['dungeons','Dungeons']];
          globalThis.hintMeta = [['quest_routes','Quest'],['instance_cues','Cues'],['rare_detours','Rares']];
          globalThis.siblingDefs = [{key:'Questie',hint:'quest_routes',note:'n'},{key:'DBM',hint:'',note:'n'},{key:'Plater',hint:'rare_detours',note:'n'}];
          const sib = siblingAddonRows();
          const prefsHtml = companionPrefsPanel();
          const lockHtml = lockoutsPanel();
          const repHtml = reputationPanel();
          const mailHtml = mailPanel();
          const auditHtml = equipmentAuditPanel();
          const stockHtml = accountStockPanel();
          const todayHtml = todayStatusCard();
          return {sib, prefsHtml, lockHtml, repHtml, mailHtml, auditHtml, stockHtml, todayHtml};
        })()""", payload)
        self.assertEqual([r['key'] for r in result['sib']], ['Questie', 'DBM', 'Plater'])
        self.assertEqual([(r['installed'], r['enabled']) for r in result['sib']], [(True, None), (True, True), (True, False)])
        self.assertIn('Questie · installed', result['prefsHtml'])
        self.assertIn('DBM · enabled', result['prefsHtml'])
        self.assertIn('Plater · disabled', result['prefsHtml'])
        self.assertIn('Molten Core &lt;img', result['lockHtml'])
        self.assertNotIn('<img', result['lockHtml'])
        self.assertIn('6 / 10 bosses recorded', result['lockHtml'])
        self.assertIn('Ironforge &lt;b&gt;', result['repHtml'])
        self.assertIn('15000c', result['mailHtml'])
        self.assertNotIn('<script>', result['mailHtml'])
        self.assertIn('20%', result['auditHtml'])
        self.assertIn('Wizard Oil', result['auditHtml'])
        self.assertIn('Simple Boots', result['auditHtml'])
        self.assertIn('BankAlt &lt;x&gt;', result['stockHtml'])
        self.assertIn('25 total units', result['stockHtml'])
        self.assertIn('Last-observed bank', result['todayHtml'])

    def test_hint_allowed_force_show_bank_splits_and_instance_cues_gate(self):
        result = js('siblingAddonRows', 'parseStamp', """(()=>{
          globalThis.data = {siblingAddons: {detected: {
            Plater: {installed: true, enabled: true},
            Baganator: {installed: true, enabled: true},
            DBM: {installed: true, enabled: false},
          }}};
          globalThis.siblingDefs = [
            {key:'Plater', hint:'rare_detours', note:'n'},
            {key:'Baganator', hint:'bank_splits', note:'n'},
            {key:'DBM', hint:'', note:'n'},
          ];
          globalThis.companionPrefs = {
            v: 1, activity: 'dungeons', audio: false,
            hints: {quest_routes:true, instance_cues:true, rare_detours:true, ah_quotes:true, bank_splits:true},
            suppress_override: {},
          };
          const dungeonsDefault = hintAllowed('rare_detours');
          companionPrefs.suppress_override.Plater = 'force_show';
          const dungeonsForceShow = hintAllowed('rare_detours');
          companionPrefs.hints.rare_detours = false;
          const explicitOffWins = hintAllowed('rare_detours');
          companionPrefs.hints.bank_splits = false;
          const bankLineHidden = storageCaptureLine({bags:[]}, '2026-01-01T12:00:00Z');
          return {dungeonsDefault, dungeonsForceShow, explicitOffWins, bankLineHidden};
        })()""", {}, extra=[('storageCaptureStatus', 'comparisonUnscored')])
        self.assertFalse(result['dungeonsDefault'])
        self.assertTrue(result['dungeonsForceShow'])
        self.assertFalse(result['explicitOffWins'])
        self.assertEqual(result['bankLineHidden'], '')

    def test_mail_panel_handles_new_mail_unobserved_funds_aggregation_and_truncation(self):
        payload = dict(
            character=dict(
                mail=dict(
                    new_mail_indicator=True,
                    funds=dict(observed=False, copper=None, cod_copper=None, loaded_messages=None, total_messages=None, unavailable_messages=0),
                    attachments=dict(
                        observed=True, item_slots=33, item_quantity=55, currency_slots=1, unknown_attachments=0,
                        loaded_messages=3, total_messages=5, truncated=True,
                        items=[
                            dict(item_id=2589, name='Linen Cloth', count=10),
                            dict(item_id=2589, name='Linen Cloth', count=15),
                        ],
                        currencies=[dict(currency_id=100, count=3)],
                    ),
                ),
            ),
        )
        result = js('normalizedMail', 'normalizedEquipmentAudit', """(()=>{
          globalThis.data = d;
          globalThis.book = {i2589: {name: 'Linen Cloth'}};
          globalThis.esc = s => String(s ?? '');
          globalThis.fmt = n => n == null ? '—' : String(n);
          globalThis.tag = v => `<span>${v}</span>`;
          globalThis.coins = n => `${n}c`;
          globalThis.lookup = (k, l) => `<a>${l}</a>`;
          const norm = normalizedMail();
          const html = mailPanel();
          return {norm, html};
        })()""", payload)
        self.assertEqual(len(result['norm']['items']), 1)
        self.assertEqual(result['norm']['items'][0]['count'], 25)
        self.assertEqual(result['norm']['itemSlots'], 33)
        self.assertFalse(result['norm']['fundsObserved'])
        self.assertIn('Not captured in this save', result['html'])
        self.assertNotIn('0c', result['html'])
        self.assertIn('33', result['html'])
        self.assertIn('Sample truncated', result['html'])
        self.assertIn('Currency #100', result['html'])

        # Real desk_character.mail_summary() shape when mailbox was NOT opened (items=[] with observed=False):
        unopened = dict(
            character=dict(
                mail=dict(
                    new_mail_indicator=True,
                    funds=dict(observed=False, copper=None, cod_copper=None, loaded_messages=None, total_messages=None, unavailable_messages=0),
                    attachments=dict(observed=False, item_slots=0, item_quantity=0, currency_slots=0, unknown_attachments=0,
                                     loaded_messages=None, total_messages=None, truncated=False, items=[], currencies=[]),
                ),
            ),
        )
        res_unopened = js('normalizedMail', 'normalizedEquipmentAudit', """(()=>{
          globalThis.data = d;
          globalThis.book = {};
          globalThis.esc = s => String(s ?? '');
          globalThis.fmt = n => n == null ? '—' : String(n);
          globalThis.tag = v => `<span>${v}</span>`;
          globalThis.coins = n => `${n}c`;
          globalThis.lookup = (k, l) => `<a>${l}</a>`;
          return {norm: normalizedMail(), html: mailPanel()};
        })()""", unopened)
        self.assertFalse(res_unopened['norm']['fundsObserved'])
        self.assertFalse(res_unopened['norm']['attObserved'])
        self.assertIn('New mail indicator observed in this save', res_unopened['html'])
        self.assertNotIn('0 item slots', res_unopened['html'])

    def test_effect_comparison_uses_score_sets_no_false_gain_for_melee_wb_with_mana_pct(self):
        # Warlock Fel Vitality (manaPct=10) + melee-only world buff (Fengus' Ferocity) must show 0 DPS delta.
        from tools import level_spells
        snap = dict(sections=dict(
            stats=dict(level=22, **{'class': 'WARLOCK'}),
            spellbook=dict(entries={'1': dict(spell_id=686)}),
        ))
        spell = level_spells.profile(snap)['spells'][0]
        payload = dict(
            priority=[spell],
            f=dict(
                seconds=60, mana=1000, startPercent=100, power=20, mp5=0, crit=5, hit=0, miss=4,
                distance=0, buff=0, vulnerability=0,
                savedKnowledge=0, savedIntellectPct=0, savedManaPct=10,
                effects=dict(wb_fengus=dict(
                    slug='fengus', name="Fengus' Ferocity", id=22817, worldBuff=True,
                    effects=[dict(kind='attackPower', value=200, mask=0)],
                )),
                infusionStart=0, multi=0, absence=[], phase=[], movement=[],
                useAt=0, useFor=0, usePower=0, useEvery=0, useSource=0,
            ),
            t=dict(knowledge=0, intellectPct=0, manaPct=10, crit=0, hit=0, critDamage=0, damage=0, cost=0, cast=0, haste=0, dotCrit=0, spells={}),
        )
        result = js('castSequence', 'spellTalents', """(()=>{
          globalThis.esc = s => String(s ?? '');
          globalThis.fmt = n => Number(n).toFixed(2);
          globalThis.signed = n => (n >= 0 ? '+' : '') + Number(n).toFixed(2);
          globalThis.bar = () => '';
          globalThis.auraLabel = (k, x) => x.name || k;
          const cur = scoreSets(d.priority, d.f, d.t, combinations([]), new Map()).current;
          const html = effectComparison(d.priority, d.f, d.t, cur);
          return {dps: cur.dps, html};
        })()""", payload, extra=[
            ('effectComparison', 'comparedItem'),
        ])
        self.assertGreater(result['dps'], 0)
        self.assertIn('+0.00 DPS', result['html'])


if __name__ == '__main__':
    unittest.main()
