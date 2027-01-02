"""Điều phối: với từng chức năng, viết test, viết code, kiểm tra, sửa có giới hạn. Chỉ build và test mới quyết định đạt.

Hỗ trợ nâng cao: Pre-pack context (coder_v6 / tester_v5), giữ phiên (--conversation),
Speculative Parallel Tester+Coder, Feature DAG song song, Lead Advisor gỡ kẹt, và WorkerPool đa bể.
"""
from concurrent.futures import ThreadPoolExecutor
import ctypes
import inspect
import json
from pathlib import Path
import re
import shutil
import threading

from factory import audit, deps, lead, output, reviewer, shots, tester, waiting, workspace
from factory.agents import events
from factory.agents.pool import WorkerPool
from factory.checks import Check, install, place_tests, run_checks
from factory.palettes import write_palette
from factory.prompt import escape, fill
from factory.report import scrub
from factory.spec import contract, linked
from factory.state import RunError, write_json

MAX_TESTER = 2  # 1 lần viết, 1 lần sửa bài test
MAX_CODER = 4   # 1 lần viết, 3 lần sửa
CALLS_PER_FEATURE = MAX_TESTER + MAX_CODER
TIMEOUT = 900
LOG_FOR_AGENT = 6000
PROMPT = "coder_v5"
PROMPT_PREPACK = "coder_v6"
CONTRACT = "HOP_DONG.md"  # có trong app khi agent lập trình làm việc, bị khóa như các file của bộ khung
SAMPLE_NAV = {"name": workspace.SAMPLE, "title": "Ghi chú", "description": "Chức năng mẫu"}
ENVIRONMENT = ("install", "install_e2e", "test_env")  # bước lỗi vì mạng hoặc máy, không phải vì bài của agent
PAUSED = {"quota": "Hết hạn mức", "error": "Agent báo lỗi", "unsafe": "Không an toàn"}
MODES = ("fast", "standard", "thorough")
MAX_PARALLEL_FEATURES = 2
MIN_FREE_RAM_GB = 2.5


class _Stop(Exception):
    """Trạng thái đã được ghi, dừng lại ở đây."""


def available_ram_gb():
    """Dung lượng RAM còn trống (GB) trên Windows để tự điều tiết mức chạy song song. Trả None nếu không đo được."""
    if not hasattr(ctypes, "windll"):
        return None
    try:
        class _MemStatus(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]
        stat = _MemStatus()
        stat.dwLength = ctypes.sizeof(_MemStatus)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
            return stat.ullAvailPhys / (1024 ** 3)
    except OSError:
        pass
    return None


def waves(features, done_names):
    """Gom các chức năng chưa xong thành từng đợt (wave) theo DAG phụ thuộc cha -> con."""
    done = set(done_names)
    pending = [f for f in features if f["name"] not in done]
    out = []
    while pending:
        ready = [f for f in pending if not f.get("parent") or f["parent"] in done]
        if not ready:
            ready = [pending[0]]
        out.append(ready)
        done.update(f["name"] for f in ready)
        pending = [f for f in pending if f["name"] not in done]
    return out


def prepack_coder_context(app, feature):
    """Đóng gói sẵn hợp đồng, hướng dẫn, chữ ký khung và mã nguồn mẫu notes vào prompt lượt đầu (qua stdin)."""
    app = Path(app)
    sections = []
    files = [CONTRACT, "HUONG_DAN_AGENT.md"]
    if feature.get("parent_feature"):
        files.append("HUONG_DAN_QUAN_HE.md")
    for rel in files:
        path = app / rel
        if path.is_file():
            sections.append(f"<file path=\"{rel}\">\n{escape(path.read_text(encoding='utf-8', errors='replace'))}\n</file>")
    sections.append(f"<framework_signatures>\n{escape(reviewer._framework())}\n</framework_signatures>")
    for rel in sorted(workspace.feature_files(app, workspace.SAMPLE)):
        path = app / rel
        if path.is_file():
            sections.append(f"<sample_notes path=\"{rel}\">\n{escape(path.read_text(encoding='utf-8', errors='replace'))}\n</sample_notes>")
    return "\n\n".join(sections)


def _supports_kw(fn, name):
    """Chỉ trả True khi tham số được khai báo tường minh (không tính **kwargs chuyển tiếp sang lớp cha)."""
    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        return False
    return name in sig.parameters


def _call_check_tests(fn, app, folder, feature, skip_ui_red):
    if skip_ui_red and _supports_kw(fn, "skip_ui_red"):
        return fn(app, folder, feature, skip_ui_red=True)
    return fn(app, folder, feature)


