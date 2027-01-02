"""Đọc sự kiện NDJSON (stream-json) từ các CLI agent (Antigravity CLI, Claude Code CLI) và ghi live.json cho Web UI."""
from dataclasses import dataclass, field
import json
from pathlib import Path
import time

from factory.report import scrub
from factory.state import write_json

TOOL_LABELS = {
    "read_file": "Đang đọc",
    "write_file": "Đang viết",
    "edit_file": "Đang sửa",
    "run_command": "Đang chạy lệnh",
    "grep_search": "Đang tìm kiếm",
    "find_by_name": "Đang tìm file",
    "list_dir": "Đang xem thư mục",
    "Read": "Đang đọc",
    "Write": "Đang viết",
    "Edit": "Đang sửa",
    "Bash": "Đang chạy lệnh",
    "Grep": "Đang tìm kiếm",
    "Glob": "Đang tìm file",
}


@dataclass
class LiveEvent:
    kind: str              # tool | response | result | error
    action: str = ""       # mô tả ngắn gọn tiếng Việt để hiện trên bảng Robot 3E
    tool: str = ""
    state: str = ""        # running | done | failed


@dataclass
class StreamState:
    session_id: str | None = None
    response_parts: list = field(default_factory=list)
    final_response: str | None = None
    result_status: str | None = None
    error: str | None = None
    usage: dict = field(default_factory=dict)
    done: bool = False
    tools_done: int = 0
    last_action: str = ""
    _seen_tools: set = field(default_factory=set)

    @property
    def response_text(self):
        if self.final_response is not None:
            return self.final_response
        return "".join(self.response_parts)


def _short_target(params, workdir=None):
    if not isinstance(params, dict):
        return ""
    for key in ("Path", "path", "file_path", "TargetFile", "CommandLine", "command", "Query", "query", "pattern"):
        val = params.get(key)
        if isinstance(val, str) and val.strip():
            text = val.strip()
            if workdir and key in ("Path", "path", "file_path", "TargetFile"):
                try:
                    rel = Path(text).resolve().relative_to(Path(workdir).resolve()).as_posix()
                    text = rel
                except (OSError, ValueError):
                    text = Path(text).name or text
            return scrub(" ".join(text.split()))[:80]
    return ""


def _describe_tool(tool_name, params, workdir=None):
    verb = TOOL_LABELS.get(tool_name, f"Đang dùng {tool_name}" if tool_name else "Đang thao tác")
    target = _short_target(params, workdir)
    return f"{verb} {target}".strip()[:120]


def parse_antigravity_line(line, state, workdir=None):
    """Parse 1 dòng NDJSON từ `agy --output-format stream-json`. Cập nhật state tại chỗ."""
    line = (line or "").strip()
    if not line or not line.startswith("{"):
        return None
    try:
        data = json.loads(line)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None

    step = data.get("step_update") if isinstance(data.get("step_update"), dict) else None
    result = data.get("result") if isinstance(data.get("result"), dict) else None
    conv = (data.get("conversation_id")
            or (step and step.get("conversation_id"))
            or (result and result.get("conversation_id")))
    if isinstance(conv, str) and conv:
        state.session_id = conv

    if step:
        stype = step.get("step_type")
        if stype == "agent_response":
            delta = step.get("text_delta")
            if isinstance(delta, str) and delta:
                state.response_parts.append(delta)
            state.last_action = "Đang suy luận và tổng hợp kết quả"
            return LiveEvent("response", state.last_action, state="done" if step.get("state") == "DONE" else "running")
        if stype == "tool":
            info = step.get("tool_info") if isinstance(step.get("tool_info"), dict) else {}
            name = step.get("tool_name") or info.get("name") or ""
            params = info.get("parameters") or step.get("parameters") or {}
            tstate = "failed" if info.get("error") else ("done" if step.get("state") == "DONE" else "running")
            idx = step.get("step_index")
            if tstate == "done" and idx is not None and idx not in state._seen_tools:
                state._seen_tools.add(idx)
                state.tools_done += 1
            action = _describe_tool(name, params, workdir)
            state.last_action = action
            return LiveEvent("tool", action, tool=name, state=tstate)

    if data.get("event") == "result" and result is not None:
        state.result_status = result.get("status")
        if isinstance(result.get("usage"), dict):
            state.usage = result["usage"]
        if isinstance(result.get("response"), str):
            state.final_response = result["response"]
        if result.get("finished_reason") != "interrupted":
            state.done = True
        if state.result_status != "SUCCESS":
            err = result.get("error")
            state.error = err if isinstance(err, str) and err else f"status {state.result_status}"
            return LiveEvent("error", scrub(state.error)[:120], state="failed")
        return LiveEvent("result", "Hoàn tất bước làm việc", state="done")

    # Hỗ trợ dạng JSON đơn lẻ (tương thích ngược khi CLI in 1 object kết quả ở cuối).
    if "status" in data and "event" not in data and "step_update" not in data:
        state.result_status = data.get("status")
        if isinstance(data.get("usage"), dict):
            state.usage = data["usage"]
        if isinstance(data.get("response"), str):
            state.final_response = data["response"]
        state.done = True
        if state.result_status != "SUCCESS":
            err = data.get("error")
            state.error = err if isinstance(err, str) and err else f"status {state.result_status}"
            return LiveEvent("error", scrub(state.error)[:120], state="failed")
        return LiveEvent("result", "Hoàn tất bước làm việc", state="done")
    return None


