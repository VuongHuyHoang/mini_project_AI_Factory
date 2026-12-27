"""Runner giả lập, trả lời soạn sẵn cho bài discount. Không phải kết quả của model thật."""
import json

from src.runner.base import Reply

GOOD_CODE = '''from datetime import date

HOLIDAYS = {(1, 1), (30, 4), (1, 5), (2, 9)}


def calculate_discount(amount: int, order_date: date) -> int:
    if amount < 0:
        raise ValueError("Giá trị đơn hàng không được âm")
    if amount < 1_000_000:
        return 0
    if amount < 5_000_000:
        percent = 5
    elif amount < 10_000_000:
        percent = 10
    else:
        percent = 15
    if (order_date.day, order_date.month) in HOLIDAYS:
        percent += 5
    return amount * min(percent, 18) // 100
'''
WRONG_CODE = GOOD_CODE.replace("min(percent, 18)", "percent")  # quên cap 18%
UNSAFE_CODE = "import os\n" + GOOD_CODE

SCENARIOS = ("ok", "retry_ok", "bad_json", "wrong_logic", "unsafe")


class MockRunner:
    tool = "mock"

    def __init__(self, task_type, scenario="ok"):
        if scenario not in SCENARIOS:
            raise ValueError(f"Không có scenario {scenario}")
        self.task_type = task_type
        self.scenario = scenario
        self.model = f"mock-{scenario}"
        self.calls = 0

    def generate(self, prompt):
        self.calls += 1
        if self.scenario == "bad_json" or (self.scenario == "retry_ok" and self.calls == 1):
            return Reply('{"task_type": ')
        code = {"wrong_logic": WRONG_CODE, "unsafe": UNSAFE_CODE}.get(self.scenario, GOOD_CODE)
        issues = []
        if self.task_type != "generate":
            issues = [{"severity": "high", "description": "Chưa giới hạn discount tối đa 18%"}]
        if self.task_type == "review":
            code = UNSAFE_CODE if self.scenario == "unsafe" else ""
            if self.scenario == "wrong_logic":
                issues = []  # reviewer bỏ sót lỗi
        return Reply(json.dumps({
            "task_type": self.task_type,
            "summary": "Kết quả mock cho bài discount",
            "code": code,
            "issues": issues,
        }, ensure_ascii=False))
