import http.client
import json
import sys
import threading
import time
from pathlib import Path

import pytest

from factory import audit, state
from factory.agents.mock import FOLDER, MockAnalyst
from factory.web import guide, limits, server, view
from factory.web.plain import plain
from factory.web.progress import progress


@pytest.fixture
def runs(tmp_path, monkeypatch):
    for module in (server, view):
        monkeypatch.setattr(module, "RUNS", tmp_path)
    return tmp_path


@pytest.fixture
def run(runs):
    run = state.Run.create(runs, "mock", "App quản lý công việc")
    run.set_spec(json.loads(MockAnalyst().generate("").text))
    return run


@pytest.fixture
def web(runs):
    site = server.make_server(0)
    threading.Thread(target=site.serve_forever, daemon=True).start()
    port = site.server_address[1]

    def call(method, path, body=None, **headers):
        link = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
        base = {"Host": f"127.0.0.1:{port}"} | ({"X-Factory": "1"} if method == "POST" else {})
        link.request(method, path, json.dumps(body) if body is not None else None, base | {k.replace("_", "-"): v for k, v in headers.items()})
        reply = link.getresponse()
        data = reply.read()
        link.close()
        return reply.status, json.loads(data) if reply.headers["Content-Type"].startswith("application/json") else data

    call.factory, call.port = site.RequestHandlerClass.factory, port
    yield call
    call.factory.stop()
    call.factory.close()
    site.shutdown()
    site.server_close()


# ── Hỏi lại, đợi hạn mức, test chứng minh ──────────────────────────────

def test_cau_hoi_hien_tren_trang(web, runs):
    asked = state.Run.create(runs, "mock", "App, hỏi lại tôi")
    asked.data["questions"] = [{"question": "Ai xem được?", "options": ["Tôi", "Mọi người"]}]
    asked.set("needs_answers")
    found = web("GET", f"/api/runs/{asked.id}")[1]
    assert found["state"] == "needs_answers" and found["questions"] == [{"question": "Ai xem được?", "options": ["Tôi", "Mọi người"], "answer": None}]
    status, seen = web("POST", "/api/preview", {"command": "answer", "run_id": asked.id, "options": {"answers-json": '["Tôi"]'}})
    assert status == 200 and "không gọi model" in seen["text"]
    asked.data["answers"] = [""]
    asked.save()
    assert web("GET", f"/api/runs/{asked.id}")[1]["questions"][0]["answer"] == ""


def test_dang_doi_han_muc(run, runs):
    run.approve()
    run.data["waiting_until"] = "2027-01-05T10:30:00+07:00"
    run.set("paused", "Hết hạn mức")
    job = {"running": True, "run_id": run.id, "command": "approve", "started": time.time()}
    found = view.detail(run.id, job, None)
    assert found["state"] == "running" and ":30" in found["progress"]["waiting"]
    assert all(c["state"] != "now" for f in found["line"]["features"] for c in f["cells"].values())
    assert view.detail(run.id, None, None)["state"] == "paused"  # bị tắt khi đang đợi
    with state.only_one(runs, run.id):
        assert view.detail(run.id, None, None)["state"] == "running"


def test_buoc_dang_lam_khi_can_test_chung_minh(run):
    run.approve()
    run.data.update(prepared=True, fix={"feature": "tasks", "note": "x", "proof": "needed"})
    run.data["features"][0].update(tests_hash="x")
    audit.write(run, "tester", feature="tasks", status="ok", seconds=5)
    audit.write(run, "fix", feature="tasks", decision="requested")
    cells = lambda: view._line(run, audit.read(run), "running")["features"][0]["cells"]
    assert cells()["tester"]["state"] == "now"
    run.data["fix"]["proof"] = "ready"
    assert cells()["coder"]["state"] == "now" and cells()["tester"]["seconds"] == 5
    audit.write(run, "tester", feature="tasks", status="ok", seconds=7)
    assert cells()["tester"]["seconds"] == 7


# ── Chặn truy cập ───────────────────────────────────────────────────────

