# Installation and Setup

## 1. Install `pob-mcp` and PoB Community Source

Requirements: Python `>= 3.10`, `git`, `lupa>=2.4`, and `mcp>=2.0,<3`.

```sh
pip install -e .            # or: uv pip install -e .
pob-mcp setup               # shallow-clones PoB Community v2.69.1 into ~/.pob-mcp/PathOfBuilding
pob-mcp doctor              # prints detected PoB root, tested ref, data dir, and builds dir
pob-mcp selftest            # boots the engine and calculates a sample Arc Witch build
```

To place the source checkout inside the repository instead of `~/.pob-mcp/PathOfBuilding`:

```sh
pob-mcp setup --dest vendor/PathOfBuilding
```

## 2. Source Lookup Order

`pob-mcp` checks the following locations in order:

1. `POB_PATH` environment variable
2. `vendor/PathOfBuilding` inside this repository
3. `~/.pob-mcp/PathOfBuilding` (or `$POB_MCP_HOME/PathOfBuilding`)

A desktop PoB *installation* (containing `installed.cfg` or `src/installed.cfg`) is never driven directly so user settings and desktop auto-updates are left untouched.

## 3. Environment Variables

| Variable | Default | Purpose |
|---|---|---|
| `POB_PATH` | *(unset)* | Path to a PoB Community source checkout. |
| `POB_MCP_HOME` | `~/.pob-mcp` | Data folder and the only directory the Lua engine may write to. |
| `POB_BUILDS_DIR` | `~/Documents/Path of Building/Builds` (if it exists) else `$POB_MCP_HOME/builds` | Directory used by `save_build` and `list_saved_builds`. |
| `POB_MCP_LIVE_TESTS` | *(unset)* | Set to `1` to enable `@pytest.mark.network` integration tests. |
| `POB_MCP_FULL_SWEEP` | *(unset)* | Set to `1` to test every unique item (~1300) instead of a sample. |

## 4. Connect an MCP Client

With `pob-mcp` installed on `PATH`:

```json
{
  "mcpServers": {
    "path-of-building": {
      "command": "pob-mcp",
      "args": ["serve"]
    }
  }
}
```

Alternatively, point `command` at your virtual environment's Python executable (`.venv\Scripts\python.exe` on Windows or `.venv/bin/python` on macOS/Linux) with `"args": ["-m", "pob_mcp", "serve"]`.
