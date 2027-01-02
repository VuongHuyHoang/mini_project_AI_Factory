import copy
import json
import itertools
import re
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


NUMBERS = itertools.count(1)


class FakeAgent:
    """Ghi file thật vào nơi làm việc. script là danh sách trạng thái hoặc hàm chạy với thư mục."""
    tool = model = "fake"

    def __init__(self, *script):
        self.number = next(NUMBERS)  # mỗi agent viết code khác nhau
        self.script, self.calls, self.prompts, self.hidden, self.contracts = list(script), [], [], [], []

    def quota(self):
        return [{"id": "tuan", "remaining": 0.9}]

    def run(self, prompt, workdir, timeout=600, hidden=()):
        workdir = Path(workdir)
        role = "tester" if (workdir / "HUONG_DAN_TEST.md").exists() else "coder"
        name = re.search(("quy định của" if role == "tester" else "Thêm") + r" chức năng `(\w+)`", prompt)[1]
        self.calls.append((role, name))
        self.prompts.append(prompt)
        self.contracts.append((workdir / "HOP_DONG.md").read_text(encoding="utf-8"))
        self.hidden.append([Path(p).name for p in hidden])
        files = tester.outputs(name) if role == "tester" else (f"api/src/features/{name}.ts", f"api/test/{name}.test.ts",
                                                                     f"client/src/parts/{name}.tsx" if name in ("comments", "votes") else f"client/app/(app)/{name}/index.tsx")
        for file in files:
            (workdir / file).parent.mkdir(parents=True, exist_ok=True)
            (workdir / file).write_text(f"{role} {name} lần {len(self.calls)}, agent {self.number}", encoding="utf-8")
        step = self.script.pop(0) if self.script else "ok"
        if callable(step):
            step = step(workdir) or "ok"
        return AgentResult(step, "xong", "", {"total_tokens": 7}, 1.0)


@pytest.fixture
def go(tmp_path):
    def start(agent, *results, spec=SPEC, tests=(), proofs=(), run=None, install=lambda app: None):
        if run is None:
            run = state.Run.create(tmp_path, "mock", "x")
            run.set_spec(spec)
            run.approve()
        queue, test_queue, proof_queue, seen = list(results), list(tests), list(proofs), []

        def checks(app, feature=None, tests=None, done=(), fresh=False):
            seen.append((feature, tuple(done)))
            return queue.pop(0) if feature and queue else GOOD

        def check_tests(app, folder, feature):
            return test_queue.pop(0) if test_queue else [Check("test_red", True, 1.0, "")]

        def check_proof(app, folder, feature, proof):
            assert (Path(app) / f"api/src/features/{feature['name']}.ts").is_file()  # chạy trên code hiện tại
            return proof_queue.pop(0) if proof_queue else [Check("proof_red", True, 1.0, "")]

        orchestrator.build(run, agent, checks=checks, check_tests=check_tests, check_proof=check_proof, install=install)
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
    assert steps == ["quota", "tester", "test_checks", "coder", "checks", "release"]


def test_agent_khong_duoc_thay_bai_cua_nhau(go):
    agent = FakeAgent()
    go(agent)
    assert {"app", "saved", "tests", "failed", "work", "good", "sua-tay", "review.json"} <= set(agent.hidden[0])
    assert {"tests", "tests-work", "saved", "failed", "app-logs", "work", "good", "sua-tay", "review.json"} <= set(agent.hidden[1])
    assert not any("A1 | api" in p for p in agent.prompts) and all("A1 | api" in c for c in agent.contracts)  # hợp đồng nằm trong file