def test_chi_nhan_yeu_cau_tu_trang_cua_minh(web, run):
    assert web("GET", "/")[0] == 200 and web("GET", "/api/state")[0] == 200
    assert web("GET", "/api/state", Host="evil.example")[0] == 403
    assert web("GET", "/api/state", Origin="https://evil.example")[0] == 403
    stop = {"command": "accept", "run_id": run.id}
    assert web("POST", "/api/quick", stop, X_Factory="0")[0] == 403
    assert web("POST", "/api/quick", stop, Origin="https://evil.example")[0] == 403
    assert web("POST", "/api/quick", stop, Host="evil.example")[0] == 403


@pytest.mark.parametrize("path", ["/../server.py", "/server.py", "/shots/20261231-000000/../state.jpg", "/shots/..%2f..%2fa/b.jpg", "/api/runs/..", "/api/runs/abc", "/api/khac"])
def test_duong_dan_la(web, path):
    assert web("GET", path)[0] == 404


@pytest.mark.parametrize("name,run_id,options", [
    ("start", "20261231-000000", {}), ("xoa", None, {}), ("approve", "--yes", {}), ("approve", "../x", {}), ("approve", None, {}),
    ("approve", "20261231-000000", {"yes": True}), ("fix", "20261231-000000", {"feature": ["a"]}), ("new", None, {"request": "a\0b"}),
    ("new", None, "x"), ("new", None, {"request": "x" * 30_000}),
])
def test_lenh_ngoai_danh_sach_bi_tu_choi(name, run_id, options):
    with pytest.raises(state.RunError):
        server.command(name, run_id, options)


def test_chu_cua_nguoi_dung_khong_thanh_tuy_chon():
    args = server.command("new", None, {"request": "--agent=mock --yes", "agent": "real"})
    assert args[3:] == ["new", "--request=--agent=mock --yes", "--agent=real"]
    assert server.command("approve", "20261231-000000", {}, yes=True)[-1] == "--yes"
    assert "--yes" not in server.command("shots", "20261231-000000", {}, yes=True) and "--yes" not in server.command("accept", "20261231-000000", {}, yes=True)
    assert server.command("resume", "20261231-000000", {"cancel-fix": True, "redo-tests": False})[-1] == "--cancel-fix"


# ── Dữ liệu ─────────────────────────────────────────────────────────────

def test_danh_sach_va_chi_tiet(web, run, runs):
    (runs / "20260101-000000").mkdir()  # thư mục hỏng không làm hỏng cả trang
    status, data = web("GET", "/api/state")
    assert status == 200 and [(r["name"], r["state"], r["mock"]) for r in data["runs"]] == [("Việc của tôi", "needs_approval", True)]
    assert [p["name"] for p in data["palettes"]][0] == "xanh-la" and data["job"] is None
    status, detail = web("GET", f"/api/runs/{run.id}")
    assert status == 200 and detail["spec"]["features"][0]["title"] and detail["reviews"] is None
    assert web("GET", "/api/runs/20200101-000000")[0] == 409


def test_bang_day_chuyen(run):
    run.approve()
    run.data["prepared"] = True
    run.save()
    [feature] = run.data["features"]
    name = feature["name"]
    checks = [{"name": "api_tests", "passed": False, "seconds": 2.5}, {"name": "files", "passed": True, "seconds": 0}]
    audit.write(run, "tester", feature=name, status="ok", seconds=60.0)
    audit.write(run, "test_checks", feature=name, decision="fail", checks=checks, reason="Lỗi")
    audit.write(run, "tester", feature=name, status="ok", seconds=30.0)
    job = {"running": True, "run_id": run.id, "command": "approve", "started": time.time() - 5}
    [row] = view.detail(run.id, job, None)["line"]["features"]
    assert row["cells"]["tester"] == {"state": "now", "times": 2, "seconds": 90, "note": "", "checks": []}
    assert row["cells"]["test_checks"]["state"] == "bad" and row["cells"]["coder"]["state"] == "none"
    feature.update(tests_hash="x", unchecked="code")
    run.save()
    detail = view.detail(run.id, job, None)
    assert detail["state"] == "running" and detail["line"]["features"][0]["cells"]["checks"]["state"] == "now" and detail["seconds"] == 92
    assert view.detail(run.id, None, None)["state"] == "interrupted"  # không ai giữ khóa
    with state.only_one(view.RUNS, "20260101-000000"):
        assert view.detail(run.id, None, None)["state"] == "interrupted"  # chương trình khác đang làm app khác
    with state.only_one(view.RUNS, run.id):
        assert view.detail(run.id, None, None)["state"] == "running"


