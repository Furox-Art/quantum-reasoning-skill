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

#: ``pip install ... -r <path>`` in a workflow step: the pin lives in a
#: hash-pinned requirements file rather than on the command line.
REQUIREMENTS_REF = re.compile(r"pip\s+install\b[^\n]*\s-r\s+(\S+)")

#: A bare ``name==version`` requirement line inside such a file.
REQUIREMENTS_PIN = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)==([0-9][^\s\\]*)\s*\\?$", re.M)

#: ``"name==version"`` in pyproject.toml's dev dependency group.
PYPROJECT_PIN = re.compile(r'"([A-Za-z0-9][A-Za-z0-9._-]*)==([^"]+)"')

#: ``name==version`` in the lock file, optionally with a trailing continuation.
LOCK_PIN = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)==(\S+)\s*\\?$")

#: The ruff-pre-commit hook revision comment, e.g. ``rev: <sha>  # v0.17.6``.
PRE_COMMIT_REV = re.compile(
    r"astral-sh/ruff-pre-commit\s*\n(?:\s*#[^\n]*\n)*\s*rev:\s*([0-9a-f]{40})\s*#\s*v(\d+\.\d+\.\d+)"
)

#: The commit ``astral-sh/ruff-pre-commit`` tags for each ruff version the lock
#: may pin. ``rev:`` pins a *commit*; the ``# vX.Y.Z`` beside it is a comment
#: anyone can leave untouched while the SHA is swapped, so a guard that compares
#: only the comment cannot see the swap. Bumping ruff therefore means recording
#: the new tag's commit here too.
RUFF_PRE_COMMIT_REVISIONS = {
    "0.17.6": "9026c9127e153371d7a78dfcb0c45ae2046a3d10",
}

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
        text = path.read_text(encoding="utf-8")
        for name, version in WORKFLOW_PIN.findall(text):
            found.setdefault(_normalise(name), set()).add(version)
        # A hash-pinned install names its version inside a requirements file, so
        # the guard has to read those files too or the pin becomes invisible.
        for reference in REQUIREMENTS_REF.findall(text):
            requirements = ROOT / reference
            if not requirements.is_file():
                continue
            for name, version in REQUIREMENTS_PIN.findall(requirements.read_text(encoding="utf-8")):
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


def pre_commit_ruff_revision_problems(text: str) -> list[str]:
    """Every reason the pinned ruff-pre-commit revision disagrees with the lock.

    Both halves of the ``rev:`` line are checked: the commit SHA and the version
    comment beside it. Checking the comment alone let a revision whose SHA was
    swapped for an arbitrary commit pass, because the comment was left untouched.
    """
    problems: list[str] = []
    match = PRE_COMMIT_REV.search(text)
    if match is None:
        problems.append(".pre-commit-config.yaml has no pinned ruff rev")
        return problems

    sha, commented = match.group(1), match.group(2)
    locked = lock_pins()["ruff"]
    if commented != locked:
        problems.append(
            "the ruff-pre-commit hook version must match the locked ruff version: "
            f"the rev comment says v{commented} but constraints.txt locks {locked}"
        )

    expected = RUFF_PRE_COMMIT_REVISIONS.get(locked)
    if expected is None:
        problems.append(
            f"no ruff-pre-commit commit is recorded for the locked ruff=={locked}; "
            "record the commit that tags it in RUFF_PRE_COMMIT_REVISIONS"
        )
    elif sha != expected:
        problems.append(
            f".pre-commit-config.yaml pins ruff-pre-commit at {sha}, but "
            f"ruff=={locked} is tagged by {expected}"
        )
    return problems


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
            f"workflows install locked tools at versions the lock does not pin: {offenders}",
        )

    def test_pre_commit_ruff_revision_matches_the_locked_ruff(self):
        problems = pre_commit_ruff_revision_problems(PRE_COMMIT.read_text(encoding="utf-8"))
        self.assertEqual(problems, [], problems)

    def test_a_swapped_sha_with_an_untouched_version_comment_is_rejected(self):
        """Negative control: the guard must fail when the pinned commit moves.

        The SHA and the comment are two independent fields of one line. A guard
        that reads only the comment reports this revision as correctly pinned, so
        this control fails whenever the SHA half of the check is dropped.
        """
        text = PRE_COMMIT.read_text(encoding="utf-8")
        recorded = RUFF_PRE_COMMIT_REVISIONS[lock_pins()["ruff"]]
        swapped = text.replace(recorded, "0" * 40)
        self.assertNotEqual(swapped, text, "the control must actually change the SHA")

        problems = pre_commit_ruff_revision_problems(swapped)
        self.assertTrue(problems, "a swapped ruff-pre-commit SHA must be reported")
        self.assertTrue(any("pins ruff-pre-commit at" in problem for problem in problems), problems)


if __name__ == "__main__":
    unittest.main()
