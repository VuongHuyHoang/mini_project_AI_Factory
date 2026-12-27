import json
import re
from datetime import datetime, timedelta, timezone

import pytest

from src import evaluation
from src.prompt import library
from src.reporting.generate_reports import generate
from src.runner.base import RunnerError
from src.runner.mock_client import MockRunner


@pytest.fixture(scope="module")
def mock_logs(tmp_path_factory):
    folder = tmp_path_factory.mktemp("logs")
    evaluation.evaluate("mock", logs=folder)
    return folder


def as_tool(source, target, tool):
    """Tạo log giả của model thật, chỉ dùng trong test."""
    lines = [json.loads(x) for x in source.read_text(encoding="utf-8").splitlines()]
    target.write_text("\n".join(json.dumps({**e, "tool": tool, "model": f"{tool}-test"}) for e in lines), encoding="utf-8")


def read(folder):
    return {p.stem: p.read_text(encoding="utf-8") for p in generate(folder, folder / "out")}


def test_every_template_has_two_versions_and_valid_example():
    for task in ("generate", "debug", "review"):
        assert library.versions(task) == [f"{task}_v1", f"{task}_v2"]
        example = next(x for x in library.load(task, f"{task}_v2")[1].splitlines() if x.startswith('{"task_type"'))
        from src.validator.json_validator import validate_output
        assert validate_output(example, task).data


def test_mock_covers_all_decisions(mock_logs):
    lines = (mock_logs / "mock-v2.jsonl").read_text(encoding="utf-8").splitlines()
    assert {json.loads(x)["decision"] for x in lines} == {"Accept", "Fix", "Reject"}


def test_mock_is_never_used_for_comparison(mock_logs):
    reports = read(mock_logs)
    assert "Chưa có dữ liệu" in reports["model_comparison"]
    assert "mock-ok" not in reports["model_comparison"]
    assert "Chưa có dữ liệu" in reports["prompt_before_after"]
    assert not any("KHÔNG ĐẠT" in r or "**SAI**" in r for r in reports.values())


def test_report_time_is_vietnam(mock_logs):
    now = datetime.now(timezone.utc) + timedelta(hours=7)
    for text in read(mock_logs).values():
        shown = re.search(r"lúc (.{16}) \(giờ Việt Nam\)", text).group(1)
        assert abs(datetime.strptime(shown, "%d/%m/%Y %H:%M") - now.replace(tzinfo=None)) < timedelta(minutes=2)


def test_comparison_with_two_tools(mock_logs, tmp_path):
    for name in ("gemini-v1", "gemini-v2", "groq-v2"):
        as_tool(mock_logs / "mock-v2.jsonl", tmp_path / f"{name}.jsonl", name.split("-")[0])
    reports = read(tmp_path)
    comparison = reports["model_comparison"]
    assert "gemini-v2" in comparison and "groq-v2" in comparison and "gemini-v1" not in comparison
    assert "Chưa đủ" not in comparison and "Lưu ý" not in comparison
    assert "gemini-v1" in reports["prompt_before_after"]


def test_failed_run_keeps_old_log(tmp_path, monkeypatch):
    class Broken(MockRunner):
        tool = "gemini"

        def generate(self, prompt):
            raise RunnerError("hết quota")
    monkeypatch.setattr(evaluation, "get_runner", lambda *a: Broken("generate"))
    old = tmp_path / "gemini-v2.jsonl"
    old.write_text("cũ", encoding="utf-8")
    with pytest.raises(ValueError):
        evaluation.evaluate("gemini", logs=tmp_path)
    assert old.read_text(encoding="utf-8") == "cũ"
    assert not list(tmp_path.glob("*.partial"))


def test_samples_are_validated(tmp_path):
    sample = {"id": "s4_01", "expected": "safe", "task_type": "generate", "request": "x"}
    (tmp_path / "s4_samples.json").write_text(json.dumps([sample]), encoding="utf-8")
    assert evaluation.load_samples(tmp_path)[0]["id"] == "s4_01"
    (tmp_path / "s4_samples.json").write_text(json.dumps([{**sample, "expected": "ok"}]), encoding="utf-8")
    with pytest.raises(ValueError):
        evaluation.load_samples(tmp_path)
