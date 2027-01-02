import json

import pytest

from factory import audit, cli, state
from src.runner.base import RunnerError


@pytest.fixture
def factory(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "RUNS", tmp_path / "runs")

    def call(*args):
        code = cli.main(list(args))
        return code, capsys.readouterr().out

    call.runs = lambda: [state.Run.load(tmp_path / "runs", p.name) for p in sorted((tmp_path / "runs").glob("2*"))]
    return call


def new(factory, *more):
    code, out = factory("new", "--request", "App quản lý công việc", "--agent", "mock", *more)
    return code, out, factory.runs()[-1]


def test_new_in_dac_ta_va_cho_duyet(factory):
    code, out, run = new(factory)
    assert code == 0 and "Việc của tôi" in out and "MOCK" in out and run.id in out
    assert run.data["status"] == "needs_approval" and run.data["calls"]["analyst"] == 1
    assert json.loads((run.folder / "spec.json").read_text(encoding="utf-8"))["app_name"] == "Việc của tôi"


@pytest.mark.parametrize("request_text", ["App công việc, mật khẩu của tôi là Abc12345!", "  "])
def test_blocked_thi_khong_goi_model(factory, monkeypatch, request_text):
    monkeypatch.setattr(cli, "analyst_runners", lambda agent: pytest.fail("không được gọi model"))
    code, out = factory("new", "--request", request_text, "--yes")
    [run] = factory.runs()
    assert code == 1 and run.data["status"] == "stopped" and run.data["calls"] == {"analyst": 0, "antigravity": 0}
    for file in run.folder.iterdir():
        assert "Abc12345" not in file.read_text(encoding="utf-8")
    assert "Abc12345" not in out


def test_goi_that_can_yes(factory, monkeypatch):
    monkeypatch.setattr(cli, "analyst_runners", lambda agent: pytest.fail("không được gọi model"))
    code, out = factory("new", "--request", "App quản lý công việc")
    assert code == 0 and "tối đa 8 lần" in out and "--yes" in out and factory.runs() == []
    assert "tối đa 6 lần" in factory("new", "--request", "App quản lý công việc", "--no-ask")[1]


def test_agent_phan_tich_loi(factory, monkeypatch):
    class Broken:
        tool = model = "gemini"

        def generate(self, prompt):
            raise RunnerError("HTTP 429")

    monkeypatch.setattr(cli, "analyst_runners", lambda agent: [Broken()])
    code, out = factory("new", "--request", "App", "--yes")
    [run] = factory.runs()
    assert code == 1 and "HTTP 429" in out and run.data["status"] == "stopped" and run.data["calls"]["analyst"] == 1
    assert run.data["calls"]["ask"] == 1  # không hỏi được thì vẫn viết đặc tả


# ── Hỏi lại trước khi viết đặc tả ───────────────────────────────────────

@pytest.fixture
def asked(factory):
    code, out = factory("new", "--request", "App quản lý công việc, hãy hỏi lại tôi", "--agent", "mock")
    [run] = factory.runs()
    assert code == 0 and run.data["status"] == "needs_answers" and run.data["calls"]["analyst"] == 0
    assert out.count("--answer") == 2 and "ai xem được" in out
    return run


def test_yeu_cau_du_ro_thi_khong_hoi(factory):
    run = new(factory)[2]
    line = next(x for x in cli.audit.read(run) if x["step"] == "ask")
    assert run.data["status"] == "needs_approval" and line["status"] == "ok" and line["reason"] == "0 câu hỏi"
    assert factory("new", "--request", "App, hãy hỏi lại tôi", "--agent", "mock", "--no-ask")[0] == 0
    assert "ask" not in factory.runs()[-1].data["calls"]


