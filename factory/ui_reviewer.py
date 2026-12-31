"""Agent soát giao diện: chụp app đang chạy rồi nhờ Gemini xem ảnh. Chỉ góp ý, người dùng quyết định có sửa hay không."""
import hashlib
import json
import time
from pathlib import Path

from jsonschema import Draft202012Validator

from factory import audit, shots, workspace
from factory.prompt import escape, fill
from factory.report import cell, scrub
from factory.reviewer import SEVERITY
from factory.spec import load_json
from factory.state import RunError, write_json
from src.runner.base import RunnerError

PROMPT = "ui_reviewer_v1"
MAX_CALLS = 2    # cho cả app, gồm cả lần thử lại
MAX_IMAGES = 16
NOTE = "Agent soát giao diện có thể sai. Hãy xem ảnh trước khi yêu cầu sửa."
_VALIDATOR = Draft202012Validator(json.loads((Path(__file__).with_name("schemas") / "ui_review.schema.json").read_text(encoding="utf-8")))


def _digest(run):
    """Đổi khi giao diện của app đổi, để không hiện nhận xét của bản cũ."""
    app = run.folder / "app"
    if not app.is_dir():
        return None
    files = sorted((name, digest) for name, digest in workspace.digests(app).items() if name.startswith(("client/", "api/src/")))
    return hashlib.sha256(json.dumps(files).encode()).hexdigest()


