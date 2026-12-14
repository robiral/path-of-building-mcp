# Path of Building MCP

On any defect, follow `tools/rehab/DEFECTS.md` immediately and run `python -IB tools/rehab/verify_changes.py --fix` before completion.

## Verification
- Install dependencies with `python -m pip install -e ".[dev]"` when needed. Check syntax with `python -m compileall -q src`.
- Run `python -m pytest -q`. Engine tests need the pinned source in `vendor/PathOfBuilding` (see CI). Report skips.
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

## On-demand skills
| Task Trigger | Skill ID / Path | Scope |
|---|---|---|
| Multi-file feature or milestone (`>=3` files) | `.agents/skills/planner/SKILL.md` | Align + 7-part `plan.md` + cold audit |
| Post-milestone cleanup / lint / doc drift | `.agents/skills/gc-sweeper/SKILL.md` | Dedup, slop purge, quarantine & doc sync |
