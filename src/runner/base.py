"""Bước 5: interface chung. Mọi runner có `tool`, `model` và `generate(prompt) -> Reply`."""
from dataclasses import dataclass


@dataclass
class Reply:
    text: str
    input_tokens: int | None = None   # None nếu không có số liệu, ví dụ mock
    output_tokens: int | None = None  # gồm cả token suy nghĩ (thinking)


class RunnerError(Exception):
    """Không nhận được câu trả lời dùng được. Nội dung lỗi không được chứa API key."""


def describe_error(error):
    """Mô tả lỗi API bằng tên lỗi và mã HTTP, không chép nội dung server trả về."""
    code = getattr(error, "status_code", None)
    hints = {
        400: "yêu cầu không hợp lệ hoặc API key sai",
        401: "API key sai",
        403: "API key không có quyền",
        404: "không tìm thấy model",
        413: "yêu cầu quá dài so với giới hạn của gói đang dùng",
        429: "vượt giới hạn số lần gọi hoặc hết quota",
    }
    hint = hints.get(code, "lỗi phía server" if code and code >= 500 else "")
    detail = ", ".join(str(x) for x in (code and f"HTTP {code}", hint) if x)
    return type(error).__name__ + (f" ({detail})" if detail else "")
