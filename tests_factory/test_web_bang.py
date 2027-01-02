"""Bảng app: thẻ nằm cột nào, agent nào đang làm, và dữ liệu để xem lại một lần chạy."""
import json
import time
from pathlib import Path

import pytest

from factory import audit, state
from factory.agents.mock import MockAnalyst
from factory.state import RunError
from factory.web import crew, replay, view
from test_web import run, runs, web  # noqa: F401  dùng chung fixture


def job(run, command, started=None):
    return {"running": True, "run_id": run.id, "command": command, "started": started or time.time() - 5}


def card(run, job=None):
    return next(x for x in view.runs(job) if x["id"] == run.id)


def who(run, command):
    actor = card(run, job(run, command))["actor"]
    return actor and actor["who"]


# ── Cột ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("status, column", [
    ("needs_answers", "spec"), ("needs_approval", "spec"), ("building", "line"), ("paused", "line"), ("failed", "line"),
    ("needs_review", "try"), ("accepted", "done"), ("stopped", None),
])
def test_cot_theo_trang_thai(run, status, column):
    run.set(status)
    assert card(run)["column"] == column  # building mà không có tiến trình nào là bị ngắt, vẫn ở cột Viết app


@pytest.mark.parametrize("command, column", [
    ("new", "spec"), ("answer", "spec"), ("revise", "spec"), ("approve", "line"), ("resume", "line"), ("fix", "line"), ("review", "try"), ("shots", "try"),
])
def test_cot_khi_dang_chay(run, command, column):
    run.approve()
    run.set("needs_review")
    assert card(run, job(run, command))["column"] == column


def test_dang_lam_o_cua_so_khac(run, runs):
    run.approve()
    with state.only_one(runs, run.id):
        found = card(run)
    assert (found["state"], found["column"], found["actor"]["who"]) == ("running", "line", "check")


# ── Agent đang làm ─────────────────────────────────────────────────────

def test_agent_khi_viet_mo_ta(run):
    started = time.time() - 5
    at = lambda command="new": card(run, job(run, command, started))["actor"]["who"]
    assert at() == "check"  # chưa có dòng nhật ký nào: factory đang kiểm tra yêu cầu
    audit.write(run, "guard", status="ok")
    assert at() == "spec"  # không hỏi lại
    run.count_call("ask")
    assert at() == "ask"
    audit.write(run, "ask", status="ok")
    assert at() == "spec"
    audit.write(run, "analyst", status="ok")
    assert at() == "arch"
    audit.write(run, "architect", status="ok")
    assert card(run, job(run, "new", started))["actor"] is None  # không biết thì để trống


def test_sua_mo_ta_khong_tinh_nhat_ky_cu(run, monkeypatch):
    audit.write(run, "guard", status="ok")
    audit.write(run, "analyst", status="ok")
    audit.write(run, "architect", status="ok")
    later = {"running": True, "run_id": run.id, "command": "revise", "started": time.time() + 30}
    assert card(run, later)["actor"]["who"] == "spec"


def test_agent_khi_viet_app(run):
    run.approve()
    feature = run.data["features"][0]
    assert who(run, "approve") == "check"  # đang cài thư viện
    run.data["prepared"] = True
    run.save()
    assert who(run, "approve") == "test"
    audit.write(run, "tester", feature="tasks", status="ok", seconds=5)
    feature["unchecked"] = "tests"
    run.save()
    assert who(run, "approve") == "check"
    feature.update(unchecked=None, tests_hash="x")
    run.save()
    found = card(run, job(run, "approve"))
    assert found["actor"]["who"] == "code" and found["actor"]["feature"] == run.data["shown_spec"]["features"][0]["title"]
    assert found["actor"]["step"] == "viết code" and found["actor"]["since"] <= time.time()
    feature.update(status="done")
    run.save()
    for step, more in (("test_checks", {}), ("coder", {}), ("checks", {})):
        audit.write(run, step, feature="tasks", status="ok", seconds=1)
    assert who(run, "approve") == "check"  # kiểm tra bản giao
    audit.write(run, "release", checks=[{"name": "e2e", "passed": True, "seconds": 3}], decision="pass")
    assert who(run, "approve") == "rev"
    audit.write(run, "review", feature="tasks", status="ok", seconds=3)
    assert who(run, "approve") == "check"  # chụp màn hình
    audit.write(run, "shots", status="ok", seconds=3)
    assert who(run, "approve") == "ui"


