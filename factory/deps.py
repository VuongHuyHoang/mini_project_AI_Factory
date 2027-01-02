"""Kho node_modules dùng chung cho mọi lần chạy (Windows Junction), tránh cài lặp `npm ci` và tiết kiệm ổ đĩa."""
import hashlib
import json
import msvcrt
import os
import shutil
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

FOLDERS = ("client", "e2e")
LOCK_TIMEOUT = 600


def shared_root(runs_root=None):
    """Thư mục chứa các bản node_modules dùng chung theo mã băm lockfile."""
    if runs_root is None:
        from factory.state import RUNS
        runs_root = RUNS
    return Path(runs_root) / "_shared-deps"


def lock_hash(app):
    """Mã băm SHA-256 (16 ký tự) của cặp package-lock.json trong client và e2e. None nếu thiếu lockfile."""
    app = Path(app)
    digest = hashlib.sha256()
    for folder in FOLDERS:
        lock = app / folder / "package-lock.json"
        if not lock.is_file():
            return None
        digest.update(folder.encode("ascii") + b"\0" + lock.read_bytes() + b"\0")
    return digest.hexdigest()[:16]


def _resolved_target(path):
    """Đường dẫn thật mà junction trỏ tới, None nếu không đọc được."""
    try:
        return Path(os.path.realpath(path))
    except OSError:
        return None


def _is_under(child, parent):
    try:
        return child.resolve().is_relative_to(parent.resolve())
    except OSError:
        return False


def is_valid_shared_link(path, app=None, runs_root=None):
    """Chỉ chấp nhận junction trỏ đúng vào _shared-deps/<hash>/<folder>/node_modules hợp lệ."""
    path = Path(path)
    if not path.is_junction():
        return False
    folder = path.parent.name
    if path.name != "node_modules" or folder not in FOLDERS:
        return False
    target = _resolved_target(path)
    if target is None or not (target / ".package-lock.json").is_file():
        return False
    root = shared_root(runs_root)
    if app is not None:
        digest = lock_hash(app)
        if not digest:
            return False
        expected = (root / digest / folder / "node_modules").resolve()
        return target.resolve() == expected and (root / digest / "ready.json").is_file()
    if not _is_under(target, root):
        return False
    entry = target.parents[1]  # _shared-deps/<hash>
    return entry.parent.resolve() == root.resolve() and (entry / "ready.json").is_file()


def deps_intact(app, runs_root=None):
    """Cả client/node_modules và e2e/node_modules đều đang gắn đúng vào kho dùng chung khớp lockfile."""
    app = Path(app)
    return all(is_valid_shared_link(app / folder / "node_modules", app, runs_root) for folder in FOLDERS)


def unlink_junction(path):
    """Gỡ một junction mà tuyệt đối không xóa nội dung thư mục đích."""
    path = Path(path)
    if path.is_junction():
        os.rmdir(path)
        return True
    return False


def _make_junction(link, target):
    link, target = Path(link), Path(target).resolve()
    if link.is_junction():
        os.rmdir(link)
    elif link.exists():
        from factory import workspace
        workspace.remove_tree(link)
    link.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        comspec = os.environ.get("COMSPEC") or shutil.which("cmd.exe") or "cmd.exe"
        done = subprocess.run([comspec, "/c", "mklink", "/J", str(link), str(target)],
                              capture_output=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
        if done.returncode != 0:
            raise OSError(done.stderr.strip() or done.stdout.strip() or f"mklink thất bại ({done.returncode})")
    else:
        os.symlink(target, link, target_is_directory=True)


@contextmanager
def _store_lock(lock_file, timeout=LOCK_TIMEOUT):
    """Khóa theo từng mã băm lockfile để nhiều tiến trình không cài đè nhau."""
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + timeout
    with open(lock_file, "a+", encoding="ascii") as handle:
        while True:
            handle.seek(0)
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"Đợi kho thư viện quá {timeout} giây") from None
                time.sleep(0.2)
        try:
            yield
        finally:
            handle.seek(0)
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            except OSError:
                pass


def _ready(entry):
    return ((entry / "ready.json").is_file()
            and all((entry / folder / "node_modules/.package-lock.json").is_file() for folder in FOLDERS))


def ensure_shared(app, install_fn, runs_root=None):
    """Bảo đảm kho _shared-deps/<hash> đã cài đủ client và e2e. Trả (đường dẫn kho, Check lỗi hoặc None)."""
    app = Path(app).resolve()
    digest = lock_hash(app)
    if not digest:
        return None, None
    root = shared_root(runs_root)
    entry = root / digest
    if _ready(entry):
        return entry, None
    with _store_lock(root / f"{digest}.lock"):
        if _ready(entry):
            return entry, None
        staging = root / f"{digest}.building.{os.getpid()}"
        from factory import workspace
        workspace.remove_tree(staging)
        try:
            for folder in FOLDERS:
                dest = staging / folder
                dest.mkdir(parents=True, exist_ok=True)
                for name in ("package.json", "package-lock.json"):
                    src = app / folder / name
                    if src.is_file():
                        shutil.copyfile(src, dest / name)
            failed = install_fn(staging)
            if failed is not None:
                workspace.remove_tree(staging)
                return None, failed
            (staging / "ready.json").write_text(json.dumps({"hash": digest}, indent=2) + "\n", encoding="utf-8")
            if entry.exists():
                workspace.remove_tree(entry)
            os.replace(staging, entry)
        except Exception:
            workspace.remove_tree(staging)
            raise
    return entry, None


def link_deps(app, install_fn, runs_root=None):
    """Gắn node_modules dùng chung cho app. Trả về Check lỗi nếu bước cài gặp sự cố, hoặc None nếu xong."""
    app = Path(app).resolve()
    if deps_intact(app, runs_root):
        return None
    entry, failed = ensure_shared(app, install_fn, runs_root)
    if failed is not None:
        return failed
    if entry is None:
        return install_fn(app)
    for folder in FOLDERS:
        _make_junction(app / folder / "node_modules", entry / folder / "node_modules")
    return None
