import json

import pytest

from factory import audit, cli, run_report, shots, state, ui_reviewer
from factory.agents.mock import ROOT, MockEyes
from factory.architect import _join
from factory.checks import Check
from factory.vision import SeeingGemini
from src.runner.base import Reply, RunnerError

DRAFT = json.loads((ROOT / "gop_y/spec.json").read_text(encoding="utf-8"))
SPEC = _join(DRAFT, (ROOT / "gop_y/relations.json").read_text(encoding="utf-8"))[0]
PICTURES = [
    {"id": "dang-nhap-may-tinh", "screen": "dang-nhap", "size": "may-tinh", "overflow": False, "title": "Đăng nhập", "features": []},
    {"id": "posts-mo-dien-thoai", "screen": "posts-mo", "size": "dien-thoai", "overflow": True, "title": "Góp ý: mở", "features": ["posts", "comments"]},
    {"id": "posts-them-may-tinh", "screen": "posts-them", "size": "may-tinh", "error": "hết giờ", "title": "Góp ý: thêm", "features": ["posts"]},
]
FOUND = {"screen": "posts-mo-dien-thoai", "feature": "comments", "severity": "medium", "problem": "Nút bị che", "suggestion": "Đưa nút lên"}


class Eyes:
    tool, model = "gemini", "x"

    def __init__(self, *replies):
        self.replies, self.seen = list(replies), []

    def look(self, prompt, images):
        self.seen.append((prompt, [name for name, _ in images]))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return Reply(reply if isinstance(reply, str) else json.dumps({"findings": reply}), 100, 7)


@pytest.fixture
def run(tmp_path, monkeypatch):
    run = state.Run.create(tmp_path, "mock", "x")
    run.set_spec(SPEC)
    run.approve()
    (run.folder / "app/client").mkdir(parents=True)
    (run.folder / "app/client/a.tsx").write_text("a", encoding="utf-8")
    run.set("needs_review")
    run.taken = []
    monkeypatch.setattr(shots, "take", lambda app, spec, out: run.taken.append(1) or (PICTURES, ""))
    return run


def test_soat_va_khong_goi_lai_khi_app_khong_doi(run):
    eyes = Eyes([FOUND, FOUND | {"screen": "khong-co"}, FOUND | {"feature": "votes"}])
    ui_reviewer.review_run(run, lambda: eyes)
    saved = ui_reviewer.current(run)
    assert saved["findings"] == [FOUND] and saved["dropped"] == 2 and run.data["calls"]["review_ui"] == 1
    [(prompt, sent)] = eyes.seen
    assert sent == ["posts-mo-dien-thoai"] and "posts, comments" in prompt and "Góp ý nội bộ" in prompt  # bỏ ảnh của bộ khung và ảnh lỗi
    assert [x["step"] for x in audit.read(run)[-2:]] == ["shots", "review_ui"] and run.data["status"] == "needs_review"
    text = ui_reviewer.describe(run)
    assert "tràn ngang" in text and "Không chụp được posts-them-may-tinh" in text and "1. [vừa] comments" in text
    ui_reviewer.review_run(run, lambda: pytest.fail("không cần gọi"))
    assert "Nút bị che" in run_report.render(run_report.collect(run))
    (run.folder / "app/client/a.tsx").write_text("b", encoding="utf-8")
    assert ui_reviewer.current(run) == {} and "chưa chụp" in ui_reviewer.describe(run)


@pytest.mark.parametrize("replies,calls,ok", [
    (["hỏng", [FOUND]], 2, True), (["hỏng", '{"findings": 1}'], 2, False), ([RunnerError("HTTP 429"), []], 2, True), ([[]], 1, True),
])
def test_thu_lai_toi_da_2_lan(run, replies, calls, ok):
    ui_reviewer.review_run(run, lambda: Eyes(*replies))
    assert run.data["calls"]["review_ui"] == calls and (ui_reviewer.current(run)["prompt"] is not None) == ok
    assert len(run.taken) == 1 and ("chưa xem ảnh" in ui_reviewer.describe(run)) != ok


@pytest.mark.parametrize("pictures,taken", [(PICTURES[:2], 1), (PICTURES, 2)])  # chỉ chụp lại khi có ảnh lỗi
def test_loi_thi_app_khong_doi_va_lan_sau_soat_tiep(run, monkeypatch, pictures, taken):
    monkeypatch.setattr(shots, "take", lambda *a: run.taken.append(1) or (pictures, ""))

    def broken():
        raise state.RunError("Chưa có API key")
    ui_reviewer.review_run(run, broken)
    assert run.data["status"] == "needs_review" and ui_reviewer.current(run)["prompt"] is None
    ui_reviewer.review_run(run, lambda: Eyes([]))
    assert len(run.taken) == taken and ui_reviewer.current(run)["prompt"]
    ui_reviewer.review_run(run, lambda: pytest.fail("đã soát rồi"))
    assert len(run.taken) == taken