def test_tra_loi_duoc_dua_vao_yeu_cau(factory, asked, monkeypatch):
    prompts = []

    class Spy(cli.MockAnalyst):
        def generate(self, prompt):
            prompts.append(prompt)
            return super().generate(prompt)

    monkeypatch.setattr(cli, "analyst_runners", lambda agent: [Spy()])
    code, _ = factory("answer", asked.id, "--answer", "Mọi người", "--answer", "", "--yes")
    run = factory.runs()[0]
    assert code == 0 and run.data["status"] == "needs_approval" and run.data["answers"] == ["Mọi người", ""]
    assert "ai xem được dữ liệu? Mọi người" in prompts[0] and "tự quyết định" in prompts[0]
    prompts.clear()
    factory("revise", run.id, "--note", "Thêm hạn chót")  # sửa đặc tả vẫn nhớ câu trả lời
    assert "ai xem được dữ liệu? Mọi người" in prompts[0]
    assert factory("answer", run.id, "--answer", "a", "--answer", "b")[0] == 2


@pytest.mark.parametrize("answers", ['["a"]', '["a", 1]', "x", '{"a": 1}', '["a", "' + "b" * 501 + '"]'])
def test_tra_loi_sai_dang(factory, asked, answers):
    assert factory("answer", asked.id, "--answers-json", answers, "--yes")[0] == 2
    assert factory.runs()[0].data == asked.data


def test_tra_loi_bi_chan(factory, asked):
    code, out = factory("answer", asked.id, "--answer", "mật khẩu của tôi là Abc12345!", "--answer", "", "--yes")
    assert code == 1 and "Abc12345" not in out and factory.runs()[0].data == asked.data


# ── Đợi hạn mức hồi ─────────────────────────────────────────────────────

@pytest.mark.parametrize("more,paused,again,builds", [
    (["--wait"], 1, True, 2), ([], 1, True, 1), (["--wait"], 99, True, 4), (["--wait"], 1, False, 1)])
def test_doi_han_muc_roi_tu_chay_tiep(factory, monkeypatch, more, paused, again, builds):
    done = []

    def build(run, agent):
        done.append(1)
        for feature in run.data["features"]:
            feature["status"] = "done"
        run.data["paused_by"] = "quota" if len(done) <= paused else None
        run.set("paused" if len(done) <= paused else "needs_review", "")

    monkeypatch.setattr(cli, "build", build)
    monkeypatch.setattr(cli, "_review", lambda run: None)
    monkeypatch.setattr(cli.waiting, "wait", lambda run, agent: again)
    run = new(factory)[2]
    assert "tự chạy tiếp" in factory("approve", run.id, "--wait")[1]
    code, _ = factory("approve", run.id, "--yes", *more)
    assert len(done) == builds and code == (0 if factory.runs()[0].data["status"] == "needs_review" else 1)


def test_loi_khac_thi_khong_doi(factory, monkeypatch):
    def build(run, agent):
        run.data["paused_by"] = "error"
        run.set("paused", "Lỗi mạng")
    monkeypatch.setattr(cli, "build", build)
    monkeypatch.setattr(cli.waiting, "wait", lambda *a: pytest.fail("không phải hết hạn mức"))
    assert factory("approve", new(factory)[2].id, "--yes", "--wait")[0] == 1


def test_revise_ra_dac_ta_moi(factory):
    run = new(factory)[2]
    code, out = factory("revise", run.id, "--note", "Thêm hạn chót")
    run = factory.runs()[0]
    assert code == 0 and run.data["spec_version"] == 2 and run.data["calls"]["analyst"] == 2 and "MOCK" in out


def test_revise_blocked_giu_nguyen_moi_thu(factory):
    run = new(factory)[2]
    code, _ = factory("revise", run.id, "--note", "mật khẩu của tôi là Abc12345!")
    assert code == 1 and factory.runs()[0].data == run.data


def test_approve_khong_yes_chi_xem_truoc(factory, monkeypatch):
    run = new(factory)[2]
    monkeypatch.setattr(cli, "build", lambda *a, **k: pytest.fail("không được chạy"))
    code, out = factory("approve", run.id)
    assert code == 0 and "6" in out and "--yes" in out and factory.runs()[0].data["status"] == "needs_approval"


