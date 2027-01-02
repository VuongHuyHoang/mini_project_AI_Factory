// Tiện ích DOM an toàn (không dùng innerHTML), biểu tượng SVG, định dạng, giao diện Sáng/Tối và bộ nhớ nháp.

export const STATE = {
  running: "Đang làm",
  needs_answers: "Chờ bạn trả lời",
  needs_approval: "Chờ bạn duyệt mô tả",
  needs_review: "Chờ bạn dùng thử",
  paused: "Tạm dừng, chạy tiếp được",
  interrupted: "Đang dở, chạy tiếp được",
  failed: "Có chức năng chưa đạt",
  accepted: "Đã duyệt",
  stopped: "Đã dừng",
};

export const TODO = {
  needs_answers: ["AI cần hỏi thêm vài điều trước khi viết mô tả app.", "Trả lời"],
  needs_approval: ["AI đã viết xong mô tả app. Bạn đọc và duyệt thì factory mới viết code.", "Đọc mô tả"],
  needs_review: ["App đã viết xong và đạt mọi bài test. Bạn mở ra dùng thử rồi duyệt.", "Dùng thử"],
  paused: ["Factory đang tạm dừng app này. Phần đã xong vẫn còn.", "Xem và chạy tiếp"],
  interrupted: ["Lần chạy trước bị ngắt giữa chừng. Phần đã xong vẫn còn.", "Xem và chạy tiếp"],
  failed: ["Có chức năng chưa đạt bài test sau nhiều lần sửa.", "Xem và xử lý"],
};

export const STEPS = {
  tester: "Viết test",
  test_checks: "Thử bài test",
  coder: "Viết code",
  checks: "Build và chạy test",
  review: "Kiểm tra lại code",
};

export const LOG_STEPS = {
  ...STEPS,
  guard: "Kiểm tra yêu cầu",
  ask: "Hỏi lại bạn",
  analyst: "Phân tích yêu cầu",
  architect: "Chọn quan hệ",
  revise: "Sửa mô tả app",
  tweak: "Sửa nhanh tên & nhãn",
  approve: "Duyệt mô tả app",
  quota: "Đọc hạn mức",
  release: "Kiểm tra bản giao",
  accept: "Duyệt app",
  fix: "Yêu cầu sửa",
  shots: "Chụp màn hình",
  review_ui: "Kiểm tra lại giao diện",
  lead: "Kỹ sư trưởng gỡ kẹt",
  color: "Đổi màu",
  style: "Đổi phong cách",
};

export const RESULTS = {
  pass: "Đạt", fail: "Chưa đạt", ok: "Xong", error: "Lỗi", approved: "Đã duyệt", accepted: "Đã duyệt",
  requested: "Đã nhận", fixed: "Đã sửa, có test chứng minh", changed: "Đã đổi, không có test chứng minh", kept_old: "Giữ bản cũ", cancelled: "Đã bỏ", blocked: "Bị chặn",
  not_reviewed: "Không có kết quả", timeout: "Quá thời gian", quota: "Hết hạn mức", unsafe: "Không an toàn",
  updated: "Đã cập nhật", fix_code: "Tự sửa code", fix_test: "Tự sửa bài test", ask_human: "Cần bạn quyết định",
};

export const SEVERITY = { high: "Nặng", medium: "Vừa", low: "Nhẹ" };
export const PARTS = { spec: "Mô tả app", line: "Viết app", try: "Dùng thử", done: "Duyệt" };
export const WORKFLOW_MODES = {
  fast: ["Nhanh", "Song song Tester + Coder, bỏ Red-UI để dựng nguyên mẫu nhanh nhất."],
  standard: ["Tiêu chuẩn", "Đủ Blind TDD (API + UI), song song 2 bể AI và tự đồng bộ bản sạch."],
  thorough: ["Kỹ", "Thêm Kỹ sư trưởng tự gỡ kẹt và tự sửa lỗi review mức cao trước khi giao."],
};
export const QUOTA_SHORT = { "gemini-weekly": "Gemini tuần", "gemini-5h": "Gemini 5 giờ", "3p-weekly": "Claude 3P tuần", "3p-5h": "Claude 3P 5 giờ" };
export const QUOTA = {
  "gemini-weekly": "Antigravity Gemini, tuần này", "gemini-5h": "Antigravity Gemini, 5 giờ",
  "3p-weekly": "Antigravity Claude 3P, tuần này", "3p-5h": "Antigravity Claude 3P, 5 giờ",
};
export const LOOK = { running: "now", accepted: "ok", failed: "bad", stopped: "none" };

