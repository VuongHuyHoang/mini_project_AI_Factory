"""Đang ở đâu trong dây chuyền và còn khoảng bao lâu, ước tính từ thời gian thật của các lần chạy trước."""
import time
from datetime import datetime
from statistics import median

from factory import audit
from factory.state import Run, RunError

STEPS = {"tester": "viết test", "test_checks": "thử bài test", "coder": "viết code", "checks": "build và chạy test", "review": "kiểm tra lại code"}
APP_STEPS = {"release": "kiểm tra bản giao", "shots": "chụp màn hình", "review_ui": "kiểm tra lại giao diện"}
HISTORY, FRESH = 10, 60  # số lần chạy lấy làm mẫu, số giây giữ kết quả
# Bước ngắn hoặc gần như không phụ thuộc vào app. Chưa có mẫu thì dùng số này, để không mất cả phần ước tính.
GUESS = {"prepare": 80, "release": 80, "review": 15, "shots": 30, "review_ui": 15}
_cache = {}


def seconds(entry):
    return sum(c["seconds"] for c in entry["checks"]) if entry["checks"] else entry["seconds"] or 0


def at(entry):
    return datetime.fromisoformat(entry["time"]).timestamp()


def typical(root, agent):
    """Thời gian thường gặp của mỗi bước, tính bằng giây. Bước "prepare" là cài thư viện cho app mới."""
    kept = _cache.get((root, agent))
    if kept and time.monotonic() - kept[0] < FRESH:
        return kept[1]
    found, used = {}, 0
    for folder in sorted(root.glob("2*"), reverse=True):
        if used == HISTORY:
            break
        try:
            run = Run.load(root, folder.name)
        except RunError:
            continue
        if run.data["agent"] != agent or not run.data["features"]:
            continue
        used, approved = used + 1, None
        for entry in audit.read(run):
            step = entry["step"]
            if step in STEPS or step in APP_STEPS:
                found.setdefault(step, []).append(seconds(entry))
            if step == "approve":
                approved = at(entry)
            elif step == "quota" and approved:  # ghi ngay trước lần gọi agent đầu tiên
                found.setdefault("prepare", []).append(at(entry) - approved)
                approved = None
    result = GUESS | {step: median(values) for step, values in found.items()}
    _cache[(root, agent)] = (time.monotonic(), result)
    return result


def _minutes(value):
    return max(1, round(value / 60))


def progress(run, line, log, started, usual, now=None):
    """None nếu không còn bước nào. started là lúc bấm chạy, None nếu chạy ở cửa sổ khác. Sửa line để đánh dấu bước đang làm."""
    now = now or time.time()
    since = started or 0
    order = [(f, step) for f in line["features"] for step in list(STEPS)[:4]]
    order += [(None, "release"), *((f, "review") for f in line["features"]), (None, "shots"), (None, "review_ui")]
    last = {(x["feature"], x["step"]): at(x) for x in log}
    cells = [(f, step, (f["cells"] if f else line["app"])[step]) for f, step in order]
    # Bước đã xong từ trước lần bấm này thì không tính vào phần trăm.
    # Giờ trong nhật ký không có phần lẻ của giây.
    cells = [(f, step, cell) for f, step, cell in cells if cell["state"] in ("none", "now") or f and f["status"] != "done" or last.get((f and f["name"], step), 0) >= int(since)]
    working = [i for i, (_, _, cell) in enumerate(cells) if cell["state"] == "now"] or [i for i, (_, _, cell) in enumerate(cells) if cell["state"] == "none"]
    if not working:
        return None
    here = working[0]
    feature, step, cell = cells[here]
    ready = bool(run.data.get("prepared"))
    if ready and cell["state"] == "none":
        (feature["cells"] if feature else line["app"])[step] = cell | {"state": "now"}
    begun = max([since, *(at(x) for x in log[-1:])]) if log or since else now
    spent = max(0, now - begun)
    weight = [max(1, usual.get(step, 0)) for _, step, _ in cells]
    waiting = 0 if ready else usual.get("prepare", 0)  # chỉ app mới
    left = max(0, weight[here] + waiting - spent) + sum(weight[here + 1:])
    done = sum(weight[:here]) + min(spent, weight[here] * .95)
    known = all(step in usual for _, step, _ in cells[here:]) 
    names = [f["name"] for f in line["features"]]
    return {
        "feature": feature and feature["title"], "number": names.index(feature["name"]) + 1 if feature and ready else None, "features": len(names),
        "step": {**STEPS, **APP_STEPS}[step] if ready else "cài thư viện và chuẩn bị bộ khung",
        "percent": min(99, int(100 * done / (done + left))) if ready else 0,
        "elapsed": int((now - started) / 60) if started else None, "left": _minutes(left) if known else None}
