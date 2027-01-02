// Nội dung từng bước của một app: Mô tả, Viết app, Dùng thử, Duyệt. Khung trượt và trang cũ cùng dùng.
// ctx.drawer: đang ở khung trượt, nút việc chính đã nằm cố định ở đáy khung.
import {
  copyText, draft, duration, getDraft, h, icon, LOG_STEPS, LOOK, PARTS,
  percent, QUOTA, RESULTS, setDraft, SEVERITY, STATE, STEPS, waitChoice, WORKFLOW_MODES,
} from "./dom.js";
import { photoDialog, renameDialog, tweakDialog } from "./dialogs.js";

const ORDER = Object.keys(PARTS);

function jobOf(state, runId) {
  const list = state?.jobs ?? (state?.job ? [state.job] : []);
  return list.find((j) => j?.run_id === runId && j.running)
    ?? (state?.job?.run_id === runId ? state.job : null);
}

export function here(ctx) {
  const { run, state } = ctx;
  const mine = jobOf(state, run.id);
  const job = mine?.running ? mine.command : "";
  if (run.state === "running") return run.progress ? "line" : { revise: "spec", new: "spec", answer: "spec", shots: "try", review: "try" }[job] ?? "line";
  return { needs_answers: "spec", needs_approval: "spec", needs_review: "try", accepted: "done", stopped: run.line.features.length ? "line" : "spec" }[run.state] ?? "line";
}

export function progressBar(p) {
  if (!p) return null;
  if (p.waiting) return h("div.progress", null, h("p.step", null, `Hết hạn mức, đợi tới ${p.waiting} rồi tự chạy tiếp`), h("p.small.soft", null, "Hãy để cửa sổ factory mở. Bấm Dừng nếu không muốn đợi, phần đã xong vẫn còn."));
  const bar = h("span");
  bar.style.width = `${p.percent}%`;
  const time = [p.elapsed !== null && `Đã chạy ${p.elapsed} phút`, p.left !== null ? `còn khoảng ${p.left} phút` : "chưa đủ số liệu để ước tính"].filter(Boolean).join(", ");
  return h("div.progress", null,
    h("p.step", null, p.number ? `Chức năng ${p.number}/${p.features}: ${p.feature}, đang ${p.step}` : `Đang ${p.step}`),
    h("div.bar", { role: "progressbar", "aria-valuenow": p.percent, "aria-valuemin": 0, "aria-valuemax": 100, "aria-label": "Tiến độ" }, bar),
    h("p.small.soft.num", null, `${p.percent}%. ${time}`));
}

export function openButtons(ctx, id, primary) {
  const kind = primary ? "primary" : "plain";
  if (ctx.state.trial?.run_id !== id) {
    const busyThis = ctx.runningJobs ? ctx.runningJobs().some((j) => j.run_id === id) : ctx.working();
    return [h(`button.${kind}`, { onclick: () => ctx.openApp(id), disabled: busyThis }, "Mở app")];
  }
  return [
    h("button.quiet", { onclick: () => ctx.act(() => ctx.call("/api/close", {})) }, "Tắt app"),
    h(`a.button.${kind}`, { href: ctx.state.trial.url, target: "_blank", rel: "noopener" }, "Mở app"),
  ];
}

// ── Đánh dấu việc đã thử ────────────────────────────────────────────────

const triedKey = (run) => `da-thu|${run.id}|${run.version}`;
function triedSet(run) {
  try { return new Set(JSON.parse(localStorage.getItem(triedKey(run)) ?? "[]")); } catch { return new Set(); }
}
export const triedSize = (run) => triedSet(run).size;
export function triedCount(run) {
  const marked = triedSet(run);
  const all = run.tries.flatMap((g) => g.items.map((x) => `${g.feature}|${x}`));
  return { done: all.filter((x) => marked.has(x)).length, total: all.length };
}

// ── Nút hành động chính (dùng ở Hero và Sticky Bar) ──────────────────────

export function nextAction(ctx) {
  const { run, state } = ctx;
  const mine = jobOf(state, run.id);
  const off = ctx.working(run.id);
  const wait = off ? " Đang đạt giới hạn chạy song song." : "";
  const button = (title, onclick, primary) => h(primary ? "button.primary" : "button", { onclick, disabled: off }, title);
  const reason = run.reason ? `${run.reason.replace(/\.$/, "")}. ` : "";
  const resume = (options, title) => () => ctx.launch("resume", options, title, "Chạy tiếp");
  const redo = !run.fix && (run.state === "failed" || run.tests_changed) && button("Viết lại cả bài test", resume({ "redo-tests": true }, "Viết lại bài test và code?"));
  const cancel = run.fix && button("Bỏ việc sửa", () => ctx.launch("resume", { "cancel-fix": true }, "Bỏ việc sửa?", "Bỏ, giữ bản cũ"));

  switch (run.state) {
    case "running":
      if (!mine) return { text: "Factory đang làm app này trong một cửa sổ khác.", buttons: [ctx.notifyButton()].filter(Boolean) };
      return {
        text: mine.lines.at(-1)?.trim() || "Đang bắt đầu...",
        buttons: [
          ctx.notifyButton(),
          h("button", {
            onclick: async () => (await ctx.confirm("Dừng việc đang chạy?", "Lần gọi agent đang dở sẽ mất, phần đã xong vẫn giữ. Bạn chạy tiếp được bất cứ lúc nào.", "Dừng lại", true))
              && ctx.act(() => ctx.call("/api/stop", { run_id: run.id })),
          }, "Dừng"),
        ].filter(Boolean),
      };
    case "needs_answers":
      return {
        text: `AI hỏi thêm ${run.questions.length} câu trước khi viết mô tả app. Câu nào không quan trọng thì để AI tự quyết.${wait}`,
        buttons: [button("Gửi và viết mô tả", () => sendAnswers(ctx), true)],
      };
    case "needs_approval":
      return {
        text: `Đọc mô tả bên dưới. Có thể sửa nhanh tên/nhãn không tốn lượt, hoặc duyệt để factory viết app.${wait}`,
        buttons: [button("Duyệt và viết app", () => ctx.launch("approve", {}, "Duyệt mô tả và viết app?", "Duyệt và chạy"), true)],
      };
    case "paused":
    case "interrupted":
      return {
        text: (run.state === "interrupted" ? "Lần chạy trước bị ngắt giữa chừng. Phần đã xong vẫn còn." : reason) + wait,
        buttons: [cancel, redo, button("Chạy tiếp", resume({}, "Chạy tiếp?"), true)].filter(Boolean),
      };
    case "failed":
      return {
        text: reason + wait,
        buttons: [cancel, redo, button("Thử viết code lại", resume({}, "Làm lại chức năng chưa đạt?"), true)].filter(Boolean),
      };
    case "needs_review": {
      const { done, total } = triedCount(run), all = total > 0 && done === total;
      if (ctx.drawer) {
        return {
          text: `${reason}${all ? `Bạn đã thử hết ${total} việc. Đúng ý thì duyệt app.` : "App đã viết xong và đạt mọi bài test. Mở app rồi thử theo danh sách bên dưới."}${wait}`,
          buttons: [...openButtons(ctx, run.id, !all), button("Duyệt app", () => ctx.accept(), all)],
        };
      }
      if (all) {
        return {
          text: `${reason}Bạn đã thử hết ${total} việc. Đúng ý thì duyệt app.${wait}`,
          buttons: [...openButtons(ctx, run.id, false), button("Duyệt app", () => ctx.accept(), true)],
        };
      }
      return {
        text: `${reason}App đã viết xong và đạt mọi bài test. Mở app rồi thử theo danh sách bên dưới.${wait}`,
        buttons: openButtons(ctx, run.id, true),
      };
    }
    case "accepted":
      return {
        text: "Bạn đã duyệt app này. Mở ra dùng, tải gói ZIP, hoặc yêu cầu sửa ở bước Dùng thử.",
        buttons: openButtons(ctx, run.id, true),
      };
    default:
      return { text: `${reason}Muốn làm lại thì tạo app mới.`, buttons: [] };
  }
}

