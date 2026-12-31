import copy
import json
from pathlib import Path

import pytest

from factory import audit, orchestrator, state, tester, workspace
from factory.agents.base import AgentResult
from factory.checks import Check

SPEC = json.loads((Path(state.__file__).with_name("mock") / "tasks/spec.json").read_text(encoding="utf-8"))
GOOD = [Check("e2e", True, 1.0, "")]
BAD = [Check("api_tests", True, 1.0, ""), Check("e2e", False, 1.0, f"cần 404 ở {Path.home()}\\app")]
BAD_TESTS = [Check("test_red", False, 1.0, "A5 không báo lỗi")]


def two_features():
    spec = copy.deepcopy(SPEC)
    spec["features"].append(copy.deepcopy(spec["features"][0]) | {"name": "events", "title": "Sự kiện"})
    return spec


class FakeAgent:
    """Ghi file thật vào nơi làm việc. script là danh sách trạng thái hoặc hàm chạy với thư mục."""
    tool = model = "fake"

    def __init__(self, *script):
        self.script, self.calls, self.prompts, self.hidden = list(script), [], [], []

    def quota(self):
        return [{"id": "tuan", "remaining": 0.9}]

    def run(self, prompt, workdir, timeout=600, hidden=()):
        workdir = Path(workdir)
        role = "tester" if (workdir / "HOP_DONG.md").exists() else "coder"
        name = next(n for n in ("events", "tasks") if f"`{n}`" in prompt)
        self.calls.append((role, name))
        self.prompts.append(prompt)
        self.hidden.append([Path(p).name for p in hidden])
        files = tester.outputs(name) if role == "tester" else (f"api/src/features/{name}.ts", f"api/test/{name}.test.ts", f"client/app/(app)/{name}/index.tsx")
        for file in files:
            (workdir / file).parent.mkdir(parents=True, exist_ok=True)
            (workdir / file).write_text(f"{role} {name} lần {len(self.calls)}", encoding="utf-8")
        step = self.script.pop(0) if self.script else "ok"
        if callable(step):
            step = step(workdir) or "ok"
        return AgentResult(step, "xong", "", {"total_tokens": 7}, 1.0)


@pytest.fixture
def go(tmp_path):
    def start(agent, *results, spec=SPEC, tests=(), run=None, install=lambda app: None):
        if run is None:
            run = state.Run.create(tmp_path, "mock", "x")
            run.set_spec(spec)
            run.approve()
        queue, test_queue, seen = list(results), list(tests), []

        def checks(app, feature=None, tests=None, done=()):
            seen.append((feature, tuple(done)))
            return queue.pop(0) if feature and queue else GOOD

        def check_tests(app, folder, feature):
            return test_queue.pop(0) if test_queue else [Check("test_red", True, 1.0, "")]

        orchestrator.build(run, agent, checks=checks, check_tests=check_tests, install=install)
        return state.Run.load(tmp_path, run.id), seen
    return start


def text(run, path):
    return (run.folder / path).read_text(encoding="utf-8")


def feature(run, name="tasks"):
    return next(f for f in run.data["features"] if f["name"] == name)


def test_dat_ngay(go):
    agent = FakeAgent()
    run, seen = go(agent)
    assert run.data["status"] == "needs_review" and agent.calls == [("tester", "tasks"), ("coder", "tasks")]
    assert run.data["calls"]["antigravity"] == 2 and seen == [(None, ()), ("tasks", ()), (None, ())]
    assert text(run, "app/api/src/features/tasks.ts").startswith("coder")
    # Bản giao: có tên app, menu, bài test, không còn chức năng mẫu.
    assert "Việc của tôi" in text(run, "app/client/app.json") and "nav-tasks" in text(run, "app/client/src/nav.ts")
    assert "nav-notes" not in text(run, "app/client/src/nav.ts") and not (run.folder / "app/api/src/features/notes.ts").exists()
    assert text(run, "app/api/test/dac-ta-tasks.test.ts").startswith("tester")
    steps = [line["step"] for line in audit.read(run)]
    assert steps == ["tester", "test_checks", "coder", "checks", "release"]


