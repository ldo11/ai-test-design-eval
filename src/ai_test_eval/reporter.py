"""Deterministic JSON and standalone zero-CDN HTML evaluation reporters."""

from __future__ import annotations

import html
import json
from dataclasses import asdict
from pathlib import Path

from .models import EvalReport


def report_to_dict(report: EvalReport) -> dict:
    return asdict(report)


def write_json_report(report: EvalReport, path: str | Path) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report_to_dict(report), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return out


def render_html_report(report: EvalReport) -> str:
    badge_bg = "#166534" if report.passed else "#991b1b"
    badge_label = "PASS" if report.passed else "FAIL"

    rows_html = []
    for dim in report.dimensions:
        pct = max(0, min(100, int(round(dim.score))))
        bar_color = "#16a34a" if pct >= 80 else "#d97706" if pct >= 60 else "#dc2626"
        findings_html = (
            "<ul>" + "".join(f"<li>{html.escape(f)}</li>" for f in dim.findings) + "</ul>"
            if dim.findings
            else "<span class=\"muted\">No issues flagged.</span>"
        )
        rows_html.append(
            f"""
            <tr>
              <td><strong>{html.escape(dim.name)}</strong><br><span class="muted">weight {int(dim.weight * 100)}%</span></td>
              <td>
                <div class="bar-wrap"><div class="bar" style="width:{pct}%;background:{bar_color};"></div></div>
                <strong>{dim.score:.1f}</strong>
              </td>
              <td>{html.escape(dim.summary)}{findings_html}</td>
            </tr>
            """
        )

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>AI Test Design Eval — {html.escape(report.candidate_set)}</title>
  <style>
    body {{ font-family: ui-sans-serif, system-ui, -apple-system, sans-serif; margin: 2rem auto; max-width: 980px; padding: 0 1rem; background: #f8fafc; color: #0f172a; }}
    .header {{ background: #0f172a; color: #f8fafc; padding: 1.5rem; border-radius: 10px; display: flex; justify-content: space-between; align-items: center; }}
    .badge {{ background: {badge_bg}; color: #fff; padding: 0.35rem 0.9rem; border-radius: 999px; font-weight: 700; font-size: 0.95rem; }}
    .kpis {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 1rem; margin: 1.25rem 0; }}
    .kpi {{ background: #fff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 1rem; }}
    .kpi .label {{ font-size: 0.8rem; color: #475569; text-transform: uppercase; letter-spacing: 0.04em; }}
    .kpi .val {{ font-size: 1.65rem; font-weight: 800; margin-top: 0.25rem; }}
    table {{ width: 100%; border-collapse: collapse; background: #fff; border: 1px solid #cbd5e1; border-radius: 8px; overflow: hidden; }}
    th, td {{ text-align: left; padding: 0.85rem; border-bottom: 1px solid #e2e8f0; vertical-align: top; }}
    th {{ background: #f1f5f9; font-size: 0.85rem; text-transform: uppercase; letter-spacing: 0.03em; }}
    .bar-wrap {{ background: #e2e8f0; height: 10px; border-radius: 999px; width: 140px; overflow: hidden; margin-bottom: 0.3rem; }}
    .bar {{ height: 100%; }}
    .muted {{ color: #64748b; font-size: 0.85rem; }}
    ul {{ margin: 0.4rem 0 0 1.1rem; padding: 0; font-size: 0.88rem; }}
  </style>
</head>
<body>
  <div class="header">
    <div>
      <h1 style="margin:0;font-size:1.4rem;">AI Test Design Evaluation Report</h1>
      <div style="color:#cbd5e1;margin-top:0.25rem;">Project: {html.escape(report.project)} · Candidate set: {html.escape(report.candidate_set)}</div>
    </div>
    <span class="badge">{badge_label} · Grade {html.escape(report.grade)}</span>
  </div>
  <div class="kpis">
    <div class="kpi"><div class="label">Composite Score</div><div class="val">{report.composite_score:.1f} / 100</div></div>
    <div class="kpi"><div class="label">Threshold</div><div class="val">{report.min_score:.1f}</div></div>
    <div class="kpi"><div class="label">Hallucinations</div><div class="val">{len(report.hallucinations)}</div></div>
    <div class="kpi"><div class="label">Orphan REQs</div><div class="val">{len(report.orphan_requirements)}</div></div>
  </div>
  <table>
    <thead><tr><th>Dimension</th><th>Score</th><th>Summary &amp; Findings</th></tr></thead>
    <tbody>{''.join(rows_html)}</tbody>
  </table>
  <p class="muted" style="margin-top:1rem;">Generated deterministically offline by <code>ai-test-design-eval</code>. AI drafts; deterministic rubrics and human review decide quality.</p>
</body>
</html>
"""


def write_html_report(report: EvalReport, path: str | Path) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_html_report(report), encoding="utf-8")
    return out