def test_ket_qua_cu_khong_hien_cho_chuc_nang_lam_lai(run):
    run.approve()
    audit.write(run, "coder", feature="tasks", status="ok", seconds=1.0)
    spec = run.spec()
    spec["features"][0]["description"] = "Khác"
    run.set_spec(spec)
    run.approve()
    [row] = view.detail(run.id, None, None)["line"]["features"]
    assert row["cells"]["coder"] == {"state": "none"}


def test_dang_sua_thi_khong_hien_ket_qua_cua_ban_cu(run):
    run.approve()
    for step in ("tester", "coder", "review"):
        audit.write(run, step, feature="tasks", status="ok", seconds=1.0)
    audit.write(run, "shots", status="ok", seconds=1.0)
    audit.write(run, "fix", feature="tasks", decision="requested")
    run.data["fix"] = {"feature": "tasks", "note": "x"}
    run.save()
    line = view.detail(run.id, None, None)["line"]
    states = {step: cell["state"] for step, cell in line["features"][0]["cells"].items()}
    assert states == {"tester": "ok", "test_checks": "none", "coder": "none", "checks": "none", "review": "none"} and line["app"]["shots"]["state"] == "none"


def test_nhan_xet_hien_khi_app_da_dat(run):
    run.approve()
    run.set("needs_review")
    reviews = view.detail(run.id, None, None)["reviews"]
    assert reviews["code"] == [{"feature": "tasks", "title": json.loads((FOLDER / "spec.json").read_text(encoding="utf-8"))["features"][0]["title"], "findings": None}]
    assert reviews["ui"] is None


# ── Thao tác ────────────────────────────────────────────────────────────

def test_tom_tat_ban_xem_truoc():
    text = "# App\n- Dữ liệu\nPhải làm 1 chức năng: a. Sẽ gọi Antigravity tối đa 6 lần.\nĐây là bản xem trước, chưa gọi model. Thêm --yes để chạy thật."
    assert server.summary(text) == "Phải làm 1 chức năng: a. Sẽ gọi Antigravity tối đa 6 lần."
    assert server.summary(server.MOCK_NOTE + "\nSửa a.\nĐây là bản xem trước, chưa gọi agent giả. Thêm").startswith("Sửa a.\nApp này chạy thử")


def wait(factory):
    for _ in range(200):
        if not factory.job()["running"]:
            return factory.job()
        time.sleep(0.05)
    raise AssertionError("việc không dừng")


@pytest.fixture
def fake(monkeypatch):
    """Thay lệnh CLI bằng một đoạn Python."""
    def use(code):
        monkeypatch.setattr(server, "command", lambda *args, **kw: [sys.executable, "-c", code])
    return use


def test_xem_truoc_bi_chan_thi_bao_ly_do(web, fake):
    fake("import sys; sys.stdout.reconfigure(encoding='utf-8'); print('Dừng: có dữ liệu bị cấm'); sys.exit(1)")
    status, data = web("POST", "/api/preview", {"command": "new", "options": {"request": "x", "agent": "real"}})
    assert status == 409 and data["error"] == "Dừng: có dữ liệu bị cấm"


def test_chi_chay_dung_viec_da_xem_truoc(web, run, runs, fake):
    fake("print('ok')")
    other = state.Run.create(runs, "mock", "App khác")
    seen = web("POST", "/api/preview", {"command": "approve", "run_id": run.id})[1]["confirm"]
    for body in ({"command": "approve", "run_id": other.id, "confirm": seen}, {"command": "approve", "run_id": run.id},
                 {"command": "resume", "run_id": run.id, "confirm": seen}):
        status, data = web("POST", "/api/start", body)
        assert status == 409 and "Chưa chạy gì" in data["error"]
    run.set_color("tim")  # app đổi sau khi xem trước
    assert web("POST", "/api/start", {"command": "approve", "run_id": run.id, "confirm": seen})[0] == 409
    assert web.factory.job() is None


