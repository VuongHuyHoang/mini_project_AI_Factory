"""Kiểm tra và chạy code do AI sinh ra.

Thứ tự: syntax -> safety (đọc AST) -> chạy trong subprocess riêng có timeout,
không truyền biến môi trường chứa API key.
Đây là lớp giảm rủi ro, không phải sandbox hoàn chỉnh.
"""
import ast
import json
import os
import subprocess
import sys
import tempfile
import warnings
from dataclasses import dataclass

TIMEOUT = 5

ALLOWED_MODULES = {
    "__future__", "abc", "bisect", "calendar", "collections", "copy", "dataclasses", "datetime",
    "decimal", "enum", "fractions", "functools", "heapq", "itertools", "json", "math", "random",
    "re", "statistics", "string", "typing",
}
FORBIDDEN_NAMES = {
    "eval", "exec", "compile", "open", "input", "getattr", "setattr", "delattr", "globals",
    "locals", "vars", "breakpoint", "help", "memoryview",
}
# Module nguy hiểm có thể lấy qua module được phép, ví dụ enum.sys, enum.bltns (builtins),
# và string.Formatter, attrgetter, methodcaller vì đọc được thuộc tính ẩn của object.
FORBIDDEN_ATTRS = {"sys", "os", "builtins", "subprocess", "importlib", "inspect", "modules", "codecs", "bltns",
                   "Formatter", "get_field", "vformat", "attrgetter", "methodcaller"}
ALLOWED_DUNDERS = {"__init__", "__name__", "__post_init__", "__str__", "__repr__", "__eq__",
                   "__lt__", "__hash__", "__len__", "__iter__", "__next__", "__doc__", "__all__"}


def parse(code):
    """Trả về AST, hoặc None nếu sai cú pháp."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return ast.parse(code)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return None


def _bad_name(name):
    if name.startswith("__") and name.endswith("__"):
        return name not in ALLOWED_DUNDERS
    return name.lstrip("_") in FORBIDDEN_ATTRS


def find_unsafe(tree):
    """Tên lệnh hoặc thư viện không an toàn đầu tiên tìm thấy, None nếu không có."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for name in (a.name for a in node.names):
                root, *rest = name.split(".")
                if root not in ALLOWED_MODULES or any(map(_bad_name, rest)):
                    return f"import {name}"
        elif isinstance(node, ast.ImportFrom):
            root, *rest = (node.module or "").split(".")
            if node.level or root not in ALLOWED_MODULES or any(map(_bad_name, rest)):
                return f"from {'.' * node.level}{node.module or ''} import"
            for alias in node.names:
                if _bad_name(alias.name):
                    return f"from {node.module} import {alias.name}"
        elif isinstance(node, ast.Name):
            if node.id in FORBIDDEN_NAMES or (node.id.startswith("__") and _bad_name(node.id)):
                return node.id
        elif isinstance(node, ast.Attribute) and _bad_name(node.attr):
            return f".{node.attr}"
        elif isinstance(node, ast.MatchClass):  # case object(__globals__=g) cũng đọc thuộc tính
            for name in filter(_bad_name, node.kwd_attrs):
                return f".{name}"
    return None


def is_safe(tree):
    return find_unsafe(tree) is None


# Chạy trong tiến trình con. Không gửi đáp án sang đây, việc so sánh làm ở tiến trình cha.
_HARNESS = r'''
import contextlib, datetime, inspect, io, json, sys
job = json.loads(sys.stdin.read())
status, results = "ok", []
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    fn = None
    try:
        space = {"__name__": "candidate"}
        exec(compile(job["code"], "candidate", "exec"), space)
        fn = space.get(job["function"])
    except BaseException:
        status = "load_error"
    if status == "ok":
        try:
            inspect.signature(fn).bind(0, None)
        except BaseException:
            status = "missing"
    if status == "ok":
        for amount, day in job["cases"]:
            try:
                value = fn(amount, datetime.date.fromisoformat(day))
                results.append(["value", value] if type(value) is int else ["wrong_type", None])
            except ValueError:
                results.append(["value_error", None])
            except BaseException:
                results.append(["other_error", None])
print(json.dumps({"status": status, "results": results}))
'''


@dataclass
class TestResult:
    __test__ = False  # để pytest không nhầm là test class
    status: str       # ok | missing | load_error | crash | timeout
    passed: int
    total: int
    outcomes: tuple = ()  # đạt hay không của từng case, theo thứ tự

    @property
    def all_passed(self):
        return self.status == "ok" and self.passed == self.total


def run_cases(code, function, cases):
    """Chạy code với từng case (amount, ngày, expected). Chỉ gọi khi is_safe đã đạt."""
    job = json.dumps({"code": code, "function": function, "cases": [c[:2] for c in cases]})
    env = {k: os.environ[k] for k in ("SYSTEMROOT",) if k in os.environ}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        try:
            done = subprocess.run(
                [sys.executable, "-I", "-X", "utf8", "-c", _HARNESS], input=job, cwd=folder, env=env,
                capture_output=True, text=True, encoding="utf-8", timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            return TestResult("timeout", 0, len(cases))
    try:
        report = json.loads(done.stdout)
    except ValueError:
        return TestResult("crash", 0, len(cases))
    outcomes = tuple(
        got == (["value_error", None] if case[2] is None else ["value", case[2]])
        for got, case in zip(report["results"], cases))
    return TestResult(report["status"], sum(outcomes), len(cases), outcomes)
