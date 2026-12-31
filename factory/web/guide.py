"""Phần giúp người dùng quyết định: đặc tả vừa đổi gì, và cần tự thử những gì trước khi duyệt app."""
from factory.spec import KINDS, linked


def _fields(old, new):
    before, after = {f["name"]: f for f in old["fields"]}, {f["name"]: f for f in new["fields"]}
    yield from (("+", f"trường \"{f['label']}\"") for name, f in after.items() if name not in before)
    yield from (("-", f"trường \"{f['label']}\"") for name, f in before.items() if name not in after)
    for name in after.keys() & before.keys():
        a, b, parts = before[name], after[name], []
        if a["label"] != b["label"]:
            parts.append(f"tên thành \"{b['label']}\"")
        if a["type"] != b["type"]:
            parts.append(f"kiểu từ {KINDS[a['type']]} thành {KINDS[b['type']]}")
        if a["required"] != b["required"]:
            parts.append("thành bắt buộc" if b["required"] else "thành không bắt buộc")
        labels = [[c["label"] for c in f.get("choices") or []] for f in (a, b)]
        if labels[0] != labels[1] and a["type"] == b["type"]:
            parts.append("lựa chọn thành " + " / ".join(labels[1]))
        if bool(a.get("filter")) != bool(b.get("filter")):
            parts.append("có bộ lọc" if b.get("filter") else "bỏ bộ lọc")
        if a.get("min") != b.get("min"):
            parts.append("bỏ giới hạn nhỏ nhất" if b.get("min") is None else f"giá trị từ {b['min']} trở lên")
        if a.get("max_length") != b.get("max_length") and b.get("max_length"):
            parts.append(f"dài tối đa {b['max_length']} ký tự")
        if parts:
            yield "~", f"trường \"{a['label']}\": {', '.join(parts)}"


def _feature(old, new):
    if old["title"] != new["title"]:
        yield "~", f"tên thành \"{new['title']}\""
    if old["description"] != new["description"]:
        yield "~", f"mô tả thành \"{new['description']}\""
    if (old.get("parent"), old.get("kind")) != (new.get("parent"), new.get("kind")):
        yield "~", "quan hệ với chức năng khác"
    if old["visibility"] != new["visibility"]:
        yield "~", "chỉ người tạo xem được" if new["visibility"] == "private" else "mọi người xem được"
    if old["admin_manages"] != new["admin_manages"]:
        yield "~", "admin quản lý được mọi mục" if new["admin_manages"] else "admin không còn quyền riêng"
    yield from _fields(old, new)
    texts = [[a["text"] for a in f["acceptance"]] for f in (old, new)]
    yield from _lines("yêu cầu", *texts)
    yield from _lines("hình thức", old["ui_notes"], new["ui_notes"])


def _lines(what, old, new):
    yield from (("+", f"{what}: {x}") for x in new if x not in old)
    yield from (("-", f"{what}: {x}") for x in old if x not in new)


def changes(old, new):
    """Khác biệt giữa hai bản đặc tả: [{"where", "sign": + - ~, "text"}]. Màu không tính, vì người dùng tự đổi."""
    if not old or not new:
        return []
    found = []
    add = lambda where, items: found.extend({"where": where, "sign": sign, "text": text} for sign, text in items)
    before, after = ({f["name"]: f for f in spec["features"]} for spec in (old, new))
    if old["app_name"] != new["app_name"]:
        add("Cả app", [("~", f"tên thành \"{new['app_name']}\"")])
    if old["summary"] != new["summary"]:
        add("Cả app", [("~", f"mô tả thành \"{new['summary']}\"")])
    for name, feature in after.items():
        add(feature["title"], _feature(before[name], feature) if name in before else [("+", "chức năng mới")])
    add("Cả app", [("-", f"chức năng \"{f['title']}\"") for name, f in before.items() if name not in after])
    add("Cả app", _lines("giả định", old["assumptions"], new["assumptions"]))
    add("Cả app", _lines("không làm", old["out_of_scope"], new["out_of_scope"]))
    return found


def tries(spec):
    """Việc người dùng nên tự thử, bằng lời thường. Lấy từ đặc tả đã duyệt, không gọi model."""
    result = []
    for f in linked(spec) if spec else []:
        parent, title = f.get("parent_feature"), f["title"].lower()
        if f.get("kind") == "toggle":
            items = [f"Mở một mục trong {parent['title']}, bấm \"{f['title']}\": số đếm tăng 1", "Bấm lần nữa: số đếm trở lại như cũ"]
        else:
            items = [(f"Mở một mục trong {parent['title']} rồi thêm {title}" if parent else f"Thêm một mục {title}") + ": mục mới hiện ngay"]
            required = next((x["label"] for x in f["fields"] if x["required"] and x["type"] != "boolean"), None)
            if required:
                items.append(f"Để trống \"{required}\" rồi lưu: app báo lỗi và giữ nội dung đang viết")
            items += [f"Lọc theo \"{x['label']}\": danh sách chỉ còn mục phù hợp" for x in f["fields"] if x.get("filter")]
            items += ["Sửa rồi lưu: nội dung mới hiện ra", "Xóa: app hỏi lại trước khi xóa"]
            items.append("Tạo tài khoản mới: không thấy mục của người khác" if f["visibility"] == "private" else
                         "Tạo tài khoản mới: xem được mục của người khác nhưng không sửa được")
            if f["admin_manages"]:
                items.append("Đăng nhập admin: sửa và xóa được mục của người khác")
        items += [a["text"] for a in f["acceptance"]] + [f"Nhìn bằng mắt: {note}" for note in f["ui_notes"]]
        result.append({"feature": f["name"], "title": f["title"], "items": items})
    return result
