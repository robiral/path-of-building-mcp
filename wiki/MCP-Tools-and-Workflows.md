# MCP Tools and Workflows

`pob-mcp` exposes 69 MCP tools across 5 toolsets, 4 built-in workflow prompts (`create_build`, `minmax_build`, `improve_build`, `review_build`), and 21 bundled guides at `pob://guides` / `pob://guides/{topic}`.

## Tool Reference by Toolset

### Build Lifecycle & Persistence (`toolset_build`, 18 tools)
- `new_build`, `list_classes`, `build_info`, `build_audit`, `set_character`, `notes`
- `load_build` — Accepts share codes, XML, saved build names, `pob://` links, or URLs (`pobb.in`, `pob.codes`, `poe.ninja`, `maxroll`, `pastebin`, `rentry`, `poedb`).
- `export_build`, `save_build`, `list_saved_builds`, `import_character_json`
- `loadouts` (list passive trees, item, skill and config sets; pass ids to switch) and `manage_loadouts` — PoB Loadouts: `action="list" | "create" | "switch" | "rename" | "delete"`; `create` copies the active loadout or `copy_from`, or starts `blank`. Use one loadout per leveling stage; all loadouts are saved in the same build code.
- `undo`, `history`, `snapshot`, `restore_snapshot`, `compare_snapshot`

### Passive Tree & Items (`toolset_tree_items`, 17 tools)
- `search_passives`, `passive_info`, `allocate_passives` (shortest-path allocation), `deallocate_passives`, `set_mastery`, `allocated_passives`, `reset_tree`, `export_tree_url`, `import_tree_url`
- `equip_item` (PoB or in-game text, tree jewels, cluster jewels, with `craftCheck` validation), `craft_rare`, `rank_item_mods`, `equip_unique`, `list_items`, `get_item`, `remove_item`, `set_flask_active`

### Skills & Configuration (`toolset_skills_config`, 13 tools)
- `list_skills`, `search_gems`, `gem_info`, `add_skill_group`, `update_skill_group`, `rank_supports`, `remove_skill_group`, `set_main_skill` (parts, stages, minions), `add_spectre`, `full_dps`
- `search_config`, `set_config`, `custom_mods`

### Calculations, Coverage & Reference Data (`toolset_calc_data`, 17 tools)
- `get_stats`, `explain_stat` (hover/composed breakdown with number check), `calc_sections` (Calcs-tab rows and breakdowns), `mod_sources`, `parse_mod`
- `what_if` (allow-listed mutation + re-measure + automatic revert), `rank_passives`, `compare_items`
- `unsupported_mechanics` — Surfaces passive, ascendancy, mastery, unique, and gem lines PoB ignores along with suggested models.
- `search_uniques`, `search_bases`, `search_mods`, `search_enchantments`, `search_anoints`
- `guide`, `poedb_search`, `poedb_page`

### Live Prices (`toolset_prices`, 4 tools)
Call `league_info` first in every pricing session.
- `league_info` — The league prices use (the trade site's current challenge league, or `POB_MCP_LEAGUE`), every trade league, the patch PoB models, and a warning when they differ.
- `price_check` — poe.ninja listing-based estimates (chaos and divines) for uniques, gems by level/quality/corruption, Viscera and currency, plus the Divine rate. `lowConfidence` flags thin listings.
- `trade_search` — Cheapest official trade listings from mod lines, pseudo totals or item text; each result carries `itemText` for `what_if` / `compare_items`. Seller account names and whispers (character names) are omitted.
- `price_build` — Estimated cost of the build or of one `loadout`, with an unpriced list; `include_rares=true` also prices rares through trade searches (rate limited).

## Mutation Responses, Resources & Prompts

- Every mutating tool returns `statChanges` (`before -> after`) and, when the main skill is disabled, `mainSkillProblem` identifying the conflicting gem/weapon restriction.
- **Resources:** `pob://guides`, `pob://guides/{topic}`, `pob://build/summary`.
- **Mechanics guides (10):** `ailments`, `buffs`, `config`, `damage`, `defences`, `items`, `modifiers`, `skills`, `tree`, `workflow`.
- **Game-context guides (11):** `archetypes`, `progression`, `economy`, `endgame`, `improve`, `layering`, `triggers`, `minions`, `scaling`, `covens`, `gear`.

### Prompts

| Prompt | Arguments | What it does |
|---|---|---|
| `create_build` | `goal`, `budget="league start"`, `league="current"` | Plans a build from PoB's numbers: skill shortlist, endgame version, staged leveling loadouts, live-priced gear within the budget. |
| `minmax_build` | `ascendancy=""`, `skill=""`, `budget="league start"`, `league="current"` | Shoots out ascendancy + skill pairs (or takes a fixed pair), then stages loadouts and spends a live-priced budget by DPS + EHP gain per chaos. |
| `improve_build` | `focus=""`, `budget=""`, `content=""` | Improves the loaded build; with no focus it inspects the build and asks one question from the `guide('improve')` menu. |
| `review_build` | `focus="overall"` | Audits the loaded build for weaknesses and proves each recommendation with `what_if`. |
