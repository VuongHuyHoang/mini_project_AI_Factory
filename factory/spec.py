"""Đặc tả app: kiểm tra JSON của agent phân tích, rồi sinh hợp đồng gửi cho agent lập trình và agent kiểm thử.

Hai agent không thấy bài của nhau. Chúng khớp nhau vì cùng nhận một hợp đồng.
"""
import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from jsonschema import Draft202012Validator

from factory import workspace
from factory.report import cell

SCHEMA = Path(__file__).with_name("schemas") / "spec.schema.json"
_VALIDATOR = Draft202012Validator(json.loads(SCHEMA.read_text(encoding="utf-8")))
CATEGORIES = {"required": "missing_field", "enum": "enum",
              **dict.fromkeys(("minLength", "maxLength", "minItems", "maxItems"), "length")}
DEFAULT_LENGTH = 200
# Cột có sẵn, tên trùng với testID của nút, và từ bị cấm trong code của agent.
RESERVED_FIELDS = {"id", "createdAt", "ownerId", "add", "empty", "item", "save", "delete", "filter",
                   "constructor", "process", "console", "eval", "globalThis", "localStorage", "sessionStorage",
                   "skip", "only", "todo", "fixme", "fail"}


@dataclass
class SpecResult:
    data: dict | None                             # None nếu không hợp lệ
    errors: list = field(default_factory=list)    # loại lỗi, không trùng nhau
    messages: list = field(default_factory=list)  # mô tả để gửi lại cho model, không chép nội dung của nó


# ── Kiểm tra ────────────────────────────────────────────────────────────

def load_json(raw):
    raw = raw.strip()
    block = re.fullmatch(r"```(?:json)?\s*\n(.*)\n```", raw, re.S)
    return json.loads(block[1] if block else raw)


def _drop_nulls(data):
    """Model hay ghi null cho phần không dùng, coi như không có."""
    try:
        for feature in data["features"]:
            feature["fields"] = [{k: v for k, v in f.items() if v is not None} for f in feature["fields"]]
    except (TypeError, KeyError, AttributeError):
        pass  # sai dạng thì schema sẽ báo


def _slug(value):
    """Đưa mã lựa chọn về dạng an-uong. Model hay viết an_uong hoặc Ăn uống, ý nghĩa vẫn nằm ở label."""
    plain = unicodedata.normalize("NFD", value.lower().replace("đ", "d"))
    return re.sub(r"[^a-z0-9]+", "-", "".join(c for c in plain if not unicodedata.combining(c))).strip("-")


def _fix_choices(data):
    try:
        for f in (f for feature in data["features"] for f in feature["fields"] if f["type"] == "choice"):
            for choice in f["choices"]:
                choice["value"] = _slug(choice["value"])
    except (TypeError, KeyError, AttributeError):
        pass  # sai dạng thì schema sẽ báo


def _field_problems(f, first):
    kind, choices = f["type"], [c["value"] for c in f.get("choices", [])]
    if not re.fullmatch(r"[a-z][a-zA-Z0-9]{0,29}", f["name"]) or f["name"] in RESERVED_FIELDS:
        yield f"name phải là camelCase không dấu, khác các tên {', '.join(sorted(RESERVED_FIELDS))}"
    if first and not (kind == "text" and f["required"] and f.get("max_length", DEFAULT_LENGTH) <= 200):
        yield "trường đầu tiên là tiêu đề, phải có type text, required true, max_length không quá 200"
    if kind == "boolean" and sorted(choices) != ["false", "true"]:
        yield 'boolean phải có đúng 2 choices với value là "true" và "false"'
    if kind == "choice" and (len(choices) < 2 or len(set(choices)) < len(choices) or "all" in choices
                             or not all(re.fullmatch(r"[a-z0-9][a-z0-9-]{0,29}", c) for c in choices)):
        yield 'choice phải có 2 đến 8 choices, value khác nhau, chỉ gồm chữ thường không dấu, số và dấu gạch nối, dài tối đa 30, khác "all"'
    if kind not in ("boolean", "choice") and (choices or f.get("filter")):
        yield "chỉ boolean và choice được có choices và filter"
    if kind != "text" and "max_length" in f:
        yield "chỉ text được có max_length"
    if kind != "integer" and "min" in f:
        yield "chỉ integer được có min"


