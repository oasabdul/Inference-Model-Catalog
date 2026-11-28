# Contributing deployment recipes

This is the detailed recipe workflow. General contribution rules are in
[CONTRIBUTING.md](../CONTRIBUTING.md).

## 1. Fork and branch

Fork the repository, create a branch, and work only inside `inference-model-catalog`.
Do not create remotes or push from automation.

## 2. Add or update a model

Add `catalog/models/<publisher>/<model>.yaml` using the envelope and fields in
[data-model.md](data-model.md). Requirements:

- real model with an upstream source URL;
- exact or honestly rounded parameter count;
- native context length;
- publisher licence identifier;
- no unsupported compatibility or performance claims;
- `notes` for gating, context extensions, or other caveats.

Validate before continuing:

```bash
uv run model-catalog validate catalog/
```

## 3. Generate a recipe skeleton

```bash
uv run model-catalog new-recipe \
  --model "Qwen/Qwen2.5-7B-Instruct@main" \
  --output catalog/recipes/my-new-recipe.yaml
```

The template is schema-valid with:

- `validation.status: untested`;
- `validation.evidence: null`;
- `performance_references: []`;
- TODO runtime version, GPU model, and container image.

Do not change the status to `confirmed_tested` unless you have evidence and a maintainer
has agreed to review it.

## 4. Complete the recipe

Fill in:

- runtime engine and version (exact image tag/version);
- hardware vendor, GPU model, GPU count, memory per GPU;
- deployment quantization, parallelism, context, utilization, max sequences;
- container image and non-secret env;
- command arguments (the catalogue never executes them);
- limitations, especially unverified assumptions;
- performance references (only if they exist).

Run:

```bash
uv run model-catalog validate
uv run model-catalog search --model <text> --json
uv run model-catalog show "<Model/id@revision>"
uv run pytest -q
```

## 5. Add evidence for `confirmed_tested`

A `confirmed_tested` recipe requires all of:

1. exact model id including revision (prefer a commit hash over a moving branch);
2. exact runtime/container version;
3. GPU model, count, memory, driver/CUDA information;
4. command and quantization;
5. a run log or reproducible procedure showing successful startup and at least one
   request;
6. archived evidence referenced in `spec.validation.evidence`;
7. maintainer review.

The schema requires a non-empty evidence string. Reviewers reject "works on my machine"
claims, screenshots without context, and private logs that cannot be reproduced.

## 6. Contribute a performance reference

Create `catalog/benchmarks/bench_<32 hex>.yaml` with:

- the same recipe conditions;
- `measurement_type: measured` only if you measured it;
- `source` to the run/artifacts;
- numeric metrics;
- notes on workload, input/output lengths, concurrency, tokenizer, warm-up, and tooling.

If you did not measure, do not publish a measured record. If you publish an estimate, set
`measurement_type: estimated` and provide non-empty `assumptions`; use `null` when you do
not have a defensible value.

Attach the reference id in the recipe's `performance_references` list.

## 7. Review checklist

- [ ] `model-catalog validate` exits 0.
- [ ] No duplicate ids.
- [ ] Recipe model exists; benchmark recipe exists.
- [ ] Conditions match the recipe.
- [ ] `confirmed_tested` has real evidence and maintainer approval.
- [ ] No fabricated measured values; estimated records have assumptions.
- [ ] No secrets in YAML, commands, env, logs, or examples.
- [ ] Container image and runtime version are real and specific enough to reproduce.
- [ ] Limitations state what was not checked.
- [ ] Tests pass without GPU, network, or external services.
- [ ] CHANGELOG updated for user-visible changes.

## 8. Pull request

Describe:

- model(s) added/changed;
- recipe(s) added/changed;
- validation status and why;
- evidence location;
- commands and test results.

A maintainer reviews schema/cross-file validity first, then honesty/evidence. They may
downgrade an unsupported status rather than merge an unsupported claim.

## 9. After merge

Record releases in `CHANGELOG.md`; bump SemVer for schema or interface changes. The
catalogue is a Git/PR workflow by design; there is no writable multi-user service.