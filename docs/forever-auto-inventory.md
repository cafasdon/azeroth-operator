# Inventory refresh in the Forever addon

17 December 2026 · 0.98.3-dev · interface 16001

With **Azeroth Operator Rewards** enabled, the add-on reads the game's
completed quest IDs outside combat. It saves positive flags alongside the
character and capture time in the local Rewards file. The main export stays
unchanged. Inventory refresh also listens for quest turn-ins. A turn-in can
replace a previous bank capture even when bags stay the same. Open the bank
again to refresh its contents.

The optional history is omitted for unavailable, restricted or malformed
data, over 16,000 IDs or insufficient space in the 160,000-byte side store.
Reload the interface or log out to write a new save. A missing flag does
not establish that a quest is available.

**Try next spot** appears in **Route book** while Follow has another
location for the same identifiable quest objective. Click it outside combat
to send that location to TomTom and keep Follow active. A complete counter
skips its unused locations. The add-on checks the quest before it sends a
new objective pin in Follow mode. A failed, absent or unreadable quest
pauses the route. Existing pins stay on the map. Point remains manual.

**Talent path**. Plan points in Character or preview a path from Sim in Character.
Use **Copy talent path**, then paste into **Azeroth → Route book** and click **Load**.
This replaces the loaded route. **Watch** shows the next talent and rank below the launcher.
Spend the point yourself in Talents. **Check** refreshes the advice if the client does not report the change.
The guide compares all purchased ranks and pauses on pending changes, a different allocation or unavailable data.
After a respec, capture the new build and make a new plan. Reload or logout clears the guide.

**Shop list** appears in place of Point when you load a bag checklist.
Withdraw bank supplies first. Open the merchant goods tab and hover over Shop list.
Each line gives the shortfall, units to buy, cost and merchant slots. A slot with 2 x 5 means two bundles of five.
The subtotal covers only the priced items. Check the number of priced items before you buy.
The add-on compares unlimited coin offers for shortfalls up to 1,000 units per item.
It minimises cost, then surplus. It excludes limited stock and extra currencies.
Click for the next page or a fresh quote. Check the merchant before purchase. No button buys anything.

**Watch a shopping list**. Copy the bag checklist from a desktop supply plan.
In **Azeroth → Route book**, paste the code and select **Load**, then **Watch**.
This replaces any loaded route. The checklist never sends a waypoint.
Close the book to see the number of covered items and the first shortage under the Azeroth button.
Open the book for quantities and **More items**. Recheck after combat or a bag move.
Pause before crafting. Watch counts carried stacks, so spent materials appear as shortages again.
Clear the list or reload to stop and forget it.

Open a local recipe and hover over **Recipe help** beside **Quest rewards**.
Click to cycle through 1, 5, 10 and 20 crafts. The tooltip shows up to eight fixed ingredients, largest shortage first.
The counts use carried stacks only. Charges, cooldowns, missing tools and stations can still limit production.
No click crafts an item. Use **Capture now** with the recipe open and reload or log out to pass the recipe to Craft.

With the Rewards add-on active, a refresh can save maximum mana even if current mana changes.
The add-on checks for mana as the primary resource and reads the public maximum twice outside combat.
Both readings must match. The next refresh discards the old reading if the check fails.
From 0.97.0-dev, the Rewards side store also records a 124-bit content mark of the matching character export so desktop Sim rejects mixed saves from the same second.
The Quest rewards button skips failed quests and points you back to the quest log.

After the updated addon loads, click the circular **Azeroth** orb medallion below the minimap outside combat (a small coloured dot shows when refresh or fight recording is active). Drag the orb or window title bar to move it, press **Escape** or click the corner **X** to close, and hover for help. Both the main companion window and **Route book** use native Blizzard portrait frames with recessed section panels. No typed commands are necessary.

Choose **Start bags + fights** to start inventory refresh and the optional
[fight recorder](forever-fight-meter.md) together. This needs **Azeroth
Operator Meter**. The button changes to **Stop bags + fights** when both
are on. The individual controls still work. If one is already on, the
combined button offers to add the other. It keeps the existing session.
If one cannot start, check the feedback above the buttons. A failed
start leaves a previously active feature on.

