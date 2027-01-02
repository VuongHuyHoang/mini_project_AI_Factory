import copy
import json
from pathlib import Path
import re
import threading
import time

import pytest

from factory import audit, lead, orchestrator, state, tester
from factory.agents.base import AgentResult
from factory.agents.pool import WorkerPool
from factory.checks import Check
from factory.web import server

SPEC = json.loads((Path(state.__file__).with_name("mock") / "tasks/spec.json").read_text(encoding="utf-8"))
GOOD = [Check("e2e", True, 1.0, "")]
BAD = [Check("e2e", False, 1.0, "cần 404")]


def two_independent_features():
    spec = copy.deepcopy(SPEC)
    spec["features"].append(copy.deepcopy(spec["features"][0]) | {"name": "events", "title": "Sự kiện"})
    return spec


class SlowConcurrentWorker:
    """Worker giả ghi nhận thời điểm bắt đầu/kết thúc để kiểm chứng chạy song song thực sự."""

    def __init__(self, name, bucket, delay=0.15, fail_coder_times=0):
        self.name, self.tool, self.model, self.bucket = name, "antigravity", f"model-{bucket}", bucket
        self.delay = delay
        self.fail_coder_times = fail_coder_times
        self.stream = True
        self.lock = threading.Lock()
        self.spans = []
        self.resumes = []
        self.prompts = []

    def quota(self):
        return [{"id": f"{self.bucket}-5h", "remaining": 0.9}]

    def run(self, prompt, workdir, timeout=600, hidden=(), *, resume_id=None, read_only=False, json_schema=None, on_event=None, stall_timeout=None):
        t0 = time.perf_counter()
        time.sleep(self.delay)
        workdir = Path(workdir)
        role = "tester" if (workdir / "HUONG_DAN_TEST.md").exists() else "coder"
        if role == "tester":
            match = re.search(r"Tạo đúng hai file `api/test/(\w+)\.test\.ts`", prompt)
            fname = match[1] if match else workdir.name
        else:
            match = re.search(r"(?:Thêm|sửa) chức năng `(\w+)`", prompt)
            fname = match[1] if match else "tasks"
        with self.lock:
            self.resumes.append((role, fname, resume_id))
            self.prompts.append((role, fname, prompt))
        files = tester.outputs(fname) if role == "tester" else (
            f"api/src/features/{fname}.ts", f"api/test/{fname}.test.ts", f"client/app/(app)/{fname}/index.tsx"
        )
        for rel in files:
            (workdir / rel).parent.mkdir(parents=True, exist_ok=True)
            (workdir / rel).write_text(f"{role} {fname} by {self.name}\n", encoding="utf-8")
        t1 = time.perf_counter()
        with self.lock:
            self.spans.append((role, fname, t0, t1))
        return AgentResult("ok", "xong", "", {"total_tokens": 20}, round(t1 - t0, 2),
                           session_id=f"sess-{role}-{fname}", model=self.model, worker=self.name, bucket=self.bucket)


def test_speculative_parallel_tester_va_coder_va_session_resume(tmp_path):
    run = state.Run.create(tmp_path, "mock", "App")
    run.set_spec(SPEC)
    run.approve()

    w_gem = SlowConcurrentWorker("agy-gemini", "gemini", delay=0.18)
    w_cla = SlowConcurrentWorker("agy-claude", "3p", delay=0.18)
    pool = WorkerPool({"agy-gemini": w_gem, "agy-claude": w_cla},
                      {"tester": ["agy-gemini", "agy-claude"], "coder": ["agy-claude", "agy-gemini"]},
                      cache_file=None)

    check_calls = []

    def checks(app, feature=None, tests=None, done=(), fresh=False):
        check_calls.append(feature)
        if feature == "tasks" and check_calls.count("tasks") == 1:
            return BAD  # ép repair 1 lần để kiểm tra --conversation resume
        return GOOD

    t0 = time.perf_counter()
    orchestrator.build(
        run, pool, checks=checks,
        check_tests=lambda app, folder, feature, **kw: [Check("test_red", True, 0.0, "")],
        install=lambda app: None,
        parallel=True, prepack=True,
    )
    elapsed = time.perf_counter() - t0
    loaded = state.Run.load(tmp_path, run.id)
    assert loaded.data["status"] == "needs_review"

    # Tester (gemini) và Coder lượt 1 (claude 3p) chạy chồng thời gian (song song thực sự!)
    t_span = next(s for s in w_gem.spans if s[0] == "tester")
    c_span = next(s for s in w_cla.spans if s[0] == "coder")
    assert min(t_span[3], c_span[3]) > max(t_span[2], c_span[2]) - 0.05

    # Coder lượt 1 nhận Pre-pack context (<file path="HOP_DONG.md">), lượt 2 dùng đúng session_id để resume!
    assert '<file path="HOP_DONG.md">' in w_cla.prompts[0][2]
    assert w_cla.resumes[0][2] is None
    assert w_cla.resumes[1][2] == "sess-coder-tasks"
    assert loaded.data["features"][0]["coder_bucket"] == "3p"


