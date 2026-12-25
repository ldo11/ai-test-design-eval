from __future__ import annotations

from pathlib import Path

from ai_test_eval.cli import main

ROOT = Path(__file__).resolve().parent.parent
SPEC_PATH = ROOT / "datasets" / "golden" / "spec_claims_and_ledger.json"
STRONG_PATH = ROOT / "datasets" / "golden" / "candidates_strong.json"
FLAWED_PATH = ROOT / "datasets" / "golden" / "candidates_flawed_llm.json"


def test_cli_exits_0_for_strong_suite(tmp_path: Path) -> None:
    rc = main(["evaluate", "--spec", str(SPEC_PATH), "--candidates", str(STRONG_PATH), "--out-dir", str(tmp_path)])
    assert rc == 0
    assert (tmp_path / "evaluation-report.json").is_file()
    assert (tmp_path / "evaluation-report.html").is_file()


def test_cli_exits_2_for_flawed_suite(tmp_path: Path) -> None:
    rc = main(["evaluate", "--spec", str(SPEC_PATH), "--candidates", str(FLAWED_PATH), "--out-dir", str(tmp_path)])
    assert rc == 2


def test_cli_exits_1_for_missing_spec(tmp_path: Path) -> None:
    rc = main(["evaluate", "--spec", str(tmp_path / "missing.json"), "--candidates", str(STRONG_PATH), "--out-dir", str(tmp_path)])
    assert rc == 1
