// Trang factory. Mọi chữ lấy từ máy chủ đều đưa vào bằng textContent, vì có phần do AI viết.
const $ = (id) => document.getElementById(id);
const side = $("side"), main = $("main"), ask = $("ask"), photo = $("photo"), toast = $("toast");

const STATE = {
  running: "Đang làm", needs_approval: "Chờ duyệt đặc tả", needs_review: "Chờ bạn dùng thử", paused: "Tạm dừng",
  interrupted: "Bị ngắt", failed: "Chưa đạt", accepted: "Đã duyệt", stopped: "Đã dừng",
};
const STEPS = { tester: "Viết test", test_checks: "Thử bài test", coder: "Viết code", checks: "Build và chạy test", review: "Soát code" };
const LOG_STEPS = {
  ...STEPS, guard: "Kiểm tra yêu cầu", analyst: "Phân tích yêu cầu", architect: "Chọn quan hệ", revise: "Sửa đặc tả", approve: "Duyệt đặc tả", quota: "Đọc hạn mức",
  release: "Kiểm tra bản giao", accept: "Duyệt app", fix: "Yêu cầu sửa", shots: "Chụp màn hình", review_ui: "Soát giao diện", color: "Đổi màu",
};
const RESULTS = { pass: "Đạt", fail: "Chưa đạt", ok: "Xong", error: "Lỗi", approved: "Đã duyệt", accepted: "Đã duyệt", requested: "Đã nhận", fixed: "Đã sửa", kept_old: "Giữ bản cũ", cancelled: "Đã bỏ", blocked: "Bị chặn", not_reviewed: "Không có kết quả", timeout: "Quá thời gian", quota: "Hết hạn mức", unsafe: "Không an toàn" };
const SEVERITY = { high: "Nặng", medium: "Vừa", low: "Nhẹ" };
const TABS = { spec: "Đặc tả", line: "Tiến độ", try: "Dùng thử", shots: "Màn hình", review: "Nhận xét", log: "Nhật ký" };
const QUOTA = { "gemini-weekly": "Antigravity, tuần này", "gemini-5h": "Antigravity, 5 giờ" };

let state = null, run = null, shownRun = "", shownSide = "", busy = false, seenJob = null;
const drafts = {}, picked = new Set();
let sending = null, composing = false; // việc vừa gửi kèm ô nhập của nó; đang gõ dở một chữ có dấu
let size = "dien-thoai", search = "", before = null; // before: trạng thái các app ở lần cập nhật trước, để biết app nào vừa xong

// ── Công cụ ─────────────────────────────────────────────────────────────

/** Tạo phần tử: h("p.small", {onclick}, "chữ", phần tử con). */
function h(tag, attrs, ...children) {
  const [name, ...classes] = tag.split(".");
  const element = document.createElement(name);
  if (classes.length) element.className = classes.join(" ");
  for (const [key, value] of Object.entries(attrs ?? {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key.startsWith("on")) element.addEventListener(key.slice(2), value);
    else if (key in element && key !== "list") element[key] = value;
    else element.setAttribute(key, value === true ? "" : value);
  }
  element.append(...children.flat(3).filter((c) => c !== null && c !== undefined && c !== false));
  return element;
}

const ICONS = { ok: "M4 9.5l3.2 3.2L14 6", bad: "M5 5l8 8M13 5l-8 8", now: "M9 2.5a6.5 6.5 0 1 1-6.5 6.5", none: "M6 9h6" };
function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"), path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  svg.setAttribute("viewBox", "0 0 18 18");
  svg.setAttribute("aria-hidden", "true");
  for (const [k, v] of Object.entries({ d: ICONS[name], fill: "none", stroke: "currentColor", "stroke-width": 2, "stroke-linecap": "round", "stroke-linejoin": "round" })) path.setAttribute(k, v);
  svg.append(path);
  return svg;
}

const duration = (s) => (s < 60 ? `${Math.round(s)} giây` : s < 3600 ? `${Math.round(s / 60)} phút` : `${Math.floor(s / 3600)} giờ ${Math.round((s % 3600) / 60)} phút`);
const when = (t) => `${t.slice(9, 11)}:${t.slice(11, 13)} ngày ${t.slice(6, 8)}/${t.slice(4, 6)}`;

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

let hide;
function say(text) {
  toast.textContent = text;
  toast.classList.add("show");
  clearTimeout(hide);
  hide = setTimeout(() => toast.classList.remove("show"), 6000);
}

/** Chạy một việc rồi tải lại. Khóa mọi nút trong lúc chờ, lỗi thì báo. */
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

/** Hỏi trước khi làm. Trả về true nếu người dùng đồng ý. */
function confirm(title, text, yes) {
  return new Promise((resolve) => {
    ask.replaceChildren(
      h("h2", { id: "ask-title" }, title), h("p", null, text),
      h("div.row", null, h("button", { onclick: () => ask.close("") }, "Để sau"), h("button.primary", { onclick: () => ask.close("yes") }, yes)));
    ask.returnValue = "";
    ask.addEventListener("close", () => resolve(ask.returnValue === "yes"), { once: true });
    ask.showModal();
  });
}

