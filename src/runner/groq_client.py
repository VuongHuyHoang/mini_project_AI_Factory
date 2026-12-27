"""Gọi Groq qua Chat Completions API. Tài liệu: https://console.groq.com/docs"""
import groq

from src.runner.base import Reply, RunnerError, describe_error

DEFAULT_MODEL = "openai/gpt-oss-120b"
# Gói miễn phí giới hạn 8.000 token mỗi phút, tính cả prompt, nên không đặt quá cao.
MAX_TOKENS = 5000


class GroqRunner:
    tool = "groq"

    def __init__(self, api_key, model=DEFAULT_MODEL, **client_options):
        self.model = model
        # Khi vượt giới hạn mỗi phút, SDK tự chờ rồi gọi lại.
        options = {"timeout": 180, "max_retries": 5, **client_options}
        self.client = groq.Groq(api_key=api_key, **options)

    def generate(self, prompt):
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                max_completion_tokens=MAX_TOKENS,
                reasoning_effort="medium",
                include_reasoning=False,
            )
        except groq.APIError as error:
            raise RunnerError(describe_error(error)) from None
        choice = response.choices[0]
        if choice.finish_reason != "stop":  # ví dụ length
            raise RunnerError(f"Groq dừng vì {choice.finish_reason}")
        usage = response.usage
        return Reply(choice.message.content or "",
                     usage.prompt_tokens if usage else None, usage.completion_tokens if usage else None)
