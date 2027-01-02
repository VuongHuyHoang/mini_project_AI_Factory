"""Dữ liệu cho trang web, đọc từ thư mục của lần chạy. Chỉ đọc (trừ đổi tên/ẩn), có cache nhẹ theo mtime."""
import json
import time
from datetime import datetime
from statistics import median

from factory import audit, reviewer, stats, ui_reviewer, waiting
from factory.palettes import DEFAULT, DEFAULT_STYLE, PALETTES, STYLES
from factory.report import scrub
from factory.spec import KINDS, linked
from factory.state import RUNS, STATUS, Run, RunError, running_ids, write_json
from factory.web import crew, guide
from factory.web.plain import check_name, plain
from factory.web.progress import progress, seconds, typical

STEPS = ("tester", "test_checks", "coder", "checks", "review")
APP_STEPS = ("release", "shots", "review_ui")
BUILDING = ("approve", "resume", "fix")
MARKS = "trang-web.json"  # tên và dấu ẩn người dùng đặt trên trang, không đổi gì trong app

_CACHE = {}  # path -> (mtime_ns, size, parsed)
_CACHE_LIMIT = 512


def _cached(path, loader, default):
    try:
        st = path.stat()
    except OSError:
        _CACHE.pop(str(path), None)
        return default
    key = str(path)
    stamp = (st.st_ino, st.st_mtime_ns, st.st_size)
    hit = _CACHE.get(key)
    if hit and hit[0] == stamp:
        return hit[1]
    try:
        value = loader(path)
    except (OSError, ValueError):
        return default
    if len(_CACHE) >= _CACHE_LIMIT:
        _CACHE.clear()
    _CACHE[key] = (stamp, value)
    return value


def _read_audit(run):
    return _cached(
        run.folder / "audit.jsonl",
        lambda p: [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()],
        [],
    )


def marks(run):
    found = _cached(run.folder / MARKS, lambda p: json.loads(p.read_text(encoding="utf-8")), {})
    return found if isinstance(found, dict) else {}


def mark(run_id, name, hidden):
    """Đổi tên hiện trên trang (rỗng là lấy lại tên trong đặc tả) hoặc ẩn khỏi danh sách. Không xóa gì."""
    run = Run.load(RUNS, run_id)
    found = dict(marks(run))
    if isinstance(name, str):
        found["name"] = scrub(" ".join(name.split()))[:60]
    if isinstance(hidden, bool):
        found["hidden"] = hidden
    write_json(run.folder / MARKS, found)
    _CACHE.pop(str(run.folder / MARKS), None)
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


def _load_cached(run_id):
    """Đọc Run có cache theo (st_ino, st_mtime_ns, st_size) của state.json để SSE không đọc lại đĩa liên tục."""
    folder = RUNS / run_id
    state_file = folder / "state.json"
    data = _cached(state_file, lambda p: json.loads(p.read_text(encoding="utf-8")), None)
    if isinstance(data, dict) and data.get("run_id") == run_id and data.keys() >= Run.load.__globals__["KEYS"]:
        return Run(folder, data)
    return Run.load(RUNS, run_id)


def _match_job(run_id, job):
    """Tìm thông tin job khớp với run_id từ 1 job đơn lẻ hoặc danh sách nhiều job đang chạy."""
    if not job:
        return None
    if isinstance(job, dict):
        return job if job.get("running") and job.get("run_id") == run_id else None
    for item in job:
        if isinstance(item, dict) and item.get("running") and item.get("run_id") == run_id:
            return item
    return None


def _state(run, job):
    """Trạng thái để hiện, thêm hai trường hợp mà state.json không biết: đang chạy và bị ngắt."""
    status = run.data["status"]
    if _match_job(run.id, job):
        return "running"
    active = running_ids(RUNS)
    if status == "building":
        return "running" if run.id in active else "interrupted"
    if run.data.get("waiting_until") and run.id in active:  # đang đợi hạn mức ở cửa sổ khác
        return "running"
    return status


def _progress(run, log, line, state, job):
    mine = _match_job(run.id, job)
    if state != "running" or not run.data["features"] or mine and mine["command"] not in BUILDING:
        return None
    if run.data.get("waiting_until"):
        return {"waiting": waiting.clock(datetime.fromisoformat(run.data["waiting_until"]).timestamp(), time.time())}
    return progress(run, line, log, mine and mine["started"], typical(RUNS, run.data["agent"]))


def _iter_runs():
    for folder in sorted(RUNS.glob("2*"), reverse=True) if RUNS.is_dir() else []:
        try:
            yield _load_cached(folder.name)
        except RunError:
            continue


