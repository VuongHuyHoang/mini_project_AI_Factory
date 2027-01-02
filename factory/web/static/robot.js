// Bảy robot và trạm kiểm tra, vẽ bằng SVG. Cử động nằm trong robot.css, ở đây chỉ đổi trạng thái.
const NS = "http://www.w3.org/2000/svg";

function s(tag, attrs, ...children) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs ?? {})) e.setAttribute(k, v);
  e.append(...children);
  return e;
}
const stroke = (d, color, width, more) => s("path", { d, stroke: color, "stroke-width": width, fill: "none", "stroke-linecap": "round", "stroke-linejoin": "round", ...more });
const box = (x, y, width, height, rx, fill, more) => s("rect", { x, y, width, height, rx, fill, ...more });

const INK = "#2c2c2c";
const TOOLS = {
  ask: () => [
    s("circle", { cx: 86, cy: 62, r: 11, fill: "#fff", stroke: INK, "stroke-width": 2 }),
    stroke("M82.5 59a3.500 3.500 0 1 1 5 3.200q-1.500 1-1.500 2.600M86 68.500v.3", INK, 2.4),
  ],
  spec: () => [s("g", { transform: "rotate(18 84 66)" },
    box(80, 50, 8, 26, 2, "#FAC775"), s("path", { d: "M80 76h8l-4 8z", fill: INK }), box(80, 48, 8, 5, 2, "#ED93B1"))],
  arch: () => [
    s("path", { d: "M74 84V54l26 30z", fill: "#FAC775", stroke: "#854F0B", "stroke-width": 2, "stroke-linejoin": "round" }),
    s("path", { d: "M80 78v-9l8 9z", fill: "#fff" }),
  ],
  test: () => [
    s("path", { d: "M80 52h10M82 52v11l-7 15a4 4 0 0 0 4 5h12a4 4 0 0 0 4-5l-7-15V52", fill: "#E6F1FB", stroke: INK, "stroke-width": 2, "stroke-linejoin": "round" }),
    s("path", { d: "M79 73h12l3 6a2 2 0 0 1-2 2H78a2 2 0 0 1-2-2z", fill: "#5DCAA5" }),
    s("circle", { class: "b1", cx: 83, cy: 70, r: 1.8, fill: "#5DCAA5" }), s("circle", { class: "b2", cx: 88, cy: 68, r: 1.4, fill: "#5DCAA5" }),
  ],
  code: () => [s("g", { transform: "rotate(-38 84 66)" }, box(81, 58, 6, 26, 3, "#9a9a9a"), s("path", { d: "M76 50a8 8 0 1 0 16 0l-4 4h-8z", fill: "#9a9a9a" }))],
  rev: () => [stroke("M90 74l7 9", "#854F0B", 5), s("circle", { cx: 84, cy: 65, r: 11, fill: "#E6F1FB", stroke: INK, "stroke-width": 3 }), stroke("M79 62q2-4 6-4", "#fff", 2.5)],
  ui: () => [s("g", { transform: "rotate(22 84 66)" },
    box(82, 62, 5, 22, 2.5, "#854F0B"), box(80, 56, 9, 8, 0, "#9a9a9a"), s("path", { d: "M79 56c0-7 4-6 5-13 4 6 6 7 6 13z", fill: "#7F77DD" }))],
};

export const CREW = [
  ["ask", "Hỏi lại", "#AFA9EC", "#534AB7"],
  ["spec", "Viết mô tả", "#5DCAA5", "#0F6E56"],
  ["arch", "Kiến trúc", "#85B7EB", "#185FA5"],
  ["test", "Viết test", "#ED93B1", "#993556"],
  ["code", "Viết code", "#F0997B", "#993C1D"],
  ["rev", "Xem code", "#97C459", "#3B6D11"],
  ["ui", "Xem giao diện", "#FAC775", "#854F0B"],
  ["check", "Trạm kiểm tra", "#B9BDC9", "#565B6B"],
];