def test_status(factory):
    run = new(factory)[2]
    code, out = factory("status", run.id)
    assert code == 0 and "chờ duyệt đặc tả" in out and "MOCK" in out
    assert factory("status", "20200101-000000")[0] == 2


def test_chi_mot_chuong_trinh_goi_model(factory, tmp_path):
    with state.only_one(tmp_path / "runs"):
        assert factory("new", "--request", "App", "--agent", "mock")[0] == 2


# ── Sau khi duyệt ───────────────────────────────────────────────────────

@pytest.fixture
def built(factory, monkeypatch):
    """build giả: mọi chức năng xong ngay."""
    calls = []

    def build(run, agent):
        calls.append(agent and agent.tool)
        for feature in run.data["features"]:
            feature["status"] = "done"
        run.set("needs_review")

    monkeypatch.setattr(cli, "build", build)
    run = new(factory)[2]
    factory.calls = calls
    return run


def test_approve_roi_accept(factory, built):
    code, out = factory("approve", built.id, "--yes")
    assert code == 0 and factory.calls == ["mock"] and "start" in out and "MOCK" in out
    assert factory("accept", built.id)[0] == 0 and factory.runs()[0].data["status"] == "accepted"


def test_sua_tay_dac_ta_thi_khong_duyet_duoc(factory, built):
    path = built.folder / "spec.json"
    path.write_text(path.read_text(encoding="utf-8").replace("Việc của tôi", "Khác"), encoding="utf-8")
    for args in ((), ("--yes",)):
        code, out = factory("approve", built.id, *args)
        assert code == 2 and "revise" in out
    assert factory.calls == []


@pytest.mark.parametrize("status,allowed", [
    ("needs_approval", {"approve", "revise"}), ("building", {"resume", "revise"}), ("paused", {"resume", "revise"}),
    ("failed", {"resume", "revise"}), ("needs_review", {"accept", "start", "revise"}), ("accepted", {"start", "revise"}), ("stopped", set()),
])
def test_lenh_dung_sai_trang_thai(factory, built, monkeypatch, status, allowed):
    monkeypatch.setattr(cli, "serve", lambda run, port: 0)
    for command in ("approve", "resume", "revise", "start", "accept"):
        run = factory.runs()[0]
        if status != "needs_approval" and not run.data["spec_hash"]:
            run.approve()
        if status == "needs_approval":
            run.data["spec_hash"] = None
        for feature in run.data["features"]:
            feature["status"] = "done"
        run.set(status)
        extra = ("--note", "x") if command == "revise" else ()
        code, out = factory(command, run.id, *extra)
        assert (code == 0) is (command in allowed), (command, out)


def test_khong_accept_khi_con_chuc_nang_chua_xong(factory, built):
    built.approve()
    built.set("needs_review")
    assert factory("accept", built.id)[0] == 2


def test_resume(factory, built, monkeypatch):
    built.approve()
    [feature] = built.data["features"]
    feature.update(coder_calls=3, tester_calls=1, tests_hash="x")
    built.set("paused", "Hết hạn mức")
    seen = []
    monkeypatch.setattr(cli, "build", lambda run, agent: seen.append(dict(run.data["features"][0])) or run.set("paused", "vẫn hết"))
    code, out = factory("resume", built.id)
    assert code == 0 and "tối đa 1 lần" in out and seen == []
    assert factory("resume", built.id, "--yes")[0] == 1 and seen[0]["coder_calls"] == 3
    run = factory.runs()[0]
    run.data["features"][0].update(status="failed", coder_calls=4)
    run.set("failed")
    assert "tối đa 4 lần" in factory("resume", run.id)[1]
    assert "tối đa 6 lần" in factory("resume", run.id, "--redo-tests")[1]
    factory("resume", run.id, "--yes")
    assert seen[1]["coder_calls"] == 0 and seen[1]["tests_hash"] == "x" and seen[1]["status"] == "pending"


