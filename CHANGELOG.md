# Changelog

All notable changes to this project are documented here.


## [Unreleased]

### Fixed

- Final-hunt hardening (post-1.2.3): the determinism compare verdict now
  requires real 64-hex digests, rejects duplicate variants and invalid
  per-artifact digests, and includes per-artifact digests in the comparison,
  so forged manifests cannot pass the cross-OS gate as identical. Probes
  and variant runs record bad child output / bad cwd as errors instead of
  crashing. Bundle validation rejects duplicate JSON keys and compares
  recomputed summaries with type-strict equality (JSON `true` no longer
  equals `1`). The evaluator CLI reports malformed JSONL as a clean exit 2.
  Missing optional telemetry is reported as `None`, never a fabricated 0,
  and non-finite ratio operands are refused before any zero-denominator
  shortcut. Branch-controller helpers refuse bools and overflow-sized ints
  as `ValueError`; ranking ties break by branch id. The falsification
  Brier score counts the missing-truth term, the single policy no longer
  claims a revival it never performed, mean latency is weighted per
  decision, and softmax scaling subtracts the max before dividing by
  temperature. Reliability binning caps the bin count and fixes float
  boundary assignment. The CLI no longer validates a cwd-planted
  `SKILL.md` when the packaged asset is missing. Release-gate scripts gain
  subprocess timeouts, fail closed on unknown attestation-claim versions,
  and report malformed manifests instead of tracebacks.
- Post-1.2.3 fixes already on `main` are now recorded here: strict
  benchmark case/metric/reliability validation, single-policy wrong-leader
  counting and symlinked bundle-root rejection, and release-gate polling
  hardened against silent skips.

### Documentation

- The README channel-version table, quick-start comments and packaging labels,
  `docs/getting-started.md` and `docs/COMPATIBILITY.md` had said every channel
  was on `1.2.0` while `VERSION` and both registries had moved on; they were
  verified against the live registries and aligned to the then-current
  `1.2.2`, and `tests/test_docs_counts.py` now pins the README's clone-channel
  row and "current packaging" comment to `VERSION` so that drift fails the
  suite. The 1.2.3 alignment is recorded under `[1.2.3]` below.
- The supply-chain attestation tables (README, SECURITY, this changelog) and
  `bin/check_release_integrity.py`'s offline defaults record npm `1.2.2`
  as published and attested, and PyPI `1.2.1`/`1.2.2` provenance, as probed
  from the registries. npm never served `1.2.1`.
- README documents the pending real-task model-evaluation protocol under
  "Benchmark status": what a community run must control, compute and submit
  before any performance claim exists. The no-performance-claim position is
  unchanged.
- Stale Python-floor claims (`3.10`) in the README, getting-started and
  quickstart now read `3.11`, matching `requires-python` since 1.2.1.

### Benchmark

- New synthetic score-outcome reliability diagnostic,
  `quantum_reasoning_skill/benchmark/reliability.py` (module and direct-script
  entry points). It generates seeded pseudo-random scores and outcomes — no
  model, no real task — and measures reliability bins, expected calibration
  error and Brier score, with a `--miscalibration` negative control that must
  raise the measured ECE. Every artifact is labeled `"synthetic": true` with a
  disclaimer; it checks the measurement machinery only and is not evidence of
  reasoning improvement. Deterministic for a given seed, including across
  `PYTHONHASHSEED` values; covered by `tests/test_reliability_diagnostic.py`.

### Benchmark correctness

- `validate_submission` reports bundles in raw-name order. Sorting `Path`
  objects is case-insensitive on Windows and by code point on POSIX, so a
  mixed-case results tree printed a different report on each host and named a
  different first failure.
- Rejected branches are terminal in the reference controller. `classify_branch`
  and `update_branch_state` no longer return a rejected branch to active; only
  an explicit caller reopen can do that, matching `docs/MEASUREMENT.md`. The
  benchmark's explicit reopen in `revival-003` still exercises that path.
- Decision-switch delay now starts at the falsification step and is never
  negative. The clock is not credited for a truth leader that appeared before
  the decoy was falsified, failed switches report no delay, and the mean covers
  successful switches only.