/** Xem trước số lần gọi, hỏi, rồi mới chạy. */
async function launch(command, options, title, yes, tab, draftKey) {
  // Giữ app lúc bấm nút. Người dùng có thể chuyển sang app khác trong lúc chờ.
  const id = command === "new" ? null : run.id, name = run?.name, version = run?.version, from = location.hash;
  let seen;
  say("Đang xem trước số lần gọi...");
  if (!(await act(async () => { seen = await call("/api/preview", { command, run_id: id, options }); }))) return;
  toast.classList.remove("show");
  if (location.hash !== from) return;
  if (id && run?.version !== version) return say("Đặc tả vừa thay đổi. Hãy đọc lại trước khi chạy.");
  if (!(await confirm(title, [id && `App: ${name}`, seen.text, seen.quota].filter(Boolean).join("\n"), yes))) return;
  await act(async () => {
    const started = await call("/api/start", { command, run_id: id, options, confirm: seen.confirm });
    sending = { id: started.id, draftKey };
    picked.clear();
    if (tab) location.hash = `${id}/${tab}`;
  });
}

const quick = (id, command, options, done) => act(async () => { await call("/api/quick", { command, run_id: id, options }); if (done) say(done); });

/** Hỏi rồi duyệt đúng app đang xem lúc bấm. */
async function accept() {
  const { id, name } = run, { done, total } = tried();
  if (await confirm("Duyệt app này?", `App: ${name}\nBạn đã đánh dấu ${done} trên ${total} việc cần thử.\nSau khi duyệt bạn vẫn dùng thử và yêu cầu sửa được.`, "Duyệt app")) await quick(id, "accept", {}, "Đã duyệt app");
}

/** Ô nhập giữ nội dung đang viết khi trang vẽ lại. */
function draft(tag, key, attrs) {
  return h(tag, { value: drafts[key] ?? "", oninput: (e) => { drafts[key] = e.target.value; }, id: key, ...attrs });
}

/** Đổi tên hiện trên trang. */
function rename() {
  const { id, name } = run;
  const input = h("input", { type: "text", id: "new-name", value: name, maxLength: 60, onkeydown: (e) => { if (e.key === "Enter") { e.preventDefault(); ask.close("yes"); } } });
  ask.replaceChildren(
    h("h2", { id: "ask-title" }, "Đổi tên trong danh sách"),
    h("label.field", null, h("span", null, "Tên mới"), input, h("span.small.soft", null, "Chỉ đổi trên trang này, không đổi tên trong app. Để trống thì lấy lại tên cũ.")),
    h("div.row", null, h("button", { onclick: () => ask.close("") }, "Để sau"), h("button.primary", { onclick: () => ask.close("yes") }, "Đổi tên")));
  ask.returnValue = "";
  ask.addEventListener("close", () => { if (ask.returnValue === "yes") act(() => call("/api/mark", { run_id: id, name: input.value })); }, { once: true });
  ask.showModal();
  input.select();
}

const hideApp = () => { const { id, hidden } = run; return act(async () => { await call("/api/mark", { run_id: id, hidden: !hidden }); say(hidden ? "App đã hiện lại trong danh sách" : "Đã ẩn app. Xem lại ở nhóm Đã ẩn cuối danh sách"); }); };

// ── Báo khi xong ────────────────────────────────────────────────────────

const canNotify = "Notification" in window;

/** Báo khi một app vừa rời trạng thái đang làm. Chỉ báo khi người dùng đang ở cửa sổ khác. */
function notify() {
  const now = Object.fromEntries(state.runs.map((r) => [r.id, r]));
  for (const [id, r] of Object.entries(now)) {
    if (before?.[id] !== "running" || r.state === "running" || state.job?.stopped || (!document.hidden && document.hasFocus())) continue;
    if (canNotify && Notification.permission === "granted") {
      const note = new Notification(r.name, { body: STATE[r.state], icon: "/icon.svg", tag: id });
      note.onclick = () => { focus(); location.hash = id; note.close(); };
    }
  }
  before = Object.fromEntries(state.runs.map((r) => [r.id, r.state]));
}

function notifyButton() {
  if (!canNotify || Notification.permission === "denied") return null;
  if (Notification.permission === "granted") return h("span.small.soft", null, "Sẽ báo khi xong");
  return h("button.ghost", { onclick: async () => { await Notification.requestPermission(); draw(true); } }, "Báo khi xong");
}

// ── Danh sách app ───────────────────────────────────────────────────────

const apps = h("div");
side.append(h("div.brand", null, "AI Factory", h("a.button.primary", { href: "#new" }, "Tạo app")),
  h("input.search", { type: "search", placeholder: "Tìm app", "aria-label": "Tìm app", oninput: (e) => { search = e.target.value; drawSide(); } }), apps);
/** Chữ thường không dấu, để gõ "gop y" vẫn ra "Góp ý". */
const bare = (text) => text.normalize("NFD").replace(/\p{M}/gu, "").replace(/đ/gi, "d").toLowerCase();

function drawSide() {
  const { id } = route(), wanted = bare(search.trim());
  const item = (r) => h("a.item", { href: `#${r.id}`, "aria-current": r.id === id ? "page" : null },
    h("b", null, r.name), h("span.small.soft", null, h(`span.state.${r.state}`, null, STATE[r.state]), h("span.num", null, when(r.time))));
  const all = state.runs.filter((r) => bare(r.name).includes(wanted));
  const active = all.filter((r) => r.state === "running"), idle = all.filter((r) => r.state !== "running");
  const hidden = idle.filter((r) => r.hidden), seen = idle.filter((r) => !r.hidden);
  const rest = seen.filter((r) => r.mock || r.state === "stopped"), real = seen.filter((r) => !rest.includes(r));
  const group = (title, runs) => runs.length > 0 && h("div.group", null, h("h2", null, title), runs.map(item));
  const opened = new Set([...apps.querySelectorAll("details[open]")].map((d) => d.dataset.name));
  const folded = (name, title, runs) => {
    if (!runs.length) return null;
    const box = h("details.group", { open: wanted !== "" || opened.has(name) || runs.some((r) => r.id === id) }, h("summary", null, `${title} (${runs.length})`), runs.map(item));
    box.dataset.name = name;
    return box;
  };
  side.querySelector(".search").hidden = state.runs.length < 6;
  apps.replaceChildren(...[group("Đang chạy", active), group("Cần bạn xử lý", real.filter((r) => r.state !== "accepted")), group("Đã duyệt", real.filter((r) => r.state === "accepted")),
    folded("rest", "Chạy thử và đã dừng", rest), folded("hidden", "Đã ẩn", hidden),
    !all.length && h("p.soft.group", null, wanted ? "Không có app nào khớp." : "Chưa có app nào.")].filter(Boolean));
}

