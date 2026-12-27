"""Gọi Gemini qua Interactions API. Tài liệu: https://aistudio.google.com/docs"""
from google import genai
from google.genai import types

from src.runner.base import Reply, RunnerError, describe_error

DEFAULT_MODEL = "gemini-3.5-flash-lite"
MAX_TOKENS = 16000


class GeminiRunner:
    tool = "gemini"

    def __init__(self, api_key, model=DEFAULT_MODEL, **http_options):
        self.model = model
        options = {"retry_options": types.HttpRetryOptions(attempts=3), **http_options}
        self.client = genai.Client(api_key=api_key, http_options=types.HttpOptions(**options))

    def generate(self, prompt):
        try:
            response = self.client.interactions.create(
                model=self.model,
                input=prompt,
                store=False,  # không lưu hội thoại trên server
                generation_config={"max_output_tokens": MAX_TOKENS, "thinking_level": "medium"},
                timeout=60,
            )
        except Exception as error:  # SDK chưa công khai lớp lỗi của Interactions API
            raise RunnerError(describe_error(error)) from None
        if response.status != "completed":  # ví dụ incomplete, failed
            raise RunnerError(f"Gemini dừng với trạng thái {response.status}")
        usage = response.usage
        if usage is None:
            return Reply(response.output_text or "")
        return Reply(response.output_text or "", usage.total_input_tokens,
                     (usage.total_output_tokens or 0) + (usage.total_thought_tokens or 0))
