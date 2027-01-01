"""Chụp các màn hình của app đã đạt, bằng dữ liệu mẫu trong database test. Không gọi model."""
import json
import shutil
from dataclasses import replace
from pathlib import Path

from factory import workspace
from factory.checks import _run_step, steps
from factory.spec import DEFAULT_LENGTH, linked

SPEC = Path(__file__).with_name("shots.spec.ts")
TARGET = "e2e/factory-chup.spec.ts"
# Độ dài khác nhau, để thấy chữ dài có vỡ bố cục không.
TEXTS = ("Bổ sung cây xanh ở khu làm việc tầng 3",
         "Mẫu ngắn",
         "Một nội dung dài hơn để xem chữ xuống dòng ra sao: phòng họp thường kín lịch vào sáng thứ Hai, nên cân nhắc thêm khung giờ")
LONG = ("Khu làm việc tầng 3 khá bí và thiếu ánh sáng tự nhiên. Nếu đặt thêm vài chậu cây gần cửa sổ thì không gian sẽ dễ chịu hơn.\n"
        "Chi phí không lớn, và mọi người có thể thay nhau tưới.")


def _value(field, i):
    kind = field["type"]
    if kind == "text":
        limit = field.get("max_length", DEFAULT_LENGTH)
        return (LONG if limit > 200 and i == 2 else TEXTS[i % 3])[:limit].strip()
    if kind == "integer":
        return max((45000, 1250000, 320)[i % 3], field.get("min", 0))
    if kind == "date":
        return ("2026-03-05", "2026-11-20", "2027-01-15")[i % 3]
    if kind == "boolean":
        return i % 2 == 0
    return field["choices"][i % len(field["choices"])]["value"]


def make_plan(spec, out):
    """Dữ liệu sẽ tạo và các màn hình sẽ chụp. Chức năng con hiện trong màn hình của chức năng cha."""
    features = linked(spec)
    private = {f["name"] for f in features if f["visibility"] == "private"}
    # Mục cha riêng tư thì chỉ chủ của nó thêm được mục con.
    seeds = [{"feature": f["name"], "parent": f.get("parent"), "kind": f.get("kind"), "mixed": bool(f.get("parent")) and f["parent"] not in private,
              "items": [{x["name"]: _value(x, i) for x in f["fields"]} for i in range(3)]} for f in features]
    screens = [{"id": "dang-nhap", "title": "Đăng nhập", "as": None, "path": "/login", "wait": "login-submit", "features": []},
               {"id": "trang-chinh", "title": "Trang chính", "as": "owner", "path": "/", "wait": "home", "features": []}]
    for f in features:
        name, title = f["name"], f["title"]
        if f.get("parent"):
            continue
        parts = [name, *(x["name"] for x in features if x.get("parent") == name)]
        screens += [
            {"id": f"{name}-danh-sach", "title": f"{title}: danh sách", "as": "owner", "path": f"/{name}", "wait": f"{name}-add", "features": [name]},
            {"id": f"{name}-them", "title": f"{title}: thêm mới", "as": "owner", "path": f"/{name}/new", "wait": f"{name}-save", "features": [name]},
            {"id": f"{name}-mo", "title": f"{title}: mở mục của mình", "as": "owner", "path": f"/{name}/:{name}", "wait": f"{name}-save", "features": parts}]
        if f["visibility"] == "shared":
            screens.append({"id": f"{name}-xem", "title": f"{title}: xem mục của người khác", "as": "other", "path": f"/{name}/:{name}",
                            "wait": f"{name}-view-{f['fields'][0]['name']}", "features": parts})
    return {"out": str(out), "seeds": seeds, "screens": screens}


def clean(app):
    """Bỏ file chụp tạm. Bị dừng giữa chừng thì nó còn nằm trong app."""
    (Path(app) / TARGET).unlink(missing_ok=True)


def take(app, spec, out):
    """Chụp lại từ đầu vào out. Trả về (danh sách ảnh, lý do lỗi). Ảnh nào lỗi thì có trường error."""
    app, out = Path(app).resolve(), Path(out).resolve()
    if not (app / "e2e/node_modules/.package-lock.json").is_file():  # đã bị dọn ở trang Hệ thống
        check = _run_step(app, next(step for step in steps(app) if step.name == "install_e2e"))
        if not check.passed:
            return [], check.log[-1500:]
    workspace.remove_tree(out)
    out.mkdir(parents=True)
    plan = make_plan(spec, out)
    (out / "plan.json").write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    try:
        shutil.copyfile(SPEC, app / TARGET)
        step = steps(app)[-1]
        check = _run_step(app, replace(step, name="shots", args=[*step.args, Path(TARGET).name], env=step.env | {"SHOTS_PLAN": str(out / "plan.json")}))
    except OSError as error:
        return [], str(error)
    finally:
        clean(app)
        shutil.rmtree(app / "e2e/test-results", ignore_errors=True)
    try:
        found = json.loads((out / "shots.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return [], check.log[-1500:]
    known = {screen["id"]: screen for screen in plan["screens"]}
    return [shot | {"title": known[shot["screen"]]["title"], "features": known[shot["screen"]]["features"]} for shot in found], ""
