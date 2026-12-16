# Forever fight measurements

16 December 2026 · interface 16001 · 0.98.0-dev (meter store 0.61.0-dev)

## Play

Enable **Azeroth Operator** and **Azeroth Operator Meter** in the game.
Restart the client after the first installation so it discovers both folders.
Before a fight, click **Azeroth → Start bags + fights** outside combat
for a capture without wallet, inventory refresh and fight records.
Use **Stop bags + fights** to stop both. Wait for pending captures first.
The first valid fight replaces records from your previous session.

For the recorder alone, click **Azeroth → Record fights** outside combat. This opts
in for the current session. Click **Remember** to resume the active features
for this character after login or reload. **Stop fight recorder** ends
observation and removes fights from auto-start. Click **Auto** to forget all
saved choices without stopping this session.
The recorder never chooses a target or performs a combat action.

Finish a fight with the same equipment. If refresh is off, take a character capture with the same gear. Reload the interface or log out to save. Refresh the private
player desk and select **Sim**. Select an encounter to compare main-hand,
off-hand, direct ability, periodic and ranged damage. Spell names are
catalogue labels where known. The game may restrict the necessary APIs.

The local store holds up to 20 fights in order. The recorder removes
the oldest fights first if their combined JSON exceeds 64 KiB. A new session or change of
gear, character, level or build starts another series on the first valid
fight. An interrupted or empty encounter leaves the previous record alone.
The sample time is separate from the character capture time.

## Spell accuracy

