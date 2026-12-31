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
from factory.palettes import DEFAULT, DEFAULT_STYLE, PALETTES, STYLES
from factory.report import cell

SCHEMA = Path(__file__).with_name("schemas") / "spec.schema.json"
_VALIDATOR = Draft202012Validator(json.loads(SCHEMA.read_text(encoding="utf-8")))
CATEGORIES = {"required": "missing_field", "enum": "enum",
              **dict.fromkeys(("minLength", "maxLength", "minItems", "maxItems"), "length")}
DEFAULT_LENGTH = 200
# Cột có sẵn, tên trùng với testID của nút, và từ bị cấm trong code của agent.
RESERVED_FIELDS = {"id", "createdAt", "ownerId", "ownerName", "parentId", "add", "empty", "item", "save", "delete", "filter",
                   "edit", "cancel", "view", "error", "retry", "loading", "toggle", "count",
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


def _field_problems(f, title):
    kind, choices = f["type"], [c["value"] for c in f.get("choices", [])]
    if not re.fullmatch(r"[a-z][a-zA-Z0-9]{0,29}", f["name"]) or f["name"] in RESERVED_FIELDS:
        yield f"name phải là camelCase không dấu, khác các tên {', '.join(sorted(RESERVED_FIELDS))}"
    if title and not (kind == "text" and f["required"] and f.get("max_length", DEFAULT_LENGTH) <= title):
        yield f"trường đầu tiên là tiêu đề, phải có type text, required true, max_length không quá {title}"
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


def _relation_problems(feature, features):
    """Chỉ một tầng: chức năng cha phải là chức năng thường."""
    parent, kind = feature.get("parent"), feature.get("kind")
    if bool(parent) != bool(kind):
        yield "phải có kind khi có parent" if parent else "phải có parent khi có kind"
        return
    if not feature["fields"] and kind != "toggle":
        yield "fields phải có ít nhất một trường"
    if not kind:
        return
    target = features.get(parent)
    if parent == feature["name"]:
        yield "parent không được là chính nó"
    elif not target:
        yield "parent: không có chức năng này"
    elif target.get("kind") == "toggle":
        yield "parent không được là chức năng bật tắt"
    elif target.get("kind"):
        yield "chỉ hỗ trợ một tầng, parent phải là chức năng không gắn vào đâu"
    if feature["visibility"] != "shared":
        yield "visibility phải là shared, vì ai xem được mục cha thì xem được mục này"
    if kind == "toggle" and feature["fields"]:
        yield "chức năng bật tắt không có trường nào"
    if any(f.get("filter") for f in feature["fields"]):
        yield "chức năng gắn vào chức năng khác không có filter"


def _rule_problems(data, draft):
    names = [feature["name"] for feature in data["features"]]
    if draft and not any(feature["fields"] for feature in data["features"]):
        yield "features: phải có ít nhất một chức năng có fields"
    features = {feature["name"]: feature for feature in data["features"]}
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
        if not draft:
            yield from (f"{where}: {problem}" for problem in _relation_problems(feature, features))
        long = draft or feature.get("kind") == "child"  # nội dung bình luận được dài hơn tiêu đề
        seen = set()
        for j, f in enumerate(feature["fields"]):
            for problem in _field_problems(f, j == 0 and (5000 if long else 200)):
                yield f"{where}.fields.{j}: {problem}"
            if f["name"].lower() in seen:
                yield f"{where}.fields.{j}.name: trùng với trường khác"
            seen.add(f["name"].lower())


def parse_spec(raw, draft=False):
    """draft là bản của agent phân tích, chưa có quan hệ. Lượt thích khi đó là chức năng có fields rỗng."""
    try:
        data = load_json(raw)
        json.dumps(data, ensure_ascii=False).encode()  # ký tự hỏng, ví dụ nửa emoji, không lưu được
    except (ValueError, RecursionError):
        return SpecResult(None, ["syntax"], ["Không parse được JSON"])
    _drop_nulls(data)
    _fix_choices(data)
    if draft:
        data = without_relations(data)
    errors, messages = [], []
    for error in _VALIDATOR.iter_errors(data):
        kind = CATEGORIES.get(error.validator, "other")
        errors.append(kind)
        where = ".".join(str(p) for p in error.absolute_path) or "object gốc"
        limit = f" {error.validator_value}" if isinstance(error.validator_value, (int, list)) else ""
        messages.append(f"{where}: vi phạm {error.validator}{limit}")
    if not errors:
        messages = list(_rule_problems(data, draft and len(data["features"]) > 1))
        errors = ["rule"] * bool(messages)
    if errors:
        return SpecResult(None, list(dict.fromkeys(errors)), messages)
    return SpecResult(data)


def without_relations(data):
    try:
        return data | {"features": [{k: v for k, v in f.items() if k not in ("parent", "kind")} for f in data["features"]]}
    except (TypeError, KeyError, AttributeError):
        return data  # sai dạng thì schema sẽ báo


def linked(spec):
    """Các chức năng theo thứ tự làm: chức năng cha trước. Chức năng con mang theo cả đặc tả của cha trong parent_feature,
    nên hợp đồng và mã hash của nó đổi khi cha đổi."""
    features = {f["name"]: f for f in spec["features"]}
    joined = [f | {"parent_feature": features[f["parent"]]} if f.get("parent") else f for f in spec["features"]]
    return sorted(joined, key=lambda f: "parent_feature" in f)


def spec_hash(spec):
    return hashlib.sha256(json.dumps(spec, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def apply_tweak(spec, patch):
    """Áp dụng chỉnh sửa hiển thị không cần gọi model (tên app, mô tả, tên chức năng, nhãn trường).

    Chỉ cho đổi chữ hiển thị, không đổi tên kỹ thuật, kiểu, quan hệ hay quyền. Trả về (spec mới, các lỗi).
    """
    if not isinstance(patch, dict):
        return None, ["Nội dung chỉnh sửa phải là object JSON"]
    updated = json.loads(json.dumps(spec))
    if "app_name" in patch:
        if not isinstance(patch["app_name"], str):
            return None, ["app_name phải là chữ"]
        updated["app_name"] = " ".join(patch["app_name"].split())
    if "summary" in patch:
        if not isinstance(patch["summary"], str):
            return None, ["summary phải là chữ"]
        updated["summary"] = " ".join(patch["summary"].split())
    if "features" in patch:
        if not isinstance(patch["features"], dict):
            return None, ["features phải là object theo tên chức năng"]
        by_name = {f["name"]: f for f in updated["features"]}
        for name, changes in patch["features"].items():
            if name not in by_name or not isinstance(changes, dict):
                return None, [f"Không có chức năng {name!r}"]
            feature = by_name[name]
            for key in ("title", "description"):
                if key in changes:
                    if not isinstance(changes[key], str):
                        return None, [f"{name}.{key} phải là chữ"]
                    feature[key] = " ".join(changes[key].split())
            if "fields" in changes:
                if not isinstance(changes["fields"], dict):
                    return None, [f"{name}.fields phải là object theo tên trường"]
                fields = {f["name"]: f for f in feature["fields"]}
                for fname, label in changes["fields"].items():
                    if fname not in fields or not isinstance(label, str):
                        return None, [f"Không có trường {name}.{fname}"]
                    fields[fname]["label"] = " ".join(label.split())
    checked = parse_spec(json.dumps(updated, ensure_ascii=False))
    return checked.data, checked.messages


# ── Tiêu chí đạt ────────────────────────────────────────────────────────

def _filters(feature):
    return [f for f in feature["fields"] if f.get("filter")]


def _shown(feature):
    """Các trường hiện thành chữ trong danh sách, ngoài tiêu đề."""
    return [f for f in feature["fields"] if f["type"] in ("boolean", "choice")]


def criteria(feature):
    """Tiêu chí đạt có mã. Phần chung sinh từ đặc tả, phần riêng do agent phân tích viết ở cuối."""
    items = {"child": _child_criteria, "toggle": _toggle_criteria}.get(feature.get("kind"), _own_criteria)(feature)
    items += [(c["kind"], c["text"]) for c in feature["acceptance"]]
    return [{"id": f"A{i}", "kind": kind, "text": text} for i, (kind, text) in enumerate(items, 1)]


def _own_criteria(feature):
    private, admin = feature["visibility"] == "private", feature["admin_manages"]
    items = [
        ("api", f"Thêm một mục trả 201 với đủ mọi trường{'' if private else ', kể cả `ownerName`'}. Xem lại bằng GET theo id và trong danh sách thấy đúng dữ liệu đó"),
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
        ("ui", f"Mở một mục thì trong màn hình có phần tử `{feature['name']}-parts`. Sửa rồi lưu thì danh sách hiện nội dung mới"),
        ("ui", "Xóa phải bấm xác nhận, xong thì mục biến mất khỏi danh sách"),
        ("ui", "Lưu bị lỗi thì ở lại màn hình, hiện lỗi và giữ nguyên nội dung đang viết ở mọi ô, kể cả lựa chọn và nút bật tắt"),
    ]
    if _filters(feature):
        items.append(("ui", "Bấm bộ lọc thì danh sách chỉ còn các mục phù hợp, bấm Tất cả thì hiện lại đủ"
                      + (". Dùng nhiều bộ lọc cùng lúc thì chỉ còn mục khớp tất cả" if many else "")))
        if private:  # danh sách shared có mục của test khác
            items.append(("ui", f"Đã có mục nhưng lọc không ra kết quả thì hiện `{feature['name']}-no-match`, không hiện `{feature['name']}-empty`"))
    if not private:
        items.append(("ui", "Mở mục của người khác thì hiện dạng đọc với tên người tạo, không có nút lưu và xóa, và cũng có phần tử `" + feature["name"] + "-parts`"
                      + (". Admin thì vẫn thấy biểu mẫu và sửa được" if admin else "")))
    return items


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


LOGIN_RULE = "Mọi đường dẫn đều cần đăng nhập, thiếu token thì 401. Bộ khung đã lo việc này."


def _permission_rules(feature):
    rules = [LOGIN_RULE]
    admin = feature["admin_manages"]
    if feature["visibility"] == "private":
        rules.append("Mỗi người chỉ xem, sửa, xóa được mục của mình. Mục của người khác không có trong danh sách và trả 404, giống hệt mục không tồn tại.")
    else:
        rules.append("Mọi người xem được mọi mục. Chỉ người tạo được sửa và xóa, người khác nhận 403.")
    rules.append("Admin xem, sửa, xóa được mục của mọi người." if admin else "Quy định trên áp dụng cho mọi người, kể cả admin.")
    return rules


def contract(feature):
    """Quy định đầy đủ của một chức năng, dạng Markdown. Cùng đặc tả thì luôn ra cùng nội dung. Chức năng con phải lấy từ linked()."""
    lines = {"child": _child_contract, "toggle": _toggle_contract}.get(feature.get("kind"), _own_contract)(feature)
    return "\n".join([
        f"# Chức năng `{feature['name']}`: {feature['title']}", "", feature["description"], "", *lines,
        *(f"- {note}" for note in feature["ui_notes"]), "",
        "## Tiêu chí đạt", "",
        "| Mã | Loại | Nội dung |", "|---|---|---|",
        *(f"| {c['id']} | {c['kind']} | {cell(c['text'])} |" for c in criteria(feature)), ""])


def _own_contract(feature):
    name, fields, shared = feature["name"], feature["fields"], feature["visibility"] == "shared"
    title = fields[0]
    lines = [
        "## Dữ liệu", "",
        "Mỗi mục có `id` (số), `createdAt` (thời gian ISO), `ownerId` (id người tạo)" + (", `ownerName` (tên người tạo)" if shared else "") + " và các trường:", "",
        "| Trường | Tên hiển thị | Quy định |", "|---|---|---|",
        *(f"| `{f['name']}` | {cell(f['label'])} | {cell(_data_rule(f, f is title))} |" for f in fields), "",
        f"Lưu trong bảng `{table(name)}`, có cột `id` và `owner_id`. Trong SQL luôn viết tên bảng trong nháy kép.", "",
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
                  for f in _shown(feature)) + (", tên người tạo" if shared else "") + ". Bấm vào thì mở mục đó.",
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
        *([f"- Mở mục của người khác thì hiện dạng đọc, không có nút lưu và xóa: tên người tạo ở `{name}-view-ownerName`, mỗi trường ở `{name}-view-<tên trường>` ("
           + ", ".join(f"`{name}-view-{f['name']}`" for f in fields) + "). Số hiện dạng `1.250.000`, ngày hiện `DD/MM/YYYY`, lựa chọn và bật tắt hiện tên hiển thị, trường trống hiện `Chưa có`."
           + (" Admin thì thấy biểu mẫu sửa và nút xóa ở mọi mục." if feature["admin_manages"] else " Admin cũng như người khác.")] if shared else []),
        f"- Dưới nội dung của một mục đã có, ở cả biểu mẫu sửa và dạng đọc, đặt `<Parts of=\"{name}\" id={{id của mục}} />` để chức năng khác gắn phần của nó vào. Nó tạo phần tử có testID `{name}-parts`, đang trống nên test bằng `toBeAttached()`.",
        "- Lưu lỗi thì ở lại màn hình, hiện lỗi ở phần tử có testID `error` và giữ nguyên nội dung đang viết.",
    ]
    return lines


# ── Chức năng gắn vào chức năng khác ────────────────────────────────────

def table(name):
    return name.replace("-", "_")


def _hidden_parent(feature):
    """Có người không xem được mục cha hay không."""
    return feature["parent_feature"]["visibility"] == "private"


def _admin_sees(feature):
    return not _hidden_parent(feature) or feature["parent_feature"]["admin_manages"]


def _parent_rules(feature):
    parent = feature["parent_feature"]
    who = "Mọi người xem được mọi mục cha" if not _hidden_parent(feature) else (
        "Chỉ người tạo xem được mục cha" + (", và admin" if parent["admin_manages"] else ", kể cả admin cũng không xem được"))
    return [LOGIN_RULE,
            f"Quyền xem theo mục cha (`{parent['name']}`). {who}. Không xem được mục cha thì mọi đường dẫn trả 404, giống hệt mục cha không tồn tại.",
            "Hàm `requireParent` và `checkParent` trong `api/src/parent.ts` đã lo phần này, phải gọi ở mọi đường dẫn."]


def _child_criteria(feature):
    hidden, admin = _hidden_parent(feature), feature["admin_manages"] and _admin_sees(feature)
    items = [
        ("api", "Thêm một mục trả 201 với đủ mọi trường, kể cả `parentId` và `ownerName`. Xem lại bằng GET theo id và trong danh sách của mục cha thấy đúng dữ liệu đó"),
        ("api", "Sửa một trường thì các trường không gửi được giữ nguyên. Gửi `parentId` khi sửa thì trả 400 và mục vẫn thuộc mục cha cũ"),
        ("api", "Xóa trả 204, sau đó GET, PUT, DELETE theo id đó trả 404 và danh sách không còn mục đó"),
        ("api", "Danh sách xếp mới nhất trước, và không có mục thuộc mục cha khác"),
        ("api", "Dữ liệu sai quy định khi thêm hoặc sửa trả 400 và không làm đổi dữ liệu đã có. Thiếu `parentId` hoặc sai kiểu, khi thêm và khi xem danh sách, cũng trả 400"),
        ("api", "Mục cha không tồn tại thì xem danh sách và thêm đều trả 404"),
        ("api", "Xóa mục cha thì các mục thuộc về nó bị xóa theo, GET theo id trả 404"),
    ]
    if hidden:
        items.append(("api", "Người không xem được mục cha: xem danh sách, thêm, GET, PUT, DELETE theo id đều trả 404 và dữ liệu không đổi"))
    else:
        items.append(("api", "Người dùng khác xem được mục này, nhưng PUT, DELETE trả 403 và dữ liệu không đổi"))
    if admin:
        items.append(("api", "Admin xem, sửa, xóa được mục của người khác"))
    elif _admin_sees(feature):
        items.append(("api", "Admin xem được mục của người khác, nhưng PUT, DELETE trả 403 như mọi người"))
    items += [
        ("ui", "Mở một mục cha thì thấy phần này trong màn hình. Khi chưa có mục nào thì hiện thông báo trống"),
        ("ui", "Thêm một mục bằng biểu mẫu rồi thấy nó trong danh sách kèm tên người tạo, các ô nhập trở lại như lúc đầu. Tải lại trang vẫn thấy"),
        ("ui", "Bấm sửa một mục, đổi nội dung rồi lưu thì danh sách hiện nội dung mới"),
        ("ui", "Xóa phải bấm xác nhận, xong thì mục biến mất khỏi danh sách"),
        ("ui", "Lưu bị lỗi thì hiện lỗi và giữ nguyên nội dung đang viết ở mọi ô"),
        ("ui", "Tải danh sách bị lỗi thì mục cha vẫn hiện, lỗi chỉ ở phần này và bấm thử lại thì tải lại được"),
    ]
    if not hidden:
        items.append(("ui", "Mục của người khác không có nút sửa và xóa" + (". Admin thì có và dùng được" if admin else "")))
    return items


def _toggle_criteria(feature):
    items = [
        ("api", "Mục cha mới có `count` là 0 và `mine` là false. Bật rồi xem lại thì `count` là 1 và `mine` là true, tắt thì trở lại như đầu"),
        ("api", "Bật hai lần vẫn đếm 1. Tắt hai lần, hoặc tắt khi chưa bật, vẫn trả 200 và đếm đúng"),
        ("api", "Hai người cùng bật thì đếm 2, `mine` đúng với từng người. Một người tắt thì chỉ mất lượt của người đó"),
        ("api", "Bật ở mục cha này không làm đổi mục cha khác"),
        ("api", "Mục cha không tồn tại hoặc đã bị xóa thì cả ba đường dẫn trả 404. Xem mà thiếu `parentId` hoặc sai kiểu thì trả 400"),
    ]
    if _hidden_parent(feature):
        items.append(("api", "Người không xem được mục cha: cả ba đường dẫn trả 404 và số đếm không đổi"))
    return items + [
        ("ui", "Mở một mục cha, bấm nút thì số đếm tăng 1 và nút ở trạng thái bật. Tải lại trang vẫn như vậy"),
        ("ui", "Bấm lần nữa thì số đếm giảm 1 và nút trở về trạng thái tắt"),
        ("ui", "Bấm mà bị lỗi thì hiện lỗi, số đếm và trạng thái nút không đổi"),
    ]


def _example(f, number=1):
    """Giá trị hợp lệ cho một trường, để hợp đồng ghi được ví dụ chạy được."""
    return {"text": "Mẫu"[:f.get("max_length", DEFAULT_LENGTH)], "integer": max(number, f.get("min", number)), "boolean": False, "date": "2035-01-15",
            "choice": f["choices"][0]["value"] if f["type"] == "choice" else None}[f["type"]]


def _make_parent(feature):
    """Cách tạo mục cha trong test, vì agent kiểm thử không thấy hợp đồng của chức năng cha."""
    parent = feature["parent_feature"]
    name, needed = parent["name"], [f for f in parent["fields"] if f["required"] and f["type"] != "boolean"]
    body = json.dumps({f["name"]: _example(f) for f in needed}, ensure_ascii=False)
    first, steps = needed[0], []
    for f in needed[1:]:
        value = _example(f)
        shown = "15/01/2035" if f["type"] == "date" else value
        steps.append(f"bấm `{name}-{f['name']}-{value}`" if f["type"] == "choice" else f"điền `{name}-{f['name']}` là `{shown}`")
    return ["## Tạo mục cha trong test", "",
            f"- API: `POST /api/{name}` với `{body}` trả 201, `data.id` là `parentId`. `DELETE /api/{name}/:id` để xóa.",
            f"- Giao diện: mở `/{name}/new`, điền `{name}-{first['name']}` là một tiêu đề riêng cho mỗi test, dài tối đa {first.get('max_length', DEFAULT_LENGTH)} ký tự" + "".join(f", {x}" for x in steps)
            + f", bấm `{name}-save`. Về danh sách thì bấm dòng `{name}-item-<id>` có tiêu đề đó để mở mục cha, địa chỉ là `/{name}/<id>`.",
            *([f"- Chức năng cha còn có quy định riêng, dữ liệu tạo ra phải theo: {'; '.join(c['text'] for c in parent['acceptance'])}."] if parent["acceptance"] else []),
            "- Chức năng cha đã có sẵn và đã đạt, không cần test lại nó.", ""]


def _child_contract(feature):
    name, fields, parent = feature["name"], feature["fields"], feature["parent_feature"]
    admin = feature["admin_manages"] and _admin_sees(feature)
    return [
        f"Đây là **mục con** của chức năng `{parent['name']}` ({parent['title']}). Đọc `HUONG_DAN_QUAN_HE.md` trước khi viết code.", "",
        "## Dữ liệu", "",
        "Mỗi mục có `id` (số), `parentId` (id của mục cha), `createdAt` (thời gian ISO), `ownerId` (id người tạo), `ownerName` (tên người tạo) và các trường:", "",
        "| Trường | Tên hiển thị | Quy định |", "|---|---|---|",
        f"| `parentId` | {cell(parent['title'])} | Số nguyên dương kiểu JSON, id của một mục `{parent['name']}`. Bắt buộc khi thêm. Không đổi được: có trong nội dung sửa thì 400 |",
        *(f"| `{f['name']}` | {cell(f['label'])} | {cell(_data_rule(f, False))} |" for f in fields), "",
        f"Lưu trong bảng `{table(name)}`, có cột `id`, `owner_id` và `parent_id INTEGER NOT NULL REFERENCES \"{table(parent['name'])}\"(id) ON DELETE CASCADE`. Trong SQL luôn viết tên bảng trong nháy kép.", "",
        "## API", "",
        "| Cách gọi | Kết quả |", "|---|---|",
        f"| `GET /api/{name}?parentId=<id>` | 200, mảng các mục thuộc mục cha đó, mới nhất trước. Thiếu, sai kiểu hoặc gửi hai lần: 400 |",
        f"| `POST /api/{name}` | 201, trả mục vừa tạo |",
        f"| `GET /api/{name}/:id` | 200, một mục |",
        f"| `PUT /api/{name}/:id` | 200, trả mục sau khi sửa. Trường không gửi thì giữ nguyên |",
        f"| `DELETE /api/{name}/:id` | 204 |", "",
        "Dữ liệu sai quy định: 400. Không tồn tại: 404. Lỗi thì không làm đổi dữ liệu.", "",
        "## Quyền", "", *(f"- {rule}" for rule in _parent_rules(feature)),
        "- Ai xem được mục cha thì xem và thêm được mục ở đây. Chỉ người tạo được sửa và xóa mục của mình, người khác nhận 403.",
        *(["- Admin sửa, xóa được mục của mọi người."] if admin else ["- Admin cũng như người khác."]), "",
        "## Giao diện", "",
        f"Không có màn hình riêng và không có mục ở trang chính. Toàn bộ nằm trong `client/src/parts/{name}.tsx`, hiện bên dưới nội dung của mục cha tại `/{parent['name']}/<id>`.", "",
        f"- Tên phần là \"{feature['title']}\". Luôn có biểu mẫu thêm, gồm mọi trường:",
        *(f"  - {_input_rule(name, f)}" for f in fields),
        f"- Nút lưu `{name}-save`. Lưu xong thì các ô trở lại như lúc đầu và danh sách có mục mới.",
        f"- Danh sách, mới nhất trước. Mỗi mục có testID `{name}-item-<id>`, hiện tên người tạo và mọi trường: số dạng `1.250.000`, ngày dạng `DD/MM/YYYY`, lựa chọn và bật tắt hiện tên hiển thị, trường trống thì không hiện gì. Danh sách trống: `{name}-empty`.",
        f"- Mục mình được sửa có nút sửa `{name}-edit-<id>` và nút xóa `{name}-delete-<id>`, bấm xóa thì hiện nút xác nhận `{name}-delete-<id>-confirm`. Mục khác không có các nút này.",
        f"- Bấm sửa thì đưa nội dung lên cùng biểu mẫu đó, và hiện thêm nút `{name}-cancel` để thôi sửa. Lưu xong hoặc thôi sửa thì biểu mẫu trở lại để thêm mới.",
        f"- Lỗi khi lưu, xóa hoặc tải danh sách hiện ở phần tử `{name}-error`, không dùng `error` vì đó là của mục cha. Lưu lỗi thì giữ nguyên nội dung đang viết. Tải lỗi thì có nút `{name}-retry`.",
        *([""] + _make_parent(feature))[:-1],
    ]


def _toggle_contract(feature):
    name, parent = feature["name"], feature["parent_feature"]
    return [
        f"Đây là chức năng **bật tắt** gắn vào `{parent['name']}` ({parent['title']}): mỗi người bật được một lần ở mỗi mục. Đọc `HUONG_DAN_QUAN_HE.md` trước khi viết code.", "",
        "## Dữ liệu", "",
        "API trả `{ \"count\": số người đang bật, \"mine\": người gọi có đang bật không }`.", "",
        f"Lưu trong bảng `{table(name)}`, có cột `owner_id`, `parent_id INTEGER NOT NULL REFERENCES \"{table(parent['name'])}\"(id) ON DELETE CASCADE`, và `UNIQUE (parent_id, owner_id)`. Trong SQL luôn viết tên bảng trong nháy kép.", "",
        "## API", "",
        "| Cách gọi | Kết quả |", "|---|---|",
        f"| `GET /api/{name}?parentId=<id>` | 200, trạng thái của mục cha đó. Thiếu, sai kiểu hoặc gửi hai lần: 400 |",
        f"| `PUT /api/{name}/:parentId` | 200, bật, trả trạng thái mới. Đang bật thì giữ nguyên |",
        f"| `DELETE /api/{name}/:parentId` | 200, tắt, trả trạng thái mới. Đang tắt thì giữ nguyên |", "",
        "## Quyền", "", *(f"- {rule}" for rule in _parent_rules(feature)),
        "- Mỗi người, kể cả admin, chỉ bật tắt được lượt của chính mình.", "",
        "## Giao diện", "",
        f"Không có màn hình riêng và không có mục ở trang chính. Toàn bộ nằm trong `client/src/parts/{name}.tsx`, hiện bên dưới nội dung của mục cha tại `/{parent['name']}/<id>`.", "",
        f"- Nút \"{feature['title']}\" testID `{name}-toggle`, có `aria-checked` là `true` hoặc `false` theo trạng thái của người đang dùng. Số đếm ở `{name}-count`, chỉ có con số.",
        f"- Bấm nút thì gọi API rồi hiện số mới. Lỗi thì hiện ở `{name}-error`, không dùng `error` vì đó là của mục cha, số và nút giữ nguyên. Tải lỗi thì có nút `{name}-retry`.",
        *([""] + _make_parent(feature))[:-1],
    ]


# ── Bản cho người dùng duyệt ────────────────────────────────────────────

KINDS = {"text": "chữ", "integer": "số nguyên", "boolean": "bật tắt", "date": "ngày", "choice": "chọn một"}


def describe(spec):
    lines = [f"# {spec['app_name']}", "", spec["summary"], "", "Có sẵn: đăng ký, đăng nhập, đăng xuất, vai trò admin và nhân viên.",
             f"Màu của app: {PALETTES[spec.get('color', DEFAULT)]['label']}. Phong cách: {STYLES[spec.get('style', DEFAULT_STYLE)]['label']}."]
    for number, feature in enumerate(linked(spec), 1):
        who = "Chỉ người tạo xem được" if feature["visibility"] == "private" else "Mọi người xem được, chỉ người tạo sửa được"
        parent = feature.get("parent_feature")
        if parent:
            who = f"Ai xem được {parent['title']} thì xem được" + (", chỉ người viết sửa được" if feature["kind"] == "child" else "")
        lines += ["", f"## {number}. {feature['title']} (`{feature['name']}`)", "", feature["description"], ""]
        if parent:
            lines.append(f"- Thuộc về {parent['title']}, hiện trong từng mục. Xóa mục đó thì mất theo.")
        if feature.get("kind") == "toggle":
            lines += ["- Nút bật tắt có số đếm, mỗi người bật một lần.", f"- Quyền: {who}."]
            fields = False
        else:
            fields = True
        lines += [f"- Quyền: {who}. " + ("Admin quản lý được tất cả." if feature["admin_manages"] and (not parent or _admin_sees(feature)) else "Admin cũng như người khác."),
                  "- Dữ liệu:"] if fields else []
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
