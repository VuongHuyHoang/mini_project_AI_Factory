// Cột agent và bảng bốn cột. Mỗi thẻ và mỗi robot được giữ nguyên, chỉ đổi phần thay đổi, để chuyển động không bị ngắt.
import { bare, h, icon, isRun, TODO, when } from "./dom.js";
import { appear, createStage, glide, lively, stars } from "./motion.js";
import { CREW } from "./robot.js";
import { openButtons, triedSize } from "./run.js";

export const LANES = [
  ["spec", "Mô tả", "Chưa có app nào ở bước này. Bấm dấu cộng để tạo."],
  ["line", "Viết app", "App bạn duyệt mô tả sẽ sang đây để robot làm."],
  ["try", "Dùng thử", "App viết xong sẽ chờ bạn thử ở đây."],
  ["done", "Đã duyệt", "App bạn duyệt sẽ nằm ở đây."],
];
const HEAD = {
  needs_answers: "Chờ bạn trả lời", needs_approval: "Chờ bạn duyệt mô tả", needs_review: "Chờ bạn dùng thử",
  paused: "Tạm dừng, chờ bạn", interrupted: "Bị ngắt, chờ bạn chạy tiếp", failed: "Chưa đạt, chờ bạn xử lý", accepted: "Đã duyệt", stopped: "Đã dừng",
};
const minutes = (since) => {
  const passed = Math.floor((Date.now() / 1000 - since) / 60);
  return passed < 1 ? "vừa bắt đầu" : `${passed} phút`;
};

/** Những gì hiện trên một thẻ. */
function face(r) {
  const p = r.progress, line = r.column === "line";
  if (r.state === "running") {
    const doing = r.actor ? `Đang ${r.actor.step}` : "Đang làm";
    const featNote = p?.number ? `Chức năng ${p.number}/${p.features}: ${p.feature}` : r.actor?.feature ?? "";
    const liveNote = r.actor?.detail ? (featNote ? `${featNote} · ${r.actor.detail}` : r.actor.detail) : featNote;
    return {
      tone: "running", look: "now", head: p?.waiting ? `Hết hạn mức, đợi tới ${p.waiting}` : doing,
      note: liveNote,
      percent: p && !p.waiting && !r.replay ? p.percent : null, left: p?.left ? `Còn khoảng ${p.left} phút` : "", pips: line,
    };
  }
  const note = {
    needs_answers: "AI cần hỏi thêm vài điều", needs_approval: `${r.total} chức năng`, needs_review: r.tries && !r.replay ? `Đã thử ${Math.min(triedSize(r), r.tries)}/${r.tries} việc` : "",
  }[r.state] ?? (TODO[r.state] ? r.reason : "");
  return { tone: r.state, look: { accepted: "ok", failed: "bad" }[r.state] ?? "wait", head: HEAD[r.state] ?? r.state, note, percent: null, left: "", pips: line };
}

function makeCard(r) {
  const link = h("a.cover"), time = h("span.app-time.num"), head = h("span"), sign = h("span.app-sign"), note = h("p.app-note");
  const fill = h("i"), meter = h("div.app-meter", { role: "progressbar", "aria-valuemin": 0, "aria-valuemax": 100, "aria-label": "Tiến độ" }, fill);
  const pips = h("span.pips"), foot = h("span.small"), actions = h("div.app-actions"), slot = h("span.slot");
  const el = h("li.app", null,
    h("div.app-title", null, h("h3", null, link), time), h("p.app-head", null, sign, head), note, meter,
    h("div.app-foot", null, pips, foot), actions, slot);
  const seen = {};
  const put = (key, value, work) => { if (seen[key] !== value) { seen[key] = value; work(value); } };
  return {
    el, slot, lane: null,
    update(r, twins, ctx) {
      const f = face(r);
      put("href", r.href ?? `#${r.id}`, (x) => { link.href = x; });
      put("name", r.name, (x) => { link.textContent = x; });
      put("time", twins ? when(r.time) : "", (x) => { time.textContent = x; time.hidden = !x; });
      put("tone", `app ${f.tone}${r.state === "running" ? " busy" : ""}`, (x) => { el.className = x; });
      put("look", f.look, (x) => sign.replaceChildren(icon(x)));
      put("head", f.head, (x) => { head.textContent = x; });
      put("note", f.note, (x) => { note.textContent = x; note.hidden = !x; });
      put("percent", f.percent, (x) => {
        meter.hidden = x === null;
        fill.style.transform = `scaleX(${(x ?? 0) / 100})`;
        meter.setAttribute("aria-valuenow", x ?? 0);
      });
      put("pips", f.pips && f.percent === null ? `${r.done}/${r.total}` : "", (x) => {
        pips.hidden = !x;
        pips.replaceChildren(...(x ? Array.from({ length: Math.min(r.total, 8) }, (_, i) => h(i < r.done ? "i.on" : "i")) : []));
      });
      put("foot", [f.pips && `Xong ${r.done}/${r.total} chức năng`, f.left, r.mock && "Chạy thử"].filter(Boolean).join(" · "), (x) => { foot.textContent = x; });
      const open = ctx.state?.trial?.run_id === r.id;
      put("actions", r.column === "done" && !r.replay ? `${open}|${ctx.working()}|${ctx.state?.trial?.url}` : "", (x) => {
        actions.hidden = !x;
        actions.replaceChildren(...(x ? openButtons(ctx, r.id, false) : []));
      });
    },
  };
}

