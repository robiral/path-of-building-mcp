# Troubleshooting and Testing

## Common Issues

### "Path of Building source not found"
- Run `pob-mcp setup` to shallow-clone `v2.69.1` into `~/.pob-mcp/PathOfBuilding`, or pass `--dest vendor/PathOfBuilding`.
- Verify detection with `pob-mcp doctor` and engine boot with `pob-mcp selftest`.
- Note that desktop PoB installations containing `installed.cfg` are intentionally ignored (`is_installed_copy`). Point `POB_PATH` at a source checkout instead.

### Build Save Overwrite Refused
`save_build` refuses to overwrite existing files in `POB_BUILDS_DIR` unless `overwrite=true` is explicitly passed.

## Running Tests

```sh
# Fast unit tests (no PoB checkout or network required)
python -m pytest -q -m "not engine and not network"

# Full offline suite (unit + engine + coverage + stdio tests; requires PoB checkout)
python -m pytest -q -m "not network"

# Live network checks against pobb.in and poedb.tw (~75s)
POB_MCP_LIVE_TESTS=1 python -m pytest -q -m network

# Full unique item sweep (~1300 items, ~8 min)
POB_MCP_FULL_SWEEP=1 python -m pytest -q tests/test_engine_coverage.py -k uniques_equip_and_calculate
```

## Hygiene Checks

```sh
python tools/rehab/anti_slop_lint.py --repo . --baseline .rehab-baseline.json
python -IB tools/rehab/test_verify_changes.py
python -IB tools/rehab/verify_changes.py --base main
```
