// The left half: the topics as old boards with carved ink, and the tasks on the paper on them.
import { $, el, icon, use, drop, own, act, sentence } from "./core.js";
const grain = new Image(); grain.src = "/page/art/wood.webp"; export const ready = Promise.all([grain.decode(), document.fonts.load("800 30px Hanken")]);
const hash = s => [...s].reduce((a, c) => Math.imul(a ^ c.charCodeAt(0), 16777619) >>> 0, 2166136261);

/** Cuts letters into the board and fills them with ink. The same way as in sketch/materials.js, on the baked wood. */
export function carve(canvas, w, h, seed, lines, depth) {
  const s = Math.min(2, Math.max(1, devicePixelRatio)), W = canvas.width = Math.round(w * s), H = canvas.height = Math.round(h * s), ctx = canvas.getContext("2d", { willReadFrequently: true }), luck = i => ((Math.imul(seed + i * 7919, 2654435761) >>> 0) % 1000) / 1000;
  ctx.scale(s, s); ctx.beginPath(); // an edge that is a little worn
  const jag = i => 0.2 + 1.1 * luck(i), r = 7; let n = 0; ctx.moveTo(r, jag(0));
  for (let x = r; x < w - r; x += 7) ctx.lineTo(x, jag(n++)); ctx.quadraticCurveTo(w, 0, w - jag(n), r); for (let y = r; y < h - r; y += 9) ctx.lineTo(w - jag(n++), y); ctx.quadraticCurveTo(w, h, w - r, h - jag(n)); for (let x = w - r; x > r; x -= 7) ctx.lineTo(x, h - jag(n++)); ctx.quadraticCurveTo(0, h, jag(n), h - r); for (let y = h - r; y > r; y -= 9) ctx.lineTo(jag(n++), y); ctx.closePath(); ctx.clip();
  const big = Math.max(1, w / 690), ox = -luck(3) * 10 * big; for (let y = -luck(5) * 380; y < h; y += 840) { ctx.save(); if ((y / 840 | 0) % 2) { ctx.translate(0, 2 * y + 840); ctx.scale(1, -1); } ctx.drawImage(grain, ox, y, 700 * big, 841); ctx.restore(); }
  for (const [blur, a] of [[16, 0.34], [5, 0.3]]) { ctx.save(); ctx.shadowColor = `rgba(62,38,12,${a})`; ctx.shadowBlur = blur * s; ctx.lineWidth = 3; ctx.strokeStyle = `rgba(62,38,12,${a})`; ctx.strokeRect(-1, -1, w + 2, h + 2); ctx.restore(); }
  ctx.strokeStyle = "rgba(255,246,226,.5)"; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.moveTo(6, 1.8); ctx.lineTo(w - 6, 1.8); ctx.stroke();
  const D = Math.min(H, Math.round(depth * s)), layer = blur => { const c = Object.assign(document.createElement("canvas"), { width: W, height: D }), k = c.getContext("2d", { willReadFrequently: true }); if (blur) k.filter = `blur(${blur * s}px)`; k.scale(s, s); for (const t of lines) { k.font = t.font; k.textAlign = t.end ? "right" : "left"; k.fillText(t.text, t.x, t.y); } return k.getImageData(0, 0, W, D).data; };
  const sharp = layer(0), soft = layer(0.55), image = ctx.getImageData(0, 0, W, D), d = image.data;
  for (let y = 1; y < D - 1; y++) for (let x = 1; x < W - 1; x++) {
    const i = (y * W + x) * 4, gx = soft[i + 7] - soft[i - 1], gy = soft[i + W * 4 + 3] - soft[i - W * 4 + 3], a = sharp[i + 3] / 255; if (!gx && !gy && !a) continue;
    const lit = -(0.62 * gx + 0.78 * gy) / 255 * s * 0.9, ink = Math.min(1, Math.max(0, a * (1.05 - 1.05 * Math.max(0, lit)))), shade = 1 + 0.8 * lit;
    for (let c = 0; c < 3; c++) { const wood = d[i + c] * shade + (a < 0.5 && lit > 0 ? 34 * lit : 0), black = [17, 13, 10][c] + 46 * Math.max(0, lit) + (d[i + c] - 150) * 0.05; d[i + c] = wood + (black - wood) * ink; }
  }
  ctx.putImageData(image, 0, 0);
}
const pen = document.createElement("canvas").getContext("2d");
const cutTo = (text, font, room) => { pen.font = font; if (pen.measureText(text).width <= room) return text; while (text && pen.measureText(text + "…").width > room) text = text.slice(0, -1); return text.trimEnd() + "…"; };
const wrap = (text, font, room, most) => { pen.font = font; const out = [""]; for (const w of text.split(/\s+/)) { const t = (out.at(-1) + " " + w).trim(); if (pen.measureText(t).width > room && out.at(-1)) out.push(w); else out[out.length - 1] = t; } if (out.length > most) { out.length = most; out[most - 1] = cutTo(out[most - 1] + " …", font, room); } return out; };

