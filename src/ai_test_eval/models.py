"""Core data models for requirement specs, candidate tests, and rubric scores."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Requirement:
    id: str
    title: str
    priority: str
    status: str = "active"
    expected_techniques: tuple[str, ...] = ()


@dataclass(frozen=True)
class SpecContract:
    project: str
    version: str
    requirements: tuple[Requirement, ...]
    allowed_endpoints: frozenset[str]
    allowed_fields: frozenset[str]
    allowed_status_codes: frozenset[int]
    allowed_states: frozenset[str]


@dataclass(frozen=True)
class CandidateTestCase:
    id: str
    req_ids: tuple[str, ...]
    title: str
    technique: str
    preconditions: str
    steps: tuple[str, ...]
    inputs: dict[str, Any]
    expected_oracle: str
    endpoint: str | None = None
    expected_status: int | None = None
    referenced_fields: tuple[str, ...] = ()
    referenced_states: tuple[str, ...] = ()


@dataclass(frozen=True)
class DimensionScore:
    name: str
    weight: float
    score: float  # 0.0 to 100.0
    summary: str
    findings: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class EvalReport:
    project: str
    candidate_set: str
    total_candidates: int
    total_active_requirements: int
    composite_score: float
    grade: str
    passed: bool
    min_score: float
    dimensions: tuple[DimensionScore, ...]
    hallucinations: tuple[str, ...]
    duplicate_pairs: tuple[tuple[str, str, float], ...]
    orphan_requirements: tuple[str, ...]
    unknown_requirements: tuple[str, ...]