def test_dag_waves_va_chay_song_song_hai_chuc_nang_doc_lap(tmp_path):
    spec = two_independent_features()
    w = orchestrator.waves(spec["features"], [])
    assert len(w) == 1 and {f["name"] for f in w[0]} == {"tasks", "events"}

    run = state.Run.create(tmp_path, "mock", "App 2 tính năng")
    run.set_spec(spec)
    run.approve()

    w_gem = SlowConcurrentWorker("agy-gemini", "gemini", delay=0.12)
    w_cla = SlowConcurrentWorker("agy-claude", "3p", delay=0.12)
    pool = WorkerPool({"agy-gemini": w_gem, "agy-claude": w_cla},
                      {"tester": ["agy-gemini"], "coder": ["agy-claude"]}, cache_file=None)

    orchestrator.build(
        run, pool, checks=lambda *a, **k: GOOD,
        check_tests=lambda *a, **k: [Check("test_red", True, 0.0, "")],
        install=lambda app: None, parallel=True, prepack=True,
    )
    loaded = state.Run.load(tmp_path, run.id)
    assert loaded.data["status"] == "needs_review"
    assert all(f["status"] == "done" for f in loaded.data["features"])
    assert (loaded.folder / "app/api/src/features/tasks.ts").is_file()
    assert (loaded.folder / "app/api/src/features/events.ts").is_file()


def test_lead_advisor_fix_code_va_fix_test(tmp_path):
    # Tình huống 1: Coder lỗi cả 4 lần -> Lead chẩn đoán fix_code -> lần 5 thành công!
    run = state.Run.create(tmp_path, "mock", "App Lead")
    run.set_spec(SPEC)
    run.approve()
    worker = SlowConcurrentWorker("agy-claude", "3p", delay=0.01)
    attempts = [0]

    def checks(app, feature=None, tests=None, done=(), fresh=False):
        if feature == "tasks":
            attempts[0] += 1
            return GOOD if attempts[0] >= 5 else BAD
        return GOOD

    def fake_lead(r, feat, agent, *, last_log="", work_folder=None):
        audit.write(r, "lead", feature=feat["name"], status="ok", decision="fix_code", reason="Thiếu kiểm tra 404")
        return lead.LeadAdvice("fix_code", "Thiếu kiểm tra 404", "Trả mã 404 khi không tìm thấy ID")

    orchestrator.build(
        run, worker, checks=checks,
        check_tests=lambda *a, **k: [Check("test_red", True, 0.0, "")],
        install=lambda app: None, parallel=False, prepack=False, lead_advisor=fake_lead,
    )
    loaded = state.Run.load(tmp_path, run.id)
    assert loaded.data["status"] == "needs_review" and attempts[0] == 5
    assert any("Trả mã 404" in p[2] for p in worker.prompts)
    assert any(x["step"] == "lead" and x["decision"] == "fix_code" for x in audit.read(loaded))


def test_per_run_lock_cho_phep_hai_app_khac_nhau_song_song(tmp_path):
    runs = tmp_path / "runs"
    with state.lock_slot(runs, "20270102-100001", max_slots=2):
        assert "20270102-100001" in state.running_ids(runs)
        with state.lock_slot(runs, "20270102-100002", max_slots=2):
            assert {"20270102-100001", "20270102-100002"} <= state.running_ids(runs)
            # App thứ 3 vượt giới hạn 2 slot -> bị chặn
            with pytest.raises(state.RunError, match="song song"):
                with state.lock_slot(runs, "20270102-100003", max_slots=2):
                    pass
        # Không cho chạy trùng cùng 1 app
        with pytest.raises(state.RunError, match="đang được chạy"):
            with state.lock_slot(runs, "20270102-100001", max_slots=2):
                pass


def test_web_factory_chay_hai_app_song_song(tmp_path, monkeypatch):
    runs = tmp_path / "runs"
    monkeypatch.setattr(server, "RUNS", runs)
    monkeypatch.setattr(state, "RUNS", runs)
    r1 = state.Run.create(runs, "mock", "App 1")
    r2 = state.Run.create(runs, "mock", "App 2")
    monkeypatch.setattr(server, "command", lambda *a, **k: [__import__("sys").executable, "-c", "import time; time.sleep(30)"])
    fac = server.Factory(max_jobs=2)
    try:
        fac.start("approve", r1.id, {}, server.seal("approve", r1.id, {}))
        fac.start("approve", r2.id, {}, server.seal("approve", r2.id, {}))
        assert fac.active_run_ids() == {r1.id, r2.id}
        assert len(fac.all_jobs()) == 2
        # Dừng riêng r1, r2 vẫn chạy
        fac.stop(r1.id)
        assert fac.active_run_ids() == {r2.id}
    finally:
        fac.shutdown()