def test_agent_khong_duoc_thay_bai_cua_nhau(go):
    agent = FakeAgent()
    go(agent)
    assert {"app", "saved", "tests", "failed", "work"} <= set(agent.hidden[0])
    assert {"tests", "tests-work", "saved", "failed", "app-logs", "work"} <= set(agent.hidden[1])
    assert "A1 | api" in agent.prompts[1] and "A1 | api" not in agent.prompts[0]  # hợp đồng của agent kiểm thử nằm trong file


def test_loi_roi_sua_duoc(go):
    agent = FakeAgent()
    run, _ = go(agent, BAD, GOOD)
    assert run.data["status"] == "needs_review" and len(agent.calls) == 3
    assert "cần 404" in agent.prompts[2] and "`e2e`" in agent.prompts[2] and str(Path.home()) not in agent.prompts[2]
    assert "lần 3" in text(run, "app/api/src/features/tasks.ts")


def test_loi_ca_4_lan(go):
    agent = FakeAgent()
    run, _ = go(agent, GOOD, BAD, BAD, BAD, BAD, spec=two_features())
    assert run.data["status"] == "failed" and agent.calls.count(("coder", "events")) == 4 and "events" in run.data["reason"]
    assert (run.folder / "app/api/src/features/tasks.ts").exists() and not (run.folder / "app/api/src/features/events.ts").exists()
    assert "lần 7" in text(run, "failed/events/api/src/features/events.ts")
    assert "nav-events" not in text(run, "app/client/src/nav.ts")
    assert [f["status"] for f in run.data["features"]] == ["done", "failed"]


def test_agent_kiem_thu_sai_hai_lan(go):
    agent = FakeAgent()
    run, _ = go(agent, tests=[BAD_TESTS, BAD_TESTS])
    assert run.data["status"] == "failed" and agent.calls == [("tester", "tasks")] * 2
    assert "A5 không báo lỗi" in agent.prompts[1]


@pytest.mark.parametrize("status", ["quota", "error"])
@pytest.mark.parametrize("role", ["tester", "coder"])
def test_het_han_muc_thi_tam_dung_va_khong_tinh_lan_sua(go, status, role):
    agent = FakeAgent(*(["ok"] if role == "coder" else []), status)
    run, _ = go(agent)
    assert run.data["status"] == "paused" and feature(run)[f"{role}_calls"] == 0
    assert run.data["calls"]["antigravity"] == len(agent.calls)
    again = FakeAgent()
    run, _ = go(again, run=run)
    assert run.data["status"] == "needs_review"
    assert again.calls == ([("tester", "tasks")] if role == "tester" else []) + [("coder", "tasks")]


def test_qua_gio_tinh_la_mot_lan_loi(go):
    agent = FakeAgent("ok", "timeout")
    run, seen = go(agent)
    assert run.data["status"] == "needs_review" and feature(run)["coder_calls"] == 2
    assert "quá thời gian" in agent.prompts[2] and len(seen) == 3


def test_sua_file_bi_khoa(go):
    def touch(folder):
        (folder / "api/src/auth.ts").write_text("bị sửa", encoding="utf-8")

    agent = FakeAgent("ok", touch)
    run, _ = go(agent)
    assert feature(run)["coder_calls"] == 2 and "api/src/auth.ts" in agent.prompts[2]
    assert text(run, "app/api/src/auth.ts") == (workspace.TEMPLATE / "api/src/auth.ts").read_text(encoding="utf-8")
    assert [x["locked"] for x in audit.read(run) if x["step"] == "checks"] == [["api/src/auth.ts"], []]


def test_file_du_an_bi_doi_thi_dung(go):
    agent = FakeAgent("ok", "unsafe")
    run, _ = go(agent)
    assert run.data["status"] == "paused" and "xong" in run.data["reason"] and len(agent.calls) == 2