// ── Tạo app ─────────────────────────────────────────────────────────────

function drawNew() {
  const mode = drafts.mode ?? "real";
  const choice = (value, title, text) => h("label", null, h("input", { type: "radio", name: "mode", value, checked: mode === value, onchange: () => { drafts.mode = value; } }), title, h("span.small.soft", null, text));
  const submit = async () => {
    const request = (drafts.request ?? "").trim();
    if (!request) { say("Hãy viết yêu cầu trước."); return $("request").focus(); }
    const agent = drafts.mode ?? "real";
    await launch("new", { request, agent }, "Tạo đặc tả cho app mới?", agent === "real" ? "Gọi model" : "Chạy thử", null, "request");
  };
  return [h("a.back", { href: "#" }, "‹ Danh sách"),
    h("div.new", null,
      h("div.head", null, h("h1", null, "Bạn muốn tạo app gì?"), h("p.soft.prose", null, "Factory viết đặc tả trước. Bạn đọc và duyệt thì nó mới viết code.")),
      h("label.field", null, h("span", null, "Yêu cầu"), draft("textarea", "request", { maxLength: 4000, placeholder: "Ví dụ: App ghi chi tiêu cá nhân, có số tiền, ngày, loại chi tiêu và lọc theo loại" }),
        h("span.small.soft", null, "Chỉ dùng thông tin giả. Factory chặn yêu cầu có mật khẩu, API key hay dữ liệu cá nhân bị cấm.")),
      h("fieldset.choices", null, h("legend", null, "Cách chạy"),
        choice("real", "Model thật", "Dùng Gemini, dự phòng Groq. Trang sẽ báo số lần gọi trước khi chạy."),
        choice("mock", "Chạy thử", "Dùng bài soạn sẵn để xem cách factory làm việc, không tốn lượt gọi.")),
      h("div.row", null, h("button.primary", { onclick: submit, disabled: working() }, "Tạo đặc tả"), working() && h("span.soft", null, "Đang có việc khác chạy, đợi xong rồi tạo.")),
      lastWord())];
}

/** Kết quả của lệnh tạo app vừa hỏng, khi chưa có lần chạy nào để mở. */
function lastWord() {
  const job = state.job;
  if (!job || job.command !== "new" || job.run_id) return null;
  if (job.running) return h("p.running", { role: "status" }, "Đang gửi yêu cầu...");
  return h("div.block", null, h("h2", null, "Chưa tạo được đặc tả"), h("pre.console", { tabIndex: 0 }, job.lines.join("\n")));
}

const working = () => state.job?.running === true;

// ── Chi tiết ────────────────────────────────────────────────────────────

function nextStep() {
  const mine = state.job?.run_id === run.id ? state.job : null;
  const off = working();
  const wait = off ? " Đang có việc khác chạy." : "";
  const note = (text, ...buttons) => [h("p.now", null, text), h("div.row", null, buttons)];
  const button = (title, onclick, primary) => h(primary ? "button.primary" : "button", { onclick, disabled: off }, title);
  const reason = run.reason ? `${run.reason.replace(/\.$/, "")}. ` : "";
  const resume = (options, title) => () => launch("resume", options, title, "Chạy tiếp", "line");
  const redo = !run.fix && (run.state === "failed" || run.tests_changed) && button("Viết lại cả bài test", resume({ "redo-tests": true }, "Viết lại bài test và code?"));
  const cancel = run.fix && button("Bỏ việc sửa", () => launch("resume", { "cancel-fix": true }, "Bỏ việc sửa?", "Bỏ, giữ bản cũ"));
  switch (run.state) {
    case "running":
      if (!mine) return note("Factory đang làm app này trong một cửa sổ khác.", notifyButton());
      return note(mine.lines.at(-1)?.trim() || "Đang bắt đầu...", notifyButton(),
        h("button", { onclick: async () => (await confirm("Dừng việc đang chạy?", "Lần gọi agent đang dở sẽ mất, phần đã xong vẫn giữ. Bạn chạy tiếp được bất cứ lúc nào.", "Dừng lại")) && act(() => call("/api/stop", {})) }, "Dừng"));
    case "needs_approval":
      return note(`Đọc đặc tả bên dưới. Đúng ý bạn thì duyệt để factory viết app.${wait}`,
        button("Duyệt và viết app", () => launch("approve", {}, "Duyệt đặc tả và viết app?", "Duyệt và chạy", "line"), true));
    case "paused": case "interrupted":
      return note((run.state === "interrupted" ? "Lần chạy trước bị ngắt giữa chừng. Phần đã xong vẫn còn." : reason) + wait,
        cancel, redo, button("Chạy tiếp", resume({}, "Chạy tiếp?"), true));
    case "failed":
      return note(reason + wait, cancel, redo,
        button("Thử viết code lại", resume({}, "Làm lại chức năng chưa đạt?"), true));
    case "needs_review":
      return note(`${reason}App đã đạt mọi bài test tự động. Hãy mở app, thử các việc trong tab Dùng thử, rồi duyệt hoặc yêu cầu sửa.${wait}`,
        button("Duyệt app", accept),
        !run.trial && button("Dùng thử", openApp, true));
    case "accepted":
      return note("Bạn đã duyệt app này.", !run.trial && button("Dùng thử", openApp, true));
    default:
      return note(`${reason}Muốn làm lại thì tạo app mới.`);
  }
}