- Revival success now requires an actual dormant-to-active transition at or
  after the revival step. The `revival-001` and `revival-002` evidence streams
  previously stayed above the dormant threshold, so the earlier revival credit
  came from a branch that was never dormant. Their step-2 metrics now cross
  below the 0.35 threshold as their notes already claimed, and the committed
  results were regenerated. Headline accuracy, switch, and revival rates are
  unchanged; the corrected cost is 240.9 multi-hypothesis tokens per scenario
  (+108.5%, previously reported as 242.2 and +109.6%).
- Per-step results now include `branch_states`, so every transition behind a
  metric can be audited from the committed artifact.

### CI

- The determinism workload now validates a two-bundle fixture with mixed-case
  names, so the cross-OS gate covers the community validator's report order.
- The determinism workload now also samples the LLM-free evaluator
  (`summarize`/`compare`), and the cross-process test pins its hash-seed
  stability, so an ordering leak in scoring output fails the matrix.
- The live npm registry attestation check runs on pushes to `main` only. It
  cannot change a PR's outcome and is not a dependency of PR validation.
- Added SHA-pinned OpenSSF Scorecard and dependency-review workflows.

### npm 1.2.0 publish delay

PyPI served 1.2.0 before npm did. The first npm publish attempt failed at the
registry with `E404` on `PUT` (workflow run `39672649928`), a
publisher/credential configuration issue rather than a packaging failure. npm
`1.2.0` was published on 2026-10-22 through OIDC Trusted Publishing, and its
`latest` tag now resolves to it.

### npm attestation status

Measured against the live registry, not inferred:

| release | channel | Sigstore/PEP 740 attestation |
| --- | --- | --- |
| `1.0.0` | npm | no |
| `1.1.0` | npm | **yes** — `slsa.dev/provenance/v1` + `npm/attestation/publish/v0.1` |
| `1.1.0` | PyPI | **yes** — PEP 740 per-file provenance |
| `1.1.1` | npm | **no** |
| `1.1.1` | PyPI | **yes** — PEP 740 per-file provenance |
| `1.1.2` | npm | **no** |
| `1.1.2` | PyPI | **yes** — PEP 740 per-file provenance |
| `1.1.3` | npm | **no** |
| `1.1.3` | PyPI | **yes** — PEP 740 per-file provenance |
| `1.1.4` | npm | **no** |
| `1.1.4` | PyPI | **yes** — PEP 740 per-file provenance |
| `1.1.5` | npm | **no** |
| `1.1.5` | PyPI | **yes** — PEP 740 per-file provenance |
| `1.2.0` | npm | **yes** — `slsa.dev/provenance/v1` + `npm/attestation/publish/v0.1` |
| `1.2.0` | PyPI | **yes** — PEP 740 per-file provenance |
| `1.2.1` | PyPI | **yes** — PEP 740 per-file provenance (never published to npm) |
| `1.2.2` | npm | **yes** — `slsa.dev/provenance/v1` + `npm/attestation/publish/v0.1` |
| `1.2.2` | PyPI | **yes** — PEP 740 per-file provenance |
| `1.2.3` | npm | **yes** — `slsa.dev/provenance/v1` + `npm/attestation/publish/v0.1` |
| `1.2.3` | PyPI | **yes** — PEP 740 per-file provenance |

`1.1.1` was published to npm through the `NPM_TOKEN` opt-in path, so npm never
attempted an attestation. npm attestations are bound to a publish event and cannot be
backfilled, so the gap is permanent for that version. The PyPI upload is a separate
record: it used Trusted Publishing and carries PEP 740 per-file provenance, as every
PyPI release from `1.1.0` through `1.2.3` does.

Consequence for verification: `npm install quantum-reasoning-skill@1.1.1` gives
you a byte-identical, contract-passing package with no npm provenance record.
Anyone who needs to verify *how* a build was produced should use `1.2.3` (or
`1.2.2`), which carries a real attestation on both npm and PyPI. Do not treat the absence of an
npm attestation on `1.1.1` as evidence of tampering, and do not treat it as
evidence of integrity either.