function stageTone(state) {
  if (state === "running") return "s-running";
  if (state === "accepted") return "s-ok";
  if (state === "failed") return "s-bad";
  return "s-wait";
}

export function stepsNav(ctx, shown) {
  const { run } = ctx;
  const now = ORDER.indexOf(here(ctx));
  const { features } = run.line;
  const finished = features.filter((f) => f.status === "done").length;
  const { done, total } = triedCount(run);
  const words = {
    spec: now > 0 ? "Đã duyệt" : { running: "AI đang viết", needs_answers: "Chờ bạn trả lời", needs_approval: "Chờ bạn duyệt" }[run.state] ?? "Đã dừng",
    line: now > 1 ? `Xong ${features.length} chức năng` : now < 1 ? "Chưa tới" : run.fix ? "Đang sửa" : run.state === "running" ? `Xong ${finished}/${features.length}` : STATE[run.state],
    try: now < 2 ? "Chưa tới" : `Đã thử ${done}/${total}`,
    done: run.state === "accepted" ? "Đã duyệt" : now < 2 ? "Chưa tới" : "Chờ duyệt",
  };
  return h("nav.steps", { "aria-label": "Bốn bước tạo app" }, ORDER.map((key, i) => {
    const past = i < now || run.state === "accepted";
    const kind = past ? "past" : i === now ? "at" : "later";
    const stepIcon = past ? icon("ok") : i === now ? icon(run.state === "running" ? "now" : "wait") : icon("none");
    const inner = [
      h("div.step-head", null, stepIcon, h("span", null, `${i + 1}. ${PARTS[key]}`)),
      h("span.small", null, words[key]),
    ];
    const ready = i <= now || (key === "line" ? features.length > 0 : run.tries.length > 0);
    return ready
      ? h(`a.${kind}`, { href: `#${run.id}/${key}`, "aria-current": key === shown ? "step" : null }, inner)
      : h(`span.${kind}`, null, inner);
  }));
}

function stage(ctx, shown) {
  const { run, state } = ctx;
  const action = nextAction(ctx);
  const mine = jobOf(state, run.id);
  const cloneReq = () => {
    if (!run.request) return;
    setDraft("request", run.request);
    location.hash = "#new";
    ctx.say("Đã sao chép yêu cầu sang trang Tạo app mới");
  };

  return h(`header.stage.${stageTone(run.state)}`, { id: "run-stage" },
    h("div.top", null,
      h("div.top-title", null,
        h("div.row", null,
          h(`span.pill.${run.state}`, null, icon(LOOK[run.state] ?? "wait"), STATE[run.state] ?? run.state),
          run.mock && h("span.pill", null, "Chạy thử"),
          run.version > 0 && h("span.small.soft.num", null, `v${run.version}`)),
        h("h1", null, run.name)),
      h("div.row", null,
        h("button.ghost", { onclick: () => renameDialog(ctx.ask, run, (id, name) => ctx.act(() => ctx.call("/api/mark", { run_id: id, name }))) }, icon("edit"), "Đổi tên"),
        run.app && h("button.ghost", { onclick: () => ctx.openFolder(run.id) }, icon("folder"), "Mở thư mục"),
        run.app && h("a.button.ghost", { href: `/api/export/${run.id}` }, icon("download"), "Tải ZIP"),
        run.request && h("button.ghost", { onclick: cloneReq, title: "Tạo app mới từ cùng yêu cầu này" }, icon("clone"), "Nhân bản"),
        h("button.ghost", { onclick: () => ctx.hideApp() }, run.hidden ? "Hiện lại" : "Ẩn"),
      ),
    ),
    stepsNav(ctx, shown),
    progressBar(run.progress),
    mine && mine.lines.length > 0 && h("div.ticker", null, mine.lines.slice(-3).join("\n")),
    h("div.act", null, h("p.now", null, action.text), h("div.row", null, action.buttons)),
    !run.mock && ["needs_approval", "paused", "interrupted", "failed"].includes(run.state) && waitChoice(),
  );
}

function stickyBar(ctx) {
  const { run } = ctx;
  const action = nextAction(ctx);
  return h("div.sticky-bar", { id: "sticky-bar", "aria-label": "Thanh thao tác nhanh" },
    h("div.row", null,
      h("span.sticky-name", null, run.name),
      h(`span.pill.${run.state}`, null, STATE[run.state] ?? run.state)),
    h("div.row", null, action.buttons),
  );
}

