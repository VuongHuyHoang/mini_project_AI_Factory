"""WorkerPool đa bể hạn mức (Antigravity Gemini + 3P Claude + sẵn sàng cắm Claude Code CLI) kèm Stand-in Auto-Failover."""
import json
from pathlib import Path
import threading
import time

from factory.agents.antigravity import AntigravityAgent, bucket_of, find_agy
from factory.agents.base import AgentResult
from factory.agents.claude_code import ClaudeCodeAgent, find_claude
from factory.state import write_json
from src.runner.base import Reply, RunnerError

CONFIG_DIR = Path.home() / ".ai-factory"
WORKERS_FILE = CONFIG_DIR / "workers.json"
QUOTA_CACHE_FILE = CONFIG_DIR / "quota-cache.json"
QUOTA_TTL = 300        # cache kết quả đọc hạn mức 5 phút cho toàn bộ pool
MIN_REMAINING = 0.05   # dưới 5% thì chủ động né sang bể còn trống
COOLDOWNS = (300, 900, 1800)  # nghỉ 5 → 15 → 30 phút sau khi một bể đụng trần limit

DEFAULT_ROLES = {
    "coder": ["agy-claude", "agy-gemini"],
    "tester": ["agy-gemini", "agy-claude"],
    "reviewer": ["agy-gemini", "agy-claude"],
    "analyst": ["agy-gemini", "agy-claude"],
    "lead": ["agy-opus", "agy-gemini"],
}


def default_workers(agy_command, *, claude_command=None):
    """Tạo bộ worker mặc định khai thác đủ 2 bể Antigravity Pro (gemini-* & 3p-*) và tự ghép Claude Code nếu có."""
    workers = {
        "agy-gemini": AntigravityAgent(agy_command, model="gemini-4-carbon-high", stream=True, name="agy-gemini", sensitive_only=True),
        "agy-claude": AntigravityAgent(agy_command, model="claude-sonnet-5-5-high", stream=True, name="agy-claude", sensitive_only=True),
        "agy-opus": AntigravityAgent(agy_command, model="claude-opus-5-5-high", stream=True, name="agy-opus", sensitive_only=True),
    }
    roles = {k: list(v) for k, v in DEFAULT_ROLES.items()}
    if claude_command:
        workers["claude-pro"] = ClaudeCodeAgent(claude_command, model="sonnet", name="claude-pro")
        roles["coder"].insert(0, "claude-pro")
        roles["tester"].append("claude-pro")
        roles["reviewer"].append("claude-pro")
        roles["lead"].append("claude-pro")
    return workers, roles


def load_config(agy_command=None, *, config_path=WORKERS_FILE, claude_command=None):
    """Nạp cấu hình từ ~/.ai-factory/workers.json nếu người dùng tùy chỉnh, ngược lại dùng mặc định."""
    agy_cmd = list(agy_command) if agy_command else ([find_agy()] if find_agy() else None)
    claude_cmd = list(claude_command) if isinstance(claude_command, (list, tuple)) else ([claude_command] if claude_command else None)
    if not config_path.is_file():
        if not agy_cmd:
            return {}, {}
        return default_workers(agy_cmd, claude_command=claude_cmd)
    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default_workers(agy_cmd, claude_command=claude_cmd) if agy_cmd else ({}, {})

    workers = {}
    for name, spec in (raw.get("workers") or {}).items():
        if not isinstance(spec, dict):
            continue
        kind = spec.get("type")
        if kind == "antigravity":
            cmd = spec.get("command") or agy_cmd
            if cmd:
                cmd_list = list(cmd) if isinstance(cmd, (list, tuple)) else [str(cmd)]
                workers[name] = AntigravityAgent(
                    cmd_list, model=spec.get("model", "gemini-4-carbon-high"),
                    stream=spec.get("stream", True), name=name, sensitive_only=True,
                )
        elif kind == "claude-code":
            cmd = spec.get("command") or claude_cmd or ([find_claude()] if find_claude() else None)
            if cmd:
                cmd_list = list(cmd) if isinstance(cmd, (list, tuple)) else [str(cmd)]
                workers[name] = ClaudeCodeAgent(
                    cmd_list, model=spec.get("model", "sonnet"),
                    name=name, config_dir=spec.get("config_dir"),
                )
    roles = {role: [n for n in names if n in workers] for role, names in (raw.get("roles") or DEFAULT_ROLES).items()}
    return workers, roles


