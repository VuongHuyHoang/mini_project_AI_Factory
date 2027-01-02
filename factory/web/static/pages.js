// Các trang ngoài chi tiết app: Trang chính, Tạo app mới, Thống kê, Hệ thống (Doctor & Lưu trữ), Danh sách và Hướng dẫn.
import {
  draft, duration, getDraft, h, humanBytes, icon, LOOK, percent,
  PROMPT_TEMPLATES, QUOTA, QUOTA_SHORT, sensitiveHint, setDraft, STATE, TODO, when, WORKFLOW_MODES,
} from "./dom.js";
import { openButtons, progressBar } from "./run.js";

export const labelOf = (r, list) => (
  list.some((x) => x !== r && x.name === r.name)
    ? h("span", null, r.name, h("span.small.soft.num", null, ` · ${when(r.time)}`))
    : h("span", null, r.name)
);

export const signOf = (r) => h(
  `span.sign.${r.state}`,
  { title: STATE[r.state] },
  icon(LOOK[r.state] ?? "wait"),
  h("span.hide", null, STATE[r.state]),
);

const entryRow = (r, list, text, ...buttons) => h(
  "li.entry",
  null,
  h("div", null, h("a.name", { href: `#${r.id}` }, labelOf(r, list)), h("p.small.soft", null, text)),
  h("div.row", null, buttons),
);

const howTo = () => h("ol.how", null, [
  ["Mô tả app", "AI viết mô tả chi tiết. Bạn đọc, chỉnh sửa trực tiếp hoặc yêu cầu AI sửa, rồi duyệt."],
  ["Viết app", "AI tự viết bài test ẩn, viết code và tự kiểm tra tới khi đạt 100%."],
  ["Dùng thử", "Mở app thử theo checklist có sẵn, xem ảnh chụp và góp ý giao diện/code."],
  ["Duyệt & Xuất", "Đúng ý thì duyệt, mở thư mục hoặc tải gói ZIP bàn giao."],
].map(([title, text]) => h("li", null, h("b", null, title), h("p.soft.small", null, text))));

// ── Trang chính ─────────────────────────────────────────────────────────

