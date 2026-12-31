from factory import audit, run_report, state

CHECKS = [{"name": "api_tests", "passed": True, "seconds": 2.0}, {"name": "e2e", "passed": False, "seconds": 9.5}]


def make(tmp_path, agent):
    run = state.Run.create(tmp_path, agent, "App công việc")
    run.data["features"] = [{"name": "tasks", "status": "done", "tester_calls": 1, "coder_calls": 2}]
    run.data["calls"] = {"analyst": 1, "antigravity": 3}
    run.set("needs_review")
    audit.write(run, "analyst", tool="gemini", model="g", status="ok", seconds=3.0, usage={"input_tokens": 5, "output_tokens": 6})
    audit.write(run, "coder", feature="tasks", tool="antigravity", model="neon", attempt=1, status="ok", seconds=100.0,
                usage={"total_tokens": 50}, quota=[{"id": "gemini-weekly", "remaining": 0.98}])
    audit.write(run, "checks", feature="tasks", attempt=1, checks=CHECKS, decision="fail", locked=["a|b.ts"], reason="Lỗi ở bước e2e")
    return run_report.collect(run)


def test_so_lieu_lay_tu_audit_log(tmp_path):
    text = run_report.render(make(tmp_path, "real"))
    for part in ("Gemini/Groq: 1", "Antigravity: 3", "| tasks | done | 1 | 2 |", "Lỗi ở bước e2e", "a\\|b.ts", "98%", "100.0", "e2e"):
        assert part in text, part
    assert "MOCK" not in text


def test_mock_luon_ghi_ro(tmp_path):
    assert "MOCK" in run_report.render(make(tmp_path, "mock")).splitlines()[2]
