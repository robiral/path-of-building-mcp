# Contributing to pob-mcp

Thanks for contributing to `pob-mcp`. This MCP server runs the real [Path of Building Community](https://pathofbuilding.community/) Lua engine headlessly via LuaJIT (`lupa`), so calculation parity and sandbox isolation are critical on every change.

## Development Setup

```sh
python -m pip install -e ".[dev]"
pob-mcp setup --dest vendor/PathOfBuilding
pob-mcp doctor
pob-mcp selftest
```

## Running Tests & Hygiene Gates

Run the fast unit test suite (offline, no PoB checkout required):

```sh
python -m pytest -q -m "not engine and not network"
```

Run full engine, coverage, and stdio integration tests:

```sh
python -m pytest -q -m "not network"
```

Optional extended sweeps:
- `POB_MCP_LIVE_TESTS=1 python -m pytest -q -m network` (live `pobb.in`, `poedb.tw`, `poe.ninja` and official trade site checks)
- `POB_MCP_FULL_SWEEP=1 python -m pytest -q tests/test_engine_coverage.py -k uniques_equip_and_calculate`

Run repository hygiene and change-verification checks before opening a PR:

```sh
python tools/rehab/anti_slop_lint.py --repo . --baseline .rehab-baseline.json
python -IB tools/rehab/test_verify_changes.py
python -IB tools/rehab/verify_changes.py --base origin/main
```

## Pull Request Guidelines

- Keep `what_if` restricted to its allow-listed mutating tools and ensure every mutating tool preserves `statChanges` and undo/snapshot history.
- Keep unit tests offline by default (price clients take an injectable `request`, see `tests/price_fakes.py`); mark live external queries with `@pytest.mark.network`.
- Route every network call through `net.request` / `net.fetch` with the service's host allow-list and path prefix; never send cookies or credentials.
- Update `README.md`, `wiki/` and `CHANGELOG.md` when adding tools, resources, prompts, or environment variables; `tests/test_packaging_and_docs.py` checks the wiki's tool, prompt and guide counts.
- Pass `anti_slop_lint.py` and `git diff --check` with zero warnings or trailing whitespace.