def last_quota():
    """Hạn mức đọc được gần nhất trong nhật ký các app thật, để hiện ngay mà không phải hỏi lại."""
    for run in _iter_runs():
        if run.data["agent"] != "real":
            continue
        seen = [x for x in _read_audit(run) if x["quota"]]
        if seen:
            return {"time": seen[-1]["time"], "left": {q["id"]: q["remaining"] for q in seen[-1]["quota"]}}
    return None


def runs(job):
    """Các lần chạy, mới nhất trước. Thư mục hỏng thì bỏ qua."""
    found = []
    for run in _iter_runs():
        state, going, actor, last = _state(run, job), None, None, None
        mine = _match_job(run.id, job)
        spec, named = run.data.get("shown_spec"), titles(run)
        ready = state in ("needs_review", "accepted") and bool(spec)
        if state == "running":
            log = _read_audit(run)
            line = _line(run, log, state)
            going = _progress(run, log, line, state, job)
            actor = crew.actor(run, log, line, mine, going, named)
            last = crew.last(log, named)
        found.append({
            "id": run.id, "name": _name(run), "mock": run.data["agent"] == "mock", "state": state,
            "time": run.id[:15], "hidden": marks(run).get("hidden") is True, "progress": going,
            "column": crew.column(run, state, mine), "actor": actor, "last": last,
            "done": sum(f["status"] == "done" for f in run.data["features"]), "total": len(run.data["features"] or (spec or {}).get("features", [])),
            "version": run.data["spec_version"], "mode": run.data.get("mode", "standard"), "tries": sum(len(g["items"]) for g in guide.tries(spec)) if ready else 0,
            "reason": plain(scrub(run.data["reason"]), named)[:200],
        })
    return found


def _spec(spec):
    """Đặc tả ở dạng dễ hiện. Thứ tự chức năng giống thứ tự sẽ làm."""
    if not spec:
        return None
    features = []
    for f in linked(spec):
        parent = f.get("parent_feature")
        features.append({
            "name": f["name"], "title": f["title"], "description": f["description"], "kind": f.get("kind"),
            "parent": parent and parent["title"], "visibility": f["visibility"], "admin": f["admin_manages"],
            "acceptance": [a["text"] for a in f["acceptance"]], "ui_notes": f["ui_notes"],
            "fields": [{
                "name": x["name"], "label": x["label"], "type": KINDS[x["type"]],
                "required": x["required"] and x["type"] != "boolean", "filter": bool(x.get("filter")),
                "choices": [c["label"] for c in x.get("choices") or []], "min": x.get("min"),
            } for x in f["fields"]],
        })
    return {
        "name": spec["app_name"], "summary": spec["summary"], "color": spec.get("color", DEFAULT),
        "style": spec.get("style", DEFAULT_STYLE),
        "features": features, "assumptions": spec["assumptions"], "out_of_scope": spec["out_of_scope"],
    }


def _spec_history(run, spec):
    """Danh sách các bản đặc tả trước đó kèm khác biệt so với bản hiện tại (mới nhất trước)."""
    if not spec:
        return []
    raw = run.data.get("spec_history")
    if not raw and run.data.get("previous_spec"):
        raw = [{"version": max(1, run.data["spec_version"] - 1), "spec": run.data["previous_spec"]}]
    if not raw:
        return []
    out = []
    for item in reversed(raw):
        old = item.get("spec")
        if old:
            out.append({"version": item.get("version", 1), "changes": guide.changes(old, spec)})
    return out


def _cell(entries, titles=None):
    """Kết quả gần nhất của một bước, kèm số lần làm và tổng thời gian."""
    if not entries:
        return {"state": "none"}
    last = entries[-1]
    good = last["decision"] == "pass" if last["checks"] else last["status"] == "ok"
    return {
        "state": "ok" if good else "bad", "times": len(entries), "seconds": round(sum(map(seconds, entries))),
        "note": plain(scrub(last["reason"] or ""), titles)[:300],
        "checks": [[check_name(c["name"]), c["passed"], c["seconds"]] for c in last["checks"] or []],
    }


