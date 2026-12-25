"""CLI entrypoint for deterministic LLM test-case rubric evaluation."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .evaluator import evaluate_candidates, load_candidates, load_spec
from .reporter import write_html_report, write_json_report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-test-eval",
        description="Evaluate candidate LLM-generated test cases against a requirement & contract spec.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    eval_cmd = sub.add_parser("evaluate", help="Run rubric evaluation and emit JSON/HTML reports.")
    eval_cmd.add_argument("--spec", required=True, help="Path to requirement/contract spec JSON.")
    eval_cmd.add_argument("--candidates", required=True, help="Path to candidate test cases JSON.")
    eval_cmd.add_argument("--out-dir", default="eval-reports", help="Output directory for JSON and HTML reports.")
    eval_cmd.add_argument("--min-score", type=float, default=75.0, help="Minimum composite score gate (0-100).")
    eval_cmd.add_argument("--dup-threshold", type=float, default=0.70, help="Jaccard threshold for duplicates.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        spec = load_spec(args.spec)
        cand_name, candidates = load_candidates(args.candidates)
        report = evaluate_candidates(
            spec=spec,
            candidates=candidates,
            candidate_set=cand_name,
            min_score=args.min_score,
            duplicate_threshold=args.dup_threshold,
        )
    except (OSError, ValueError, KeyError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    out_dir = Path(args.out_dir)
    json_path = write_json_report(report, out_dir / "evaluation-report.json")
    html_path = write_html_report(report, out_dir / "evaluation-report.html")

    status = "PASS" if report.passed else "FAIL"
    print(
        f"[{status}] {report.candidate_set}: score={report.composite_score:.1f}/100 "
        f"(grade {report.grade}, min={report.min_score:.1f}) | "
        f"hallucinations={len(report.hallucinations)} | duplicates={len(report.duplicate_pairs)} | "
        f"orphans={len(report.orphan_requirements)}"
    )
    print(f"  JSON: {json_path}")
    print(f"  HTML: {html_path}")
    return 0 if report.passed else 2


if __name__ == "__main__":
    raise SystemExit(main())