def test_doi_han_muc_thi_khong_ai_lam(run):
    run.approve()
    run.data.update(prepared=True, waiting_until="2027-01-05T10:30:00+07:00")
    run.set("paused", "Hết hạn mức")
    found = card(run, job(run, "approve"))
    assert found["column"] == "line" and found["actor"] is None and found["progress"]["waiting"]


def test_kiem_tra_lai_va_chup_anh(run):
    run.approve()
    run.set("needs_review")
    assert who(run, "shots") == "check"
    started = time.time() - 5
    at = lambda: card(run, job(run, "review", started))["actor"]["who"]
    assert at() == "rev"
    audit.write(run, "review", feature="tasks", status="ok", seconds=1)
    assert at() == "check"
    audit.write(run, "shots", status="ok", seconds=1)
    assert at() == "ui"


def test_the_co_du_thong_tin(run):
    first = card(run)
    assert (first["done"], first["total"], first["actor"], first["reason"]) == (0, 1, None, "")
    run.approve()
    run.data["features"][0]["status"] = "done"
    run.set("failed", "Chức năng tasks chưa đạt sau 4 lần")
    found = card(run)
    assert found["done"] == 1 and "tasks" not in found["reason"] and found["tries"] == 0
    run.set("needs_review")
    assert card(run)["tries"] >= 5 and card(run)["version"] == 1


def test_ket_qua_vua_xong(run):
    run.approve()
    run.data["prepared"] = True
    run.save()
    audit.write(run, "checks", feature="tasks", checks=[{"name": "e2e", "passed": False, "seconds": 3}], decision="fail", reason="Lỗi ở bước e2e")
    last = card(run, job(run, "approve"))["last"]
    assert last["good"] is False and last["n"] == 1 and "trình duyệt" in last["note"]
    assert card(run)["last"] is None  # không chạy thì không có gì vừa xong


# ── Xem lại ────────────────────────────────────────────────────────────

def one_run(run):
    """Một lần chạy đủ bước, có một lần code chưa đạt, một lần sửa và một lần duyệt."""
    ok = [{"name": "e2e", "passed": True, "seconds": 90}]
    bad = [{"name": "e2e", "passed": False, "seconds": 30}]
    write = lambda step, **more: audit.write(run, step, **more)
    write("guard", status="ok")
    write("analyst", status="ok", seconds=8)
    run.approve()
    write("approve", decision="approved")
    write("quota", quota=[{"id": "gemini-weekly", "remaining": 0.9}])
    write("tester", feature="tasks", status="ok", seconds=100)
    write("test_checks", feature="tasks", checks=ok, decision="pass")
    write("coder", feature="tasks", status="ok", seconds=200, attempt=1)
    write("checks", feature="tasks", checks=bad, decision="fail", reason="Lỗi ở bước e2e")
    write("coder", feature="tasks", status="ok", seconds=60, attempt=2)
    write("checks", feature="tasks", checks=ok, decision="pass")
    write("release", checks=ok, decision="pass")
    write("review", feature="tasks", status="ok", seconds=9)
    write("shots", status="ok", seconds=20)
    write("review_ui", status="ok", seconds=9)
    write("accept", decision="accepted")
    run.data["features"][0]["status"] = "done"
    run.set("accepted")


def test_xem_lai_dung_thu_tu(run):
    one_run(run)
    before = {p: p.stat().st_mtime_ns for p in run.folder.iterdir()}
    found = replay.events(run)
    cards = [f["card"] for f in found["frames"]]
    actors = [c["actor"]["who"] for c in cards if c["actor"]]
    assert actors == ["check", "spec", "test", "check", "code", "check", "code", "check", "check", "rev", "check", "ui"]
    columns = [c["column"] for i, c in enumerate(cards) if not i or cards[i - 1]["column"] != c["column"]]
    assert columns == ["spec", "line", "try", "done"]
    assert {p: p.stat().st_mtime_ns for p in run.folder.iterdir()} == before  # không ghi gì


