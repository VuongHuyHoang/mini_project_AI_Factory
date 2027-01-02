// Bộ điều phối trang Web Factory: SSE thời gian thực (dự phòng polling), điều hướng, cột trái thu gọn, phím tắt và giữ nguyên con trỏ/vị trí cuộn.
import {
  applyTheme, bare, clearDraft, cycleTheme, getTheme, h, icon, isCollapsed, isRun,
  PARTS, percent, QUOTA_SHORT, setCollapsed, STATE, THEME_META, TODO, waitOn,
} from "./dom.js";
import { confirmDialog, paletteDialog } from "./dialogs.js";
import { drawGuide, drawHome, drawList, drawNew, drawStats, drawSystem, labelOf, signOf } from "./pages.js";
import { drawRun, triedCount } from "./run.js";

const $ = (id) => document.getElementById(id);
const side = $("side"), main = $("main"), ask = $("ask"), photo = $("photo"), palette = $("palette"), toast = $("toast");

// Áp dụng giao diện Sáng/Tối & trạng thái thu gọn cột trái ngay khi tải trang.
applyTheme();
setCollapsed(isCollapsed());

let hideToast;
function say(text) {
  toast.textContent = text;
  toast.classList.add("show");
  clearTimeout(hideToast);
  hideToast = setTimeout(() => toast.classList.remove("show"), 5500);
}

async function call(path, body) {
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
let before = null, seenJob = null, sending = null, composing = false, busy = false;
let shownRun = "", shownSide = "";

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
  ask,
  photo,
  say,
  call,
  route,
  working: () => ctx.state?.job?.running === true,
  confirm: (title, text, yes, danger) => confirmDialog(ask, title, text, yes, danger),
  sorted,
  act,
  launch,
  quick,
  accept,
  sendNote,
  openApp,
  openFolder,
  hideApp,
  notifyButton,
  readQuota,
  loadStats,
  loadSystem,
  runSystemAction,
  toggleTheme,
  toggleSide,
  draw,
};

function route() {
  const [id, tab] = location.hash.slice(1).split("/");
  return { id: id || null, tab: PARTS[tab] ? tab : null };
}

function sorted() {
  const all = ctx.state?.runs ?? [];
  const old = all.filter((r) => r.hidden || (r.state === "stopped" && !r.mock));
  const rest = all.filter((r) => !old.includes(r));
  return { apps: rest.filter((r) => !r.mock), demo: rest.filter((r) => r.mock), old };
}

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
    await refresh();
  }
}

