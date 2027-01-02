"""Kiểm tra môi trường (doctor), quản lý dung lượng lưu trữ (clean/delete), mở thư mục và xuất app sạch."""
from concurrent.futures import ThreadPoolExecutor
import io
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
import zipfile
from pathlib import Path

from factory import process, workspace
from factory.agents.antigravity import check_settings, find_agy
from factory.agents.claude_code import find_claude, is_signed_in as claude_signed_in
from factory.report import scrub
from factory.state import Run, RunError, running_ids
from src import config

RUN_ID = r"\d{8}-\d{6}(?:-\d+)?"
# Các thư mục tự tạo lại khi factory làm việc tiếp. Dọn không làm mất code app, dữ liệu hay nhật ký.
# Không có client/dist: app mở từ thư mục đó, và lệnh start không build lại.
CACHE_DIRS = (
    "app/client/node_modules",
    "app/e2e/node_modules",
    "app/client/.expo",
    "app/e2e/test-results",
    "app/api/.test-data",
)

_SIZE_CACHE = {}  # (folder_str, stamp) -> (source_bytes, cache_bytes)


def _quick_cmd(args, timeout=8):
    try:
        done = process.run(args, timeout)
        return done.stdout.strip() if done.code == 0 else None
    except OSError:
        return None


def _dir_bytes(path):
    """Tính dung lượng một thư mục bằng os.scandir (không đi vào symlink/junction)."""
    target = Path(path)
    if target.is_symlink() or target.is_junction():
        return 0
    total = 0
    stack = [str(target)]
    while stack:
        cur = stack.pop()
        try:
            with os.scandir(cur) as it:
                for entry in it:
                    try:
                        if entry.is_symlink() or Path(entry.path).is_junction():
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(entry.path)
                        else:
                            total += entry.stat(follow_symlinks=False).st_size
                    except OSError:
                        pass
        except OSError:
            pass
    return total


def _stamp_for(folder):
    parts = []
    for rel in ("", "state.json", "app", "app/client/node_modules", "app/e2e/node_modules", "app/client/dist"):
        p = folder / rel if rel else folder
        try:
            st = p.stat()
            parts.append((rel, st.st_mtime_ns, st.st_size))
        except OSError:
            parts.append((rel, 0, 0))
    return tuple(parts)


def _split_bytes(folder):
    """Đo một lượt duy nhất (source_bytes, cache_bytes) cho thư mục lần chạy, có cache theo mtime."""
    folder = Path(folder)
    stamp = _stamp_for(folder)
    key = str(folder)
    hit = _SIZE_CACHE.get(key)
    if hit and hit[0] == stamp:
        return hit[1]

    cache_roots = {os.path.normcase(os.path.normpath(str(folder / rel))) for rel in CACHE_DIRS}
    source = cache = 0
    stack = [(str(folder), False)]
    while stack:
        cur, in_cache = stack.pop()
        try:
            with os.scandir(cur) as it:
                for entry in it:
                    try:
                        if entry.is_symlink() or Path(entry.path).is_junction():
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            child_cache = in_cache or os.path.normcase(os.path.normpath(entry.path)) in cache_roots
                            stack.append((entry.path, child_cache))
                        else:
                            sz = entry.stat(follow_symlinks=False).st_size
                            if in_cache:
                                cache += sz
                            else:
                                source += sz
                    except OSError:
                        pass
        except OSError:
            pass
    if len(_SIZE_CACHE) > 256:
        _SIZE_CACHE.clear()
    _SIZE_CACHE[key] = (stamp, (source, cache))
    return source, cache