def test_hop_dong_trong_app_dung_chuc_nang_va_khong_con_o_ban_giao(go):
    def tamper(workdir):
        (workdir / "HOP_DONG.md").write_text("tự đổi quy định", encoding="utf-8")
    agent = FakeAgent("ok", tamper)
    run, _ = go(agent, spec=two_features())
    assert run.data["status"] == "needs_review"
    # Sửa hợp đồng thì bị khôi phục và phải làm lại, lần sau đọc lại bản đúng.
    assert agent.calls == [("tester", "tasks"), ("coder", "tasks"), ("coder", "tasks"), ("tester", "events"), ("coder", "events")]
    assert "HOP_DONG.md" in agent.prompts[2] and agent.contracts[2] == agent.contracts[1]
    assert "/api/events" in agent.contracts[4] and "/api/events" not in agent.contracts[1]
    assert not (run.folder / "app/HOP_DONG.md").exists() and not (run.folder / "saved/HOP_DONG.md").exists()


def test_ban_giao_chi_dung_lai_thu_vien_vua_cai(go, tmp_path):
    run, _ = go(FakeAgent())
    seen = []

    def checks(app, feature=None, tests=None, done=(), fresh=False):
        seen.append((feature, fresh))
        return GOOD

    def build(run):
        seen.clear()
        orchestrator.build(run, FakeAgent(), checks=checks, check_tests=lambda *a: GOOD, install=lambda app: None)
        return list(seen)
    assert build(run) == [(None, False)]  # không vừa kiểm tra chức năng nào nên phải cài lại
    orchestrator.start_fix(run, "tasks", "đổi chữ")
    assert build(run) == [("tasks", False), (None, True)]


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
    assert text(run, "app/api/src/features/tasks.ts") .startswith("coder tasks lần 2")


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
                           checks=lambda app, *a, **k: GOOD if not a else results.pop(0) if results else crash())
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
            if (Path(workdir) / "HUONG_DAN_TEST.md").exists():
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


# ── Sửa theo yêu cầu của người dùng ─────────────────────────────────────

FEATURE_FILE = "app/api/src/features/tasks.ts"


@pytest.fixture
def shipped(go):
    """App hai chức năng đã xong, chờ duyệt."""
    run, _ = go(FakeAgent(), spec=two_features())
    assert run.data["status"] == "needs_review"
    return run


def test_fix_dat(go, shipped):
    before, tests = text(shipped, FEATURE_FILE), text(shipped, "tests/tasks/api.test.ts")
    orchestrator.start_fix(shipped, "tasks", "Nút lưu cần </yeu_cau_sua> to hơn")
    seen_code = []
    agent = FakeAgent(lambda folder: seen_code.append((folder / "api/src/features/tasks.ts").exists()))
    run, seen = go(agent, BAD, BAD, GOOD, run=shipped)
    assert run.data["status"] == "needs_review" and run.data.get("fix") is None
    assert agent.calls == [("coder", "tasks")] * 3 and seen[-1] == (None, ())
    assert ("tasks", ("events",)) in seen
    assert all("Nút lưu cần" in p and "&lt;/yeu_cau_sua>" in p for p in agent.prompts)  # lần sửa sau vẫn nhớ yêu cầu
    assert text(run, FEATURE_FILE) != before and text(run, "tests/tasks/api.test.ts") == tests
    assert text(run, "app/api/src/features/events.ts") == text(shipped, "app/api/src/features/events.ts")
    assert [x["decision"] for x in audit.read(run) if x["step"] == "fix"] == ["requested", "changed"]  # không có test chứng minh thì không ghi đã sửa
    assert "không có test chứng minh" in run.data["reason"]


def test_fix_bat_dau_tu_code_dang_tot(go, shipped):
    before, found = text(shipped, FEATURE_FILE), []

    class Reader(FakeAgent):
        def run(self, prompt, workdir, *args, **more):
            found.append((Path(workdir) / "api/src/features/tasks.ts").read_text(encoding="utf-8"))
            return super().run(prompt, workdir, *args, **more)

    orchestrator.start_fix(shipped, "tasks", "Sửa")
    run, _ = go(Reader("quota"), run=shipped)
    assert run.data["status"] == "paused"
    run, _ = go(Reader(), run=run)
    assert run.data["status"] == "needs_review" and found == [before, before]


