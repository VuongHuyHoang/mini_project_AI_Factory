import json
import subprocess
import time

import pytest

from factory import checks, deps, state, system, workspace
from factory.agents import antigravity


def _make_fake_app(root):
    for folder in ("client", "e2e"):
        (root / folder).mkdir(parents=True, exist_ok=True)
        (root / folder / "package.json").write_text('{"name":"' + folder + '"}', encoding="utf-8")
        (root / folder / "package-lock.json").write_text('{"lockfileVersion":3,"name":"' + folder + '"}', encoding="utf-8")
    (root / "api/src").mkdir(parents=True, exist_ok=True)
    (root / "api/src/app.ts").write_text("export const ok = 1;\n", encoding="utf-8")
    return root


def _fake_install(calls):
    def run(target):
        calls.append(target)
        for folder in ("client", "e2e"):
            nm = target / folder / "node_modules"
            nm.mkdir(parents=True, exist_ok=True)
            (nm / ".package-lock.json").write_text("{}", encoding="utf-8")
            (nm / "marker.txt").write_text(folder, encoding="utf-8")
        return None
    return run


def test_shared_deps_cai_mot_lan_tai_su_dung_bang_junction(tmp_path, monkeypatch):
    runs = tmp_path / "runs"
    monkeypatch.setattr(state, "RUNS", runs)
    app1 = _make_fake_app(runs / "app1")
    app2 = _make_fake_app(runs / "app2")
    calls = []

    assert deps.link_deps(app1, _fake_install(calls), runs_root=runs) is None
    assert len(calls) == 1
    assert deps.deps_intact(app1, runs_root=runs)
    assert (app1 / "client/node_modules/marker.txt").read_text(encoding="utf-8") == "client"

    # App thứ hai cùng lockfile không cần chạy npm ci lại
    assert deps.link_deps(app2, _fake_install(calls), runs_root=runs) is None
    assert len(calls) == 1
    assert deps.deps_intact(app2, runs_root=runs)

    # restore_locked giữ nguyên junction hợp lệ tới _shared-deps
    saved = tmp_path / "saved"
    workspace.backup(app1, saved)
    assert workspace.restore_locked(app1, saved, "tasks") == []
    assert deps.deps_intact(app1, runs_root=runs)

    # Junction giả trỏ ra ngoài _shared-deps vẫn bị phát hiện và gỡ bỏ
    rogue = tmp_path / "rogue"
    rogue.mkdir()
    (rogue / ".package-lock.json").write_text("{}", encoding="utf-8")
    deps.unlink_junction(app1 / "client/node_modules")
    subprocess.run(["cmd", "/c", "mklink", "/J", str(app1 / "client/node_modules"), str(rogue)], check=True, capture_output=True)
    assert not deps.is_valid_shared_link(app1 / "client/node_modules", app1, runs_root=runs)
    assert "client/node_modules" in workspace.restore_locked(app1, saved, "tasks")
    assert not (app1 / "client/node_modules").exists()
    assert (rogue / ".package-lock.json").is_file()


def test_clean_cache_khong_xoa_kho_shared_deps(tmp_path, monkeypatch):
    runs = tmp_path / "runs"
    monkeypatch.setattr(state, "RUNS", runs)
    run = state.Run.create(runs, "real", "App thử")
    app = _make_fake_app(run.folder / "app")
    calls = []
    assert deps.link_deps(app, _fake_install(calls), runs_root=runs) is None
    shared_marker = deps.shared_root(runs) / deps.lock_hash(app) / "client/node_modules/marker.txt"
    assert shared_marker.is_file()

    # storage_summary không cộng trùng dung lượng junction vào cache từng run và có shared_deps_bytes
    summary = system.storage_summary(runs)
    assert summary["shared_deps_bytes"] > 0

    cleaned = system.clean_cache(runs, [run.id])
    assert cleaned["cleaned"] == [run.id]
    assert not (app / "client/node_modules").exists()
    assert shared_marker.is_file()  # kho dùng chung còn nguyên vẹn


def test_session_settings_cam_ghi_vao_shared_deps(tmp_path, monkeypatch):
    runs = tmp_path / "runs"
    monkeypatch.setattr(state, "RUNS", runs)
    deny = antigravity.session_settings()["permissions"]["deny"]
    shared = deps.shared_root(runs)
    assert f"write_file({shared.as_posix()})" in deny
    assert f"read_file({shared.as_posix()})" not in deny


def test_checks_song_song_va_tai_su_dung_dist(tmp_path, monkeypatch):
    app = _make_fake_app(tmp_path / "app")
    (app / "client/src").mkdir(parents=True)
    (app / "client/src/a.ts").write_text("export const a = 1;\n", encoding="utf-8")
    (app / "client/dist").mkdir(parents=True)
    (app / "client/dist/index.html").write_text("<html/>", encoding="utf-8")

    assert not checks.dist_ready(app)
    checks.save_dist_hash(app)
    assert checks.dist_ready(app)

    # Sửa mã nguồn client -> hash đổi -> dist không còn khớp
    (app / "client/src/a.ts").write_text("export const a = 2;\n", encoding="utf-8")
    assert not checks.dist_ready(app)

    # Nhóm bước PARALLEL_STEPS chạy song song thay vì nối tiếp
    monkeypatch.setattr(checks, "steps", lambda a: [
        checks.Step("types_api", [], ".", 10),
        checks.Step("types_client", [], ".", 10),
        checks.Step("api_tests", [], ".", 10),
        checks.Step("build_web", [], ".", 10),
    ])

    def slow_step(a, step):
        time.sleep(0.15)
        return checks.Check(step.name, True, 0.15, "ok")

    monkeypatch.setattr(checks, "_run_step", slow_step)
    t0 = time.perf_counter()
    results = checks.run_checks(app)
    elapsed = time.perf_counter() - t0
    assert [c.name for c in results] == ["types_api", "types_client", "api_tests", "build_web"]
    assert elapsed < 0.45  # chạy song song nên nhỏ hơn nhiều so với 4 x 0.15s = 0.60s
