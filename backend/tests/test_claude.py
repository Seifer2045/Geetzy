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
    assert sent["model"] == "claude-haiku-5-5" and sent["system"] == "SYS"               # Fix with AI / auto-repair
    budget = {"type": "tokens", "total": 36_000}  # 75% of max_tokens: Claude paces its thinking so the JSON is not cut off
    assert sent["thinking"] == {"type": "adaptive"} and sent["output_config"] == {"effort": "medium", "task_budget": budget}
    assert sent["max_tokens"] == 48_000 and sent["betas"] == ["task-budgets-2026-03-13"]   # Haiku: no server fallback
    assert sent["cache_control"] == {"type": "ephemeral"} and "temperature" not in sent and "speed" not in sent
    assert "fallbacks" not in sent
    claude.chat_json("SYS", [{"role": "user", "content": "hi"}], model="claude-opus-5-5", effort="high")
    assert sent["model"] == "claude-opus-5-5" and sent["output_config"] == {"effort": "high", "task_budget": budget}
    assert sent["betas"] == ["task-budgets-2026-03-13", "server-side-fallback-2026-07-01"] and sent["fallbacks"] == "default"
    claude.chat_json("SYS", [{"role": "user", "content": "hi"}], model="claude-haiku-5-5", max_tokens=8_000)
    assert sent["output_config"] == {"effort": "medium"} and sent["betas"] == []      # too small for a budget: none sent


def test_the_design_settings_are_opus_at_standard_speed_and_a_timeout_says_what_to_do(monkeypatch):
    import anthropic
    import httpx

    s = get_settings()
    assert (s.ai_design_model, s.ai_design_speed, s.ai_model) == ("claude-opus-5-5", "standard", "claude-haiku-5-5")
    _fake(monkeypatch)

    def slow(**kw):
        raise anthropic.APITimeoutError(request=httpx.Request("POST", "https://x"))

    monkeypatch.setattr(anthropic, "Anthropic", lambda **kw: SimpleNamespace(beta=SimpleNamespace(
        messages=SimpleNamespace(stream=slow))))
    with pytest.raises(claude.ClaudeError, match="AI_DESIGN_SPEED=fast"):
        claude.chat_json("S", [{"role": "user", "content": "x"}], model="claude-opus-5-5", timeout=240)
    with pytest.raises(claude.ClaudeError, match="longer than 150 s") as e:                # Haiku: no fast mode to suggest
        claude.chat_json("S", [{"role": "user", "content": "x"}])
    assert "AI_DESIGN_SPEED" not in str(e.value)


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


def test_opus_fast_mode_with_refusal_fallback_and_normal_speed_when_fast_mode_is_busy(monkeypatch):
    import anthropic
    import httpx

    sent = _fake(monkeypatch)
    claude.chat_json("S", [{"role": "user", "content": "x"}], model="claude-opus-5-5", speed="fast")
    assert sent["speed"] == "fast" and sent["fallbacks"] == "default"
    assert sent["betas"] == ["task-budgets-2026-03-13", "server-side-fallback-2026-07-01"]
    sent.clear()
    claude.chat_json("S", [{"role": "user", "content": "x"}], model="claude-haiku-5-5", speed="fast")  # no fast mode / fallbacks
    assert "speed" not in sent and "fallbacks" not in sent
    # fast mode has its own rate limit: a 429 there = the same call once more at normal speed
    calls = []
    msg = SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text="{}")])

    def stream(**kw):
        calls.append(kw.get("speed"))
        if kw.get("speed") == "fast":
            raise anthropic.RateLimitError("busy", response=httpx.Response(429, request=httpx.Request("POST", "https://x")),
                                           body=None)
        return _Stream(msg)

    class Client:
        def __init__(self, **kw):
            self.beta = SimpleNamespace(messages=SimpleNamespace(stream=stream))

    monkeypatch.setattr(anthropic, "Anthropic", Client)
    assert claude.chat_json("S", [{"role": "user", "content": "x"}], model="claude-opus-5-5", speed="fast") == "{}"
    assert calls == ["fast", None]


def test_image_block_is_a_base64_jpeg():
    assert claude.image_block("abc") == {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": "abc"}}
