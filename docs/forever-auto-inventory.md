# Inventory refresh in the Forever addon

15 December 2026 · 0.58.0-dev · interface 16001

After the updated addon loads, click **Azeroth** below the minimap outside
combat. Drag the button or panel to move it. Hover for help. No typed
commands are necessary.

**Start inventory refresh** requests a full snapshot without the wallet now and
after changes to carried bags or equipped gear for this session. The ordinary
export can include other available observations such as an open bank. Each
success replaces the single export in memory. There is no inventory history
inside the addon. Save a special snapshot before starting another capture.

The menu shows the last capture time and pending or incomplete status.
**Stop inventory refresh** keeps the last capture. **Capture now** and
**Include wallet** stop refresh and take a single snapshot. Refresh remains
off even if a manual capture fails.

**Next turn-in** asks TomTom to mark a ready quest when the required
quest and location data are available. **TomTom Paste** opens the optional
TomTom window without entering or executing any text. These buttons
never move your character or turn in a quest.

The direct button uses the current log, QuestieDB, Questie's ZoneDB and
TomTom. It accepts one finisher with one unambiguous spawn, requires a
round-trip map match and checks readiness again before it adds a temporary
pin. The closest point on the current map takes priority when the player
position is available. Other ties use quest ID. Click again after turn-in.
No external route is loaded into the game. The separate desktop planner
can group multiple contacts for manual paste. The existing export sync
can upload the same saved observations to its configured destination.

Reload or log out normally to let WoW save the result to disk. The mode
starts off again on every load. A desktop importer cannot see an unsaved
change. The addon never calls reload, logout, movement or gameplay functions.

## Behaviour

Only the Forever adapter registers the menu. Existing `/aoinventory` and
`/aoexport` aliases remain available. The addon listens for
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