export const fresh = t => t.tasks.every(k => k.state === "open" && !k.seats.length && !k.usedMinutes && !k.milestones.some(m => m.state === "done"));
export const over = t => t.state === "done" || (t.tasks.length > 0 && t.tasks.every(k => k.state === "done"));
const kindOf = t => over(t) ? "done" : fresh(t) ? "new" : "now", TABS = [["now", "In progress"], ["new", "New"], ["done", "Finished"]];
let tab = own.get("tab", "now"); const shut = new Set(own.get("shut", [])), opened = new Set(own.get("opened", []));
const keep = () => { own.set("shut", [...shut]); own.set("opened", [...opened]); own.set("tab", tab); };

const fold = (on, name, flip) => el("button.fold", { type: "button", "aria-expanded": String(on), tip: on ? `Close ${name}` : `Open ${name}`, onclick: e => { e.stopPropagation(); flip(); } }, icon("shut"));
const acts = (...all) => el("span.acts", {}, all.filter(Boolean));
function stone(task, m, go, at, again) {
  const mark = m.state === "done" ? "M4.5 12.5l5 5L20 7" : "M12 4a8 8 0 1 1 0 16a8 8 0 1 1 0-16", now = m.state === "open" && task.seats.length && !task.milestones.slice(0, task.milestones.indexOf(m)).some(o => o.state === "open"), sign = icon("x"), id = `${task.task}/${m.n}`, on = opened.has(id), flip = () => { on ? opened.delete(id) : opened.add(id); keep(); again(); };
  sign.setAttribute("class", "i mark"); sign.innerHTML = `<path d="${mark}" stroke-width="${m.state === "done" ? 3.2 : 2.6}"/>${now ? '<circle cx="12" cy="12" r="3.6" fill="#000" stroke="none"/>' : ""}`;
  return el("li", {}, el("div.row" + (at === id ? ".on" : ""), {}, sign, el("button.go" + (m.state === "dropped" ? ".gone" : ""), { type: "button", onclick: () => go("about", id), tip: [m.state === "done" ? `Done by ${m.by}: ${m.sentence || ""}` : now ? "Being worked on" : m.state === "wait" ? "Waits for an answer" : "Not begun", m.children.length ? `${m.children.length} smaller ones inside` : ""].filter(Boolean).join("\n") }, m.text), acts(drop("talk", "", { small: 1, tip: "Talk about this milestone", onclick: () => go("about", id) }), drop("chart", "", { small: 1, tip: "Numbers of this task", onclick: () => go("stats", task.task) })), m.children.length ? fold(on, m.text, flip) : null), on && m.children.length ? el("ul.stones", {}, m.children.map(c => stone(task, c, go, at, again))) : null);
}
function sheet(state, topic, go, at, again) {
  const people = Object.fromEntries(state.seats.map(s => [s.seat, s.state]));
  return el("div.sheet", {}, topic.tasks.map(t => {
    const on = opened.has(t.task), kind = t.state === "done" ? "off" : t.seats.length ? people[t.seats[0]] || "off" : "free", word = t.state === "done" ? "done" : t.state === "hold" ? "on hold" : t.seats.length ? t.seats.join(", ") + (kind === "working" ? t.seats.length > 1 ? " work" : " works" : kind === "quiet" ? " is quiet" : kind === "lost" ? " is lost" : ` is ${kind}`) : t.waitsFor ? "waits" : "free";
    return el("div.task", {}, el("div.row" + (at === t.task ? ".on" : ""), {}, fold(on, t.title, () => { on ? opened.delete(t.task) : opened.add(t.task); keep(); again(); }), el("button.go", { type: "button", tip: t.goal, onclick: () => go("about", t.task) }, t.title),
      el("span.who", { tip: t.waitsFor ? `Waits for ${t.waitsFor}` : `${t.usedMinutes} of ${t.minutes} minutes used` }, t.state === "done" ? use("seal", "i") : el("i.dot." + kind), word),
      acts(drop("talk", "", { small: 1, tip: "Talk about this task", onclick: () => go("about", t.task) }), drop("chart", "", { small: 1, tip: "Numbers of this task", onclick: () => go("stats", t.task) }), t.state !== "done" && drop(t.state === "hold" ? "go" : "hold", "", { small: 1, tip: t.state === "hold" ? "Let it go on" : "Put it on hold", onclick: () => t.state === "hold" ? act("go", { task: t.task }, "It goes on.") : sentence(`Put "${t.title}" on hold`, "Why? The agent reads this", "Hold", reason => act("hold", { task: t.task, reason }, "It is on hold.")) }), t.state !== "done" && drop("edit", "", { small: 1, tip: "Change this task", onclick: () => go("task", t.task) }))),
      on ? el("ul.stones", {}, t.milestones.length ? t.milestones.map(m => stone(t, m, go, at, again)) : el("li.soft", {}, "No milestones yet")) : null);
  }));
}
export function drawBoards(state, go, at) {
  const again = () => drawBoards(state, go, at), list = $("#boards"), stay = list.scrollTop, groups = Object.groupBy(state.topics, kindOf), unit = parseFloat(getComputedStyle(document.documentElement).fontSize) / 16;
  $("#tabs").replaceChildren(...TABS.map(([k, name]) => el("button" + (k === tab ? ".drop" : ""), { role: "tab", type: "button", "aria-selected": String(k === tab), onclick: () => { tab = k; keep(); again(); list.scrollTop = 0; } }, el("span", {}, name), el("small", {}, String((groups[k] || []).length)))), el("span.grow"), drop("plus", "", { tip: "New topic or task", onclick: () => go("new") }));
  const boards = (groups[tab] || []).map(t => {
    const seed = hash(t.topic), closed = shut.has(t.topic), done = t.tasks.filter(k => k.state === "done").length, sum = t.tasks.length ? `${done} of ${t.tasks.length} done` : "no tasks yet", flip = () => { closed ? shut.delete(t.topic) : shut.add(t.topic); keep(); again(); };
    const canvas = el("canvas", { "aria-hidden": "true" }), head = el("button.head", { type: "button", tip: "Open the talk and the numbers of this topic", onclick: () => go("about", t.topic) }, el("span.hid", {}, `${t.title}. ${t.about || ""} ${sum}`)), board = el("section.board", { "aria-label": t.title }, canvas, head, t.tasks.length ? fold(!closed, t.title, flip) : null, closed || !t.tasks.length ? null : sheet(state, t, go, at, again), tab === "done" ? use("seal", "seal") : null);
    board.paint = () => {
      const w = board.clientWidth; if (!w) return; const f = (weight, px) => `${weight} ${px * unit}px Hanken`, x = 26 * unit, right = w - (t.tasks.length ? 58 : 26) * unit; pen.font = f(800, 30); const wide = pen.measureText(t.title).width; pen.font = f(700, 15.5); const low = wide + pen.measureText(sum).width + 24 > right - x, sumWide = low ? -24 : pen.measureText(sum).width, about = t.about ? wrap(t.about, f(560, 15.5), w - 2 * x, 2) : [];
      const high = (62 + (about.length + (low ? 1 : 0)) * 21 + (about.length || low ? 8 : 0)) * unit; head.style.height = high + "px"; const turn = board.querySelector(":scope > .fold"); if (turn) turn.style.cssText = `right:${18 * unit}px;top:${22 * unit}px`; const wax = board.querySelector(".seal"); if (wax) wax.style.cssText = `right:${right * 0 + 64 * unit}px;bottom:${4 * unit}px`;
      carve(canvas, w, board.clientHeight, seed, [{ text: cutTo(t.title, f(800, 30), right - x - sumWide - 24), font: f(800, 30), x, y: 45 * unit }, low ? { text: sum, font: f(700, 15.5), x, y: (70 + about.length * 21) * unit } : { text: sum, font: f(700, 15.5), x: right, y: 43 * unit, end: 1 }, ...about.map((line, i) => ({ text: line, font: f(560, 15.5), x, y: (70 + i * 21) * unit }))], high + 4);
      board.querySelectorAll(".nail, .crack").forEach(n => n.remove());
      [[13, 13], [w - 13, 13]].forEach(([p, q], i) => board.append(el("img.crack", { src: `/page/art/crack${(seed + i * 2) % 6}.webp`, alt: "", style: `left:${p}px;top:${q}px;transform:rotate(${(seed >> i) % 4 * 90}deg)` }), Object.assign(use("nail", "nail"), { style: `left:${p}px;top:${q}px;transform:rotate(${(seed >> i) % 50}deg)` })));
    };
    return board;
  });
  list.replaceChildren(...(boards.length ? boards : [el("p.none", { style: "margin-top:4rem" }, { now: "Nothing is being worked on. Look into New, or write a task with the plus.", new: "No topic waits. Write one with the plus.", done: "No topic is finished yet." }[tab])]));
  boards.forEach(b => b.paint()); list.scrollTop = stay;
}
export const paintAgain = () => document.querySelectorAll(".board").forEach(b => b.paint?.());
/** Shows the tab and the board in which this task lies. */
export function reveal(state, id) { const t = state.topics.find(p => p.topic === id || p.tasks.some(k => id.startsWith(k.task))); if (t) { tab = kindOf(t); if (id.includes("/")) opened.add(id.split("/")[0]); keep(); } }
