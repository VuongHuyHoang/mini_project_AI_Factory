// Trang factory: bảng app, robot, khung trượt và xem lại. Trang cũ nằm ở /cu.
import { applyTheme, getTheme, h, icon, isCollapsed, isRun, PARTS, percent, setCollapsed, TODO } from "./dom.js";
import { createBoard, fresh, pickRuns } from "./board.js";
import { call, createCore, follow } from "./core.js";
import { menuButton, paletteDialog } from "./dialogs.js";
import { createDrawer, viewOf } from "./drawer.js";
import { createPlayer } from "./player.js";

const $ = (id) => document.getElementById(id);
const main = $("main"), crew = $("crew"), ask = $("ask"), photo = $("photo"), palette = $("palette"), toast = $("toast");
const REPLAY = "xem-lai", DEMO = "factory-show-demo";

applyTheme();
setCollapsed(isCollapsed());

// ── Thông báo ngắn, luôn nằm trên cùng kể cả khi có hộp thoại ───────────

let hideToast;
function say(text) {
  hush();
  ([...document.querySelectorAll("dialog[open]")].at(-1) ?? document.body).append(toast);
  toast.textContent = text;
  toast.showPopover();
  toast.classList.add("show");
  hideToast = setTimeout(hush, 5500);
}
function hush() {
  clearTimeout(hideToast);
  toast.classList.remove("show");
  if (toast.matches(":popover-open")) toast.hidePopover();
}

// ── Trạng thái của trang ────────────────────────────────────────────────

let demo = (() => { try { return localStorage.getItem(DEMO) === "1"; } catch { return false; } })();
let firstJob = null, shownView = "", shownHead = "", lastHash = location.hash, filtered = false;

const ctx = createCore({
  ask, photo, say, hush, route, sorted, toggleTheme, toggleSide, draw, refresh,
  drawer: true,
  started(id, options) {
    if (options.agent === "mock" || ctx.run?.mock) showDemo(true);
    go("");
    say("Đã bắt đầu. Xem robot làm trên bảng");
  },
  accepting: () => go(""),
  accepted() {},
  hiddenText: "Đã ẩn app. Xem lại trong menu, mục Đã dừng, đã ẩn",
});

function route() {
  const [id, tab] = location.hash.slice(1).split("/");
  return { id: id || null, tab: PARTS[tab] ? tab : null, rest: tab ?? null };
}
/** Đổi địa chỉ và vẽ ngay, không đợi sự kiện của trình duyệt. */
function go(hash) {
  if (location.hash.slice(1) === hash) return;
  location.hash = hash;
  if (!hash) drawer.close();
}

function sorted() {
  const all = ctx.state?.runs ?? [], old = all.filter((r) => r.hidden || r.state === "stopped");
  const rest = all.filter((r) => !old.includes(r));
  return { apps: rest.filter((r) => !r.mock), demo: rest.filter((r) => r.mock), old };
}

function showDemo(on) {
  demo = on;
  filtered = true;
  try { localStorage.setItem(DEMO, on ? "1" : "0"); } catch { /* chỉ không nhớ được lựa chọn */ }
}

const dark = () => getTheme() === "dark" || (getTheme() === "system" && matchMedia("(prefers-color-scheme: dark)").matches);
function toggleTheme() {
  applyTheme(dark() ? "light" : "dark");
  draw(true);
}
function toggleSide() {
  setCollapsed(!isCollapsed());
  drawSideButton();
}

// ── Khung trang ─────────────────────────────────────────────────────────

const sideButton = h("button.icon-btn", { onclick: toggleSide });
function drawSideButton() {
  const text = isCollapsed() ? "Mở rộng cột agent" : "Thu gọn cột agent";
  sideButton.replaceChildren(icon(isCollapsed() ? "expand" : "collapse"));
  sideButton.title = text;
  sideButton.setAttribute("aria-label", text);
}
drawSideButton();
crew.append(
  h("div.crew-top", null, h("a.brand", { href: "#" }, h("img", { src: "/icon.svg", alt: "" }), h("span", null, "AI Factory")), sideButton),
  h("h2", null, "Agent"));

