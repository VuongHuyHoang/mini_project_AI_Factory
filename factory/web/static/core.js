// Phần chung của trang mới và trang cũ: gọi máy chủ, xem trước rồi mới chạy, nhận dữ liệu mới và vẽ lại mà không mất con trỏ.
import { clearDraft, h, STATE, waitOn } from "./dom.js";
import { confirmDialog } from "./dialogs.js";
import { triedCount } from "./run.js";

export async function call(path, body) {
  const options = body ? { method: "POST", headers: { "content-type": "application/json", "x-factory": "1" }, body: JSON.stringify(body) } : undefined;
  let reply;
  try {
    reply = await fetch(path, options);
  } catch {
    throw new Error("Mất kết nối với factory. Kiểm tra cửa sổ đang chạy python -m factory.web");
  }
  const data = await reply.json();
  if (!reply.ok) throw new Error(data.error);
  return data;
}

const canNotify = "Notification" in window;

/** ui: ask, photo, say, hush, route, draw, refresh, started, accepted, hiddenText và các hàm riêng của từng trang. */
export function createCore(ui) {
  let before = null, sending = null, busy = false;

  const ctx = {
    state: null,
    run: null,
    statsData: null,
    doctorData: null,
    storageData: null,
    quotaNow: null,
    techOpen: false,
    tryTab: "checks",
    compareVersion: null,
    previewDark: false,
    size: "dien-thoai",
    picked: new Set(),
    sysSelected: new Set(),
    sseOn: false,
    call,
    busy: () => busy,
    runningJobs: () => (ctx.state?.jobs ?? (ctx.state?.job ? [ctx.state.job] : [])).filter((j) => j?.running),
    fullBusy: () => ctx.runningJobs().length >= 2,
    working: (id) => {
      const active = ctx.runningJobs();
      if (id) return active.some((j) => j.run_id === id) || active.length >= 2;
      if (ctx.run && active.some((j) => j.run_id === ctx.run.id)) return true;
      return active.length >= 2;
    },
    confirm: (title, text, yes, danger) => confirmDialog(ui.ask, title, text, yes, danger),
    act, launch, quick, accept, sendNote, openApp, openFolder, hideApp, notifyButton, readQuota, loadStats, loadSystem, runSystemAction, settle, notify,
    ...ui,
  };
  const { say, draw } = ctx;

  async function act(work) {
    if (busy) return false;
    busy = true;
    document.body.toggleAttribute("aria-busy", true);
    try {
      await work();
      return true;
    } catch (error) {
      say(error.message);
      return false;
    } finally {
      busy = false;
      document.body.removeAttribute("aria-busy");
      await ctx.refresh();
    }
  }

  async function launch(command, options, title, yes, draftKey) {
    if (["approve", "resume", "fix"].includes(command) && !options["cancel-fix"] && !ctx.run.mock && waitOn()) options = { ...options, wait: true };
    const id = command === "new" ? null : ctx.run.id;
    const name = ctx.run?.name, version = ctx.run?.version, from = location.hash;
    let seen;
    say("Đang xem trước số lần gọi...");
    if (!(await act(async () => { seen = await call("/api/preview", { command, run_id: id, options }); }))) return;
    ctx.hush();
    if (location.hash !== from) return;
    if (id && ctx.run?.version !== version) return say("Mô tả app vừa thay đổi. Hãy đọc lại trước khi chạy.");
    if (!(await ctx.confirm(title, [id && `App: ${name}`, seen.text, seen.quota].filter(Boolean).join("\n"), yes))) return;
    await act(async () => {
      const started = await call("/api/start", { command, run_id: id, options, confirm: seen.confirm });
      sending = { id: started.id, draftKey };
      ctx.picked.clear();
      ctx.started(id, options);
    });
  }

  function quick(id, command, options, done) {
    return act(async () => {
      await call("/api/quick", { command, run_id: id, options });
      if (done) say(done);
    });
  }

  async function accept() {
    const { id, name } = ctx.run, { done, total } = triedCount(ctx.run);
    if (await ctx.confirm("Duyệt app này?", `App: ${name}\nBạn đã đánh dấu ${done} trên ${total} việc cần thử.\nSau khi duyệt bạn vẫn mở app, tải ZIP và yêu cầu sửa được.`, "Duyệt app")) {
      ctx.accepting?.(); // trang có thể lùi khung ra trước để thấy thẻ sang cột mới
      if (await quick(id, "accept", {}, "Đã duyệt app")) ctx.accepted(id);
    }
  }

  async function sendNote(key, command, options, title, yes) {
    const box = document.getElementById(key);
    const note = (box?.value ?? "").trim();
    if (!note) { say("Hãy viết nội dung cần sửa trước."); return box?.focus(); }
    await launch(command, options(note), title, yes, key);
  }

  function openApp(id) {
    const page = window.open("", "_blank");
    if (page) page.opener = null;
    say("Đang mở app, đợi vài giây...");
    return act(async () => {
      try {
        const { url } = await call("/api/try", { run_id: id });
        if (page) page.location = url;
        say(page ? "App đã mở ở thẻ mới" : "App đã sẵn sàng. Bấm Mở app lần nữa để vào");
      } catch (error) {
        page?.close();
        throw error;
      }
    });
  }

  function openFolder(id) {
    return act(async () => {
      await call("/api/open-folder", { run_id: id });
      say("Đã mở thư mục app");
    });
  }

  function hideApp() {
    const { id, hidden } = ctx.run;
    return act(async () => {
      await call("/api/mark", { run_id: id, hidden: !hidden });
      say(hidden ? "App đã hiện lại" : ctx.hiddenText);
    });
  }

  function readQuota() {
    return act(async () => {
      say("Đang đọc hạn mức Antigravity...");
      ctx.quotaNow = await call("/api/quota", {});
      say(Object.keys(ctx.quotaNow.left).length ? "Đã cập nhật hạn mức" : "Không đọc được hạn mức Antigravity");
    });
  }

  async function loadStats(force = false) {
    if (!force && ctx.statsData) return;
    try {
      ctx.statsData = await call("/api/stats");
      draw(true);
    } catch (error) {
      say(error.message);
    }
  }

  async function loadSystem(force = false) {
    const jobs = [];
    if (force || !ctx.doctorData) {
      jobs.push(call("/api/system/doctor").then((d) => { ctx.doctorData = d; draw(true); }).catch((e) => say(e.message)));
    }
    if (force || !ctx.storageData) {
      jobs.push(call("/api/system/storage").then((s) => { ctx.storageData = s; draw(true); }).catch((e) => say(e.message)));
    }
    await Promise.all(jobs);
  }

  async function runSystemAction(action, runIds) {
    let seen;
    if (!(await act(async () => { seen = await call("/api/system/preview", { action, run_ids: runIds }); }))) return;
    const title = action === "clean" ? "Dọn bộ nhớ đệm?" : "Xóa vĩnh viễn các mục đã chọn?";
    const yes = action === "clean" ? "Dọn bộ đệm" : "Xóa vĩnh viễn";
    if (!(await ctx.confirm(title, seen.text, yes, action === "delete"))) return;
    await act(async () => {
      const res = await call(`/api/system/${action}`, { run_ids: runIds, confirm: seen.confirm });
      ctx.sysSelected.clear();
      ctx.storageData = null;
      ctx.statsData = null;
      say(action === "clean" ? `Đã dọn bộ đệm, giải phóng ${res.freed_text}` : `Đã xóa ${res.deleted.length} mục, giải phóng ${res.freed_text}`);
      await loadSystem(true);
    });
  }

  /** Việc vừa gửi đã xong thì bỏ nháp của nó. */
  function settle(job) {
    if (!sending || job?.id !== sending.id || job.running) return;
    if (job.code === 0 && sending.draftKey) clearDraft(sending.draftKey);
    sending = null;
  }

  /** Báo ở góc màn hình khi một app làm xong mà người dùng đang ở cửa sổ khác. */
  function notify() {
    const now = Object.fromEntries(ctx.state.runs.map((r) => [r.id, r]));
    for (const [id, r] of Object.entries(now)) {
      if (before?.[id] !== "running" || r.state === "running" || ctx.state.job?.stopped || (!document.hidden && document.hasFocus())) continue;
      if (canNotify && Notification.permission === "granted") {
        const note = new Notification(r.name, { body: STATE[r.state], icon: "/icon.svg", tag: id });
        note.onclick = () => { window.focus(); location.hash = id; note.close(); };
      }
    }
    before = Object.fromEntries(ctx.state.runs.map((r) => [r.id, r.state]));
  }

  function notifyButton() {
    if (!canNotify || Notification.permission === "denied") return null;
    if (Notification.permission === "granted") return h("span.small.soft", null, "Sẽ báo khi xong");
    return h("button.ghost", { onclick: async () => { await Notification.requestPermission(); draw(true); } }, "Báo khi xong");
  }

  return ctx;
}