def doctor(check_agy_login=True):
    """Kiểm tra các phần mềm, quyền và khóa API cần cho factory. Tuyệt đối không trả giá trị API key."""
    node_exe, npm_exe, agy, claude_exe = shutil.which("node"), shutil.which("npm"), find_agy(), find_claude()
    with ThreadPoolExecutor(max_workers=5) as pool:
        f_node = pool.submit(_quick_cmd, [node_exe, "--version"]) if node_exe else None
        f_npm = pool.submit(_quick_cmd, [npm_exe, "--version"]) if npm_exe else None
        f_agy_ver = pool.submit(_quick_cmd, [agy, "--version"], 10) if agy else None
        f_agy_login = pool.submit(_quick_cmd, [agy, "login", "--status"], 10) if (agy and check_agy_login) else None
        f_claude_login = pool.submit(claude_signed_in, [claude_exe]) if (claude_exe and check_agy_login) else None
        node_ver = (f_node.result() or "").splitlines()[0] if f_node and f_node.result() else None
        npm_ver = (f_npm.result() or "").splitlines()[0] if f_npm and f_npm.result() else None
        agy_ver = (f_agy_ver.result() or "").splitlines()[0] if f_agy_ver and f_agy_ver.result() else None
        agy_signed = (f_agy_login.result() is not None) if f_agy_login else True
        claude_ok = bool(f_claude_login.result()) if f_claude_login else bool(claude_exe)

    items = []

    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    py_ok = sys.version_info >= (3, 10)
    items.append({
        "id": "python", "name": "Python", "status": "ok" if py_ok else "error",
        "detail": f"Python {py_ver}", "hint": "" if py_ok else "Cần Python 3.10 trở lên.",
    })

    major = int(m[1]) if node_ver and (m := re.match(r"v(\d+)", node_ver)) else 0
    items.append({
        "id": "node", "name": "Node.js", "status": "ok" if major >= 22 else ("warn" if major else "error"),
        "detail": node_ver or "Chưa tìm thấy lệnh node",
        "hint": "" if major >= 22 else "Cài Node.js 24 LTS để chạy TypeScript trực tiếp và node:sqlite.",
    })

    items.append({
        "id": "npm", "name": "npm", "status": "ok" if npm_ver else "error",
        "detail": f"v{npm_ver}" if npm_ver else "Chưa tìm thấy lệnh npm",
        "hint": "" if npm_ver else "npm đi kèm bộ cài Node.js.",
    })

    edge_paths = [
        Path(os.environ.get("PROGRAMFILES(X86)", "")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("PROGRAMFILES", "")) / "Microsoft/Edge/Application/msedge.exe",
    ]
    pw_cache = Path(os.environ.get("LOCALAPPDATA", "")) / "ms-playwright"
    has_edge = bool(shutil.which("msedge")) or any(p.is_file() for p in edge_paths)
    pw_ready = has_edge or (pw_cache.is_dir() and any(pw_cache.iterdir()))
    items.append({
        "id": "playwright", "name": "Trình duyệt kiểm thử (Edge / Playwright)",
        "status": "ok" if pw_ready else "warn",
        "detail": "Đã có Microsoft Edge cho Playwright E2E" if has_edge else ("Đã có bộ trình duyệt trong ms-playwright" if pw_ready else "Chưa thấy Microsoft Edge hay ms-playwright"),
        "hint": "" if pw_ready else "Cài Microsoft Edge hoặc chạy `npx playwright install chromium`.",
    })

    if not agy:
        items.append({
            "id": "agy", "name": "Antigravity CLI (agy.exe)", "status": "warn",
            "detail": "Chưa cài đặt (vẫn chạy được chế độ thử bằng mock)",
            "hint": "Cài Antigravity CLI rồi đăng nhập nếu muốn tạo app bằng model thật.",
        })
    else:
        items.append({
            "id": "agy", "name": "Antigravity CLI (agy.exe)", "status": "ok" if agy_signed else "warn",
            "detail": f"Phiên bản {agy_ver or 'không rõ'}, {'đã đăng nhập' if agy_signed else 'chưa đăng nhập'}",
            "hint": "" if agy_signed else "Chạy `agy login` trong cửa sổ dòng lệnh để đăng nhập.",
        })

    items.append({
        "id": "claude_cli", "name": "Claude Code CLI (tùy chọn, gói Claude Pro)",
        "status": "ok" if (claude_exe and claude_ok) else "warn",
        "detail": ("Đã cài và đăng nhập gói Claude Pro" if (claude_exe and claude_ok)
                   else ("Đã cài nhưng chưa đăng nhập" if claude_exe else "Chưa cài (factory đang dùng 2 bể của Antigravity Pro)")),
        "hint": "" if (claude_exe and claude_ok) else "Cài Claude Code và chạy `claude login` bất cứ lúc nào để thêm bể hạn mức thứ 3.",
    })

    problems = check_settings()
    items.append({
        "id": "agy_settings", "name": "Cài đặt chống phát sinh phí",
        "status": "ok" if not problems else "error",
        "detail": "An toàn (AI credits đang tắt)" if not problems else "; ".join(problems),
        "hint": "" if not problems else "Kiểm tra ~/.gemini/antigravity-cli/settings.json và tắt useG1Credits / modelProvider / gcp.",
    })

    has_gemini = bool(config.get("GEMINI_API_KEY"))
    has_groq = bool(config.get("GROQ_API_KEY"))
    items.append({
        "id": "gemini", "name": "GEMINI_API_KEY", "status": "ok" if has_gemini else "warn",
        "detail": "Đã cấu hình" if has_gemini else "Chưa đặt (chỉ chạy được chế độ mock hoặc Groq)",
        "hint": "" if has_gemini else "Điền GEMINI_API_KEY vào file .env ở thư mục gốc dự án.",
    })
    items.append({
        "id": "groq", "name": "GROQ_API_KEY (dự phòng)", "status": "ok" if has_groq else "warn",
        "detail": "Đã cấu hình" if has_groq else "Chưa đặt (không bắt buộc nếu đã có Gemini)",
        "hint": "" if has_groq else "Điền GROQ_API_KEY vào .env để dự phòng khi Gemini gặp lỗi.",
    })

    summary = {k: sum(1 for x in items if x["status"] == k) for k in ("ok", "warn", "error")}
    return {"items": items, "summary": summary}