const title = h("div.top-title"), tools = h("div.top-tools");
const search = h("input", { type: "search", placeholder: "Tìm app trên bảng", "aria-label": "Tìm app trên bảng", oninput: () => { filtered = true; drawBoard(); } });
const wrap = h("div.board-wrap");
main.append(h("header.top-bar", null, title, h("div.top-search", null, icon("search"), search), tools), wrap);

const board = createBoard({ crew, root: wrap, overlay: $("overlay"), live: $("live"), ctx });
const drawer = createDrawer($("drawer"), () => {
  const { id } = route();
  if (id && id !== REPLAY) location.hash = "";
  if (isRun(id)) board.focus(id);
});
const player = createPlayer($("player"), (card, options) => board.render([card], options), () => go(""));
const replayOff = () => { player.stop(); filtered = true; };

function drawHead() {
  const { apps, demo: trials, old } = sorted(), todo = [...apps, ...(demo ? trials : [])].filter((r) => TODO[r.state]).length;
  const left = (ctx.quotaNow ?? ctx.state.quota)?.left?.["gemini-weekly"];
  const key = JSON.stringify([todo, apps.length, trials.length, old.length, left, demo, getTheme(), ctx.working(), player.id]);
  if (key === shownHead || tools.querySelector(":popover-open")) return;
  shownHead = key;
  const busy = ctx.state.runs.some((r) => r.state === "running");
  title.replaceChildren(h("h1", null, "Bảng app"),
    h("p.small.soft", null, player.id ? "Đang xem lại" : todo ? `${todo} app đang chờ bạn` : busy ? "Factory đang làm việc" : apps.length ? "Không có việc nào chờ bạn" : "Tạo app đầu tiên của bạn"));
  const link = (href, ic, text) => h("a", { href }, icon(ic), text);
  tools.replaceChildren(...[
    trials.length > 0 && h("button.chip-btn.demo-btn", { "aria-pressed": String(demo), onclick: () => { showDemo(!demo); drawHead(); drawBoard(); } }, demo && icon("ok"), `Bản chạy thử (${trials.length})`),
    left !== undefined && h("a.chip-btn.button.quota-btn.num", { href: "#stats", title: "Hạn mức Antigravity còn lại của tuần này" }, `Hạn mức ${percent(left)}`),
    h("a.button.primary", { href: "#new" }, icon("plus"), "Tạo app"),
    h("button.icon-btn", { onclick: toggleTheme, "aria-label": dark() ? "Đổi sang nền sáng" : "Đổi sang nền tối", title: dark() ? "Nền sáng" : "Nền tối" }, icon(dark() ? "sun" : "moon")),
    ...menuButton("Menu", () => [
      link("#stats", "stats", "Thống kê và hạn mức"),
      h("button", { onclick: () => ctx.readQuota() }, icon("replay"), "Đọc lại hạn mức"),
      link("#system", "system", "Máy và dung lượng"),
      link("#old", "archive", `Đã dừng, đã ẩn (${old.length})`),
      link("#guide", "guide", "Hướng dẫn"),
      h("button", { onclick: () => openPalette() }, icon("search"), "Tìm nhanh (Ctrl K)"),
      h("button", { onclick: () => { applyTheme("system"); draw(true); say("Nền sáng hoặc tối theo cài đặt của máy"); } }, icon("desktop"), "Nền theo máy"),
      link("/cu", "home", "Mở trang cũ"),
    ]),
  ].filter(Boolean));
}

function drawBoard() {
  if (!ctx.state || player.id) return;
  const job = ctx.state.job;
  firstJob ??= job && !job.running ? job.id : 0;
  const extra = fresh(job, job?.id !== firstJob);
  let list = pickRuns(ctx.state.runs, { demo, query: search.value });
  if (extra?.card) list = [extra.card, ...list];
  if (extra?.became) list = list.map((r) => (r.id === extra.became ? { ...r, was: "new" } : r));
  board.render(list, { jump: filtered });
  filtered = false;
}

