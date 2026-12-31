"""Dữ liệu cho trang web, đọc từ thư mục của lần chạy. Chỉ đọc, không đổi gì."""
import json

from factory import audit, reviewer, ui_reviewer
from factory.palettes import DEFAULT, PALETTES
from factory.report import scrub
from factory.spec import KINDS, linked
from factory.state import RUNS, STATUS, Run, RunError, running_id, write_json
from factory.web import guide
from factory.web.plain import check_name, plain
from factory.web.progress import progress, seconds, typical

STEPS = ("tester", "test_checks", "coder", "checks", "review")
APP_STEPS = ("release", "shots", "review_ui")
BUILDING = ("approve", "resume", "fix")
MARKS = "trang-web.json"  # tên và dấu ẩn người dùng đặt trên trang, không đổi gì trong app


def marks(run):
    try:
        found = json.loads((run.folder / MARKS).read_text(encoding="utf-8"))
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def mark(run_id, name, hidden):
    """Đổi tên hiện trên trang (rỗng là lấy lại tên trong đặc tả) hoặc ẩn khỏi danh sách. Không xóa gì."""
    run = Run.load(RUNS, run_id)
    found = marks(run)
    if isinstance(name, str):
        found["name"] = scrub(" ".join(name.split()))[:60]
    if isinstance(hidden, bool):
        found["hidden"] = hidden
    write_json(run.folder / MARKS, found)
    return {"ok": True}


def titles(run):
    return {f["name"]: f["title"] for f in (run.data.get("shown_spec") or {}).get("features", [])}


def titles_of(run_id):
    try:
        return titles(Run.load(RUNS, run_id)) if run_id else {}
    except RunError:
        return {}


def _name(run):
    return marks(run).get("name") or (run.data.get("shown_spec") or {}).get("app_name") or (run.data["request"] or "Yêu cầu bị chặn")[:60]


def _state(run, job):
    """Trạng thái để hiện, thêm hai trường hợp mà state.json không biết: đang chạy và bị ngắt."""
    status = run.data["status"]
    if job and job["running"] and job["run_id"] == run.id:
        return "running"
    if status == "building":
        return "running" if running_id(RUNS) == run.id else "interrupted"
    return status


def runs(job):
    """Các lần chạy, mới nhất trước. Thư mục hỏng thì bỏ qua."""
    found = []
    for folder in sorted(RUNS.glob("2*"), reverse=True) if RUNS.is_dir() else []:
        try:
            run = Run.load(RUNS, folder.name)
        except RunError:
            continue
        found.append({"id": run.id, "name": _name(run), "mock": run.data["agent"] == "mock", "state": _state(run, job), "time": run.id[:15],
                      "hidden": marks(run).get("hidden") is True})
    return found


def _spec(spec):
    """Đặc tả ở dạng dễ hiện. Thứ tự chức năng giống thứ tự sẽ làm."""
    if not spec:
        return None
    features = []
    for f in linked(spec):
        parent = f.get("parent_feature")
        features.append({
            "name": f["name"], "title": f["title"], "description": f["description"], "kind": f.get("kind"), "parent": parent and parent["title"],
            "visibility": f["visibility"], "admin": f["admin_manages"], "acceptance": [a["text"] for a in f["acceptance"]], "ui_notes": f["ui_notes"],
            "fields": [{"label": x["label"], "type": KINDS[x["type"]], "required": x["required"] and x["type"] != "boolean", "filter": bool(x.get("filter")),
                        "choices": [c["label"] for c in x.get("choices") or []], "min": x.get("min")} for x in f["fields"]]})
    return {"name": spec["app_name"], "summary": spec["summary"], "color": spec.get("color", DEFAULT), "features": features,
            "assumptions": spec["assumptions"], "out_of_scope": spec["out_of_scope"]}


def _cell(entries, titles=None):
    """Kết quả gần nhất của một bước, kèm số lần làm và tổng thời gian."""
    if not entries:
        return {"state": "none"}
    last = entries[-1]
    good = last["decision"] == "pass" if last["checks"] else last["status"] == "ok"
    return {"state": "ok" if good else "bad", "times": len(entries), "seconds": round(sum(map(seconds, entries))),
            "note": plain(scrub(last["reason"] or ""), titles)[:300], "checks": [[check_name(c["name"]), c["passed"], c["seconds"]] for c in last["checks"] or []]}