export const PROMPT_TEMPLATES = [
  {
    label: "Quản lý công việc",
    text: "App quản lý công việc cá nhân gồm tiêu đề, mô tả, hạn hoàn thành, mức ưu tiên (thấp, vừa, cao) và trạng thái xong hay chưa. Lọc được theo mức ưu tiên và trạng thái.",
  },
  {
    label: "Sổ chi tiêu cá nhân",
    text: "App ghi chép chi tiêu cá nhân gồm nội dung, số tiền (từ 0 trở lên), ngày chi, nhóm chi tiêu (ăn uống, đi lại, hóa đơn, mua sắm) và ghi chú. Lọc được theo nhóm chi tiêu.",
  },
  {
    label: "Góp ý nội bộ",
    text: "App góp ý nội bộ cho nhân viên. Mọi người đăng góp ý gồm tiêu đề, nội dung và nhóm (môi trường, quy trình, phúc lợi), ai cũng đọc được. Mọi người bình luận dưới góp ý và bấm ủng hộ mỗi người một lần. Admin xóa được góp ý và bình luận không phù hợp.",
  },
  {
    label: "Đặt phòng họp",
    text: "App đăng ký phòng họp cho công ty gồm tiêu đề cuộc họp, phòng (Phòng A, Phòng B, Phòng Hội thảo), ngày họp, số người tham dự và ghi chú. Mọi người xem được lịch họp, chỉ người đặt hoặc admin được sửa và hủy.",
  },
];

