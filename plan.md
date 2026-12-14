# plan.md — pob-mcp: MCP server for Path of Building Community

## 1. Goal
User story: as an LLM client, I can drive the real Path of Building (PoE1, PoB Community 2.69.x) calculation
engine through MCP tools — inspect the passive tree, items, gems, config and every calculated number with its
breakdown — and create, modify, compare and export complete builds that open in the PoB desktop app.

Baseline (2026-12-12): empty repo; PoB master 55021d3 (v2.69.1) vendored at `vendor/PathOfBuilding` (gitignored).

Acceptance criteria (each maps to an automated test in §6):
- AC1 Engine boots PoB headlessly in-process (LuaJIT via lupa), no stdout writes, < 15 s.
- AC2 PoB LuaJIT syntax extensions (`?.`, `+=`, `..=` …) are down-levelled; semantics verified in LuaJIT.
- AC3 Build lifecycle: new build (class/ascendancy/level), import PoB code / XML / build-site URL, export code + XML
  that round-trips with identical key stats, save/load `.xml` files usable by desktop PoB, undo + named snapshots.
- AC4 Passive tree: search nodes by name/stat/type, node detail, allocate with shortest path, deallocate,
  mastery selection, tree URL import/export, per-point node ranking by any output stat.
- AC5 Items: equip from item text (game clipboard or PoB format), equip uniques by name, list/remove items,
  search uniques/bases/craftable mods, unsupported mod lines reported.
- AC6 Skills: gem search/detail, add/edit/remove socket groups, choose main skill/part, per-skill DPS list.
- AC7 Config: search the ~1000 config options and set values; changes reflect in stats.
- AC8 Math transparency: sidebar stats, full output, per-stat calc breakdown, modifier sources, mod-line parsing,
  what-if deltas for any change set without committing it.
- AC9 Knowledge: mechanics guide resources derived from PoB calc modules; poedb.tw lookup tool.
- AC10 MCP server: stdio entry point `pob-mcp`; all tools listed with schemas; an MCP client session can
  create a build from scratch end to end (tested in-process).

## 2. Read First
- `vendor/PathOfBuilding/src/HeadlessWrapper.lua` — upstream headless pattern (we replace it with `lua/host.lua`).
- `src/Modules/Build.lua:65` Init, `:2694` LoadDB, `:2749` SaveDB, `:1426` recalc block, `:2385` AddDisplayStatList.
- `src/Classes/CalcsTab.lua:441` BuildOutput, `:496` PowerBuilder; `src/Modules/Calcs.lua:89` getMiscCalculator
  (override keys: addNodes, removeNodes, repSlotName, repItem, conditions, toggleFlask, spec).
- `src/Classes/PassiveSpec.lua:805` AllocNode, `:854` DeallocNode, `:498/545` Decode/EncodeURL, `:597/634` class.
- `src/Classes/ItemsTab.lua:1817` AddItem, `:1988` DeleteItem; `src/Classes/Item.lua` (text parser).
- `src/Classes/SkillsTab.lua:441` LoadSkill (socket group shape), `:1113` FindSkillGem, `:1171` ProcessSocketGroup.
- `src/Classes/ConfigTab.lua:1132` BuildModList; `src/Modules/ConfigOptions.lua` (varList).
- `src/Modules/BuildDisplayStats.lua` (sidebar stat list), `src/Modules/BuildSiteTools.lua` (import sites).
- Golden exemplars: `src/pob_mcp/luasyntax.py` (pure, tested transform), `src/pob_mcp/lua/host.lua` (Lua idiom).

## 3. Architecture
```
src/pob_mcp/
  luasyntax.py   PoB-LuaJIT -> stock LuaJIT source down-levelling
  paths.py       locate/clone PoB source (POB_PATH env, vendor/, ~/.pob-mcp/PathOfBuilding), data/builds dirs
  engine.py      lupa LuaJIT runtime, boot, JSON call bridge, single worker thread
  codes.py       build-code codec (base64url + zlib, size-capped inflate)
  net.py         allow-listed HTTPS fetch (build sites, poedb), redirect checks, size cap
  poedb.py       poedb.tw search index + page -> plain text
  knowledge.py   guide topics from knowledge/*.md
  app.py         MCPServer object, lazy engine holder, run/run_text helpers, error mapping
  toolset_*.py   MCP tools: build, tree_items, skills_config, calc_data
  server.py      resources + prompts, main()
  __main__.py    CLI: serve (default) | setup | doctor | selftest
  lua/host.lua   headless boot (SimpleGraphic stubs, loaders, file sandbox, zlib bridge)
  lua/utf8_shim.lua
  lua/api/*.lua  init (dispatch+json), util, build, tree, items, skills, config, calc, power, composite, data
  knowledge/*.md guides: workflow, damage, defences, ailments, items, skills, config, modifiers, tree
tests/           unit, luasyntax, engine per domain, sandbox, server (in-process client), stdio, vendor pin
```
Bridge contract: Python calls `api.call(method, json_args) -> json {"ok":bool,"result"|"error"}`; Lua handlers take a
table, return a table; numbers ±inf/nan become null. Mutating handlers set `build.buildFlag` and call `recalc()`.