def _saved(run):
    try:
        data = json.loads((run.folder / "ui-review.json").read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def current(run):
    """Ảnh và nhận xét còn đúng với app đang có. Không có thì là {}. prompt là None nếu mới chụp, chưa có nhận xét."""
    saved = _saved(run)
    return saved if saved and saved.get("digest") == _digest(run) else {}


def chosen(pictures):
    """Các ảnh gửi cho model: bỏ màn hình của bộ khung và ảnh lỗi. Quá nhiều thì ưu tiên điện thoại, nơi dễ vỡ hơn."""
    good = [p for p in pictures if p["features"] and "error" not in p]
    if len(good) > MAX_IMAGES:
        good.sort(key=lambda p: p["size"] != "dien-thoai")  # sort giữ thứ tự cũ trong từng nhóm
    return good[:MAX_IMAGES]


def _parse(raw, pictures):
    """(phát hiện chỉ đúng ảnh và chức năng có thật, số bị loại), hoặc None nếu JSON sai."""
    try:
        data = load_json(raw)
        json.dumps(data, ensure_ascii=False).encode()
    except (ValueError, RecursionError):
        return None
    if not _VALIDATOR.is_valid(data):
        return None
    known = {p["id"]: p["features"] for p in pictures}
    real = [f for f in data["findings"] if f["feature"] in known.get(f["screen"], [])]
    return real, len(data["findings"]) - len(real)


def _look(run, spec, pictures, runner):
    """Gọi model tối đa MAX_CALLS lần. Trả về (phát hiện, số bị loại), None nếu không có kết quả dùng được."""
    listed = "\n".join(f"- `{p['id']}`: {p['title']}. Chức năng: {', '.join(p['features'])}" for p in pictures)
    images = [(p["id"], run.folder / "shots" / f"{p['id']}.jpg") for p in pictures]
    retry, usage, reasons, found, calls = "", {}, [], None, 0
    started = time.perf_counter()
    while found is None and calls < MAX_CALLS:
        run.count_call("review_ui")
        calls += 1
        try:
            reply = runner.look(fill(PROMPT, screens=escape(listed), spec=escape(json.dumps(spec, ensure_ascii=False)), retry=retry), images)
        except RunnerError as error:
            reasons.append(f"Không gọi được {runner.tool}: {error}"[:200])
            continue
        for name in ("input_tokens", "output_tokens"):
            if getattr(reply, name) is not None:
                usage[name] = usage.get(name, 0) + getattr(reply, name)
        found = _parse(reply.text, pictures)
        if found is None:
            reasons.append("JSON của agent soát giao diện sai quy định")
            retry = " Lần trả lời trước không đúng dạng JSON đã quy định, hãy trả về lại toàn bộ JSON."
    text = [f"{len(images)} ảnh, {len(found[0])} phát hiện, loại {found[1]}"] if found else []
    audit.write(run, "review_ui", tool=runner.tool, model=runner.model, prompt_version=PROMPT, attempt=calls, status="ok" if found else "not_reviewed",
                seconds=round(time.perf_counter() - started, 1), usage=usage, reason="; ".join([*text, *reasons]))
    return found


def capture(run):
    """Chụp app nếu chưa có ảnh đúng với bản đang có, hoặc lần chụp trước có ảnh lỗi mà agent chưa xem. Không gọi model."""
    saved = current(run)
    if saved and (saved["prompt"] or not any("error" in p for p in saved["shots"])):
        return saved
    print("Chụp các màn hình của app...", flush=True)
    started = time.perf_counter()
    pictures, problem = shots.take(run.folder / "app", run.data["shown_spec"], run.folder / "shots")
    broken = [p for p in pictures if "error" in p]
    audit.write(run, "shots", status="ok" if pictures and not broken else "error", seconds=round(time.perf_counter() - started, 1),
                reason=scrub(problem)[-300:] if not pictures else f"{len(pictures) - len(broken)} ảnh" + (f", lỗi {len(broken)}" if broken else ""))
    if not pictures:
        print("Không chụp được app. Xem audit.jsonl")
        return {}
    saved = {"digest": _digest(run), "shots": pictures, "prompt": None, "findings": [], "dropped": 0, "tool": None, "model": None}
    write_json(run.folder / "ui-review.json", saved)
    return saved


def review_run(run, runner):
    """Chụp app rồi nhờ agent xem ảnh. runner là hàm, chỉ gọi khi có việc phải làm. Không đổi trạng thái app."""
    saved = capture(run)
    if not saved or saved["prompt"] == PROMPT:
        return
    pictures = chosen(saved["shots"])
    if not pictures:
        print("Không có ảnh dùng được nên agent chưa soát giao diện")
        return
    try:
        eyes = runner()
    except RunError as error:
        print(f"Không soát được giao diện: {error}")
        return
    run.data["calls"].setdefault("review_ui", 0)
    print(f"Agent soát giao diện, xem {len(pictures)} ảnh...", flush=True)
    found = _look(run, run.data["shown_spec"], pictures, eyes)
    if found:
        write_json(run.folder / "ui-review.json", saved | {
            "prompt": PROMPT, "findings": found[0], "dropped": found[1], "tool": eyes.tool, "model": eyes.model})


def describe(run):
    """Bản để người dùng đọc trước khi duyệt."""
    saved = current(run)
    if not saved:
        return "Soát giao diện: chưa chụp app"
    lines = [f"Soát giao diện: {len(saved['shots'])} ảnh trong {run.folder / 'shots'}"]
    lines += [f"- Màn hình {p['id']} bị tràn ngang" for p in saved["shots"] if p.get("overflow")]
    lines += [f"- Không chụp được {p['id']}" for p in saved["shots"] if "error" in p]
    if saved["prompt"] is None:
        return "\n".join([*lines, "- Agent chưa xem ảnh"])
    lines.append(f"- Agent có {len(saved['findings'])} nhận xét")
    lines += [f"  {i}. [{SEVERITY[f['severity']]}] {f['feature']}, ảnh {f['screen']}: {cell(scrub(f['problem']))}" for i, f in enumerate(saved["findings"], 1)]
    return "\n".join([*lines, *([NOTE] if saved["findings"] else [])])


def note_from(run, name, numbers):
    """Nội dung yêu cầu sửa lấy từ các nhận xét người dùng chọn, ví dụ "1,3". Số là số thứ tự trong cả app."""
    findings = current(run).get("findings", [])
    try:
        picked = [int(n) for n in numbers.split(",")]
    except ValueError:
        picked = [0]
    if any(not 1 <= n <= len(findings) for n in picked):
        raise RunError(f"App có {len(findings)} nhận xét giao diện còn đúng với bản hiện tại. Ghi số thứ tự, ví dụ --ui-finding 1,3")
    wrong = [n for n in picked if findings[n - 1]["feature"] != name]
    if wrong:
        raise RunError(f"Nhận xét {', '.join(map(str, wrong))} không thuộc chức năng {name}")
    return "\n".join(f"- Màn hình {f['screen']}: {f['problem']} Gợi ý: {f['suggestion']}" for f in (findings[n - 1] for n in dict.fromkeys(picked)))