class WorkerPool:
    """Điều phối nhiều worker/bể hạn mức với cache quota 5 phút, cooldown và Stand-in Auto-Failover."""

    def __init__(self, workers, roles=None, *, cache_file=QUOTA_CACHE_FILE, now=time.time):
        self.workers = dict(workers)
        self.roles = {k: [n for n in v if n in self.workers] for k, v in (roles or DEFAULT_ROLES).items()}
        self.cache_file = Path(cache_file) if cache_file else None
        self._now = now
        self._lock = threading.RLock()
        self._quota_cache = {}  # tool -> (timestamp, list[dict])
        self._cooldowns = {}    # bucket -> (until_ts, strikes)
        self.last_worker = None
        first = next(iter(self.workers.values()), None)
        self.tool = first.tool if first else "antigravity"
        self.model = first.model if first else ""

    @property
    def buckets(self):
        return tuple(dict.fromkeys(getattr(w, "bucket", "gemini") for w in self.workers.values()))

    @property
    def supports_stream(self):
        return any(getattr(w, "stream", False) or isinstance(w, ClaudeCodeAgent) for w in self.workers.values())

    def _read_quota_for(self, worker, *, force=False):
        key = (worker.tool, getattr(worker, "config_dir", ""))
        now = self._now()
        with self._lock:
            cached = self._quota_cache.get(key)
            if not force and cached and now - cached[0] < QUOTA_TTL:
                return cached[1]
        data = worker.quota()
        with self._lock:
            self._quota_cache[key] = (now, data)
            if self.cache_file and data is not None:
                try:
                    self.cache_file.parent.mkdir(parents=True, exist_ok=True)
                    write_json(self.cache_file, {"at": now, "buckets": data})
                except OSError:
                    pass
        return data

    def quota(self, *, force=False):
        """Tổng hợp toàn bộ bucket hạn mức từ các tool có trong pool."""
        seen, merged = set(), []
        for worker in self.workers.values():
            key = (worker.tool, getattr(worker, "config_dir", ""))
            if key in seen:
                continue
            seen.add(key)
            data = self._read_quota_for(worker, force=force)
            if data:
                merged.extend(data)
        return merged or None

    def mark_quota_hit(self, worker):
        """Đánh dấu bể hạn mức vừa chạm trần: tạm nghỉ theo bậc 5 → 15 → 30 phút và xóa cache quota."""
        bucket = getattr(worker, "bucket", worker.name)
        now = self._now()
        with self._lock:
            _, strikes = self._cooldowns.get(bucket, (0, 0))
            delay = COOLDOWNS[min(strikes, len(COOLDOWNS) - 1)]
            self._cooldowns[bucket] = (now + delay, strikes + 1)
            self._quota_cache.pop((worker.tool, getattr(worker, "config_dir", "")), None)

    def clear_cooldown(self, worker):
        bucket = getattr(worker, "bucket", worker.name)
        with self._lock:
            self._cooldowns.pop(bucket, None)

    def bucket_remaining(self, worker):
        """Phần trăm tối thiểu còn lại trong bể hạn mức của worker (0..1), hoặc None nếu không đo được."""
        bucket = getattr(worker, "bucket", "")
        data = self._read_quota_for(worker)
        if not data or not bucket:
            return None
        vals = [q["remaining"] for q in data if q["id"].startswith(bucket) and isinstance(q.get("remaining"), (int, float))]
        return min(vals) if vals else None

    def has_room(self, worker):
        bucket = getattr(worker, "bucket", worker.name)
        now = self._now()
        with self._lock:
            until, _ = self._cooldowns.get(bucket, (0, 0))
            if until > now:
                return False
        rem = self.bucket_remaining(worker)
        return rem is None or rem > MIN_REMAINING

    def candidates(self, role, *, exclude_worker=None, exclude_bucket=None, escalate=False):
        """Danh sách worker theo thứ tự ưu tiên cho vai trò, tôn trọng cross-model (né exclude_bucket) và leo thang."""
        names = list(self.roles.get(role) or self.workers.keys())
        if escalate and len(names) > 1:
            # Leo thang: đẩy phương án dự phòng / model khác lên trước để phá điểm mù.
            names = names[1:] + names[:1]
        preferred, fallback = [], []
        for name in names:
            w = self.workers.get(name)
            if not w:
                continue
            same = (exclude_worker and name == exclude_worker) or (exclude_bucket and getattr(w, "bucket", None) == exclude_bucket)
            (fallback if same else preferred).append(w)
        return preferred + fallback

    def pick(self, role, *, exclude_worker=None, exclude_bucket=None, escalate=False):
        ordered = self.candidates(role, exclude_worker=exclude_worker, exclude_bucket=exclude_bucket, escalate=escalate)
        for worker in ordered:
            if self.has_room(worker):
                return worker
        return None

    def run_role(self, role, prompt, workdir, timeout=600, *, hidden=(), resume_id=None, read_only=False,
                 json_schema=None, on_event=None, stall_timeout=None, exclude_worker=None, exclude_bucket=None, escalate=False):
        """Chạy 1 bước theo vai trò với Stand-in Auto-Failover ngay lập tức khi một bể chạm trần hạn mức."""
        ordered = self.candidates(role, exclude_worker=exclude_worker, exclude_bucket=exclude_bucket, escalate=escalate)
        available = [w for w in ordered if self.has_room(w)]
        if not available:
            return AgentResult("quota", f"Tất cả bể hạn mức cho vai trò {role} đều đã hết hoặc đang nghỉ chờ hồi",
                               model=ordered[0].model if ordered else "", worker=ordered[0].name if ordered else "")

        last_reply = None
        for idx, worker in enumerate(available):
            # Chỉ giữ session_id cho worker đầu tiên; khi đổi sang stand-in phải mở phiên mới trên cùng workdir.
            sid = resume_id if idx == 0 else None
            reply = worker.run(
                prompt, workdir, timeout, hidden=hidden,
                resume_id=sid, read_only=read_only, json_schema=json_schema,
                on_event=on_event, stall_timeout=stall_timeout,
            )
            self.last_worker = worker
            self.tool, self.model = worker.tool, worker.model
            if reply.status == "ok":
                self.clear_cooldown(worker)
                return reply
            if reply.status == "quota" or (reply.status == "error" and (self.bucket_remaining(worker) or 1.0) <= MIN_REMAINING):
                self.mark_quota_hit(worker)
                last_reply = reply
                continue
            return reply
        return last_reply or AgentResult("quota", "Hết hạn mức ở mọi tài khoản dự phòng")

    def run(self, prompt, workdir, timeout=600, hidden=(), *, role="coder", **kwargs):
        """Tương thích trực tiếp với interface CodingAgent truyền thống."""
        return self.run_role(role, prompt, workdir, timeout, hidden=hidden, **kwargs)


