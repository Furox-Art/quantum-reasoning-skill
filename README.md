# Quantum Reasoning Skill

[![PyPI](https://img.shields.io/pypi/v/quantum-reasoning-skill)](https://pypi.org/project/quantum-reasoning-skill/)
[![npm](https://img.shields.io/npm/v/quantum-reasoning-skill)](https://www.npmjs.com/package/quantum-reasoning-skill)
[![PyPI stats](https://img.shields.io/badge/PyPI%20stats-informational)](https://pypi.org/project/quantum-reasoning-skill/#stats)
[![License](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

A model-facing [Agent Skill](SKILL.md) that keeps several genuinely different hypotheses
alive, tests each against evidence and tools, revives alternatives when new evidence arrives,
and collapses to the best-supported answer only at the end. It is a **metaphor, not quantum
computing** — "measurement" means letting evidence collapse a branch.

> **Status: protocol implemented, controller benchmark published, model evaluation pending.**
> The skill contract, the reference controller, the benchmark harness and a deterministic
> falsification benchmark are here and run. **A baseline-vs-skill model evaluation has NOT
> been published**, so this project makes **no claim that it improves any language model's
> accuracy.** See [Benchmark status](#benchmark-status) before citing any number from here.

## Quick start

`SKILL.md` is the deliverable. Three channels reach it (current versions:
[Channel versions](#channel-versions)):

```bash
# 1. from a clone — nothing to install (current packaging: 1.2.3)
git clone https://github.com/Furox-Art/quantum-reasoning-skill.git
cd quantum-reasoning-skill
python docs/quickstart.py

# 2. from PyPI — SKILL.md ships inside the 1.2.3 wheel
pip install quantum-reasoning-skill
quantum-reasoning --validate

# 3. from npm — all three channels are on 1.2.3
npm i quantum-reasoning-skill
npx quantum-reasoning --validate
```

Copy `SKILL.md` into your host's skill directory, keeping the YAML front matter.
Requires Python 3.11 or newer and, for the npm wrapper, Node.js 20 or newer.
[`docs/getting-started.md`](docs/getting-started.md) walks the install; prompt shapes are in
[`examples/usage.md`](examples/usage.md), host integration shapes in
[`examples/host-integration.md`](examples/host-integration.md), and required host
capabilities in [`docs/COMPATIBILITY.md`](docs/COMPATIBILITY.md).

`docs/quickstart.py` verifies the checkout, parses the front matter, exercises the controller
and smoke-tests the benchmark harness; it calls no model and invents no metrics. **Its
verified output is in [`docs/quickstart.md`](docs/quickstart.md)**, which is the single source
for it — including the scenario where the thresholds *refuse* to collapse, the clearest
evidence they are uncalibrated defaults. It is not duplicated here, because a pasted copy
drifts.

## Distribution and the surface it exposes

Three channels ship `SKILL.md`, and all three are on **1.2.3**: a `git clone` of
`main`, the PyPI wheel and the npm tarball.

### Channel versions

| channel | current version |
| --- | --- |
| `git clone` of `main` | `1.2.3` |
| PyPI | `1.2.3` |
| npm | `1.2.3` |

An earlier attempt to publish npm `1.2.0` failed with an `E404` response to the
`PUT` request (publish workflow run `39672649928`), a publisher/credential
configuration issue rather than a packaging failure. That is resolved: npm
serves `1.2.3`, its `latest` tag points at it, and the tarball carries the
1.2.3 content. npm skipped `1.2.1`: that release commit left `SKILL.md`'s
version behind, the publish guard refused, and `1.2.2` shipped the lockstep
fix (see [CHANGELOG.md](CHANGELOG.md)); PyPI did serve `1.2.1`.

The PyPI wheel (1.2.3 packaging: `SKILL.md`, `VERSION`, `reference/`,
`benchmark/`, `docs/` and `examples/` ship under the
`quantum_reasoning_skill/` package namespace, plus a `quantum-reasoning` console
script backed by `quantum_reasoning_skill.cli`); and the npm tarball (1.2.3:
`SKILL.md`, `VERSION`, `index.js`, `package.json`, `LICENSE` and `README.md`;
the `quantum-reasoning` bin is declared in `package.json` and points at
`index.js`). Both packaged artifacts are verified against the
**built** artifact, not a checkout. Checkouts and installed distributions use
the same canonical paths: the reference controller and benchmark harness live
under `quantum_reasoning_skill/`, so the wheel and the source tree expose one
import layout.

### Supply-chain attestations

Only some published versions carry a build attestation, so check before relying on one:

| release | npm attestation | PyPI PEP 740 attestation |
| --- | --- | --- |
| `1.1.0` (npm and PyPI) | yes — SLSA provenance and npm publish attestation, Sigstore | yes — PEP 740 per-file provenance |
| `1.1.1` (npm and PyPI) | **no** — token publish path | yes — PEP 740 per-file provenance |
| `1.1.2`–`1.1.5` (npm and PyPI) | **no** — token publish path | yes — PEP 740 per-file provenance |
| `1.2.0` (npm and PyPI) | yes — SLSA provenance and npm publish attestation, Sigstore | yes — PEP 740 per-file provenance |
| `1.2.2` (npm and PyPI) | yes — SLSA provenance and npm publish attestation, Sigstore | yes — PEP 740 per-file provenance |
| `1.2.3` (npm and PyPI) | yes — SLSA provenance and npm publish attestation, Sigstore | yes — PEP 740 per-file provenance |

Version `1.1.1` was published through the long-lived-token path on npm and has no attestation.
Versions before `1.1.0` likewise carry no attestation on either registry.
That path cannot produce a Sigstore record. npm attestations are bound to a publish
event and cannot be added afterwards, so
this is permanent for that version. The npm package itself is unchanged and passes the same
release contract as every other version; only the npm provenance *record* is missing. The npm
releases `1.1.2`, `1.1.3`, `1.1.4` and `1.1.5` have no attestation either. `1.2.1` reached
PyPI only, with PEP 740 per-file provenance; it was never published to npm. Every PyPI release
from `1.1.0` through `1.2.3` carries PEP 740 per-file provenance.

If you need to verify how a build was produced, use `1.2.3` (or `1.2.2`): it is attested on
both channels, as are `1.2.0` and `1.1.0` on npm and PyPI. To check an attestation
yourself:

```bash
curl -sS -o /dev/null -w '%{http_code}\n' \
  https://registry.npmjs.org/-/npm/v1/attestations/quantum-reasoning-skill@1.2.2   # 200
curl -sS -o /dev/null -w '%{http_code}\n' \
  https://registry.npmjs.org/-/npm/v1/attestations/quantum-reasoning-skill@1.2.0   # 200
curl -sS -o /dev/null -w '%{http_code}\n' \
  https://registry.npmjs.org/-/npm/v1/attestations/quantum-reasoning-skill@1.1.1   # 404
curl -sS -o /dev/null -w '%{http_code}\n' \
  https://pypi.org/integrity/quantum-reasoning-skill/1.1.1/quantum_reasoning_skill-1.1.1-py3-none-any.whl/provenance   # 200
```

A missing attestation is not evidence of tampering. Versions are locked
across `VERSION`, `pyproject.toml`, `package.json`, `CITATION.cff` and `CHANGELOG.md` — read
the value from `VERSION`, not a badge ([details](CONTRIBUTING.md#toolchain-pinning)).

There is **no `ReasoningSession` class**. An earlier README claimed one, it never existed, and
asserting it made the release gate unsatisfiable. The real surface is two *non-compatible*
CLIs plus a library:

| Surface | Flags it actually accepts |
| --- | --- |
| `quantum-reasoning` — **Python** console script; implementation `quantum_reasoning_skill.cli` (checkout launcher: [`bin/quantum-reasoning`](bin/quantum-reasoning)) | `--skill-file PATH`, `--validate`, `--json`, `--quiet`, `--help` |
| `npx quantum-reasoning` — **npm** CLI ([`index.js`](index.js)) | `--validate`, `--json`, `--path`, `--help` |
| `quantum_reasoning_skill.reference.branch_controller` — Python library | importable; see [Reference controller](#reference-controller) |
| `quantum_reasoning_skill/SKILL.md`, `quantum_reasoning_skill/VERSION` | the shipped asset, as package data |

`--path` is npm-only; `--skill-file` and `--quiet` are Python-only. An unsupported flag exits
`2`.

## Release contract

Publishing runs through four workflows: `publish-release.yml` creates the tagged
GitHub Release, `pypi-release.yml` publishes the wheel/sdist to PyPI and
`npm-publish.yml` publishes the tarball to npm — both through OIDC trusted
publishing by default (tokens only via explicit `workflow_dispatch` opt-in;
npm publishes with `--provenance` and the `latest`/`next` dist-tags) — and
`sign-release.yml` attaches a cosign-signed source archive (`.sigstore`
bundle) to the GitHub Release.

[`bin/check_release_contract.py`](bin/check_release_contract.py) is the gate CI runs before
any release. It asserts that `SKILL.md` resolves inside the installed wheel, that the
`quantum-reasoning` entry point is installed and succeeds against the installed asset, that
`quantum_reasoning_skill.reference.branch_controller` imports with a callable API, and that the version agrees
everywhere.

**Twelve public names in `quantum_reasoning_skill/reference/branch_controller.py` are frozen** — `DEFAULT_THRESHOLDS`,
`Branch`, `BranchMetrics`, `BranchState`, `Thresholds`, `branch_score`, `classify_branch`,
`collapse_decision`, `diversity_ratio`, `recommended_width`, `uncertainty_from_branches`,
`update_branch_state`. Renaming or removing any one **halts the release**. `WEIGHTS` is
deliberately *not* on the list: the scoring model can change without breaking the contract.

A **negative-control mode** proves the gate is fail-closed across four scenarios — removing
the installed `SKILL.md`, emptying it, and feeding the controller check a stub missing its
public API and a module returning wrong values — requiring each to be rejected. It does **not**
exercise `VERSION` or the console entry point.

## Reference controller

The control loop behind the protocol: it scores branches, moves them between `active` /
`dormant` / `rejected`, revives recoverable ones, and decides when a search may collapse. It
never generates reasoning and never calls a model — it only consumes measurements you supply.

| Function | Role |
| --- | --- |
| `WEIGHTS`, `DEFAULT_THRESHOLDS`, `Thresholds` | the scoring model: per-metric weights, and the state / revival / collapse thresholds |
| `BranchMetrics`, `Branch`, `BranchState` | input types; `BranchMetrics` values are validated to `[0, 1]` when scored (`branch_score` / `effective_independence` raise; construction alone does not reject) |
| `branch_score`, `effective_independence` | weighted score in `[0, 1]`, after penalising branches that share assumptions or near-duplicate a leader |
| `classify_branch`, `update_branch_state`, `should_revive` | move a branch to `dormant` or `rejected`, or revive it on material new evidence |
| `collapse_decision` | `(can_collapse, reason, leader)`; refuses when the margin is too small or a strong alternative is unresolved. The high-information guard runs **before** the generic margin check — its band sits inside the generic one, so the other order hides it |
| `uncertainty_from_branches`, `normalized_entropy` | normalised Shannon entropy over surviving branch scores |
| `recommended_width` | uncertainty → suggested branch count for the next step |
| `diversity_ratio`, `rank_branches` | fraction of branch pairs that are materially distinct; ordering helper |

Weights and thresholds are **reference defaults, not validated constants** —
[`docs/MEASUREMENT.md`](docs/MEASUREMENT.md) gives the formulas and the list of values that
must be calibrated first.

## Benchmark harness

[`quantum_reasoning_skill/benchmark/`](quantum_reasoning_skill/benchmark/README.md) measures whether the skill helps rather than merely
producing more text: `quantum_reasoning_skill/benchmark/evaluate.py` (evaluator),
`quantum_reasoning_skill/benchmark/validate_submission.py`
(machine-validates a reproducible bundle), `quantum_reasoning_skill/benchmark/paths.py`
(path confinement that rejects `..` traversal and symlink escapes),
`quantum_reasoning_skill/benchmark/cases.jsonl`, and four JSON Schemas — `case`,
`result`, `metadata`, `comparison`.

```bash
# first create skill-results.jsonl (see quantum_reasoning_skill/benchmark/README.md);
# --skill is required and a missing file exits 2 instead of fabricating rows
python quantum_reasoning_skill/benchmark/evaluate.py \
  --cases quantum_reasoning_skill/benchmark/cases.jsonl \
  --skill skill-results.jsonl
```

`--cases` is optional: it defaults to the packaged seed cases. Paths are resolved against the
current working directory, so the command above runs unchanged from a fresh clone. If a named
file does not exist the evaluator prints a typed error, names the flag, and exits 2 — it never
substitutes placeholder rows, because a fabricated measurement is worse than a missing one.
Inputs are confined to `--cases-dir` (default: each input's own directory;
when `--cases-dir` is not given, `--output` must stay inside the current
working directory), `--output` must stay inside it, and reads are bounded by `--max-bytes`. Both
`python quantum_reasoning_skill/benchmark/evaluate.py` and
`python -m quantum_reasoning_skill.benchmark.evaluate` work.

The harness also ships a **synthetic** score-outcome reliability diagnostic,
`quantum_reasoning_skill/benchmark/reliability.py`:

```bash
python -m quantum_reasoning_skill.benchmark.reliability            # calibrated by construction
python -m quantum_reasoning_skill.benchmark.reliability --miscalibration 0.25   # negative control
```

It generates seeded pseudo-random scores and outcomes — **no model, no real task** — and
measures reliability bins, expected calibration error and Brier score, checking that the
measurement machinery detects a known, injected calibration defect. Every artifact it emits
is labeled `"synthetic": true` with a disclaimer next to the numbers. It is a sanity check of
the harness, **not evidence about reasoning performance**; see
[`quantum_reasoning_skill/benchmark/README.md`](quantum_reasoning_skill/benchmark/README.md).

## Tests, tooling and governance

About **57% of the Python here is tests** — 9,149 of 16,160 lines across **36 test modules**,
run with the standard library's `unittest` on Python 3.11–3.14 (Linux) and 3.12 (Windows, macOS).
They cover the controller, the benchmark harness, import hardening, path boundaries,
dependency-lock drift and release-gate polling; the documented benchmark command run as a
subprocess against a clean copy of the tree; the `paths` filters that decide when a release
publishes, derived from `pyproject.toml` and `package.json` rather than hand-listed; and
`tests/test_docs_counts.py`, which recomputes the counts in this paragraph so they cannot go
stale, beside `tests/test_readme_badges.py` keeping this file's badges honest. The toolchain is
pinned twice — `pyproject.toml`'s `dev` group with
`==`, and [`constraints.txt`](constraints.txt) with `==` **and** `--hash` digests for the full
transitive closure ([details](CONTRIBUTING.md#toolchain-pinning)).

All numeric comparisons of committed artifacts in the suite use one documented tolerance
(`conftest.NUMERIC_TOLERANCE = 1e-6`), chosen because the committed artifacts round their
floats to six decimals — exact equality rejects correct artifacts
([rationale](docs/MEASUREMENT.md#numeric-tolerance-for-artifact-comparisons)).
(Direct `assertEqual` on exact float values in individual unit tests is the
documented exception.)

Also here: [`codemeta.json`](codemeta.json) for machine-readable citation beside
[`CITATION.cff`](CITATION.cff); five issue templates (bug, feature, question, benchmark
result, plus a chooser in `config.yml`) and a pull-request template; a
[Code of Conduct](CODE_OF_CONDUCT.md) with a scientific-integrity section; a
[Security policy](SECURITY.md).

## The protocol

`SKILL.md` is the normative contract. In short: **frame** the problem (verified vs assumed) →
**open branches** (genuinely different, not paraphrases) → **evaluate independently** (on
evidence, not eloquence) → **cross-check** (independently reached conclusions get reinforced)
→ **prune and revive** (kill contradicted paths, keep dormant ones recoverable) → **collapse**
(only when one path is clearly better supported). `SKILL.md` also scopes when *not* to use it:
trivially answerable questions should not pay branching cost.

## Benchmark status

**What has been measured — the controller, not the model.** On 9 deterministic falsification
scenarios, the multi-hypothesis branch controller achieved **100% final accuracy versus 22%**
for a single-hypothesis policy that commits to its first leader (0/4 on falsification
scenarios, 0/3 on revival scenarios; both policies scored 2/2 on the control scenarios). It
abandoned the falsified hypothesis at the same evidence step the falsification arrived, and
revived a dormant alternative (or an explicitly reopened rejected one) in 3/3 revival
scenarios. Confidence calibration showed **no difference** (Brier score 0.033 vs 0.033), and
the accuracy gain cost **108.5% more tokens** per scenario. Methodology and reproduction:
[`quantum_reasoning_skill/benchmark/falsification/METHODOLOGY.md`](quantum_reasoning_skill/benchmark/falsification/METHODOLOGY.md).

These results measure the reference decision controller on **synthetic evidence streams**, not
any language model. `quantum_reasoning_skill/benchmark/cases.jsonl` holds six deterministic smoke-test cases that
prove the harness runs; they are explicitly **not sufficient evidence of reasoning
improvement**. A baseline-vs-skill **model** evaluation has not been published, so this
project makes **no claim that it improves any language model's accuracy or costs less
compute.** Anyone can evaluate on models they have access to; every submitted
number must carry provenance (script, skill commit, provider and exact model version, run date,
sampling parameters, repetitions, platform), and one positive run establishes no general claim.
Rules: [CONTRIBUTING.md](CONTRIBUTING.md#benchmark-provenance-requirements).

### Pending: the real-task evaluation protocol

The model evaluation above is **pending, not done**. No API access to a language model is
assumed by this repository; real-task runs are community-run. The synthetic reliability
diagnostic in the harness checks the measurement machinery only — it is explicitly synthetic
and **cannot substitute for this protocol**. When a real evaluation is run, it must follow:

1. **Task set** — difficult, held-out tasks with verifiable answers from the target domains,
   kept separate from any prompt used while designing or tuning the skill. The packaged seed
   cases are smoke tests, not an evaluation set.
2. **Two conditions, one setup** — the same model and model version, task set, tool access,
   sampling parameters and token budget, run once without `SKILL.md` (baseline) and once with
   it (skill). Record one result row per case in the documented JSONL shape.
3. **Repetitions and failures** — multiple repetitions per case for stochastic models, with
   seeds where the provider supports them; refusals, timeouts and errors are retained, never
   silently dropped.
4. **Computed comparison** — `quantum_reasoning_skill/benchmark/evaluate.py` produces the
   accuracy/cost comparison from the raw rows; `comparison.json` is never hand-edited.
5. **Provenance and validation** — the full metadata and artifact bundle required by
   [CONTRIBUTING.md](CONTRIBUTING.md#benchmark-provenance-requirements), checked with
   `quantum_reasoning_skill/benchmark/validate_submission.py` before submission.
6. **Claim gate** — a single positive run establishes no general claim. Until such runs are
   published and replicated, the project's position stays: **no performance claim**.

## How it compares

This table describes *mechanisms*, not measured performance. Nothing here has been
benchmarked against the rows above it.

| Approach | Mechanism | Limitation |
| --- | --- | --- |
| Chain-of-Thought ([Wei et al., 2022](https://arxiv.org/abs/2201.11903)) | One linear reasoning path | Early anchoring; alternatives are never kept alive |
| Tree-of-Thought ([Yao et al., 2023](https://arxiv.org/abs/2305.10601)) | Branch plus heuristic scoring | Scoring is fixed in advance; no evidence weighting or revival |
| Self-consistency ([Wang et al., 2022](https://arxiv.org/abs/2203.11171)) | Samples one prompt N times | Paraphrase diversity, not hypothesis diversity |
| **This skill** | Branches with evidence-weighted scores, correlation penalties, dormancy with revival, explicit collapse criteria | **Not yet validated:** no published result. Branch breadth costs tokens and latency. Needs a host that persists instructions. |

## Documentation

Everything lives in [`docs/index.md`](docs/index.md) — getting started, quickstart and its
verified output, measurement methodology, host compatibility, report forms. Release history:
[CHANGELOG.md](CHANGELOG.md). License: [MIT](LICENSE).

## Related projects

Part of the Furox scientific-computing portfolio: independently versioned projects that pair agent-facing interfaces (MCP servers and Agent Skills) with deterministic, fail-closed verification.

- [scientific-computing-system](https://github.com/Furox-Art/scientific-computing-system) — zero-dependency Python numerics with run manifests.
- [scientific-computing-system-2.0](https://github.com/Furox-Art/scientific-computing-system-2.0) — NumPy/SciPy/pandas build with replayable fit records.
- [scientific-toolkit](https://github.com/Furox-Art/scientific-toolkit) — MCP gateway over nine research tools.
- [axiomize](https://github.com/Furox-Art/axiomize) — unit-checked modeling engine with SBML, CellML and Modelica export.
- [axiomize-quantum-skills-2.0](https://github.com/Furox-Art/axiomize-quantum-skills-2.0) — modeling engine plus quantum-inspired reasoning bundle.
- [plan-auditor](https://github.com/Furox-Art/plan-auditor) — evidence-based completion gate for coding agents.
- [nomosguard](https://github.com/Furox-Art/evidence-ledger-policy-gate) — deterministic security decision layer with a hash-chained ledger.
- [eq-layer](https://github.com/Furox-Art/eq-layer) — interaction-policy layer that decides how an agent speaks.
- [literature-evidence-mcp](https://github.com/Furox-Art/literature-evidence-mcp) — literature MCP server with a hash-chained evidence ledger.
- [repocraft](https://github.com/Furox-Art/deterministic-recipe-scaffolder) — byte-deterministic project scaffolding.
