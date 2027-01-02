from datetime import datetime, timezone
import json

import pytest

from factory import state, waiting
from factory.agents.base import AgentResult
from factory.agents.pool import CliTextRunner, WorkerPool


class StubWorker:
    def __init__(self, name, tool, model, bucket, results, quotas):
        self.name, self.tool, self.model, self.bucket = name, tool, model, bucket
        self.results = list(results)
        self.quotas = list(quotas)
        self.calls = []
        self.stream = True

    def run(self, prompt, workdir, timeout=600, hidden=(), **kwargs):
        self.calls.append((prompt, kwargs))
        if self.results:
            out = self.results.pop(0)
            return out if isinstance(out, AgentResult) else AgentResult(out, "ok", model=self.model, worker=self.name, bucket=self.bucket)
        return AgentResult("ok", "xong", model=self.model, worker=self.name, bucket=self.bucket, session_id=f"s-{self.name}")

    def quota(self):
        return self.quotas[0] if len(self.quotas) == 1 else self.quotas.pop(0)


def test_worker_pool_tu_dong_failover_tu_3p_sang_gemini(tmp_path):
    now = [1000.0]
    w_claude = StubWorker("agy-claude", "antigravity", "claude-sonnet-5-5-high", "3p",
                          [AgentResult("quota", "3p limit hit", model="claude-sonnet-5-5-high", worker="agy-claude", bucket="3p")],
                          [[{"id": "3p-5h", "remaining": 0.8}, {"id": "gemini-5h", "remaining": 0.9}]])
    w_gemini = StubWorker("agy-gemini", "antigravity", "gemini-4-carbon-high", "gemini",
                          [AgentResult("ok", "đã viết xong", model="gemini-4-carbon-high", worker="agy-gemini", bucket="gemini", session_id="s-gem")],
                          [[{"id": "3p-5h", "remaining": 0.0}, {"id": "gemini-5h", "remaining": 0.9}]])
    pool = WorkerPool(
        {"agy-claude": w_claude, "agy-gemini": w_gemini},
        {"coder": ["agy-claude", "agy-gemini"], "reviewer": ["agy-gemini", "agy-claude"]},
        cache_file=tmp_path / "q.json", now=lambda: now[0],
    )

    # Coder gọi agy-claude gặp quota -> lập tức đứng thay bằng agy-gemini, không giữ session_id cũ của claude
    res = pool.run_role("coder", "viết tính năng", tmp_path, resume_id="old-session")
    assert res.status == "ok" and res.worker == "agy-gemini" and res.bucket == "gemini"
    assert w_claude.calls[0][1]["resume_id"] == "old-session"
    assert w_gemini.calls[0][1]["resume_id"] is None

    # Trong thời gian cooldown 5 phút, pick("coder") tự né agy-claude
    assert pool.pick("coder").name == "agy-gemini"

    # Hết cooldown (sau 301 giây) và 3p hồi -> agy-claude quay lại làm ưu tiên 1
    now[0] += 305
    w_claude.quotas = [[{"id": "3p-5h", "remaining": 0.9}, {"id": "gemini-5h", "remaining": 0.9}]]
    w_gemini.quotas = w_claude.quotas
    assert pool.pick("coder").name == "agy-claude"


def test_worker_pool_cross_model_va_leo_thang_va_cli_text_runner(tmp_path):
    w_claude = StubWorker("agy-claude", "antigravity", "claude-sonnet-5-5-high", "3p",
                          [AgentResult("ok", '{"ok": true}', model="claude-sonnet-5-5-high", worker="agy-claude", bucket="3p", usage={"total_tokens": 50})],
                          [[{"id": "3p-5h", "remaining": 0.9}, {"id": "gemini-5h", "remaining": 0.9}]])
    w_gemini = StubWorker("agy-gemini", "antigravity", "gemini-4-carbon-high", "gemini",
                          [AgentResult("ok", "gemini ok", model="gemini-4-carbon-high", worker="agy-gemini", bucket="gemini")],
                          [[{"id": "3p-5h", "remaining": 0.9}, {"id": "gemini-5h", "remaining": 0.9}]])
    pool = WorkerPool(
        {"agy-claude": w_claude, "agy-gemini": w_gemini},
        {"coder": ["agy-claude", "agy-gemini"], "reviewer": ["agy-gemini", "agy-claude"]},
        cache_file=None,
    )

    # Nếu Coder dùng gemini -> reviewer tự động né bucket gemini và chọn agy-claude
    assert pool.pick("reviewer", exclude_bucket="gemini").name == "agy-claude"
    # Leo thang (escalate=True) đảo ưu tiên sang worker thứ hai để phá điểm mù
    assert pool.pick("coder", escalate=True).name == "agy-gemini"

    # CliTextRunner gọi chế độ read_only=True và trả Reply chuẩn
    runner = CliTextRunner(pool, tmp_path / "work", role="reviewer", exclude_bucket="gemini")
    reply = runner.generate("review giúp tôi")
    assert json.loads(reply.text) == {"ok": True} and reply.output_tokens == 50
    assert w_claude.calls[-1][1]["read_only"] is True


def test_waiting_da_be_chon_moc_hoi_som_nhat(tmp_path):
    start = datetime(2027, 1, 5, 3, 0, tzinfo=timezone.utc).timestamp()
    def b(bid, left, mins):
        return {"id": bid, "remaining": left, "reset": datetime.fromtimestamp(start + mins * 60, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}

    class MultiClock:
        buckets = ("gemini", "3p")
        def __init__(self):
            self.time = start
            self.replies = [
                [b("gemini-5h", 0.0, 240), b("3p-5h", 0.0, 30)],  # 3p hồi trước (30 phút vs 240 phút)
                [b("gemini-5h", 0.0, 210), b("3p-5h", 1.0, 300)],  # 3p đã hồi -> chạy tiếp ngay!
            ]
        def quota(self):
            return self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        def sleep(self, s):
            self.time += s

    run = state.Run.create(tmp_path, "real", "x")
    run.set("paused", "Hết hạn mức")
    clock = MultiClock()
    assert waiting.wait(run, clock, now=lambda: clock.time, sleep=clock.sleep) is True
    assert (clock.time - start) / 60 == 31  # chỉ đợi 30 + 1 phút của 3p chứ không đợi 240 phút của gemini
