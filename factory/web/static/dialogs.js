// Các hộp thoại: xác nhận, đổi tên, sửa nhanh đặc tả (không gọi AI), xem ảnh có so sánh 2 cỡ và Command Palette (Ctrl+K).
import { bare, getTheme, h, icon, STATE, THEME_META } from "./dom.js";

export function confirmDialog(ask, title, text, yes, danger = false) {
  return new Promise((resolve) => {
    ask.replaceChildren(
      h("h2", { id: "ask-title" }, title),
      h("p", null, text),
      h("div.row", null,
        h("button", { onclick: () => ask.close("") }, "Để sau"),
        h(danger ? "button.danger" : "button.primary", { onclick: () => ask.close("yes") }, yes)),
    );
    ask.returnValue = "";
    ask.addEventListener("close", () => resolve(ask.returnValue === "yes"), { once: true });
    ask.showModal();
  });
}

export function renameDialog(ask, run, onSave) {
  const { id, name } = run;
  const input = h("input", {
    type: "text", id: "new-name", value: name, maxLength: 60,
    onkeydown: (e) => { if (e.key === "Enter") { e.preventDefault(); ask.close("yes"); } },
  });
  ask.replaceChildren(
    h("h2", { id: "ask-title" }, "Đổi tên trong danh sách"),
    h("label.field", null,
      h("span", null, "Tên mới"),
      input,
      h("span.small.soft", null, "Chỉ đổi trên trang này, không đổi tên trong app. Để trống thì lấy lại tên trong mô tả app.")),
    h("div.row", null,
      h("button", { onclick: () => ask.close("") }, "Để sau"),
      h("button.primary", { onclick: () => ask.close("yes") }, "Đổi tên")),
  );
  ask.returnValue = "";
  ask.addEventListener("close", () => { if (ask.returnValue === "yes") onSave(id, input.value); }, { once: true });
  ask.showModal();
  input.select();
}

/** Sửa nhanh tên app, mô tả và nhãn hiển thị của trường mà không cần gọi Gemini/Groq. */
export function tweakDialog(ask, run, onSave) {
  const spec = run.spec;
  if (!spec) return;
  const appName = h("input", { type: "text", value: spec.name, maxLength: 40 });
  const summary = h("textarea", { value: spec.summary, maxLength: 300 });
  summary.style.minHeight = "72px";
  const featInputs = spec.features.map((f) => ({
    name: f.name,
    title: h("input", { type: "text", value: f.title, maxLength: 40 }),
    description: h("input", { type: "text", value: f.description, maxLength: 120 }),
    fields: f.fields.map((x) => ({
      name: x.name,
      orig: x.label,
      input: h("input", { type: "text", value: x.label, maxLength: 40 }),
    })),
  }));

  const submit = () => {
    const patch = { app_name: appName.value, summary: summary.value, features: {} };
    for (const f of featInputs) {
      const fPatch = { title: f.title.value, description: f.description.value };
      if (f.fields.length) {
        fPatch.fields = Object.fromEntries(f.fields.map((x) => [x.name, x.input.value]));
      }
      patch.features[f.name] = fPatch;
    }
    ask.close("yes");
    onSave(run.id, patch);
  };

  ask.replaceChildren(
    h("h2", { id: "ask-title" }, "Sửa nhanh tên & nhãn hiển thị"),
    h("p.small.soft", null, "Chỉnh trực tiếp chữ hiển thị mà không gọi AI và không tốn lượt. Nếu muốn thêm/bớt chức năng hoặc đổi logic, hãy dùng mục Yêu cầu sửa mô tả."),
    h("div.tweak-list", null,
      h("label.field", null, h("span", null, "Tên app"), appName),
      h("label.field", null, h("span", null, "Mô tả ngắn"), summary),
      ...featInputs.map((f, idx) => h("div.tweak-feat", null,
        h("span.eyebrow", null, `Chức năng ${idx + 1} (${f.name})`),
        h("label.field", null, h("span", null, "Tên hiển thị"), f.title),
        h("label.field", null, h("span", null, "Mô tả"), f.description),
        ...f.fields.map((x) => h("label.field", null, h("span.small", null, `Nhãn trường (${x.name})`), x.input)),
      )),
    ),
    h("div.row", null,
      h("button", { onclick: () => ask.close("") }, "Hủy"),
      h("button.primary", { onclick: submit }, "Lưu thay đổi (0 lượt gọi)")),
  );
  ask.returnValue = "";
  ask.showModal();
  appName.focus();
}

