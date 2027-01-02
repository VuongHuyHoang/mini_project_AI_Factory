"""Agent review: đọc hợp đồng và code, trả danh sách phát hiện. Chỉ góp ý, không quyết định app đạt hay không."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import re
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from jsonschema import Draft202012Validator

from factory import audit, workspace
from factory.prompt import escape, fill
from factory.report import cell, scrub
from factory.spec import contract, linked, load_json
from factory.state import RunError, write_json
from src.runner.base import RunnerError

PROMPT = "reviewer_v3"
MAX_CALLS = 2  # cho mỗi chức năng, gồm cả lần thử lại và lần đổi sang runner dự phòng
NEAR = 5       # số dòng được lệch, vì model hay đếm sai một chút
NOTE = "Agent review có thể sai. Phát hiện chỉ để tham khảo, không ảnh hưởng kết quả đạt hay không."
_VALIDATOR = Draft202012Validator(json.loads((Path(__file__).with_name("schemas") / "review.schema.json").read_text(encoding="utf-8")))


@dataclass
class Review:
    status: str = "not_reviewed"  # ok hoặc not_reviewed
    findings: list = field(default_factory=list)
    dropped: int = 0              # phát hiện bị loại vì không chỉ đúng code có thật
    reason: str = ""
    failures: list = field(default_factory=list)
    tool: str = ""
    model: str = ""
    calls: int = 0
    usage: dict = field(default_factory=dict)
    seconds: float = 0.0


def _flat(text):
    return "".join(text.split())


def _real(finding, files):
    """Phát hiện phải trích đúng code có trong file, gần dòng đã nêu."""
    quote = finding["quote"].replace("&lt;", "<").strip()
    number, bar, rest = quote.partition("|")
    quote = _flat(rest if bar and number.strip().isdigit() else quote)
    lines = files.get(finding["file"], "").splitlines()
    start = max(finding["line"] - 1 - NEAR, 0)
    return bool(re.search(r"\w{3}", quote)) and quote in _flat("".join(lines[start:finding["line"] + NEAR]))


def _parse(raw):
    """Danh sách phát hiện, None nếu JSON sai."""
    try:
        data = load_json(raw)
        json.dumps(data, ensure_ascii=False).encode()
    except (ValueError, RecursionError):
        return None
    return data["findings"] if _VALIDATOR.is_valid(data) else None


def _numbered(files):
    return "\n\n".join(f"### {name}\n" + "\n".join(f"{i}| {line}" for i, line in enumerate(text.splitlines(), 1))
                       for name, text in sorted(files.items()))


def _framework():
    """Lời mô tả và kiểu dữ liệu vào ra của các hàm trong bộ khung, không gồm phần code bên trong."""
    parts = []
    for name in ("api/src/feature.ts", "api/src/validate.ts", "api/src/parent.ts", "client/src/parts/index.tsx", "client/src/ui/index.tsx", "client/src/ui/format.ts", "client/src/useLoad.ts", "client/src/useLeave.ts"):
        text = (workspace.TEMPLATE / name).read_text(encoding="utf-8")
        found = re.findall(r"((?:/\*\*(?:(?!\*/).)*\*/\n)?export (?:async )?(?:function|class) .*?)\s*\{\n", text, re.S)
        parts.append(f"### {name}\n" + "\n".join(found))
    return "\n\n".join(parts)


def review_code(feature, files, runners, on_call=lambda runner: None):
    """files: {đường dẫn: nội dung}. Mọi lỗi gọi model đều thành not_reviewed."""
    result, queue, retry = Review(), list(runners), ""
    started = time.perf_counter()
    while queue and result.calls < MAX_CALLS:
        runner = queue[0]
        result.tool, result.model = runner.tool, runner.model
        on_call(runner)
        result.calls += 1
        try:
            reply = runner.generate(fill(PROMPT, contract=escape(contract(feature)), framework=escape(_framework()), code=escape(_numbered(files)), retry=retry))
        except RunnerError as error:
            result.reason = f"Không gọi được {runner.tool}: {error}"[:300]
            result.failures.append(result.reason)
            queue.pop(0)
            continue
        for name in ("input_tokens", "output_tokens"):
            if getattr(reply, name) is not None:
                result.usage[name] = result.usage.get(name, 0) + getattr(reply, name)
        found = _parse(reply.text)
        if found is not None:
            result.findings = [f for f in found if _real(f, files)]
            result.status, result.dropped, result.reason = "ok", len(found) - len(result.findings), ""
            break
        result.reason = "JSON của agent review sai quy định"
        retry = "Lần trả lời trước không đúng dạng JSON đã quy định. Hãy trả về lại toàn bộ JSON."
    result.seconds = round(time.perf_counter() - started, 1)
    return result


# ── Cả lần chạy ─────────────────────────────────────────────────────────

def _files(run, name):
    """Code của chức năng trong app, không gồm bài test."""
    app = run.folder / "app"
    if not app.is_dir():  # người dùng đã xóa app
        return {}
    return {file: (app / file).read_text(encoding="utf-8", errors="replace") for file in workspace.feature_files(app, name)
            if file.startswith(("api/src/", "client/"))}


def _digest(feature, files):
    return hashlib.sha256(json.dumps([PROMPT, contract(feature), sorted(files.items())]).encode()).hexdigest()


def _saved(run):
    try:
        data = json.loads((run.folder / "review.json").read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _features(run):
    names = [f["name"] for f in run.data["features"]]
    spec = run.data.get("shown_spec")
    return [f for f in linked(spec) if f["name"] in names] if spec else []


def current(run):
    """Kết quả review còn đúng với code đang có, theo tên chức năng."""
    saved = _saved(run)
    return {f["name"]: saved[f["name"]] for f in _features(run)
            if f["name"] in saved and saved[f["name"]].get("digest") == _digest(f, _files(run, f["name"]))}


def review_run(run, runners):
    """Review song song các chức năng có code mới. runners là hàm, chỉ gọi khi có việc phải làm. Không đổi trạng thái app."""
    known = current(run)
    todo = [(f, files) for f in _features(run) if f["name"] not in known and (files := _files(run, f["name"]))]
    if not todo:
        return
    try:
        available = runners()
    except RunError as error:
        print(f"Không review được: {error}")
        return
    lock = threading.Lock()
    run.data["calls"].setdefault("review", 0)

    def one(item):
        feature, files = item
        name = feature["name"]
        print(f"[{name}] Agent review...", flush=True)

        def on_call(runner):
            with lock:
                run.count_call("review")

        result = review_code(feature, files, list(available), on_call=on_call)
        text = f"{len(result.findings)} phát hiện, loại {result.dropped}" if result.status == "ok" else ""
        with lock:
            audit.write(run, "review", feature=name, tool=result.tool, model=result.model, prompt_version=PROMPT, attempt=result.calls,
                        status=result.status, seconds=result.seconds, usage=result.usage,
                        reason="; ".join(filter(None, [text, *result.failures, *([result.reason] if result.reason not in result.failures else [])])))
            if result.status == "ok":
                write_json(run.folder / "review.json", _saved(run) | {name: {
                    "digest": _digest(feature, files), "tool": result.tool, "model": result.model, "findings": result.findings, "dropped": result.dropped}})

    if len(todo) == 1:
        one(todo[0])
    else:
        with ThreadPoolExecutor(max_workers=min(3, len(todo))) as pool:
            list(pool.map(one, todo))


def high_findings(run):
    """Các phát hiện mức độ 'high' đã xác thực trích dẫn thật, gom theo tên chức năng (dùng cho Active Review Gate)."""
    known = current(run)
    found = {}
    for name, data in known.items():
        highs = [f for f in data.get("findings") or [] if f.get("severity") == "high"]
        if highs:
            found[name] = highs
    return found


SEVERITY = {"high": "nặng", "medium": "vừa", "low": "nhẹ"}


def describe(run):
    """Bản để người dùng đọc trước khi duyệt."""
    known, lines, any_finding = current(run), [], False
    for feature in _features(run):
        review = known.get(feature["name"])
        if review is None:
            lines.append(f"- {feature['name']}: chưa review")
            continue
        lines.append(f"- {feature['name']}: {len(review['findings'])} phát hiện")
        for number, f in enumerate(review["findings"], 1):
            any_finding = True
            lines.append(f"  {number}. [{SEVERITY[f['severity']]}] {f['file']}:{f['line']}: {cell(scrub(f['problem']))}")
    return "\n".join(["Agent review:", *lines, *([NOTE] if any_finding else [])])


def note_from(run, name, numbers):
    """Nội dung yêu cầu sửa lấy từ các phát hiện người dùng chọn, ví dụ "1,3"."""
    findings = current(run).get(name, {}).get("findings", [])
    try:
        chosen = [int(n) for n in numbers.split(",")]
    except ValueError:
        chosen = [0]
    if any(not 1 <= n <= len(findings) for n in chosen):
        raise RunError(f"Chức năng {name} có {len(findings)} phát hiện còn đúng với code hiện tại. Ghi số thứ tự, ví dụ --finding 1,3")
    return "\n".join(f"- {f['file']}:{f['line']}: {f['problem']} Gợi ý: {f['suggestion']}" for f in (findings[n - 1] for n in dict.fromkeys(chosen)))
