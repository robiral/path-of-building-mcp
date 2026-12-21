# Workflow: building and optimising with the Path of Building tools

The server runs the real Path of Building (PoE1) calculation engine. Treat its numbers as ground truth and
prove claims with tool output rather than memory.

PoB does not know prices, leveling stages, content difficulty or how skills feel. Before designing a build read
guides `archetypes` (skill and ascendancy choice), `progression` (stage-by-stage plan), `economy` (budget
tiers and live prices), `endgame` (DPS and defence targets per content), `layering` (defence, ailment,
reservation and utility recipes), `covens` (3.30 Bloodlines, Viscera and Exceptional/Imbued supports), `gear`
(flasks, tinctures, clusters, jewels, anoints and rare tiers), and as relevant `triggers`, `minions`, `scaling`,
`crafting` (corrupted, synthesised, essence, veiled, Delve and Incursion mods), `bossing` (boss presets, boss
skills, Delirium and map mods) and `stacking` (attribute, mana, defence, Ward and charge stacking uniques). To
improve an existing build, follow guide `improve`.

## Creating a build from scratch
1. `list_classes` → pick class + ascendancy. `new_build(class_name, ascendancy, level=90)`.
2. Main skill: `search_gems` / `gem_info` to choose; `add_skill_group(gems=[skill, 5 supports], set_main=true)`.
   `rank_supports` ranks every support that can apply by the DPS change PoB calculates (`replace=<gem>` ranks swaps
   once the item's sockets are full). Check `list_skills` for `errors` and the active skill's `supportedBy` list.
3. Utility groups: auras/heralds (watch `build_info.warnings` for over-reservation), a curse/mark setup,
   guard skill (Steelskin/Molten Shell), movement skill. Set `include_in_full_dps` on every damaging group.
4. Passives: `rank_passives(stat=<main DPS stat>)` and `rank_passives(stat="Life" or "TotalEHP")`
   show the best nodes per point; `search_passives` finds keystones/notables by text;
   `allocate_passives` paths automatically. Masteries need an effect: `passive_info` lists options.
   Stay within `build_info.passivePoints.availableAtLevel` (level − 1, plus quest rewards, plus bandit; see guide `tree`).
5. Ascendancy: `search_passives(ascendancy="Elementalist")`, allocate up to `ascendancyPoints.max` (8).
6. Gear: `equip_unique` for build-enabling uniques; rares with `equip_item` (format in guide `items`);
   fix any `craftCheck` issues so the rare could actually exist.
   `rank_item_mods(slot, stat)` shows which mods help most, `craft_rare` writes the rare with real tiers;
   `search_bases` and `search_mods(base=...)` list the options. `compare_items` tests alternatives.
7. Config: `search_config(only_relevant=true)` lists options that matter; set realistic ones with
   `set_config` (charges you can sustain, `enemyIsBoss`, shock/curse conditions). Unrealistic config inflates DPS.
8. Verify: `build_audit` lists what is still missing with a `how` for each (fix everything under `fix`); `build_info` sidebar;
   `explain_stat` on the DPS stat, Life/ES, resistances; `get_stats(query=...)`.
9. Iterate with `what_if` (atomic multi-change test that auto-reverts), `snapshot`/`compare_snapshot`, `undo`.
10. Leveling stages: `manage_loadouts(action="create", name=..., copy_from=...)` per stage (guide `progression`).
    Prices: `price_check` (uniques, gems, currency), `trade_search` (rares), `price_build` (whole build).
11. `export_build` → share code (with every loadout); `save_build` → file for the desktop app.

## Rankers and 3.30 tools
- Every ranker scores options with PoB's own calculator against the current build (`stat`, default the main
  DPS): `rank_supports`, `rank_passives`, `rank_item_mods`, `rank_masteries` (mastery effects of allocated
  masteries), `rank_anoints` (amulet anoints), `rank_gems` (unused auras, heralds, curses, guards or warcries by
  `kind`), `rank_cluster_notables`, `rank_uniques` (`slot`), `rank_pantheons` and `rank_tattoos` (`node`).
- 3.30 systems: `search_viscera` / `equip_viscera` (Wickerman slots), `search_tattoos` / `set_tattoo` (Tattoos and
  Runegrafts; `allocated_passives` lists them under `overrides`), `minion_item_set` (Animate Guardian gear),
  `weapon_swap`, `modify_item` (anoint, quality, sockets, eldritch, bench craft, Foulborn, seed),
  `jewel_sockets` (cheapest sockets first) and `party_buffs` (a party member's auras, curses and links).
  `what_if` runs `set_tattoo`, `minion_item_set`, `equip_viscera`, `modify_item`, `weapon_swap` and `party_buffs`
  like the other mutating tools.
- `price_build` leaves rares out unless `include_rares=true`; `item_set` adds an Animate Guardian set and
  `loadout` prices a stage without switching to it.

## Checklist for a viable endgame build (league-start to mapping)
- Elemental resistances 75% (`FireResist`, `ColdResist`, `LightningResist` after the Act 10 −60% penalty);
  chaos resistance ideally ≥ 0%. Check `MissingFireResist` etc. via `get_stats(query="Missing")`.
- Life ≥ ~4,500 at level 90 (or ES equivalent); look at `TotalEHP` and max hits (`PhysicalMaximumHitTaken`, ...).
- Attribute requirements met (warnings say "You do not meet the X requirement").
- Hit chance ≥ 90% for attacks (`HitChance`), mana/life cost sustainable (`ManaPerSecondCost` vs `ManaRegenRecovery`).
- Reservation ≤ 100% (warnings), movement skill present, flask setup with immunities (bleed/freeze/curse).
- Ailment immunity or mitigation (freeze, shock, ignite, bleed, poison) and spell suppression / block where suitable.

## Reading results
- Every mutating tool returns `statChanges` ("Label: before -> after (+delta, +pct)") for the main skill.
- `explain_stat` shows PoB's breakdown sections: text formula lines and tables (Value, Stat, Skill types,
  Notes = conditions, Source = Tree/Item/Skill/Config/Base, Source Name). Its `check` says whether that math
  reproduces the value and how (shown total, table total, modifier totals, PoB formula); calc_sections cells too,
  including modifier-sum cells (the cell equals the sum, or for MORE the product, of the listed modifiers).