export function jobFailed(ctx) {
  const job = ctx.state.job;
  const { run } = ctx;
  if (job?.run_id !== run.id || job.running || job.stopped || !job.code || ["failed", "paused"].includes(run.state)) return null;
  const what = { revise: "Chưa sửa được mô tả app, bên dưới vẫn là bản cũ.", fix: "Bản sửa không dùng được.", new: "Chưa viết được mô tả app.", answer: "Chưa viết được mô tả app, câu trả lời của bạn vẫn còn." }[job.command] ?? "Lệnh vừa chạy bị lỗi.";
  return h("section.alert", { "aria-label": "Việc vừa chạy bị lỗi" }, h("p", null, `${what} ${job.lines.slice(-2).join(" ").trim()}`));
}

// ── AI hỏi lại trước khi viết mô tả ─────────────────────────────────────

const OTHER = "\0khác";
const answerKey = (run, i) => `tra-loi-${run.id}-${i}`;

function sendAnswers(ctx) {
  const { run } = ctx;
  const answers = run.questions.map((_, i) => {
    const picked = getDraft(answerKey(run, i), "");
    return picked === OTHER ? getDraft(`${answerKey(run, i)}-chu`, "").trim() : picked;
  });
  return ctx.launch("answer", { "answers-json": JSON.stringify(answers) }, "Gửi câu trả lời và viết mô tả app?", "Gửi");
}

function questionsPanel(ctx) {
  const { run } = ctx;
  return [h("section.card", null,
    h("h2", null, "AI hỏi thêm"),
    run.questions.map((q, i) => {
      const key = answerKey(run, i), now = getDraft(key, "");
      const box = draft("input", `${key}-chu`, { type: "text", maxLength: 500, "aria-label": `Câu trả lời khác cho: ${q.question}`, placeholder: "Viết câu trả lời của bạn", hidden: now !== OTHER });
      const pick = (value, title) => h("label.check", null,
        h("input", {
          type: "radio", name: key, checked: now === value,
          onchange: () => { setDraft(key, value); box.hidden = value !== OTHER; if (!box.hidden) box.focus(); },
        }), h("span", null, title));
      return h("fieldset.ask", null,
        h("legend", null, `${i + 1}. ${q.question}`),
        q.options.map((x) => pick(x, x)), pick(OTHER, "Ý khác"), box, pick("", "Để AI tự quyết"));
    }),
    h("p.small.soft", null, "Chỉ dùng thông tin giả. Câu trả lời được kiểm tra dữ liệu nhạy cảm như yêu cầu ban đầu."))];
}

const answeredCard = (run) => run.questions.some((q) => q.answer !== null) && h("section.card", null,
  h("h2", null, "Bạn đã trả lời"),
  h("ul.bullets", null, run.questions.map((q) => h("li", null, `${q.question} `, h("b", null, q.answer || "AI tự quyết")))));

// ── Bước 1: Đặc tả (màu + xem trước mini + lịch sử + sửa nhanh 0 lượt) ──

function palettePreview(p, styleObj, appName, dark, onToggleDark) {
  if (!p) return null;
  const c = dark && p.dark ? p.dark : { ...p, surface: "#FFFFFF" };
  const rad = styleObj?.cardRadius ?? 14;
  const btnRad = styleObj?.radius ?? 10;
  const bw = styleObj?.borderWidth ?? 1;
  const pad = styleObj?.density === "compact" ? "10px" : "14px";
  const box = h("div.palette-preview", null,
    h("div.pp-bar", null,
      h("span", { style: { color: c.text } }, appName || "Xem trước app"),
      h("div.row", null,
        h("button.quiet.small", {
          type: "button",
          style: { color: c.muted },
          onclick: onToggleDark,
        }, dark ? "Nền sáng" : "Nền tối"),
        h("span.pp-btn", { style: { background: c.accent, color: dark ? "#0A1014" : "#FFFFFF", borderRadius: `${btnRad}px` } }, "+ Thêm mới"))),
    h("div.pp-item", {
      style: {
        background: c.surface,
        borderColor: c.line,
        borderWidth: `${bw}px`,
        borderRadius: `${rad}px`,
        padding: pad,
        boxShadow: styleObj?.shadow ? (dark ? "0 4px 12px rgba(0,0,0,.35)" : "0 2px 8px rgba(15,23,42,.06)") : "none",
      },
    },
      h("b", { style: { color: c.text, fontSize: "13.5px" } }, "Mục mẫu trong danh sách"),
      h("span", { style: { color: c.muted, fontSize: "12px" } }, "Cập nhật 5 phút trước · Nguyễn An"),
      h("span.pp-chip", { style: { background: c.accentSoft ?? c.soft, color: c.accent } }, "Đang xử lý")),
  );
  box.style.background = c.page;
  box.style.borderColor = c.line;
  box.style.borderRadius = `${rad}px`;
  return box;
}

function historyBlock(ctx) {
  const { run } = ctx;
  const hist = run.history ?? [];
  if (!hist.length && !run.changes.length) return null;
  const options = hist.length ? hist : [{ version: Math.max(1, run.version - 1), changes: run.changes }];
  const selectedVer = ctx.compareVersion && options.some((x) => x.version === ctx.compareVersion)
    ? ctx.compareVersion
    : options[0].version;
  const current = options.find((x) => x.version === selectedVer) ?? options[0];
  const words = { "+": "Thêm", "-": "Bỏ", "~": "Đổi" }, looks = { "+": "added", "-": "removed", "~": "changed" };

  return h("section.changes", null,
    h("div.card-head", null,
      h("h2", null, `Khác biệt so với bản v${current.version}`),
      options.length > 1 && h("label.row.small", null,
        h("span.soft", null, "So với:"),
        h("select", {
          style: { width: "auto", minHeight: "32px", padding: "4px 10px" },
          onchange: (e) => { ctx.compareVersion = Number(e.target.value); ctx.draw(true); },
        }, options.map((o) => h("option", { value: String(o.version), selected: o.version === current.version }, `Bản v${o.version}`)))),
    ),
    current.changes.length
      ? h("ul", null, current.changes.map((c) => h("li", null, h(`span.tag.${looks[c.sign]}`, null, words[c.sign]), h("span", null, `${c.where}: ${c.text}`))))
      : h("p.small.soft", null, "Không có thay đổi chức năng giữa hai bản này."),
  );
}

