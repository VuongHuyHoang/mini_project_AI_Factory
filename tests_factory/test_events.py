import json
import sys
from pathlib import Path

import pytest

from factory.agents import antigravity, claude_code, events

FAKE = str(Path(__file__).with_name("fake_agy.py"))


@pytest.fixture(autouse=True)
def fake_project(tmp_path_factory, monkeypatch):
    root = tmp_path_factory.mktemp("du-an")
    (root / ".env").write_text("KEY=1")
    monkeypatch.setattr(antigravity, "ROOT", root)
    return root


def test_parse_antigravity_stream_events(tmp_path):
    state = events.StreamState()
    ev1 = events.parse_antigravity_line(json.dumps({
        "conversation_id": "c-123",
        "step_update": {"step_index": 1, "step_type": "tool", "tool_name": "edit_file",
                        "tool_info": {"parameters": {"Path": str(tmp_path / "api/src/features/posts.ts")}}, "state": "DONE"},
    }), state, tmp_path)
    assert ev1 and ev1.kind == "tool" and "posts.ts" in ev1.action and state.tools_done == 1 and state.session_id == "c-123"

    ev2 = events.parse_antigravity_line(json.dumps({
        "event": "result", "conversation_id": "c-123",
        "result": {"status": "SUCCESS", "response": "hoàn tất", "usage": {"total_tokens": 99}},
    }), state, tmp_path)
    assert ev2 and ev2.kind == "result" and state.done and state.response_text == "hoàn tất" and state.usage["total_tokens"] == 99


def test_parse_claude_code_stream_va_usage():
    state = events.StreamState()
    ev1 = events.parse_claude_code_line(json.dumps({
        "type": "assistant", "session_id": "s-999",
        "message": {"content": [{"type": "tool_use", "id": "t1", "name": "Edit", "input": {"file_path": "a.ts"}}]},
    }), state)
    assert ev1 and "a.ts" in ev1.action and state.session_id == "s-999" and state.tools_done == 1
    ev2 = events.parse_claude_code_line(json.dumps({
        "type": "result", "session_id": "s-999", "result": "xong", "usage": {"output_tokens": 50},
    }), state)
    assert ev2 and state.done and state.result_status == "SUCCESS" and state.response_text == "xong"

    parsed = claude_code.parse_usage("Current session: 25% used (resets 18:00)\nCurrent week (all models): 10% used (resets Mon)\n")
    assert parsed == [
        {"id": "claude-pro-5h", "remaining": 0.75, "reset": "18:00"},
        {"id": "claude-pro-weekly", "remaining": 0.9, "reset": "Mon"},
    ]


def test_antigravity_stream_gui_prompt_qua_stdin_vuot_32k_va_resume(tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_AGY", "ok")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-secret")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-openai")
    agent = antigravity.AntigravityAgent([sys.executable, FAKE], model="claude-sonnet-5-5-high", stream=True, name="agy-claude")
    assert agent.bucket == "3p"

    big_prompt = "X" * 45_000  # vượt xa trần 32.000 ký tự CLI của Windows nhưng đi qua stdin mượt mà
    seen_events = []
    tracker = events.LiveTracker(tmp_path, role="coder", feature="tasks", worker=agent.name, model=agent.model, min_interval=0)

    def on_ev(ev, st):
        seen_events.append(ev.action)
        tracker.update(ev, st)

    res = agent.run(big_prompt, tmp_path, timeout=30, on_event=on_ev)
    assert res.status == "ok" and res.session_id == "conv-001" and res.bucket == "3p" and res.worker == "agy-claude"
    data = json.loads(res.text)
    assert data["stdin"] == {"event": "user", "message": {"content": big_prompt}}
    assert "ANTHROPIC_API_KEY" not in data["env"] and "OPENAI_API_KEY" not in data["env"]
    assert "--input-format" in data["argv"] and "--output-format" in data["argv"] and "--disable-slash-commands" in data["argv"]
    assert any("tasks.ts" in a for a in seen_events)
    assert events.read_live(tmp_path) is not None

    # Resume đúng conversation_id + chế độ chỉ đọc --mode plan
    res2 = agent.run("sửa dòng 10", tmp_path, timeout=30, resume_id=res.session_id, read_only=True)
    assert res2.status == "ok" and res2.session_id == "conv-resumed"
    argv2 = json.loads(res2.text)["argv"]
    assert argv2[argv2.index("--conversation") + 1] == "conv-001"
    assert argv2[argv2.index("--mode") + 1] == "plan"


def test_antigravity_stream_cat_som_khi_treo_stall(tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_AGY", "stall")
    monkeypatch.setattr(antigravity, "GRACE", 1)
    agent = antigravity.AntigravityAgent([sys.executable, FAKE], stream=True)
    res = agent.run("x", tmp_path, timeout=30, stall_timeout=1.5)
    assert res.status == "timeout" and res.stalled is True and "im lặng" in res.text and res.seconds < 10