/** Tạo phần tử an toàn: h("div.card", { onclick }, "chữ", phần tử con). */
export function h(tag, attrs, ...children) {
  const [name, ...classes] = tag.split(".");
  const element = document.createElement(name);
  if (classes.length) element.className = classes.join(" ");
  for (const [key, value] of Object.entries(attrs ?? {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key.startsWith("on")) element.addEventListener(key.slice(2), value);
    else if (key === "style" && typeof value === "object") Object.assign(element.style, value);
    else if (key in element && key !== "list") element[key] = value;
    else element.setAttribute(key, value === true ? "" : value);
  }
  element.append(...children.flat(3).filter((c) => c !== null && c !== undefined && c !== false));
  return element;
}

const ICONS = {
  ok: "M4 9.5l3.2 3.2L14 6",
  bad: "M5 5l8 8M13 5l-8 8",
  now: "M9 2.5a6.5 6.5 0 1 1-6.5 6.5",
  none: "M6 9h6",
  wait: "M9 9h.01",
  home: "M3 8.5L9 3.5l6 5V15a1 1 0 0 1-1 1h-3.5v-4h-3v4H4a1 1 0 0 1-1-1z",
  stats: "M4 14V9M9 14V4M14 14V7M2.5 15.5h13",
  system: "M9 6.2a2.8 2.8 0 1 0 0 5.6 2.8 2.8 0 0 0 0-5.6zM9 2.5v2M9 13.5v2M2.5 9h2M13.5 9h2M4.4 4.4l1.4 1.4M12.2 12.2l1.4 1.4M13.6 4.4l-1.4 1.4M5.8 12.2l-1.4 1.4",
  guide: "M4 3.5h8.5A1.5 1.5 0 0 1 14 5v10H5.5A1.5 1.5 0 0 1 4 13.5zM6.5 7h5M6.5 10h4",
  demo: "M6 4.5l8 4.5-8 4.5z",
  archive: "M3 4.5h12v3H3zM4.5 7.5v7h9v-7M7.5 10.5h3",
  plus: "M9 4v10M4 9h10",
  search: "M8 3.5a4.5 4.5 0 1 0 0 9 4.5 4.5 0 0 0 0-9zM11.5 11.5L15 15",
  copy: "M6 6h8v9H6zM4 12H3V3h9v1",
  folder: "M2.5 5a1.5 1.5 0 0 1 1.5-1.5h3.2l1.5 1.5H14a1.5 1.5 0 0 1 1.5 1.5v7A1.5 1.5 0 0 1 14 15H4a1.5 1.5 0 0 1-1.5-1.5z",
  download: "M9 3v8M5.8 8.2L9 11.4l3.2-3.2M3.5 14.5h11",
  sun: "M9 5.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7zM9 2v1.5M9 14.5V16M2 9h1.5M14.5 9H16M4 4l1.1 1.1M12.9 12.9L14 14M14 4l-1.1 1.1M5.1 12.9L4 14",
  moon: "M13.8 11.2A5.8 5.8 0 0 1 6.8 4.2a5.8 5.8 0 1 0 7 7z",
  desktop: "M3 4h12v8H3zM6.5 14.5h5M9 12v2.5",
  collapse: "M11.5 4.5L7 9l4.5 4.5M4.5 4v10",
  expand: "M6.5 4.5L11 9l-4.5 4.5M13.5 4v10",
  edit: "M11.8 3.5l2.7 2.7L6.5 14.2 3.5 14.5l.3-3z",
  clone: "M6.5 6.5h8v8h-8zM3.5 11.5v-8h8",
  clean: "M4 14.5h10M6.5 14.5l1-6.5h3l1 6.5M9 3v5",
  trash: "M4 5h10M6.5 5V3.5h5V5M5.5 5l.6 9.5h5.8l.6-9.5",
  more: "M4 9h.01M9 9h.01M14 9h.01",
  close: "M4.5 4.5l9 9M13.5 4.5l-9 9",
  wide: "M10.5 3.5h4v4M14.5 3.5l-5 5M7.5 14.5h-4v-4M3.5 14.5l5-5",
  replay: "M3 9a6 6 0 1 0 2-4.5M3 3v3.500h3.500",
  pause: "M6.5 4.500v9M11.5 4.500v9",
  spec: "M4.500 2.500h6l3 3v10h-9zM7 9h4M7 12h4",
  line: "M6 5.500L2.500 9 6 12.500M12 5.500L15.500 9 12 12.500",
  try: "M3.500 2.500l11 5-4.800 1.700L8 14z",
  compare: "M3 4.5h5v9H3zM10 4.5h5v9h-5z",
};

export function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  svg.setAttribute("viewBox", "0 0 18 18");
  svg.setAttribute("aria-hidden", "true");
  for (const [k, v] of Object.entries({
    d: ICONS[name] ?? ICONS.none,
    fill: "none",
    stroke: "currentColor",
    "stroke-width": name === "wait" ? 7 : name === "more" ? 3 : 1.9,
    "stroke-linecap": "round",
    "stroke-linejoin": "round",
  })) path.setAttribute(k, v);
  svg.append(path);
  return svg;
}

export const duration = (s) => (s < 60 ? `${Math.round(s)} giây` : s < 3600 ? `${Math.round(s / 60)} phút` : `${Math.floor(s / 3600)} giờ ${Math.round((s % 3600) / 60)} phút`);
export const percent = (x) => `${(x * 100).toLocaleString("vi", { maximumFractionDigits: 1 })}%`;
export const when = (t) => `${t.slice(9, 11)}:${t.slice(11, 13)} ngày ${t.slice(6, 8)}/${t.slice(4, 6)}`;
export const bare = (text) => String(text ?? "").normalize("NFD").replace(/\p{M}/gu, "").replace(/đ/gi, "d").toLowerCase();
export const isRun = (id) => /^\d/.test(id ?? "");

export function humanBytes(n) {
  if (n >= 1024 ** 3) return `${(n / 1024 ** 3).toFixed(2)} GB`;
  if (n >= 1024 ** 2) return `${(n / 1024 ** 2).toFixed(1)} MB`;
  if (n >= 1024) return `${Math.round(n / 1024)} KB`;
  return `${n} B`;
}

// ── Giao diện Sáng / Tối / Theo hệ thống ────────────────────────────────

