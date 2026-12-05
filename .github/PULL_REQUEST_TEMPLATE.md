## What does this change?

<!-- One or two sentences. Link the issue if there is one. -->

## Checklist

- [ ] `ruff check .` and `python -m pytest -q` pass
- [ ] New sources or link rules come with tests (a fixture that should link and one that should not)
- [ ] If outputs changed: regenerated `examples/output/` (see CONTRIBUTING.md)
- [ ] If `examples/workspace/` changed: copied it to `src/trace_graph/demo/workspace/`
- [ ] No runtime dependencies added (stdlib only)
- [ ] CHANGELOG.md updated under "Unreleased"
