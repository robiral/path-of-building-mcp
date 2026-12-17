# pob-mcp Wiki

Welcome to the **pob-mcp** wiki — documentation for running the [Path of Building Community](https://pathofbuilding.community/) calculation engine headlessly over the Model Context Protocol (MCP) for Path of Exile 1.

`pob-mcp` executes PoB's real Lua calculation code in-process via LuaJIT ([lupa](https://github.com/scoder/lupa)), so builds round-trip with the desktop app through share codes and saved `.xml` files without reimplementing game math.

## Pages

- **[Installation and Setup](Installation-and-Setup)** — Python install, `pob-mcp setup` (`v2.69.1`), environment variables, `doctor`, `selftest`, and MCP client configuration.
- **[MCP Tools and Workflows](MCP-Tools-and-Workflows)** — Complete map of the 64 MCP tools, `pob://guides/*` resources, and `create_build` / `review_build` prompts.
- **[Architecture and Sandbox](Architecture-and-Sandbox)** — Single-thread LuaJIT isolation, `luasyntax.py` down-levelling, `what_if` allow-listing, and `statChanges` / snapshot semantics.
- **[Troubleshooting and Testing](Troubleshooting-and-Testing)** — Source discovery vs. desktop installs, offline vs. live/full-sweep test suites, and hygiene checks.

## Key Links

- [Repository README](https://github.com/robiral/path-of-building-mcp/blob/main/README.md)
- [Contributing Guide](https://github.com/robiral/path-of-building-mcp/blob/main/CONTRIBUTING.md)
- [Security Policy](https://github.com/robiral/path-of-building-mcp/blob/main/SECURITY.md)
- [MIT License](https://github.com/robiral/path-of-building-mcp/blob/main/LICENSE)
