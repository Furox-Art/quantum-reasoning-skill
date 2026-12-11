"""Regression tests for release-gate and CLI boundary hardening."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


checker = _load("check_workflows_gates", "bin/check_workflows.py")
toolchain = _load("check_toolchain_pins_gates", "bin/check_toolchain_pins.py")
integrity = _load("check_release_integrity_gates", "bin/check_release_integrity.py")
contract = _load("check_release_contract_gates", "bin/check_release_contract.py")
waiter = _load("wait_for_required_checks_gates", "bin/wait_for_required_checks.py")
engine = _load("determinism_matrix_gates", "scripts/determinism_matrix.py")


class ToolchainGlobTests(unittest.TestCase):
    def test_yaml_extension_workflows_are_scanned(self) -> None:
        original = toolchain.WORKFLOW_DIR
        try:
            with tempfile.TemporaryDirectory() as tmp:
                toolchain.WORKFLOW_DIR = Path(tmp)
                (Path(tmp) / "ci.yaml").write_text("run: twine check dist/*\n", encoding="utf-8")
                found = toolchain.workflows_running_twine_check()
                self.assertEqual([p.name for p in found], ["ci.yaml"])
        finally:
            toolchain.WORKFLOW_DIR = original


class StrictLoadTests(unittest.TestCase):
    def test_syntax_error_is_not_labelled_a_duplicate_key(self) -> None:
        with self.assertRaises(ValueError) as caught:
            checker.strict_load("a: [1,\n", source="fixture")
        self.assertNotIsInstance(caught.exception, checker.DuplicateKeyError)

    def test_duplicate_key_still_raises_duplicate_error(self) -> None:
        with self.assertRaises(checker.DuplicateKeyError):
            checker.strict_load("a: 1\na: 2\n", source="fixture")


class BashShellGateTests(unittest.TestCase):
    def test_non_bash_shell_steps_are_not_bash_checked(self) -> None:
        if checker.usable_bash() is None:
            self.skipTest("no usable bash on this host")
        problems = checker._check_bash_syntax("w.yml", "job", "step", "if then fi", "pwsh")
        self.assertEqual(problems, [])

    def test_bash_shell_steps_are_checked(self) -> None:
        if checker.usable_bash() is None:
            self.skipTest("no usable bash on this host")
        problems = checker._check_bash_syntax("w.yml", "job", "step", "if then fi", "bash")
        self.assertTrue(problems)


class IntegrityStepBodyTests(unittest.TestCase):
    def test_long_resolution_step_is_not_truncated(self) -> None:
        original = integrity.ROOT
        try:
            with tempfile.TemporaryDirectory() as tmp:
                workflow_dir = Path(tmp) / ".github" / "workflows"
                workflow_dir.mkdir(parents=True)
                padding = "        # padding comment line\n" * 120
                text = (
                    "on:\n  workflow_dispatch:\n    inputs:\n"
                    "      use_token_fallback:\n        default: false\n"
                    "permissions:\n  id-token: write\n"
                    "steps:\n"
                    "  - if: steps.mode.outputs.requested == 'trusted'\n"
                    "  - name: Resolve the requested publish mode\n"
                    "    run: |\n"
                    f"{padding}"
                    '        echo "$REQUESTED_TOKEN $ACTIONS_ID_TOKEN_REQUEST_URL"\n'
                )
                (workflow_dir / "pypi-release.yml").write_text(text, encoding="utf-8")
                integrity.ROOT = Path(tmp)
                self.assertEqual(integrity.check_pypi_oidc_is_default(), [])
        finally:
            integrity.ROOT = original


class ContractLockstepTests(unittest.TestCase):
    def test_missing_version_surfaces_are_reported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "VERSION").write_text("1.2.3\n", encoding="utf-8")
            (root / "pyproject.toml").write_text('[project]\nname = "x"\n', encoding="utf-8")
            (root / "package.json").write_text('{"name": "x"}\n', encoding="utf-8")
            (root / "CHANGELOG.md").write_text("## [1.2.3]\n", encoding="utf-8")
            problems = contract.check_version_lockstep(root)
            joined = "\n".join(problems)
            self.assertIn("pyproject", joined)
            self.assertIn("package.json", joined)
            self.assertIn("CITATION", joined)


class WaitForChecksTests(unittest.TestCase):
    def test_rejects_bad_interval_and_timeout(self) -> None:
        fetch = lambda: []  # noqa: E731
        with self.assertRaises(ValueError):
            waiter.wait_for_checks(fetch, ["c"], interval_seconds=0)
        with self.assertRaises(ValueError):
            waiter.wait_for_checks(fetch, ["c"], timeout_seconds=float("inf"))

    def test_sleep_is_capped_at_the_deadline(self) -> None:
        clock = {"now": 0.0, "slept": []}

        def monotonic() -> float:
            return clock["now"]

        def sleep(seconds: float) -> None:
            clock["slept"].append(seconds)
            clock["now"] += seconds

        def fetch() -> list[dict]:
            return [{"name": "c", "status": "in_progress", "conclusion": None}]

        state, _reasons, _runs = waiter.wait_for_checks(
            fetch,
            ["c"],
            timeout_seconds=10.0,
            interval_seconds=15.0,
            sleep=sleep,
            monotonic=monotonic,
        )
        self.assertEqual(state, "failed")
        self.assertEqual(clock["slept"], [10.0])

    def test_fetch_timeout_becomes_runtime_error(self) -> None:
        original = waiter.subprocess.run

        def boom(*args, **kwargs):
            raise subprocess.TimeoutExpired(cmd="gh", timeout=1)

        try:
            waiter.subprocess.run = boom  # type: ignore[assignment]
            fetch = waiter.fetch_check_runs("o/r", "ref")
            with self.assertRaises(RuntimeError):
                fetch()
        finally:
            waiter.subprocess.run = original  # type: ignore[assignment]

    def test_negative_interval_is_a_usage_error(self) -> None:
        with self.assertRaises(SystemExit) as caught:
            waiter.main(
                [
                    "--repo",
                    "o/r",
                    "--ref",
                    "ref",
                    "--context",
                    "c",
                    "--interval",
                    "-1",
                ]
            )
        self.assertEqual(caught.exception.code, 2)


class DeterminismGateTests(unittest.TestCase):
    def test_parser_rejects_zero_repeats_and_nonpositive_timeout(self) -> None:
        parser = engine.build_parser()
        base = ["run", "--workload", "w", "--out", "o"]
        for extra in (["--repeats", "0"], ["--timeout", "0"], ["--timeout", "-5"]):
            with self.subTest(extra=extra), self.assertRaises(SystemExit):
                parser.parse_args([*base, *extra])

    def test_manifest_errors_tolerates_malformed_runs(self) -> None:
        manifest = {
            "audit": "determinism-matrix",
            "schema_version": engine.SCHEMA_VERSION,
            "runs": [{"exit_code": 0}],
        }
        errors = engine.manifest_errors(manifest, "baseline")
        self.assertTrue(errors)

    def test_compare_malformed_manifest_is_usage_error_not_keyerror(self) -> None:
        bad = {
            "audit": "determinism-matrix",
            "schema_version": engine.SCHEMA_VERSION,
            "runs": [{"exit_code": 0}],
        }
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("a.json", "b.json"):
                (Path(tmp) / name).write_text(json.dumps(bad), encoding="utf-8")
            args = engine.build_parser().parse_args(
                ["compare", str(Path(tmp) / "a.json"), str(Path(tmp) / "b.json")]
            )
            self.assertEqual(engine.command_compare(args), engine.EXIT_USAGE)

    def test_compare_invalid_json_is_usage_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "a.json").write_text("{nope", encoding="utf-8")
            (Path(tmp) / "b.json").write_text("{}", encoding="utf-8")
            args = engine.build_parser().parse_args(
                ["compare", str(Path(tmp) / "a.json"), str(Path(tmp) / "b.json")]
            )
            self.assertEqual(engine.command_compare(args), engine.EXIT_USAGE)


if __name__ == "__main__":
    unittest.main()