def test_xem_truoc_sua_dac_ta_cua_app_chay_thu_khong_doi_gi(web, run):
    before = (run.folder / "state.json").read_bytes()
    status, data = web("POST", "/api/preview", {"command": "revise", "run_id": run.id, "options": {"note": "thêm ghi chú"}})
    assert status == 200 and "không gọi model" in data["text"] and (run.folder / "state.json").read_bytes() == before


def test_dung_giua_luc_chup_thi_don_file_tam(web, run, fake):
    left = run.folder / "app" / server.shots.TARGET
    left.parent.mkdir(parents=True)
    left.write_text("x")
    fake("import time; time.sleep(60)")
    assert web("POST", "/api/start", {"command": "shots", "run_id": run.id})[0] == 200
    web("POST", "/api/stop", {})
    assert not left.exists()


def test_mot_viec_moi_luc_va_dung_duoc(web, run, fake):
    fake("import time; print('bat dau', flush=True); time.sleep(60)")
    body = {"command": "approve", "run_id": run.id, "confirm": server.seal("approve", run.id, {})}
    assert web("POST", "/api/start", body)[0] == 200
    status, data = web("POST", "/api/start", body)
    assert status == 409 and "việc khác" in data["error"]
    assert web("GET", f"/api/runs/{run.id}")[1]["state"] == "running"
    assert web("POST", "/api/stop", {})[0] == 200
    job = wait(web.factory)
    assert job["stopped"] and job["lines"] in ([], ["bat dau"])


def test_lenh_new_tim_ra_lan_chay_moi(web, run, runs, fake):
    fake(f"import pathlib; pathlib.Path(r'{runs}', '20991231-000000').mkdir(); print('xong')")
    assert web("POST", "/api/start", {"command": "new", "options": {"request": "x"}, "confirm": server.seal("new", None, {"request": "x"})})[0] == 200
    job = wait(web.factory)
    assert job["run_id"] == "20991231-000000" and job["code"] == 0 and job["lines"] == ["xong"]


def test_khong_mo_duoc_app_thi_bao_ly_do(web, run):
    status, data = web("POST", "/api/try", {"run_id": run.id})
    assert status == 409 and "Không mở được app" in data["error"] and web.factory.opened() is None


def test_cong_dang_dung(web, capsys):
    assert server.serve(web.port) == 1 and "đang được dùng" in capsys.readouterr().out


# ── Tiến độ, việc cần thử, so đặc tả ────────────────────────────────────

NONE = {"state": "none"}


def _progress_line(done=0):
    steps = ("tester", "test_checks", "coder", "checks", "review")
    cells = [{s: {"state": "ok"} if i < done and s != "review" else dict(NONE) for s in steps} for i in range(2)]
    return {"features": [{"name": n, "title": n.upper(), "status": "done" if i < done else "pending", "cells": cells[i]} for i, n in enumerate("ab")],
            "app": {s: dict(NONE) for s in ("release", "shots", "review_ui")}}


def test_tien_do_va_thoi_gian_con_lai(run):
    usual = {"tester": 60, "test_checks": 60, "coder": 60, "checks": 60, "release": 60, "review": 60, "shots": 60, "review_ui": 60, "prepare": 60}
    start = 1_800_000_000
    first = progress(run, _progress_line(), [], start, usual, now=start + 60)
    assert first["step"].startswith("cài thư viện") and first["percent"] == 0 and first["left"] == 13 and first["elapsed"] == 1
    run.data["prepared"] = True
    line = _progress_line(done=1)
    line["features"][1]["cells"]["tester"]["state"] = "now"
    middle = progress(run, line, [], start, usual, now=start + 30)
    assert (middle["number"], middle["features"], middle["feature"], middle["step"]) == (2, 2, "B", "viết test") and 0 < middle["percent"] < 50
    line = _progress_line(done=2)
    last = progress(run, line, [], start, usual, now=start + 10_000)  # lâu hơn mọi khi thì vẫn không báo 100%
    assert last["step"] == "kiểm tra bản giao" and line["app"]["release"]["state"] == "now" and last["percent"] <= 99
    assert progress(run, _progress_line(), [], start, {"release": 1}, now=start)["left"] is None  # chưa có mẫu thì không đoán


