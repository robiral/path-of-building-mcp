# pob-mcp Wiki

Welcome to the **pob-mcp** wiki — documentation for running the [Path of Building Community](https://pathofbuilding.community/) calculation engine headlessly over the Model Context Protocol (MCP) for Path of Exile 1.

`pob-mcp` executes PoB's real Lua calculation code in-process via LuaJIT ([lupa](https://github.com/scoder/lupa)), so builds round-trip with the desktop app through share codes and saved `.xml` files without reimplementing game math. Live prices come from poe.ninja and the official trade site.

## Pages

- **[Installation and Setup](Installation-and-Setup)** — Python install, `pob-mcp setup` (`v2.69.1`), environment variables (including `POB_MCP_LEAGUE`), `doctor`, `selftest`, and MCP client configuration.
- **[MCP Tools and Workflows](MCP-Tools-and-Workflows)** — Complete map of the 85 MCP tools across 7 toolsets (including PoB loadouts, 3.30 item, tattoo and party tools, PoB-backed rankers and live pricing), the 24 `pob://guides/*` topics, and the 4 prompts: `create_build`, `minmax_build`, `improve_build`, `review_build`.
- **[Architecture and Sandbox](Architecture-and-Sandbox)** — Single-thread LuaJIT isolation, `luasyntax.py` down-levelling, `what_if` allow-listing, and the HTTPS host and path allow-list (capped gzip, one retry on 502/503/504 GETs) for build sites, poedb, poe.ninja and the trade API.
- **[Troubleshooting and Testing](Troubleshooting-and-Testing)** — Source discovery vs. desktop installs, league and pricing issues, offline vs. live/full-sweep test suites, and hygiene checks.

## Key Links

- [Repository README](https://github.com/robiral/path-of-building-mcp/blob/main/README.md)
- [Changelog](https://github.com/robiral/path-of-building-mcp/blob/main/CHANGELOG.md)
- [Contributing Guide](https://github.com/robiral/path-of-building-mcp/blob/main/CONTRIBUTING.md)
- [Security Policy](https://github.com/robiral/path-of-building-mcp/blob/main/SECURITY.md)
- [MIT License](https://github.com/robiral/path-of-building-mcp/blob/main/LICENSE)
