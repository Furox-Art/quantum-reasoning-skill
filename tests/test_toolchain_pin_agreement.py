"""The three toolchain pin sources must never drift apart.

``constraints.txt`` describes itself as the "locked dependency set for the
build, test, lint and release toolchain", and ``bin/check_toolchain_pins.py``
states the contract as "constraints.txt and pyproject.toml must agree with the
workflows". Before this module existed, only ``twine`` was actually enforced:
the lint, type and coverage jobs installed ``ruff``, ``mypy``, ``coverage`` and
``pyyaml`` at versions that contradicted the lock, and nothing noticed. A future
bump of ``pyproject.toml`` and ``constraints.txt`` would therefore have changed
nothing about what CI actually runs.

These tests parse all three sources and require exact agreement for every tool
the workflows install by version. They are offline and deterministic.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
PYPROJECT = ROOT / "pyproject.toml"
CONSTRAINTS = ROOT / "constraints.txt"
PRE_COMMIT = ROOT / ".pre-commit-config.yaml"

#: ``pip install ... "name==version" ...`` inside a workflow step.
WORKFLOW_PIN = re.compile(r'"([A-Za-z0-9][A-Za-z0-9._-]*)==([0-9][^"\s]*)"')

#: ``"name==version"`` in pyproject.toml's dev dependency group.
PYPROJECT_PIN = re.compile(r'"([A-Za-z0-9][A-Za-z0-9._-]*)==([^"]+)"')

#: ``name==version`` in the lock file, optionally with a trailing continuation.
LOCK_PIN = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)==(\S+)\s*\\?$")

#: The ruff-pre-commit hook revision comment, e.g. ``rev: <sha>  # v0.17.6``.
PRE_COMMIT_REV = re.compile(
    r"astral-sh/ruff-pre-commit\s*\n(?:\s*#[^\n]*\n)*\s*rev:\s*([0-9a-f]{40})\s*#\s*v(\d+\.\d+\.\d+)"
)

#: Tools the workflows install by version, which must therefore be locked.
#: ``hatchling`` is a build backend resolved by the build frontend, and
#: ``pip-audit`` is never installed by a workflow, so neither is listed here.
ENFORCED = ("ruff", "mypy", "coverage", "pyyaml", "twine", "build")


def _normalise(name: str) -> str:
    return name.lower().replace("_", "-")


def workflow_pins() -> dict[str, set[str]]:
    """``{tool: {versions}}`` for every version-pinned pip install in CI."""
    found: dict[str, set[str]] = {}
    for path in sorted(WORKFLOWS.glob("*.yml")):
        for name, version in WORKFLOW_PIN.findall(path.read_text(encoding="utf-8")):
            found.setdefault(_normalise(name), set()).add(version)
    return found


def pyproject_pins() -> dict[str, str]:
    text = PYPROJECT.read_text(encoding="utf-8")
    return {_normalise(name): version for name, version in PYPROJECT_PIN.findall(text)}


def lock_pins() -> dict[str, str]:
    pins: dict[str, str] = {}
    for raw in CONSTRAINTS.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = LOCK_PIN.match(line)
        if match:
            pins[_normalise(match.group(1))] = match.group(2)
    return pins


class ToolchainPinAgreementTests(unittest.TestCase):
    def test_every_enforced_tool_is_pinned_in_all_three_sources(self):
        workflows = workflow_pins()
        pyproject = pyproject_pins()
        lock = lock_pins()
        for tool in ENFORCED:
            with self.subTest(tool=tool):
                self.assertIn(tool, workflows, f"no workflow pins {tool} by version")
                self.assertIn(tool, pyproject, f"pyproject.toml does not pin {tool}")
                self.assertIn(tool, lock, f"constraints.txt does not pin {tool}")

    def test_workflow_pins_match_the_lock(self):
        workflows = workflow_pins()
        pyproject = pyproject_pins()
        lock = lock_pins()
        for tool, versions in sorted(workflows.items()):
            if tool not in ENFORCED:
                continue
            with self.subTest(tool=tool):
                self.assertEqual(
                    versions,
                    {lock[tool]},
                    f"workflows pin {tool} at {sorted(versions)} but constraints.txt "
                    f"locks {lock[tool]}",
                )
                self.assertEqual(
                    pyproject[tool],
                    lock[tool],
                    f"pyproject.toml pins {tool}=={pyproject[tool]} but "
                    f"constraints.txt locks {lock[tool]}",
                )

    def test_no_workflow_installs_an_enforced_tool_at_an_unlocked_version(self):
        """Every workflow pin for a locked tool must be the locked version.

        ``pre-commit`` is deliberately out of scope here: it is pinned in
        ``.github/workflows/pre-commit.yml`` but has never been part of
        ``constraints.txt``, and adding it would mean regenerating the
        hash-verified lock and its transitive closure. That gap is reported
        rather than silently absorbed, so it stays visible.
        """
        workflows = workflow_pins()
        lock = lock_pins()
        offenders = {
            tool: sorted(versions)
            for tool, versions in workflows.items()
            if tool in ENFORCED and tool in lock and versions != {lock[tool]}
        }
        self.assertEqual(
            offenders,
            {},
            "workflows install locked tools at versions the lock does not pin: "
            f"{offenders}",
        )

    def test_pre_commit_ruff_revision_matches_the_locked_ruff(self):
        text = PRE_COMMIT.read_text(encoding="utf-8")
        match = PRE_COMMIT_REV.search(text)
        self.assertIsNotNone(match, ".pre-commit-config.yaml has no pinned ruff rev")
        self.assertEqual(
            match.group(2),
            lock_pins()["ruff"],
            "the ruff-pre-commit hook version must match the locked ruff version",
        )


if __name__ == "__main__":
    unittest.main()
