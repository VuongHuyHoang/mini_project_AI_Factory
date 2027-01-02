"""Tạo app từ bộ khung và giữ nguyên các file agent không được sửa."""
import filecmp
import hashlib
import json
import os
import re
import shutil
import stat
from pathlib import Path

TEMPLATE = Path(__file__).parent / "template"
SAMPLE = "notes"  # chức năng mẫu có sẵn trong bộ khung

# Thư mục và file do công cụ sinh ra, chỉ bỏ qua ở đúng các vị trí này.
GENERATED = {
    "api/data", "api/.test-data", "client/node_modules", "client/dist", "client/.dist-hash", "client/.expo", "client/expo-env.d.ts",
    "e2e/node_modules", "e2e/.data", "e2e/test-results",
}
# Tên đã dùng trong bộ khung (đường dẫn, màn hình, bảng dữ liệu, file test), từ bị cấm trong code và tên riêng của Windows.
RESERVED = {"auth", "app", "login", "register", "hidden", "users", "sessions", "validate", "index", "api", "assets", "tables", "parent",
            "console", "constructor", "eval", "con", "prn", "aux", "nul"}


def _is_link(path):
    return path.is_symlink() or path.is_junction()


def _scan(root, folder=None):
    """Mọi file trong root, dạng đường dẫn tương đối. Liên kết được tính là một file và không đi vào trong, trừ junction thư viện hợp lệ."""
    from factory import deps

    for path in sorted((folder or root).iterdir()):
        name = path.relative_to(root).as_posix()
        if name in ("client/node_modules", "e2e/node_modules") and deps.is_valid_shared_link(path, root):
            continue
        if _is_link(path):
            yield name
        elif name in GENERATED:
            continue
        elif path.is_dir():
            yield from _scan(root, path)
        else:
            yield name


def _copy(source, dest, name):
    (dest / name).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source / name, dest / name)


def backup(app, dest):
    """Chép app sang dest, bỏ thư viện, bản build và dữ liệu. dest phải chưa có hoặc trống."""
    app, dest = Path(app), Path(dest)
    if dest.exists() and any(dest.iterdir()):
        raise FileExistsError(f"Thư mục đã có file: {dest}")
    for name in _scan(app):
        if _is_link(app / name):
            raise ValueError(f"App chứa liên kết ra ngoài: {name}")
        _copy(app, dest, name)


def create_app(dest):
    backup(TEMPLATE, dest)


def check_feature_name(feature):
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,39}", feature) or feature in RESERVED or feature.startswith("sqlite-"):
        raise ValueError(f"Tên chức năng không hợp lệ: {feature!r}")


def check_new_feature(app, feature):
    """Từ chối tên trùng với chức năng đã có, vì khi đó file cũ sẽ không còn bị khóa."""
    taken = [name for name in _scan(Path(app)) if allowed(name, feature)]
    if taken:
        raise ValueError(f"Chức năng {feature} đã có: {taken[0]}")


def allowed(path, feature):
    """Agent làm chức năng này có được tạo hoặc sửa file đó không."""
    check_feature_name(feature)
    if path in (f"api/src/features/{feature}.ts", f"api/test/{feature}.test.ts", f"client/src/parts/{feature}.tsx"):
        return True
    prefix = f"client/app/(app)/{feature}/"
    return path.startswith(prefix) and ".." not in path.split("/") and path.endswith((".ts", ".tsx"))


def restore_locked(app, saved, feature=None):
    """Đưa các file bị khóa về như bản đã lưu, xóa file lạ. Không có feature thì mọi file đều bị khóa.

    Trả về danh sách đã phải sửa.
    """
    app, saved = Path(app), Path(saved)
    locked = {name for name in _scan(saved) if not (feature and allowed(name, feature))}
    changed = set()
    for name in list(_scan(app)):
        path = app / name
        if not _is_link(path):
            if name in locked:
                if filecmp.cmp(path, saved / name, shallow=False):
                    continue
            elif feature and allowed(name, feature):
                continue
        # Xóa trước khi chép lại, để không ghi xuyên qua liên kết tới file bên ngoài.
        if path.is_junction():
            os.rmdir(path)
        else:
            if not path.is_symlink():
                path.chmod(stat.S_IWRITE)  # Windows không cho xóa file chỉ đọc, ví dụ file trong .git
            path.unlink()
        changed.add(name)

    for folder, _, _ in os.walk(app, topdown=False):
        path = Path(folder)
        if path != app and not any(path.iterdir()):
            path.rmdir()
    for name in locked:
        if not (app / name).exists():
            _copy(saved, app, name)
            changed.add(name)
    return sorted(changed)


# ── Phần của app do factory sinh ────────────────────────────────────────

def feature_files(app, feature):
    """Các file của một chức năng đang có trong app."""
    return [name for name in _scan(Path(app)) if allowed(name, feature)]


def write_nav(app, items):
    """Sinh menu ở trang chính. Mỗi mục có name, title, description. Chức năng con hiện trong mục cha nên không có ở đây."""
    lines = [json.dumps({"href": f"/{item['name']}", "title": item["title"], "description": item["description"],
                         "testID": f"nav-{item['name']}"}, ensure_ascii=False) for item in items if not item.get("parent_feature")]
    text = ("// Các chức năng hiện ở trang chính. Factory sinh file này từ đặc tả.\n"
            "export const NAV: { href: string; title: string; description: string; testID: string }[] = [\n"
            + "".join(f"  {line},\n" for line in lines) + "];\n")
    (Path(app) / "client/src/nav.ts").write_text(text, encoding="utf-8", newline="\n")


