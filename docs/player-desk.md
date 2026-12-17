# Forever player desk and companion scope

16 December 2026

The player desk is a private offline HTML document. It has no web server or
remote assets. The account, game path and snapshot location stay outside
the UI. Treat the generated file as private character data. Only the source
template belongs in Git. Open the generated file in a browser. The embedded
chat preview is a snapshot and does not poll the computer.

The illustrated menu uses local SVG artwork. Select the icon or its text
to open a section. A red banner marks the current page. Hover over a
button or use Tab to see its description.
Narrow screens show two rows of four tabs. The Forever addon uses a
matching title bar, native action icons and quickslot frames. Drag the frame to move it
and hover over a button to read its tooltip.

Open a chapter with its gold plus sign or click the title. A red strip
marks an open chapter. Browsers with customisable selects show a gold
diamond beside the current choice. Other browsers use the system picker.
Use the arrow keys to move, Enter to choose or Escape to cancel.

## Play loop

1. Click the movable **Azeroth** button in Forever. Choose **Start bags + fights**
   for inventory refresh and combat records. Choose **Start inventory refresh**
   for inventory alone, or **Capture now** for one export. Click **Remember** to resume active features on this character after login or reload. Hover over
   the controls for help. [In-game behaviour](forever-auto-inventory.md).
2. Click **Next turn-in** for one TomTom direction from the current quest log.
   A second click after hand-in examines the new log. No script moves the
   player, chooses a reward, purchases an item or accepts a quest.
3. After a normal reload or logout, the private desktop task checks the saved
   export, updates the character index and regenerates the dashboard when
   needed. Refresh an open browser page to see the new file.
4. **Today** shows a quest lead, a sourced gear candidate, XP and bag space.
   **Gear** compares the saved loadout and the owned alternative with the
   public shortlist. Change the goal or preview five more levels.
   **Routes** groups turn-ins by contact and map. **Sim** compares physical
   swings. **Character** shows skills, next ranks and observation coverage.
5. For a planned run, copy a single source, the next stop or all remaining
   stops. Open **Azeroth → TomTom Paste** and review the text before import.
   A zone plot shows relative coordinates. It does not represent terrain or
   travel time. TomTom can choose another order. Check marks are local to
   the page and do not claim quest completion.

## View routes on the game map

Copy a route into **Azeroth → Route book**. Select **Load → Map** outside
combat with add-on 0.95.0-dev or later. The game opens the map for the
selected stop. With HereBeDragons-Pins 2.0 available through TomTom, route
numbers appear on compatible maps. Red marks the selected stop. Use
**Clear** to remove these numbers. TomTom arrow pins are separate.
If OpenMap exposes its version 1 API and its stitched view is visible,
the button also requests the selected position in that view. It does
not change your map settings. See the [map design notes](forever-addon-design-review.md).

The offline desk does not include game textures. In **Local map layers**,
select up to 12 full-map PNG, JPEG or WebP images for the displayed
map ID. Use a full frame without borders or controls. Switching views
keeps the same coordinate system. Floors with separate map IDs need
their own files. **Save layers** stores a copy and the selected view for this
map ID in the current browser profile. Unsaved changes disappear on refresh.
Use **Remove layers and saved copy** to clear that map. If the browser blocks
storage, you can still use images in this tab. **Coordinate sketch** opens the untextured reference plot.

Open **Guide → World atlas**. Choose an area and a layer, then search by
name or ID. **My returns** includes unfinished quests in the log. Select
**Ready to turn in** for completed objectives only. Select **Rares** to
browse Rare and Rare Elite catalogue spawns in the selected area (excluding
faction-friendly NPCs) and search them by name or possible drop. The atlas uses the
Guide's reference locations across all mapped zones. It lists up to 12
sources per page, nearest to your saved position in its zone or by name
elsewhere. **Route · N spots** plans one continuous trip for that source.
The desk uses your saved position once if available on that map. It finds
the shortest order for up to ten stops. For longer trips it checks nearby
stops first, then reverses sections to reduce distance. This estimate uses
map coordinates and ignores terrain, roads and travel time.
Load each part in order, with up to 64 stops per part. Switch to ten for
less crowded maps. This returns to part one and keeps the stop order.
Pin numbers restart at one for each part. **Guide** retains the selected spot. Copy the
page to Route book for matching pin numbers. These are possible locations,
not live sightings.

On **Routes** and **Quest help → Objective trail**, **Nearby rare references**
lists up to five hostile Rare or Rare Elite catalogue spawns within ten map
percentage points of the selected stop. Rares that drop a tracked item come
first, followed by rares near your saved level and closest map distance. Rares
more than five levels above your saved level stay hidden unless they drop a
tracked item. Catalogue coordinates are possible spawn locations, not live
sightings. Check level, group difficulty and faction in game before a detour.

In **Craft → Shopping list → Gather by area**, compare possible gathering
trips for the current list. The desk picks the area with the most distinct
missing materials, then repeats for the remaining materials. Ties favour
the saved area, then more distinct coordinates and finally the area name.
The count measures possible sources, not yield or travel time. The panel
stays hidden in vendor-only mode or when no eligible locations remain.

Select **Plan** to open a temporary trip in the atlas. Use **Gather together**
to adjust the sources. Edits replace the manual selection for this area.
**Back to craft list** closes the temporary trip. **Compare all areas**
includes alternatives for materials already on another trip.

Open **Gather together** to combine herbs, deposits and containers in one
area. Tick the sources or use **Select craft shortages** to replace the
selection with possible sources for missing materials. This uses the craft
list, its bank and component settings, quest reserves and checked supplies.
It skips unknown counts and sources you chose to avoid. Check your skill
and the source list before you select **Plan gathering route**. A shared
spot has one pin and a separate Guide link for each possible source.
Selections stay in this tab per area. Reapply the shortcut after a list change.

From a Guide item or quest, use **Find on the map** to select an area
for each method. The saved area comes first when available. Other areas
sort by the number of possible locations. This count does not measure
drop chance or travel time. **Quest items** traces an objective item to
possible vendors, loot and gathering spots, including containers. Check
the quest text for conditions. The atlas also accepts names and exact
Guide IDs such as `i2770` for Copper Ore or `q1054` for Culling the Threat.

## Plan quest objectives in one zone

Open **Quest help → Quest by zone**. Select a zone and tick the quests
you want to work on together. Each zone keeps separate choices until
you refresh the page. The planner uses unchecked stops from the objective
trail. Mark a stop **Done** there to remove it from the route. **Undo**
restores it. Turn-ins remain separate.

The optional sketch covers the selected stops with north at the top. A blue dot
marks the saved position when it belongs to the selected map. Otherwise
the route can start at any listed stop. Gold numbers show visit order.
Each stop uses one of the trail's listed spots. For up to ten stops,
the planner finds the shortest open path across these choices. For larger
routes it tries the nearest remaining spot at each step and keeps the
original route if that is shorter. Alternate numbers refer to the other
locations in that stop's search list, in order.

Distances compare the original and proposed routes in map percentage
points. Terrain, spawn availability and travel time can change which
route works best. Select **Copy quest route** to use the add-on instructions
below. For an ordered route, check your own progress at each stop.

## Follow stops in order

For turn-ins and objectives, choose **Copy quest route**. In Forever
0.76 or later, paste it into **Azeroth → Route book** and select **Load**
then **Follow**. The add-on sends the current stop to TomTom. It waits
for every quest at a shared contact to be handed in. Load the route
before the first hand-in. Earlier hand-ins are unknown.

For objectives with distinct quantities linked to named targets, **Follow**
needs add-on 0.79 or later. For example, Alther's Mill has six eggs and
twelve spiders. The add-on checks the matching total and completion flag
for each stop. Duplicate totals, missing counts or a change in the number
of counters prevent automatic advancement.

Otherwise the add-on waits for all counters of the same type in each quest. A quest with two item counters can need visits to
two places before either stop clears. Use **Next** and **Follow** to
move on manually. Missing or mismatched counters cannot advance a stop.

The launcher shows the active stop even when the menu is closed.
**Pause**, **Back** and **Next** stop automatic updates. Combat delays
updates until combat ends. The arrow can stay on a corpse marker. The
add-on never moves your character or turns in quests.

For item hunts, choose **Copy hunt route**. For quest supplies and craft
materials, choose **Copy supply route**. Paste the route into **Route
book** in Forever 0.77 or later. Select **Load**, then **Follow**.

The book lists the items still needed at this stop. **More items**
cycles through groups of three. An item ID stands in for an unavailable
name. Hunt routes count a matching item ID in bags or equipment,
including equipped bags when the game exposes their slots.
Check the exact variant yourself. Supply routes count bag stacks only.
Withdraw planned bank stock first. For example, if the shopping list
shows six more cloth and you already have four, the book waits for ten.
Gather all supplies before you craft. Follow does not revisit earlier
stops when you spend materials.

Follow checks every item at the stop before it requests the next TomTom
pin. It skips stops already covered. Unknown counts cannot complete a
stop. Progress means you collected the items, not that a quest credited
them. Unmapped items stay on the desktop list.

For manual directions choose **Copy ordered route** on a turn-in trail, objective trail, item
hunt, quest supply route or craft supply route. The code includes up to
64 stops in display order. Checked stops stay out of the copy.

Open **Azeroth → Route book** in Forever 0.75 or later. Paste the code
into the box and click **Load**. Use **Back** and **Next** to preview
stops. Click **Point** to select the current stop in TomTom. Changing
the preview leaves the last arrow alone. Click **Point** again after
each change when you want directions.

With 0.96.0-dev or later, select **Follow** on an ordered route to advance
the TomTom arrow on arrival (within eight yards unmounted, or ten yards mounted in 0.98.0-dev+). You can close the book. This uses
HereBeDragons and the same map ID outside combat. Move at least two yards
between nearby stops. Arrival does not confirm a kill, loot or quest credit.
Use **Pause** to stop. **Back** and **Next** also pause directions.
Quest and inventory routes still use their own progress checks, including
object-type quest objectives in 0.98.0-dev+.

Labels are short. A plus sign and count at the end indicate extra tasks
at that stop. Check the full list on the desktop. The add-on keeps the
route until you clear it, edit the code, reload or log out. Progress
does not sync back. Copy a new route after changing the plan.

## Find an outfit from Today

Choose **Today → Find my outfit** for a spell damage comparison at the saved level.
The desk compares your equipment, eligible bag copies and catalogue targets with known sources.
**Use bags only** appears when the save contains supported bag options.
**Bags only** stays active across Sim comparisons until you clear it or select **Find my outfit** on Today.
Slot locks and skipped copies still apply. The search keeps your last submitted maximum mana
and resets other Sim settings. Choose **Customise in Sim** instead to keep your setup.

The desk prefers the newest compatible sequence of consecutive single-target fights,
then the newest compatible single fight. Every pull needs confirmed matching talent ranks,
recorded hits and starting power for all supported schools. The selection needs some supported
spell damage. Sim chooses ranks from damage totals and imports durations, power and estimated
rests. It disables timed trinkets for imported fights. The cast gap uses the median of at
least three eligible intervals in those pulls. Miss and crit estimates use all eligible
matching fights when available. Check range, movement, mana recovery and unsupported effects.

If no recording qualifies, Today labels the default 60-second fight. Without a saved or
entered mana value it uses 1,000. Review the estimates before you choose **Plan outfit in Routes**.
A short recording can start after the first cast begins. If no outfit deals damage, Sim withholds the recommendation.
The search never equips gear or spends talent points in game.

## Inspect your armoury

Open **Today → Armoury** or **Character**. The crest is decorative. Each button shows one saved equipment slot.
Choose Balanced, Melee, Caster or Survival. A green number is the largest positive weighted gain on that slot’s shortlist.
Select a slot and an alternative to see reported stat changes and sources. Two-handed replacements include the off hand when displaced.
Use **Track item** to add the item to Routes, or copy a TomTom pin when a location is available.
**Gear planner** opens that goal and slot at your saved level and clears previous search filters.

The shortlist excludes the same item ID in that slot and higher-level items. Missing stats can prevent a comparison.
Check requirements and effects in game. Separate gains may conflict. Do not add them together or treat points as simulated DPS.

### Simulate a swap

Select **Simulate swap** on a supported item, or choose **Armoury · single swaps** in Sim.
The comparison uses the last submitted fight settings or the defaults. Change the fight length, spells, talents or buffs and press **Compare sets** to rerun it.
Each alternative replaces one equipped item. **Inspect** returns to that slot and item. **Track item** adds it to Routes.

