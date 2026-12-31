"""Agent phân tích: Guard và Redact trước, rồi gọi Gemini, dự phòng Groq, để lấy đặc tả."""
import json
import time
from dataclasses import dataclass, field

from factory import workspace
from factory.palettes import PALETTES, STYLES
from factory.prompt import escape, fill
from factory.spec import RESERVED_FIELDS, parse_spec, without_relations
from src.guard.input_guard import check_input
from src.redact.redactor import redact
from src.runner.base import RunnerError

PROMPT = "analyst_v5"
MAX_RETRIES = 2
MAX_CALLS = MAX_RETRIES + 2  # thêm một lần khi đổi sang runner dự phòng


@dataclass
class Prepared:
    text: str | None     # đã che; None thì không được gọi model
    reason: str | None
    findings: list = field(default_factory=list)  # chỉ loại dữ liệu và số lượng


@dataclass
class Analysis:
    spec: dict | None = None
    reason: str = ""
    tool: str = ""
    model: str = ""
    retries: int = 0
    errors: list = field(default_factory=list)
    failures: list = field(default_factory=list)  # runner không gọi được, kể cả khi runner sau thành công
    rejected: list = field(default_factory=list)  # (câu trả lời sai, các lỗi của nó)
    usage: dict = field(default_factory=dict)
    seconds: float = 0.0


def prepare(text):
    problem = check_input("generate", text)
    if problem:
        return Prepared(None, problem)
    result = redact(text)
    if result.status == "blocked":
        return Prepared(None, "Nội dung có dữ liệu bị cấm (Blocked), không gọi model", result.findings)
    return Prepared(result.texts[0].strip(), None, result.findings)


def build_prompt(request, previous=None, note=None):
    extra = revise = ""
    if previous is not None:
        revise = " Đây là lần sửa: giữ nguyên mọi phần của `previous_spec` mà `note` không yêu cầu đổi, kể cả `name`."
        extra = (f"\n<previous_spec>\n{escape(json.dumps(without_relations(previous), ensure_ascii=False))}\n</previous_spec>\n"
                 f"\n<note>\n{escape(note)}\n</note>")
    return fill(PROMPT, request=escape(request), previous=extra, revise=revise,
                colors=", ".join(f"`{name}` ({p['label'].lower()})" for name, p in PALETTES.items()),
                styles=", ".join(f"`{name}` ({s['label'].lower()})" for name, s in STYLES.items()),
                banned_features=", ".join(sorted(workspace.RESERVED | {workspace.SAMPLE})),
                banned_fields=", ".join(sorted(RESERVED_FIELDS)))


def analyse(request, runners, *, previous=None, note=None, on_call=lambda runner: None):
    """Chỉ nhận nội dung đã qua prepare(). on_call chạy trước mỗi lần gọi, để số lần gọi luôn được ghi lại."""
    prompt = message = build_prompt(request, previous, note)
    result, queue, calls = Analysis(), list(runners), 0
    started = time.perf_counter()
    while queue and calls < MAX_CALLS and result.retries <= MAX_RETRIES:
        runner = queue[0]
        result.tool, result.model = runner.tool, runner.model
        on_call(runner)
        calls += 1
        try:
            reply = runner.generate(message)
        except RunnerError as error:
            result.reason = f"Không gọi được {runner.tool}: {error}"[:300]
            result.failures.append(result.reason)
            queue.pop(0)
            continue
        for name in ("input_tokens", "output_tokens"):
            if getattr(reply, name) is not None:
                result.usage[name] = result.usage.get(name, 0) + getattr(reply, name)
        checked = parse_spec(reply.text, draft=True)
        if checked.data is not None:
            result.spec, result.reason = checked.data, ""
            break
        result.rejected.append((reply.text, checked.messages))
        result.errors += [e for e in checked.errors if e not in result.errors]
        result.reason = f"JSON của agent phân tích vẫn sai sau các lần thử lại: {', '.join(result.errors)}"
        result.retries += 1
        problems = "\n".join(f"- {m}" for m in checked.messages[:10])
        message = f"{prompt}\nLần trả lời trước không hợp lệ:\n{problems}\nHãy trả về lại toàn bộ JSON đúng quy định.\n"
    result.retries = min(result.retries, MAX_RETRIES)
    result.seconds = round(time.perf_counter() - started, 1)
    return result
