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
SETTINGS = Path.home() / ".gemini" / "antigravity-cli" / "settings.json"


def _text(value):
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


class AntigravityAgent:
    tool = "antigravity"

    def __init__(self, command):
        self.command = list(command)

    def run(self, prompt, workdir, timeout=600):
        args = [*self.command, "-p", prompt, "--output-format", "json", "--mode", "auto", "--sandbox",
                "--print-timeout", f"{timeout}s"]
        length = len(subprocess.list2cmdline(args))
        if length > MAX_COMMAND:
            raise ValueError(f"Prompt quá dài: dòng lệnh {length} ký tự, giới hạn {MAX_COMMAND}")
        started = time.perf_counter()

        def finish(status, text, notices="", usage=None):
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
