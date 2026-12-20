# Architecture and Sandbox

## In-Process LuaJIT Engine

- `pob-mcp` executes Path of Building Community's Lua source directly inside Python using LuaJIT (`lupa`) on a single dedicated worker thread (`PobEngine`) with a 64 MiB stack (`LUA_THREAD_STACK`).
- `src/pob_mcp/luasyntax.py` down-levels PoB's LuaJIT syntax extensions (such as `?.` and `+=`) at load time, with caching by file mtime.

## Sandbox Guarantees

- **No arbitrary code or shell execution:** No tool executes arbitrary Lua or OS shell commands; `what_if` strictly accepts an allow-list of mutating tools and automatically reverts after measuring.
- **Restricted Lua runtime:** The embedded Lua state excludes `ffi`, C module loaders, `io.popen`, and `os.execute`, blocks Python attribute access (`_deny_attributes`), and forbids writes, deletes, or renames outside `POB_MCP_HOME`.
- **Safe file and network boundaries:** `save_build` writes only inside `POB_BUILDS_DIR` and refuses to overwrite unless `overwrite=true`. Decompressed share codes are capped at `32 MB` (`MAX_INFLATE` guard), and external HTTPS GET calls are restricted to known build-sharing hosts and `poedb.tw` with redirect, timeout, and response-size checks.
- **Number-checked math explanations:** `explain_stat` and `calc_sections` cross-check PoB's breakdown components against displayed totals rather than approximating formulas in Python.