const openApp = () => { say("Đang mở app..."); return act(async () => { await call("/api/try", { run_id: run.id }); location.hash = `${run.id}/try`; say("App đã mở. Bấm Mở app để vào dùng"); }); };

/** Lệnh hỏng mà trạng thái app không đổi, ví dụ sửa đặc tả không được. Không báo thì người dùng tưởng đã xong. */
function jobFailed() {
  const job = state.job;
  if (job?.run_id !== run.id || job.running || job.stopped || !job.code || ["failed", "paused"].includes(run.state)) return null;
  const what = { revise: "Chưa sửa được đặc tả, bên dưới vẫn là bản cũ.", fix: "Bản sửa không dùng được.", new: "Chưa tạo được đặc tả." }[job.command] ?? "Lệnh vừa chạy bị lỗi.";
  return h("section.alert", { "aria-label": "Việc vừa chạy bị lỗi" }, h("p", null, `${what} ${job.lines.slice(-2).join(" ").trim()}`));
}

function trialBar() {
  if (!run.trial) return null;
  return h("section.trial", { "aria-label": "App đang mở" }, h("p", null, "App đang mở tại ", h("a", { href: run.trial.url, target: "_blank", rel: "noopener" }, run.trial.url)),
    h("div.row", null, h("button.ghost", { onclick: () => act(() => call("/api/close", {})) }, "Đóng app"), h("a.button.primary", { href: run.trial.url, target: "_blank", rel: "noopener" }, "Mở app")));
}

/** Đang ở chức năng nào, bước nào, còn khoảng bao lâu. */
function progressBar() {
  const p = run.progress;
  if (!p) return null;
  const bar = h("span");
  bar.style.width = `${p.percent}%`;
  const time = [p.elapsed !== null && `Đã chạy ${p.elapsed} phút`, p.left !== null ? `còn khoảng ${p.left} phút` : "chưa đủ số liệu để ước tính"].filter(Boolean).join(", ");
  return h("div.progress", null,
    h("p.step", null, p.number ? `Chức năng ${p.number}/${p.features}: ${p.feature}, đang ${p.step}` : `Đang ${p.step}`),
    h("div.bar", { role: "progressbar", "aria-valuenow": p.percent, "aria-valuemin": 0, "aria-valuemax": 100, "aria-label": "Tiến độ" }, bar),
    h("p.small.soft.num", null, `${p.percent}%. ${time}`));
}

/** Khung nổi bật đầu trang: tên app, trạng thái và việc tiếp theo. */
function stage() {
  return h("header.stage", null,
    h("div.top", null, h("h1", null, run.name), h("div.row", null, h("button.ghost", { onclick: rename }, "Đổi tên"), h("button.ghost", { onclick: hideApp }, run.hidden ? "Hiện lại" : "Ẩn"))),
    h("p.soft", null, h(`span.pill.${run.state}`, null, STATE[run.state]), run.mock && "Chạy thử bằng bài soạn sẵn, không phải model thật"),
    progressBar(), h("div.act", null, nextStep()), trialBar());
}

// ── Dùng thử ────────────────────────────────────────────────────────────

/** Việc đã đánh dấu, lưu trong trình duyệt này. Đặc tả mới thì thử lại từ đầu. */
const triedKey = () => `da-thu|${run.id}|${run.version}`;
function triedSet() {
  try { return new Set(JSON.parse(localStorage.getItem(triedKey()) ?? "[]")); } catch { return new Set(); }
}
function tried() {
  const marked = triedSet(), all = run.tries.flatMap((g) => g.items.map((x) => `${g.feature}|${x}`));
  return { done: all.filter((x) => marked.has(x)).length, total: all.length };
}

function tryPanel() {
  if (!run.tries.length) return [h("p.soft", null, "Dùng thử được sau khi app đạt mọi bài test.")];
  const marked = triedSet(), { done, total } = tried();
  const toggle = (key) => (e) => {
    e.target.checked ? marked.add(key) : marked.delete(key);
    try { localStorage.setItem(triedKey(), JSON.stringify([...marked])); } catch { say("Trình duyệt không cho lưu dấu đã thử"); }
    draw(true);
  };
  const wrong = (feature, text) => () => {
    drafts[`feature-${run.id}`] = feature;
    // Giữ điều đang viết dở, và gom được nhiều chỗ sai vào một lần sửa.
    drafts[`fix-${run.id}`] = [drafts[`fix-${run.id}`]?.trim(), `Thử việc này chưa đúng: ${text}\nĐiều tôi thấy: `].filter(Boolean).join("\n");
    location.hash = `${run.id}/review`;
    setTimeout(() => { const box = $(`fix-${run.id}`); box?.scrollIntoView({ block: "center" }); box?.focus(); box?.setSelectionRange(box.value.length, box.value.length); }, 400);
  };
  return [
    h("div.block", null, h("h2", null, "Tài khoản để đăng nhập"), h("p.prose", null, "Người dùng thường: member@example.com. Admin: admin@example.com. Mật khẩu của cả hai: mat-khau-mau")),
    h("div.block", null, h("h2", null, `Việc cần thử, đã xong ${done}/${total}`), h("p.soft.prose", null, "Danh sách lấy từ đặc tả bạn đã duyệt. Mọi việc đều đúng thì duyệt app."),
      run.tries.map((g) => h("section.tries", null, h("h3", null, g.title), h("ul", null, g.items.map((text) => {
        const key = `${g.feature}|${text}`;
        return h("li", null, h("label", null, h("input", { type: "checkbox", checked: marked.has(key), onchange: toggle(key) }), h("span", null, text)),
          !run.fix && h("button.quiet.small", { onclick: wrong(g.feature, text), "aria-label": `Báo sai: ${text}` }, "Báo sai"));
      }))))),
  ];
}

