import json
import subprocess
import sys
from pathlib import Path

import pytest

from factory.agents import antigravity
from factory.agents.antigravity import (
    AntigravityAgent, check_settings, find_agy, is_signed_in, read_quota, read_version)
from factory.process import clean_env

FAKE = str(Path(__file__).with_name("fake_agy.py"))
PROMPT = 'Sửa hàm "tổng"\nDòng 2: 100% & <a> | \'b\''


REAL_ROOT = antigravity.ROOT


@pytest.fixture(autouse=True)
def project(tmp_path_factory, monkeypatch):
    """Dự án giả, để test không phụ thuộc vào file đang sửa trong dự án thật."""
    root = tmp_path_factory.mktemp("du-an")
    (root / ".env").write_text("KEY=gia")
    (root / "factory").mkdir()
    monkeypatch.setattr(antigravity, "ROOT", root)
    return root


@pytest.fixture
def agent(monkeypatch):
    def make(scenario):
        monkeypatch.setenv("FAKE_AGY", scenario)
        return AntigravityAgent([sys.executable, FAKE])
    return make


def pid_exists(pid):
    done = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True)
    return str(pid) in done.stdout


def test_ok_truyen_dung_tham_so(agent, tmp_path, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "gia-tri-gia")
    result = agent("ok").run(PROMPT, tmp_path)
    assert result.status == "ok" and result.usage == {"total_tokens": 10}
    assert "ghi chú tiếng Việt" in result.notices
    seen = json.loads(result.text)
    args = seen["argv"]
    assert args[args.index("-p") + 1] == PROMPT
    assert args[args.index("--output-format") + 1] == "json"
    assert args[args.index("--mode") + 1] == "auto"
    assert args[args.index("--print-timeout") + 1] == "600s"
    assert "--sandbox" in args and "--dangerously-skip-permissions" not in args
    assert Path(seen["cwd"]) == tmp_path
    assert "GEMINI_API_KEY" not in seen["env"]
    assert args[args.index("--model") + 1] == antigravity.MODEL == "gemini-4-neon-medium"
    settings = json.loads(args[args.index("--settings") + 1])
    root = antigravity.ROOT
    assert settings["useG1Credits"] is False and "allow" not in settings["permissions"]
    # agy bỏ ký tự ổ đĩa khi so đường dẫn
    without_drive = "/" + "/".join(root.parts[1:])
    for action in ("read_file", "write_file"):
        assert {f"{action}({root.as_posix()})", f"{action}({without_drive})"} <= set(settings["permissions"]["deny"])


@pytest.mark.parametrize("scenario,status", [
    ("error", "error"), ("exit0_error", "error"), ("not_json", "error"), ("quota", "quota")])
def test_loi(agent, tmp_path, scenario, status):
    result = agent(scenario).run("x", tmp_path)
    assert result.status == status and result.text


def test_thanh_cong_nhung_khong_co_cau_tra_loi(agent, tmp_path):
    result = agent("no_response").run("x", tmp_path)
    assert (result.status, result.text, result.usage) == ("ok", "", {})


def test_khong_mo_duoc_chuong_trinh(tmp_path):
    assert AntigravityAgent([str(tmp_path / "khong-co.exe")]).run("x", tmp_path).status == "error"


def test_treo_thi_dung_ca_tien_trinh_con(agent, tmp_path, monkeypatch):
    monkeypatch.setattr(antigravity, "GRACE", 1)
    result = agent("hang").run("x", tmp_path, timeout=3)
    assert result.status == "timeout" and result.seconds < 20
    assert not pid_exists(int((tmp_path / "child.pid").read_text()))


def test_clean_env_bo_key():
    env = {"PATH": "p", "NODE_PATH": "n", "GEMINI_API_KEY": "1", "groq_api_key": "2", "MY_TOKEN": "3",
           "DB_PASSWORD": "4", "CLIENT_SECRET": "5", "USERPROFILE": "u",
           "GOOGLE_APPLICATION_CREDENTIALS": "6", "GOOGLE_GENAI_USE_VERTEXAI": "7", "GOOGLE_CLOUD_PROJECT": "8",
           "GH_PAT": "9", "DATABASE_URL": "10"}
    assert clean_env(env) == {"PATH": "p", "NODE_PATH": "n", "USERPROFILE": "u"}


def test_prompt_qua_dai(agent, tmp_path):
    for prompt in ("a" * 33_000, '"' * 20_000):  # dấu nháy dài gấp đôi khi thành dòng lệnh
        with pytest.raises(ValueError):
            agent("ok").run(prompt, tmp_path)


