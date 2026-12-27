"""Nối các bước: Guard -> Redact -> Prompt -> Runner -> Validator -> QA -> Audit log."""
import time
import uuid
from dataclasses import dataclass
from datetime import datetime

from src.audit.audit_log import DEFAULT_LOG, write_entry
from src.config import VIETNAM
from src.guard.input_guard import TASK_TYPES, check_input
from src.prompt.builder import build_prompt, detect_usecase, escape_tags
from src.qa.gate import evaluate
from src.redact.redactor import redact
from src.runner.base import RunnerError
from src.validator.json_validator import validate_output

MAX_RETRIES = 2


@dataclass
class PipelineResult:
    entry: dict           # dòng audit log vừa ghi
    output: dict | None   # JSON hợp lệ của LLM, None nếu không có
    # Nội dung đã che được gửi tới model, None nếu không gửi. Chỉ để hiển thị, không ghi vào log.
    sent: dict | None = None


def run(task_type, request, code="", *, runner, usecase="auto", prompt_version=None, log_path=DEFAULT_LOG,
        sample_id=None, on_step=lambda text, previous_ok=True: None):
    """on_step được gọi khi bắt đầu mỗi bước, kèm bước trước có đạt không. Chỉ dùng để hiển thị."""
    entry = {
        "timestamp": datetime.now(VIETNAM).isoformat(timespec="seconds"),
        "run_id": str(uuid.uuid4()),
        "task_type": task_type if task_type in TASK_TYPES else None,
        "tool": runner.tool,
        "model": runner.model,
        "prompt_version": None,
        "input_status": "valid",
        "redaction": {"status": "not_run", "findings": []},
        "llm_called": False,
        "retry_count": 0,
        "json_status": "not_run",
        "json_errors": [],
        "qa": {"syntax": "not_run", "safety": "not_run", "logic": "not_run"},
        "decision": "Reject",
        "reason": "",
        "sample_id": sample_id,
        "usage": {"latency_ms": 0, "input_tokens": None, "output_tokens": None},
    }

    sent = None

    def finish(reason, output=None, ok=False):
        on_step("Ghi audit log", ok)
        entry["reason"] = reason
        write_entry(entry, log_path)
        return PipelineResult(entry, output, sent)

    # 1. Input Guard
    on_step("Kiểm tra input")
    problem = check_input(task_type, request, code)
    if problem:
        entry["input_status"] = "invalid"
        return finish(problem)

    # 2. Classify & Redact
    on_step("Phân loại và che dữ liệu nhạy cảm")
    redaction = redact(request, code)
    entry["redaction"] = {"status": redaction.status, "findings": redaction.findings}
    if redaction.status == "blocked":
        return finish("Input bị Blocked, không gọi LLM")
    labels = [f"[{f['type'].upper()}]" for f in redaction.findings]
    masked_in_code = sum(redaction.texts[1].count(x) - code.count(x) for x in labels)
    request, code = redaction.texts  # từ đây chỉ dùng dữ liệu đã che

    # 3-4. Prompt Builder + Library
    on_step("Tạo prompt")
    if usecase == "auto":
        usecase = detect_usecase(request, code)
    entry["prompt_version"], prompt = build_prompt(task_type, request, code, usecase, prompt_version)

    sent = {"request": escape_tags(request.strip()), "code_lines": len(code.strip().splitlines()),
            "masked_in_code": masked_in_code, "labels": labels, "prompt": prompt}

    # 5-6. Model Runner + Validator, retry có giới hạn khi JSON lỗi
    entry["llm_called"] = True
    message = prompt
    json_ok = True
    usage = entry["usage"]
    for attempt in range(MAX_RETRIES + 1):
        entry["retry_count"] = attempt
        on_step(f"Gọi model {runner.model}" + (f" (retry {attempt}/{MAX_RETRIES})" if attempt else ""), json_ok)
        started = time.perf_counter()
        try:
            try:
                reply = runner.generate(message)
            finally:
                usage["latency_ms"] += round((time.perf_counter() - started) * 1000)
        except RunnerError as error:
            entry["json_status"] = "invalid" if entry["json_errors"] else "not_run"
            return finish(f"Không gọi được model: {error}"[:300])
        for name in ("input_tokens", "output_tokens"):
            if getattr(reply, name) is not None:
                usage[name] = (usage[name] or 0) + getattr(reply, name)
        on_step("Kiểm tra JSON")
        checked = validate_output(reply.text, task_type)
        if checked.data is not None:
            break
        json_ok = False
        entry["json_errors"] += checked.errors
        problems = "\n".join(f"- {m}" for m in checked.messages[:10])
        message = f"{prompt}\n\nLần trả lời trước không hợp lệ:\n{problems}\nHãy trả về lại toàn bộ JSON đúng schema."
    else:
        entry["json_status"] = "invalid"
        return finish(f"JSON vẫn lỗi sau {MAX_RETRIES} lần retry")
    entry["json_status"] = "valid"

    # 7. QA/QC Gate
    on_step("Kiểm tra code: syntax, safety, logic")
    qa = evaluate(task_type, checked.data, code, usecase)
    entry["qa"] = {"syntax": qa.syntax, "safety": qa.safety, "logic": qa.logic}
    entry["decision"] = qa.decision
    return finish(qa.reason, checked.data, ok="fail" not in entry["qa"].values())
