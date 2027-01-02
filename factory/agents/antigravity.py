"""Gọi Antigravity CLI không tương tác. Tài liệu: https://antigravity.google/docs/cli/headless"""
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from factory import process
from factory.agents.base import AgentResult

MAX_COMMAND = 32_000  # Windows giới hạn dòng lệnh ở 32.767 ký tự
GRACE = 15            # giây đợi thêm sau timeout rồi mới dừng tiến trình
MODEL = "gemini-4-neon-medium"  # hạn mức trừ theo giá token, Neon rẻ hơn Carbon
ROOT = Path(__file__).resolve().parents[2]
GENERATED = {"node_modules", "__pycache__", ".pytest_cache", "dist", ".expo"}
SETTINGS = Path.home() / ".gemini" / "antigravity-cli" / "settings.json"


def _text(value):
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def session_settings(hidden=()):
    """Cài đặt chỉ cho lần gọi này: không dùng AI credits, cấm đọc và ghi dự án (vì có .env) và các thư mục hidden."""
    # Theo tài liệu, agy bỏ ký tự ổ đĩa khi so đường dẫn, nên ghi cả hai dạng.
    paths = [p for folder in (ROOT, *map(Path, hidden)) for p in (folder.as_posix(), "/" + "/".join(folder.parts[1:]))]
    deny = [f"{action}({path})" for action in ("read_file", "write_file") for path in paths]
    return {"useG1Credits": False, "permissions": {"deny": deny}}


def project_state():
    """Thời gian sửa và kích thước mọi file của dự án, để biết có file nào bị thay đổi. Không đọc nội dung."""
    state = {}
    for folder, names, files in os.walk(ROOT):
        path = Path(folder)
        if path == ROOT / ".git":
            names[:], files = [name for name in names if name == "hooks"], ["config"]
        names[:] = [name for name in names if name not in GENERATED]
        for name in files:
            try:
                stat = (path / name).stat()
            except OSError:
                continue
            state[(path / name).relative_to(ROOT).as_posix()] = (stat.st_mtime_ns, stat.st_size)
    return state


class AntigravityAgent:
    tool = "antigravity"

    def __init__(self, command, model=MODEL):
        self.command = list(command)
        self.model = model

    def run(self, prompt, workdir, timeout=600, hidden=()):
        if Path(workdir).resolve().is_relative_to(ROOT):
            raise ValueError("Agent không được làm việc trong thư mục dự án")
        args = [*self.command, "-p", prompt, "--output-format", "json", "--mode", "auto", "--sandbox",
                "--model", self.model, "--settings", json.dumps(session_settings(hidden)), "--print-timeout", f"{timeout}s"]
        length = len(subprocess.list2cmdline(args))
        if length > MAX_COMMAND:
            raise ValueError(f"Prompt quá dài: dòng lệnh {length} ký tự, giới hạn {MAX_COMMAND}")
        before = project_state()
        started = time.perf_counter()

        def finish(status, text, notices="", usage=None):
            after = project_state()
            changed = sorted(name for name in before.keys() | after.keys() if before.get(name) != after.get(name))
            if changed:  # có thể do người dùng đang sửa, nhưng vẫn dừng để người dùng xem
                status, text = "unsafe", "File của dự án bị thay đổi trong lúc agent chạy: " + ", ".join(changed[:10])
            return AgentResult(status, text, notices, usage if isinstance(usage, dict) else {},
                               round(time.perf_counter() - started, 1))

        try:
            done = process.run(args, timeout + GRACE, cwd=workdir)
        except OSError as error:
            return finish("error", f"Không mở được Antigravity CLI: {type(error).__name__}")
        if done.code is None:
            return finish("timeout", f"Chạy quá {timeout} giây", done.stderr)

        try:
            reply = json.loads(done.stdout)
        except ValueError:
            reply = None
        if not isinstance(reply, dict):
            reply = {"error": "Kết quả không phải JSON"}
        usage = reply.get("usage")
        # Lệnh bị từ chối quyền vẫn có thể thoát với mã 0, nên phải xem cả status.
        if done.code == 0 and reply.get("status") == "SUCCESS":
            return finish("ok", _text(reply.get("response") or ""), done.stderr, usage)
        error = _text(reply.get("error") or f"status {reply.get('status')}, mã thoát {done.code}")
        # Tạm nhận diện bằng chữ "quota", sẽ sửa theo thông báo thật khi gặp.
        status = "quota" if "quota" in (error + done.stderr).lower() else "error"
        return finish(status, error, done.stderr, usage)

    def quota(self):
        """Phần hạn mức còn lại và giờ hồi, ví dụ [{"id": "gemini-weekly", "remaining": 0.98, "reset": "2027-01-05T03:13:51Z"}]. None nếu không đọc được."""
        try:
            groups = read_quota(self.command)["command"]["data"]["groups"]
            return [{"id": b["id"], "remaining": b["remaining_fraction"], "reset": b.get("reset_time")} for g in groups for b in g["buckets"]]
        except (TypeError, KeyError):
            return None


def find_agy():
    """Đường dẫn agy.exe, None nếu chưa cài. Không nhận .cmd vì dấu nháy trong prompt có thể thành lệnh."""
    installed = Path(os.environ.get("LOCALAPPDATA", "")) / "agy" / "bin" / "agy.exe"
    return str(installed) if installed.is_file() else shutil.which("agy.exe")


def check_settings(path=SETTINGS):
    """Danh sách vấn đề trong cài đặt của CLI, rỗng là đạt. Chỉ đọc, không sửa file của người dùng."""
    if not path.exists():
        return []
    try:
        settings = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return ["Không đọc được settings.json"]
    if not isinstance(settings, dict):
        return ["settings.json không đúng dạng"]
    problems = []
    if settings.get("useG1Credits", False) is not False:
        problems.append("useG1Credits đang bật, có thể phát sinh phí")
    if settings.get("modelProvider") not in (None, ""):
        problems.append("modelProvider đã được đặt, CLI không dùng gói Google AI Pro")
    if settings.get("gcp"):
        problems.append("Đang đăng nhập bằng Google Cloud project, bị tính tiền theo lượng dùng")
    permissions = settings.get("permissions", {})
    if not isinstance(permissions, dict) or permissions.get("allow"):
        problems.append("permissions.allow có quyền cho sẵn, làm sai kết quả thử sandbox")
    return problems


def _query(command, *args):
    """Chạy lệnh hỏi thông tin của CLI, không gọi model. Trả về stdout, None nếu lỗi."""
    try:
        done = process.run([*command, *args], 60)
    except OSError:
        return None
    return done.stdout if done.code == 0 else None


def is_signed_in(command):
    return _query(command, "login", "--status") is not None


def read_version(command):
    return (_query(command, "--version") or "").strip() or None


def read_quota(command):
    """Hạn mức còn lại, giữ nguyên dạng CLI trả về. None nếu không đọc được."""
    try:
        return json.loads(_query(command, "usage", "--json") or "")
    except ValueError:
        return None