const THEMES = ["light", "dark", "system"];
export const THEME_META = {
  light: { label: "Giao diện: Sáng", icon: "sun" },
  dark: { label: "Giao diện: Tối", icon: "moon" },
  system: { label: "Giao diện: Theo máy", icon: "desktop" },
};

export function getTheme() {
  try {
    const saved = localStorage.getItem("factory-theme");
    return THEMES.includes(saved) ? saved : "light";
  } catch {
    return "light";
  }
}

export function applyTheme(theme = getTheme()) {
  document.documentElement.dataset.theme = theme;
  try { localStorage.setItem("factory-theme", theme); } catch { /* ignore */ }
  return theme;
}

export function cycleTheme() {
  const next = THEMES[(THEMES.indexOf(getTheme()) + 1) % THEMES.length];
  return applyTheme(next);
}

// ── Thu gọn cột trái ────────────────────────────────────────────────────

export function isCollapsed() {
  try { return localStorage.getItem("factory-side-collapsed") === "1"; } catch { return false; }
}

export function setCollapsed(flag) {
  document.body.classList.toggle("collapsed", flag);
  try { localStorage.setItem("factory-side-collapsed", flag ? "1" : "0"); } catch { /* ignore */ }
}

// ── Tự chạy tiếp khi hạn mức hồi ────────────────────────────────────────

export function waitOn() {
  try { return localStorage.getItem("factory-wait") !== "0"; } catch { return true; }
}

export function waitChoice() {
  return h("label.check", null,
    h("input", { type: "checkbox", checked: waitOn(), onchange: (e) => { try { localStorage.setItem("factory-wait", e.target.checked ? "1" : "0"); } catch { /* ignore */ } } }),
    h("span", null, "Hết hạn mức thì đợi rồi tự chạy tiếp, nếu cửa sổ factory còn mở"));
}

// ── Lưu nháp vào sessionStorage (không mất khi F5) ──────────────────────

const DRAFT_STORE = "factory-drafts-v1";
const drafts = (() => {
  try { return JSON.parse(sessionStorage.getItem(DRAFT_STORE) ?? "{}"); } catch { return {}; }
})();

function persistDrafts() {
  try { sessionStorage.setItem(DRAFT_STORE, JSON.stringify(drafts)); } catch { /* ignore */ }
}

export const getDraft = (key, fallback = "") => (key in drafts ? drafts[key] : fallback);
export function setDraft(key, value) {
  drafts[key] = value;
  persistDrafts();
}
export function clearDraft(key) {
  delete drafts[key];
  persistDrafts();
}

export function draft(tag, key, attrs) {
  return h(tag, {
    value: getDraft(key, ""),
    oninput: (e) => {
      setDraft(key, e.target.value);
      attrs?.oninput?.(e);
    },
    id: key,
    ...Object.fromEntries(Object.entries(attrs ?? {}).filter(([k]) => k !== "oninput")),
  });
}

// ── Sao chép 1 chạm & cảnh báo sớm dữ liệu nhạy cảm ─────────────────────

export async function copyText(text, label, say) {
  try {
    await navigator.clipboard.writeText(text);
    say(`Đã sao chép ${label}`);
  } catch {
    const tmp = h("textarea", { value: text });
    tmp.style.position = "fixed";
    tmp.style.opacity = "0";
    document.body.append(tmp);
    tmp.select();
    document.execCommand("copy");
    tmp.remove();
    say(`Đã sao chép ${label}`);
  }
}

const SENSITIVE_HINT = /\b(?:sk-[A-Za-z0-9]{16,}|AIza[0-9A-Za-z\-_]{20,}|gsk_[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{16,}|BEGIN\s+(?:RSA\s+)?PRIVATE\s+KEY)\b|(?:mật khẩu|mat khau|password|api[_\s-]?key)\s*[:=]\s*\S+/i;

export function sensitiveHint(text) {
  return SENSITIVE_HINT.test(text || "")
    ? "Có vẻ bạn đang nhập mật khẩu, API key hoặc khóa bí mật. Factory sẽ chặn yêu cầu này — hãy xóa hoặc thay bằng mô tả chung."
    : "";
}
