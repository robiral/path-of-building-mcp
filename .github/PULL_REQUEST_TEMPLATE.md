## Summary

<!-- Briefly describe what this PR changes and why. -->

## Verification

- [ ] `python -m pytest -q -m "not engine and not network"` passed
- [ ] Engine tests (`python -m pytest -q -m "not network"`) passed (or noted if PoB checkout is unavailable)
- [ ] `python tools/rehab/anti_slop_lint.py --repo . --baseline .rehab-baseline.json` passed
- [ ] `python -IB tools/rehab/verify_changes.py --base main` passed
- [ ] Documentation (`README.md`, `wiki/`, `src/pob_mcp/knowledge/`) updated if tool behavior changed