### Fixed

- `quantum_reasoning_skill/benchmark/evaluate.py` resolved command-line input paths against **each input file's own
  parent directory**, so the command documented in the README
  (`--cases benchmark/cases.jsonl`) looked for `benchmark/benchmark/cases.jsonl` and died with
  a `FileNotFoundError` traceback on a fresh clone. CLI paths are now resolved against the
  current working directory (containment is unchanged: `--cases-dir` when given, otherwise each
  input's own directory), and `--cases` defaults to the packaged seed cases. A named file that
  does not exist is a new typed `benchmark.evaluate.MissingInputError`: the CLI prints
  `error: --skill: <path>: no such input file` plus the record contract and exits 2. No
  placeholder rows are ever generated — `tests/test_evaluator_cli.py` runs the documented
  command as a subprocess against a `.git`-free copy of the tree.
- `quantum_reasoning_skill/reference/branch_controller.py` evaluated the "revive high-information alternative" guard
  *after* the generic leader-margin guard. The near-leader band (`margin <= 0.10`) lies inside
  the generic band (`margin < 0.12`) for the reference thresholds, so every margin that could
  satisfy the specific guard had already returned with the weaker "leader margin is too small"
  reason: the protection could never fire. The guards are reordered, `HIGH_INFORMATION_GAIN`
  replaces the inline `0.60`, and `tests/test_reference.py` pins both the reported reason and
  the ordering. The collapse decision itself is unchanged for every scenario, so
  `quantum_reasoning_skill/benchmark/falsification/results/results.json` is bit-identical apart from wall-clock latency.

### Added

- `tests/test_publish_triggers.py` asserts that the publishing `paths` filters cover every file
  that can change a published artifact, **derived from the packaging configuration** rather than
  hand-listed: `pypi-release.yml` must cover the wheel `only-include`/`force-include` sets, the
  sdist `include` set, the project readme and `pyproject.toml`; `npm-publish.yml` must cover the
  `files` allowlist, `package.json` and `.npmignore`. The PyPI filter is widened accordingly
  (the sdist ships `README.md`, `LICENSE`, `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`,
  `CITATION.cff`, `index.js`, `package.json`, `quantum_reasoning_skill/benchmark/`, `quantum_reasoning_skill/reference/`, `docs/`, `examples/`,
  `bin/`, `tests/` and `.github/`, none of which republished the release before) and the npm
  filter with `README.md`, `LICENSE` and `.npmignore`. `codemeta.json` is deliberately *not*
  added: it is in neither the wheel nor the sdist, so it cannot change a published artifact, and
  the test asserts that too. Trigger events, branches and the manual trigger file are unchanged.
- `conftest.NUMERIC_TOLERANCE` (1e-6) with `conftest.assert_close` / `conftest.is_close` is now
  the single numeric tolerance for the suite. Comparisons previously mixed exact `assertEqual`
  on floats with `assertAlmostEqual`'s undocumented seven decimal places; measured against the
  committed artifacts, stored-vs-recomputed `brier` differs by up to `4.9e-7` and the
  reliability-bin `truth_probability` by up to `3.4e-16` — exact equality rejects correct
  artifacts. `tests/test_docs_counts.py` regenerates the README's test-line counts from the
  sources on every run, so the stale "1,575 of 3,635 lines across 9 test modules" sentence
  cannot come back.

- `twine` is pinned to `7.0.0` instead of `6.1.0` in every workflow that runs
  `twine check`. The 6.x line hardcodes a metadata-version list ending at `2.4`
  in `twine/package.py`, replacing the list `packaging` would supply, so
  `twine check --strict` rejects a valid artifact whose build backend emits
  `Metadata-Version: 2.5` with
  `InvalidDistribution: '2.5' is not a valid metadata version`. The repository was
  not broken *today* because `hatchling 1.27.0` emits `2.4`, but the pins were one
  dependency bump away from breaking the next release.
- `hatchling` moves `1.27.0` → `1.32.4`, which emits `Metadata-Version: 2.5`. This
  is the version the previous pair could not validate, so the backend and the
  validator moved together. The wheel and sdist file sets are byte-identical to
  the 1.32.4-independent 1.1.1 build apart from the metadata version, the
  `Generator` line and `RECORD`.

### Added

- `bin/check_toolchain_pins.py` asserts the *relationship* between the `twine` pin
  and the build-backend pin rather than either value alone: every workflow
  running `twine check` must pin twine, must pin it at or above `7.0.0`, and
  `UNPINNED` is treated as a failure. `pyproject.toml` and `constraints.txt` are
  checked against the workflows. It runs as its own CI job, **`toolchain pins`**,
  which is a required status check on `main`, so a downgrade fails the build by
  name instead of hiding inside the build job. The job builds its own wheel and
  passes the measured `Metadata-Version` to the guard, so the assertion is
  anchored to what the pinned backend actually emits.

No version bump: 1.1.1 is already published and the artifact contents are
unchanged by this fix. The point is to keep the *next* release from failing.

### Housekeeping — audit follow-up hardening

Follow-up to the audit-hardening release. No version bump: no published
artifact changes, only filters, documents and tests.

- The publishing triggers now cover the version-bearing citation surfaces.
  `codemeta.json` joins `CITATION.cff` in the `pypi-release.yml` filter, and
  both join the `npm-publish.yml` filter, so an edit to release metadata
  re-runs the release gates instead of sitting in the tree beside a release
  that never saw it — the drift that published `codemeta.json` still saying
  `1.1.0` from the 1.1.2 release. `codemeta.json` still ships in no artifact;
  the packaging derivation that proves it is unchanged and still asserted, and
  the publish jobs no-op on an already-published version, so the wider filter
  cannot cause an accidental republish.
- Documentation counts are regenerated from their sources again:
  `docs/quickstart.md` states the version `VERSION` actually carries (1.1.4,
  not 1.1.0), `benchmark/falsification/METHODOLOGY.md` quotes the latency the
  committed `results.json` records (0.013 ms and 0.052 ms per decision, not
  0.012 and 0.050), and `CONTRIBUTING.md` counts the 56 entries
  `constraints.txt` pins (not 52). `tests/test_docs_counts.py` recomputes all
  three on every run.
- `tests/test_numeric_tolerance.py` pins the single documented tolerance's
  boundary directly: a delta below `conftest.NUMERIC_TOLERANCE` passes, a
  delta just above it fails, `assertAlmostEqual` cannot return as a second
  tolerance, and `docs/MEASUREMENT.md` cannot drift from the constant.
- Verified against the remaining audit findings: this repository has no
  expression/verdict grader and no session lookup to harden, and every float
  comparison site already goes through the shared tolerance helper.

## [1.2.3] - 2026-12-05

### Changed

- Maintenance release: version metadata only. `VERSION`, `pyproject.toml`,
  `package.json`, `codemeta.json`, `CITATION.cff`, `SKILL.md` metadata.version,
  the quickstart's three version lines, the README clone-channel row and the
  `tests/test_cli.py` version pins all read `1.2.3`. No behaviour change and no
  new public surface.

## [1.2.2] - 2026-11-08

### Fixed

- `SKILL.md` metadata.version was left at `1.2.0` by the 1.2.1 release commit; it
  is a surface the publish guard reads, so the PyPI Release run failed in
  `test_the_real_tree_is_in_lockstep_everywhere`. It now tracks `VERSION`.
- The npm publish guard refuses to publish content that differs from the
  version-bump commit, so this release ships the lockstep fix under its own
  bump: `VERSION`, `pyproject.toml`, `package.json`, `codemeta.json`,
  `CITATION.cff`, `SKILL.md` and the quickstart's three version lines all read
  `1.2.2`.
- Ruff: `bin/check_toolchain_pins.py` import block re-sorted (I001) and
  `BranchState` now derives from `enum.StrEnum` (UP042), both surfaced by the
  `py311` target-version bump.

## [1.2.1] - 2026-11-07

### Changed

- Python 3.10 support dropped: `requires-python` is now `>=3.11`, the 3.10
  classifier and the CI matrix entry are gone, and the ruff `target-version` and
  mypy `python_version` follow (`py311` / `3.11`). No code change; the portfolio
  is consolidating on a single support floor and 3.10 is out of upstream
  support.
- Version 1.2.1 in `VERSION`, `pyproject.toml`, `package.json`, `codemeta.json`,
  `CITATION.cff` and the quickstart's three version lines. The
  `skill_version` recorded in `scripts/determinism_workload.py` is deliberately
  left at 1.2.0: it is a captured fixture from the 2026-10-27 run, not a live
  version claim.

## [1.2.0] - 2026-10-21

### Packaging

- The wheel keeps every shipped asset under the `quantum_reasoning_skill/` package
  namespace: `SKILL.md`, `VERSION`, `reference/`, `benchmark/`, `docs/` and `examples/`
  no longer appear as wheel-root directories that can shadow unrelated imports.
- `reference/` and `benchmark/` also live at their canonical in-package locations in the
  source tree. Their wheel force-includes are gone, so checkouts and installations expose
  one import layout (`quantum_reasoning_skill.reference`, `quantum_reasoning_skill.benchmark`);
  every command, import and documented path was updated, and no top-level compatibility
  package is installed.
- The console-script entry point is `quantum-reasoning = quantum_reasoning_skill.cli:main`.
  The CLI module is part of the package, so importing `quantum_reasoning_skill.cli` works
  from a checkout as well as from an installed wheel.

### CLI

- `quantum_reasoning_skill.cli` exposes `main`. Flags are unchanged: `--skill-file PATH`,
  `--validate`, `--json`, `--quiet` and `--help`.
- The module still reads the shipped `SKILL.md`; no new runtime dependency is added.
- `tests/test_cli.py` covers the CLI's contract, output modes and exit codes at 100%
  statement and branch coverage.

## [1.1.5] - 2026-10-13

Second-round hardening: publish triggers now cover codemeta.json and CITATION.cff
(the artifact inputs that were excluded, so a metadata-only change shipped a
stale wheel); docs counts regenerated from their sources (quickstart version,
methodology latency, constraints entries); one documented numeric tolerance
(1e-6) pinned by tests; README test share regenerated.

## [1.1.4] - 2026-10-12
### Housekeeping — audit hardening

- Closes the findings of the full-repository audit: patched the concrete
  defects (correctness, fail-closed behaviour, platform independence),
  wired every standalone guard into CI, removed dead or duplicated code
  paths, and pinned every doc claim to a test so it cannot silently
  drift again. Regression tests fail without the corresponding fix.

## [1.1.3] - 2026-10-12

### Housekeeping — release alignment

- Publishes the post-1.1.2 repository state (platformdirs 4.12.2 -> 4.12.3
  dependency bump) to PyPI and npm: both registries were one commit behind
  `main`. No behavioural change.
- `codemeta.json` said `1.1.0` while the package shipped as 1.1.2; it now
  follows the release line.

## [1.1.2] - 2026-10-09

Ships the deterministic falsification comparative benchmark from #33: a new
suite under `benchmark/falsification/` that compares a single-hypothesis policy
against the multi-hypothesis branch controller on identical, replayable
evidence streams.

### Added

- `benchmark/falsification/` — a deterministic comparative benchmark with 9
  scenarios: 4 falsification, 3 revival and 2 control, each a fixed evidence
  stream with a known ground truth. The two policies compared are a
  single-hypothesis policy that locks its first leader, and the multi-hypothesis
  branch controller; the committed results are reproducible byte for byte.
- Measured results, published in full (single-hypothesis vs multi-hypothesis):
  overall accuracy 22% → 100%, falsification-scenario accuracy 0% → 100%,
  decision-switch success 0% → 100%, and revival success 0% → 100%. Confidence
  calibration was **unchanged** (Brier score 0.033 on both), and the accuracy
  gain cost **+109.6% tokens** per scenario (115.6 → 242.2). The single-hypothesis
  policy fails all four falsification and all three revival scenarios and passes
  both control scenarios; the multi-hypothesis policy passes all nine.
- The README now states plainly what those numbers do and do not measure: the
  suite compares the reference decision controller on synthetic evidence
  streams, **not any language model**. A baseline-vs-skill model evaluation
  remains unpublished, so the project makes no claim that it improves any
  language model's accuracy or costs less compute. Methodology, per-scenario
  results and reproduction steps live in
  `benchmark/falsification/METHODOLOGY.md`.

## [1.1.1] - 2026-10-04

Documentation corrections plus one workflow fix. This release exists primarily so
that the PyPI project page picks up the corrected `README.md`: the README is the
distribution long description, so only a new release can change it.

The PyPI 1.1.0 long description still advertised `from quantum_reasoning_skill
import ReasoningSession` and a `session.collapse()` API that has never existed in
this codebase, plus an "npm is no longer published" claim contradicted by the
README's own npm badge and install command. All of that is now removed.

Packaging and security hardening that landed after 1.1.0 also ships in this
release, since 1.1.0 was built before those commits existed:

- Benchmark import boundaries and path guards, plus the no-dynamic-eval and
  import-hardening tests, are included for the first time. The 1.1.0 sdist
  contains none of these files.
- `publish-release` now polls for required checks instead of refusing a green
  commit on first glance, and release automation no longer uses `workflow_run`.
- npm publishing was re-enabled. The default path is OIDC Trusted Publishing,
  which is attested; publishing with `NPM_TOKEN` is a deliberate opt-in and is
  never provenance-signed.

  **This release was published to npm with the token path and carries no npm attestation.**
  `quantum-reasoning-skill@1.1.1` on npm has no Sigstore provenance attestation;
  PyPI 1.1.1, a separate upload path, carries PEP 740 per-file provenance. The
  release itself is correct otherwise. See "npm attestation status" below for the
  full picture.

### Added

- `bin/check_release_integrity.py` asserts that the repository does not claim
  supply-chain attestations it does not have. It takes the attested version set as
  an argument, queries the npm attestations endpoint in CI to supply it, and
  fails if any document asserts an attestation for an unattested release, omits a
  release whose status is known, denies an attestation the registry does report,
  or reintroduces `--provenance` on the token publish path. Offline and
  deterministic by design.

- The default npm publish path now verifies its own outcome: after an OIDC
  Trusted Publishing upload, the workflow queries the registry attestations
  endpoint and fails if no attestation was stored. `npm publish --provenance`
  exiting zero is not sufficient evidence, which is how `1.1.1` shipped
  unattested.

### Fixed

- README claimed "npm is no longer published". npm `quantum-reasoning-skill@1.1.0` is
  published and the channel is live; the claim also contradicted the README's own npm
  badge, install command, `npx` example and distribution table. Removed.
- README documented a `--path` flag for the `quantum-reasoning` console script. It does
  not exist there — the command exits `2` with `unrecognized arguments: --path`. `--path`
  belongs to the npm `index.js` CLI only. The distribution surface table is split by owner,
  and `docs/getting-started.md` no longer implies otherwise.
- README said "three verified paths reach `SKILL.md`" and then showed two.
- README said all three channels were verified by CI while its own table left the
  `git clone` row unverified. Restated to what is actually checked: both packaged artifacts.
- README described the release gate's negative-control mode as removing "each installed
  asset". It covers four scenarios and never exercises `VERSION` or the console entry point.
- The quickstart output pasted into `README.md` and `docs/quickstart.md` cited commit
  `6bd9c9b`, which is not an ancestor of `main` and is not a valid object in this
  repository, so no reader could obtain it. It also reported the `SKILL.md` digest as
  7145 → `a63dd273` only by coincidence of a CRLF checkout; the git blob is
  7145 bytes / `sha256:bd70f42ce11d1713`, which is what CI and every Linux and macOS user
  sees. Both the digest and the commit citation are corrected, and the duplicated block
  was removed from the README in favour of a link so it cannot drift again.
- npm publishing with `NPM_TOKEN` no longer passes `--provenance`. A classic
  long-lived token cannot mint a Sigstore attestation, so the flag made npm
  attempt an attestation it could not produce. Provenance remains on the OIDC
  Trusted Publishing path only.
- The npm Trusted Publishing version gate is now a numeric semver comparison
  instead of the pattern `^11\.(5[1-9]|[6-9][0-9])\.|^1[2-9]\.`, which wrongly
  rejected legitimate versions including npm 11.9.0 and 11.19.0.
- The `publish-release` workflow no longer fails on green commits. Its `verify`
  job queried the required check runs exactly once, saw `pending` while the
  validation workflow was still starting, and refused to tag. It now polls with a
  bounded 5-minute deadline and refuses only on a genuine `failure`,
  `cancelled`, `timed_out`, or a check that never reaches a terminal state.

### Changed

- Publishing with `NPM_TOKEN` is now a deliberate opt-in via the
  `use_token_fallback` `workflow_dispatch` input (boolean, default `false`)
  instead of an automatic fallback triggered by the mere presence of the secret.
  A stale secret can no longer silently downgrade a publish. The requested mode
  fails closed when its credential is absent.

- npm is a supported distribution channel again and `npm publish` is
  re-enabled. Trusted Publishing via OIDC is the primary credential path, and is
  the only automatic one.
  No version bump is included: the published 1.1.0 tarball was verified healthy
  (`require()` and `npx quantum-reasoning --validate` both succeed).

- README is 246 → 180 lines after deleting a 50-line output block that was
  byte-identical to the one in `docs/quickstart.md`, and sections that restated
  `SKILL.md` verbatim. No coverage was lost: the frozen release contract, the
  reference-controller API, the benchmark harness's scripts and schemas, and the
  test and CI story were added in the space reclaimed.

### Added

- README now documents the frozen release contract: twelve public names in
  `reference/branch_controller.py` are asserted by
  `bin/check_release_contract.py`, and renaming any one of them halts the release.
  `WEIGHTS` is deliberately excluded so the scoring model can change freely.
- README now lists every public reference-controller function and type, rather than
  naming one of seventeen.
- README now names `benchmark/validate_submission.py`, `benchmark/paths.py`, the four
  JSON Schemas, and shows a real `benchmark/evaluate.py` invocation with its
  `--cases-dir` and `--max-bytes` confinement.
- README now states the test and CI surface: 1,575 of 3,635 Python lines across
  9 test modules, on `unittest`, Python 3.10–3.14, Linux/Windows/macOS, with the
  toolchain double-pinned in `pyproject.toml` and `constraints.txt`.
- README and `CONTRIBUTING.md` now mention `codemeta.json`, the five issue templates
  and the pull-request template.
- `CONTRIBUTING.md` gained `Toolchain pinning` and `Release version` sections, which
  the README links to by anchor.

## [1.1.0] - 2026-10-02

### Fixed

- The published wheel is no longer an empty shell: `SKILL.md`, `VERSION`,
  `reference/`, `benchmark/`, `docs/` and `examples/` now ship inside the
  distribution instead of only in the source tree.
- The npm entry point no longer executes `SKILL.md` as JavaScript. `require()`,
  `bin/quantum-reasoning` and `npm test` all work; the previous version threw a
  `SyntaxError` on any import.
- The npm tarball no longer ships `.github/`, `tests/` and `pyproject.toml`.
- Version drift is removed. `VERSION`, `pyproject.toml`, `package.json`,
  `CITATION.cff`, `CHANGELOG.md` and the installed metadata are now asserted to
  be identical by CI.

### Fixed

- `benchmark/validate_submission.py` used a bare `import evaluate`, which only
  resolved when the script's own directory happened to be on `sys.path`.
  `python -m benchmark.validate_submission` failed with `ModuleNotFoundError`;
  both invocations now work.

### Added

- `bin/quantum-reasoning` console script that validates the packaged skill
  contract, installable via `pip install quantum-reasoning-skill`.
- A release contract gate that installs the built wheel and fails the release
  unless the skill contract ships in the distribution, the documented console
  entry point runs, and the reference branch controller imports and is callable.
  A negative control proves the gate fails when an installed asset is removed.
- CI jobs for lint (`ruff`), type checking (`mypy --strict`) and coverage with a
  ratcheting threshold.
- CI build job that runs `python -m build` and `twine check` on every change.
- CI job that installs the built wheel and verifies the skill contract, so the
  distribution is validated as a consumer would see it.

### Changed

- Release automation no longer uses `workflow_run`. Privileged publishing is
  gated on `push` to the default branch with no write permissions on
  untrusted events.
- Actions are pinned to full commit SHAs, workflow permissions are least
  privilege, and `continue-on-error` was removed from publish steps.
- Branch protection on `main` requires these six check contexts before a push
  can land: `repository contract`, `lint`, `types`, `coverage`,
  `build distributions`, `installed API contract`. It also blocks force-push,
  branch deletion and non-linear history, and applies to administrators.
  Separately, ruleset `main-protection` (id `24343853`) blocks deletion and
  force-push with no bypass actors. Required status checks are enforced by
  branch protection, **not** by the ruleset: `required_status_checks` could not
  be added to the ruleset through the API on this plan, and neither could
  `required_pull_request`. Direct pushes to `main` are therefore still
  permitted as long as the six checks pass. This is a known gap.
- Python CI matrix covers 3.10 through 3.14 on Linux plus a Windows job.

## [0.3.1] - 2026-09-07

### Added

- Community benchmark contribution policy in `CONTRIBUTING.md`.
- GitHub **Benchmark result**, **Bug report**, and **Feature request** issue forms.
- Pull-request checklist for tests, documentation, benchmark integrity, and sensitive-data hygiene.
- Draft 2020-12 JSON Schemas for benchmark cases, result rows, experiment metadata, and comparison output.
- `benchmark/validate_submission.py` for machine-validating reproducible community benchmark bundles.
- Tests that reject missing benchmark artifacts, tampered comparisons, and incomplete integrity metadata.
- Capability-based host compatibility contract in `docs/COMPATIBILITY.md`.
- Generic native-skill, persistent-instruction, and controller-assisted integration examples.
- `SECURITY.md` vulnerability-reporting policy.
- `CITATION.cff` research-software citation metadata.

### Changed

- Benchmark documentation now explicitly assigns real-model evaluation to users and contributors rather than requiring maintainer-run access to every model/provider.
- Community benchmark PRs now include the exact `cases.jsonl` used and are re-evaluated by CI from their raw baseline/skill files.
- Third-party benchmark submissions are treated as reproducible external measurements, not automatic project endorsements or universal performance claims.
- Release publishing now runs only after `validate-skill` succeeds on `main`; a failed validation cannot publish a release.
- GitHub Actions dependencies are pinned to exact commit SHAs and CI enforces future pinning.
- CI now validates schemas, version/citation consistency, host/documentation links, and community result bundles.

## [0.3.0] - 2026-09-07

### Added

- Deterministic reference branch controller with explicit scoring and state transitions.
- Shared-assumption and semantic-correlation penalty.
- Quantified dormant/rejected state rules and branch revival triggers.
- Uncertainty-based recommended search width.
- Explicit collapse criteria and leader-margin checks.
- Measurement specification documenting formulas and calibration requirements.
- Reproducible baseline-vs-skill benchmark protocol.
- Seed benchmark cases and JSONL result schema.
- Benchmark evaluator for accuracy, token/tool cost, latency, branch diversity, error recovery and contradiction resolution.
- Behavioral unit tests for the branch controller and benchmark evaluator.
- CI checks for Python compilation, benchmark schema validation and behavioral tests.
- Automated GitHub tag and Release publishing driven by the `VERSION` file.

### Changed

- `SKILL.md` now distinguishes qualitative protocol rules from unvalidated reference thresholds.
- `README.md` now documents the measurable framework and makes clear that empirical performance improvement has not yet been demonstrated.
