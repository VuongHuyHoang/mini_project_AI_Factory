import copy
import json
from pathlib import Path

import pytest

from factory import spec

SAMPLE = Path(spec.__file__).with_name("mock") / "tasks" / "spec.json"
CHOICES = [{"value": "cao", "label": "Cao"}, {"value": "thap", "label": "Thấp"}]


@pytest.fixture
def data():
    return json.loads(SAMPLE.read_text(encoding="utf-8"))


def parse(data):
    return spec.parse_spec(json.dumps(data, ensure_ascii=False))


def field(**change):
    return {"name": "level", "label": "Mức", "type": "choice", "required": True, "choices": CHOICES} | change


def test_dac_ta_mau_hop_le(data):
    result = parse(data)
    assert result.data["features"][0]["name"] == "tasks" and not result.errors


def test_json_trong_khoi_markdown_va_gia_tri_null_van_doc_duoc(data):
    data["features"][0]["fields"][0]["choices"] = None
    data["features"][0]["fields"][0]["filter"] = False
    raw = "```json\n" + json.dumps(data) + "\n```"
    result = spec.parse_spec(raw)
    assert result.data and "choices" not in result.data["features"][0]["fields"][0]


@pytest.mark.parametrize("change,error", [
    (lambda d: d.pop("summary"), "missing_field"),
    (lambda d: d["features"][0].update(visibility="public"), "enum"),
    (lambda d: d.update(app_name="a" * 41), "length"),
    (lambda d: d.update(app_name=""), "length"),
    (lambda d: d.update(features=[]), "length"),
    (lambda d: d.update(summary="a\nb"), "other"),
    (lambda d: d.update(la="x"), "other"),
    (lambda d: d["features"].append(copy.deepcopy(d["features"][0])), "rule"),
    (lambda d: d["features"][0].update(name="auth"), "rule"),
    (lambda d: d["features"][0].update(name="notes"), "rule"),
    (lambda d: d["features"][0].update(name="Tasks"), "rule"),
    (lambda d: d["features"][0]["fields"].append(field(name="id")), "rule"),
    (lambda d: d["features"][0]["fields"].append(field(name="save")), "rule"),
    (lambda d: d["features"][0]["fields"].append(field(name="constructor")), "rule"),
    (lambda d: d["features"][0]["fields"].append(field(name="done")), "rule"),
    (lambda d: d["features"][0]["fields"].append(field(choices=None)), "rule"),
    (lambda d: d["features"][0]["fields"].append(field(choices=CHOICES[:1] * 2)), "rule"),
    (lambda d: d["features"][0]["fields"].append(field(choices=[*CHOICES, {"value": "all", "label": "x"}])), "rule"),
    (lambda d: d["features"][0]["fields"].append(field(type="boolean")), "rule"),
    (lambda d: d["features"][0]["fields"].append(field(type="date")), "rule"),
    (lambda d: d["features"][0]["fields"].append(field(type="integer", choices=None, filter=True)), "rule"),
    (lambda d: d["features"][0]["fields"].append(field(max_length=5)), "rule"),
    (lambda d: d["features"][0]["fields"][0].update(required=False), "rule"),
    (lambda d: d["features"][0]["fields"].reverse(), "rule"),
])
def test_dac_ta_sai(data, change, error):
    change(data)
    result = parse(data)
    assert result.data is None and error in result.errors and result.messages


@pytest.mark.parametrize("raw", ["", "không phải json", "[]", "5", '{"app_name": ', "[" * 100_000])
def test_khong_phai_json_object(raw):
    assert spec.parse_spec(raw).data is None


def test_thong_bao_loi_khong_chep_noi_dung(data):
    data["app_name"] = "BIMAT" * 20
    data["features"][0]["name"] = "BIMAT"
    messages = " ".join(parse(data).messages)
    data["app_name"] = "a"
    assert "BIMAT" not in messages + " ".join(parse(data).messages)