def test_xem_lai_bo_khoang_cho(run):
    one_run(run)
    found = replay.events(run)
    frames = found["frames"]
    assert all(f["ms"] >= replay.LEAST for f in frames)
    assert 30_000 <= sum(f["ms"] for f in frames) <= 60_000
    assert found["real"] == 8 + 100 + 90 + 200 + 30 + 60 + 90 + 90 + 9 + 20 + 9  # chỉ thời gian làm việc thật
    longest = max(frames, key=lambda f: f["real"])
    assert longest["card"]["actor"]["who"] == "code" and longest["ms"] == max(f["ms"] for f in frames)


def test_xem_lai_bao_ket_qua_cua_buoc_truoc(run):
    one_run(run)
    cards = [f["card"] for f in replay.events(run)["frames"]]
    failed = [i for i, c in enumerate(cards) if c["last"] and not c["last"]["good"]]
    assert len(failed) == 1 and cards[failed[0]]["actor"]["who"] == "code" and "trình duyệt" in cards[failed[0]]["last"]["note"]
    assert [c["done"] for c in cards][-1] == 1 and cards[3]["done"] == 0


def test_xem_lai_lan_sua(run):
    one_run(run)
    audit.write(run, "fix", feature="tasks", decision="requested")
    audit.write(run, "tester", feature="tasks", status="ok", seconds=10)
    audit.write(run, "checks", feature="tasks", checks=[{"name": "e2e", "passed": True, "seconds": 9}], decision="pass")
    audit.write(run, "fix", feature="tasks", decision="fixed", reason="S1: có ô ngày")
    audit.write(run, "release", checks=[{"name": "e2e", "passed": True, "seconds": 9}], decision="pass")
    run.set("needs_review")
    cards = [f["card"] for f in replay.events(run)["frames"]]
    columns = [c["column"] for i, c in enumerate(cards) if not i or cards[i - 1]["column"] != c["column"]]
    assert columns == ["spec", "line", "try", "done", "line", "try"] and cards[-1]["state"] == "needs_review"


def test_xem_lai_yeu_cau_bi_chan(runs):
    blocked = state.Run.create(runs, "mock", None)
    audit.write(blocked, "guard", status="blocked", reason="Có API key")
    blocked.set("stopped", "Có API key")
    found = replay.events(blocked)
    assert found["frames"][-1]["card"]["state"] == "stopped" and found["frames"][-1]["card"]["column"] == "spec"


def test_xem_lai_qua_trang(web, run):
    assert web("GET", f"/api/replay/{run.id}")[0] == 409  # chưa có nhật ký
    one_run(run)
    status, found = web("GET", f"/api/replay/{run.id}")
    assert status == 200 and found["name"] == "Việc của tôi" and found["when"]
    assert web("GET", "/api/replay/20200101-000000")[0] == 409
    with pytest.raises(RunError):
        replay.events(state.Run.create(run.folder.parent, "mock", "x"))


def test_moi_buoc_trong_nhat_ky_deu_co_nguoi_lam():
    steps = json.loads((Path(audit.__file__).with_name("schemas") / "audit.schema.json").read_text(encoding="utf-8"))["properties"]["step"]["enum"]
    human = {"approve", "accept", "fix", "quota", "color", "style", "tweak"}
    assert set(steps) - human == set(crew.WHO) - {"prepare"}


def test_trang_moi_o_dau_va_trang_cu_van_con(web):
    assert b"main.js" in web("GET", "/")[1] and b"<title>AI Factory</title>" in web("GET", "/")[1]
    assert b"app.js" in web("GET", "/cu")[1]
    for name in ("main", "core", "board", "robot", "motion", "drawer", "player"):
        assert web("GET", f"/{name}.js")[0] == 200, name
    for name in ("parts", "board", "robot", "app"):
        assert web("GET", f"/{name}.css")[0] == 200, name