/** Bản đặc tả này khác bản trước ở đâu. */
function changesBlock() {
  if (!run.changes.length) return null;
  const words = { "+": "Thêm", "-": "Bỏ", "~": "Đổi" }, looks = { "+": "added", "-": "removed", "~": "changed" };
  return h("section.changes", null, h("h2", null, "Khác với bản trước"),
    h("ul", null, run.changes.map((c) => h("li", null, h(`span.tag.${looks[c.sign]}`, null, words[c.sign]), h("span", null, `${c.where}: ${c.text}`)))));
}

function specPanel() {
  const spec = run.spec, choosing = run.state === "needs_approval";
  if (!spec) return [h("p.soft", null, "Chưa có đặc tả.")];
  const who = (f) => (f.parent ? `Thuộc ${f.parent}, hiện trong từng mục. ` : "")
    + (f.kind === "toggle" ? "Mỗi người bật một lần, có số đếm." : (f.visibility === "private" ? "Chỉ người tạo xem được." : "Mọi người xem được, chỉ người tạo sửa được.") + (f.admin ? " Admin quản lý được tất cả." : ""));
  const list = (title, items) => h("div.block", null, h("h2", null, title), items.length ? h("ul.bullets", null, items.map((x) => h("li", null, x))) : h("p.soft", null, "Không có"));
  return [
    changesBlock(), h("p.prose", null, spec.summary),
    choosing && h("fieldset.colors", null, h("legend", null, "Màu của app"), state.palettes.map((p) => {
      const swatch = h("span.swatch");
      swatch.style.background = p.accent;
      return h("button", { "aria-pressed": String(p.name === spec.color), disabled: working(), onclick: () => p.name !== spec.color && quick(run.id, "color", { name: p.name }) }, swatch, p.label);
    })),
    h("div.block", null, h("h2", null, "Chức năng"), spec.features.map((f) => h("section.feature", null,
      h("h3", null, f.title), h("p.prose", null, f.description), h("p.small.soft.prose", null, who(f)),
      f.fields.length > 0 && h("div.scroll", null, h("table", null, h("thead", null, h("tr", null, ["Trường", "Kiểu", "Quy định"].map((x) => h("th", { scope: "col" }, x)))),
        h("tbody", null, f.fields.map((x) => h("tr", null, h("td", null, x.label), h("td", null, x.type),
          h("td", null, [x.choices.join(" / "), x.required && "bắt buộc", x.min !== null && `từ ${x.min} trở lên`, x.filter && "có bộ lọc"].filter(Boolean).join(", ") || h("span.soft", null, "Không bắt buộc"))))))),
      f.acceptance.length > 0 && h("div", null, h("p", null, "Yêu cầu riêng:"), h("ul.bullets", null, f.acceptance.map((x) => h("li", null, x)))),
      f.ui_notes.length > 0 && h("div", null, h("p", null, "Hình thức, không được kiểm tra tự động:"), h("ul.bullets", null, f.ui_notes.map((x) => h("li", null, x))))))),
    list("AI tự giả định, hãy kiểm tra", spec.assumptions), list("Sẽ không làm", spec.out_of_scope),
    !["running", "stopped"].includes(run.state) && !run.fix && h("div.block", null,
      h("label.field", null, h("span", null, "Yêu cầu sửa đặc tả"), draft("textarea", `revise-${run.id}`, { maxLength: 4000, placeholder: "Ví dụ: thêm trường ghi chú, không bắt buộc" }),
        !choosing && h("span.small.soft", null, "Đặc tả mới cần duyệt lại. Chức năng không đổi thì không phải làm lại.")),
      h("div.row", null, h("button", { disabled: working(), onclick: () => sendNote(`revise-${run.id}`, "revise", (note) => ({ note }), "Sửa đặc tả?", "Gửi yêu cầu") }, "Gửi yêu cầu sửa")))];
}

async function sendNote(key, command, options, title, yes) {
  const note = (drafts[key] ?? "").trim();
  if (!note) { say("Hãy viết điều cần sửa trước."); return $(key).focus(); }
  await launch(command, options(note), title, yes, command === "revise" ? "spec" : "line", key);
}

function cell(data) {
  const text = { ok: "Đạt", bad: "Chưa đạt", now: "Đang làm", none: "Chưa làm" }[data.state];
  const failed = (data.checks ?? []).find(([, passed]) => !passed);
  return h(`div.cell.${data.state}`, { title: data.note || null }, icon(data.state), h("span", null, text),
    data.times > 0 && h("span.small.num", null, [data.times > 1 && `${data.times} lần`, duration(data.seconds), failed && `lỗi ở ${failed[0]}`].filter(Boolean).join(", ")));
}

