"""Agent kiến trúc: chọn chức năng nào gắn vào chức năng nào, trong các kiểu mà bộ khung hỗ trợ."""
import json
import time
from pathlib import Path

from jsonschema import Draft202012Validator

from factory.analyst import Analysis
from factory.prompt import escape, fill
from factory.spec import load_json, parse_spec, without_relations
from src.runner.base import RunnerError

PROMPT = "architect_v1"
MAX_CALLS = 2
_VALIDATOR = Draft202012Validator(json.loads((Path(__file__).with_name("schemas") / "relations.schema.json").read_text(encoding="utf-8")))


def _summary(data):
    return json.dumps([{"name": f["name"], "title": f["title"], "description": f["description"], "fields": [x["label"] for x in f["fields"]]}
                       for f in data["features"]], ensure_ascii=False, indent=1)


def _relations(data):
    return [{"feature": f["name"], "kind": f.get("kind", "standalone"), "parent": f.get("parent")} for f in data["features"]]


def build_prompt(request, data, previous=None, note=None):
    extra = revise = ""
    if previous is not None:
        revise = " Đây là lần sửa: giữ quan hệ trong `previous_relations`, trừ phần mà `note` yêu cầu đổi."
        extra = (f"\n<previous_relations>\n{escape(json.dumps(_relations(previous), ensure_ascii=False))}\n</previous_relations>\n"
                 f"\n<note>\n{escape(note or '')}\n</note>")
    return fill(PROMPT, request=escape(request), features=escape(_summary(data)), previous=extra, revise=revise)


def _join(data, raw):
    """Ghép quan hệ vào đặc tả. Trả về (đặc tả, các lỗi). Agent chỉ đổi được quan hệ, không đổi được phần khác."""
    try:
        reply = load_json(raw)
    except (ValueError, RecursionError):
        return None, ["Không parse được JSON"]
    problems = [f"{'.'.join(str(p) for p in e.absolute_path) or 'object gốc'}: vi phạm {e.validator}" for e in _VALIDATOR.iter_errors(reply)]
    if problems:
        return None, problems
    names = [f["name"] for f in data["features"]]
    if sorted(r["feature"] for r in reply["relations"]) != sorted(names):
        return None, [f"relations phải có đúng các chức năng này, mỗi chức năng một lần: {', '.join(names)}"]
    chosen, features, notes = {r["feature"]: r for r in reply["relations"]}, [], []
    for feature in data["features"]:
        relation = chosen[feature["name"]]
        if relation["kind"] == "standalone":
            if relation["parent"]:
                problems.append(f"{feature['name']}: standalone thì parent phải là null")
            # Bản nháp cho trường đầu tiên dài tới 5000 vì chưa biết nó là tiêu đề hay nội dung bình luận.
            title = feature["fields"][0] if feature["fields"] else {}
            if title.get("max_length", 0) > 200:
                feature = feature | {"fields": [title | {"max_length": 200}, *feature["fields"][1:]]}
                notes.append(f"{title['label']} của {feature['title']} dài tối đa 200 ký tự")
        else:
            # Mục gắn vào mục khác theo quyền xem của mục đó, và danh sách nằm gọn trong màn hình của nó nên không có bộ lọc.
            feature = feature | {"parent": relation["parent"] or "", "kind": relation["kind"], "visibility": "shared",
                                 "fields": [{k: v for k, v in f.items() if k != "filter"} for f in feature["fields"]]}
        features.append(feature)
    if problems:
        return None, problems
    result = parse_spec(json.dumps(data | {"features": features, "assumptions": (data["assumptions"] + notes)[:15]}, ensure_ascii=False))
    return result.data, result.messages


def design(request, data, runners, *, previous=None, note=None, on_call=lambda runner: None):
    """data là đặc tả của agent phân tích. Chỉ có một chức năng thì không cần gọi model."""
    data = without_relations(data)
    if len(data["features"]) < 2:
        return Analysis(spec=data)
    prompt = message = build_prompt(request, data, previous, note)
    result, queue, calls = Analysis(), list(runners), 0
    started = time.perf_counter()
    while queue and calls < MAX_CALLS:
        runner = queue[0]
        result.tool, result.model = runner.tool, runner.model
        on_call(runner)
        calls += 1
        try:
            reply = runner.generate(message)
        except RunnerError as error:
            result.reason = f"Không gọi được {runner.tool}: {error}"[:300]
            result.failures.append(result.reason)
            queue.pop(0)
            continue
        for name in ("input_tokens", "output_tokens"):
            if getattr(reply, name) is not None:
                result.usage[name] = result.usage.get(name, 0) + getattr(reply, name)
        result.spec, problems = _join(data, reply.text)
        if result.spec is not None:
            result.reason = ""
            break
        result.rejected.append((reply.text, problems))
        result.retries += 1
        result.reason = "Agent kiến trúc trả quan hệ không hợp lệ: " + "; ".join(problems)[:300]
        message = f"{prompt}\nLần trả lời trước không hợp lệ:\n" + "\n".join(f"- {p}" for p in problems[:10]) + "\nHãy trả về lại toàn bộ JSON đúng quy định.\n"
    result.seconds = round(time.perf_counter() - started, 1)
    return result
