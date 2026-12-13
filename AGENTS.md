# AGENTS.md -- Canonical Repo Map (Keep Under 120 Lines)

## 1. Verification & Build Commands (Run Before Any Completion Claim)
- **Build / Typecheck:** `<build/typecheck command>`
- **Unit & Integration Tests:** `<unit/integration test command>`
- **Native Linter & Format:** `<native linter command>`
- **Anti-Slop & Architecture Guard:** `python tools/rehab/anti_slop_lint.py --repo . --changed-only --baseline .rehab-baseline.json` *(use `python3` on macOS/Linux)*

## 2. Non-Negotiable Engineering Rules
1. **Simplicity-First Gate (Anthropic / Kem):** Localized 1-2 file fixes run directly + verify. Any `>=3`-file feature, schema/boundary change, or new milestone MUST run **Align -> `planner` -> Cold Plan Audit -> `/clear` -> Fresh Lead**.
2. **Adaptive Concurrency (Kem + Cognition Rule):** Parallelize read-only exploration and strictly file-disjoint write tasks; serialize tightly coupled cross-file writes. Workers NEVER run `git` or edit outside assigned files.
3. **Read-Only Existing Tests & Mutation Proof:** Workers may NOT weaken locked acceptance tests. Prove every new acceptance test via a 1-line deliberate break + exact reverse edit (never `git reset`).
4. **Zero-Slop Comment Policy:** Write NO AI narration comments, NO ASCII banners, and NO commented-out code. Permit ONLY public docstrings (`///`, `/**`, `"""`, `##`), UE5 UHT tooltips, and rare `WHY:` / `INVARIANT:` / `SAFETY:` tags.
5. **No Error Replication:** Imitate Golden Exemplars below; extract shared helpers instead of cloning 10+ lines.
6. **Handoff & Ratchet:** Stop Lead at ~50% context or <=2 checkpoints / 8 worker dispatches. Ratchet `.rehab-baseline.json` downward ONLY at clean checkpoint commits via a Lead/human terminal.

## 3. Architecture & Golden Exemplars (Read On Demand)
- **Dependency Layers (forward-only):** `types` -> `data` -> `systems` -> `runtime` -> `ui`
- **Golden Exemplars:** *(Add 2-3 canonical `file:line` pointers after Milestone 1)*

## 4. Non-Obvious Stack & Engine Deltas
- Keep dependencies strictly forward-only (`types -> data -> systems -> runtime -> ui`).
- Never bundle authoring tools under shipping dirs (`game/`, `product/`, `Assets/`, `Source/`).

## 5. Curated Skill Routing Index (Load On Demand)
| Task Trigger | Skill ID / Path | Scope |
|---|---|---|
| Multi-file feature or milestone (`>=3` files) | `.agents/skills/planner/SKILL.md` | Align + 7-part `plan.md` + cold audit |
| Post-milestone cleanup / lint / doc drift | `.agents/skills/gc-sweeper/SKILL.md` | Dedup, slop purge, quarantine & doc sync |
