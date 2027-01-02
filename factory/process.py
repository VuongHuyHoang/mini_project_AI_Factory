"""Chạy chương trình bên ngoài: không truyền API key, có timeout, dừng được mọi tiến trình con (Windows)."""
import ctypes
import os
import subprocess
import tempfile
import threading
import time
from contextlib import contextmanager
from ctypes import wintypes
from dataclasses import dataclass

# Gồm cả các biến khiến công cụ chuyển sang API tính phí theo token (Google Cloud, Anthropic, OpenAI...).
SECRET_WORDS = ("KEY", "TOKEN", "SECRET", "PASSWORD", "CREDENTIAL", "VERTEX", "GOOGLE_CLOUD", "DATABASE_URL", "ANTHROPIC_BASE_URL", "OPENAI_BASE_URL")


def clean_env(env):
    """Bỏ các biến môi trường có thể chứa API key, mật khẩu hoặc gây phát sinh phí."""
    return {k: v for k, v in env.items()
            if not k.upper().endswith("_PAT") and not any(word in k.upper() for word in SECRET_WORDS)}


@dataclass
class Finished:
    code: int | None  # None nếu chạy quá thời gian hoặc bị ngắt do treo
    stdout: str
    stderr: str
    stalled: bool = False


class _BasicLimits(ctypes.Structure):
    _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD)]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [("BasicLimitInformation", _BasicLimits), ("IoInfo", ctypes.c_uint64 * 6),
                ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]


class _Job:
    """Job Object của Windows: đóng job thì mọi tiến trình trong đó bị dừng, kể cả khi tiến trình cha đã thoát."""

    def __init__(self):
        self.api = ctypes.WinDLL("kernel32", use_last_error=True)
        self.api.CreateJobObjectW.restype = wintypes.HANDLE
        self.api.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
        self.api.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
        self.api.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        self.api.CloseHandle.argtypes = [wintypes.HANDLE]
        self.handle = self.api.CreateJobObjectW(None, None)
        limits = _ExtendedLimits()
        limits.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        self._check(self.handle and self.api.SetInformationJobObject(
            self.handle, 9, ctypes.byref(limits), ctypes.sizeof(limits)))  # 9: ExtendedLimitInformation

    def _check(self, ok):
        if not ok:
            raise ctypes.WinError(ctypes.get_last_error())

    def add(self, process):
        self._check(self.api.AssignProcessToJobObject(self.handle, int(process._handle)))

    def close(self):
        self.api.CloseHandle(self.handle)


@contextmanager
def _started(args, out, err, cwd, env, stdin=subprocess.DEVNULL):
    """Mở chương trình trong một job. Rời khối with thì mọi tiến trình con đều dừng."""
    job = _Job()
    try:
        process = subprocess.Popen(args, cwd=cwd, env=clean_env(os.environ) | (env or {}), stdin=stdin,
                                   stdout=out, stderr=err)
        try:
            job.add(process)
        except BaseException:
            process.kill()
            raise
        yield process
    finally:
        job.close()
    process.wait(10)


def run(args, timeout, cwd=None, env=None):
    """Chạy và đợi tối đa timeout giây. Khi hàm trả về, không còn tiến trình con nào. OSError nếu không mở được.

    env là các biến thêm vào. Output ghi ra file tạm thay vì pipe, để tiến trình con còn sót không làm treo việc đọc.
    """
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        with _started(args, out, err, cwd, env) as process:
            try:
                code = process.wait(timeout)
            except subprocess.TimeoutExpired:
                code = None
        texts = []
        for file in (out, err):
            file.seek(0)
            texts.append(file.read().decode("utf-8", "replace").replace("\r\n", "\n"))
    return Finished(code, *texts)


def run_stream(args, timeout, *, cwd=None, env=None, stdin_text=None, on_line=None, stall_timeout=None):
    """Chạy chương trình có luồng stdout theo từng dòng (NDJSON), hỗ trợ stdin và phát hiện treo sớm (stall_timeout).

    Vẫn bọc trong Windows Job Object nên khi dừng/quá giờ/treo, mọi tiến trình con đều bị kết thúc sạch.
    """
    stdout_lines, stderr_chunks = [], []
    last_activity = [time.monotonic()]
    lock = threading.Lock()

    def touch():
        with lock:
            last_activity[0] = time.monotonic()

    def read_stdout(pipe):
        try:
            for raw in iter(pipe.readline, b""):
                text = raw.decode("utf-8", "replace").replace("\r\n", "\n")
                touch()
                stdout_lines.append(text)
                if on_line:
                    try:
                        on_line(text.rstrip("\n"))
                    except Exception:
                        pass
        except OSError:
            pass
        finally:
            try:
                pipe.close()
            except OSError:
                pass

    def read_stderr(pipe):
        try:
            for raw in iter(pipe.readline, b""):
                touch()
                stderr_chunks.append(raw.decode("utf-8", "replace").replace("\r\n", "\n"))
        except OSError:
            pass
        finally:
            try:
                pipe.close()
            except OSError:
                pass

    stdin_mode = subprocess.PIPE if stdin_text is not None else subprocess.DEVNULL
    code, stalled = None, False
    with _started(args, subprocess.PIPE, subprocess.PIPE, cwd, env, stdin=stdin_mode) as proc:
        if stdin_text is not None and proc.stdin:
            try:
                proc.stdin.write(stdin_text.encode("utf-8"))
                proc.stdin.flush()
            except OSError:
                pass
            finally:
                try:
                    proc.stdin.close()
                except OSError:
                    pass
        t_out = threading.Thread(target=read_stdout, args=(proc.stdout,), daemon=True)
        t_err = threading.Thread(target=read_stderr, args=(proc.stderr,), daemon=True)
        t_out.start()
        t_err.start()
        deadline = time.monotonic() + timeout
        while True:
            ret = proc.poll()
            if ret is not None:
                code = ret
                break
            now = time.monotonic()
            if now >= deadline:
                code = None
                break
            with lock:
                quiet = now - last_activity[0]
            if stall_timeout and quiet >= stall_timeout:
                code = None
                stalled = True
                break
            time.sleep(0.1)
    # Rời khối with là job.close() đã dừng mọi tiến trình con -> pipe tự đóng ngay.
    t_out.join(5)
    t_err.join(5)
    return Finished(code, "".join(stdout_lines), "".join(stderr_chunks), stalled=stalled)


def foreground(args, env=None):
    """Chạy và hiện output ra màn hình tới khi chương trình tự dừng hoặc người dùng bấm Ctrl+C."""
    with _started(args, None, None, None, env) as process:
        try:
            return process.wait()
        except KeyboardInterrupt:
            return 0


@contextmanager
def background(args, *, log, cwd=None, env=None):
    """Chạy nền trong khối with, ghi mọi output vào file log."""
    with open(log, "wb") as out, _started(args, out, subprocess.STDOUT, cwd, env) as process:
        yield process