def parse_claude_code_line(line, state, workdir=None):
    """Parse 1 dòng NDJSON từ `claude -p --output-format stream-json --verbose` (dành cho Claude Code CLI)."""
    line = (line or "").strip()
    if not line or not line.startswith("{"):
        return None
    try:
        data = json.loads(line)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    sid = data.get("session_id")
    if isinstance(sid, str) and sid:
        state.session_id = sid
    dtype = data.get("type")
    if dtype == "assistant":
        msg = data.get("message") if isinstance(data.get("message"), dict) else {}
        for block in msg.get("content") or ():
            if not isinstance(block, dict):
                continue
            btype = block.get("type")
            if btype == "tool_use":
                name = block.get("name", "")
                action = _describe_tool(name, block.get("input") or {}, workdir)
                state.last_action = action
                bid = block.get("id")
                if bid and bid not in state._seen_tools:
                    state._seen_tools.add(bid)
                    state.tools_done += 1
                return LiveEvent("tool", action, tool=name, state="running")
            if btype == "text" and isinstance(block.get("text"), str):
                state.response_parts.append(block["text"])
                state.last_action = "Đang tổng hợp câu trả lời"
                return LiveEvent("response", state.last_action, state="running")
    if dtype == "result":
        state.done = True
        if isinstance(data.get("usage"), dict):
            state.usage = data["usage"]
        if isinstance(data.get("result"), str):
            state.final_response = data["result"]
        if data.get("is_error") or data.get("subtype") == "error_during_execution":
            state.result_status = "ERROR"
            state.error = str(data.get("result") or data.get("error") or "Claude Code báo lỗi")
            return LiveEvent("error", scrub(state.error)[:120], state="failed")
        state.result_status = "SUCCESS"
        return LiveEvent("result", "Hoàn tất bước làm việc", state="done")
    return None


class LiveTracker:
    """Ghi trạng thái trực tiếp của agent vào <run_folder>/live.json (giới hạn tần suất ghi để nhẹ đĩa)."""

    def __init__(self, run_folder, *, role, feature, worker="", model="", min_interval=0.5):
        self.path = Path(run_folder) / "live.json"
        self.meta = {"role": role, "feature": feature, "worker": worker, "model": model}
        self.min_interval = min_interval
        self._last_write = 0.0

    def update(self, event, state, *, force=False):
        if not event or not event.action:
            return
        now = time.monotonic()
        if not force and now - self._last_write < self.min_interval:
            return
        self._last_write = now
        try:
            write_json(self.path, {
                **self.meta,
                "updated": int(time.time()),
                "action": event.action,
                "tool": event.tool,
                "tools_done": state.tools_done,
            })
        except OSError:
            pass

    def clear(self):
        try:
            self.path.unlink(missing_ok=True)
        except OSError:
            pass


def read_live(run_folder, max_age=20):
    """Đọc hành động mới nhất trong live.json nếu còn nóng (trong max_age giây)."""
    path = Path(run_folder) / "live.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and time.time() - float(data.get("updated", 0)) <= max_age:
            return data
    except (OSError, ValueError, TypeError):
        pass
    return None
