"""Đặc tả có chức năng gắn vào chức năng khác."""
import copy
import json

import pytest

from factory import spec


def feature(name, title, *fields, **more):
    return {"name": name, "title": title, "description": title, "visibility": "shared", "admin_manages": True,
            "fields": list(fields), "acceptance": [], "ui_notes": []} | more


def text(name, label, limit=200):
    return {"name": name, "label": label, "type": "text", "required": True, "max_length": limit}


CHOICE = {"name": "topic", "label": "Nhóm", "type": "choice", "required": True, "filter": True,
          "choices": [{"value": "quy-trinh", "label": "Quy trình"}, {"value": "phuc-loi", "label": "Phúc lợi"}]}


@pytest.fixture
def data():
    return {"app_name": "Góp ý", "summary": "Góp ý nội bộ", "assumptions": [], "out_of_scope": [], "features": [
        feature("votes", "Ủng hộ", parent="posts", kind="toggle"),
        feature("comments", "Bình luận", text("content", "Nội dung", 1000), parent="posts", kind="child"),
        feature("posts", "Góp ý", text("title", "Tiêu đề"), CHOICE)]}


def parse(data, **more):
    return spec.parse_spec(json.dumps(data, ensure_ascii=False), **more)


def linked(data, name):
    return next(f for f in spec.linked(data) if f["name"] == name)


def test_cha_lam_truoc_con_lai_giu_thu_tu(data):
    assert parse(data).data, parse(data).messages
    assert [f["name"] for f in spec.linked(data)] == ["posts", "votes", "comments"]
    assert linked(data, "votes")["parent_feature"]["name"] == "posts" and "parent_feature" not in linked(data, "posts")


@pytest.mark.parametrize("change,word", [
    (lambda f: f[1].update(parent="khac"), "không có chức năng"),
    (lambda f: f[1].update(parent="comments"), "chính nó"),
    (lambda f: f[0].update(parent="comments"), "một tầng"),
    (lambda f: f[1].update(parent="votes"), "bật tắt"),
    (lambda f: f[1].pop("parent"), "phải có parent"),
    (lambda f: f[0].pop("parent"), "phải có parent"),
    (lambda f: f[1].pop("kind"), "phải có kind"),
    (lambda f: f[0].update(fields=[text("a", "A")]), "không có trường"),
    (lambda f: f[1].update(fields=[]), "ít nhất một trường"),
    (lambda f: f[2].update(fields=[]), "ít nhất một trường"),
    (lambda f: f[1].update(visibility="private"), "shared"),
    (lambda f: f[1]["fields"].append(CHOICE), "filter"),
    (lambda f: f[2]["fields"][0].update(max_length=201), "tiêu đề"),
    (lambda f: f[1]["fields"].append(text("parentId", "x")), "camelCase"),
])
def test_quan_he_sai(data, change, word):
    change(data["features"])
    result = parse(data)
    assert result.data is None and word in " ".join(result.messages), result.messages


def test_ban_nhap_cua_agent_phan_tich_chua_co_quan_he(data):
    """Agent phân tích để trống fields cho lượt thích. Quan hệ do agent kiến trúc ghi, bản nhập không được tự mang theo."""
    result = parse(data, draft=True)
    assert result.data and not any("parent" in f or "kind" in f for f in result.data["features"])
    data["features"] = data["features"][:1]
    assert parse(data, draft=True).data is None  # chỉ có một chức năng thì không gắn được vào đâu


def test_dac_ta_cu_van_nhu_truoc():
    old = json.loads((spec.SCHEMA.parents[1] / "mock/tasks/spec.json").read_text(encoding="utf-8"))
    assert spec.linked(old) == old["features"] and parse(old).data


def test_hop_dong_muc_con(data):
    f = linked(data, "comments")
    text, rules = spec.contract(f), " ".join(c["text"] for c in spec.criteria(f))
    for part in ("GET /api/comments?parentId=<id>", "`parentId`", "`ownerName`", "client/src/parts/comments.tsx", "`comments-empty`",
                 "`comments-edit-<id>`", "`comments-error`", "`comments-retry`", "ON DELETE CASCADE", "requireParent", 'POST /api/posts', '"topic": "quy-trinh"',
                 "`posts-topic-quy-trinh`", "HUONG_DAN_QUAN_HE.md", "Admin sửa, xóa được", 'REFERENCES "posts"(id)', "tối đa 200 ký tự"):
        assert part in text, part
    for part in ("mục cha khác", "Xóa mục cha", "parentId"):
        assert part in rules, part
    assert "nav-comments" not in text and "`/comments/new`" not in text


def test_hop_dong_bat_tat(data):
    f = linked(data, "votes")
    text, rules = spec.contract(f), " ".join(c["text"] for c in spec.criteria(f))
    for part in ("GET /api/votes?parentId=<id>", "PUT /api/votes/:parentId", "DELETE /api/votes/:parentId", "`votes-toggle`", "`votes-count`", "UNIQUE (parent_id, owner_id)"):
        assert part in text, part
    assert "hai lần" in rules and "hai người" in rules.lower() and "/new" not in text.split("## Tạo mục cha")[0]


def test_quyen_theo_muc_cha(data):
    rule = lambda: " ".join(c["text"] for c in spec.criteria(linked(data, "comments")))
    assert "403" in rule()
    data["features"][2].update(visibility="private", admin_manages=False)
    assert "404" in rule() and "403" not in rule() and "Admin sửa, xóa được" not in spec.contract(linked(data, "comments"))
    data["features"][2]["admin_manages"] = True
    data["features"][1]["admin_manages"] = False
    assert "Admin" in rule() and "403" in rule()


def test_shared_co_ten_nguoi_tao_va_dang_doc(data):
    f = linked(data, "posts")
    text = spec.contract(f)
    for part in ("`ownerName`", "`posts-view-title`", "`posts-view-ownerName`", "không có nút lưu và xóa", '<Parts of="posts"', "bảng `posts`", "`posts-parts`", "bật tắt hiện tên hiển thị"):
        assert part in text, part
    private = spec.contract(f | {"visibility": "private"})
    assert "ownerName" not in private and "posts-view-" not in private and '<Parts of="posts"' in private


def test_ban_cho_nguoi_dung_ghi_quan_he(data):
    text = spec.describe(data)
    assert "Thuộc về Góp ý" in text and "mỗi người bật một lần" in text and text.index("(`posts`)") < text.index("(`comments`)")


def test_ma_hash_cua_con_doi_theo_cha(data):
    before = spec.spec_hash(linked(data, "comments"))
    changed = copy.deepcopy(data)
    changed["features"][2]["visibility"] = "private"
    assert spec.spec_hash(linked(changed, "comments")) != before


def test_quy_dinh_rieng_cua_cha_co_trong_hop_dong_cua_con(data):
    data["features"][2]["acceptance"] = [{"kind": "api", "text": "Tiêu đề không được trùng nhau"}]
    for name in ("comments", "votes"):
        assert "Tiêu đề không được trùng nhau" in spec.contract(linked(data, name))


def test_ban_nhap_khong_co_chuc_nang_nao_dung_rieng_duoc(data):
    data["features"] = [feature("votes", "Ủng hộ"), feature("likes", "Thích")]
    assert parse(data, draft=True).data is None