function specPanel(ctx) {
  const { run, state } = ctx;
  const spec = run.spec, choosing = run.state === "needs_approval";
  if (run.state === "needs_answers") return questionsPanel(ctx);
  if (!spec) return [h("section.card", null, h("p.soft", null, "Chưa có mô tả app."))];

  const activePalette = state.palettes.find((p) => p.name === spec.color) ?? state.palettes[0];
  const stylesList = state.styles ?? [];
  const activeStyle = stylesList.find((s) => s.name === spec.style) ?? stylesList[0];

  const badges = (f) => {
    const list = [];
    if (f.parent) list.push(h("span.pill.accent", null, f.kind === "toggle" ? `Bật tắt gắn vào ${f.parent}` : `Mục con của ${f.parent}`));
    else list.push(h("span.pill", null, "Màn hình riêng"));
    if (f.kind !== "toggle") {
      list.push(h("span.pill." + (f.visibility === "private" ? "wait" : "ok"), null, f.visibility === "private" ? "Riêng tư" : "Dùng chung"));
      if (f.admin) list.push(h("span.pill", null, "Admin quản lý được"));
    }
    return h("div.badges", null, list);
  };

  const infoCard = (title, items) => h("section.card", null,
    h("h2", null, title),
    items.length ? h("ul.bullets", null, items.map((x) => h("li", null, x))) : h("p.soft", null, "Không có"));

  return [
    historyBlock(ctx),
    h("section.card", null,
      h("div.card-head", null,
        h("div", null, h("span.eyebrow", null, "Tổng quan"), h("h2", null, spec.name)),
        choosing && h("button", {
          disabled: ctx.working(),
          onclick: () => tweakDialog(ctx.ask, run, (id, patch) => ctx.quick(id, "tweak", { "patch-json": JSON.stringify(patch) }, "Đã cập nhật tên và nhãn hiển thị (0 lượt AI)")),
        }, icon("edit"), "Sửa nhanh tên & nhãn (0 lượt)")),
      h("p.prose", null, spec.summary),
      choosing && h("div.palette-box", null,
        h("div.block", null,
          h("fieldset.colors", null,
            h("legend", null, "Màu của app (đổi ngay, không gọi AI)"),
            state.palettes.map((p) => {
              const swatch = h("span.swatch");
              swatch.style.background = p.accent;
              return h("button", {
                "aria-pressed": String(p.name === spec.color),
                disabled: ctx.working(),
                onclick: () => p.name !== spec.color && ctx.quick(run.id, "color", { name: p.name }),
              }, swatch, p.label);
            })),
          stylesList.length > 0 && h("fieldset.colors", null,
            h("legend", null, "Phong cách hình khối (đổi ngay, không gọi AI)"),
            stylesList.map((s) => h("button", {
              "aria-pressed": String(s.name === (spec.style ?? "soft")),
              disabled: ctx.working(),
              title: s.description,
              onclick: () => s.name !== (spec.style ?? "soft") && ctx.quick(run.id, "style", { name: s.name }),
            }, s.label)))),
        palettePreview(activePalette, activeStyle, spec.name, ctx.previewDark, () => { ctx.previewDark = !ctx.previewDark; ctx.draw(true); })),
    ),

    ...spec.features.map((f, idx) => h("section.card.feature-card", null,
      h("div.card-head", null,
        h("div", null, h("span.eyebrow", null, `Chức năng ${idx + 1}`), h("h3", null, f.title)),
        badges(f)),
      h("p.prose.soft", null, f.description),
      f.fields.length > 0 && h("div.scroll", null, h("table", null,
        h("thead", null, h("tr", null, ["Trường", "Kiểu", "Quy định"].map((x) => h("th", { scope: "col" }, x)))),
        h("tbody", null, f.fields.map((x) => h("tr", null,
          h("td", null, h("b", null, x.label)),
          h("td", null, x.type),
          h("td", null, [x.choices.join(" / "), x.required && "bắt buộc", x.min !== null && `từ ${x.min} trở lên`, x.filter && "có bộ lọc"].filter(Boolean).join(", ") || h("span.soft", null, "Không bắt buộc"))))))),
      f.acceptance.length > 0 && h("div", null, h("p.small", null, h("b", null, "Yêu cầu riêng:")), h("ul.bullets", null, f.acceptance.map((x) => h("li", null, x)))),
      f.ui_notes.length > 0 && h("div", null, h("p.small", null, h("b", null, "Hình thức (không kiểm tra tự động):")), h("ul.bullets", null, f.ui_notes.map((x) => h("li", null, x)))),
    )),

    answeredCard(run),
    infoCard("AI tự giả định, hãy kiểm tra", spec.assumptions),
    infoCard("Sẽ không làm trong bản này", spec.out_of_scope),

    !["running", "stopped"].includes(run.state) && !run.fix && h("section.card", null,
      h("h2", null, "Yêu cầu AI sửa mô tả"),
      h("label.field", null,
        h("span", null, "Bạn muốn thêm chức năng, đổi trường hay đổi quyền gì?"),
        draft("textarea", `revise-${run.id}`, { maxLength: 4000, placeholder: "Ví dụ: thêm trường ghi chú không bắt buộc, hoặc cho lọc theo trạng thái..." }),
        !choosing && h("span.small.soft", null, "Mô tả mới cần duyệt lại. Chức năng không thay đổi sẽ không phải làm lại.")),
      h("div.row", null, h("button", {
        disabled: ctx.working(),
        onclick: () => ctx.sendNote(`revise-${run.id}`, "revise", (note) => ({ note }), "Sửa mô tả app?", "Gửi yêu cầu"),
      }, "Gửi yêu cầu sửa (gọi AI)"))),
  ];
}

// ── Bước 2: Viết app ────────────────────────────────────────────────────