function robot(who, light, dark) {
  const laptop = s("g", { class: "lp" },
    s("path", { d: "M24 78h48l4 20H20z", fill: "#D1D1D1" }), box(20, 96, 56, 6, 3, "#878787"),
    stroke("M43 84l-5 4 5 4M53 84l5 4-5 4", "#444", 2.5));
  return s("svg", { class: `rb r-${who}`, viewBox: "0 0 104 112", "aria-hidden": "true" },
    s("ellipse", { class: "sd", cx: 48, cy: 106, rx: 24, ry: 4, fill: "#878787", opacity: .35 }),
    stroke("M8 26l-7-6M88 26l7-6M4 46h-7M92 46h7M48 2v-8", "#EF9F27", 4, { class: "sp" }),
    s("g", { class: "all" },
      box(31, 92, 14, 11, 5, dark, { class: "fl" }), box(51, 92, 14, 11, 5, dark, { class: "fr" }),
      s("g", { class: "bd" }, box(27, 66, 42, 30, 13, light), box(37, 74, 22, 13, 6, "#fff", { opacity: .85 }),
        s("circle", { cx: 43, cy: 80.5, r: 2.5, fill: dark }), s("circle", { cx: 53, cy: 80.5, r: 2.5, fill: "#1D9E75" })),
      s("g", { class: "hd" },
        s("g", { class: "at" }, stroke("M48 20V9", dark, 4), s("circle", { class: "tip", cx: 48, cy: 7, r: 5.5, fill: "#EF9F27" })),
        box(6, 33, 9, 18, 4.5, dark), box(81, 33, 9, 18, 4.5, dark), box(12, 18, 72, 50, 20, light),
        stroke("M26 23.500h30", "#fff", 4, { opacity: .45 }), box(20, 29, 56, 31, 14, "#23262F"),
        s("g", { class: "ey", fill: "#fff" }, box(34, 37, 7, 14, 3.5, "#fff"), box(55, 37, 7, 14, 3.5, "#fff")),
        stroke("M32 47q5.500-9 11 0M53 47q5.500-9 11 0", "#fff", 4, { class: "hy" }),
        stroke("M33 40l8 4-8 4M63 40l-8 4 8 4", "#fff", 3.5, { class: "xy" })),
      box(19, 69, 10, 21, 5, dark, { class: "al" }),
      s("g", { class: "tl" }, ...TOOLS[who]()),
      box(67, 69, 10, 21, 5, dark, { class: "ar" }),
      who === "code" ? laptop : ""),
    s("g", { class: "zz", fill: "#7F77DD", "font-size": 17, "font-weight": 600 }, text("z", 80, 20), text("z", 91, 8, 13)),
    s("g", { class: "qm", fill: "#BE123C", "font-size": 24, "font-weight": 800 }, text("?", 88, 18)));
}

function text(value, x, y, size) {
  const e = s("text", { x, y, ...(size && { "font-size": size }) });
  e.textContent = value;
  return e;
}

/** Trạm kiểm tra là một cái máy, không có mặt, vì phần này là code của factory chứ không phải AI. */
function station(who, light, dark) {
  const teeth = Array.from({ length: 8 }, (_, i) => box(-3, -15, 6, 7, 1.5, dark, { transform: `rotate(${i * 45})` }));
  return s("svg", { class: `rb r-${who}`, viewBox: "0 0 104 112", "aria-hidden": "true" },
    s("ellipse", { class: "sd", cx: 50, cy: 106, rx: 34, ry: 4, fill: "#878787", opacity: .35 }),
    s("g", { class: "all" },
      box(22, 96, 10, 9, 3, dark), box(68, 96, 10, 9, 3, dark),
      box(12, 34, 76, 64, 12, light), box(20, 42, 60, 30, 7, "#23262F"),
      s("g", { class: "scan" }, box(26, 48, 30, 4, 2, "#5DCAA5"), box(26, 55, 44, 4, 2, "#85B7EB"), box(26, 62, 22, 4, 2, "#FAC775")),
      stroke("M36 57l9 9 18-18", "#5DCAA5", 6, { class: "tick" }), stroke("M40 48l18 18M58 48l-18 18", "#FB7185", 6, { class: "cross" }),
      box(20, 80, 34, 8, 4, dark), box(20, 80, 12, 8, 4, "#FAC775", { class: "belt" }),
      s("g", { transform: "translate(72 86)" }, s("g", { class: "gear" }, ...teeth, s("circle", { r: 10, fill: dark }), s("circle", { r: 4, fill: light }))),
      stroke("M50 34V22", dark, 4), s("circle", { class: "tip", cx: 50, cy: 18, r: 6, fill: "#EF9F27" })));
}

/** Một nhân vật: el là thẻ bọc để di chuyển, mood đổi cử động. */
export function figure(who) {
  const [, , light, dark] = CREW.find(([id]) => id === who);
  const svg = who === "check" ? station(who, light, dark) : robot(who, light, dark);
  const el = document.createElement("span");
  el.className = "bot";
  el.append(svg);
  let now = "";
  return {
    who,
    el,
    get mood() { return now; },
    set mood(next) {
      if (next === now) return;
      if (now) svg.classList.remove(now);
      if (next) svg.classList.add(next);
      now = next;
    },
    face(left) { svg.classList.toggle("left", left); },
  };
}