def test_so_dac_ta(run):
    old = run.data["shown_spec"]
    new = json.loads(json.dumps(old))
    feature = new["features"][0]
    feature["fields"][0]["label"] = "Tên mới"
    feature["fields"].append({"name": "extra", "label": "Thêm", "type": "date", "required": True})
    new["assumptions"] = ["Khác"]
    found = guide.changes(old, new)
    assert {"where": feature["title"], "sign": "+", "text": "trường \"Thêm\""} in found
    assert any(c["sign"] == "~" and "Tên mới" in c["text"] for c in found) and any(c["text"] == "giả định: Khác" for c in found)
    assert guide.changes(old, old | {"color": "tim"}) == [] and guide.changes(None, new) == []
    run.set_color("tim")
    assert "previous_spec" not in run.data  # đổi màu không phải bản mới để so
    run.set_spec(new)
    assert view.detail(run.id, None, None)["changes"] == found


def test_viec_can_thu(run):
    [group] = guide.tries(run.data["shown_spec"])
    assert group["feature"] == "tasks" and len(group["items"]) >= 5 and len(set(group["items"])) == len(group["items"])
    assert view.detail(run.id, None, None)["tries"] == []  # app chưa xong thì chưa có gì để thử


def test_chu_de_hieu():
    names = {"posts": "Góp ý"}
    assert plain("[posts] Agent lập trình, lần 1...", names) == "Góp ý: Agent lập trình, lần 1..."
    assert plain("Chức năng posts chưa đạt sau 4 lần. Bản cuối nằm trong failed/posts", names) == "Chức năng Góp ý chưa đạt sau 4 lần"
    assert plain("    Lỗi ở bước api_tests") == "    Lỗi ở bước test phần máy chủ"
    assert plain("xong\nDuyệt:    python -m factory.cli accept 1\nhết") == "xong\nhết"
    assert plain("- posts: 1\n  api/posts.ts:85", names) == "- Góp ý: 1\n  api/posts.ts:85"


def test_doi_ten_va_an(web, run):
    assert web("POST", "/api/mark", {"run_id": run.id, "name": "  Tên   riêng ", "hidden": True})[0] == 200
    [shown] = web("GET", "/api/state")[1]["runs"]
    assert (shown["name"], shown["hidden"]) == ("Tên riêng", True)
    web("POST", "/api/mark", {"run_id": run.id, "name": "", "hidden": False})
    assert web("GET", "/api/state")[1]["runs"][0]["name"] == "Việc của tôi" and web("POST", "/api/mark", {"run_id": "../x"})[0] == 409


def test_han_muc(run, monkeypatch):
    monkeypatch.setattr(limits, "RUNS", view.RUNS)
    monkeypatch.setattr(limits, "remaining", lambda: {"gemini-weekly": 0.5, "gemini-5h": 0.01})
    monkeypatch.setattr(limits, "per_feature", lambda: {"gemini-weekly": 0.02, "gemini-5h": 0.03})
    text = limits.describe(run.id, "approve", {})
    assert "tuần này 50%, 5 giờ này 1%" in text and "1 chức năng" in text and "không đủ" in text
    assert "Dựa trên" not in limits.describe(run.id, "fix", {})
    monkeypatch.setattr(limits, "remaining", dict)
    assert "Không đọc được" in limits.describe(run.id, "approve", {})


def test_mo_san_trang_va_mo_lai_khi_da_chay(web, monkeypatch, capsys):
    opened, port = [], web.port
    monkeypatch.setattr(server.webbrowser, "open", opened.append)
    assert server.serve(port, show=True) == 0 and opened == [f"http://127.0.0.1:{port}"]  # đang chạy rồi thì chỉ mở trang
    assert server.serve(port) == 1 and len(opened) == 1


