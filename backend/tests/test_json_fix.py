"""Fix with AI: Claude repairs a pasted design (Claude mocked). It never designs, never runs when the JSON is fine."""
import copy
import json
import re

import pytest
from fastapi.testclient import TestClient

from app import main
from app.config import get_settings
from app.providers import claude
from app.services import json_fix
from app.video import shotstack_template as st
from app.video import presets

API = TestClient(main.app)
AUTH = {"x-internal-secret": "internal-test"}


def good():
    return presets.get("royal-birthday")["movie"]


def _clip(m, track=0, i=0):
    return m["timeline"]["tracks"][track]["clips"][i]


def broken():
    m = good()
    m["output"] = {"format": "mp4", "size": {"width": 720, "height": 1280}}   # wrong canvas
    _clip(m)["start"] = "auto"                                                # every clip needs a number start
    _clip(m, 1)["transition"] = {"in": "zoomin"}                              # not a Shotstack transition
    return m


def repaired(m):
    m = copy.deepcopy(m)
    m["output"]["size"] = {"width": 1080, "height": 1920}
    _clip(m)["start"] = 0
    _clip(m, 1)["transition"] = {"in": "zoom"}
    return m


class _Db:
    def __init__(self):
        self.ai = []

    def table(self, name):
        db = self

        class Q:
            def insert(self, row):
                db.ai.append(row)
                return self

            def select(self, *a, **k):
                return self

            def eq(self, *a):
                return self

            def gte(self, *a):
                return self

            def execute(self):
                class R:
                    count = sum(1 for x in db.ai if x["kind"] == "movie")
                return R()
        return Q()


@pytest.fixture
def ai(monkeypatch):
    monkeypatch.setattr(get_settings(), "anthropic_api_key", "k")
    d = _Db()
    monkeypatch.setattr(json_fix, "db", lambda: d)
    calls: list[list[dict]] = []
    queue: list = []

    def chat(system, messages, **kw):
        calls.append(messages)
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item if isinstance(item, str) else json.dumps(item)

    monkeypatch.setattr(json_fix.claude, "chat_json", chat)
    d.calls, d.queue = calls, queue
    return d


def test_valid_json_costs_nothing_and_makes_no_call(ai):
    res = json_fix.fix(json.dumps(good()), photos_min=3, photos_max=4)
    assert res.errors == [] and not res.changed and not res.used_ai and not ai.calls and "already valid" in res.note


def test_errors_are_sent_to_claude_and_the_fix_is_checked_again(ai):
    ai.queue.append(repaired(broken()))
    res = json_fix.fix(json.dumps(broken()), photos_min=3, photos_max=4)
    assert res.errors == [] and res.changed and res.used_ai and res.movie["output"]["size"]["width"] == 1080
    prompt = ai.calls[0][0]["content"]
    assert "canvas must be 1080 x 1920" in prompt and "zoomin" in prompt and "'start'" in prompt
    assert [a["kind"] for a in ai.ai] == ["movie"] and ai.ai[0]["provider"] == "anthropic" and "Fixed with AI" in res.note


def test_text_that_is_not_json_is_repaired_too(ai):
    text = re.sub(r'("start": [\d.]+),', r"\1", json.dumps(good(), indent=1), count=1)  # a missing comma
    ai.queue.append("```json\n" + json.dumps(good()) + "\n```")
    res = json_fix.fix(text, photos_min=3, photos_max=4)
    assert res.errors == [] and res.changed and "not valid JSON" in ai.calls[0][0]["content"]


def test_second_attempt_sees_the_remaining_problems(ai):
    half = repaired(broken())
    _clip(half, 1)["transition"] = {"in": "zoomin"}  # still wrong after the first try
    ai.queue.extend([half, repaired(broken())])
    res = json_fix.fix(json.dumps(broken()), photos_min=3, photos_max=4)
    assert res.errors == [] and len(ai.calls) == 2 and "Still rejected" in ai.calls[1][-1]["content"] and len(ai.ai) == 2


def test_when_both_attempts_fail_the_best_one_is_returned_with_its_errors(ai):
    worse = copy.deepcopy(broken())
    _clip(worse, 2)["length"] = -2
    better = repaired(broken())
    _clip(better, 1)["transition"] = {"in": "zoomin"}
    ai.queue.extend([worse, better])
    res = json_fix.fix(json.dumps(broken()), photos_min=3, photos_max=4)
    assert res.errors and res.movie == better and res.used_ai


def test_unusable_replies_leave_the_original_alone(ai):
    ai.queue.extend(["not json at all", "[1, 2, 3]"])
    res = json_fix.fix(json.dumps(broken()), photos_min=3, photos_max=4)
    assert res.movie is None and res.errors and not res.changed and "unchanged" in res.note


