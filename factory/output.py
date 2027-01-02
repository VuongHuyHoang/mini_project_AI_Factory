"""Đồng bộ mã nguồn thành phẩm sạch sang kho đầu ra (Phương án 1: mặc định E:\\ai-factory-apps\\<ten-app>)."""
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import unicodedata

from factory import workspace
from factory.state import RUNS, RunError, write_json
from src import config

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DIR = Path("E:/ai-factory-apps")
MANIFEST = "output-sync.json"
SYSTEM_DIRS = ("windows", "program files", "program files (x86)", "programdata")
GITIGNORE = "node_modules/\n.expo/\n.test-data/\n.data/\ndata/\ntest-results/\n.dist-hash\n*.db\n*.db-wal\n*.db-shm\n"


def _slug(text):
    plain = unicodedata.normalize("NFD", (text or "").lower().replace("đ", "d"))
    return re.sub(r"[^a-z0-9]+", "-", "".join(c for c in plain if not unicodedata.combining(c))).strip("-") or "app"


def default_root():
    """Thư mục kho thành phẩm mặc định: đọc AI_FACTORY_OUTPUT_DIR, mặc định E:\\ai-factory-apps."""
    raw = os.environ.get("AI_FACTORY_OUTPUT_DIR") or config.get("AI_FACTORY_OUTPUT_DIR")
    if raw:
        return validate_dir(raw)
    if os.name == "nt" and Path("E:/").exists():
        return DEFAULT_DIR
    return Path.home() / "ai-factory-apps"


def validate_dir(raw, *, runs_root=None):
    """Kiểm tra đường dẫn lưu thành phẩm an toàn: không nằm trong repo dự án, không nằm trong RUNS, không phải thư mục hệ thống."""
    if not isinstance(raw, str) or not raw.strip() or "\0" in raw:
        raise RunError("Đường dẫn lưu app không hợp lệ")
    target = Path(raw.strip()).expanduser().resolve()
    if target == target.parent:
        raise RunError(f"Không lưu trực tiếp vào thư mục gốc ổ đĩa: {target}")
    if target.is_relative_to(ROOT.resolve()):
        raise RunError("Không được lưu app sinh ra bên trong thư mục dự án AI Factory")
    runs_dir = Path(runs_root or RUNS).resolve()
    if target.is_relative_to(runs_dir):
        raise RunError("Thư mục thành phẩm phải nằm ngoài thư mục build tạm ai-factory-runs")
    if os.name == "nt" and len(target.parts) >= 2 and target.parts[1].lower() in SYSTEM_DIRS:
        raise RunError(f"Không được lưu vào thư mục hệ thống: {target}")
    return target


def _app_name(run):
    try:
        marks = json.loads((run.folder / "trang-web.json").read_text(encoding="utf-8"))
        if isinstance(marks, dict) and marks.get("name"):
            return marks["name"]
    except (OSError, ValueError):
        pass
    return (run.data.get("shown_spec") or {}).get("app_name") or (run.data.get("request") or run.id)[:40]


def _read_manifest(run):
    path = run.folder / MANIFEST
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def resolve_target(run, custom=None, *, runs_root=None):
    """Xác định thư mục đích cho lần chạy. Giữ nguyên thư mục đã chọn nếu có."""
    if custom:
        return validate_dir(custom, runs_root=runs_root)
    existing = run.data.get("output_dir")
    if existing:
        return validate_dir(existing, runs_root=runs_root)
    root = default_root()
    base = _slug(_app_name(run))[:48]
    candidate = root / base
    prev = _read_manifest(run)
    if prev.get("target") and Path(prev["target"]).resolve() == candidate.resolve():
        return candidate
    if not candidate.exists():
        return candidate
    for n in range(2, 200):
        alt = root / f"{base}-{n}"
        if not alt.exists():
            return alt
    return root / f"{base}-{run.id}"


def _clean_files(app):
    """Danh sách file sạch cần xuất: mã nguồn (không node_modules/data) + bản web client/dist để mở chạy ngay."""
    app = Path(app)
    files = [name for name in workspace._scan(app) if not workspace._is_link(app / name)]
    dist = app / "client/dist"
    if dist.is_dir():
        for path in sorted(dist.rglob("*")):
            if path.is_file() and not workspace._is_link(path):
                files.append(path.relative_to(app).as_posix())
    return sorted(dict.fromkeys(files))


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _guide_text(name):
    return (
        f"# {name}\n\n"
        "App được tạo tự động bởi AI Factory (chỉ dùng mock data).\n\n"
        "## Chạy ngay (đã build sẵn giao diện web)\n\n"
        "```powershell\n"
        "node api/src/main.ts\n"
        "```\n\n"
        "Mở trình duyệt tại `http://127.0.0.1:3100`.\n\n"
        "## Build lại giao diện khi chỉnh sửa\n\n"
        "```powershell\n"
        "cd client\n"
        "npm ci --ignore-scripts\n"
        "npx expo export --platform web\n"
        "cd ..\n"
        "node api/src/main.ts\n"
        "```\n\n"
        "## Tài khoản mẫu\n\n"
        "- Nhân viên: `member@example.com` / `mat-khau-mau`\n"
        "- Quản trị: `admin@example.com` / `mat-khau-mau`\n"
    )


