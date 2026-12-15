# Forever fight measurements

15 December 2026 · interface 16001 · 0.61.0-dev

## Play

Enable **Azeroth Operator** and **Azeroth Operator Meter** in the game.
Restart the client after the first installation so it discovers both folders.
Before a fight, click **Azeroth → Record fights** outside combat. This opts
in for the current session. Click **Stop fight recorder** to end observation.
The recorder never chooses a target or performs a combat action.

Finish a fight with the same equipment. Take a normal character capture with
the same gear. Reload the interface or log out to save. Refresh the private
player desk and select **Sim**. Select an encounter to compare main-hand,
off-hand, direct ability, periodic and ranged damage. Spell names are
catalogue labels where known. The game may restrict the necessary APIs.

The local store holds up to 20 fights in order. A new session or change of
gear, character, level or build starts another series on the first valid
fight. An interrupted or empty encounter leaves the previous record alone.
The sample time is separate from the character capture time.

## What gets measured

The observer reads the player's own
[combat events](https://warcraft.wiki.gg/wiki/API_COMBAT_LOG_EVENT_UNFILTERED)
between PLAYER_REGEN_DISABLED and PLAYER_REGEN_ENABLED. A hit before the
first event or after the last one is outside the sample. It discards interrupted observations,
changed equipment and unsupported data. Pet and party damage are excluded.
Raw damage includes overkill. Combat duration includes downtime. Off-hand
misses do not enter main-hand counts. Targets count distinct destinations
for eligible damage events and swing attempts. Critical chance, attack
power and main-hand interval are optional observations at combat entry.

The optional meter folder owns a separate SavedVariables string. Its
hexadecimal JSON contains the player's name and realm, build, class, race,
level and equipped item IDs, links and instance IDs to check identity.
It holds aggregate measures and numeric spell IDs. It never stores a raw
event stream, target identity, chat or other players' names. The ordinary
export sync only reads AzerothOperator.lua. The local meter reader accepts
a single bounded string assignment and never executes saved Lua. It checks
every equipped slot against the selected snapshot before returning results.
The desktop projection omits the identity fields. No fresh live claim
follows from a saved file. Treat both files as private.

## Limits and tests

The separate meter store uses a create-only installer. Run
`python -B -m deploy.install_meter --client "<Forever client>"` and append
`--verify` for a read-only check. An existing folder must match both source
files. The ordinary addon updater retains its four-file manifest.
The sample uses the current combat log layout as a hypothesis until a live
Forever encounter establishes event availability and measurements.

The isolated fixture checks restricted fields, actor filtering, registration
failure, interruption, event layout and caps. The full package fixture
clicks the menu, emits 21 fights, retains 20 and passes the associated
character export through the Rust decoder. The desktop reader then tests
the actual saved meter format. The fixtures are synthetic.