def _line(run, log, state):
    """Bảng dây chuyền: mỗi chức năng một dòng, mỗi bước một ô."""
    named = titles(run)
    version, rows, busy = run.data["spec_version"], [], state == "running"
    fix = (run.data.get("fix") or {}).get("feature")
    # Đã sửa hoặc đang sửa thì kết quả của bản cũ không còn nói gì về bản mới, trừ bài test vẫn dùng lại.
    fixes = [(i, x) for i, x in enumerate(log) if x["step"] == "fix"]
    asked = max((i for i, x in fixes if x["decision"] == "requested"), default=0) if fix or fixes and fixes[-1][1]["decision"] == "fixed" else 0
    since, changed = log[asked:], log[asked]["feature"] if asked else None
    for f in run.data["features"]:
        mine = [x for x in log if x["feature"] == f["name"] and (f["status"] == "done" or x["spec_version"] == version)]
        cells = {step: _cell([x for x in mine if x["step"] == step and (changed != f["name"] or step in STEPS[:2] or x in since)], named) for step in STEPS}
        if busy and f["status"] == "pending" and run.data.get("prepared"):
            now = {"tests": "test_checks", "code": "checks"}.get(f.get("unchecked")) or ("coder" if f.get("tests_hash") else "tester")
            cells[now] = cells[now] | {"state": "now"}
            busy = False  # chỉ chức năng đầu tiên chưa xong là đang làm
        rows.append({"name": f["name"], "title": named.get(f["name"], f["name"]), "status": f["status"], "fixing": fix == f["name"], "cells": cells})
    recent = [x for x in since if x["spec_version"] == version]
    return {"features": rows, "app": {step: _cell([x for x in recent if x["step"] == step][-1:], named) for step in APP_STEPS}}


def _quota(log):
    """Phần trăm hạn mức còn lại lần đọc đầu và cuối."""
    seen = [x["quota"] for x in log if x["quota"]]
    if not seen:
        return []
    first = {q["id"]: q["remaining"] for q in seen[0]}
    return [{"id": q["id"], "before": first.get(q["id"]), "after": q["remaining"]} for q in seen[-1]]


def _reviews(run):
    named = titles(run)
    code = reviewer.current(run)
    ui = ui_reviewer.current(run)
    return {
        "code": [{"feature": f["name"], "title": named.get(f["name"], f["name"]),
                  "findings": None if f["name"] not in code else [
                      {k: scrub(str(x[k])) for k in ("severity", "problem", "suggestion", "file", "line")} for x in code[f["name"]]["findings"]]}
                 for f in run.data["features"]],
        "ui": None if not ui else {
            "seen": ui["prompt"] is not None, "shots": ui["shots"],
            "findings": [{**{k: scrub(f[k]) for k in ("screen", "severity", "problem", "suggestion")}, "feature": f["feature"],
                          "title": named.get(f["feature"], f["feature"])} for f in ui["findings"]]}}


def detail(run_id, job, trial):
    run = Run.load(RUNS, run_id)
    log, state = audit.read(run), _state(run, job)
    calls = run.data["calls"]
    named, line, spec = titles(run), _line(run, log, state), run.data.get("shown_spec")
    mine = job if job and job["running"] and job["run_id"] == run.id else None
    building = state == "running" and run.data["features"] and (not mine or mine["command"] in BUILDING)
    ready = run.data["status"] in ("needs_review", "accepted") and bool(run.data.get("shown_spec"))
    return {
        "id": run.id, "name": _name(run), "mock": run.data["agent"] == "mock", "state": state, "status": run.data["status"],
        "status_text": STATUS[run.data["status"]], "reason": plain(scrub(run.data["reason"]), named), "request": run.data["request"],
        "version": run.data["spec_version"], "spec": _spec(spec),
        "progress": progress(run, line, log, mine and mine["started"], typical(RUNS, run.data["agent"])) if building else None, "line": line,
        "changes": guide.changes(run.data.get("previous_spec"), spec) if state == "needs_approval" else [], "tries": guide.tries(spec) if ready else [],
        "hidden": marks(run).get("hidden") is True, "renamed": marks(run).get("name", ""),
        "calls": {"spec": calls["analyst"], "code": calls["antigravity"], "review": calls.get("review", 0) + calls.get("review_ui", 0)},
        "seconds": round(sum(map(seconds, log))), "quota": _quota(log), "reviews": _reviews(run) if ready else None,
        "fix": scrub(run.data["fix"]) if run.data.get("fix") else None, "folder": scrub(str(run.folder)), "app": (run.folder / "app").is_dir(),
        "tests_changed": run.data["status"] in ("paused", "failed") and bool(run.tests_changed()), "trial": trial if trial and trial["run_id"] == run.id else None,
        "log": [{"time": x["time"], "step": x["step"], "feature": x["feature"], "attempt": x["attempt"], "model": x["model"],
                 "result": x["decision"] or x["status"], "seconds": round(seconds(x), 1), "reason": plain(scrub(x["reason"] or ""), named)} for x in log]}


def palettes():
    return [{"name": name, "label": p["label"], "accent": p["accent"], "soft": p["accentSoft"]} for name, p in PALETTES.items()]