@pytest.mark.parametrize("content,ok", [
    (None, True),                                  # chưa có file: dùng mặc định
    ("{}", True),
    ('\ufeff{"useG1Credits": false}', True),       # Notepad có thể thêm BOM
    ('{"useG1Credits": true}', False),             # có thể phát sinh phí
    ('{"useG1Credits": "true"}', False),
    ('{"modelProvider": "gemini"}', False),        # chuyển sang dùng API key
    ('{"modelProvider": "vertex"}', False),
    ('{"modelProvider": ""}', True),
    ('{"gcp": {"project": "p"}}', False),          # tính tiền theo lượng dùng
    ('{"permissions": {"allow": ["command(*)"]}}', False),
    ('{"permissions": []}', False),
    ("[]", False),
    ("{hỏng", False),
])
def test_check_settings(tmp_path, content, ok):
    path = tmp_path / "settings.json"
    if content is not None:
        path.write_text(content, encoding="utf-8")
    assert (check_settings(path) == []) is ok


def test_find_agy(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    monkeypatch.setenv("PATH", str(bin_dir))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    assert find_agy() is None
    (bin_dir / "agy.cmd").write_text("")  # .cmd có thể hiểu dấu nháy trong prompt thành lệnh
    assert find_agy() is None
    (bin_dir / "agy.exe").write_text("")
    assert find_agy().lower() == str(bin_dir / "agy.exe").lower()
    installed = tmp_path / "local" / "agy" / "bin" / "agy.exe"
    installed.parent.mkdir(parents=True)
    installed.write_text("")
    assert find_agy() == str(installed)


def test_hoi_trang_thai_cli(monkeypatch):
    command = [sys.executable, FAKE]
    monkeypatch.setenv("FAKE_AGY", "ok")
    assert is_signed_in(command) and read_quota(command) == {"limits": []} and read_version(command) == "9.9.9"
    monkeypatch.setenv("FAKE_AGY", "not_json")
    assert not is_signed_in(command) and read_quota(command) is None
    assert not is_signed_in(["khong-co.exe"]) and read_version(["khong-co.exe"]) is None


@pytest.mark.parametrize("scenario,status", [("orphan", "ok"), ("orphan_hang", "timeout")])
def test_tien_trinh_mo_coi(agent, tmp_path, monkeypatch, scenario, status):
    monkeypatch.setattr(antigravity, "GRACE", 1)
    result = agent(scenario).run("x", tmp_path, timeout=4)
    assert result.status == status and result.seconds < 15
    assert not pid_exists(int((tmp_path / "child.pid").read_text()))


def test_gia_tri_la_tu_cli(agent, tmp_path):
    result = agent("odd").run("x", tmp_path)
    assert result.status == "ok" and result.usage == {} and isinstance(result.text, str)


def test_khong_lam_viec_trong_thu_muc_du_an(agent):
    root = antigravity.ROOT
    assert (REAL_ROOT / "CLAUDE.md").exists()
    for workdir in (root, root / "factory"):
        with pytest.raises(ValueError):
            agent("ok").run("x", workdir)


@pytest.mark.parametrize("change", ["sửa", "thêm", "xóa"])
def test_phat_hien_file_du_an_bi_thay_doi(agent, project, tmp_path, monkeypatch, change):
    real = antigravity.process.run

    def run(*args, **kwargs):
        done = real(*args, **kwargs)
        if change == "xóa":
            (project / ".env").unlink()
        else:
            (project / (".env" if change == "sửa" else "la.txt")).write_text("noi dung khac")
        return done

    monkeypatch.setattr(antigravity.process, "run", run)
    result = agent("ok").run("x", tmp_path)
    assert result.status == "unsafe"
    assert ("la.txt" if change == "thêm" else ".env") in result.text


def test_bo_qua_file_do_cong_cu_sinh_ra(project):
    before = antigravity.project_state()
    for name in ("node_modules/a.js", "factory/__pycache__/a.pyc", ".pytest_cache/a", ".git/index"):
        (project / name).parent.mkdir(parents=True, exist_ok=True)
        (project / name).write_text("x")
    assert antigravity.project_state() == before
    (project / ".git/hooks").mkdir()
    (project / ".git/hooks/pre-commit").write_text("x")
    assert antigravity.project_state() != before


def test_cam_doc_thu_muc_giau_voi_agent(tmp_path):
    hidden = tmp_path / "tests"
    deny = antigravity.session_settings([hidden])["permissions"]["deny"]
    tail = hidden.as_posix()
    for action in ("read_file", "write_file"):
        assert f"{action}({tail})" in deny and f"{action}({tail[2:]})" in deny
