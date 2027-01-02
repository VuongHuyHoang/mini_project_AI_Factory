"""Dạng kết quả chung của mọi coding agent (Antigravity CLI, Claude Code CLI, Mock...)."""
from dataclasses import dataclass, field


@dataclass
class AgentResult:
    status: str        # ok | error | quota | timeout | unsafe. "ok" chỉ nói agent chạy xong, không nói code đúng
    text: str          # câu trả lời, hoặc mô tả lỗi
    notices: str = ""  # stderr, ví dụ thông báo bị từ chối quyền
    usage: dict = field(default_factory=dict)  # số token, rỗng nếu không có
    seconds: float = 0.0
    session_id: str | None = None  # conversation_id / session_id để giữ phiên khi sửa lỗi
    stalled: bool = False          # True nếu dừng sớm do im lặng vượt stall_timeout
    model: str = ""                # model thực tế đã chạy (hữu ích khi WorkerPool tự failover)
    worker: str = ""               # tên worker trong WorkerPool
    bucket: str = ""               # nhóm hạn mức đã dùng ("gemini", "3p", "claude-pro"...)
