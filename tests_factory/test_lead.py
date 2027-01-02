import json
from pathlib import Path

from factory import audit, lead, orchestrator, reviewer, state
from factory.agents.base import AgentResult
from factory.checks import Check

SPEC = json.loads((Path(state.__file__).with_name("mock") / "tasks/spec.json").read_text(encoding="utf-8"))


class StubLeadAgent:
    tool = "antigravity"
    model = "claude-opus-5-5-high"

    def __init__(self, reply_text, status="ok"):
        self.reply_text = reply_text
        self.status = status
        self.prompts = []

    def run(self, prompt, workdir, timeout=240):
        self.prompts.append(prompt)
        return AgentResult(self.status, self.reply_text, "", {"total_tokens": 120}, 2.5, model=self.model)


def test_lead_advise_parse_chuan_va_fallback_khi_json_loi(tmp_path):
    run = state.Run.create(tmp_path, "mock", "App")
    run.set_spec(SPEC)
    run.approve()
    feat = SPEC["features"][0]

    good_json = json.dumps({
        "action": "fix_test",
        "diagnosis": "Bài test kiểm tra sai mã lỗi 400 thay vì 404 theo hợp đồng.",
        "advice": "Sửa bài test api.test.ts để mong đợi 404 theo tiêu chí A4.",
    }, ensure_ascii=False)
    res = lead.advise(run, feat, StubLeadAgent(good_json), last_log="AssertionError: expected 400 got 404")
    assert res.action == "fix_test" and res.status == "ok" and "404" in res.advice
    assert audit.read(run)[-1]["step"] == "lead" and audit.read(run)[-1]["decision"] == "fix_test"

    # Khi model trả về văn bản hỏng -> fallback an toàn về ask_human, không ném lỗi
    bad = lead.advise(run, feat, StubLeadAgent("không phải json"))
    assert bad.action == "ask_human" and bad.status == "error"


def test_lead_fix_test_tu_cuu_trong_orchestrator(tmp_path):
    run = state.Run.create(tmp_path, "mock", "App")
    run.set_spec(SPEC)
    run.approve()
    from tests_factory.test_parallel import SlowConcurrentWorker

    worker = SlowConcurrentWorker("agy-claude", "3p", delay=0.01)
    test_fixed = [False]

    def checks(app, feature=None, tests=None, done=(), fresh=False):
        if feature == "tasks":
            return [Check("e2e", True, 0.1, "")] if test_fixed[0] else [Check("acceptance_tasks", False, 0.1, "test sai hợp đồng")]
        return [Check("e2e", True, 0.1, "")]

    def check_tests(app, folder, feature, **kw):
        if any("Lead" in p[2] or "kỹ sư trưởng" in p[2] for p in worker.prompts if p[0] == "tester"):
            test_fixed[0] = True
        return [Check("test_red", True, 0.1, "")]

    def fake_lead(r, feat, agent, *, last_log="", work_folder=None):
        return lead.LeadAdvice("fix_test", "Test viết sai tiêu chí A2", "Sửa assertion trong api.test.ts")

    orchestrator.build(
        run, worker, checks=checks, check_tests=check_tests, install=lambda app: None,
        parallel=False, prepack=False, lead_advisor=fake_lead,
    )
    loaded = state.Run.load(tmp_path, run.id)
    assert loaded.data["status"] == "needs_review" and test_fixed[0] is True


def test_reviewer_high_findings(tmp_path):
    run = state.Run.create(tmp_path, "mock", "App")
    run.set_spec(SPEC)
    run.approve()
    app = run.folder / "app"
    (app / "api/src/features").mkdir(parents=True)
    (app / "api/src/features/tasks.ts").write_text("export const x = 1;\n", encoding="utf-8")
    digest = reviewer._digest(SPEC["features"][0], reviewer._files(run, "tasks"))
    state.write_json(run.folder / "review.json", {
        "tasks": {
            "digest": digest, "tool": "gemini", "model": "m", "dropped": 0,
            "findings": [
                {"severity": "low", "file": "api/src/features/tasks.ts", "line": 1, "quote": "x = 1", "problem": "nhẹ", "suggestion": "sửa"},
                {"severity": "high", "file": "api/src/features/tasks.ts", "line": 1, "quote": "x = 1", "problem": "lỗi quyền", "suggestion": "kiểm tra userId"},
            ],
        }
    })
    highs = reviewer.high_findings(run)
    assert list(highs) == ["tasks"] and len(highs["tasks"]) == 1 and highs["tasks"][0]["problem"] == "lỗi quyền"