def _rule_problems(data):
    names = [feature["name"] for feature in data["features"]]
    for i, feature in enumerate(data["features"]):
        where = f"features.{i}"
        try:
            workspace.check_feature_name(feature["name"])
            valid = feature["name"] != workspace.SAMPLE
        except ValueError:
            valid = False
        if not valid:
            banned = ", ".join(sorted(workspace.RESERVED | {workspace.SAMPLE}))
            yield f"{where}.name: phải là chữ thường không dấu, số hoặc gạch nối, bắt đầu bằng chữ, khác các tên {banned}"
        if feature["name"] in names[:i]:
            yield f"{where}.name: trùng với chức năng khác"
        seen = set()
        for j, f in enumerate(feature["fields"]):
            for problem in _field_problems(f, j == 0):
                yield f"{where}.fields.{j}: {problem}"
            if f["name"].lower() in seen:
                yield f"{where}.fields.{j}.name: trùng với trường khác"
            seen.add(f["name"].lower())


def parse_spec(raw):
    try:
        data = load_json(raw)
        json.dumps(data, ensure_ascii=False).encode()  # ký tự hỏng, ví dụ nửa emoji, không lưu được
    except (ValueError, RecursionError):
        return SpecResult(None, ["syntax"], ["Không parse được JSON"])
    _drop_nulls(data)
    _fix_choices(data)
    errors, messages = [], []
    for error in _VALIDATOR.iter_errors(data):
        kind = CATEGORIES.get(error.validator, "other")
        errors.append(kind)
        where = ".".join(str(p) for p in error.absolute_path) or "object gốc"
        limit = f" {error.validator_value}" if isinstance(error.validator_value, (int, list)) else ""
        messages.append(f"{where}: vi phạm {error.validator}{limit}")
    if not errors:
        messages = list(_rule_problems(data))
        errors = ["rule"] * bool(messages)
    if errors:
        return SpecResult(None, list(dict.fromkeys(errors)), messages)
    return SpecResult(data)