class CliTextRunner:
    """Bọc WorkerPool (chế độ chỉ đọc --mode plan) theo interface `src.runner.base` cho Analyst / Architect / Reviewer."""

    def __init__(self, pool, workdir, *, role="analyst", json_schema=None, timeout=180, exclude_bucket=None):
        self.pool = pool
        self.workdir = Path(workdir)
        self.role = role
        self.json_schema = json_schema
        self.timeout = timeout
        self.exclude_bucket = exclude_bucket
        picked = pool.pick(role, exclude_bucket=exclude_bucket) or next(iter(pool.workers.values()))
        self.tool = picked.tool
        self.model = picked.model

    def generate(self, prompt):
        self.workdir.mkdir(parents=True, exist_ok=True)
        reply = self.pool.run_role(
            self.role, prompt, self.workdir, self.timeout,
            read_only=True, json_schema=self.json_schema, exclude_bucket=self.exclude_bucket,
        )
        self.tool = self.pool.tool
        self.model = reply.model or self.pool.model
        if reply.status != "ok":
            raise RunnerError(reply.text or f"CLI trả về trạng thái {reply.status}")
        usage = reply.usage or {}
        in_tok = usage.get("input_tokens")
        out_tok = usage.get("output_tokens")
        if out_tok is None and isinstance(usage.get("total_tokens"), int):
            out_tok = usage["total_tokens"]
        return Reply(reply.text, in_tok, out_tok)