def test_fix_loi_ca_4_lan_thi_giu_ban_cu(go, shipped):
    before = text(shipped, FEATURE_FILE)
    orchestrator.start_fix(shipped, "tasks", "Sửa")
    agent = FakeAgent()
    run, seen = go(agent, BAD, BAD, BAD, BAD, run=shipped)
    assert len(agent.calls) == 4 and run.data["status"] == "needs_review" and "giữ bản cũ" in run.data["reason"]
    assert text(run, FEATURE_FILE) == before and seen[-1] == (None, ()) and run.data.get("fix") is None
    assert "lần 4" in text(run, "failed/tasks/api/src/features/tasks.ts")
    assert all(f["status"] == "done" for f in run.data["features"])
    assert audit.read(run)[-2]["decision"] == "kept_old"


def test_fix_bi_tat_giua_chung_van_con_ban_cu(go, shipped, tmp_path):
    before = text(shipped, FEATURE_FILE)
    orchestrator.start_fix(shipped, "tasks", "Sửa")

    def killed(folder):
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        go(FakeAgent(killed), run=shipped)
    run = state.Run.load(tmp_path, shipped.id)
    assert text(run, "good/tasks/api/src/features/tasks.ts") == before
    agent = FakeAgent()
    orchestrator.cancel_fix(run)
    run, _ = go(agent, run=run)
    assert run.data["status"] == "needs_review" and agent.calls == [] and text(run, FEATURE_FILE) == before


def test_huy_fix_sau_khi_ban_giao_loi(go, shipped):
    before = text(shipped, FEATURE_FILE)
    orchestrator.start_fix(shipped, "tasks", "Sửa")

    def checks(app, feature=None, tests=None, done=(), fresh=False):
        return GOOD if feature else BAD

    orchestrator.build(shipped, FakeAgent(), checks=checks, check_tests=None, install=lambda app: None)
    assert shipped.data["status"] == "paused" and shipped.data["fix"]
    orchestrator.cancel_fix(shipped)
    run, _ = go(FakeAgent(), run=shipped)
    assert run.data["status"] == "needs_review" and text(run, FEATURE_FILE) == before


def test_fix_doi_bang_du_lieu_thi_dung_database_moi(go, shipped):
    def table(columns):
        return lambda folder: (folder / "api/src/features/tasks.ts").write_text(f"`CREATE TABLE IF NOT EXISTS tasks ({columns});`", encoding="utf-8") and None

    versions = []
    for columns in ("id", "id", "id, a"):
        orchestrator.start_fix(shipped, "tasks", "Sửa")
        shipped, _ = go(FakeAgent(table(columns)), run=shipped)
        versions.append(shipped.data.get("data_fix", 0))
    assert versions == [1, 1, 2]


def test_code_nguoi_dung_sua_tay_trong_app_duoc_cat_lai(go, shipped):
    run = shipped
    for number in (1, 2):
        for file in ("api/src/features/tasks.ts", "api/src/auth.ts", "api/src/moi.ts"):
            (run.folder / "app" / file).write_text(f"người dùng sửa lần {number}", encoding="utf-8")
        orchestrator.start_fix(run, "events", "Sửa")
        run, _ = go(FakeAgent(), run=run)
        assert run.data["status"] == "needs_review"
    kept = sorted((run.folder / "sua-tay").iterdir())
    assert len(kept) == 2
    for number, folder in enumerate(kept, 1):
        files = {p.relative_to(folder).as_posix(): p.read_text(encoding="utf-8") for p in folder.rglob("*") if p.is_file()}
        assert files == dict.fromkeys(("api/src/features/tasks.ts", "api/src/auth.ts", "api/src/moi.ts"), f"người dùng sửa lần {number}")


