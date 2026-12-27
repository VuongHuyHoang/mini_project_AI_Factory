"""Bước 1: kiểm tra input trước khi xử lý."""
import math

TASK_TYPES = ("debug", "review", "generate")
MAX_TOKENS = 4000


def estimate_tokens(text):
    """Ước lượng thận trọng: 3 byte UTF-8 tính là 1 token."""
    return math.ceil(len(text.encode("utf-8", "replace")) / 3)


def check_input(task_type, request, code=""):
    """Trả về lý do lỗi, hoặc None nếu input hợp lệ."""
    if task_type not in TASK_TYPES:
        return "Loại yêu cầu phải là debug, review hoặc generate"
    if not request.strip():
        return "Yêu cầu đang rỗng"
    if task_type != "generate" and not code.strip():
        return f"Yêu cầu {task_type} phải kèm code"
    tokens = estimate_tokens(request + code)
    if tokens > MAX_TOKENS:
        return f"Input khoảng {tokens} token, vượt giới hạn {MAX_TOKENS}"
    return None
