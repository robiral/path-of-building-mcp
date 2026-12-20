# Security Policy

## Supported Versions

| Version | Supported |
|---|---|
| `0.1.x` | Yes |

## Reporting a Vulnerability

Please report security issues privately through GitHub Security Advisories rather than opening a public issue:

- **Advisory URL:** https://github.com/robiral/path-of-building-mcp/security/advisories/new

Include reproduction steps, affected tool or CLI subcommand, and impact (such as LuaJIT sandbox escape, path traversal outside `POB_MCP_HOME`/`POB_BUILDS_DIR`, or SSRF/redirect bypass).

## Security Model & Boundaries

- **Restricted LuaJIT sandbox:** The embedded Lua state omits `ffi`, C module loaders, `io.popen`, and `os.execute`, blocks Python attribute access from Lua, and denies writes, deletes, or renames outside `POB_MCP_HOME`.
- **Desktop safety:** Desktop PoB installations (`installed.cfg`) are refused as engine roots so user settings and auto-updaters are never touched.
- **No arbitrary code execution:** No MCP tool runs arbitrary Lua or shell commands. `what_if` accepts only an explicit allow-list of mutating tools.
- **Bounded builds & network access:** `save_build` writes only inside `POB_BUILDS_DIR` and requires `overwrite=true` to replace an existing file. Decompressed build codes are capped at 32 MB, and external HTTPS GET requests are restricted to known build-sharing hosts and `poedb.tw` with redirect, timeout, and size limits.