def test_khong_sua_tay_thi_khong_cat_gi(go, shipped):
    orchestrator.start_fix(shipped, "tasks", "Sửa")
    run, _ = go(FakeAgent("quota"), run=shipped)
    go(FakeAgent(), run=run)
    assert not (run.folder / "sua-tay").exists()


def test_huy_fix_thi_dung_lai_database_cu(go, shipped):
    def table(folder):
        (folder / "api/src/features/tasks.ts").write_text("`CREATE TABLE moi (id)`", encoding="utf-8")

    orchestrator.start_fix(shipped, "tasks", "Sửa")
    orchestrator.build(shipped, FakeAgent(table), checks=lambda app, feature=None, *a, **k: GOOD if feature else BAD,
                       check_tests=None, install=lambda app: None)
    assert shipped.data["data_fix"] == 1
    orchestrator.cancel_fix(shipped)
    assert shipped.data["data_fix"] == 0


def test_doi_code_khong_doi_bang(tmp_path):
    for name, tail in (("a", "một"), ("b", "hai")):
        file = tmp_path / name / "api/src/features/tasks.ts"
        file.parent.mkdir(parents=True)
        file.write_text(f"schema: `CREATE TABLE t (id)`, x = '{tail}';", encoding="utf-8")
    assert orchestrator._tables(tmp_path / "a", "tasks") == orchestrator._tables(tmp_path / "b", "tasks") != []


def test_bai_test_bi_doi_khi_dang_fix_thi_chi_dung_cach_lam_tiep(go, shipped):
    orchestrator.start_fix(shipped, "tasks", "Sửa")
    (shipped.folder / "tests/tasks/api.test.ts").write_text("đổi", encoding="utf-8")
    run, _ = go(FakeAgent(), run=shipped)
    assert run.data["status"] == "paused" and "--cancel-fix" in run.data["reason"] and "--redo-tests" in run.data["reason"]


def test_fix_khi_bai_test_da_bi_doi(go, shipped):
    (shipped.folder / "tests/tasks/api.test.ts").write_text("đổi", encoding="utf-8")
    with pytest.raises(state.RunError):
        orchestrator.start_fix(shipped, "tasks", "Sửa")
    assert shipped.data["status"] == "needs_review" and not shipped.data.get("fix")


# ── Test chứng minh cho yêu cầu sửa ─────────────────────────────────────

def proof(folder):
    """Agent kiểm thử viết một test chứng minh. Bài test chính trong nơi làm việc chỉ để đọc."""
    (folder / "api/test/tasks-sua-001.test.ts").write_text('test("S1: trả 200", x)', encoding="utf-8")


def decisions(run):
    return [x["decision"] for x in audit.read(run) if x["step"] == "fix"]


def test_sua_co_test_chung_minh(go, shipped, tmp_path):
    orchestrator.start_fix(shipped, "tasks", "Sai tổng", proof=True)
    agent = FakeAgent(proof)
    run, _ = go(agent, BAD, GOOD, run=shipped)
    assert agent.calls == [("tester", "tasks"), ("coder", "tasks"), ("coder", "tasks")]
    assert "Sai tổng" in agent.prompts[0] and all("- S1: trả 200" in p for p in agent.prompts[1:])
    assert decisions(run) == ["requested", "fixed"] and "S1: trả 200" in run.data["reason"]
    # Test được giữ lại để lỗi không quay lại, và được khóa như bài test chính.
    assert "S1" in text(run, "tests/tasks/sua-001.api.test.ts") and "S1" in text(run, "app/api/test/dac-ta-tasks-sua-001.test.ts")
    assert run.tests_changed() == []
    (run.folder / "tests/tasks/sua-001.api.test.ts").unlink()
    assert run.tests_changed() == ["tasks"]


