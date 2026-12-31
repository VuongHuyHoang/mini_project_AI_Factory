"""Gọi Gemini kèm ảnh. Dùng lại kết nối của GeminiRunner trong src/, vì runner đó chỉ gửi chữ.

Tài liệu: https://aistudio.google.com/docs/image-understanding
"""
import base64
from pathlib import Path

from src.runner.base import Reply, RunnerError, describe_error
from src.runner.gemini_client import MAX_TOKENS

TIMEOUT = 120


class SeeingGemini:
    tool = "gemini"

    def __init__(self, runner):
        self.model, self.client = runner.model, runner.client

    def look(self, prompt, images):
        """images là [(mã ảnh, đường dẫn file jpg)]. Mã đứng ngay trước ảnh để model biết ảnh nào là ảnh nào."""
        parts = [{"type": "text", "text": prompt}]
        for name, path in images:
            parts += [{"type": "text", "text": f"Ảnh {name}:"},
                      {"type": "image", "mime_type": "image/jpeg", "data": base64.b64encode(Path(path).read_bytes()).decode()}]
        try:
            response = self.client.interactions.create(
                model=self.model, input=parts, store=False,
                generation_config={"max_output_tokens": MAX_TOKENS, "thinking_level": "medium"}, timeout=TIMEOUT)
        except Exception as error:  # SDK chưa công khai lớp lỗi của Interactions API
            raise RunnerError(describe_error(error)) from None
        if response.status != "completed":
            raise RunnerError(f"Gemini dừng với trạng thái {response.status}")
        usage = response.usage
        if usage is None:
            return Reply(response.output_text or "")
        return Reply(response.output_text or "", usage.total_input_tokens, (usage.total_output_tokens or 0) + (usage.total_thought_tokens or 0))
