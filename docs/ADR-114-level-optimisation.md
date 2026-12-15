# Saved gear and talent optimisation at levels 1–60

15 December 2026

The [pinned simulator](simulation-level-verification-2026-11-08.md) creates
level-60 characters. Passing another level to the adapter would give a
misleading result. The owned MCP therefore offers a separate objective for
every supported level, including 60. The two scores use different units.

## Calls

Call `prepare_owned_build_search` with `{}` for the saved export character.
The existing `character` selector overrides it. Omit the simulation model and
choice domains. The result includes the actual comparisons, changes, talent
budget and next ranks. Use `evaluate_owned_build_window` at offset zero to
retrieve the report after a fresh identity and source check. The search ID
includes the weights and capture binding. No game action occurs.

Example for a shaman with a captured allocation and unspent points

```json
{
  "stat_weights": {"ITEM_MOD_AGILITY_SHORT": 3, "ITEM_MOD_STAMINA_SHORT": 1},
  "talent_weights": {"134234": 2, "134230": 10}
}
```

Weights are positive integers up to 10,000. Supply up to 32 native stat
tokens or 64 class talent definitions. Explicit stat weights replace the
defaults. An explicit native model uses the existing DPS checks. A request
cannot mix the two objectives. Missing data can leave either section
unavailable. Inspect each status before acting on a result.

## Gear

The default gives ten points to each reported unit of strength, agility,
intellect, stamina, spirit and weapon DPS, and one point per armour unit.
These are transparent comparison weights chosen for a general inventory
check. They are not calibrated to a class or encounter. The score sums only
reported terms. Read `observed_values` in `value_order`. Null means unknown.
An empty observed map contributes no points. Missing data on a worn item
locks its slot group. No raw links or item GUIDs appear in the result.

Use equipment, bags and the character bank in the same saved observation.
Exclude ambiguous quantities, duplicate observed GUIDs and alternatives
without a known suitable level. Compare rings, trinkets and both hands in
pairs. Keep existing equipment on ties. New pairs must have distinct item
IDs. Each paired slot needs only the two best distinct IDs per hand type
because its partner can exclude one ID. A two-handed item occupies both
hands. A generic off-hand weapon needs observed dual wield. The report
shows up to 20 group comparisons and all selected changes.

The score covers a restricted inventory. It cannot establish class or skill
eligibility, uniqueness categories, set bonuses, proc effects, current
ownership, combat performance or best in slot. The separate catalogue
generator checks more constraints where reference data exists.

## Talents

Require a complete committed allocation that matches the pinned class tree.
Preserve spent ranks. The budget is the greater of zero and level minus nine.
Without weights, report next rank choices and the level of the next point.
With weights, maximise the sum of additional rank values. Each tree keeps
the best result by spent points, earlier-row points and prerequisite flags.
Combine the trees under the shared budget. Break score ties by spending
fewer points. Unweighted prerequisites can unlock weighted ranks.
The result gives a valid purchase order under the reference rules. It does
not model combat interactions between gear and talents.

## Offline acceptance on 15 December 2026

The scoped run passed 53 tests in 33.351 seconds with no skips. It used the
installed MCP entry, equipment probe and positional engine. The suites were
`test_owned_build_source`, `test_level_gear`, `test_level_talents`,
`test_owned_build_optimizer`, `test_owned_build_mcp`, `test_gear_builds`
and `test_generated_builds_native` under `tests`.

Gear and talent tests exercised every level from 1 to 60. The nine class
trees admitted valid purchase sequences. A small independent enumeration
checked the talent objective. A synthetic stdio case gained six gear points
and twelve talent points. The installed saved-character check selected the
same capture by default and explicit identity and replayed the result.
No private fixture or game action was necessary in the repository.

Caller and failure review identified medium defects in generic off-hand
selection, empty stat maps and coverage after pruning. Each could hide an
eligible alternative or misreport the objective under ordinary input.
Regression tests and a scoped recheck with 540 hand combinations passed.
The response preserves unobserved terms as null. No infrastructure changes
or live game tests were part of this release.
