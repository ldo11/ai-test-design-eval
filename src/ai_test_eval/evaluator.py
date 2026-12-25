"""Deterministic rubric evaluator for LLM-drafted software test cases."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .models import CandidateTestCase, DimensionScore, EvalReport, Requirement, SpecContract

ISTQB_CANONICAL = {
    "EP": "EP",
    "EQUIVALENCE_PARTITIONING": "EP",
    "EQUIVALENCE PARTITIONING": "EP",
    "BVA": "BVA",
    "BOUNDARY_VALUE_ANALYSIS": "BVA",
    "BOUNDARY VALUE ANALYSIS": "BVA",
    "DT": "DT",
    "DECISION_TABLE": "DT",
    "DECISION TABLE": "DT",
    "ST": "ST",
    "STATE_TRANSITION": "ST",
    "STATE TRANSITION": "ST",
}

VAGUE_ORACLE_PATTERNS = (
    re.compile(r"\bworks\s+(properly|correctly|as expected|fine)\b", re.I),
    re.compile(r"\bdisplays?\s+(properly|correctly)\b", re.I),
    re.compile(r"\bno\s+errors?\b", re.I),
    re.compile(r"\bshould\s+succeed\b", re.I),
    re.compile(r"\bhandled\s+gracefully\b", re.I),
    re.compile(r"\blooks\s+good\b", re.I),
)

CONCRETE_ORACLE_PATTERNS = (
    re.compile(r"\b(200|201|204|400|401|403|404|409|422|429|500|503)\b"),
    re.compile(r"\b(HTTP|status|code|returns?|equals?|contains?|rejected|approved|pending|scheduled|cancelled|error message)\b", re.I),
    re.compile(r"[\"'`][^\"'`]{2,}[\"'`]"),
    re.compile(r"\b\d+(?:\.\d+)?\b"),
)

BVA_EVIDENCE_RE = re.compile(r"\b(min|max|boundary|edge|limit|zero|negative|empty|overflow|exact|off-by-one|0|-1|length)\b", re.I)
INLINE_API_PATH_RE = re.compile(r"(/api/[A-Za-z0-9_/{}-]+)")
STOPWORDS = frozenset({"the", "a", "an", "and", "or", "to", "of", "for", "with", "in", "on", "when", "is", "are", "be", "that", "should"})


def _tokenize(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {w for w in words if len(w) > 1 and w not in STOPWORDS}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 1.0
    union = a | b
    return len(a & b) / len(union) if union else 0.0


def load_spec(path: str | Path) -> SpecContract:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    reqs = tuple(
        Requirement(
            id=str(r["id"]),
            title=str(r["title"]),
            priority=str(r.get("priority", "should")),
            status=str(r.get("status", "active")),
            expected_techniques=tuple(str(t).upper() for t in r.get("expected_techniques", [])),
        )
        for r in data["requirements"]
    )
    return SpecContract(
        project=str(data["project"]),
        version=str(data.get("version", "1.0.0")),
        requirements=reqs,
        allowed_endpoints=frozenset(str(e) for e in data.get("allowed_endpoints", [])),
        allowed_fields=frozenset(str(f) for f in data.get("allowed_fields", [])),
        allowed_status_codes=frozenset(int(c) for c in data.get("allowed_status_codes", [])),
        allowed_states=frozenset(str(s) for s in data.get("allowed_states", [])),
    )


def load_candidates(path: str | Path) -> tuple[str, tuple[CandidateTestCase, ...]]:
    data: dict[str, Any] = json.loads(Path(path).read_text(encoding="utf-8"))
    name = str(data.get("name", Path(path).stem))
    cases = tuple(
        CandidateTestCase(
            id=str(tc["id"]),
            req_ids=tuple(str(r) for r in tc.get("req_ids", [])),
            title=str(tc["title"]),
            technique=str(tc.get("technique", "")),
            preconditions=str(tc.get("preconditions", "")),
            steps=tuple(str(s) for s in tc.get("steps", [])),
            inputs=dict(tc.get("inputs", {})),
            expected_oracle=str(tc.get("expected_oracle", "")),
            endpoint=str(tc["endpoint"]) if tc.get("endpoint") else None,
            expected_status=int(tc["expected_status"]) if tc.get("expected_status") is not None else None,
            referenced_fields=tuple(str(f) for f in tc.get("referenced_fields", [])),
            referenced_states=tuple(str(s) for s in tc.get("referenced_states", [])),
        )
        for tc in data.get("test_cases", [])
    )
    return name, cases


def _score_to_grade(score: float) -> str:
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"


def evaluate_candidates(
    spec: SpecContract,
    candidates: tuple[CandidateTestCase, ...],
    candidate_set: str = "candidates",
    min_score: float = 75.0,
    duplicate_threshold: float = 0.70,
) -> EvalReport:
    if not (0.0 <= min_score <= 100.0):
        raise ValueError("min_score must be between 0 and 100")
    if not (0.0 < duplicate_threshold <= 1.0):
        raise ValueError("duplicate_threshold must be in (0, 1]")

    active_reqs = [r for r in spec.requirements if r.status == "active"]
    active_ids = {r.id for r in active_reqs}
    all_req_ids = {r.id for r in spec.requirements}

    if not candidates:
        dims = (
            DimensionScore("coverage", 0.25, 0.0, "No candidate test cases provided.", ("All active requirements uncovered.",)),
            DimensionScore("istqb_techniques", 0.25, 0.0, "No techniques exercised.", ()),
            DimensionScore("uniqueness", 0.15, 0.0, "No candidates to evaluate.", ()),
            DimensionScore("grounding", 0.20, 0.0, "No candidates to validate.", ()),
            DimensionScore("oracle_quality", 0.15, 0.0, "No oracles to evaluate.", ()),
        )
        return EvalReport(
            project=spec.project,
            candidate_set=candidate_set,
            total_candidates=0,
            total_active_requirements=len(active_reqs),
            composite_score=0.0,
            grade="F",
            passed=False,
            min_score=min_score,
            dimensions=dims,
            hallucinations=(),
            duplicate_pairs=(),
            orphan_requirements=tuple(sorted(active_ids)),
            unknown_requirements=(),
        )

    # 1) Requirement Coverage
    covered_ids: set[str] = set()
    unknown_ids: set[str] = set()
    for tc in candidates:
        for rid in tc.req_ids:
            if rid in active_ids:
                covered_ids.add(rid)
            elif rid not in all_req_ids:
                unknown_ids.add(rid)
    orphan_ids = sorted(active_ids - covered_ids)
    cov_ratio = len(covered_ids) / len(active_ids) if active_ids else 1.0
    unknown_penalty = min(20.0, len(unknown_ids) * 10.0)
    cov_score = max(0.0, round(cov_ratio * 100.0 - unknown_penalty, 1))
    cov_findings = [f"Orphan active requirement: {rid}" for rid in orphan_ids]
    cov_findings.extend(f"Unknown requirement reference: {rid}" for rid in sorted(unknown_ids))

    # 2) ISTQB Technique Quality (EP, BVA, DT, ST)
    expected_techs: set[str] = set()
    for r in active_reqs:
        for t in r.expected_techniques:
            canon = ISTQB_CANONICAL.get(t.upper())
            if canon:
                expected_techs.add(canon)
    if not expected_techs:
        expected_techs = {"EP", "BVA", "DT", "ST"}

    observed_techs: set[str] = set()
    istqb_findings: list[str] = []
    weak_bva_count = 0
    for tc in candidates:
        canon = ISTQB_CANONICAL.get(tc.technique.strip().upper())
        if not canon:
            istqb_findings.append(f"{tc.id}: unrecognized ISTQB technique '{tc.technique}'")
            continue
        if canon == "BVA":
            combined = f"{tc.title} {' '.join(tc.steps)} {json.dumps(tc.inputs)}"
            if not BVA_EVIDENCE_RE.search(combined):
                weak_bva_count += 1
                istqb_findings.append(f"{tc.id}: tagged BVA without concrete boundary inputs or wording")
                continue
        observed_techs.add(canon)

    missing_techs = sorted(expected_techs - observed_techs)
    for mt in missing_techs:
        istqb_findings.append(f"Missing expected ISTQB technique coverage: {mt}")
    tech_ratio = len(observed_techs & expected_techs) / len(expected_techs)
    istqb_score = max(0.0, round(tech_ratio * 100.0 - weak_bva_count * 10.0, 1))

    # 3) Duplicate Detection
    dup_pairs: list[tuple[str, str, float]] = []
    dup_findings: list[str] = []
    sigs = [
        (tc.id, _tokenize(f"{tc.title} {' '.join(tc.steps)} {tc.expected_oracle}"))
        for tc in candidates
    ]
    for i in range(len(sigs)):
        for j in range(i + 1, len(sigs)):
            sim = _jaccard(sigs[i][1], sigs[j][1])
            if sim >= duplicate_threshold:
                dup_pairs.append((sigs[i][0], sigs[j][0], round(sim, 2)))
                dup_findings.append(f"Potential duplicate: {sigs[i][0]} <-> {sigs[j][0]} (Jaccard={sim:.2f})")
    dup_score = max(0.0, round(100.0 - len(dup_pairs) * 20.0, 1))

    # 4) Hallucinated Assertion / Grounding Detection
    hallucinations: list[str] = []
    allowed_paths = {
        re.sub(r"\{[^}]+\}", "{param}", ep.split()[-1])
        for ep in spec.allowed_endpoints
    }
    for tc in candidates:
        if tc.endpoint and spec.allowed_endpoints and tc.endpoint not in spec.allowed_endpoints:
            hallucinations.append(f"{tc.id}: hallucinated endpoint '{tc.endpoint}'")
        elif not tc.endpoint and allowed_paths:
            free_text = f"{' '.join(tc.steps)} {tc.expected_oracle}"
            for raw_path in INLINE_API_PATH_RE.findall(free_text):
                norm_path = re.sub(r"\{[^}]+\}", "{param}", raw_path.rstrip(".,;)"))
                if norm_path not in allowed_paths:
                    hallucinations.append(f"{tc.id}: hallucinated inline route '{raw_path.rstrip('.,;)')}'")
        if tc.expected_status is not None and spec.allowed_status_codes and tc.expected_status not in spec.allowed_status_codes:
            hallucinations.append(f"{tc.id}: unexpected/invalid HTTP status {tc.expected_status}")
        for fld in tc.referenced_fields:
            if spec.allowed_fields and fld not in spec.allowed_fields:
                hallucinations.append(f"{tc.id}: hallucinated field '{fld}'")
        for st in tc.referenced_states:
            if spec.allowed_states and st not in spec.allowed_states:
                hallucinations.append(f"{tc.id}: hallucinated state '{st}'")
    grounding_score = max(0.0, round(100.0 - len(hallucinations) * 25.0, 1))

    # 5) Oracle Quality
    oracle_scores: list[float] = []
    oracle_findings: list[str] = []
    for tc in candidates:
        oracle = tc.expected_oracle.strip()
        if len(oracle) < 12:
            oracle_scores.append(10.0)
            oracle_findings.append(f"{tc.id}: oracle too short/missing ('{oracle}')")
            continue
        is_vague = any(p.search(oracle) for p in VAGUE_ORACLE_PATTERNS)
        concrete_hits = sum(1 for p in CONCRETE_ORACLE_PATTERNS if p.search(oracle))
        if is_vague and concrete_hits == 0:
            oracle_scores.append(20.0)
            oracle_findings.append(f"{tc.id}: vague oracle without concrete assertion ('{oracle}')")
        elif is_vague:
            oracle_scores.append(55.0)
            oracle_findings.append(f"{tc.id}: oracle mixes vague wording with partial detail")
        elif concrete_hits >= 2:
            oracle_scores.append(100.0)
        elif concrete_hits == 1:
            oracle_scores.append(75.0)
        else:
            oracle_scores.append(45.0)
            oracle_findings.append(f"{tc.id}: oracle lacks concrete status/value/state check")
    oracle_score = round(sum(oracle_scores) / len(oracle_scores), 1)

    dimensions = (
        DimensionScore(
            "coverage",
            0.25,
            cov_score,
            f"{len(covered_ids)}/{len(active_ids)} active requirements covered ({len(unknown_ids)} unknown refs).",
            tuple(cov_findings),
        ),
        DimensionScore(
            "istqb_techniques",
            0.25,
            istqb_score,
            f"Observed techniques: {', '.join(sorted(observed_techs)) or 'none'} (expected: {', '.join(sorted(expected_techs))}).",
            tuple(istqb_findings),
        ),
        DimensionScore(
            "uniqueness",
            0.15,
            dup_score,
            f"{len(dup_pairs)} near-duplicate pair(s) detected (threshold={duplicate_threshold:.2f}).",
            tuple(dup_findings),
        ),
        DimensionScore(
            "grounding",
            0.20,
            grounding_score,
            f"{len(hallucinations)} hallucinated endpoint/field/state/status assertion(s).",
            tuple(hallucinations),
        ),
        DimensionScore(
            "oracle_quality",
            0.15,
            oracle_score,
            f"Average oracle verifiability score across {len(candidates)} candidate(s).",
            tuple(oracle_findings),
        ),
    )

    composite = round(sum(d.score * d.weight for d in dimensions), 1)
    passed = composite >= min_score and len(hallucinations) == 0

    return EvalReport(
        project=spec.project,
        candidate_set=candidate_set,
        total_candidates=len(candidates),
        total_active_requirements=len(active_reqs),
        composite_score=composite,
        grade=_score_to_grade(composite),
        passed=passed,
        min_score=min_score,
        dimensions=dimensions,
        hallucinations=tuple(hallucinations),
        duplicate_pairs=tuple(dup_pairs),
        orphan_requirements=tuple(orphan_ids),
        unknown_requirements=tuple(sorted(unknown_ids)),
    )
