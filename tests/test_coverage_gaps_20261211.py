"""Exercise the defensive branches added by the 2026-12-09/10 hardening passes."""

from __future__ import annotations

import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from quantum_reasoning_skill import cli
from quantum_reasoning_skill.benchmark import evaluate, reliability, validate_submission
from quantum_reasoning_skill.benchmark.falsification import run_suite
from quantum_reasoning_skill.reference.branch_controller import BranchMetrics, Thresholds

HUGE = 10**400
CASE_LINE = '{"id": "c1", "domain": "m", "prompt": "?", "accepted_answers": ["2"]}\n'
RESULT_LINE = '{"case_id": "c1", "answer": "2", "tokens": 1, "tool_calls": 0, "latency_ms": 1}\n'


def _metrics(**overrides: object) -> dict[str, object]:
    values: dict[str, object] = {
        "evidence": 0.5,
        "verification": 0.5,
        "independence": 0.5,
        "information_gain": 0.5,
        "contradiction": 0.0,
        "unresolved_assumptions": 0.0,
        "normalized_cost": 0.0,
    }
    values.update(overrides)
    return values


class _TempDirTestCase(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.tmp = Path(directory.name).resolve()

    def symlink_dir(self, link: Path, target: Path) -> None:
        try:
            os.symlink(target, link, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symlink creation not permitted on this host")

    def chdir(self, path: Path) -> None:
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(path)

    def quietly(self, func, *args, **kwargs):
        with (
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()) as err,
        ):
            result = func(*args, **kwargs)
        return result, err.getvalue()


class EvaluateGapTests(_TempDirTestCase):
    def test_deeply_nested_row_is_a_value_error(self) -> None:
        rows = self.tmp / "deep.jsonl"
        rows.write_text("[[]]\n", encoding="utf-8")
        with (
            mock.patch.object(evaluate.json, "loads", side_effect=RecursionError),
            self.assertRaisesRegex(ValueError, "nested too deeply"),
        ):
            evaluate.read_jsonl(rows)

    def test_boolean_case_id_is_rejected(self) -> None:
        result = {"case_id": True, "answer": "2", "tokens": 1, "tool_calls": 0, "latency_ms": 1}
        with self.assertRaisesRegex(ValueError, "case_id must be a string or integer"):
            evaluate.validate_result(result)

    def test_percent_change_with_missing_operands_is_none(self) -> None:
        self.assertIsNone(evaluate.percent_change(None, None))

    def _write(self, name: str, text: str) -> Path:
        path = self.tmp / name
        path.write_text(text, encoding="utf-8")
        return path

    def _main(self, *extra: str) -> tuple[int, str]:
        cases = self._write("cases.jsonl", CASE_LINE)
        return self.quietly(
            evaluate.main,
            ["--cases", str(cases), "--cases-dir", str(self.tmp), *extra],
        )

    def test_main_reports_a_malformed_input_as_a_user_error(self) -> None:
        skill = self._write("skill.jsonl", "{bad\n")
        code, err = self._main("--skill", str(skill))
        self.assertEqual(code, evaluate.EXIT_USER_ERROR)
        self.assertIn("error:", err)

    def test_main_reports_a_summary_failure_as_a_user_error(self) -> None:
        skill = self._write("skill.jsonl", RESULT_LINE.replace('"c1"', '"unknown"'))
        code, err = self._main("--skill", str(skill))
        self.assertEqual(code, evaluate.EXIT_USER_ERROR)
        self.assertIn("error:", err)

    def test_main_reports_an_unwritable_output(self) -> None:
        skill = self._write("skill.jsonl", RESULT_LINE)
        self._write("blocker", "not a directory")
        output = self.tmp / "blocker" / "summary.json"
        code, err = self._main("--skill", str(skill), "--output", str(output))
        self.assertEqual(code, evaluate.EXIT_USER_ERROR)
        self.assertIn("cannot write --output", err)


class RunSuiteGapTests(_TempDirTestCase):
    def test_softmax_rejects_an_integer_too_large_for_float(self) -> None:
        with self.assertRaises(ValueError):
            run_suite._softmax_scores({"a": HUGE})

    def test_invalid_snapshot_metrics_name_the_branch(self) -> None:
        with self.assertRaisesRegex(ValueError, "invalid metrics for branch 'H_A'"):
            run_suite._metrics_from_snapshot({"H_A": {"unknown_metric": 0.5}})

    def test_brier_rejects_non_numeric_and_non_finite_probabilities(self) -> None:
        with self.assertRaises(TypeError):
            run_suite._brier_from_rows([{"truth": "H_A", "probabilities": {"H_A": "0.5"}}])
        for bad in (HUGE, float("nan")):
            with self.assertRaises(ValueError):
                run_suite._brier_from_rows([{"truth": "H_A", "probabilities": {"H_A": bad}}])

    def test_reliability_rows_reject_an_overflowing_probability(self) -> None:
        result = SimpleNamespace(
            probability_rows=[{"truth": "H_A", "probabilities": {"H_A": HUGE}}]
        )
        with self.assertRaisesRegex(ValueError, "truth probability"):
            run_suite.reliability_rows([result])

    def test_link_outside_cwd_is_refused(self) -> None:
        real = self.tmp / "real"
        real.mkdir()
        link = self.tmp / "link"
        self.symlink_dir(link, real)
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            run_suite._reject_link_components(link / "out.json")

    def test_link_below_cwd_is_refused_while_real_and_missing_parts_pass(self) -> None:
        self.chdir(self.tmp)
        (self.tmp / "real").mkdir()
        self.symlink_dir(self.tmp / "link", self.tmp / "real")
        run_suite._reject_link_components(Path("not-yet") / "out.json")
        run_suite._reject_link_components(Path("real") / "out.json")
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            run_suite._reject_link_components(Path("link") / "out.json")

    def _run_main(self, output_dir: Path) -> tuple[int, str]:
        argv = [
            "run_suite",
            "--quiet",
            "--output-dir",
            str(output_dir),
            "--cases-output",
            str(self.tmp / "scenarios.jsonl"),
        ]
        with mock.patch.object(sys, "argv", argv):
            return self.quietly(run_suite.main)

    def test_main_refuses_an_output_dir_through_a_link(self) -> None:
        (self.tmp / "real").mkdir()
        self.symlink_dir(self.tmp / "link", self.tmp / "real")
        code, err = self._run_main(self.tmp / "link" / "results")
        self.assertEqual(code, 2)
        self.assertIn("symbolic link", err)

    def test_main_reports_an_unwritable_artifact(self) -> None:
        output_dir = self.tmp / "results"
        (output_dir / "results.json").mkdir(parents=True)
        code, err = self._run_main(output_dir)
        self.assertEqual(code, 2)
        self.assertIn("cannot write benchmark artifacts", err)


class ReliabilityGapTests(unittest.TestCase):
    def test_main_reports_a_diagnostic_failure_as_a_user_error(self) -> None:
        with (
            mock.patch.object(
                reliability, "run_synthetic_diagnostic", side_effect=ValueError("boom")
            ),
            contextlib.redirect_stderr(io.StringIO()) as err,
        ):
            code = reliability.main([])
        self.assertEqual(code, reliability.EXIT_USER_ERROR)
        self.assertIn("error: boom", err.getvalue())


class ValidateSubmissionGapTests(_TempDirTestCase):
    def test_deeply_nested_json_is_a_value_error(self) -> None:
        path = self.tmp / "deep.json"
        path.write_text("[[]]", encoding="utf-8")
        with (
            mock.patch.object(validate_submission.json, "loads", side_effect=RecursionError),
            self.assertRaisesRegex(ValueError, "nested too deeply"),
        ):
            validate_submission.load_json(path)

    def test_strict_equal_keeps_booleans_distinct_from_integers(self) -> None:
        self.assertTrue(validate_submission._strict_equal(True, True))
        self.assertFalse(validate_submission._strict_equal(True, 1))

    def test_main_rejects_an_invalid_bundle(self) -> None:
        (self.tmp / "bundle").mkdir()
        with (
            contextlib.redirect_stdout(io.StringIO()),
            self.assertRaisesRegex(SystemExit, "invalid bundle"),
        ):
            validate_submission.main(["--root", str(self.tmp)])


class CliGapTests(_TempDirTestCase):
    def test_oversized_skill_file_is_refused(self) -> None:
        skill = self.tmp / "SKILL.md"
        skill.write_bytes(b"x" * 1_000_001)
        code, err = self.quietly(cli.main, ["--skill-file", str(skill)])
        self.assertEqual(code, 1)
        self.assertIn("exceeds the 1000000 byte limit", err)

    def test_candidate_paths_are_deduplicated(self) -> None:
        same = self.tmp

        class _SamePath:
            def __init__(self, *_args: object) -> None:
                self.parent = same
                self.parents = [same, same]

            def resolve(self) -> _SamePath:
                return self

        with mock.patch.object(cli, "Path", _SamePath):
            self.assertEqual(cli._candidate_skill_paths(), [same / "SKILL.md"])


class BranchControllerGapTests(unittest.TestCase):
    def test_metric_too_large_for_float_is_out_of_range(self) -> None:
        with self.assertRaises(ValueError):
            BranchMetrics(**_metrics(evidence=HUGE)).validate()

    def test_thresholds_reject_non_numbers_and_overflowing_integers(self) -> None:
        with self.assertRaises(TypeError):
            Thresholds(collapse_score="0.5")
        with self.assertRaisesRegex(ValueError, "must be finite"):
            Thresholds(collapse_score=HUGE)


if __name__ == "__main__":
    unittest.main()