function linePanel(ctx) {
  const { run, state } = ctx;
  const { features } = run.line;
  const mine = state.job?.run_id === run.id ? state.job : null;
  if (!features.length) {
    return [h("section.card", null, h("p.soft.prose", null, run.state === "needs_approval" ? "Factory bắt đầu viết app sau khi bạn duyệt mô tả." : "Chưa có chức năng nào được viết."))];
  }
  return [
    h("section.card", null,
      h("div.card-head", null,
        h("h2", null, "Tiến độ từng chức năng"),
        h("span.small.soft.num", null, `${features.filter((f) => f.status === "done").length}/${features.length} đã xong`)),
      h("ul", null, features.map((f) => {
        const now = Object.entries(f.cells).find(([, c]) => c.state === "now");
        const bad = Object.values(f.cells).find((c) => c.state === "bad");
        const spent = Object.values(f.cells).reduce((n, c) => n + (c.seconds ?? 0), 0);
        const tries = f.cells.coder.times ?? 0;
        const kind = now ? "now" : f.status === "done" ? "ok" : f.status === "failed" ? "bad" : "none";
        const text = now
          ? `Đang ${STEPS[now[0]].toLowerCase()}${tries > 1 ? `, lần sửa thứ ${tries - 1}` : ""}`
          : { ok: `Đã xong${spent ? ` trong ${duration(spent)}` : ""}`, bad: "Chưa đạt bài test", none: tries ? "Đang dở" : "Chưa làm" }[kind];
        return h("li.entry", null,
          h(`div.cell.${kind}`, null,
            icon(kind),
            h("span", null, f.title),
            h("p.small", null, f.fixing ? `${text}, sửa theo yêu cầu của bạn` : text),
            kind === "bad" && bad?.note && h("p.small.warn", null, bad.note)),
          kind === "bad" && h("button.quiet", { onclick: () => { ctx.techOpen = true; ctx.draw(true); document.getElementById("tech-section")?.scrollIntoView({ behavior: "smooth" }); } }, "Xem log lỗi"),
        );
      })),
    ),
    mine && mine.lines.length > 0 && h("section.card", null,
      h("div.card-head", null, h("h2", null, mine.running ? "Hoạt động trực tiếp" : "Dòng cuối của lần chạy vừa rồi"),
        h("button.quiet", { onclick: () => { ctx.techOpen = true; ctx.draw(true); } }, "Xem toàn bộ nhật ký")),
      h("pre.console", { tabIndex: 0 }, mine.lines.slice(-12).join("\n"))),
  ];
}

// ── Bước 3: Dùng thử (3 Sub-tabs: Việc cần thử | Ảnh | AI góp ý & Sửa) ──

function credentialsCard(ctx) {
  const { run, state } = ctx;
  const copy = (val, label) => () => copyText(val, label, ctx.say);
  return h("section.card.card-soft", null,
    h("div.card-head", null,
      h("div", null, h("span.eyebrow", null, "Tài khoản mẫu (bấm để sao chép)"), h("h3", null, "Dùng thử nhanh trên app")),
      state.trial?.run_id === run.id && h("span.pill.ok", null, `Đang mở tại ${state.trial.url}`)),
    h("div.cred-row", null,
      h("button.copy-chip", { onclick: copy("member@example.com", "email nhân viên") }, icon("copy"), "member@example.com (Nhân viên)"),
      h("button.copy-chip", { onclick: copy("admin@example.com", "email quản trị") }, icon("copy"), "admin@example.com (Admin)"),
      h("button.copy-chip", { onclick: copy("mat-khau-mau", "mật khẩu mẫu") }, icon("copy"), "mat-khau-mau"),
    ),
  );
}

const photoUrl = (run, shot) => `/shots/${run.id}/${shot.id}.jpg?${run.version}-${run.log.length}`;

function shotsSubPanel(ctx) {
  const { run } = ctx;
  const ui = run.reviews?.ui;
  const again = h("button", { disabled: ctx.working(), onclick: () => ctx.act(() => ctx.call("/api/start", { command: "shots", run_id: run.id, options: {} })) }, "Chụp màn hình");
  if (!ui) {
    return [h("section.card", null, h("h2", null, "Ảnh chụp các màn hình"), h("p.soft.prose", null, "Chưa có ảnh của bản hiện tại. Factory mở app với dữ liệu mẫu và tự chụp ở cả cỡ điện thoại lẫn máy tính, không gọi AI."), h("div.row", null, again))];
  }
  const mine = ui.shots.filter((s) => s.size === ctx.size);
  const about = (s) => ui.findings.filter((f) => f.screen === s.id).length;
  const good = mine.filter((s) => !s.error);

  return [h("section.card", null,
    h("div.card-head", null,
      h("div", null, h("h2", null, "Ảnh chụp màn hình"), h("p.small.soft", null, "Chụp bằng dữ liệu mẫu. Bấm vào bất kỳ ảnh nào để phóng to hoặc so sánh 2 cỡ.")),
      h("div.row", { role: "group", "aria-label": "Cỡ màn hình" },
        [["dien-thoai", "Điện thoại"], ["may-tinh", "Máy tính"]].map(([value, title]) =>
          h(value === ctx.size ? "button.on" : "button", { "aria-pressed": String(value === ctx.size), onclick: () => { ctx.size = value; ctx.draw(true); } }, title)),
        !ui.seen && ui.shots.some((s) => s.error) && again)),
    h(ctx.size === "may-tinh" ? "div.showcase.shots.big" : "div.showcase.shots", null, mine.map((s) => h("div.shot", null,
      s.error
        ? h("p.warn", null, "Không chụp được")
        : h("button.shot-frame", {
            "aria-label": `Phóng to ảnh ${s.title}`,
            onclick: () => photoDialog(ctx.photo, good, good.indexOf(s), ui.shots, (item) => photoUrl(run, item)),
          }, h("img", { src: photoUrl(run, s), alt: s.title, loading: "lazy" }), h("span.shot-fade", null, "Bấm xem toàn ảnh")),
      h("p.small", null, s.title),
      about(s) > 0 && h("p.small.soft", null, `AI có ${about(s)} góp ý`),
      s.overflow && h("p.small.warn", null, "Nội dung tràn ngang màn hình"),
    ))),
  )];
}

