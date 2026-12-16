# Forever add-on design review · 16 December 2026

[CurseForge, Forever filter 88568, total downloads](https://www.curseforge.com/wow/search?class=addons&gameVersionTypeId=88568&page=1&pageSize=50&sortBy=total+downloads)
ranks projects across their supported game versions. The figures below are
rounded project totals in millions. They cannot measure Forever-only use,
individual players or quality. The proposals are independent design choices.

| Rank | Project | Millions | What works | Original application to Azeroth Operator |
|---|---|---:|---|---|
| 1 | Deadly Boss Mods | 650.2 | A time-sensitive cue gives a player a specific action. | Before a dungeon, highlight the single mechanic most relevant to the chosen role. Leave live timers to the encounter add-on. |
| 2 | Details! Damage Meter | 382.4 | A summary leads to the events that explain it. | Open the recorded pull behind a surprising gear estimate. Show unsupported spells beside the difference. |
| 3 | Questie | 245.0 | A quest, a counter and a place belong together. | Keep the same stop numbers on the zone itinerary and in-game map. Hide unrelated objectives on request. |
| 4 | Auctionator | 228.5 | The cost is visible at the point of purchase. | Quote the whole basket after reserves and bundle sizes. Show missing prices and quote age before ranking by cost. |
| 5 | BigWigs | 212.6 | Small modules let people control alert volume. | Load hints for the selected activity. Keep sound optional and suppress advice another add-on already gives. |
| 6 | Bagnon | 178.4 | One view brings scattered storage together. | On an item card, separate what can be equipped now from what needs a bank trip. Show capture age by storage location. |
| 7 | RareScanner | 156.2 | Location and discovery cues make a detour actionable. | Suggest a tracked rare near an existing stop. Never label a catalogue location as a live spawn. |
| 8 | Pawn | 135.2 | Players can see a comparison without opening a planner. | Pair a compact gain with the exact baseline, fight length and worst result. Hide the gain if the model cannot score the effect. |
| 9 | LittleWigs | 134.9 | Dungeon-specific information stays scoped to the encounter. | Bundle entrance, prerequisite quests, return contacts and relevant loot into the chosen run. |
| 10 | Plater Nameplates | 106.1 | Consistent visual emphasis helps players prioritise. | Use a number, colour and short verb for the current stop. Keep the same identity on the map and in the book. |

## OpenMap as a separate map reference

[Architecture](https://github.com/openmap-world/openmap/blob/main/ARCHITECTURE.md)
and [public API](https://github.com/openmap-world/openmap/blob/main/docs/api.md).
OpenMap places zone art in a common world coordinate space. The renderer
changes detail with zoom. It separates sea, world and continent artwork,
coastal transitions, zone bases, exploration overlays, interior detail,
terrain tiles, cave and pre-instance maps, and icons. Dungeon floors,
battlegrounds and controller views need their own treatment.

Our integration keeps each stop in its original UI map and normalised
coordinates. The client owns the official artwork, exploration state,
floors and zoom. HereBeDragons supplies numbered pins. OpenMap can project
the selected stop onto its stitched view when its public API is present.
No downloaded tiles, masks, copied layouts or replacement map database.
Test world, continent, zone, city, cave, dungeon floor and battleground
views separately in game. A successful zone test cannot establish coverage
of the other layers.
