// Khung trượt bên phải: xem một app hoặc một trang phụ mà bảng vẫn thấy phía sau.
import { h, icon, isRun, LOOK, PARTS, setDraft, STATE, waitChoice, WORKFLOW_MODES } from "./dom.js";
import { menuButton, renameDialog } from "./dialogs.js";
import { keeper } from "./core.js";
import { PAGES } from "./pages.js";
import { here, jobFailed, nextAction, PANELS, progressBar, stepsNav, techPanel } from "./run.js";

const WIDE = "factory-drawer-wide";
const isWide = () => { try { return localStorage.getItem(WIDE) === "1"; } catch { return false; } };

export function createDrawer(dialog, onClose) {
  const head = h("header.drawer-head"), nav = h("div.drawer-nav"), body = h("div.drawer-body", { tabIndex: -1 }), foot = h("footer.drawer-foot");
  dialog.append(head, nav, body, foot);
  const keep = Object.fromEntries(Object.entries({ head, nav, body, foot }).map(([k, el]) => [k, keeper(el)]));
  dialog.classList.toggle("wide", isWide());

  dialog.addEventListener("close", onClose);
  dialog.addEventListener("pointerdown", (e) => { // bấm ra ngoài thì đóng, kéo chọn chữ ra ngoài thì không
    const box = dialog.getBoundingClientRect();
    if (e.target === dialog && e.clientX < box.left) dialog.close();
  });

  const widen = () => {
    const wide = dialog.classList.toggle("wide");
    try { localStorage.setItem(WIDE, wide ? "1" : "0"); } catch { /* chỉ không nhớ được lựa chọn */ }
    const button = head.querySelector(".widen");
    button.textContent = "";
    button.append(...widenLabel(wide));
  };
  const widenLabel = (wide) => [icon("wide"), h("span", null, wide ? "Thu hẹp" : "Mở rộng")];

  return {
    get open() { return dialog.open; },
    body,
    composing: () => keep.body.composing(),
    menuOpen: () => !!dialog.querySelector(":popover-open"),
    close: () => dialog.close(),
    fill(view, same) {
      for (const k of Object.values(keep)) k.reset();
      keep.head.swap([
        h("div.drawer-title", null, h("h2", { id: "drawer-title" }, view.title), view.badges && h("div.row", null, view.badges)),
        h("div.drawer-tools", null, view.tools,
          h("button.quiet.widen", { onclick: widen }, widenLabel(dialog.classList.contains("wide"))),
          h("button.icon-btn", { onclick: () => dialog.close(), "aria-label": "Đóng", title: "Đóng" }, icon("close"))),
      ], same);
      keep.nav.swap([view.nav], same);
      keep.body.swap(view.body, same);
      keep.foot.swap(view.foot ?? [], same);
      nav.hidden = !view.nav;
      foot.hidden = !view.foot?.length;
      if (!dialog.open) {
        dialog.showModal();
        body.focus({ preventScroll: true });
      }
    },
  };
}

function runView(ctx) {
  const { run } = ctx, shown = ctx.route().tab ?? here(ctx), action = nextAction(ctx), now = here(ctx);
  const primary = (b) => Number(b.classList.contains("primary"));
  const buttons = action.buttons.flat().filter(Boolean).sort((a, b) => primary(a) - primary(b)), main = buttons.slice(-2), rest = buttons.slice(0, -2);
  const clone = () => {
    setDraft("request", run.request);
    location.hash = "#new";
    ctx.say("Đã chép yêu cầu sang phần tạo app mới");
  };
  const item = (ic, title, onclick) => h("button", { onclick }, icon(ic), title);
  const menu = () => [
    item("edit", "Đổi tên", () => renameDialog(ctx.ask, run, (id, name) => ctx.act(() => ctx.call("/api/mark", { run_id: id, name })))),
    run.app && item("folder", "Mở thư mục", () => ctx.openFolder(run.id)),
    run.app && item("replay", "Đồng bộ sang thư mục thành phẩm", () => ctx.quick(run.id, "sync", {}, "Đã đồng bộ mã nguồn sạch sang thư mục thành phẩm")),
    run.app && h("a", { href: `/api/export/${run.id}` }, icon("download"), "Tải ZIP"),
    run.request && item("clone", "Nhân bản yêu cầu", clone),
    run.log.length > 0 && run.state !== "running" && h("a", { href: `#xem-lai/${run.id}` }, icon("replay"), "Xem lại quá trình làm"),
    item("archive", run.hidden ? "Hiện lại trên bảng" : "Ẩn khỏi bảng", () => ctx.hideApp()),
  ];
  return {
    title: run.name,
    badges: [
      h(`span.pill.${run.state}`, null, icon(LOOK[run.state] ?? "wait"), STATE[run.state] ?? run.state),
      run.mock && h("span.pill", null, "Chạy thử"),
      run.mode && run.mode !== "standard" && WORKFLOW_MODES[run.mode] && h("span.pill", null, `Chế độ ${WORKFLOW_MODES[run.mode][0]}`),
      run.version > 0 && h("span.small.soft.num", null, `Mô tả bản ${run.version}`),
    ],
    tools: menuButton("Việc khác với app này", menu),
    nav: stepsNav(ctx, shown),
    body: [
      h("section.now-card", { "aria-label": "Việc bây giờ" },
        progressBar(run.progress),
        h("p.now", null, action.text),
        rest.length > 0 && h("div.row", null, rest),
        !run.mock && ["needs_approval", "paused", "interrupted", "failed"].includes(run.state) && waitChoice()),
      jobFailed(ctx),
      shown !== now && h("p.looking.small", null, `Bạn đang xem bước ${PARTS[shown]}. `, h("a", { href: `#${run.id}` }, "Về bước hiện tại")),
      ...PANELS[shown](ctx),
      h("section", { id: "tech-section" }, ...techPanel(ctx)),
    ],
    foot: main,
  };
}

/** Nội dung khung trượt của địa chỉ hiện tại, null nếu chỉ có bảng. */
export function viewOf(ctx) {
  const { id } = ctx.route();
  if (isRun(id)) return ctx.run ? runView(ctx) : { title: "Không có app này", body: [h("p", null, "App có thể đã bị xóa. Đóng khung này rồi chọn app khác trên bảng.")] };
  const page = PAGES[id];
  return page ? { title: page.title, tools: page.action?.(ctx), body: page.draw(ctx).flat().filter(Boolean) } : null;
}