def spec_hash(spec):
    return hashlib.sha256(json.dumps(spec, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


# ── Tiêu chí đạt ────────────────────────────────────────────────────────

def _filters(feature):
    return [f for f in feature["fields"] if f.get("filter")]


def _shown(feature):
    """Các trường hiện thành chữ trong danh sách, ngoài tiêu đề."""
    return [f for f in feature["fields"] if f["type"] in ("boolean", "choice")]


def criteria(feature):
    """Tiêu chí đạt có mã. Phần chung sinh từ đặc tả, phần riêng do agent phân tích viết ở cuối."""
    private, admin = feature["visibility"] == "private", feature["admin_manages"]
    items = [
        ("api", "Thêm một mục trả 201 với đủ mọi trường. Xem lại bằng GET theo id và trong danh sách thấy đúng dữ liệu đó"),
        ("api", "Sửa một trường thì các trường không gửi được giữ nguyên, xem lại thấy giá trị mới"),
        ("api", "Xóa trả 204, sau đó GET, PUT, DELETE theo id đó trả 404 và danh sách không còn mục đó"),
        ("api", "Danh sách xếp mới nhất trước"),
        ("api", "Dữ liệu sai quy định khi thêm hoặc sửa trả 400 và không làm đổi dữ liệu đã có"),
    ]
    many = len(_filters(feature)) > 1
    if _filters(feature):
        items.append(("api", "Bộ lọc trên đường dẫn trả đúng các mục, giá trị lọc lạ trả 400"
                      + (". Dùng nhiều bộ lọc cùng lúc thì chỉ trả mục khớp tất cả" if many else "")))
    if private:
        items.append(("api", "Người dùng khác không thấy mục này trong danh sách, và GET, PUT, DELETE theo id trả 404 như không tồn tại"))
    else:
        items.append(("api", "Người dùng khác xem được mục này, nhưng PUT, DELETE trả 403 và dữ liệu không đổi"))
    items.append(("api", "Admin xem, sửa, xóa được mục của người khác") if admin else
                 ("api", "Quyền với mục của người khác áp dụng như nhau cho mọi người, kể cả admin"))
    items += [
        # Danh sách shared có mục của mọi người, nên test chạy song song không thể đòi nó trống.
        ("ui", "Từ trang chính mở được chức năng" + (". Khi chưa có mục nào thì hiện thông báo trống" if private else "")),
        ("ui", "Thêm một mục bằng biểu mẫu rồi thấy nó trong danh sách"),
        ("ui", "Mở một mục, sửa rồi lưu thì danh sách hiện nội dung mới"),
        ("ui", "Xóa phải bấm xác nhận, xong thì mục biến mất khỏi danh sách"),
        ("ui", "Lưu bị lỗi thì ở lại màn hình, hiện lỗi và giữ nguyên nội dung đang viết ở mọi ô, kể cả lựa chọn và nút bật tắt"),
    ]
    if _filters(feature):
        items.append(("ui", "Bấm bộ lọc thì danh sách chỉ còn các mục phù hợp, bấm Tất cả thì hiện lại đủ"
                      + (". Dùng nhiều bộ lọc cùng lúc thì chỉ còn mục khớp tất cả" if many else "")))
        if private:  # danh sách shared có mục của test khác
            items.append(("ui", f"Đã có mục nhưng lọc không ra kết quả thì hiện `{feature['name']}-no-match`, không hiện `{feature['name']}-empty`"))
    items += [(c["kind"], c["text"]) for c in feature["acceptance"]]
    return [{"id": f"A{i}", "kind": kind, "text": text} for i, (kind, text) in enumerate(items, 1)]


# ── Hợp đồng ────────────────────────────────────────────────────────────

def _choices(f):
    return ", ".join(f"`{c['value']}` ({c['label']})" for c in f["choices"])


def _data_rule(f, first):
    kind, need = f["type"], f["required"]
    limit = f.get("max_length", DEFAULT_LENGTH)
    if kind == "text":
        if need:
            return f"Chữ, bắt buộc, từ 1 đến {limit} ký tự sau khi bỏ khoảng trắng hai đầu. Lưu bản đã bỏ khoảng trắng"
        return f"Chữ, tối đa {limit} ký tự, lưu nguyên văn. Không gửi khi thêm thì là chuỗi rỗng. `null` là sai"
    if kind == "boolean":
        return "`true` hoặc `false` kiểu JSON. Không gửi khi thêm thì là `false`. `null` là sai"
    text = {"integer": "Số nguyên kiểu JSON. Chuỗi như `\"5\"` hay số lẻ là sai" + (f". Từ {f['min']} trở lên" if "min" in f else ""),
            "date": "Ngày có thật, dạng `YYYY-MM-DD`",
            "choice": f"Một trong: {_choices(f) if kind == 'choice' else ''}"}[kind]
    return text + (". Bắt buộc, `null` là sai" if need else ". Không gửi khi thêm, hoặc gửi `null`, thì là `null`")


def _input_rule(name, f):
    test_id = f"`{name}-{f['name']}`"
    if f["type"] == "text":
        return f"{test_id}: ô nhập chữ" + (", nhiều dòng" if f.get("max_length", DEFAULT_LENGTH) > 200 else "")
    if f["type"] == "integer":
        return f"{test_id}: ô nhập số, gõ `1250000` hay `1.250.000` đều được. Mở mục đã có thì hiện số không có dấu chấm"
    if f["type"] == "date":
        return f"{test_id}: ô nhập ngày, gõ dạng `DD/MM/YYYY`. Mở mục đã có thì cũng hiện dạng này"
    if f["type"] == "boolean":
        on, off = _labels(f)
        return f"{test_id}: nút bật tắt, hiện chữ \"{on}\" hoặc \"{off}\", bấm một lần là đổi. Mặc định \"{off}\""
    ids = ", ".join(f"`{name}-{f['name']}-{c['value']}` ({c['label']})" for c in f["choices"])
    return f"Chọn một: {ids}" + ("" if f["required"] else ". Bấm lại lựa chọn đang chọn thì bỏ trống")


def _labels(f):
    labels = {c["value"]: c["label"] for c in f["choices"]}
    return labels["true"], labels["false"]


def _permission_rules(feature):
    rules = ["Mọi đường dẫn đều cần đăng nhập, thiếu token thì 401. Bộ khung đã lo việc này."]
    admin = feature["admin_manages"]
    if feature["visibility"] == "private":
        rules.append("Mỗi người chỉ xem, sửa, xóa được mục của mình. Mục của người khác không có trong danh sách và trả 404, giống hệt mục không tồn tại.")
    else:
        rules.append("Mọi người xem được mọi mục. Chỉ người tạo được sửa và xóa, người khác nhận 403.")
    rules.append("Admin xem, sửa, xóa được mục của mọi người." if admin else "Quy định trên áp dụng cho mọi người, kể cả admin.")
    return rules


def contract(feature):
    """Quy định đầy đủ của một chức năng, dạng Markdown. Cùng đặc tả thì luôn ra cùng nội dung."""
    name, fields = feature["name"], feature["fields"]
    title = fields[0]
    lines = [
        f"# Chức năng `{name}`: {feature['title']}", "", feature["description"], "",
        "## Dữ liệu", "",
        "Mỗi mục có `id` (số), `createdAt` (thời gian ISO), `ownerId` (id người tạo) và các trường:", "",
        "| Trường | Tên hiển thị | Quy định |", "|---|---|---|",
        *(f"| `{f['name']}` | {cell(f['label'])} | {cell(_data_rule(f, f is title))} |" for f in fields), "",
        "## API", "",
        "| Cách gọi | Kết quả |", "|---|---|",
        f"| `GET /api/{name}` | 200, mảng các mục người gọi được xem, mới nhất trước |",
        *(f"| `GET /api/{name}?{f['name']}=<giá trị>` | 200, chỉ các mục có `{f['name']}` là giá trị đó: {cell(_choices(f))}. Giá trị khác, hoặc gửi hai lần: 400 |"
          for f in _filters(feature)),
        f"| `POST /api/{name}` | 201, trả mục vừa tạo |",
        f"| `GET /api/{name}/:id` | 200, một mục |",
        f"| `PUT /api/{name}/:id` | 200, trả mục sau khi sửa. Trường không gửi thì giữ nguyên |",
        f"| `DELETE /api/{name}/:id` | 204 |", "",
        "Dữ liệu sai quy định: 400. Không tồn tại: 404. Lỗi thì không làm đổi dữ liệu.", "",
        "## Quyền", "", *(f"- {rule}" for rule in _permission_rules(feature)), "",
        "## Giao diện", "",
        f"- Trang chính có mục \"{feature['title']}\", testID `nav-{name}`, dẫn tới `/{name}`. Factory đã thêm sẵn.",
        f"- `/{name}`: danh sách. Nút thêm `{name}-add` mở `/{name}/new`. Khi danh sách trống: `{name}-empty`.",
        f"- Mỗi dòng có testID `{name}-item-<id>`, hiện `{title['name']}`"
        + "".join(f", chữ của `{f['name']}`" + (f" (\"{_labels(f)[0]}\" hoặc \"{_labels(f)[1]}\")" if f["type"] == "boolean" else "")
                  for f in _shown(feature)) + ". Bấm vào thì mở mục đó.",
    ]
    for f in _filters(feature):
        ids = ", ".join(f"`{name}-filter-{f['name']}-{c['value']}` ({c['label']})" for c in f["choices"])
        lines.append(f"- Bộ lọc theo {f['label']} ở đầu danh sách: `{name}-filter-{f['name']}-all` (Tất cả, chọn sẵn), {ids}.")
    if _filters(feature):
        lines.append(f"- Đang lọc mà không có mục nào phù hợp thì hiện `{name}-no-match`, không hiện `{name}-empty`.")
    lines += [
        f"- `/{name}/new` và `/{name}/<id>`: biểu mẫu thêm và sửa, có mọi trường:",
        *(f"  - {_input_rule(name, f)}" for f in fields),
        f"- Nút lưu `{name}-save`. Lưu xong thì về danh sách. Chỉ ghi lại khi bấm lưu.",
        f"- Màn hình sửa có nút xóa `{name}-delete`, bấm xong hiện nút xác nhận `{name}-delete-confirm`. Xóa xong thì về danh sách.",
        *(["- Với mục của người khác, màn hình sửa vẫn có nút lưu và xóa như thường. Không có quyền thì hiện lỗi ở `error`."]
          if feature["visibility"] == "shared" else []),
        "- Lưu lỗi thì ở lại màn hình, hiện lỗi ở phần tử có testID `error` và giữ nguyên nội dung đang viết.",
        *(f"- {note}" for note in feature["ui_notes"]), "",
        "## Tiêu chí đạt", "",
        "| Mã | Loại | Nội dung |", "|---|---|---|",
        *(f"| {c['id']} | {c['kind']} | {cell(c['text'])} |" for c in criteria(feature)), "",
    ]
    return "\n".join(lines)


# ── Bản cho người dùng duyệt ────────────────────────────────────────────

KINDS = {"text": "chữ", "integer": "số nguyên", "boolean": "bật tắt", "date": "ngày", "choice": "chọn một"}


def describe(spec):
    lines = [f"# {spec['app_name']}", "", spec["summary"], "", "Có sẵn: đăng ký, đăng nhập, đăng xuất, vai trò admin và nhân viên."]
    for number, feature in enumerate(spec["features"], 1):
        who = "Chỉ người tạo xem được" if feature["visibility"] == "private" else "Mọi người xem được, chỉ người tạo sửa được"
        lines += ["", f"## {number}. {feature['title']} (`{feature['name']}`)", "", feature["description"], "",
                  f"- Quyền: {who}. " + ("Admin quản lý được tất cả." if feature["admin_manages"] else "Admin cũng như người khác."),
                  "- Dữ liệu:"]
        for f in feature["fields"]:
            detail = [KINDS[f["type"]]]
            if f.get("choices"):
                detail.append(" / ".join(c["label"] for c in f["choices"]))
            if "min" in f:
                detail.append(f"từ {f['min']} trở lên")
            if f["required"] and f["type"] != "boolean":
                detail.append("bắt buộc")
            if f.get("filter"):
                detail.append("có bộ lọc")
            lines.append(f"  - {f['label']}: {', '.join(detail)}")
        if feature["acceptance"]:
            lines += ["- Yêu cầu riêng:", *(f"  - {c['text']}" for c in feature["acceptance"])]
        if feature["ui_notes"]:
            lines += ["- Hình thức, **không được kiểm tra tự động**:", *(f"  - {note}" for note in feature["ui_notes"])]
    for title, key in (("AI tự giả định, hãy kiểm tra", "assumptions"), ("Sẽ không làm", "out_of_scope")):
        lines += ["", f"## {title}", "", *([f"- {text}" for text in spec[key]] or ["- Không có"])]
    return "\n".join(lines) + "\n"
