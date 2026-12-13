"""Reference branch-control logic for the Quantum Reasoning Skill.

This module is intentionally provider-agnostic. It does not generate hidden reasoning
or call an LLM. It only manages branch telemetry and makes deterministic decisions
from explicit, externally supplied measurements.

The thresholds below are reference defaults, not scientifically validated constants.
They are meant to be calibrated with benchmark evidence.
"""

from __future__ import annotations

import numbers
from dataclasses import dataclass, fields, replace
from enum import StrEnum
from functools import lru_cache
from math import isfinite, log2
from typing import Iterable, Sequence


class BranchState(StrEnum):
    ACTIVE = "active"
    DORMANT = "dormant"
    REJECTED = "rejected"


@dataclass(frozen=True)
class BranchMetrics:
    evidence: float
    verification: float
    independence: float
    information_gain: float
    contradiction: float
    unresolved_assumptions: float
    normalized_cost: float
    shared_assumption_ratio: float = 0.0
    semantic_similarity_to_leader: float = 0.0

    def validate(self) -> None:
        for name, value in self.__dict__.items():
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise TypeError(f"{name} must be a finite number in [0, 1], got {value!r}")
            try:
                finite = isfinite(value)
            except OverflowError:
                finite = False
            if not finite or not 0.0 <= value <= 1.0:
                raise ValueError(f"{name} must be in [0, 1], got {value!r}")


@dataclass(frozen=True)
class Branch:
    branch_id: str
    metrics: BranchMetrics
    state: BranchState = BranchState.ACTIVE
    previous_metrics: BranchMetrics | None = None


@dataclass(frozen=True)
class Thresholds:
    collapse_score: float = 0.78
    collapse_verification: float = 0.75
    collapse_max_contradiction: float = 0.15
    collapse_margin: float = 0.12
    unresolved_near_leader_margin: float = 0.10
    reject_contradiction: float = 0.85
    dormant_score: float = 0.35
    revive_evidence_delta: float = 0.15
    revive_verification_delta: float = 0.25
    revive_contradiction_drop: float = 0.20

    def __post_init__(self) -> None:
        for thresh_field in fields(self):
            value = getattr(self, thresh_field.name)
            if isinstance(value, bool) or not isinstance(value, numbers.Real):
                raise TypeError(f"threshold {thresh_field.name} must be a finite number")
            try:
                finite = isfinite(value)
            except OverflowError:
                finite = False
            if not finite:
                raise ValueError(f"threshold {thresh_field.name} must be finite")


DEFAULT_THRESHOLDS = Thresholds()

#: A runner-up at or above this information gain is still worth resolving: it may
#: carry the decisive evidence that the current measurements do not yet show.
HIGH_INFORMATION_GAIN = 0.60


WEIGHTS = {
    "evidence": 0.25,
    "verification": 0.25,
    "independence": 0.15,
    "information_gain": 0.10,
    "contradiction": -0.15,
    "unresolved_assumptions": -0.05,
    "normalized_cost": -0.05,
}


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def _is_finite_number(value: object) -> bool:
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        return False
    try:
        return bool(isfinite(value))
    except (OverflowError, TypeError):
        return False


def _effective_independence_unchecked(metrics: BranchMetrics) -> float:
    correlation = max(
        metrics.shared_assumption_ratio,
        metrics.semantic_similarity_to_leader,
    )
    return _clamp01(metrics.independence * (1.0 - correlation))


def effective_independence(metrics: BranchMetrics) -> float:
    """Penalize correlated branches and near-duplicates.

    The effective independence is the declared independence reduced by the strongest
    observed correlation signal: shared assumptions or semantic similarity.
    """
    metrics.validate()
    return _effective_independence_unchecked(metrics)


@lru_cache(maxsize=4096)
def _branch_score_cached(metrics: BranchMetrics) -> float:
    metrics.validate()
    values = {
        "evidence": metrics.evidence,
        "verification": metrics.verification,
        "independence": _effective_independence_unchecked(metrics),
        "information_gain": metrics.information_gain,
        "contradiction": metrics.contradiction,
        "unresolved_assumptions": metrics.unresolved_assumptions,
        "normalized_cost": metrics.normalized_cost,
    }
    raw = 0.15 + sum(WEIGHTS[name] * value for name, value in values.items())
    return _clamp01(raw)


def branch_score(metrics: BranchMetrics) -> float:
    """Return a deterministic support score in [0, 1].

    Identical metric snapshots — the common case within a suite step,
    where ranking, scoring and classification all look at the same
    branch — are computed once; invalid metrics still raise on every
    call because validation precedes the cache store inside the helper.
    """
    return _branch_score_cached(metrics)


def rank_branches(branches: Iterable[Branch]) -> list[Branch]:
    # Deterministic tie-break by branch id so equal scores never depend
    # on insertion order.
    return sorted(
        (branch for branch in branches if branch.state != BranchState.REJECTED),
        key=lambda branch: (-branch_score(branch.metrics), branch.branch_id),
    )


def classify_branch(
    branch: Branch,
    thresholds: Thresholds = DEFAULT_THRESHOLDS,
) -> Branch:
    """Move an active branch to dormant/rejected when evidence warrants it.

    Rejection is terminal for this function: a rejected branch stays rejected
    until a caller explicitly reopens it (for example after the premise behind
    its contradiction is retracted). Otherwise a later metric snapshot could
    silently resurrect a branch that was already ruled out.
    """
    if branch.state == BranchState.REJECTED:
        return branch
    score = branch_score(branch.metrics)
    if branch.metrics.contradiction >= thresholds.reject_contradiction:
        return replace(branch, state=BranchState.REJECTED)
    if score < thresholds.dormant_score:
        return replace(branch, state=BranchState.DORMANT)
    return replace(branch, state=BranchState.ACTIVE)


