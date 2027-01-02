import json
import subprocess

import pytest

from factory import cli, output, report, state, system
from factory.agents.mock import MockAnalyst


def _make_run(runs, agent="mock", name="App quản lý việc"):
    run = state.Run.create(runs, agent, name)
    spec = json.loads(MockAnalyst().generate("").text)
    spec["app_name"] = name
    run.set_spec(spec)
    app = run.folder / "app"
    (app / "api/src").mkdir(parents=True)
    (app / "api/src/main.ts").write_text("export const v = 1;\n", encoding="utf-8")
    (app / "client/dist").mkdir(parents=True)
    (app / "client/dist/index.html").write_text("<h1>v1</h1>", encoding="utf-8")
    (app / "client/node_modules/pkg").mkdir(parents=True)
    (app / "client/node_modules/pkg/skip.js").write_text("nope", encoding="utf-8")
    (app / "e2e/.data").mkdir(parents=True)
    (app / "e2e/.data/app.db").write_bytes(b"db")
    return run


def test_validate_dir_chan_duong_dan_nguy_hiem(tmp_path):
    runs = tmp_path / "runs"
    with pytest.raises(state.RunError, match="dự án"):
        output.validate_dir(str(output.ROOT / "con"), runs_root=runs)
    with pytest.raises(state.RunError, match="ai-factory-runs"):
        output.validate_dir(str(runs / "inside"), runs_root=runs)
    with pytest.raises(state.RunError, match="ổ đĩa"):
        output.validate_dir("C:\\", runs_root=runs)
    assert output.validate_dir(str(tmp_path / "out"), runs_root=runs) == (tmp_path / "out").resolve()


def test_sync_app_ban_sach_git_va_bao_ve_sua_tay(tmp_path, monkeypatch):
    runs = tmp_path / "runs"
    out_root = tmp_path / "ai-factory-apps"
    monkeypatch.setenv("AI_FACTORY_OUTPUT_DIR", str(out_root))
    monkeypatch.setattr(state, "RUNS", runs)
    run = _make_run(runs)

    res = output.sync_app(run, runs_root=runs)
    dest = out_root / "app-quan-ly-viec"
    assert res["target"] == str(dest.resolve())
    assert (dest / "api/src/main.ts").read_text(encoding="utf-8") == "export const v = 1;\n"
    assert (dest / "client/dist/index.html").is_file()
    assert (dest / "CHAY_APP.md").is_file() and (dest / ".gitignore").is_file()
    assert not (dest / "client/node_modules").exists()
    assert not (dest / "e2e/.data").exists()
    assert (dest / ".git").is_dir() and res["committed"] is True

    # Người dùng sửa tay 1 file ở thư mục thành phẩm và thêm 1 file riêng
    (dest / "api/src/main.ts").write_text("// sua tay\n", encoding="utf-8")
    (dest / "ghi-chu-rieng.txt").write_text("giữ nguyên", encoding="utf-8")
    # Factory cập nhật bản mới
    (run.folder / "app/api/src/main.ts").write_text("export const v = 2;\n", encoding="utf-8")
    res2 = output.sync_app(run, runs_root=runs)
    assert "api/src/main.ts" in res2["backed_up"]
    assert (dest / "api/src/main.ts").read_text(encoding="utf-8") == "export const v = 2;\n"
    assert (dest / "ghi-chu-rieng.txt").read_text(encoding="utf-8") == "giữ nguyên"
    backups = list((run.folder / "output-backup").rglob("main.ts"))
    assert len(backups) == 1 and backups[0].read_text(encoding="utf-8") == "// sua tay\n"

    # scrub che đường dẫn AI_FACTORY_OUTPUT_DIR
    assert "<OUTPUT_DIR>" in report.scrub(f"Đã ghi vào {dest}\\api\\src\\main.ts")


def test_cli_sync_va_open_folder_uu_tien_output_dir(tmp_path, monkeypatch, capsys):
    runs = tmp_path / "runs"
    target = tmp_path / "my-app"
    monkeypatch.setattr(cli, "RUNS", runs)
    monkeypatch.setattr(state, "RUNS", runs)
    run = _make_run(runs)

    assert cli.main(["sync", run.id, "--out", str(target), "--no-git"]) == 0
    assert str(target.resolve()) in capsys.readouterr().out
    reloaded = state.Run.load(runs, run.id)
    assert reloaded.data["output_dir"] == str(target.resolve())

    opened = []
    monkeypatch.setattr(system.os, "startfile", lambda p: opened.append(p), raising=False)
    res = system.open_folder(reloaded)
    assert res["ok"] and opened == [str(target.resolve())]
