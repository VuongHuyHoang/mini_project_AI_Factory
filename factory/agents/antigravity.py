"""Gọi Antigravity CLI không tương tác (hỗ trợ cả JSON cổ điển và NDJSON stream-json + --conversation)."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time

from factory import deps, process
from factory.agents import events
from factory.agents.base import AgentResult

MAX_COMMAND = 32_000  # Windows giới hạn dòng lệnh ở 32.767 ký tự (chỉ áp dụng khi truyền -p)
GRACE = 15            # giây đợi thêm sau timeout rồi mới dừng tiến trình
STALL_TIMEOUT = 120   # giây im lặng không có event stream nào trước khi coi là treo
MODEL = "gemini-4-neon-medium"  # mặc định tương thích ngược; WorkerPool dùng model mạnh hơn theo vai trò
ROOT = Path(__file__).resolve().parents[2]
GENERATED = {"node_modules", "__pycache__", ".pytest_cache", "dist", ".expo"}
SETTINGS = Path.home() / ".gemini" / "antigravity-cli" / "settings.json"
LIMIT_RE = re.compile(
    r"\b(hit|reached|exceeded)\b[^.\n]{0,60}\b(limit|quota)\b"
    r"|\b(limit|quota)\s+(?:was\s+|has\s+been\s+|is\s+)?(reached|exceeded|hit)\b"
    r"|\bout of (?:credits|quota)\b|\btoo many requests\b|\brate[\s_-]*limit\b|\bquota\b",
    re.I,
)
SENSITIVE_PATHS = (".env", ".env.local", ".git/config", ".git/hooks", "src", "factory/agents", "factory/process.py", "factory/checks.py")


def bucket_of(model):
    """Nhóm hạn mức của model trong Antigravity Pro: '3p' cho Claude/GPT, 'gemini' cho họ Gemini."""
    low = (model or "").lower()
    return "3p" if low.startswith(("claude-", "gpt-", "o1-", "o3-", "o4-")) else "gemini"


def _text(value):
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def session_settings(hidden=()):
    """Cài đặt chỉ cho lần gọi này: không dùng AI credits, cấm đọc/ghi dự án (vì có .env), các thư mục hidden, và cấm ghi kho _shared-deps."""
    # Theo tài liệu, agy bỏ ký tự ổ đĩa khi so đường dẫn, nên ghi cả hai dạng.
    paths = [p for folder in (ROOT, *map(Path, hidden)) for p in (folder.as_posix(), "/" + "/".join(folder.parts[1:]))]
    deny = [f"{action}({path})" for action in ("read_file", "write_file") for path in paths]
    shared = deps.shared_root()
    for p in (shared.as_posix(), "/" + "/".join(shared.parts[1:])):
        deny.append(f"write_file({p})")
    return {"useG1Credits": False, "permissions": {"deny": deny}}


def project_state(*, sensitive_only=False):
    """Thời gian sửa và kích thước file dự án để biết có thay đổi bất thường. sensitive_only bỏ qua tài liệu/UI để tránh báo động giả khi đang code song song."""
    state = {}
    if sensitive_only:
        for rel in SENSITIVE_PATHS:
            target = ROOT / rel
            if target.is_file():
                try:
                    st = target.stat()
                    state[rel] = (st.st_mtime_ns, st.st_size)
                except OSError:
                    pass
            elif target.is_dir():
                for folder, names, files in os.walk(target):
                    path = Path(folder)
                    names[:] = [n for n in names if n not in GENERATED]
                    for name in files:
                        try:
                            st = (path / name).stat()
                            state[(path / name).relative_to(ROOT).as_posix()] = (st.st_mtime_ns, st.st_size)
                        except OSError:
                            continue
        return state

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

    def __init__(self, command, model=MODEL, *, stream=False, name="", sensitive_only=False):
        self.command = list(command)
        self.model = model
        self.stream = stream
        self.name = name or f"agy-{bucket_of(model)}"
        self.bucket = bucket_of(model)
        self.sensitive_only = sensitive_only

    def _finish(self, before, started, status, text, notices="", usage=None, session_id=None, stalled=False):
        after = project_state(sensitive_only=self.sensitive_only)
        changed = sorted(name for name in before.keys() | after.keys() if before.get(name) != after.get(name))
        if changed:  # có thể do người dùng đang sửa, nhưng vẫn dừng để người dùng xem
            status, text = "unsafe", "File của dự án bị thay đổi trong lúc agent chạy: " + ", ".join(changed[:10])
        return AgentResult(
            status, text, notices, usage if isinstance(usage, dict) else {},
            round(time.perf_counter() - started, 1),
            session_id=session_id, stalled=stalled,
            model=self.model, worker=self.name, bucket=self.bucket,
        )

    def _run_stream(self, prompt, workdir, timeout, hidden, before, started, *, resume_id, read_only, json_schema, on_event, stall_timeout):
        mode = "plan" if read_only else "auto"
        args = [*self.command, "--mode", mode, "--sandbox", "--disable-slash-commands",
                "--input-format", "stream-json", "--output-format", "stream-json",
                "--model", self.model, "--settings", json.dumps(session_settings(hidden)),
                "--print-timeout", f"{timeout}s"]
        if resume_id:
            args += ["--conversation", str(resume_id)]
        if json_schema:
            args += ["--json-schema", json_schema if isinstance(json_schema, str) else json.dumps(json_schema)]

        stream_state = events.StreamState()
        stdin_payload = json.dumps({"event": "user", "message": {"content": prompt}}, ensure_ascii=False) + "\n"

        def handle_line(line):
            ev = events.parse_antigravity_line(line, stream_state, workdir)
            if ev and on_event:
                on_event(ev, stream_state)

        try:
            done = process.run_stream(
                args, timeout + GRACE, cwd=workdir, stdin_text=stdin_payload,
                on_line=handle_line, stall_timeout=stall_timeout if stall_timeout is not None else STALL_TIMEOUT,
            )
        except OSError as error:
            return self._finish(before, started, "error", f"Không mở được Antigravity CLI: {type(error).__name__}")

        if done.code is None:
            why = (f"Agent im lặng quá {stall_timeout or STALL_TIMEOUT} giây (có thể bị treo)"
                   if done.stalled else f"Chạy quá {timeout} giây")
            return self._finish(before, started, "timeout", why, done.stderr, stream_state.usage, stream_state.session_id, stalled=done.stalled)

        if done.code == 0 and stream_state.result_status == "SUCCESS":
            return self._finish(before, started, "ok", _text(stream_state.response_text or ""),
                                done.stderr, stream_state.usage, stream_state.session_id)

        # Fallback: thử parse cả stdout như 1 JSON đơn lẻ nếu CLI trả dạng cũ.
        if stream_state.result_status is None:
            try:
                reply = json.loads(done.stdout)
                if isinstance(reply, dict) and done.code == 0 and reply.get("status") == "SUCCESS":
                    return self._finish(before, started, "ok", _text(reply.get("response") or ""),
                                        done.stderr, reply.get("usage"), reply.get("conversation_id") or stream_state.session_id)
            except ValueError:
                pass

        error = _text(stream_state.error or f"status {stream_state.result_status}, mã thoát {done.code}")
        status = "quota" if LIMIT_RE.search(error + "\n" + done.stderr) else "error"
        return self._finish(before, started, status, error, done.stderr, stream_state.usage, stream_state.session_id)

    def run(self, prompt, workdir, timeout=600, hidden=(), *, resume_id=None, read_only=False, json_schema=None, on_event=None, stall_timeout=None):
        if Path(workdir).resolve().is_relative_to(ROOT):
            raise ValueError("Agent không được làm việc trong thư mục dự án")
        before = project_state(sensitive_only=self.sensitive_only)
        started = time.perf_counter()

        if self.stream:
            return self._run_stream(
                prompt, workdir, timeout, hidden, before, started,
                resume_id=resume_id, read_only=read_only, json_schema=json_schema,
                on_event=on_event, stall_timeout=stall_timeout,
            )

        mode = "plan" if read_only else "auto"
        args = [*self.command, "-p", prompt, "--output-format", "json", "--mode", mode, "--sandbox",
                "--model", self.model, "--settings", json.dumps(session_settings(hidden)), "--print-timeout", f"{timeout}s"]
        if resume_id:
            args += ["--conversation", str(resume_id)]
        if json_schema:
            args += ["--json-schema", json_schema if isinstance(json_schema, str) else json.dumps(json_schema)]

        length = len(subprocess.list2cmdline(args))
        if length > MAX_COMMAND:
            raise ValueError(f"Prompt quá dài: dòng lệnh {length} ký tự, giới hạn {MAX_COMMAND}")

        try:
            done = process.run(args, timeout + GRACE, cwd=workdir)
        except OSError as error:
            return self._finish(before, started, "error", f"Không mở được Antigravity CLI: {type(error).__name__}")
        if done.code is None:
            return self._finish(before, started, "timeout", f"Chạy quá {timeout} giây", done.stderr)

        try:
            reply = json.loads(done.stdout)
        except ValueError:
            reply = None
        if not isinstance(reply, dict):
            reply = {"error": "Kết quả không phải JSON"}
        usage = reply.get("usage")
        session_id = reply.get("conversation_id") if isinstance(reply.get("conversation_id"), str) and reply.get("conversation_id") else None
        # Lệnh bị từ chối quyền vẫn có thể thoát với mã 0, nên phải xem cả status.
        if done.code == 0 and reply.get("status") == "SUCCESS":
            return self._finish(before, started, "ok", _text(reply.get("response") or ""), done.stderr, usage, session_id)
        error = _text(reply.get("error") or f"status {reply.get('status')}, mã thoát {done.code}")
        status = "quota" if LIMIT_RE.search(error + "\n" + done.stderr) else "error"
        return self._finish(before, started, status, error, done.stderr, usage, session_id)

    def quota(self):
        """Phần hạn mức còn lại và giờ hồi cho tất cả các nhóm (gemini-*, 3p-*). None nếu không đọc được."""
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
