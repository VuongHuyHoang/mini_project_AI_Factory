import io
import json
import zipfile

import pytest

from factory import audit, cli, spec, state, system
from factory.agents.mock import MockAnalyst


@pytest.fixture
def runs(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "RUNS", tmp_path)
    return tmp_path


@pytest.fixture
def mock_run(runs):
    run = state.Run.create(runs, "mock", "App quản lý công việc")
    run.set_spec(json.loads(MockAnalyst().generate("").text))
    return run


@pytest.fixture
def real_run(runs):
    run = state.Run.create(runs, "real", "App chi tiêu")
    run.set_spec(json.loads(MockAnalyst().generate("").text))
    return run


def test_doctor_khong_lo_api_key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaSySecretValueShouldNeverAppear")
    monkeypatch.setenv("GROQ_API_KEY", "gsk_SecretGroqValueShouldNeverAppear")
    monkeypatch.setattr(system, "find_agy", lambda: None)
    report = system.doctor(check_agy_login=False)
    text = json.dumps(report, ensure_ascii=False)
    assert "AIzaSySecret" not in text and "gsk_SecretGroq" not in text
    assert sum(report["summary"].values()) == len(report["items"])
    by_id = {x["id"]: x for x in report["items"]}
    assert by_id["python"]["status"] == "ok"
    assert by_id["gemini"]["status"] == "ok" and by_id["groq"]["status"] == "ok"


def test_storage_clean_va_delete_an_toan(runs, mock_run, real_run):
    # Tạo file nguồn và thư mục đệm cho cả 2 lần chạy
    for run in (mock_run, real_run):
        (run.folder / "app/api/src").mkdir(parents=True)
        (run.folder / "app/api/src/main.ts").write_text("console.log(1)", encoding="utf-8")
        (run.folder / "app/client/node_modules/pkg").mkdir(parents=True)
        (run.folder / "app/client/node_modules/pkg/a.js").write_text("x" * 5000, encoding="utf-8")
        (run.folder / "app/client/dist").mkdir(parents=True)
        (run.folder / "app/client/dist/index.html").write_text("html" * 500, encoding="utf-8")

    stopped_real = state.Run.create(runs, "real", None)
    stopped_real.set("stopped", "Bị chặn")

    summary = system.storage_summary(runs)
    by_id = {r["id"]: r for r in summary["runs"]}
    assert summary["run_count"] == 3
    assert by_id[mock_run.id]["cleanable"] and by_id[mock_run.id]["deletable"]
    assert by_id[real_run.id]["cleanable"] and not by_id[real_run.id]["deletable"]
    assert by_id[stopped_real.id]["deletable"]

    # Dọn bộ nhớ đệm giữ nguyên mã nguồn và state.json
    cleaned = system.clean_cache(runs, [real_run.id])
    assert cleaned["cleaned"] == [real_run.id] and cleaned["freed_bytes"] >= 7000
    assert (real_run.folder / "app/api/src/main.ts").is_file()
    assert (real_run.folder / "state.json").is_file()
    assert not (real_run.folder / "app/client/node_modules").exists()
    assert not (real_run.folder / "app/client/dist").exists()

    # Tuyệt đối không xóa vĩnh viễn app thật đang dùng
    with pytest.raises(state.RunError, match="app thật"):
        system.delete_runs(runs, [real_run.id])
    assert real_run.folder.is_dir()

    # Không dọn/xóa app đang chạy
    with pytest.raises(state.RunError, match="đang chạy"):
        system.delete_runs(runs, [mock_run.id], active_run_id=mock_run.id)

    # Xóa được bản chạy thử (mock) và bản đã dừng (stopped)
    deleted = system.delete_runs(runs, [mock_run.id, stopped_real.id])
    assert set(deleted["deleted"]) == {mock_run.id, stopped_real.id}
    assert not mock_run.folder.exists() and not stopped_real.folder.exists()
    assert real_run.folder.is_dir()


def test_export_app_zip_sach(mock_run):
    with pytest.raises(state.RunError, match="chưa có thư mục"):
        system.export_app_zip(mock_run)

    app = mock_run.folder / "app"
    (app / "api/src").mkdir(parents=True)
    (app / "api/src/main.ts").write_text("export const x = 1;\n", encoding="utf-8")
    (app / "client/node_modules/foo").mkdir(parents=True)
    (app / "client/node_modules/foo/bad.js").write_text("nope", encoding="utf-8")
    (app / "e2e/.data").mkdir(parents=True)
    (app / "e2e/.data/app.db").write_bytes(b"db")

    filename, data = system.export_app_zip(mock_run)
    assert filename.endswith(f"-{mock_run.id}.zip")
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        names = zf.namelist()
        assert any(n.endswith("/api/src/main.ts") for n in names)
        assert any(n.endswith("/CHAY_APP.md") for n in names)
        assert not any("node_modules" in n or ".data" in n for n in names)


def test_apply_tweak_va_cli_tweak(runs, mock_run, capsys):
    old_spec = mock_run.spec()
    feat = old_spec["features"][0]
    first_field = feat["fields"][0]["name"]

    patch = {
        "app_name": "Công việc nhóm",
        "summary": "Theo dõi công việc hằng ngày.",
        "features": {
            feat["name"]: {
                "title": "Đầu việc",
                "description": "Danh sách đầu việc cần xử lý",
                "fields": {first_field: "Họ tên công việc"},
            }
        },
    }
    assert cli.main(["tweak", mock_run.id, "--patch-json", json.dumps(patch, ensure_ascii=False)]) == 0
    again = state.Run.load(runs, mock_run.id)
    assert again.spec()["app_name"] == "Công việc nhóm"
    assert again.spec()["features"][0]["title"] == "Đầu việc"
    assert again.spec()["features"][0]["fields"][0]["label"] == "Họ tên công việc"
    assert again.data["spec_version"] == 2
    assert len(again.data["spec_history"]) == 1 and again.data["spec_history"][0]["version"] == 1
    assert audit.read(again)[-1]["step"] == "tweak"

    # Chặn dữ liệu nhạy cảm (Blocked) trong tweak
    bad_patch = {"app_name": "App sk-1234567890abcdefghijklmnop"}
    assert cli.main(["tweak", mock_run.id, "--patch-json", json.dumps(bad_patch)]) == 2

    # Nhãn tiếng Việt bình thường không bị báo nhầm
    normal_labels = {"features": {feat["name"]: {"fields": {first_field: "Số điện thoại"}}}}
    assert cli.main(["tweak", mock_run.id, "--patch-json", json.dumps(normal_labels, ensure_ascii=False)]) == 0
    assert state.Run.load(runs, mock_run.id).spec()["features"][0]["fields"][0]["label"] == "Số điện thoại"

    # Lỗi khi patch sai trường hoặc quá dài
    updated, problems = spec.apply_tweak(old_spec, {"app_name": "x" * 100})
    assert updated is None and problems
    updated, problems = spec.apply_tweak(old_spec, {"features": {"khong-co": {"title": "A"}}})
    assert updated is None and problems


def test_cli_doctor(monkeypatch, capsys):
    monkeypatch.setattr(system, "doctor", lambda: {
        "items": [{"id": "python", "name": "Python", "status": "ok", "detail": "Python 3.13", "hint": ""}],
        "summary": {"ok": 1, "warn": 0, "error": 0},
    })
    assert cli.main(["doctor"]) == 0
    assert "[ĐẠT]" in capsys.readouterr().out
