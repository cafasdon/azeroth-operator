# Delivery and verification ledger

## Forever checkpoint — 16 December 2026

The [player desk ledger](docs/player-desk.md) and `tools/companion_profile.py`
map 64 observation sections to 17 areas, with implementation gaps tracked by
player goal. Forever `0.98.0-dev` (interface `16001`, offline-verified; live
qualification pending — see the
[live qualification checklist](docs/forever-live-qualification-checklist.md))
adds Baganator/bag-addon-compatible bank scanning (`C_Bank.CanViewBank`),
empty-slot equip verification, environmental/unattributed CLEU and secret-field
hardening, explicit `Follow` 0.3-second arrival polling outside combat via
HereBeDragons, and combat-reload UI deferral for per-character **Remember**
(`AzerothOperatorAutoStart`). Optional decoupled storage add-ons remain pinned
at `AzerothOperatorMeter` (`0.61.0-dev`) and `AzerothOperatorRewards`
(`0.69.0-dev`).

- **MCP surface (enforced read-only allowlist):** The local stdio server
  (`src/main.rs`) exposes 14 read-only offline tools (`OFFLINE_TOOLS`), and the
  hosted gateway profile (`tools/gateway_profile.py`) exposes 12 read-only
  tools. All 7 legacy Apply preparation routes are denied at startup with no
  runtime override.
- **Completed Top-10 Forever add-on slices** ([design review](docs/forever-addon-design-review.md)):
  - **#2 Details! Damage Meter:** Sim checks bag, target and Armoury spell swaps against recorded fights, linking surprising gear estimates back to the recorded pull with unsupported spells beside the difference.
  - **#4 Auctionator:** Craft and crafted gear comparisons quote the whole basket with per-material bundle quotes, spare units, quote ages and named unpriced ingredients before ranking by cost.
  - **#6 Bagnon:** Gear, Armoury, Owned gear, Tracked items and Adventurer's bags separate bag-ready upgrades from items needing a bank trip and show storage capture status and age by location.
  - **#7 RareScanner:** World atlas adds a Rares layer for Rare and Rare Elite catalogue spawns, and Routes and Objective trail suggest nearby rare detours (prioritising tracked item drops) with TomTom pins and explicit non-live-spawn labels.
  - **#8 Pawn:** Compact Sim upgrade cards pair each DPS gain with its exact baseline, fight length and worst-case duration result; Today, Gear, Owned gear, Target outfit and Armoury hide weighted point gains whenever unscored effects or set bonuses are present.
  - **#9 LittleWigs:** Quests → Dungeon and raid prep bundles each dungeon's outdoor entrance, prerequisite quests, return contacts (including a post-run Route book trip) and role-filtered shortlisted loot.
  - **`SIM-MANA-01`:** Forever `0.97.0-dev`+ binds the optional Rewards side store to a 124-bit content mark of the exact character export payload, and desktop Sim rejects mixed same-second files and unbound maximum mana readings.
- **Remaining Forever gaps:** Live 16001 client qualification of `0.98.0-dev` UI, capture cost, bank scanning, fight recording, gear swaps and navigation (including the 7-layer OpenMap/HereBeDragons matrix); broader role simulation beyond the current spell/physical models; verified live acquisition constraints; terrain-aware routing; and multi-goal plans.

## Historical Retail checkpoint — 2026-11-04