def build(run, agent, *, checks=run_checks, check_tests=tester.check_tests, check_proof=tester.check_proof,
          install=install, parallel=None, prepack=None, mode=None, lead_advisor=None):
    """Làm tới khi needs_review, paused hoặc failed. Gọi lại để chạy tiếp từ chỗ dừng."""
    spec = run.approved_spec()
    run.data["paused_by"] = run.data["waiting_until"] = None
    run.set("building")
    is_pool = isinstance(agent, WorkerPool)
    use_parallel = is_pool if parallel is None else bool(parallel)
    use_prepack = (is_pool or bool(getattr(agent, "stream", False))) if prepack is None else bool(prepack)
    chosen_mode = mode or run.data.get("mode") or "standard"
    if chosen_mode not in MODES:
        chosen_mode = "standard"
    advisor = lead_advisor if lead_advisor is not None else (lead.advise if chosen_mode == "thorough" else None)
    try:
        _Build(
            run, agent, spec, checks, check_tests, check_proof, install,
            parallel=use_parallel, prepack=use_prepack, mode=chosen_mode, lead_advisor=advisor,
        ).go()
    except _Stop:
        pass


# ── Sửa code của app đã đạt, không đổi đặc tả ───────────────────────────

def start_fix(run, name, note, proof=False):
    """Cất bản đang tốt rồi cho chức năng làm lại phần code. proof: viết test chứng minh trước khi sửa."""
    run.approved_spec()
    if run.tests_changed():
        raise RunError(f"Bài test đã cất của {', '.join(run.tests_changed())} bị thay đổi nên không sửa được")
    saved, good = run.folder / "saved", run.folder / "good" / name
    workspace.remove_tree(good)
    workspace.keep_feature(saved, good, name)
    audit.write(run, "fix", feature=name, decision="requested")
    state = next(f for f in run.data["features"] if f["name"] == name)
    state.update(status="pending", coder_calls=0, repair="", unchecked=None, locked=[], coder_session=None, lead_used=False)
    run.data["fix"] = {"feature": name, "note": note, "data_fix": run.data.get("data_fix", 0)}
    if proof:
        state["tester_calls"] = 0
        state["tester_session"] = None
        run.data["fix"] |= {"proof": "needed", "proof_name": tester.next_proof(run.folder / "tests", name), "tests_hash": state["tests_hash"]}
    run.set("building")


def cancel_fix(run):
    """Bỏ việc sửa. Gọi build sau đó để kiểm tra lại bản giao, không gọi agent."""
    name = run.data["fix"]["feature"]
    _restore_good(run, name)
    audit.write(run, "fix", feature=name, decision="cancelled")
    run.data["outcome"] = f"Đã bỏ việc sửa {name}, giữ bản cũ"
    run.set("building")


def _restore_good(run, name):
    workspace.remove_feature(run.folder / "saved", name)
    workspace.keep_feature(run.folder / "good" / name, run.folder / "saved", name)
    state = next(f for f in run.data["features"] if f["name"] == name)
    state.update(status="done", repair="", unchecked=None, coder_session=None)
    fix = run.data["fix"]
    if fix.get("proof"):  # bản cũ không đạt test này
        tester.drop_proof(run.folder / "tests", name, fix["proof_name"])
        state["tests_hash"] = fix["tests_hash"]
    run.data["data_fix"] = fix.get("data_fix", 0)
    run.data["fix"] = None


def _code(folder, name):
    return {file: (folder / file).read_bytes() for file in workspace.feature_files(folder, name)}


def _tables(folder, name):
    """Các lệnh tạo bảng của chức năng, để biết database cũ còn dùng được không."""
    text = "".join(data.decode("utf-8", "replace") for file, data in sorted(_code(folder, name).items()) if file.startswith("api/src/"))
    return [" ".join(x.split()) for x in re.findall(r"\bCREATE\b[^;`]*", text, re.I)]


def _clone_staging(source_saved, source_app, dest):
    """Tạo bản sao nhẹ từ saved/ để chạy Red-TDD hoặc song song feature mà dùng chung _shared-deps & dist."""
    workspace.remove_tree(dest)
    workspace.backup(source_saved, dest)
    # Tái sử dụng bản build web nếu đã có và còn khớp hash.
    dist_src = source_app / "client/dist"
    if dist_src.is_dir():
        shutil.copytree(dist_src, dest / "client/dist", dirs_exist_ok=True)
        marker = source_app / "client/.dist-hash"
        if marker.is_file():
            shutil.copyfile(marker, dest / "client/.dist-hash")
    # Gắn lại junction node_modules dùng chung nếu có.
    for folder in deps.FOLDERS:
        nm_src = source_app / folder / "node_modules"
        if nm_src.is_junction():
            target = deps._resolved_target(nm_src)
            if target and target.is_dir():
                try:
                    deps._make_junction(dest / folder / "node_modules", target)
                except OSError:
                    pass
    return dest


