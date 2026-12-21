## Summary

<!-- Briefly describe what this PR changes and why. -->

## Verification

- [ ] `python -m pytest -q -m "not engine and not network"` passed
- [ ] Engine tests (`python -m pytest -q -m "not network"`) passed (or noted if PoB checkout is unavailable)
- [ ] Live checks (`POB_MCP_LIVE_TESTS=1 python -m pytest -q -m network`: pobb.in, poedb.tw, poe.ninja and the trade site) passed, if network or pricing code changed
- [ ] `python tools/rehab/anti_slop_lint.py --repo . --baseline .rehab-baseline.json` passed
- [ ] `python -IB tools/rehab/verify_changes.py --base origin/main` passed
- [ ] Documentation (`README.md`, `wiki/`, `CHANGELOG.md`, `src/pob_mcp/knowledge/`) updated if tool behavior changed
