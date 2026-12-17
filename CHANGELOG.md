# Changelog

- Native World of Warcraft Forever (`0.98.3-dev`, interface `16001`) in-game UI theme:
  - Replaced flat hand-drawn panels in `addon/Core.lua` and `addon/ForeverRoutes.lua` with native Blizzard `PortraitFrameTemplate` windows (`AzerothOperatorPanel` with `INV_Misc_Orb_01` portrait and independent `AzerothOperatorRouteBook` with `INV_Misc_Book_11` portrait), combat-safe `CloseButton`, `UISpecialFrames` Escape-to-close, native UI open/close/click sounds, and three recessed `InsetFrameTemplate` section cards with gold headings and `UI-TooltipDivider-Transparent` dividers.
  - Upgraded the floating launcher (`AzerothOperatorLauncher`) to a `32×32` native Blizzard circular minimap medallion (`UI-Minimap-Background`, circular-masked `INV_Misc_Orb_01`, `MiniMap-TrackingBorder`, golden active highlight, press-down nudge, and live session status pip), tightened `UIPanelButtonTemplate` buttons to native `22px` height with non-overflowing `14×14` framed icons, added focused-aware EditBox placeholders, clamped `UI-Tooltip-Border` HUD progress pills, and gilded circular World Map route pins (`22×22` masked disc inside `MiniMap-TrackingBorder`).

- Wave 3 expansion across world-cache atomicity, advisory flight routes, physical combat simulation, Tank/Healer presets, and Collections/PvP panels:
  - **World cache atomicity & reference health:** added `forever_world.rebuild()` (`build --force` / `rebuild` CLI) under exclusive directory lock with `fsync`, structural 4-kind validation, atomic `os.replace` of `forever-world.jsonl` and `.meta.json`, pinned `optional_support_files` in `clients/forever/world.lock.json`, and path-free `referenceHealth` banner on Today and Routes when any reference check fails.
  - **Advisory Classic/Forever flight suggestions (`tools/flight_routes.py`):** extracts verified outdoor faction flight masters using Forever's `FLIGHT_MASTER = 0x08` bit (excluding Druid-only Moonglade taxis and Stable Masters), resolves adjacent hub fallbacks, attaches advisory cross-zone `flightSuggestion` legs with manual TomTom pins to turn-in routes and quest itineraries, and surfaces them on Today and Routes with explicit advisory labels.
  - **Paired physical combat kernel (`tools/physical_kernel.py` — `physical_combat_v2`), Tank/Healer presets & meter breakdown:** added deterministic paired CRN physical simulation for Warrior, Rogue, Hunter (ranged + ammo/quiver), Paladin, Enhancement Shaman, and Feral Cat/Bear Druid gated by `gear-rules.json`; added `tank` and `healer` presets with `tank_metrics()`/`healer_metrics()` role cards in Gear; extended `fight_meter.py` with optional physical breakdown & `physical_summary()` aggregation; and surfaced captured mounts, filtered toys, PvP progression, and passive battlefield queue slots under Character → Collections & PvP.

- Wave 2 expansion across the Rust decoder, Forever `0.98.2-dev` add-on, combat/economy tooling and Player Desk UI:
  - **Rust decoder & add-on (`0.98.2-dev`):** hardened `open_ordinary_single_link` with relative-path anchoring, ancestor symlink/reparse checks, Windows full-ancestor `GetFinalPathNameByHandleW` + NTFS kernel `ChangeTime` (`FileBasicInfo`) identity verification, Unix `O_NOFOLLOW | O_NONBLOCK`, racy-stat-guarded `FileIdentity`-keyed catalogue verification cache with post-read re-check, strict `import.rs` JSON depth (`MAX_DEPTH = 32`) & hex/BOM validation, 5-minute clock-skew clamping, and full `public(...)` secret-value guards across `bankItems` and bank `containerItems`.
  - **Sim world buffs & 6 class Int/Mana talents:** added eight Classic world buffs (`spell-auras.json`, off by default, never auto-selected, with double-count warning) and all six class Intellect/Mana talents (`Ancestral Knowledge`, `Arcane Mind`, `Mental Strength`, `Fel Vitality`, `Heart of the Wild`, `Divine Intellect` in `spell-talents.json`) consistently applied across `scoreSets`, `effectComparison`, `pullPanel` and `openerComparison`.
  - **Auctionator v8 CBOR scan prices:** strictly read-only, streaming-filtered pure-Python RFC 8949 CBOR reader (`tools/auctionator_prices.py`) with faction-safe/collision-safe realm selection (`PvE`/`PvP`/faction keys), supporting both `LibCBOR` text keys and Blizzard `C_EncodingUtil.SerializeCBOR` byte keys as an opt-in fallback below merchant quotes in Craft.
  - **30-instance DBM cues, BigWigs preferences, Plater verbs & Character panels:** added original role-filtered pre-run cues for all 30 Classic/Forever instances (`clients/forever/instance-cues.json`), local activity/hint/sibling-add-on preferences (tri-state enabled/disabled/installed detection without cross-realm bleed), colour-coded Plater stop-verb badges, and Character panels for projected instance lockouts, visible reputation, privacy-stripped mailbox summary, durability & enchant audit, and read-only cross-alt / historical bank stock.

