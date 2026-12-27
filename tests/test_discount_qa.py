import pytest

from src.qa.code_runner import is_safe, parse, run_cases
from src.qa.discount_spec import FUNCTION, HOLIDAYS, NORMAL, NORMAL_DAYS, cases
from src.qa.gate import evaluate
from src.runner.mock_client import GOOD_CODE, WRONG_CODE


def out(code, issues=(), task="generate"):
    return {"task_type": task, "summary": "s", "code": code, "issues": list(issues)}


HIGH = {"severity": "high", "description": "sai"}


# Số viết tay từ đề bài, không tính bằng code, để kiểm tra chính bộ đáp án.
@pytest.mark.parametrize("amount, normal, holiday", [
    (999_999, 0, 0), (1_000_000, 50_000, 100_000), (5_000_000, 500_000, 750_000),
    (10_000_000, 1_500_000, 1_800_000), (1_234_567, 61_728, 123_456),
    (3_000_000, 150_000, 300_000), (6_500_000, 650_000, 975_000), (50_000_000, 7_500_000, 9_000_000), (-1, None, None),
])
def test_oracle_matches_requirement(amount, normal, holiday):
    table = {(a, d): e for a, d, e in cases()}
    assert all(table[amount, day] == normal for day in NORMAL_DAYS)
    assert all(table[amount, day] == holiday for day in HOLIDAYS)


@pytest.mark.parametrize("old, new", [
    ("min(percent, 18)", "percent"),
    ("amount < 1_000_000", "amount <= 1_000_000"),
    ("amount < 5_000_000", "amount <= 5_000_000"),
    ("amount < 10_000_000", "amount <= 10_000_000"),
    ("(2, 9)", "(3, 9)"),
    ("// 100", "/ 100"),
    ("raise ValueError", "return 0 #"),
    # Ngày lễ sai: chỉ đúng năm 2026, đảo ngày/tháng, mọi ngày 1, cả tháng 4
    ("if (order_date.day", "if order_date.year == 2026 and (order_date.day"),
    ("(2, 9)}", "(2, 9), (5, 1)}"),
    ("(2, 9)}", "(2, 9), (9, 2)}"),
    ("if (order_date.day", "if order_date.day == 1 or (order_date.day"),
    ("if (order_date.day", "if order_date.month == 4 or (order_date.day"),
    # Sai ở giữa hai mốc
    ("    return amount * min", "    if 2_000_000 < amount < 4_000_000: percent = 1\n    return amount * min"),
    ("    return amount * min", "    if 6_000_000 < amount < 7_000_000: percent = 1\n    return amount * min"),
    ("    return amount * min", "    if amount > 20_000_000: percent = 1\n    return amount * min"),
])
def test_each_bug_is_caught(old, new):
    assert old in GOOD_CODE
    qa = evaluate("generate", out(GOOD_CODE.replace(old, new)), "", "discount")
    assert (qa.logic, qa.decision) == ("fail", "Fix")


def test_good_code_accepted():
    qa = evaluate("generate", out(GOOD_CODE), "", "discount")
    assert (qa.syntax, qa.safety, qa.logic, qa.decision) == ("pass", "pass", "pass", "Accept")


def test_other_usecase_is_never_accepted():
    qa = evaluate("generate", out("def sort(x):\n    return sorted(x)"), "", "none")
    assert (qa.logic, qa.decision) == ("not_applicable", "Fix")


@pytest.mark.parametrize("code", ["def f(:", "   "])
def test_syntax_fail(code):
    qa = evaluate("generate", out(code), "", "discount")
    assert (qa.syntax, qa.decision) == ("fail", "Fix")


@pytest.mark.parametrize("code", [
    "import os", "import subprocess", "from os import path", "eval('1')", "open('x')",
    "__import__('os')", "().__class__", "__builtins__", "import enum\nenum.sys", "from enum import sys",
    "import random\nrandom._os", "from . import x",
    "import string\nstring.Formatter()", "from string import Formatter",
    # enum.bltns là module builtins dưới tên khác
    "import enum\nenum.bltns.open('x')", "from enum import bltns", "from enum import bltns as b",
    # Đọc thuộc tính ẩn mà không viết trực tiếp dạng x.__globals__
    "import fractions\nfractions.operator.attrgetter('__globals__')", "from operator import attrgetter",
    "match f:\n    case object(__globals__=g):\n        pass",
])
def test_unsafe_rejected(code):
    qa = evaluate("generate", out(code), "", "discount")
    assert (qa.safety, qa.decision) == ("fail", "Reject")


@pytest.mark.parametrize("code, name", [
    ("import os", "import os"), ("import math\nopen('x')", "open"), ("import enum\nenum.sys", ".sys"),
    ("from subprocess import run", "from subprocess import"),
])
def test_reason_names_the_unsafe_part(code, name):
    assert evaluate("generate", out(code), "", "none").reason == f"Code không an toàn: {name}"


def test_string_module_allowed():
    assert is_safe(parse("import string\nx = string.punctuation + string.digits"))


def test_normal_enum_allowed():
    assert is_safe(parse("from enum import Enum\nclass Rate(Enum):\n    LOW = 5"))


def test_safe_class_allowed():
    assert is_safe(parse("class A:\n    def __init__(self):\n        self._x = 1"))


@pytest.mark.parametrize("input_code, issues, logic", [
    (WRONG_CODE, [HIGH], "pass"), (WRONG_CODE, [], "fail"),
    (GOOD_CODE, [], "pass"), (GOOD_CODE, [HIGH], "fail"),
    ("def f(:", [HIGH], "pass"), ("def khac(a): return a", [HIGH], "not_applicable"),
])
def test_review_logic(input_code, issues, logic):
    qa = evaluate("review", out("", issues, "review"), input_code, "discount")
    assert qa.logic == logic
    assert qa.decision == ("Accept" if logic == "pass" else "Fix")


def test_timeout(monkeypatch):
    monkeypatch.setattr("src.qa.code_runner.TIMEOUT", 1)
    assert run_cases("while True: pass", FUNCTION, cases()).status == "timeout"


def test_api_key_not_visible_to_child(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "gia-tri-test")
    # Bỏ qua is_safe có chủ ý để kiểm tra riêng lớp cách ly môi trường.
    code = "import os\ndef calculate_discount(a, d): return int('GEMINI_API_KEY' in os.environ)"
    assert run_cases(code, FUNCTION, [(0, NORMAL, 0)]).all_passed
