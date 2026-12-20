# Changelog

All notable changes to `pob-mcp` are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Live pricing toolset (`toolset_prices`): `league_info` (league in use, every trade league, the patch PoB models and a warning when they differ), `price_check` (poe.ninja listing-based estimates for uniques, gems by level/quality/corruption, Viscera and currency, plus the Divine rate), `trade_search` (cheapest official trade listings from mod lines, pseudo totals or item text, with `itemText` for `what_if`/`compare_items`), and `price_build` (cost of the build or one loadout, with an unpriced list).
- `POB_MCP_LEAGUE` environment variable to price against a specific trade league instead of the current challenge league, with strict league-name resolution.
- PoB Loadouts through `manage_loadouts` (list, create by copying or blank, switch, rename, delete), saved in the build code, for one loadout per leveling stage.
- Five game-context guides (`archetypes`, `progression`, `economy`, `endgame`, `improve`), for 15 bundled guides, and the `minmax_build` and `improve_build` prompts; `create_build` now defaults to `budget="league start"` and plans staged, live-priced loadouts.
- Every unique that shares a title with another (Combat Focus, Grand Spectrum, Doryani's Delusion, Stormblood) is listed as `Title, Base`, and Combat Focus's "cannot choose" line averages Prismatic skill DPS over the elements left.
- Estimates for traps triggering and mines detonating an additional time (hit DPS times 1 + chance), an explanation for the legacy Hazardous Research wording PoB ignores, and `not simulated` / `non-combat` / `applied elsewhere` reasons for config-only lines PoB never models.

### Changed
- 69 MCP tools across 5 toolsets and 4 prompts (`create_build`, `minmax_build`, `improve_build`, `review_build`).
- Packaging: single-sourced version from `pob_mcp.__version__`, PEP 639 license metadata (`hatchling>=1.27`), project URLs and classifiers, and an sdist limited to `src`, `tests` and top-level docs.
- CI: read-only `contents` permission and a Python 3.10 unit job that builds the wheel and sdist and checks the bundled Lua and guide files are packaged.

### Fixed
- `price_check` gem filters (`gem_level`, `gem_quality`, `corrupted`) only narrow gem rows instead of hiding other item types.
- Network hardening: poe.ninja requests are confined to `/poe1/api/economy/`, `www.pathofexile.com` to `/api/trade/`, the only `POST` is a trade search to `/api/trade/search/`, every redirect hop is re-checked, no cookies or credentials are sent, and trade results omit seller account names and whispers.
- `tools/sync_github_wiki.py` removes wiki pages that no longer exist under `wiki/`.

## [0.1.0] - 2026-12-14

### Added
- Headless Path of Building Community (PoE1 `v2.69.1`) LuaJIT calculation engine host with `serve`, `setup`, `doctor`, and `selftest` CLI subcommands.
- Full build lifecycle, share-code/URL/XML import, build export/save, loadouts, notes, character JSON import, and `build_audit`.
- Reversible editing with `undo`, `history`, `snapshot`, `restore_snapshot`, and `compare_snapshot`, plus `statChanges` and `mainSkillProblem` reporting on mutations.
- Passive tree pathing (`allocate_passives` shortest path, `deallocate_passives`, masteries, `rank_passives`), item crafting (`craft_rare`, `equip_item`, `equip_unique`, `rank_item_mods`), and skill/configuration tools (`rank_supports`, `full_dps`, `add_spectre`, `search_config`, `custom_mods`).
- Number-verified calculation explanations (`explain_stat`, `calc_sections`, `mod_sources`, `parse_mod`, `what_if`), `unsupported_mechanics`, `poedb_search`/`poedb_page`, and 10 bundled mechanics guides (`pob://guides/{topic}`), plus `create_build` and `review_build` prompts.
- Community documentation (`LICENSE`, `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, issue/PR templates, and `wiki/`).

[Unreleased]: https://github.com/robiral/path-of-building-mcp/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/robiral/path-of-building-mcp/releases/tag/v0.1.0
