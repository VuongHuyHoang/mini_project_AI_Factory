import json
import time
from datetime import datetime, timedelta, timezone

import pytest

from src import pipeline
from src.cli import main
from src.runner.base import RunnerError
from src.runner.mock_client import WRONG_CODE, MockRunner


class SpyRunner(MockRunner):
    def __init__(self, *args):
        super().__init__(*args)
        self.prompts = []

    def generate(self, prompt):
        self.prompts.append(prompt)
        return super().generate(prompt)


@pytest.fixture
def go(tmp_path):
    def _go(task="generate", request="Viết hàm tính discount", code="", scenario="ok"):
        runner = SpyRunner(task, scenario)
        log = tmp_path / "audit.jsonl"
        result = pipeline.run(task, request, code, runner=runner, log_path=log)
        lines = log.read_text(encoding="utf-8").splitlines()
        assert [json.loads(x) for x in lines] == [result.entry]
        return result.entry, runner, lines[0]
    return _go


@pytest.mark.parametrize("task, code", [("generate", ""), ("debug", WRONG_CODE), ("review", WRONG_CODE)])
def test_accept(go, task, code):
    entry, _, _ = go(task, code=code)
    assert entry["decision"] == "Accept"


@pytest.mark.parametrize("scenario, decision, retries, calls", [
    ("retry_ok", "Accept", 1, 2), ("bad_json", "Reject", 2, 3),
    ("wrong_logic", "Fix", 0, 1), ("unsafe", "Reject", 0, 1),
])
def test_scenarios(go, scenario, decision, retries, calls):
    entry, runner, _ = go(scenario=scenario)
    assert (entry["decision"], entry["retry_count"], runner.calls) == (decision, retries, calls)


def test_timestamp_is_vietnam_time(go):
    stamp = datetime.fromisoformat(go()[0]["timestamp"])
    assert stamp.utcoffset() == timedelta(hours=7)
    assert abs(datetime.now(timezone.utc) - stamp) < timedelta(minutes=1)


def test_blocked_never_calls_llm(go):
    entry, runner, line = go(request="Viết hàm discount, mật khẩu: matkhau123")
    assert runner.calls == 0 and entry["decision"] == "Reject"
    assert "matkhau123" not in line


def test_invalid_input_never_calls_llm(go):
    entry, runner, _ = go(task="deploy")
    assert runner.calls == 0 and entry["input_status"] == "invalid"


def test_redacted_value_not_sent_or_logged(go):
    entry, runner, line = go(request="Viết hàm discount, hỏi an@example.com")
    assert entry["redaction"]["status"] == "redacted"
    assert "[EMAIL]" in runner.prompts[0]
    assert "an@example.com" not in runner.prompts[0] + line


def test_api_failure_is_logged(tmp_path):
    class Broken:
        tool, model = "gemini", "test"

        def generate(self, prompt):
            time.sleep(0.05)
            raise RunnerError("timeout")
    entry = pipeline.run("generate", "discount", runner=Broken(), log_path=tmp_path / "a.jsonl").entry
    assert (entry["llm_called"], entry["json_status"], entry["decision"]) == (True, "not_run", "Reject")
    assert entry["usage"]["latency_ms"] >= 40


def test_cli_demo(tmp_path):
    log = tmp_path / "a.jsonl"
    assert main(["demo", "--log", str(log)]) == 0
    entries = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()]
    assert [e["redaction"]["status"] for e in entries] == ["safe", "redacted", "blocked"]
    assert [e["llm_called"] for e in entries] == [True, True, False]