function linePanel() {
  const { features, app } = run.line, mine = state.job?.run_id === run.id ? state.job : null;
  const quota = run.quota.filter((q) => QUOTA[q.id]);
  const percent = (x) => `${(x * 100).toLocaleString("vi", { maximumFractionDigits: 1 })}%`;
  const fact = (name, value) => h("div", null, h("dt", null, name), h("dd.num", null, value));
  return [
    features.length > 0 ? h("div.scroll", null, h("table.line", null,
      h("thead", null, h("tr", null, h("th", { scope: "col" }, "Chức năng"), Object.values(STEPS).map((x) => h("th", { scope: "col" }, x)))),
      h("tbody", null, features.map((f) => h("tr", null, h("th", { scope: "row" }, f.title, f.fixing && h("div.small.running", null, "Đang sửa theo yêu cầu")), Object.keys(STEPS).map((s) => h("td", null, cell(f.cells[s]))))))))
      : h("p.soft.prose", null, run.state === "needs_approval" ? "Factory bắt đầu viết app sau khi bạn duyệt đặc tả." : "Chưa có chức năng nào được viết."),
    features.length > 0 && h("div.block", null, h("h2", null, "Cả app"), h("div.facts", null, Object.entries(app).map(([s, data]) => h("div", null, h("p.small.soft", null, LOG_STEPS[s]), cell(data))))),
    mine && h("div.block", null, h("h2", null, mine.running ? "Đang diễn ra" : mine.stopped ? "Việc vừa dừng" : "Việc vừa chạy"), h("pre.console", { tabIndex: 0, id: "console" }, mine.lines.join("\n") || "Đang bắt đầu...")),
    h("div.block", null, h("h2", null, "Đã dùng"), h("dl.facts", null,
      fact("Thời gian làm việc", duration(run.seconds)), fact("Viết đặc tả", `${run.calls.spec} lần gọi`), fact("Viết test và code", `${run.calls.code} lần gọi`), fact("Soát", `${run.calls.review} lần gọi`),
      quota.map((q) => fact(QUOTA[q.id], `còn ${percent(q.after)}, lúc đầu ${percent(q.before)}`)))),
  ];
}

const photoUrl = (shot) => `/shots/${run.id}/${shot.id}.jpg?${run.version}-${run.log.length}`;

function shotsPanel() {
  const ui = run.reviews?.ui;
  const again = h("button", { disabled: working(), onclick: () => act(() => call("/api/start", { command: "shots", run_id: run.id, options: {} })) }, "Chụp màn hình");
  if (!ui) return [h("p.soft.prose", null, run.reviews ? "Chưa có ảnh của bản hiện tại. Factory chụp bằng dữ liệu mẫu, không gọi model." : "Factory chụp màn hình sau khi app đạt mọi bài test."), run.reviews && h("div.row", null, again)];
  const mine = ui.shots.filter((s) => s.size === size), about = (s) => ui.findings.filter((f) => f.screen === s.id).length;
  const good = mine.filter((s) => !s.error);
  return [
    h("div.row", { role: "group", "aria-label": "Cỡ màn hình" }, [["dien-thoai", "Điện thoại"], ["may-tinh", "Máy tính"]].map(([value, title]) =>
      h(value === size ? "button.primary" : "button", { "aria-pressed": String(value === size), onclick: () => { size = value; draw(true); } }, title)),
    h("span.soft.small", null, "Ảnh chụp với dữ liệu mẫu"), !ui.seen && ui.shots.some((s) => s.error) && again),
    h(size === "may-tinh" ? "div.showcase.shots.big" : "div.showcase.shots", null, mine.map((s) => h("div.shot", null,
      s.error ? h("p.warn", null, "Không chụp được") : h("button", { "aria-label": `Phóng to ảnh ${s.title}`, onclick: () => show(good, good.indexOf(s)) }, h("img", { src: photoUrl(s), alt: s.title, loading: "lazy" })),
      h("p.small", null, s.title), about(s) > 0 && h("a.small", { href: `#${run.id}/review` }, `${about(s)} nhận xét`), s.overflow && h("p.small.warn", null, "Nội dung tràn ra ngoài màn hình")))),
  ];
}

function show(list, index) {
  const move = (step) => show(list, (index + step + list.length) % list.length), shot = list[index];
  const pressed = photo.contains(document.activeElement) ? document.activeElement.textContent : "";
  photo.replaceChildren(
    h("div.row", null, h("h2", null, shot.title), h("div.row", null, h("button", { onclick: () => move(-1) }, "Trước"), h("button", { onclick: () => move(1) }, "Sau"), h("button", { onclick: () => photo.close() }, "Đóng"))),
    h("div.frame", { tabIndex: 0 }, h("img", { src: photoUrl(shot), alt: shot.title })));
  photo.onkeydown = (e) => { if (e.key === "ArrowLeft") move(-1); if (e.key === "ArrowRight") move(1); };
  if (!photo.open) photo.showModal();
  ([...photo.querySelectorAll("button")].find((b) => b.textContent === pressed) ?? photo.querySelector(".frame")).focus();
}