export function drawHome(ctx) {
  const { apps } = ctx.sorted();
  const todo = apps.filter((r) => TODO[r.state]);
  const done = apps.filter((r) => r.state === "accepted");
  const active = ctx.state.runs.find((r) => r.state === "running");
  const left = ctx.quotaNow ?? ctx.state.quota;
  const known = left && Object.keys(QUOTA).filter((q) => q in left.left);

  if (!apps.length && !active) {
    return [
      h("a.back", { href: "#menu" }, "‹ Danh sách app"),
      h("div.card.new", null,
        h("span.eyebrow", null, "Bắt đầu với AI Factory"),
        h("h1", null, "Tạo app đầu tiên của bạn"),
        h("p.prose.soft", null, "Viết một câu mô tả app bạn muốn. Factory sẽ viết mô tả cho bạn duyệt, tự viết bài test ẩn, viết code full-stack và kiểm thử hoàn chỉnh."),
        howTo(),
        h("div.row", null,
          h("a.button.primary", { href: "#new" }, icon("plus"), "Tạo app mới"),
          h("a.button", { href: "#system" }, icon("system"), "Kiểm tra môi trường"),
        )),
    ];
  }

  return [
    h("a.back", { href: "#menu" }, "‹ Danh sách app"),
    h("div.card-head", { style: { marginBottom: "14px" } },
      h("div", null,
        h("span.eyebrow", null, "Bảng điều khiển"),
        h("h1", null, todo.length ? `Có ${todo.length} việc cần bạn làm` : active ? "Factory đang làm việc" : "Mọi thứ đã sẵn sàng")),
      h("div.row", null,
        h("a.button.primary", { href: "#new" }, icon("plus"), "Tạo app mới"),
        h("a.button", { href: "#stats" }, icon("stats"), "Thống kê"),
      ),
    ),
    h("div.panel", null,
      active && h("section.stage.s-running", { "aria-label": "Đang chạy" },
        h("div.top", null,
          h("div.top-title", null,
            h("div.row", null, h("span.pill.running", null, icon("now"), "Đang chạy"), active.mock && h("span.pill", null, "Chạy thử")),
            h("h2", null, active.name)),
          h("a.button.ghost", { href: `#${active.id}` }, "Xem chi tiết")),
        progressBar(active.progress) ?? h("p.soft", null, ctx.state.job?.run_id === active.id && ctx.state.job.lines.at(-1)?.trim() || "Đang chạy..."),
        ctx.state.job?.run_id === active.id && ctx.state.job.lines.length > 0
          && h("div.ticker", null, ctx.state.job.lines.slice(-3).join("\n")),
      ),

      todo.length > 0 && h("section.card", null,
        h("div.card-head", null, h("h2", null, "Việc cần bạn xử lý"), h("span.pill.wait.num", null, `${todo.length} app`)),
        h("ul", null, todo.map((r) => entryRow(
          r, apps, TODO[r.state][0],
          h("a.button.primary", { href: `#${r.id}`, "aria-label": `${TODO[r.state][1]}: ${r.name}` }, TODO[r.state][1]),
        )))),

      done.length > 0 && h("section.card", null,
        h("div.card-head", null, h("h2", null, "App đã duyệt & sẵn sàng"), h("span.pill.ok.num", null, `${done.length} app`)),
        h("ul", null, done.map((r) => entryRow(
          r, apps,
          ctx.working() && ctx.state.trial?.run_id !== r.id ? "Mở được khi factory làm xong việc đang chạy." : "Bạn đã duyệt app này.",
          ...openButtons(ctx, r.id, false),
          h("a.button.quiet", { href: `/api/export/${r.id}`, title: "Tải gói mã nguồn sạch (.zip)" }, icon("download"), "ZIP"),
        )))),

      h("section.card", null,
        h("div.card-head", null,
          h("h2", null, "Tình trạng factory & Hạn mức"),
          h("div.row", null,
            h("button.quiet", { onclick: () => ctx.readQuota() }, "Đọc lại hạn mức"),
            h("a.button.quiet", { href: "#system" }, icon("system"), "Kiểm tra hệ thống"),
          )),
        h("p", null, ctx.working() || active ? "Đang bận. Mỗi lúc factory chỉ chạy một việc để kiểm soát hạn mức." : "Đang rảnh, sẵn sàng tạo hoặc sửa app mới."),
        h("p", null, known?.length
          ? `Hạn mức Antigravity còn: ${known.map((q) => `${QUOTA_SHORT[q]} ${percent(left.left[q])}`).join(", ")}.`
          : "Chưa có số liệu hạn mức Antigravity."),
        known?.length > 0 && h("p.small.soft.num", null, `Cập nhật lúc ${left.time.slice(11, 16)} ngày ${left.time.slice(8, 10)}/${left.time.slice(5, 7)} · Kết nối: ${ctx.sseOn ? "Thời gian thực (SSE)" : "Tự cập nhật"}`)),
    ),
  ];
}

// ── Danh sách phụ (Chạy thử / Đã dừng, đã ẩn) ───────────────────────────

function drawList(ctx, id) {
  const list = ctx.sorted()[id];
  const text = id === "demo"
    ? "Các bản này dùng bài soạn sẵn để xem factory hoạt động, không phải app theo yêu cầu của bạn."
    : "Yêu cầu đã dừng và app bạn đã ẩn. Không có gì tự bị xóa. Muốn lấy lại chỗ trên ổ đĩa thì bấm Dọn dung lượng.";
  return [
    h("div.panel", null,
      h("section.card", null,
        h("p.soft.prose", null, text),
        list.length
          ? h("ul", null, list.map((r) => entryRow(
              r, list, STATE[r.state],
              h("span.pill." + r.state, null, STATE[r.state]),
              h("a.button", { href: `#${r.id}`, "aria-label": `Xem ${r.name} ${when(r.time)}` }, "Xem"),
            )))
          : h("p.soft", null, "Chưa có bản nào."),
      )),
  ];
}

