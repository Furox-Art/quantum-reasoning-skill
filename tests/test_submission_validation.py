from __future__ import annotations
import importlib
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Resolved through the package so these tests exercise the same import path the
# tooling uses, and so nothing is registered in sys.modules under a bare name
# that could shadow (or be shadowed by) the repository's own modules.
evaluate = importlib.import_module("quantum_reasoning_skill.benchmark.evaluate")
validator = importlib.import_module("quantum_reasoning_skill.benchmark.validate_submission")


class SubmissionValidationTests(unittest.TestCase):
    def make_bundle(self, root: Path, name: str = "provider-model-2026-09-07") -> Path:
        bundle = root / name
        bundle.mkdir()
        cases = [{"id": "c1", "domain": "math", "prompt": "1+1?", "accepted_answers": ["2"]}]
        baseline = [
            {"case_id": "c1", "answer": "2", "tokens": 10, "tool_calls": 0, "latency_ms": 100}
        ]
        skill = [{"case_id": "c1", "answer": "2", "tokens": 12, "tool_calls": 0, "latency_ms": 110}]
        (bundle / "cases.jsonl").write_text(json.dumps(cases[0]) + "\n", encoding="utf-8")
        (bundle / "baseline.jsonl").write_text(json.dumps(baseline[0]) + "\n", encoding="utf-8")
        (bundle / "skill.jsonl").write_text(json.dumps(skill[0]) + "\n", encoding="utf-8")
        meta = {
            "provider": "example",
            "model": "model",
            "run_date": "2026-09-07",
            "skill_version": "0.3.0",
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
        (bundle / "metadata.json").write_text(json.dumps(meta), encoding="utf-8")
        payload = {
            "skill": evaluate.summarize(cases, skill),
            "baseline": evaluate.summarize(cases, baseline),
        }
        payload["comparison"] = evaluate.compare(payload["baseline"], payload["skill"])
        (bundle / "comparison.json").write_text(
            json.dumps(payload, sort_keys=True), encoding="utf-8"
        )
        (bundle / "README.md").write_text("Reproducible test bundle.\n", encoding="utf-8")
        return bundle

    def test_valid_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            validator.validate_bundle(self.make_bundle(Path(tmp)))

    def test_missing_artifact_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = self.make_bundle(Path(tmp))
            (bundle / "README.md").unlink()
            with self.assertRaises(ValueError):
                validator.validate_bundle(bundle)

    def test_tampered_comparison_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = self.make_bundle(Path(tmp))
            payload = json.loads((bundle / "comparison.json").read_text())
            payload["comparison"]["accuracy_delta"] = 99
            (bundle / "comparison.json").write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaises(ValueError):
                validator.validate_bundle(bundle)

    def test_unrecorded_failures_flag_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = self.make_bundle(Path(tmp))
            meta = json.loads((bundle / "metadata.json").read_text())
            meta["failures_recorded"] = False
            (bundle / "metadata.json").write_text(json.dumps(meta), encoding="utf-8")
            with self.assertRaises(ValueError):
                validator.validate_bundle(bundle)

    def test_bundles_are_reported_in_raw_name_order(self):
        # Sorting Path objects is case-insensitive on Windows and by code point
        # on POSIX, so a mixed-case tree printed its report in a different
        # order on each host (and named a different first failure).
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("Zulu", "alpha"):
                self.make_bundle(root, name)
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = validator.main(["--root", str(root)])
        names = [
            Path(line.removeprefix("validated ")).name for line in buffer.getvalue().splitlines()
        ]
        self.assertEqual(code, 0)
        self.assertEqual(names, ["Zulu", "alpha"])


if __name__ == "__main__":
    unittest.main()
