"""Dạng kết quả chung. Mọi agent có `tool` và `run(prompt, workdir, timeout) -> AgentResult`."""
from dataclasses import dataclass, field


@dataclass
class AgentResult:
    status: str        # ok | error | quota | timeout | unsafe. "ok" chỉ nói agent chạy xong, không nói code đúng
    text: str          # câu trả lời, hoặc mô tả lỗi
    notices: str = ""  # stderr, ví dụ thông báo bị từ chối quyền
    usage: dict = field(default_factory=dict)  # số token, rỗng nếu không có
    seconds: float = 0.0
