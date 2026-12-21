# pob-mcp

An MCP server that runs the real [Path of Building Community](https://pathofbuilding.community/) calculation
engine headlessly, so an LLM can inspect and create Path of Exile 1 builds with exact numbers:
passive tree, items, gems, configuration, every calculated stat and PoB's own breakdown of how it was computed.

PoB's Lua code runs in-process (LuaJIT via [lupa](https://github.com/scoder/lupa)). The server does not
reimplement the game math; it calls the same functions the desktop app uses. Builds round-trip with the
desktop app through share codes and saved `.xml` files.

## Install

Requirements: Python 3.10+ and git.

```sh
pip install -e .            # or: uv pip install -e .
pob-mcp setup               # shallow-clones PoB Community v2.69.1 into ~/.pob-mcp/PathOfBuilding
pob-mcp doctor              # shows the PoB source, data and builds folders it found
pob-mcp selftest            # boots the engine and calculates a sample build
```

PoB source lookup order: `POB_PATH`, `vendor/PathOfBuilding` in this repo, then `~/.pob-mcp/PathOfBuilding`.
A desktop PoB *installation* is never used directly: it self-updates and owns your settings.

| Variable | Meaning |
|---|---|
| `POB_PATH` | Path to a PoB Community source checkout |
| `POB_MCP_HOME` | Data folder (default `~/.pob-mcp`); the only folder the Lua engine may write to |
| `POB_BUILDS_DIR` | Where `save_build` writes (default: `Documents/Path of Building/Builds` if it exists) |
| `POB_MCP_LEAGUE` | Trade league for prices (e.g. `Hardcore Covens`, `Standard`); default: the trade site's current challenge league |

## Connect a client

Any MCP client (Claude Desktop, Claude Code, Cursor, ...), with `pob-mcp` installed on `PATH`:

```json
{ "mcpServers": { "path-of-building": { "command": "pob-mcp", "args": ["serve"] } } }
```

Or point `command` at the environment's interpreter with `"args": ["-m", "pob_mcp", "serve"]`. This repo's
`.mcp.json` does that for a local `.venv` on Windows (use `.venv/bin/python` on macOS/Linux).

## What the model can do

85 MCP tools across 7 toolsets, 4 prompts and 24 bundled guides.

| Area | Tools |
|---|---|
| Build lifecycle | `new_build`, `load_build` (code, XML, pobb.in / pob.codes / poe.ninja / maxroll / pastebin / rentry / poedb URL or `pob://` link, saved build), `export_build`, `save_build`, `list_saved_builds`, `set_character`, `loadouts`, `manage_loadouts` (PoB Loadouts: create by copying or blank, switch, rename, delete; one per leveling stage, saved in the build code), `notes`, `import_character_json`, `build_info`, `build_audit` (what is still missing: resistances, points, gear, warnings, Animate Guardian on your own item set, accuracy, trigger rates, ailment and red-map floors), `list_classes` |
| History | `undo`, `history`, `snapshot`, `restore_snapshot`, `compare_snapshot` |
| Passive tree | `search_passives`, `passive_info`, `allocate_passives` (shortest path), `deallocate_passives`, `set_mastery`, `allocated_passives`, `reset_tree`, `export_tree_url`, `import_tree_url`, `search_tattoos`, `set_tattoo` (Tattoos and Runegrafts) |
| Items | `equip_item` (PoB or in-game text, jewels into tree sockets, cluster jewels; rares and magic items get a `craftCheck` of whether their mods could exist), `craft_rare` (rares, magic items and flasks from mod requests with real tiers, beastcrafts, sockets, eldritch and corrupted implicits), `rank_item_mods` (which mods raise a stat most in a slot), `equip_unique` (timeless seed, Foulborn, vestigial, anoint), `modify_item` (edit an equipped item in place), `jewel_sockets`, `list_items`, `get_item`, `remove_item`, `set_flask_active`, `weapon_swap` |
| 3.30 and minions | `search_viscera`, `equip_viscera` (Wickerman Viscera), `minion_item_set` (Animate Guardian item sets), `party_buffs` (a party member's auras, curses and links) |
| Skills | `list_skills`, `search_gems`, `gem_info`, `add_skill_group` (with `imbued_support`), `rank_supports`, `update_skill_group`, `remove_skill_group`, `set_main_skill` (parts, stages, minions), `add_spectre`, `full_dps` |
| Configuration | `search_config` (with relevance to the current build), `set_config`, `custom_mods` |
| Math | `get_stats`, `explain_stat` (PoB's hover breakdown, plus composed breakdowns for summed stats, with a `check` that the shown math reproduces the value), `calc_sections` (every Calcs-tab row, value and cell breakdown, also checked), `mod_sources`, `parse_mod`, `what_if` (apply + measure + revert), `rank_passives` (per-point node value), `compare_items` (several stats at once) |
| Rankers | `rank_masteries`, `rank_anoints`, `rank_gems` (auras, heralds, curses, guards, warcries), `rank_cluster_notables`, `rank_uniques`, `rank_pantheons`, `rank_tattoos`, all scored by PoB's own calculator |
| Coverage | `unsupported_mechanics` (every passive, ascendancy, mastery, unique and gem line PoB ignores, or just the current build's, each with a suggested model: matching config options and a parseable condition-free custom mod, or why the line is outside PoB's calculations) |
| Game data | `search_uniques`, `search_bases`, `search_mods` (tiers, ilvl, spawn weights, crafted, essence, veiled, influenced), `search_enchantments`, `search_anoints` |
| Knowledge | `guide`: mechanics (workflow, damage, defences, ailments, buffs, items, tree, skills, config, modifiers) and game context for planning (archetypes, progression, economy, endgame, improve, layering, triggers, minions, scaling, covens, gear, crafting, bossing, stacking); `poedb_search`, `poedb_page` |
| Prices | `league_info` (the league prices use, every trade league, the patch PoB models and a warning when they differ), `price_check` (poe.ninja listing-based estimates for uniques, gems by level/quality/corruption, Viscera and currency, plus the Divine rate), `trade_search` (cheapest official trade listings from mod lines, pseudo totals or item text, each with `itemText` for `what_if`/`compare_items`; `rank_stat` ranks them by PoB stat gain per divine), `price_build` (the build's or a loadout's cost, an optional Animate Guardian `item_set`, anoint oils and tattoos, with an unpriced list; rares only with `include_rares=true`) |

Every mutating tool returns `statChanges` (before -> after) and, when the main skill is disabled,
`mainSkillProblem` naming the gem whose weapon restriction excludes the equipped weapon. Resources: `pob://guides`, `pob://guides/{topic}`,
`pob://build/summary`. Prompts: `create_build` (skill choice, budget and a plan per progression stage),
`minmax_build` (ascendancy + skill minmaxed from PoB's numbers: staged leveling loadouts, then the best gear for a
live-priced budget; an SSF goal skips live pricing), `improve_build` (asks what to improve when no focus is given), `review_build` (optional budget and content target).

## Security model

- No tool runs arbitrary Lua or shell commands. `what_if` accepts only an allow-list of mutating tools.
- The embedded Lua state has no `ffi`, C module loaders, `io.popen` or `os.execute`, and cannot write, delete
  or rename files outside `POB_MCP_HOME`; Python attribute access from Lua is blocked.
- Network access is limited to HTTPS GETs to known build-sharing hosts, poedb.tw, poe.ninja's economy API
  (`/poe1/api/economy/`) and the official trade API (`www.pathofexile.com/api/trade/`), with redirect checks,
  timeouts and a size cap (gzip bodies are capped after decompression; a GET that gets 502, 503 or 504 is
  retried once). The only POST allowed is a trade search (`/api/trade/search/`); no cookies or
  credentials are ever sent, and listings omit account and character names. Decompressed build codes are capped
  at 32 MB.
- `save_build` only writes inside the builds folder and refuses to overwrite unless `overwrite=true`.

## Development

```sh
pip install -e ".[dev]"
python -m pytest -q                                          # unit + engine + MCP + stdio tests
python tools/rehab/anti_slop_lint.py --repo . --baseline .rehab-baseline.json
```

Engine tests skip when no PoB source is found. Opt-in extras: `POB_MCP_LIVE_TESTS=1` imports a real pobb.in
build and compares every keystone, notable, ascendancy and bloodline node and mastery effect with poedb's list pages
in both directions (about 75 seconds), and checks one poe.ninja price and one trade search;
`POB_MCP_FULL_SWEEP=1` equips all ~1300 uniques instead of a sample (about 8 minutes).

The suite sweeps every active gem (each sidebar stat must have a breakdown whose math reproduces its value), every
support gem, every keystone, the unique catalogue and 13 build archetypes (every sidebar stat and Calcs cell is
explained and number-checked, including every numeric Calcs cell), allocates the whole passive tree to prove every
parsed modifier reaches the calculation, checks that context-only passives (claw crit, Rage, per-mastery, curse aura)
change numbers only once their context exists, and drives a freshly started stdio server through a build session.
PoB's LuaJIT syntax extensions (`?.`, `+=`, ...) are down-levelled at load time by `src/pob_mcp/luasyntax.py`.

Path of Building Community is © its authors under the MIT licence; it is downloaded by
`pob-mcp setup`, not redistributed here.

## Documentation & Wiki

- [GitHub Wiki](https://github.com/robiral/path-of-building-mcp/wiki) (source markdown in [`wiki/`](https://github.com/robiral/path-of-building-mcp/blob/main/wiki/Home.md))
- [Bundled guides](https://github.com/robiral/path-of-building-mcp/tree/main/src/pob_mcp/knowledge) exposed via `guide(topic)` and `pob://guides`
- [Changelog](https://github.com/robiral/path-of-building-mcp/blob/main/CHANGELOG.md)

## Contributing & Security

- See [CONTRIBUTING.md](https://github.com/robiral/path-of-building-mcp/blob/main/CONTRIBUTING.md) for test suites, hygiene checks, and PR guidelines.
- See [SECURITY.md](https://github.com/robiral/path-of-building-mcp/blob/main/SECURITY.md) for the LuaJIT sandbox model and private vulnerability reporting.
- Participation is governed by our [Code of Conduct](https://github.com/robiral/path-of-building-mcp/blob/main/CODE_OF_CONDUCT.md).

## License

`pob-mcp` is licensed under the [MIT License](https://github.com/robiral/path-of-building-mcp/blob/main/LICENSE).