def test_hash_khong_phu_thuoc_thu_tu_khoa(data):
    other = dict(reversed(data.items()))
    assert spec.spec_hash(data) == spec.spec_hash(other)
    other["summary"] += "."
    assert spec.spec_hash(data) != spec.spec_hash(other)


def rich(data, **change):
    feature = data["features"][0] | change
    feature["fields"] = [*feature["fields"], field(filter=True, required=False),
                         field(name="dueDate", label="Hạn", type="date", choices=None),
                         field(name="hours", label="Số giờ", type="integer", required=False, choices=None),
                         field(name="note", label="Ghi thêm", type="text", required=False, choices=None, max_length=5000)]
    data["features"] = [feature]
    result = parse(data)
    assert result.data, result.messages
    return result.data["features"][0]


def test_hop_dong_co_du_quy_dinh(data):
    feature = rich(data)
    text = spec.contract(feature)
    assert text == spec.contract(copy.deepcopy(feature))
    for part in ("GET /api/tasks", "POST /api/tasks", "PUT /api/tasks/:id", "DELETE /api/tasks/:id", "nav-tasks", "tasks-add",
                 "tasks-empty", "tasks-item-<id>", "tasks-save", "tasks-delete", "tasks-delete-confirm", "tasks-title",
                 "tasks-done", "tasks-level-cao", "tasks-dueDate", "tasks-hours", "tasks-filter-done-true",
                 "tasks-filter-level-all", "YYYY-MM-DD", "DD/MM/YYYY", "1.250.000", "từ 1 đến 200 ký tự", "5000 ký tự", "Đã xong", "createdAt", "ownerId"):
        assert part in text, part


def test_tieu_chi_co_ma_rieng_va_nam_trong_hop_dong(data):
    feature = rich(data)
    criteria = spec.criteria(feature)
    ids = [c["id"] for c in criteria]
    assert ids == [f"A{i}" for i in range(1, len(ids) + 1)]
    assert {c["kind"] for c in criteria} == {"api", "ui"}
    assert criteria[-1]["text"] == feature["acceptance"][0]["text"]
    text = spec.contract(feature)
    assert all(f"| {c['id']} | {c['kind']} | {c['text']}" in text for c in criteria)


@pytest.mark.parametrize("visibility,admin,has,hasnot", [
    ("private", False, ["404", "kể cả admin"], ["403"]),
    ("private", True, ["404", "Admin"], ["403", "kể cả admin"]),
    ("shared", False, ["403", "kể cả admin"], []),
    ("shared", True, ["403", "Admin"], ["kể cả admin"]),
])
def test_quyen_xem(data, visibility, admin, has, hasnot):
    text = spec.contract(rich(data, visibility=visibility, admin_manages=admin))
    rule = text.split("## Quyền")[1].split("\n## ")[0]
    assert all(x in rule for x in has) and not any(x in rule for x in hasnot)


def test_khong_co_bo_loc_thi_khong_co_tieu_chi_ve_loc(data):
    del data["features"][0]["fields"][1]["filter"]
    feature = parse(data).data["features"][0]
    assert "lọc" not in " ".join(c["text"] for c in spec.criteria(feature)).lower()
    assert "tasks-filter" not in spec.contract(feature)


def test_ban_de_doc_cho_nguoi_dung(data):
    text = spec.describe(parse(data).data)
    for part in ("Việc của tôi", "Công việc", "Tiêu đề", "bắt buộc", "Đã xong / Chưa xong", "Chỉ người tạo xem được",
                 "Mỗi người chỉ thấy", "Giao việc cho người khác"):
        assert part in text, part


def test_danh_sach_chung_khong_doi_hoi_trong(data):
    texts = lambda visibility: " ".join(c["text"] for c in spec.criteria(rich(copy.deepcopy(data), visibility=visibility)))
    assert "thông báo trống" in texts("private") and "thông báo trống" not in texts("shared")


@pytest.mark.parametrize("name", ["users", "sessions", "validate", "console", "constructor", "eval", "index", "api", "assets"])
def test_ten_chuc_nang_trung_voi_bo_khung(data, name):
    data["features"][0]["name"] = name
    assert parse(data).errors == ["rule"]


