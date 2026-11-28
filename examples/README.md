# Examples

These files are illustrative and are **not** loaded by the seed catalogue. They are
schema-valid, but copying a file into `catalog/` still requires cross-reference validation
and, for performance references, attaching the id to the recipe.

- `recipe-template.yaml` — output shape of `model-catalog new-recipe` for
  `Qwen/Qwen2.5-7B-Instruct@main`. It is intentionally incomplete, has
  `validation.status: untested`, no evidence, and no performance references.
- `estimated-benchmark.yaml` — an estimated performance reference with all metrics `null`
  and explicit assumptions. It demonstrates the record shape and is not a performance
  claim. Its conditions are written to match the RTX PRO 6000 seed recipe; to use it, add
  its id to that recipe's `performance_references` and replace the placeholder values only
  if you have defensible estimates.

Validate the seed catalogue and the examples:

```bash
uv run model-catalog validate
uv run model-catalog validate examples/recipe-template.yaml --json
uv run model-catalog validate examples/estimated-benchmark.yaml --json
```

Standalone validation checks the schema only; it prints `cross_file_checks_skipped`.

Do not contribute measured numbers that were not measured. Do not change
`validation.status` to `confirmed_tested` without evidence and maintainer review.