The model tests supported armour and jewellery from all four saved-level shortlists. It keeps equal results separate.
Slot locks and skipped copies still apply. The catalogue selectors and bag combinations belong to other Sim modes.
A zero change means the spell model found no difference for this fight. Armour, survival, unmodelled effects and other roles may still matter.
For jewellery, only supported activations count. For armour, the comparison covers intellect, mana, spell power and mana regeneration.
The result is an estimate for the selected scenario. Confirm item requirements in game.

### Preview spell ranks through level 60

In Sim, use **Spell ranks** on the top set or on a selected Armoury outfit. Select a level and **Compare ranks**.
The preview tests every combination of saved ranks and projected higher ranks for the selected spell order.
It uses the pinned class reference only for spell families already observed. A projected rank never enters the saved spellbook.
By default only damage scaling, spell costs and other rank properties change. Gear, the selected talents and encounter settings stay fixed.
Sim prefers the primary power reading. If it is missing, Sim can use the displayed maximum from the Rewards add-on (Forever 0.97.0-dev or later).
The character, realm, client, capture time and 124-bit export content mark must match the main export; unbound pre-0.97.0-dev maximum mana readings are ignored so mixed same-second files cannot supply an earlier maximum. This value describes a full pool, not mana left in combat.

Sim shows the saved or assumed mana before gear changes. If the save lacks mana, check **Full mana** in Sim before you rely on a recommendation.
The local WoWSims reference gives level 60 base stats. The preview does not infer a growth curve for earlier levels.

**Extra mana** and **Extra intellect** apply only to the rank preview. Enter the expected gains above the displayed outfit.
Avoid counting mana from intellect twice. The model assumes more than 20 intellect and adds 15 mana per extra point, adjusted for Ancestral Knowledge.
If the selected and highest ranks differ, **Find mana ranges** compares them at every whole mana increase from zero through 600, subject to the input limit.
The lead can change more than once. Select a range to compare all rank combinations at its first mana value.
The range colours describe the two displayed choices only. Mixed ranks may beat both.
For single fights, the bars compare selected and highest ranks across four durations. Each row uses its own scale.

### Find a complete spell outfit

Choose **Find best outfit** in the Armoury results. The default search requires a listed catalogue source for each new item.
Clear the filter for theoretical items, or select **Include** to build around the swap you opened.
Lock slots under gear filters before you compare. Choose **Plan outfit in Routes** to see the suggested acquisition order.

Choose **No new items** to review the best supported swaps from your bags. The add-on plan uses the saved copies in order.
For mixed sets, open Routes to review any immediate bag steps and the remaining targets.
The numbered buttons show the best result within each new-item limit. Each set stands alone. A higher limit can replace earlier choices.
If you pin a target you do not own, the first available limit starts at one. The filter for known sources applies only to new targets.
A saved item ID blocks the matching catalogue target even if its copy is excluded. The outfit also excludes new targets that share a listed quest with equipped or bag items. Already owned rewards can coexist. If several bag copies qualify, Sim compares their observed stats.
The search chooses one alternative per supported slot or leaves that slot unchanged. It uses the selected spell priority and encounter settings.
It excludes duplicate targets, shared categories and shared quest rewards. Items with incomplete quest IDs are skipped.
Equal damage favours fewer new items, then fewer swaps. The result only covers these shortlists, modelled stats and trinket choices.
A catalogue source does not guarantee access. Check item requirements, random variants and any copies already in your bags.

The search groups partial outfits with equal mana, intellect, power, MP5, trinket placements and restrictions on remaining choices.
It counts equivalent outfits separately, keeps the cheapest representative and scores each final profile. More than 80,000 distinct profiles at one step stops the search without a partial result.
Lock more slots or limit sources to reduce the search. Routes needs a valid intermediate stat total at every step.

### Choose one outfit for several fights

Under **Find best outfit**, open **Which outfit holds up across fights?**
Compare your submitted Sim setup with up to three custom durations or the
five most recent compatible single-target records. Custom pulls use the final
pull's school power. Records must have matching saved talents, school power
and a duration from 1 to 300 seconds. Only time and starting school power
come from each record. Extra bonuses can overlap recorded effects.

Each additional fight starts fresh. The submitted setup retains its original
pull sequence, cooldowns between pulls and rest settings. The same gear filters,
new item limit, spell priority, buffs and talent choice apply across all samples.
Gold shows the outfit with the smallest worst DPS gap from each fight's winner.
Blue shows each winner. Routes evaluates swaps for this compromise outfit
with the submitted setup.

**Best for my routine** uses the same profile tests. Enter 0–100 repeats
for each fight. Zero excludes that sample. The initial counts include one
of each custom fight and the submitted setup. For recorded fights the
submitted setup starts at zero to avoid counting a recorded chain twice.
One repeat of a sequence includes all its pulls and internal rests. Repeats
start fresh. The winner maximises total damage divided by combat seconds,
excluding rest time. Its Routes button uses the same routine for each swap
and after each change to collection progress or acquisition effort.

**Best owned** shows the best available bag swaps under the same constraints,
alongside the extra DPS available from new items. A pinned catalogue item can
exclude all owned options. Select **Review bag swaps for the add-on** to see
the order for the routine. Copy the plan to **Azeroth → Match plan**. Confirm
each item in game. Unidentified or duplicate copies need manual review.
The two outfits are alternatives from the saved equipment. After swaps, refresh
the character save before you plan further upgrades.

**How many upgrades are worth it?** shows the smallest number of new
items that reaches 50%, 75%, 90% or 100% of the available routine DPS
gain within your limit. The default is 90%. The comparison starts from
the best eligible owned outfit, or equipped gear if the pin excludes
all owned outfits. Each bar represents a complete alternative. A higher
limit can change the other slots. Select a bar to see the item sources,
inspect the pieces or send that outfit to Routes. The comparison omits
limits that do not improve DPS.

### Choose activities for new gear

On Today, open **Outfit filters**, or use **Best spell outfit** in Sim.
Open **Choose activities for new gear**. Clear
unwanted activities and select **Find best outfit**. One matching catalogue
source is enough for ordinary alternatives. Excluding PvP or reputation
removes any item with that tag, even if a vendor also sells it. These tags
do not replace an excluded vendor. Saved bag copies remain eligible. Quest conflicts still
apply, even if an item also has another source. Leave **Known catalogue
sources only** on to exclude pieces without a source. The browser saves this
choice, the excluded activities and skipped catalogue IDs for this character.
Today shows the active filters before you search. They also apply to the gear
trails from these comparisons. Bag positions, slot locks and pinned items
are not part of these saved settings.

If browser storage is unavailable, changes last for the session. If another
tab changes the saved filters, use **Reload filters** to use its settings or
**Replace saved filters** to keep this tab's settings instead.

Routes limits direct gear stops to the selected source types for each piece.
Guide pages, separate tracked targets and ingredient routes remain independent.
A listed source does not guarantee a mapped stop, access or stock.

Select **Mapped upgrades only** in Today or Sim to require a Guide stop
for each item to hunt. This saved filter accepts dungeon entrances. It keeps
bag swaps eligible. Personal bank matches need no stop but use catalogue
stats and still count towards the item limit. Shared stock stays on the hunt. When a result has missing stops, **Find a mapped outfit**
saves this filter and reruns the fight with the same maximum number of new
items. Compare the DPS difference and the replacements before you travel.
Clear the filter to include unmapped choices again.

### Preview quest rewards before acceptance

Choose **Quests → Simulate future quest rewards** or **Future quest rewards +
bags** in Sim. Each trial tests one possible reward with compatible bag
swaps. Compare the result against the best bag setup for the same fight.
The panel shows both ring or trinket destinations when eligible. The first
step follows earlier quests and can point to a dungeon entrance for a
quest giver or the enemy who drops a starting item.

Previews require matching quest and item names, IDs and reward links in
the Guide and gear catalogue. Only this preview can use a Guide item
level requirement when the catalogue omits it. A zero value still needs
confirmation in game. The normal level band applies. Unresolved reputation,
profession and exclusivity requirements exclude the quest. Saved reward
lists take precedence when both lists are present. Captured choices use
the separate quest comparison. Estimates cover base stats and exclude
effects and set bonuses. They do not establish access or change gear.

### Which dungeon next?

In **Sim → Best spell outfit**, select **Compare dungeons**. Leave **Drops**
enabled and **Bags only** off. The comparison checks one dungeon or raid at
a time. It uses the same spells, talents and fight as the outfit search.
The baseline includes the best eligible bag swaps. The ranking shows the
additional DPS if you obtain all the listed items. Change **New items per
instance** to rerank under a smaller limit. An included item restricts the
search to compatible sets. Only gains over the unrestricted bag setup appear.

**Include potential quest rewards** compares complete outfits with and
without the rewards. Each reward takes one item from the limit. A quest can
supply only one choice. A matching dungeon quest must be in progress or
have a mapped pickup or a known contact inside the instance. Clear **Quests**
in activity filters to omit previews. Completion, access, materials and
costs still need an in-game check. A hand-in may require another trip.
The hunt code lists drops only. A reward-only result gives a manual entrance
route. See **Dungeon quests** for separate pickups.

The shortlist needs matching Guide item names, source area IDs and
instance names with mapped entrances. Personal bank matches stay out of
the drop search. Entry requirements, group availability, time and drop
probabilities are outside the estimate. Expand a result to inspect items,
copy an outdoor entrance to TomTom or send its drops to **Route book**.

### Pick up quests and prepare for a dungeon run

Open **Quests → Dungeon and raid prep**, or expand **Dungeon quests**
under a Sim result. The Guide matches each dungeon’s outdoor entrance,
quests, inline prerequisite quest links, return contacts (noting contacts
inside the dungeon and building a post-run **Route book** trip for logged
and selected quests with a single outdoor return contact), and relevant
shortlisted loot for the chosen goal (respecting unscored-effect hiding
and bag/bank storage badges). It checks minimum level, class and race
against the saved character. Matched quests already in the log stay
visible. Area tags do not prove that every objective is inside.

With the Rewards store and add-on 0.93.0-dev or later, a fresh save can
include completion flags. Quests shows the number matched in the Guide.
Completed quests leave the pickup list. A completed alternative or a full
set of completed group prerequisites can reveal a follow-up. The Guide
flags known conflicts. Active log entries take precedence. Unmarked quests
and repeatability still need an in-game check. Desktop gear searches skip
spent quest sources for items outside equipped gear, bags and personal
bank stock. Other sources and saved copies remain eligible.

Check earlier quests and requirements in **Guide**. Tick possible starts
or choose **Select all pickups**. Only a single mapped start with no known
access conflict or listed prerequisite gets a checkbox. Shared contacts
count once. Select an approach where several exist. **Copy ordered route**
sends the chosen starts and entrance to the clipboard for Route book.
Use **Point** for each stop. The game does not accept quests automatically.
The selection lasts only while this view is open.

### Replace an unavailable upgrade

Select **Skip item** on a catalogue piece in **Best spell outfit** or in a
routine upgrade row. The search removes that item ID from every slot before
it groups equal stats. It keeps your bag copies eligible. The routine
comparison reopens with the same fight settings, repeat counts and target
share. If possible it shows the same item count or the next lower option.
Clear **Include** before you skip a pinned piece.

Use **Restore** beside the search controls to bring back one item or
**Restore all** to clear the list. Today also offers these controls under
**Outfit filters**. Skips stay in effect for Best spell outfit searches
across saves. They do not change the catalogue or an existing route.

### Check the mana estimate

Select an item limit under **Find best outfit**. Open **Does the best outfit change with mana?**
The separate **New item limit** starts at the selected limit and includes options
that give no gain at the current mana value. Choose low and high values for equipped maximum mana before gear changes.
They must include the current Sim input. The defaults span 80% to 120% within the input limits.
**Compare mana range** checks both endpoints, the current value and the midpoint on each side.
It skips duplicate values. The gold bars show the outfit with the smallest maximum DPS loss
against the best valid outfit at each sample. Blue bars show each sample's winner.
The comparison keeps the talent setup, spell priority, fight settings, filters and pinned item.
The best gear can change between samples. This check does not measure actual mana.
**Plan this outfit in Routes** uses the current Sim input for the acquisition order.

### Keep and compare talent paths

Character stores four paths per character in this browser. Select Solo, Dungeon, Raid or PvP before you add points.
The labels identify plans only. They do not change the encounter or optimise for a particular role.
A new capture confirms points only when the allocation matches the planned order up to that point.
If the ranks differ, the desk keeps the old path and leaves it out of Sim. You can replace it with a new plan.
Browser storage is local. If it is unavailable, plans last only until you close or reload the tab.

For standard gear comparisons in Sim, **Talent paths** uses the shortest remaining plan as the point budget.
Each path gets the same number of points and uses the current top set, spell ranks and fight settings.
Retest a full plan to select it and rank gear again. The comparison models supported spell effects only.

