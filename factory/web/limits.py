"""Hạn mức Antigravity còn lại, để người dùng biết trước khi chạy. Chỉ hỏi CLI số còn lại, không gọi model."""
from factory import stats
from factory.agents.antigravity import AntigravityAgent, find_agy
from factory.state import RUNS, Run, RunError

NAMES = {"gemini-weekly": "tuần này", "gemini-5h": "5 giờ này", "3p-weekly": "3P tuần này", "3p-5h": "3P 5 giờ này"}
PRIMARY = ("gemini-weekly", "gemini-5h")


def remaining():
    """{"gemini-weekly": 0.95, ...}, rỗng nếu không đọc được."""
    agy = find_agy()
    if not agy:
        return {}
    return {q["id"]: q["remaining"] for q in AntigravityAgent([agy]).quota() or [] if q["id"] in NAMES}


def per_feature():
    """Hạn mức một chức năng từng dùng, trung bình của các lần chạy thật."""
    rows = []
    for folder in RUNS.glob("2*"):
        try:
            run = Run.load(RUNS, folder.name)
            if run.data["agent"] == "real":
                rows += [r for r in stats.collect([run])["rows"] if r["kind"] == "tạo mới"]
        except RunError:
            continue
    result = {}
    for name in PRIMARY:
        used = [r["quota"][name]["used"] for r in rows if not r["quota"][name]["unknown"]]
        if used:
            result[name] = sum(used) / len(used)
    return result


def _percent(value):
    return f"{value * 100:.1f}%".replace(".", ",").replace(",0%", "%")


def describe(run_id, name, options):
    left = remaining()
    if not left:
        return "Không đọc được hạn mức Antigravity còn lại."
    text = "Hạn mức Antigravity còn: " + ", ".join(f"{NAMES[q]} {_percent(left[q])}" for q in NAMES if q in left) + "."
    if name == "fix":
        return text
    run = Run.load(RUNS, run_id)
    count = len(run.todo()) if name == "approve" else len(run.unfinished(bool(options.get("redo-tests"))))
    need = {q: used * count for q, used in per_feature().items() if q in left}
    if not need or not count:
        return text
    text += f" Dựa trên các app trước, {count} chức năng dùng khoảng " + ", ".join(f"{_percent(need[q])} của {NAMES[q]}" for q in need) + "."
    if any(need[q] > left[q] for q in need):
        text += " Có thể không đủ." + ("" if options.get("wait") else " Hết hạn mức thì factory tạm dừng, chạy tiếp được sau.")
    return text