def _line(run, log, state):
    """Bảng dây chuyền: mỗi chức năng một dòng, mỗi bước một ô."""
    named = titles(run)
    version, rows, busy = run.data["spec_version"], [], state == "running" and not run.data.get("waiting_until")
    going = run.data.get("fix") or {}
    fix = going.get("feature")
    fixes = [(i, x) for i, x in enumerate(log) if x["step"] == "fix"]
    asked = max((i for i, x in fixes if x["decision"] == "requested"), default=0) if fix or fixes and fixes[-1][1]["decision"] in ("fixed", "changed") else 0
    since, changed = log[asked:], log[asked]["feature"] if asked else None
    for f in run.data["features"]:
        mine = [x for x in log if x["feature"] == f["name"] and (f["status"] == "done" or x["spec_version"] == version)]
        cells = {}
        for step in STEPS:
            entries = [x for x in mine if x["step"] == step]
            if changed == f["name"]:  # sửa không cần test chứng minh thì vẫn là bài test cũ
                entries = [x for x in entries if x in since] or (entries if step in STEPS[:2] else [])
            cells[step] = _cell(entries, named)
        if busy and f["status"] == "pending" and run.data.get("prepared"):
            now = {"tests": "test_checks", "code": "checks"}.get(f.get("unchecked")) or ("coder" if f.get("tests_hash") and not (fix == f["name"] and going.get("proof") == "needed") else "tester")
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
        "code": [{
            "feature": f["name"], "title": named.get(f["name"], f["name"]),
            "findings": None if f["name"] not in code else [
                {k: scrub(str(x[k])) for k in ("severity", "problem", "suggestion", "file", "line")}
                for x in code[f["name"]]["findings"]
            ],
        } for f in run.data["features"]],
        "ui": None if not ui else {
            "seen": ui["prompt"] is not None, "shots": ui["shots"],
            "findings": [{
                **{k: scrub(f[k]) for k in ("screen", "severity", "problem", "suggestion")},
                "feature": f["feature"], "title": named.get(f["feature"], f["feature"]),
            } for f in ui["findings"]],
        },
    }


def detail(run_id, job, trial):
    run = Run.load(RUNS, run_id)
    log, state = _read_audit(run), _state(run, job)
    calls = run.data["calls"]
    named, line, spec = titles(run), _line(run, log, state), run.data.get("shown_spec")
    ready = run.data["status"] in ("needs_review", "accepted") and bool(run.data.get("shown_spec"))
    return {
        "id": run.id, "name": _name(run), "mock": run.data["agent"] == "mock", "state": state,
        "status": run.data["status"], "status_text": STATUS[run.data["status"]], "mode": run.data.get("mode", "standard"),
        "reason": plain(scrub(run.data["reason"]), named), "request": run.data["request"],
        "version": run.data["spec_version"], "spec": _spec(spec),
        "history": _spec_history(run, spec),
        "progress": _progress(run, log, line, state, job), "line": line,
        "changes": guide.changes(run.data.get("previous_spec"), spec) if state == "needs_approval" else [],
        "tries": guide.tries(spec) if ready else [],
        "hidden": marks(run).get("hidden") is True, "renamed": marks(run).get("name", ""),
        "questions": [{**q, "answer": a} for q, a in zip(run.data.get("questions") or [], run.data.get("answers") or [None] * 3)],
        "calls": {"spec": calls["analyst"] + calls.get("ask", 0), "code": calls["antigravity"], "review": calls.get("review", 0) + calls.get("review_ui", 0)},
        "seconds": round(sum(map(seconds, log))), "quota": _quota(log),
        "reviews": _reviews(run) if ready else None,
        "fix": scrub(run.data["fix"]) if run.data.get("fix") else None,
        "folder": scrub(str(run.folder)), "output_dir": scrub(run.data["output_dir"]) if run.data.get("output_dir") else None,
        "synced_at": run.data.get("synced_at"), "app": (run.folder / "app").is_dir(),
        "tests_changed": run.data["status"] in ("paused", "failed") and bool(run.tests_changed()),
        "trial": trial if trial and trial["run_id"] == run.id else None,
        "log": [{
            "time": x["time"], "step": x["step"], "feature": x["feature"], "attempt": x["attempt"],
            "model": x["model"], "result": x["decision"] or x["status"],
            "seconds": round(seconds(x), 1), "reason": plain(scrub(x["reason"] or ""), named),
        } for x in log],
    }