Choose **Points per path** and **Compare builds** to optimise gear and spell order separately for each path.
Sim tests the same number of new points on every path, up to the shortest plan. Saved talents add no points.
Each bar compares DPS against saved talents under the same gear limits. Sim tests orders of up to three
distinct supported spells. **Stop path search** discards incomplete results.
Copy only the tested points to the add-on, review bag swaps or track the potential set in Routes.

### Follow a talent path in game

After you plan points in Character, use **Copy talent path**. This also works for a path sent from Sim to Character.
Paste into **Azeroth → Route book → Load** in add-on 0.86 or later. Select **Watch** to keep the next point visible.
The code contains the class, initial ranks and ordered points. It includes no player name.
The add-on checks the reference rules and compares the current allocation with each completed step.
Only the exact sequence of rank totals advances the guide. It cannot spend points or reset talents.

### Optimise talents and outfit together

After **Find best outfit**, select a limit on new items. Under **Optimise talents and outfit**, choose up to five additional points.
**Search talents and outfits** starts from the saved ranks plus any points already planned in Character.
Use the saved build or the Character plan for this search. A one-point respec trial is a separate comparison.

**Compare all item limits** starts enabled. Gold bars show the best starting outfit at each limit.
Blue bars include the proposed talents. Select a limit to see its path and final gear.
The comparison includes limits that only improve damage after a talent change.
It reuses fight results across limits. Clear the checkbox for a search at the selected limit only.
A pinned item can qualify in a complete outfit even if it gives invalid stats alone.

The search checks legal rank allocations against all retained outfit profiles within each limit.
Equivalent allocations reuse scores when their supported ranks and Ancestral Knowledge match.
The optimiser can choose a different outfit at each step. It holds the spell priority, base stats, spellbook, fight settings and current gear pool fixed.
The optimiser treats future levels as point milestones. The separate highest-rank preview recalculates damage for each step with level scaling and projected ranks. It does not rerank the path or add future gear.
Only spell damage counts. Check defence, healing and unsupported effects before spending points.

**Add to Character and compare outfit** previews the path, repeats the outfit search and selects the best result within the limit selected in the talent comparison.
The source filter and any pinned item carry over. Use **Plan outfit in Routes** to plan the gear. The preview spends no points in game.

### Compare two upgrades

Under **Two upgrades together**, choose **Compare all pairs** or **Known catalogue sources only**.
If you came from **Simulate swap**, you can also hold that item fixed and find its best partner.
Each pair uses two valid single swaps in distinct slots. Sim recalculates the fight with both changes.
The search excludes duplicate IDs, shared limit categories and shared quest rewards, even if another source may exist.
The source filter checks the listed catalogue sources. A listed source does not guarantee access or a drop.

The top five results show each item alone, the combined DPS and the change from equipped gear.
The overall comparison still includes the best single swap across the full selection.
Select **Plan both in Routes** for an acquisition order. Adjust effort there to account for travel and crafting.
The plan uses catalogue stats. Check any copies in your bags before travel. No equipment changes occur in game.

## Review your bags

Select **Today → Review bags** or **Character → Adventurer’s bags**.
Select a slot or search by name or item ID. The symbols indicate uses,
not item art. The panel shows the saved stack, bag number, slot, bank
locations and links to known quests and recipes. Where the snapshot
lacks a reliable capacity, only occupied positions appear.

**Vendor review** lists named stacks with a positive saved vendor price
and a known non-equipment type. It omits tracked items, matched quest
supplies, known recipe ingredients, Craft materials and possible gear
trail materials. The latter include alternative component crafts.
The guide may miss tools, consumables and future needs. Check each item
yourself. Select **Add to vendor checklist** to estimate the copper and
slots for whole stacks. The list clears on reload. It never sells items.

**Combine stacks** appears when partial stacks with the same item link
and matching saved stack limit could free space. Check bag restrictions
and binding in game. The desk uses local variant numbers to group matching
links. It does not publish raw links. Refresh the snapshot after moving
items before using the checklist.

## Compare gear you own

In **Gear**, choose a goal. **Owned gear** uses the saved level even when
the catalogue shows a later level. It starts with the selected goal’s best
plan if that plan changes any slots. Otherwise it previews a single swap
if available. Use the menu to inspect another plan or spare item. The
preview leaves equipped gear and the selected goal unchanged.

Each plan compares the same changes with the saved set under Balanced,
Melee, Caster and Survival weights. Gold shows the equipped baseline and
blue the preview. Compare bars within one goal only. The stats below the
bars include reported changes outside the score weights. Missing values
contribute zero. A goal without any observed matching stat has no score.

Single swaps include lower-scoring copies, eligible ring and trinket
positions, and the loss of an off-hand item for a two-handed replacement.
A change that needs another item first can appear in a combined plan only.
The menu shows saved bag or character bank locations. On **Owned gear**,
**Gear** shortlist cards, **Armoury** comparisons and **Tracked items**,
saved copies separate what can be equipped now from bags (**Equip now**)
from what needs a character bank withdrawal (**Needs bank trip**), and
**Owned gear**, **Tracked items** and **Adventurer’s bags** show capture
status and age for each storage location (Equipment, Bags, Character bank
and Account bank). The shared bank is excluded from automatic ownership.
Confirm class, training, binding and unique restrictions in game.
**Today**, **Gear**, **Owned gear**, **Target outfit** and **Armoury** hide
weighted point gains whenever a catalogued candidate or replaced equipped item
has unscored item effects or set bonuses (items absent from the catalogue
cannot be flagged automatically; confirm them in game).
Use **Sim** for modelled damage. Weighted points do not predict DPS. Compact
Sim comparison cards (including single upgrades, pairs, Armoury swaps, dungeon
runs, crafted sets, future quest rewards and single bag swaps) pair each DPS
gain with its exact baseline, fight length or pull plan, and worst-case
duration change when multiple durations are active.

### Use a bag plan in the add-on

**Gear → Owned gear** includes bag plans for goals with a positive
weighted upgrade in a supported slot. Each plan chooses the highest gain
per armour slot among identifiable, unique carried items. For rings and
trinkets, it assigns the strongest eligible copy to the weaker slot first.
Only a distinct second upgrade can fill the other slot. The weights do
not include trinket activations, procs or unique-equipped groups.
It checks every copy before it ranks candidates. A stronger bank item
cannot hide a carried alternative. If the preview needs manual changes,
choose **Show bag plan** for the available alternative.