function reviewPanel() {
  const { code, ui } = run.reviews ?? {};
  if (!code) return [h("p.soft", null, "Agent soát app sau khi app đạt mọi bài test.")];
  const shown = new Set();
  const waiting = code.some((f) => f.findings === null) || !ui?.seen;
  const finding = (kind, feature, number, f, where, shot) => {
    const key = JSON.stringify([run.id, kind, feature, number, f.problem]); // có nội dung, để nhận xét mới không thừa hưởng dấu chọn cũ
    shown.add(key);
    const good = ui?.shots.filter((s) => !s.error) ?? [];
    return h(shot ? "div.finding.seen" : "div.finding", null, h("label", null, h("input", { type: "checkbox", checked: picked.has(key), disabled: !!run.fix, onchange: (e) => { e.target.checked ? picked.add(key) : picked.delete(key); draw(true); } }),
      h("div", null, h("p", null, h(`span.${f.severity}`, null, SEVERITY[f.severity]), `. ${f.problem}`), h("p.small.soft", null, `Gợi ý: ${f.suggestion}`), h("p.small.soft", null, where))),
      shot && !shot.error && h(`button.thumb.${shot.size}`, { "aria-label": `Phóng to ảnh ${shot.title}`, onclick: () => show(good, good.indexOf(shot)) }, h("img", { src: photoUrl(shot), alt: shot.title, loading: "lazy" })));
  };
  const codeItems = code.flatMap((f) => (f.findings ?? []).map((x, i) => finding("finding", f.feature, i + 1, x, `${f.title}, ${x.file}:${x.line}`)));
  const uiItems = (ui?.findings ?? []).map((x, i) => finding("ui-finding", x.feature, i + 1, x, `${x.title}, ảnh ${ui.shots.find((s) => s.id === x.screen)?.title ?? x.screen}${x.screen.endsWith("dien-thoai") ? " trên điện thoại" : " trên máy tính"}`, ui.shots.find((s) => s.id === x.screen)));
  const mine = [...picked].filter((k) => shown.has(k)).map((k) => JSON.parse(k));
  const kinds = new Set(mine.map(([, kind, feature]) => `${kind} ${feature}`));
  const send = () => launch("fix", { feature: mine[0][2], [mine[0][1]]: mine.map((m) => m[3]).join(",") }, "Giao agent sửa?", "Sửa", "line");
  const noteKey = `fix-${run.id}`, target = drafts[`feature-${run.id}`] ?? code[0]?.feature;
  return [
    h("p.soft.prose", null, "Hai agent dưới đây chỉ góp ý và có thể nhận xét sai. App chỉ thay đổi khi bạn chọn sửa."),
    waiting && h("div.row", null, h("button", { disabled: working(), onclick: () => launch("review", {}, "Cho agent soát phần chưa xem?", "Soát", "line") }, "Soát phần chưa xem")),
    h("div.block", null, h("h2", null, "Giao diện"), !ui ? h("p.soft", null, "Chưa chụp app.") : !ui.seen ? h("p.soft", null, "Agent chưa xem ảnh.") : uiItems.length ? h("div", null, uiItems) : h("p", null, "Agent đã xem ảnh và không có nhận xét.")),
    h("div.block", null, h("h2", null, "Code"), codeItems.length > 0 && h("div", null, codeItems),
      code.some((f) => f.findings === null) && h("p.soft", null, `Chưa soát: ${code.filter((f) => f.findings === null).map((f) => f.title).join(", ")}.`),
      !codeItems.length && code.every((f) => f.findings) && h("p", null, "Agent đã đọc code và không có nhận xét.")),
    mine.length > 0 && h("div.row", null, h("button.primary", { disabled: working() || kinds.size > 1, onclick: send }, `Giao agent sửa ${mine.length} nhận xét`),
      kinds.size > 1 && h("span.soft", null, "Mỗi lần sửa một chức năng, và chỉ chọn cùng một loại nhận xét.")),
    !run.fix && h("div.block", null, h("h2", null, "Yêu cầu sửa khác"),
      h("label.field", null, h("span", null, "Chức năng"), h("select", { onchange: (e) => { drafts[`feature-${run.id}`] = e.target.value; } }, code.map((f) => h("option", { value: f.feature, selected: f.feature === target }, f.title)))),
      h("label.field", null, h("span", null, "Điều cần sửa"), draft("textarea", noteKey, { maxLength: 4000, placeholder: "Ví dụ: danh sách hiện thêm số tiền" }),
        h("span.small.soft", null, "Nếu bản sửa không đạt bài test, factory giữ bản cũ.")),
      h("div.row", null, h("button", { disabled: working(), onclick: () => sendNote(noteKey, "fix", (note) => ({ feature: drafts[`feature-${run.id}`] ?? code[0].feature, note }), "Giao agent sửa?", "Sửa") }, "Gửi yêu cầu sửa"))),
  ];
}

function logPanel() {
  const names = Object.fromEntries((run.spec?.features ?? []).map((f) => [f.name, f.title]));
  return [
    h("dl.facts", null, h("div", null, h("dt", null, "Yêu cầu"), h("dd.prose", null, run.request ?? "Không lưu vì bị chặn")), h("div", null, h("dt", null, "Thư mục"), h("dd.prose", null, run.folder))),
    run.log.length > 0 && h("div.scroll", null, h("table.log", null,
      h("thead", null, h("tr", null, ["Giờ", "Bước", "Chức năng", "Kết quả", "Thời gian", "Model", "Ghi chú"].map((x) => h("th", { scope: "col" }, x)))),
      h("tbody", null, [...run.log].reverse().map((x) => h("tr", null, h("td.num", null, x.time.slice(11, 19)), h("td", null, LOG_STEPS[x.step] ?? x.step), h("td", null, names[x.feature] ?? x.feature ?? ""),
        h("td", null, RESULTS[x.result] ?? state.palettes.find((p) => p.name === x.result)?.label ?? x.result ?? ""), h("td.num", null, x.seconds ? duration(x.seconds) : ""), h("td.small", null, x.model ?? ""), h("td.small.prose", null, x.reason)))))),
    h("div.row", null, h("button", { onclick: () => quick(run.id, "report", {}, "Đã ghi báo cáo vào reports/factory") }, "Ghi báo cáo"), h("span.small.soft", null, "Ghi file .md và .json vào thư mục reports/factory của dự án")),
  ];
}

