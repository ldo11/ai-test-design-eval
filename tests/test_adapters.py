from __future__ import annotations

from pathlib import Path

import pytest

from ai_test_eval.adapters import AnthropicEnvAdapter, OfflineFixtureAdapter, OpenAIEnvAdapter

ROOT = Path(__file__).resolve().parent.parent
STRONG_PATH = ROOT / "datasets" / "golden" / "candidates_strong.json"


def test_offline_fixture_adapter_loads_deterministically() -> None:
    adapter = OfflineFixtureAdapter(STRONG_PATH)
    cases = adapter.generate("ignored offline prompt")
    assert len(cases) == 5
    assert cases[0].id == "TC-001"


def test_openai_env_adapter_requires_env_var(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(EnvironmentError, match="OPENAI_API_KEY"):
        OpenAIEnvAdapter()


def test_openai_env_adapter_builds_payload_without_network(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-dummy-unit-test-only")
    adapter = OpenAIEnvAdapter(model="gpt-test")
    payload = adapter.build_request_payload("REQ-001")
    assert payload["model"] == "gpt-test"
    assert payload["temperature"] == 0.0


def test_anthropic_env_adapter_requires_env_var(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(EnvironmentError, match="ANTHROPIC_API_KEY"):
        AnthropicEnvAdapter()