**Copy gear plan** sends nothing on its own. Paste into the add-on and
[check the plan before you equip](forever-auto-inventory.md#match-a-gear-plan).
With Forever 0.91 or later, hover over **Match plan** after a successful check
to review every remaining item. Each equip still needs a separate click.
The desktop can prepare codes for head, neck, shoulders, chest, waist,
legs, feet, wrists, hands, back and, with add-on 0.73 or later, both ring
and both trinket slots. The add-on checks binding and the
current items in game. A plan with any unsupported step gets no partial
code. After a bank withdrawal or a bag move, refresh the saved inventory
and compare again. This also applies after a manual gear change.

## Find a source, a use or an achievement

**Guide** works offline. Search by item, quest, NPC or object name or ID.
**In bags** uses saved stacks. **Saved zone** selects records with a
representative point in that zone. **Matched log** needs the saved quest
ID and title to agree with the reference. Follow **Buy from**, **Loot from**,
**Gather from**, **Open** or **Quest reward** and select a source to inspect
its other items. Copy a TomTom pin when one is available. **Back** retraces
the links. **Search results** returns to the same page of matches.

The pinned reference contains 23,858 items, 5,682 quests, 15,559 NPCs
and 7,258 objects. Some have no source or position. The guide follows
positive IDs with known destinations. Earlier quests and alternatives
are leads, not proof of unlocks. The guide filters vendors with known
opposing faction flags. It cannot certify access, respawn, drop chance or
stock. A listed point can be one of several spawns.

The item page checks saved quest links and the current craft list before
a sale. Absence of a warning does not establish that an item is safe to sell.
The guide lists saved bank stacks separately from carried stock and hides
conflicting or unknown sale prices. Select **Character bank** or **Account
bank** in the Guide filter to browse a captured bank. Items without a world
record appear by ID.
**Find sources** also opens the guide from gear and material comparisons.

**Achievements** shows the saved player tracker and unfinished counters.
Account completion and personal credit are separate. An empty tracker says
nothing about other available achievements.

With Forever 0.90 and the Rewards add-on, capture outside combat and save.
Up to 128 unfinished criteria can show names. The desk checks the save,
achievement, index and criterion ID. A Guide link also needs a supported
type, target ID and matching name. Check quest steps or copy individual
TomTom pins. Copy the ordered route to the Route book for manual stops.
Loot objectives exclude purchases. Check special conditions in game.
Older saves still show counters. The in-game Achievement guide reads the
current tracker directly.

Field references: [criteria API](https://warcraft.wiki.gg/wiki/GetAchievementCriteriaInfo)
and [criteria types](https://github.com/TrinityCore/TrinityCore/blob/master/src/server/game/DataStores/DBCEnums.h).
These references do not establish Forever-specific completion rules.

## Plan a session

**Gear → Target outfit** selects one compatible combination across all 17
shortlists. The score uses fixed weights. It keeps unscored slots, accounts
for an empty off hand with a two-handed choice, and checks known unique and
category limits. An extra copy of a non-unique item can be necessary. Gear
sources, training and effects need confirmation. Filters below the outfit
only narrow the individual comparisons. The same selection is in
`upgrades.outfit` for a full companion comparison. It never equips items.

**Track item** in Gear or the item guide adds an item to **Routes → Tracked
items**. **Save item targets** on a gear trail adds all its items, including
bag swaps. It keeps the other targets. Use **Stop tracking** to remove an ID.
Clearing the gear trail leaves these targets in place.

The browser stores up to 128 item IDs under a character-specific key. It
uses an opaque digest of the account key, client family and variant, realm,
character name and class. The list survives level and build changes. Use
the same browser profile and file location. A browser that blocks storage
keeps changes in the open tab only. Private windows or cleared browser data
can lose targets. A rename or realm change can start a separate list.

After the desktop task processes a new export, reload the page. **Today**
shows the number found. Routes checks equipped items, equipped bags and bag
contents. A match means the same item ID, regardless of quantity, random
variant or usability. Character bank copies count as found. Account bank
copies appear as shared leads. Withdraw gear and refresh the inventory
to compare its actual stats in the bag search. No equipment changes
or simulated DPS values carry over from a previous export.

**Item hunt** in Routes groups missing targets by direct Guide source or instance entrance.
It uses the exact item ID and checks the name when a catalogue match
exists. It skips known item level requirements above the saved character
level. It also skips known friendly loot sources and enemies with a
minimum level above yours. It can include unknown levels. A waypoint
marks a possible vendor, gathering point, drop or outdoor entrance, with no promise of
stock, drop chance, instance access or a safe journey.

The route favours the saved map, then the same continent. It can combine
several targets at one stop. **Avoid this stop** recalculates the route.
**Vendors only** excludes gathering and loot. **Reset stops** clears both
filters. These choices last until page reload and leave the separate
Craft route unchanged. **Copy hunt pins** gives up to 64 waypoints for
TomTom Paste. Check **No selected stop** for unresolved targets.

Use **Mapped Guide leads** in Gear to filter the shortlist. In Sim,
**One mapped item + bags** compares each selected catalogue item with a
direct Guide waypoint or entrance against the best compatible bag swaps. This uses
the saved level and ignores the separate route filters. The standard
one-item search still includes hypothetical gear without a waypoint.
Use **Track item** on a result to add it to the hunt. A missing catalogue
source can still have a matching Guide lead. Recipe and quest links are
separate from direct waypoints.

**Compare tracked gear** tests unmatched IDs from the current caster
shortlist and supported learned recipes together with eligible bag swaps.
It ignores catalogue filters. Missing inventory can leave owned items
unmatched. **Search gear and spells** also works on this pool.

**Compare quest choices in Sim** uses the selected quest's captured item
choices. Install the separate local store with
`python -m deploy.install_meter --client "<Forever client directory>" --rewards`.
See [the capture steps](forever-auto-inventory.md#gear-review).
The desk checks character, client, capture time, quest and item IDs.
From add-on 0.92.0-dev, a new capture excludes choices the game marks as
unusable from Sim. The quest log still lists all choices.
The Sim menu also lists the quest by ID, even without a Guide match.
The optional store is separate from fight measurements and the shared export.

Each trial adds at most one reward to compatible bag swaps. The comparison
uses the current spell order, talents and encounter. It covers armour,
necklaces, cloaks, rings and trinkets with readable base stats and a known
baseline. Main-hand and off-hand items stay outside the search.

Sim checks both ring or trinket slots separately. For example, one ring
can yield two comparisons but still counts as one reward. Expand each
result to see the displaced item and the change in mana, spell power
and regeneration. Track the set in Routes to keep the quest ID, choice
number and destination visible without a Guide entry.
A missing stat record on an occupied slot excludes
that placement. The desk skips already equipped reward IDs and known
limit-category conflicts with retained equipment. Unknown restrictions
can still apply.

Choose **Rings + bags** or **Trinkets + bags** in Sim to compare single
targets and pairs with compatible bag changes. Sim checks both eligible
slot orders, then shows up to five pairs with their best order. Use
**Track this pair in Routes** to plan both upgrades. Each item must be
eligible on its own. Pairs exclude repeated IDs, shared limit categories
and items with a common listed quest. Tracked jewellery compares rings
with rings and trinkets with trinkets. If the pair search exceeds 16,384
stat profiles or one million pair trials, the quick comparison keeps
complete single results. Use **Run full gear search including pairs**
to finish both placements of every eligible pair. The lists use
the saved level, class, faction and profession checks. They cover fixed
base items with catalogue sources and relevant caster stats or supported
activations. Random variants, sets and unsupported activated effects are
excluded. Each available destination is independent. Check the listed
source in game before travel. A matching bag or bank ID prompts you to
check that copy first. Its actual stats can differ from the catalogue.
Use **Compare tracked jewellery** in Routes to retest missing targets.

Open **Trinket · timed spell power** in Sim when a saved trinket or
supported alternative is available. **Auto** is the default when a
supported item is present. The pinned WoWSims Forever catalogue supplies
base spell damage, duration and cooldowns for Talisman of Ephemeral Power,
Eye of Moam and The Restrained Essence of Sapphiron. Sim ignores spell
piercing. Compare the values with the game tooltip for your variant.
Auto activates ready items in slot order, respects their shared cooldown
and waits until combat resumes if an item becomes ready during rest.
The clock resets for independent fights. Select **Off** to compare without
the effects.

For a manual override, select one source and enter the
flat spell power and duration from the tooltip. Enter a first use time
and a repeat interval in seconds. Zero interval means one activation.
Leave the bonus out of starting spell power. Choose the quest pool to
test a reward. Swapping out the source removes the bonus.

The model assumes instant activation at the scheduled times, even in
gaps between linked fights. Independent trials reset the clock. Casts
that finish from the start up to, but excluding, expiry keep the bonus
through travel and subsequent ticks. The cast log marks these spells.
This is a manual estimate. It omits shared cooldowns, procs, stacking,
school-specific effects and set bonuses.
Check class, armour, unique restrictions and effects before choosing.
The model estimates spell damage only. No choice is made in the game.

**Possible rewards** in Quests links each item to its Guide entry.
Select **Track item** to see its quest path in Routes. The Guide lists
possible rewards, which can include mutually exclusive choices. Confirm
the reward and character restrictions in game.

The path follows a single earlier quest at a time, up to 32 quests.
It stops at a saved match, a group, alternatives or uncertain links.
Open a branch by quest ID to inspect its earlier steps. Absence from
the saved log does not prove that a quest is unfinished. A conflicting
saved title stops the path. For a matched active quest, **Open quest help**
shows saved counters and the objective trail. A ready quest shows the
return contact. A failed quest shows where to check restart options.

**Quests** joins the saved quest ID and title to the pinned Forever world.
**Open objective trail** groups unfinished objectives by location. It
uses one mapped lead per objective and keeps its tick list separate from
turn-ins. Copy one TomTom stop or the remaining route. Ticks reset when
the page reloads. A single counter supplies the remaining count directly.
For several counters of one type, the desk checks for distinct required
quantities immediately before each target name in the guide text. It
needs a full match for that type. Confirm these labels in the quest log.
Without a match, mixed completion needs a manual check. The shopping list also checks actual bag counts before it uses a match. The Journal ranks mapped sources before
the six-source display limit. It prefers the saved map, then the same
continent. On the saved map it uses the closest listed point in the
selected group by map coordinates. Elsewhere it uses a listed point
near the group centre. These estimates ignore terrain and travel time.

### Search one quest at a time

Open **Quests → Follow this quest** under an unfinished quest. Expand a
target to see its sources and coordinates. Copy the quest route into
**Azeroth → Route book** and select **Load → Follow**. If the first spot
is empty, **Try next spot** sends another location for the same objective
to TomTom without pausing Follow. This button needs add-on 0.89 or later.
When the counter completes, Follow skips its remaining locations.

The route uses the saved guide leads for each open target. It keeps each
source's nearby alternatives together and combines matching coordinates
within a target. It reserves one location per mapped target before adding
extra spots, up to 64 stops. Shared counters without distinct quantities
get one lead per target. Use **Next → Follow** to change their location.
The search skips ambiguous progress, failed quests and unknown readiness.
Reference points do not guarantee a spawn, a drop or a traversable path.

### Check stock before you travel

Open **Quests → If you are stuck** to find objective items and quest
supplies in your saved bags and banks. Each stack shows its container
and slot. An uncaptured bank has unknown stock. Account bank items appear
separately because access and quest credit can vary.

Open **Quests → Quest items in your bags** to check bag and slot numbers
for items linked to your quest log, including ready hand-ins. Select a
quest to check its objectives or return contact. The list uses matched
Guide links for objectives, required items and quest supplies. It can miss
other uses. **Craft** and **Routes → Materials for this set** reserve the
entire saved bag quantity of each linked ingredient and exclude its bank
stock by default. This includes ingredients of components. A reserve protects
the saved count, not a particular copy. It cannot prevent use in game.

Under **Quest supplies**, choose **Use for crafts** to count one ingredient
on that list. **Reserve again** restores protection. The Craft list and
gear trail keep separate choices. The vendor checklist still excludes quest
items. The next skill-up and training recommendations skip extra demand for
reserved items. Recipe details show usable bag quantities alongside the original game count.

The shopping list and prices cover the extra supplies. Follow and Watch count
the full quantity that must be in your bags, including the reserve. For example,
four reserved leather plus ten for recipes gives a bag goal of fourteen.
Copy the updated route or checklist again after a change. Reloading the
dashboard restores the default reserves.

For an open item objective, the desk checks that the saved bag count
matches the quest counter. It uses the remaining quantity directly.
When the counts differ, check the item and your progress in game.
The desk does not assign quantities to ambiguous targets.

If Craft lists a learned recipe with a known minimum yield, **Plan**
opens the material list for the shortfall. **After withdrawal** assumes
the listed character bank stacks count towards the quest. Check that
the game accepts banked or crafted items. The buttons keep any larger
order for that recipe. They do not combine demand from separate quests
or move items in game.

### Combine quest supplies

In **Quests → Quest shopping list**, open **Choose quests** to exclude
quests you want to leave for later. The list accepts a single item counter or a
complete group of distinct named counters. Each open counter must agree
with saved bag stock. A completed item in the group still counts towards
the hand-in. You must carry at least that amount. One uncertain item
excludes the entire quest from the totals.
Other unfinished item counters have links for manual checks. The list
does not reserve stock for ready quests, excluded quests or ingredients.

For each item, the list adds the full hand-in amounts and subtracts
the carried quantity once. For example, two requests for ten and eight
with three in bags need fifteen more. If the same items can serve both
quests, select **Treat as reusable** to use the larger requirement.
This example then needs seven more. Check the hand-in rules in game.

Select **Include character bank** for optional withdrawals in saved
container order. The desk excludes shared bank items. **Copy quest list**
gives quantities to withdraw, craft and collect. **Plan materials**
takes unambiguous learned recipes with a minimum yield into Craft.
Recipes that could spend another quest item, directly or through a known
learned component, stay on the collection list. This includes linked items
for ready or excluded quests. Craft keeps larger
existing orders. Review those orders if you change
your quest selection. The quest controls reset when the page reloads.

### Route quest supplies

In the quest shopping list, choose **Show TomTom route**. The route combines
missing hand-ins and direct ingredients for the listed crafts. It counts shared
bag stacks once. If you include the character bank, check the withdrawals
before you travel. Other Craft orders and subrecipes stay separate.

Choose **Find finished items** to skip the ingredients. This changes only the
route. If the ingredient total is too large to calculate safely, the route
shows finished items and a warning.

Use **Avoid this stop** to try another source. **Collected** removes the whole
listed quantity from this route only. A change to the quest selection, bank
option, reusable items or ingredient mode clears the checks and avoided stops.
The list explains missing pins, including sources above your level.

Choose **Copy remaining pins**, then use **TomTom Paste** in the add-on.
TomTom can change the stop order. Check access and quest credit in game.

### Check progress and search spots

Select **View stop** inside a quest to open its location directly. If
the stop is checked off, select **Undo** to restore alternative spots.

**Unchanged counters** lists quests with matching objectives on two or
more distinct saves. A save must show an unfinished numeric counter and
confirm that the quest has not failed and is not ready for turn-in.
Opening the same save again does not increase the count. Elapsed time
includes time away from the quest. A changed title or objective, or a
save without the quest, resets the comparison.

**Today → Unchanged objectives** shows up to three of the oldest unchanged
item or monster counters. **Quests → Unchanged counters** lists the rest.
Progress on a different target no longer hides the unchanged objective.
A focused link needs a Guide title match and an unambiguous counter.
Select **Check objective** to review the item, bank or craft options and
open a route for that target alone. A bag count that disagrees with the
quest log suppresses the focused route. Check the actual credit in game.
These counters start with the first save after the update.

The private desktop folder keeps the latest objective hashes, counter types and required quantities, quest IDs,
timestamps and counts in a separate file for each account, character,
faction and client build. It does not store the quest text in that file.

If the target is absent, use **Nothing here?** on the active stop. The
search chart shows up to three other listed spots in the same area.
Copy a lettered pin and paste it with **Azeroth → TomTom Paste**.
These optional pins stay outside the main route and do not change task
progress. Check the in-game log for the active step. The guide omits pins
on failed quests, title conflicts and unavailable map references.

**Craft** uses the last saved profession. The browser saves craft counts
and component choices for this character and profession. Open **Resume crafts**
on Today after a reload. The desk recalculates materials from the latest save.
Use **Keep in bags** to set an item target for a learned recipe with a known
minimum yield and unique output. Each reload totals the item across bag slots
and rounds the shortfall up to whole crafts. A stocked target stays on the
list for future saves. Missing bag data pauses the target. The count excludes
banks and equipment and precedes any other planned use of those items.
The target replaces the order for that recipe. A change to the craft count
converts it back to a fixed order. Reduce completed fixed orders yourself. A change in bag stock cannot prove which
crafts you finished. Quest reserves apply again after a reload.
If a recipe disappears or the output changes, the order pauses and uses no
stock. Remove it or capture the profession again. If another tab changed
the list, choose **Use saved list** or replace it with your current list.
With browser storage disabled, the list lasts for this session only.
Shortfalls exclude bank stock by default. The recipe details show individual counts,
skill opportunities, material uses and source leads. Known opposing vendors
are omitted. The game decides if tools, stations and other conditions permit
a craft.

### Next skill-up

Craft compares one extra craft after the current list. It uses the saved
profession rank, learned flag, skill chance and difficulty. Trivial recipes,
zero reported gains and unknown difficulty stay out of the ranking.
At the saved skill cap the desk suggests a trainer check.

The first choices need no extra supplies. Next come preparation steps,
game count checks, gathering and cooldowns. Within each group the desk
prefers optimal, then medium, then easy difficulty and fewer missing units.
These are material counts, not prices or skill probabilities. With an empty
list the desk compares direct supplies and learned parts. **Plan +1 with
parts** selects the component plan. Further additions keep the chosen
mode and reserve stock for the whole list. Check the game after each
craft because difficulty and availability can change.

### Plan a training batch

In **Craft → Next skill-up**, choose 1–20 extra crafts and the difficulty range.
**Compare batches** tries each eligible recipe alone and every split between two recipes.
The colour strip shows the craft counts by saved difficulty. Orange means optimal,
yellow means medium and green means easy. These are attempts at the current rank.
Check the profession window after each craft because skill gains can change the colours.

The planner shows the fewest missing units, the lowest fully priced extra purchases
and the highest difficulty mix. The last choice maximises optimal crafts, then medium.
The same plan can win multiple comparisons. Prices cover additional supplies only.
A saved bundle can cover extra units at no further cost. Enter manual prices for
materials without merchant offers. An unpriced batch cannot win the price comparison.

The search keeps your existing orders and selected banks. With an empty list it
compares direct materials and learned components. It excludes extra demand for
reserved quest items, missing stock data, unmet conditions, insufficient cooldown charges
and craft limits below the quantity supported by your bags. It cannot check
unrecorded restrictions or guarantee that a craft will award a skill point.

**Add batch to list** keeps the selected component policy and opens the combined
shopping list. Use **Supply route** to find the remaining items. Changes to prices,
banks or orders clear the comparison. Your count and difficulty stay until page reload.

### Return to a shop

In **Craft**, add a recipe to the shopping list. **Supply route** groups
missing materials by your saved position at the shop. Each material shows
the time you saw it. The route prefers these visits for up to seven days.
Check the price and availability again because merchants can move.
Use **Avoid this stop** for Guide alternatives. **Copy pin** and
**Copy remaining pins** work with **Azeroth → TomTom Paste**.
If a visit has no reliable map position, the route uses Guide sources.

### Auction House lists

Open **Auction House** on a Gear, Quest or Craft supply route. The desk
selects materials without a stop first. If all searchable materials have
stops, it selects them all. Tick individual rows or choose **All supplies**.
A change to the route rebuilds this selection. Unknown quantities, collected
items and planned crafts stay out. The quantities reflect the shortfall
after any planned withdrawals. Names must be unique in the list and safe
for Auctionator's import format.

Select **Copy Auctionator list**. In Auctionator, open **Shopping → Import**,
paste and review the list name before import. The desk uses the route type
and a code based on the contents. Import replaces an existing list of the
same name. Search results depend on exact names in the client language.
Check the item, trade restrictions, stack size and price before purchase.
The desk does not place bids or orders. Tested with Auctionator 344.

### Material prices

With **AzerothOperatorRewards** enabled, click **Azeroth → Start inventory
refresh**. Leave the merchant goods tab open for a moment outside combat.
The add-on keeps four recent stock observations. You can also select
**Capture now** at a merchant. Reload the interface or log out to save.
Let the desk refresh before you replace the capture. It remembers unlimited coin offers even
if the profession window was closed. It excludes sale prices, auction
listings and token costs.

The latest observation per item takes priority. Craft remembers shop quotes
for seven days and shows their times in UTC. **Use current save only**
excludes separate shop quotes, including visits after the inventory save. A newer limited or token-only listing clears that item's earlier
quote. Bundles for one item always come from one capture. Different items
can come from different visits. Slot numbers refer to that visit only.
The game can change stock, discounts and prices between visits.

The private player-desk directory stores a local quote file per account,
character, faction and client build. It keeps up to 1,024 items and 2,048
offers. Refresh prunes old quotes for that character and build. No wallet
balance or merchant name is stored in this file.

Open **Enter your own prices** to fill gaps or replace a merchant quote.
Enter copper per item and select **Apply prices**. Blank restores the
saved offers. Zero means no purchase cost. The overrides last until the
page reloads. The desk does not need your wallet balance.

**Shopping total** prices the shortfall after bags, selected bank stock
and planned components. For up to 1,000 units per material it finds the
cheapest mix of saved bundles, then the smallest surplus. **Known subtotal**
means some stock or prices are unknown, and names each unpriced material
and reason. When saved shop quotes enter the total, Craft shows each quote
age and the oldest quote in the basket before you rank by cost. Check the
merchant before buying.

**Prefer lower cost** ranks complete estimates first within each preparation
group, then uses difficulty and missing quantities. The extra cost compares
the entire list before and after one craft. An earlier bundle can cover
the additional units at no extra cost. This estimates purchases only.
It does not value owned stock, travel or the chance of a skill gain.

### Plan bank withdrawals

With **Start inventory refresh** active, open the bank. Keep it open
until **Pending** clears. Check **Banks** in the addon for the captured
sections. For a single capture, select **Capture now** with the bank open.
This stops inventory refresh. Reload the interface or log out to save and
let the desk task read the export. The client must supply complete readable bank tabs. A later
export without the bank open can replace the bank observation. The desk
does not reuse older bank data.

**Craft** distinguishes a bank with no recorded stacks from a bank that
was not captured. Select **Include Character bank** or **Include Account
bank** to plan withdrawals from the saved stacks. The list uses bags first,
then the selected character bank, then the selected account bank. Each
stack contributes at most once across the full batch. Stock of intermediate
parts reduces the number of subcrafts and their material demand.

**Copy withdrawals** lists each quantity, bank, container ID and slot.
The shopping list and supply route assume those withdrawals. If bag counts
are unknown, shortfalls remain unknown. Individual recipe counts always use
bags alone. Check access, binding and shared stock in game. No item moves
automatically. A change to bank selection resets supply route progress.

### Plan the recipe open in game

Craft puts the learned fixed recipe from the last capture first when its schematic matches.
If only the open schematic was saved, Craft can still calculate the materials.
The in-game batch size is local to the tooltip. Select **Plan at least** on the desk to choose a batch.
This keeps other recipes and any larger quantity on the shopping list. Open the supply route for missing items.
A missing condition or a blocking cooldown in either matching observation prevents a ready label.

### Track supplies without a map

Select **Copy bag checklist** in a Craft, quest or gear supply plan.
Paste it into **Azeroth → Route book** in Forever 0.84 or later. Choose **Load → Watch**.
Use the checklist instead of a route when you want to gather, trade or shop without directions.
The list includes checked stops, unmapped items and bank withdrawals. Withdrawals count only once the items reach your bags.
Targets are the full quantities needed before crafting, less outputs you plan to make.
The code contains item IDs and counts for up to 256 different items, each up to 9,999,999 units.
A new list replaces the loaded route. Copy again if the plan changes. This check does not measure quest credit.

### Compare crafted gear

Select **Compare sets and materials** in Craft or **Crafted sets + materials**
in Sim. The search keeps the best compatible bag swaps for each combination
of new pieces. Gains use the best bag setup as the baseline. Lock slots
if the search exceeds 1,024 recipe combinations. The search skips owned
pieces and needs a single learned recipe with materials and a known minimum
yield. A bag swap cannot consume a copy needed for the shopping list.

Select **Compare fight lengths** to test the same outfit in independent
fights. **Highest DPS** weights damage by total combat time, including
repetitions. **Most consistent** tries every compatible bag swap for each
recipe set and maximises its smallest DPS difference against the best
owned outfit for each length. A negative worst case means the set loses
at least one comparison. A positive value means it wins at every selected
length. Use **Edit fight lengths** to change the counts and durations.
Consecutive pulls share resources and use a separate simulation.

**Ready in bags** checks the combined order against saved materials,
recipe limits and cooldowns. **Fewest missing materials** counts individual
units. **Lowest known cost** needs a price for every missing ingredient.
Before ranking by cost, the summary lists how many eligible upgrades have
complete prices, names missing-price materials with a link to Craft prices,
and reports the oldest saved shop quote used. Each crafted set card shows
per-material bundle quotes, spare units, quote ages, known subtotals and
unpriced reasons.
Both rankings include only upgrades with confirmed requirements. They
include existing orders, bank settings, quest reserves and component plans.
**Plan in Craft** adds one craft per missing order and keeps larger quantities.
Check tools, skill and current cooldowns in game before you craft.

Select **Compare crafted gear** to test the supported outputs of learned
recipes in **Sim → Saved recipes + bags**. This search uses the saved
level and the current spell settings. It checks each output with compatible
bag swaps, even when the regular Gear shortlist omits it. The comparison
needs a matching catalogue entry, a supported slot and a change in the
modelled spell stats. An item in the results can still lack materials.

**Plan materials** adds one craft if the recipe is absent from the list.
Use **+1** for more. **Make missing parts** first reserves existing bag
stock, then works out the extra crafts for components. The planner uses
the minimum recorded yield and shows the steps in production order.
It leaves cycles, ambiguous recipes, unknown yields and unknown stock
for manual review. The planner follows learned component recipes beyond
the 48 displayed recipes, up to 256 extra ingredient rows. Each step
shows the required inputs, expected minimum output and surplus. A warning
flags saved cooldowns or too few charges for the planned quantity.
Select **Source this part instead** to keep the other production steps
and recalculate withdrawals, the shopping list and the supply route.
Select **Make this part** to reverse the choice. These choices last until
the list is empty. Requested
crafts are final products and do not supply other requested crafts.
**Copy missing materials** copies the outstanding quantities with item
IDs. Switch to **Use direct materials** to buy or gather the components
instead. Neither option crafts items or spends gold.

**Open supply route** groups missing materials by direct source. It favours
the saved map and continent. Each source has one representative location.
This is a list of leads. It cannot check travel access, stock or drop rates.
Select **Vendors only**, **Avoid this stop** or **Collected** to adjust the
route. **Copy remaining pins** prepares the list for **TomTom Paste**.
Checkmarks do not change bag counts. A change to the craft list clears
the checkmarks and skipped stops. Unmapped materials stay visible.

## Why these views

[Ask Mr. Robot](https://forums.askmrrobot.com/t/gear-upgrade-finder/18203)
informed the per-slot upgrade drill-down. [Wowhead](https://www.wowhead.com/classic/news/classic-item-stat-filters-added-to-wowheads-database-292058)
informed the item filters. The [Armory](https://worldofwarcraft.blizzard.com/en-gb/worldsoul/us/armory/character/sargeras/Armory)
informed the character sections. [Raidbots](https://www.raidbots.com/simbot/gear)
informed the separation of alternatives on hand and potential drops.
These are design references. No character information is submitted to them.

## MCP and evidence limits

Use the existing prepare_owned_build_search tool with a companion object.
Empty braces inside companion select the current saved level. Existing
character selectors, source validation and replay controls still apply.
This example previews a main-hand comparison at level 27 for a character
at or below level 27.

```json
{"companion":{"slot":16,"target_level":27,"preset":"melee","per_slot":5,
 "scenario":{"duration_seconds":60,"attack_power":0,"miss_percent":5,
 "crit_percent":5,"mitigation_percent":0,"trials":256,"seed":42}}}
```

The caller can supply up to 12 item_ids, a source filter, or explicit
stat_weights instead of a preset. Slots use the 17 native equipment indices
with shirt and tabard omitted. The dashboard filters the first five results
per slot. MCP filters the full pinned corpus before it ranks the matches.
Balanced, melee, caster and survival weights are heuristics. Caster weights
cover intellect, spirit and stamina only. The armour ceiling uses the
highest identifiable worn type within the class limit, with cloth as
the fallback. This conservative choice can omit valid upgrades.

Each choice compares to the saved slot, including the displaced off hand
for a two-handed replacement. Deltas across slots cannot be summed to
construct a legal outfit. The public catalogue contains 6,043 phase-one
records. Missing level requirements and random variants are excluded.
Below level 60 exclude item levels more than ten above the target as a
data-quality heuristic. The saved baseline may include modifications.
Candidate base values exclude proc and set bonuses. Eligibility, training,
stock, reputation, prerequisites, availability and global BiS remain
unverified. A pin needs both reference sources to agree on item, NPC,
relationship and names, one unphased spawn and a direct UI map entry.
Dungeon sentinels, contradictory contacts and incompatible maps get no pin.

The simple swing model uses the catalogue damage range and speed, one roll
for misses and double critical hits, and shared random samples. The
[reference constant](https://github.com/wowsims/forever/blob/9dc32ac8ca0d8d1b76337861d38b93c0f884af11/sim/core/constants.go#L29)
sets 14 attack power per DPS. The dashboard starts with the example scenario above.
All candidates get the same assumptions. Attack power zero isolates weapon
damage. A first swing at time zero makes duration relevant. Expected DPS,
sample mean, paired delta and standard error describe these swings only.
They do not predict class DPS. The existing full native model still needs
level 60, a compatible capture and an explicit encounter.

**Sim → Calculate** uses the analytical mean and fight standard deviation
for the selected conditions. The optional delay shifts first contact. Swings
at the end boundary do not count. The denominator remains the entire fight.
Restore trial results to see the original 256 paired trials. The variation
describes random outcomes within this model only.

**Character → Talent path** starts from the validated saved allocation.
Choose any tree and plan one point at a time. A full prerequisite and five
points per earlier tier determine access. Undo removes the most recent
step across all trees. The path resets on reload. It cannot respec or
spend points in game.

Tree names and 467 talent labels come from the nine
[pinned WoWSims trees](https://github.com/wowsims/forever/tree/9dc32ac8ca0d8d1b76337861d38b93c0f884af11/ui/sim/talents/trees).
Each source file matched the SHA-256 in talent-rules.json. For each class,
preserve tree order and project each tree as its name and a labels map
from decimal definitionId to fancyName. Serialise with sorted keys,
compact separators, ASCII escapes and one LF. The existing WoWSims licence
applies. The desk checks the bundled digest before use.

## Compare spell damage

Open **Sim**, check the character sheet totals under **Fight and manual adjustments**, then select **Compare sets**. The spell model always uses the
saved level. The Gear tab's future level does not grant unlearned spells.
Use the priority menus to choose up to three distinct spells and their ranks.
A lower priority spell fills idle time when the first is unavailable.
The top result shows casts, possible ticks and expected damage by spell.
Where the exact item ID and name match the Guide, use **Find** for sources.

### Compare cast pace

In **Fight and manual adjustments**, set **Extra cast gap** to 0–1,500 ms.
Zero assumes immediate input. The simulator adds the gap after the later
of cast completion and the global cooldown. Mana regenerates during the
gap. Movement, spell cooldowns and rests can overlap it. Linked pulls
keep any time left on the gap. The simulator still excludes projectiles
that would arrive after the fight.

**Cast pace** compares the same gear and priority with and without a gap.
The button reruns the full gear comparison at the selected pace. A delay
can change which spell fits, so damage can increase or decrease.

The suggested gap uses the median of at least three intervals between
adjacent successes of the same rank in single-target fights. Only spells
with a cast time and no periodic effect or spell cooldown qualify. The
estimate subtracts the longer of the modelled cast and global cooldown,
then excludes residuals outside 0–1,500 ms. It uses the imported fight,
selected recorded sequence or, by default, available fight history.
Current saved talents can differ from those at the time of the fight.
Movement, haste and event delivery affect this estimate. It cannot
measure network latency. No recorded estimate applies automatically.

### Compare recorded spell accuracy

Use **Azeroth → Record fights** with add-on 0.87 or later. Reload or log out after combat.
Open **Sim → Spell accuracy** to see landed hits, criticals and reasons for failed spells.
Select **Recorded for ready ranks** and run the comparison. Sim uses the recorded rate
for each eligible direct spell rank and adjusts for changes to hit talents.
It keeps the manual miss value for all other ranks.

Under **Critical hits**, select **Recorded for ready effects** to use the observed
share of criticals among landed hits. Each spell rank needs 20 direct hits for its
direct rate and 20 periodic ticks for its periodic rate. Either can qualify alone.
The simulation uses manual Crit for each missing rate. It adjusts for changes to
supported talent bonuses. Check for overlap with Moonkin Aura and other buffs.
The two selectors work independently and start at **Manual for all spells**.
The expected DPS and random trials use the same rates.

Each rank needs at least 20 eligible outcomes in single-target fights with matching
equipment, level and purchased ranks. This threshold limits small samples. It does
not guarantee a stable rate. See [fight measurements](forever-fight-meter.md) for exclusions.

### Plan around a disappearing target

Open **Sim → Target downtime**. Set the first disappearance, duration and optional repeat interval in seconds.
For example, start at 10, stay absent for 4 and repeat every 20. The target disappears at 10 and 30 seconds,
returns at 14 and 34 seconds, and repeats this pattern on every pull. Set duration to zero to disable it.

The caster knows the schedule. A spell needs an available target from cast start through impact.
An instant spell can fit where a projectile cannot. An impact at disappearance is too late.
Periodic effects stay on the same target and lose ticks during its absence. They can tick at its return.
Cooldowns, trinkets, mana recovery, movement and damage phases keep their own clocks.
The purple bands show downtime. Compare each set with its own result against a continuous target.
The model assumes the same target returns. It excludes target swaps and unexpected interruptions.

### Test shields and exposed targets

In **Sim → Spell comparison**, open **Target phase**. For a target that
takes double damage for five seconds every 30 seconds, enter a start
time, duration 5, repeat 30 and damage taken 200%. Set repeat to zero
for one phase. Set duration to zero to disable it.

The timeline shows the main fight. The table compares the same selected
sets and spell order with and without the phase across the fight plan.
Each pull restarts the schedule. Overlapping phases stay active without
stacking. Direct damage uses the time the spell lands, including travel.
Each periodic tick uses its own time. A hit at the start counts. A hit
at the end falls outside the phase. The multiplier stacks with other
target effects. Cast logs mark affected hits and ticks.

This is a manual damage multiplier. Even at 0%, the target remains
available. Casts still spend mana, trigger cooldowns and apply periodic
effects. The caster follows the chosen priority without waiting for
exposure. Importing a recorded fight disables the phase.

### Test a fight with movement

Open **Movement and instant spells** in Sim. **Stand still** is the default.
Choose **Move once** or **Move repeatedly**. For example, start at 5 seconds,
move for 3 seconds and repeat every 10 seconds. Each pull starts its own
pattern. A 60-second pull then has six moves and 18 seconds in motion.

The caster anticipates movement. A cast can finish just as a move starts
or start as it ends. During a move the caster can use instant spells.
Projectiles and periodic effects continue. The model keeps the target in
range and does not simulate unexpected interruptions or lost line of sight.
When moves overlap, movement continues until the pull ends.

**Compare sets** uses the selected pattern for gear, talent and spell
searches. The timeline shows the main fight. The bars compare the same
selected sets with and without movement across the whole fight plan.
Each gain uses equipped gear under the corresponding conditions. The
stationary bars do not repeat the full gear search. Choose **Stand still**
and run **Compare sets** again to find the best stationary set.

### Compare fight durations

In **Sim → Spell comparison**, select **Compare durations** in **Fight
plan**. The initial example uses five 12-second pulls, one main fight
(60 seconds by default) and one 180-second fight. Set the main duration
in **Fight and manual adjustments**. Change the repeat counts and the
other durations to match your play. A zero count skips that duration.

The simulator adds up expected damage for one fixed set and divides by
total combat time. The same calculation applies to gear, priorities,
one-point talent changes and named effects. Each independent fight
starts at the selected mana percentage with fresh cooldowns. The timed buff starts at the
same offset in each fight. This mode excludes downtime, resource carryover
and shared cooldowns between pulls. Importing a recorded fight switches
back to one fight. The detailed cast list always covers the main fight.

Each card compares the overall winner with the best eligible set for
that duration. **Test … alone** runs that fight separately and shows
the item sources and alternatives. A change in the winning item can
reflect an extra cast, more time for periodic damage or a different
balance of mana and spell power. The counts are assumptions, not
frequencies measured from the character.

### Starting mana

In **Sim → Spell comparison**, set **Starting mana (%)** from 0 to 100.
The bar shows equipped mana. Each outfit starts with the same percentage
of its own maximum. Regeneration can still fill the entire pool.
Select **Start full** and compare again to test the difference.

**Find my outfit** uses the first pull’s recorded percentage and maximum
when available. Otherwise it starts full with the previous Sim maximum
or the default. A direct import from Recorded fights or a recorded
sequence replaces both values. Without a reading, a direct import uses
100% of the saved maximum or 1,000 mana if missing. For an outfit comparison
across recent fights, each recorded pair overrides the submitted values for
that fight only. Missing pairs in this comparison use the submitted values.
The opening spell may already have spent mana before combat entry.

### Consecutive pulls

Select **Consecutive pulls** to use one clock for all short pulls, then
the main fights, then the long fights. The same gear and spell priority
apply throughout. Each pull has a new target. Damage over time ends with
the target. Spell cooldowns, shared cooldowns and the global cooldown
continue. Power Infusion runs once at the selected time from the start
of the first pull. Other selected effects apply throughout.

The starting percentage applies only to the first pull. MP5 and named mana effects continue on the same
clock during combat and rests. **Extra mana per rest second** adds a
constant rate only between pulls, up to the current set's maximum mana.
The default is zero. The simulator does not infer spirit regeneration,
drinking, consumables or travel from the save. Set the rate and gap to
match the recovery you expect. No rest precedes the first pull or follows
the last.

**Combat DPS** divides total damage by combat time. **DPS with rests**
includes the gaps. Both use the same fixed schedule for all candidate
sets, so the ranking is the same. Open each pull to inspect the top
set's casts on the shared clock. The blue and green bars show mana at
the start and end of that pull.

**Compare rest times** replays the sequence with each fixed break from 0 to 300 seconds in whole seconds.
The gold line shows damage per elapsed second for the current top set. The blue dot marks the highest rate.
The fastest pace and the most damage can occur at different rests. Ties favour the shortest break.
A pull without a cast can also result from movement, range or a cooldown.

The preview holds gear fixed. **Retest gear** ranks the selected gear pool again at that break.
For recorded pulls this switches to fixed rests and keeps the recorded durations. A different set can win.
An estimated or fractional schedule can beat every fixed whole-second option.

**Search gear and rests** replays every eligible stat profile in the current result at all 301 breaks.
It includes sets that did not win at the original rest time. Finish the full gear search first if the quick search omitted pairs.
The gold line shows the best rate at each break. The blue line uses only equipped and carried gear.
Inspect a break to compare both sets, use that schedule in Sim or track a set in Routes.
The search keeps talents, spell priority and recovery assumptions fixed. Stop cancels the search and discards partial results.

### Compare gear across recorded pulls

Select **Azeroth → Record fights** before combat. After combat, capture
the same gear and reload the interface or log out. Refresh the desktop.
Select **Sim → Spell comparison → Fight plan → Recorded pulls**.
Choose a sequence and click **Compare sets**. Each sequence needs at
least two consecutive single-target fights of 1–300 seconds each.
Multi-target fights, unsupported durations, gaps over five minutes and
inconsistent clocks split sequences. The most recent eligible group
appears first.

Gold shows combat and blue shows estimated rests. The meter records
finish times to whole seconds. The simulator subtracts the next fight
duration from the interval between finishes. It carries subsecond
rounding errors forward to avoid repeated extra recovery. Select
**Use a fixed rest** to test another pace.

By default, the recorder supplies timing only. Select **Use recorded ranks,
power and available mana** to compare immediately with the saved talent setup. Each pull
must have hit records and starting power for every supported spell school.
The simulator needs some supported spell damage across the sequence.
It ranks spell families by total recorded damage and suggests up to three.
Each family uses the rank with the most damage. You can edit this priority.
For an alternative based on observed order, select **Compare my opener**
under **Recorded fights**. See [cast order](forever-fight-meter.md#compare-an-opener).
The sequence import still uses damage totals.

Open **Starting power by school** to compare pulls. Each set adds its gear
changes to the power at the start of each pull. The lowest recorded power
is the base. Edits to the base affect every school and pull. Use **Use one
base power for all pulls** to drop the differences. A new sequence or a
different fight plan drops them too. The selected ranks and base stay
in the form.

Import clears named effects, manual extra power, target modifiers, timed
trinkets and talent trials. Recorded power can already include temporary
buffs. Check mana, regeneration, range, movement, crit and miss chance.
Each gear set uses the same sequence with one mana pool and continuous
cooldowns. The final pull supplies the main timeline
for movement and target phases. Compare each simulated pull with equipped
gear and open the cast logs to inspect mana and cooldown effects.

### Check the model across recorded fights

Open **Sim → Recorded fights → How close is the spell model?** to
[compare spell damage across fights](forever-fight-meter.md#check-spell-damage-across-fights).
Select a rank and inspect its earlier and later encounters. After at least
six comparable fights, **Compare sets** shows an extra comparison if
earlier observations reduced error for a selected spell. The extra
comparison leaves the gear plan unchanged.

### Compare outfit changes on past fights

After a spell gear search or Armoury swap comparison, **Would these swaps
help on past fights?** tests the leading alternatives against the equipped
set. Each test takes its spell order, cast gaps and available rates from
earlier fights. It uses the recorded duration, school power and saved talents.
Inspect any fight to see the original record. Counts of better or worse
fights describe simulations. Only the equipped character has measurements.

The panel weights the DPS change and absolute baseline error by combat
time. Baseline error is not an uncertainty interval for gear differences.
The comparison assumes zero baseline MP5 and ignores active trinkets,
movement and added buffs. It skips negative regeneration changes and
impossible power or mana totals. With known entry mana, keep the same
starting percentage after a capacity change. Without it, only unchanged
capacity and regeneration qualify, with the displayed fallback mana.

### Same landed spells

Import a single encounter or select **Recorded pulls** and compare sets.
**Same landed spells** isolates changes in damage per hit. It keeps exact
ranks, landed hits, periodic ticks and critical counts. It uses school
power at the start of each fight and divides damage by total combat time.
The blue bar shows modelled damage with equipped gear and saved talents.
The recorded total can differ because of resistance, overkill and effects
that changed during combat.

The full simulation selects the bag and target alternatives. Open
**Damage change** to inspect each spell. The calculation applies the
trial talents first, then the gear change in permanent spell power.
It excludes extra casts, mana constraints, manual effects and trinket
activations. A mana upgrade can win the full simulation and show no
change here. Damage from unsupported spell events or missing school power
appears separately. This comparison needs talent data and detailed hit
records for each fight.

### Compare gear

Open **Keep equipped or skip bag items** to narrow the search. Lock a
slot to keep its saved item or keep it empty. For a single-slot search,
select **Lock all slots**, then reopen that slot. These locks apply to
bag swaps, catalogue targets, tracked items, crafted gear and rewards.

**Skip copy** removes that bag position from every eligible slot. Other
copies stay available. A skipped bag item cannot return as a catalogue
or crafting target. A quest reward is a separate choice. The estimate
counts all combinations of active bag placements and equipped options
before conflicts and equal stats reduce the search. It excludes targets.

Select **Compare selection**. Results, talent searches and add-on plans
use the filtered sets. If a search exceeds 16,384 profiles, select
**Adjust gear filters** or **Run full gear search**. The controls retain
your choices across tabs.
Select **Clear locks and skips** to restore all slots and copies. Page
reload also clears these filters.

**One new item + bags** is the default. It tests each selected target
in its slot with all compatible swaps in other supported slots. Each
target keeps its own result, even if another item has identical stats.
Open the result to see the source, other swaps and DPS changes against
both equipped gear and the best eligible owned set. A positive change
against equipped can still lose to an item in the bags. Exact ties
favour owned gear. The estimates use one fixed spell priority, talent
selection and encounter. The results do not model set bonuses.
The quick comparison retains up to 16,384 distinct profiles per search.

### Full gear search

When a pool exceeds the quick comparison limit, **Run full gear search**
checks combinations in batches with the selected talents, spell priority
and encounter settings. The search keeps the equipped baseline, best bag
set, duration winners and top alternatives. For individual targets it
keeps each target’s best compatible set. The pair board shows the five
best distinct pairs. After the full comparison, select **Search gear and spells** to
try every supported priority across the same sets. Include one-point
talent changes to compare each build. Sim checks mana again for each
build. It reuses results for equivalent stats and active effects within
a limited cache. The bar tracks sets per build. Select a winning priority
to refresh the comparison and the bag plan.

The bar tracks the current stage. The count covers all stages so far.
Large inventories can take a long time. Keep the Sim tab open. **Stop
search**, a change to filters or a tab change discards unfinished results.
A new comparison starts from the beginning. No partial result becomes
a gear plan.

Select **Bags only** for upgrades you already own, or **Bags + potential gear**
for the combined search. The catalogue filters only affect potential gear.
The bag check uses the saved copy's stats and shows its bag and slot. Bank
items do not enter the search. Where a bag option matches a catalogue item
ID, the observed copy replaces the hypothetical version. Open **In your bags**
for exclusions. A missing capture, unsupported item or unknown catalogue ID
does not prove you have no upgrade.

**In your bags** counts placements. A ring or trinket can have two
placements because each slot has its own equipped baseline. Sim uses the
saved stats for each copy, including a zero change in one slot. It keeps
both activation orders for supported trinkets and excludes repeated
jewellery IDs and matching nonzero limit categories. A carried option
replaces catalogue targets with the same ID in both slots. A quest
choice can still be compared, but cannot share a set with that same ID.
Check binding and other restrictions in game. Jewellery plans need
add-on 0.73 or later.

If the best eligible bag set beats equipped gear, **Copy gear plan**
copies comparison codes for the owned swaps only. Paste them into the
box next to **Match plan** in the [addon](forever-auto-inventory.md#match-a-simulated-set).
The plan always uses the best owned set, even if a catalogue item wins
overall. If the save lacks item identities, use the manual checklist.
The codes do not validate your combat assumptions or talent selection.
Add-on 0.80 previews the next item after confirmation. Each swap still needs a separate click on **Equip item**.

Select **Search gear and spells** after **Compare sets** for a joint search.
It crosses every valid stat profile in the selected pool with every supported
order of one to three distinct learned spells, including lower ranks. This
includes bag combinations that lost for a target under the initial priority.
Buffs and encounter settings stay fixed. By default the search uses the
selected talent setup. **Stop search** discards partial results.

With **Saved build**, tick **Include one-point talent changes** to compare
the saved setup with each legal option from **One-point comparisons**.
The search tests every priority and gear profile again for each option.
It rebuilds the gear profiles if a transfer changes the mana bonus from
Intellect. The progress bar shows the current build and its trial count.
If a build exceeds the gear limit or changes paired-item coverage, the
search stops without a recommendation.

Blue shows the best DPS with saved talents. Gold shows the best DPS across
all tested builds. Both include optimised gear and spell ranks. Each card
shows its own talent choice. Select **Use build and priority** to repeat
the comparison with that choice. The gear trail records the talent setup
for its estimates. The search only scores supported passive effects. Check
what you lose in healing, defence or other abilities before a respec.

The first card shows the best priority for your equipped set. The next
comparison shows whether a bag swap improves on that. Potential gear must
beat the best owned result, each with its own priority. If no bag alternative
qualifies, the comparison uses equipped gear. Exact DPS ties favour fewer
targets, then fewer swaps. Slot, bag, position and item ID break remaining
gear ties. The saved build wins a tie with the same gear. **Use priority and compare sets** updates the main results and
gear plan for that priority. The plan always excludes hypothetical gear.

### Turn a simulated set into a gear trail

Select **Track this set in Routes** for the selected priority or **Track
optimised set in Routes** after the joint search. To plan a specific
alternative, expand its single-item comparison and choose **Track this
option in Routes**. This includes the compatible bag swaps for that item.
The trail starts from
equipped gear with the final spell priority. Its starting DPS can differ
from the best priority for equipped gear alone. The planner tests subsets
of the winning changes, one slot at a time. It maximises average DPS
during acquisition. For each step it credits the DPS of the previous set
for the time it takes to obtain the next item. Some steps can reduce DPS.

If the first steps use carried items, **From your bags now** shows the
highest DPS you can reach along those steps before the first new item.
**Copy gear plan** uses the exact slot order up to that improvement.
Review temporary losses before you equip anything. The code needs the
original saved outfit. A collection checkmark hides this action. After
real equipment changes, refresh the save and run the comparison again.

Carried pieces start at Instant. New items start at Normal.
Set **Effort** for each piece to compare relative acquisition times.
Instant costs no time, Quick costs one unit, Normal two, Long five and Very
long ten. These are manual estimates. The app does not measure travel time,
price or drop chance. **Equal effort** restores Normal for every piece,
including collected pieces. With equal times the order maximises the sum of
intermediate DPS values. When time scores tie, the planner favours
the path with the highest sum of intermediate DPS values.

**Hunt this set** prepares a separate trip for outstanding targets.
It skips bag swaps, quest choices, items marked collected and item IDs
found in saved personal stock. Check shared bank stock and exact variants.
The first mapped upgrade takes priority. A stop can cover later pieces too.
Choose **Prefer nearby sources** to favour the current map. Vendor and
stop filters apply only to this trip. The saved item hunt stays separate.

For dungeon and raid drops without a direct stop, the hunt checks the
catalogue zone ID and name against the pinned QuestieDB Forever entrance
table. The item ID, name and level must pass the Guide checks. **Copy
entrance** points to the outdoor approach. Check faction access, group
requirements and lockouts. A pin does not locate the boss inside.
The hunt groups drops at one entrance. **Avoid this stop** can reveal an
alternate entrance. **Vendors only** omits entrances. The add-on waits for
every listed item. Use **Next → Point** to move on after an incomplete run.

Use **Copy hunt route** for the mapped pieces. Paste into **Route book**
and choose **Load → Follow**. After you change effort or mark a piece
**Collected**, copy the revised route. **View step** shows the simulated
gain for the original order. Changing the travel order does not change
the simulated sequence.

**Crafted pieces** groups unmapped alternatives by profession. Copy a
list to keep the exact item and recipe IDs together. Catalogue entries
do not confirm recipe access. For learned recipes, use **Plan materials**.
Check **No selected stop** for other unresolved pieces.

**Materials for this set** combines one craft per selected piece. Exclude
pieces you intend to buy. The desk uses saved learned recipes first. For
other current-level caster gear it can read the local AtlasLoot Classic
Forever v1.3.5 profession table. The reader checks the file hash, recipe
ID, output and profession. A different or missing file disables this
reference. The desk never runs the Lua file or adds these recipes to
the character's learned list. Check recipe access and costs in game.

The list starts with direct ingredients such as bolts and cured hides.
**Fill route gaps** tries one recipe at a time for ingredients without
a stop. It keeps a change only if fewer items lack stops and no new
item lacks a stop. This does not compare costs or guarantee a drop.
**Make** expands a component by hand. Repeat for nested materials.
**Source directly** skips that craft. **Direct ingredients** resets all
component choices. Follow the preparation order before the gear crafts.
A reference recipe does not mean your character knows it. Check the
profession and skill with your crafter. The app does not buy or craft items.

Bag quantities apply once to the whole list. **Include character bank** adds a withdrawal list. **Copy missing
materials** includes unmapped items. **Copy supply route** only includes
selected stops. The add-on checks full quantities after withdrawals.
Changing the selected recipes or bank option resets supply checkmarks
and skipped stops. This estimate leaves the Craft list unchanged.

Each step shows the bag position or acquisition leads. **Copy pin** uses
the same cross-checked NPC waypoints as Gear. The item guide can list
additional possible sources even when the catalogue has none.

Select **Collected** in any order. The preview treats these items as equipped
and calculates the remaining steps from that set. It keeps the original
spell priority, talents and encounter. **Undo collection** removes one
piece from the preview. **Reset progress** clears all checkmarks but keeps
your effort estimates. Neither control changes your save or equips anything.
If the selected combination has invalid stats or no valid path to the target,
the desk hides estimates until you adjust the selection. A new trail with
no valid path leaves the previous trail intact. The trail survives tab
changes until you replace it, clear it or reload the desk.

The bulk craft button adds one craft for each outstanding target with a
single unambiguous learned recipe. It preserves existing quantities.
Choose among multiple recipes manually. Check material stock and cooldowns
in Craft. The quest turn-in list remains separate.

### Check combat variation

In **Sim**, choose a spell priority and fight plan. Select **Compare sets**,
then **Run 2,000 trials**. The panel compares equipped gear, the leading
bag alternative and the leading target alternative where available. Each
trial covers the whole plan. Separate fights reset mana. Consecutive pulls
carry mana, rest recovery and cooldowns across the sequence.

The blue band shows the 10th to 90th percentile of DPS on a common scale.
The gold line marks the median. Compare the trial mean with the expected
DPS. A wide band means the same gear can give different results across
fights. The band does not measure confidence in the ranking.

The desk compiles the selected cast schedule once per set. It rolls a miss
per cast and a separate critical chance per landed direct hit and tick.
A missed spell loses all its ticks. A later Fireball replaces a burn only
on a successful hit before the tick. Repeated fights use fresh rolls.
The fixed seed (334462) makes a comparison repeatable. Sets with matching
schedules share the same random sequence.

These trials hold base damage, movement, enemy phases and spell decisions
fixed. They do not model reactive casts, random damage within a spell's
base range, or extra procs. Expected damage still determines the gear
plan. **Stop trials** discards partial samples.

### Quick spell comparisons

The quick **Optimise your spell priority** section tests every ordered selection of one to
three different supported spells, including lower ranks. It runs separately
for equipped gear, the leading bag alternative and the leading set with
catalogue targets at the selected priority. It tests these alternatives
even when they tie or lose to your current gear. The individual swap list
shows the change for each eligible copy against your current equipment. Equal stat profiles share a search. Use the suggested priority to
repeat the gear comparison. Only the joint search crosses every valid
profile with every supported order.

The comparison keeps worn items as the baseline. The caster shortlist
covers independent armour, cloak and neck slots with known deltas. It
excludes unique or limited items and candidates with set or item effects.
The bag search also covers both rings and both trinkets. It checks
jewellery restrictions and supports the timed trinket effects above. It assumes 15 mana per intellect above 20 and
compares generic spell damage, mana and MP5. Check the initial totals.
Missing full mana defaults to an explicit 1,000. Other default inputs are
assumptions. A negative derived power or regeneration, or non-positive
mana pool, excludes that set. Equivalent totals share a representative.
Above 16,384 distinct totals, narrow the selection or use the full search. No automatic
equip, purchase or respec follows a result.

The model uses 21 spells from Druid, Mage, Priest, Shaman and Warlock.
It schedules casts in milliseconds, pays on completion, shares shock
cooldowns, and counts impacts and ticks through the end of the fight.
It uses mean values with a fixed hit probability and conditional direct
and periodic crit chance. Fireball refreshes on hit. Other periodic spells wait out the
duration even on a miss. The named effect controls use the saved aura list.
Aura IDs do not prove uptime. The simulator applies spell-specific
passive effects from 46 talents across five classes. **Spell values after
talents** shows mana, cast time, range, cooldown, duration and damage
modifiers. The priority menus show base mana. Enter your miss and crit
assumptions before modelled bonuses, including Nature's Reach and Arcane Instability. Ancestral Knowledge adjusts
intellect deltas only. The model omits other character sheet changes,
school-specific gear effects, pets, melee, resists and procs. Results are
partial estimates, not measured DPS or global BiS.

### Compare buffs and target effects

In **Sim**, open **Buffs and target**. The addon captures public helpful
spell IDs. The desk preselects a recognised ID when exactly one distinct ID
matches a group. It lists conflicts, unknown IDs and unsupported effects for
reference. It never infers an enemy debuff from a player aura. A missing
capture is distinct from an observed empty list. Use **Clear named effects**
or **Restore saved buffs** to rerun the comparison. Manual extra spell power
and vulnerability apply in both cases. Enter baseline values without the
selected effects to avoid counting them twice.

The 30 choices across eight groups are scenarios. They do not prove the
character can obtain or stack these effects. The model assumes sustained
coverage and no caster talent improvements. The default converts mana effects to MP5 and credits the bar every 100 ms,
as in WoWSims. To compare timing assumptions, select **Original spell
intervals**. Mana Spring then ticks every two seconds and Wisdom every
five, with continuous baseline MP5. The first tick arrives one period after pull.
A tick at cast completion precedes mana payment. The model counts only
the damage increase from Curse of the Elements. For Power Infusion, choose
the start of one 15-second window. The model checks direct hits at cast
completion and each periodic tick at its own time. The named effect comparison removes one effect at a
time on equipped gear, so the individual changes do not necessarily add
up to the total. A fixed spell priority can spend restored mana on a weaker
cast and reduce damage.

Rebuild the checksum-verified reference with
`python -m tools.build_spell_auras --source-zip local-data/forever/reference.zip --output clients/forever/spell-auras.json`.
The generator uses the same WoWSims Forever revision as the spell ranks.

### Plan up to five more points

In Sim, select **Saved build**, then **Compare sets**. Choose the number
of points and select **Find a talent path**. The search extends any
existing Character plan. It checks each distinct legal allocation up to
that depth or the 51-point cap. A prerequisite with no modelled effect
can still unlock a useful rank. Equal final scores favour fewer points,
then fewer omitted effects and higher intermediate scores.

Select **Add to Character and compare gear** to test that path with the
same fight settings. You can also allocate points by hand in Character
and select **Compare plan in Sim**. Undo or reset the path in Character.
These plans last only until page reload. Future levels indicate when
points become available. The model holds current gear, base stats and
learned spells fixed for the path search. It estimates supported passive
spell effects only. It does not spend points in the game.

### Test talent changes at the saved level

Open **One-point comparisons** after a run. The desktop uses an unspent
point if available. Otherwise it tests a transfer between talents with
the same total points. It checks row gates, prerequisites and maximum
ranks, and keeps Pyroblast and Insect Swarm unlocks. Only destinations
with supported passive spell modifiers enter this search. The displayed
delta uses your equipped gear and chosen priority. Select **Test with gear**
to rerun the full gear comparison for that allocation. Select **Saved
build** to restore the baseline. The trial never changes your character.

Do not treat the results as respec advice. A loss in an omitted talent
can affect melee damage, survival or healing. The comparison holds base
stats and the captured spellbook fixed. Activated cooldowns, general stat
changes and proc effects from partially supported talents are omitted.

Reproduce the 166 ranks from the same pinned, MIT-licensed
[WoWSims Forever source](https://github.com/wowsims/forever/tree/9dc32ac8ca0d8d1b76337861d38b93c0f884af11/sim)
as the talent data with
`python -m tools.build_level_spells --source-zip local-data/forever/reference.zip --check clients/forever/level-spells.json`.
The desktop checks the table digest and exact learned spell IDs.
Regenerate passive effects with
`python -m tools.build_spell_talents --source-zip local-data/forever/reference.zip --output clients/forever/spell-talents.json`.
The generator matches class masks and effect indices to the rank curves
in the same ZIP. The desktop checks the separate modifier digest.
The native level-60 simulator retains its existing separate checks.

## Compare measured fights

The [spell hit comparison](forever-fight-meter.md#compare-recorded-spell-hits)
uses observed hit and critical counts with the recorded spell power by
school. Select a compatible encounter to reuse its duration, ranks and
power in the gear simulator.

[Record fights](forever-fight-meter.md) to add a breakdown to **Sim**.
Measurements apply to the saved level. The estimates use up to 12 physical
alternatives with the same one-hand or two-hand category as the worn item,
selected before the result limit. Compare their base weapon damage per
second with the equipped value. Add the same initial attack power divided
by 14 to both rates. Multiply observed main-hand damage by the rate ratio,
hold all other damage constant, and divide the total change by the sum of
eligible fight durations. Fights need an observed main-hand attempt and
initial attack power. The series must contain some main-hand damage.

The separate repeatability check estimates main-hand DPS for each fight
after three earlier eligible fights with the same target count. It divides
prior main-hand damage by the sum of each prior rate times duration, then
multiplies that ratio by the new initial rate. The page shows the last
prediction, actual measurement and mean absolute error. The test checks
the worn weapon only. Different encounters, talent choices, enemy armour,
haste, misses and changing buffs can alter results. The estimate excludes
speed-dependent effects, stat changes and altered ability use. It does not
validate a replacement weapon or a full class model.

## Coverage ledger

The profile maps all 64 current observation sections to 17 areas. Coverage
means a recorded field, not full gameplay support. The existing
[interaction map](../clients/forever/INTERACTIONS.md) and [policy matrix](operation-policy.md)
retain the per-operation detail.

| Player goal | What works now | Outstanding work |
|---|---|---|
| Progression and build | XP, named talent paths, rank search, gear comparison | Role models, levelling rotations, encounter validation |
| Equipment and inventory | Local saved stock, slot alternatives, compatible target outfits, level previews | Joint set and proc effects, wider catalogue, training checks |
| Quests and travel | Objectives, item leads, chain references, ready hand-ins, mapped contacts, TomTom exports | Unlock validation, flight costs, travel graph, dungeon entrances |
| Professions and crafting | Skill ranks, recipe dependencies, shared shopping lists and source leads | Route by cost, skill gains and accessible recipes |
| Economy and mail | Saved vendor, wallet, auction and mail observations where available | Reliable market history, price age and purchase advice |
| Reputation and instances | Saved progress, lockout and source information | Unlock plans, groups and encounter-specific preparation |
| PvP and pets | Saved flags, queues, rank and pet observations | Role-aware practice plans and pet comparisons |
| Achievements and collections | Tracked player counts, in-game criterion names and available collection views | Missing collection targets by zone and shared routes |
| Controls | Explicit menu actions, passive counters, optional integrations | In-game usability and performance qualification on supported builds |

## Wave 2 companion features

- **World buffs & class Int/Mana talents (Sim):** eight Classic world buffs are available under **Buffs and target** in **Sim**. World buffs are never auto-selected from a save; enabling one displays a base-stat double-count warning. All six Classic class Intellect/Mana percentage talents (`Ancestral Knowledge`, `Arcane Mind`, `Mental Strength`, `Fel Vitality`, `Heart of the Wild`, `Divine Intellect`) scale mana consistently across gear comparisons, effect comparisons and consecutive pulls.
- **Auctionator v8 CBOR prices (Craft):** when a local `SavedVariables/Auctionator.lua` v8 database matches the character’s realm/faction (or regional ruleset on Forever), **Craft** offers an opt-in **Include Auctionator scans** toggle. Saved merchant quotes always take precedence over Auctionator scan values, which are labelled with quote age and realm key as offline reference estimates only.
- **Dungeon pre-run cues & Companion preferences:** **Quests → Dungeon and raid prep** includes concise, role-filtered (`All roles`, `Tank`, `Healer`, `Melee DPS`, `Caster DPS`) pre-run preparation cues across all 30 Classic/Forever instances (`clients/forever/instance-cues.json`). Live combat timers stay with your encounter add-on (DBM/BigWigs). **Companion preferences** (saved locally in the browser) lets you filter hint banners by activity (`All`, `Questing`, `Dungeons`, `Crafting`, `Atlas`), toggle individual hint categories, or override duplicate hints for detected sibling add-ons (`Questie`, `Baganator`, `Bagnon`, `Auctionator`, `Plater`).
- **Character status panels:** **Character** surfaces projected instance & world-boss lockouts (clearly marked projected, confirm live in game), visible reputation bars, privacy-stripped mailbox summary (funds & attachment slots/items without senders or subjects, never counted as available stock), gear durability & repair quote with temporary/permanent enchant advisories, and a read-only cross-alt & last-observed historical character bank summary kept strictly separate from current-save stock.

## Wave 3 companion features

- **Atomic world rebuild & reference health:** `python -m tools.forever_world rebuild` (or `build --force`) rebuilds `forever-world.jsonl` and its sibling `.meta.json` atomically under an exclusive directory lock after full JSONL and 4-kind validation, preserving the prior cache on failure. `clients/forever/world.lock.json` pins the optional QuestieDB `uiMapIdToAreaId.lua` and `dungeons.lua` digests, and Today / Routes show a path-free warning banner only when a pinned reference check fails.
- **Advisory flight-path suggestions:** when a quest itinerary or turn-in route crosses zones, **Today** and **Routes** suggest the nearest verified faction flight-master hubs (using Forever’s `FLIGHT_MASTER = 0x08` NPC flag and verified adjacent-zone fallbacks) with a manual TomTom pin for the departure flight master and a `Same continent` / `Cross-continent` indicator. Suggestions are advisory only; always confirm discovered flight points in game.
- **Tank & Healer goals, physical combat kernel & meter breakdown:** **Gear** now offers **Tank** (`Effective health`, `Armor mitigation / avoidance`, `TPS index`) and **Healer** (`Effective HPS index`, `Mana pool & MP5`, `Est. time to OOM`) goals alongside Balanced, Melee, Caster and Survival, each with an expandable **Model assumptions** disclosure. `tools/physical_kernel.py` provides a deterministic paired CRN physical combat model (`physical_combat_v2`) covering Warrior, Rogue, Hunter, Paladin, Enhancement Shaman and Feral Cat/Bear Druid gated by pinned `gear-rules.json`, and **Sim → Recorded fights** displays a physical white/ability/ranged breakdown when combat records contain physical swings.
- **Collections & PvP drawer (Character):** when captured in the save, **Character → Collections & PvP** displays owned mount counts/samples, filtered toy journal counts, PvP rank/progression, and passive battlefield queue slot states (no queue actions).

## Local operation and verification

The installed Windows task AzerothOperator-PlayerDesk runs the project
virtual environment's pythonw.exe with arguments
`-B -m tools.player_desk --sync` from the project root every two minutes,
as the signed-in user with limited privileges. It skips concurrent runs
and stops after one minute. Its output is
`local-data/player-desk/Azeroth.html`. The separate pre-existing
AzerothOperator-ExportSync task retains its configured upload destination.

Keep the tested decoder at
`local-data/runtime/<sha256>/azeroth-operator.exe` and set the private
config's reader to that absolute path. Use the digest in
`tools.refresh_owned.DECODER_SHA256`. Cargo can replace its own debug
executable during tests. For Windows fixture tests after a rebuild, point
`AZEROTH_TEST_BINARY` to the same dedicated executable.

The config, snapshot root, inventory database, database parent and report
folder need private ownership and permissions. Use the pinned decoder and a
single configured export. Unknown clients, missing core sections, newer
indexed data, equal-time conflicts or failed ACL checks stop publication.
No automatic build migration or history removal occurs. A missing world
cache or changed map disables the affected pins. A failed refresh leaves
the previous dashboard on disk. Always check its capture date.

Offline checks covered real stdio preparation, Lua event and button fixtures,
TomTom duplicate pin targeting, the native export reader, private index
replay, HTML escaping, file permissions, paired simulation, contact conflict
handling and source links. The independent installed check matched all four
files for Forever 0.58.0-dev. Archive SHA-256
`6b9fc66a8046f846279ab08c2b6abbe68962b18d2532066599f54d4f2bc19e32`.
The subsequent field guide checks exercised all eight views with networking disabled.
No live game qualification or universal coverage claim follows.

## Follow-up tickets

- [x] SIM-MANA-01 (polish) Distinguish saves from the same second. Forever `0.97.0-dev` binds the optional Rewards side store to a 124-bit content digest of the exact `AzerothOperatorExport` payload (`export`), and `tools.desk_crafts.split_store` / `tools.player_desk.publish` reject mismatched or unbound maximum mana readings so Sim never imports an earlier maximum from mixed same-second files.