def _name_of(run):
    try:
        marks = json.loads((run.folder / "trang-web.json").read_text(encoding="utf-8"))
        if isinstance(marks, dict) and marks.get("name"):
            return marks["name"]
    except (OSError, ValueError):
        pass
    return (run.data.get("shown_spec") or {}).get("app_name") or (run.data.get("request") or "Yêu cầu bị chặn")[:60]


def _busy_ids(runs_root, active_run_id=None):
    """Các lần chạy đang có chương trình làm (gồm cả đơn luồng lẫn đa job)."""
    active = set(running_ids(Path(runs_root)))
    if isinstance(active_run_id, (set, list, tuple)):
        active.update(active_run_id)
    elif active_run_id:
        active.add(active_run_id)
    return active - {None}


def storage_summary(runs_root, active_run_id=None):
    """Thống kê dung lượng các lần chạy trong ai-factory-runs, tách phần mã nguồn và bộ nhớ đệm tái tạo được."""
    runs_root = Path(runs_root)
    busy = _busy_ids(runs_root, active_run_id)
    found = []
    if runs_root.is_dir():
        for folder in sorted(runs_root.glob("2*"), reverse=True):
            if not re.fullmatch(RUN_ID, folder.name) or not folder.is_dir():
                continue
            try:
                found.append(Run.load(runs_root, folder.name))
            except RunError:
                continue

    def measure(run):
        source, cache = _split_bytes(run.folder)
        is_busy = run.id in busy
        status = "running" if is_busy else "interrupted" if run.data["status"] == "building" else run.data["status"]
        mock = run.data["agent"] == "mock"
        return {
            "id": run.id,
            "name": scrub(_name_of(run)),
            "mock": mock,
            "status": status,
            "total_bytes": source + cache,
            "cache_bytes": cache,
            "source_bytes": source,
            "cleanable": cache > 0 and not is_busy,
            "deletable": (mock or run.data["status"] == "stopped") and not is_busy,
        }

    if len(found) > 1:
        with ThreadPoolExecutor(max_workers=min(6, len(found))) as pool:
            rows = list(pool.map(measure, found))
    else:
        rows = [measure(r) for r in found]

    shared_bytes = _dir_bytes(runs_root / "_shared-deps") if (runs_root / "_shared-deps").is_dir() else 0
    return {
        "folder": scrub(str(runs_root)),
        "run_count": len(rows),
        "total_bytes": sum(r["total_bytes"] for r in rows),
        "cache_bytes": sum(r["cache_bytes"] for r in rows),
        "shared_deps_bytes": shared_bytes,
        "runs": rows,
    }


def _validate_ids(runs_root, run_ids, active_run_id=None):
    if not isinstance(run_ids, list) or not run_ids:
        raise RunError("Hãy chọn ít nhất một mục")
    busy = _busy_ids(runs_root, active_run_id)
    runs = []
    for run_id in dict.fromkeys(run_ids):
        if not isinstance(run_id, str) or not re.fullmatch(RUN_ID, run_id):
            raise RunError("Mã lần chạy không hợp lệ")
        run = Run.load(runs_root, run_id)
        if run.id in busy:
            raise RunError(f"App {run.id} đang chạy nên không thao tác được")
        runs.append(run)
    return runs