def test_agent_that_chua_san_sang(factory, built, monkeypatch):
    built.data["agent"] = "real"
    built.save()
    monkeypatch.setattr(cli, "ready", lambda: None)
    assert factory("approve", built.id, "--yes")[0] == 2
    assert factory.runs()[0].data["status"] == "needs_approval" and factory.calls == []


def test_du_lieu_dung_thu_rieng_cho_moi_ban_dac_ta(built):
    args, env = cli.server(built, 3100)
    assert env["DATA_DIR"].endswith("v1") and env["PORT"] == "3100" and "--permission" in args
    assert any(a.startswith("--allow-fs-write=") and a.endswith("v1") for a in args)
    assert "--allow-child-process" not in args


def test_report(factory, built, tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "REPORTS", tmp_path / "reports")
    factory("approve", built.id, "--yes")
    code, out = factory("report", built.id, "--name", "thu")
    text = (tmp_path / "reports/thu.md").read_text(encoding="utf-8")
    assert code == 0 and "MOCK" in text and "App quản lý công việc" in text and "| tasks | done |" in text
    assert factory("report", built.id, "--name", "../x")[0] == 2


def test_revise_khong_gui_noi_dung_sua_tay(factory, built, monkeypatch):
    path = built.folder / "spec.json"
    trusted = path.read_text(encoding="utf-8")
    path.write_text(trusted.replace("Việc của tôi", "mật khẩu Abc12345!"), encoding="utf-8")
    seen = []
    real = cli.analyst.analyse
    monkeypatch.setattr(cli.analyst, "analyse", lambda *a, **k: seen.append(k) or real(*a, **k))
    assert factory("revise", built.id, "--note", "Thêm hạn chót")[0] == 0
    assert seen[0]["previous"]["app_name"] == "Việc của tôi" and seen[0]["note"] == "Thêm hạn chót"
    assert "Abc12345" in (built.folder / "spec.sua-tay.json").read_text(encoding="utf-8")


def test_xoa_spec_json_thi_quay_lai_ban_da_kiem_tra(factory, built):
    path = built.folder / "spec.json"
    trusted = path.read_text(encoding="utf-8")
    path.unlink()
    assert factory("approve", built.id)[0] == 0 and path.read_text(encoding="utf-8") == trusted


def test_ban_xem_truoc_cua_mock_ghi_ro_mock(factory, built):
    code, out = factory("approve", built.id)
    assert "MOCK" in out and "chạy thật" not in out
    built.approve()
    built.set("paused")
    code, out = factory("resume", built.id)
    assert "MOCK" in out and "chạy thật" not in out


@pytest.fixture
def shipped(built, monkeypatch):
    """App đã tới bước duyệt. start_fix giả, chỉ ghi lại yêu cầu."""
    built.approve()
    for feature in built.data["features"]:
        feature["status"] = "done"
    built.set("needs_review")
    built.fixes, built.proofs = [], []
    monkeypatch.setattr(cli, "start_fix", lambda run, name, note, proof=False: built.fixes.append((name, note)) or built.proofs.append(proof))
    return built


@pytest.mark.parametrize("note", ["mật khẩu của tôi là Abc12345!", "  "])
def test_fix_blocked_thi_khong_goi_agent(factory, shipped, note):
    code, out = factory("fix", shipped.id, "--feature", "tasks", "--note", note, "--yes")
    run = factory.runs()[0]
    assert code == 1 and "Abc12345" not in out and shipped.fixes == [] and factory.calls == []
    assert run.data == shipped.data and "Abc12345" not in (run.folder / "audit.jsonl").read_text(encoding="utf-8")