// ── Hướng dẫn & Phím tắt ────────────────────────────────────────────────

function drawGuide(ctx) {
  const shortcuts = [
    ["Ctrl + K", "Mở hộp tìm nhanh mọi app và gọi lệnh nhanh"],
    ["Phím 1 – 4", "Chuyển nhanh giữa 4 bước khi đang xem một app"],
    ["← / →", "Chuyển ảnh trước / sau trong trình xem ảnh phóng to"],
    ["Esc", "Đóng hộp thoại đang mở"],
  ];
  return [
    h("div.panel", null,
      h("section.card", null, h("h2", null, "Bốn bước để có một app"), howTo()),
      h("section.card", null,
        h("h2", null, "Phím tắt nhanh"),
        h("ul.legend", null, shortcuts.map(([k, desc]) => h("li", null, h("span.kbd", null, k), h("span", null, desc))))),
      h("section.card", null,
        h("h2", null, "Ý nghĩa các dấu trạng thái"),
        h("ul.legend", null, ["needs_review", "running", "accepted", "failed", "stopped"].map((s) => h(
          "li", null,
          h(`span.pill.${s}`, null, icon(LOOK[s] ?? "wait"), {
            needs_review: "Chờ bạn xử lý", running: "Factory đang làm", accepted: "Đã duyệt, dùng được",
            failed: "Chưa đạt bài test", stopped: "Đã dừng",
          }[s]),
        )))),
      h("section.card", null,
        h("h2", null, "Nguyên tắc an toàn cần biết"),
        h("ul.bullets", null, [
          "Trước mọi việc có gọi AI thật, trang luôn hiển thị số lần gọi tối đa và chờ bạn đồng ý.",
          "Bạn có thể sửa tên app, mô tả và nhãn trường ngay ở Bước 1 mà không tốn lượt gọi AI.",
          "Mỗi lúc factory chỉ làm một việc. Tắt cửa sổ thì việc đang chạy dừng lại và chạy tiếp được sau.",
          "Bản sửa không đạt bài test thì factory tự giữ lại bản cũ đang chạy tốt.",
          "Chỉ nhập dữ liệu giả (mock data), không dán mật khẩu, API key hay thông tin cá nhân thật.",
        ].map((x) => h("li", null, x)))),
    ),
  ];
}

// ── Tạo app mới ─────────────────────────────────────────────────────────