- Historical Retail MCP note (superseded on 2026-11-07 by the enforced read-only allowlist above: 14 read-only stdio tools / 12 hosted gateway tools, all 7 legacy Apply routes denied): the importer and reader previously prepared macro, binding, equipment, bag and saved-talent operation data for external preparation and player Apply.
- Installed Retail addon: 0.20.0-dev, thirty-six files verified. Native equipment-set observations and player-applied name/icon/delete/use/spec-association/create/save operations are development-supported but unqualified. This includes full-stack moves, splits, saved-talent switches, observation-only completion handling and explicitly partial action-bar capture. Action-slot preparation and player-applied execution are deployed as development support; no live operation qualified. Installation is not proof the running client loaded this version. [Latest deployment evidence](docs/bag-compatibility-deployment-2026-11-04.md).
- Live-qualified mutations: blank test macro creation only. Binding no-op verified. Item identity capture verified. Bag move receipt is outcome_unknown with the original item still observed at source; no replay. Equipment swaps, actual binding changes, other macro mutations, splits and talent switches remain unqualified.
- User deferred further in-game tests until tomorrow. Continue offline development; no additional game-test prompts today.
- Next implementation work: native equipment-set empty-slot semantics and qualification; talent node editing and native creation/import qualification; further action-bar operations; inventory swap/merge/sort; remaining permitted operations in the policy matrix. Independently qualify family-specific adapters rather than enabling Retail paths on Classic/Forever.
- Create/save prerequisite: source-only temporary ignored-slot helper and failure fixtures implemented; no new packaged operation. [Contract and remaining work](docs/equipment-set-save-operations.md).
- Create/save executors now have source-only preimage, single-call and readback fixtures. Compiler/transport/review integration and nonignored empty-slot support remain pending; no additional operation is deployed.
- Source MCP preparation now produces create/save drafts with explicit ignored/empty preconditions and exact equipped identities. Strict import transport, review/receipts, packaging and native empty-slot qualification remain outstanding.
- Create/save import transport and Lua decoder now pass producer/consumer fixtures, including empty and large catalogues. Shared review/receipt integration, packaging and native qualification remain pending; execution is still disabled.
- Create/save source review/Apply and receipt integration now pass end-to-end fixtures and replay/uncertainty checks. Package/versioning and compatible importer rollout remain next; compiler still reports execution disabled pending packaging.
- Retail 0.13.0-dev create/save package now passes twenty-five-file staged execution/export fixtures and 22→25 upgrade tests. Compiler advertises that required version; hosted/local importer rollout and installation are next, native qualification deferred.

- Create/save importer/reader/companion and Retail 0.13.0-dev deployment verified with synthetic public requests and installed hashes. Native tests remain deferred; nonignored empty slots remain unsupported.

## Implemented

- Source-only bag compatibility preflight distinguishes compatible/incompatible/unknown with stable metadata checks; move/split and both swap directions now require compatibility and recheck identities before pickup. Retail0.20.0-dev package/staged lifecycle/actual0.19upgrade verified; compatible service/companion/addon rollout verified; native qualification pending. [Contract](docs/bag-compatibility.md).

- Source-only carried-item swap executor and failure fixtures pass; compiler/transport and actual MCP preparation now pass offline tests; shared review/Apply/receipt integration now passes lifecycle/UI fixtures; 0.19.0-dev packaging/staged lifecycle/actual prior-archive upgrade verified; compatible services/companion/addon rollout verified; same-ID stack compatibility and native qualification remain unfinished. [Contract](docs/bag-swap-operations.md).

- Source-only action-copy executor preserves an observed spell/item/macro source and places it into an explicitly empty observed target. Failure fixtures and full source gate pass; compiler/wire integration now passes producer-consumer and actual MCP protocol tests; shared review/Apply/receipt integration now passes lifecycle and UI fixtures; 0.18.0-dev packaging and staged lifecycle/actual prior-archive upgrade checks pass; compatible importer/reader/companion/addon rollout now verified with public synthetic checks and installed hashes; native qualification remains pending. [Contract](docs/action-slot-operations.md).

- Talent creation/import research, read-only import validation and node/entry conversion checks implemented in source. Current-build creation executor, MCP preparation and strict transport have compiler-to-executor fixtures; shared review/Apply and receipt export/import now pass offline lifecycle fixtures. Creation is packaged as 0.15.0-dev (29 files), including staged Apply/receipt checks and guarded upgrades; compatible importer/reader/companion and addon are deployed with public synthetic checks. Native creation remains unqualified. Parsed import readback comparison now covers optional request hashes and exact node/tree semantics. Arbitrary import executor now has source-only single-call and full-state readback fixtures; actual-helper single-node composition now passes; compiler and strict import wire now pass composition fixtures; review/receipt integration now passes full offline lifecycle tests; 0.17.0-dev packaging and staged lifecycle verification are complete; compatible services/companion/addon rollout verified with public synthetic checks; native qualification remains unfinished. [Contract](docs/talent-creation-import.md).

- Saved talent-loadout rename/delete executors, MCP transport, strict decoder and shared review/receipts packaged as 0.14.0-dev (27 files), with staged verification. Compatible importer/reader/companion and addon are deployed; native qualification remains pending. Selected deletion now has source compiler/decoder/review/receipt integration with API/frame/dropdown clearing checks, packaged and staged-verified as 0.16.0-dev; compatible services, companion and addon deployed with public synthetic checks. Native qualification remains deferred. [Contract](docs/talent-metadata-operations.md).

