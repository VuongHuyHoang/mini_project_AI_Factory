"""Adapter sẵn sàng cho Claude Code CLI (gói Claude Pro / Max, đăng nhập OAuth, tuyệt đối không dùng ANTHROPIC_API_KEY)."""
import json
import os
from pathlib import Path
import re
import shutil
import time

from factory import process
from factory.agents import antigravity, events
from factory.agents.base import AgentResult

STALL_TIMEOUT = 120
USAGE_RE = re.compile(r"^Current (session|week)(?: \(([^)]+)\))?: (\d+(?:\.\d+)?)% used(?:.*?resets ([^\n()]+))?", re.M)


def find_claude():
    """Đường dẫn claude.exe (hoặc claude trên POSIX). Ưu tiên file thực thi thật để tránh .cmd injection."""
    for name in ("claude.exe", "claude"):
        found = shutil.which(name)
        if found and not found.lower().endswith((".cmd", ".bat")):
            return found
    local = Path.home() / ".local" / "bin" / "claude.exe"
    return str(local) if local.is_file() else None


def parse_usage(text, bucket="claude-pro"):
    """Chuyển kết quả `claude -p /usage` về dạng bucket chuẩn giống AntigravityAgent.quota()."""
    buckets = []
    for kind, sub, used_pct, resets in USAGE_RE.findall(text or ""):
        if sub and not sub.lower().startswith("all"):
            continue
        suffix = "5h" if kind == "session" else "weekly"
        remaining = max(0.0, min(1.0, 1.0 - float(used_pct) / 100.0))
        buckets.append({"id": f"{bucket}-{suffix}", "remaining": round(remaining, 4), "reset": (resets or "").strip() or None})
    return buckets or None


class ClaudeCodeAgent:
    """Chạy Claude Code CLI bằng gói Claude Pro đăng nhập sẵn. `clean_env()` tự xóa ANTHROPIC_API_KEY nên 0 phí thẻ."""
    tool = "claude-code"

    def __init__(self, command, model="sonnet", *, name="claude-pro", config_dir=None, sensitive_only=True):
        self.command = list(command) if isinstance(command, (list, tuple)) else [str(command)]
        self.model = model
        self.name = name
        self.bucket = name
        self.config_dir = str(config_dir) if config_dir else None
        self.sensitive_only = sensitive_only

    def _env(self):
        return {"CLAUDE_CONFIG_DIR": self.config_dir} if self.config_dir else {}

    def run(self, prompt, workdir, timeout=600, hidden=(), *, resume_id=None, read_only=False, json_schema=None, on_event=None, stall_timeout=None):
        if Path(workdir).resolve().is_relative_to(antigravity.ROOT):
            raise ValueError("Agent không được làm việc trong thư mục dự án")
        before = antigravity.project_state(sensitive_only=self.sensitive_only)
        started = time.perf_counter()

        args = [*self.command, "-p", "--output-format", "stream-json", "--verbose", "--model", self.model]
        if read_only:
            args += ["--permission-mode", "plan", "--disallowedTools", "Write,Edit,NotebookEdit"]
        else:
            args += ["--permission-mode", "acceptEdits"]
        if resume_id:
            args += ["--resume", str(resume_id)]
        if json_schema:
            args += ["--json-schema", json_schema if isinstance(json_schema, str) else json.dumps(json_schema)]

        stream_state = events.StreamState()

        def handle_line(line):
            ev = events.parse_claude_code_line(line, stream_state, workdir)
            if ev and on_event:
                on_event(ev, stream_state)

        def finish(status, text, notices="", stalled=False):
            after = antigravity.project_state(sensitive_only=self.sensitive_only)
            changed = sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))
            if changed:
                status, text = "unsafe", "File của dự án bị thay đổi trong lúc agent chạy: " + ", ".join(changed[:10])
            return AgentResult(
                status, text, notices, stream_state.usage,
                round(time.perf_counter() - started, 1),
                session_id=stream_state.session_id, stalled=stalled,
                model=self.model, worker=self.name, bucket=self.bucket,
            )

        try:
            done = process.run_stream(
                args, timeout + antigravity.GRACE, cwd=workdir, env=self._env(),
                stdin_text=prompt, on_line=handle_line,
                stall_timeout=stall_timeout if stall_timeout is not None else STALL_TIMEOUT,
            )
        except OSError as error:
            return finish("error", f"Không mở được Claude Code CLI: {type(error).__name__}")

        if done.code is None:
            why = (f"Agent im lặng quá {stall_timeout or STALL_TIMEOUT} giây (có thể bị treo)"
                   if done.stalled else f"Chạy quá {timeout} giây")
            return finish("timeout", why, done.stderr, stalled=done.stalled)

        if done.code == 0 and stream_state.result_status == "SUCCESS":
            return finish("ok", stream_state.response_text or "", done.stderr)

        error = stream_state.error or f"status {stream_state.result_status}, mã thoát {done.code}"
        status = "quota" if antigravity.LIMIT_RE.search(error + "\n" + done.stderr) else "error"
        return finish(status, error, done.stderr)

    def quota(self):
        try:
            done = process.run([*self.command, "-p", "/usage"], 30, env=self._env())
        except OSError:
            return None
        return parse_usage(done.stdout, self.bucket) if done.code == 0 else None


def is_signed_in(command, config_dir=None):
    cmd = list(command) if isinstance(command, (list, tuple)) else [str(command)]
    env = {"CLAUDE_CONFIG_DIR": str(config_dir)} if config_dir else {}
    try:
        done = process.run([*cmd, "auth", "status"], 15, env=env)
        return done.code == 0
    except OSError:
        return False
