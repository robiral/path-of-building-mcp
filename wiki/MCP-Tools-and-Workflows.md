# MCP Tools and Workflows

`pob-mcp` exposes 85 MCP tools across 7 toolsets, 4 built-in workflow prompts (`create_build`, `minmax_build`, `improve_build`, `review_build`), and 24 bundled guides at `pob://guides` / `pob://guides/{topic}`.

## Tool Reference by Toolset

### Build Lifecycle & Persistence (`toolset_build`, 18 tools)
- `new_build`, `list_classes`, `build_info`, `build_audit` (`fix` and `consider` checks: ignored slots, jewels in unallocated sockets, Animate Guardian on the player's item set, Eldritch Battery without ES, accuracy, trigger rates, ailment mitigation, red-map floors), `set_character`, `notes`
- `load_build` — Accepts share codes, XML, saved build names, `pob://` links, or URLs (`pobb.in`, `pob.codes`, `poe.ninja`, `maxroll`, `pastebin`, `rentry`, `poedb`).
- `export_build`, `save_build`, `list_saved_builds`, `import_character_json`
- `loadouts` (list passive trees, item, skill and config sets; pass ids to switch) and `manage_loadouts` — PoB Loadouts: `action="list" | "create" | "switch" | "rename" | "delete"`; `create` copies the active loadout or `copy_from`, or starts `blank`. Use one loadout per leveling stage; all loadouts are saved in the same build code.
- `undo`, `history`, `snapshot`, `restore_snapshot`, `compare_snapshot`

### Passive Tree & Items (`toolset_tree_items`, 19 tools)
- `search_passives`, `passive_info`, `allocate_passives` (shortest-path allocation), `deallocate_passives`, `set_mastery`, `allocated_passives` (with tattoo and runegraft `overrides`), `reset_tree`, `export_tree_url`, `import_tree_url`
- `search_tattoos`, `set_tattoo` — Tattoos and Runegrafts that fit a node, and placing or removing one.
- `equip_item` (PoB or in-game text, tree jewels, cluster jewels, `slot="auto-socket"`, with `craftCheck` validation), `craft_rare` (`crafted:`, `essence:`, `veiled:` and `beastcraft:` requests, `sockets`, `eldritch`, `corrupted_implicits`), `rank_item_mods`, `equip_unique` (`seed`, `foulborn`, `vestigial`, `anoint`), `list_items`, `get_item`, `remove_item`, `set_flask_active`

### Items, Minion Sets & Party (`toolset_items_extra`, 7 tools)
- `minion_item_set` — Animate Guardian item sets: list, create, equip, unequip and assign, keeping loadouts.
- `weapon_swap`, `modify_item` (anoint, quality, sockets, eldritch and corrupted implicits, bench craft, Foulborn, timeless seed, line removal), `jewel_sockets` (cheapest sockets first)
- `search_viscera`, `equip_viscera` — 3.30 Wickerman Viscera.
- `party_buffs` — A party member's auras, curses, warcries, links and enemy conditions from their build or raw text.

### Skills & Configuration (`toolset_skills_config`, 13 tools)
- `list_skills`, `search_gems` (`kind`: exceptional, transfigured, awakened, vaal, imbuable, imbued_only), `gem_info`, `add_skill_group`, `update_skill_group` (both take `imbued_support`), `rank_supports`, `remove_skill_group`, `set_main_skill` (parts, stages, minions, `minion_item_set`), `add_spectre`, `full_dps`
- `search_config`, `set_config`, `custom_mods`

### Calculations, Coverage & Reference Data (`toolset_calc_data`, 17 tools)
- `get_stats`, `explain_stat` (hover/composed breakdown with number check), `calc_sections` (Calcs-tab rows and breakdowns), `mod_sources`, `parse_mod`
- `what_if` (allow-listed mutation + re-measure + automatic revert; also runs `set_tattoo`, `minion_item_set`, `equip_viscera`, `modify_item`, `weapon_swap` and `party_buffs`), `rank_passives`, `compare_items` (several `stats` in one call)
- `unsupported_mechanics` — Surfaces passive, ascendancy, mastery, unique, item and gem lines PoB ignores (with `scope="build"`, imbued supports too) along with suggested models.
- `search_uniques`, `search_bases`, `search_mods`, `search_enchantments`, `search_anoints`
- `guide`, `poedb_search` (`query=""` with a `category` lists that category), `poedb_page`

### PoB-Backed Rankers (`toolset_rank`, 7 tools)
- `rank_masteries`, `rank_anoints`, `rank_gems` (auras, heralds, curses, guards, warcries), `rank_cluster_notables`, `rank_uniques`, `rank_pantheons`, `rank_tattoos` — each ranks options by the stat change PoB calculates for the current build.

### Live Prices (`toolset_prices`, 4 tools)
Call `league_info` first in every pricing session.
- `league_info` — The league prices use (the trade site's current challenge league, or `POB_MCP_LEAGUE`), every trade league, the patch PoB models, and a warning when they differ.
- `price_check` — poe.ninja listing-based estimates (chaos and divines) for uniques, gems by level/quality/corruption, Viscera and currency, plus the Divine rate. `lowConfidence` flags thin listings.
- `trade_search` — Cheapest official trade listings from mod lines, pseudo totals or item text; each result carries `itemText` for `what_if` / `compare_items`, and `rank_stat` with `slot` adds `statDelta` and `statDeltaPerDivine` from one PoB comparison. Seller account names and whispers (character names) are omitted.
- `price_build` — Estimated cost of the build or of one `loadout`, plus an `item_set` such as an Animate Guardian set, anoint oils and tattoos, with an unpriced list; rares are left out unless `include_rares=true` (trade searches, rate limited). Weapon swap and hidden Graft slots are reported in `excludedSlots`.

## Mutation Responses, Resources & Prompts

- Every mutating tool returns `statChanges` (`before -> after`) and, when the main skill is disabled, `mainSkillProblem` identifying the conflicting gem/weapon restriction.
- **Resources:** `pob://guides`, `pob://guides/{topic}`, `pob://build/summary`.
- **Mechanics guides (10):** `ailments`, `buffs`, `config`, `damage`, `defences`, `items`, `modifiers`, `skills`, `tree`, `workflow`.
- **Game-context guides (14):** `archetypes`, `progression`, `economy`, `endgame`, `improve`, `layering`, `triggers`, `minions`, `scaling`, `covens`, `gear`, `crafting`, `bossing`, `stacking`.

### Prompts

| Prompt | Arguments | What it does |
|---|---|---|
| `create_build` | `goal`, `budget="league start"`, `league="current"` | Plans a build from PoB's numbers: skill shortlist, endgame version, staged leveling loadouts, live-priced gear within the budget (an SSF goal swaps live pricing for `guide('economy')` and `guide('crafting')`). |
| `minmax_build` | `ascendancy=""`, `skill=""`, `budget="league start"`, `league="current"` | Shoots out ascendancy + skill pairs (saving each candidate), or takes a fixed pair, then stages loadouts and spends a live-priced budget by DPS + EHP gain per chaos. |
| `improve_build` | `focus=""`, `budget=""`, `content=""` | Improves the loaded build; with no focus it inspects the build and asks one question from the `guide('improve')` menu. |
| `review_build` | `focus="overall"`, `budget=""`, `content=""` | Audits the loaded build with `build_audit`, `full_dps` and `unsupported_mechanics` against `guide('endgame')` and `guide('bossing')` thresholds, and proves each recommendation with `what_if`. |