def test_khong_chup_duoc(run, monkeypatch):
    monkeypatch.setattr(shots, "take", lambda *a: ([], "Edge không mở được"))
    ui_reviewer.review_run(run, lambda: pytest.fail("không có ảnh thì không gọi model"))
    assert ui_reviewer.current(run) == {} and audit.read(run)[-1]["status"] == "error"


def test_lay_nhan_xet_de_sua(run):
    ui_reviewer.review_run(run, lambda: Eyes([FOUND, FOUND | {"feature": "posts", "problem": "Khác"}]))
    assert "Nút bị che" in ui_reviewer.note_from(run, "comments", "1")
    for name, wrong in (("comments", "2"), ("comments", "3"), ("posts", "0"), ("posts", "a"), ("posts", "")):
        with pytest.raises(state.RunError):
            ui_reviewer.note_from(run, name, wrong)


def test_qua_nhieu_anh_thi_uu_tien_dien_thoai():
    many = [{"id": str(i), "size": size, "features": ["a"]} for i in range(12) for size in ("may-tinh", "dien-thoai")]
    kept = ui_reviewer.chosen(many)
    assert len(kept) == ui_reviewer.MAX_IMAGES and sum(p["size"] == "dien-thoai" for p in kept) == 12


def test_agent_gia_tra_nhan_xet_hop_le(run):
    ui_reviewer.review_run(run, MockEyes)
    assert len(ui_reviewer.current(run)["findings"]) == 1


def test_du_lieu_mau_hop_dac_ta():
    plan = shots.make_plan(SPEC, "x")
    seeds = {s["feature"]: s for s in plan["seeds"]}
    assert [s["feature"] for s in plan["seeds"]][0] == "posts" and seeds["comments"]["parent"] == "posts" and seeds["votes"]["kind"] == "toggle"
    for feature in SPEC["features"]:
        for item in seeds[feature["name"]]["items"]:
            for f in feature["fields"]:
                value = item[f["name"]]
                assert f["type"] != "text" or 1 <= len(value) <= f["max_length"]
                assert f["type"] != "choice" or value in [c["value"] for c in f["choices"]]
    assert seeds["comments"]["mixed"] and not seeds["posts"]["mixed"]
    private = json.loads(json.dumps(SPEC))
    private["features"][0]["visibility"] = "private"
    assert not any(s["mixed"] for s in shots.make_plan(private, "x")["seeds"])  # người khác không thấy mục cha riêng tư
    ids = [s["id"] for s in plan["screens"]]
    assert "posts-xem" in ids and "comments-danh-sach" not in ids
    assert shots._value({"type": "text", "max_length": 5}, 0) == "Bổ su" and shots._value({"type": "integer", "min": 999999}, 2) == 999999


def test_gui_anh_theo_dung_dang_cua_gemini(tmp_path):
    (tmp_path / "a.jpg").write_bytes(b"anh")
    sent = {}

    class Client:
        class interactions:
            @staticmethod
            def create(**kwargs):
                sent.update(kwargs)
                return type("R", (), {"status": "completed", "output_text": "{}", "usage": None})

    eyes = SeeingGemini(type("Runner", (), {"model": "m", "client": Client}))
    assert eyes.look("xem", [("a", tmp_path / "a.jpg")]).text == "{}"
    assert [p["type"] for p in sent["input"]] == ["text", "text", "image"] and sent["input"][2]["data"] == "YW5o" and sent["store"] is False


def test_lenh_fix_theo_nhan_xet_giao_dien(run, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "RUNS", tmp_path)
    for f in run.data["features"]:
        f["status"] = "done"
    run.save()
    ui_reviewer.review_run(run, lambda: Eyes([FOUND]))
    fixes = []
    monkeypatch.setattr(cli, "start_fix", lambda run, name, note, proof: fixes.append((name, note, proof)))
    monkeypatch.setattr(cli, "_build", lambda run, wait: 0)
    assert cli.main(["fix", run.id, "--feature", "posts", "--ui-finding", "1", "--yes"]) == 2
    assert cli.main(["fix", run.id, "--feature", "comments", "--ui-finding", "1", "--yes"]) == 0
    assert fixes[0][0] == "comments" and "Đưa nút lên" in fixes[0][1] and fixes[0][2] is False


@pytest.mark.parametrize("ok", [True, False])
def test_chup_sau_khi_don_bo_nho_dem(tmp_path, monkeypatch, ok):
    """Thư viện để chụp đã bị dọn thì cài lại trước. Cài không được thì ảnh cũ vẫn còn."""
    app, out, ran = tmp_path / "app", tmp_path / "shots", []
    (app / "e2e").mkdir(parents=True)
    out.mkdir()
    (out / "cu.jpg").write_bytes(b"x")

    def step(_, step):
        ran.append(step.name)
        return Check(step.name, ok, 0.1, "mất mạng")
    monkeypatch.setattr(shots, "_run_step", step)
    pictures, problem = shots.take(app, SPEC, out)
    assert ran == (["install_e2e", "shots"] if ok else ["install_e2e"]) and pictures == [] and "mất mạng" in problem
    assert (out / "cu.jpg").exists() != ok
