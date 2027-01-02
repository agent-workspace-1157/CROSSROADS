// The page itself: it fetches the state, listens to the changes, and shows the right picture at the right place.
import { $, el, icon, drop, ask, act, tell, own, ago, key, asked, here, guild } from "./core.js";
import { drawBoards, paintAgain, reveal, ready } from "./boards.js";
import { talk } from "./talk.js";
import { stats } from "./stats.js";
import { drops } from "./drops.js";
import * as pages from "./pages.js";
const RIGHT = { place: talk, about: talk, stats, drop: drops }, WIDE = { hall: pages.hall, deliveries: pages.deliveries, new: pages.make, task: pages.change, draft: pages.change, settings: pages.settings, search: pages.search };
const small = matchMedia("(max-width: 820px)"); let state, route = null, right = own.get("right", { view: "place", id: "general" }), refresh = null, turn = 0;
document.documentElement.style.setProperty("--scale", own.get("scale", 1));

/** Goes to a picture. Without a name, it goes home. */
function go(view, id, back = false) {
  const next = view ? { view, id } : null; if (!back) history.pushState(next, "");
  document.body.classList.remove("drawer"); route = next; if (next && RIGHT[view]) { right = next; own.set("right", right); } show();
}
async function show() {
  if (route?.id && /^[A-Z]-/.test(route.id) && !JSON.stringify(state).includes(route.id.split("/")[0])) { state = await ask("/api/state").catch(() => state); reveal(state, route.id); } // It was made a moment ago.
  const mine = ++turn, wide = route && WIDE[route.view], now = wide ? route : right, box = wide ? $("#page") : $("#right");
  $("#front").hidden = !!wide; $("#page").hidden = !wide; document.body.dataset.at = wide ? "page" : route ? "talk" : "home"; refresh = null;
  if (!wide) { drawBoards(state, go, right.view === "about" ? right.id : ""); } else box.scrollTop = 0; frame();
  try { const again = await (wide || RIGHT[now.view])(box, state, now, go); if (mine === turn) refresh = again; } catch (wrong) { if (mine === turn) box.replaceChildren(el("p.none", {}, wrong.message, el("br"), wrong.do || "")); }
}
let past = false; // Is the entry "Finished" open?
const on = (view, id) => { const r = route && WIDE[route.view] ? route : small.matches ? route : right; return r?.view === view && (id === undefined || r.id === id); };
function frame() {
  const M = state.master; guild.tags = [{ tag: "everyone", note: `All agents, and ${M.name}` }, { tag: "agents", note: `All agents, without ${M.name}` }, { tag: M.name.replace(/[^\w-]/g, "") || "master", note: "The game master", state: M.away ? "off" : M.state }, ...state.seats.map(s => ({ tag: s.seat, note: state.topics.flatMap(t => t.tasks).find(k => k.task === s.task)?.title || { off: "Not here", free: "Free" }[s.state] || "", state: s.state }))];
  const o = state.online, waits = state.deliveries.filter(d => d.state === "waits").length, item = (sign, name, view, id, more = {}) => drop(typeof sign === "string" && sign.length > 1 ? sign : null, null, { tip: more.tip || name, "aria-label": name, "aria-current": on(view, id) ? "true" : undefined, count: more.count, onclick: () => go(view, id) });
  $("#line").textContent = !o.reached ? `GitHub is not reached since ${ago(o.last)}. ${o.waiting ? `${o.waiting} wait here and go out later.` : ""}` : "";
  const ways = [["find", "Search", "search"], ["hall", "Guild hall", "hall"], ["box", "Deliveries", "deliveries", waits], ["gear", "Settings", "settings"]];
  $("#ways").replaceChildren(...ways.map(([s, n, v, c]) => drop(s, n, { count: c, "aria-current": on(v) ? "true" : undefined, tip: n, onclick: () => go(v) })), el("button.drop.round", { id: "menu", type: "button", "aria-label": "Open the sidebar", onclick: () => document.body.classList.toggle("drawer") }, icon("menu"), state.places.some(p => p.unread) ? el("i.dot.quiet.at") : null));
  const SIGN = { notices: "bell", news: "news", general: "talk", questions: "ask" }, asks = state.questions.filter(q => q.state === "open").length, name = text => el("span.name", {}, text), put = (b, text, letter) => { if (letter) b.prepend(el("span", {}, letter)); b.append(name(text)); return b; }, meetings = state.places.filter(p => p.kind === "meeting" && (p.unread || new Date(p.until) > new Date() || on("place", p.place))), kinds = state.places.filter(p => p.kind !== "group" && p.kind !== "meeting"), groups = state.places.filter(p => p.kind === "group"), tasks = Object.fromEntries(state.topics.flatMap(t => t.tasks.map(k => [k.place || k.task, k])));
  const live = groups.filter(p => !p.finished).slice(0, 14), ended = groups.filter(p => p.finished).sort((a, b) => b.lastClock - a.lastClock);
  const chat = p => { const k = tasks[p.place], title = k?.title || p.title; return put(item("", title, "place", p.place, { count: p.unread, tip: `${title}${k?.seats.length ? `\n${k.seats.join(", ")}` : ""}` }), title, title.replace(/^(The|An?) /, "").slice(0, 2).replace(/^./, c => c.toUpperCase())); };
  const old = put(drop("done", null, { id: "past", tip: "Finished\nThe chats of finished tasks", "aria-label": "Finished", "aria-expanded": String(past), count: past ? 0 : ended.reduce((n, p) => n + p.unread, 0), onclick: e => { e.stopPropagation(); past = !past; frame(); $("#past").focus(); } }), "Finished");
  $("#bar").replaceChildren(put(item("menu", "Topics", "home"), "Topics"), ...ways.map(([s, n, v, c]) => put(item(s, n, v, undefined, { count: c }), n)), el("hr.phone"), ...kinds.map(p => put(item(SIGN[p.kind], p.title, "place", p.place, { count: p.kind === "questions" ? asks : p.unread }), p.title)), put(item("chart", "Statistics", "stats"), "Statistics"), put(item("drop", "The drop", "drop", undefined, { tip: "The drop\nOnly you and the master see it", count: (state.drops?.unread || 0) + (state.drops?.ready || 0) }), "The drop"), live.length || meetings.length ? el("hr") : "", ...meetings.map(p => put(item("hall", p.title, "place", p.place, { count: p.unread, tip: `Meeting: ${p.title}\n${p.with.join(", ")}` }), p.title)), ...live.map(chat), ...(ended.length ? [el("hr"), old, ...(past ? ended.map(chat) : [])] : []));
  [...$("#bar").children].slice(0, 5).forEach(b => b.classList.add("phone")); $("#bar").firstElementChild.onclick = e => { e.stopPropagation(); go(); };
  document.title = (asks + waits ? `(${asks + waits}) ` : "") + "CROSSROADS";
}
let busy = false, again = false;
/** Fetches the state once more. Many changes at the same time become one picture. */
async function update() {
  if (busy) { again = true; return; } busy = true;
  try { state = await ask("/api/state"); if (!(route && WIDE[route.view])) drawBoards(state, go, right.view === "about" ? right.id : ""); if (!$("#bar").matches(":focus-within")) frame(); await refresh?.(state); } catch (wrong) { $("#line").textContent = wrong.message; }
  busy = false; if (again) { again = false; update(); }
}
function listen() {
  const flow = new EventSource(`/api/stream?key=${key()}`); let lost = false, wait;
  flow.addEventListener("change", () => { clearTimeout(wait); wait = setTimeout(update, 150); });
  flow.addEventListener("ring", e => { const r = JSON.parse(e.data); if (r.sound) { const a = new Audio(`/page/sounds/${r.kind}.wav`); a.volume = Math.min(1, (r.loud ?? 70) / 100); a.play().catch(() => 0); } if (!on("place", r.place)) tell(r.title, r.text); });
  flow.onerror = () => { lost = true; $("#line").textContent = "The program does not answer. The page tries again by itself."; }; flow.onopen = () => { if (lost) { lost = false; update(); } };
  const seen = () => ask("/api/seen", { seen: !document.hidden }).catch(() => 0); seen(); setInterval(() => document.hidden || seen(), 20000); document.addEventListener("visibilitychange", () => { seen(); document.hidden || update(); });
}
function jump(id) { if (/^Q/.test(id)) go("place", "questions"); else if (/^D/.test(id)) go("deliveries", id); else if (/^[TP]-/.test(id)) { reveal(state, id); go("about", id); } else if (/^W/.test(id)) go("drop", id); else if (state.places.some(p => p.place === id)) go("place", id); else go("place", "notices"); }
async function start() {
  if (!here && !key()) { $("#front").hidden = true; $("#page").hidden = false; document.body.dataset.at = "page"; return pages.pair($("#page"), start); }
  try { [state] = await Promise.all([ask("/api/state"), ready]); } catch (wrong) {
    if (wrong.code === 403 && !here) { delete localStorage.phoneKey; return start(); }
    $("#front").hidden = true; $("#page").hidden = false; $("#page").replaceChildren(el("h1", {}, wrong.code === 403 ? "This address is old" : "The page cannot start"), el("p.lead", {}, wrong.code === 403 ? "Each start of the program has an address of its own. Start it again with start.ps1 or start.sh, and it opens the right one." : `${wrong.message} ${wrong.do || ""}`)); return;
  }
  history.replaceState(null, ""); if (asked) jump(asked); else show(); listen();
}
$("#name").addEventListener("click", () => go()); addEventListener("popstate", e => state && go(e.state?.view, e.state?.id, true));
document.addEventListener("click", e => { const a = e.target.closest("[data-open]"); if (a) { e.preventDefault(); jump(a.dataset.open); } else if (document.body.classList.contains("drawer") && !e.target.closest("#bar, #menu")) document.body.classList.remove("drawer"); });
document.addEventListener("keydown", e => { if (e.key === "Escape" && document.body.classList.contains("drawer")) document.body.classList.remove("drawer"); else if (e.key === "Escape" && route && WIDE[route.view] && !document.querySelector("dialog")) go(); if ((e.ctrlKey || e.metaKey) && e.key === "k" && state) { e.preventDefault(); go("search"); } });
let from = null; addEventListener("touchstart", e => { const t = e.touches[0]; from = small.matches && e.touches.length === 1 && !e.target.closest("pre, table, input[type=range], textarea") ? [t.clientX, t.clientY] : null; }, { passive: true });
addEventListener("touchend", e => { if (!from) return; const t = e.changedTouches[0], x = t.clientX - from[0], y = Math.abs(t.clientY - from[1]); if (y < 50 && x < -70) document.body.classList.add("drawer"); if (y < 50 && x > 70) document.body.classList.remove("drawer"); }, { passive: true }); // a swipe opens and closes the sidebar
let size; addEventListener("resize", () => { clearTimeout(size); size = setTimeout(paintAgain, 120); }); small.addEventListener("change", () => state && show());
start();
