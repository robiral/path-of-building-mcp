# Path of Building MCP

On any defect, follow `tools/rehab/DEFECTS.md` immediately and run `python -IB tools/rehab/verify_changes.py --fix` before completion.

## Verification
- On Windows, run these PowerShell commands from the repository root. Skip setup when the environment and pinned engine are already installed.

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"
.venv/Scripts/python -m pob_mcp setup
```

- Setup installs the source pinned by `paths.POB_TESTED_REF` into `~/.pob-mcp/PathOfBuilding` (or `--dest vendor/PathOfBuilding` for a repo-local copy). Run `.venv/Scripts/python -m pob_mcp selftest` to check engine startup and calculation.
- Check syntax with `.venv/Scripts/python -m compileall -q src`. Run `.venv/Scripts/python -m pytest -q -rs` and report skips. Keep pytest's `-p no:faulthandler` setting to avoid LuaJIT exception noise on Windows.
- **Anti-Slop & Architecture Guard:** `python tools/rehab/anti_slop_lint.py --repo . --changed-only --baseline .rehab-baseline.json` *(use `python3` on macOS/Linux)*

## Scope and ownership
1. Verify localized fixes directly. For 3+ files, milestones or boundary changes, use `planner`, get independent cold review and hand off to a fresh isolated lead.
2. Workers inspect Git read-only and edit only assigned files. Serialize coupled edits. Only the noncoding lead commits named paths.
3. Preserve existing tests. Introduce and reverse a one-line fault to prove each new acceptance test, then verify green.
4. Allow only public docstrings, UHT tooltips and rare `WHY:`, `INVARIANT:` or `SAFETY:` comments.
5. Follow existing examples and extract shared helpers before duplicating 10+ lines.
6. Hand off at ~50% context, two checkpoints or eight dispatches. Only the lead or owner can ratchet `.rehab-baseline.json` downward at clean checkpoints.

## Boundaries
- **Dependency Layers (forward-only):** `types` -> `data` -> `systems` -> `runtime` -> `ui`
- Never bundle authoring tools under shipping dirs (`game/`, `product/`, `Assets/`, `Source/`).
- Run Lua on the engine's single worker thread. Restrict Lua writes to the data directory selected by `POB_MCP_HOME` (default `~/.pob-mcp`). Never expose a raw Lua execution tool.
- Route network calls through `net.fetch` or `net.request` with the service's host allowlist and applicable path restrictions.
- Keep Lua files at 400 lines or fewer.

## Examples
Follow `src/pob_mcp/lua/api/config.lua` for Lua handlers, `src/pob_mcp/toolset_calc_data.py` for MCP tools and `tests/test_engine_calc.py` for engine tests.

## On-demand skills
| Task Trigger | Skill ID / Path | Scope |
|---|---|---|
| Multi-file feature or milestone (`>=3` files) | `.agents/skills/planner/SKILL.md` | Align + 7-part `plan.md` + cold audit |
| Post-milestone cleanup / lint / doc drift | `.agents/skills/gc-sweeper/SKILL.md` | Dedup, slop purge, quarantine & doc sync |