class _Build:
    def __init__(self, run, agent, spec, checks, check_tests, check_proof, install, *,
                 parallel=False, prepack=False, mode="standard", lead_advisor=None):
        self.run, self.agent, self.spec = run, agent, spec
        self.checks, self.check_tests, self.check_proof, self.install = checks, check_tests, check_proof, install
        self.parallel, self.prepack, self.mode, self.lead_advisor = parallel, prepack, mode, lead_advisor
        self.app, self.saved, self.tests = run.folder / "app", run.folder / "saved", run.folder / "tests"
        self.features = {f["name"]: f for f in linked(spec)}
        self.state_by_name = {f["name"]: f for f in run.data["features"]}
        self.quota_read = False
        self.fresh = False  # thư viện vừa được cài lại và chưa có agent nào chạy sau đó
        self._lock = threading.RLock()

    def done(self):
        with self._lock:
            return [f["name"] for f in self.run.data["features"] if f["status"] == "done"]

    def stop(self, status, reason):
        with self._lock:
            self.run.set(status, scrub(reason)[:500])
        raise _Stop

    def _can_parallel_wave(self, wave):
        if not self.parallel or len(wave) < 2 or self.run.data.get("fix"):
            return False
        if any(self.state_by_name[f["name"]].get("unchecked") for f in wave):
            return False
        ram = available_ram_gb()
        return ram is None or ram >= MIN_FREE_RAM_GB

    def go(self):
        self.prepare()
        ordered = linked(self.spec)
        if self.parallel and not self.run.data.get("fix"):
            for wave in waves(ordered, self.done()):
                if self._can_parallel_wave(wave):
                    self._run_wave_parallel(wave)
                else:
                    for feat in wave:
                        state = self.state_by_name[feat["name"]]
                        if state["status"] != "done":
                            self._run_one_feature(state)
        else:
            for state in self.run.data["features"]:
                if state["status"] == "done":
                    continue
                self._run_one_feature(state)
        self.release()

    def _run_one_feature(self, state):
        self.show(self.done() + [state["name"]])
        can_speculative = (
            self.parallel
            and not self.fixing(state["name"])
            and not state.get("tests_hash")
            and not state["tester_calls"]
            and not state["coder_calls"]
            and not state.get("unchecked")
        )
        if can_speculative:
            self._build_feature_speculative(state)
            return
        if not state.get("tests_hash"):
            self.write_tests(state)
        if self.needs_proof(state["name"]) and not self.write_proof(state):
            return
        self.write_code(state)

    # ── Thư mục app ─────────────────────────────────────────────────────

    def keep_hand_edits(self):
        """App đã giao thì người dùng có thể đã sửa tay. Cất các file đó trước khi đưa app về bản đã lưu."""
        shots.clean(self.app)
        record = self.run.folder / "release.json"
        if not record.exists() or not self.app.is_dir():
            return
        released = json.loads(record.read_text(encoding="utf-8"))
        edited = [name for name, digest in workspace.digests(self.app).items() if released.get(name) != digest]
        if edited:
            number = 1
            while (dest := self.run.folder / "sua-tay" / f"{number:03}").exists():
                number += 1
            workspace.copy_files(self.app, dest, edited)
            print(f"App có {len(edited)} file sửa tay, đã cất vào {dest}. App dùng lại bản đã kiểm tra")
        record.unlink()  # từ đây app do factory và agent thay đổi

    def prepare(self):
        """Đưa app về bản tốt gần nhất, lần đầu thì tạo từ bộ khung và cài thư viện."""
        self.keep_hand_edits()
        if not self.run.data.get("prepared"):
            for folder in (self.app, self.saved):
                workspace.remove_tree(folder)  # lần tạo trước bị ngắt, agent chưa từng chạy ở đây
            workspace.create_app(self.app)
            workspace.backup(self.app, self.saved)
            print("Cài thư viện và kiểm tra bộ khung...", flush=True)
            results = self.checks(self.app)
            if not results[-1].passed:
                self.stop("paused", f"Bộ khung lỗi ở bước {results[-1].name}, chưa gọi agent")
            self.run.data["prepared"] = True
            self.run.save()
        fix = self.run.data.get("fix") or {}
        if fix.get("proof") == "needed":  # bị ngắt khi đang cất test chứng minh
            tester.drop_proof(self.tests, fix["feature"], fix["proof_name"])
        self.verify_tests()
        # Bỏ chức năng làm dở, đã đổi đặc tả hoặc không còn trong đặc tả.
        found = {path.stem for path in [*(self.saved / "api/src/features").glob("*.ts"), *(self.saved / "client/src/parts").glob("*.tsx")]}
        for name in sorted(found - {workspace.SAMPLE, "index", *self.done()}):
            workspace.remove_feature(self.saved, name)
        self.show(self.done())

    def show(self, names, *, app=None, saved=None):
        """Menu và tên app theo đặc tả, rồi đưa cả app về bản đã lưu."""
        app = app or self.app
        saved = saved or self.saved
        (saved / CONTRACT).unlink(missing_ok=True)  # của lần viết code trước
        workspace.set_app_name(saved, self.spec["app_name"])
        write_palette(saved, self.spec.get("color"), self.spec.get("style"))
        workspace.write_nav(saved, [SAMPLE_NAV, *(self.features[name] for name in names)])
        workspace.write_labels(saved, [self.features[name] for name in names])
        workspace.write_relations(saved, [self.features[name] for name in names])
        workspace.restore_locked(app, saved)

    # ── Gọi agent ───────────────────────────────────────────────────────

    def call(self, role, state, prompt, workdir, hidden, version, *, resume_id=None, escalate=False):
        """Gọi agent và ghi lại. Hỗ trợ WorkerPool, live streaming và giữ phiên."""
        with self._lock:
            if not self.quota_read:  # số trước lần gọi đầu, để biết lần đó dùng bao nhiêu
                self.quota_read = True
                audit.write(self.run, "quota", tool=self.agent.tool, quota=self.agent.quota())
            counter = f"{role}_calls"
            state[counter] += 1
            self.fresh = False
            self.run.count_call("antigravity")
            attempt = state[counter]
        label = {"tester": "Agent kiểm thử", "coder": "Agent lập trình"}[role]
        print(f"[{state['name']}] {label}, lần {attempt}...", flush=True)

        tracker = events.LiveTracker(self.run.folder, role=role, feature=state["name"])
        try:
            if isinstance(self.agent, WorkerPool):
                reply = self.agent.run_role(
                    role, prompt, workdir, TIMEOUT, hidden=hidden,
                    resume_id=resume_id, escalate=escalate,
                    on_event=lambda ev, st: tracker.update(ev, st),
                )
            elif _supports_kw(self.agent.run, "on_event"):
                reply = self.agent.run(
                    prompt, workdir, TIMEOUT, hidden=hidden,
                    resume_id=resume_id, on_event=lambda ev, st: tracker.update(ev, st),
                )
            else:
                reply = self.agent.run(prompt, workdir, TIMEOUT, hidden=hidden)
        except ValueError as error:  # chưa gọi model, ví dụ prompt quá dài
            with self._lock:
                state[counter] -= 1
                self.run.data["calls"]["antigravity"] -= 1
            self.stop("paused", str(error))
        finally:
            tracker.clear()

        quota = self.agent.quota()
        with self._lock:
            if reply.session_id:
                state[f"{role}_session"] = reply.session_id
            if role == "coder" and reply.bucket:
                state["coder_bucket"] = reply.bucket
            audit.write(
                self.run, role, feature=state["name"],
                tool=self.agent.tool, model=reply.model or self.agent.model,
                prompt_version=version, attempt=attempt, status=reply.status,
                seconds=reply.seconds, usage=reply.usage, quota=quota,
                reason=None if reply.status == "ok" else reply.text,
            )
            if reply.status in PAUSED:
                state[counter] -= 1
                buckets = getattr(self.agent, "buckets", None) or ("gemini",)
                drained = not waiting.any_bucket_ready(quota, buckets) if len(buckets) > 1 else bool(waiting.empty(quota, buckets))
                self.run.data["paused_by"] = "quota" if reply.status == "error" and drained else reply.status
                self.stop("paused", f"{PAUSED[reply.status]}: {reply.text}")
        return reply

    def record(self, step, state, results, **more):
        passed = results[-1].passed
        with self._lock:
            audit.write(self.run, step, feature=state["name"], checks=[{"name": c.name, "passed": c.passed, "seconds": c.seconds} for c in results],
                        decision="pass" if passed else "fail", reason=None if passed else f"Lỗi ở bước {results[-1].name}", **more)
        print("    " + ("Đạt" if passed else f"Lỗi ở bước {results[-1].name}"), flush=True)
        return passed

    def environment(self, state, check):
        """Lỗi mạng hay lỗi máy không phải do agent. Giữ bài đã làm, lần sau kiểm tra lại trước khi gọi agent."""
        if check and check.name in ENVIRONMENT:
            self.stop("paused", f"Chức năng {state['name']}: máy lỗi ở bước {check.name}, chưa phải lỗi của agent. Xem log: {check.log[-300:]}")

    def verify_tests(self):
        changed = self.run.tests_changed()
        if changed:
            self.stop("paused", f"Bài test đã cất của {', '.join(changed)} bị thay đổi. "
                      + ("Dùng resume --cancel-fix để bỏ việc sửa, rồi " if self.run.data.get("fix") else "Dùng ") + "resume --redo-tests để làm lại")

    # ── Speculative Parallel Tester + Coder cho 1 chức năng ─────────────

    def _build_feature_speculative(self, state, *, app_dir=None, saved_dir=None, done_before=None):
        """Chạy Tester (Red-TDD trên bản staging riêng) SONG SONG với Coder lượt 1 trên app_dir."""
        name = state["name"]
        app_dir = app_dir or self.app
        saved_dir = saved_dir or self.saved
        feature = self.features[name]
        work = self.run.folder / "work" / name
        red_app = self.run.folder / "red-check" / name
        hidden_coder = [self.run.folder / x for x in ("tests", "tests-work", "red-check", "saved", "failed", "work", "app-logs", "good", "sua-tay", "review.json", "ui-review.json", "shots", "lead-work")]

        _clone_staging(saved_dir, app_dir, red_app)
        workspace.remove_tree(work)
        for folder in (saved_dir, app_dir):
            (folder / CONTRACT).write_text(contract(feature), encoding="utf-8", newline="\n")

        def run_tester_branch():
            self.write_tests(state, check_app=red_app)

        def run_coder_first():
            prompt, version = self._coder_prompt(state, app_dir, feature, fix="", attempt=1, resume=False)
            reply = self.call("coder", state, prompt, app_dir, hidden_coder, version)
            locked = workspace.restore_locked(app_dir, saved_dir, name)
            self.verify_tests()
            workspace.remove_tree(work)
            workspace.keep_feature(app_dir, work, name)
            with self._lock:
                state["locked"] = locked
                if reply.status == "timeout":
                    state["repair"] = _repair("Lần trước chạy quá thời gian nên bị dừng giữa chừng. Kiểm tra lại và làm nốt.", locked)
                else:
                    state["unchecked"] = "code"
                self.run.save()
            return reply

        try:
            with ThreadPoolExecutor(max_workers=2) as pool:
                fut_t = pool.submit(run_tester_branch)
                fut_c = pool.submit(run_coder_first)
                err_t = err_c = None
                try:
                    fut_t.result()
                except _Stop as exc:
                    err_t = exc
                try:
                    fut_c.result()
                except _Stop as exc:
                    err_c = exc
        finally:
            workspace.remove_tree(red_app)

        if err_t:
            raise err_t
        if err_c:
            raise err_c

        # Cả Tester (đã pass Red-TDD) và Coder lượt 1 đều đã xong -> vào vòng Green gate & repair nhanh.
        self.write_code(state, app_dir=app_dir, saved_dir=saved_dir, done_before=done_before)

    # ── Chạy song song 1 wave chức năng độc lập (DAG) ───────────────────

    def _run_wave_parallel(self, wave):
        """Chạy tối đa MAX_PARALLEL_FEATURES chức năng độc lập đồng thời trên thư mục riêng, rồi hợp nhất về saved/."""
        base_done = self.done()
        for start_idx in range(0, len(wave), MAX_PARALLEL_FEATURES):
            chunk = wave[start_idx:start_idx + MAX_PARALLEL_FEATURES]
            if len(chunk) == 1:
                self._run_one_feature(self.state_by_name[chunk[0]["name"]])
                continue

            def run_isolated(feat):
                fname = feat["name"]
                state = self.state_by_name[fname]
                if state["status"] == "done":
                    return
                p_root = self.run.folder / "parallel" / fname
                p_saved, p_app = p_root / "saved", p_root / "app"
                workspace.remove_tree(p_root)
                workspace.backup(self.saved, p_saved)
                _clone_staging(p_saved, self.app, p_app)
                try:
                    self.show(base_done + [fname], app=p_app, saved=p_saved)
                    if not state.get("tests_hash") and not state["tester_calls"] and not state["coder_calls"]:
                        self._build_feature_speculative(state, app_dir=p_app, saved_dir=p_saved, done_before=base_done)
                    else:
                        if not state.get("tests_hash"):
                            self.write_tests(state, check_app=p_app)
                        self.write_code(state, app_dir=p_app, saved_dir=p_saved, done_before=base_done)
                    if state["status"] == "done":
                        with self._lock:
                            workspace.keep_feature(p_saved, self.saved, fname)
                finally:
                    workspace.remove_tree(p_root)

            stop_exc = None
            with ThreadPoolExecutor(max_workers=len(chunk)) as pool:
                futs = [pool.submit(run_isolated, feat) for feat in chunk]
                for fut in futs:
                    try:
                        fut.result()
                    except _Stop as exc:
                        stop_exc = stop_exc or exc
            self.show(self.done())
            if stop_exc:
                raise stop_exc
            base_done = self.done()

    # ── Agent kiểm thử ──────────────────────────────────────────────────

    def write_tests(self, state, *, check_app=None, extra_note=""):
        name, problem = state["name"], None
        check_app = check_app or self.app
        feature, folder = self.features[name], self.run.folder / "tests-work" / state["name"]
        hidden = [self.run.folder / x for x in ("app", "saved", "tests", "failed", "work", "app-logs", "good", "sua-tay", "review.json", "ui-review.json", "shots", "red-check", "parallel", "lead-work")]
        if not state["tester_calls"]:
            workspace.remove_tree(folder)  # bài của vòng trước, có thể theo đặc tả cũ
        skip_ui_red = self.mode == "fast"
        while state.get("unchecked") == "tests" or state["tester_calls"] < MAX_TESTER:
            if state.get("unchecked") != "tests":
                tester.prepare_folder(folder, feature)
                use_resume = bool(self.prepack and state.get("tester_session") and problem is not None)
                if self.prepack:
                    prompt = tester.build_prepacked_prompt(feature, folder, problem, resume=use_resume)
                    version = tester.PROMPT_PREPACK
                else:
                    prompt = tester.build_prompt(feature, problem)
                    version = tester.PROMPT
                if extra_note:
                    prompt += f"\n\nGóp ý từ kỹ sư trưởng:\n{extra_note}\n"
                reply = self.call("tester", state, prompt, folder, hidden, version,
                                  resume_id=state.get("tester_session") if use_resume else None)
                if reply.status == "timeout":
                    problem = Check("timeout", False, reply.seconds, "Lần trước chạy quá thời gian, hãy làm gọn hơn")
                    continue
                with self._lock:
                    state["unchecked"] = "tests"
                    self.run.save()
            self.environment(state, self.install(check_app))
            results = _call_check_tests(self.check_tests, check_app, folder, feature, skip_ui_red)
            passed = self.record("test_checks", state, results, attempt=state["tester_calls"])
            self.environment(state, results[-1])
            with self._lock:
                state["unchecked"] = None
                if passed:
                    tester.collect(folder, self.tests, name)
                    state["tests_hash"] = self.run.tests_hash(name)
                    self.run.save()
                    return
                problem = results[-1]
                self.run.save()
        self.fail(state, f"Chức năng {name}: bài test của agent kiểm thử chưa đạt yêu cầu")

    # ── Test chứng minh cho yêu cầu sửa ─────────────────────────────────

    def needs_proof(self, name):
        fix = self.run.data.get("fix") or {}
        return fix.get("feature") == name and fix.get("proof") == "needed"

    def write_proof(self, state):
        """Trả về True nếu đã có test hỏng với code hiện tại. Không có thì giữ bản cũ và không gọi agent lập trình."""
        name, fix, problem = state["name"], self.run.data["fix"], None
        feature, folder, proof = self.features[name], self.run.folder / "tests-work" / name, fix["proof_name"]
        hidden = [self.run.folder / x for x in ("app", "saved", "tests", "failed", "work", "app-logs", "good", "sua-tay", "review.json", "ui-review.json", "shots", "red-check", "parallel", "lead-work")]
        if not state["tester_calls"]:
            workspace.remove_tree(folder)
        workspace.keep_feature(self.run.folder / "good" / name, self.app, name)
        while state.get("unchecked") == "tests" or state["tester_calls"] < MAX_TESTER:
            if state.get("unchecked") != "tests":
                tester.prepare_proof_folder(folder, feature, self.tests)
                reply = self.call("tester", state, tester.build_proof_prompt(feature, proof, fix["note"], problem), folder, hidden, tester.PROOF_PROMPT)
                if reply.status == "timeout":
                    problem = Check("timeout", False, reply.seconds, "Lần trước chạy quá thời gian, hãy làm gọn hơn")
                    continue
                fix["reply"] = scrub(reply.text)[:300]
                state["unchecked"] = "tests"
                self.run.save()
            self.environment(state, self.install(self.app))
            results = self.check_proof(self.app, folder, feature, proof)
            passed = self.record("test_checks", state, results, attempt=state["tester_calls"])
            self.environment(state, results[-1])
            state["unchecked"] = None
            if passed:
                fix["titles"] = tester.proof_titles(folder, name, proof)
                tester.collect_proof(folder, self.tests, name, proof)
                fix["proof"], state["tests_hash"] = "ready", self.run.tests_hash(name)
                self.run.save()
                return True
            problem = results[-1]
            self.run.save()
            if problem.name == "proof_none":
                return self.keep_old(state, f"Chưa sửa {name}, giữ bản cũ. Agent kiểm thử không viết test chứng minh: {fix['reply']}")
        if problem.name == "proof_red":
            return self.keep_old(state, f"Chưa sửa {name}, giữ bản cũ. Test viết theo yêu cầu đạt ngay với code hiện tại, nên chưa thấy lỗi này trong app")
        return self.keep_old(state, f"Chưa sửa {name}, giữ bản cũ. Test chứng minh chưa dùng được sau {MAX_TESTER} lần viết")

    def keep_old(self, state, reason):
        _restore_good(self.run, state["name"])
        audit.write(self.run, "fix", feature=state["name"], decision="kept_old", reason=reason)
        self.run.data["outcome"] = reason
        self.run.save()
        return False

    # ── Agent lập trình ─────────────────────────────────────────────────

    def _coder_prompt(self, state, app_dir, feature, *, fix, attempt, resume):
        repair_text = fix + state.get("repair", "")
        if resume and repair_text:
            return (f"Tiếp tục sửa chức năng `{state['name']}` theo `HOP_DONG.md`." + repair_text
                    + "\n\nChạy `node api/test/all.ts` và sửa đến khi đạt."), PROMPT_PREPACK
        if self.prepack:
            return fill(PROMPT_PREPACK, name=state["name"], context=prepack_coder_context(app_dir, feature), repair=repair_text), PROMPT_PREPACK
        return fill(PROMPT, name=state["name"], repair=repair_text), PROMPT

    def write_code(self, state, *, app_dir=None, saved_dir=None, done_before=None):
        """Bản code sau mỗi lần gọi được giữ trong work/, để bị ngắt thì không mất lần gọi đó."""
        name, work = state["name"], self.run.folder / "work" / state["name"]
        app_dir = app_dir or self.app
        saved_dir = saved_dir or self.saved
        feature = self.features[name]
        hidden = [self.run.folder / x for x in ("tests", "tests-work", "red-check", "parallel", "saved", "failed", "work", "app-logs", "good", "sua-tay", "review.json", "ui-review.json", "shots", "lead-work")]
        fix = self.fixing(name)
        if not state["coder_calls"]:
            workspace.remove_tree(work)
        if work.exists():
            workspace.keep_feature(work, app_dir, name)
        elif fix:
            workspace.keep_feature(self.run.folder / "good" / name, app_dir, name)
        for folder in (saved_dir, app_dir):  # đọc từ file để dòng lệnh gọi agent không quá dài
            (folder / CONTRACT).write_text(contract(feature), encoding="utf-8", newline="\n")

        max_calls = MAX_CODER + (1 if state.get("lead_extra") else 0)
        last_log = ""
        while state.get("unchecked") == "code" or state["coder_calls"] < max_calls:
            if state.get("unchecked") != "code":
                next_attempt = state["coder_calls"] + 1
                is_last = next_attempt >= MAX_CODER
                use_resume = bool(self.prepack and state.get("coder_session") and not is_last and next_attempt > 1)
                prompt, version = self._coder_prompt(state, app_dir, feature, fix=fix, attempt=next_attempt, resume=use_resume)
                reply = self.call(
                    "coder", state, prompt, app_dir, hidden, version,
                    resume_id=state.get("coder_session") if use_resume else None,
                    escalate=is_last,
                )
                locked = workspace.restore_locked(app_dir, saved_dir, name)
                self.verify_tests()
                workspace.remove_tree(work)
                workspace.keep_feature(app_dir, work, name)
                with self._lock:
                    state["locked"] = locked
                    if reply.status == "timeout":
                        state["repair"] = _repair("Lần trước chạy quá thời gian nên bị dừng giữa chừng. Kiểm tra lại và làm nốt.", locked)
                        self.run.save()
                        continue
                    if fix and _code(app_dir, name) == _code(self.run.folder / "good" / name, name):
                        self.keep_old(state, f"Chưa sửa {name}, giữ bản cũ. Agent lập trình không đổi gì trong code: {scrub(reply.text)[:300]}")
                        return
                    state["unchecked"] = "code"
                    self.run.save()
            locked = state["locked"]
            done = [x for x in (done_before if done_before is not None else self.done()) if x != name]
            results = self.checks(app_dir, name, self.tests, done)
            passed = self.record("checks", state, results, attempt=state["coder_calls"], locked=locked,
                                 files_changed=len(workspace.feature_files(app_dir, name)) + len(locked))
            self.environment(state, results[-1])
            with self._lock:
                state["unchecked"] = None
                if passed and not locked:
                    self.fresh = True
                    workspace.keep_feature(app_dir, saved_dir, name)
                    state.update(status="done", repair="")
                    if fix:
                        if _tables(saved_dir, name) != _tables(self.run.folder / "good" / name, name):
                            self.run.data["data_fix"] = self.run.data.get("data_fix", 0) + 1
                        titles = self.run.data["fix"].get("titles")
                        audit.write(self.run, "fix", feature=name, decision="fixed" if titles else "changed", reason="; ".join(titles or []) or None)
                        self.run.data["outcome"] = (f"Đã sửa {name}, có test chứng minh: {'; '.join(titles)}" if titles else
                                                    f"Đã đổi code của {name} nhưng không có test chứng minh, bạn cần tự xem")
                    self.run.save()
                    return
                last = results[-1]
                last_log = scrub(last.log)[-LOG_FOR_AGENT:]
                text = "Mọi bước kiểm tra đã đạt." if passed else (
                    f"Bước `{last.name}` chưa đạt. Phần cuối của log:\n\n```\n{last_log}\n```")
                state["repair"] = _repair(text, locked)
                self.run.save()

            # Lead Advisor tự gỡ kẹt trước khi đánh failed (chỉ chạy tối đa 1 lần cho mỗi chức năng).
            if (state["coder_calls"] >= max_calls and self.lead_advisor
                    and not state.get("lead_used") and not fix):
                with self._lock:
                    state["lead_used"] = True
                    self.run.save()
                print(f"[{name}] Lead Advisor đang phân tích nguyên nhân kẹt...", flush=True)
                advice = self.lead_advisor(self.run, feature, self.agent, last_log=last_log, work_folder=work)
                if advice.action == "fix_code":
                    with self._lock:
                        state["lead_extra"] = True
                        state["repair"] += f"\n\nChẩn đoán từ kỹ sư trưởng: {advice.diagnosis}\nChỉ dẫn sửa: {advice.advice}"
                        max_calls += 1
                        self.run.save()
                elif advice.action == "fix_test":
                    with self._lock:
                        state["tests_hash"] = None
                        state["tester_calls"] = max(0, MAX_TESTER - 1)
                        state["unchecked"] = None
                        self.run.save()
                    # Gỡ code hiện tại sang bản tạm, cho Tester sửa test đúng hợp đồng trên nền saved, rồi kiểm tra lại code đã có.
                    red_app = self.run.folder / "red-check" / f"{name}-lead"
                    _clone_staging(saved_dir, app_dir, red_app)
                    try:
                        self.write_tests(state, check_app=red_app, extra_note=f"{advice.diagnosis}\n{advice.advice}")
                    finally:
                        workspace.remove_tree(red_app)
                    with self._lock:
                        state["unchecked"] = "code"
                        self.run.save()
                else:
                    self.fail(state, f"Chức năng {name} chưa đạt. Lead Advisor đề nghị người xem: {advice.diagnosis}", app_dir=app_dir)
                    return

        self.fail(state, f"Chức năng {name} chưa đạt sau {max_calls} lần. Bản cuối nằm trong failed/{name}", app_dir=app_dir)

    def fixing(self, name):
        """Phần prompt ghi yêu cầu sửa của người dùng, rỗng nếu chức năng đang được làm mới."""
        fix = self.run.data.get("fix")
        if not fix or fix["feature"] != name:
            return ""
        return ("\n\nChức năng đã có sẵn trong thư mục hiện tại và đã đạt mọi bài test. Người dùng yêu cầu sửa điều sau. "
                "Chỉ đổi những gì yêu cầu này cần. Khi yêu cầu trái với hợp đồng thì theo hợp đồng.\n\n"
                f"<yeu_cau_sua>\n{escape(fix['note'])}\n</yeu_cau_sua>"
                + "".join(["\n\nFactory sẽ kiểm tra việc sửa bằng các test sau, hiện đang báo lỗi:\n",
                           *(f"\n- {escape(title)}" for title in fix["titles"])] if fix.get("titles") else []))

    def fail(self, state, reason, *, app_dir=None):
        """Giữ bản hỏng để xem, đưa app về bản tốt gần nhất."""
        name = state["name"]
        app_dir = app_dir or self.app
        if any(not data.startswith(workspace.STUB.encode()) for data in _code(app_dir, name).values()):  # agent kiểm thử lỗi thì chưa có code mới, giữ bản cũ
            workspace.remove_tree(self.run.folder / "failed" / name)
            workspace.keep_feature(app_dir, self.run.folder / "failed" / name, name)
        if self.fixing(name):
            self.keep_old(state, f"Bản sửa của {name} chưa đạt sau {MAX_CODER} lần, đã giữ bản cũ. Bản sửa nằm trong failed/{name}")
            return
        with self._lock:
            state["status"] = "failed"
            if app_dir == self.app:
                self.show(self.done())
        self.stop("failed", reason)

    # ── Bản giao ────────────────────────────────────────────────────────

    def release(self):
        """Bỏ chức năng mẫu, thêm bài test vào app rồi kiểm tra lại toàn bộ."""
        names = self.done()
        self.show(names)
        self.verify_tests()
        workspace.remove_sample(self.app)
        workspace.write_nav(self.app, [self.features[name] for name in names])
        workspace.write_labels(self.app, [self.features[name] for name in names], sample=False)
        place_tests(self.app, self.tests, names)
        print("Kiểm tra bản giao...", flush=True)
        results = self.checks(self.app, fresh=self.fresh)
        if not self.record("release", {"name": None}, results):
            self.stop("paused", f"Từng chức năng đã đạt nhưng bản giao lỗi ở bước {results[-1].name}. Xem app-logs")
        write_json(self.run.folder / "release.json", workspace.digests(self.app))
        self.run.data["fix"] = None
        if output.should_auto_sync(self.run):
            try:
                synced = output.sync_app(self.run, message=f"release: {', '.join(names)}")
                print(f"Đã đồng bộ mã nguồn sạch sang {synced['target']}", flush=True)
            except RunError as error:
                print(f"Chưa đồng bộ được thư mục thành phẩm: {error}", flush=True)
        self.run.set("needs_review", self.run.data.pop("outcome", ""))


def _repair(text, locked):
    if locked:
        text += ("\n\nBạn đã tạo hoặc sửa file ngoài phạm vi, factory đã khôi phục: " + ", ".join(locked[:20])
                 + ". Code của chức năng không được dựa vào các file đó.")
    return ("\n\nBạn đã làm việc này trước đó, code đang nằm trong thư mục hiện tại. " + text
            + "\n\nTìm nguyên nhân rồi sửa code của chức năng. Không sửa test để che lỗi.")