def test_fix(factory, shipped):
    code, out = factory("fix", shipped.id, "--feature", "tasks", "--note", "Nút to hơn")
    assert code == 0 and "tối đa 6 lần" in out and "test chứng minh" in out and "--yes" in out and shipped.fixes == []
    code, out = factory("fix", shipped.id, "--feature", "tasks", "--note", "Nút to hơn", "--yes")
    assert code == 0 and shipped.fixes == [("tasks", "Nút to hơn")] and factory.calls == ["mock"]
    assert shipped.proofs == [True]
    code, out = factory("fix", shipped.id, "--feature", "tasks", "--note", "Nút to hơn", "--no-proof")
    assert "tối đa 4 lần" in out and "tự xem" in out
    factory("fix", shipped.id, "--feature", "tasks", "--note", "Nút to hơn", "--no-proof", "--yes")
    assert shipped.proofs == [True, False]
    assert factory("fix", shipped.id, "--feature", "khac", "--note", "x")[0] == 2


@pytest.mark.parametrize("status", ["needs_approval", "building", "paused", "failed", "stopped"])
def test_fix_chi_dung_khi_app_da_dat(factory, shipped, status):
    shipped.set(status)
    assert factory("fix", shipped.id, "--feature", "tasks", "--note", "x", "--yes")[0] == 2 and shipped.fixes == []


def test_dang_fix_thi_phai_lam_xong_hoac_huy_truoc(factory, shipped):
    shipped.data["fix"] = {"feature": "tasks", "note": "x"}
    shipped.set("paused")
    assert "--cancel-fix" in factory("revise", shipped.id, "--note", "x")[1]
    assert "--cancel-fix" in factory("resume", shipped.id, "--redo-tests")[1]
    assert factory("resume", shipped.id)[0] == 0


def test_cancel_fix(factory, shipped, monkeypatch):
    monkeypatch.setattr(cli.reviewer, "review_run", lambda *a: pytest.fail("chưa được phép gọi model"))
    monkeypatch.setattr(cli, "cancel_fix", lambda run: shipped.fixes.append("cancel"))
    shipped.set("paused")
    assert factory("resume", shipped.id, "--cancel-fix", "--yes")[0] == 2 and shipped.fixes == []
    shipped.data["fix"] = {"feature": "tasks", "note": "x"}
    shipped.save()
    code, out = factory("resume", shipped.id, "--cancel-fix")
    assert code == 0 and shipped.fixes == ["cancel"] and factory.calls == [None] and "chưa review" in out


def test_du_lieu_dung_thu_moi_khi_bang_doi(built):
    built.data["data_fix"] = 2
    assert cli.server(built, 3100)[1]["DATA_DIR"].endswith("v1-sua2")


def test_stats(factory, built, tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "REPORTS", tmp_path / "reports")
    code, out = factory("stats", built.id, "--name", "tong-hop")
    assert code == 0 and "chưa có" in (tmp_path / "reports/tong-hop.md").read_text(encoding="utf-8")
    assert factory("stats", built.id, "--name", "../x")[0] == 2


def test_log_ghi_ly_do_runner_dau_loi(factory, monkeypatch):
    class Broken:
        tool = model = "gemini"

        def generate(self, prompt):
            raise RunnerError("HTTP 429")

    monkeypatch.setattr(cli, "analyst_runners", lambda agent: [Broken(), cli.MockAnalyst()])
    assert factory("new", "--request", "App", "--yes")[0] == 0
    line = cli.audit.read(factory.runs()[0])[-1]
    assert line["status"] == "ok" and "HTTP 429" in line["reason"]


def test_review_sau_khi_dat_va_sua_theo_phat_hien(factory, shipped, monkeypatch):
    seen = []
    monkeypatch.setattr(cli.reviewer, "review_run", lambda run, runners: seen.append(run.id))
    shipped.set("paused")
    code, out = factory("resume", shipped.id, "--yes")
    assert code == 0 and seen == [shipped.id] and "chưa review" in out
    monkeypatch.setattr(cli.reviewer, "note_from", lambda run, name, numbers: f"{name} {numbers}")
    assert factory("fix", shipped.id, "--feature", "tasks", "--finding", "1,3", "--yes")[0] == 0
    assert shipped.fixes == [("tasks", "tasks 1,3")]
    with pytest.raises(SystemExit):
        factory("fix", shipped.id, "--feature", "tasks")