/** Hộp thoại xem ảnh phóng to, hỗ trợ phím mũi tên và chế độ So sánh Điện thoại / Máy tính. */
export function photoDialog(photo, list, index, allShots, photoUrl) {
  let compare = false;

  function render(idx) {
    const shot = list[idx];
    const sibling = allShots.find((s) => s.screen === shot.screen && s.size !== shot.size && !s.error);
    const move = (step) => render((idx + step + list.length) % list.length);
    const pressed = photo.contains(document.activeElement) ? document.activeElement.textContent : "";

    const body = compare && sibling
      ? h("div.frame", { tabIndex: 0 }, h("div.compare-grid", null,
          ...[shot, sibling].sort((a, b) => (a.size === "dien-thoai" ? -1 : 1)).map((item) => h("div.compare-pane", null,
            h("span.eyebrow", null, item.size === "dien-thoai" ? "Điện thoại" : "Máy tính"),
            h("img", { src: photoUrl(item), alt: item.title }),
          )),
        ))
      : h("div.frame", { tabIndex: 0 }, h("img", { src: photoUrl(shot), alt: shot.title }));

    photo.replaceChildren(
      h("div.row", null,
        h("div", null, h("h2", null, shot.title), h("span.small.soft", null, `${idx + 1}/${list.length} · ${shot.size === "dien-thoai" ? "Điện thoại" : "Máy tính"}`)),
        h("div.row", null,
          sibling && h(compare ? "button.on" : "button", { onclick: () => { compare = !compare; render(idx); } }, icon("compare"), "So sánh 2 cỡ"),
          h("button", { onclick: () => move(-1) }, "Trước"),
          h("button", { onclick: () => move(1) }, "Sau"),
          h("button", { onclick: () => photo.close() }, "Đóng"),
        ),
      ),
      body,
    );
    photo.onkeydown = (e) => {
      if (e.key === "ArrowLeft") move(-1);
      if (e.key === "ArrowRight") move(1);
    };
    if (!photo.open) photo.showModal();
    ([...photo.querySelectorAll("button")].find((b) => b.textContent === pressed) ?? photo.querySelector(".frame")).focus();
  }

  render(index);
}

/** Nút ba chấm mở một danh sách việc. items là hàm, gọi lúc mở để luôn đúng với trạng thái mới nhất. */
export function menuButton(label, items) {
  const list = h("div.menu", { popover: "auto" });
  const button = h("button.icon-btn", { "aria-label": label, title: label }, icon("more"));
  button.popoverTargetElement = list;
  list.addEventListener("beforetoggle", (e) => {
    if (e.newState !== "open") return;
    list.replaceChildren(...items().filter(Boolean));
    const box = button.getBoundingClientRect();
    list.style.top = `${box.bottom + 6}px`;
    list.style.right = `${Math.max(8, document.documentElement.clientWidth - box.right)}px`;
  });
  list.addEventListener("click", (e) => { if (e.target.closest("a, button")) list.hidePopover(); });
  return [button, list];
}

/** Hộp tìm nhanh và lệnh toàn cục (Ctrl+K). */
export function paletteDialog(el, ctx) {
  let active = 0;
  const input = h("input", { type: "search", placeholder: "Tìm mọi app (kể cả chạy thử, đã ẩn) hoặc gõ lệnh...", "aria-label": "Tìm nhanh" });
  const listEl = h("div.pal-list");

  function entries() {
    const q = bare(input.value.trim());
    const actions = [
      { kind: "Lệnh", title: "Tạo app mới", hint: "Mới", run: () => { location.hash = "#new"; } },
      { kind: "Lệnh", title: "Về trang chính", hint: "Trang", run: () => { location.hash = "#"; } },
      { kind: "Lệnh", title: "Xem thống kê và hạn mức", hint: "Trang", run: () => { location.hash = "#stats"; } },
      { kind: "Lệnh", title: "Kiểm tra máy và dọn dung lượng", hint: "Trang", run: () => { location.hash = "#system"; } },
      { kind: "Lệnh", title: "Đọc lại hạn mức Antigravity", hint: "Hạn mức", run: () => ctx.readQuota() },
      { kind: "Lệnh", title: `Đổi giao diện (${THEME_META[getTheme()].label})`, hint: "Sáng, tối", run: () => ctx.toggleTheme() },
      { kind: "Lệnh", title: "Thu gọn / Mở rộng cột trái", hint: "Cột trái", run: () => ctx.toggleSide() },
      { kind: "Lệnh", title: "Xem hướng dẫn và phím tắt", hint: "Trang", run: () => { location.hash = "#guide"; } },
    ];
    const apps = (ctx.state?.runs ?? []).map((r) => ({
      kind: r.mock ? "Chạy thử" : r.hidden ? "Đã ẩn" : "App",
      title: r.name,
      hint: STATE[r.state] ?? r.state,
      run: () => { location.hash = `#${r.id}`; },
    }));
    const all = [...apps, ...actions];
    return q ? all.filter((x) => bare(`${x.title} ${x.kind} ${x.hint}`).includes(q)) : all.slice(0, 14);
  }

  function render() {
    const items = entries();
    active = Math.max(0, Math.min(active, items.length - 1));
    listEl.replaceChildren(...(items.length
      ? items.map((item, i) => h(i === active ? "button.pal-item.active" : "button.pal-item", {
          onclick: () => { el.close(); item.run(); },
          onmouseenter: () => { active = i; },
        }, h("span", null, item.title), h("span.small.soft", null, `${item.kind} · ${item.hint}`)))
      : [h("p.small.soft", { style: { padding: "10px" } }, "Không tìm thấy kết quả phù hợp.")]));
  }

  input.addEventListener("input", () => { active = 0; render(); });
  input.addEventListener("keydown", (e) => {
    const items = entries();
    if (e.key === "ArrowDown") { e.preventDefault(); active = (active + 1) % Math.max(1, items.length); render(); }
    else if (e.key === "ArrowUp") { e.preventDefault(); active = (active - 1 + Math.max(1, items.length)) % Math.max(1, items.length); render(); }
    else if (e.key === "Enter" && items[active]) { e.preventDefault(); el.close(); items[active].run(); }
  });

  el.replaceChildren(
    h("div.row", { style: { justifyContent: "space-between" } }, h("span.eyebrow", null, "Tìm nhanh & Lệnh"), h("span.kbd", null, "Esc để đóng")),
    input,
    listEl,
  );
  render();
  if (!el.open) el.showModal();
  input.focus();
}
