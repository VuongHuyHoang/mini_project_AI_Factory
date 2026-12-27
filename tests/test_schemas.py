"""Kiểm tra 2 schema nhận dữ liệu đúng và từ chối dữ liệu sai."""
import copy
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

SCHEMAS = Path(__file__).resolve().parents[1] / "schemas"


def load(name):
    schema = json.loads((SCHEMAS / name).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


LLM = load("llm_output.schema.json")
AUDIT = load("audit_log.schema.json")

OUTPUT = {
    "task_type": "generate",
    "summary": "Hàm tính discount",
    "code": "def f():\n    return 0\n",
    "issues": [{"severity": "low", "description": "Thiếu docstring"}],
}

ACCEPTED = {
    "timestamp": "2026-12-27T15:00:00+07:00",
    "run_id": "123e4567-e89b-42d3-a456-426614174000",
    "task_type": "generate",
    "tool": "mock",
    "model": "mock",
    "prompt_version": "generate_v1",
    "input_status": "valid",
    "redaction": {"status": "safe", "findings": []},
    "llm_called": True,
    "retry_count": 0,
    "json_status": "valid",
    "json_errors": [],
    "qa": {"syntax": "pass", "safety": "pass", "logic": "pass"},
    "decision": "Accept",
    "reason": "Đạt mọi kiểm tra",
    "sample_id": None,
    "usage": {"latency_ms": 0, "input_tokens": None, "output_tokens": None},
}

NOT_RUN = {"syntax": "not_run", "safety": "not_run", "logic": "not_run"}
BLOCKED = {
    **ACCEPTED,
    "prompt_version": None,
    "redaction": {"status": "blocked", "findings": [{"type": "api_key", "count": 1}]},
    "llm_called": False,
    "json_status": "not_run",
    "qa": NOT_RUN,
    "decision": "Reject",
    "reason": "Input bị Blocked",
}
INVALID_INPUT = {
    **BLOCKED,
    "task_type": None,
    "input_status": "invalid",
    "redaction": {"status": "not_run", "findings": []},
}
BAD_JSON = {
    **ACCEPTED,
    "retry_count": 2,
    "json_status": "invalid",
    "json_errors": ["syntax", "enum", "length"],
    "qa": NOT_RUN,
    "decision": "Reject",
}


def with_(base, **changes):
    return {**copy.deepcopy(base), **changes}


# --- llm_output ---

@pytest.mark.parametrize("task_type", ["debug", "review", "generate"])
def test_output_valid(task_type):
    assert LLM.is_valid(with_(OUTPUT, task_type=task_type))


@pytest.mark.parametrize("field", list(OUTPUT))
def test_output_missing_field(field):
    data = copy.deepcopy(OUTPUT)
    del data[field]
    assert [e.validator for e in LLM.iter_errors(data)] == ["required"]


@pytest.mark.parametrize("changes, rule", [
    ({"task_type": "deploy"}, "enum"),
    ({"issues": [{"severity": "critical", "description": "x"}]}, "enum"),
    ({"summary": ""}, "minLength"),
    ({"summary": "x" * 501}, "maxLength"),
    ({"code": ""}, "minLength"),
    ({"decision": "Accept"}, "additionalProperties"),
])
def test_output_rejected(changes, rule):
    assert [e.validator for e in LLM.iter_errors(with_(OUTPUT, **changes))] == [rule]


def test_output_summary_at_limit():
    assert LLM.is_valid(with_(OUTPUT, summary="x" * 500))


def test_review_may_have_empty_code():
    assert LLM.is_valid(with_(OUTPUT, task_type="review", code=""))


# --- audit_log ---

@pytest.mark.parametrize("entry", [
    ACCEPTED,
    BLOCKED,
    INVALID_INPUT,
    BAD_JSON,
    with_(ACCEPTED, timestamp="2026-12-27T08:00:00Z"),  # log cũ ghi giờ UTC
    # Lần đầu lỗi JSON, retry thành công
    with_(ACCEPTED, retry_count=1, json_errors=["syntax"]),
    # Gọi API thất bại, không có câu trả lời
    with_(ACCEPTED, json_status="not_run", qa=NOT_RUN, decision="Reject"),
    with_(ACCEPTED, qa={"syntax": "pass", "safety": "pass", "logic": "fail"}, decision="Fix"),
    with_(ACCEPTED, task_type="review",
          qa={"syntax": "not_applicable", "safety": "not_applicable", "logic": "pass"}),
])
def test_audit_valid(entry):
    assert [e.message for e in AUDIT.iter_errors(entry)] == []


@pytest.mark.parametrize("entry", [
    pytest.param(with_(BLOCKED, llm_called=True, prompt_version="generate_v1"), id="blocked-goi-llm"),
    pytest.param(with_(INVALID_INPUT, llm_called=True, prompt_version="generate_v1"), id="invalid-goi-llm"),
    pytest.param(with_(BLOCKED, decision="Accept"), id="blocked-accept"),
    pytest.param(with_(BAD_JSON, decision="Fix"), id="json-loi-nhung-fix"),
    pytest.param(with_(BAD_JSON, retry_count=3), id="retry-qua-gioi-han"),
    pytest.param(with_(BAD_JSON, json_errors=[]), id="json-loi-khong-ghi-loai"),
    pytest.param(with_(ACCEPTED, qa=NOT_RUN), id="accept-chua-qa"),
    pytest.param(with_(ACCEPTED, qa={"syntax": "pass", "safety": "pass", "logic": "fail"}), id="accept-logic-fail"),
    pytest.param(with_(ACCEPTED, qa={"syntax": "pass", "safety": "pass", "logic": "not_applicable"}),
                 id="accept-logic-chua-kiem-tra"),
    pytest.param(with_(ACCEPTED, qa={"syntax": "pass", "safety": "fail", "logic": "pass"}, decision="Fix"),
                 id="khong-an-toan-nhung-fix"),
    pytest.param(with_(ACCEPTED, redaction={"status": "safe", "findings": [{"type": "email", "count": 1}]}),
                 id="safe-co-findings"),
    pytest.param(with_(ACCEPTED, redaction={"status": "redacted", "findings": []}), id="redacted-khong-findings"),
    pytest.param(with_(ACCEPTED, redaction={"status": "redacted", "findings": [
        {"type": "email", "count": 1, "value": "a@example.com"}]}), id="lo-gia-tri-goc"),
    pytest.param(with_(ACCEPTED, prompt_version=None), id="goi-llm-khong-prompt-version"),
    pytest.param(with_(ACCEPTED, timestamp="hôm nay"), id="timestamp-sai"),
    pytest.param(with_(ACCEPTED, timestamp="2026-12-27T15:00:00"), id="timestamp-thieu-mui-gio"),
])
def test_audit_rejected(entry):
    assert not AUDIT.is_valid(entry)


@pytest.mark.parametrize("field", list(ACCEPTED))
def test_audit_missing_field(field):
    data = copy.deepcopy(ACCEPTED)
    del data[field]
    assert not AUDIT.is_valid(data)
