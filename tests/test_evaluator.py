from __future__ import annotations

from pathlib import Path

import pytest

from ai_test_eval.evaluator import evaluate_candidates, load_candidates, load_spec
from ai_test_eval.models import CandidateTestCase
from ai_test_eval.reporter import render_html_report, write_json_report

ROOT = Path(__file__).resolve().parent.parent
SPEC_PATH = ROOT / "datasets" / "golden" / "spec_claims_and_ledger.json"
STRONG_PATH = ROOT / "datasets" / "golden" / "candidates_strong.json"
FLAWED_PATH = ROOT / "datasets" / "golden" / "candidates_flawed_llm.json"


def test_strong_golden_suite_passes_high_grade() -> None:
    spec = load_spec(SPEC_PATH)
    name, candidates = load_candidates(STRONG_PATH)
    report = evaluate_candidates(spec, candidates, candidate_set=name, min_score=80.0)

    assert report.passed is True
    assert report.composite_score >= 90.0
    assert report.grade == "A"
    assert report.hallucinations == ()
    assert report.duplicate_pairs == ()
    assert report.orphan_requirements == ()


def test_flawed_llm_draft_catches_hallucinations_duplicates_orphans_and_vague_oracles() -> None:
    spec = load_spec(SPEC_PATH)
    name, candidates = load_candidates(FLAWED_PATH)
    report = evaluate_candidates(spec, candidates, candidate_set=name, min_score=75.0)

    assert report.passed is False
    assert report.composite_score < 60.0
    assert len(report.hallucinations) == 4  # endpoint, status, field, state
    assert len(report.duplicate_pairs) == 1
    assert "REQ-002" in report.orphan_requirements
    assert "REQ-003" in report.orphan_requirements
    assert "REQ-004" in report.orphan_requirements
    assert report.unknown_requirements == ("REQ-999",)


def test_empty_candidates_returns_failing_report_without_crash() -> None:
    spec = load_spec(SPEC_PATH)
    report = evaluate_candidates(spec, (), candidate_set="empty")
    assert report.passed is False
    assert report.composite_score == 0.0
    assert report.grade == "F"
    assert len(report.orphan_requirements) == 4


def test_invalid_thresholds_raise_value_error() -> None:
    spec = load_spec(SPEC_PATH)
    with pytest.raises(ValueError):
        evaluate_candidates(spec, (), min_score=101.0)
    with pytest.raises(ValueError):
        evaluate_candidates(spec, (), duplicate_threshold=0.0)


def test_html_and_json_reports_are_deterministic(tmp_path: Path) -> None:
    spec = load_spec(SPEC_PATH)
    name, candidates = load_candidates(STRONG_PATH)
    r1 = evaluate_candidates(spec, candidates, candidate_set=name)
    r2 = evaluate_candidates(spec, candidates, candidate_set=name)

    assert render_html_report(r1) == render_html_report(r2)
    assert "cdn" not in render_html_report(r1).lower()

    p1 = write_json_report(r1, tmp_path / "r1.json")
    p2 = write_json_report(r2, tmp_path / "r2.json")
    assert p1.read_text(encoding="utf-8") == p2.read_text(encoding="utf-8")


def test_bva_tag_without_boundary_evidence_is_penalized_even_with_nonempty_inputs() -> None:
    spec = load_spec(SPEC_PATH)
    fake_bva = CandidateTestCase(
        id="TC-BVA-FAKE",
        req_ids=("REQ-001",),
        title="Submit standard mid-range claim",
        technique="BVA",
        preconditions="Authenticated.",
        steps=("POST /api/claims with amount 250",),
        inputs={"amount": 250},
        expected_oracle="Returns HTTP 201 with status 'Pending'.",
        endpoint="POST /api/claims",
        expected_status=201,
    )
    report = evaluate_candidates(spec, (fake_bva,), candidate_set="fake-bva")
    istqb_dim = next(d for d in report.dimensions if d.name == "istqb_techniques")
    assert any("tagged BVA without concrete boundary" in f for f in istqb_dim.findings)


def test_free_text_hallucinated_route_in_steps_is_flagged() -> None:
    spec = load_spec(SPEC_PATH)
    inline_hallucinated = CandidateTestCase(
        id="TC-INLINE-HALLUC",
        req_ids=("REQ-001",),
        title="Invoke undocumented internal endpoint in step text",
        technique="EP",
        preconditions="Authenticated.",
        steps=("Call /api/internal/magic-settle directly",),
        inputs={},
        expected_oracle="Returns HTTP 200 with status 'Approved'.",
        endpoint=None,
        expected_status=200,
    )
    report = evaluate_candidates(spec, (inline_hallucinated,), candidate_set="inline-halluc")
    assert any("/api/internal/magic-settle" in h for h in report.hallucinations)
    assert report.passed is False