- `calc_sections()` lists the Calcs tab sections for the main skill; `calc_sections(section='Crit')` shows every
  row and value, and `calc_sections(row='Crit Chance', column=1)` the breakdown behind one cell.
- `mod_sources(['Damage'])` lists all generic damage mods; combine with type-specific names
  (`['LightningDamage','ElementalDamage','Damage']`) to see everything that scales a hit.
- Lines marked `[NOT SUPPORTED BY POB]` on items are ignored by the calculation, and so is a passive line in
  `passive_info`'s `notCalculatedByPoB`. `unsupported_mechanics(scope="build")` lists every such line in the build;
  each finding's `model` lists related Configuration options (they share the line's distinctive words; check that
  one really carries the effect) and, when the line has a condition,
  the condition-free text PoB parses for `custom_mods` (ranges at their top roll); confirm the real effect on poedb
  first; `model.derivation` shows the arithmetic when the custom mod is an average (chance x effect), a
  conversion (e.g. increased Cruelty effect as more Damage over Time) or a value per count PoB does not track
  (per stage, per empty socket: multiply it by the count). `model.outsideCalc` explains lines no model
  applies to (non-combat; not simulated such as reflect, splash, projectile paths, mercenaries, buff timing or
  enemy damage luck; event procs; instance limits; build-up rates of Valour, Fortification or charges, which
  Configuration counts stand in for; granted skills, which need their own skill group; restrictions; applied
  elsewhere, which PoB already handles; PoB gap, a combat effect PoB misses, with the calculation to do by hand).
  With `scope="build"` (which also lists the build's own gems) `model.estimate` does that calculation from the
  build's numbers: values (e.g. Firestorm DPS at its real impact rate, Plague Bearer's infecting DPS, Akoya's
  Gaze DPS when only exerted attacks deal damage) and a `customMod`, `itemLine` or `config` (set_config values)
  PoB parses (Essence Drain regeneration, Lucky minion hits, Fleshcrafter conversion, Shared Suffering's enemy
  ailments, Pact Boons averaged over the build's Pact rate, enemy hit damage scaled for Lucky or Unlucky enemy
  hits from PoB's monster damage spread). Event lines get the amount per event from the build's
  pools, and a per-second custom mod when the build sets the rate (main skill uses and hits, warcry or guard
  cooldowns; e.g. Divinity uptime from Divine Charges on hit, Last Breath, Tawhanuku's Timing);
  minion and instance counts get the total for the main skill (a gem's `count` makes `full_dps` add them up);
  target limits, splash and spreading ailments get the damage each extra enemy in a pack takes; returning
  projectiles get the return hit's DPS, forks and detonation-sequence mines the projectile counts; reflect
  prevention lines get the reflect map mod's damage per hit before and after them (PoB's legacy 13/15/18%
  percentage reflect by Map Tier in Configuration; the 3.29 Thorns values are patch-note figures PoB does not
  model, see `guide('bossing')`), and leech from reflect the life per melee hit taken; Call of Steel and impale removal lines get the payout from
  PoB's impale numbers; Spell Cascade gets the hits per cast on one large target, Steel Spirit an average.
  Lines that decide a condition on you become `config`: socketed hexes reflected to you (curse levels), Hex
  Reflection (clears them), reflected Blind, ailments removed on flask use or warcry, lingering consecrated or
  profane ground and banners, Lingering Blades for Animate Weapon, Vaal Molten Shell's reflect (its absorb limit).
  Buffs granted on hit get their uptime from PoB's hit rates (Cruelty, Feeding Frenzy), Corrupting Fever whether
  the main skill's life cost keeps it up, Energy Shield recharge lines the recharge damage cannot stop.
  Restriction lines PoB does not enforce (minion types, one Herald, flasks, Chaos Inoculation, Bane) get
  `values.followsRule` and the skills or flasks breaking them. Gem lines need that gem as the main skill.
  `model.noEffect` marks a line PoB parses but turns into no number (with the custom mod that does), and
  `model.partOf` is the whole modifier when it wraps across lines.
- `rank_passives` and `compare_items` use PoB's misc calculator (the same engine as the tree power tooltip).

## When PoB does not know something
Use `poedb_search` then `poedb_page` for current game data (monster stats, league mechanics, recent patch
changes, item drop sources). PoB models numbers; poedb documents the game.