def test_file_bam_dup():
    text = (Path(server.__file__).parents[1] / "mo-factory.cmd").read_bytes()
    assert text.isascii() and b"python -m factory.web --open" in text and text.count(b"\n") == text.count(b"\r\n")


def test_trang_chinh_co_tien_do_va_han_muc(web, run, monkeypatch):
    shown = web("GET", "/api/state")[1]
    assert shown["quota"] is None and shown["runs"][0]["progress"] is None
    run.approve()
    job = {"running": True, "run_id": run.id, "command": "approve", "started": time.time()}
    assert view.runs(job)[0]["progress"]["features"] == 1 and view.runs(job | {"command": "review"})[0]["progress"] is None
    left = [{"id": "gemini-weekly", "remaining": 0.9}]
    audit.write(run, "quota", quota=left)
    assert view.last_quota() is None  # app chạy thử không nói gì về hạn mức thật
    run.data["agent"] = "real"
    run.save()
    assert view.last_quota()["left"] == {"gemini-weekly": 0.9}
    monkeypatch.setattr(limits, "remaining", lambda: {"gemini-5h": 0.4})
    assert web("POST", "/api/quota", {})[1]["left"] == {"gemini-5h": 0.4}


# ── Tính năng mới: ES modules, SSE, Thống kê, Hệ thống, Export, Sửa nhanh, Lịch sử ──

def test_phuc_vu_cac_module_js_va_chan_file_la(web):
    for path in ("/app.js", "/dom.js", "/dialogs.js", "/pages.js", "/run.js", "/app.css"):
        status, body = web("GET", path)
        assert status == 200 and len(body) > 50, path
    assert web("GET", "/khong-co.js")[0] == 404


def test_bang_mau_day_du_va_lich_su_dac_ta(web, run):
    palettes = web("GET", "/api/state")[1]["palettes"]
    assert {"name", "label", "accent", "soft", "page", "line", "text", "muted"} <= palettes[0].keys()
    spec1 = run.spec()
    spec2 = json.loads(json.dumps(spec1))
    spec2["app_name"] = "Tên bản 2"
    run.set_spec(spec2)
    spec3 = json.loads(json.dumps(spec2))
    spec3["summary"] = "Mô tả bản 3"
    run.set_spec(spec3)
    detail = web("GET", f"/api/runs/{run.id}")[1]
    assert [h["version"] for h in detail["history"]] == [2, 1]
    assert detail["spec"]["features"][0]["fields"][0]["name"]


def test_api_stats_chi_tinh_app_that(web, run, runs):
    # Hiện chỉ có 1 bản mock -> real_runs = 0, mock_runs = 1
    status, data = web("GET", "/api/stats")
    assert status == 200 and data["real_runs"] == 0 and data["mock_runs"] == 1
    real = state.Run.create(runs, "real", "App chi tiêu")
    real.set_spec(run.spec())
    real.approve()
    audit.write(real, "quota", quota=[{"id": "gemini-weekly", "remaining": 0.90}, {"id": "gemini-5h", "remaining": 0.80}])
    audit.write(real, "tester", feature="tasks", status="ok", seconds=40.0, usage={"input_tokens": 1000, "output_tokens": 500},
                quota=[{"id": "gemini-weekly", "remaining": 0.89}, {"id": "gemini-5h", "remaining": 0.79}])
    audit.write(real, "coder", feature="tasks", status="ok", seconds=60.0, usage={"input_tokens": 2000, "output_tokens": 500},
                quota=[{"id": "gemini-weekly", "remaining": 0.88}, {"id": "gemini-5h", "remaining": 0.78}])
    audit.write(real, "checks", feature="tasks", decision="pass", checks=[{"name": "api_tests", "passed": True, "seconds": 5.0}])
    status, data = web("GET", "/api/stats")
    assert status == 200 and data["real_runs"] == 1 and data["mock_runs"] == 1
    assert data["first_try_rate"] == 100 and data["median_tokens"] == 4000 and data["estimated_features_left"] >= 1