function drawNew(ctx) {
  const mode = getDraft("mode", "real");
  const workflow = getDraft("workflow", "standard");
  const currentReq = getDraft("request", "");
  const warnText = sensitiveHint(currentReq);
  const counterEl = h("span.small.soft.num", { id: "req-count" }, `${currentReq.length} / 4000 ký tự`);
  const warnEl = h("div.hint-warn", { id: "req-warn", hidden: !warnText }, warnText);

  const choice = (value, title, text) => h(
    "label.choice-card", null,
    h("input", { type: "radio", name: "mode", value, checked: mode === value, onchange: () => setDraft("mode", value) }),
    h("b", null, title),
    h("span.small.soft", null, text),
  );

  const workflowChoice = (value, [title, text]) => h(
    "label.choice-card", null,
    h("input", { type: "radio", name: "workflow", value, checked: workflow === value, onchange: () => setDraft("workflow", value) }),
    h("b", null, title),
    h("span.small.soft", null, text),
  );

  const submit = async () => {
    const request = getDraft("request", "").trim();
    if (!request) { ctx.say("Hãy viết yêu cầu trước."); return document.getElementById("request")?.focus(); }
    const agent = getDraft("mode", "real");
    const out = getDraft("out", "").trim();
    const options = {
      request, agent,
      "no-ask": getDraft("no-ask", false),
      mode: getDraft("workflow", "standard"),
      ...(out ? { out } : {}),
    };
    await ctx.launch("new", options, "Viết mô tả cho app mới?", agent === "real" ? "Gọi AI" : "Chạy thử", "request");
  };

  const applySample = (tpl) => () => {
    setDraft("request", tpl.text);
    const box = document.getElementById("request");
    if (box) {
      box.value = tpl.text;
      box.focus();
      counterEl.textContent = `${tpl.text.length} / 4000 ký tự`;
      warnEl.hidden = true;
    } else {
      ctx.draw(true);
    }
  };

  const job = ctx.state.job;
  const lastWord = (job && job.command === "new" && !job.run_id)
    ? (job.running
        ? h("p.pill.running", { role: "status" }, icon("now"), "Đang gửi yêu cầu...")
        : h("section.card", null, h("h2", null, "Chưa viết được mô tả app"), h("pre.console", { tabIndex: 0 }, job.lines.join("\n"))))
    : null;

  return [
    h("div.new", null,
      h("div.head", null,
        h("p.soft.prose", null, "Factory viết mô tả chi tiết trước để bạn rà soát và chỉnh sửa. Chỉ sau khi bạn duyệt thì mới bắt đầu viết code.")),
      h("section.card", null,
        h("div.block", null,
          h("span.eyebrow", null, "Gợi ý nhanh (bấm để điền mẫu)"),
          h("div.row", null, PROMPT_TEMPLATES.map((tpl) => h("button.chip-btn", { type: "button", onclick: applySample(tpl) }, tpl.label)))),
        h("label.field", null,
          h("div.row", { style: { justifyContent: "space-between" } }, h("span", null, "Yêu cầu của bạn"), counterEl),
          draft("textarea", "request", {
            maxLength: 4000,
            placeholder: "Ví dụ: App ghi chi tiêu cá nhân, có số tiền, ngày, loại chi tiêu và lọc theo loại...",
            oninput: (e) => {
              counterEl.textContent = `${e.target.value.length} / 4000 ký tự`;
              const hint = sensitiveHint(e.target.value);
              warnEl.textContent = hint;
              warnEl.hidden = !hint;
            },
          }),
          h("span.small.soft", null, "Nội dung nháp tự lưu trong phiên trình duyệt (F5 không bị mất). Chỉ dùng thông tin giả.")),
        warnEl,
        h("fieldset.choices", null,
          h("legend", { style: { marginBottom: "8px" } }, "Chế độ chạy"),
          choice("real", "Làm app thật", "AI làm đúng theo yêu cầu của bạn. Trang luôn báo số lần gọi tối đa trước khi chạy."),
          choice("mock", "Chạy thử", "Dùng bài soạn sẵn để xem factory hoạt động, không tốn lượt gọi AI.")),
        h("fieldset.choices", null,
          h("legend", { style: { marginBottom: "8px" } }, "Chế độ dây chuyền"),
          Object.entries(WORKFLOW_MODES).map(([k, v]) => workflowChoice(k, v))),
        h("label.field", null,
          h("span", null, "Thư mục lưu thành phẩm (tùy chọn)"),
          draft("input", "out", {
            type: "text",
            maxLength: 300,
            placeholder: "Mặc định: E:\\ai-factory-apps\\<tên-app>",
          }),
          h("span.small.soft", null, "Để trống sẽ tự động đồng bộ mã nguồn sạch sang E:\\ai-factory-apps\\ khi app hoàn tất.")),
        h("label.check", null,
          h("input", { type: "checkbox", checked: !getDraft("no-ask", false), onchange: (e) => setDraft("no-ask", !e.target.checked) }),
          h("span", null, "Yêu cầu còn thiếu thì AI hỏi lại tối đa 3 câu trước khi viết mô tả")),
        h("div.row", null,
          h("button.primary", { onclick: submit, disabled: ctx.fullBusy() }, icon("plus"), "Viết mô tả app"),
          ctx.fullBusy() && h("span.soft.small", null, "Đang đạt giới hạn chạy song song, đợi xong 1 app rồi tạo.")),
      ),
      lastWord),
  ];
}

