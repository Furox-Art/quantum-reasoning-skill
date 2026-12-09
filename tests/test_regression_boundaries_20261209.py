"""Regression tests for benchmark/controller boundary validation."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