def test_khong_review_khi_chua_dat(factory, built, monkeypatch):
    monkeypatch.setattr(cli.reviewer, "review_run", lambda *a: pytest.fail("chưa đạt thì không review"))
    monkeypatch.setattr(cli, "build", lambda run, agent: run.set("paused", "Hết hạn mức"))
    assert factory("approve", built.id, "--yes")[0] == 1


def test_xem_truoc_bao_ca_so_lan_review(factory, built):
    out = factory("approve", built.id)[1]
    assert "Antigravity tối đa 6 lần" in out and "Gemini tối đa 4 lần để review" in out


def test_xem_truoc_tinh_ca_chuc_nang_da_xong_ma_chua_review(factory, built):
    built.approve()
    for feature in built.data["features"]:
        feature["status"] = "done"
    built.set_spec(built.data["shown_spec"])
    out = factory("approve", built.id)[1]
    assert "Antigravity tối đa 0 lần" in out and "Gemini tối đa 4 lần để review" in out


def test_dac_ta_loi_thi_luu_ly_do_va_cau_tra_loi(factory, monkeypatch):
    class Bad:
        tool = model = "gemini"

        def generate(self, prompt):
            return cli.MockAnalyst().generate(prompt).__class__('{"app_name": "x"}')

    monkeypatch.setattr(cli, "analyst_runners", lambda agent: [Bad()])
    code, out = factory("new", "--request", "App", "--yes")
    [run] = factory.runs()
    assert code == 1 and "missing_field" in cli.audit.read(run)[-1]["reason"]
    saved = sorted((run.folder / "dac-ta-loi").iterdir())
    assert len(saved) == 3 and '{"app_name": "x"}' in saved[0].read_text(encoding="utf-8") and "required" in saved[0].read_text(encoding="utf-8")


def test_review_lai(factory, shipped, monkeypatch):
    seen = []
    monkeypatch.setattr(cli.reviewer, "review_run", lambda run, runners: seen.append(run.data["status"]))
    code, out = factory("review", shipped.id)
    assert code == 0 and "tối đa 4 lần" in out and seen == []
    assert factory("review", shipped.id, "--yes")[0] == 0 and seen == ["needs_review"]
    shipped.set("paused")
    assert factory("review", shipped.id, "--yes")[0] == 2


def test_chi_dung_mot_tool(monkeypatch):
    monkeypatch.setattr(cli, "get_runner", lambda tool: tool)
    assert cli.analyst_runners("real") == ["gemini", "groq"] and cli.analyst_runners("real", "groq") == ["groq"]


def test_review_chi_dung_gemini_va_thu_lai_mot_lan(monkeypatch):
    monkeypatch.setattr(cli, "get_runner", lambda tool: tool)
    assert cli.review_runners("real") == ["gemini", "gemini"] and len(cli.review_runners("mock")) == 1


def test_new_goi_agent_kien_truc_khi_co_nhieu_chuc_nang(factory):
    code, out = factory("new", "--request", "App góp ý nội bộ", "--agent", "mock")
    run = factory.runs()[0]
    assert code == 0 and "Thuộc về Góp ý" in out and run.data["calls"]["analyst"] == 2
    assert [x["step"] for x in audit.read(run)][-2:] == ["analyst", "architect"]


def test_app_tao_bang_bo_khung_cu(factory, shipped):
    (shipped.folder / "saved").mkdir(exist_ok=True)
    shipped.data["prepared"] = True
    shipped.save()
    for args in (["fix", shipped.id, "--feature", "tasks", "--note", "đổi màu", "--yes"], ["revise", shipped.id, "--note", "thêm bộ lọc", "--yes"]):
        code, out = factory(*args)
        assert code == 2 and "bộ khung cũ" in out
    shipped.data["fix"] = {"feature": "tasks", "note": "x"}
    shipped.set("paused")
    assert factory("resume", shipped.id, "--cancel-fix")[0] == 2
    assert state.Run.load(shipped.folder.parent, shipped.id).data["status"] == "paused"  # không đổi gì