function reviewSubPanel(ctx) {
  const { run } = ctx;
  const { code, ui } = run.reviews ?? {};
  if (!code) return [h("section.card", null, h("p.soft", null, "Chưa có dữ liệu kiểm tra lại."))];

  const itemsMap = new Map();
  const waiting = code.some((f) => f.findings === null) || !ui?.seen;

  const findingRow = (kind, feature, number, f, where, shot) => {
    const key = JSON.stringify([run.id, kind, feature, number, f.problem]);
    itemsMap.set(key, { kind, feature, number, f, where });
    const good = ui?.shots.filter((s) => !s.error) ?? [];
    return h(shot ? "div.finding.seen" : "div.finding", null,
      h("label", null,
        h("input", {
          type: "checkbox",
          checked: ctx.picked.has(key),
          disabled: !!run.fix,
          onchange: (e) => { e.target.checked ? ctx.picked.add(key) : ctx.picked.delete(key); ctx.draw(true); },
        }),
        h("div", null,
          h("p", null, h(`span.pill.${f.severity === "high" ? "bad" : f.severity === "medium" ? "wait" : ""}`, { style: { marginRight: "6px" } }, SEVERITY[f.severity]), f.problem),
          h("p.small.soft", null, `Gợi ý: ${f.suggestion}`),
          h("p.small.soft", null, where))),
      shot && !shot.error && h(`button.thumb.${shot.size}`, {
        "aria-label": `Phóng to ảnh ${shot.title}`,
        onclick: () => photoDialog(ctx.photo, good, good.indexOf(shot), ui.shots, (item) => photoUrl(run, item)),
      }, h("img", { src: photoUrl(run, shot), alt: shot.title, loading: "lazy" })),
    );
  };

  const codeItems = code.flatMap((f) => (f.findings ?? []).map((x, i) => findingRow("finding", f.feature, i + 1, x, `${f.title}, ${x.file}:${x.line}`)));
  const uiItems = (ui?.findings ?? []).map((x, i) => findingRow(
    "ui-finding", x.feature, i + 1, x,
    `${x.title}, ảnh ${ui.shots.find((s) => s.id === x.screen)?.title ?? x.screen}${x.screen.endsWith("dien-thoai") ? " trên điện thoại" : " trên máy tính"}`,
    ui.shots.find((s) => s.id === x.screen),
  ));

  const pickedList = [...ctx.picked].filter((k) => itemsMap.has(k)).map((k) => itemsMap.get(k));
  const pickedFeatures = new Set(pickedList.map((x) => x.feature));
  const pickedKinds = new Set(pickedList.map((x) => x.kind));

  const sendPicked = () => {
    const feature = pickedList[0].feature;
    if (pickedKinds.size === 1) {
      const kind = pickedList[0].kind;
      ctx.launch("fix", { feature, [kind]: pickedList.map((x) => x.number).join(",") }, "Giao AI sửa các góp ý đã chọn?", "Sửa");
    } else {
      // Cho phép gộp cả góp ý giao diện và góp ý code của cùng 1 chức năng trong 1 lần gọi để tiết kiệm hạn mức.
      const note = pickedList.map((x) => `- ${x.where}: ${x.f.problem} Gợi ý: ${x.f.suggestion}`).join("\n");
      ctx.launch("fix", { feature, note }, "Gộp góp ý giao diện & code vào 1 lần sửa?", "Sửa gộp (1 lần)");
    }
  };

  const noteKey = `fix-${run.id}`;
  const target = getDraft(`feature-${run.id}`, code[0]?.feature ?? "");

  return [
    h("section.card", null,
      h("div.card-head", null,
        h("div", null, h("h2", null, "AI góp ý về giao diện & code"), h("p.small.soft", null, "AI chỉ góp ý, app chỉ đổi khi bạn chọn sửa. Có thể tick gộp cả góp ý giao diện và code của cùng một chức năng.")),
        waiting && h("button", { disabled: ctx.working(), onclick: () => ctx.launch("review", {}, "Cho AI xem phần chưa kiểm tra?", "Kiểm tra") }, "Kiểm tra phần chưa xem")),
      h("h3", null, "Về giao diện"),
      !ui ? h("p.soft.small", null, "Chưa chụp app.") : !ui.seen ? h("p.soft.small", null, "AI chưa xem ảnh.") : uiItems.length ? h("div", null, uiItems) : h("p.small.soft", null, "AI đã xem ảnh và không có góp ý."),
      h("h3", { style: { marginTop: "8px" } }, "Về code"),
      codeItems.length > 0 && h("div", null, codeItems),
      code.some((f) => f.findings === null) && h("p.soft.small", null, `Chưa kiểm tra: ${code.filter((f) => f.findings === null).map((f) => f.title).join(", ")}.`),
      !codeItems.length && code.every((f) => f.findings) && h("p.small.soft", null, "AI đã đọc code và không có góp ý."),
      pickedList.length > 0 && h("div.row", { style: { paddingTop: "8px", borderTop: "1px solid var(--line)" } },
        h("button.primary", { disabled: ctx.working() || pickedFeatures.size > 1, onclick: sendPicked },
          pickedKinds.size > 1 ? `Gộp sửa ${pickedList.length} góp ý (1 lần)` : `Giao AI sửa ${pickedList.length} góp ý`),
        pickedFeatures.size > 1 && h("span.soft.small", null, "Mỗi lần sửa áp dụng cho một chức năng.")),
    ),

    !run.fix && h("section.card", { id: `fix-card-${run.id}` },
      h("h2", null, "Yêu cầu sửa trực tiếp"),
      h("label.field", null,
        h("span", null, "Chức năng cần sửa"),
        h("select", { onchange: (e) => setDraft(`feature-${run.id}`, e.target.value) },
          code.map((f) => h("option", { value: f.feature, selected: f.feature === target }, f.title)))),
      h("label.field", null,
        h("span", null, "Mô tả chỗ cần sửa"),
        draft("textarea", noteKey, { maxLength: 4000, placeholder: "Ví dụ: danh sách hiện thêm số tiền và ngày tạo..." }),
        h("span.small.soft", null, "Factory viết một bài test cho thấy lỗi có thật, rồi mới sửa. Không viết được test hoặc bản sửa không đạt thì giữ bản cũ và báo bạn lý do.")),
      h("label.check", null,
        h("input", { type: "checkbox", checked: getDraft(`hinh-thuc-${run.id}`, false), onchange: (e) => setDraft(`hinh-thuc-${run.id}`, e.target.checked) }),
        h("span", null, "Chỉ là chỉnh hình thức, không cần test chứng minh. Bạn tự xem kết quả.")),
      !run.mock && waitChoice(),
      h("div.row", null, h("button.primary", {
        disabled: ctx.working(),
        onclick: () => ctx.sendNote(noteKey, "fix", (note) => ({ feature: getDraft(`feature-${run.id}`, code[0].feature), note, "no-proof": getDraft(`hinh-thuc-${run.id}`, false) }), "Giao AI sửa?", "Sửa"),
      }, "Gửi yêu cầu sửa"))),
  ];
}

