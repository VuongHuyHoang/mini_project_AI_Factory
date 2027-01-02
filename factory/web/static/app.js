// Trang cũ, mở ở /cu. Trang chính là main.js.
import {
  applyTheme, bare, cycleTheme, getTheme, h, icon, isCollapsed, isRun,
  PARTS, percent, QUOTA_SHORT, setCollapsed, STATE, THEME_META, TODO,
} from "./dom.js";
import { call, createCore, follow, keeper } from "./core.js";
import { paletteDialog } from "./dialogs.js";
import { drawHome, labelOf, PAGES, signOf } from "./pages.js";
import { drawRun } from "./run.js";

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
  hideToast = setTimeout(hush, 5500);
}
function hush() { toast.classList.remove("show"); }

let seenJob = null, shownRun = "", shownSide = "";
const keep = keeper(main);

const ctx = createCore({
  ask, photo, say, hush, route, sorted, toggleTheme, toggleSide, draw, refresh,
  started: (id) => { if (id) location.hash = id; },
  accepted: (id) => { location.hash = id; },
  hiddenText: "Đã ẩn app. Xem lại ở mục Đã dừng, đã ẩn",
});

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

function toggleTheme() {
  const next = cycleTheme();
  drawSide();
  say(`Đã chuyển: ${THEME_META[next].label}`);
}

function toggleSide() {
  setCollapsed(!isCollapsed());
  drawSide();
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
  if (keep.composing() || (key === shownRun && !force)) return;
  const same = shownRun && JSON.parse(shownRun).slice(0, 2).join() === [id, tab].join();
  shownRun = key;

  const back = h("a.back", { href: "#" }, "‹ Trang chính");
  const page = (p) => [back, h("div.card-head.page-head", null, h("h1", null, p.title), p.action?.(ctx)), ...p.draw(ctx)];
  const missing = () => [back, h("section.card", null, h("p", null, "Không có app này. Chọn một app trong danh sách."))];
  keep.swap(isRun(id) ? (ctx.run ? drawRun(ctx) : missing()) : PAGES[id] ? page(PAGES[id]) : drawHome(ctx), same);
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
  ctx.settle(job);
  const { id } = route();
  const loaded = isRun(id) ? await call(`/api/runs/${encodeURIComponent(id)}`).catch(() => (ctx.run?.id === id ? ctx.run : null)) : null;
  if (route().id !== id) return;
  if (ctx.run?.id !== loaded?.id) {
    ctx.tryTab = "checks";
    ctx.compareVersion = null;
  }
  ctx.run = loaded;
  if (id === "stats" && !ctx.statsData) ctx.loadStats();
  if (id === "system" && (!ctx.doctorData || !ctx.storageData)) ctx.loadSystem();
  ctx.notify();
  const sideKey = JSON.stringify([ctx.state.runs, id, ctx.quotaNow, isCollapsed(), getTheme()]);
  if (sideKey !== shownSide) { shownSide = sideKey; drawSide(); }
  if (!ask.open && !photo.open && !palette.open) draw(force);
}

async function refresh(force = false) {
  const next = await call("/api/state").catch((error) => { say(error.message); return null; });
  if (next) await applyState(next, force);
}

// ── Sự kiện & Phím tắt toàn cục ─────────────────────────────────────────

main.addEventListener("scroll", updateSticky, { passive: true });

addEventListener("hashchange", () => {
  keep.reset();
  if (ask.open) ask.close("");
  if (photo.open) photo.close();
  if (palette.open) palette.close();
  const { id } = route();
  if (id === "stats") ctx.loadStats(true);
  if (id === "system") ctx.loadSystem(true);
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

refresh(true);
follow(ctx, applyState);