function drawDrawer(force) {
  const { id, tab } = route(), job = ctx.state.job, creating = id === "new";
  const mine = creating ? job?.command === "new" && !job.run_id : job?.run_id === id;
  const key = JSON.stringify([id, tab, ctx.techOpen, ctx.size, ctx.compareVersion, ctx.previewDark, ctx.working(), mine ? job : null,
    isRun(id) ? [ctx.run, ctx.state.trial] : id === "stats" ? ctx.statsData : id === "system" ? [ctx.doctorData, ctx.storageData, [...ctx.sysSelected]] : creating ? null : ctx.state.runs]);
  const view = player.id ? null : viewOf(ctx);
  if (!view) { shownView = ""; if (drawer.open) drawer.close(); return; }
  if (drawer.composing() || drawer.menuOpen() || (key === shownView && !force && drawer.open)) return;
  const same = drawer.open && shownView && JSON.parse(shownView).slice(0, 2).join() === [id, tab].join();
  shownView = key;
  drawer.fill(view, same);
}

function draw(force = false) {
  if (!ctx.state) return;
  drawHead();
  drawBoard();
  drawDrawer(force);
  const { id } = route();
  document.title = isRun(id) && ctx.run ? `${ctx.run.name}, AI Factory` : "AI Factory";
}

// ── Nhận dữ liệu mới ────────────────────────────────────────────────────

async function applyState(next, force = false) {
  ctx.state = next;
  ctx.settle(next.job);
  if (player.id && next.job?.running) { go(""); replayOff(); say("Factory bắt đầu làm việc thật nên đã thoát phần xem lại"); }
  const { id } = route();
  const loaded = isRun(id) ? await call(`/api/runs/${encodeURIComponent(id)}`).catch(() => (ctx.run?.id === id ? ctx.run : null)) : null;
  if (route().id !== id) return;
  if (ctx.run?.id !== loaded?.id) { ctx.compareVersion = null; ctx.techOpen = false; }
  ctx.run = loaded;
  if (id === "stats" && !ctx.statsData) ctx.loadStats();
  if (id === "system" && (!ctx.doctorData || !ctx.storageData)) ctx.loadSystem();
  ctx.notify();
  if (ask.open || photo.open || palette.open) { drawBoard(); return; }
  draw(force);
}

async function refresh(force = false) {
  const next = await call("/api/state").catch((error) => { say(error.message); return null; });
  if (next) await applyState(next, force);
}

async function watch(id) {
  if (ctx.state?.job?.running) { go(""); return say("Factory đang làm việc thật. Đợi xong rồi xem lại"); }
  try {
    const found = await call(`/api/replay/${encodeURIComponent(id)}`);
    if (route().id === REPLAY) player.start(found);
  } catch (error) {
    go("");
    say(error.message);
  }
}

// ── Sự kiện và phím tắt ─────────────────────────────────────────────────

const openPalette = () => (palette.open ? palette.close() : paletteDialog(palette, ctx));

async function moved() {
  if (ask.open) ask.close("");
  if (photo.open) photo.close();
  if (palette.open) palette.close();
  const { id, rest } = route();
  if (player.id) replayOff();
  if (id === REPLAY) await watch(rest);
  if (id === "stats") ctx.loadStats(true);
  if (id === "system") ctx.loadSystem(true);
  refresh(true);
}
addEventListener("hashchange", () => {
  if (lastHash === location.hash) return;
  lastHash = location.hash;
  moved();
});

photo.addEventListener("click", (e) => { if (e.target === photo) photo.close(); });
palette.addEventListener("click", (e) => { if (e.target === palette) palette.close(); });

addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
    e.preventDefault();
    return openPalette();
  }
  if (ask.open || photo.open || palette.open || e.ctrlKey || e.metaKey || e.altKey || ["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)) return;
  const { id } = route(), target = Object.keys(PARTS)[Number(e.key) - 1];
  const link = target && isRun(id) && document.querySelector(`.steps a[href="#${id}/${target}"]`);
  if (link) { e.preventDefault(); location.hash = `#${id}/${target}`; }
});

await refresh(true);
if (route().id === REPLAY) moved();
follow(ctx, applyState);