// ── Trang Thống kê & Hạn mức (#stats) ───────────────────────────────────

function drawStats(ctx) {
  const data = ctx.statsData;
  if (!data) {
    return [h("p.soft", null, "Đang tổng hợp số liệu...")];
  }

  const kpi = (label, value, sub = "") => h("div.kpi", null,
    h("span.eyebrow", null, label),
    h("span.kpi-val.num", null, value),
    sub && h("span.small.soft", null, sub));

  const maxTokens = Math.max(1, ...data.apps.map((a) => a.tokens || 0));
  const maxSec = Math.max(1, ...data.apps.map((a) => (a.agent_seconds || 0) + (a.check_seconds || 0)));

  return [
    h("div.panel", null,
      h("div.kpi-grid", null,
        kpi("App chạy model thật", String(data.real_runs), `${data.accepted_runs} đã duyệt · ${data.mock_runs} bản chạy thử`),
        kpi("Đạt ngay lần đầu", data.first_try_rate !== null ? `${data.first_try_rate}%` : "—", data.total_features ? `${data.first_try_count}/${data.total_features} chức năng tạo mới` : "Chưa có chức năng nào"),
        kpi("Thời gian trung vị", data.median_agent_seconds !== null ? duration(data.median_agent_seconds) : "—", data.median_check_seconds !== null ? `Kiểm tra: ${duration(data.median_check_seconds)}` : "Mỗi chức năng"),
        kpi("Token trung vị", data.median_tokens !== null ? data.median_tokens.toLocaleString("vi") : "—", data.median_calls !== null ? `${data.median_calls} lượt Antigravity / chức năng` : ""),
        kpi("Hạn mức / chức năng", data.median_weekly !== null ? percent(data.median_weekly) : "—", data.estimated_features_left !== null ? `Ước tính làm thêm ~${data.estimated_features_left} chức năng` : "Tuần này (trung vị)"),
      ),

      data.apps.length > 0 && h("section.card", null,
        h("h2", null, "So sánh Token & Thời gian theo App"),
        h("div.chart-wrap", null, data.apps.map((a) => {
          const totalSec = Math.round((a.agent_seconds || 0) + (a.check_seconds || 0));
          // Số nhỏ vẫn thấy được thanh, còn số 0 thì không vẽ gì.
          const width = (value, max) => (value > 0 ? Math.max(4, Math.round((100 * value) / max)) : 0);
          const pct = width(a.tokens, maxTokens);
          const secPct = width(totalSec, maxSec);
          const fill = h("div.chart-bar-fill");
          fill.style.width = `${pct}%`;
          const fill2 = h("div.chart-bar-fill");
          fill2.style.width = `${secPct}%`;
          fill2.style.background = "var(--ok)";
          return h("div.chart-row", null,
            h("div", null, h("a.name", { href: `#${a.id}` }, a.name), h("div.small.soft", null, `${a.features} chức năng · ${a.status_text}`)),
            h("div", { style: { display: "grid", gap: "4px" } },
              h("div.chart-bar-bg", { title: `Token: ${a.tokens.toLocaleString("vi")}` }, fill),
              h("div.chart-bar-bg", { title: `Thời gian: ${duration(totalSec)}` }, fill2)),
            h("div.small.num", { style: { textAlign: "right" } },
              h("div", null, `${a.tokens.toLocaleString("vi")} token`),
              h("div.soft", null, duration(totalSec))),
          );
        })),
        h("p.small.soft", null, "Thanh trên (xanh tím): tổng token · Thanh dưới (xanh lá): tổng thời gian agent + build/test."),
      ),

      h("section.card", null,
        h("h2", null, "Chi tiết từng chức năng"),
        data.rows.length
          ? h("div.scroll", null, h("table.log", null,
              h("thead", null, h("tr", null, ["App", "Chức năng", "Việc", "Test / Code", "Kết quả", "Agent", "Token", "Tuần"].map((x) => h("th", { scope: "col" }, x)))),
              h("tbody", null, data.rows.map((r) => h("tr", null,
                h("td", null, h("a", { href: `#${r.run_id}` }, r.app_name), h("span.small.soft", null, ` v${r.spec_version}`)),
                h("td", null, r.feature_title),
                h("td", null, r.kind),
                h("td.num", null, `${r.tester_calls} / ${r.coder_calls}`),
                h("td", null, h("span.pill." + (r.result === "chưa đạt" ? "bad" : "ok"), null, r.result)),
                h("td.num", null, duration(r.agent_seconds)),
                h("td.num", null, r.tokens.toLocaleString("vi")),
                h("td.num", null, r.weekly_unknown ? `${percent(r.weekly_used)}*` : percent(r.weekly_used)),
              )))))
          : h("p.soft", null, "Chưa có lần chạy model thật nào hoàn tất bước viết chức năng."),
      ),
    ),
  ];
}

