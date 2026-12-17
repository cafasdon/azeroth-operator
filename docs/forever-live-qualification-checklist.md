# Forever 16001 Live Qualification Checklist (15 Minutes)

Target build: **AzerothOperator `0.98.3-dev`** (interface `16001`), with side stores **AzerothOperatorMeter** (`0.61.0-dev`) and **AzerothOperatorRewards** (`0.69.0-dev`).
Run this checklist in a normal interactive Forever session. Do not use any automated input or scripted client calls.

## 1. Install and Clean Login (2 min)

- [ ] Run `.venv/Scripts/python.exe -B -m tools.verify_installed_addon --client "<Forever client>" --manifest "<manifest.json>"` and confirm `4/4` files match the release manifest.
- [ ] Run `.venv/Scripts/python.exe -B -m deploy.install_meter --client "<Forever client>" --verify` and `.venv/Scripts/python.exe -B -m deploy.install_meter --client "<Forever client>" --rewards --verify` and confirm both side stores match.
- [ ] Log in on a Forever character with `AzerothOperator`, `AzerothOperatorMeter`, `AzerothOperatorRewards`, `TomTom`, `Questie`, and `Baganator` (if used) enabled.
- [ ] Confirm **zero Lua errors** on login and that the circular **Azeroth** orb medallion appears below the minimap, opens the native Blizzard portrait frame cleanly, and closes with **Escape** or the top-right **X**.

## 2. Capture, Bank and Side Stores (3 min)

- [ ] Click **Azeroth → Start bags + fights** outside combat. Confirm the status strip moves from **Pending** to **On** with zero Lua errors.
- [ ] Open your **Character Bank** (with Baganator or default UI). Wait until **Pending** clears and confirm **Banks** reads **Character** (or **Both**).
- [ ] Close the bank and loot or move one bag item; confirm the next refresh completes cleanly and does not silently drop bank visibility on a failed bank read.
- [ ] Select a quest with item choices in the quest log, hover over the choices, and click **Quest rewards** + **Scan bags** in the Azeroth panel. Confirm empty bag/equipment slots trigger **zero Lua errors** (`GetItemGUID` / `IsBound` safe).

## 3. Live Combat Meter and Spell Backtest (4 min)

- [ ] Pull and kill **4 single-target mobs** (at least 1–300 s each, same gear and talents) while **Record fights** is active. Include at least one pull starting below full mana and one pull near an environmental source (fire/water/etc.) if convenient.
- [ ] Confirm **zero Lua errors** during `COMBAT_LOG_EVENT_UNFILTERED`, and that the meter count increments after each fight ends (`PLAYER_REGEN_ENABLED`).
- [ ] Verify **Route Follow** pauses during combat and resumes safely after combat.

## 4. Route Book, Map Pins and TomTom Follow (3 min)

- [ ] From the desktop **Player Desk**, copy an ordered multi-stop route (**Copy ordered route** or **Copy quest route**).
- [ ] Open **Azeroth → Route book**, paste the code, click **Load**, then click **Map** and confirm Blizzard's World Map opens with numbered pins (via HereBeDragons / TomTom).
- [ ] Click **Follow**, walk/ride to stop 1 (within 8 yd on foot / 10 yd mounted), and confirm TomTom automatically advances to stop 2 with the Route book closed.
- [ ] Trigger **Quest help** or **Next turn-in** once and confirm Follow pauses cleanly without error.

## 5. Persist, Rebuild Player Desk and Verify Desktop (3 min)

- [ ] Run `/reload` (or log out normally) so WoW flushes `AzerothOperator.lua`, `AzerothOperatorMeter.lua`, and `AzerothOperatorRewards.lua` to `WTF/Account/.../SavedVariables/`.
- [ ] Rebuild Player Desk locally: `.venv/Scripts/python.exe -B -m tools.player_desk` (confirm exit code 0 and `local-data/player-desk/status.json` updates).
- [ ] Open `local-data/player-desk/Azeroth.html` in a browser and confirm:
  - Zero CSP or JavaScript console errors.
  - **Sim → Recorded fights** shows the 4 new fights with `ranks_match` active, starting mana recorded, and **Can Sim predict the next fight?** populated.
  - **Sim → Gear evidence** cross-checks top swaps against the recorded fights.
  - **Bag / Bank** badges show current capture age and distinguish `Equip now` vs `Needs bank trip`.
  - **Rewards side store** `payloadMark` matches the main export without mixed-save warnings.

## Evidence Record

When complete, record date, character level/class, exact client build (`16001.xxxxx`), observed Lua error count, and any discrepancies in a dated note under `docs/` before promoting any operation row in [operation-policy.md](operation-policy.md).
