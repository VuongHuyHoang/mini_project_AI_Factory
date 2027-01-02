"""Agent hỏi lại: tối đa 3 câu trước khi viết đặc tả. Không hỏi được thì bỏ qua, không cản việc tạo app."""
import json
import time
from pathlib import Path

from jsonschema import Draft202012Validator

from factory.analyst import Analysis
from factory.prompt import escape, fill
from factory.spec import load_json
from src.runner.base import RunnerError

PROMPT = "questioner_v1"
MAX_CALLS = 2
MAX_ANSWER = 500
_VALIDATOR = Draft202012Validator(json.loads((Path(__file__).with_name("schemas") / "questions.schema.json").read_text(encoding="utf-8")))


def _parse(raw):
    """(câu hỏi, lỗi). Câu hỏi là None nếu sai dạng."""
    try:
        reply = load_json(raw)
    except (ValueError, RecursionError):
        return None, "không parse được JSON"
    problems = [f"{'.'.join(str(p) for p in e.absolute_path) or 'object gốc'}: vi phạm {e.validator}" for e in _VALIDATOR.iter_errors(reply)]
    return (None, "; ".join(problems[:5])) if problems else (reply["questions"], "")


def ask(request, runners, on_call=lambda runner: None):
    """request đã qua analyst.prepare(). Trả về (câu hỏi, kết quả để ghi log)."""
    result, queue, retry, questions = Analysis(), list(runners), "", None
    started = time.perf_counter()
    for _ in range(MAX_CALLS):
        if not queue:
            break
        runner = queue[0]
        result.tool, result.model = runner.tool, runner.model
        on_call(runner)
        try:
            reply = runner.generate(fill(PROMPT, request=escape(request), retry=retry))
        except RunnerError as error:
            result.reason = f"Không gọi được {runner.tool}: {error}"[:300]
            result.failures.append(result.reason)
            queue.pop(0)
            continue
        for name in ("input_tokens", "output_tokens"):
            if getattr(reply, name) is not None:
                result.usage[name] = result.usage.get(name, 0) + getattr(reply, name)
        questions, problem = _parse(reply.text)
        if questions is not None:
            result.reason = ""
            break
        result.retries += 1
        result.reason = f"Câu hỏi sai dạng: {problem}"
        retry = f"\nLần trả lời trước không hợp lệ: {problem}. Hãy trả về lại JSON đúng dạng.\n"
    result.seconds = round(time.perf_counter() - started, 1)
    return questions or [], result


def with_answers(request, questions, answers):
    """Yêu cầu kèm câu trả lời, để agent phân tích và kiến trúc cùng đọc."""
    if not questions or answers is None:
        return request
    lines = [f"- {q['question']} {a or 'Bạn tự quyết định, và ghi điều đã chọn vào assumptions.'}" for q, a in zip(questions, answers)]
    return f"{request}\n\nTrả lời của người dùng cho các câu hỏi thêm:\n" + "\n".join(lines)


def describe(run_id, questions):
    lines = ["AI muốn hỏi thêm trước khi viết đặc tả:"]
    for number, item in enumerate(questions, 1):
        lines += [f"{number}. {item['question']}", *(f"   - {option}" for option in item["options"])]
    example = " ".join(["--answer \"...\""] * len(questions))
    return "\n".join([*lines, f"Trả lời theo đúng thứ tự, để trống \"\" là AI tự quyết định:\n  python -m factory.cli answer {run_id} {example} --yes"])