def test_bi_ngat_giua_lan_goi(go, tmp_path):
    def crash(folder):
        (folder / "api/src/auth.ts").write_text("đang sửa dở", encoding="utf-8")
        raise KeyboardInterrupt

    agent = FakeAgent("ok", "ok", "ok", crash)
    with pytest.raises(KeyboardInterrupt):
        go(agent, spec=two_features())
    run = state.Run.load(tmp_path, next(p.name for p in tmp_path.iterdir()))
    assert run.data["calls"]["antigravity"] == 4 and run.data["status"] == "building"
    again = FakeAgent()
    run, _ = go(again, run=run)
    assert run.data["status"] == "needs_review" and again.calls == [("coder", "events")]
    assert run.data["calls"]["antigravity"] == 5 and feature(run, "events")["coder_calls"] == 2
    assert "đang sửa dở" not in text(run, "app/api/src/auth.ts")


def test_test_cua_chuc_nang_truoc_van_duoc_chay(go):
    _, seen = go(FakeAgent(), spec=two_features())
    assert ("events", ("tasks",)) in seen


def test_dac_ta_bi_sua_thi_khong_goi_agent(go, tmp_path):
    run = state.Run.create(tmp_path, "mock", "x")
    run.set_spec(SPEC)
    run.approve()
    (run.folder / "spec.json").write_text(json.dumps(SPEC | {"app_name": "Khác"}), encoding="utf-8")
    agent = FakeAgent()
    with pytest.raises(state.SpecChanged):
        go(agent, run=run)
    assert agent.calls == []


def test_bai_test_bi_doi_thi_dung(go):
    def change(folder):
        (folder.parent / "tests/tasks/api.test.ts").write_text("dễ hơn", encoding="utf-8")

    run, seen = go(FakeAgent("ok", change))
    assert run.data["status"] == "paused" and "Bài test" in run.data["reason"] and len(seen) == 1


def test_bo_khung_loi_thi_khong_goi_agent(go, tmp_path):
    run = state.Run.create(tmp_path, "mock", "x")
    run.set_spec(SPEC)
    run.approve()
    agent = FakeAgent()
    orchestrator.build(run, agent, checks=lambda *a, **k: BAD, check_tests=None, install=None)
    assert run.data["status"] == "paused" and agent.calls == []


def test_doi_dac_ta_chi_lam_lai_phan_bi_doi(go):
    run, _ = go(FakeAgent(), spec=two_features())
    spec = two_features()
    spec["features"][1]["description"] = "Đổi mô tả"
    run.set_spec(spec)
    run.approve()
    agent = FakeAgent()
    run, _ = go(agent, run=run)
    assert run.data["status"] == "needs_review" and agent.calls == [("tester", "events"), ("coder", "events")]
    assert "Đổi mô tả" in text(run, "app/client/src/nav.ts")


def test_bo_mot_chuc_nang(go):
    run, _ = go(FakeAgent(), spec=two_features())
    run.set_spec(SPEC)
    run.approve()
    agent = FakeAgent()
    run, _ = go(agent, run=run)
    assert agent.calls == [] and run.data["status"] == "needs_review"
    left = [p for p in (run.folder / "app").rglob("*") if "events" in p.name and "node_modules" not in p.parts]
    assert left == [] and "nav-events" not in text(run, "app/client/src/nav.ts")


def test_thu_lai_sau_khi_that_bai(go):
    run, _ = go(FakeAgent(), BAD, BAD, BAD, BAD)
    run.retry()
    agent = FakeAgent()
    done, _ = go(agent, run=run)
    assert done.data["status"] == "needs_review" and agent.calls == [("coder", "tasks")]

    run, _ = go(FakeAgent(), BAD, BAD, BAD, BAD)
    run.retry(redo_tests=True)
    agent = FakeAgent()
    go(agent, run=run)
    assert agent.calls == [("tester", "tasks"), ("coder", "tasks")]


# ── Lỗi tìm thấy khi review ─────────────────────────────────────────────

NO_NETWORK = [Check("install", False, 1.0, "ENOTFOUND")]


def test_cai_thu_vien_loi_thi_tam_dung_roi_kiem_tra_lai_code_da_co(go):
    agent = FakeAgent()
    run, _ = go(agent, NO_NETWORK)
    assert run.data["status"] == "paused" and "install" in run.data["reason"] and len(agent.calls) == 2
    again = FakeAgent()
    run, _ = go(again, run=run)
    assert run.data["status"] == "needs_review" and again.calls == []
    assert text(run, "app/api/src/features/tasks.ts") == "coder tasks lần 2"


