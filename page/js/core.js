// What every part of the page uses: the key, the questions to the program, signs, tooltips, and small helpers.
export const $ = q => document.querySelector(q);
/** Makes an element: el("button.drop.round", {title: "..."}, child, "text"). `tip` is a tooltip, `on...` a listener. */
export function el(what, more = {}, ...inside) {
  const [name, ...classes] = what.split("."), node = document.createElement(name || "div");
  if (classes.length) node.className = classes.join(" ");
  for (const [k, v] of Object.entries(more)) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith("on")) node.addEventListener(k.slice(2), v); else if (k === "tip") { node.dataset.tip = v; if (!node.textContent && !more["aria-label"]) node.setAttribute("aria-label", v.split("\n")[0]); } else if (k === "html") node.innerHTML = v; else if (k in node && typeof v !== "string") node[k] = v; else node.setAttribute(k, v === true ? "" : v);
  }
  node.append(...inside.flat().filter(one => one !== null && one !== undefined && one !== false));
  return node;
}
const P = { bell: "M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15zM10 21h4", news: "M4 5h13v14H6a2 2 0 0 1-2-2zM17 9h3v8a2 2 0 0 1-2 2M7.5 9h6M7.5 12.5h6", talk: "M4 5h16v11H10l-4 4v-4H4z", ask: "M9 9a3 3 0 1 1 4.5 2.6c-1 .6-1.5 1.1-1.5 2.4M12 18v.01", chart: "M4 20h16M7 16v-4M12 16V6M17 16v-7", hall: "M3 20v-8l9-7 9 7v8M9 20v-6h6v6", box: "M4 8l8-4 8 4v8l-8 4-8-4zM4 8l8 4 8-4M12 12v8", gear: "M5 7h9M18 7h1M5 17h1M10 17h9M16 5v4M8 15v4", find: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM16.2 16.2L20 20", plus: "M12 5v14M5 12h14", send: "M12 19V6M6 11.5L12 5.5l6 6", shut: "M9 5l7 7-7 7", done: "M4.5 12.5l5 5L20 7", drop: "M5 4h10l4 4v12H5zM15 4v4h4M12 10v7M9 14l3 3 3-3", menu: "M5 9h14M5 15h14", back: "M15 5l-7 7 7 7", file: "M6 3h8l4 4v14H6zM14 3v4h4", x: "M6 6l12 12M18 6L6 18", hold: "M9 5v14M15 5v14", go: "M7 5l11 7-11 7z", edit: "M5 19h3l10-10-3-3L5 16zM13 8l3 3", phone: "M7 3h10v18H7zM11 18h2" };
export const icon = name => { const box = document.createElementNS("http://www.w3.org/2000/svg", "svg"); box.setAttribute("viewBox", "0 0 24 24"); box.setAttribute("class", "i"); box.setAttribute("aria-hidden", "true"); box.innerHTML = `<path d="${P[name]}"/>`; return box; };
export const use = (name, cls) => { const box = icon("x"); box.setAttribute("class", cls); box.innerHTML = `<use href="#${name}"/>`; return box; };
export const drop = (sign, words, more = {}) => el("button.drop" + (words ? "" : ".round") + (more.small ? ".small" : ""), { type: "button", ...more, small: undefined }, sign && icon(sign), words && el("span", {}, words), more.count ? el("span.new", {}, String(more.count)) : null);

// The key of this start comes in the address, and leaves it at once.
const first = new URLSearchParams(location.hash.slice(1));
if (first.get("key")) sessionStorage.startKey = first.get("key");
if (first.size) { history.replaceState(null, "", location.pathname); }
export const asked = first.get("at"), codeGiven = first.get("code");
export const key = () => sessionStorage.startKey || localStorage.phoneKey || "";
export const here = ["127.0.0.1", "localhost"].includes(location.hostname);

export async function ask(path, body) {
  let answer;
  try { answer = await fetch(path, { method: body === undefined ? "GET" : "POST", headers: { "X-Crossroads-Key": key() }, body: body === undefined ? undefined : body instanceof Blob ? body : JSON.stringify(body) }); } catch { throw Object.assign(new Error("The program does not answer."), { do: "Look if its window is still open, and start it again with start.ps1 or start.sh.", code: 0 }); }
  const data = await answer.json().catch(() => ({}));
  if (!answer.ok || data.ok === false) throw Object.assign(new Error(data.why || "This did not work."), { do: data.do, code: answer.status });
  return data;
}
/** One command. Says what went wrong, and gives null then. */
export async function act(command, more = {}, good) {
  try { const done = await ask("/api/do", { command, ...more }); if (good) tell(good === true ? done.text : good); return done; } catch (wrong) { tell(wrong.message.replace(/ "goal and why"/, " \"Goal and why\""), forPage(wrong.do), true); return null; }
}
/** The program also answers agents, who type commands. On the page, such a command helps nobody. */
const forPage = words => !words || /--|\bpost\b|^(free|seat|hall|tasks|look|read|say|topic|task|confirm|claim|hold|go|notice|answer|news|drops?|set|meeting|milestone|time|invite|write|cr) /.test(words + " ") ? { free: "Press \u201cFree it\u201d in the guild hall first." }[words?.split(" ")[0]] : words;
export function tell(words, more, bad = false) {
  const one = el("div.told.fresh" + (bad ? ".bad" : ""), { role: bad ? "alert" : undefined }, words || "Done.", more ? el("small", {}, more[0].toUpperCase() + more.slice(1)) : null);
  $("#says").append(one); setTimeout(() => one.remove(), bad ? 9000 : 3600);
}
export const own = { get: (k, d) => { try { return JSON.parse(localStorage["cr-" + k]) ?? d; } catch { return d; } }, set: (k, v) => localStorage["cr-" + k] = JSON.stringify(v) };
export const time = at => at ? new Date(at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "";
export const day = at => at ? new Date(at).toLocaleDateString([], { day: "numeric", month: "short" }) : "";
export const ago = at => { if (!at) return "never"; const m = Math.round((Date.now() - new Date(at)) / 60000); return m < 1 ? "just now" : m < 60 ? `${m} min ago` : m < 1440 ? `${Math.round(m / 60)} h ago` : day(at); };
export const size = n => n < 1024 ? `${n} B` : n < 1048576 ? `${Math.round(n / 1024)} KB` : `${(n / 1048576).toFixed(1)} MB`;
const safe = t => t.replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
/** Who can be called with an @ at this moment: {tag, name, note, state}. main.js keeps it up to date. */
export const guild = { tags: [] };
const known = tag => guild.tags.some(t => t.tag.toLowerCase() === tag.toLowerCase()) || /^(owner|master|everybody)$/i.test(tag);
/** Text of somebody: only code, bold and short names get a look. */
export const words = t => safe(t || "").replace(/`([^`\n]+)`/g, "<code>$1</code>").replace(/\*\*([^*\n]+)\*\*/g, "<b>$1</b>").replace(/(^|[^\w@./`])@([A-Za-z0-9][\w-]*)/g, (all, before, tag) => known(tag) ? `${before}<b class="tag">@${tag}</b>` : all).replace(/\b([TQDPW]-[2-9A-HJ-NP-Z]{4})\b/g, '<a href="#$1" data-open="$1">$1</a>');

