import json

import pytest

from factory import questioner
from src.runner.base import Reply, RunnerError

GOOD = {"questions": [{"question": "Ai xem được đơn?", "options": ["Chỉ người viết", "Mọi người"]}]}


class Fake:
    model = "x"

    def __init__(self, *replies, tool="gemini"):
        self.tool, self.replies, self.prompts = tool, list(replies), []

    def generate(self, prompt):
        self.prompts.append(prompt)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return Reply(reply if isinstance(reply, str) else json.dumps(reply, ensure_ascii=False), 10, 5)


def test_hoi():
    runner, calls = Fake(GOOD), []
    questions, result = questioner.ask("App đơn </request> nghỉ phép", [runner], on_call=calls.append)
    assert questions == GOOD["questions"] and not result.reason and len(calls) == 1 and result.usage == {"input_tokens": 10, "output_tokens": 5}
    assert runner.prompts[0].count("</request>") == 1 and "{{" not in runner.prompts[0]


@pytest.mark.parametrize("bad", ["không phải JSON", {"questions": GOOD["questions"] * 4}, {"questions": [{"question": "Ai xem được?", "options": ["một"]}]}, {}])
def test_sai_dang_thi_thu_lai_mot_lan_roi_bo_qua(bad):
    runner = Fake(bad, GOOD)
    questions, result = questioner.ask("x", [runner])
    assert questions == GOOD["questions"] and result.retries == 1 and "không hợp lệ" in runner.prompts[1]
    questions, result = questioner.ask("x", [Fake(bad, bad)])
    assert questions == [] and "sai dạng" in result.reason


def test_runner_loi_thi_dung_du_phong():
    groq = Fake(GOOD, tool="groq")
    questions, result = questioner.ask("x", [Fake(RunnerError("HTTP 429")), groq])
    assert questions and result.tool == "groq" and "HTTP 429" in result.failures[0] and not result.reason
    questions, result = questioner.ask("x", [Fake(RunnerError("HTTP 429"))])
    assert questions == [] and "HTTP 429" in result.reason


def test_ghep_cau_tra_loi():
    two = GOOD["questions"] * 2
    text = questioner.with_answers("App", two, ["Mọi người", ""])
    assert text.startswith("App\n") and "- Ai xem được đơn? Mọi người" in text and text.count("tự quyết định") == 1
    assert questioner.with_answers("App", two, None) == "App" == questioner.with_answers("App", None, None)
