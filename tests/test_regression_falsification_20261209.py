"""Regression tests for falsification counting and bundle-root containment."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from quantum_reasoning_skill.benchmark.falsification.run_suite import (
    _softmax_scores,
    run_suite,
)
from quantum_reasoning_skill.benchmark.falsification.scenarios import (
    EvidenceStep,
    Scenario,
)
from quantum_reasoning_skill.benchmark.validate_submission import validate_bundle


def _metrics(**overrides: float) -> dict[str, float]:
    values = {
        "evidence": 0.1,
        "verification": 0.1,
        "independence": 0.5,
        "information_gain": 0.5,
        "contradiction": 0.0,
        "unresolved_assumptions": 0.5,
        "normalized_cost": 0.5,
    }
    values.update(overrides)
    return values


def _scenario(steps: list[EvidenceStep]) -> Scenario:
    return Scenario(
        id="synthetic-1",
        scenario_type="falsification",
        domain="test",
        prompt="pick",
        truth_branch="truth",
        answer="right",
        accepted_answers=["right"],
        decoy_branch="decoy",
        falsified_at_step=2,
        revival_step=None,
        revived_branch=None,
        steps=steps,
    )


class FalsificationCountingTests(unittest.TestCase):
    def test_single_policy_counts_wrong_leader_steps(self) -> None:
        steps = [
            EvidenceStep(
                1, {"decoy": _metrics(evidence=0.9, verification=0.9), "truth": _metrics()}
            ),
            EvidenceStep(
                2,
                {
                    "decoy": _metrics(evidence=0.9, verification=0.9, contradiction=0.9),
                    "truth": _metrics(),
                },
            ),
            EvidenceStep(
                3,
                {
                    "decoy": _metrics(evidence=0.9, verification=0.9, contradiction=0.9),
                    "truth": _metrics(),
                },
            ),
        ]
        result = run_suite([_scenario(steps)], policies=("single",))[0]
        self.assertEqual(result.wrong_leader_steps, 3)

    def test_empty_steps_raise_value_error(self) -> None:
        with self.assertRaisesRegex(ValueError, "no steps"):
            run_suite([_scenario([])], policies=("single",))
        with self.assertRaisesRegex(ValueError, "no steps"):
            run_suite([_scenario([])], policies=("multi",))

    def test_missing_contradiction_metric_is_value_error(self) -> None:
        steps = [EvidenceStep(1, {"decoy": {"evidence": 0.5}, "truth": _metrics()})]
        with self.assertRaisesRegex(ValueError, "contradiction"):
            run_suite([_scenario(steps)], policies=("multi",))

    def test_softmax_rejects_bad_temperature(self) -> None:
        for bad in (0.0, -1.0, float("nan"), float("inf")):
            with self.subTest(temperature=bad), self.assertRaises(ValueError):
                _softmax_scores({"a": 1.0}, temperature=bad)


class BundleRootSymlinkTests(unittest.TestCase):
    def test_symlinked_bundle_root_is_resolved_not_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "real"
            target.mkdir()
            link = Path(tmp) / "link"
            try:
                os.symlink(target, link, target_is_directory=True)
            except (OSError, NotImplementedError) as exc:
                self.skipTest(f"cannot create symlink here: {exc}")
            with self.assertRaises(ValueError) as caught:
                validate_bundle(link)
            self.assertIn("missing files", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