def test_moi_truong_loi_khi_kiem_tra_bai_test(go):
    agent = FakeAgent()
    run, _ = go(agent, install=lambda app: NO_NETWORK[0])
    assert run.data["status"] == "paused" and agent.calls == [("tester", "tasks")]
    again = FakeAgent()
    run, _ = go(again, run=run, tests=[[Check("test_env", False, 1.0, "không mở được Edge")]])
    assert run.data["status"] == "paused" and again.calls == []
    again = FakeAgent()
    run, _ = go(again, run=run)
    assert run.data["status"] == "needs_review" and again.calls == [("coder", "tasks")]


def test_bi_ngat_luc_kiem_tra_lan_thu_4_thi_khong_mat_code(go, tmp_path):
    def crash(*args, **kwargs):
        raise KeyboardInterrupt

    run, _ = go(FakeAgent("ok", "quota"))
    results = [BAD, BAD, BAD]
    with pytest.raises(KeyboardInterrupt):
        orchestrator.build(run, FakeAgent(), install=lambda app: None, check_tests=None,
                           checks=lambda app, *a: GOOD if not a else results.pop(0) if results else crash())
    run = state.Run.load(tmp_path, run.id)
    assert feature(run)["coder_calls"] == 4
    again = FakeAgent()
    run, _ = go(again, run=run)
    assert run.data["status"] == "needs_review" and again.calls == []


def test_bi_ngat_khi_dang_sua_thi_lan_sau_van_co_code_va_log(go):
    def crash(folder):
        raise KeyboardInterrupt

    agent = FakeAgent("ok", "ok", "quota")
    run, _ = go(agent, BAD)
    seen = []
    again = FakeAgent(lambda folder: seen.append(sorted(p.name for p in (folder / "api/src/features").iterdir())))
    run, _ = go(again, run=run)
    assert "tasks.ts" in seen[0] and "cần 404" in again.prompts[0] and run.data["status"] == "needs_review"


def test_viet_lai_bai_test_thi_khong_con_bai_cu(go):
    run, _ = go(FakeAgent(), BAD, BAD, BAD, BAD)
    run.retry(redo_tests=True)
    seen = []

    class Lazy(FakeAgent):
        def run(self, prompt, workdir, timeout=600, hidden=()):
            if (Path(workdir) / "HOP_DONG.md").exists():
                seen.append((Path(workdir) / tester.outputs("tasks")[0]).exists())
            return super().run(prompt, workdir, timeout, hidden)

    go(Lazy(), run=run, tests=[BAD_TESTS])
    assert seen == [False, True]


def test_that_bai_lan_sau_khong_xoa_code_hong_da_luu(go):
    run, _ = go(FakeAgent(), BAD, BAD, BAD, BAD)
    run.retry(redo_tests=True)
    run, _ = go(FakeAgent(), run=run, tests=[BAD_TESTS, BAD_TESTS])
    assert run.data["status"] == "failed" and (run.folder / "failed/tasks/api/src/features/tasks.ts").is_file()


def test_bai_test_cua_chuc_nang_da_xong_bi_doi(go):
    run, _ = go(FakeAgent("ok", "ok", "ok", "quota"), spec=two_features())
    (run.folder / "tests/tasks/api.test.ts").write_text("dễ hơn", encoding="utf-8")
    for _ in range(2):
        agent = FakeAgent()
        run, _ = go(agent, run=run)
        assert run.data["status"] == "paused" and "--redo-tests" in run.data["reason"] and agent.calls == []
    assert [f["name"] for f in run.unfinished(redo_tests=True)] == ["tasks", "events"]
    run.retry(redo_tests=True)
    agent = FakeAgent()
    run, _ = go(agent, run=run)
    assert run.data["status"] == "needs_review" and len(agent.calls) == 4


def test_bai_test_bi_doi_truoc_ban_giao(go):
    run, _ = go(FakeAgent())
    (run.folder / "tests/tasks/web.spec.ts").write_text("dễ hơn", encoding="utf-8")
    run, seen = go(FakeAgent(), run=run)
    assert run.data["status"] == "paused" and seen == []