// ── Trang Hệ thống: Doctor & Quản lý dung lượng (#system) ───────────────

function drawSystem(ctx) {
  const doctor = ctx.doctorData;
  const storage = ctx.storageData;
  if (!doctor && !storage) {
    return [h("p.soft", null, "Đang kiểm tra máy và đo dung lượng...")];
  }
  const sel = ctx.sysSelected;
  const runs = storage?.runs ?? [];
  const validIds = new Set(runs.map((r) => r.id));
  for (const id of [...sel]) if (!validIds.has(id)) sel.delete(id);

  const chosenRuns = runs.filter((r) => sel.has(r.id));
  const cleanIds = chosenRuns.filter((r) => r.cleanable).map((r) => r.id);
  const delIds = chosenRuns.filter((r) => r.deletable).map((r) => r.id);

  const selectAllCleanable = () => {
    sel.clear();
    runs.filter((r) => r.cleanable).forEach((r) => sel.add(r.id));
    ctx.draw(true);
  };
  const selectAllDeletable = () => {
    sel.clear();
    runs.filter((r) => r.deletable).forEach((r) => sel.add(r.id));
    ctx.draw(true);
  };

  const badge = { ok: ["pill ok", "Đạt"], warn: ["pill wait", "Cảnh báo"], error: ["pill bad", "Lỗi"] };

  return [
    h("div.panel", null,
      h("div.kpi-grid", null,
        h("div.kpi", null, h("span.eyebrow", null, "Môi trường"), h("span.kpi-val.num", null, doctor ? `${doctor.summary.ok}/${doctor.items.length} đạt` : "…"), h("span.small.soft", null, doctor ? `${doctor.summary.warn} cảnh báo · ${doctor.summary.error} lỗi` : "Đang kiểm tra...")),
        h("div.kpi", null, h("span.eyebrow", null, "Tổng lần chạy"), h("span.kpi-val.num", null, storage ? String(storage.run_count) : "…"), h("span.small.soft", null, storage ? storage.folder : "Đang đo dung lượng...")),
        h("div.kpi", null, h("span.eyebrow", null, "Dung lượng đang chiếm"), h("span.kpi-val.num", null, storage ? humanBytes(storage.total_bytes) : "…"), h("span.small.soft", null, storage ? `Có thể dọn đệm: ${humanBytes(storage.cache_bytes)}` : "Đang quét thư mục...")),
      ),

      h("section.card", null,
        h("div.card-head", null, h("h2", null, "Kiểm tra máy"), h("span.small.soft", null, "Không gọi model, không hiển thị giá trị API key")),
        doctor
          ? h("div", null, doctor.items.map((item) => h("div.doc-item", null,
              h("div", { style: { flex: "1 1 280px" } },
                h("b", null, item.name),
                h("p.small.soft", null, item.detail),
                item.hint && h("p.small", { style: { color: "var(--wait)", marginTop: "2px" } }, `Cách xử lý: ${item.hint}`)),
              h(`span.${badge[item.status][0]}`, null, badge[item.status][1]),
            )))
          : h("p.soft", null, "Đang kiểm tra phần mềm và cấu hình..."),
      ),

      h("section.card", null,
        h("div.card-head", null,
          h("div", null, h("h2", null, "Quản lý dung lượng lưu trữ"), h("p.small.soft", null, "Dọn đệm chỉ xóa node_modules/.expo, app vẫn mở được. Xóa vĩnh viễn chỉ áp dụng cho bản chạy thử hoặc đã dừng.")),
          storage && h("div.row", null,
            h("button.chip-btn", { onclick: selectAllCleanable, disabled: !runs.some((r) => r.cleanable) }, "Chọn tất cả có thể dọn đệm"),
            h("button.chip-btn", { onclick: selectAllDeletable, disabled: !runs.some((r) => r.deletable) }, "Chọn bản chạy thử / đã dừng"),
          ),
        ),
        sel.size > 0 && h("div.row", { style: { padding: "10px 14px", borderRadius: "12px", background: "var(--surface-2)" } },
          h("span.small", null, `Đang chọn ${sel.size} mục`),
          h("span.spacer"),
          h("button", { disabled: !cleanIds.length || ctx.working(), onclick: () => ctx.runSystemAction("clean", cleanIds) }, icon("clean"), `Dọn bộ nhớ đệm (${cleanIds.length})`),
          h("button.danger", { disabled: !delIds.length || ctx.working(), onclick: () => ctx.runSystemAction("delete", delIds) }, icon("trash"), `Xóa vĩnh viễn (${delIds.length})`),
        ),
        !storage
          ? h("p.soft", null, "Đang đo dung lượng các thư mục lần chạy...")
          : runs.length
            ? h("div.scroll", null, h("table.log", null,
                h("thead", null, h("tr", null, ["", "App", "Loại", "Trạng thái", "Mã nguồn", "Bộ đệm", "Tổng"].map((x) => h("th", { scope: "col" }, x)))),
                h("tbody", null, runs.map((r) => h("tr", null,
                  h("td", { style: { width: "34px" } }, h("input", {
                    type: "checkbox",
                    checked: sel.has(r.id),
                    disabled: !r.cleanable && !r.deletable,
                    "aria-label": `Chọn ${r.name}`,
                    onchange: (e) => { e.target.checked ? sel.add(r.id) : sel.delete(r.id); ctx.draw(true); },
                  })),
                  h("td", null, h("a.name", { href: `#${r.id}` }, r.name), h("div.small.soft.num", null, r.id)),
                  h("td", null, h("span.pill." + (r.mock ? "" : "accent"), null, r.mock ? "Chạy thử" : "App thật")),
                  h("td", null, h("span.pill." + r.status, null, STATE[r.status] ?? r.status)),
                  h("td.num.small", null, humanBytes(r.source_bytes)),
                  h("td.num.small", null, r.cache_bytes ? humanBytes(r.cache_bytes) : "0 B"),
                  h("td.num", null, h("b", null, humanBytes(r.total_bytes))),
                )))))
            : h("p.soft", null, "Thư mục lưu trữ đang trống."),
      ),
    ),
  ];
}

export const PAGES = {
  new: { title: "Bạn muốn tạo app gì?", draw: drawNew },
  demo: { title: "Bản chạy thử", draw: (ctx) => drawList(ctx, "demo") },
  old: { title: "Đã dừng, đã ẩn", draw: (ctx) => drawList(ctx, "old"), action: () => h("a.button", { href: "#system" }, icon("clean"), "Dọn dung lượng") },
  guide: { title: "Hướng dẫn", draw: drawGuide },
  stats: { title: "Thống kê và hạn mức", draw: drawStats, action: (ctx) => h("button", { onclick: () => ctx.loadStats(true) }, "Làm mới") },
  system: { title: "Máy và dung lượng", draw: drawSystem, action: (ctx) => h("button", { onclick: () => ctx.loadSystem(true) }, "Kiểm tra lại") },
};
