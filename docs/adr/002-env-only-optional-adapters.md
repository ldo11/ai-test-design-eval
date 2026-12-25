# ADR 002: Env-Only Optional LLM Adapter Boundary

## Status
Accepted

## Context
Teams may eventually plug live LLM draft generators into this evaluator, yet public CI and local evaluation must stay offline, deterministic, and secret-free.

## Decision
Provide `OfflineFixtureAdapter` as the default implementation and keep `OpenAIEnvAdapter` / `AnthropicEnvAdapter` strictly gated on `os.environ` variables (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`) with network calls disabled in the reference harness.

## Consequences
- **Pros:** Zero leaked credentials; unit tests verify missing-key guardrails cleanly via `monkeypatch`.
- **Cons:** Integrators plugging in live models must supply an explicit HTTP client wrapper and secret management.