**Remember** saves the active features for this character only. Start one
or both, then click **Remember** beside **Close**. The label shows **Auto: Bags**,
**Auto: Fights** or **Auto: Both**. Click it again to forget the choice
without stopping this session. To change your selection, forget it, adjust
the active features and click **Remember** again. Stopping one feature
also removes it from auto-start. Manual captures remove inventory refresh.

Auto-start is off by default. The game saves the selection on logout or reload.
The add-on waits five seconds after world entry, and waits for combat to end.
If one feature cannot start, the other can still run. Check the menu and retry
the failed feature manually. Your saved choice remains for the next session.
An inventory start replaces the previous export without wallet information.
The first valid fight replaces the earlier session. The only new
[per-character setting](https://warcraft.wiki.gg/wiki/Saved_Variables)
is the mode. The character export and fight history retain their existing locations.

With **AzerothOperatorRewards** enabled, select **Start inventory refresh**
and leave the merchant goods tab open for at least half a second outside
combat. **Shops** counts up to four recent stock observations. Consecutive
identical lists share one entry. When available, each visit includes
your map position for a return pin in Craft. This marks where you stood,
not a confirmed merchant location. Shop updates preserve the inventory export.
Reload the interface or log out to write the observations to disk.

**Start inventory refresh** requests a full snapshot without the wallet now and
after changes to carried bags or equipped gear for this session. Opening a
bank also requests a capture. Keep it open until **Pending** clears. Each
success replaces the single export in memory. There is no inventory history
inside the addon. Save a special snapshot before starting another capture.

The strip below the title shows the last capture time and refresh state.
Grey means **Off**, green means **On**, gold means **Pending** and red
means **Incomplete**. The state name stays visible in each colour.
**Stop inventory refresh** keeps the last capture. **Capture now** and
**Include wallet** stop refresh and take a single snapshot. Refresh remains
off even if a manual capture fails.

**Banks** describes the last successful capture this session. **Both**,
**Character** and **Account** indicate which bank sections the client
supplied. **None** means no bank section. A bank may be empty (including zero
available tabs). From 0.98.0-dev the collector checks `C_Bank.CanViewBank`
directly instead of `BankFrame:IsShown()`, so replacement bag add-ons such as
Baganator do not block bank captures. The client must expose the tabs, slot
counts must reconcile and no observed bank item can be locked. Each bank is
independent. A partial capture preserves an earlier complete bank export when
the new capture lost readable bank sections, and otherwise includes only
readable sections.

If a bank visit alone yields no readable tabs, the previous capture stays
intact. Reopen the bank or select **Capture now** if the status says
**Incomplete**. A later automatic capture without bank tabs preserves the
last bank export if its bags, equipment and bag capacity sections are
identical. A change to those sections can replace the export without
bank data. The addon never combines older bank data with a newer snapshot.
Use **Stop inventory refresh** after a successful bank capture to keep it
until a normal reload or logout.

**Quest help** works outside combat. Select a quest in the game log and hover over the button.
The tooltip shows up to six unfinished objectives, remaining counts where available, the time left at that check and any required money.
For a failed quest, check with the quest giver before you abandon it. The button never abandons or turns in a quest.

Click **Quest help** to send the displayed game waypoint to TomTom. This may be an intermediate stop.
If the quest, readiness or coordinates change, hover again. If the client has no waypoint, use the desktop Quest help for sources and contacts.
The button reads objective text for the tooltip only. It does not put the text in the export.

**Next turn-in** asks TomTom to mark a ready quest when the required
quest and location data are available. **TomTom Paste** opens the optional
TomTom window without entering or executing any text. These buttons
never move your character or turn in a quest.

The direct button uses the current log, QuestieDB, Questie's ZoneDB and
TomTom. It accepts one finisher with one unambiguous spawn, requires a
round-trip map match and checks readiness again before it adds a temporary
pin. The closest point on the current map takes priority when the player
position is available. Other ties use quest ID. Click again after turn-in.
**Next turn-in** works independently of desktop routes.

Version 0.77 adds **Copy hunt route** and **Copy supply route**. In
**Route book**, paste the code and click **Load → Follow**. The add-on
checks the items at the current stop after bag changes. Hunts include
equipment and also respond to equipment changes. Supplies use bag totals
after you withdraw any planned bank items. Checks resume after combat.
**More items** cycles through long lists. **Pause** stops automatic
directions. No separate inventory export is necessary for these checks.

Version 0.76 adds **Copy quest route** on the desktop. Paste the code
in **Route book** and click **Load → Follow**. The launcher shows route
progress. After every linked hand-in or completion of all matched
objective counters, the add-on requests the next TomTom direction.
It can do this with the book closed. **Pause**, **Back** or **Next**
stops automatic updates. Load before you hand in quests. Reload or logout
clears the route. See [quest routes](player-desk.md#follow-stops-in-order).

**Follow on arrival**. For an ordered route, press **Follow** to send the
first selected stop to TomTom. Every 0.3 seconds outside combat, the add-on
checks your position with HereBeDragons. On the same map, within eight yards
(ten yards when mounted), it requests the next arrow. It waits for at least two
yards of movement between nearby stops on the same map (and avoids double-advancing
clustered nodes while mounted). It cannot check floors that share a map ID,
terrain, loot or whether you finished an objective. Missing positions and other
maps do not advance the route. Use **Pause** or **Next** for a missed location.
The companion pauses route directions when you select Quest help, Next turn-in
or open TomTom Paste. Pause first if you want directions from another add-on.

**Route book** also accepts the desktop **Copy ordered route** code. Paste
and click **Load** to preview up to 64 stops. Outside combat, choose
**Back** or **Next** and click **Point** for the selected TomTom pin.
Check the map, coordinates and arrow. TomTom can keep a corpse arrow
active or hide arrows. The add-on checks the format and ranges
only. It does not check that a quest is still active or a vendor is
present. **Clear** forgets the route and leaves existing pins alone.
The route stays in memory only until reload or logout. The existing export sync
can upload the same saved observations to its configured destination.

Reload or log out normally to let WoW save the result to disk. The mode
starts off again on every load. A desktop importer cannot see an unsaved
change. The addon never calls reload, logout, movement or gameplay functions.

## Behaviour

Only the Forever adapter registers the menu. Existing `/aoinventory` and
`/aoexport` aliases remain available. The addon listens for
[`BANKFRAME_OPENED`](https://warcraft.wiki.gg/wiki/Event%3ABANKFRAME_OPENED),
`BAG_UPDATE_DELAYED` and `PLAYER_EQUIPMENT_CHANGED` after opt-in. One
five-second timer covers a burst. Combat defers pending work to
`PLAYER_REGEN_ENABLED`. At `PLAYER_LOGOUT` a pending batch gets one last
attempt if out of combat. The last complete export remains if reads fail.
No timer runs on idle, and no failed batch retries without a new event.

Before publication, check character identity, the previous export, the
interface, bag counts, stable item identities and links, stack counts,
locked bag items and equipped identities. Missing optional fields such as
uncached item stats remain unknown. This is an observation of available
client data, not proof of server state. No additional SavedVariables keys
or commands from the desktop are accepted.

## Achievement guide

Track a goal in the game, then click **Azeroth → Achievement guide**.
The tooltip shows the current description and up to five outstanding
criteria. Click again to move to the next page or the next tracked goal.
Hover to refresh the current view. Missing counts stay unknown. This
feature only reads the tracker outside combat. It never tracks, removes
or completes goals. The saved player tracker excludes guild achievements.
With Rewards enabled, a capture outside combat can also save up to 128
unfinished criterion names, IDs and target references for the desktop Guide.
The add-on omits contributor names and drops the labels if the store exceeds its limit.

## Gear review

Select a quest in the game log and click **Quest rewards** outside combat.
Click again to cycle through the item choices. The panel shows the
highest scored change first and preserves the original choice number.
It uses the selected gear goal and cached base item stats. Check the
actual tooltip for variants, usability, effects and restrictions. Points
are a weighted estimate. A positive change does not predict a DPS gain.
If the game marks a choice as unusable, the panel shows **Cannot use this reward**.
The add-on skips its score and leaves it out of desktop comparisons.
A missing usability flag still needs a tooltip check.
The comparison skips hand slots and withholds a score for missing data.
If the same item ID already occupies a compatible slot, the panel shows
**Already equipped**. It does not score a second copy against an empty slot.
If the cache is cold, inspect the item tooltip and try again. Fixed rewards
and currency choices stay outside this review. The button clears any
unapplied bag selection and never claims a reward or equips an item.

For a desktop spell comparison, enable **Azeroth Operator Rewards** as
well. Restart the client after its first installation. Select the quest
and inspect each choice so the game can cache the items. Click **Capture
now** while that quest is selected, then reload the interface or log out.
The optional store holds only the latest capture. A subsequent capture
without choices clears it. The separate store leaves the standard export
format unchanged. Use **Quests → Possible rewards** in the desktop app.
Sim checks known class, faction and profession restrictions. It limits
armour to the highest type supported by both the class and observed gear.
A missing catalogue entry leaves those checks unavailable. Check the
tooltip before you choose.

Select **Balanced**, **Melee**, **Caster** or **Survival** with the goal
button. **Scan bags** ranks single changes with the corresponding player
desk weights on the current character. **Next option** shows another
alternative. A higher score means more weighted stats. The scan excludes
bank items, set bonuses, procs and complex hand changes. It cannot confirm
training, proficiency, every unique restriction or real combat performance.
A missing level or stat observation can exclude an item.

Check the displayed slot, item and bag position. **Equip item** requests
one swap on that click. It needs a bound item, a unique carried and worn
item ID across the scan, observed instance IDs and the same player, build,
level and items at review and apply. Closing the panel clears the selection.
The Forever live adapter uses the native
[EquipItemByName](https://warcraft.wiki.gg/wiki/API%3AC_Item.EquipItemByName)
with an explicit slot. The game can refuse the swap.

**Scan bags** checks an unresolved request without another equip call.
Confirmation needs the exact source instance in the target slot and the
old item in the original bag position, or an empty source for an empty
target. A different return position stays unconfirmed. Inspect the paper
doll and bags before any further change. The local operation number and
last outcome last only for this session. There is no automatic retry,
rollback, desktop command channel or persistent action queue.

The [interactive mock](../clients/forever/companion-concept.html) uses
sample items. Its two panels share demo state only. In play the desk reads
a saved export, while the addon checks the current bags directly.

<a id="match-a-simulated-set"></a>

### Match a gear plan

1. In **Gear**, select a bag plan for your goal, or compare sets in **Sim**. Select **Copy gear plan**.
2. Open **Azeroth** outside combat. Paste the text into the box beside **Match plan**.
3. Select **Match plan**. Compare the item, bag position and destination with the desktop list.
4. Select **Equip item** once. Wait for the add-on to confirm the change.
5. Review the next item and destination before each click. If a match fails, refresh the save and recalculate.

From 0.91.0-dev, **Match plan** checks every remaining step before it enables
**Equip item**. Hover over **Match plan** after a successful check to see the
order, bag positions and destinations. The counter includes the next swap.
The add-on projects the equipment after each swap and checks the remaining
items again on every click. A mismatch or unconfirmed binding at a later
step stops the current request. Step numbers start at the first remaining item.
This cannot predict every game restriction or undo a completed swap.

Version 0.80.0-dev checks a pending plan swap every half second for up to three seconds.
It never repeats the equip request. After confirmation, the menu waits half a second and checks the next item.
Combat, a hidden panel or an edit can interrupt the checks. Use **Match plan** outside combat to resume.
If the result remains uncertain, compare bags and equipment manually. Earlier versions need **Match plan** after every swap.

Version 0.73.0-dev adds ring and trinket matching in either slot. A Gear
plan can now include 14 items. The desktop assigns each identified copy
once and the add-on checks the exact slot. After any manual change to a
paired slot, refresh the save and compare again. Check unique-equipped
restrictions and on-use effects in the game.

The code is a list of up to 14 local comparison checksums. Each step
expects the previous steps to have succeeded in order. It covers name,
realm, build, level, the worn instances and links, and the next source
location and instance. It does not check talent changes or prove origin.
Only paste your own plan. The addon compares codes against items from its
own scan and retains all native checks. It accepts no supplied action,
slot or item ID. Matching never equips. A simulation can favour a swap
with lower stat points. The ordinary goal button still uses stat points.

## Offline verification

`tests.test_forever_auto_inventory` loads the staged files, emits synthetic
events, then decodes the final SavedVariables file with the Rust reader.
It covers burst coalescing, combat, locked items, missing links, capacity
disagreement, a character change, manual wallet capture, cancellation,
logout, mouse controls, tooltip text and the optional TomTom handlers.
The staged Lua 5.1 package fixture and MCP import/readback also
passed. The first verifier executable was stale and failed the same
profession assertion on the unchanged pilot. Rebuilding the verifier from
the checkout resolved it. These checks do not establish live event delivery,
frame cost, persistence timing or in-game compatibility.