- Hardened the Forever `0.98.0-dev` add-on, desktop pipeline and dashboard across all layers:
  - **Add-on (`0.98.0-dev`):** live-safe `C_Bank.CanViewBank` bank capture preserving partial banks and zero-tab states; secret-value guards on combat events, fight-meter `source`/event-kind filtering and `IsMounted()` 10 yd arrival radius; perimeter anti-cluster guard and `O` object-objective Route book support; `Gear or player changed` handoff check; strict `Interface: 16001` packaging validation.
  - **World, routing & Sim:** mapped 29 Forever dungeon sub-areas (BRD, Dire Maul, Maraudon, Stratholme, Scarlet Monastery, Scholomance, Zul'Farrak, Sunken Temple, Uldaman, AQ40, Naxxramas), Goblin/Skyborne (`HighOrderSkyborne` / `WindshaperSkyborne`) quest masks, `ITEM_MOD_SPELL_DAMAGE_DONE_SHORT` folding, two-handed slot-17 displacement, full catalogue `quest_ids` exclusivity, non-unique paired bag copies, modelled on-use reward trinkets and per-school recorded gear cross-checks.
  - **Sync, security & UI:** atomic `fsync` writes, unbuffered lock seeking, SQLite `BEGIN IMMEDIATE` hot-journal recovery, 5-minute clock-skew allowance, single-flight MCP cancellation, per-build CSP nonces, `localStorage` quota recovery, `bfcache`-safe `pagehide`, mobile contrast/grid fixes and a live Forever qualification checklist.

- Quests → Dungeon and raid prep bundles each dungeon’s outdoor entrance, quests with inline prerequisite links and return contacts (including a post-run Route book trip), and role-filtered shortlisted loot with storage badges and unscored-effect hiding.

- Forever 0.97.0-dev binds the optional Rewards side store to a 124-bit content mark of the exact character export payload, and desktop Sim rejects mixed same-second files and unbound maximum mana readings (closes `SIM-MANA-01`).

- Today, Gear, Owned gear, Target outfit and Armoury hide weighted point gains whenever a catalogued candidate or displaced equipped item has unscored effects or set bonuses, and compact Sim upgrade cards pair each DPS gain with its exact baseline, fight length and worst-case duration result.

- Gear, Armoury, Owned gear and Tracked item cards separate items ready to equip from bags from those needing a bank trip, and Owned gear, Tracked items and Adventurer’s bags show storage capture status and age by location.

- World atlas adds a Rares layer for Rare and Rare Elite catalogue spawns, and Routes and Objective trail suggest nearby rare detours (prioritising tracked item drops) with TomTom pins and explicit non-live-spawn labels.

- Craft and crafted gear comparisons show per-material bundle quotes, spare units, quote ages and named unpriced ingredients before ranking by cost.

- Sim checks bag, target and Armoury spell swaps against recorded fights. Compare predicted gains, equipped prediction errors and skipped tests without changing the gear ranking.

- Craft ranks gathering areas by the number of missing materials with possible sources. Open a proposed trip in the atlas or compare alternative areas.

- Combine multiple gathering sources in one World atlas trip. Select possible sources from craft shortages and inspect each resource at shared stops.

- Forever 0.96.0-dev adds optional TomTom directions on arrival for ordered routes. Follow waits during combat and pauses when you request other directions in the companion.

- Plan a continuous atlas trip for one source. Copy up to 64 stops per part or select smaller groups of ten without changing the route.

- Find items and quest targets on the World atlas from the Guide. Choose a source type and area, including possible sources of quest items.

- World atlas shows alternate locations across zones. Plan a search for one source in groups of ten and keep the selected pin when you open the Guide.

- Guide now has a searchable World atlas with quest, vendor, gathering, loot and entrance filters. Copy numbered pages to Route book and optionally save local images by map ID in this browser.

- Forever 0.95.0-dev opens the game map from Route book, adds route numbers via HereBeDragons and requests OpenMap centring when available. Desktop route views accept local map images and keep the coordinate sketch optional.

- Plan quest objectives by zone. Select quests, compare alternate spots on a numbered plot and copy the route into the add-on for TomTom.

- Sim now uses the recorded mana percentage and maximum for imported fights and quick outfit searches. Test partial mana manually or carry resources through consecutive pulls.

- Forever 0.94.0-dev records available mana at combat entry where the game permits it. Sim compares spell DPS estimates with recorded and full mana on the same fights.

- Test spell DPS against later recorded fights using earlier spell priorities, pace and rates. Compare prediction errors with the earlier average and inspect individual fights.

- Compare crafted outfits across fight lengths. Find the bag swaps with the best average DPS or the smallest risk of a DPS loss at any selected duration.

- Compare crafted spell gear sets against the best bag setup. Rank upgrades by missing materials or known cost and add the recipes to Craft without replacing existing quantities.

- Compare dungeon drops with potential quest rewards under one item limit. Toggle rewards to see how they change the rankings. Hunt routes still track drops only.

- Preview future quest rewards against the best bag setup in Sim. Follow the quest chain and copy dungeon approaches for quest givers and starting items.

- Forever 0.93.0-dev saves completed quest IDs in the optional Rewards store. Guide and dungeon routes recognise completed steps and conflicts. Desktop gear searches skip spent quest sources.

- Dungeon and raid quests now appear in Quests and Sim. Choose possible pickups, group shared contacts and copy a Route book itinerary to the entrance.

- Desktop comparisons retain eligible sources beyond the first three for each shortlisted item.

- Compare dungeons in Sim. Rank each instance against your best bag setup, choose a drop limit and copy a hunt route for the selected upgrades.

- Best spell outfit can replace unmapped upgrades with a new simulated set. Compare DPS and gear changes under the same item limit, then plan the stops in Routes.

- Quest comparisons flag choices the game says you cannot use. These items no longer receive a score or enter desktop reward comparisons.

- Gear hunts group dungeon drops at mapped outdoor entrances when direct stops are unavailable. Copy an entrance to TomTom or send the full hunt to Route book.

- Today and Sim share outfit filters. The browser remembers activities, the known-source setting and skipped items per character across inventory refreshes.

- Best spell outfit can restrict new items by activity. Gear trails keep the selected source types for direct item stops and craft suggestions.

- Skip unavailable catalogue items in Best spell outfit and routine upgrades. The optimiser checks alternatives with the same fight settings. Restore individual items or all exclusions.

- Routine comparisons show how many new pieces deliver a chosen share of the DPS gain. Inspect each alternative and plan it in Routes.

- Sim compares the best owned outfit with potential upgrades for a routine. Review the ordered bag swaps and copy eligible plans to the add-on.

- Sim finds the best outfit for a routine of custom or recorded fights. Repeat counts update the recommendation and Routes uses the same mix for each gear swap.

- Sim compares outfits across custom durations or recent compatible encounters. It shows the winner for each fight and one outfit that minimises the largest DPS gap.

- The Forever add-on installer retries brief Windows rename locks on first install. It checks staged files again and stops if the destination appears.

- Craft can keep a target number of items in bags. Each reload recalculates whole crafts from the latest carried stock and minimum recipe yield.

- Craft restores orders and component choices per character and profession in this browser. It recalculates materials on reload and pauses unavailable or changed recipes.

- Craft and gear routes reserve carried quest ingredients and exclude their bank stock. Release individual items per list. Live bag checklists and supply routes include the reserved quantities.

- Today and Quests flag individual objectives that stay unchanged across saves. Check a specific target, review bag and bank options or copy its search route to the add-on.

- Forever 0.91.0-dev checks every remaining gear swap before each equip request. Hover over Match plan after a successful check to see the order and bag positions.

- Today can start a spell outfit search with recorded fights, power, cast pace and eligible accuracy data. Bags only excludes catalogue targets and stays active during talent comparisons.

- Sim can use recorded critical hit rates for direct hits and periodic ticks separately. Spell accuracy shows sample counts and keeps manual values for effects with insufficient data.

- Sim checks how the best spell outfit changes across a range of maximum mana values. Send the outfit with the smallest worst DPS loss to Routes.

- Sim compares talent paths across item limits in one search. It can find upgrades that only help after a talent change. Pinned items stay in the outfit search even if the single swap has invalid stats.

- Forever 0.90.0-dev adds named achievement objectives to the desktop with Rewards. Matched targets link to quest help, Guide records and manual TomTom routes.

- Craft compares training batches of up to 20 crafts. Plan one recipe or a mix of two by missing supplies, extra cost and difficulty.

- Forever 0.89.0-dev adds Try next spot. Quests now builds a separate search route per quest. Follow pauses before a new objective pin if the quest is inactive, failed or unavailable.

- Forever 0.88.0-dev adds Remember. Each character can resume inventory refresh, fight recording or both on login and reload.

- Forever 0.87.0-dev records spell failures. Sim can test observed miss rates for direct spell ranks with matching talents and sufficient data.

- The optional meter and quest reward installers retry brief Windows file locks. They recheck staged files and refuse to replace an existing store.

- Sim plans casts around target downtime. Compare gear with and without gaps, including travel time, movement and lost ticks.

- Sim optimises gear and spell order for each talent path. Compare equipped, owned and potential sets with the same point budget.

- Character remembers four talent paths per character, checks progress on fresh saves and compares equal point budgets in Sim.

- Forever 0.86.0-dev follows talent paths from Character and Sim. The Route book checks live ranks and suggests the next point.

- Forever 0.85.0-dev compares merchant bundles against live bag checklist shortages and shows slot numbers and a coin subtotal.

- Forever 0.84.0-dev watches the material checklist from Craft, quest and gear supply plans, including items without map points.

- Forever 0.83.0-dev adds Recipe help for batches of 1, 5, 10 and 20 crafts. Craft prioritises the open recipe in the save.

- Forever 0.82.0-dev adds Quest help. Hover to check the selected quest and click to point TomTom at its current game waypoint.

- Sim searches gear and rest times together. Compare the best owned and potential sets at each break and track upgrades in Routes.

- Sim compares all 301 whole-second rests between consecutive pulls. Inspect the best pace and retest gear with one click.

- Forever 0.81.0-dev saves a stable maximum for Sim when current mana is unavailable. Quest rewards skips failed quests.

- Spell forecasts show assumed mana, accept extra mana and intellect, and chart where selected or higher ranks gain the lead.

- Sim previews higher spell ranks through level 60 and compares their mana costs and damage across fight lengths and planned talent steps.

- Armoury Sim compares up to five future talent points across outfit profiles within your new-item limit and previews the path in Character.

- Forever 0.80.0-dev checks pending gear swaps and previews the next plan item after confirmation. Each swap still needs a click.

- Best spell outfit combines saved bag copies and future purchases or drops. Pick a limit on new items and review eligible owned swaps with the add-on.

- Armoury Sim searches complete spell outfits, supports a fixed upgrade and sends the selected set to Routes.

- Armoury Sim ranks two-item upgrades, finds partners for selected swaps and sends both items to Routes in acquisition order.

- Simulate an Armoury swap against equipped gear and rank single replacements from all four goals under the same fight settings.

- Character now shows 19 armoury slots with saved-level comparisons, stat changes, item sources and shortcuts to tracking and Gear.

- Adventurer’s bags maps saved slots, explains quest and recipe uses, suggests stack merges and totals a manual vendor checklist.

- Quests shows bag slots for quest items, combines distinct item counters and flags recipe conflicts with active and ready quests.

- Forever 0.79.0-dev follows individual quest objectives when the guide names each target with a distinct required quantity.

- Forever 0.78.0-dev adds Start bags + fights to the Azeroth menu. One click starts inventory refresh and the local fight recorder for this session.

- Sim checks spell damage against later recorded fights by rank and damage type. Players can inspect encounters and compare the effect on leading gear sets.

- Sim compares DPS variation across equipped, bag and target gear with 2,000 repeatable fight plans per set and percentile charts.

- Gear, Quest and Craft supply routes export exact-name Auctionator shopping lists with missing quantities and a filter for items without stops.

- Gear hunts can fill gaps in a TomTom route with component recipes, show the craft order and recalculate shared supplies.

- Gear trails combine direct ingredients from saved recipes and matched local AtlasLoot Forever recipes into a shopping list and TomTom supply route.

- Simulated gear trails now prepare a separate TomTom hunt in upgrade or nearby order and group unmapped crafting options by profession.

- Forever 0.77.0-dev follows tracked items, quest supplies and crafting materials in Route book. Live item counts determine when to request the next TomTom stop.

- Forever 0.76.0-dev can follow quest routes in TomTom. It advances after confirmed hand-ins or completed objective groups and waits through combat.

- Forever 0.75.0-dev adds Route book. Copy an ordered quest, item or supply route from the desktop, preview each stop and point TomTom at the selected one.

- Routes can prepare immediate bag upgrades from a simulated gear trail. Each valid single-item comparison now has its own route.

- Forever 0.74.0-dev flags already equipped quest rewards. Sim excludes known class, faction and profession mismatches and checks armour against worn gear.

- Full gear searches can now compare spell priorities and one-point talent changes across every eligible set. Select a winner to refresh the gear plan.

- Sim can finish large gear comparisons in batches with fixed talents and spell priority. Full search checks eligible sets beyond the quick limit and supports cancellation.

- Sim lets players lock equipment slots, skip individual bag copies and preview the search size before a gear comparison.

- Sim now compares carried rings and trinkets in both slots, including supported timed effects. It keeps activation order and removes matching carried jewellery from acquisition targets.

- Forever 0.73.0-dev adds both ring and trinket positions to Match plan. Gear can now prepare up to 14 reviewed swaps, with each eligible bag copy used once.

- Gear now prepares add-on plans for carried armour across all four goals, including alternatives to bank upgrades. Match plan checks each saved step against the current character.

- Gear compares owned plans and individual bag or character bank swaps across all four goals. Each preview shows the items, saved locations and observed stat changes at the saved level.

- Sim now compares gear with and without a gap between casts. Players can use a manual gap or an estimate from repeated casts in recorded fights.

- Sim can now search one-point talent changes, gear and spell priorities together. Compare the result with the best saved build, use the winning setup in Sim and see its talent choice in Routes.

- Quests now combines missing hand-ins and direct crafting materials into a TomTom route. Players can switch to finished items, try alternate stops and see why a source has no pin.

- The quest shopping list combines selected hand-ins, counts shared stacks once and sends eligible batches to Craft. Players can mark reusable items and include character bank withdrawals.

- Quest help locates item stacks in bags and banks. For matched counters and learned recipes, it can plan materials for the shortfall before or after a character bank withdrawal.

- Quests highlights unchanged objective counters across distinct saves and opens the matching search stops directly, including alternative TomTom pins.

- Sim compares equipped gear, bag swaps and target sets against the same recorded spell hits. Each spell shows the damage change with the selected talents and gear.

- Forever 0.72.0-dev records player spell successes. Sim can compare the first supported casts against the equipped set and use observed ranks as a priority.

- Recorded pulls can suggest spell ranks and apply each fight’s starting school power to every gear candidate. The comparison shows the power changes between pulls.

- Sim can compare gear and spell orders across recorded pulls. The timeline shows each fight and estimated or fixed rests.

- Spell comparisons support timed shields and exposure. The timeline and cast log show which impacts and ticks fall inside each phase.

- Forever 0.71.0-dev adds TomTom return pins for saved shop visits. Craft groups missing materials by location and offers alternative Guide stops.

- Forever 0.70.0-dev records the last four shop observations during inventory refresh with the Rewards add-on. Craft uses the latest price per item.

- Craft remembers dated merchant quotes across desktop refreshes for up to seven days. Players can switch to the current save alone.

- Craft now estimates shopping costs from saved merchant bundles and optional session prices. Skill-up plans can prioritise lower additional costs.

- Craft ranks skill-up options against the current shopping list, selected bank stock, learned parts and saved cooldowns. One click adds the selected plan.

- Craft can find learned components beyond the visible recipe list. Each step shows ingredients, minimum output and cooldown warnings. Players can source individual parts separately.

- The objective trail now prioritises nearby quest sources and offers a search chart with alternate TomTom pins when a target is absent.

- Sim tests ring and trinket pairs in both eligible slot orders. Routes can plan either the top set or a selected pair.

- Sim compares level-eligible catalogue rings and trinkets in either slot. Routes keeps the source, replaced item and saved bag or bank location. Tracked jewellery has a separate comparison.

- Sim automatically schedules supported WoWSims Forever spell damage trinkets, including shared cooldowns across linked pulls.

- Sim can test a timed spell power effect from one equipped trinket or quest reward. Gear and spell comparisons keep the bonus with its source.

- Sim compares each captured ring or trinket reward in both eligible slots. Results identify the displaced item and show the change in caster stats.

- Forever 0.69.0-dev adds an optional local Rewards store. Sim tests each supported captured quest choice separately with compatible bag changes.

- Forever 0.68.0-dev compares selected quest item choices with equipped gear. The Quest rewards button cycles through weighted changes and unscored items.

- Follow a possible quest reward from Quests, Guide or Routes to an earlier quest, saved objective or turn-in contact. Distinguish branches by quest ID.

- Find mapped Guide leads in Gear and Sim. Group tracked item IDs into a TomTom hunt with alternate stops and a vendor filter.

- Sim now tests a single move or repeated movement for each pull. Compare equipped and alternative gear with and without movement.

- Restore desktop refresh with a dedicated decoder. Reject positional item arrays and report unavailable vendor totals for malformed inventory sections.

- Compare up to five further talent points with equipped spell damage, then test the selected Character plan against gear alternatives.

- Forever 0.67.0-dev adds a colour-coded refresh strip. The player desk uses spellbook chapter bars and framed drop-down menus.

- Forever 0.66.0-dev captures bank visits during optional inventory refresh. Show which banks were captured and keep the previous bank export on unchanged bag notifications.

- Show recorded bank locations in Guide and Routes. Plan withdrawals in Craft before the desk calculates component batches and supply stops. Shared bank gear stays separate from owned items.

- Track item IDs per character across desk reloads. Check saved gear, equipped bags and carried items. Compare eligible tracked targets with bag swaps in Sim.

- Recalculate the gear trail from items collected in any order. Adjust relative acquisition times to prioritise upgrades by their benefit while you work towards the set.

- Track a simulated set in Routes. Plan the order of slot changes by intermediate DPS, find sources, copy confirmed NPC pins and add learned recipes to Craft.

- Search gear and spell priorities together in Sim. Compare equipped, owned and potential sets with their own best spell orders. Keep the recommended bag copy on ties.

- Give the Forever desk and interactive preview an illustrated action bar. The 0.65.0-dev addon uses native action icons and tooltip titles that follow the current command.
- Build TomTom supply routes for missing craft materials. Group shared stops, filter vendors and keep unmapped items visible.

- Compare saved caster recipes against worn gear and eligible bag swaps. Plan the materials for a result, make missing components and copy the shopping list.

- Copy the best owned caster swaps from Sim to the 0.64.0-dev Forever menu. Match each saved copy against current equipment before a player-reviewed swap.

- Give the Forever player desk eight illustrated menu tabs, a parchment route panel and a red and gold active tab. The 0.63.0-dev addon adds a brass frame and a red title bar around its native controls.

- Simulate consecutive caster pulls with mana recovery, cooldowns and one timed buff across fights. Inspect cast times, mana and DPS with or without rests.

- Compare one caster set across short pulls and long fights. See the best set for each duration, cast counts and remaining mana.

- Compare one new caster item at a time against equipped gear and the best eligible bag swaps. See the source and the extra DPS for each target.

- Add an objective trail for unfinished Forever quests, with item leads, recovery help and a separate TomTom checklist.

- Add the 0.62.0-dev Forever spell meter. Compare landed spell hits with expected damage and use recorded spell ranks, duration and school bonuses in gear simulations.

- Detect saved buffs and compare 30 named effect choices in Sim. Inspect individual damage changes, school bonuses, timed Power Infusion and periodic mana recovery.

- Apply 46 passive talents to the Forever desk spell model. Compare one-point changes at the saved level and test them against bag and catalogue sets.

- Compare saved bag upgrades with potential gear in Sim. Check item exclusions, search learned spell ranks and rerun the gear comparison with a suggested priority.

- Add level-specific spell and gear comparisons in the offline Forever desk. Compare 166 learned ranks across five classes with adjustable fight assumptions and selected Shaman talents.

- Add an opt-in Forever 0.61.0-dev local fight recorder, damage breakdown, measured weapon projections and a chronological prediction check.

- Add the offline Forever field guide, quest chains, item uses, TomTom source pins and tracked progress. The 0.60.0-dev menu shows achievement descriptions and outstanding criteria.

- Add the Forever live 0.59.0-dev gear review, player-requested single swap, readback and interactive desktop and addon concept.

- Add named talent paths for nine Forever classes and adjustable physical swing estimates with an explicit contact delay.

- Add shortlist outfit selection, saved quest help with TomTom reference points and a batch material list for the last saved profession.

- Add the private Forever player desk, a 17-area saved profile, a catalogue
  upgrade finder, level previews and paired physical swing comparisons.
  Link quest contacts and corroborated vendor and drop locations to TomTom.
  Refresh the owner index from saved exports without game input.
  See [scope and evidence](docs/player-desk.md).

- Forever 0.58.0-dev adds a movable Azeroth menu, hover help, optional
  session inventory refresh and a direct QuestieDB to TomTom turn-in button.
  No chat command is necessary. See [the menu guide](docs/forever-auto-inventory.md).

- Optimise saved gear and additional talent ranks from levels 1 to 60.
  The owned MCP now scores observed stats without a simulation model.
  Standalone gear generation checks the supplied level. Native DPS still
  needs a level-60 character and a model.

- Keep blocked owned searches in the bounded process cache. A caller can
  retrieve the original reasons at offset zero after a fresh source check.

- Add the owner-specific optimiser MCP with saved-character lists, owned matrix
  preparation and guarded native windows. Register only the three intended
  tools, enforce private source configuration, preserve other MCP settings and
  keep live tests deferred.

- Connect saved owner characters, resolved physical gear variants and full
  captured talent allocations to native joint windows. Generate bounded owned
  domains, reject changed sources and retain the native level-60 scoring guard.
  Missing data stays plan-only; shared banks and mail do not become gear stock.

- Bind offline optimiser sources to one configured owner account and exact
  saved client. Use the saved addon export character by default; an explicit
  name and realm override it. Add a read-only native export decoder, preserve
  capture age and reject mismatches without another-character fallback.

- Add an additive Windows installer and sanitised MCP example for six offline
  talent, gear and joint-window tools. Use pinned durable native files and an
  explicitly public 256-build hunter fixture, unbound to the current character.
  Preserve unrelated settings, private backups and exclusive-handle updates.
  Installed SDK calls and fresh native discovery passed. Existing chats need
  an MCP client refresh or restart; no hot reload is claimed.

- Scale native joint experiments beyond 64 combinations through bounded windows
  with global identities, incremental top-K results and compact reported coverage.
  Preserve the original whole-case cap, execution budgets and private-cache
  retention. Compare 256 generated builds with an independent native traversal.

- Generate bounded gear combinations with pinned class/race/slot requirements,
  physical variant copy counts, unique/category restrictions and exact native
  modifier preservation. Export joint-search references and keep unresolved
  conversion separate from invalid gear and native eligibility.

- Generate bounded talent combinations under authenticated Forever reference
  rules for ranks, point budgets, row gates and prerequisites. Export hashed
  joint-search references with stable paging, CLI/MCP callers and direct
  agreement tests against the pinned upstream checker for all nine classes.

- Reuse the fixed positional capability probe within each comparison, preserving
  full engine hash/deadline checks before every cache read and native request.
  Measure identical cached joint results with less adapter overhead. Correct a
  stale saved-window deadline fixture to match the real prepared-work contract.

- Connect joint gear/talent/rotation/timing/consumable matrices to the pinned
  native simulator, with strict protobuf input checks, complete bounded
  accounting, full-request cache reuse and CLI/MCP callers. Record the research,
  competitive acceptance criteria and offline benchmark limits.

- Add case-bound offline joint-build experiment windows with exact resume
  identities and bounded enumeration across gear, talents, rotation and timing.
- Record current Forever/retail recommendation methods and model-proof limits.

- Add offline TomTom route drafts with numbered step selection, explicit native
  map coordinates, manual paste text and isolated installed-parser acceptance.

- Add bounded offline quest-link traversal with exact provider relationship
  labels, cycle protection, source hashes and explicit data gaps/frontiers.

- Add explicit offline recipe material plans with aggregate shared demand,
  fixed-yield producer choices, surplus quantities and bounded exact arithmetic.

- Add bounded offline recipe dependency graphs through the local reference CLI
  and MCP, with exact producer alternatives, cycle-safe traversal and explicit
  depth/node/edge limits rather than inferred crafting or unlock plans.

- Retain one separately dated character-bank observation across omitted-bank
  captures, with unknown current counts, explicit historical-only matches and
  independent backfill ordering under the existing transaction and disk limits.

- Read the managed incremental catalogue directly from the knowledge MCP,
  preserving standalone JSON inputs, exact pin checks and offline model reuse.

- Connect the managed incremental world source cache to offline world generation,
  with exact pin checks and one source lock across staging.

- Add a bounded private account inventory with explicit account labels, separate
  character and shared-bank ownership, unknown storage and two read-only MCP
  tools. Test real pilot reads and synthetic account, faction and crash cases.

- Add file-incremental public source caching, fixed disk budgets, atomic
  promotion, crash-safe locks and removal of superseded objects.

- Add a bounded, private owner-capture reference database and two offline MCP
  tools, with recipe edges, separate observed item variants and atomic rebuilds.
- Record the Windows configuration write fault and native-parser reproduction.

- Omit optional selected-recipe profession metadata when its native ID differs
  from the local page. Preserve material conflict guards; test all 20 real
  captured recipes and the talent/session changes through the hosted MCP.

- Add expiring exact current-session snapshot references to character
  resolution, with explicit-character precedence and no automatic live claim.

- Return captured Forever talent allocations for player review without
  generating a native import string or claiming simulator compatibility.

- Recover known Forever recipes from the guarded native unfiltered list when
  the profession-spell API returns an empty result.

- Record real-character private pilot calls for all twelve hosted tools,
  selected-recipe material checks, safe rejection checks and remaining gaps.

- Activate and test the Forever capture addon, current Windows uploader,
  twelve-tool hosted reader and two local reference companions against a real
  saved character export. Record deployment evidence and coverage limits.

- Complete numeric item class and subclass filters in the offline world MCP and CLI.

- Filter cached items by their recorded item level.

- Filter cached quests by their recorded minimum player level.

- Search cached quests by provider area or quest category.

- Search cached NPCs and objects by provider spawn area ID.

- Expose offline quest and item lookup options through the world CLI.

- Resolve cached quest starter supplies and required source items.

- Resolve cached quest chain, parent, breadcrumb and availability references.

- List cached container contents alongside item acquisition sources.

- List cached item rewards from quest lookup.

- List cached items associated with NPC drops, vendors and object drops.

- Resolve item-started and related quests from the local Forever cache.

- Resolve quest starters and finishers in reverse from cached NPC and object records.

- Page cached item drop, vendor and quest reward references.

- Resolve cached creature, object and item quest objective targets.

- Resolve quest starters and finishers in the offline world cache by their original entity types.

- Resolve direct QuestieDB quest references to local record names and hashes on request.

- Sync and build a pinned local QuestieDB Forever cache, with offline MCP lookup and paged name search for quests, NPCs, objects and items.

- Compare explicit alternative recipes for one saved bag target using independent copper-only purchase quotes, with unknown-preserving minima and tied methods.

- Rank saved gear by minimum worst gap from encounter-specific best eligible improvements, with exact regret arithmetic and no extra simulations.

- Page exact incoming public catalogue references by target, with source pointers/hashes and no inferred acquisition or ownership claims.

- Follow bounded exact multi-hop links in the pinned public catalogue, with source hashes, explicit missing targets and partial-budget states.

- Plan explicit standard-reputation standing targets with constant assumed gains, joint captured item/copper budgets, signed bounds and explicit cap/rate uncertainty.

- Estimate combined bag space for grouped fixed quest rewards, deduplicating alternative finishers and preserving unknown reward lists, stack limits and capacity.

- Page non-dominated saved gear across requested encounters, retaining tied sets and exact point-estimate membership without extra simulations; incomplete or over-budget analysis stays unknown.

- Align the gateway probe with the twelve-tool default reader contract, reject duplicate/unsafe discovery entries, keep security checks active under Python optimisation, and close HTTP error responses.

- Index item quantities by exact saved character across explicit captures, with unique-latest selection, ambiguous ties and no pooled account-bank or cross-character total.

- Quote explicitly selected saved bag stacks at captured vendor prices, with partial-price/overflow states and hypothetical wallet reserve projections.

- Join saved local provider vendor/drop/quest references and scoped locations to single or joint recipe restock bag shortages.

- Compare paged saved bulk recipe material, output and status observations without treating absent rows as unlearned recipes.

- Quote saved copper-only merchant offers for single or joint recipe restock bag shortages, without bank credit or purchase actions.

- Search bounded saved-stock craft schedules with backtracking, per-craft output credit, seeded cycles and paged resource-order witnesses.

- Plan up to eight joint recipe restock targets with shared reagent totals, cross-recipe output demand and explicit cyclic-order limits.

- Reuse one local MCP connection across saved gear collection windows, with unchanged source bindings, deadlines and resumable journal checks.

- Require an explicit snapshot store for standalone profile generation, removing the personal default while retaining the existing upgrade owner pin.

- Capture private saved player map coordinates and preview explicit same-map targets as diagram geometry, without movement or travel-route claims.

- Plan recipe restock toward a saved bag quantity, with conservative net yield, exact local recipe review and no craft actions.

- Retain optional encounter-specific gear leaders across completed saved results, independently of the aggregate shortlist and without extra simulations.

- Add an opt-in saved-input report for 24 Forever workflows, with missing/unavailable inputs and explicit unchecked conditions.

- Capture numeric pending mail funds/COD quotes and review selected quotes against the saved wallet without crediting mail money.

- Capture, inspect, search and compare raw player PvP flags without toggles, safety or combat-eligibility inference.

- Review saved quest-group rewards and budgets with deduplicated totals across alternative finishers.

- Group saved quests by retained finisher NPC/object references, with ready/unknown states, filters and paging.

- Capture and review bounded quest starter/finisher references from an optional local provider without quest actions.

- Add exact public knowledge record lookup and paged reference traversal without similarity fallback.

- Find consumable alternatives by exact shared catalogue effect record ID, with normal filters and paging.

- Attach exact local spell-effect records to explicit consumable effect references in hybrid search.

- Make saved base-item presence and catalogue suffix-option evidence explicit in catalogue lookup responses.

- Link listed random-suffix options to exact local records and page reference edges without implying owned variants.

- Attach exact local NPC, zone and faction records to hybrid acquisition-reference results, retaining unresolved links explicitly.

- Reduce local knowledge lookup overhead by combining norm-tolerance checks while retaining full per-request index validation.

- Summarise, search and compare saved player life flags without classifying life state or inferring death/resurrection events.

- Capture player-only raw dead, ghost and feign-death flags during manual Forever exports without resurrection actions.

- Compare saved battlefield status positions and capacity while withholding queue continuity and join/leave inference.

- Find saved battlefield status observations by exact token, slot and minimum matching-slot count.

- Summarise saved battlefield slot statuses with per-token counts and numeric slot lists.

- Observe personal battlefield queue slot status during manual exports, without queue actions or third-party data.

- Compare saved owned-auction cache identities, quantities and raw status without inferring sales or inventory credit.

- Search saved owned-auction caches by exact item, auction ID and raw status, with bounded paged inspection.

- Capture the player's loaded auction cache passively, with numeric-only rows and strict owner-local inspection.
- Preserve JSON-safe integer precision in manual Lua exports.

- Order saved skill plans by distance to the captured cap or an explicit target before paging.

- Plan base skill-rank targets from saved profession and weapon-skill observations.

- Restrict local hybrid item search to explicit candidate IDs without indexing personal inventory.

- Return optional exact public source records alongside hybrid search candidates.

- Extend public hybrid search to enchants, suffixes, spell effects and encounter presets.

- Register the public knowledge companion locally on ICARUS and verify its saved stdio configuration.

- Add a local keyword/vector index and optional read-only MCP companion for pinned public Forever reference records.

- Find saved captures satisfying several exact section statuses together.

- Find saved snapshots by an exact section capture status.

- Compare section capture status and declared scope across saved Forever snapshots.

- Summarise all known capture sections and their reported scope for saved Forever characters.

- Search saved map level ranges for an explicit planning level.

- Find saved characters below, within or above their captured map level range.

- Compare captured character levels with saved map level ranges in travel reviews.

- Compare observed parent maps separately from local maps in saved travel context.

- Compare projected Hearthstone ready times across saved active cooldowns.

- Find the highest-coverage partial set shopping plan within the saved visit limit.

- Show remaining spendable copper after each saved set-shopping stop.

- Show the saved capture time and player map for set-shopping stops.

- Return a partial set shopping plan when saved visits can quote only some pieces.

- Explain why saved set-piece merchant visits cannot produce a complete quote.

- Include assumed travel costs and a visit limit in saved set-piece shopping plans.

- Plan a complete set-piece purchase across multiple saved merchant visits.

- Compare saved quotes for unobserved Forever set pieces across up to four merchant visits.

- Account for a wallet reserve in saved Forever set-piece merchant quotes.

- Quote Forever set pieces from a separate saved visit by the same character.

- Quote unobserved set pieces against a merchant window saved in the same capture.

- Review local acquisition sources for unobserved Forever set pieces.

- Show total and unobserved catalogue pieces for each matching Forever set.

- Show observed owned and equipped piece counts alongside matching set names.

- Show catalogue set names next to IDs in owned-gear search results.

- Resolve unique Forever set-name searches to full owned-set summaries.

- Filter saved Forever owned gear by catalogue set name across equipment, bags and banks.

- Find local Forever catalogue gear pieces by their set name.

- Revalidate saved gear-set projections against the original snapshot before preparing simulator requests.

- Retain validated set-piece projections in loadouts from saved-window rankings.

- Carry projected set-piece changes into offline gear plans and encounter rankings.

- Show how a Forever equipment draft changes equipped catalogue set pieces.

- Identify stored unequipped and unobserved catalogue set pieces in saved Forever gear reviews.

- Break down observed Forever gear-set pieces by equipment, bags and banks.

- Report per-item slot bounds and exact-match feasibility for saved outgoing trade offers.

- Compare readable outgoing trade slots across saved Forever captures, even when the rest of the offer is unreadable.

- Compare saved quest log readiness for quests seen in both dialogue panels.

- Summarise same-capture quest log matches for saved dialogue panels.

- Show same-capture dialogue evidence when inspecting a saved Forever quest.

- Join saved dialogue quest matches with same-capture quest log readiness.

- Find saved dialogue captures by quest ID, list and reported quest flags.

- Compare available and active quests across saved Forever dialogue panels.

- Find saved dialogue options by their reported signed order index.

- Find saved recipe captures within a reported profession skill-modifier range.

- Compare reported profession skill modifiers independently of base ranks.

- Retain the visible profession recipe view's separate reported skill modifier.

- Compare saved recipe-view rank, cap and remaining points for the same profession.

- Find saved recipe captures near the reported profession cap and show compatible rank context in recipe search.

- Capture the visible profession recipe view's reported rank and cap.

- Order saved Forever recipes by reported skill-up count per selected reagent unit.

- Filter saved recipe skill-up ranges and match difficulty in character discovery.

- Retain saved condition readings for equipped replacement candidates during draft revalidation.

- Compare saved equipped source-slot condition when revalidating an equipment draft.

- Show captured source and target slot conditions in Forever equipment selection reviews.

- Show recorded weapon-hand enchant observations in Forever owned gear and item lookup.

- Show same-capture equipped durability in item lookup without a catalogue.

- Show recorded equipped-slot durability in Forever owned-gear reviews.

- Find saved Forever equipment at or below a durability threshold in a specific slot.

- Preserve a copper reserve when finding affordable saved next-level quest plans.

- Filter saved next-level quest XP plans by recorded wallet affordability.

- Find saved Forever captures with enough recorded ready-quest XP for the next level.

- Find saved Forever characters within an XP budget of the next level.

- Find saved Forever pet captures by recorded happiness and loyalty.

- Compare reported pet diet category labels across saved Forever captures.

- Find saved Forever pet captures by a reported food category.

- Show saved pet training-point balances and total accepted food in pet-care comparisons.

- Find saved merchant visits that cover an exact pet-food carried target.

- Quote the shortfall to a carried target for one recorded accepted pet food.

- Find saved merchant visits with qualifying mixed bundles of one accepted pet-food item.

- Quote mixed merchant bundles of one item classified as accepted pet food.

- Find saved Forever captures with low observed carried pet-food stock.

- Show historical Hearthstone cooldown projections in Forever travel comparisons.

- Find saved Forever Hearthstone cooldowns by projected ready deadline.

- Find saved Forever captures by Hearthstone bind name and recorded cooldown.

- Capture, search and compare Forever's reported saved-instance extension flag.

- Filter saved Forever instances by exact reported encounter total.

- Find saved Forever instance rows within a reported encounter progress range.

- Compare reported encounter totals and progress across saved Forever instance rows.

- Retain reported encounter totals and progress in saved Forever instance cache rows.
- Search saved instance warnings by an inclusive projected expiry window.

- Compare a saved instance warning's projected expiry with a caller-supplied timestamp.

- Find saved instance warnings within an exact range of completed or remaining encounters.

- Compare recorded completion flags for uniquely matched tracked achievement criteria.

- Identify tracked achievements with increased or decreased remaining criterion quantities across saved captures.

- Find saved characters whose selected tracked achievement is within an unfinished-criteria limit.

- Filter saved tracked achievements by the number of unfinished criteria.

- Compare currency attachments in one loaded saved message with recorded cap headroom.

- Estimate carried bag space for one loaded message in a saved Forever inbox.

- Optionally require all messages loaded and no unknown attachment slots when searching saved inboxes.

- Find saved item attachments that fit recorded general bag slots without stack merges.

- Find saved currency attachments within a specified amount above recorded cap headroom.

- Compare loaded mail currency attachments with recorded cap headroom in a saved Forever inbox.

- Summarise saved owned-gear skip reasons and count skipped coordinates whose older windows lack a reason.

- Identify duplicate unique items and shared catalogue limits in skipped owned-gear drafts and saved search windows.

- Reject simulator inputs whose saved equipment review records a unique-item or shared catalogue limit conflict.

- Surface saved timers for ready quests within each waypoint map group.

- Project saved ready-quest coin costs and rewards separately for each waypoint map.

- Group ready quests by their captured next waypoint map.

- Summarise explicit turn-in readiness and failure transitions across saved quest logs.

- Find saved quests whose comparable objectives have increased or decreased remaining counts.

- Order the saved quest objective checklist by the number of unfinished objectives.

- Avoid selected flyover nodes when planning flights with saved route previews.

- Avoid selected landing nodes when planning routes across saved Forever flight panels.

- Limit the capture time span across saved Forever flight panels used for route planning.

- Sort saved recipe batches by the smallest observed sole reagent shortfall.

- Limit saved sole-reagent recipe shortfalls to a planned pickup quantity.

- Find saved recipes blocked by a specific sole reagent shortfall.

- Find saved recipes with observed reagent shortfalls for a requested batch size.

- Show how far saved trainer quotes fit the wallet in profession rank order.

- Show the cheapest subset of projected profession trainer quotes within the saved wallet budget.

- Report a combined saved profession trainer quote budget, including missing prices and any wallet reserve.

- Check saved profession trainer lesson prices against wallet copper after a reserve.

- Find saved professions within a rank-point budget or their recorded cap.

- Page through unresolved gear locations in the standalone Forever inventory audit.

- Audit saved Forever gear resolution directly through the local MCP without a simulation setup.

- Optionally shortlist unresolved owned-gear locations before planning.

- Break down owned-gear simulator resolution counts by observed storage.

- Optionally report simulator item resolution counts before collecting owned-gear plans.

- Check strict owned-gear catalogue coverage before enumerating builds or opening a plan journal.

- Report an incomplete owned-gear search when its collection budget expires before the first journal is created. New collection uses a new source fingerprint.

- Find saved Forever captures with an exact spell shortcut and matching recorded resources.

- Distinguish matching, nonmatching and unknown saved spellbook rows for matched shortcuts.

- Show saved hotkeys on action-bar spell resource matches.

- Find saved action-bar spell slots by exact spellbook charge, cast-count and cooldown observations.

- Compare saved instance-group shortfalls against matching size references.

- Limit saved instance group size references by the lockout cache age at capture.

- Compare saved instance-group counts with a matching lockout size reference.

- Compare saved group count targets and identify threshold crossings.

- Compare saved home and instance group counts against a member target.

- Find saved Forever characters within a points distance of an exact PvP rank.

- Compare saved PvP points remaining to an exact rank when reported thresholds agree.

- Compare a saved PvP rank target across captures and report observed target crossings.

- Compare carried quantities alongside an exact saved outgoing trade item.

- Compare one exact base item in saved outgoing trade offers.

- Estimate saved bag space for each side of an exact mail item comparison.

- Project loaded saved currency attachments against each capture's recorded cap headroom.

- Compare recorded currency balances alongside exact saved mail currency observations.

- Compare recorded carried stock alongside saved mail observations for an exact item.

- Compare saved inbox attachment quantities for one exact currency.

- Compare saved inbox attachment quantities for one exact item.

- Show saved pending mail attachments for reputation turn-in materials still missing after bank planning.

- Identify saved quests with objective completion flags that changed in either direction.

- Find changed objective observations across two saved Forever quest logs.

- Compare changes in remaining work for saved quest objectives.

- Compare changed objective indices for an exact saved quest.

- Flag saved quests with all observed objectives finished and no confirmed turn-in readiness.

- List unfinished objectives and missing observations across filtered saved quests.

- Show combined saved wallet and bag capacity for reputation turn-ins.

- Budget assumed reputation turn-in copper costs against the saved wallet and reserve.

- Suggest saved bank locations for reputation turn-in material shortfalls.

- Show how many complete reputation turn-ins the saved bags support and which items limit them.

- Plan up to twenty distinct item costs for a saved reputation turn-in.

- Estimate carried item shortfalls for saved reputation turn-in plans.

- Estimate repeat turn-ins to the next captured standard reputation threshold.

- Compare reserve-adjusted flight affordability, shortfall and spendable copper.

- Compare saved flight fares against each captured wallet after a shared copper reserve.

- Compare saved wallet shortfall and remaining balance for an exact flight destination.

- Show saved flight wallet balance after each fare and spending headroom after the reserve.

- Check saved profession trainer quotes individually against the same captured wallet.

- Show points to saved trainer thresholds and whether each exceeds the observed profession cap.

- Show saved trainer lesson thresholds along a profession rank target.

- Compare saved profession progress and target crossings between captures.

- Find saved Forever professions within an observed rank range and report progress toward a target.

- Check a saved profession's progress toward a target rank and flag targets above its observed cap.

- Count exact saved gear link matches before truncating candidate lists.

- Prioritise exact saved item links before limiting Forever gear replacement candidates.

- Show same-base gear candidates when the saved source link changed.

- Compare saved links for alternative gear locations with the original selection.

- Find alternative saved locations by base item ID when a gear selection's source no longer matches.

- Compare saved Forever equipment selections with a newer capture's exact source locations.

- List saved bank retrievals for ranked Forever loadouts.

- Show saved shortcut keys alongside carried stock targets.

- Report captured carried-stock shortfalls across saved item shortcuts.

- Plan a carried cooldown quantity target from an exact saved action-bar item shortcut.

- Show projected carried cooldown quantities for exact saved action-bar item shortcuts.

- Show captured hotkeys for matching mount and toy action-bar slots.

- Cross-reference saved action-bar item slots with the filtered toy journal.

- Cross-reference saved action-bar spell slots with collected mounts.

- Find collected mounts by recorded spell ID in saved snapshots.

- Plan exact-item cooldowns for a target carried quantity.

- Total exact-item bag quantities by projected cooldown end before paging.

- Project carried-item cooldowns in exact-item snapshot lookups.

- Shortlist saved carried-item cooldowns by their projected end deadline.

- Project saved carried-item cooldown ends against an explicit reference time.

- Compare projected expiry timestamps across saved temporary weapon enchant observations.

- Review projected expiry of saved temporary weapon enchants at an explicit time.

- Distinguish changed equipped item IDs from slot durability changes in saved comparisons.

- Identify damaged equipped items and durability coverage gaps in saved repair reviews.

- Show observed damaged equipment alongside saved repair quotes.

- Budget a copper reserve alongside a saved repair-all quote.

- Compare encounter progress across compatible saved instance lock warnings.

- Find saved instance warnings by encounter name and defeated state.

- Search saved Forever instance lock warnings by encounter progress and timer.

- Review completed and pending encounters from saved instance lock warnings.

- Filter saved reset schedules by the cache update age recorded at capture.

- Distinguish unknown timers and out-of-window rows in saved reset schedules.

- Filter saved reset schedules by captured instance difficulty, lock, extension and group size.

- Compare a selected PvP rank with saved thresholds and rank caps.

- Show the combined trainer reserve and lesson shortfall, including when some prices are unknown.

- Show per-lesson affordability and shortfalls after a trainer budget reserve.

- Plan the cheapest saved trainer lessons after a reserve without filtering out other lessons.

- Preserve saved trainer prerequisite candidates when lesson filters hide them.

- Show pet lesson level gaps against the separately observed active pet.

- Compare pet trainer point and level observations with active-pet data from the same save.

- Compare expected outgoing trade items with separately observed carried stock.

- Estimate carried bag space for selected saved buyback entries.

- Estimate carried bag space for item bundles in a saved merchant cart.

- Estimate carried bag space for matching loaded inbox attachments.

- Estimate carried bag space for requested items visible in saved loot windows.

- Show saved flight paths when the starting budget is unknown or upfront expenses exceed it.

- Show the saved flight legs behind unsuccessful route searches when a connection was observed.

- Include the saved starting repair quote in manual flight itinerary budgets.

- Check a starting-wallet reserve for manually selected saved flight itineraries.

- Estimate shared carried bag space for combined profession batch outputs.

- Estimate carried bag space for captured profession recipe output ranges.

- Estimate bag space for quest item rewards from affordable turn-ins.

- Compare currency from affordable quest turn-ins with captured cap headroom.

- Estimate captured wallet affordability for selected quest item rewards.

- Estimate captured wallet affordability for selected currency reward turn-ins.

- Show how much renown a selected quest plan can fund from the captured wallet.

- Plan saved ready quest turn-ins for a renown quantity or the recorded next rank.

- Show hypothetical carried stack headroom for saved quest reward bag-space estimates.

- Estimate saved general bag space for selected quest rewards of a target item.

- Optionally count recorded carried items toward saved quest item targets.

- Plan saved ready quest turn-ins for item targets, with optional recorded reward choices.

- Optionally plan one recorded currency reward choice per saved ready quest.

- Plan saved ready quest turn-ins against an explicit fixed currency reward target.

- Show wallet feasibility for selected saved quest honour turn-ins.

- Plan saved ready quest turn-ins against an explicit honour reward target.

- Find and shortlist saved Forever quests by recorded honour reward.

- Compare saved quest item, currency and renown rewards separately from optional choices.

- Compare recorded quest rewards, required copper and wallet shortfalls across saved Forever captures.

- Compare saved Forever quest progress by exact quest title.

- Find and compare saved tracked Forever achievements by exact name.

- Find saved Forever renown and paragon progress by exact faction name.

- Find saved Forever currency balances and cap headroom by exact currency name.

- Compare saved Forever currency balances by exact currency name.

- Compare saved Forever reputation progress by exact faction name.

- Find saved Forever standard reputation ranks by exact faction name.

- Report the lowest fully recorded fare and budget shortfall for unsuccessful saved flight searches.

- Explain saved Forever flight search failures using observed reachability and fare coverage.

- Plan saved Forever flight routes by exact destination name.

- Find saved Forever flight visits by exact reachable destination name.

- Compare observed flight preview paths for saved Forever destinations.

- Compare saved Forever fares and affordability for an exact flight destination.

- Compare recorded prerequisites for named Forever trainer lessons.

- Compare saved Forever trainer prices and availability for an exact lesson name.

- Compare recorded item and currency costs in saved merchant bundles.

- Compare saved Forever merchant bundle prices for a specific currency.

- Compare saved Forever merchant bundle prices for a specific item.

- Compare where a specific item shortcut was recorded on saved Forever action bars.

- Compare where a specific spell was recorded on saved Forever action bars.

- Find saved Forever action-bar spell slots by exact spellbook name.

- Find saved Forever spellbook captures by exact spell name.

- Find saved Forever toy journal captures by public toy name.

- Inspect saved Forever toy journal rows by public toy name.

- Find saved collected Forever mounts by public mount name.

- Require a storage-wide bag review for quest bank withdrawal plans.

- Optionally use recorded bank stack limits in saved restocking estimates.

- Estimate saved restocking bag space using agreeing carried stack limits.

- Estimate saved stack consolidation using agreeing captured stack limits.

- Capture reported Forever stack limits for saved item locations.

- Scope saved stack consolidation estimates to a specific bag or bank tab.

- Find saved crafting supplies or shortfalls within a specific bag or bank tab.

- Find saved captures by item quantity in a specific bag or bank tab.

- Compare recorded item quantities by bag and bank container across saved captures.

- Show saved bag and bank quantities by container in catalogue-free item searches.

- Filter saved Forever owned gear by a specific bag or bank container.

- Report occupied slots by observed container in saved Forever owned-gear reviews.

- Find saved Forever pet journal species by public species name.

- Sort saved Forever local quest shortlists by highest recorded XP reward.

- Find saved Forever quests by recorded XP reward, copper cost and wallet affordability.

- Find saved Forever elite and group quests by recorded difficulty and suggested group size.

- Find saved Forever quests by recorded renown reward faction.

- Find saved Forever quests offering a recorded fixed or choice currency reward.

- Find saved Forever quests offering a recorded fixed or choice item reward.

- Find saved Forever quests by objective kind, completion and known remaining quantity.

- Find saved Forever quests by exact title and return matching quest IDs.

- Sort saved Forever local quest shortlists by recorded timer when requested.

- Page through saved Forever local quest matches within each capture.

- Include a bounded matching quest shortlist in saved Forever local-map searches.

- Find saved Forever quests whose next waypoint is on the captured player map.

- Find saved Forever captures by the recorded player map name.

- Show the captured player map for saved Forever merchant visits and shopping stops.

- Show cumulative wallet impact at each saved Forever merchant checklist stop.

- Group saved travel-adjusted Forever shopping plans into per-visit checklists.

- Check saved Forever split restocking plans against a wallet reserve.

- Show the saved wallet remainder or shortfall for travel-adjusted Forever restocking.

- Cap the number of visits in a saved Forever merchant restocking plan.

- Compare saved Forever restocking plans with a different assumed cost for each visit.

- Compare split restocking plans with an assumed copper cost per merchant visit.

- Plan saved Forever restocking across merchant visits by choosing one complete quote per item.

- Compare independent saved Forever merchant quotes for one bag restocking shortfall.

- Compare residual Forever bag shortfalls with readable loot from a saved capture.

- Explain finite, sold-out and extended-cost offers in saved Forever restocking quotes.

- Show hypothetical bag space if restocking items can merge into existing carried stacks.

- Estimate bag slots for saved Forever restocking including quoted merchant bundle surplus.

- Flag restocking stack assumptions contradicted by saved carried stacks.

- Estimate general bag space for saved Forever restocking using supplied stack limits.

- Allow saved Forever bag restocking to reference a separate compatible inbox capture.

- Show pending item attachments alongside residual Forever bag restocking shortfalls.

- Show pinned local catalogue sources for residual Forever bag restocking shortfalls.

- Show captured item source references for residual Forever bag restocking shortfalls.

- Check saved Forever restocking quotes against an optional wallet reserve.

- Quote residual bag restocking shortfalls from a saved Forever merchant visit.

- Review a saved Forever bag restocking plan and page its bank source locations.

- Show observed bank restocking quantities in saved Forever bag shortfall searches.

- Find saved inventory requirements with observed shortfalls in one storage.

- Break down Forever simulator resolution counts by observed storage.

- Count matching Forever owned-item locations by simulator resolution before paging.

- Filter saved Forever owned items by their exact simulator resolution status.

- Page observed owned-item locations by whether their base ID matches the pinned Forever catalogue.

- Let owned-gear evaluation withhold simulation when observed items lack a catalogue match.

- Let Forever owned-gear evaluation require all four storage sections before collection.

- Apply optional latest-capture uniqueness and coverage checks in the Forever owned-gear evaluator.

- Allow explicit character resolution to require section coverage on the newest capture.

- Allow explicit character resolution to report tied latest saved captures.

- Find saved Forever trainer visits with lessons affordable after a balance reserve.

- Find saved Forever temporary weapon enchants by projected expiry.

- Show the shortest matching saved quest timer in Forever timed-quest searches.

- Find saved Forever quests by recorded timer or projected historical expiry.

- Find saved Forever world bosses by timer or cache age without a boss name.

- Find saved Forever dungeon and raid observations by criteria without an instance name.

- Compare saved Forever equipment slots crossing a durability threshold.

- Compare saved carried-item cooldown observations for an exact Forever item ID.

- Compare saved Forever crafting preparation for a requested selected-recipe batch.

- Find saved Forever flight quotes that preserve a requested wallet reserve.

- Compare saved Forever visible dialogue options while retaining duplicate counts.

- Find saved Forever pet commands by exact token and recorded active state.

- Compare saved Forever pet action-bar context and observed slot changes.

- Find saved Forever pet action spells by exact ID and captured flags.

- Verify saved buyback search and partial quotes through the packaged Forever fixture.

- Explain saved Forever bag space changes by numeric bag slot.

- Compare saved Forever repair quotes and wallet shortfalls across captures.

- Compare saved Forever merchant buyback entries independently of slot order.

- Find saved Forever buyback quotes that fit the captured wallet after reserving copper.

- Search saved Forever buyback entries by item, quantity and whole-entry price.

- Scope saved snapshot search and coverage totals to an exact client build and variant.

- Verify merchant, trainer, flight and dialogue search through the packaged Forever fixture.

- Verify closed-bank coverage and unknown stock through the packaged Forever MCP fixture.

- Verify recipe and quest planning through the packaged Forever fixture's MCP readback.

- Verify packaged Forever synthetic exports through the CLI importer and local MCP readback.

- Summarise section coverage across all matching saves independently of snapshot paging.

- Inspect selected snapshot section coverage without returning payloads or unavailability reason text.

- Resolve an explicit saved character to the newest capture containing required sections.

- Distinguish unavailable and unrecorded sections in saved snapshot comparisons.

- Discover recognised snapshot section names and Forever-only section restrictions through MCP capabilities.

- Find saved captures missing requested sections and distinguish recorded unavailability.

- Find saved captures that contain every requested snapshot section.

- Filter saved Forever weapon enchants by type and inclusive charge range.

- Compare saved Forever weapon enchant readings separately for each hand.

- Find saved Forever weapon enchants by hand, exact ID, charges and reported timer.

- Page through saved stack groups independently of item locations.

- Review identical saved stacks separately in Forever character or account banks.

- Show saved bag locations for hypothetical disjoint whole-stack pairs.

- Count disjoint whole-stack pairs that fit the assumed saved bag capacity.

- Total hypothetical bag slot savings across all matching saved stack groups.

- Estimate saved bag stack consolidation under a caller-supplied capacity.

- Review saved carried stacks with identical item links without exposing links or producing operations.

- Show exact saved Forever aura readings on each side of a comparison, even with partial coverage.

- Compare a specific saved Forever aura even when the full changes list is truncated.

- Compare saved Forever aura rows and application counts by group and spell ID.

- Filter saved Forever aura matches by observed application count.

- Find saved Forever captures containing an exact helpful or harmful player aura.

- Compare saved Forever health and power by missing units and percentage-point change.

- Filter saved Forever resources by a percentage range and exact primary power type.

- Find saved Forever captures by recorded health or primary power percentage.

- Compare saved Forever PvP next-rank thresholds and remaining points for matching rank and reported season.

- Compare saved Forever PvP cap ranks, thresholds and distances across matching reported season IDs.

- Find saved Forever PvP captures within a point limit of a reported rank cap.

- Find saved Forever PvP captures within a point limit of their reported next rank threshold.

- Filter saved Forever group context by an inclusive member-count range.

- Compare saved Forever PvP rank readings when both captures report the same season ID.

- Compare saved Forever spell charges, cast counts and cooldown flags for shared exact reported IDs.

- Compare saved Forever spell usability readings for shared exact reported IDs.

- Show saved Forever action slots that gained a spellbook match between captures.

- Flag conflicting saved usability or insufficient-power readings for exact Forever action spell IDs.

- Show captured spellbook usability and power flags for exact Forever action spell IDs.

- Flag conflicting saved spellbook resource readings for exact Forever action spell IDs.

- Flag saved Forever action spells with multiple captured base-ID aliases.

- Highlight saved Forever action-bar spell slots without a captured spellbook match.

- Look up saved Forever quest acquisition sources after suggested bank withdrawals.

- Locate and page through saved bank slots for suggested Forever quest item withdrawals.

- Quote saved Forever quest item shortages after suggested bank withdrawals.

- Suggest saved bank withdrawals for Forever quest item bag shortfalls.

- Look up saved provider acquisition references for Forever quest item shortfalls.

- Look up local catalogue acquisition sources for saved Forever quest item shortfalls.

- Summarise saved stock coverage for user-supplied Forever quest item checklists.

- Recheck saved Forever quest item requirements against a compatible newer inventory capture.

- Quote saved merchant prices for user-supplied Forever quest item shortfalls.

- Check user-supplied Forever quest item requirements against saved inventory.

- Show saved objective progress totals by type when inspecting a Forever quest.

- Highlight the earliest saved timed quest that was ready to turn in.

- Show saved Forever repair affordability directly when inspecting a repair quote.

- Find saved Forever repair visits that leave a requested amount of copper after repairs.

- Show affordability and remaining copper after the saved Forever repair-all quote.

- Find saved Forever captures with equipped slots at or below a durability threshold.

- Shortlist saved Forever equipment slots by an exact durability threshold.

- Compare saved Forever equipment durability by observed slot.

- Apply saved capture time bounds when evaluating a named Forever character's owned gear.

- Select an exact saved Forever client build when evaluating a named character's owned gear.

- Resolve explicitly selected characters against an exact saved client identity.

- Resolve an explicitly selected character within a requested saved capture window.

- Filter combined saved Forever reset schedules by dungeon, raid or world boss.

- Show captured dungeon and raid lockout details in the combined Forever reset schedule.

- Limit combined saved Forever reset schedules to a requested play window.

- Merge saved Forever instance and world boss reset schedules in character summary.

- Show a chronological schedule of saved Forever resets after the reference time.

- Highlight the next saved Forever reset and all slots sharing its projected time.

- Compare saved Forever dungeon, raid and world boss reset projections with an explicit reference time.

- Show local catalogue acquisition references in Forever producer previews.

- Compare saved ingredient acquisition sources across Forever producer previews.

- Compare saved merchant prices across Forever producer previews.

- Page through all saved Forever producer alternatives in groups of four previews.

- Compare acquisition and bank withdrawal needs across saved Forever producer previews.

- Preview full saved Forever reagent-chain outcomes for up to four alternative producers.

- Flag alternative Forever reagent producers that would immediately cycle back into the active chain.

- Compare alternative Forever recipe ingredient shortfalls against the modeled chain balance.

- Compare direct reagent requirements for alternative saved Forever recipe producers.

- Compare saved yield and charge evidence when a Forever reagent has multiple captured producers.

- Page through saved Forever reagent-chain bank withdrawal locations.

- Report the full number of suggested Forever withdrawal slots when location output is truncated.

- Prefer larger captured stacks to minimise bank slots in Forever chain withdrawal guides.

- Locate suggested Forever reagent-chain withdrawals in captured bank slots.

- List starting materials still short against observed storage in Forever reagent-chain stock plans.

- List suggested saved bank withdrawals for Forever reagent-chain starting materials.

- Highlight the earliest saved material or nonmaterial checkpoint in a Forever reagent chain.

- Combine saved material, charge and condition checks in Forever reagent-chain stock plans.

- Summarise met, unmet and unknown saved crafting conditions across Forever reagent-chain steps.

- Summarise saved charge coverage across the full Forever reagent-chain plan.

- Show saved cooldown state and timer estimates for Forever reagent-chain steps.

- Show saved craft and recraft tracking membership for each Forever reagent-chain recipe.

- Show saved craftable counts and per-step shortfalls in Forever reagent chains.

- Identify the saved unmet crafting conditions for each Forever reagent-chain step.

- Carry compatible same-capture selected recipe conditions into Forever bulk recipe reviews and reagent chains.

- Highlight the first known recipe charge shortfall in saved Forever reagent-chain stock plans.

- Show the conditional base yield of charge-covered crafts at each saved Forever reagent-chain step.

- Show the conditional base yield of requested Forever crafts covered by saved recipe charges.

- Show how many crafts at each Forever reagent-chain step fit the saved recipe charges.

- Find saved Forever snapshots that report an exact profession spell ID.

- Look up an exact spell ID in a saved Forever profession observation.

- Report shared spell IDs when comparing two saved Forever observations of the same profession.

- Compare saved Forever party, raid and own-player leadership flags by group category.

- Show whether saved Forever trade shortfalls fit within the remaining snapshot slots and their quantity bounds.

- Detect saved Forever trade mismatches when too few unreadable slots remain to cover distinct missing items.

- Compare expected outgoing trade items with a saved Forever trade offer.

- Show saved Forever PvP threshold and cap distances directly in PvP snapshot inspection.

- Distinguish filtered Forever trainer lesson slots from slots missing in the saved capture.

- Show how far an ordered Forever trainer lesson plan gets after reserving part of the saved balance.

- Show a separate after-reserve budget in saved Forever trainer projections.

- Reserve copper or pet training points when shortlisting affordable saved Forever trainer lessons.

- Shortlist individually affordable saved Forever trainer lessons using the recorded wallet or pet points.

- Shortlist saved Forever trainer lessons by recorded copper or pet training-point prices.

- Apply an explicit total fare ceiling to saved Forever flight route searches.

- Shortlist saved Forever flight destinations by a recorded fare ceiling.

- Show observed pet food item coverage in saved Forever pet-care comparisons.

- Include saved bag locations and counts when inspecting Forever pet care.

- Show pet food quantities and stack counts by item in saved Forever bag summaries.

- Show shared toy coverage in saved Forever journal comparisons.

- Break down saved Forever pet journal species by observed owned and unowned row presence.

- Filter saved Forever pet journal species by observed owned and unowned row presence.

- Filter saved Forever mount journal rows by reported usability and favourite flags.

- Filter saved Forever toy journal rows by recorded collection and favourite flags.

- Count favourites and collected favourites in saved Forever toy journal summaries.

- Look up exact toy IDs and recorded flags when inspecting a saved Forever toy journal.

- Find saved Forever toy journal captures by exact item ID and recorded collected or favourite flags.

- Look up a mount and its recorded flags when inspecting a saved Forever mount journal.

- Count reported usable and favourite mounts in saved Forever character summaries.

- Count reported usable and favourite mounts on each side of a saved Forever comparison.

- Look up a specific species and row-count range when inspecting a saved Forever pet journal.

- Find saved Forever pet journal species by inclusive ranges of observed owned and unowned rows.

- Show shared species coverage in saved Forever pet journal comparisons.

- Include unloaded inbox message counts in saved Forever crafting plans that show pending reagents.

- Show unloaded messages and unreadable slots alongside saved Forever attachment matches.

- Show unloaded inbox message counts in saved Forever character summaries.

- Show the number of unloaded messages on both sides of a saved Forever attachment comparison.

- Show the saved wallet shortfall for the priced portion of a Forever reagent bundle quote.

- Show partial bundle quote subtotals and why saved Forever reagent shortages remain unpriced.

- Quote whole-bundle combinations for saved Forever reagent shortages and restock plans.

- Find saved Forever merchant visits by the cost of a whole-bundle combination.

- Optimise copper-only merchant bundle combinations for an exact item or currency in a saved Forever visit.

- Identify the cheapest qualifying single copper-only offer in saved Forever merchant quantity plans.

- Report whether captured merchant stock establishes quantity coverage for saved quotes.

- Apply the saved Forever merchant stock-state filter when inspecting matching offers.

- Filter saved Forever merchant visits by reported unlimited, limited, or sold-out stock.

- Compare projected expiry timestamps for saved Forever quest timers.

- Show the timed quest checklist for filtered saved Forever quest logs.

- Add a timed quest checklist to saved Forever character summaries.

- Filter saved Forever timed quests within a projected expiry window.

- Show projected expiry timestamps for saved Forever quests returned by a deadline search.

- Filter saved Forever timed quests by projected expiry deadline.

- Filter saved Forever quest objectives by an inclusive range of remaining units.

- Show recorded objective quantities by kind when comparing a saved Forever quest.

- Compare reported reset durations across saved Forever world boss captures.

- Show projected reset timestamps in time-bounded saved Forever lockout searches.

- Search saved Forever instance and world boss resets within a historical time window.

- Find saved Forever instance and world boss resets projected at or before a deadline.

- Find saved Forever loot captures with unreadable or unclassified slots.

- Compare saved Forever loot windows by displayed item quantities, reported currency and slot counts.

- Compare saved Forever recipes by minimum base output per unit of a selected required reagent.

- Filter saved Forever recipes by their reported relative difficulty.

- Compare captured Forever recipe skill-up flags, counts and difficulty across saved profession views.

- Compare bulk Forever recipe cooldown observations across saved captures of the same profession.

- Compare reported Forever skill modifiers and temporary points independently of base ranks.

- Search and inspect saved Forever skill lines by exact reported modifiers and temporary points.

- Filter saved Forever recipes by an explicitly reported daily cooldown flag.

- Filter saved Forever recipes by the low end of their reported base yield per craft.

- Sort saved Forever recipes by reported minimum base output per craft.

- Shortlist saved Forever recipe timers by an estimated end deadline.

- Show estimated cooldown end times in saved Forever recipe cooldown searches, based on the original recipe capture.

- Sort saved Forever recipes by reported cooldown time remaining.

- Sort saved Forever recipe searches by reported skill-ups before paging.

- Find saved Forever captures by exact reported PvP season ID.

- Capture a stable reported Forever PvP season ID and compare saved IDs.

- Find saved Forever captures by reported home or instance group context.

- Find saved Forever captures by an inclusive range of reported PvP ranks.

- Find saved Forever captures by base item ID in the outgoing trade offer.

- Compare saved outgoing trade offers by base item ID in Forever.

- Compare saved Forever personal PvP observations and cap distances side by side.

- Compare reported home and instance group context across saved Forever captures.

- Filter Forever owned-gear review by simulator input availability before paging.

- Explain unresolved Forever gear candidates in owned-item reviews and plan
  exclusions, including unreadable links and unresolved enchant or suffix references.

- Report per-slot candidate locations omitted before gear enumeration because
  their simulator item could not be resolved. Carry the counts through saved
  window merges, journal status and owned-gear evaluation.

- Allow gear-window merges and journals to use each report's explicit candidate
  scan budget. Older reports retain the 256-location default.

- Reuse owned-gear pages within one checked collection invocation using bounded
  serialized copies. Preserve fresh baseline/source validation, ordinary page
  checks and cache-full fallback; report numeric cache statistics only.

- Add an explicit 1–4096 per-slot candidate scan budget to ranker, saved-window
  collection and full owned-gear evaluation. Default stays 256; preserve complete
  scans, exact modifier variants, physical copies and same-version resume scope.

- Add passive personal group context for explicit home/instance categories,
  strict local readers and MCP summaries. Keep category unknowns separate from
  solo state; omit roster identities and all social actions.

- Capture bounded optional PvP total-rank thresholds and calculate historical
  points remaining to reported caps. Preserve per-rank unknowns, legacy output
  and false eligibility claims; do not infer season binding or earned-point gains.

- Add passive personal Forever PvP rank progression capture, strict owner-local
  readers and numeric MCP summaries. Retain reported weekly caps and explicit
  unknowns without scoreboard data, queue actions or eligibility claims.

- Repair the addon talent roundtrip fixture to return the requested native node
  ID during its Forever family-switch case. Keep strict production identity checks.

- Add passive Forever player trade-offer capture, strict local readers and MCP
  numeric summary. Limit observation to six normal outgoing item slots, preserve
  unknowns and keep offers separate from owned stock. No trade actions or partner data.

- Add optional per-encounter improvement floors to owned-gear evaluation and
  saved-journal ranking. Filter before top selection, including partial pages;
  retain explicit threshold, units and candidate-instance exclusion accounting.

- Validate pinned Hunter pet attack-speed enums before requests and prepared
  merging. Share type/uptime validation and retain template pet assumptions in
  final reports. Preserve captured level-60 enforcement and false native proof.

- Reject unsupported Hunter ammunition enum selections before review/prepared
  simulation execution. Carry pinned template ammo ID/ranged-DPS reference into
  final context, with identity, availability and native-effect proof false.
  Preserve supported/default/null request values; no capture or stock inference.

- Carry numeric equipped-bag observations from MCP equipment reviews through
  prepared/merged requests to final encounter quiver diagnostics. Validate the
  pinned quiver enum before simulation and retain partial/unavailable evidence.
  Do not infer absence, apply bonuses, optimise quivers or claim native accuracy.

- Add optional stable equipped-item identity to non-backpack bag-capacity
  observations, with guarded APIs, strict paired fields and duplicate-mapping
  suppression. Preserve base capacities on optional failures. Package0.53.0-dev
  offline; no stock credit, simulator quiver validation or installation.

- Add opt-in observed_item_capacity_desc recipe search ordering with explicit
  material scope, finite item capacities first and numeric recipe-ID ties.
  Preserve legacy default output and original recipe/cooldown provenance;
  no shared-stock allocation, skill-gain prediction or craftability claim.

- Add list_snapshots.gossip_option for same-row saved dialogue discovery by
  label, option/spell ID or raw status/flags. Preserve unknown fields, owner
  isolation, latest-before-predicate selection and bounded ordered results;
  infer no NPC identity, service availability or selection eligibility.

- Add passive Forever visible-gossip-option capture, strict Rust/Python readers,
  raw MCP inspection and summary counts. Preserve nullable IDs and raw reported
  metadata, guard restricted values and require stable visible projections.
  Package 0.52.0-dev offline; no selection, installation or native qualification.

- Rank the completed-candidate intersection of an unfinished encounter page,
  requiring every requested encounter and its baseline. Retain bounded saved
  loadouts in final partial rankings without advancing the unfinished page or
  claiming full coverage, statistical optimality or owned BiS.

- Preserve checked encounter engine/profile/fingerprints/settings and baseline
  identities in final saved-journal and unified gear-evaluation reports. Keep
  unvisited encounters and absent baselines explicit; attach baseline metric
  values to ranked-loadout evidence without exporting private samples or paths.

- Clarify MCP policy evidence: explicit false Blizzard authorisation, complete
  applicable-terms review and absolute-guarantee flags, scoped review date and
  per-source retrieval outcomes. Existing deny-by-default controls unchanged.

- Add opt-in saved instance/world-boss reset timestamp projections from capture
  time and recorded duration. Keep negative/overflow durations unknown, raw data
  and cache age separate, and current availability/extension outcomes unverified.

- Guard skill-line namespace/getters before use and reject API replacement or
  differing consecutive row projections. Preserve partial/collapsed coverage
  and raw bonuses; verify development addon 0.51.0-dev offline without installation.

- Add Forever saved skill-line discovery and paged inspection by ID, category,
  base rank, cap and points to the observed cap. Preserve unknown categories,
  latest-capture selection, owner isolation and raw bonuses; infer no learning
  state or training eligibility. No addon or live changes.

- Feed queried talent allocations into equipment reviews, MCP comparison and
  simulator preflight. Reject known inactive-zero mismatches before execution,
  validate standalone review groups, and report one coherent queried-definition
  comparison scope. Missing definitions remain unknown; legacy captures unchanged.

- Capture optional queried-entry talent allocations, including explicit inactive
  zero ranks, with strict cross-reader linkage and 64-entry/node, 4096-entry
  limits. Add explicit MCP simulator-string preparation only for exact pinned
  class definitions/rank limits with known committed state; otherwise refuse
  preparation. No native import, talent action, optimisation or legality claim.

- Add list_snapshots.loot_observation to discover historical item/raw-currency
  observations by same-capture readable quantity, or money-slot presence.
  Require an actual matching row even for zero; preserve latest/unknown/owner
  boundaries and keep loot separate from inventory, funds and pickup rights.

- Guard spellbook API namespaces, nested enums and getter functions before use.
  Keep required failures unavailable and optional level/usability failures local
  to those fields. Restore spellbook to typed-loot whole-capture fixtures;
  verify source-only addon 0.49.0-dev without installation or live testing.

- Observe stable visible loot currency types with raw API IDs/quantities, plus
  money-slot presence without inferred amounts. Add strict readers and separate
  summary counts; retain unknown rows and exclude all displayed loot from stock
  and balances. No looting, UI actions or native qualification.

- Extend captured_talent_loadout with an optional saved-Forever simulator-string
  comparison using the embedded pinned map. Return numeric purchased-rank
  conflicts and explicit partial/staged/unknown evidence directly through MCP;
  preserve native import availability and existing Retail review behaviour.

- Bundle a reproducible nine-class talent-definition map from pinned simulator
  source. Carry non-personal purchased-rank observations into equipment reviews,
  reject known template conflicts and staged changes before simulation, and
  retain unverified partial observations in plan-only reports. No automatic
  talent selection, game action or full allocation/model accuracy claim.

- Add bounded stable Forever trait-definition observations, keeping purchased
  ranks separate from active/boosted ranks and omitting uncertain metadata.
  Validate tree/count/rank linkage in both readers and expose unverified-mapping
  summaries. Qualify uninstalled addon 0.47.0-dev offline; no talent actions.

- Discover saved captures that cover every item in a bounded shopping/reagent
  list within one explicit storage. Count requested items in one scan, compose
  profession filters and preserve unknown/latest/shared-bank boundaries without
  crafting, transfer or cross-character stock claims.

- Discover saved characters by one item's observed quantity in one explicit
  storage, without a simulator catalogue. Preserve newest-before-filter
  selection, unknown storage and per-capture shared-bank boundaries; no sums
  across characters or current ownership/access claims.

- Align Python base inventory structure with the Rust reader: reject unsupported
  item fields, invalid IDs/keys/shapes, malformed links/GUIDs and bank-family or
  container collisions before ingestion writes. Preserve valid optional values.

- Filter and page historical bag cooldown observations by item IDs, status,
  enabled flag and inclusive timer bounds, with numeric ordering, separate
  unknown/nonmatching counts and explicit missing-versus-empty results.

- Align Python item stack-count validation with the Rust reader: carried/bank
  items require positive u32 integers; equipment accepts absent/null counts only.
  Reject malformed captures before ingestion writes, preserving valid history.

- Join historical cooldown observations into exact matching bag locations in
  item lookup, with matching-location counters before pagination and independent
  per-capture evidence. Preserve old capture output and inventory quantities.

- Capture optional passive Forever carried-item cooldown observations in a
  separate source-linked section, preserving unreadable/changed rows as unknown.
  Add strict cross-reader validation and historical summary counters; qualify
  uninstalled capture-only addon 0.46.0-dev offline, without item activation.

- Qualify the saved empty-ring search with actual pinned engine simulations,
  paired numeric evidence, warm checkpoint reuse and uncached direct-run
  comparisons; no game or general BiS qualification.

- Enumerate optional occupied-slot removal choices through positional collection,
  saved-plan validation/replay, owned evaluation and retained winner loadouts.
  Bind the opt-in to resume identity and validate declared choices against
  retained baseline occupancy; no game actions or full BiS claim.

- Add explicit desired empty slots to positional Forever equipment reviews,
  including independent batch drafts, retained previous-item evidence and
  occupied-slot/target guards. No gear movement or automatic search expansion.

- Connect explicit name-and-realm selection to owned-gear evaluation through
  the owner's MCP store; pin the selected historical snapshot and retain
  unknown active identity, shared deadlines and existing resume bindings.

- Preserve per-encounter numeric simulation evidence on final saved-journal and
  owned-gear leaders, including baseline request identity and available paired
  or marginal death intervals, without extra runs or aggregate confidence claims.

- Cache optional public provider NPC/object spawn references for retained recipe
  reagents, with bounded entity/area/point reads and strict reader validation.
  Join only relevant records into chain acquisition output, preserving provider
  area percentages/phase IDs and explicit unknowns without routing or native
  visibility claims. Qualify uninstalled capture-only 0.45.0-dev offline.

- Compare saved readable loot with up to 64 distinct base-item requirements,
  preserving unknown slots and conditional coverage without inventory credit,
  current lootability or acquisition actions.

- Search and inspect saved spellbook resources with shared same-row charge/cast-
  count ranges and cooldown flags, including resource-only capture discovery,
  explicit unknown counters and unchanged legacy ID-query projections.

- Capture optional stable public spell charges, reported cast counts and cooldown
  flags, preserving restricted/unknown values as absent. Add bounded row summaries
  and exact reported-spell-ID action-bar resource references; no timer/GCD reads,
  recharge inference or casting. Qualify uninstalled 0.44.0-dev package offline.

- Add passive Forever visible-loot-window capture, strict bounded Python/Rust
  readers and an owner-local summary of stable item quantities. Preserve unknown
  slots, omit names/links/source identities and exclude displayed loot from owned
  inventory. Source/offline only; native testing and installation remain deferred.
  Align Python unavailable-section metadata validation with Rust, rejecting
  captured/unavailable conflicts and invalid section names or reason values.

- Carry selected-recipe capacity basis, combined saved item/charge capacity and
  captured cooldown state into catalogue acquisition projections, preserving
  recipe/output matching, unknowns and independent bulk-recipe evidence.

- Distinguish explicit zero-item recipe capacity from unavailable material data,
  retaining original saved charge limits for free fixed requirements even without
  inventory; preserve legacy finite material-capacity fields and unknown charges.

- Account cumulatively for repeated producer recipes in reagent-chain charge
  checks and stock preparation, preserving per-request evidence, unknown charge
  counts, original capture provenance and ordinary unique-recipe batch outputs.

- Filter bulk recipe discovery by captured cooldown state, observed charge minimum
  and remaining-time maximum, with same-row composition, explicit unknown numeric
  predicates and original recipe provenance when inventory is refreshed.

- Capture optional stable public bulk-recipe cooldowns/charges, preserve strict
  Python/Rust reader parity and feed original-capture evidence into search and
  recipe/batch planning. Share guarded selected-recipe capture; qualify the
  capture-only 0.42.0-dev package offline without installing it.

- Propagate all six simulator ranking metrics through encounter, page, journal
  and unified owned-gear workflows, with role-specific improvement units, zero-
  baseline handling, weighted/worst objectives and isolated role checkpoints.

- Include in-scope equipped-item moves with empty source slots in positional
  gear searches, preserving selected-replacement budgets, physical-source and
  legality guards, retained exact layouts and legacy defaults.

- Carry bounded inventory scope/gap evidence through merged gear windows,
  restart status and final owned-gear evaluation, with strict metadata validation
  and explicit unknown legacy evidence; keep ownership/BiS proof separate.

- Allow recipe material searches to use an explicit no-older same-character
  inventory capture, preserving original recipe/skill-up evidence and exposing
  separate provenance without merging missing banks from old observations.

- Add worst-encounter DPS-gain ranking to saved-journal and unified owned-gear
  evaluation, retaining weighted average as default and reusing simulation
  checkpoints when changing objectives. Expose per-loadout gain range and score.

- Include exact saved equipment and physical-source selections in ranked
  journal/owned-gear results, with checked snapshot/report provenance and
  explicit historical-location/native-eligibility limits.

- Connect opt-in exact positional equipment through MCP review, retained plans
  and owned-gear evaluation, gating execution and cached results on the qualified
  engine hash/capability. Preserve legacy defaults and other legality guards;
  refuse positional bulk execution. Verify the two-encounter workflow offline.

- Build and qualify an isolated opt-in positional equipment simulator from
  pinned local inputs, preserving paired-slot gaps and rejecting lost/misfit
  modifiers; add capability metadata without changing MCP/adapter guards.

- Add a resumable all-slot owned-gear evaluation command combining bound plan
  collection and multi-encounter saved simulation under shared deadlines, with
  separate coverage/resolution evidence and no best-in-slot claim.

- Join recipe-chain external shortages to saved owner-local provider references,
  preserving capture provenance, partial/truncated categories and identity
  guards independently of stock, quotes and catalogue annotations.

- Add optional source-only capture of bounded recipe reagent source IDs through
  a separately installed compatible local provider, with strict owner-store
  inspection, context guards and explicit missing/truncated evidence.

- Connect ingredient-chain external shortages to bounded pinned local catalogue
  acquisition records, with provenance, unmatched/source-metadata gaps and
  explicit source truncation; preserve independent stock and quote decisions.

- Capture stable public reported craftable counts for fixed bulk recipes and
  expose timestamped observations in exact recipe reviews; keep material
  planning independent and omit unavailable, changing or secret counts.

- Add optional ingredient-chain stock preparation: minimum starting materials
  for printed steps, saved bank-withdrawal suggestions, scoped coverage and
  nonmaterial unknowns; keep acquisitions and actual transfers unperformed.

- Quote ingredient-chain external material needs against saved merchant offers,
  rounding combined leaf demand once and using the inventory wallet; retain
  unknown totals for blocked drafts, missing quotes or arithmetic overflow.

- Resolve reagent-chain ambiguity with explicit same-capture item/recipe
  producer choices; validate every mapping, report requested/consulted choices
  and preserve existing evidence, stock, cycle and budget guards.

- Draft bounded ingredient producer chains from captured recipes, sharing
  observed stock and minimum-yield leftovers across steps and listing external
  needs; stop on ambiguous producers, cycles, missing evidence or budgets.

- Search captured bulk recipes by same-profession recipe-view learned and
  skill-up flags, optionally combined with material support; retain explicit
  unknowns and avoid inferring actual learning, skill gains or craftability.

- Filter captured recipe searches by fixed reagent support in bags or all
  observed storage, with explicit unknowns, bounded paging and no inferred
  learning, complete ownership or live craftability.

- Extend pinned real-simulator qualification to combined saved-journal rankings,
  cold multi-page resumptions, warm checkpoint reuse and saved gear references.

- Execute saved journal pages under shared budgets and combine their completed
  weighted DPS results into a bounded distinct-gear ranking; revalidate journal
  content and cross-page model/baseline identity before reporting completeness.

- Run saved gear journals by bounded indexed pages, with explicit continuation
  cursors, same-page retry for incomplete work, shared encounter budgets and
  selection drift checks; keep prior-page and global ranking claims false.

- Qualify saved-window encounter resume and checkpoint reuse with the pinned
  real simulator, public Hunter rotation and synthetic owner captures; retain
  an opt-in offline regression without downloading or installing anything.

- Resume saved-window DPS comparisons across encounters with shared execution
  budgets, complete-only weighted gains, profile comparability checks and
  encounter sensitivity; add revalidated checkpoint-only reporting.

- Execute selected saved gear windows with fresh MCP/model checks, deduplicated
  requests, private resumable checkpoints and bounded work/progress reporting;
  verify engine identity again before committing newly executed results.

- Add private non-evicting numeric simulation checkpoints to fixed-run and
  ranking CLIs, with per-user protection, exact request/software identity,
  configurable quotas and fail-closed corruption/conflict handling.

- Aggregate compatible prepared gear windows against exact journal rows, group
  repeated requests with global review references, and reject changed request
  contexts or provenance while preserving partial coverage and false BiS claims.

- Prepare bounded simulation requests from an exact retained gear window using
  fresh read-only MCP reviews, exact saved gear matching and existing model
  guards, with local input fingerprints and no simulator execution.

- Optionally retain canonical numeric gear inputs in bounded search journals,
  validate each input against its draft hash, and export an exact saved window
  without recollecting combinations; keep simulation qualification separate.

- Search saved currencies by captured flags, positive weekly/total caps and
  remaining headroom, retaining lifetime-earned cap basis, unknown earning flags
  and matching-only derived maps without claiming live earning eligibility.

- Search visible saved reputation by explicit progression kind, account-wide
  status, rank cap/distance and paragon reward state, preserving unknown progress
  and filtering derived maps to the same retained factions.

- Search saved tracked Forever achievements by completion/credit/account flags
  and same-criterion progress, retaining unknown IDs/counts, tracked-only
  coverage and derived work for the retained achievements.

- Filter captured Forever quests by same-row objective kind, finished flag and
  remaining-unit bounds, preserving missing observations and existing reward,
  readiness and projection semantics without new game or external-data calls.

- Record per-coordinate outcomes in new bounded gear plans and inspect exact
  saved journal windows, retaining local review references and fixed diagnostic
  reasons without exposing raw selections or inventing legacy details.

- Expose gear-plan resolution accounting in merged windows and journal status,
  distinguishing covered coordinates, pre-review exclusions, resolved draft
  instances, equivalent proposals and unresolved proposals across restart.

- Verify restarted offline plan collection over a 1,089-coordinate gear product,
  including contiguous journal intervals, per-window draft bounds and a completed
  no-recollection retry; retain separate feasible-set and BiS qualification.

- Collect bounded offline gear-plan windows into an explicitly bound local
  journal and resume uncovered coordinates after restart; reject input drift
  and unbound journal adoption, retaining false simulation and BiS claims.

- Persist validated gear-plan windows in a bounded local transactional journal,
  with idempotent retry, restart coverage, streaming beyond 64 windows and
  fail-closed identity/schema/value-size checks.

- Aggregate bounded local gear plan windows with validated scopes/counts,
  explicit coverage gaps and cross-window simulator-input identity grouping,
  without promoting metadata coverage into a full-BiS claim.

- Review bounded gear-combination windows beyond the whole-request product
  limit, with direct coordinate indexing, exact counts, scope fingerprints and
  explicit continuation metadata; retain draft limits and false BiS claims.

- Price shared consumable-restock reagent shortfalls from captured merchant
  offers, with explicit inventory-wallet provenance and unknown quote states.

- Plan confirmed consumable restock shortages from exact bulk recipe selectors,
  including mixed selected/bulk captures and shared reagent accounting, while
  retaining the legacy capture-ID input.

- Connect item catalogue crafted sources to separately qualified one-craft bulk
  material reviews, with explicit blocked states and per-request recipe caching.

- Join bulk schematic and tracked recipe-learning observations into local
  catalogue discovery, preserving conflicts, missing evidence and exact output
  matching for item and enchant references.

- Search owner-local bulk recipe observations by recipe/output/reagent/status,
  with bounded numeric pagination, explicit observation gaps and planner IDs.

- Plan exact bulk-observed recipes by ID, including shared-inventory batches,
  output targets and dependency/merchant estimates, preserving unknowns and
  rejecting conflicting saved recipe observations.

- Capture bulk read-only profession recipe materials and output ranges, with
  per-recipe unknown/unsupported/budget states and strict local MCP inspection.

- Add same-capture buyback quote cost review with wallet reserves, partial-price
  lower bounds and explicit unknowns, without purchase actions.

- Observe visible merchant buyback entries and historical quotes separately
  from owned inventory, stock budgets and simulator candidates.

- Discover local catalogue quest reward references from saved gossip lists,
  with same-source quest/completion filters and explicit observation gaps.

- Capture read-only visible gossip quest lists with stable IDs/flags, strict
  readers and bounded summaries, without quest selection or acceptance.

- Associate local consumable effect references with saved helpful aura spell IDs,
  preserving unknowns and shared matches independently of stock/restock plans.

- Capture bounded public nonprivate player buff/debuff observations, keeping
  unreadable lists unknown and omitting caster identity and gameplay actions.

- Add opt-in historical profession-spell and player-resource comparisons with
  numeric bounds, context matching and explicit unknowns.

- Capture stable reported known profession spell IDs and join exact IDs to
  local crafted-output discovery without changing profession filters.

- Capture public stable player health and primary power independently during
  manual Forever export, with strict readers and historical resource summaries.

- Join saved profession-list learning to local crafted item/enchant searches,
  preserving conflicting observations and selected-schematic planning boundaries.

- Preserve inventory gaps and search provenance in local ranking reports;
  reject changing inventory evidence and keep absolute best-in-slot unverified.

- Report unfiltered storage and base-catalogue gaps in owned-gear review, with
  bounded missing IDs and explicit limits on completeness claims.

- Add read-only `resolve_character` for explicit owner-local saved character
  selection, with an unknown default until active identity can be verified.

## Unreleased

- Capture public pet action-bar command/spell observations with stable optional active/autocast/range flags, strict partial coverage and no command execution or identity inference.

- Capture stable public spell-usability/power flags on visible spellbook rows, search same-row saved observations and summarise known/unknown counts without casting or readiness inference.

- Capture stable native linked-item sell prices and summarise quantity-based reference values by storage, preserving unknowns and checked overflow without crediting wallets or assuming sale eligibility.

- Withhold Forever simulator inputs for known native slot-category conflicts in projected equipment, expose candidate diagnostics and skip conflicts in ranking with fixed CLI errors.

- Capture stable native linked-item equip-location tokens and annotate saved equipment drafts by slot category, retaining unknown/conditional placement and unverified equip eligibility.

- Capture public weapon-enchant lists and summarise reported types, IDs, countdowns and charges, preserving unreadable hands and unknown details without expiry or performance inference.

- Capture stable numeric native item-stat tokens from exact links and compare shared tokens in equipment reviews, preserving one-sided observations and unknown performance effects.

- Capture stable readable equipped-slot durability pairs and summarise observed percentages, damaged/broken slots and coverage without imputing unknown gear condition or repair costs.

- Capture stable reported skill-up metadata from the visible local recipe list, search exact recipe observations and summarise learned skill-up candidates with explicit partial coverage and unknowns.

- Capture stable public flight-route preview nodes and annotate saved routes without splitting flights or fares; preserve unknown and incomplete previews.

- Capture optional stable flight-map node positions and annotate saved route legs in their recorded map frame, preserving unknowns, fares and route selection.

- Capture trainer profession-acquisition flags and primary-slot fullness, report known slot blockers separately from monetary affordability, and reject changing lesson observations.

- Search saved visible spellbook rows by base/reported spell ID, passive/off-spec flags and reported learn-level bounds, retaining partial coverage and unknown metadata.

- Capture optional stable reported learn levels for observed spellbook spells and compare exact-spell metadata sets, preserving unknowns and level-linked changes.

- Annotate fixed-reagent recipe reviews with known pending-mail materials from the selected inventory capture, keeping mail outside stock, capacity and purchase calculations.

- Compare known loaded pending mail attachment quantities and slot counts by item/currency ID, retaining partial coverage and avoiding delivery or inventory-transfer claims.

- Search saved active-pet observations by presence, family, level and signed training-point balance, preserving unknowns and newest-capture selection.

- Capture stable active-pet training-point totals and used counters, preserving signed balances and unknowns without inferring training eligibility or pet continuity.

- Require saved active-pet level 60 for character-bound Hunter simulations that model a pet, matching the pinned engine; keep other/unknown levels available for plan-only review.

- Capture optional stable active-pet family IDs and levels without pet names or GUIDs, and expose them in saved summaries and comparison observations.

- Compare saved filtered pet-journal species counts and one-sided observations without inferring collection gains or losses.

- Bind direct simulation to saved class and race observations, sharing the owned-gear ranker's identity check and reporting legacy/unknown identity assumptions.

- Carry saved professions into equipment reviews and check simulator template profession identities before running, retaining explicit unknowns and plan-only mismatch reports.

- Keep malformed, unloaded or changing profession observations out of exports so valid equipment and other sections remain importable.

- Bind character simulations to captured level 60, matching the pinned engine, while preserving plan-only review for other or unknown levels and explaining legacy-review re-export.

- Capture optional item-link required levels and reject known shortfalls in changed equipment drafts and owned-gear ranking, preserving unknowns and existing baselines.

- Search saved filtered pet-journal observations by species ID and owned/unowned row thresholds, preserving partial-view scope.

- Capture filtered pet-journal species observations without individual pet GUIDs, custom names or journal actions.

- Compare observed learning flags across compatible saved profession recipe views, preserving unknowns, profession changes and filtered-list scope.

- Search saved characters for pending loaded mail attachments by item/currency ID and known quantity, preserving partial coverage and inventory separation.

- Capture pending loaded inbox attachments without correspondence or mail actions, separating items, currencies and unresolved slots from owned inventory.

- Search saved local profession recipe views by recipe ID, profession and explicit learned/unlearned/unknown observations.

- Capture the visible local profession recipe list with explicit filtered coverage and learned/unlearned/unknown observations, excluding external crafting contexts.

- Let identical-item collapsing deduplicate complete resolved gear drafts before applying the distinct alternative budget, retaining physical review locations.

- Add repeated-seed offline qualification of staged gear shortlists against fixed runs, with missed-contender and timing reports.

- Search saved characters for world-boss cache observations by name and recorded reset/cache-age limits.

- Capture saved world-boss names and reset timers from passive cache updates, with strict owner-scoped readback and unavailable-state handling.

- Compare saved-instance public descriptions and recorded timer/lock flags, marking duplicate descriptions ambiguous.

- Search saved characters by observed instance name, difficulty, lock flags, reset timer and cache age.

- Capture saved-instance metadata after a passive instance-info update, excluding unique lockout IDs.

- Look up toy items and compare overlapping observations in saved filtered toy-journal views.

- Capture the visible filtered Forever toy-journal results, preserving partial-view scope and collected/favourite flags.

- Search saved characters for a collected mount with optional recorded usability and favourite filters.

- Look up saved collected mounts by ID and compare observed mount IDs and flags between compatible captures.

- Capture and inspect saved Forever mount collections with bounded, read-only journal queries and owner-scoped validation.

- Quote remaining reagent purchases for a suggested dependency order without buying intermediates produced by the batch.

- Suggest producer-first recipe batch orders with recalculated starting materials and explicit cycle/data gaps.

- Compare saved selected-recipe learning, cooldown, reagent and output observations without crossing recipe identities.

- Find saved Forever selected recipes by recorded cooldown availability, sharing the state with recipe reviews.

- Report each gear draft's observed DPS gains and losses across encounter profiles.

- Reuse exact bulk Forever shortlists across commands with the per-user simulation cache.

- Add opt-in per-user caching for fixed Forever simulations and gear comparisons.

- Reject mixed encounter or character templates in fast Forever gear comparisons.
- Record simulator research and the remaining caching and encounter-validation work.

- Match saved Forever paragon rewards against their linked quest readiness.

- Find saved Forever paragon factions by pending reward and level restriction.

- Find saved Forever renown levels and recorded capped status.

- Compare completion and character credit across saved Forever tracked achievement lists.

- Find saved Forever tracked achievements by completion and character credit.

- Find saved Forever characters meeting a standard faction-rank threshold.

- Find saved Forever currencies with room below their recorded weekly or total caps.

- Find saved Forever captures with a recorded currency balance meeting a requested minimum.

- Evaluate saved searches against only the newest capture per character and variant when requested.

- Filter saved snapshots by inclusive capture timestamps before pagination.

- Find saved Forever captures by quest waypoint map, combined with readiness or quest ID.

- Find saved Forever captures by quest readiness without specifying a quest ID.

- Compare readiness transitions across two saved Forever quest logs.

- Find saved Forever captures by quest ID and recorded readiness.

- Estimate XP from the affordable prefix of a saved Forever quest turn-in plan.

- Budget the quests selected by the saved Forever XP turn-in plan.

- Find the fewest observed ready quest turn-ins that cover the saved Forever XP threshold.

- Find saved Forever captures by rested XP and explicitly enabled XP gain.

- Calculate saved Forever XP progression across a single observed level-up.

- Compare saved Forever rested XP, resting, XP lock and cap status.

- Cap the full bundle cost of a requested quantity in saved Forever merchant searches.

- Sort saved Forever merchant visits by total bundle cost for a requested quantity.

- Find saved Forever merchant visits that can cover a target quantity using an unlimited copper-only offer.

- Search saved Forever merchant visits for previously accepted pet food, including stock and price filters.

- Find saved merchant offers for foods accepted in a compatible Forever pet capture.

- Find saved Forever captures by accepted carried pet food quantity.

- Compare saved Forever active-pet observations and accepted carried food quantities.

- Compare saved Forever free-slot changes by exact bag family.

- Find saved Forever captures with free slots in an exact observed bag family.

- Break down saved Forever free bag space by recorded family mask and unknown family.

- Find saved Forever captures with enough observed carried or general-purpose bag space.

- Restrict saved Forever flight route searches to routes that fit the starting budget.

- Check saved Forever flight affordability including the starting repair quote.

- Find saved Forever repair visits by quote ceiling or captured affordability.

- Rank fully quoted saved Forever flight routes by fewest legs when requested.

- Limit the number of legs in a saved Forever flight route search.

- Check whether a saved Forever flight route fits the starting wallet while preserving a copper reserve.

- Find the cheapest fully quoted Forever flight route across explicitly selected saved panels.

- Compare saved flight affordability for shared reachable routes using each capture's wallet.

- Find saved Forever captures by player map or its observed immediate parent.

- Compare saved Forever map, Hearthstone bind name and cooldown observations.

- Show the first observed learning, condition or charge shortfall in a saved Forever crafting batch.

- Report saved recipe preparation checks for learning, conditions, charges and fixed reagents.

- Find saved Forever captures with tracked crafts or recrafts in a given learning state, with counts per group.

- Filter saved Forever tracked recipe matches by craft or recraft and learned status.

- Find saved Forever captures that tracked a specific craft or recraft.

- Compare saved Forever profession ranks and caps across all observed skill lines.

- Find saved Forever captures by profession skill line and minimum observed rank.

- Find saved Forever merchant offers that were affordable from the wallet captured on the same visit.

- Cross-test the combined Forever gear shortlist across weighted encounters.

- Filter saved Forever merchant visits by recorded stock and copper-only offers.

- Filter saved Forever merchant visits by the copper price per bundle.

- Find saved Forever merchant visits by the exact offered currency ID.

- Report merchant offers observed in only one saved Forever panel.

- Compare item-token and named-currency costs for saved Forever merchant offers.

- Compare copper and stock for matched saved Forever merchant offers.

- Report lessons seen in only one saved Forever trainer panel.

- Compare captured Forever trainer lesson prerequisites across saved visits.

- Compare saved Forever trainer lesson prices in copper or pet training points.

- Compare recorded lesson status across saved Forever trainer visits.

- Link unmet Forever trainer prerequisites to available lessons with matching names.

- Cross-reference unmet Forever trainer ability names with the captured spellbook.

- Compare Forever trainer skill requirements with uniquely matched captured skill ranks.

- Link the first blocked Forever trainer lesson to its captured prerequisite review.

- Show how much extra copper or training points the first unaffordable Forever lesson needs.

- Budget Forever trainer lessons in the player's requested slot order.

- Find saved Forever trainer visits with lessons affordable from captured balances.

- Filter saved Forever trainer visits by copper or pet training point prices.

- Filter saved Forever trainer visits by observed lesson status.

- Find saved Forever trainer visits by captured lesson name.

- Price reagent purchases through the first uncovered Forever crafting step.

- Suggest observed bank withdrawals for reagents blocking a Forever batch checkpoint.

- Identify missing reagent quantities at the first uncovered Forever batch recipe.

- Identify the first Forever batch recipe whose materials are not covered by observed stock.

- Summarise whether captured stock covers all starting materials for an ordered Forever recipe batch.

- Estimate remaining reagent units across ordered Forever crafting batches.

- Estimate remaining reagent stock after requested Forever recipe consumption.

- Report per-reagent shortfalls in whole crafts for Forever recipe reviews.

- Show how many Forever crafts each individual reagent can support.

- List the cheapest reachable destinations in a saved Forever flight panel.

- Explain where the saved starting wallet stops covering a Forever itinerary.

- Show how many consecutive Forever itinerary legs fit the starting wallet.

- Check saved Forever itinerary fares against the starting capture's wallet.

- Review connected Forever flight legs and total their recorded fares.

- Find saved Forever flights departing from a specific captured player map.

- Find saved Forever flight routes affordable against each capture's wallet.

- Filter saved Forever flight routes by a captured fare ceiling.

- Filter saved Forever flight routes by exact departure and destination nodes.

- Find saved Forever departure points for a reachable flight destination.

- Link saved Forever paragon rewards to captured quest-log readiness.

- Summarise pending and level-restricted Forever paragon rewards.

- List captured standard Forever factions closest to their next reputation rank.

- Show whether a selected Forever currency entered or left its observed weekly cap.

- Compare weekly earnings counters between saved Forever currency observations.

- Reject malformed Forever currency balance captures in the Python importer before storage.

- Summarise reached and nearly filled weekly currency caps in Forever captures.

- Distinguish captured achievement completion from Forever character credit.

- Summarise unfinished criteria across saved Forever tracked achievements.

- Compare finished and unfinished objective counts for a selected Forever quest.

- Compare captured Forever quest timer observations and signed duration changes.

- Include captured durations and estimated end times for Forever quest timers.

- List the Forever quests with the most observed unfinished objectives.

- Summarise unfinished Forever quest objectives by captured kind.

- Validate loaded action-bar observations consistently in the Python importer and Rust reader.

- Flag saved Forever shortcuts whose spell IDs no longer match the captured spellbook.

- Include observed names for spells added to or removed from saved Forever spellbooks.

- Check captured wallet affordability for Forever copper-only reagent baskets.

- Total the cheapest unlimited copper-only offers for captured Forever reagent shortfalls.

- Use a separate same-character merchant capture for Forever reagent plans.

- Match Forever crafting shortfalls against captured merchant offers.

- Plan whole bundles and copper for a target quantity across matching Forever merchant offers.

- Reserve copper for other expenses when budgeting captured Forever flights.

- Include destination names and observed fares when comparing Forever flight routes.

- Locate captured food for the active Forever pet in carried bags.

- Capture active pet level in Forever trainer panels and use it for lesson level gaps.

- Summarise recorded blockers for unavailable Forever trainer lessons.

- Show how many merchant bundles saved resources cover in Forever offer reviews.

- Compare observed Forever durability alerts and repair quotes between saved captures.

- Audit carried stock for all retained Forever item shortcuts in one request.

- Find captured Forever hotkeys shared across multiple action-bar slots.

- Show captured spellbook flags behind matching Forever action-bar spells.

- Check captured equipment and bag stock for a matched Forever action-bar item shortcut.

- Find captured Forever action-bar item shortcuts by exact item ID.

- Find captured Forever action-bar placements by exact spell action ID.

- Identify duplicate spell placements in a saved Forever action bar.

- Compare captured passive and off-spec flags for the same Forever spell across snapshots.

- Distinguish Forever flight fare visibility and destination coverage changes between captures.

- Find reachable Forever flights whose captured fare fits the saved wallet.

- Filter saved Forever flight maps by exact node ID or captured reachable destinations.

- Reserve the captured repair quote in Forever merchant cart budgets.

- Flag captured sold-out Forever merchant offers in shopping carts.

- Distinguish insufficient, covered and unknown resources for saved Forever merchant carts.

- Combine Forever merchant cart item-token requirements and check them against captured bags.

- Budget combined copper for a saved Forever merchant cart with per-offer extended costs.

- Select exact saved Forever trainer lesson slots before comparing lesson costs.

- Budget the largest number of known-price Forever trainer lessons that fit the captured balance.

- Show individual affordability for captured Forever trainer and pet trainer lessons.

- Show the affordable prefix and first copper shortfall in the suggested Forever quest turn-in order.

- Suggest a turn-in order that minimises upfront copper for ready Forever quests with known costs and rewards.

- Tally fixed item rewards across saved Forever quest lists and identify quests with choices.

- Project combined renown rewards across saved Forever quest lists.

- Compare combined fixed Forever quest currency rewards with captured cap headroom.

- Budget combined copper costs and rewards for filtered saved Forever quest lists.

- Project combined XP from filtered saved Forever quests against the captured level threshold.

- Filter saved Forever quests by their recorded XP reward.

- Filter saved Forever quests by affordability against the same capture's wallet.

- Filter saved Forever quests by their observed required copper cost.

- Confirm the leading distinct Forever bulk shortlist sets on fresh fixed samples.

- Rerun the two leading Forever DPS gear sets with a fresh seed for an independent paired comparison.

- Narrow Forever ranker alternatives by captured enchant effect and random suffix.

- Narrow Forever gear ranking and preview candidates by recorded equip level.

- Explain which Forever gear search limit was reached and how to narrow the search.

- Show how many candidate locations, combinations and distinct gear sets a Forever gear search resolves.

- Preview resolved Forever gear drafts and exclusions without launching the simulator.

- Allow bounded Forever searches above two swaps while stopping at the existing combination cap.

- Compare up to two Forever gear replacements across slots without enumerating larger combinations.

- Scan single-item upgrades across Forever slots without building multi-slot combinations.

- Scope local Forever gear ranking alternatives to one captured storage section.

- Search owned Forever gear within equipment, bags, character bank or account bank.

- Filter owned Forever gear to omit known requirement conflicts against the captured character.

- Preview regular stats for compatible Forever enchants, optionally including a listed suffix.

- Preview resulting regular stats for each Forever suffix before enchants.

- Preview item-specific stat allocations and extra effects for Forever catalogue suffixes.

- Look up Forever random suffixes for a base item and find items that list a specific suffix.

- Find captured Forever gear by exact signed random suffix, including explicitly encoded zero.

- Find captured Forever gear by the enchant effect ID encoded in its item link.

- Find Forever enchant effects by the item that applies them.

- Find Forever catalogue enchants that fit a specified base item under the pinned simulator rules.

- Find Forever enchant effects linked to a captured learned recipe without treating effect IDs as item IDs.

- Find Forever catalogue items linked to the explicitly learned recipe in a saved capture.

- Discover Forever catalogue crafting outputs by the recorded source profession.

- Put Forever healing mana downtime in context with the realised simulation duration and fraction of simulated time.

- Show Wilson intervals for tank death fractions in fixed Forever simulations.

- Show paired uncertainty for simulated damage taken, threat and healing in fixed Forever comparisons.

- Report the observed DPS gap and paired standard error between the leading distinct Forever gear inputs.

- Show approximate paired DPS intervals versus equipped gear in fixed Forever simulations.

- Filter captured Forever equipment, bags and banks by required character level before paging.

- Find Forever catalogue gear by its recorded required character level range.

- Explain Forever level restrictions with the captured level, required level and levels remaining.

- Show observed Forever item requirement conflicts in owned-gear searches without a target slot.

- Report the same encounter fingerprint in standalone Forever simulations and gear rankings.

- Report encounter settings and a reproducibility fingerprint in local Forever gear rankings.

- Carry projected Forever weapon skills into local encounter and weighted gear rankings.

- Show captured Forever weapon skills for the projected equipment in a gear draft.

- Link owned Forever weapons to the character's captured weapon skill and remaining base ranks.

- Keep Forever skill modifiers and temporary points separate from trained ranks.

- Compare saved Forever skill rank and cap changes by stable skill-line ID.

- Save observed Forever skill-line IDs and base ranks for weapon and skill review.

- Identify carried food that the active Forever pet accepts.

- Capture Forever active-pet happiness, loyalty and accepted food types for offline care review.

- Budget available Forever pet lessons against the active pet's captured training points.

- Capture Forever pet trainer lessons and training-point prices separately from copper.

- Filter saved Forever trainer lessons by name and status, including when budgeting.

- Budget saved Forever trainer lessons marked available against the captured wallet.

- Save skill and ability prerequisites for observed Forever trainer lessons.

- Capture the open Forever trainer's lesson status, requirements and copper prices.

- Find saved Forever captures whose observed merchant offered a requested item.

- Find saved Forever merchant offers by the item or currency they sell.

- Budget saved Forever merchant bundles against the captured wallet and carried item tokens.

- Save item-token and named currency costs for readable Forever merchant offers.

- Capture open Forever merchant offers with bundle prices, stock and an extended-cost flag.

- Save the Hearthstone item ID and observed cooldown for Forever travel planning.

- Report the captured Forever Hearthstone bind location for offline travel planning.

- Save the encounter names and defeat flags available from the visible Forever instance-lock warning.

- Capture the visible Forever instance-lock warning timer and encounter counts.

- Capture and filter Forever instances by their map ID independently of localized names.

- Filter saved Forever captures by instance type, name and difficulty.

- Capture the observed Forever instance type, public name and difficulty ID.

- Estimate when a captured Forever recipe cooldown ends using the recipe capture time.

- Compare observed Forever flight destinations and fares across captures of the same departure point.

- Capture the Forever resting flag alongside saved XP progress.

- Report the saved Forever new-mail indicator without reading mail details.

- Compare saved Forever carried bag capacity and free slots across two captures.

- Capture Forever carried bag capacity and separate known general-purpose free slots from total free slots.

- Summarise saved Forever durability alerts, repair quote and wallet shortfall.

- Save the repair-all copper quote shown by an open Forever repair merchant.

- Save the built-in Forever low and broken equipment durability alerts for offline inspection.

- Compare captured Forever flight fares with the wallet balance from the same snapshot.

- Include the game-reported Forever player map level range when available.

- Capture open Forever flight map destinations and available fares for offline review.

- Include the captured Forever player map name and parent map ID when available.

- Filter saved Forever quest waypoints to the player map in the same capture.

- Capture the Forever player's map ID and list quests with matching saved waypoints.

- Find captured Forever built-in action buttons and slots by exact hotkey.

- Compare saved Forever button hotkeys separately from changes to their action slot references.

- Capture up to two binding keys for each observed Forever built-in action button.

- Inspect one saved Forever built-in action bar slot, optionally with its spellbook match.

- Compare saved Forever action slots and distinguish slot changes from coverage changes.

- Identify saved active-spec, non-passive spells without a matching observed built-in action.

- Cross-reference saved Forever action bar spells against captured spellbook base and override IDs.

- Export loaded built-in Forever action bar slots without requiring the legacy slot boundary.

- Search saved Forever spellbook slots by captured spell name.

- Filter saved Forever spellbook slots by observed passive and off-spec flags.

- Capture available Forever spellbook names and passive and off-spec flags.

- Compare saved Forever spellbook base IDs and reported overrides across captures.

- Find saved Forever spellbook slots by exact base or reported spell ID.

- Capture visible Forever player spellbook slots and distinguish base and override spell IDs.

- Filter saved Forever tracked crafts and recrafts by learned, unlearned or unknown status.

- Compare known learned-status changes for tracked Forever crafts and recrafts separately.

- Show separate tracked craft and recraft learned flags in Forever recipe and quest reward reviews.

- Capture observed learned status for player-tracked Forever recipes.

- Find saved Forever schematic captures by exact recipe ID for material review.

- Find saved Forever recipe captures by the recorded profession ID.

- Capture the selected Forever recipe's profession, observed rank and cap.

- Show saved recipe tracking and exact learned observations for Forever quest reward recipe spells.

- Find saved Forever quests by major-faction reward or spell reward ID.

- Find saved Forever quests offering a specific fixed or optional currency reward.

- Find saved Forever quests offering a specific fixed or optional item reward.

- Filter saved Forever quests by recorded time remaining.

- Filter saved Forever quests by captured turn-in readiness alongside waypoint and difficulty.

- Capture names and player spellbook presence for saved Forever quest reward spells.

- Compare saved Forever levels and within-level XP across captures.

- Compare saved Forever quest XP rewards with the captured next-level threshold.

- Capture Forever character XP progress, rested XP and observed caps.

- Suggest saved bank withdrawals for individual Forever recipe reagents.

- Combine captured material and charge limits in Forever recipe reviews.

- Show saved craft and recraft tracking in individual and batch Forever recipe reviews.

- Inspect craft and recraft tracking for one saved Forever recipe ID.

- Filter saved Forever quest readiness by elite status or suggested group size, optionally by waypoint map.

- Capture Forever quest elite status and suggested group size for saved planning.

- Capture Forever quest timers and list recorded time remaining in character summaries.

- Match saved Forever quest reward spell IDs to local item and enchant recipe references.

- Capture Forever quest reward spell IDs and available panel classification.

- Compare saved Forever quest renown rewards with captured progress to the next faction rank.

- Capture Forever quest major-faction reputation rewards when the quest log exposes them.

- Project saved Forever quest coin rewards, required payments and wallet shortfalls.

- Capture coin, experience and honor reward amounts for the selected Forever quest.

- Compare catalogue base item levels for Forever quest rewards and the equipped items they could replace.

- Show captured equipped items alongside compatible Forever quest rewards.

- Resolve saved Forever quest reward item names and simulator slots from the local catalogue.

- Capture fixed item rewards and item choices for the selected Forever quest.

- Compare saved Forever quest currency rewards and individual choices against recorded cap headroom.

- Capture currency choices for the selected Forever quest without changing selection.

- Capture Forever quest currency receive rows separately from reward choices.

- Capture Forever quest copper requirements and show per-quest wallet shortfalls in saved character summaries.

- Compare saved Forever quest waypoint maps and distinguish changes from missing observations.

- Filter saved Forever quests and turn-in readiness by next waypoint map.

- Capture saved Forever quest waypoint map IDs and group the quest log by map.

- Rank Forever healer gear by least time out of mana and flag throughput trade-offs.

- Report paired uncertainty for Forever healer and tank throughput comparisons.

- Support simulated healing targets in Forever gear comparisons while attributing metrics to the equipped character.

- Rank Forever healer gear by simulated healing per second and report time out of mana.

- Rank Forever tank gear by fewest simulated deaths and flag threat and survival trade-offs.

- Report simulated tank threat and death frequency, and rank Forever gear by mean TPS.

- Report simulated tank damage taken and rank Forever equipment by lowest mean DTPS in fixed comparisons.

- Configure magic school, cast time, cooldown and damage for the Forever custom boss.

- Configure thrash and cleave for the Forever custom boss simulator.

- Configure kill credit and raid debuffs for simulated Forever add waves.

- Configure first spawn, lifetime and respawn timing for Forever dynamic adds.

- Configure movement interval and distance in saved Forever simulator encounter inputs.

- Audit staged Forever gear shortlists against a bounded fixed-iteration run.

- Verify the Forever catalogue once per equipment review batch and index item lookups.

- Batch local Forever equipment draft reviews for faster owned-gear ranking.

- Inspect a saved profession and its observed rank cap by stable skill-line ID.

- Verify current snapshot inspection parameters during a hosted reader upgrade.

- Inspect one saved Forever tracked achievement and its remaining work by ID.

- Inspect one saved Forever faction and its reputation progress by ID.

- Compare proposed Forever currency rewards against recorded cap headroom.

- Inspect a single saved Forever currency and its recorded cap headroom by ID.

- Suggest manual bank withdrawals for saved Forever item budgets.

- Check carried item costs alongside gold and currencies in Forever spending budgets.

- Compare explicit Forever spending budgets against saved gold and currency balances.

- Plan crafting and combined reagent needs for confirmed Forever consumable restock shortages.

- Find saved Forever recipe captures by output item ID for local crafting and consumable restock.

- Reject conflicting simulator consumable selections before local ranking when the pinned catalogue is configured.

- Find WoW Forever consumables by simulator buff group and flag groups represented by multiple selected items.

- Group Forever consumables with matching recorded on-use cooldown categories.

- Plan Forever consumable bag stock and manual bank withdrawals from saved inventory.

- Filter Forever consumables by saved ownership and report captured stock by storage.

- Keep Forever gear candidates that preserve the saved slot's recorded set membership.

- Show projected set-piece counts for single-slot Forever catalogue gear swaps.

- Compare recorded effect buff IDs with the saved Forever equipped item.

- Find Forever catalogue items by recorded buff spell ID and effect trigger.

- Filter Forever weapons by recorded base DPS and an inclusive weapon speed range.

- Compare and sort Forever weapons by their recorded default weapon DPS.

- Order Forever catalogue searches by descending item level or selected stat gain before pagination.

- Filter Forever gear by minimum regular base stat gain over a saved slot.

- Compare default regular stat gains and losses with the saved Forever equipped slot.

- Filter Forever catalogue gear by minimum item-level gain over a saved slot.

- Compare Forever catalogue item levels with the saved item in the requested equipment slot.

- Explain saved character requirement conflicts on Forever catalogue gear results.

- Exclude gear with observed character requirement conflicts from Forever catalogue searches.

- Filter Forever catalogue searches by simulator equipment slot and minimum recorded item level.

- Filter Forever catalogue items by observed ownership in a saved inventory.

- Show saved equipment, bag and bank quantities alongside Forever catalogue item results.

- Look up up to 100 exact Forever catalogue item IDs in one paginated query.

- Filter Forever reputation rewards by exact required rank and source faction tag.

- Filter Forever vendor items by recorded Alliance or Horde sale tags.

- Find Forever vendor items by the zone recorded on their sale source.

- Find Forever loot by recorded encounter or drop group label.

- Filter pinned Forever loot by recorded dungeon or raid drop category.

- Show saved unfinished quest objectives on Forever catalogue reward sources.

- Compare captured character faction with Forever catalogue vendor and reputation source tags.

- Compare Forever catalogue reputation requirements with captured standard faction reactions.

- Include captured recipe output, cooldown and unmet-condition counts on Forever item crafting sources.

- Show saved recipe tracking status on Forever catalogue crafting sources.

- Compare tracked Forever crafts and recrafts by recipe ID across saved captures.

- Capture the player's tracked Forever crafts and recrafts for offline inspection.

- Report observed unmet tools, stations and area conditions for saved Forever recipes.

- Capture available Forever recipe cooldowns and show requested crafts exceeding observed charges.

- Show bag shortfalls and suggested bank withdrawals for ordered Forever crafting batches.

- Estimate starting materials for ordered Forever crafting batches that produce intermediate reagents.

- Plan Forever crafting materials from a target base item quantity.

- Combine conditional base output ranges by item across Forever crafting batches.

- Show captured base item output ranges for requested Forever craft quantities.

- Capture displayed Forever recipe difficulty and skill-up indicators for saved craft planning.

- Show skill points remaining to observed profession caps in saved captures.

- Show unfinished criteria and remaining counts for saved tracked Forever achievements.

- Compare saved Forever renown, friendship and paragon progress by faction ID.

- Show saved Forever renown and friendship progress alongside paragon reward status.

- Capture visible Forever paragon reputation and pending reward observations.

- Capture visible Forever friendship standings and rank thresholds.

- Capture level, progress and maximum-rank status for visible Forever renown factions.

- Show progress to the next standard Forever reputation rank from saved standings.

- Capture the optional weekly earning flag for visible Forever currencies.

- Report remaining amounts under observed Forever currency caps at snapshot time.

- Inspect a saved quest by ID and report remaining counts for its captured unfinished objectives.

- Group saved quest IDs by observed turn-in status and failure in character summaries.

- Show bag shortfalls and storage counts for Forever crafting batches so shared reagent needs can be gathered before crafting.

- Reuse identical Forever encounter simulations within a single multi-encounter gear ranking while preserving each input and weight.

- Reuse the parsed Forever catalogue across gear reviews while checking the configured file against its pinned checksum on every read.

- Allow adaptive bulk Forever searches with up to 128 explicitly requested drafts.

- Allow up to 128 Forever gear drafts in explicitly expanded fixed-iteration searches.

- Report equipped set-piece counts for ranked Forever drafts, including retained pieces.

- Rank owned Forever gear combinations from a selected catalogue set.

- Collapse equivalent Forever one-handed storage copies while preserving dual-wield combinations.

- Reduce equivalent Forever ring and trinket copies while preserving paired-slot combinations.

- Select a saved Forever capture for gear ranking by explicit character and realm.

- Screen proposed Forever off-hand weapons against the selected simulator specialisation.

- Exclude Forever gear swaps that conflict with the pinned class equipment capabilities.

- Join Forever crafted item sources to the matching saved recipe and material capacity.

- Join Forever item quest and reputation sources to observations in an explicitly selected snapshot.

- Resolve Forever item source IDs to pinned catalogue NPC, zone and faction names.

- Rank a targeted shortlist of up to sixteen owned Forever item IDs.

- Prune unresolved Forever simulator item inputs before expanding gear combinations.

- Capture Forever faction and use it to screen faction-restricted gear swaps.

- Screen Forever gear swaps against mapped catalogue profession requirements.

- Scan up to 256 captured locations per Forever gear slot before applying the existing draft limit.

- Prune Forever class and level conflicts before expanding gear combinations.

- Exclude Forever simulator swaps with explicit catalogue class or level conflicts.

- Check Forever gear ranker templates against the captured character class and race.

- Compare captured Forever wallet balances on explicit request.

- Add an explicit Forever wallet export and owner-scoped MCP readback.

- Find an item across up to eight explicitly selected snapshots without combining shared bank totals.

- Compare tracked Forever achievement criteria by stable ID across reordered captures.

- Compare captured profession ranks by skill line across snapshot slot changes.

- Plan fixed materials for up to eight saved Forever recipes against shared inventory.

- Review a saved Forever recipe against a newer same-character inventory capture.

- Compare captured quest and tracked Forever achievement progress by ID.

- Compare captured Forever reputation for a faction across two same-character snapshots.

- Compare an observed Forever currency balance across two same-character snapshots.

- Compare captured item quantities by storage across two same-character snapshots.

- Find captured item copies across equipment, bags and supported banks without a simulator catalogue.

- Show where fixed Forever recipe reagents were observed in bags and banks.

- Report Forever recipe material capacity and bottleneck reagents from bags and banks.

- Let Forever gear searches collapse equivalent single-slot storage copies before expanding combinations.

- Search all 17 Forever simulator slots and exclude impossible combinations before applying the draft limit.

- Rank Forever gear across fights using player-supplied weights and encounter-relative DPS gains.

- Compare saved Forever gear drafts across multiple encounter profiles in one local run.

- Include two-handed Forever upgrades that clear an occupied off-hand in the local simulator draft.

- Add an opt-in adaptive WoWSims bulk shortlist for local Forever gear ranking.

- Compare bounded combinations of captured Forever gear across multiple slots.

- Rank resolved single-slot Forever swaps from captured storage using local MCP and WoWSims.

- Return exact equipment draft selections alongside slot-filtered Forever gear candidates.

- Select observed character-bank and account-bank items in Forever equipment drafts.

- Report paired DPS standard errors for local Forever gear comparisons on request.

- Compare multiple Forever equipment drafts locally and reuse identical simulation inputs within the run.

- Run a local Forever simulation from equipment and encounter MCP exports and an explicit single-player template.

- Build explicit simulator encounter and iteration inputs from pinned Forever presets.

- Export captured Forever equipment as a simulator baseline with an empty selection list.

- Build positional Forever simulator equipment inputs from resolved saved drafts.

- Expose pinned Forever simulator item inputs for resolved captured gear.

- Report shared catalogue limit categories in projected Forever equipment drafts.

- Flag duplicate catalogue-marked unique items in projected Forever equipment drafts.

- Flag simulator slot mismatches in local Forever equipment drafts.

- Flag projected two-handed weapon and off-hand conflicts in local Forever equipment drafts.

- Filter captured Forever gear candidates by simulator slot before paging.

- Show the simulator slot candidates for captured Forever gear.

- Include regular enchant stats in the Forever item estimate when exactly one catalogue row fits.

- Combine default base stats with a resolved Forever suffix in owned-gear review.

- Show pinned default base stats, weapon profiles and item effects in Forever owned-gear review.

- Show flat pseudo-stat and replacement weapon-damage effects of a captured Forever suffix at default simulator scaling.

- Estimate Forever random-suffix stat deltas at the simulator's default item scaling.

- Distinguish captured enchant candidates that fit the base item under the pinned Forever simulator rules.

- Match captured Forever modifier IDs to local catalogue candidates without assuming applicability.

- Show raw enchant and random suffix IDs from captured Forever item links in owned-gear review.

- Find all observed copies of a Forever item by ID, including items absent from the catalogue.

- Browse Forever items by recorded acquisition source, including PvP.

- Look up Forever catalogue items by reputation faction ID.

- Find Forever catalogue items by recorded vendor NPC ID.

- Find Forever item rewards recorded for a quest ID in the pinned catalogue.

- Find Forever catalogue drops by zone, including sources without an NPC ID, and page through lookup results.

- Look up Forever catalogue items associated with drops from a specific NPC.

- Compare catalogue set pieces against all observed Forever storage in one owned-gear review.

- List Forever catalogue item records by set ID for comparison against observed gear.

- Find observed Forever gear by catalogue set ID, optionally combined with equipment category.

- Filter Forever owned-gear reviews by catalogue equipment category before paging.

- Include catalogue equipment constraints and set identifiers in Forever owned-gear reviews.

- Capture fixed reagent requirements for selected Forever enchant recipes.

- Break down Forever recipe materials by observed bag, character bank and account bank quantities.

- Look up Forever item and enchant catalogue entries by their crafting recipe spell ID.

- Exercise Forever's full saved capture fixture through the packaged `/aoexport` handler and require it in package verification.

- Add a Windows first-install command for the verified capture-only Forever package.

- Package Forever as a four-file capture-only addon with no Apply command or executor modules.

- Capture Forever quest objective counts, failure and turn-in readiness in saved snapshots for read-only MCP review.

- Capture saved Forever tracked-achievement completion and criterion counts, excluding guild and contributor details.

- Capture Forever currency balances by stable ID with account scope and cap observations for offline MCP comparison.

- Capture visible Forever faction standings and scope in saved snapshots for read-only MCP inspection and comparison.

- Capture the selected Forever recipe and compare fixed required materials against observed inventory through a read-only MCP review.

- Enforce a fail-closed offline MCP tool allowlist and remove Apply-code preparation from the hosted gateway profile.
- Capture observed Forever character and account bank slots, expose bank coverage through the MCP, and support filtering saved snapshots by character name and realm.
- Add a local-only Forever owned-gear review that joins observed item locations to the pinned catalogue and reports missing storage and unmatched items.

- Sync a pinned WoWSims Forever catalogue to disk and optionally expose offline gear, world-reference and encounter lookups through the local MCP.

- Add source-only full-stack merge executor with exact identities, stable native capacity checks and read-only quantity-conservation verification. Transport, player review integration, packaging and native qualification remain pending.

- Deploy compatible bag-preflight services/companion and Retail0.20.0-dev. Public minimum-version/regression checks and all36 installed hashes passed; native qualification deferred.

- Require bag compatibility before move/split pickup and both swap directions, then recheck identities. Package helper/guards as Retail0.20.0-dev (36files); zero-write refusal, staged lifecycle and actual prior-archive upgrade tests pass. Deployment/native qualification pending.

- Add source-only read-only bag compatibility preflight with explicit unknown metadata handling and stable double reads. Fixture checks cover general/reagent/specialised bags; executor integration and native qualification pending.

- Deploy compatible bag-swap services/companion and Retail0.19.0-dev. Public synthetic preparation/receipt checks and all35 installed hashes passed; native qualification remains deferred.

- Package bag swaps in Retail 0.19.0-dev (35 files), require that version in preparation, and verify staged lifecycle plus actual 0.18→0.19 upgrade. Compatible deployment and native qualification remain pending.

- Connect source bag swaps to player review/Apply and persisted receipts. End-to-end success, delayed observation, exceptions, expiry and reload replay-refusal fixtures pass; packaging/deployment and native qualification pending.

- Add source MCP bag-swap preparation and bounded AO-BAGSWAP-1 transport binding both item identities/links/counts. Legacy move/split preserved; swap execution disabled pending shared review/receipt integration.

- Add source-only carried-item swap executor with both exact item preimages, cursor checks and refusal to place over stale source observations. Offline success/failure tests pass; same-ID stack semantics, integration and native qualification remain pending.

- Deploy compatible action-copy importer/reader/companion and Retail 0.18.0-dev. Public synthetic preparation/receipt checks and all33 installed hashes verified; native game qualification deferred.

- Package action copying in Retail 0.18.0-dev, require that version in preparation, and verify staged copy lifecycle plus actual 0.17→0.18 upgrade. Extend importer qualification for copy receipts; deployment/native qualification pending.

- Connect source action copying to player review/Apply and receipt export/import. Verify pre-write uncertainty, delayed readback, expiry, exceptions and reload replay refusal. Packaging/deployment and native qualification remain pending.

- Add source MCP action-copy preparation and strict AO-ACTIONCOPY-1 transport. Preserve default move requests and refuse occupied copy destinations; execution remains disabled pending shared review/receipt integration.

- Add source-only action-slot copying for spells, items and macros into an explicitly empty observed slot. Verify source preservation, cursor identity, uncertain placement and no retry offline; MCP transport/review integration and native qualification remain pending.

- Deploy compatible talent-import services/companion and Retail 0.17.0-dev. Public synthetic preparation/receipt checks and all 33 installed hashes verified; native game qualification remains deferred.

- Package talent imports in Retail 0.17.0-dev (33 files), enable explicit minimum-version preparation, run the full import lifecycle against staged Lua, and verify guarded 29→33 upgrades. Compatible rollout/native qualification remain pending.

- Connect talent import to source player review, explicit Apply and receipt export/import. Verify pre-write unknown checkpoints, delayed observation and replay refusal through expiry/reload/exceptions. Packaging and native qualification remain pending.

- Add source talent import preparation and bounded AO-TALIMPORT-1 transport with explicit hash/shared-bars acknowledgements and compiler-to-executor fixtures. Execution stays disabled pending review/receipt integration; nothing deployed.

- Verify actual talent import parser/planner/executor/readback composition using independently encoded single-node data, delayed completion, input mutation and mismatched active/saved contents. Native dependencies remain mocked; no deployment.

- Add source-only arbitrary talent import executor with private preimage/plan retention, single native import, selected-build/active-content readback and failure fixtures. Real-helper composition and compiler/review/receipt integration remain pending; no deployment.

- Add source-only parsed talent import readback comparison, accepting acknowledged omitted request hashes only when native contents/tree identity match. Reject changed ranks/choices/identity and observation races; no import execution or deployment.

- Deploy selected-build deletion support across importer/reader/companion and Retail 0.16.0-dev. Public synthetic preparation checks and 29 installed hashes verified; no game action or native qualification.

- Package selected saved-build deletion as Retail 0.16.0-dev with explicit minimum version and staged execution/receipt verification. Compatible rollout and native qualification remain pending.

- Add source selected-talent-build deletion with native event-owned selection clearing, full preservation/readback and delayed UI/receipt tests. Preparation remains execution-disabled pending packaging; no deployment or game action.

- Deploy compatible talent-creation importer/reader/companion and Retail 0.15.0-dev. Public synthetic preparation/receipt checks and all 29 installed hashes verified; no game action or native qualification. Preserve the legacy unknown macro-move importer fixture with a distinct creation ID.

- Package current-build talent creation in Retail 0.15.0-dev (29 files), enable preparation with the minimum addon version, verify staged Apply/export and guarded 27→29 upgrades, and extend importer qualification. Deployment and native qualification remain pending.

- Connect source talent creation to player review/Apply and receipt export/import. Verify pre-write unknown checkpoints, delayed observation and refusal to replay after exceptions, expiry or reload. Packaging/deployment and native qualification remain pending.

- Add source MCP current-build creation preparation and strict AO-TALCREATE-1 transport. Bind catalogue/active contents and explicit expected shared-bars state; preserve legacy talent requests. Shared review/receipts and deployment remain pending.

- Add source-only current-talent-build creation with native creation bookkeeping, full catalogue preconditions, exact new-build/selection readback and failure fixtures. Integration, deployment and native qualification remain pending.

- Add source-only talent import entry planning with exact native conversion checks for single, choice, granted and tiered nodes. Reject silently dropped/changed entries and unstable metadata; no import execution or deployment.

- Add source-only read-only talent import validation with bounded native-parser reads, explicit omitted-hash acknowledgement and failure fixtures. Document creation/automatic-selection semantics; no new executable operation or deployment.

- Deploy compatible talent metadata importer/reader/companion and Retail 0.14.0-dev. Public synthetic preparation/receipt checks and all 27 installed hashes passed; native qualification remains deferred.

- Package saved talent rename/delete in Retail 0.14.0-dev (27 files), verify staged execution/receipts and guarded 25→27 upgrades, and extend importer qualification. Deployment and native qualification remain pending.

- Connect saved talent rename/delete to source player review/Apply and persisted receipt parsing. Verify full compiler-to-executor/export flow, uncertain outcomes and replay refusal offline. Packaging/deployment and native qualification remain pending.

- Add bounded AO-TALMETA-1 rename/delete transport and data-only Lua decoder with producer-consumer and malformed-input tests. Execution remains disabled pending shared review/receipt integration; nothing deployed.

- Add source MCP talent rename/delete drafts with full captured catalogue/content binding and explicit non-executable status. Preserve default saved-build load transport; verify compiler refusals and actual MCP requests. Nothing deployed.

- Add source-only saved talent-loadout rename/delete executors with complete current-spec catalogue and active-content preimages, single native calls and failure fixtures. Selected-loadout deletion and preparation/integration remain pending; nothing deployed.

- Deploy compatible importer/reader/companion and Retail 0.13.0-dev create/save support. Public synthetic checks and all twenty-five installed hashes verified; no game action and native qualification remains pending.

- Package Retail 0.13.0-dev create/save support in twenty-five files, verify staged create/save receipts and 22→25 guarded upgrades, and extend importer qualification fixtures. Package capability is enabled; installation and native qualification remain pending.

- Connect equipment-set create/save to source player review/Apply and receipt validation. Show overwritten contents and ignored-slot choices; verify delayed, expired, reloaded and post-effect-error outcomes offline. Packaging and native qualification remain pending.

- Add bounded create/save import transport and strict Lua decoding, including full-catalogue roundtrip and malformed-input fixtures. Shared review/Apply remains disabled; no package or service deployment.

- Add source MCP create/save drafts binding the full catalogue, equipped identities and explicit ignored/empty preconditions. Existing operation formats are preserved; create/save imports and execution remain disabled pending integration.

- Add source-only native equipment-set create/save executors with full catalogue/equipment preimages, temporary ignored-slot restoration, one native call and exact readback fixtures. Nonignored empty slots, transport/review integration, packaging and native qualification remain pending.

- Add a source-only equipment-set save-flag helper and Lua failure fixtures. It prepares explicit ignored slots, calls a save callback once and checks restoration without retrying; create/save execution and deployment remain pending.

- Deploy Retail 0.12.0-dev association support with compatible hosted/local importers. Public synthetic assign/unassign preparation and twenty-two installed hashes verified; native behaviour remains unqualified and no game input occurred.

- Package Retail 0.12.0-dev association operations and spec identity capture with twenty-two files. Staged assign/unassign receipts and 20→22 upgrades verified offline; hosted qualification fixture extended. Not installed or deployed.

- Connect equipment-set associations to source player review/Apply and persisted receipts, showing displaced ownership and future spec-selection consequences. Test delayed/expired/reloaded and post-effect-error outcomes; packaging remains pending.

- Add bounded association import transport and strict Lua decoding for full equipment-set/spec catalogues, sharing the existing preimage record codec. Roundtrip/malformed-input and legacy-format tests pass; execution remains disabled pending review integration.

- Add source MCP drafts for equipment-set spec assignment/unassignment, binding the full catalogue and all spec IDs and reporting displaced associations. Drafts have no import code or execution support; strengthen executor checks for all captured spec identities.

- Capture optional complete specialisation index-to-ID maps alongside equipment sets, with repeated native reads and strict Rust validation. Missing/restricted/changing data remains unavailable; source only, importer deployment required before installation.

- Add a source-only equipment-set specialisation association executor with full-catalogue preimages, target spec identity checks, one native assign/unassign call and whole-catalogue readback. Failure fixtures verified; not prepared, packaged or deployed.

- Deploy Retail 0.11.0-dev equipment-set use support with compatible hosted importers/reader and Windows companion. Public synthetic preparation and twenty installed hashes verified; native switching remains unqualified and no game input occurred.

- Package Retail 0.11.0-dev native equipment-set use with twenty files, versioned preparation support, 19→20-file upgrade checks and staged Lua capture/compile/review/Apply/receipt verification. Candidate verified offline; not installed or live-qualified.

- Connect source equipment-set use to player review/Apply, exact per-slot review and persisted receipt validation. Offline end-to-end tests cover pre-write uncertainty, delayed completion, expiry and replay refusal across reload. Not packaged or deployed.

- Add source MCP equipment-set use preparation and strict 212-field decoder with all nineteen equipped preimages and explicit empty-slot preconditions. Execution remains disabled pending review/receipt/package integration; no deployment or game test.

- Add a source-only native equipment-set use executor with exact equipped GUID preimages/readback, ignored-slot preservation, unresolved-slot refusal and one native call. Offline failure fixtures pass; no transport, receipt registration, packaging or live qualification yet.

- Deploy Retail 0.10.0-dev equipment-set development support with compatible hosted importer/reader and Windows companion. Public fourteen-tool discovery/preparation checks and nineteen installed hashes pass. No live set mutation or in-game test occurred.

- Build nineteen-file Retail 0.10.0-dev equipment-set package with legacy upgrade support and actual staged Lua review/Apply/receipt verification. Require 0.10.0-dev for set operations; candidate verified offline, not installed.

- Expose source MCP equipment-set metadata preparation as the fourteenth read-only tool. Real protocol tests verify preparation/refusals and unchanged snapshot files; gateway allowlists and importer qualification fixtures are aligned. Not deployed.

- Connect equipment-set metadata operations to source player review/Apply, persisted receipt validation and bounded read-only completion checks. Prevent missing executors falling through and invalid results erasing uncertainty checkpoints. Not packaged or deployed.

- Add source-only equipment-set metadata compiler and strict 193-field Lua transport, preserving the complete captured set preimage and observed identities. Compiler-to-decoder-to-export roundtrip and executor fixtures pass; MCP/review/receipt integration remains pending.

- Add source-only exact-preimage equipment-set name/icon modification and deletion executors with native readback and failure fixtures. Not connected to MCP, review, receipts or packages.

- Refuse ambiguous action spell cursors when the native spell-ID return is absent; retain the cursor and stop before placement. Source regression verified; installed 0.9.0-dev is unchanged.

- Resolve optional equipment-set item observations to worn/carried locations, item GUIDs and lock flags, with repeated identity checks and strict validation. Unsupported or uncertain identities remain absent. Source only; native set swaps are not yet implemented.

- Add source-only Retail native equipment-set observations with raw slot values, missing-value preservation, bounded catalogue checks and Lua-to-Rust failure fixtures. No equipment-set mutations or deployment.

- Deploy Retail0.9.0-dev player-applied action-slot operations after importer/reader qualification and companion upgrade. Public13-tool endpoint and17installed files verified; no live action attempted.

- Prepare seventeen-file Retail0.9.0-dev action-operation package with legacy upgrade support, delayed-receipt/expiry tests and pre-write API availability checks. Candidate verified offline; not installed.

- Connect action-slot source decoder, player review, executor and receipts. End-to-end compiler-to-Lua-to-export/import tests pass, with replay refusal and macro review details. Installed addon remains unchanged.

- Deploy Retail0.8.0-dev partial action observations with matching hosted importer/reader and Windows companion. Public endpoint verifies13tools; action-bar execution remains disabled.

- Expose source MCP action-slot preparation with explicit execution-disabled output and real stdio tests. Align reference-store section recognition and importer qualification fixture. Thirteen-tool release not deployed.

- Add source-only action-slot compiler and strict Lua decoder, binding explicit slot and macro preimages with bounded transport. Roundtrip/refusal tests pass; MCP/UI integration remains pending.

- Add source-only action-slot move/swap executor and failure fixtures, including macro-content preimages. Not packaged, registered or MCP-enabled; cursor contracts and live protection behaviour remain unqualified.

- Add source-only, explicitly partial Retail action-button observations with occupied/empty slots and coverage counts. Actual Lua-to-Rust roundtrip and malformed-coverage tests pass; no action mutations or deployment.

- Install Retail 0.7.1-dev bag observation fixes after packaged Lua verification; fifteen installed files match the manifest. Refresh operational capability status; live qualification remains deferred.

- Handle retained source observations during bag pickup and delayed final move/split readback. Export-time reconciliation is bounded and read-only; unknown operations are never replayed. New failure/timing fixtures pass; live behaviour remains unqualified.

- Deploy saved-talent preparation and stack-split development support: hosted importer/reader, Windows companion and Retail addon 0.7.0-dev. Public discovery verifies 12 tools; installed addon matches all 15 files. In-game qualification is deferred by the player. Bag test persists outcome_unknown with the exact item still observed at its source; no replay.

- Add source-only exact-instance Retail equipment swap executor with GUID, cursor and slot checks, displaced-item readback and failure tests. Two-handed/multi-slot handling remains incomplete; no live gear changes.

- Add optional Retail item GUID capture to equipment/bag observations, preserving unknown identity when unavailable. Lua producer and Rust validation tested; undeployed groundwork for exact-instance equipment operations.
- Verify live binding no-op through player review, persisted already_selected receipt and public MCP readback; actual binding writes remain unqualified.

- Permit assigning uncaptured keys with an explicit unbound precondition, checked live before mutation and labelled separately from observed state. Compiler, Lua executor and protocol coverage added; no live key changes.

- Connect binding preparation to the local MCP, player review/apply dispatcher and persisted receipts; package binding modules and add `/aoapply`. Protocol and compiler-to-Lua execution tests pass. Not yet deployed or live-qualified.

- Add source-only binding compiler and strict Lua data decoder, with Rust-to-Lua tests for context preservation and uncaptured-key refusal. No binding transport is enabled in the deployed addon yet.

- Capture Retail binding contexts and active binding-set metadata for player-applied binding plans. Additive schema and Lua producer roundtrip verified; not yet deployed.

- Begin context-aware Retail keybinding execution: source-only single-key set/unbind with preimage, active-set, combat and registered-action checks. Lua fixture passed; MCP transport and deployment remain pending.
- Accept WoW's initial `AzerothOperatorOperations = nil` checkpoint without evaluating Lua. Regression checks reject invalid nil suffixes and duplicate assignments; updated companion imported the real SavedVariables file and uploaded successfully.
- Live macro creation qualified: player Apply, saved receipt and exact character macro contents verified through the public MCP. Other macro mutations remain pending live checks.

- Replace macro import transport pipes with colons to avoid WoW text-format escape handling observed during live paste. Decoder accepts both; canonical operation IDs remain unchanged. Full source gate passed. Retail 0.2.2-dev installed and the existing local test code re-encoded; hosted compiler image update still pending.

- Fix the macro paste field after the first live UI report: give the empty edit box an explicit height, mouse interaction, initial focus, dark background and paste instructions. Regression fixture checks its clickable dimensions and focus. Retail 0.2.1-dev installed with seven matching files; player confirmation pending.

- Export bounded macro operation receipts as `operation_receipts`, validated by Rust and readable with `inspect_snapshot`. Lua-to-snapshot and actual MCP protocol tests preserve unknown outcomes. Hosted reader/importer upgrades remain required before addon installation.

- Persist macro attempt receipts as bounded data strings and accept both SavedVariables assignments in the Rust companion without executing Lua. Reject duplicate IDs, unsupported statuses, extra assignments and executable input; retain legacy single-export support. Source verification passes; receipt inspection through hosted snapshots remains to implement.

- Package the three macro modules and add a hash-checked four-to-seven-file addon upgrade with rollback of newly added files. Development package verified in Lua5.1. Installation remains pending importer support for the additional receipt SavedVariable.

- Add local MCP `prepare_macro_operation`, strict data import and `/aomacros` review/apply UI source. Protocol tests cover all four macro operation types; Lua fixtures cover target checks, replay refusal and review invalidation. Not yet packaged, deployed or live-qualified.

- Begin executable macro management: source-only Lua executor for create/edit/delete/scope moves with exact-content checks and partial-move readback; not yet packaged or exposed by MCP.

- Verify first Retail export through the hosted MCP; support namespaced Constants.MacroConsts.MAX_ACCOUNT_MACROS after a live macro-collector failure. Action-bar qualification remains open.

- Add bounded carried-item review to character summaries: observed quantities, distinct/repeated IDs and exact exported locations, with truncation and unknown stack compatibility. Source verified; hosted readback qualified with synthetic inventory.

- Isolate per-family export discovery errors, report retryable failure in fresh sync status and continue processing other families.

- Extend independent container protocol smoke to verify capability claims, missing-snapshot rejection across all read/review tools and rejection of unknown mutation tools.

- Add one bounded source-verification command binding protocol tests to the freshly built Rust target, with fail-fast checks and timeout cleanup.

- Make the seven-tool Rust MCP protocol test mandatory in the default Python suite; retain the two-tool Python reference test separately. Verify disabled execution, annotations, capability inventory and unknown mutation-tool rejection.

- Replace per-byte hex formatting with a fixed256-entry lookup. Four paired Lua fixtures measured58.4% lower capture median versus0.1.3-dev, with identical output; no in-game FPS claim.

- Record Retail/Classic/Forever operation scope with official policy sources, explicit evidence gaps and disabled execution boundaries. No newly enabled actions.

- Reuse validated section JSON within each synchronous capture, avoiding duplicate serialisation. Four paired synthetic Lua runs measured 23.5% lower median capture time with identical export bytes; no in-game performance claim.

- Isolate equipment, bags and stats collector failures so readable sections still export; failed sections are unavailable rather than empty. Preserve fatal combat/interface and identity guards.

- Add bounded read-only installed addon verification against explicit manifests, reporting drift without overwriting local changes.

- Add bounded read-only installed-client metadata inspection with product/family checks, ambiguous-build reporting and explicit unknown live compatibility. No interface or independently verified variant is inferred.

- Capture original Retail talent import strings for manual review when APIs permit and no staged changes exist. Preserve observed talent data on optional-export failure; add strict schema checks and read-only captured_talent_loadout MCP tool. Live/game-format acceptance remains unverified.

- Add checksum-pinned BigWigs packaging in isolated Linux/WSL staging, strict ZIP/source verification and actual packaged Lua5.1 fixture execution. Keep all packages development-only pending live-client/manager qualification.

- Reduce repeated item allocations and store-root resolution without caching snapshot validity. Four alternating Windows benchmark pairs measured 24.4% lower listing median and 12.7% lower inspection median on 200 synthetic snapshots; preserve hash/schema/containment and pagination checks.

- Add read-only equipment-selection review drafts bound to exact snapshot locations and expected item IDs. Reject duplicate targets/sources and unavailable observations; expose swaps/vacancies without claiming gameplay legality or performance gains.

- Add a bounded saved-export sync runner, Windows process-tree timeout cleanup, atomic status and an isolated current-user scheduled-task installer. Synthetic upload/readback succeeded; unchanged pass measured 0.21s versus 5.30s for upload.

- Add incremental sync with durable hash receipts, destination configuration binding, retry after failure and explicit missing-export status. Cached acknowledgements do not claim live remote state.

- Add bounded `import-stdin` for snapshot transfer, with subprocess tests for retry deduplication and empty, malformed, code-bearing and oversized rejection.

- Add digest-pinned Linux container build with Rust/Lua tests and non-root runtime, plus an independent stdio protocol smoke tool.

- Validate all eleven current export sections, including nested talents/currencies, required fields and partial-coverage markers. Exercise malformed variants of actual Lua fixture output through the importer.

- Validate equipment and carried-bag slot maps, positive item IDs/stack counts, bounded links and unknown item fields before storage and reads. Legacy array inventory fixtures are no longer accepted by Rust.

- Add bounded snapshot comparisons and character summaries, preserving unknown/missing data.
- Add repeatable synthetic release-mode storage benchmark.

- Expand read-only export collectors with explicit unavailable/partial coverage.
- Add deterministic development ZIPs and manifests; install initial Retail test package with hash verification.

- Add strict data-only SavedVariables/JSON import CLI and family-filtered MCP snapshot discovery.
- Add read-only Lua equipment/bag/basic-stat exporter and Lua 5.1 roundtrip harness.

- Port snapshot foundation and MCP tools to Rust using the official rmcp SDK.
- Verify Rust protocol interoperability with the independent Python SDK client.
- Add typed envelope validation and concurrent publication regression test.

- Add bounded content-addressed JSON snapshots, explicit age/source and atomic publication.
- Add read-only stdio MCP and real client integration test; eight tests pass.

- Establish Retail, Classic and Forever subdivisions with shared MCP and contracts.
- Require explicit client family, variant, build and interface; reject cross-client imports.
- Record conservative policy boundary; runtime features remain unqualified.

- Add standalone gateway-profile generation with immutable image pin, explicit read-tool allowlist and read-only owner store; validate format using CT290 Docker MCP importer.

- Qualify dedicated Docker MCP profile with the exact read-only bind allowance; add loopback service and dedicated token validation candidates.

- Verify hosted populated-snapshot readback using the independent SDK, and add exact-hash synthetic fixture cleanup tooling.

- Add Rust upload command with bounded fixed SSH transport and exact hash receipts, plus a restricted receiver candidate. Provisioning and live upload qualification remain pending.

- Qualify dedicated CT290 upload key, command/remote-forwarding refusal, hash-matched duplicate uploads and public MCP readback. Private key and token stay out of source.

## Equipment integration — development, 2026-11-03

- Added snapshot-bound equipment preparation to MCP and shared review/receipt dispatch.
- Packaged both equipment modules; maintained legacy installation manifest support.
- Verified eleven-file package and shared dispatcher replay refusal. Not deployed or live-qualified.

Equipment development deployment: hosted importer/reader and local companion upgraded; Retail 0.4.0-dev installed with eleven-file integrity verification. Public MCP exposes ten tools. Live GUID export and gear swap qualification remain pending. See docs/equipment-deployment-2026-11-03.md.

## Bag movement executor — development

- Added guarded full-stack carried-slot movement and partial-effect fixtures. Transport, UI and deployment remain pending.
- Updated the operation matrix to distinguish live macro creation, binding no-op and deployed equipment development support.

- Added snapshot-bound bag-move compiler and AO-BAG-1 decoder; Rust-to-Lua tests preserve GUID/count and reject missing identity, occupied destination and implicit emptiness.

- Connected bag movement to MCP preparation, shared review/receipts and the thirteen-file 0.5.0-dev package. Source/protocol/package checks pass; deployment and live qualification remain pending.

- Bag development release deployed to hosted MCP/importer, Windows companion and Retail addon 0.5.0-dev. Public discovery and thirteen-file integrity passed; player move test pending.

- Added source-only stack-split executor checks and quantity-conservation/failure fixtures. Split transport and deployment are pending; the installed bag-move test build is unchanged.

- Split preparation, review/receipt integration and 0.6.0-dev package verified in fixtures. Review displays both split amount and source remainder. Not deployed.

- Apply diagnostics now show a bounded plain-text refusal/error reason while retaining outcome_unknown for executor errors. Tests verify the reason survives dispatch and WoW markup/control characters cannot alter its display. This source change is not installed; the previously recorded 0.6.0-dev ZIP predates it and must be rebuilt before release.

- Investigated saved talent-loadout switching: active working config differs from saved selection, and LoadInProgress requires completion observation. Recorded catalogue capture and asynchronous receipt requirements in docs/talent-operations.md before implementing talent writes.

- Added source-only saved talent-loadout catalogue capture and nested validation, with real Lua producer roundtrip fixtures. Not deployed.

- Added snapshot-bound saved-talent operation preparation in source, including current/desired build contents and action-bar setting. Addon transport/execution and deployment remain pending.

- Added source-only talent executor and bounded observation-only receipt reconciliation. Completion requires committed contents and matching saved selection; expiry remains uncertain. Targeted failure/dispatch tests pass; not deployed.

- Talent application now delegates saved-loadout selection/commit bookkeeping to the visible native Talents panel, with config/inspection/busy checks and no direct-API fallback. Source tests pass; live UI qualification pending.

- Connected talent preparation to MCP and included the decoder/executor in the fifteen-file 0.7.0-dev package. Protocol and package checks pass; not deployed or live-qualified.
