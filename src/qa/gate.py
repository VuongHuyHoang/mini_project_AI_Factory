"""Bước 7: kiểm tra Syntax / Safety / Logic rồi quyết định Accept / Fix / Reject."""
from dataclasses import dataclass

from src.qa import discount_spec
from src.qa.code_runner import find_unsafe, is_safe, parse, run_cases


@dataclass
class QAResult:
    syntax: str
    safety: str
    logic: str
    decision: str
    reason: str


def _test_discount(code):
    return run_cases(code, discount_spec.FUNCTION, discount_spec.cases())


def _input_has_bug(code):
    """Code đầu vào có lỗi thật không? None nếu không xác định được."""
    tree = parse(code)
    if tree is None:
        return True
    if not is_safe(tree):
        return None
    result = _test_discount(code)
    if result.status == "missing":  # tên hàm hoặc tham số khác quy ước nên không test được
        return None
    return not result.all_passed


def _check_logic(task_type, output, input_code):
    """Trả về (kết quả, lý do). Bài discount mới có đáp án để kiểm tra."""
    if output["code"].strip():
        result = _test_discount(output["code"])
        if not result.all_passed:
            why = {"ok": "", "missing": ", thiếu hàm calculate_discount đúng tham số",
                   "load_error": ", code lỗi ngay khi nạp", "timeout": ", chạy quá thời gian"}.get(result.status, ", code bị dừng đột ngột")
            return "fail", f"Logic discount sai: đạt {result.passed}/{result.total} test{why}"
        if task_type != "review":
            return "pass", f"Đạt {result.passed}/{result.total} test discount"

    # Review: so nhận xét của model với kết quả chạy test trên code đầu vào.
    has_bug = _input_has_bug(input_code)
    if has_bug is None:
        return "not_applicable", "Không chạy test được trên code đầu vào, cần người xem lại"
    reported = any(i["severity"] in ("medium", "high") for i in output["issues"])
    if has_bug and not reported:
        return "fail", "Code đầu vào có lỗi nhưng review không phát hiện"
    if reported and not has_bug:
        return "fail", "Review báo lỗi nhưng code đầu vào đạt mọi test"
    return "pass", "Kết luận review khớp với kết quả chạy test trên code đầu vào"


def evaluate(task_type, output, input_code, usecase):
    if output["code"].strip():
        tree = parse(output["code"])
        if tree is None:
            return QAResult("fail", "not_run", "not_run", "Fix", "Code sai cú pháp")
        unsafe = find_unsafe(tree)
        if unsafe:
            return QAResult("pass", "fail", "not_run", "Reject", f"Code không an toàn: {unsafe[:80]}")
        syntax = safety = "pass"
    elif task_type == "review":
        syntax = safety = "not_applicable"
    else:
        return QAResult("fail", "not_run", "not_run", "Fix", "Output không có code")

    if usecase != "discount":
        return QAResult(syntax, safety, "not_applicable", "Fix",
                        "Chưa kiểm tra được logic, cần người xem lại")
    logic, reason = _check_logic(task_type, output, input_code)
    return QAResult(syntax, safety, logic, "Accept" if logic == "pass" else "Fix", reason)