- Separate Retail, Classic and Forever boundaries with explicit variant/build/interface.
- Bounded JSON snapshot store with SHA256 integrity and atomic publication.
- Listing optimisation deployed with unchanged per-file validation. Four paired synthetic Windows benchmark runs measured 24.4% lower listing median and 12.7% lower inspection median; hosted Linux speedup is not measured.
- Read-only MCP discovery and snapshot inspection; real stdio integration test.
- Rust CLI import of bounded JSON or strict hex-encoded SavedVariables; code-bearing files rejected.
- Family-filtered MCP snapshot listing with pagination and corrupt-file count.
- Initial Lua exporter for equipment, bags and basic stats; Lua 5.1 fixture roundtrip tested. Retail development package installed; not live-qualified.
- Expanded collectors and unavailable reasons tested with fixtures; local deterministic development ZIPs verified. Retail development addon installed with matching hashes; live qualification still pending.
- Pinned BigWigs packaging runs in isolated staging without network/upload access; packaged Retail/Forever/Classic-fixture Lua roundtrips verified and Retail rebuild byte identity confirmed. Manager and live-client qualification remain pending.
- Snapshot comparisons with client/character/capture-order gates and bounded differences; basic observed character summaries.
- Read-only equipment-selection JSON reviews with exact observed-location/item matching, duplicate rejection and swap/vacancy accounting. Deployed seven-tool public MCP and verified synthetic changed/no-change reviews and wrong-item refusal. These are unverified selection drafts, not optimal builds or game imports; see docs/equipment-review.md.
- Hosted read-only MCP and restricted authenticated upload on a dedicated hosted container, verified with synthetic upload and public SDK readback. First live Retail snapshot uploaded and read back; ten sections available after the macro fix; action bars remain unavailable.
- Incremental hash acknowledgements and bounded local sync runner; missing exports, retries, concurrency and Windows timeout cleanup tested. Current-user scheduled task installed; first real scheduled run completed with result 0 and waiting statuses for Retail/Forever.

## Required before completion

- The initial eleven core section shapes and all 64 Forever observation sections across 17 areas have nested validation and malformed-input coverage. Live API compatibility and semantic constraints remain unverified outside the baseline live checks. Bag indices 0..64 and slots 1..1024 are ingestion bounds, not claims about available game slots.
- Maintain hosted MCP and authenticated local snapshot transfer; complete live-export qualification. ADRs 003–005 record the boundaries. Scheduled missing-export and manual synthetic runner paths are proven; actual Retail game-export delivery verified on build70688/interface120105; broader qualification remains pending.
- Finish addon adapters, packaging and export coverage; data-only SavedVariables ingestion implemented. Retail action-bar slot enumeration remains unresolved; see docs/action-bar-qualification.md. The synthetic MAX_ACTION_BUTTONS fixture is not a live API contract.
- Explicit-root installed-client metadata identification and per-family fixture tests implemented; live capability inventory and independent variant/interface qualification remain pending.
- Character, equipment, bags, talents, stats, professions, quests, currencies, achievements, macros, bindings and action-bar coverage where supported; explicit unavailable reasons elsewhere.
- Deeper character/equipment analysis beyond observed counts; comparison and discovery implemented. Carried-item review deployed; all-observed-equipment no-change review and self-comparison verified using the first real Retail export. Optimisation remains unfinished.
- Player-reviewed build/configuration proposals and export formats; no autonomous game writes. Saved graphics/hardware baseline recorded in docs/graphics-baseline-2026-11-03.md; runtime display/FPS qualification remains pending.
- Operation scope/evidence matrix recorded in docs/operation-policy.md. Full current applicable terms and operation-specific authorisation remain unverified; unknown permission means disabled.
- Source distribution on GitHub, isolated installation, reproducible dependency setup. Read-only installed-addon manifest verification implemented for Retail, Forever and Classic; live installation qualification remains pending.
- Benchmarks with fixed fixtures, bounded outputs, measured improvements and regression tests.
- Live Retail export verification with the user's reload; independently qualify Classic and Forever when available. Never label fixture success as live compatibility.

No computer use. No game-memory access, input automation, injection or protected-action bypass.

- Captured-loadout release deployed to reader, importer and local companion before installing Retail 0.1.1-dev. Public synthetic readback passed; real character and game-import acceptance remain unverified.

## Expanded operational goal (2026-11-03)

The active goal is maximum supported game operation within the established policy boundaries. Read-only coverage is a foundation, not the end state. ADR006 defines player-applied operations. Macro create/edit/delete/scope-move executor is source-tested; transport, review/apply, receipts, deployment and live qualification remain required. Gear, talents, inventory organisation, bindings/action bars, settings and other permitted families remain in scope; unavailable/unknown APIs must be reported explicitly.