function tryPanel(ctx) {
  const { run } = ctx;
  if (!run.tries.length) return [h("section.card", null, h("p.soft", null, "Dùng thử được sau khi app đạt mọi bài test."))];

  const marked = triedSet(run), { done, total } = triedCount(run);
  const shotCount = run.reviews?.ui?.shots?.length ?? 0;
  const adviceCount = (run.reviews?.ui?.findings?.length ?? 0) + (run.reviews?.code?.reduce((n, f) => n + (f.findings?.length ?? 0), 0) ?? 0);

  const tabs = [
    ["checks", "Việc cần thử", `${done}/${total}`],
    ["shots", "Ảnh màn hình", String(shotCount)],
    ["reviews", "AI góp ý & Sửa", String(adviceCount)],
  ];

  const toggle = (key) => (e) => {
    e.target.checked ? marked.add(key) : marked.delete(key);
    try { localStorage.setItem(triedKey(run), JSON.stringify([...marked])); } catch { ctx.say("Trình duyệt không cho lưu dấu đã thử"); }
    ctx.draw(true);
  };

  const reportWrong = (feature, text) => () => {
    setDraft(`feature-${run.id}`, feature);
    const prev = getDraft(`fix-${run.id}`, "").trim();
    setDraft(`fix-${run.id}`, [prev, `Thử việc này chưa đúng: ${text}\nĐiều tôi thấy: `].filter(Boolean).join("\n"));
    ctx.tryTab = "reviews";
    ctx.draw(true);
    const box = document.getElementById(`fix-${run.id}`);
    box?.scrollIntoView({ block: "center" });
    box?.focus();
    box?.setSelectionRange(box.value.length, box.value.length);
  };

  let body;
  const checks = () => [
    credentialsCard(ctx),
    h("section.card", null,
      h("div.card-head", null,
        h("h2", null, "Việc cần thử"),
        h("span.pill." + (done === total ? "ok" : "wait") + ".num", null, `Đã thử ${done}/${total}`)),
      run.tries.map((g) => h("section.tries", null,
        h("h3", null, g.title),
        h("ul", null, g.items.map((text) => {
          const key = `${g.feature}|${text}`;
          return h("li", null,
            h("label", null, h("input", { type: "checkbox", checked: marked.has(key), onchange: toggle(key) }), h("span", null, text)),
            !run.fix && h("button.quiet.small", { onclick: reportWrong(g.feature, text), "aria-label": `Báo sai: ${text}` }, "Báo sai"));
        })))),
    ),
  ];
  if (ctx.drawer) return [...checks(), ...shotsSubPanel(ctx), ...reviewSubPanel(ctx)];
  if (ctx.tryTab === "shots") {
    body = shotsSubPanel(ctx);
  } else if (ctx.tryTab === "reviews") {
    body = reviewSubPanel(ctx);
  } else {
    body = [
      ...checks(),
      run.state === "needs_review" && !run.fix && h("section.card", null,
        h("h2", null, "Kết luận sau khi dùng thử"),
        h("ul", null,
          h("li.entry", null, h("p", null, "Mọi việc đều chạy đúng ý bạn"), h("button.primary", { onclick: () => ctx.accept(), disabled: ctx.working() }, "Duyệt app")),
          h("li.entry", null, h("p", null, "Có chỗ chưa đúng hoặc muốn chỉnh thêm"), h("button", { onclick: () => { ctx.tryTab = "reviews"; ctx.draw(true); } }, "Sang mục Yêu cầu sửa")),
        )),
    ];
  }

  return [
    h("div.subtabs", { role: "tablist", "aria-label": "Các mục dùng thử" }, tabs.map(([id, title, badge]) =>
      h("button.subtab", {
        role: "tab",
        "aria-selected": String(ctx.tryTab === id),
        onclick: () => { ctx.tryTab = id; ctx.draw(true); },
      }, title, h("span.tab-badge.num", null, badge)))),
    ...body,
  ];
}

// ── Bước 4: Duyệt & Bàn giao ────────────────────────────────────────────

function donePanel(ctx) {
  const { run } = ctx;
  const { done, total } = triedCount(run);
  const ui = run.reviews?.ui?.findings.length ?? 0;
  const code = run.reviews?.code.reduce((n, f) => n + (f.findings?.length ?? 0), 0) ?? 0;
  const missed = !run.reviews?.ui?.seen || run.reviews.code.some((f) => f.findings === null);
  const advice = [ui + code > 0 && `${ui} giao diện, ${code} code`, missed && "Chưa soát hết"].filter(Boolean).join(" · ") || "Không có";

  return [
    h("div.kpi-grid", null,
      h("div.kpi", null, h("span.eyebrow", null, "Bài test tự động"), h("span.kpi-val", { style: { color: "var(--ok)" } }, "Đạt 100%"), h("span.small.soft", null, "API, kiểu dữ liệu, web E2E")),
      h("div.kpi", null, h("span.eyebrow", null, "Việc bạn đã thử"), h("span.kpi-val.num", null, `${done}/${total}`), h("span.small.soft", null, "Theo danh sách dùng thử")),
      h("div.kpi", null, h("span.eyebrow", null, "AI góp ý"), h("span.kpi-val", { style: { fontSize: "18px" } }, advice), h("span.small.soft", null, "Chỉ mang tính tham khảo")),
    ),
    h("section.card", null,
      h("h2", null, run.state === "accepted" ? "App đã được duyệt" : "Xác nhận duyệt app"),
      h("p.prose", null, run.state === "accepted"
        ? "App đã sẵn sàng sử dụng hoặc đóng gói bàn giao. Sau khi duyệt bạn vẫn có thể quay lại bước Dùng thử để yêu cầu sửa hoặc bước Mô tả app để thêm chức năng."
        : "Duyệt nghĩa là bạn hài lòng với bản này. Duyệt xong bạn vẫn mở dùng thử, tải ZIP hoặc yêu cầu sửa tiếp được."),
      h("div.row", null,
        run.state === "needs_review" && !ctx.drawer && h("button.primary", { onclick: () => ctx.accept(), disabled: ctx.working(run.id) }, "Duyệt app"),
        run.app && h("button", { onclick: () => ctx.openFolder(run.id) }, icon("folder"), run.output_dir ? "Mở thư mục thành phẩm" : "Mở thư mục app"),
        run.app && h("button", { onclick: () => ctx.quick(run.id, "sync", {}, "Đã đồng bộ mã nguồn sạch sang thư mục đích") }, icon("replay"), "Đồng bộ lại"),
        run.app && h("a.button", { href: `/api/export/${run.id}` }, icon("download"), "Tải gói mã nguồn (.zip)"),
        h("button.quiet", { onclick: () => copyText(run.output_dir || run.folder, "đường dẫn thư mục", ctx.say) }, icon("copy"), "Sao chép đường dẫn"),
      ),
      run.output_dir && h("p.small.prose", null,
        h("b", null, "Thư mục thành phẩm: "), run.output_dir,
        run.synced_at && h("span.soft.num", null, ` (đồng bộ lúc ${run.synced_at.slice(11, 16)} ngày ${run.synced_at.slice(8, 10)}/${run.synced_at.slice(5, 7)})`)),
      h("p.small.soft.prose", null, `Thư mục làm việc tạm: ${run.folder}`),
    ),
  ];
}

