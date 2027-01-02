// Xem lại một lần chạy trên bảng. Chỉ đọc nhật ký, không gọi model.
import { duration, h, icon } from "./dom.js";

/** show(thẻ, {jump, rate}): vẽ một khung hình lên bảng. */
export function createPlayer(bar, show, onExit) {
  let data = null, at = 0, playing = false, rate = 1, timer = null;
  const step = h("b"), real = h("span.small.soft.num"), fill = h("i"), label = h("p.player-label");
  const toggle = h("button", { onclick: () => (at >= data.frames.length - 1 && !playing ? restart() : play(!playing)) });
  const speed = h("button.quiet.num", { onclick: () => { rate = rate === 1 ? 2 : 1; paint(); }, title: "Đổi tốc độ" });
  bar.append(label,
    h("div.player-row", null, h("div.player-step", { role: "status" }, step, real), h("div.row", null, toggle, speed, h("button.quiet", { onclick: () => onExit() }, "Thoát"))),
    h("div.app-meter", { "aria-hidden": "true" }, fill));

  const paint = () => {
    const end = at >= data.frames.length - 1 && !playing;
    toggle.replaceChildren(icon(playing ? "pause" : end ? "replay" : "demo"), playing ? "Dừng" : end ? "Xem từ đầu" : "Chạy tiếp");
    speed.textContent = `Tốc độ ${rate}x`;
  };

  function frame(jump) {
    const f = data.frames[at];
    step.textContent = f.text;
    real.textContent = f.real ? `Thật ra mất ${duration(f.real)}` : "";
    fill.style.transform = `scaleX(${(at + 1) / data.frames.length})`;
    show({ ...f.card, replay: true }, { jump, rate });
    clearTimeout(timer);
    if (playing) timer = setTimeout(next, f.ms / rate);
    paint();
  }
  function next() {
    if (at >= data.frames.length - 1) { playing = false; return paint(); }
    at++;
    frame(false);
  }
  function play(on) {
    playing = on;
    clearTimeout(timer);
    if (on) timer = setTimeout(next, 400);
    paint();
  }
  function restart() { at = 0; playing = true; frame(true); }

  return {
    get id() { return data?.id ?? null; },
    start(found) {
      data = found;
      label.textContent = `Đang xem lại lần chạy ${found.when}${found.mock ? " (bản chạy thử)" : ""}, không phải đang chạy thật`;
      bar.hidden = false;
      restart();
    },
    stop() {
      clearTimeout(timer);
      data = null;
      playing = false;
      bar.hidden = true;
    },
  };
}