## 4. Tasks & Checkpoints (single-author session; serialized)
- CP1 Engine: luasyntax (done), host.lua, paths.py, engine.py, api/init+util+build, tests/test_engine.py.
- CP2 Tree + calc: api/tree.lua, api/calc.lua (stats, breakdown, sources, parse_mod, what_if, rank).
- CP3 Items + skills + config: api/items.lua, api/skills.lua, api/config.lua + tests.
- CP4 Server: server.py, sites.py, poedb.py, __main__.py, knowledge/*.md, tests/test_server.py, README.md, .mcp.json.
- CP5 E2E: build a character from scratch through MCP client; fix gaps; docs; AGENTS.md commands.
Verification per checkpoint:
- `.venv/Scripts/python -m pytest -q`
- `python tools/rehab/anti_slop_lint.py --repo . --baseline .rehab-baseline.json`

## 5. How It Runs
Deviation (recorded): this is an autonomous `/goal` session — no `/clear` hand-off or worker fan-out is possible,
so the author is the sole writer; commits remain path-scoped (`git add -- <files>`), never `git add -A`.
Dynamic amendments are appended to §8 before implementation.

## 6. Proof
| AC | Test | Mutation that must fail it |
|---|---|---|
| AC1 | tests/test_stdio.py, tests/test_sandbox.py | host.lua: drop `io.output(io.stderr)` -> stdio session breaks |
| AC2 | tests/test_luasyntax.py | `_rewrite_compound`: drop parentheses around rhs -> `x -= 2 + 1` case fails |
| AC3 | tests/test_engine_build.py, tests/test_units.py (codes) | codes.encode: skip zlib -> roundtrip fails |
| AC4 | tests/test_engine_tree_items.py (tree), test_engine_calc.py::test_rank_passives_* | tree.lua: skip path -> cost mismatch |
| AC5 | tests/test_engine_tree_items.py (items), tests/test_engine_data.py | items.lua equip: skip SetSelItemId -> Life unchanged |
| AC6 | tests/test_engine_skills_config.py (skills) | skills.lua add: skip ProcessSocketGroup -> no DPS change |
| AC7 | tests/test_engine_skills_config.py (config) | config.lua set: skip BuildModList -> no crit change |
| AC8 | tests/test_engine_calc.py (life/DPS/crit/resist formulas, what-if restore) | calc.lua what_if: skip loadXML -> restore fails |
| AC9 | test_server.py::test_guides_and_prompts, test_units.py (poedb html, guide traversal) | knowledge.read: drop regex -> traversal test fails |
| AC10 | tests/test_server.py, tests/test_stdio.py | server: unregister add_skill_group -> tool surface test fails |
| AC11 | test_engine_coverage.py (tree/unique/gem/build coverage) | coverage.lua: ignore `parsed.extra`, skip scanUniques or scanBuild -> killed |
| AC12 | test_engine_coverage.py (all gems, supports-free sweep, uniques, archetypes, labels, composed parts) | composite.lua: drop GAIN or hitAverage; sections.lua: ignore condFunc -> killed |
| AC13 | test_engine_verification.py (sidebar + cell number checks, check can fail, derived math) | verify.lua: always match, drop Final/Value columns, drop warcry/CI formula; calc/sections: skip verify -> killed |
| AC14 | test_engine_verification.py (ignored lines get working models; a model changes numbers) | modelling.lua: empty ONE_OFF, no config scores, no customMod; calc.lua: unguarded AddModSection -> killed |
| AC15 | test_engine_verification.py (whole tree allocated: every parsed mod reaches modDB, control absent; keystone source) | init.lua: drop mergeKeystones copy -> killed; test_live_poedb.py compares keystones/notables with poedb (opt-in) |

## 7. Cold Review
See §8 for audit findings and fixes.

## 8. Amendments / Log
- 2026-12-12: PoB runtime LuaJIT supports `?.` and compound assignment (CompareBuySimilar.lua) → luasyntax.py.
- 2026-12-12: rehab PreToolUse guard runs with a relative path; Bash must run from repo root.
- 2026-12-12: CP1-CP4 complete: 58 tools, 3 resources, 2 prompts; tests per domain plus sandbox, in-process MCP and stdio.
- 2026-12-12: Hardening: `..` rejected by POBMCP_WRITABLE; `ffi`, C loaders, `package.loadlib` and lupa's `python`
  global removed; Lua module path limited to PoB src/runtime (tests/test_sandbox.py).
- 2026-12-12: what_if restores a full copy of the undo stack (bounded history leaked an entry when full).
- 2026-12-12: explain_stat covers CombinedDPS/TotalDotDPS/FullDPS (PoB records no breakdown) via lua/api/composite.lua.
- 2026-12-12: E2E via MCP client: level 92 Arc Elementalist from scratch (4 groups, 10 rares, ranked tree, config) ->
  375k Combined DPS vs Pinnacle boss, 4.1k life, capped resists, exported code. Minion/spectre/totem/jewel/cluster verified.
- 2026-12-12: calc_sections exposes every Calcs-tab section/row/cell (lua/api/sections.lua). Composed breakdowns added for
  CombinedAvg, IgniteDamage, ground DoTs, leech/on-hit gain, minion limit and no-crit hits; shared sidebar labels
  (Mana Cost flat/percent) resolve via the stat's condFunc.
- 2026-12-12: unsupported_mechanics (lua/api/coverage.lua): PoB drops any tree/item line with an unrecognised part
  (PassiveTree.lua `mod.list and not mod.extra`, Item.lua `not modLine.extra`). Coverage at PoB 2.69.1: passives 95.8%,
  ascendancies 88.5%, masteries 76.1%, unique lines 93.0%, gem lines 84.1%. tree_node reports notCalculatedByPoB.
- 2026-12-12: Sweeps: 611 active gems (14,312 sidebar lookups, all with a breakdown), 275 supports x 7 actives
  (0 errors; 4 change nothing in PoB: Constriction, Destitution, Penance, Poverty), 57 keystones, 1337 uniques
  (full sweep via POB_MCP_FULL_SWEEP=1, 0 failures). Slot errors now name the rule (bow/quiver, 1H/shield, large socket).
- 2026-12-12: Live import of a public pobb.in build (tests/test_live_import.py, opt-in POB_MCP_LIVE_TESTS=1): 122-point
  level 100 Arc Elementalist, 20.99M Combined DPS, breakdowns, Calcs sections and build coverage all resolve.
- 2026-12-12: Every Calcs cell in 13 archetypes returns an explanation (PoB breakdown, explain_stat on its key or
  inputs, or the formula's inputs with the modifiers that would apply). Mutations report `mainSkillProblem` naming the
  gem whose weaponTypes exclude Weapon 1 (PoB only says "No usable weapon equipped").
- 2026-12-12: E2E through the connected MCP client (no test harness): Boneshatter Juggernaut from scratch -> 82.4k
  Combined DPS vs Pinnacle, 5.2k life, capped resists, 64% phys DR, exported code. unsupported_mechanics flagged
  Vanquisher's Crush and Unflinching's charge generation as uncalculated, corrected via config.
- 2026-12-12: Linux (WSL ubuntu-ci, CI-equivalent steps): 178 passed, 1 skipped (opt-in live test). GitHub Actions
  itself has not run: the repo has no remote or commits yet.
- 2026-12-12: Number checks (lua/api/verify.lua): explain_stat and calc_sections cells report `check` (shown total,
  table total, modifier totals, reciprocal/complement, PoB formula). 611 active gems: 14,312/14,312 sidebar values
  reproduced; 13 archetypes: 370/370 sidebar, 2,100/2,103 numeric Calcs cells (3 range/ailment cells unmatched, reported).
- 2026-12-12: unsupported_mechanics findings carry `model` (lua/api/modelling.lua): config options for the same
  mechanic (IDF over option labels and game text, skill-gated options need the skill) and a parseable condition-free
  custom mod; 1,321 of 2,021 ignored lines get one. calc_parse_mod no longer raises on FLAG mods with per-X tags.
- 2026-12-12: Node verification: whole tree allocated -> all 4,261 parsed mods of 2,479 nodes reach the player modDB as
  Tree:<id> (unallocated control absent). 96.7% of node/mastery mod names are read by calc code across archetypes, all
  gems, supports and flasks (rest: Omniscience-only hybrids, config-visibility conditions). 1,525/2,008 non-ascendancy
  nodes change a number alone in some archetype (rest need claws, shields, charges or enemy conditions). poedb: 49/49
  keystones and 20/20 sampled notables match (plural-insensitive).
- 2026-12-12: PoB bug patched in init.lua: modLib.mergeKeystones re-sourced shared keystone mods when an item granted
  the keystone (Giantsbane -> Iron Grip), crediting later tree keystones to that item for the session.
- 2026-12-12: CI: full unique sweep job on non-PR runs; workflow passes actionlint 1.7.12. Windows 211 passed; WSL
  211 passed, 2 skipped (opt-in network). GitHub Actions still unrun (no remote/commits).
- 2026-12-12: Calcs checks cover modifier-sum cells (sum/product of the Value column), Gear: totals, Maximum Rage and
  ailment effect: 3,208/3,208 numeric cells in 13 archetypes match (5 text cells). Verifier mutants 8/8 killed.
- 2026-12-12: poedb full comparison (opt-in live test): 49 keystones, 483 notables, 386 ascendancy/bloodline nodes and
  353 mastery effects match both ways (4 documented text differences). Found and fixed: ascendancy nodes reported the
  tree's internal id (Warden = "Raider") in search, rank_passives and coverage; U.ascendancyName gives the in-game name.
- 2026-12-12: Ignored-line models: 1,352/2,022 get a parseable custom mod or config (66.9%; gem stat lines PoB leaves
  unmapped now offer themselves, plus 7 rewordings), 430 more get outsideCalc (non-combat, not simulated: reflect,
  geometry, mercenaries, enemy damage luck, minion behaviour; event procs; instance limits; granted skills;
  restrictions) = 88.1%. Every new category was read line by line (3 false patterns dropped). partOf joins lower-case
  continuations. Mutants: 14/14, then 13/13 for the new rules.
- 2026-12-12: Node context sweeps (outputs plus every Calcs cell; wands, claws, maces, staves, shields, flasks,
  tinctures, Rage, stance, banners, marks, totems, traps, mines, brands, curse auras, links, minions, masteries): of
  2,008 non-ascendancy nodes 46 have no line PoB parses (all flagged by unsupported_mechanics) and 1,961 of the 1,962
  parsed ones change a number in some context (traced in PoB's source: Bear Trap cooldown for Mixed Munitions, fire hits
  while stationary for Settling Ash, Withering Step for Incorporeal, Smoke Mine for Mine Duration, Unearth for Corpse
  Life, links to damageable minions for Powerful Bond, the minion explode skill for Minion Instability). The exception,
  Worship the Blightheart, is a PoB gap: Condition:CreateFungalGround only reveals config options and nothing applies
  Fungal Ground; it is reported as status noEffect with a verified model (custom mod "You have Fungal Ground around you
  while stationary" plus the two Fungal Ground options: +25% chaos resistance, enemies -10% resistances). Context test
  covers 9 such nodes (nothing changes without the context, the stat changes with it).
- 2026-12-12: Found and fixed: findNode's sort crashed ("invalid order function") for a shared name after a
  deallocation (alloc nil vs false); the Calcs tab kept PoB's separate Calcs skill selection (group 1), so calc_sections
  described another skill than build_info after set_main_skill (now synced in U.frame, incl. part/minion/stage/mine
  choices); set_main_skill's minion_skill ignored names (tonumber) and now takes an index or a name and fails clearly
  for skills without a minion. Each has a regression test that fails on the old code.
- 2026-12-12: Fresh-server checks: tests/test_stdio.py drives a newly launched server (new build, unique, skills,
  passives, explain_stat, Calcs cells incl. a minion cell, Warden search, unsupported_mechanics model applied, export);
  a scratch client launched with the exact .mcp.json command passed the same plus the Fungal Ground model and the
  shared-name lookup. The server connected to this session still runs older code until it is restarted.
- 2026-12-13: Ignored lines, second pass (all 240 unexplained lines read): wrapped modifiers are joined both ways
  (a following lower-case line or a dangling last word), "not simulated", "non-combat" and "restriction" now replace
  word-overlap config matches (139 were noise, e.g. reflect lines -> enemy cold damage), new reasons: build-up
  (Valour, Fortification, Intensity, flask charges), buff timing, enemy-side effects, splash and more limits. New
  models: flask-charge and Defend-with-Armour rewordings, Purposeful Harbinger (PoB parses "up to 40%", the tree says
  "up to a maximum of 40%"; verified: mana regen rises with each Herald), and derived custom mods with their
  arithmetic in model.derivation (Cruelty effect -> more DoT, Bomb Specialist, Kiloava's Bluster, Mercenary's Lot).
  Result: 1,236/2,022 working models (61.1%, lower than 66.9% because the noise is gone) + 721 reasons = 96.8%; 65
  remain (mostly PoB DPS gaps such as Firestorm impact rate, Vaal Blade Flurry stages, Blastchain Mine). Mutants 14/14.
- 2026-12-13: Ignored lines, third pass: every one of the 2,022 lines now has a model or a reason (1,122 models,
  55.5%, + 900 reasons; test asserts the sum equals the total). Config matcher precision (about 27% of config-only
  hints were noise): it moved to matcher.lua; a skill-tied option needs the skill named in full or a skill word its own
  label repeats, enemy options need the line to be about enemies, the option's most distinctive word must match, and
  word weights come from the latest tree (they followed the first build's tree, which made results order-dependent).
  New categories: "applied elsewhere" (Blessing skill type, Corrupted, Mjolner's costless trigger support) and "PoB
  gap" with the hand calculation (Firestorm/Storm Call rates, Essence Drain, exert chance, Plague Bearer, Sacrifice of
  Blood from poedb, Lightning Arrow of Electrocution, Vaal Volcanic Fissure, Fleshcrafter). New models: per-count
  lines ("per Stage", "per Empty Socket", "for each Map Item Modifier") with the scaling in model.derivation,
  Attack-and-Movement-Speed and Corrupted Energy halves, Vaal Blade Flurry stages, Blastchain Mine sequence,
  Druggery, Lethe Shade. The 62 tree nodes PoB reads no line from all have every line modelled or explained
  (Necromantic Aegis is applied by name). Mutants 37/37; Windows and Linux 227 passed, 2 skipped.
- 2026-12-13: PoB gaps are now calculated, not only described: estimates.lua gives scope='build' findings a
  model.estimate from the build's own output (main skill and its minion), with values and a customMod or itemLine PoB
  parses. Covered: Firestorm/Vaal Storm Call/Hammerfalls/Divine Blast impact rates, Lightning Arrow of Electrocution
  and Volcanic Fissure extra hits, Essence Drain life regeneration and loss, Call of Steel use speed, exert chance,
  Perquil's Toe Lucky minion hits, Fleshcrafter conversion, Plague Bearer (maximum value from the gem's own stats,
  infecting DPS, fill time from PoisonDPS), Sacrifice of Blood, legacy damage auras, Mjolner and Pugilist item
  wordings. Build scope also lists the build's own gems now, and item lines lose PoB's "(Not supported in PoB yet)"
  suffix (it stopped rewordings from matching). Verified by applying each suggested custom mod: Essence Drain regen
  rises by exactly the estimate, Lucky minion hits by the stated more multiplier; also through a fresh stdio server.
  Mutants 11/11; Windows and Linux 233 passed, 2 skipped.
- 2026-12-13: The last four PoB gaps get numbers too, so all 27 PoB-gap lines in the game data have an estimate
  (numbers, or the exact build step that yields them). Akoya's Gaze: exert uptime x PoB's DPS with every attack
  exerted (misc calculator with 'Warcries Exert 1000 additional Attacks' in the config mod list, rebuilt afterwards;
  warcry buffs stay averaged, unlike calc mode Max Hit) plus a 'less Damage' custom mod. Shared Suffering: the
  ailments (and shock/chill effect) you suffer become enemy config values. Petrified: the flask's effect duration
  from PoB's flask data (0.6 s on its 6 s Granite Flask). Pact Boons (poedb: 12 Boons, 10 s, at most 5): the 11
  lines PoB parses in every scope, and in scope 'build' averaged over the build's Pact rate (PoB's own cooldown) as
  whole-number custom mods (PoB parses 'increased' values as integers) plus the enemy crit chance config. Mutants
  15/15; Windows and Linux 237 passed, 2 skipped; fresh stdio server E2E OK.
- 2026-12-13: Event, limit and reflect lines get numbers where the build sets them (events.lua, counts.lua). Per
  skill use (Voidbringer/Apep's 'Skills Cost +N Mana', Rathpith 'Spell Skills Cost +N Life', Mind of the Council and
  chaos-skill losses, Watcher's Eye mana) at the main skill's Speed; per warcry/guard use at PoB's own cooldowns;
  the regeneration-based recovery mastery as regeneration; per flask use, cull, hit taken, minion death and
  Penance from the build's pools; reflected damage per hit (Bramblejack from PoB's PhysicalTakenHit); minion and
  overlapping-instance counts summed for the selected minion (PoB's Full DPS with that gem count matches). An
  estimate that throws no longer breaks data_coverage (pcall, reported as estimate.error), and a test runs every
  line of the game data through every estimate. Left as reasons only: 565 distinct lines of geometry, AI,
  non-combat, restrictions, lines PoB applies elsewhere, enemy damage luck (monster damage spread unpublished) and
  events with no rate in the build. Mutants 15/15 (plus the pcall net); Windows and Linux 247 passed, 2 skipped.
- 2026-12-13: Enemy hit luck gets numbers. PoB's monster data gives the damage spread (+-20% for most monsters); a
  uniform roll kept worse of two averages x(1 - spread/3), better x(1 + spread/3). Every scope gives the
  multiplier (Foxshade, Lori's Lantern, Refuge in Isolation, Bound Fate...); scope 'build' scales the configured or
  placeholder enemy hit damage per type into set_config values (PhysicalTakenHit drops by exactly that on a build
  with no armour). Mutants 10/10 after adding a monster-count assertion; Windows and Linux 248 passed, 2 skipped;
  fresh stdio server E2E OK. Reason-only lines left: 549 distinct (geometry, AI, non-combat, restrictions, lines
  PoB applies elsewhere, events the build gives no rate for).
- 2026-12-13: Pack lines get numbers (pack.lua). Target limits give the hit DPS per target and on a pack that size;
  splash gives the hit DPS per surrounding enemy at the splash supports' own 'support_melee_splash_damage_+%_final_
  for_splash' level value; spreading ignites and shocks give PoB's ignite DPS and shock effect per extra enemy;
  totem regeneration and Torchoak's reflect come from PoB's TotemLife. Gem-line estimates now also run for a
  support that supports the main skill (PoB's effectList holds only supports that apply). Mutants 11/11 after
  dropping two redundant branches; Windows and Linux 252 passed, 2 skipped; fresh stdio server E2E OK.
  Reason-only lines left: 524 distinct.
- 2026-12-13: Event lines with a rate the build sets (events.lua). Hit rate = Speed x HitChance x dpsMultiplier
  (PoB's own TotalDPS basis, so Double Strike counts two hits). Garb's Divine Charges: Divinity uptime
  min(1, 10 s x hits / 10 charges), as PoB's buffDivinity config or its 75%/25% averaged as custom mods. Zerphi's
  Last Breath (poedb: % of mana cost as life per second, 4 s, ends on hit) and Tawhanuku's Timing (upfront cost / 3
  per cast) as regeneration; Ward restores per second; Coruscating Elixir; Malachai's Mark thirds; Infernal Cry's
  explosion from PoB's monster life at the enemy level. Mutants 17/17; Windows and Linux 257 passed, 2 skipped;
  fresh stdio server E2E OK. Reason-only lines left: 514 distinct.
- 2026-12-13: Reflect and skill-part lines (reflect.lua, counts.lua). Reflect prevention lines get the reflect map
  mods' damage per hit: PoB keeps Punishing/Mirrored (13/15/18%) out of its Map Prefix lists, so Map Tier and map mod
  effect pick the value, applied to the main skill's crit-weighted average hit of the type (attacks from MainHand);
  Hiltless gets reflected damage per second. Tornado Shot, Kinetic Blast and Scourge Arrow lines get the DPS of the
  skill part PoB already counts them in (part switched for one misc calculation, then restored); Divine
  Retribution's waves add up as instances. Mutants 16/16; Windows and Linux 261 passed, 2 skipped; fresh stdio
  server E2E OK. Reason-only lines left: 494 distinct.
- 2026-12-13: Limit and rate lines (counts.lua, events.lua, pack.lua). "Maximum N Fields/Tornados/orbs/Spikes/..."
  lines, Fissures, Hands, Aftershocks and Detonate Dead's extra-corpse chance add up as instances of the hit; Orb of
  Storms gives damage per orb and orb lifetime; Skeleton Mages use PoB's "Summoned Skeleton Caster" minion; Beam
  Targets join the pack-target lines. Valour per warcry, Void Charges, Kalisa's Area uptime from mana spent, Rotten
  Bulwark per minion death, Bound Fate's 1-in-6 uptime. set_main_skill's minion now takes a minion name or id (it
  stored the raw text, which PoB ignored). Mutants 17/17; Windows and Linux 273 passed, 2 skipped; fresh stdio
  server E2E OK. Reason-only lines left: 466 distinct.
- 2026-12-13: Part-count and minion-id lines (counts.lua). Smite's lightning targets and Sunder's shockwaves give the
  DPS of PoB's 'Area Hit' / 'Shockwaves' part times the count; The Long Winter's extra burst gives Glacial Cascade's
  'Initial Bursts' part; Blink Arrow clone limits add up the clone minions; skeleton lines tell Skeleton Warriors and
  Mages apart by PoB minion id (every skeleton's name has "Skeleton"). Living Lightning stays reason-only: PoB gives
  Summon Living Lightning no minion list. Mutants 7/7; Windows and Linux 278 passed, 2 skipped; fresh stdio
  server E2E OK. Reason-only lines left: 457 distinct.
- 2026-12-13: Soul, Momentum and Sentinel rates (events.lua, counts.lua, reasons.lua). Vaal Souls per second give a
  Vaal main skill's cycle (PoB's Soul Gain Prevention + soul cost / rate), uses per minute and uptime; Momentum reports
  PoB's own averaged stacks and Swiftness per second; Dominating Blow's 25% summon gives sentinels per second x PoB's
  secondary duration, capped by the gem's 9 normal Sentinels, with the Sentinel minion's DPS. "Cat's Stealth" lines
  no longer count as non-combat (only "increased Stealth" does), so PoB's Cat's Stealth config models them.
  Blade Trap's "Rotates N times" gives 2 blades x rotations hits per trap (poedb: each blade hits enemies it spins
  through) x PoB's average damage, and that per second at PoB's throw rate. Mutants 18/18; Windows and Linux 283 passed,
  2 skipped; fresh stdio server E2E OK. Reason-only lines left: 450 distinct.
- 2026-12-13: Boneshatter's pulse area (pack.lua): each whole step of PoB's enemy stun duration (MainHand for attacks)
  adds the line's increase, up to its cap; an epsilon keeps exact multiples (0.7 s / 0.1 s) from flooring a step
  short. Mutants 4/4; Windows and Linux 284 passed, 2 skipped; fresh stdio server E2E OK. Reason-only lines left:
  448 distinct.
- 2026-12-13: Barrage ends and pools (counts.lua, events.lua). Volley Fire's jewel line and Barrage of Volley Fire add
  2 x N projectiles to PoB's sequence count, at the per-projectile DPS of either skill part (TotalDPS / dpsMultiplier);
  Garb's "+10 to maximum Divine Charges" shares the Divine Charge estimate; Veil of Flesh's maximum Bitterblood is
  PoB's Life, filled at Life cost x uses per second (poedb: gained equal to Life spent); Baryatic Tension's maximum
  is its share of Life; Blade Trap's extra rotation applies only under PoB's DualWielding condition. Mutants 11/11;
  Windows and Linux 288 passed, 2 skipped; fresh stdio server E2E OK. Reason-only lines left: 441 distinct.
- 2026-12-13: Living Lightning and Vaal Smite (counts.lua). PoB reads addMinionList only from supports, so Summon
  Living Lightning never gets its minion; the estimate sets that list for one misc calculation (restored after, even
  on error) and gives damage per attack, per minion (x the line's attacks) and per second if summoned on PoB's
  cooldown. Vaal Smite's aura line gives Smite's 'Area Hit' DPS for the extra target. Mutants 7/7; Windows and Linux 290
  passed, 2 skipped; fresh stdio server E2E OK. Reason-only lines left: 439 distinct.
- 2026-12-13: Support-granted skills (counts.lua). Windburst, Kinetic Flux, Summon Hiveborn and Kinetic Anomaly are
  skills PoB adds to the supported skill's group and calculates with their trigger rates; their trigger lines get that
  skill's uses per second, DPS or average damage and minion DPS from one misc calculation with it selected (the group's
  selection restored after, even on error), or PoB's disable reason; Windburst's and Living Lightning's own trigger
  lines (one skill each in PoB's stat descriptions) too. Mutants 8/8; Windows and Linux 298 passed, 2 skipped; fresh
  stdio server E2E OK. Reason-only lines left: 432 distinct.
- 2026-12-13: Asenath's Chant chance variant (counts.lua). PoB triggers the socketed spell only for the variant without
  a chance; the chance line gets attacks per second, PoB's tick-rounded cooldown (ceil(cd x ServerTickRate) / rate) and
  triggers per second = 1 / ((ceil(cooldown / attack interval) - 1 + 100 / chance) x interval) when a bow attack is
  main. Mutants 6/7 (floor for ceil - 1 differs only at exact multiples); Windows and Linux 300 passed, 2 skipped; E2E
  OK. Reason-only lines left: 431 distinct.
- 2026-12-13: Vaal Firestorm bolts, Spirit Guards and Ward restore (counts.lua, events.lua). '16 Bolts' gets one bolt's
  average damage and the all-bolts upper bound; Spirit Guards' ranged weapon counts use PoB's Animated Weapon minion
  (id AnimatedWeapon) DPS; 'Restores Ward on use' gets PoB's Ward and recharge delay. Jorrhast's copies count toward
  the cap, so they change no DPS and stay reason-only. Mutants 6/7 (AverageHit equals AverageDamage for spells);
  Windows and Linux 303 passed, 2 skipped; E2E OK. Reason-only lines left: 426 distinct.
- 2026-12-13: Spiral projectile counts (counts.lua). Vaal Fireball's and Vaal Spectral Throw's spiral counts (two
  mirrored spirals count twice) share the bolt helper: one hit's average damage and the all-hit upper bound per use.
  Mutants 5/5; Windows and Linux 305 passed, 2 skipped; E2E OK. Reason-only lines left: 423 distinct.
- 2026-12-13: Holy Hammers cascades and Eye of Winter of Transience shards (counts.lua). The cascade count multiplies
  PoB's 'Other Hammers' part DPS (each cascade hitting); the shard spiral uses the per-use helper. Mutants 4/4; Windows
  and Linux 307 passed, 2 skipped; E2E OK. Reason-only lines left: 420 distinct.
- 2026-12-13: Reflected ailments and wrapped item lines (reflect.lua, coverage.lua). Ailments the main skill inflicts
  (PoB's skillFlags) that a line reflects to you become the Configuration options for suffering them; reflected poisons
  set '# of Poison on You' to PoB's PoisonStacks up to the line's cap (The Golden Rule's per-poison chaos resistance then
  counts). Esh's shock reflection shocks the enemy with your shock's effect; Punishment immunity, Herald of Ice and
  Awakened Elemental Damage with Attacks prevent all of the reflect. Build items now pass neighbouring lines, and an
  estimate falls back to model.partOf for a wrapped modifier (Temptation Step). Mutants 15/15; Windows and Linux 317
  passed, 2 skipped; E2E OK. Reason-only lines left: 407 distinct (recount now also tries partOf).
- 2026-12-13: Wrapped splash lines (pack.lua). Chains of Command's animated/manifested minion splash (and its 50% less),
  Winter Burial's cold-only Glacial Hammer splash and Mark of the Red Covenant's fire-only Raging Spirit splash (the
  type's share of PoB's per-type average hit, MainHand for attacks), and Might and Influence's Dual Strike splash
  (whole DPS with a mace; OffHand.TotalDPS for the off-hand line). Mutants 9/9; Windows and Linux 322 passed, 2
  skipped; E2E OK. Reason-only lines left: 396 distinct.
- 2026-12-13: Ancestral Cry's extra exerted targets (pack.lua). Only exerted strikes hit the extra enemies, so each
  takes the main strike's hit DPS times PoB's AncestralUpTimeRatio (set for melee single-target main skills with
  Ancestral Cry in the build). Mutants 4/4; Windows and Linux 323 passed, 2 skipped; E2E OK. Reason-only lines left:
  395 distinct.
- 2026-12-13: spreads, forks and mine sequences (pack.lua, estimates.lua). Spreading freezes take PoB's FreezeChance and
  FreezeDurationMod only when the main skill can freeze (Fireball still shows a 5% chance); Contagion's spread takes
  TotalDot. Extra fork projectiles multiply over ForkCountMax per fired projectile; needsMain "gem" asks for the main
  skill only when the line comes from a skill gem, so the Split Shot notable applies to any main skill. Icicle and
  Pyroclast Mine add one projectile per N prior mines across the gem's active mines, else ActiveMineLimit. Mutants
  7/7, 14/14 and 6/6; Windows and Linux 329 passed, 2 skipped; E2E OK. Reason-only lines left: 386 distinct.
- 2026-12-13: restriction checks (rules.lua, new module). PoB enforces none of these lines, so each estimate checks the
  build and names what breaks it: minion-type rules (The Dark Monarch variants, Wraithlord, The Primordial Chain, Chains
  of Command) match each enabled minion-creating skill's gem or minion names against the singular noun; one Herald
  counts SkillType.Herald skills; "Can't use Life/Mana Flasks" lists equipped flasks of that kind (hybrids count);
  Chaos Inoculation via PoB's flag. Disabled skills (skillFlags.disable, e.g. "Your Spells are disabled") and repeats
  do not count. Mutants 20/20 after adding a non-minion skill, a duplicate herald and a disabled-skill case; Windows and
  Linux 344 passed, 2 skipped; E2E OK. Reason-only lines left: 363 distinct.
- 2026-12-13: Bane and totem-count rules (rules.lua). Bane's level cap lists skills supported by the effect carrying
  local_support_gem_max_skill_level_requirement_to_support whose gem requires a higher level; Cadigan's Authority gives
  config TotemsSummoned = 2 when the main totem skill's ActiveTotemLimit is higher (PoB's per-totem modifiers and totem
  bleeds read it). Constriction moved to "applied elsewhere": CalcActiveSkill already leaves the other supports off.
  Mutants 10/10; Windows and Linux 347 passed, 2 skipped; E2E OK. Reason-only lines left: 361 distinct.
- 2026-12-13: returning projectiles (pack.lua). PoB counts the outgoing hit only; the estimate adds the return hit on
  one target at the multiplier of any support carrying support_return_returning_projectiles_damage_+%_final (read from
  grantedEffect.levels, since supports have no grantedEffectLevel), scaled by the line's return chance. Item and tree
  lines apply to any projectile main skill, gem lines (Vaal Venom Gyre) need their gem as main. Mutants 12/12;
  Windows and Linux 349 passed, 2 skipped; E2E OK. Reason-only lines left: 357 distinct.
- 2026-12-13: rewordings PoB parses (modelling.lua). Blood Price's "Enemy Monsters within 3 metres have at least 8% of
  Life Reserved" becomes PoB's "Nearby Enemy Monsters" wording (ReservationDpsMultiplier, x100/92 DPS); the current
  Rigwald's Quills "Arrows Fork" becomes "Projectiles from Attacks Fork" (PoB parses only the old variant's wording),
  routed past the "Fork" not-simulated reason by a PoB-gap entry. Mutants 6/6; Windows and Linux 351 passed,
  2 skipped; E2E OK. Reason-only lines left: 355 distinct.
- 2026-12-13: jewels that change the tree (tree.lua, items.lua, power.lua; tests/test_engine_jewels.py). Cluster
  notables are found and allocated; timeless jewels show conqueredBy (conqueror, seed) on each conquered node with
  PoB's blank separator line dropped, and the conquest line is no longer tagged "no calculation effect". PoB
  allocates a passive that Thread of Hope, Impossible Escape or Intuitive Leap frees on its own, so
  U.allocationPath gives search, passive_info, tree_path, allocate and rank_passives a 1-point cost (they used the
  full tree path). allocated_passives lists grantedByItems (Forbidden Flame + Flesh, anoints). Mutants 16/16;
  Windows and Linux 355 passed, 2 skipped; E2E OK.
- 2026-12-13: item legality (craft.lua, items.lua; tests/test_engine_craft.py). equip_item and get_item return
  craftCheck for rare and magic items: each explicit line is read as one or two mod groups the base can have
  (natural for its influences with level <= item level and weight > 0, essence, veiled, bench crafts for the base
  type), with repeated lines summed as the game shows them, then a bounded search picks the cheapest reading and
  reports prefix/suffix counts against the limits (rares 3/3, jewels 2/2, magic 1/1), values outside every tier, two
  mods of one group, hybrid halves and bench crafts beyond one without the multimod craft. Mutants 21/21;
  Windows and Linux 375 passed, 2 skipped; E2E OK.
- 2026-12-13: craft_rare (rare.lua; tests/test_engine_rare.py). Mod requests in words or mod text become a rare
  that could exist: each request takes the shortest wording carrying its words on the base (natural within the item
  level and influences, bench crafts for the item type as PoB lists them, essence, veiled), the best tier or `tier`,
  rolled at `roll` or at the number in the request; one mod per group, falling back only to the same wording in
  another group (rarity's prefix and suffix), one essence mod, bench crafts last with the multimod craft added for
  a second. Lines carry {range:x} so PoB rolls them; base implicits are included. Skipped requests say why and list
  other wordings; equip=true equips it and what_if accepts it. Mutants 36/36; Windows and Linux 380 passed,
  2 skipped; E2E OK.
- 2026-12-13: rank_item_mods (rare.lua). Starting from the slot's rare (or a blank `base`), each mod family the item
  can still get is added at its best tier (PoB's own explicitModLines + BuildAndParseRaw) and evaluated with the misc
  calculator in the slot (FullDPS always included: PoB's calculator runs it in tree view); results carry gain,
  gainPercent, fits (a free prefix/suffix of that kind) and a request craft_rare reads back (hybrids as "a / b").
  Uniques and empty slots without `base` are refused. Mutants 14/14; Windows and Linux 382 passed, 2 skipped; E2E OK.
- 2026-12-13: build_audit (audit.lua; tests/test_engine_audit.py). One call lists what a build still lacks: 'fix' =
  PoB's warnings (attributes, reservation, gems beyond an item's sockets, missing anoints), elemental resistances
  under their cap (worked out as CalcDefence does, so raised caps count), unspent or overspent passive and ascendancy
  points, empty gear slots (the off-hand only when Weapon 1 is one-handed or a bow), rares that could not exist;
  'consider' = negative chaos resistance, empty flask and allocated jewel slots, and the count of build lines PoB does
  not calculate; 'finished' when nothing needs fixing. The workflow, prompt and instructions end with it.
  Mutants 17/17; Windows and Linux 385 passed, 2 skipped; E2E OK.
- 2026-12-13: magic items in craft_rare (rare.lua). rarity="magic" writes one prefix and one suffix with one bench
  craft (no multimod) and is the only choice for flasks and tinctures, which get Quality 20; rank_item_mods ranks a
  blank flask as magic and reports the item's limits; build_audit's flask hint uses it. README lists build_audit,
  craftCheck, craft_rare and rank_item_mods. Mutants 10/10; Windows and Linux 386 passed, 2 skipped; E2E OK.
- 2026-12-13: enchants in craft_rare and fixes in build_audit (rare.lua, audit.lua). enchants=[...] writes anoint or
  lab enchant lines before the base implicits and counts them in 'Implicits:'. build_audit maps PoB's warnings to a
  'how': attribute requirements -> rank_passives/rank_item_mods on Str/Dex/Int/Omni, missing anoint -> enchants,
  gems beyond sockets -> a longer Sockets line or another slot, reservation -> disable an aura or reservation
  efficiency, cost -> raise the pool or cheaper supports, disabled main skill -> set_main_skill or another weapon.
  Mutants 12/12; Windows and Linux 388 passed, 2 skipped; E2E OK.
- 2026-12-13: rank_supports (supports.lua; tests/test_engine_supports.py). Every support that can apply to a group's
  active skills (calcLib.canGrantedEffectSupportActiveSkill, legacy gems on request) is put in the group, or in place
  of 'replace', and evaluated with the misc calculator, as PoB's gem list sorts by DPS; gains match adding the gem
  exactly. needsWeapon marks supports the weapon disables; sockets/freeSockets count the slot as CalcSetup does
  (U.socketUse), and build_audit suggests rank_supports when the main skill's item has free sockets.
  Mutants 27/27; Windows and Linux 392 passed, 2 skipped; E2E OK.
- 2026-12-13: cluster jewels in craft_rare and search_mods (cluster.lua; tests/test_engine_cluster.py). cluster=
  picks the enchant (exact name first, attribute enchants left out as PoB's crafting pane does) and passives= the
  count; the enchant lines are written as {enchant} implicits, and the enchant's tag plus the tags of mods already
  picked feed GetModSpawnWeight, so only notables that roll with the enchant are found and a small cluster takes one.
  rank_item_mods refuses cluster jewels (their mods count only through allocated passives). rank_supports marks
  trigger supports, whose DPS assumes the trigger condition at the cooldown rate.
  Mutants 24/24; Windows and Linux 396 passed, 2 skipped; E2E OK.
- 2026-12-13: estimates for 11 more lines PoB ignores (hits.lua, reflect.lua; tests/test_engine_hits.py,
  test_engine_reflect.py). Spell Cascade: hits per cast on one large target and the 'more' custom mod for it; Call of
  Steel's increased reflected damage and the impale removal mastery: per-impale damage from PoB's own
  impaleStoredHitAvg x (ImpaleModifier - 1) / ImpaleStacks, paid x n(n+1)/2 for impales staggered at 1..n hits
  left (poedb wording); Steel Spirit: the average of the out and back hits (PoB parses only whole percents, so odd
  values round down and say so); leech from reflect: life per melee hit taken from the flat 'Reflects ... to Melee
  Attackers' lines on equipped items. Reason-only lines 355 -> 344 unique.
  Mutants 21/21 (2 survivors were redundant checks, removed); Windows and Linux 401 passed, 2 skipped; E2E OK.
- 2026-12-13: config models and uptimes for 20 more lines (selfstate.lua, uptime.lua; tests/test_engine_selfstate.py,
  test_engine_uptime.py). Config: socketed hexes reflected to you -> playerCursedWith<Hex> at the skill's level (Bane
  has no option and is listed), Hex Reflection clears hexes but not marks, reflected Blind -> conditionBlinded when
  the main skill blinds or the enemy is Blinded, ailment removal on flask use or warcry clears the set ones, lingering
  consecrated/profane ground and banners (banner and Zealotry needed), Lingering Blade sources with Animate Weapon ->
  animateWeaponLingeringBlade, Vaal Molten Shell -> VaalMoltenShellDamageMitigated at PoB's guard absorb limit.
  Values: Wicked Ward and Wellwater recharge, Cruelty uptime min(1, hits x duration) with an averaged overrideCruelty,
  Feeding Frenzy 1 - (1 - chance)^(minion hits x duration) (poedb chance per hit), Corrupting Fever kept up by the
  main skill's LifePerSecondCost, tincture linger from Mana Burn stacks. The Shackles line is dropped by PoB's
  unique data but kept from imported item text. Reason-only lines 344 -> 324 unique.
  Mutants 49/49 (redundant checks removed); Windows and Linux 415 passed, 2 skipped; E2E OK.
- 2026-12-13: config matcher precision, phantasms and curse auras (matcher.lua, reasons.lua, modelling.lua, events.lua,
  selfstate.lua, uptime.lua; tests/test_engine_matcher.py, test_engine_selfstate.py, test_engine_uptime.py). The
  matcher had counted lines as modelled by options sharing one word ('Have you used a Skill Recently?' for Spectral
  Totems, Burning for Mana Burn, enemy options for lines only about you): an option now needs every word of its label
  in the line itself (qualifiers such as recently/maximum excepted, skill words from the gem name allowed), enemy
  options are refused for lines only about you, 'ss' words keep their s, Mana Burn is one stem. Those lines now show
  their reason category. New models: Summon Phantasm's phantasms alive as a Poisson count capped at PoB's maximum
  from the skill's or its minions' hits (custom mod sets PoB's count to the rounded average), curse auras from
  socketed skills on you (Blasphemy-supported hexes -> playerCursedWith<Hex>), Damageable Minions deal/take ramps at
  their maximum with the seconds to reach it, Retaliation added damage rewritten to PoB's wording, Lucky enemy
  lightning hits. Reason-only lines 324 -> 387 unique: the rise is the removed false matches, not lost models.
  Mutants 37/37 (5 survivors killed by new checks); Windows and Linux 421 passed, 2 skipped; E2E OK.
- 2026-12-13: life recovered as Fortification expires (uptime.lua; tests/test_engine_uptime.py). poedb: Fortification
  lasts 6 seconds, so the stacks held above PoB's minimum (RemovableFortification) are lost at held / FortifyDuration
  per second; the Fortify mastery's life per stack lost is added as regeneration (PoB then applies regeneration rate
  modifiers, which the how text says). Reason-only lines 387 -> 386 unique.
  Mutants 5/5; Windows and Linux 422 passed, 2 skipped.
- 2026-12-13: Cast on Frostbolt and Fissure's weapons (counts.lua, rules.lua; tests/test_engine_counts.py,
  test_engine_rules.py). Of the 63 lines the matcher fix left without config, only Ice Nova of Frostbolts' and Vortex
  of Projection's 'Cast on Frostbolt?' options were right: an estimate now sets them once Frostbolt is in the build
  (overlapping novas are not counted, as the how text says). Fissure's 'only Axes, Maces, Sceptres or Staves' has no
  weapon types in PoB, so it still calculates a supported Leap Slam with a sword: a rule check names those skills,
  allowing the weapons of the Fissure it triggers (unarmed included). The trap and mine 'Melee Weapons' lines stay
  reasons: PoB's stat is 'disable if melee attack' and it keeps Blade Trap with a dagger, so the rule is ambiguous.
  Reason-only lines 386 -> 383 unique. Mutants 8/8; Windows and Linux 425 passed, 2 skipped.
- 2026-12-13: Eternal and Guardian's Blessing rules (rules.lua; tests/test_engine_rules.py). PoB maps neither
  restriction: Eternal Blessing's aura disables your other mana reservations (the check lists the enabled skills
  that still reserve mana), and Guardian's Blessing auras apply only with a supported minion skill in the group (its
  minion half is a separate grant with its own stat; the check lists auras without one). Every copy of a skill counts.
  Reason-only lines 383 -> 381 unique. Mutants 6/6 (2 redundant checks removed); Windows and Linux 427 passed,
  2 skipped.
- 2026-12-13: Delirious bloodline's 'That didn't happen!' (rules.lua, events.lua; tests/test_engine_rules.py,
  test_engine_events.py). Its jewel line is a rule check: jewels in allocated tree sockets that are not cluster,
  Passage (the 'Passage' line, e.g. Intuitive Leap) or Mycelium (Blightcore base) have no effect, while PoB still
  applies them. Its delayed loss (40% of each hit's damage again as Life 4 seconds later) is a static estimate: life
  lost is 1.4 x the hit damage PoB shows over spans longer than 4 seconds; PoB's maximum hit stays right.
  Reason-only lines 381 -> 379 unique. Mutants 5/5; Windows and Linux 429 passed, 2 skipped.
- 2026-12-13: lines that happen when an enemy hits you, from PoB's enemy model (uptime.lua, estimates.lua;
  tests/test_engine_uptime.py). Hits taken per second are one enemy attack or cast per enemySkillTime, less each
  damage category's chance not to be hit; whether blocked hits count is not documented, so both ends are reported.
  Dreadmaidens' Sacrament: flask uptime from its charges per hit with PoB's own gain, cost and duration arithmetic.
  Lesson of the Seasons: Bark lost to spell hits against Barkskin's 2 Bark per second (poedb); a spell-only enemy
  acting at most twice a second leaves between maximum - spell hits per second and maximum Bark, faster unblocked
  spell hits than regrowth sets barkskinStacks 0. The flask lookup is shared as U.equippedFlaskWith.
  Reason-only lines 379 -> 377 unique. Mutants 26/26 (two redundant branches removed); Windows and Linux 431 passed, 2 skipped.
- 2026-12-13: Cruel Retort's guaranteed critical strike on every fourth Retaliation skill (hits.lua;
  tests/test_engine_hits.py). With a Retaliation main skill as the only one used, a quarter of its uses crit for
  sure and the rest roll PoB's crit chance: hit damage multiplier (0.25 x CritMultiplier + 0.75 x CritEffect) /
  CritEffect, the same averaging PoB uses for Spell Echo's final repeat; crit-dependent ailments are not raised.
  Reason-only lines 377 -> 376 unique. Mutants 8/8; Windows and Linux 432 passed, 2 skipped.
- 2026-12-13: Summon Raging Spirit's quality chance to summon an extra minion (counts.lua;
  tests/test_engine_counts.py). Casting without pause at PoB's cast rate, each cast summons 1 + chance spirits that
  last the skill's duration, so the spirits alive are casts x spirits per cast x duration up to PoB's limit (the
  model Dominated Sentinels already uses), with PoB's DPS per spirit; fewer are alive between casts.
  Reason-only lines 376 -> 375 unique. Mutants 7/7; Windows and Linux 433 passed, 2 skipped.
- 2026-12-13: From Dust's skeletons (uptime.lua, counts.lua; tests/test_engine_uptime.py). PoB applies neither
  line (skeletons per cast, an added cooldown), so both lines share one estimate from the active item list (the
  selected variant only): casting without pause at the slower of cast time and cooldown keeps per cast / interval x
  duration skeletons alive up to PoB's limit, with casts to reach the limit and PoB's DPS per skeleton. It replaces
  the counts.lua estimate that suggested a gem count, which ignored the skeleton limit.
  Reason-only lines 375 -> 374 unique. Mutants 10/10; Windows and Linux 434 passed, 2 skipped.
- 2026-12-13: Uniques sharing a title, and Combat Focus (util.lua, items.lua, data.lua, coverage.lua, matcher.lua,
  hits.lua, counts.lua; tests/test_engine_data.py, test_engine_hits.py, test_engine_coverage.py). PoB's byTitle keeps
  one unique per title, which hid 7 (Combat Focus, Grand Spectrum, Doryani's Delusion, Stormblood) from equip_unique,
  search, coverage and the matcher; U.uniques() lists every one, naming shared titles 'Title, Base', and equip_unique
  asks for the base instead of picking one. Combat Focus's 'cannot choose' line: PoB already totals the attributes on
  every passive in radius (the game's rule since 2.6.0), so the estimate averages PoB's DPS of the same kind of part
  over the elements left (equal chance), flags a selected banned part, and says when the jewel is under 40, over its
  limit, or the skill is Prismatic Burst (weighted by attributes, no formula given). U.partOutput is shared with
  counts.lua. Reason-only lines 374 -> 373 unique. Mutants 28/28; Windows and Linux 437 passed, 2 skipped.
- 2026-12-14: Traps and mines used again, and honest reasons for lines PoB never simulates (hits.lua, reasons.lua;
  tests/test_engine_hits.py, test_engine_matcher.py, test_engine_verification.py). A trap triggering, or a mine
  detonating, an additional time repeats the use at PoB's damage, so the estimate scales the main trap or mine skill's
  hit DPS by 1 + chance (ailments from the repeats are not counted). Config-only lines whose hints were wrong now carry
  a 'not simulated', 'non-combat' or 'applied elsewhere' reason and no config: stuns on you from only some hits and
  stun-triggered recovery (PoB keeps one stun avoidance chance), kills that shatter or destroy the corpse, enemy leech
  from you and enemy spell suppression, Desecrated Ground on block, Burning Hoofprints, chill immunity after a chill,
  chests, Covetous Dark's modifier steal, beam length, Nova target location, Tornado hit by projectiles, and trap
  throwing speed on Lightning Spire and Seismic Trap frequency (PoB's skill code already scales it). On-kill
  explosions stay out: PoB does simulate explosions (ExplodeMod). Config-only lines 783 -> 741 unique; in a 50-line
  sample about 2% of the remaining hints are wrong and 18% weak (the trigger, not the effect). Reason-only lines
  373 -> 407 unique. The removed hints were counted as models, so the coverage floor in test_engine_verification.py
  drops from 0.5 to 0.45 of ignored lines with a model (now about 48%); a mutant adding an over-broad reason still
  breaks it. Mutants 34/35 (1 equivalent); Windows and Linux 439 passed, 2 skipped.
- PENDING (guard-protected canonical map, needs Lead/human edit): section 1 commands -> setup
  `python -m venv .venv && .venv/Scripts/python -m pip install -e ".[dev]" && .venv/Scripts/python -m pob_mcp setup`,
  tests `.venv/Scripts/python -m pytest -q`, smoke `.venv/Scripts/python -m pob_mcp selftest`; exemplars
  `src/pob_mcp/lua/api/config.lua`, `src/pob_mcp/toolset_calc_data.py`, `tests/test_engine_calc.py`; deltas: PoB pinned by
  `paths.POB_TESTED_REF`, one Lua worker thread, Lua writes only under POB_MCP_HOME, never a raw-Lua tool, network via
  `net.fetch` allow-list only, pytest `-p no:faulthandler` (LuaJIT SEH noise), Lua files <= 400 lines.