async function launch(command, options, title, yes, draftKey) {
  if (["approve", "resume", "fix"].includes(command) && !options["cancel-fix"] && !ctx.run.mock && waitOn()) options = { ...options, wait: true };
  const id = command === "new" ? null : ctx.run.id;
  const name = ctx.run?.name, version = ctx.run?.version, from = location.hash;
  let seen;
  say("Đang xem trước số lần gọi...");
  if (!(await act(async () => { seen = await call("/api/preview", { command, run_id: id, options }); }))) return;
  toast.classList.remove("show");
  if (location.hash !== from) return;
  if (id && ctx.run?.version !== version) return say("Mô tả app vừa thay đổi. Hãy đọc lại trước khi chạy.");
  if (!(await ctx.confirm(title, [id && `App: ${name}`, seen.text, seen.quota].filter(Boolean).join("\n"), yes))) return;
  await act(async () => {
    const started = await call("/api/start", { command, run_id: id, options, confirm: seen.confirm });
    sending = { id: started.id, draftKey };
    ctx.picked.clear();
    if (id) location.hash = id;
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
    if (await quick(id, "accept", {}, "Đã duyệt app")) location.hash = id;
  }
}

async function sendNote(key, command, options, title, yes) {
  const box = $(key);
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
    say(hidden ? "App đã hiện lại trong danh sách" : "Đã ẩn app. Xem lại ở mục Đã dừng, đã ẩn");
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

function toggleTheme() {
  const next = cycleTheme();
  drawSide();
  say(`Đã chuyển: ${THEME_META[next].label}`);
}

function toggleSide() {
  setCollapsed(!isCollapsed());
  drawSide();
}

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

// ── Cột bên trái (Sidebar có tìm kiếm, thu gọn, hạn mức & Sáng/Tối) ────

const sideTop = h("div.side-top");
const sideScroll = h("div.side-scroll");
const sideFoot = h("div.side-foot");
side.append(sideTop, sideScroll, sideFoot);

const search = h("input.search", { type: "search", placeholder: "Lọc App của tôi", "aria-label": "Lọc App của tôi", oninput: () => drawSide() });

function drawSide() {
  if (!ctx.state) return;
  const { id } = route(), { apps, demo, old } = sorted(), wanted = bare(search.value.trim());
  const collapsed = isCollapsed();
  const inside = (list) => list.some((r) => r.id === id);
  const navLink = (href, ic, title, current, end) => h(
    "a.item", { href, "aria-current": current ? "page" : null, title: collapsed ? title : null },
    h("span.item-lead", null, icon(ic), h("span.item-label", null, title)),
    end,
  );
  const badgeCount = (list) => {
    const active = list.find((r) => r.state === "running");
    return active ? signOf(active) : h("span.num.soft.small", null, String(list.length));
  };
  const todo = apps.filter((r) => TODO[r.state]).length;
  const found = apps.filter((r) => bare(r.name).includes(wanted));
  const typing = document.activeElement === search;

  sideTop.replaceChildren(
    h("div.brand-row", null,
      h("a.brand", { href: "#" }, h("img.brand-mark", { src: "/icon.svg", alt: "" }), h("span.brand-text", null, "AI Factory")),
      h("button.icon-btn", {
        onclick: toggleSide,
        title: collapsed ? "Mở rộng cột trái" : "Thu gọn cột trái",
        "aria-label": collapsed ? "Mở rộng cột trái" : "Thu gọn cột trái",
      }, icon(collapsed ? "expand" : "collapse")),
    ),
    h("a.button.primary.create", { href: "#new", title: collapsed ? "Tạo app mới" : null }, icon("plus"), h("span.create-text", null, "Tạo app mới")),
    h("button.cmd-trigger", { onclick: () => paletteDialog(palette, ctx) },
      h("span.row", null, icon("search"), h("span", null, "Tìm nhanh...")),
      h("span.kbd", null, "Ctrl K")),
  );

  sideScroll.replaceChildren(...[
    navLink("#", "home", "Trang chính", !id || id === "menu", todo > 0 && h("span.count.num", null, String(todo), h("span.hide", null, " việc cần làm"))),
    navLink("#stats", "stats", "Thống kê", id === "stats"),
    navLink("#system", "system", "Hệ thống", id === "system"),
    h("h2", null, "App của tôi"),
    apps.length > 5 && search,
    ...found.map((r) => h("a.item", { href: `#${r.id}`, "aria-current": r.id === id ? "page" : null, title: `${r.name} — ${STATE[r.state]}` },
      h("span.item-lead", null, signOf(r), h("span.item-label", null, labelOf(r, apps))))),
    !found.length && h("p.soft.small.side-empty", null, apps.length ? "Không có app nào khớp." : "Chưa có app nào."),
    h("h2", null, "Khác"),
    demo.length > 0 && navLink("#demo", "demo", "Bản chạy thử", id === "demo" || inside(demo), badgeCount(demo)),
    old.length > 0 && navLink("#old", "archive", "Đã dừng, đã ẩn", id === "old" || inside(old), badgeCount(old)),
    navLink("#guide", "guide", "Hướng dẫn", id === "guide"),
  ].filter(Boolean));

  const left = ctx.quotaNow ?? ctx.state.quota;
  const weekly = left?.left?.["gemini-weekly"];
  const theme = getTheme();
  const fill = weekly !== undefined ? h("span.quota-fill" + (weekly < 0.15 ? ".low" : weekly < 0.35 ? ".mid" : "")) : null;
  if (fill) fill.style.width = `${Math.round(weekly * 100)}%`;

  sideFoot.replaceChildren(...[
    weekly !== undefined && h("a.quota-mini", { href: "#stats", style: { textDecoration: "none", color: "inherit" }, title: "Xem chi tiết hạn mức" },
      h("div.row", { style: { justifyContent: "space-between" } }, h("span.soft", null, `Hạn mức ${QUOTA_SHORT["gemini-weekly"]}`), h("b.num", null, percent(weekly))),
      h("div.quota-track", null, fill)),
    h("button.theme-btn", { onclick: toggleTheme, title: THEME_META[theme].label },
      icon(THEME_META[theme].icon), h("span.theme-label", null, THEME_META[theme].label)),
  ].filter(Boolean));
  if (typing) search.focus();
}

// ── Vẽ phần chính (giữ vị trí con trỏ, cuộn và IME tiếng Việt) ──────────

const FOCUSABLE = "a, button, input, select, textarea, [tabindex]";
const mark = (e) => [e.tagName, e.id, e.type, e.getAttribute("href"), e.getAttribute("aria-label"), e.tagName === "SELECT" ? "" : e.closest("label")?.textContent ?? e.textContent.replace(/\d+/g, "")].join("|");
const marked = (e) => [...main.querySelectorAll(FOCUSABLE)].filter((x) => mark(x) === mark(e));

function updateSticky() {
  const bar = $("sticky-bar"), st = $("run-stage");
  if (!bar || !st) return;
  bar.classList.toggle("show", st.getBoundingClientRect().bottom < main.getBoundingClientRect().top + 10);
}

function draw(force = false) {
  if (!ctx.state) return;
  const { id, tab } = route(), creating = id === "new", job = ctx.state.job;
  const mine = creating ? job?.command === "new" && !job.run_id : job?.run_id === id;
  const key = JSON.stringify([
    id, tab, ctx.tryTab, ctx.techOpen, ctx.size, ctx.compareVersion, ctx.previewDark, ctx.working(),
    mine ? job : null,
    isRun(id) ? [ctx.run, ctx.state.trial]
      : id === "stats" ? ctx.statsData
      : id === "system" ? [ctx.doctorData, ctx.storageData, [...ctx.sysSelected]]
      : creating ? null
      : [ctx.state.runs, ctx.state.trial, ctx.state.quota, ctx.quotaNow, ctx.sseOn],
  ]);
  document.body.classList.toggle("menu", id === "menu");
  if (composing || (key === shownRun && !force)) return;
  const same = shownRun && JSON.parse(shownRun).slice(0, 2).join() === [id, tab].join();
  const active = main.contains(document.activeElement) && document.activeElement !== main ? document.activeElement : null;
  const focus = active && [mark(active), marked(active).indexOf(active), active.selectionStart, active.selectionEnd];
  const oldConsole = $("console");
  const reading = same && oldConsole && oldConsole.scrollHeight - oldConsole.scrollTop - oldConsole.clientHeight > 24 ? oldConsole.scrollTop : null;
  const top = same ? main.scrollTop : 0;
  const across = same ? main.querySelector(".shots")?.scrollLeft : 0;
  shownRun = key;

  const pages = {
    new: () => drawNew(ctx),
    demo: () => drawList(ctx, "demo"),
    old: () => drawList(ctx, "old"),
    guide: () => drawGuide(),
    stats: () => drawStats(ctx),
    system: () => drawSystem(ctx),
  };
  const missing = () => [h("a.back", { href: "#" }, "‹ Trang chính"), h("section.card", null, h("p", null, "Không có app này. Chọn một app trong danh sách."))];
  main.replaceChildren(...(isRun(id) ? (ctx.run ? drawRun(ctx) : missing()) : (pages[id] ?? (() => drawHome(ctx)))()).filter(Boolean));
  main.scrollTop = top;
  if (across && main.querySelector(".shots")) main.querySelector(".shots").scrollLeft = across;
  const log = $("console");
  if (log) log.scrollTop = reading ?? log.scrollHeight;
  const again = focus && [...main.querySelectorAll(FOCUSABLE)].filter((e) => mark(e) === focus[0])[focus[1]];
  if (again) {
    again.focus({ preventScroll: true });
    if (typeof focus[2] === "number") again.setSelectionRange(focus[2], focus[3]);
  }
  updateSticky();
  document.title = isRun(id) && ctx.run ? `${ctx.run.name}, AI Factory` : id === "stats" ? "Thống kê, AI Factory" : id === "system" ? "Hệ thống, AI Factory" : "AI Factory";
}

// ── Đồng bộ dữ liệu: SSE thời gian thực + dự phòng polling ──────────────

async function applyState(next, force = false) {
  ctx.state = next;
  const job = next.job;
  seenJob ??= job && !job.running ? job.id : 0;
  if (job?.command === "new" && job.run_id && seenJob !== job.id) {
    seenJob = job.id;
    if (route().id !== job.run_id) { location.hash = job.run_id; return; }
  }
  if (sending && job?.id === sending.id && !job.running) {
    if (job.code === 0 && sending.draftKey) clearDraft(sending.draftKey);
    sending = null;
  }
  const { id } = route();
  const loaded = isRun(id) ? await call(`/api/runs/${encodeURIComponent(id)}`).catch(() => (ctx.run?.id === id ? ctx.run : null)) : null;
  if (route().id !== id) return;
  if (ctx.run?.id !== loaded?.id) {
    ctx.tryTab = "checks";
    ctx.compareVersion = null;
  }
  ctx.run = loaded;
  if (id === "stats" && !ctx.statsData) loadStats();
  if (id === "system" && (!ctx.doctorData || !ctx.storageData)) loadSystem();
  notify();
  const sideKey = JSON.stringify([ctx.state.runs, id, ctx.quotaNow, isCollapsed(), getTheme()]);
  if (sideKey !== shownSide) { shownSide = sideKey; drawSide(); }
  if (!ask.open && !photo.open && !palette.open) draw(force);
}

async function refresh(force = false) {
  const next = await call("/api/state").catch((error) => { say(error.message); return null; });
  if (next) await applyState(next, force);
}

function connectSSE() {
  if (!("EventSource" in window)) return;
  try {
    const es = new EventSource("/api/events");
    es.addEventListener("open", () => { ctx.sseOn = true; });
    es.addEventListener("state", (e) => {
      if (busy) return;
      try { applyState(JSON.parse(e.data)); } catch { /* ignore */ }
    });
    es.addEventListener("error", () => {
      ctx.sseOn = false;
      es.close();
      setTimeout(connectSSE, 5000);
    });
  } catch {
    ctx.sseOn = false;
  }
}

// ── Sự kiện & Phím tắt toàn cục ─────────────────────────────────────────

main.addEventListener("scroll", updateSticky, { passive: true });
main.addEventListener("compositionstart", () => { composing = true; });
main.addEventListener("compositionend", () => { composing = false; });

addEventListener("hashchange", () => {
  composing = false;
  if (ask.open) ask.close("");
  if (photo.open) photo.close();
  if (palette.open) palette.close();
  const { id } = route();
  if (id === "stats") loadStats(true);
  if (id === "system") loadSystem(true);
  refresh(true);
  main.focus({ preventScroll: true });
});

photo.addEventListener("click", (e) => { if (e.target === photo) photo.close(); });
palette.addEventListener("click", (e) => { if (e.target === palette) palette.close(); });

addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
    e.preventDefault();
    if (palette.open) palette.close();
    else paletteDialog(palette, ctx);
    return;
  }
  if (ask.open || photo.open || palette.open) return;
  const tag = document.activeElement?.tagName;
  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
  if (!e.ctrlKey && !e.metaKey && !e.altKey && ["1", "2", "3", "4"].includes(e.key)) {
    const { id } = route();
    if (isRun(id) && ctx.run) {
      const target = Object.keys(PARTS)[Number(e.key) - 1];
      const link = document.querySelector(`.steps a[href="#${id}/${target}"]`);
      if (link) { e.preventDefault(); location.hash = `#${id}/${target}`; }
    }
  }
});

// Khởi động: gọi refresh ngay, mở SSE và giữ polling nhẹ làm dự phòng khi SSE ngắt.
refresh(true);
connectSSE();
(async function loop() {
  if (!ctx.sseOn && (!document.hidden || ctx.state?.runs.some((r) => r.state === "running")) && !busy) {
    await refresh();
  }
  setTimeout(loop, ctx.state?.job?.running && !document.hidden ? 1500 : 5000);
})();
document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
