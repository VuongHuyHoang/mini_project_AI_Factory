"""Các lệnh của factory. Xem: python -m factory.cli --help

Lệnh có gọi model thật cần --yes. Không có --yes thì chỉ báo số lần gọi tối đa.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import re
import sys

from factory import analyst, architect, audit, output, process, questioner, reviewer, run_report, shots, stats, system, ui_reviewer, waiting
from factory.agents import claude_code, pool as agent_pool
from factory.agents.antigravity import AntigravityAgent
from factory.agents.mock import MockAgent, MockAnalyst, MockEyes, MockReviewer
from factory.orchestrator import CALLS_PER_FEATURE, MAX_CODER, MAX_TESTER, MODES, build, cancel_fix, start_fix
from factory.palettes import PALETTES, STYLES
from factory.probe.run import REPORTS, ready
from factory.report import scrub, write_report
from factory.spec import apply_tweak, describe
from factory.state import RUNS, STATUS, Run, RunError, lock_slot, only_one
from src.runner.base import RunnerError
from src.runner.model_runner import get_runner


def analyst_runners(agent, only=None):
    if agent == "mock":
        return [MockAnalyst()]
    runners = []
    for tool in ([only] if only else ("gemini", "groq")):
        try:
            runners.append(get_runner(tool))
        except RunnerError as error:
            print(f"Bỏ qua {tool}: {error}")
    if not runners:
        raise RunError("Chưa có API key của Gemini hay Groq")
    return runners


def review_runners(agent):
    """Chỉ dùng Gemini, lỗi thì thử lại một lần. Prompt review vượt giới hạn gói miễn phí của Groq, và Groq báo sai nhiều."""
    return [MockReviewer()] if agent == "mock" else analyst_runners(agent, "gemini") * 2


def ui_eyes(agent):
    if agent == "mock":
        return MockEyes()
    [runner] = analyst_runners(agent, "gemini")
    from factory.vision import SeeingGemini  # chỉ nạp SDK khi gọi thật
    return SeeingGemini(runner)


def review_calls(features):
    """Số lần gọi Gemini tối đa sau khi app đạt: xem code từng chức năng, rồi xem ảnh cả app."""
    return features * reviewer.MAX_CALLS + ui_reviewer.MAX_CALLS


def _review(run):
    """Chạy song song agent review code và bước chụp màn hình giao diện, sau đó chạy agent soát ảnh."""
    if run.data["agent"] == "mock":
        reviewer.review_run(run, lambda: review_runners(run.data["agent"]))
        ui_reviewer.review_run(run, lambda: ui_eyes(run.data["agent"]))
        return
    with ThreadPoolExecutor(max_workers=2) as executor:
        f_code = executor.submit(reviewer.review_run, run, lambda: review_runners(run.data["agent"]))
        f_shots = executor.submit(ui_reviewer.capture, run)
        f_code.result()
        f_shots.result()
    ui_reviewer.review_run(run, lambda: ui_eyes(run.data["agent"]))


def coding_agent(run):
    if run.data["agent"] == "mock":
        return MockAgent()
    command = ready()
    if not command:
        raise RunError("Antigravity CLI chưa sẵn sàng")
    claude_exe = claude_code.find_claude()
    claude_cmd = [claude_exe] if claude_exe and claude_code.is_signed_in([claude_exe]) else None
    workers, roles = agent_pool.load_config(command, claude_command=claude_cmd)
    if workers:
        return agent_pool.WorkerPool(workers, roles)
    return AntigravityAgent(command, stream=True)


def note_mock(agent):
    if agent == "mock":
        print(run_report.MOCK_NOTE)


def need(run, command, *statuses):
    if run.data["status"] not in statuses:
        raise RunError(f"Không dùng được {command} khi lần chạy đang ở trạng thái: {STATUS[run.data['status']]}")


def preview(text, agent="real"):
    note_mock(agent)
    print(f"{text}\nĐây là bản xem trước, chưa gọi {'model' if agent == 'real' else 'agent giả'}. "
          f"Thêm --yes để {'chạy thật' if agent == 'real' else 'chạy bằng agent giả'}.")
    return 0


# ── Đặc tả ──────────────────────────────────────────────────────────────

DESIGN_CALLS = analyst.MAX_CALLS + architect.MAX_CALLS


def _ask(run, runners):
    """Hỏi lại người dùng nếu yêu cầu còn thiếu. Trả về True nếu có câu hỏi, khi đó chưa viết đặc tả."""
    questions, result = questioner.ask(run.data["request"], runners, on_call=lambda runner: run.count_call("ask"))
    audit.write(run, "ask", tool=result.tool, model=result.model, prompt_version=questioner.PROMPT, attempt=result.retries + 1,
                status="error" if result.reason else "ok", seconds=result.seconds, usage=result.usage,
                reason="; ".join(dict.fromkeys([*result.failures, result.reason])).strip("; ") or f"{len(questions)} câu hỏi")
    if not questions:
        return False
    run.data["questions"] = questions
    run.set("needs_answers")
    print(questioner.describe(run.id, questions))
    return True


def _request(run):
    return questioner.with_answers(run.data["request"], run.data.get("questions"), run.data.get("answers"))


def _analyse(run, request, runners, step, **more):
    """Gọi agent phân tích, rồi agent kiến trúc nếu có từ hai chức năng. Lỗi thì giữ nguyên đặc tả và trạng thái cũ."""
    count = lambda runner: run.count_call("analyst")
    result = analyst.analyse(request, runners, on_call=count, **more)
    _record_design(run, step, result, analyst.PROMPT)
    if result.spec and len(result.spec["features"]) > 1:
        print("Agent kiến trúc...", flush=True)
        result = architect.design(request, result.spec, runners, on_call=count, **more)
        _record_design(run, "architect", result, architect.PROMPT)
    if result.spec is None:
        print(f"Không tạo được đặc tả. {result.reason}")
        return False
    run.set_spec(result.spec)
    print(f"\n{describe(result.spec)}")
    print(f"Lần chạy: {run.id}\nDuyệt:    python -m factory.cli approve {run.id}\n"
          f"Sửa:      python -m factory.cli revise {run.id} --note \"...\"")
    return True


def _record_design(run, step, result, prompt):
    audit.write(run, step, tool=result.tool, model=result.model, prompt_version=prompt, attempt=result.retries + 1,
                status="ok" if result.spec else "error", seconds=result.seconds, usage=result.usage,
                reason="; ".join(result.failures + [result.reason] * (result.reason not in result.failures)).strip("; ") or None)
    for text, problems in result.rejected:  # giữ lại để tìm nguyên nhân, chỉ nằm trong thư mục của lần chạy
        folder = run.folder / "dac-ta-loi"
        folder.mkdir(exist_ok=True)
        (folder / f"{len(list(folder.iterdir())) + 1:02}.txt").write_text(
            scrub("\n".join([*problems, "", text])), encoding="utf-8", newline="\n")


def cmd_color(args):
    with only_one(RUNS):
        run = Run.load(RUNS, args.run_id)
        need(run, "color", "needs_approval")
        run.set_color(args.name)
        audit.write(run, "color", decision=args.name)
    print(f"Màu của app: {PALETTES[args.name]['label']}")
    return 0


def cmd_style(args):
    with only_one(RUNS):
        run = Run.load(RUNS, args.run_id)
        need(run, "style", "needs_approval")
        run.set_style(args.name)
        audit.write(run, "style", decision=args.name)
    print(f"Phong cách của app: {STYLES[args.name]['label']}")
    return 0


def _collect_strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _collect_strings(item)


def cmd_tweak(args):
    """Chỉnh sửa nhanh tên app, mô tả, tên chức năng và nhãn trường khi đang chờ duyệt, không gọi model."""
    try:
        patch = json.loads(args.patch_json)
    except ValueError:
        raise RunError("Dữ liệu chỉnh sửa không phải JSON hợp lệ") from None
    joined = "\n".join(s for s in _collect_strings(patch) if s.strip())
    if joined:
        prepared = analyst.prepare(joined)
        if prepared.text is None:
            raise RunError(f"Dừng: {prepared.reason}")
        if prepared.findings:
            raise RunError("Nội dung chỉnh sửa có dữ liệu nhạy cảm, hãy dùng chữ thông thường")
    with only_one(RUNS):
        run = Run.load(RUNS, args.run_id)
        need(run, "tweak", "needs_approval")
        run.check_shown()
        updated, problems = apply_tweak(run.spec(), patch)
        if updated is None:
            raise RunError("Không lưu được chỉnh sửa: " + "; ".join(problems[:5]))
        if updated != run.spec():
            run.set_spec(updated)
            audit.write(run, "tweak", decision="updated")
    print("Đã cập nhật mô tả app mà không gọi model.")
    return 0


def cmd_doctor(args):
    report = system.doctor()
    marks = {"ok": "[ĐẠT]", "warn": "[CẢNH BÁO]", "error": "[LỖI]"}
    for item in report["items"]:
        print(f"{marks[item['status']]:<11} {item['name']}: {item['detail']}")
        if item["hint"]:
            print(f"            -> {item['hint']}")
    return 1 if report["summary"]["error"] else 0


def _guard(run, prepared):
    audit.write(run, "guard", status="blocked" if prepared.text is None else "ok", redaction=prepared.findings,
                reason=prepared.reason)


def cmd_new(args):
    out_dir = str(output.validate_dir(args.out, runs_root=RUNS)) if getattr(args, "out", None) else None
    prepared = analyst.prepare(args.request)
    if prepared.text is None:
        run = Run.create(RUNS, args.agent, None)
        _guard(run, prepared)
        run.set("stopped", prepared.reason)
        print(f"Dừng: {prepared.reason}")
        return 1
    if args.agent == "real" and not args.yes:
        most = DESIGN_CALLS + (0 if args.no_ask else questioner.MAX_CALLS)
        return preview(f"Yêu cầu hợp lệ. Sẽ gọi Gemini, dự phòng Groq, tối đa {most} lần."
                       + ("" if args.no_ask else " Yêu cầu còn thiếu thì AI hỏi lại tối đa 3 câu trước khi viết đặc tả."))
    note_mock(args.agent)
    with only_one(RUNS):
        runners = analyst_runners(args.agent)
        run = Run.create(RUNS, args.agent, prepared.text)
        if out_dir:
            run.data["output_dir"] = out_dir
        if getattr(args, "mode", None):
            run.data["mode"] = args.mode
        if out_dir or getattr(args, "mode", None):
            run.save()
        _guard(run, prepared)
        if not args.no_ask and _ask(run, runners):
            return 0
        if _analyse(run, prepared.text, runners, "analyst"):
            return 0
        run.set("stopped", audit.read(run)[-1]["reason"] or "")
        return 1


def _answers(args, count):
    """Câu trả lời theo thứ tự câu hỏi, rỗng là để AI tự quyết định."""
    found = args.answer
    if args.answers_json is not None:
        try:
            found = json.loads(args.answers_json)
        except ValueError:
            found = None
    if not isinstance(found, list) or len(found) != count or not all(isinstance(x, str) for x in found):
        raise RunError(f"Cần đúng {count} câu trả lời, câu nào không muốn trả lời thì để trống")
    found = [" ".join(x.split()) for x in found]
    if any(len(x) > questioner.MAX_ANSWER for x in found):
        raise RunError(f"Mỗi câu trả lời tối đa {questioner.MAX_ANSWER} ký tự")
    return found


def cmd_answer(args):
    run = Run.load(RUNS, args.run_id)
    need(run, "answer", "needs_answers")
    prepared = [analyst.prepare(x) if x else analyst.Prepared("", None) for x in _answers(args, len(run.data["questions"]))]
    blocked = next((p for p in prepared if p.text is None), None)
    if blocked:
        _guard(run, blocked)
        print(f"Dừng: {blocked.reason}")
        return 1
    if run.data["agent"] == "real" and not args.yes:
        return preview(f"Sẽ gọi Gemini, dự phòng Groq, tối đa {DESIGN_CALLS} lần để viết đặc tả.")
    note_mock(run.data["agent"])
    with only_one(RUNS, args.run_id):
        run = Run.load(RUNS, args.run_id)
        need(run, "answer", "needs_answers")
        runners = analyst_runners(run.data["agent"])
        for item in prepared:
            _guard(run, item)
        run.data["answers"] = [p.text for p in prepared]
        run.save()
        return 0 if _analyse(run, _request(run), runners, "analyst") else 1


def cmd_revise(args):
    run = Run.load(RUNS, args.run_id)
    need(run, "revise", "needs_approval", "building", "paused", "failed", "needs_review", "accepted")
    _no_fix(run)
    _current_template(run)
    prepared = analyst.prepare(args.note)
    if prepared.text is None:
        _guard(run, prepared)
        print(f"Dừng: {prepared.reason}")
        return 1
    if run.data["agent"] == "real" and not args.yes:
        return preview(f"Sẽ gọi Gemini, dự phòng Groq, tối đa {DESIGN_CALLS} lần để sửa đặc tả.")
    note_mock(run.data["agent"])
    with only_one(RUNS, args.run_id):
        run = Run.load(RUNS, args.run_id)
        _guard(run, prepared)
        done = _analyse(run, _request(run), analyst_runners(run.data["agent"]), "revise", previous=run.data["shown_spec"], note=prepared.text)
        return 0 if done else 1


def _current_template(run):
    """App tạo trước phase 3B dùng bộ khung không có phần quan hệ, hợp đồng hiện tại không khớp với nó."""
    if run.data.get("prepared") and not (run.folder / "saved/api/src/parent.ts").is_file():
        raise RunError("App này tạo bằng bộ khung cũ nên không làm tiếp được. App vẫn mở và dùng bình thường. Muốn đổi thì tạo app mới")


def _no_fix(run):
    """Đang sửa dở thì bản tốt chỉ nằm trong good/, làm việc khác sẽ mất dấu nó."""
    if run.data.get("fix"):
        raise RunError(f"Đang sửa dở chức năng {run.data['fix']['feature']}. Chạy resume để làm tiếp, hoặc resume --cancel-fix để bỏ")


# ── Viết code ───────────────────────────────────────────────────────────

WAIT_NOTE = f" Hết hạn mức thì đợi hồi rồi tự chạy tiếp, tối đa {waiting.MAX_WAITS} lần đợi."


def _active_review_gate(run, agent, wait):
    """Chế độ thorough: nếu reviewer phát hiện lỗi mức 'high' đã xác thực trích dẫn thật, tự đẩy về Coder sửa 1 vòng."""
    if run.data.get("mode") != "thorough" or run.data.get("active_review_fixed"):
        return
    highs = reviewer.high_findings(run)
    if not highs:
        return
    run.data["active_review_fixed"] = True
    run.save()
    for feature_name, findings in highs.items():
        note = "\n".join(f"- {f['file']}:{f['line']}: {f['problem']} Gợi ý: {f['suggestion']}" for f in findings)
        print(f"[Active Review Gate] Tự sửa {len(findings)} lỗi mức cao ở chức năng {feature_name}...", flush=True)
        try:
            start_fix(run, feature_name, note, proof=False)
            build(run, agent)
            for _ in range(waiting.MAX_WAITS if wait else 0):
                if run.data["status"] != "paused" or run.data.get("paused_by") != "quota" or not waiting.wait(run, agent):
                    break
                build(run, agent)
        except RunError:
            break
    if run.data["status"] == "needs_review":
        _review(run)


def _build(run, call_agent=True, wait=False):
    agent = coding_agent(run) if call_agent else None
    build(run, agent)
    for _ in range(waiting.MAX_WAITS if wait else 0):
        if run.data["status"] != "paused" or run.data.get("paused_by") != "quota" or not waiting.wait(run, agent):
            break
        build(run, agent)
    status = run.data["status"]
    print(f"\nTrạng thái: {STATUS[status]}. {run.data['reason']}")
    note_mock(run.data["agent"])
    if status == "needs_review":
        if call_agent:  # hủy việc sửa thì không cần --yes, nên không được gọi model
            _review(run)
            _active_review_gate(run, agent, wait)
        print(reviewer.describe(run))
        print(ui_reviewer.describe(run))
        print(f"Dùng thử: python -m factory.cli start {run.id}\nDuyệt:    python -m factory.cli accept {run.id}")
        return 0
    print(f"Chạy tiếp: python -m factory.cli resume {run.id}")
    return 1


def cmd_approve(args):
    run = Run.load(RUNS, args.run_id)
    need(run, "approve", "needs_approval")
    run.check_shown()
    _current_template(run)
    if not args.yes:
        print(describe(run.spec()))
        todo = run.todo()
        return preview(f"Phải làm {len(todo)} chức năng: {', '.join(todo) or 'không có'}. "
                       f"Sẽ gọi Antigravity tối đa {len(todo) * CALLS_PER_FEATURE} lần, sau đó gọi Gemini tối đa {review_calls(len(run.spec()['features']))} lần để review." + WAIT_NOTE * args.wait, run.data["agent"])
    with lock_slot(RUNS, args.run_id):
        run = Run.load(RUNS, args.run_id)
        need(run, "approve", "needs_approval")
        coding_agent(run)  # chưa sẵn sàng thì dừng trước khi đổi trạng thái
        if getattr(args, "mode", None):
            run.data["mode"] = args.mode
        run.approve()
        audit.write(run, "approve", decision="approved")
        return _build(run, wait=args.wait)


def _calls_left(run, redo_tests):
    """Số lần gọi tối đa khi chạy tiếp."""
    fix = run.data.get("fix") or {}
    total = 0
    for f in run.unfinished(redo_tests):
        fresh = redo_tests or f["status"] == "failed"
        if redo_tests or not f.get("tests_hash") or fix.get("proof") == "needed" and fix["feature"] == f["name"]:
            total += MAX_TESTER - (0 if fresh else f["tester_calls"])
        total += MAX_CODER - (0 if fresh else f["coder_calls"])
    return total


def cmd_resume(args):
    run = Run.load(RUNS, args.run_id)
    need(run, "resume", "paused", "building", "failed")
    run.approved_spec()
    if args.cancel_fix:
        with only_one(RUNS, args.run_id):
            run = Run.load(RUNS, args.run_id)
            _current_template(run)
            if not run.data.get("fix"):
                raise RunError("Không có việc sửa nào đang làm dở")
            cancel_fix(run)
            return _build(run, call_agent=False)
    _current_template(run)
    if args.redo_tests:
        _no_fix(run)
    if not args.yes:
        return preview(f"{run.data['reason']}\nSẽ gọi Antigravity thêm tối đa {_calls_left(run, args.redo_tests)} lần, "
                       f"sau đó gọi Gemini tối đa {review_calls(len(run.data['features']))} lần để review." + WAIT_NOTE * args.wait, run.data["agent"])
    with lock_slot(RUNS, args.run_id):
        run = Run.load(RUNS, args.run_id)
        need(run, "resume", "paused", "building", "failed")
        coding_agent(run)
        if args.redo_tests or run.data["status"] == "failed":
            run.retry(args.redo_tests)
        return _build(run, wait=args.wait)


def cmd_fix(args):
    run = Run.load(RUNS, args.run_id)
    need(run, "fix", "needs_review", "accepted")
    run.approved_spec()
    _current_template(run)
    if args.feature not in [f["name"] for f in run.data["features"]]:
        raise RunError(f"App không có chức năng {args.feature!r}")
    if args.finding is not None:  # chữ của agent review viết về code của app, không phải người dùng nhập
        prepared = analyst.Prepared(reviewer.note_from(run, args.feature, args.finding), None)
    elif args.ui_finding is not None:
        prepared = analyst.Prepared(ui_reviewer.note_from(run, args.feature, args.ui_finding), None)
    else:
        prepared = analyst.prepare(args.note)
    if prepared.text is None:
        _guard(run, prepared)
        print(f"Dừng: {prepared.reason}")
        return 1
    proof = not args.no_proof and args.ui_finding is None  # nhận xét khi xem ảnh là về hình thức, test không đo được
    if not args.yes:
        how = ("Viết test chứng minh lỗi trước, test hỏng với code hiện tại thì mới sửa" if proof else
               "Không viết test chứng minh, nên bạn cần tự xem kết quả")
        return preview(f"Sửa chức năng {args.feature}. {how}. Sẽ gọi Antigravity tối đa {MAX_CODER + MAX_TESTER * proof} lần. Nếu không đạt thì giữ bản cũ. "
                       f"Xong thì gọi Gemini tối đa {review_calls(len(run.data['features']))} lần để review phần chưa review." + WAIT_NOTE * args.wait, run.data["agent"])
    with only_one(RUNS, args.run_id):
        run = Run.load(RUNS, args.run_id)
        need(run, "fix", "needs_review", "accepted")
        coding_agent(run)
        _guard(run, prepared)
        start_fix(run, args.feature, prepared.text, proof=proof)
        return _build(run, wait=args.wait)


# ── Dùng thử và duyệt ───────────────────────────────────────────────────

def server(run, port):
    """Lệnh mở app. Đổi đặc tả, hoặc bản sửa đổi bảng dữ liệu, thì dùng database mới và để nguyên database cũ."""
    app = (run.folder / "app").resolve()
    fixed = run.data.get("data_fix", 0)
    data = (run.folder / "data" / (f"v{run.data['spec_version']}" + (f"-sua{fixed}" if fixed else ""))).resolve()
    data.mkdir(parents=True, exist_ok=True)
    args = ["node", "--permission", f"--allow-fs-read={app}", f"--allow-fs-read={data}", f"--allow-fs-write={data}",
            str(app / "api/src/main.ts")]
    return args, {"PORT": str(port), "DATA_DIR": str(data)}


def serve(run, port):
    args, env = server(run, port)
    print("Tài khoản mẫu: member@example.com và admin@example.com, mật khẩu: mat-khau-mau. Bấm Ctrl+C để dừng.", flush=True)
    return process.foreground(args, env)


def cmd_start(args):
    run = Run.load(RUNS, args.run_id)
    need(run, "start", "needs_review", "accepted")
    note_mock(run.data["agent"])
    return serve(run, args.port)


def cmd_accept(args):
    run = Run.load(RUNS, args.run_id)
    need(run, "accept", "needs_review")
    run.approved_spec()
    if not run.data["features"] or any(f["status"] != "done" for f in run.data["features"]):
        raise RunError("Còn chức năng chưa đạt, không duyệt được")
    shots.clean(run.folder / "app")
    audit.write(run, "accept", decision="accepted")
    if output.should_auto_sync(run):
        try:
            output.sync_app(run, message="chore: accepted release", runs_root=RUNS)
        except RunError as error:
            print(f"Chưa đồng bộ được thư mục thành phẩm: {error}")
    run.set("accepted")
    print(reviewer.describe(run))
    print(f"Đã duyệt. App: {run.data.get('output_dir') or (run.folder / 'app')}")
    note_mock(run.data["agent"])
    return 0


def cmd_sync(args):
    run = Run.load(RUNS, args.run_id)
    res = output.sync_app(run, target=args.out, init_git=not args.no_git, runs_root=RUNS)
    print(f"Đã đồng bộ {res['files']} file sang {res['target']}" + (" (đã tạo commit Git)" if res["committed"] else ""))
    if res["backed_up"]:
        print(f"Đã cất {len(res['backed_up'])} file sửa tay vào output-backup/")
    return 0


def cmd_status(args):
    run = Run.load(RUNS, args.run_id)
    note_mock(run.data["agent"])
    print(f"{run.id}: {STATUS[run.data['status']]}. {run.data['reason']}")
    print(f"Đã gọi: Gemini/Groq {run.data['calls']['analyst'] + run.data['calls'].get('ask', 0)} lần, Antigravity {run.data['calls']['antigravity']} lần")
    for f in run.data["features"]:
        print(f"- {f['name']}: {f['status']}, viết test {f['tester_calls']} lần, viết code {f['coder_calls']} lần")
    if run.data["status"] in ("needs_review", "accepted"):
        print(reviewer.describe(run))
        print(ui_reviewer.describe(run))
    print(f"Thư mục: {run.folder}")
    return 0


def cmd_review(args):
    run = Run.load(RUNS, args.run_id)
    need(run, "review", "needs_review", "accepted")
    if not args.yes:
        most = review_calls(len(run.data["features"]))
        return preview(f"Review code và giao diện của phần chưa có kết quả đúng với code và prompt hiện tại. "
                       f"Sẽ gọi Gemini tối đa {most} lần.", run.data["agent"])
    with only_one(RUNS, args.run_id):
        run = Run.load(RUNS, args.run_id)
        need(run, "review", "needs_review", "accepted")
        note_mock(run.data["agent"])
        _review(run)
        print(reviewer.describe(run))
        print(ui_reviewer.describe(run))
    return 0


def cmd_shots(args):
    with only_one(RUNS, args.run_id):
        run = Run.load(RUNS, args.run_id)
        need(run, "shots", "needs_review", "accepted")
        ui_reviewer.capture(run)
        print(ui_reviewer.describe(run))
    return 0


def cmd_report(args):
    run = Run.load(RUNS, args.run_id)
    return _write_report(run_report.collect(run), args.name or f"run-{run.id}", run_report.render)


def cmd_stats(args):
    return _write_report(stats.collect([Run.load(RUNS, run_id) for run_id in args.run_ids]), args.name, stats.render)


def _write_report(report, name, render):
    if not re.fullmatch(r"[a-z0-9-]{1,60}", name):
        raise RunError("Tên báo cáo chỉ gồm chữ thường, số và gạch nối")
    write_report(report, REPORTS, name, render)
    print(f"Đã ghi {REPORTS / name}.md")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m factory.cli", description="Tạo app từ một câu yêu cầu")
    commands = parser.add_subparsers(dest="command", required=True)

    def add(name, handler, text, yes=False, run_id=True, wait=False):
        command = commands.add_parser(name, help=text)
        command.set_defaults(handler=handler)
        if run_id:
            command.add_argument("run_id")
        if yes:
            command.add_argument("--yes", action="store_true", help="đồng ý gọi model thật")
        if wait:
            command.add_argument("--wait", action="store_true", help="hết hạn mức thì đợi hồi rồi tự chạy tiếp")
        return command

    new = add("new", cmd_new, "tạo đặc tả từ yêu cầu", yes=True, run_id=False)
    new.add_argument("--request", required=True)
    new.add_argument("--agent", choices=("real", "mock"), default="real", help="mock chạy cả luồng bằng bài soạn sẵn")
    new.add_argument("--no-ask", action="store_true", help="viết đặc tả luôn, không hỏi lại")
    new.add_argument("--out", help="thư mục lưu mã nguồn thành phẩm sạch (mặc định E:\\ai-factory-apps\\<ten-app>)")
    new.add_argument("--mode", choices=MODES, default="standard", help="chế độ dây chuyền: fast | standard | thorough")
    answer = add("answer", cmd_answer, "trả lời câu hỏi của AI để viết đặc tả", yes=True)
    replies = answer.add_mutually_exclusive_group(required=True)
    replies.add_argument("--answer", action="append", help="một câu trả lời, viết lại tùy chọn này cho từng câu hỏi")
    replies.add_argument("--answers-json", help="mọi câu trả lời dạng JSON")
    add("revise", cmd_revise, "yêu cầu sửa đặc tả", yes=True).add_argument("--note", required=True)
    add("color", cmd_color, "đổi màu của app khi đang duyệt đặc tả, không gọi model").add_argument("name", choices=PALETTES)
    add("style", cmd_style, "đổi phong cách hình khối của app khi đang duyệt đặc tả, không gọi model").add_argument("name", choices=STYLES)
    add("tweak", cmd_tweak, "sửa tên và nhãn hiển thị của đặc tả khi đang chờ duyệt, không gọi model").add_argument("--patch-json", required=True)
    add("doctor", cmd_doctor, "kiểm tra môi trường, phần mềm và cấu hình an toàn", run_id=False)
    add("shots", cmd_shots, "chụp các màn hình của app đã đạt, không gọi model")
    approve = add("approve", cmd_approve, "duyệt đặc tả và bắt đầu viết code", yes=True, wait=True)
    approve.add_argument("--mode", choices=MODES, help="chế độ dây chuyền: fast | standard | thorough")
    resume = add("resume", cmd_resume, "chạy tiếp từ chỗ dừng", yes=True, wait=True)
    resume.add_argument("--redo-tests", action="store_true", help="viết lại cả bài test của chức năng chưa đạt")
    resume.add_argument("--cancel-fix", action="store_true", help="bỏ việc sửa đang làm dở, giữ bản cũ, không gọi agent")
    fix = add("fix", cmd_fix, "yêu cầu sửa code của app đã đạt, không đổi đặc tả", yes=True, wait=True)
    fix.add_argument("--feature", required=True)
    fix.add_argument("--no-proof", action="store_true", help="không viết test chứng minh, dùng cho yêu cầu chỉ về hình thức")
    what = fix.add_mutually_exclusive_group(required=True)
    what.add_argument("--note", help="điều cần sửa")
    what.add_argument("--ui-finding", help="số thứ tự nhận xét của agent soát giao diện, ví dụ 1,3")
    what.add_argument("--finding", help="số thứ tự phát hiện của agent review, ví dụ 1,3")
    add("review", cmd_review, "cho agent review đọc lại app đã đạt", yes=True)
    add("status", cmd_status, "xem tiến độ")
    add("start", cmd_start, "mở app để dùng thử").add_argument("--port", type=int, default=3100)
    add("accept", cmd_accept, "duyệt app lần cuối")
    sync = add("sync", cmd_sync, "đồng bộ mã nguồn thành phẩm sạch sang thư mục đích")
    sync.add_argument("--out", help="thư mục đích (mặc định dùng AI_FACTORY_OUTPUT_DIR)")
    sync.add_argument("--no-git", action="store_true", help="không tự tạo commit Git trong thư mục đích")
    add("report", cmd_report, "ghi báo cáo vào reports/factory/").add_argument("--name")
    numbers = add("stats", cmd_stats, "cộng số liệu nhiều lần chạy, ghi vào reports/factory/", run_id=False)
    numbers.add_argument("run_ids", nargs="+", metavar="run_id")
    numbers.add_argument("--name", required=True)
    args = parser.parse_args(argv)
    try:
        return args.handler(args)
    except RunError as error:
        print(error)
        return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    sys.exit(main())