def test_a_fix_cannot_add_insecure_links_or_redesign(ai):
    fixed = repaired(broken())
    m_track = fixed["timeline"]["tracks"][0]["clips"]
    m_track.append({"asset": {"type": "image", "src": "http://evil.example/x.png"}, "start": 0, "length": 1})
    ai.queue.extend([fixed, fixed])
    res = json_fix.fix(json.dumps(broken()), photos_min=3, photos_max=4)
    assert any("https" in e for e in res.errors)
    shrunk = repaired(broken())
    shrunk["timeline"]["tracks"] = shrunk["timeline"]["tracks"][:3] + shrunk["timeline"]["tracks"][-1:]
    ai.queue.extend([shrunk, shrunk])
    res2 = json_fix.fix(json.dumps(broken()), photos_min=1, photos_max=4)
    assert any("number of clips" in e for e in res2.errors)


def test_raw_studio_export_is_converted_to_placeholders(ai):
    raw = {"timeline": {"tracks": [{"clips": [
        {"asset": {"type": "text", "text": "Happy Birthday {{ NAME }}"}, "start": 0, "length": 3},
        {"asset": {"type": "image", "src": "https://stock.example/person.jpg"}, "start": 0, "length": 3, "fit": "cover"}]}]},
        "merge": [{"find": "NAME", "replace": "Priya"}], "output": {"format": "mp4", "size": {"width": 1080, "height": 1920}}}
    assert json_fix._validate(raw, 1, 3)  # merge field + no photo placeholder
    fixed = copy.deepcopy(raw)
    fixed.pop("merge")
    fixed["timeline"]["tracks"][0]["clips"][0]["asset"]["text"] = "Happy Birthday {{name}}"
    fixed["timeline"]["tracks"][0]["clips"][1]["asset"]["src"] = "{{photo_1}}"
    ai.queue.append(fixed)
    res = json_fix.fix(json.dumps(raw), photos_min=1, photos_max=3)
    assert res.errors == [] and res.movie["timeline"]["tracks"][0]["clips"][0]["asset"]["text"] == "Happy Birthday {{name}}"


def test_old_json2video_designs_and_missing_key_and_daily_cap_give_plain_messages(ai, monkeypatch):
    old = {"width": 1080, "height": 1920, "scenes": [{"duration": 99, "elements": [{"type": "image", "src": "{{photo_1}}"}]}]}
    with pytest.raises(RuntimeError, match="old JSON2Video design"):
        json_fix.fix(json.dumps(old), photos_min=1, photos_max=3)
    monkeypatch.setattr(get_settings(), "anthropic_api_key", "")
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        json_fix.fix(json.dumps(broken()), photos_min=3, photos_max=4)
    monkeypatch.setattr(get_settings(), "anthropic_api_key", "k")
    monkeypatch.setattr(get_settings(), "ai_fix_calls_per_day", 1)
    ai.ai.append({"kind": "movie"})
    with pytest.raises(RuntimeError, match="daily"):
        json_fix.fix(json.dumps(broken()), photos_min=3, photos_max=4)


def test_empty_and_huge_input_are_refused_without_a_call(ai):
    with pytest.raises(RuntimeError):
        json_fix.fix("   ")
    with pytest.raises(RuntimeError, match="too big"):
        json_fix.fix("x" * (json_fix.MAX_INPUT_CHARS + 1))
    assert not ai.calls


def test_claude_failure_is_logged_and_raised(ai):
    ai.queue.append(claude.ClaudeError("Claude failed (402): no credits"))
    with pytest.raises(claude.ClaudeError):
        json_fix.fix(json.dumps(broken()), photos_min=3, photos_max=4)
    assert ai.ai[0]["ok"] is False


def test_fix_endpoint_returns_a_readable_error_and_the_result(ai, monkeypatch):
    ai.queue.append(repaired(broken()))
    out = API.post("/internal/movie/fix", headers=AUTH, json={"movie": json.dumps(broken()), "photos_min": 3, "photos_max": 4}).json()
    assert out["error"] is None and out["errors"] == [] and out["changed"] and out["movie"]["output"]["size"]["width"] == 1080
    assert API.post("/internal/movie/fix", json={"movie": "x"}).status_code in (401, 403)
    monkeypatch.setattr(get_settings(), "anthropic_api_key", "")
    off = API.post("/internal/movie/fix", headers=AUTH, json={"movie": json.dumps(broken()), "photos_min": 3, "photos_max": 4}).json()
    assert off["movie"] is None and "ANTHROPIC_API_KEY" in off["error"]


def test_system_prompt_lists_the_rules_the_validator_enforces():
    s = json_fix.SYSTEM
    assert "{{photo_1}}" in s and "1080" in s and "merge" in s and "CHANGE AS LITTLE AS POSSIBLE" in s
    assert all(t in s for t in ("slideLeft", "fadeSlow", "zoomInSlow", "text-to-speech"))
    assert str(st.MAX_TRACKS) in s and str(st.MAX_CLIPS) in s