def write_labels(app, features, sample=True):
    """Sinh tên hiển thị của trường cho thông báo lỗi."""
    labels = {"auth": {"email": "Email", "name": "Họ tên"}}
    if sample:
        labels[SAMPLE] = {"title": "Tiêu đề", "body": "Nội dung"}
    for feature in features:
        parent = feature.get("parent_feature")
        labels[feature["name"]] = ({"parentId": parent["title"]} if parent else {}) | {f["name"]: f["label"] for f in feature["fields"]}
    text = ("// Tên hiển thị của từng trường, dùng trong thông báo lỗi. Factory sinh file này từ đặc tả.\n"
            "export const LABELS: Record<string, Record<string, string>> = {\n"
            + "".join(f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)},\n" for k, v in labels.items()) + "};\n")
    (Path(app) / "api/src/labels.ts").write_text(text, encoding="utf-8", newline="\n")


STUB = "// Factory tạo tạm file này. Thay toàn bộ nội dung khi viết chức năng.\n"
PART = re.compile(r'^import part\d+ from "\./([a-z0-9-]+)";$', re.M)


def write_relations(app, features):
    """Sinh quan hệ cho API và danh sách phần giao diện gắn vào mục cha. Phần chưa viết có một file tạm để app vẫn build được."""
    app, children = Path(app), sorted((f for f in features if f.get("parent_feature")), key=lambda f: f["kind"] != "toggle")
    # Bật tắt đứng trước, để nút thích không nằm dưới một danh sách bình luận dài.
    rows = "".join(f"  {json.dumps(f['name'])}: " + json.dumps({
        "parent": f["parent"], "kind": f["kind"], "visibility": f["parent_feature"]["visibility"],
        "adminManages": f["parent_feature"]["admin_manages"]}) + ",\n" for f in children)
    _fill(app, "api/src/relations.ts", r"(> = \{\n)(?:  .*\n)*(\};)", rows)

    for file in (app / "client/src/parts").glob("*.tsx"):
        if file.stem not in [f["name"] for f in children] and file.read_text(encoding="utf-8", errors="replace").startswith(STUB):
            file.unlink()
    parts = {}
    for i, f in enumerate(children):
        parts.setdefault(f["parent"], []).append(f"part{i}")
        file = app / f"client/src/parts/{f['name']}.tsx"
        if not file.exists():
            file.write_text(STUB + "export default function Part(_: { parentId: number }) {\n  return null;\n}\n", encoding="utf-8", newline="\n")
    index = app / "client/src/parts/index.tsx"
    text = PART.sub("", index.read_text(encoding="utf-8"))
    head, body = re.sub(r"\n{3,}", "\n\n", text).split("\n\n", 1)
    imports = "".join(f'\nimport part{i} from "./{f["name"]}";' for i, f in enumerate(children))
    index.write_text(f"{head}{imports}\n\n{body}", encoding="utf-8", newline="\n")
    _fill(app, "client/src/parts/index.tsx", r"(> = \{\n)(?:  .*\n)*(\};)",
          "".join(f"  {json.dumps(parent)}: [{', '.join(names)}],\n" for parent, names in parts.items()))


def _fill(app, name, pattern, rows):
    """Thay các dòng trong bảng của file do factory sinh, giữ phần còn lại như bộ khung."""
    path = Path(app) / name
    text, count = re.subn(pattern, lambda m: m[1] + rows + m[2], path.read_text(encoding="utf-8"), count=1)
    if not count:
        raise ValueError(f"{name} khác với bộ khung")
    path.write_text(text, encoding="utf-8", newline="\n")


def is_part(app, feature):
    """Chức năng này có phải là phần gắn vào mục cha không, theo file do factory sinh."""
    path = Path(app) / "client/src/parts/index.tsx"
    return path.is_file() and feature in PART.findall(path.read_text(encoding="utf-8"))


def set_app_name(app, name):
    path = Path(app) / "client/app.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["expo"]["name"] = name
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def remove_sample(app):
    """Bỏ chức năng mẫu và hướng dẫn cho agent, để app giao cho người dùng chỉ có phần họ cần."""
    app = Path(app)
    for name in [*feature_files(app, SAMPLE), f"e2e/{SAMPLE}.spec.ts", "HUONG_DAN_AGENT.md", "HUONG_DAN_QUAN_HE.md"]:
        (app / name).unlink(missing_ok=True)
    folder = app / "client/app/(app)" / SAMPLE
    if folder.is_dir():
        shutil.rmtree(folder)


def remove_tree(folder):
    """Xóa cả thư mục, kể cả file chỉ đọc mà Windows không cho xóa. Junction chỉ gỡ liên kết, không xóa thư mục đích."""
    def retry(action, path, error):
        os.chmod(path, stat.S_IWRITE)
        action(path)

    target = Path(folder)
    if target.is_junction():
        os.rmdir(target)
        return
    if target.exists():
        shutil.rmtree(target, onexc=retry)


def keep_feature(app, dest, feature):
    """Chép các file của một chức năng từ app sang dest."""
    app, dest = Path(app), Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    for name in feature_files(app, feature):
        if not _is_link(app / name):
            _copy(app, dest, name)


def digests(app):
    """Mã hash của mọi file nguồn trong app, để biết người dùng đã sửa file nào."""
    app = Path(app)
    return {name: hashlib.sha256((app / name).read_bytes()).hexdigest() for name in _scan(app) if not _is_link(app / name)}


def copy_files(app, dest, names):
    for name in names:
        _copy(Path(app), Path(dest), name)


def remove_feature(app, feature):
    for name in feature_files(app, feature):
        (Path(app) / name).unlink()
