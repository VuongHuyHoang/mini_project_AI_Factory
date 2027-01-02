// Chuyển động trên bảng: robot chạy từ cột trái tới thẻ, làm việc, rồi về chỗ. Vị trí đúng luôn lấy từ dữ liệu,
// nên có việc mới giữa chừng thì chuyển động cũ dừng ngay và không gì bị lệch.
import { CREW, figure } from "./robot.js";

const calm = matchMedia("(prefers-reduced-motion: reduce)");
export const lively = () => !calm.matches && !document.hidden;
const EASE = "cubic-bezier(.45, 0, .2, 1)";
const NAP = 5 * 60_000;

/** homes: chỗ đứng của từng robot ở cột trái. slotOf(mã app): chỗ đứng trên thẻ, null nếu thẻ không hiện. */
export function createStage(overlay, homes, slotOf) {
  const cast = new Map(CREW.map(([who]) => [who, { fig: figure(who), anim: null, turn: 0, out: false, rested: Date.now() }]));
  for (const [who, a] of cast) homes[who].append(a.fig.el);
  let active = null, rate = 1;

  const pause = (ms) => new Promise((done) => { setTimeout(done, lively() ? ms / rate : 0); });

  function stop(a) {
    const old = a.anim;
    a.anim = null;
    old?.cancel();
  }

  function put(a, place) {
    stop(a);
    a.fig.el.style.width = "";
    a.fig.face(false);
    place.append(a.fig.el);
  }

  /** Trả về false nếu giữa đường có việc khác. */
  async function travel(a, place) {
    const { el } = a.fig, from = el.getBoundingClientRect();
    stop(a);
    const to = place.getBoundingClientRect();
    if (!lively() || !from.width || !to.width) { put(a, place); return true; }
    if (a.fig.who === "check") { // trạm là máy, không đi được
      put(a, place);
      a.anim = el.animate([{ opacity: 0, transform: "scale(.6)" }, { opacity: 1, transform: "none" }], { duration: 220 / rate, easing: "ease-out" });
      return true;
    }
    overlay.append(el);
    el.style.width = `${to.width}px`;
    a.fig.mood = "walk";
    a.fig.face(to.left < from.left);
    const anim = el.animate([
      { transform: `translate(${from.left}px, ${from.top}px) scale(${from.width / to.width})` },
      { transform: `translate(${to.left}px, ${to.top}px)` },
    ], { duration: 900 / rate, easing: EASE });
    a.anim = anim;
    try { await anim.finished; } catch { return false; }
    if (a.anim !== anim) return false;
    put(a, place);
    return true;
  }

  function rest(a) {
    a.fig.mood = "";
    a.rested = Date.now();
  }

  async function goHome(a) {
    const turn = ++a.turn;
    a.out = false;
    if (await travel(a, homes[a.fig.who]) && a.turn === turn) rest(a);
  }

  /** Xong phần mình: mừng hoặc gãi đầu một chút rồi về. */
  async function leave(a, result, last) {
    const turn = ++a.turn, machine = a.fig.who === "check";
    const mood = result === "good" && (last || machine) ? "joy" : result === "bad" ? "hmm" : "";
    if (mood && lively()) {
      a.fig.mood = mood;
      await pause(last ? 1600 : 650);
      if (a.turn !== turn) return;
    }
    goHome(a);
  }

  async function arrive(a, card, result) {
    const turn = ++a.turn, slot = slotOf(card);
    a.out = !!slot;
    if (!(await travel(a, slot ?? homes[a.fig.who])) || a.turn !== turn) return;
    if (result === "bad" && a.fig.who !== "check" && lively()) {
      a.fig.mood = "hmm";
      await pause(1200);
      if (a.turn !== turn) return;
    }
    a.fig.mood = "work";
  }

  setInterval(() => {
    for (const a of cast.values()) if (!a.out && a.fig.mood === "" && Date.now() - a.rested > NAP) a.fig.mood = "nap";
  }, 20_000);

  return {
    set rate(value) { rate = value; },
    /** next: {who, card} hoặc null. result: bước vừa xong đạt ("good"), chưa đạt ("bad") hay không rõ (""). jump: đặt thẳng vào chỗ. */
    update(next, result = "", jump = false) {
      const prev = active;
      active = next;
      if (jump) {
        for (const [who, a] of cast) {
          a.turn++;
          const slot = next?.who === who ? slotOf(next.card) : null;
          a.out = !!slot;
          put(a, slot ?? homes[who]);
          if (next?.who === who) a.fig.mood = "work";
          else if (a.fig.mood !== "nap") rest(a);
        }
        return;
      }
      for (const [who, a] of cast) if (a.out && who !== next?.who && who !== prev?.who) goHome(a);
      const moved = prev?.who !== next?.who || prev?.card !== next?.card;
      if (prev && prev.who !== next?.who) leave(cast.get(prev.who), result, !next);
      if (next && (moved || result === "bad")) arrive(cast.get(next.who), next.card, result);
    },
  };
}

/** Thẻ trượt từ chỗ cũ sang chỗ mới. far: sang cột khác, bay cao hơn một chút. */
export function glide(el, from, to, far, rate = 1) {
  const dx = from.left - to.left, dy = from.top - to.top;
  if (!lively() || !from.width || !to.width || (!dx && !dy)) return;
  const end = { transform: "none" }, start = { transform: `translate(${dx}px, ${dy}px)` };
  el.classList.toggle("flying", far);
  const anim = far
    ? el.animate([start, { transform: `translate(${dx / 2}px, ${dy / 2 - 14}px) rotate(1.6deg)`, offset: .5 }, end], { duration: 700 / rate, easing: EASE })
    : el.animate([start, end], { duration: 260 / rate, easing: "ease-out" });
  anim.finished.then(() => el.classList.remove("flying"), () => {});
}

export function appear(el) {
  if (lively()) el.animate([{ opacity: 0, transform: "translateY(6px)" }, { opacity: 1, transform: "none" }], { duration: 220, easing: "ease-out" });
}

/** Vài ngôi sao quanh thẻ khi người dùng duyệt app. */
export function stars(overlay, el) {
  const box = el.getBoundingClientRect();
  if (!lively() || !box.width) return;
  for (let i = 0; i < 12; i++) {
    const star = document.createElement("i"), turn = (i / 12) * Math.PI * 2;
    star.className = "star";
    overlay.append(star);
    const x = box.left + box.width / 2 + Math.cos(turn) * box.width * .46, y = box.top + box.height / 2 + Math.sin(turn) * box.height * .46;
    const far = 26 + (i % 3) * 14;
    star.animate([
      { opacity: 0, transform: `translate(${x}px, ${y}px) scale(.2)` },
      { opacity: 1, transform: `translate(${x + Math.cos(turn) * far * .6}px, ${y + Math.sin(turn) * far * .6}px) scale(1) rotate(40deg)`, offset: .45 },
      { opacity: 0, transform: `translate(${x + Math.cos(turn) * far}px, ${y + Math.sin(turn) * far}px) scale(.5) rotate(90deg)` },
    ], { duration: 800, delay: (i % 4) * 40, easing: "ease-out", fill: "backwards" }).finished.finally(() => star.remove());
  }
}
