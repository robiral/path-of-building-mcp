# MCP Tools and Workflows

`pob-mcp` exposes 64 MCP tools across four toolsets, 2 built-in workflow prompts (`create_build`, `review_build`), and bundled mechanics guides at `pob://guides` / `pob://guides/{topic}`.

## Tool Reference by Category

### Build Lifecycle & Persistence (`toolset_build`)
- `new_build`, `list_classes`, `build_info`, `build_audit`, `set_character`, `loadouts`, `notes`
- `load_build` — Accepts share codes, XML, saved build names, `pob://` links, or URLs (`pobb.in`, `pob.codes`, `poe.ninja`, `maxroll`, `pastebin`, `rentry`, `poedb`).
- `export_build`, `save_build`, `list_saved_builds`, `import_character_json`
- `undo`, `history`, `snapshot`, `restore_snapshot`, `compare_snapshot`

### Passive Tree & Items (`toolset_tree_items`)
- `search_passives`, `passive_info`, `allocate_passives` (shortest-path allocation), `deallocate_passives`, `set_mastery`, `allocated_passives`, `reset_tree`, `export_tree_url`, `import_tree_url`
- `equip_item` (PoB or in-game text, tree jewels, cluster jewels, with `craftCheck` validation), `craft_rare`, `rank_item_mods`, `equip_unique`, `list_items`, `get_item`, `remove_item`, `set_flask_active`

### Skills & Configuration (`toolset_skills_config`)
- `list_skills`, `search_gems`, `gem_info`, `add_skill_group`, `update_skill_group`, `rank_supports`, `remove_skill_group`, `set_main_skill` (parts, stages, minions), `add_spectre`, `full_dps`
- `search_config`, `set_config`, `custom_mods`

### Calculations, Coverage & Reference Data (`toolset_calc_data`)
- `get_stats`, `explain_stat` (hover/composed breakdown with number check), `calc_sections` (Calcs-tab rows and breakdowns), `mod_sources`, `parse_mod`
- `what_if` (allow-listed mutation + re-measure + automatic revert), `rank_passives`, `compare_items`
- `unsupported_mechanics` — Surfaces passive, ascendancy, mastery, unique, and gem lines PoB ignores along with suggested models.
- `search_uniques`, `search_bases`, `search_mods`, `search_enchantments`, `search_anoints`
- `guide`, `poedb_search`, `poedb_page`

## Mutation Responses, Resources & Prompts

- Every mutating tool returns `statChanges` (`before -> after`) and, when the main skill is disabled, `mainSkillProblem` identifying the conflicting gem/weapon restriction.
- **Resources:** `pob://guides`, `pob://guides/{topic}` (`ailments`, `buffs`, `config`, `damage`, `defences`, `items`, `modifiers`, `skills`, `tree`, `workflow`), `pob://build/summary`.
- **Prompts:** `create_build(goal, budget="any", league="current")`, `review_build(focus="overall")`.
