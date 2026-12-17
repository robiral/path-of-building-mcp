# Changelog

All notable changes to `pob-mcp` are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-14

### Added
- Headless Path of Building Community (PoE1 `v2.69.1`) LuaJIT calculation engine host with `serve`, `setup`, `doctor`, and `selftest` CLI subcommands.
- Full build lifecycle, share-code/URL/XML import, build export/save, loadouts, notes, character JSON import, and `build_audit`.
- Reversible editing with `undo`, `history`, `snapshot`, `restore_snapshot`, and `compare_snapshot`, plus `statChanges` and `mainSkillProblem` reporting on mutations.
- Passive tree pathing (`allocate_passives` shortest path, `deallocate_passives`, masteries, `rank_passives`), item crafting (`craft_rare`, `equip_item`, `equip_unique`, `rank_item_mods`), and skill/configuration tools (`rank_supports`, `full_dps`, `add_spectre`, `search_config`, `custom_mods`).
- Number-verified calculation explanations (`explain_stat`, `calc_sections`, `mod_sources`, `parse_mod`, `what_if`), `unsupported_mechanics`, `poedb_search`/`poedb_page`, and 10 bundled mechanics guides (`pob://guides/{topic}`), plus `create_build` and `review_build` prompts.
- Community documentation (`LICENSE`, `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, issue/PR templates, and `wiki/`).