def test_moi_yeu_cau_co_mot_test_rieng(go, shipped):
    def second(folder):
        (folder / "e2e/tasks-sua-002.spec.ts").write_text('test("S1: nút mới", x)', encoding="utf-8")
    for write in (proof, second):
        orchestrator.start_fix(shipped, "tasks", "Sửa", proof=True)
        shipped, _ = go(FakeAgent(write), run=shipped)
    assert {p.name for p in (shipped.folder / "tests/tasks").iterdir()} == {"api.test.ts", "web.spec.ts", "sua-001.api.test.ts", "sua-002.web.spec.ts"}
    assert (shipped.folder / "app/e2e/dac-ta-tasks-sua-002.spec.ts").is_file()


@pytest.mark.parametrize("failed,calls,word", [("proof_none", 1, "không viết test chứng minh: xong"), ("proof_red", 2, "đạt ngay với code hiện tại"), ("test_types_api", 2, "sau 2 lần viết")])
def test_khong_chung_minh_duoc_thi_khong_sua(go, shipped, failed, calls, word):
    before, tests = text(shipped, FEATURE_FILE), shipped.tests_hash("tasks")
    orchestrator.start_fix(shipped, "tasks", "Sửa", proof=True)
    agent, bad = FakeAgent(proof, proof), [Check(failed, False, 1.0, "x")]
    run, seen = go(agent, proofs=[bad, bad], run=shipped)
    assert agent.calls == [("tester", "tasks")] * calls and decisions(run) == ["requested", "kept_old"]
    assert run.data["status"] == "needs_review" and word in run.data["reason"] and "Chưa sửa" in run.data["reason"]
    assert text(run, FEATURE_FILE) == before and run.tests_hash("tasks") == tests and seen == [(None, ())]


@pytest.mark.parametrize("with_proof", [True, False])
def test_agent_khong_doi_gi_thi_khong_ghi_da_sua(go, shipped, with_proof):
    before = text(shipped, FEATURE_FILE)

    class Idle(FakeAgent):
        def run(self, prompt, workdir, *args, **more):
            if (Path(workdir) / "HUONG_DAN_TEST.md").exists():
                return super().run(prompt, workdir, *args, **more)
            self.calls.append(("coder", "tasks"))
            return AgentResult("ok", "Yêu cầu trái với hợp đồng")

    orchestrator.start_fix(shipped, "tasks", "Sửa", proof=with_proof)
    agent = Idle(proof)
    run, seen = go(agent, run=shipped)
    assert agent.calls[-1] == ("coder", "tasks") and len(agent.calls) == 1 + with_proof and seen == [(None, ())]
    assert decisions(run) == ["requested", "kept_old"] and "không đổi gì" in run.data["reason"] and "trái với hợp đồng" in run.data["reason"]
    assert text(run, FEATURE_FILE) == before and run.tests_changed() == [] and not checks_left(run)


def checks_left(run):
    return list((run.folder / "tests/tasks").glob("sua-*"))


def test_sua_khong_dat_hoac_bi_huy_thi_bo_test_chung_minh(go, shipped):
    tests = shipped.tests_hash("tasks")
    orchestrator.start_fix(shipped, "tasks", "Sửa", proof=True)
    run, _ = go(FakeAgent(proof), BAD, BAD, BAD, BAD, run=shipped)
    assert decisions(run)[-1] == "kept_old" and run.tests_hash("tasks") == tests and not checks_left(run)
    orchestrator.start_fix(run, "tasks", "Sửa", proof=True)
    run, _ = go(FakeAgent(proof, "quota"), run=run)
    assert run.data["status"] == "paused" and run.data["fix"]["proof"] == "ready" and checks_left(run)
    orchestrator.cancel_fix(run)
    assert run.tests_hash("tasks") == tests == feature(run)["tests_hash"] and not checks_left(run)


