"""Chọn runner theo tên. SDK chỉ được nạp khi cần, để mock chạy được mà không cần SDK hay API key."""
from src import config
from src.runner.base import RunnerError
from src.runner.mock_client import MockRunner

TOOLS = ("mock", "gemini", "groq")


def get_runner(tool, task_type="generate", scenario="ok"):
    if tool == "mock":
        return MockRunner(task_type, scenario)
    key_name = {"gemini": "GEMINI_API_KEY", "groq": "GROQ_API_KEY"}[tool]
    api_key = config.get(key_name)
    if not api_key:
        raise RunnerError(f"Chưa có {key_name}. Chép .env.example thành .env rồi điền key")
    try:
        if tool == "gemini":
            from src.runner import gemini_client as client
            return client.GeminiRunner(api_key, config.get("GEMINI_MODEL", client.DEFAULT_MODEL))
        from src.runner import groq_client as client
        return client.GroqRunner(api_key, config.get("GROQ_MODEL", client.DEFAULT_MODEL))
    except ImportError:
        raise RunnerError("Chưa cài SDK. Chạy: python -m pip install -r requirements.txt") from None
