"""Điều phối: với từng chức năng, viết test, viết code, kiểm tra, sửa có giới hạn. Chỉ build và test mới quyết định đạt."""
import json
import re

from factory import audit, shots, tester, waiting, workspace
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
CONTRACT = "HOP_DONG.md"  # có trong app khi agent lập trình làm việc, bị khóa như các file của bộ khung
SAMPLE_NAV = {"name": workspace.SAMPLE, "title": "Ghi chú", "description": "Chức năng mẫu"}
ENVIRONMENT = ("install", "install_e2e", "test_env")  # bước lỗi vì mạng hoặc máy, không phải vì bài của agent
PAUSED = {"quota": "Hết hạn mức", "error": "Agent báo lỗi", "unsafe": "Không an toàn"}


class _Stop(Exception):
    """Trạng thái đã được ghi, dừng lại ở đây."""


def build(run, agent, *, checks=run_checks, check_tests=tester.check_tests, check_proof=tester.check_proof, install=install):
    """Làm tới khi needs_review, paused hoặc failed. Gọi lại để chạy tiếp từ chỗ dừng."""
    spec = run.approved_spec()
    run.data["paused_by"] = run.data["waiting_until"] = None
    run.set("building")
    try:
        _Build(run, agent, spec, checks, check_tests, check_proof, install).go()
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
    state.update(status="pending", coder_calls=0, repair="", unchecked=None, locked=[])
    run.data["fix"] = {"feature": name, "note": note, "data_fix": run.data.get("data_fix", 0)}
    if proof:
        state["tester_calls"] = 0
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
    state.update(status="done", repair="", unchecked=None)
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