def test_ngat_khi_dang_viet_test_chung_minh_thi_lam_tiep(go, shipped):
    orchestrator.start_fix(shipped, "tasks", "Sửa", proof=True)
    run, _ = go(FakeAgent("quota"), run=shipped)
    assert run.data["status"] == "paused" and feature(run)["tester_calls"] == 0
    (run.folder / "tests/tasks/sua-001.api.test.ts").write_text("cất dở", encoding="utf-8")
    agent = FakeAgent(proof)
    run, _ = go(agent, run=run)
    assert agent.calls == [("tester", "tasks"), ("coder", "tasks")] and decisions(run)[-1] == "fixed"


@pytest.mark.parametrize("status,left,cause", [("quota", 0.5, "quota"), ("error", 0.0, "quota"), ("error", 0.5, "error")])
def test_ghi_nguyen_nhan_tam_dung(go, status, left, cause):
    agent = FakeAgent(status)
    agent.quota = lambda: [{"id": "gemini-5h", "remaining": left, "reset": None}]
    run, _ = go(agent)
    assert run.data["status"] == "paused" and run.data["paused_by"] == cause
    run, _ = go(FakeAgent(), run=run)
    assert run.data["paused_by"] is None


# ── Chức năng gắn vào chức năng khác ────────────────────────────────────

def related_spec():
    from tests_factory.test_workspace import related
    spec = copy.deepcopy(SPEC)
    spec["features"] = [{k: v for k, v in f.items() if k != "parent_feature"} for f in reversed(related())]
    return spec


def test_cha_lam_truoc_va_con_co_file_tam(go):
    seen_parts = {}

    def look(workdir):
        index = workdir / "client/src/parts/index.tsx"
        seen_parts[len(agent.calls)] = index.read_text(encoding="utf-8").count("import part")
    agent = FakeAgent("ok", look, "ok", look, "ok", look)
    run, seen = go(agent, spec=related_spec())
    assert run.data["status"] == "needs_review", run.data["reason"]
    assert [n for r, n in agent.calls if r == "coder"] == ["posts", "votes", "comments"]
    assert seen_parts == {2: 0, 4: 1, 6: 2}  # chỉ phần đã đạt và phần đang làm
    assert seen[-2] == ("comments", ("posts", "votes"))
    assert text(run, "app/client/src/parts/votes.tsx").startswith("coder") and "nav-votes" not in text(run, "app/client/src/nav.ts")
    assert not (run.folder / "app/HUONG_DAN_QUAN_HE.md").exists()


def test_cha_khong_dat_thi_khong_lam_con(go):
    agent = FakeAgent()
    run, _ = go(agent, BAD, BAD, BAD, BAD, spec=related_spec())
    assert run.data["status"] == "failed" and {n for _, n in agent.calls} == {"posts"}


def test_sua_cha_lam_hong_con_thi_giu_ban_cu(go):
    run, _ = go(FakeAgent(), spec=related_spec())
    before = text(run, "app/api/src/features/posts.ts")
    orchestrator.start_fix(run, "posts", "đổi màu")
    run, seen = go(FakeAgent(), BAD, BAD, BAD, BAD, run=run)
    assert run.data["status"] == "needs_review" and text(run, "app/api/src/features/posts.ts") == before
    assert seen[0] == ("posts", ("votes", "comments"))  # chạy lại cả bài test của chức năng con


def test_con_chua_dat_thi_khong_con_dau_vet_trong_app(go):
    run, _ = go(FakeAgent(), GOOD, BAD, BAD, BAD, BAD, spec=related_spec())
    assert run.data["status"] == "failed" and feature(run, "posts")["status"] == "done"
    assert "part0" not in text(run, "app/client/src/parts/index.tsx") and not (run.folder / "app/client/src/parts/votes.tsx").exists()


def test_doi_quyen_cua_cha_thi_con_phai_lam_lai(go):
    run, _ = go(FakeAgent(), spec=related_spec())
    spec = related_spec()
    next(f for f in spec["features"] if f["name"] == "posts")["admin_manages"] = False
    run.set_spec(spec)
    assert run.todo() == ["posts", "votes", "comments"]
