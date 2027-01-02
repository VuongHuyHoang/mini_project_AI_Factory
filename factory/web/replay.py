"""Xem lại một lần chạy từ nhật ký thật: bỏ khoảng chờ, rút ngắn thời gian. Không gọi model và không ghi gì."""
from factory.state import RunError
from factory.web import crew, view
from factory.web.progress import seconds

LEAST, SHORT, LONG = 1500, 30_000, 60_000  # mili giây: mỗi bước ít nhất, cả lần xem lại ít nhất và nhiều nhất
SPARE = 900  # mỗi bước thêm chừng này nữa nếu còn chỗ, để kịp nhìn
WAIT = {"spec": "needs_approval", "line": "interrupted", "try": "needs_review", "done": "accepted"}


def _features(run):
    """Mã các chức năng của từng bản mô tả app."""
    found = {x["version"]: x["spec"] for x in run.data.get("spec_history") or []} | {run.data["spec_version"]: run.data.get("shown_spec")}
    return {version: [f["name"] for f in spec["features"]] for version, spec in found.items() if spec}


class _Story:
    """Đi qua nhật ký từng dòng, mỗi việc thành một khung hình có đúng dạng thẻ của view.runs."""

    def __init__(self, run):
        self.run, self.named, self.names = run, view.titles(run), _features(run)
        self.base = {"id": run.id, "name": view._name(run), "mock": run.data["agent"] == "mock", "time": run.id[:15], "hidden": False,
                     "reason": "", "tries": 0}
        self.frames, self.column, self.done, self.last, self.built = [], "spec", set(), None, False

    def add(self, state, text, entry=None):
        names = self.names.get(entry["spec_version"] if entry else self.run.data["spec_version"], [])
        actor = going = None
        if entry and state == "running":
            title = self.named.get(entry["feature"])
            actor = crew.working(entry["step"], title)
            if self.column == "line":
                number = names.index(entry["feature"]) + 1 if entry["feature"] in names else None
                going = {"feature": title, "number": number, "features": len(names), "step": actor["step"], "percent": 0, "elapsed": None, "left": None}
        self.frames.append({"real": round(seconds(entry)) if actor else 0, "text": text, "card": self.base | {
            "state": state, "column": self.column, "actor": actor, "progress": going, "last": self.last,
            "done": len(self.done & set(names)), "total": len(names), "version": entry["spec_version"] if entry else self.run.data["spec_version"]}})

    def human(self, text, state=None, entry=None):
        self.add(state or WAIT[self.column], text, entry)

    def tell(self, log):
        for i, x in enumerate(log):
            step, choice = x["step"], x["decision"]
            if step not in ("review", "shots", "review_ui") and self.built and self.column == "line":
                self.column = "try"  # đã kiểm tra bản giao và xem lại xong thì tới lượt người dùng
            if step == "approve":
                self.human("Bạn duyệt mô tả app", entry=x)
                self.done -= {y["feature"] for y in log[i:] if y["spec_version"] == x["spec_version"] and y["step"] in ("tester", "coder", "checks")}
                self.column, self.built = "line", False
            elif step == "accept":
                self.human("Bạn dùng thử và duyệt app", "needs_review", x)
                self.column = "done"
            elif step == "fix" and choice == "requested":
                self.human("Bạn yêu cầu sửa", entry=x)
                self.column, self.built = "line", False
            elif step == "guard" and (i == 0 or x["status"] != "ok"):
                self.work(x)
            elif step in crew.WHO and step != "guard":
                if step in ("ask", "analyst", "revise", "architect"):
                    self.column = "spec"
                self.work(x)
        if self.built and self.column == "line":
            self.column = "try"

    def work(self, entry):
        title = self.named.get(entry["feature"])
        words = crew.WORDS[entry["step"]]
        self.add("running", words[0].upper() + words[1:] + (f": {title}" if title else ""), entry)
        self.last = {"n": len(self.frames), **crew.outcome(entry, self.named)}
        if entry["step"] == "checks" and self.last["good"]:
            self.done.add(entry["feature"])
        self.built = self.built or entry["step"] == "release" and self.last["good"]


def _pace(frames):
    """Bước thật càng lâu thì chiếu càng lâu, nhưng cả lần xem lại chỉ khoảng nửa phút tới một phút."""
    whole = min(LONG, max(SHORT, len(frames) * (LEAST + SPARE)))
    spare, real = max(0, whole - len(frames) * LEAST), sum(f["real"] for f in frames) or 1
    for frame in frames:
        frame["ms"] = LEAST + int(spare * frame["real"] / real)
    frames[-1]["ms"] += max(0, whole - sum(f["ms"] for f in frames)) if spare else 0


def events(run):
    log = view._read_audit(run)
    story = _Story(run)
    story.tell(log)
    if not story.frames:
        raise RunError("App này chưa có nhật ký để xem lại")
    state = view._state(run, None)
    story.column = crew.column(run, state, None) or story.column
    story.human({"accepted": "App đã được duyệt", "needs_review": "Chờ bạn dùng thử"}.get(state, "Tới đây là hết nhật ký"), state)
    _pace(story.frames)
    day = run.id
    return {"id": run.id, "name": story.base["name"], "mock": story.base["mock"], "when": f"{day[9:11]}:{day[11:13]} ngày {day[6:8]}/{day[4:6]}/{day[:4]}",
            "real": sum(f["real"] for f in story.frames), "frames": story.frames}
