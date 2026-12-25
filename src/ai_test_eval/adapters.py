"""Optional env-only LLM adapter interfaces (never required for offline eval or CI)."""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from .evaluator import load_candidates
from .models import CandidateTestCase


class TestDraftAdapter(ABC):
    """Protocol for obtaining candidate test cases from offline fixtures or env-configured LLM providers."""

    @abstractmethod
    def generate(self, spec_prompt: str) -> tuple[CandidateTestCase, ...]:
        raise NotImplementedError


class OfflineFixtureAdapter(TestDraftAdapter):
    """Default deterministic adapter backed by an in-repo JSON fixture."""

    def __init__(self, fixture_path: str | Path) -> None:
        self.fixture_path = Path(fixture_path)

    def generate(self, spec_prompt: str) -> tuple[CandidateTestCase, ...]:
        _ = spec_prompt
        _, cases = load_candidates(self.fixture_path)
        return cases


class OpenAIEnvAdapter(TestDraftAdapter):
    """Optional adapter requiring OPENAI_API_KEY in environment (no secrets hardcoded)."""

    def __init__(self, model: str | None = None) -> None:
        self.api_key = os.environ.get("OPENAI_API_KEY", "").strip()
        self.model = model or os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
        if not self.api_key:
            raise EnvironmentError("OPENAI_API_KEY must be set in the environment to use OpenAIEnvAdapter.")

    def build_request_payload(self, spec_prompt: str) -> dict[str, Any]:
        return {
            "model": self.model,
            "temperature": 0.0,
            "messages": [
                {"role": "system", "content": "Return structured JSON test cases aligned to ISTQB EP/BVA/DT/ST."},
                {"role": "user", "content": spec_prompt},
            ],
        }

    def generate(self, spec_prompt: str) -> tuple[CandidateTestCase, ...]:
        raise NotImplementedError(
            "Live network calls are disabled in the offline reference harness. "
            "Inject a mocked HTTP client or use OfflineFixtureAdapter."
        )


class AnthropicEnvAdapter(TestDraftAdapter):
    """Optional adapter requiring ANTHROPIC_API_KEY in environment (no secrets hardcoded)."""

    def __init__(self, model: str | None = None) -> None:
        self.api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
        self.model = model or os.environ.get("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest")
        if not self.api_key:
            raise EnvironmentError("ANTHROPIC_API_KEY must be set in the environment to use AnthropicEnvAdapter.")

    def generate(self, spec_prompt: str) -> tuple[CandidateTestCase, ...]:
        raise NotImplementedError(
            "Live network calls are disabled in the offline reference harness. "
            "Inject a mocked HTTP client or use OfflineFixtureAdapter."
        )
