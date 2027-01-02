"""Bảng app: thẻ nằm cột nào và agent nào đang làm. Chỉ suy ra từ trạng thái và nhật ký thật, không biết thì để trống."""
from factory import reviewer, ui_reviewer
from factory.agents import events
from factory.report import scrub
from factory.web.plain import plain
from factory.web.progress import APP_STEPS, STEPS, at

DESIGN, EXTRA = ("new", "answer", "revise"), ("review", "shots")
COLUMNS = {"needs_answers": "spec", "needs_approval": "spec", "paused": "line", "failed": "line", "interrupted": "line",
           "needs_review": "try", "accepted": "done"}
# Bước trong nhật ký và ai làm. "check" là code của factory, không phải AI.
WHO = {"ask": "ask", "analyst": "spec", "revise": "spec", "architect": "arch", "tester": "test", "coder": "code", "lead": "arch", "review": "rev", "review_ui": "ui",
       "guard": "check", "prepare": "check", "test_checks": "check", "checks": "check", "release": "check", "shots": "check"}
WORDS = {"guard": "kiểm tra yêu cầu", "ask": "xem yêu cầu còn thiếu gì", "analyst": "viết mô tả app", "revise": "sửa mô tả app",
         "architect": "chọn quan hệ giữa các chức năng", "lead": "chẩn đoán lỗi để tự gỡ kẹt", "prepare": "cài thư viện", **STEPS, **APP_STEPS}


def column(run, state, job):
    """spec, line, try, done. None là không nằm trên bảng."""
    if state != "running":
        return COLUMNS.get(state)
    if job and job["command"] in DESIGN:
        return "spec"
    return "try" if job and job["command"] in EXTRA else "line"


def working(step, feature=None, since=None, *, detail=None, worker=None, model=None):
    out = {"who": WHO[step], "step": WORDS[step], "feature": feature, "since": since}
    if detail:
        out["detail"] = detail
    if worker:
        out["worker"] = worker
    if model:
        out["model"] = model
    return out


def _design(run, log, command):
    """Bước đang làm khi tạo hoặc sửa mô tả app. log chỉ gồm các dòng của lần bấm này."""
    done = {x["step"] for x in log}
    if "architect" in done:
        return None
    if done & {"analyst", "revise"}:
        return "architect"
    if command == "new" and not done:
        return "guard"
    if command == "new" and "ask" not in done and run.data["calls"].get("ask"):
        return "ask"
    return "revise" if command == "revise" else "analyst"


def _extra(run, log, command, named):
    """Bước đang làm khi kiểm tra lại hoặc chụp lại ảnh."""
    if command == "review":
        known = reviewer.current(run).keys() | {x["feature"] for x in log if x["step"] == "review"}
        for feature in run.data["features"]:
            if feature["name"] not in known:
                return "review", named.get(feature["name"])
        saved = ui_reviewer.current(run)
        if saved and saved["shots"] or any(x["step"] == "shots" for x in log):
            return "review_ui", None
    return "shots", None


def _marked(line):
    """Ô đang làm trong bảng dây chuyền, do view._line và progress() đánh dấu."""
    for feature in line["features"]:
        for step, cell in feature["cells"].items():
            if cell["state"] == "now":
                return step, feature["title"]
    return next(((step, None) for step, cell in line["app"].items() if cell["state"] == "now"), (None, None))


def actor(run, log, line, job, going, named):
    """Ai đang làm gì, từ lúc nào. None nếu đang đợi hạn mức hoặc không xác định được."""
    begun = job["started"] if job else 0
    mine = [x for x in log if at(x) >= int(begun)]
    since = max([begun, *(at(x) for x in log[-1:])]) or None
    if job and job["command"] in DESIGN:
        step, feature = _design(run, mine, job["command"]), None
    elif job and job["command"] in EXTRA:
        step, feature = _extra(run, mine, job["command"], named)
    elif not going or "waiting" in going:
        return None
    elif not run.data.get("prepared"):
        step, feature = "prepare", None
    else:
        step, feature = _marked(line)
    live = events.read_live(run.folder)
    detail = live.get("action") if live else None
    worker = live.get("worker") if live else None
    model = live.get("model") if live else None
    return working(step, feature, since and int(since), detail=detail, worker=worker, model=model) if step else None


def last(log, named):
    """Kết quả của bước gần nhất, để trang biết bước nào vừa xong và đạt hay không."""
    seen = [(i, x) for i, x in enumerate(log, 1) if x["step"] in WHO]
    if not seen:
        return None
    number, entry = seen[-1]
    return {"n": number, **outcome(entry, named)}


def outcome(entry, named):
    good = entry["decision"] == "pass" if entry["checks"] else entry["status"] == "ok"
    return {"who": WHO[entry["step"]], "good": good, "note": "" if good else plain(scrub(entry["reason"] or ""), named)[:200]}
