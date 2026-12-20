# Improving an existing build: what each kind of "improve" means and how to prove it

"Improve this build" has no single meaning. Before changing anything, find out which kind of improvement the
user wants, then follow the matching recipe below. Every change is proven with PoB's numbers (`what_if`,
`statChanges`), never asserted from memory.

## 1. Look first, then ask one question
1. Read the build cheaply: `build_info` (sidebar, warnings), `build_audit` (what is broken), `list_skills`
   (main skill, `errors`), `full_dps` when several groups deal damage, `search_config(only_set=true)`.
2. If the user did not say how to improve it, ask ONE message with the menu below. Put what step 1 found next
   to the matching options (e.g. "survivability: chaos resistance is -20%, physical max hit 3,100") and propose a
   default, so the user can answer with a number or "go".
3. In the same message ask for the context that changes the answer, each with a default:
   - **Budget** for any gear change (none / league start / N divines / unlimited) and **trade or SSF**.
   - **Content target**: campaign, early maps, red maps, Nightmare maps, pinnacle bosses, uber bosses (guide `endgame`).
   - **Constraints**: keep the main skill? keep specific uniques? Hardcore? respec allowed?

| # | Option | What the user means | Main stat(s) |
|---|---|---|---|
| 1 | Damage | More single-target and/or clear damage | `CombinedDPS`, `FullDPS`, `TotalDot`, minion stats |
| 2 | Survivability | Die less: one-shots, attrition, ailments, degens | `TotalEHP`, `*MaximumHitTaken`, resistances, recovery |
| 3 | Passive tree only | Better points for free (no gear) | per-point gain on the chosen stat |
| 4 | Item upgrades | A shopping or crafting list within a budget | gain per slot and per cost tier |
| 5 | Gems and links | Better supports, auras, curses, reservation | DPS and reservation |
| 6 | Fix problems | Make it valid: `build_audit` `fix` list | warnings, caps, requirements |
| 7 | Cheaper / league-start / leveling version | Same idea, less money or earlier in the league | stage targets (guides `progression`, `economy`) |
| 8 | Playstyle | Smoother mapping: movement, clear, fewer buttons, map mods it can run | not modelled by PoB; reason from skill data |
| 9 | Balanced review | All of the above, ranked by value | both DPS and EHP |

Skip the question only when the request already names the kind ("more damage", "I keep getting one-shot",
"just fix the tree"). Ask again later only if a change needs a decision (spending budget, swapping the main skill).

## 2. Before any recipe
- `snapshot("before")` so the end result can be shown with `compare_snapshot`.
- Check config realism: unrealistic options (permanent charges the build cannot generate, `enemyIsBoss` lowered
  to "No" while judging boss damage, shock or exposure it never applies) make fake DPS. Fix config first and report
  the honest baseline (guide `endgame` lists the usual inflators).
- `unsupported_mechanics(scope="build")`: lines PoB ignores. A "better" item that only looks better because the
  equipped one has an unmodelled line is not an upgrade.
- Pick ONE optimisation stat per recipe and always read the other side too: every `what_if` returns the sidebar, so
  report the DPS change AND the life / EHP / resistance change of each proposal.

## 3. Recipes

### Damage
1. Name the stat: hits `CombinedDPS` (or `FullDPS` for several groups), DoT `TotalDot` / `IgniteDPS` /
   `PoisonDPS` / `BleedDPS`, minions `actor="minion"` stats. `explain_stat` on it shows which multipliers are
   thin: a scaling type with few sources gives the largest relative gain. Read `guide('scaling')` for conversion,
   crit/accuracy and DoT-cap traps, `guide('triggers')` for CDR breakpoints and `guide('minions')` for spectre or
   Animate Guardian builds.
2. Cheapest first: config fixes, then supports (`rank_supports`, `replace=<gem>` when the group is full), gem
   levels and quality (`update_skill_group`), curses / exposure / auras with spare reservation, then passives
   (`rank_passives(stat=...)`), anoint (`search_anoints` + `what_if`), then gear (`rank_item_mods`,
   `compare_items`), cluster jewels last.