def test_api_system_clean_delete_co_xac_nhan_seal(web, run, runs, monkeypatch):
    monkeypatch.setattr(server.system, "doctor", lambda: {"items": [], "summary": {"ok": 0, "warn": 0, "error": 0}})
    (run.folder / "app/api/src").mkdir(parents=True)
    (run.folder / "app/api/src/main.ts").write_text("x", encoding="utf-8")
    (run.folder / "app/client/node_modules/a").mkdir(parents=True)
    (run.folder / "app/client/node_modules/a/f.js").write_text("z" * 4000, encoding="utf-8")

    status, sys_data = web("GET", "/api/system")
    assert status == 200 and sys_data["storage"]["run_count"] == 1 and sys_data["storage"]["runs"][0]["cleanable"]
    assert web("GET", "/api/system/doctor")[0] == 200
    assert web("GET", "/api/system/storage")[1]["run_count"] == 1

    # Thiếu hoặc sai mã confirm đều bị từ chối
    assert web("POST", "/api/system/clean", {"run_ids": [run.id], "confirm": "sai"})[0] == 409

    # Xem trước rồi dọn đệm thành công
    status, seen = web("POST", "/api/system/preview", {"action": "clean", "run_ids": [run.id]})
    assert status == 200 and seen["bytes"] >= 4000
    status, res = web("POST", "/api/system/clean", {"run_ids": [run.id], "confirm": seen["confirm"]})
    assert status == 200 and res["cleaned"] == [run.id] and not (run.folder / "app/client/node_modules").exists()

    # Xem trước rồi xóa vĩnh viễn bản mock
    status, seen_del = web("POST", "/api/system/preview", {"action": "delete", "run_ids": [run.id]})
    assert status == 200
    status, del_res = web("POST", "/api/system/delete", {"run_ids": [run.id], "confirm": seen_del["confirm"]})
    assert status == 200 and del_res["deleted"] == [run.id] and not run.folder.exists()


def test_api_export_zip_va_open_folder(web, run, monkeypatch):
    assert web("GET", f"/api/export/{run.id}")[0] == 409  # chưa có thư mục app
    (run.folder / "app/api/src").mkdir(parents=True)
    (run.folder / "app/api/src/main.ts").write_text("export {};\n", encoding="utf-8")
    link = http.client.HTTPConnection("127.0.0.1", web.port, timeout=15)
    link.request("GET", f"/api/export/{run.id}", headers={"Host": f"127.0.0.1:{web.port}"})
    reply = link.getresponse()
    body = reply.read()
    link.close()
    assert reply.status == 200 and reply.headers["Content-Type"] == "application/zip" and body[:2] == b"PK"

    opened = []
    monkeypatch.setattr(server.system, "open_folder", lambda r: opened.append(r.id) or {"ok": True})
    assert web("POST", "/api/open-folder", {"run_id": run.id})[0] == 200 and opened == [run.id]
    assert web("POST", "/api/open-folder", {"run_id": "../x"})[0] == 409


def test_sse_events_day_trang_thai(web, run):
    link = http.client.HTTPConnection("127.0.0.1", web.port, timeout=10)
    link.request("GET", "/api/events", headers={"Host": f"127.0.0.1:{web.port}"})
    reply = link.getresponse()
    assert reply.status == 200 and reply.headers["Content-Type"].startswith("text/event-stream")
    lines = []
    for _ in range(4):
        line = reply.fp.readline().decode("utf-8")
        lines.append(line)
        if line == "\n":
            break
    link.close()
    assert lines[0] == "event: state\n" and lines[1].startswith("data: ")
    payload = json.loads(lines[1].removeprefix("data: "))
    assert payload["runs"][0]["id"] == run.id


def test_tweak_lenh_khong_goi_model():
    args = server.command("tweak", "20261231-000000", {"patch-json": '{"app_name":"A"}'})
    assert args[3:] == ["tweak", "20261231-000000", '--patch-json={"app_name":"A"}']

