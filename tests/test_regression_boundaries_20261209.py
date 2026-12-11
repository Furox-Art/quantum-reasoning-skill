"""Regression tests for benchmark/controller boundary validation."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import conftest
from quantum_reasoning_skill.benchmark import evaluate
from quantum_reasoning_skill.benchmark.reliability import (
    generate_synthetic_pairs,
    reliability_diagnostic,
)
from quantum_reasoning_skill.benchmark.validate_submission import validate_metadata
from quantum_reasoning_skill.cli import package_version, parse_front_matter
from quantum_reasoning_skill.reference.branch_controller import (
    BranchMetrics,
    Thresholds,
    diversity_ratio,
)

CASE = {"id": "1", "domain": "math", "prompt": "2+2?", "accepted_answers": ["4"]}


def _result(case_id: object) -> dict:
    return {
        "case_id": case_id,
        "answer": "4",
        "tokens": 1,
        "tool_calls": 0,
        "latency_ms": 1,
    }


class ValidateCaseTests(unittest.TestCase):
    def test_rejects_bad_field_types_and_blank_values(self) -> None:
        bad_cases = [
            {**CASE, "id": ""},
            {**CASE, "id": True},
            {**CASE, "domain": 123},
            {**CASE, "domain": "  "},
            {**CASE, "prompt": None},
            {**CASE, "prompt": "   "},
            {**CASE, "accepted_answers": [""]},
            {**CASE, "accepted_answers": [None]},
            {**CASE, "accepted_answers": [123]},
            {**CASE, "accepted_answers": [True]},
        ]
        for case in bad_cases:
            with self.subTest(case=case), self.assertRaises(ValueError):
                evaluate.validate_case(case)

    def test_accepts_valid_case(self) -> None:
        evaluate.validate_case(CASE)


class SummarizeTypingTests(unittest.TestCase):
    def test_case_id_matching_is_type_exact(self) -> None:
        with self.assertRaises(ValueError):
            evaluate.summarize([CASE], [_result(1)])

    def test_int_case_and_result_ids_still_match(self) -> None:
        int_case = {**CASE, "id": 1}
        summary = evaluate.summarize([int_case], [_result(1)])
        self.assertEqual(summary["accuracy"], 1.0)


class PercentChangeTests(unittest.TestCase):
    def test_overflow_is_rejected_not_inf(self) -> None:
        with self.assertRaises(ValueError):
            evaluate.percent_change(1e308, 5e-324)


class DuplicateJsonKeyTests(unittest.TestCase):
    def test_read_jsonl_rejects_duplicate_keys(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rows.jsonl"
            path.write_text('{"case_id": "a", "case_id": "b"}\n', encoding="utf-8")
            with self.assertRaises(ValueError):
                evaluate.read_jsonl(path)


class BranchMetricsValidationTests(unittest.TestCase):
    def _metrics(self, **overrides: object) -> BranchMetrics:
        values: dict[str, object] = {
            "evidence": 0.5,
            "verification": 0.5,
            "independence": 0.5,
            "information_gain": 0.5,
            "contradiction": 0.1,
            "unresolved_assumptions": 0.1,
            "normalized_cost": 0.1,
        }
        values.update(overrides)
        return BranchMetrics(**values)  # type: ignore[arg-type]

    def test_rejects_bool_and_string_values(self) -> None:
        with self.assertRaises(TypeError):
            self._metrics(evidence=True).validate()
        with self.assertRaises(TypeError):
            self._metrics(evidence="0.5").validate()

    def test_thresholds_reject_non_finite(self) -> None:
        with self.assertRaises(ValueError):
            Thresholds(collapse_score=float("nan"))
        with self.assertRaises(ValueError):
            Thresholds(dormant_score=float("inf"))

    def test_diversity_ratio_validates_threshold_before_empty_return(self) -> None:
        with self.assertRaises(ValueError):
            diversity_ratio([], duplicate_threshold=2.0)
        with self.assertRaises(ValueError):
            diversity_ratio([], duplicate_threshold=float("nan"))
        self.assertEqual(diversity_ratio([]), 1.0)


class ReliabilityValidationTests(unittest.TestCase):
    def test_huge_int_score_is_value_error_not_overflow(self) -> None:
        with self.assertRaises(ValueError):
            reliability_diagnostic([(10**400, 1)])

    def test_bins_must_be_int(self) -> None:
        with self.assertRaises(TypeError):
            reliability_diagnostic([(0.5, 1)], bins=True)  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            reliability_diagnostic([(0.5, 1)], bins=2.5)  # type: ignore[arg-type]

    def test_generate_rejects_bool_seed_and_samples(self) -> None:
        with self.assertRaises(TypeError):
            generate_synthetic_pairs(seed=True, samples=2)
        with self.assertRaises(TypeError):
            generate_synthetic_pairs(seed=1, samples=True)  # type: ignore[arg-type]


class RunDateTests(unittest.TestCase):
    def _meta(self, run_date: object) -> dict:
        return {
            "provider": "p",
            "model": "m",
            "skill_version": "1.2.3",
            "run_date": run_date,
            "repetitions_per_case": 1,
            "failures_recorded": True,
            "baseline": {
                "instruction_config": "baseline",
                "sampling": {},
                "tool_availability": [],
                "context_limit": 1000,
                "output_limit": 100,
            },
            "skill": {
                "instruction_config": "SKILL.md",
                "sampling": {},
                "tool_availability": [],
                "context_limit": 1000,
                "output_limit": 100,
            },
        }

    def test_rejects_non_iso_calendar_dates(self) -> None:
        for bad in ("20261018", "2026-W42-7", "2026-13-01"):
            with self.subTest(run_date=bad), self.assertRaises(ValueError):
                validate_metadata(self._meta(bad))

    def test_accepts_calendar_date(self) -> None:
        validate_metadata(self._meta("2026-10-18"))


class CliParsingTests(unittest.TestCase):
    def test_front_matter_rejects_duplicate_keys(self) -> None:
        with self.assertRaises(ValueError):
            parse_front_matter("---\nname: a\nname: b\n---\nbody\n")

    def test_front_matter_tolerates_bom(self) -> None:
        fields, _end = parse_front_matter("\ufeff---\nname: quantum-reasoning\n---\nbody\n")
        assert fields["name"] == "quantum-reasoning"

    def test_package_version_tolerates_invalid_utf8(self) -> None:
        import quantum_reasoning_skill.cli as cli_module

        original = cli_module._candidate_version_paths
        try:
            with tempfile.TemporaryDirectory() as tmp:
                bad = Path(tmp) / "VERSION"
                bad.write_bytes(b"\xff\xfe")
                cli_module._candidate_version_paths = lambda: [bad]  # type: ignore[assignment]
                self.assertIsNone(package_version())
        finally:
            cli_module._candidate_version_paths = original


# --- Final hunt (2026-12-10): determinism verdict integrity, strict
# --- parsers, finite guards, and spawn/output safety.


def _det_module():
    import importlib.util

    path = Path(__file__).resolve().parents[1] / "scripts" / "determinism_matrix.py"
    spec = importlib.util.spec_from_file_location("qrs_determinism_matrix", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _det_manifest(runs, label="baseline"):
    return {
        "audit": "determinism-matrix",
        "schema_version": 1,
        "runs": runs,
    }


def _det_run(sha, **extra):
    run = {
        "hash_seed": "0",
        "threads": 1,
        "repeat": 0,
        "stdout_sha256": sha,
        "exit_code": 0,
    }
    run.update(extra)
    return run


class RegressionBoundaryFunctionTests(unittest.TestCase):
    def _tmp_path(self) -> Path:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        return Path(directory.name)

    def _patch(self, target: object, name: str, value: object) -> None:
        patcher = mock.patch.object(target, name, value)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _chdir(self, path: Path) -> None:
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(path)

    def test_determinism_manifest_rejects_forged_digests_and_duplicates(self) -> None:
        dm = _det_module()
        good = _det_run("a" * 64)
        forged = _det_run("FORGED-NOT-HEX")
        errors = dm.manifest_errors(_det_manifest([forged]), "baseline")
        assert any("stdout_sha256" in e for e in errors), errors

        dup = dm.manifest_errors(_det_manifest([good, dict(good)]), "baseline")
        assert any("duplicate" in e for e in dup), dup

        bad_artifacts = _det_run("b" * 64, artifacts=[{"path": "x", "sha256": "EVIL"}])
        errors2 = dm.manifest_errors(_det_manifest([bad_artifacts]), "baseline")
        assert any("artifact" in e for e in errors2), errors2

    def test_determinism_compare_non_object_and_deep_manifests_usage_error(self) -> None:
        tmp_path = self._tmp_path()
        import subprocess
        import sys

        engine = Path(__file__).resolve().parents[1] / "scripts" / "determinism_matrix.py"
        bad = tmp_path / "bad.json"
        bad.write_text("[]", encoding="utf-8")
        result = subprocess.run(
            [sys.executable, str(engine), "compare", str(bad), str(bad)],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        assert result.returncode == 2
        assert "Traceback" not in result.stderr

        deep = tmp_path / "deep.json"
        deep.write_text("[" * 50000 + "]" * 50000, encoding="utf-8")
        result2 = subprocess.run(
            [sys.executable, str(engine), "compare", str(deep), str(deep)],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        assert result2.returncode == 2
        assert "Traceback" not in result2.stderr

    def test_determinism_probes_tolerate_bad_child_output(self) -> None:
        dm = _det_module()

        class Done:
            returncode = 0
            stdout = b"not json"
            stderr = b""

        self._patch(dm.subprocess, "run", lambda *a, **k: Done())
        report = dm.probe_threads(1, timeout=5)
        assert "error" in report
        report2 = dm.probe_environment("C.UTF-8", "UTC", timeout=5)
        assert "error" in report2

    def test_determinism_run_variant_bad_cwd_records_error(self) -> None:
        tmp_path = self._tmp_path()
        dm = _det_module()
        workload = tmp_path / "workload.py"
        workload.write_text("print('x')\n", encoding="utf-8")
        record = dm.run_variant(
            workload, [], "0", 1, 0, 5, tmp_path / "missing-dir", "inherit", "inherit"
        )
        assert record["exit_code"] != 0
        assert "error" in record or record.get("stderr_tail")

    def test_validate_bundle_rejects_duplicate_keys(self) -> None:
        tmp_path = self._tmp_path()
        import json as _json

        from quantum_reasoning_skill.benchmark.validate_submission import load_json

        dup = tmp_path / "dup.json"
        dup.write_text('{"a": 1, "a": 2}', encoding="utf-8")
        with self.assertRaises(ValueError):
            load_json(dup)
        assert _json.loads('{"a": 1}') == {"a": 1}

    def test_evaluate_rejects_nonfinite_ratio_operands(self) -> None:
        from quantum_reasoning_skill.benchmark.evaluate import percent_change, safe_ratio

        with self.assertRaises(ValueError):
            safe_ratio(float("inf"), 0)
        with self.assertRaises(ValueError):
            percent_change(float("inf"), 0)
        assert safe_ratio(1.0, 0) is None

    def test_evaluate_missing_telemetry_is_none_not_zero(self) -> None:
        from quantum_reasoning_skill.benchmark.evaluate import summarize

        cases = [{"id": "c1", "domain": "math", "prompt": "1+1?", "accepted_answers": ["2"]}]
        results = [
            {"case_id": "c1", "answer": "2", "tokens": 1, "tool_calls": 0, "latency_ms": 1.0}
        ]
        summary = summarize(cases, results)
        assert summary["revival_rate_per_case"] is None
        assert summary["error_recovery_rate_per_case"] is None

    def test_branch_controller_finite_and_bool_guards(self) -> None:
        from quantum_reasoning_skill.reference.branch_controller import (
            diversity_ratio,
            normalized_entropy,
            recommended_width,
        )

        with self.assertRaises(ValueError):
            normalized_entropy([0.5, 10**400])
        with self.assertRaises(ValueError):
            normalized_entropy([True, True])
        with self.assertRaises(ValueError):
            diversity_ratio([0.2], duplicate_threshold=10**400)
        with self.assertRaises(ValueError):
            diversity_ratio([True, False])
        with self.assertRaises(ValueError):
            recommended_width(True)

    def test_reliability_finite_bool_and_bins_guards(self) -> None:
        with self.assertRaises(ValueError):
            generate_synthetic_pairs(2, 1, miscalibration=10**400)
        with self.assertRaises(ValueError):
            generate_synthetic_pairs(2, 1, miscalibration=True)

    def test_softmax_rejects_nonfinite_and_survives_tiny_temperature(self) -> None:
        from quantum_reasoning_skill.benchmark.falsification.run_suite import _softmax_scores

        with self.assertRaises(ValueError):
            _softmax_scores({"a": float("inf")})
        with self.assertRaises(ValueError):
            _softmax_scores({"a": float("nan")})
        with self.assertRaises(ValueError):
            _softmax_scores({"a": 1.0}, temperature=10**400)
        probs = _softmax_scores({"a": 0.8, "b": 0.3}, temperature=5e-324)
        assert abs(sum(probs.values()) - 1.0) < 1e-9
        assert all(v == v and v >= 0 for v in probs.values())

    def test_brier_counts_missing_truth_term(self) -> None:
        from quantum_reasoning_skill.benchmark.falsification.run_suite import _brier_from_rows

        rows = [{"truth": "H_T", "probabilities": {"H_A": 0.9116, "H_B": 0.0884}}]
        expected = (0.9116**2 + 0.0884**2 + 1.0) / 3
        conftest.assert_close(_brier_from_rows(rows), expected)
        empty = [{"truth": "H_T", "probabilities": {}}]
        assert _brier_from_rows(empty) == 1.0

    def test_rank_branches_tie_break_is_deterministic(self) -> None:
        from quantum_reasoning_skill.reference.branch_controller import (
            Branch,
            BranchMetrics,
            rank_branches,
        )

        def mk(bid):
            return Branch(
                branch_id=bid,
                metrics=BranchMetrics(
                    evidence=0.0,
                    verification=0.0,
                    independence=0.0,
                    information_gain=0.0,
                    contradiction=0.0,
                    unresolved_assumptions=0.0,
                    normalized_cost=0.0,
                ),
            )

        ranked = rank_branches([mk("H_B"), mk("H_A")])
        assert ranked[0].branch_id == "H_A"

    def test_single_policy_never_claims_revival(self) -> None:
        from quantum_reasoning_skill.benchmark.falsification import run_suite as runner
        from quantum_reasoning_skill.benchmark.falsification.scenarios import (
            build_all_scenarios,
        )

        for scenario in build_all_scenarios():
            if scenario.revived_branch is None:
                continue
            result = runner._run_single_policy(scenario)
            assert result.revival_success is False, scenario.id

    def test_mean_latency_per_decision_is_step_weighted(self) -> None:
        from quantum_reasoning_skill.benchmark.falsification.run_suite import (
            ScenarioResult,
            aggregate,
        )

        def mk(policy, total_latency, steps):
            return ScenarioResult(
                scenario_id="s",
                scenario_type="control",
                policy=policy,
                final_answer="H_A",
                truth="H_A",
                correct=True,
                steps=steps,
                total_tokens=0,
                total_latency_ms=total_latency,
                mean_latency_ms=total_latency / len(steps) if steps else 0.0,
                switch_success=None,
                switch_delay_steps=None,
                wrong_leader_steps=0,
                revival_success=None,
                brier=None,
            )

        class _Step:
            pass

        results = [mk("single", 100.0, [_Step()]), mk("single", 0.0, [_Step()] * 12)]
        summary = aggregate(results)
        conftest.assert_close(summary["single"]["mean_latency_ms_per_decision"], 100.0 / 13)

    def test_evaluate_cli_malformed_inputs_exit_2_without_traceback(self) -> None:
        tmp_path = self._tmp_path()
        import subprocess
        import sys

        cases = tmp_path / "cases.jsonl"
        cases.write_text(
            '{"id": "c1", "domain": "m", "prompt": "?", "accepted_answers": ["2"]}\n',
            encoding="utf-8",
        )
        for payload in (b"\xff", b"{bad\n", b'{"case_id": 1, "case_id": 2}\n'):
            skill = tmp_path / "skill.jsonl"
            skill.write_bytes(payload)
            proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "quantum_reasoning_skill.benchmark.evaluate",
                    "--cases",
                    str(cases),
                    "--skill",
                    str(skill),
                ],
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
            assert proc.returncode == 2, (payload, proc.stdout, proc.stderr)
            assert "Traceback" not in proc.stderr

    def test_wait_for_checks_rejects_bad_payloads_cleanly(self) -> None:
        import importlib.util

        path = Path(__file__).resolve().parents[1] / "bin" / "wait_for_required_checks.py"
        spec = importlib.util.spec_from_file_location("qrs_wait_checks", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        with self.assertRaises(ValueError):
            module.wait_for_checks(
                lambda: [],
                ["x"],
                timeout_seconds=10**400,
                interval_seconds=1,
                sleep=lambda s: None,
                monotonic=lambda: 0.0,
            )
        grouped = module.select_checks(
            [123, {"name": "x", "status": "completed", "conclusion": []}], ["x"]
        )
        state, reasons = module.evaluate(grouped)
        assert state == "failed"
        fetch = module.fetch_check_runs("o/r", "abc", gh_binary="/nonexistent/gh-xyz")
        with self.assertRaises(RuntimeError):
            fetch()

    def test_toolchain_pin_production_logic_is_pinned(self) -> None:
        import importlib.util

        path = Path(__file__).resolve().parents[1] / "bin" / "check_toolchain_pins.py"
        spec = importlib.util.spec_from_file_location("qrs_toolchain_pins", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        assert module.MIN_TWINE == (7, 0, 0)
        assert module.pin_for("twine==6.0.0", "twine") == (6, 0, 0)
        assert module.pin_for("twine==6.0.0", "twine") < module.MIN_TWINE
        assert module.parse_version("7.0.0") == module.MIN_TWINE
        ceiling = module.build_backend_metadata_ceiling(
            {"build-system": {"requires": ["hatchling==1.27.0"]}}
        )
        assert ceiling == (2, 4)
        with self.assertRaises(module.Failure):
            module.parse_version("1" * 5000 + ".0.0")

    def test_bin_scripts_dispatch_when_run_as_scripts(self) -> None:
        import subprocess
        import sys

        root = Path(__file__).resolve().parents[1]
        scripts = [
            "bin/check_workflows.py",
            "bin/check_toolchain_pins.py",
            "bin/check_release_integrity.py",
            "bin/check_release_contract.py",
            "bin/wait_for_required_checks.py",
        ]
        for relative in scripts:
            proc = subprocess.run(
                [sys.executable, str(root / relative), "--help"],
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
                cwd=root,
            )
            assert proc.returncode == 0, (relative, proc.returncode, proc.stderr)
            assert proc.stdout.strip(), f"{relative} dispatched nothing (guard deleted?)"

    def test_entropy_interior_values_are_pinned(self) -> None:
        import math

        from quantum_reasoning_skill.reference.branch_controller import normalized_entropy

        conftest.assert_close(normalized_entropy([0.5, 0.5]), 1.0)
        expected = -(0.75 * math.log2(0.75) + 0.25 * math.log2(0.25))
        conftest.assert_close(normalized_entropy([0.75, 0.25]), expected)
        conftest.assert_close(normalized_entropy([0.5, 0.25, 0.25]), 1.5 / math.log2(3))

    def test_effective_independence_and_branch_score_exact_formulas(self) -> None:
        from quantum_reasoning_skill.reference.branch_controller import (
            BranchMetrics,
            branch_score,
            effective_independence,
        )

        metrics = BranchMetrics(
            evidence=1.0,
            verification=1.0,
            independence=0.8,
            information_gain=0.0,
            contradiction=0.0,
            unresolved_assumptions=0.0,
            normalized_cost=0.0,
            shared_assumption_ratio=0.25,
            semantic_similarity_to_leader=0.5,
        )
        conftest.assert_close(effective_independence(metrics), 0.8 * 0.5)
        # 0.15 base + .25 evidence + .25 verification + .15 * 0.4 effective
        conftest.assert_close(branch_score(metrics), 0.15 + 0.25 + 0.25 + 0.15 * 0.4)

    def test_cli_does_not_fall_back_to_cwd_skill(self) -> None:
        tmp_path = self._tmp_path()
        from quantum_reasoning_skill import cli as cli_module

        crafted = tmp_path / "SKILL.md"
        crafted.write_text(
            "---\nname: quantum-reasoning\ndescription: x\n---\n" + "line\n" * 25,
            encoding="utf-8",
        )
        self._chdir(tmp_path)
        candidates = [str(p) for p in cli_module._candidate_skill_paths()]
        assert str(crafted) not in candidates

    def test_reliability_bins_cap(self) -> None:
        from quantum_reasoning_skill.benchmark.reliability import (
            MAX_BINS,
            reliability_diagnostic,
        )

        with self.assertRaises(ValueError):
            reliability_diagnostic([(0.5, 1)], bins=MAX_BINS + 1)


if __name__ == "__main__":
    unittest.main()
