# Architecture and Sandbox

## In-Process LuaJIT Engine

- `pob-mcp` executes Path of Building Community's Lua source directly inside Python using LuaJIT (`lupa`) on a single dedicated worker thread (`PobEngine`) with a 64 MiB stack (`LUA_THREAD_STACK`).
- `src/pob_mcp/luasyntax.py` down-levels PoB's LuaJIT syntax extensions (such as `?.` and `+=`) at load time, with caching by file mtime.
- PoB Loadouts (`manage_loadouts`) use PoB's own loadout functions, so every loadout round-trips in the share code and saved `.xml`.

## Sandbox Guarantees

- **No arbitrary code or shell execution:** No tool executes arbitrary Lua or OS shell commands; `what_if` strictly accepts an allow-list of mutating tools (the Python `WHAT_IF_TOOLS` map must equal the Lua `calc_what_if` allow-list, which a test checks) and automatically reverts after measuring.
- **Restricted Lua runtime:** The embedded Lua state excludes `ffi`, C module loaders, `io.popen`, and `os.execute`, blocks Python attribute access (`_deny_attributes`), and forbids writes, deletes, or renames outside `POB_MCP_HOME`.
- **Safe file boundaries:** `save_build` writes only inside `POB_BUILDS_DIR` and refuses to overwrite unless `overwrite=true`. Decompressed share codes are capped at `32 MB` (`MAX_INFLATE` guard).
- **Number-checked math explanations:** `explain_stat` and `calc_sections` cross-check PoB's breakdown components against displayed totals rather than approximating formulas in Python.

## Network Allow-List

Every request goes through `net.request` / `net.fetch`: HTTPS only, default port only, no credentials in URLs, a per-service host allow-list and path prefix re-checked on every redirect hop, timeouts, and a response-size cap. A gzip body is decompressed chunk by chunk with the same cap enforced on the decompressed output (a truncated or corrupt stream is an error), and a `GET` that gets HTTP 502, 503 or 504 is retried once; a `POST` is never retried. Where a path prefix applies, `.` and `..` segments are refused so the prefix cannot be escaped.

| Service | Hosts | Methods and paths |
|---|---|---|
| Build sharing (`load_build`) | `pobb.in`, `pob.codes`, `api.pob.codes`, `poe.ninja`, `maxroll.gg`, `pastebin.com`, `pastebinp.com`, `rentry.co`, `poedb.tw` | `GET` only |
| poedb (`poedb_search`, `poedb_page`) | `poedb.tw`, `cdn.poedb.tw` | `GET` only |
| poe.ninja prices (`price_check`, `price_build`) | `poe.ninja` | `GET` under `/poe1/api/economy/` |
| Official trade (`league_info`, `trade_search`, `price_build`) | `www.pathofexile.com` | `GET` under `/api/trade/`; the only `POST` allowed anywhere is a search to `/api/trade/search/` |

- No cookies, session ids (`POESESSID`) or other credentials are ever sent; trade queries are anonymous.
- Trade results never copy the seller's account name or whisper text (which carries the character name).
- Trade requests follow the API's rate-limit headers; HTTP 429 or a long wait raises `RateLimited` with the advised retry time instead of retrying in a loop. `price_build` prices rares only when `include_rares=true`.
