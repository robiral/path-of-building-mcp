# Changelog

All notable changes to `pob-mcp` are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Patch 3.30 / PoB 2.69.1 tools: `minion_item_set` (Animate Guardian item sets that keep loadouts), `weapon_swap`, `search_viscera` / `equip_viscera`, `search_tattoos` / `set_tattoo` (Tattoos and Runegrafts, reported under `allocated_passives` `overrides`), `modify_item`, `jewel_sockets` (with `slot="auto-socket"`) and `party_buffs`; `add_skill_group` / `update_skill_group` take `imbued_support`, `search_gems` takes `kind`, `craft_rare` takes `beastcraft:` requests, `sockets`, `eldritch` and `corrupted_implicits`, and `equip_unique` takes `seed`, `foulborn`, `vestigial` and `anoint`.
- PoB-backed rankers (`toolset_rank`): `rank_masteries`, `rank_anoints`, `rank_gems`, `rank_cluster_notables`, `rank_uniques`, `rank_pantheons`, `rank_tattoos`; `compare_items` compares several stats in one call, and `build_audit` adds structural `fix` checks and `consider` checks (accuracy, trigger rates, ailments, red-map floors, Animate Guardian on the player's item set).
- Pricing: `trade_search(rank_stat=..., slot=...)` ranks listings by PoB stat gain per divine; `price_build` prices anoint oils, tattoos, runegrafts and an optional `item_set`, routes roll-sensitive and Foulborn uniques to trade with `include_rares`, and lists weapon-swap and hidden Graft slots in `excludedSlots`.
- Guides `crafting`, `bossing` and `stacking`, for 24 bundled guides (10 mechanics, 14 game context).
- `what_if` runs `set_tattoo`, `minion_item_set`, `equip_viscera`, `modify_item`, `weapon_swap` and `party_buffs` (a party `source` is resolved like the tool's), with a test that the Python allow-list equals the Lua one.
- Live pricing toolset (`toolset_prices`): `league_info` (league in use, every trade league, the patch PoB models and a warning when they differ), `price_check` (poe.ninja listing-based estimates for uniques, gems by level/quality/corruption, Viscera and currency, plus the Divine rate), `trade_search` (cheapest official trade listings from mod lines, pseudo totals or item text, with `itemText` for `what_if`/`compare_items`), and `price_build` (cost of the build or one loadout, with an unpriced list).
- `POB_MCP_LEAGUE` environment variable to price against a specific trade league instead of the current challenge league, with strict league-name resolution.
- PoB Loadouts through `manage_loadouts` (list, create by copying or blank, switch, rename, delete), saved in the build code, for one loadout per leveling stage.
- Five game-context guides (`archetypes`, `progression`, `economy`, `endgame`, `improve`), for 15 bundled guides, and the `minmax_build` and `improve_build` prompts; `create_build` now defaults to `budget="league start"` and plans staged, live-priced loadouts.
- Six PoB-verified game-context guides (`layering`, `triggers`, `minions`, `scaling`, `covens`, `gear`), for 21 bundled guides covering defence/ailment/reservation/cost-sustain/utility recipes, server-tick trigger/CDR breakpoints, verified Spectre IDs and Animate Guardian rules, conversion/crit/DoT-cap scaling traps, patch 3.27–3.30 Bloodlines/Viscera/Exceptional-Imbued supports/Putrid Seed, and flasks/tinctures/clusters/timeless-unique jewels/anoints/realistic rare crafting.
- Prompt and instruction wiring directing build creation and review flows to `layering`, `triggers`, `minions`, `scaling`, `covens` and `gear`, plus boss-slam hit tables and extra defence/boss configuration variables in `endgame` and `config`.
- Every unique that shares a title with another (Combat Focus, Grand Spectrum, Doryani's Delusion, Stormblood) is listed as `Title, Base`, and Combat Focus's "cannot choose" line averages Prismatic skill DPS over the elements left.
- Estimates for traps triggering and mines detonating an additional time (hit DPS times 1 + chance), an explanation for the legacy Hazardous Research wording PoB ignores, and `not simulated` / `non-combat` / `applied elsewhere` reasons for config-only lines PoB never models.

### Changed
- 85 MCP tools across 7 toolsets and 4 prompts (`create_build`, `minmax_build`, `improve_build`, `review_build`).
- Server instructions start with `league_info`, name all 24 guides and the 3.30 and ranker tools; `create_build` / `minmax_build` gain an SSF branch, `price_build(loadout=..., include_rares=true)`, batched `trade_search(rank_stat=...)` / `compare_items(stats=...)` ranking, saved minmax candidates and `unsupported_mechanics(scope="build")`; `improve_build` mentions `import_character_json` and tracks the budget with `price_build`; `review_build` takes `budget` and `content` and checks `guide('endgame')` and `guide('bossing')` thresholds.
- `poedb_search` `query` defaults to `""`, so a `category` alone lists that category.
- Guides `covens`, `minions`, `endgame`, `crafting`, `gear` and `workflow` name the tools that replaced their "no MCP tool yet" notes.
- Packaging: single-sourced version from `pob_mcp.__version__`, PEP 639 license metadata (`hatchling>=1.27`), project URLs and classifiers, and an sdist limited to `src`, `tests` and top-level docs.
- CI: read-only `contents` permission and a Python 3.10 unit job that builds the wheel and sdist and checks the bundled Lua and guide files are packaged.

### Fixed
- `unsupported_mechanics(scope="build")` scans a group's imbued support, so Constriction's "cannot be Supported by other Supports" line is reported.
- `craftCheck` accepts beastcraft suffixes (Aspect of the Cat and the Pantheon Aspects), so a `craft_rare` with `beastcraft:` is legal.
- `price_build(item_set=...)` labels entries with the set's title and no longer prices tree jewels or a shared item twice.
- `minion_item_set`'s `item_id` reaches the engine as `id`, like `remove_item` and `modify_item`, so it works through `what_if` too.
- Network: gzip responses are decompressed with the size cap enforced on the output, and a `GET` that gets 502, 503 or 504 is retried once.
- Guide inaccuracies verified against PoB v2.69.1 (patch 3.30): Endurance charges grant elemental damage reduction (not resist) in `defences.md`; `Purity of Ice` no longer grants freeze immunity and Pantheon effects (Ralakesh, Abberath, Garukhan, Brine King) are exact in `endgame.md`; crit formula adds flat crit before multipliers and tick cap accounts for repeats/channelling in `damage.md`; reservation uses PoB's staged truncation formula in `skills.md`; `enemyLevel` documents pinnacle/uber defaults in `config.md`; `remove_item` loadout-preservation behavior is updated in `progression.md`; Bloodlines share the 8 ascendancy points in `tree.md`; `Baleful Dominion` -> `Reconstructed Essence`, `Waxen Soul`-gated Blood Shrines, 3.29 keystones/`Unhallowed Rite` and `Immutable Force` repaired across `endgame.md` and `layering.md`; Reliquarian 4 Displays, Assassin rework and unparsed-node caveats in `archetypes.md`; 3-notable cluster recipe, melee-only tinctures and `{exarch}`/`{eater}` implicits in `items.md`; `Progenesis` moved to uber-boss drops and matching-socket `+10%` quality rules clarified in `economy.md` and `progression.md` (plus `Boneshatter` level 28).
- `price_check` gem filters (`gem_level`, `gem_quality`, `corrupted`) only narrow gem rows instead of hiding other item types.
- `price_build(loadout=...)` prices the loadout's items and gems (it returned 0c) without switching loadouts or adding undo history, and uniques with more than 50 poe.ninja variants (Watcher's Eye, Forbidden Flame/Flesh, Impossible Escape) are matched against every variant.
- Trade stat matching tells armour from weapons: on helmets, body armours, gloves, boots and shields only armour, evasion, energy shield, ward and block mods use the `(Local)` stat, so accuracy, attack speed and leech search the global stat (`trade_search` and `price_build(include_rares=true)`).
- A failed mutating tool rolls the build back atomically instead of leaving a half-applied change.
- `save_build` refuses Windows device names (`CON`, `NUL`, `COM1`, ...) and path segments that start or end with a dot or space.
- `import_character_json` accepts JSON objects as well as text and keeps the build's bandit and pantheon when the passive JSON has none, as PoB's own account import does.
- `what_if` rejects unknown argument keys instead of silently ignoring them, and accepts natural camelCase spellings such as `itemId` and `includeInFullDps`.
- The Lua sandbox keeps PoB's `src/` and `runtime/` folders read-only, replaces `os.exit` with an error and refuses precompiled bytecode chunks.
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