// ── Vẽ lại mà giữ con trỏ, vị trí cuộn và bộ gõ tiếng Việt ──────────────

const FOCUSABLE = "a, button, input, select, textarea, [tabindex]";
const mark = (e) => [e.tagName, e.id, e.type, e.getAttribute("href"), e.getAttribute("aria-label"), e.tagName === "SELECT" ? "" : e.closest("label")?.textContent ?? e.textContent.replace(/\d+/g, "")].join("|");

export function keeper(root) {
  let composing = false;
  root.addEventListener("compositionstart", () => { composing = true; });
  root.addEventListener("compositionend", () => { composing = false; });
  const marked = (e) => [...root.querySelectorAll(FOCUSABLE)].filter((x) => mark(x) === mark(e));

  return {
    composing: () => composing,
    reset: () => { composing = false; },
    /** same: vẫn là màn hình cũ, nên giữ chỗ đang đọc. */
    swap(nodes, same) {
      const active = root.contains(document.activeElement) && document.activeElement !== root ? document.activeElement : null;
      const focus = active && [mark(active), marked(active).indexOf(active), active.selectionStart, active.selectionEnd];
      const log = root.querySelector("#console");
      const reading = same && log && log.scrollHeight - log.scrollTop - log.clientHeight > 24 ? log.scrollTop : null;
      const top = same ? root.scrollTop : 0;
      const across = same ? root.querySelector(".shots")?.scrollLeft : 0;
      root.replaceChildren(...nodes.filter(Boolean));
      root.scrollTop = top;
      if (across && root.querySelector(".shots")) root.querySelector(".shots").scrollLeft = across;
      const fresh = root.querySelector("#console");
      if (fresh) fresh.scrollTop = reading ?? fresh.scrollHeight;
      const again = focus && [...root.querySelectorAll(FOCUSABLE)].filter((e) => mark(e) === focus[0])[focus[1]];
      if (again) {
        again.focus({ preventScroll: true });
        if (typeof focus[2] === "number") again.setSelectionRange(focus[2], focus[3]);
      }
    },
  };
}

// ── Nhận trạng thái mới: đẩy tức thì, mất kết nối thì hỏi định kỳ ───────

export function follow(ctx, onState) {
  function connect() {
    if (!("EventSource" in window)) return;
    const source = new EventSource("/api/events");
    source.addEventListener("open", () => { ctx.sseOn = true; });
    source.addEventListener("state", (e) => { if (!ctx.busy()) onState(JSON.parse(e.data)); });
    source.addEventListener("error", () => {
      ctx.sseOn = false;
      source.close();
      setTimeout(connect, 5000);
    });
  }
  connect();
  (async function loop() {
    if (!ctx.sseOn && (!document.hidden || ctx.state?.runs.some((r) => r.state === "running")) && !ctx.busy()) await ctx.refresh();
    setTimeout(loop, ctx.state?.job?.running && !document.hidden ? 1500 : 5000);
  })();
  document.addEventListener("visibilitychange", () => { if (!document.hidden) ctx.refresh(); });
}
