"""Chạy SDK thật với server giả trên localhost: không cần API key, không tốn phí."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from src import config
from src.runner.base import RunnerError
from src.runner.model_runner import get_runner

KEY = "khoa-gia-de-test"


@pytest.fixture
def server():
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            srv.requests.append(json.loads(self.rfile.read(int(self.headers["content-length"]))))
            status, body = srv.reply
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    srv = HTTPServer(("127.0.0.1", 0), Handler)
    srv.requests = []
    srv.url = f"http://127.0.0.1:{srv.server_port}"
    threading.Thread(target=srv.serve_forever, args=(0.02,), daemon=True).start()
    yield srv
    srv.shutdown()
    srv.server_close()


def groq(server):
    pytest.importorskip("groq")
    from src.runner.groq_client import GroqRunner
    return GroqRunner(KEY, base_url=server.url, max_retries=0)


def gemini(server):
    genai = pytest.importorskip("google.genai")
    from src.runner.gemini_client import GeminiRunner
    return GeminiRunner(KEY, base_url=server.url, retry_options=genai.types.HttpRetryOptions(attempts=1))


def groq_body(finish="stop"):
    return {"id": "g", "object": "chat.completion", "created": 1, "model": "x",
            "choices": [{"index": 0, "finish_reason": finish, "message": {"role": "assistant", "content": "{}"}}],
            "usage": {"prompt_tokens": 5, "completion_tokens": 7, "total_tokens": 12}}


def gemini_body(status="completed"):
    return {"id": "i", "status": status,
            "steps": [{"type": "model_output", "content": [{"type": "text", "text": "{}"}]}],
            "usage": {"total_input_tokens": 5, "total_output_tokens": 3, "total_thought_tokens": 4}}


@pytest.mark.parametrize("make, body", [(groq, groq_body()), (gemini, gemini_body())])
def test_reply(server, make, body):
    server.reply = (200, body)
    reply = make(server).generate("xin chào")
    assert (reply.text, reply.input_tokens, reply.output_tokens) == ("{}", 5, 7)
    assert "xin chào" in json.dumps(server.requests[0], ensure_ascii=False)


def test_groq_fits_free_plan():
    """Prompt dài nhất trong bộ mẫu cộng token trả lời phải dưới 8.000 token mỗi phút."""
    pytest.importorskip("groq")
    from src.evaluation import load_samples
    from src.guard.input_guard import estimate_tokens
    from src.prompt.builder import build_prompt
    from src.runner.groq_client import MAX_TOKENS
    longest = max(estimate_tokens(build_prompt(s["task_type"], s["request"], s["code"], "discount")[1])
                  for s in load_samples())
    assert longest + MAX_TOKENS < 8000


def test_gemini_does_not_store(server):
    server.reply = (200, gemini_body())
    gemini(server).generate("x")
    assert server.requests[0]["store"] is False


@pytest.mark.parametrize("make, body", [
    (groq, groq_body("length")), (gemini, gemini_body("incomplete")),
])
def test_unfinished_reply_is_error(server, make, body):
    server.reply = (200, body)
    with pytest.raises(RunnerError):
        make(server).generate("x")


@pytest.mark.parametrize("make", [groq, gemini])
@pytest.mark.parametrize("status", [400, 401, 404, 413, 429, 500])
def test_http_error_hides_server_text(server, make, status):
    server.reply = (status, {"type": "error", "error": {"type": "x", "code": status, "message": f"lộ {KEY}"}})
    with pytest.raises(RunnerError) as info:
        make(server).generate("x")
    assert str(status) in str(info.value) and KEY not in str(info.value)


def test_config_reads_env_file(tmp_path, monkeypatch):
    pytest.importorskip("dotenv")
    env = tmp_path / ".env"
    env.write_text("TEST_KEY_A= abc \nTEST_KEY_B=\n", encoding="utf-8")
    monkeypatch.setattr(config, "ENV_FILE", env)
    assert config.get("TEST_KEY_A") == "abc"
    assert config.get("TEST_KEY_B", "mặc định") == "mặc định"
    monkeypatch.setenv("TEST_KEY_A", "từ môi trường")
    assert config.get("TEST_KEY_A") == "từ môi trường"


@pytest.mark.parametrize("tool", ["gemini", "groq"])
def test_missing_key_message(tool, monkeypatch):
    monkeypatch.setattr(config, "get", lambda name, default=None: default)
    with pytest.raises(RunnerError, match="API_KEY"):
        get_runner(tool)