def dashboard_stats():
    """Tổng hợp số liệu cho trang Thống kê (chỉ tính app thật, không trộn với mock)."""
    all_runs = list(_iter_runs())
    real_runs = [r for r in all_runs if r.data["agent"] == "real"]
    mock_count = len(all_runs) - len(real_runs)
    quota = last_quota()
    if not real_runs:
        return {
            "real_runs": 0, "accepted_runs": 0, "mock_runs": mock_count, "total_features": 0,
            "first_try_count": 0, "first_try_rate": None,
            "median_agent_seconds": None, "median_check_seconds": None, "median_tokens": None,
            "median_calls": None, "median_weekly": None, "median_5h": None,
            "quota": quota, "estimated_features_left": None, "apps": [], "rows": [],
        }

    collected = stats.collect(real_runs)
    names_by_id = {r.id: _name(r) for r in real_runs}
    feat_titles = {r.id: titles(r) for r in real_runs}
    rows = collected["rows"]
    made = [r for r in rows if r["kind"] == "tạo mới"]
    passed = [r for r in made if r["result"] != "chưa đạt"]
    first_try = [r for r in made if r["result"] == "đạt ngay"]

    def med(values):
        values = list(values)
        return round(median(values), 4) if values else None

    med_weekly = med(r["quota"]["gemini-weekly"]["used"] for r in passed if not r["quota"]["gemini-weekly"]["unknown"])
    med_5h = med(r["quota"]["gemini-5h"]["used"] for r in passed if not r["quota"]["gemini-5h"]["unknown"])
    est_left = None
    if quota and quota.get("left"):
        estimates = []
        if med_weekly and med_weekly > 0 and "gemini-weekly" in quota["left"]:
            estimates.append(int(quota["left"]["gemini-weekly"] / med_weekly))
        if med_5h and med_5h > 0 and "gemini-5h" in quota["left"]:
            estimates.append(int(quota["left"]["gemini-5h"] / med_5h))
        if estimates:
            est_left = min(estimates)

    rows_by_run = {}
    for row in rows:
        rows_by_run.setdefault(row["run_id"], []).append(row)

    apps = []
    for r in real_runs:
        r_rows = rows_by_run.get(r.id, [])
        calls = r.data["calls"]
        apps.append({
            "id": r.id, "name": names_by_id[r.id], "status": r.data["status"],
            "status_text": STATUS[r.data["status"]],
            "features": len(r.data["features"]),
            "calls_spec": calls["analyst"] + calls.get("ask", 0), "calls_code": calls["antigravity"],
            "calls_review": calls.get("review", 0) + calls.get("review_ui", 0),
            "agent_seconds": round(sum(x["agent_seconds"] for x in r_rows), 1),
            "check_seconds": round(sum(x["check_seconds"] for x in r_rows), 1),
            "tokens": sum(x["tokens"] for x in r_rows),
            "weekly_used": round(sum(x["quota"]["gemini-weekly"]["used"] for x in r_rows), 4),
            "five_h_used": round(sum(x["quota"]["gemini-5h"]["used"] for x in r_rows), 4),
        })

    enriched_rows = [{
        "run_id": r["run_id"], "app_name": names_by_id.get(r["run_id"], r["run_id"]),
        "spec_version": r["spec_version"], "feature": r["feature"],
        "feature_title": feat_titles.get(r["run_id"], {}).get(r["feature"], r["feature"]),
        "kind": r["kind"], "tester_calls": r["tester_calls"], "coder_calls": r["coder_calls"],
        "result": r["result"], "agent_seconds": r["agent_seconds"], "check_seconds": r["check_seconds"],
        "tokens": r["tokens"],
        "weekly_used": r["quota"]["gemini-weekly"]["used"],
        "weekly_unknown": r["quota"]["gemini-weekly"]["unknown"],
        "five_h_used": r["quota"]["gemini-5h"]["used"],
        "five_h_unknown": r["quota"]["gemini-5h"]["unknown"],
    } for r in rows]

    return {
        "real_runs": len(real_runs),
        "accepted_runs": sum(1 for r in real_runs if r.data["status"] == "accepted"),
        "mock_runs": mock_count,
        "total_features": len(made),
        "first_try_count": len(first_try),
        "first_try_rate": round(100 * len(first_try) / len(made)) if made else None,
        "median_agent_seconds": round(median([r["agent_seconds"] for r in passed]), 1) if passed else None,
        "median_check_seconds": round(median([r["check_seconds"] for r in passed]), 1) if passed else None,
        "median_tokens": round(median([r["tokens"] for r in passed])) if passed else None,
        "median_calls": round(median([r["tester_calls"] + r["coder_calls"] for r in passed]), 1) if passed else None,
        "median_weekly": med_weekly,
        "median_5h": med_5h,
        "quota": quota,
        "estimated_features_left": est_left,
        "apps": apps,
        "rows": enriched_rows,
    }


def palettes():
    return [{
        "name": name, "label": p["label"], "accent": p["accent"], "soft": p["accentSoft"],
        "page": p["page"], "line": p["line"], "text": p["text"], "muted": p["muted"],
        "dark": p["dark"],
    } for name, p in PALETTES.items()]


def styles():
    return [{
        "name": name, "label": s["label"], "description": s["description"],
        "radius": s["radius"], "cardRadius": s["cardRadius"],
        "borderWidth": s["borderWidth"], "shadow": s["shadow"], "density": s["density"],
    } for name, s in STYLES.items()]