The recorder keeps counts by spell ID and failure reason from the player's
[SPELL_MISSED events](https://warcraft.wiki.gg/wiki/COMBAT_LOG_EVENT).
It compares purchased ranks before and after combat. It reads the talent tree
when you start the recorder, after each fight and on talent updates outside combat.
A talent update during combat invalidates that fight for accuracy estimates.
Changes, pending points and unavailable ranks leave the ordinary damage report intact.

Open **Sim → Spell accuracy** to test recorded rates. The default stays manual.
Only single-target fights with a full rank match to the saved character qualify.
For each supported direct spell rank, the sample is the number of landed direct hits,
MISS events and RESIST events. The last two counts form the numerator. Absorbs,
immunity, other failures and periodic ticks stay outside the calculation.
This estimates a failure rate for the recorded opponents. It cannot isolate enemy
resistance, buffs or spell hit rating. Different effects can share a spell ID.

**Critical hits** uses separate counts for each spell rank and damage type.
Only landed events enter the denominator. Direct hits and periodic ticks each need
20 events from eligible fights. The simulator subtracts the saved crit talent bonus,
adds the trial bonus and any selected Moonkin Aura, then limits the result to 0–100%.
This estimates rates for the saved equipment. Gear changes do not project a new crit rating.
A small sample, several ticks from a single cast or buffs can distort the estimate.

## What gets measured

The observer reads the player's own
[combat events](https://warcraft.wiki.gg/wiki/API_COMBAT_LOG_EVENT_UNFILTERED)
between PLAYER_REGEN_DISABLED and PLAYER_REGEN_ENABLED. A hit before the
first event or after the last one is outside the sample. It discards interrupted observations,
changed equipment and unsupported data. Environmental events without a source
GUID and restricted/secret values on unrelated combat-log arguments are ignored
safely without corrupting or discarding valid player events. Pet and party damage are excluded.
Raw damage includes overkill. Combat duration includes downtime. Off-hand
misses do not enter main-hand counts. Targets count distinct destinations
for eligible damage events, spell failures and swing attempts. Critical chance, attack
power and main-hand interval are optional observations at combat entry. Desktop
timestamp validation allows up to 300 seconds of forward server-clock skew.

The optional meter folder owns a separate SavedVariables string. Its
hexadecimal JSON contains the player's name and realm, build, class, race,
level and equipped item IDs, links and instance IDs to check identity.
It holds aggregate measures, spell IDs and relative cast times. It never stores a raw
event stream, target identity, chat or other players' names. The ordinary
export sync only reads AzerothOperator.lua. The local meter reader accepts
a single bounded string assignment and never executes saved Lua. It checks
every equipped slot against the selected snapshot before returning results.
The desktop projection omits the identity fields. No fresh live claim
follows from a saved file. Treat both files as private.

## Compare an opener

The recorder keeps the first 64 player SPELL_CAST_SUCCESS events per
fight in delivery order. It saves only the spell ID and elapsed milliseconds
for each success. It counts damage and targets separately. If a cast field
is unavailable, the recorder can omit the sequence and keep the damage.
Earlier recordings still work. The optional meter store needs no update.

Open **Sim → Recorded fights → Cast order**. A success can miss, trigger
another spell or occur before a projectile lands. The sequence excludes
events before combat entry. It cannot prove which buttons you pressed.

Select **Compare my opener** for a single-target fight of 1–300 seconds
with a supported rank and complete school power. The first three distinct
supported spells supply the priority, each at its first observed rank.
The simulation repeats that priority. **Opening casts** compares the first
eight supported successes with the equipped simulation by position and
exact ID. An extra success can shift all subsequent matches. Times compare
event receipt with simulated cast completion, relative to each pull.
Recorded pull plans show the same comparison under each eligible fight.

## Compare recorded spell hits

Version 0.62 adds direct and periodic damage totals per spell, with event
counts and separate critical counts. The meter also tries to read
[bonus spell damage](https://warcraft.wiki.gg/wiki/API_GetSpellBonusDamage)
by school at pull. The game can withhold any of these values. Missing
power is different from zero power. Older recordings retain their original
summaries. The optional storage addon needs no update.

Open **Sim → Recorded fights** and select an encounter. The desktop matches
the exact spell ID to a supported learned rank. It calculates the expected
damage of the observed landed events with their actual critical counts.
It uses the saved talent modifiers, rank averages and recorded power for
that school. It excludes spells without an exact match, missing schools and
unsupported event types. The comparison does not estimate misses, cast
order, mitigation or buff uptime. It keeps simulated trial gear and manual
buffs out of the recorded damage check.

**Use fight length, ranks, power and available mana** starts a scenario with the
recorded duration and up to three different spells in descending order of
observed damage across ranks. Each spell uses its highest-damage rank.
It needs one target, a duration of 1 to 300 seconds
and power for every supported school in the saved spellbook. The baseline is
the lowest of these power values. Gear changes apply to all schools on top of
their recorded differences. **Drop school differences** keeps that baseline
and returns to one power value. The import selects saved talents and clears
additional buffs and vulnerability. The import sets maximum and initial mana from the reading or starts full with the saved maximum or 1,000 if unknown. Distance, hit, crit, MP5 and gear
filters remain scenario inputs. Power at pull can already include buffs.

## Test spell DPS on later fights

In **Sim → Recorded fights**, open **Can Sim predict the next fight?**.
Record at least four single-target fights of 1–300 seconds with the same
gear and confirmed talent ranks. Each needs hit records, initial power
for all supported schools and a supported hit, cast or failure. A pull
with only failed spells counts as zero DPS. Melee-only pulls do not count.

The desk processes fights from oldest to newest. After three eligible
fights and some supported damage, it simulates each subsequent fight
with that fight's duration and school power. Only earlier fights determine
the priority, the median cast gap and eligible miss and critical rates.
The three highest-damage families supply one rank each, chosen by total
damage. Sim uses a zero gap until three valid gaps exist. The usual
20-event thresholds apply to rates. Defaults are 5% miss and crit before
talent adjustments. Each test assumes 10 yards of range, no regeneration
and no extra buffs. Manual Sim settings have no effect on this check.

From 0.94.0-dev the recorder reads current and maximum mana at combat
entry when mana is the active resource. Missing, restricted or inconsistent
readings leave both fields absent. Zero is a valid current value. The opening
spell can spend mana before combat starts. For older or missing readings
the desk uses the saved maximum or assumes 1,000 if unknown.

**Below full mana** compares errors only on tests with a recorded shortfall.
The second run changes the available mana to the recorded maximum and keeps
the same spells, timing, talents, power and rates. These measurements do
not change gear rankings or override the manual mana input.

Compare mean absolute DPS error with the simple estimate from earlier
supported damage divided by earlier combat time. Each test has equal
weight. Observed damage covers all supported spells, including unexpected
ranks. Inspect any test to see the original encounter. This checks how
well the model repeats with the saved gear under known timing and power.
It cannot establish the accuracy of an untried outfit or predict fight length.

## Check spell damage across fights

In **Sim → Recorded fights**, open **How close is the spell model?**.
Each row covers one learned rank and one damage type. Only comparable
single-target fights enter the row. A fight can contribute to several
rows. Choose a fight number to inspect that encounter without a new
gear search.

The first three observations establish a baseline. For each subsequent
fight the desk multiplies that fight's model damage by the ratio of total
observed damage to total model damage in earlier fights in the row. Both
estimates use the same landed hits, critical counts and starting power.
The comparison skips tests with zero prior model damage.

For each estimate the desk sums the absolute damage difference per fight
and divides by the total number of landed events in the tests. Differences
within one fight can cancel. Compare bars within a row. These tests check
damage given the observed events. They do not predict which spells land.

After three or more tests, if the earlier observations reduce total error,
**Compare sets** can show the effect of the pattern on leading gear sets.
The scenario uses the ratio across all observations for each qualifying
rank and damage type in the selected priority. It scales base damage and
the spell power contribution. The final ratio includes the test fights.
It has no independent validation. Target resistance, buffs or talent
changes can explain differences and may overlap with scenario settings.
This estimate never selects gear or changes the original ranking.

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