@pytest.mark.parametrize("name", ["skip", "only", "todo", "fixme", "fail", "globalThis", "localStorage", "sessionStorage"])
def test_ten_truong_trung_voi_tu_bi_cam(data, name):
    data["features"][0]["fields"].append(field(name=name))
    assert parse(data).errors == ["rule"]


def test_ky_tu_hong_thi_bao_loi_de_thu_lai(data):
    data["app_name"] = "a\ud83d"
    assert spec.parse_spec(json.dumps(data)).errors == ["syntax"]


def test_bat_tat_khong_ghi_bat_buoc(data):
    for f in data["features"][0]["fields"]:
        f["required"] = True
    text = spec.describe(data)
    assert "Trạng thái: bật tắt, Đã xong" in text and text.count("bắt buộc") == 1


def test_quyen_tren_man_hinh_cua_muc_dung_chung(data):
    feature = data["features"][0]
    assert "Với mục của người khác" not in spec.contract(feature)
    assert "Với mục của người khác" in spec.contract(feature | {"visibility": "shared"})


def test_loc_khong_ra_ket_qua(data):
    feature = parse(data).data["features"][0]
    assert "tasks-no-match" in spec.contract(feature)
    assert any("tasks-no-match" in c["text"] for c in spec.criteria(feature))
    # Danh sách dùng chung có mục của test khác nên không thể đòi nó trống khi lọc.
    shared = feature | {"visibility": "shared"}
    assert "tasks-no-match" in spec.contract(shared) and not any("no-match" in c["text"] for c in spec.criteria(shared))
    del feature["fields"][1]["filter"]
    assert "no-match" not in spec.contract(feature)


def test_hai_bo_loc_phai_thu_cung_luc(data):
    count = lambda feature: sum("cùng lúc" in c["text"] for c in spec.criteria(feature))
    assert count(data["features"][0]) == 0 and count(rich(data)) == 2


def test_luu_loi_giu_moi_o(data):
    assert any("mọi ô, kể cả lựa chọn và nút bật tắt" in c["text"] for c in spec.criteria(data["features"][0]))


@pytest.mark.parametrize("value,expected", [("an_uong", "an-uong"), ("Ăn uống", "an-uong"), ("Đi lại", "di-lai"), ("an-uong", "an-uong")])
def test_ma_lua_chon_duoc_dua_ve_dung_dang(data, value, expected):
    data["features"][0]["fields"].append(field(name="group", type="choice", choices=[
        {"value": value, "label": "Ăn uống"}, {"value": "khac", "label": "Khác"}]))
    result = parse(data)
    assert result.data, result.messages
    assert result.data["features"][0]["fields"][-1]["choices"][0] == {"value": expected, "label": "Ăn uống"}


@pytest.mark.parametrize("values", [("an_uong", "an uong"), ("Tất cả", "all"), ("!!!", "khac"), (5, "khac")])
def test_ma_lua_chon_khong_sua_duoc_thi_van_loi(data, values):
    data["features"][0]["fields"].append(field(name="group", type="choice", choices=[{"value": v, "label": "x"} for v in values]))
    assert parse(data).data is None


def test_gioi_han_nho_nhat_cua_so(data):
    data["features"][0]["fields"].append(field(name="amount", label="Số tiền", type="integer", choices=None, min=0))
    result = parse(data)
    assert result.data, result.messages
    assert "Từ 0 trở lên" in spec.contract(result.data["features"][0]) and "từ 0 trở lên" in spec.describe(result.data)


@pytest.mark.parametrize("change", [{"type": "date", "min": 0}, {"type": "integer", "min": "0"}, {"type": "integer", "min": 0.5}, {"type": "integer", "min": 2 ** 60}])
def test_gioi_han_so_sai(data, change):
    data["features"][0]["fields"].append(field(name="amount", choices=None) | change)
    assert parse(data).data is None