// ── Chi tiết kỹ thuật ───────────────────────────────────────────────────

function cellBox(data) {
  const text = { ok: "Đạt", bad: "Chưa đạt", now: "Đang làm", none: "Chưa làm" }[data.state];
  const failed = (data.checks ?? []).find(([, passed]) => !passed);
  return h(`div.cell.${data.state}`, { title: data.note || null }, icon(data.state), h("span", null, text),
    data.times > 0 && h("span.small.num", null, [data.times > 1 && `${data.times} lần`, duration(data.seconds), failed && `lỗi ở ${failed[0]}`].filter(Boolean).join(", ")));
}

export function techPanel(ctx) {
  const { run, state } = ctx;
  const openBtn = h("button.tech", {
    "aria-expanded": String(ctx.techOpen),
    onclick: () => { ctx.techOpen = !ctx.techOpen; ctx.draw(true); },
  }, h("b", null, "Chi tiết kỹ thuật"), h("span.small.soft", null, ctx.techOpen ? "Thu gọn" : "Bảng dây chuyền, nhật ký, số lần gọi, hạn mức"));
  if (!ctx.techOpen) return [openBtn];

  const { features, app } = run.line;
  const mine = jobOf(state, run.id);
  const quota = run.quota.filter((q) => QUOTA[q.id]);
  const names = Object.fromEntries((run.spec?.features ?? []).map((f) => [f.name, f.title]));
  const fact = (name, value) => h("div", null, h("dt", null, name), h("dd.num", null, value));

  return [
    openBtn,
    h("div.panel", null,
      mine && h("section.card", null, h("h2", null, mine.running ? "Đang chạy" : mine.stopped ? "Việc vừa dừng" : "Việc vừa chạy"), h("pre.console", { tabIndex: 0, id: "console" }, mine.lines.join("\n") || "Đang bắt đầu...")),
      features.length > 0 && h("section.card", null,
        h("h2", null, "Từng bước của mỗi chức năng"),
        h("div.scroll", null, h("table.line", null,
          h("thead", null, h("tr", null, h("th", { scope: "col" }, "Chức năng"), Object.values(STEPS).map((x) => h("th", { scope: "col" }, x)))),
          h("tbody", null, features.map((f) => h("tr", null, h("th", { scope: "row" }, f.title), Object.keys(STEPS).map((s) => h("td", null, cellBox(f.cells[s]))))))))),
      features.length > 0 && h("section.card", null,
        h("h2", null, "Kiểm tra toàn app"),
        h("div.facts", null, Object.entries(app).map(([s, data]) => h("div", null, h("p.small.soft", null, LOG_STEPS[s]), cellBox(data))))),
      h("section.card", null,
        h("h2", null, "Thống kê đã dùng"),
        h("dl.facts", null,
          fact("Thời gian làm việc", duration(run.seconds)),
          fact("Viết mô tả app", `${run.calls.spec} lần gọi`),
          fact("Viết test và code", `${run.calls.code} lần gọi`),
          fact("Kiểm tra lại", `${run.calls.review} lần gọi`),
          quota.map((q) => fact(QUOTA[q.id], `còn ${percent(q.after)}, lúc đầu ${percent(q.before)}`)))),
      h("section.card", null,
        h("div.card-head", null,
          h("h2", null, "Nhật ký"),
          h("button", { onclick: () => ctx.quick(run.id, "report", {}, "Đã ghi báo cáo vào reports/factory") }, "Ghi báo cáo (.md/.json)")),
        h("dl.facts", null,
          h("div", null, h("dt", null, "Yêu cầu gốc (đã che)"), h("dd.prose", null, run.request ?? "Không lưu vì bị chặn")),
          run.mode && WORKFLOW_MODES[run.mode] && h("div", null, h("dt", null, "Chế độ dây chuyền"), h("dd", null, WORKFLOW_MODES[run.mode][0])),
          run.output_dir && h("div", null, h("dt", null, "Thư mục thành phẩm"), h("dd.prose", null, run.output_dir)),
          h("div", null, h("dt", null, "Thư mục làm việc tạm"), h("dd.prose", null, run.folder))),
        run.log.length > 0 && h("div.scroll", null, h("table.log", null,
          h("thead", null, h("tr", null, ["Giờ", "Bước", "Chức năng", "Kết quả", "Thời gian", "Model", "Ghi chú"].map((x) => h("th", { scope: "col" }, x)))),
          h("tbody", null, [...run.log].reverse().map((x) => h("tr", null,
            h("td.num", null, x.time.slice(11, 19)),
            h("td", null, LOG_STEPS[x.step] ?? x.step),
            h("td", null, names[x.feature] ?? x.feature ?? ""),
            h("td", null, RESULTS[x.result] ?? state.palettes.find((p) => p.name === x.result)?.label ?? x.result ?? ""),
            h("td.num", null, x.seconds ? duration(x.seconds) : ""),
            h("td.small", null, x.model ?? ""),
            h("td.small.prose", null, x.reason)))))),
      ),
    ),
  ];
}

export const PANELS = { spec: specPanel, line: linePanel, try: tryPanel, done: donePanel };

export function drawRun(ctx) {
  const shown = ctx.route().tab ?? here(ctx);
  return [
    stickyBar(ctx),
    h("a.back", { href: "#" }, "‹ Trang chính"),
    stage(ctx, shown),
    jobFailed(ctx),
    h("div.panel", null,
      shown !== here(ctx) && h("div.row", null, h("span.pill.accent", null, `Đang xem lại bước: ${PARTS[shown]}`)),
      ...PANELS[shown](ctx),
      h("section", { id: "tech-section" }, ...techPanel(ctx))),
  ];
}