def clean_cache(runs_root, run_ids, active_run_id=None):
    """Xóa thư mục tái tạo được (node_modules, .expo...) của các lần chạy được chọn. Giữ mã nguồn, dữ liệu và bản web để app vẫn mở được."""
    runs = _validate_ids(runs_root, run_ids, active_run_id)
    cleaned, freed = [], 0
    for run in runs:
        run_freed = 0
        removed_any = False
        for rel in CACHE_DIRS:
            target = run.folder / rel
            if target.is_junction():
                os.rmdir(target)
                removed_any = True
            elif target.exists():
                run_freed += _dir_bytes(target)
                workspace.remove_tree(target)
                removed_any = True
        _SIZE_CACHE.pop(str(run.folder), None)
        if run_freed or removed_any:
            cleaned.append(run.id)
            freed += run_freed
    return {"cleaned": cleaned, "freed_bytes": freed}


def delete_runs(runs_root, run_ids, active_run_id=None):
    """Xóa vĩnh viễn các bản chạy thử (mock) hoặc yêu cầu đã dừng (stopped). Tuyệt đối không xóa app thật đang dùng."""
    runs = _validate_ids(runs_root, run_ids, active_run_id)
    for run in runs:
        if run.data["agent"] != "mock" and run.data["status"] != "stopped":
            raise RunError(f"Chỉ xóa vĩnh viễn được bản chạy thử hoặc yêu cầu đã dừng ({run.id} là app thật)")
    deleted, freed = [], 0
    for run in runs:
        source, cache = _split_bytes(run.folder)
        freed += source + cache
        workspace.remove_tree(run.folder)
        _SIZE_CACHE.pop(str(run.folder), None)
        deleted.append(run.id)
    return {"deleted": deleted, "freed_bytes": freed}


def _slug(text):
    plain = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return re.sub(r"[^a-z0-9]+", "-", "".join(c for c in plain if not unicodedata.combining(c))).strip("-") or "app"


def export_app_zip(run):
    """Đóng gói mã nguồn sạch của app (không kèm node_modules, dist, database test) thành file .zip trong bộ nhớ."""
    app = run.folder / "app"
    if not app.is_dir():
        raise RunError("Lần chạy này chưa có thư mục mã nguồn app để xuất")
    name = _slug(_name_of(run))[:40]
    root = f"{name}-{run.id}"
    guide = (
        f"# {_name_of(run)}\n\n"
        "App được tạo bởi AI Factory (chỉ dùng mock data).\n\n"
        "## Yêu cầu môi trường\n\n"
        "- Node.js 24 trở lên\n\n"
        "## Cách cài đặt và chạy\n\n"
        "```powershell\n"
        "cd client\n"
        "npm ci --ignore-scripts\n"
        "npx expo export --platform web\n"
        "cd ..\n"
        "node api/src/main.ts\n"
        "```\n\n"
        "Sau đó mở trình duyệt tại `http://127.0.0.1:3100`.\n\n"
        "## Tài khoản mẫu\n\n"
        "- Nhân viên: `member@example.com` / `mat-khau-mau`\n"
        "- Quản trị: `admin@example.com` / `mat-khau-mau`\n"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in workspace._scan(app):
            path = app / rel
            if workspace._is_link(path):
                continue
            zf.write(path, f"{root}/{rel}")
        zf.writestr(f"{root}/CHAY_APP.md", guide.encode("utf-8"))
    return f"{root}.zip", buf.getvalue()


def open_folder(run):
    """Ưu tiên mở thư mục thành phẩm (nếu đã đồng bộ sang kho đầu ra), sau đó mới tới thư mục app tạm."""
    out_dir = Path(run.data["output_dir"]) if run.data.get("output_dir") else None
    if out_dir and out_dir.is_dir():
        target = out_dir
    else:
        target = (run.folder / "app") if (run.folder / "app").is_dir() else run.folder
    if not target.is_dir():
        raise RunError("Không tìm thấy thư mục của lần chạy")
    if hasattr(os, "startfile"):
        os.startfile(str(target.resolve()))
    else:
        raise RunError("Hệ điều hành này chưa hỗ trợ mở thư mục trực tiếp")
    return {"ok": True, "path": scrub(str(target))}
