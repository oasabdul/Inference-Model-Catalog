# FAQ

Short answers to questions about the catalogue's scope, compatibility vocabulary, and
contribution process. Operational errors are covered in
[troubleshooting.md](troubleshooting.md); field-level details are in
[data-model.md](data-model.md) and [schema-reference.md](schema-reference.md).

## Scope

### What is this project?

A versioned, machine-readable catalogue of GPU inference deployment recipes: which model,
on which hardware, with which runtime and deployment shape, and how much is actually known
about that combination. It provides JSON Schemas, a YAML catalogue, validation, search, a
SQLite index, and a read-only HTTP API.

### What is it not?

It is not a model hub, a container registry, a benchmark service, or a deployment tool. It
does not download weights, start runtimes, execute recipe commands, or contact upstream
registries. A recipe is documentation, not a guarantee that a deployment will work.

### What counts as a recipe?

A `DeploymentRecipe` record ties one model revision to a runtime engine/version, hardware
class, quantization, parallelism, context limit, container image, command, validation
status, and limitations. Recipes are intentionally narrow: "Qwen2.5 7B with vLLM 0.10.1 on
one L40S at bf16" is a recipe; "Qwen works on GPUs" is not.

## Compatibility and performance

### What do the validation statuses mean?

- `untested` — documented starting point, not evaluated here. This is the default for
  generated templates.
- `expected_compatible` — reasoned from published support and sizing, but not executed by
  this catalogue.
- `confirmed_tested` — executed on the exact hardware and runtime, with reproducible
  evidence reviewed by a maintainer.
- `known_incompatible` — a specific, documented failure.

The full definitions and transition rules are in
[validation-status.md](validation-status.md).

### Why are some recipes `untested`? Are they useless?

They are honest starting points. `untested` means no one has published reproducible
evidence for that exact combination here. It does not mean the recipe is wrong, and it must
not be presented as compatible or benchmarked. If you run one, contributing evidence is
more useful than changing the label.

### Why does `confirmed_tested` require evidence?

Because "it worked on my machine" is not reproducible. Evidence must identify the model
revision, runtime/container version, GPU model/count, quantization, command, startup
result, and at least one successful request. The schema enforces a non-empty evidence
field; a maintainer reviews the substance. Unsupported claims are downgraded rather than
merged.

### Why do all seed performance values show `null`?

The seed contains one `estimated` performance reference with every metric `null` and
explicit assumptions. It demonstrates the record shape without inventing numbers. Null is
better than a fabricated benchmark. Search reports `measured_performance: false` and
`estimated_performance: false` for references with no numeric values, even though the
reference count is non-zero.

### Can I trust a recipe in production?

No recipe is a production certification. Check the status, read the limitations, verify the
container image and runtime version, and test on your own hardware. `expected_compatible`
is a reasoning aid; `confirmed_tested` reduces risk for the exact tested conditions but is
still not a warranty.

### Why can a recipe have measured performance and still be `untested`?

The performance reference may cover different conditions, or the measurement may not
satisfy the definition of `confirmed_tested`. Cross-file validation checks runtime, GPU,
quantization, revision, and context conditions, but the flags and status remain separate.
Read the records; do not infer compatibility from a performance flag.

### What if a vendor says a model is supported?

Vendor support is useful input for `expected_compatible` and can be cited as rationale. It
is not `confirmed_tested` unless this catalogue has reproducible execution evidence for the
exact recipe. Copying a vendor benchmark without measuring it is not acceptable.

## Search, index, and API

### Why does search return recipes but not models?

Search answers "which deployment shapes match my constraints?" A model without a recipe has
no runtime, hardware, quantization, or validation status to filter on. Use `list` or
`show` to inspect model records, including models with zero recipes.

### Why are there both YAML and SQLite?

YAML is the source of truth and is reviewable in Git. SQLite is a rebuildable optimization
for indexed search and is never committed. `list`, `search`, and `show` work by scanning
YAML without an index; `serve` uses the index only when `--database` is supplied.
`model-catalog index` rebuilds it atomically.

### Why is the API read-only and unauthenticated?

The catalogue is maintained through Git review, not a writable service. Reads are
sufficient for a runtime manager or deployment kit. Version 0.1.0 has no authentication and
binds to loopback by default; put it behind the private gateway or another authentication
layer if it must be reachable more widely. It accepts no writes, executes nothing, and does
not expose an admin surface.

### Why does the wheel not include the seed catalogue?

The wheel ships the package and schemas. Catalogue data is versioned separately so a
deployment can pin or replace it. Point `CATALOG_DIR` or `--catalog` at a directory that
contains `models/`, `recipes/`, `benchmarks/`, and `schemas/`.

## Contributing

### How do I add a model or recipe?

Read [CONTRIBUTING.md](../CONTRIBUTING.md) and
[contributing-recipes.md](contributing-recipes.md). In short: fork, add a model record,
generate a recipe with `new-recipe`, replace the TODOs, keep the status honest, run
`model-catalog validate` and the test suite, then open a pull request with evidence and
commands. The issue form is for proposals that are not ready as a pull request.

### Can I fix an incorrect status or number?

Yes. Open a pull request or issue with the source and reasoning. Downgrading an unsupported
claim is always acceptable; upgrading to `confirmed_tested` needs evidence and review.
Never edit a measured value to match an expectation.

### Do you accept AI-generated catalogue entries?

Contributions are judged by the same standard regardless of how they were drafted: real
model identifiers, real sources, schema validity, honest status, and evidence where
claimed. Unverified entries should be `untested` or `expected_compatible`, not
`confirmed_tested`, and invented metrics are rejected.

### How are versions and breaking changes handled?

The project uses Semantic Versioning and Keep a Changelog. Schema or interface changes that
break consumers require a major bump; the index format has its own version and stale
indexes are rejected with a rebuild instruction. Releases are tagged as
`vMAJOR.MINOR.PATCH`.

### Where do I report a security issue?

Privately, following [SECURITY.md](../SECURITY.md). Do not open a public issue for a
vulnerability or include secrets, private logs, or tenant data in a report.