class _Build:
    def __init__(self, run, agent, spec, checks, check_tests, check_proof, install):
        self.run, self.agent, self.spec = run, agent, spec
        self.checks, self.check_tests, self.check_proof, self.install = checks, check_tests, check_proof, install
        self.app, self.saved, self.tests = run.folder / "app", run.folder / "saved", run.folder / "tests"
        self.features = {f["name"]: f for f in linked(spec)}
        self.quota_read = False
        self.fresh = False  # thư viện vừa được cài lại và chưa có agent nào chạy sau đó

    def done(self):
        return [f["name"] for f in self.run.data["features"] if f["status"] == "done"]

    def stop(self, status, reason):
        self.run.set(status, scrub(reason)[:500])
        raise _Stop

    def go(self):
        self.prepare()
        for state in self.run.data["features"]:
            if state["status"] == "done":
                continue
            self.show(self.done() + [state["name"]])
            if not state.get("tests_hash"):
                self.write_tests(state)
            if self.needs_proof(state["name"]) and not self.write_proof(state):
                continue
            self.write_code(state)
        self.release()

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

    def show(self, names):
        """Menu và tên app theo đặc tả, rồi đưa cả app về bản đã lưu."""
        (self.saved / CONTRACT).unlink(missing_ok=True)  # của lần viết code trước
        workspace.set_app_name(self.saved, self.spec["app_name"])
        write_palette(self.saved, self.spec.get("color"), self.spec.get("style"))
        workspace.write_nav(self.saved, [SAMPLE_NAV, *(self.features[name] for name in names)])
        workspace.write_labels(self.saved, [self.features[name] for name in names])
        workspace.write_relations(self.saved, [self.features[name] for name in names])
        workspace.restore_locked(self.app, self.saved)

    # ── Gọi agent ───────────────────────────────────────────────────────

    def call(self, role, state, prompt, workdir, hidden, version):
        """Gọi agent và ghi lại. Hết hạn mức hoặc lỗi lạ thì tạm dừng, không tính là một lần làm."""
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
        try:
            reply = self.agent.run(prompt, workdir, TIMEOUT, hidden=hidden)
        except ValueError as error:  # chưa gọi model, ví dụ prompt quá dài
            state[counter] -= 1
            self.run.data["calls"]["antigravity"] -= 1
            self.stop("paused", str(error))
        audit.write(self.run, role, feature=state["name"], tool=self.agent.tool, model=self.agent.model, prompt_version=version,
                    attempt=attempt, status=reply.status, seconds=reply.seconds, usage=reply.usage, quota=(quota := self.agent.quota()),
                    reason=None if reply.status == "ok" else reply.text)
        if reply.status in PAUSED:
            state[counter] -= 1
            # Thông báo lỗi có thể không nói tới hạn mức, nên xem cả số còn lại.
            self.run.data["paused_by"] = "quota" if reply.status == "error" and waiting.empty(quota) else reply.status
            self.stop("paused", f"{PAUSED[reply.status]}: {reply.text}")
        return reply

    def record(self, step, state, results, **more):
        passed = results[-1].passed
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

    # ── Agent kiểm thử ──────────────────────────────────────────────────

    def write_tests(self, state):
        name, problem = state["name"], None
        feature, folder = self.features[name], self.run.folder / "tests-work" / state["name"]
        hidden = [self.run.folder / x for x in ("app", "saved", "tests", "failed", "work", "app-logs", "good", "sua-tay", "review.json", "ui-review.json", "shots")]
        if not state["tester_calls"]:
            workspace.remove_tree(folder)  # bài của vòng trước, có thể theo đặc tả cũ
        while state.get("unchecked") == "tests" or state["tester_calls"] < MAX_TESTER:
            if state.get("unchecked") != "tests":
                tester.prepare_folder(folder, feature)
                reply = self.call("tester", state, tester.build_prompt(feature, problem), folder, hidden, tester.PROMPT)
                if reply.status == "timeout":
                    problem = Check("timeout", False, reply.seconds, "Lần trước chạy quá thời gian, hãy làm gọn hơn")
                    continue
                state["unchecked"] = "tests"
                self.run.save()
            self.environment(state, self.install(self.app))
            results = self.check_tests(self.app, folder, feature)
            passed = self.record("test_checks", state, results, attempt=state["tester_calls"])
            self.environment(state, results[-1])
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
        hidden = [self.run.folder / x for x in ("app", "saved", "tests", "failed", "work", "app-logs", "good", "sua-tay", "review.json", "ui-review.json", "shots")]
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

    def write_code(self, state):
        """Bản code sau mỗi lần gọi được giữ trong work/, để bị ngắt thì không mất lần gọi đó."""
        name, work = state["name"], self.run.folder / "work" / state["name"]
        hidden = [self.run.folder / x for x in ("tests", "tests-work", "saved", "failed", "work", "app-logs", "good", "sua-tay", "review.json", "ui-review.json", "shots")]
        fix = self.fixing(name)
        if not state["coder_calls"]:
            workspace.remove_tree(work)
        if work.exists():
            workspace.keep_feature(work, self.app, name)
        elif fix:
            workspace.keep_feature(self.run.folder / "good" / name, self.app, name)
        for folder in (self.saved, self.app):  # đọc từ file để dòng lệnh gọi agent không quá dài
            (folder / CONTRACT).write_text(contract(self.features[name]), encoding="utf-8", newline="\n")
        while state.get("unchecked") == "code" or state["coder_calls"] < MAX_CODER:
            if state.get("unchecked") != "code":
                prompt = fill(PROMPT, name=name, repair=fix + state.get("repair", ""))
                reply = self.call("coder", state, prompt, self.app, hidden, PROMPT)
                state["locked"] = workspace.restore_locked(self.app, self.saved, name)
                self.verify_tests()
                workspace.remove_tree(work)
                workspace.keep_feature(self.app, work, name)
                if reply.status == "timeout":
                    state["repair"] = _repair("Lần trước chạy quá thời gian nên bị dừng giữa chừng. Kiểm tra lại và làm nốt.", state["locked"])
                    self.run.save()
                    continue
                if fix and _code(self.app, name) == _code(self.run.folder / "good" / name, name):
                    self.keep_old(state, f"Chưa sửa {name}, giữ bản cũ. Agent lập trình không đổi gì trong code: {scrub(reply.text)[:300]}")
                    return
                state["unchecked"] = "code"
                self.run.save()
            locked, done = state["locked"], [x for x in self.done() if x != name]
            results = self.checks(self.app, name, self.tests, done)
            passed = self.record("checks", state, results, attempt=state["coder_calls"], locked=locked,
                                 files_changed=len(workspace.feature_files(self.app, name)) + len(locked))
            self.environment(state, results[-1])
            state["unchecked"] = None
            if passed and not locked:
                self.fresh = True
                workspace.keep_feature(self.app, self.saved, name)
                state.update(status="done", repair="")
                if fix:
                    if _tables(self.saved, name) != _tables(self.run.folder / "good" / name, name):
                        self.run.data["data_fix"] = self.run.data.get("data_fix", 0) + 1
                    titles = self.run.data["fix"].get("titles")
                    audit.write(self.run, "fix", feature=name, decision="fixed" if titles else "changed", reason="; ".join(titles or []) or None)
                    self.run.data["outcome"] = (f"Đã sửa {name}, có test chứng minh: {'; '.join(titles)}" if titles else
                                                f"Đã đổi code của {name} nhưng không có test chứng minh, bạn cần tự xem")
                self.run.save()
                return
            last = results[-1]
            text = "Mọi bước kiểm tra đã đạt." if passed else (
                f"Bước `{last.name}` chưa đạt. Phần cuối của log:\n\n```\n{scrub(last.log)[-LOG_FOR_AGENT:]}\n```")
            state["repair"] = _repair(text, locked)
            self.run.save()
        self.fail(state, f"Chức năng {name} chưa đạt sau {MAX_CODER} lần. Bản cuối nằm trong failed/{name}")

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

    def fail(self, state, reason):
        """Giữ bản hỏng để xem, đưa app về bản tốt gần nhất."""
        name = state["name"]
        if any(not data.startswith(workspace.STUB.encode()) for data in _code(self.app, name).values()):  # agent kiểm thử lỗi thì chưa có code mới, giữ bản cũ
            workspace.remove_tree(self.run.folder / "failed" / name)
            workspace.keep_feature(self.app, self.run.folder / "failed" / name, name)
        if self.fixing(name):
            self.keep_old(state, f"Bản sửa của {name} chưa đạt sau {MAX_CODER} lần, đã giữ bản cũ. Bản sửa nằm trong failed/{name}")
            return
        state["status"] = "failed"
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
        self.run.set("needs_review", self.run.data.pop("outcome", ""))


def _repair(text, locked):
    if locked:
        text += ("\n\nBạn đã tạo hoặc sửa file ngoài phạm vi, factory đã khôi phục: " + ", ".join(locked[:20])
                 + ". Code của chức năng không được dựa vào các file đó.")
    return ("\n\nBạn đã làm việc này trước đó, code đang nằm trong thư mục hiện tại. " + text
            + "\n\nTìm nguyên nhân rồi sửa code của chức năng. Không sửa test để che lỗi.")