/** A window for one question. `make(close)` gives its content. */
export function open(title, make) {
  const box = el("dialog", { "aria-label": title }), close = () => { box.close(); box.remove(); };
  box.append(el("h2", {}, title), ...[make(close)].flat()); box.addEventListener("cancel", () => setTimeout(() => box.remove())); box.addEventListener("click", e => e.target === box && close());
  document.body.append(box); box.showModal(); return close;
}
/** Asks once more before something disappears. */
export const sure = (title, words, button, then) => open(title, close => [el("p", {}, words), el("div.under", {}, drop(null, "Cancel", { onclick: close }), drop("x", button, { onclick: async () => { if (await then() !== null) close(); } }))]);
/** Asks for a sentence, then does it. */
export const sentence = (title, label, button, then) => open(title, close => {
  const text = el("textarea.in", { rows: 3, "aria-label": label, placeholder: label });
  return [text, el("div.under", {}, drop(null, "Cancel", { onclick: close }), drop(null, button, { onclick: async () => { if (await then(text.value.trim()) !== null) close(); } }))];
});

/** Files for a message: a clip that opens the choice, and the chosen ones. `where` is "" or "&for=drop". */
export function clip(where = "") {
  const list = el("div.files"), files = [], pick = el("input", { type: "file", multiple: true, hidden: true });
  const draw = () => list.replaceChildren(...files.map((f, i) => el("span.file", {}, icon("file"), el("span", {}, f.name), el("button", { type: "button", tip: `Take ${f.name} out`, onclick: () => { files.splice(i, 1); draw(); } }, icon("x")))));
  let busy = Promise.resolve(); // Files that are still on their way. Nobody sends a text before they are there.
  const add = chosen => { const all = [...chosen]; return busy = busy.then(() => take(all)); };
  const take = async chosen => { for (const f of chosen) { if (f.size > 20 * 1048576) { tell(`${f.name} is larger than 20 MB.`, "make it smaller, or put it into the repository", true); continue; } try { files.push(await ask(`/api/upload?name=${encodeURIComponent(f.name)}${where}`, f)); draw(); } catch (wrong) { tell(wrong.message, wrong.do, true); } } };
  pick.addEventListener("change", () => { add(pick.files); pick.value = ""; });
  return { list, add, done: () => busy, ids: () => files.map(f => f.file), clear: () => { files.length = 0; draw(); }, button: el("button.clip", { type: "button", tip: "Add files\nYou can also pull them here", onclick: () => pick.click() }, el("img", { src: "/page/art/clip.webp", alt: "" }), pick) };
}
export const fileLink = f => el("a.file", { href: `/api/file/${f.file}?name=${encodeURIComponent(f.name)}&key=${key()}`, download: f.name, tip: f.size ? size(f.size) : undefined }, icon("file"), el("span", {}, f.name));

// Tooltips on everything, for the mouse and for the keyboard.
let wait; const tip = $("#tip"), hide = () => { clearTimeout(wait); tip.hidden = true; };
const show = (node, x) => { tip.textContent = node.dataset.tip; tip.hidden = false; const a = node.getBoundingClientRect(), b = tip.getBoundingClientRect(), mid = x ?? a.left + a.width / 2; tip.style.left = Math.max(6, Math.min(innerWidth - b.width - 6, mid - b.width / 2)) + "px"; tip.style.top = (a.bottom + b.height + 12 > innerHeight ? a.top - b.height - 8 : a.bottom + 8) + "px"; };
document.addEventListener("pointerover", e => { const n = e.target.closest?.("[data-tip]"); hide(); if (n && e.pointerType === "mouse") wait = setTimeout(() => n.isConnected && show(n, n.closest("svg") ? e.clientX : undefined), n.closest("svg") ? 60 : 420); });
document.addEventListener("focusin", e => { const n = e.target.closest?.("[data-tip]"); hide(); if (n?.matches(":focus-visible")) show(n); });
for (const k of ["pointerdown", "scroll", "keydown"]) document.addEventListener(k, hide, true);
