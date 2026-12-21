# Security Policy

## Supported Versions

| Version | Supported |
|---|---|
| `0.1.x` | Yes |

## Reporting a Vulnerability

Please report security issues privately through GitHub Security Advisories rather than opening a public issue:

- **Advisory URL:** https://github.com/robiral/path-of-building-mcp/security/advisories/new

Include reproduction steps, affected tool or CLI subcommand, and impact, such as:

- LuaJIT sandbox escape or arbitrary Lua/shell execution
- Path traversal outside `POB_MCP_HOME` / `POB_BUILDS_DIR`
- SSRF, redirect or host allow-list bypass
- Path-prefix bypass (reaching a path outside `/poe1/api/economy/` on poe.ninja or `/api/trade/` on www.pathofexile.com, including through `.`/`..` segments, encoding or redirects)
- A trade `POST` to anything other than `https://www.pathofexile.com/api/trade/search/`, or any other non-GET request
- Cookies, session ids or other credentials sent to an external host, or seller account / character names leaking into tool output
- A gzip response that decompresses past the size cap, or a retried `POST`

## Security Model & Boundaries

- **Restricted LuaJIT sandbox:** The embedded Lua state omits `ffi`, C module loaders, `io.popen`, and `os.execute`, blocks Python attribute access from Lua, and denies writes, deletes, or renames outside `POB_MCP_HOME`. PoB's own `src/` and `runtime/` folders stay read-only even when installed inside `POB_MCP_HOME`, `os.exit` raises an error instead of ending the server, and `load`, `loadstring` and `loadfile` refuse precompiled bytecode chunks.
- **Desktop safety:** Desktop PoB installations (`installed.cfg`) are refused as engine roots so user settings and auto-updaters are never touched.
- **No arbitrary code execution:** No MCP tool runs arbitrary Lua or shell commands. `what_if` accepts only an explicit allow-list of mutating tools.
- **Bounded builds:** `save_build` writes only inside `POB_BUILDS_DIR` and requires `overwrite=true` to replace an existing file. Decompressed build codes are capped at 32 MB.
- **Network allow-list:** All requests are HTTPS on the default port, with redirect, timeout, and size limits, and every redirect hop is re-checked:
  - Build-sharing hosts and `poedb.tw`: `GET` only.
  - `poe.ninja` prices: `GET` under `/poe1/api/economy/` only.
  - `www.pathofexile.com`: `GET` under `/api/trade/` only; the single allowed `POST` is a trade search to `/api/trade/search/`.
- **Bounded responses:** gzip bodies are decompressed chunk by chunk and capped at the same size limit as plain bodies, so a compression bomb cannot exhaust memory; truncated or corrupt gzip is an error. Only `GET` requests that get HTTP 502, 503 or 504 are retried, once; a `POST` is never retried, and HTTP 429 raises a rate-limit error with the advised wait instead of looping.
- **No credentials:** No cookies, session ids or other credentials are ever sent. Trade results omit the seller's account name and whisper text.
