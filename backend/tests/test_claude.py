"""The Claude provider: settings it sends, and plain errors for a missing key, a refusal and a cut-off reply (API mocked)."""
from types import SimpleNamespace

import pytest

from app.config import get_settings
from app.providers import claude


class _Stream:
    def __init__(self, msg):
        self.msg = msg

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get_final_message(self):
        return self.msg


def _fake(monkeypatch, *, text='{"ok": 1}', stop="end_turn"):
    sent: dict = {}
    msg = SimpleNamespace(stop_reason=stop, content=[SimpleNamespace(type="thinking", thinking=""),
                                                     SimpleNamespace(type="text", text=text)])

    class Client:
        def __init__(self, **kw):
            sent["client"] = kw
            self.beta = SimpleNamespace(messages=SimpleNamespace(stream=lambda **kw: sent.update(kw) or _Stream(msg)))

    import anthropic  # the provider imports it on first use: patch the module itself

    monkeypatch.setattr(anthropic, "Anthropic", Client)
    monkeypatch.setattr(get_settings(), "anthropic_api_key", "sk-ant-test")
    return sent


def test_sends_the_cheap_model_adaptive_thinking_effort_and_caching(monkeypatch):
    sent = _fake(monkeypatch)
    assert claude.chat_json("SYS", [{"role": "user", "content": "hi"}]) == '{"ok": 1}'   # thinking blocks are skipped
    assert sent["model"] == "claude-haiku-5-5" and sent["system"] == "SYS"
    budget = {"type": "tokens", "total": 36_000}  # 75% of max_tokens: Claude paces its thinking so the JSON is not cut off
    assert sent["thinking"] == {"type": "adaptive"} and sent["output_config"] == {"effort": "medium", "task_budget": budget}
    assert sent["max_tokens"] == 48_000 and sent["betas"] == ["task-budgets-2026-03-13"]
    assert sent["cache_control"] == {"type": "ephemeral"} and "temperature" not in sent
    claude.chat_json("SYS", [{"role": "user", "content": "hi"}], model="claude-sonnet-5-5", effort="high")
    assert sent["model"] == "claude-sonnet-5-5" and sent["output_config"] == {"effort": "high", "task_budget": budget}
    claude.chat_json("SYS", [{"role": "user", "content": "hi"}], max_tokens=8_000)  # too small for a budget: none sent
    assert sent["output_config"] == {"effort": "medium"} and sent["betas"] == []


def test_missing_key_refusal_and_cut_off_reply_are_plain_errors(monkeypatch):
    _fake(monkeypatch)
    monkeypatch.setattr(get_settings(), "anthropic_api_key", "")
    with pytest.raises(claude.ClaudeError, match="ANTHROPIC_API_KEY"):
        claude.chat_json("S", [{"role": "user", "content": "x"}])
    _fake(monkeypatch, text="", stop="refusal")
    with pytest.raises(claude.ClaudeError, match="declined"):
        claude.chat_json("S", [{"role": "user", "content": "x"}])
    _fake(monkeypatch, text='{"template": {"timeline": ', stop="max_tokens")
    with pytest.raises(claude.ClaudeError, match="cut off"):
        claude.chat_json("S", [{"role": "user", "content": "x"}])


def test_image_block_is_a_base64_jpeg():
    assert claude.image_block("abc") == {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": "abc"}}