3. Single target vs clear: PoB DPS is single-target. Clear speed comes from area (`AreaOfEffectRadius`), projectile
   count (`ProjectileCount`), chaining, pierce and movement speed (`EffectiveMovementSpeedMod`); report those
   separately when the user wants faster mapping.

### Survivability
1. Ask or infer what kills the character: big hits (max hit), sustained damage (EHP, recovery), ailments
   (freeze, shock, ignite, bleed, poison), curses, or map mods (reflect, no regen, reduced max resistances).
2. Floors first, in this order: elemental resistances 75% (`get_stats(query="Missing")`), attribute and level
   requirements, chaos resistance, spell suppression or block where the tree supports it, physical-taken-as
   conversion, ailment/crit/stun/curse checklists (`guide('layering')`), then pool size (`Life`, `EnergyShield`)
   and mitigation (armour, evasion, `TotalEHP`).
3. Tools: `rank_passives(stat="TotalEHP")` and `stat="Life"`, `rank_item_mods(slot, stat="TotalEHP")`,
   `get_stats(query="MaximumHitTaken")` per damage type, `explain_stat("TotalEHP")`, `set_config` for the enemy
   damage the target content deals (guide `config`). Recovery: `NetLifeRegen`, `LifeLeechGainRate`, flasks.
4. Report the DPS cost of each defensive change; offer the cheapest layer per point of DPS lost.

### Passive tree only
1. `rank_passives(mode="remove", stat=<priority stat>)` finds allocated nodes worth least; check
   `passive_info(...).removingAlsoRemoves` before refunding.
2. Re-spend with `rank_passives(mode="add", sort_by="perPoint")` for the same stat, then a second pass for the
   other priority (DPS vs EHP) so one does not silently drop.
3. Revisit masteries (`passive_info` lists every effect; `set_mastery`) and keystones (`what_if` with and without).
4. Stay within `build_info.passivePoints.availableAtLevel`. Report total gain and the number of points refunded (respecs cost
   in-game currency).

### Item upgrades (needs budget and trade/SSF)
1. Find the weakest slot: for each gear slot run `rank_item_mods(slot, stat)` with the priority stat; a slot whose
   best free mod gains a lot, or whose rare lacks life and resistances, is the first upgrade.
2. Write the target item with `craft_rare(base, mods=[...], item_level=...)` (realistic tiers; `craftCheck` must
   pass) or pick uniques with `search_uniques` + `compare_items`. Keep resistances capped after the swap: the new
   item must replace every resistance and attribute the old one gave, or another slot must pick it up.
3. Price each target: `price_check` for uniques and gems, `trade_search` (`mods` with minimum values, `pseudo`
   totals or the crafted item's `item_text`) for rares. Rank real listings by running each one's `itemText`
   through `what_if` with `equip_item` or `compare_items`. Fall back to the cost tiers in guide `economy` when
   pricing fails, and sort by gain per chaos. Output a shopping list: slot, base, required mods with minimum
   values, expected stat changes, price (league and date) or cost tier, and the order to buy them in. In SSF,
   prefer bench crafts, essences and the methods listed in guide `economy`.

### Gems and links
`rank_supports` per damaging group, `gem_info` for level / quality value, reservation in
`explain_stat("ManaUnreserved")`, missing utility (curse, guard, movement, aura). A 5-link to 6-link step,
Exceptional supports, Empower/Enlighten/Enhance and 21/20 or 20/23 corrupted gems are budget decisions: list them
with their cost tier.

### Cheaper, league-start or leveling version
Keep the identity (skill, ascendancy, damage type) and swap expensive enablers for the budget alternatives in
guide `archetypes`; check the result still meets the stage targets in guide `endgame`. For a leveling plan,
follow guide `progression`.

## 4. Present the result
- A table: change, stat changes (DPS %, EHP %, other), cost tier, prerequisites (respec, item, level).
- Apply the accepted changes, run `build_audit` (no `fix` entries), `compare_snapshot("before")`, and
  `export_build` for the new code. Mention what PoB does not model that still matters (clear, feel, map mods).