export function createBoard({ crew, root, overlay, live, ctx }) {
  // Cột trái
  const homes = {}, rows = {};
  const list = h("ul.mates", null, CREW.map(([who, name]) => {
    homes[who] = h("span.home");
    const text = h("span.small", null, "Đang nghỉ"), extra = h("span.small.num");
    rows[who] = { el: h(`li.mate.m-${who}`, null, homes[who], h("div", null, h("b", null, name), text, extra)), text, extra };
    return rows[who].el;
  }));
  const quiet = h("p.mates-quiet.small", null, "Các agent đang nghỉ");
  crew.append(list, quiet);

  // Bốn cột
  const lanes = Object.fromEntries(LANES.map(([id, title, empty]) => {
    const count = h("span.lane-count.num"), cards = h("ul.cards"), none = h("p.lane-empty.small", null, empty);
    const el = h(`section.lane.l-${id}`, { "aria-label": title },
      h("header", null, h("span.lane-sign", null, icon({ done: "ok" }[id] ?? id)), h("h2", null, title), count,
        id === "spec" && h("a.icon-btn.lane-add", { href: "#new", "aria-label": "Tạo app mới", title: "Tạo app mới" }, icon("plus"))),
      cards, none);
    return [id, { el, count, cards, none }];
  }));
  const tabs = h("div.lane-tabs", { role: "group", "aria-label": "Chọn cột" }, LANES.map(([id, title]) => {
    const badge = h("span.num");
    lanes[id].tab = h("button", { onclick: () => pick(id) }, title, badge);
    lanes[id].badge = badge;
    return lanes[id].tab;
  }));
  const grid = h("div.board", null, LANES.map(([id]) => lanes[id].el));
  root.append(tabs, grid);

  function pick(id) {
    for (const [key, lane] of Object.entries(lanes)) {
      lane.el.classList.toggle("shown", key === id);
      lane.tab.setAttribute("aria-pressed", String(key === id));
    }
  }

  const cards = new Map();
  const stage = createStage(overlay, homes, (id) => cards.get(id)?.slot ?? null);
  let before = {}, working = null, said = "", first = true, shownActor = null;

  // Thẻ đang chạy lên đầu để luôn thấy robot, rồi tới thẻ chờ bạn
  const rank = (r) => (r.state === "running" ? 0 : TODO[r.state] ? 1 : 2);

  function render(all, { jump = false, rate = 1 } = {}) {
    jump ||= first;
    stage.rate = rate;
    const shown = all.filter((r) => r.column).sort((a, b) => rank(a) - rank(b) || (a.time < b.time ? 1 : -1));
    const fresh = all.find((r) => r.was);
    if (fresh && cards.has(fresh.was) && !cards.has(fresh.id)) { // thẻ tạm của app vừa tạo thành thẻ thật
      cards.set(fresh.id, cards.get(fresh.was));
      cards.delete(fresh.was);
    }
    const old = new Map([...cards].map(([id, c]) => [id, c.el.getBoundingClientRect()]));
    for (const c of cards.values()) c.el.getAnimations().forEach((x) => x.cancel());

    const keep = new Set(shown.map((r) => r.id)), runner = shown.find((r) => r.state === "running");
    const next = runner?.actor ? { who: runner.actor.who, card: runner.id } : null;
    const gone = [...cards].filter(([id]) => !keep.has(id));
    if (gone.some(([id]) => id === working?.card)) { stage.update(null, "", true); working = null; } // thẻ biến mất thì robot về chỗ trước
    for (const [id, c] of gone) { c.el.remove(); cards.delete(id); }

    const moved = new Set(), added = new Set();
    for (const [id, lane] of Object.entries(lanes)) {
      const mine = shown.filter((r) => r.column === id);
      mine.forEach((r, i) => {
        let c = cards.get(r.id);
        if (!c) { c = makeCard(r); cards.set(r.id, c); added.add(r.id); }
        c.update(r, mine.some((x) => x !== r && x.name === r.name), ctx);
        if (c.lane && c.lane !== id) moved.add(r.id);
        c.lane = id;
        if (lane.cards.children[i] !== c.el) lane.cards.insertBefore(c.el, lane.cards.children[i] ?? null);
      });
      lane.count.textContent = lane.badge.textContent = String(mine.length);
      lane.none.hidden = mine.length > 0;
    }
    if (first) pick(shown.find((r) => TODO[r.state] || r.state === "running")?.column ?? "spec");

    // Bước vừa xong đạt hay không
    const was = working && before[working.card], now = working && shown.find((r) => r.id === working.card);
    let result = "";
    if (was && now) {
      if (now.state !== "running") result = { failed: "bad", paused: "", interrupted: "" }[now.state] ?? "good";
      else if (now.last && now.last.n !== was.last?.n) result = now.last.good ? "good" : "bad";
    }
    stage.update(next, result, jump);
    working = next;

    if (!jump) {
      for (const [id, c] of cards) {
        const from = old.get(id);
        if (from) glide(c.el, from, c.el.getBoundingClientRect(), moved.has(id), rate);
        else if (added.has(id)) appear(c.el);
        if (moved.has(id) && c.lane === "done" && before[id]?.state !== "accepted") setTimeout(() => stars(overlay, c.el), lively() ? 700 / rate : 0);
      }
    }
    shownActor = runner ?? null;
    doing();
    speak(shown, runner);
    before = Object.fromEntries(shown.map((r) => [r.id, r]));
    first = false;
  }

  /** Dòng chữ cạnh từng robot (hiện trực tiếp thao tác file/lệnh live từ stream-json nếu có). */
  function doing() {
    const actor = shownActor?.actor;
    for (const [who, row] of Object.entries(rows)) {
      const mine = actor?.who === who;
      row.el.classList.toggle("active", mine);
      const text = mine ? (actor.detail || `Đang ${actor.step}`) : "Đang nghỉ";
      const extra = mine ? [shownActor.name, actor.worker, actor.since && minutes(actor.since)].filter(Boolean).join(" · ") : "";
      if (row.text.textContent !== text) row.text.textContent = text;
      if (row.extra.textContent !== extra) row.extra.textContent = extra;
    }
    quiet.hidden = !!actor;
  }
  setInterval(doing, 15_000);

  /** Trình đọc màn hình chỉ nghe một câu khi đổi bước. */
  function speak(shown, runner) {
    const text = runner?.actor ? `${runner.name}: đang ${runner.actor.step}`
      : shown.filter((r) => before[r.id] && before[r.id].state !== r.state).map((r) => `${r.name}: ${HEAD[r.state] ?? ""}`).join(". ");
    if (text && text !== said && !first) live.textContent = text;
    said = text || said;
  }

  return { render, pick, focus: (id) => cards.get(id)?.el.querySelector("a").focus({ preventScroll: true }) };
}

/** Các app nằm trên bảng, theo bộ lọc. App đang chạy luôn hiện. */
export function pickRuns(runs, { demo, query }) {
  const wanted = bare(query.trim());
  return runs.filter((r) => r.state === "running" || (!r.hidden && (demo || !r.mock) && (!wanted || bare(r.name).includes(wanted))));
}

/** App vừa bấm tạo nhưng chưa có mã lần chạy thì hiện bằng một thẻ tạm. */
export function fresh(job, mine) {
  if (job?.command !== "new" || !mine) return null;
  if (isRun(job.run_id)) return { became: job.run_id };
  const base = { id: "new", href: "#new", name: "App mới", mock: false, time: "99999999-999999", column: "spec", done: 0, total: 0, version: 0, tries: 0, last: null, progress: null };
  if (job.running) return { card: { ...base, state: "running", actor: { who: "check", step: "kiểm tra yêu cầu", feature: null, since: Math.floor(job.started) } } };
  return job.code && !job.stopped ? { card: { ...base, state: "failed", reason: "Chưa viết được mô tả app. Bấm để xem lý do.", actor: null } } : null;
}
