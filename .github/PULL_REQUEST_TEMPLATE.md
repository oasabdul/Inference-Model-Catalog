## Summary

<!-- What does this change, and why? Link related issues. -->

## Type of change

- [ ] Model record
- [ ] Deployment recipe
- [ ] Performance reference
- [ ] Schema or validation behaviour
- [ ] Search, index, CLI, or API
- [ ] Documentation or repository tooling
- [ ] Bug fix

## Catalogue changes

<!-- List added/changed ids and files. Write "none" for non-catalogue changes. -->

- Model ids:
- Recipe ids:
- Performance reference ids:
- Files:

## Compatibility and evidence

<!-- Complete for recipe or performance-reference changes; otherwise write "n/a". -->

- Validation status:
- Why this status is honest:
- Evidence location (run log, procedure, or measured record):
- Known limitations or unverified assumptions:

`confirmed_tested` and measured-performance changes need reproducible evidence and
maintainer review. Do not upgrade a status to match a desired outcome.

## Checks

<!-- Paste the commands you ran. All should pass for code or catalogue changes. -->

```bash
uv run ruff check .
uv run mypy src
uv run pytest -q
uv run model-catalog validate
uv run model-catalog demo
```

- [ ] Lint, type check, and tests pass.
- [ ] `model-catalog validate` passes for the affected catalogue.
- [ ] New or changed behaviour has tests or documentation.
- [ ] `CHANGELOG.md` is updated for user-visible code/test changes.
- [ ] No secrets, credentials, private logs, or personal data are included.
- [ ] I did not fabricate compatibility, evidence, or performance values.
