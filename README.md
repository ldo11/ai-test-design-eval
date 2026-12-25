<p align="center">
  <img src="assets/social-preview.svg" alt="ai-test-design-eval banner" width="100%">
</p>

# ai-test-design-eval

[![CI](https://github.com/ldo11/ai-test-design-eval/actions/workflows/ci.yml/badge.svg)](https://github.com/ldo11/ai-test-design-eval/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B%20stdlib-3776ab.svg)](pyproject.toml)

A deterministic **Python + pytest** evaluation harness that rubric-scores LLM-generated test cases before a human ever spends review time on them. It checks **requirement coverage**, **ISTQB technique quality** (EP, BVA, Decision Table, State Transition), **near-duplicate detection**, **hallucinated assertions** against the real API/domain contract, and **oracle verifiability** — outputting reproducible JSON and zero-CDN standalone HTML reports.

---

## Problem

AI assistants draft test cases quickly, but raw LLM output frequently contains:
- **Orphan requirements** alongside bloated duplicate happy-path tests.
- **Missing ISTQB depth** (weak or absent BVA boundary inputs, decision-table combinations, or invalid state transitions).
- **Hallucinated assertions** referencing endpoints, JSON fields, status codes, or domain states that do not exist.
- **Vague oracles** like *"Works properly"* or *"Displays correctly with no errors"*.

---

## Architecture & Design

```mermaid
flowchart LR
  SPEC["Requirement & Contract Spec (REQs · endpoints · fields · states)"] --> EVAL["Rubric Evaluator (src/ai_test_eval/evaluator.py)"]
  CAND["Candidate LLM Test Cases (offline fixture or env-only adapter)"] --> EVAL
  EVAL --> D1["Coverage (25%)"]
  EVAL --> D2["ISTQB EP/BVA/DT/ST (25%)"]
  EVAL --> D3["Duplicates (15%)"]
  EVAL --> D4["Hallucinations (20%)"]
  EVAL --> D5["Oracle Quality (15%)"]
  D1 & D2 & D3 & D4 & D5 --> REP["JSON Scorecard & Zero-CDN HTML Report"]
  REP --> GATE["CI Gate (exit 0 pass · exit 2 fail)"]
```

### Architectural Decision Records (ADRs)
- [ADR 001: Pure Deterministic Scoring Over LLM-as-Judge](docs/adr/001-deterministic-scoring-over-llm-judge.md)
- [ADR 002: Env-Only Optional LLM Adapter Boundary](docs/adr/002-env-only-optional-adapters.md)

---

## Quickstart (Under 5 Minutes)

```bash
git clone https://github.com/ldo11/ai-test-design-eval.git
cd ai-test-design-eval
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# 1. Run unit & CLI test suite
pytest -v

# 2. Score the strong golden dataset (exits 0, Grade A)
python3 -m ai_test_eval evaluate \
  --spec datasets/golden/spec_claims_and_ledger.json \
  --candidates datasets/golden/candidates_strong.json \
  --out-dir eval-reports/strong \
  --min-score 80

# 3. Score a realistic flawed LLM draft (exits 2 — catches hallucinations, duplicates, orphans, vague oracles)
python3 -m ai_test_eval evaluate \
  --spec datasets/golden/spec_claims_and_ledger.json \
  --candidates datasets/golden/candidates_flawed_llm.json \
  --out-dir eval-reports/flawed \
  --min-score 75 || true
```

Open `eval-reports/strong/evaluation-report.html` or `eval-reports/flawed/evaluation-report.html` in any browser — zero server or internet required.

---

## Demo Evidence

- **Strong Golden Suite (`datasets/golden/candidates_strong.json`):** 5 reviewed cases covering `REQ-001`–`REQ-004` across `EP`, `BVA`, `DT`, and `ST` → **0 hallucinations, 0 duplicates, 0 orphans, Grade A (`exit 0`)**.
- **Flawed LLM Draft (`datasets/golden/candidates_flawed_llm.json`):** 3 cases deliberately exhibiting duplicate phrasing, unknown `REQ-999`, 3 orphan requirements, 4 hallucinations (endpoint `/api/v2/auto-approve-ai`, status `299`, field `magicScore`, state `AutoApprovedByLLM`), and vague oracles → **Grade F (`exit 2`)**.
- **Tests (`tests/`):** 14 pytest tests covering rubric scoring, BVA boundary-evidence enforcement, inline route hallucination checks, empty input, invalid thresholds, HTML/JSON determinism, CLI exit codes (`0`/`1`/`2`), and env-only adapter guardrails.

---

## AI Guardrails

- **No LLM-as-judge pass/fail:** Verdicts come strictly from deterministic rules and explicit thresholds.
- **No hardcoded keys:** `OpenAIEnvAdapter` and `AnthropicEnvAdapter` require `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` via environment variables and never run in CI.
- **Synthetic datasets only:** Zero real PHI, PII, or proprietary requirement documents.

---

## Roadmap (Next)
- Add optional embedding/TF-IDF similarity plugin for paraphrase-level duplicate checks.
- Support importing OpenAPI 3.0 YAML specs directly into `SpecContract`.
- Add GitHub PR comment formatter summarizing rubric deltas across prompt versions.