const PANELS = { spec: specPanel, line: linePanel, try: tryPanel, shots: shotsPanel, review: reviewPanel, log: logPanel };
const firstTab = () => ({ needs_approval: "spec", needs_review: "try", accepted: "shots", stopped: "log" })[run.state] ?? (run.line.features.length ? "line" : "spec");

function drawRun() {
  const tab = route().tab ?? firstTab();
  return [h("a.back", { href: "#" }, "‹ Danh sách"),
    stage(), jobFailed(),
    h("nav.tabs", { "aria-label": "Phần của app" }, Object.entries(TABS).filter(([key]) => key !== "try" || run.tries.length).map(([key, title]) => {
      const count = key === "review" ? (run.reviews?.ui?.findings.length ?? 0) + (run.reviews?.code.reduce((n, f) => n + (f.findings?.length ?? 0), 0) ?? 0) : 0;
      return h("a", { href: `#${run.id}/${key}`, "aria-current": key === tab ? "page" : null }, count ? `${title} (${count})` : title);
    })),
    h("div.panel", null, PANELS[tab]())];
}

// ── Vẽ và cập nhật ──────────────────────────────────────────────────────

function route() {
  const [id, tab] = location.hash.slice(1).split("/");
  return { id: id || null, tab: TABS[tab] ? tab : null };
}

const FOCUSABLE = "a, button, input, select, textarea, [tabindex]";
/** Dấu để tìm lại phần tử đang chọn sau khi vẽ lại. */
const mark = (e) => [e.tagName, e.id, e.type, e.getAttribute("href"), e.getAttribute("aria-label"), e.tagName === "SELECT" ? "" : e.closest("label")?.textContent ?? e.textContent.replace(/\d+/g, "")].join("|");
const marked = (e) => [...main.querySelectorAll(FOCUSABLE)].filter((x) => mark(x) === mark(e));

/** Vẽ lại phần chính, giữ chỗ đang gõ và vị trí cuộn. */
function draw(force = false) {
  const { id, tab } = route(), creating = id === "new" || !id, job = state.job;
  const mine = creating ? job?.command === "new" && !job.run_id : job?.run_id === id; // dòng in ra của app khác không làm trang này vẽ lại
  const key = JSON.stringify([id, tab, working(), mine ? job : null, creating ? null : run]);
  document.body.classList.toggle("open", id !== null);
  if (composing || (key === shownRun && !force)) return;
  const same = shownRun && JSON.parse(shownRun).slice(0, 2).join() === [id, tab].join();
  const active = main.contains(document.activeElement) && document.activeElement !== main ? document.activeElement : null;
  const focus = active && [mark(active), marked(active).indexOf(active), active.selectionStart, active.selectionEnd];
  const old = $("console"), reading = same && old && old.scrollHeight - old.scrollTop - old.clientHeight > 24 ? old.scrollTop : null;
  const top = same ? main.scrollTop : 0;
  shownRun = key;
  main.replaceChildren(...(id && id !== "new" ? (run ? drawRun() : [h("a.back", { href: "#" }, "‹ Danh sách"), h("p", null, "Không có lần chạy này. Chọn một app trong danh sách.")]) : drawNew()).filter(Boolean));
  main.scrollTop = top;
  const log = $("console");
  if (log) log.scrollTop = reading ?? log.scrollHeight;
  const again = focus && [...main.querySelectorAll(FOCUSABLE)].filter((e) => mark(e) === focus[0])[focus[1]];
  if (again) {
    again.focus({ preventScroll: true });
    if (typeof focus[2] === "number") again.setSelectionRange(focus[2], focus[3]);
  }
  document.title = id && id !== "new" && run ? `${run.name}, AI Factory` : "AI Factory";
}

async function refresh(force = false) {
  const next = await call("/api/state").catch((error) => { say(error.message); return null; });
  if (!next) return;
  state = next;
  const job = state.job;
  // Lệnh tạo app vừa có mã lần chạy thì mở nó. Chỉ làm một lần cho mỗi lệnh.
  seenJob ??= job && !job.running ? job.id : 0; // việc đã xong từ trước khi mở trang thì không tính
  if (job?.command === "new" && job.run_id && seenJob !== job.id) {
    seenJob = job.id;
    if (route().id !== job.run_id) { location.hash = job.run_id; return; }
  }
  const { id } = route();
  // Xong việc thì mới bỏ nội dung đã viết. Hỏng thì giữ để người dùng gửi lại.
  if (sending && job?.id === sending.id && !job.running) {
    if (job.code === 0) delete drafts[sending.draftKey];
    sending = null;
  }
  const loaded = id && id !== "new" ? await call(`/api/runs/${encodeURIComponent(id)}`).catch(() => (run?.id === id ? run : null)) : null;
  if (route().id !== id) return; // người dùng đã chuyển sang app khác trong lúc chờ
  run = loaded;
  notify();
  const sideKey = JSON.stringify([state.runs, id]);
  if (sideKey !== shownSide) { shownSide = sideKey; drawSide(); }
  if (!ask.open && !photo.open) draw(force);
}

main.addEventListener("compositionstart", () => { composing = true; });
main.addEventListener("compositionend", () => { composing = false; });
addEventListener("hashchange", () => { composing = false; if (ask.open) ask.close(""); photo.close(); refresh(); main.focus({ preventScroll: true }); });
photo.addEventListener("click", (e) => { if (e.target === photo) photo.close(); });

(async function loop() {
  if ((!document.hidden || state?.runs.some((r) => r.state === "running")) && !busy) await refresh();
  setTimeout(loop, state?.job?.running && !document.hidden ? 1500 : 5000);
})();
document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