def should_revive(
    branch: Branch,
    thresholds: Thresholds = DEFAULT_THRESHOLDS,
) -> bool:
    """Return True when new evidence materially improves a dormant branch."""
    if branch.state != BranchState.DORMANT or branch.previous_metrics is None:
        return False
    current = branch.metrics
    previous = branch.previous_metrics
    current.validate()
    previous.validate()
    return any(
        (
            current.evidence - previous.evidence >= thresholds.revive_evidence_delta,
            current.verification - previous.verification >= thresholds.revive_verification_delta,
            previous.contradiction - current.contradiction >= thresholds.revive_contradiction_drop,
        )
    )


def update_branch_state(
    branch: Branch,
    thresholds: Thresholds = DEFAULT_THRESHOLDS,
) -> Branch:
    classified = classify_branch(branch, thresholds)
    if classified.state is BranchState.REJECTED:
        return classified
    if should_revive(branch, thresholds):
        return replace(branch, state=BranchState.ACTIVE)
    return classified


def normalized_entropy(probabilities: Sequence[float]) -> float:
    """Normalized Shannon entropy in [0, 1]."""
    if not probabilities:
        return 0.0
    if any(not _is_finite_number(value) or value < 0 for value in probabilities):
        raise ValueError("probabilities must be finite and non-negative")
    total = sum(probabilities)
    if not _is_finite_number(total):
        raise ValueError("probability total must be finite")
    if total <= 0:
        return 0.0
    normalized = [value / total for value in probabilities if value > 0]
    if len(normalized) <= 1:
        return 0.0
    entropy = -sum(value * log2(value) for value in normalized)
    return _clamp01(entropy / log2(len(normalized)))


def uncertainty_from_branches(branches: Sequence[Branch]) -> float:
    """Estimate uncertainty from the score distribution of surviving branches."""
    surviving = [
        branch_score(branch.metrics) for branch in branches if branch.state != BranchState.REJECTED
    ]
    return normalized_entropy(surviving)


def recommended_width(uncertainty: float) -> tuple[int, int]:
    """Return a reference branch-count range for the next search step."""
    if not _is_finite_number(uncertainty) or not 0.0 <= uncertainty <= 1.0:
        raise ValueError("uncertainty must be in [0, 1]")
    if uncertainty < 0.25:
        return (2, 3)
    if uncertainty < 0.55:
        return (4, 6)
    return (6, 10)


def collapse_decision(
    branches: Sequence[Branch],
    thresholds: Thresholds = DEFAULT_THRESHOLDS,
    *,
    ranked: Sequence[Branch] | None = None,
    scores: dict[str, float] | None = None,
) -> tuple[bool, str, Branch | None]:
    """Determine whether the search can collapse to a single branch.

    Returns ``(can_collapse, reason, leader)``. Collapse is blocked when a strong,
    unresolved alternative remains close enough to the leader to matter.

    Two guards protect a near-tied runner-up and they are evaluated in order of
    specificity. The high-information guard comes first because the band it
    covers (``margin <= unresolved_near_leader_margin``) lies *inside* the
    generic band (``margin < collapse_margin``) for the reference thresholds.
    Checking the generic margin first made the high-information guard
    unreachable: every margin that could satisfy it had already returned. The
    more specific reason is the one an operator needs, so it is reported.
    """
    if ranked is None:
        ranked = rank_branches(branches)
    if not ranked:
        return (False, "no surviving branch", None)

    leader = ranked[0]
    leader_score = (
        scores[leader.branch_id]
        if scores is not None and leader.branch_id in scores
        else branch_score(leader.metrics)
    )
    if leader_score < thresholds.collapse_score:
        return (False, "leader score below collapse threshold", leader)
    if leader.metrics.verification < thresholds.collapse_verification:
        return (False, "leader verification below collapse threshold", leader)
    if leader.metrics.contradiction > thresholds.collapse_max_contradiction:
        return (False, "leader contradiction remains too high", leader)

    if len(ranked) > 1:
        runner_up = ranked[1]
        runner_score = (
            scores[runner_up.branch_id]
            if scores is not None and runner_up.branch_id in scores
            else branch_score(runner_up.metrics)
        )
        margin = leader_score - runner_score
        if (
            runner_up.metrics.information_gain >= HIGH_INFORMATION_GAIN
            and margin <= thresholds.unresolved_near_leader_margin
        ):
            return (False, "high-information alternative remains unresolved", leader)
        if margin < thresholds.collapse_margin:
            return (False, "leader margin is too small", leader)

    return (True, "collapse criteria satisfied", leader)


def diversity_ratio(
    pairwise_similarities: Sequence[float],
    duplicate_threshold: float = 0.85,
) -> float:
    """Fraction of pairwise comparisons that are materially distinct.

    Similarity values must be in [0, 1]. A pair at or above the duplicate threshold
    is treated as correlated/redundant for this diagnostic.
    """
    if not _is_finite_number(duplicate_threshold) or not 0.0 <= duplicate_threshold <= 1.0:
        raise ValueError("duplicate_threshold must be in [0, 1]")
    if not pairwise_similarities:
        return 1.0
    for value in pairwise_similarities:
        if not _is_finite_number(value) or not 0.0 <= value <= 1.0:
            raise ValueError("similarity values must be in [0, 1]")
    distinct = sum(value < duplicate_threshold for value in pairwise_similarities)
    return distinct / len(pairwise_similarities)
