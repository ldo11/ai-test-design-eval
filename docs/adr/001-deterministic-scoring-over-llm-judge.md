# ADR 001: Pure Deterministic Scoring Over LLM-as-Judge

## Status
Accepted

## Context
Evaluating AI-generated test cases with another LLM introduces variance, API cost, credential requirements, and silent drift across CI runs.

## Decision
Score candidate test suites with deterministic, auditable rules covering five weighted dimensions: Requirement Coverage (25%), ISTQB Techniques (25%), Uniqueness/Duplicates (15%), Contract Grounding / Hallucination Detection (20%), and Oracle Quality (15%). Any hallucination or score below `--min-score` fails the CI gate (`exit 2`).

## Consequences
- **Pros:** Zero API keys required, reproducible byte-for-byte HTML/JSON reports, transparent deduction explanations.
- **Cons:** Token-level Jaccard duplicate detection catches lexical overlap rather than deep paraphrases.
