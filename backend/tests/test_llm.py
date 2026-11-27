import asyncio

import pytest
from pydantic import BaseModel

from app.core.exceptions import LLMError
from app.services.llm import LLMClient, extract_json
from config.settings import Settings


class Answer(BaseModel):
    value: int


def client(monkeypatch, replies):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    llm = LLMClient(Settings(_env_file=None, llm_model="anthropic/a", llm_fallback_models="gemini/b"))
    calls = []

    async def fake(model, messages):
        calls.append(model)
        reply = replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(llm, "_call", fake)
    return llm, calls


def ask(llm):
    return asyncio.run(llm.complete_json(system="s", user="u", schema=Answer))


def test_json_is_extracted_from_code_fences():
    assert extract_json('Sure!\n```json\n{"value": 3}\n```') == {"value": 3}


def test_invalid_json_is_retried_once(monkeypatch):
    llm, calls = client(monkeypatch, ["not json", '{"value": 1}'])
    assert ask(llm).value == 1 and calls == ["anthropic/a", "anthropic/a"]


def test_rate_limit_falls_back_to_the_next_model(monkeypatch):
    llm, calls = client(monkeypatch, [RuntimeError("429 rate limit"), '{"value": 2}'])
    assert ask(llm).value == 2 and calls == ["anthropic/a", "gemini/b"] and llm.last_model == "gemini/b"


def test_all_models_failing_raises(monkeypatch):
    llm, _ = client(monkeypatch, [RuntimeError("x"), RuntimeError("y")])
    with pytest.raises(LLMError):
        ask(llm)


def test_models_without_keys_are_skipped(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    settings = Settings(_env_file=None, llm_model="anthropic/a", llm_mode="auto", llm_fallback_models="")
    assert settings.effective_llm_mode == "simulated"