def _git_commit(dest, message):
    git = shutil.which("git")
    if not git:
        return False
    env = os.environ | {"GIT_AUTHOR_NAME": "AI Factory", "GIT_AUTHOR_EMAIL": "factory@local",
                        "GIT_COMMITTER_NAME": "AI Factory", "GIT_COMMITTER_EMAIL": "factory@local"}
    try:
        if not (dest / ".git").exists():
            init = subprocess.run([git, "init", "-q"], cwd=dest, env=env, capture_output=True, timeout=30)
            if init.returncode != 0:
                return False
        subprocess.run([git, "add", "-A"], cwd=dest, env=env, capture_output=True, timeout=60, check=False)
        status = subprocess.run([git, "diff", "--cached", "--quiet"], cwd=dest, env=env, capture_output=True, timeout=30)
        if status.returncode == 0:
            return False  # không có thay đổi mới
        commit = subprocess.run([git, "commit", "-q", "-m", message or "chore: sync from AI Factory"],
                                cwd=dest, env=env, capture_output=True, timeout=60)
        return commit.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def sync_app(run, *, target=None, init_git=True, message="", runs_root=None):
    """Đồng bộ bản sạch của app sang thư mục thành phẩm (mặc định E:\\ai-factory-apps\\<ten-app>)."""
    app = run.folder / "app"
    if not app.is_dir():
        raise RunError("Lần chạy này chưa có thư mục mã nguồn app để đồng bộ")
    dest = resolve_target(run, target, runs_root=runs_root)
    dest.mkdir(parents=True, exist_ok=True)

    prev = _read_manifest(run)
    prev_files = prev.get("files", {}) if prev.get("target") == str(dest) else {}

    payload = {rel: (app / rel).read_bytes() for rel in _clean_files(app)}
    payload.setdefault("CHAY_APP.md", _guide_text(_app_name(run)).encode("utf-8"))
    payload.setdefault(".gitignore", GITIGNORE.encode("utf-8"))

    backup_root = run.folder / "output-backup" / f"{datetime.now():%Y%m%d-%H%M%S}"
    backed_up = []
    new_hashes = {}

    for rel, data in payload.items():
        digest = _sha(data)
        new_hashes[rel] = digest
        out_file = dest / rel
        if out_file.is_file():
            current = out_file.read_bytes()
            current_hash = _sha(current)
            if current_hash == digest:
                continue
            # Bảo vệ file người dùng sửa tay khác với bản đồng bộ trước đó.
            if rel in prev_files and prev_files[rel] != current_hash:
                bk = backup_root / rel
                bk.parent.mkdir(parents=True, exist_ok=True)
                bk.write_bytes(current)
                backed_up.append(rel)
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_bytes(data)

    # Xóa file từng do factory đồng bộ nhưng nay không còn trong app (giữ nguyên file người dùng tự tạo thêm).
    for old_rel, old_hash in prev_files.items():
        if old_rel not in new_hashes:
            old_file = dest / old_rel
            if old_file.is_file() and _sha(old_file.read_bytes()) == old_hash:
                old_file.unlink()

    synced_at = datetime.now().isoformat(timespec="seconds")
    write_json(run.folder / MANIFEST, {"target": str(dest), "synced_at": synced_at, "files": new_hashes})
    run.data["output_dir"] = str(dest)
    run.data["synced_at"] = synced_at
    run.save()

    committed = _git_commit(dest, message or f"feat: {_app_name(run)}") if init_git else False
    return {"target": str(dest), "files": len(new_hashes), "backed_up": backed_up, "committed": committed}


def should_auto_sync(run):
    """Tự động đồng bộ khi người dùng chỉ định --out, hoặc khi chạy app thật ngoài môi trường pytest."""
    if run.data.get("output_dir"):
        return True
    if run.data.get("agent") != "real":
        return False
    return not os.environ.get("PYTEST_CURRENT_TEST") or bool(os.environ.get("AI_FACTORY_OUTPUT_DIR"))
