// The right half: the talk of a channel, or of one topic, task or milestone.
import { $, el, icon, use, drop, ask, act, tell, own, time, day, ago, words, clip, fileLink, sentence, sure, open, guild } from "./core.js";

const everyStone = list => list.flatMap(m => [m, ...everyStone(m.children)]);
const find = (state, id) => { for (const t of state.topics) { if (t.topic === id) return { topic: t }; for (const k of t.tasks) if (id === k.task || id.startsWith(k.task + "/")) return { topic: t, task: k, stone: everyStone(k.milestones).find(m => `${k.task}/${m.n}` === id) }; } return {}; };
const taskOfQ = (state, id) => state.questions.find(q => q.question === id)?.task || id;
export const nameOf = (state, id) => { const f = find(state, id); return f.stone?.text || f.task?.title || f.topic?.title || id; };
const NAMES = state => ({ master: state.master.name, owner: "you", agents: "all agents", "*": "everybody" });
const sentences = { notices: "What everybody must know. Each agent reads it before its next step.", news: "What happened in the repository.", general: "Talk about everything that belongs to no task.", questions: "The agents wait for an answer here." };
const numbers = list => el("div.nums", {}, list.filter(Boolean).map(([n, w]) => el("span", {}, el("b", {}, String(n)), w)));

const remove = (id, title, words, go) => drop("x", "", { small: 1, tip: "Remove it", onclick: () => sure(`Remove "${title}"?`, `${words} The record in Git keeps everything.`, "Remove", async () => { const r = await act("remove", { what: id }, "It is removed."); if (r) go("place", "general"); return r; }) });
const rename = topic => open("Change the topic", close => { const t = el("input.in", { value: topic.title }), a = el("input.in", { value: topic.about || "", maxlength: 160 }); return [el("label", {}, "Title", t), el("label", {}, "In one sentence", a), el("div.under", {}, drop(null, "Cancel", { onclick: close }), drop(null, "Save", { onclick: async () => { if (await act("topic", { topic: topic.topic, title: t.value.trim(), about: a.value.trim() }, "It is saved.")) close(); } }))]; });
function head(state, route, go) {
  if (route.view === "place") { const p = state.places.find(x => x.place === route.id); return el("header.say-head", {}, el("h2", {}, p?.title || route.id), el("p.soft", {}, p?.kind === "meeting" ? `A meeting with ${p.with.map(w => NAMES(state)[w] || w).join(", ")}. ${new Date(p.until) > new Date() ? `It ends at ${time(p.until)}.` : `It ended at ${time(p.until)}.`} Only they, ${state.master.name} and you read it.` : sentences[p?.kind] || "")); }
  const { topic, task, stone } = find(state, route.id); if (!topic) return el("header.say-head", {}, el("h2", {}, route.id));
  const up = (name, id) => el("button.soft", { type: "button", onclick: () => go("about", id) }, name);
  if (!task) { const all = topic.tasks; return el("header.say-head", {}, el("h2", {}, topic.title), el("p", {}, topic.about || ""), el("div.under", {}, numbers([[`${all.filter(k => k.state === "done").length} of ${all.length}`, "tasks done"], [all.reduce((a, k) => a + k.usedMinutes, 0), "minutes used"]]), el("span.grow"), drop("plus", "Task", { small: 1, tip: "Write a task for this topic", onclick: () => go("new", topic.topic) }), drop("chart", "Numbers", { small: 1, onclick: () => go("stats", topic.topic) }), drop("edit", "", { small: 1, tip: "Change the title and the sentence", onclick: () => rename(topic) }), remove(topic.topic, topic.title, all.length ? `The topic and its ${all.length} ${all.length === 1 ? "task" : "tasks"} disappear for everybody.` : "The topic disappears for everybody.", go))); }
  const live = everyStone(task.milestones).filter(m => m.state !== "dropped"), people = task.seats.length ? task.seats.join(", ") : "nobody yet";
  return el("header.say-head", {}, el("p.crumb", {}, up(topic.title, topic.topic), stone ? [" / ", up(task.title, task.task)] : null), el("h2", {}, stone ? stone.text : task.title), el("p", {}, stone ? (stone.sentence ? `Done by ${stone.by}: ${stone.sentence}` : { open: "Not done yet", wait: "Waits for an answer", dropped: "Was dropped" }[stone.state] || "") : task.goal), !stone && task.attached?.length ? el("div.files", { style: "padding:.5rem 0 0" }, task.attached.map(fileLink)) : null,
    el("div.under", {}, stone ? null : numbers([[`${live.filter(m => m.state === "done").length} of ${live.length}`, "milestones"], [`${task.usedMinutes} of ${task.minutes}`, "minutes"], [people, ""]]), el("span.grow"),
      !stone && task.state !== "done" && drop(task.state === "hold" ? "go" : "hold", "", { small: 1, tip: task.state === "hold" ? "Let it go on" : "Put it on hold", onclick: () => task.state === "hold" ? act("go", { task: task.task }, "It goes on.") : sentence(`Put "${task.title}" on hold`, "Why? The agent reads this", "Hold", reason => act("hold", { task: task.task, reason }, "It is on hold.")) }),
      !stone && task.state !== "done" && drop("edit", "", { small: 1, tip: "Change this task", onclick: () => go("task", task.task) }), drop("chart", "", { small: 1, tip: "Numbers of this task", onclick: () => go("stats", task.task) }), stone ? null : remove(task.task, task.title, "The task disappears for everybody.", go)));
}
/** The answer buttons below an open question, or below a proposal for the news. */
function decide(state, m) {
  const q = state.questions.find(x => x.question === m.id), n = state.news.find(x => x.id === m.id && x.state === "asked");
  if (n) return el("div.under", {}, drop("done", "Publish it", { small: 1, onclick: () => act("news", { id: n.id, decision: "yes" }, "It is in the news.") }), drop("x", "No", { small: 1, onclick: () => act("news", { id: n.id, decision: "no" }, "It stays out.") }));
  if (!q) return null;
  if (q.state !== "open") return q.pick ? el("p.pick.soft", {}, `Its own pick was: ${q.pick}`) : null;
  const say = (decision, text) => act("answer", { question: q.question, text, decision }, "The answer is sent.");
  return el("div", {}, q.pick ? el("p.pick", {}, el("b", {}, "Its own pick: "), q.pick) : null, el("div.under", {}, drop("done", q.pick ? "Take the pick" : "Yes", { small: 1, onclick: () => q.pick ? say("yes", "") : say(null, "Yes.") }), drop("x", "No", { small: 1, onclick: () => sentence(q.text, "What shall it do instead?", "Answer", t => t ? say(q.pick ? "no" : null, q.pick ? t : `No. ${t}`) : (tell("A no needs its reason.", "write what it shall do instead", true), null)) }), drop("talk", "Answer", { small: 1, onclick: () => sentence(q.text, "Your answer", "Answer", t => say(null, t)) }), q.blocked ? el("span.soft", {}, q.blocked === "task" ? "Its whole task waits" : q.blocked === "milestone" ? "One milestone waits" : "It goes on meanwhile") : null));
}
function message(state, m, go, route) {
  const sys = m.by === "SYSTEM" || m.kind === "system", mine = m.by === "owner", gm = m.by === "master" || m.as === "master", kind = sys ? "sys" : mine ? "me" : gm ? "gm" : "", who = sys ? "SYSTEM" : mine ? "You" : gm ? state.master.name : m.by, seat = state.seats.find(s => s.seat === m.by), about = m.about && taskOfQ(state, m.about), text = state.questions.find(q => q.question === m.id)?.text || m.text;
  return el("article.msg" + (kind ? "." + kind : ""), { "data-id": m.id }, el("span.face", { "aria-hidden": "true" }, sys ? icon("gear") : who[0].toUpperCase(), seat ? el("i.dot." + seat.state) : gm && state.master.state ? el("i.dot." + state.master.state) : null),
    el("div", {}, el("header", {}, el("b", {}, who), el("span.soft", { tip: new Date(m.at).toLocaleString() }, time(m.at), m.to ? ` to ${m.to.split(", ").map(t => NAMES(state)[t] || t).join(", ")}` : "", m.label ? `, ${m.label}` : ""), about && about !== route.id && /^[TP]-/.test(about) ? el("button.soft.link", { type: "button", onclick: () => go("about", about) }, nameOf(state, about)) : null),
      el("div.bub", { html: words(text) }), m.files?.length ? el("div.files", {}, m.files.map(fileLink)) : null, decide(state, m)));
}
const url = (r, before) => `/api/${r.view === "place" ? "place" : "about"}/${r.id.split("/").map(encodeURIComponent).join("/")}?limit=50${before ? `&before=${before}` : ""}`;
/** The list of names that opens after an @. Several can stand in one message. */
function suggest(text) {
  const box = el("div.tags", { role: "listbox", "aria-label": "Whom do you call?", hidden: true }); let found = [], at = 0;
  const shut = () => { box.hidden = true; found = []; }, piece = () => /(^|[\s(])@([\w-]*)$/.exec(text.value.slice(0, text.selectionStart));
  const take = one => { const end = text.selectionStart, begin = end - piece()[2].length; text.setRangeText(one.tag + " ", begin, end, "end"); shut(); text.focus(); text.dispatchEvent(new Event("input")); };
  const draw = () => { box.replaceChildren(...found.map((t, i) => el("button", { type: "button", role: "option", "aria-selected": String(i === at), onpointerdown: e => e.preventDefault(), onclick: () => take(t) }, t.state ? el("i.dot." + t.state) : icon("talk"), el("b", {}, "@" + t.tag), el("span.soft", {}, t.note)))); box.hidden = !found.length; box.children[at]?.scrollIntoView({ block: "nearest" }); };
  text.addEventListener("input", () => { const p = piece(); at = 0; found = p ? guild.tags.filter(t => t.tag.toLowerCase().startsWith(p[2].toLowerCase())) : []; draw(); });
  text.addEventListener("blur", () => setTimeout(shut, 150));
  text.addEventListener("keydown", e => { if (!found.length) return; const k = { ArrowDown: 1, ArrowUp: -1 }[e.key]; if (k) at = (at + k + found.length) % found.length; else if (e.key === "Enter" || e.key === "Tab") take(found[at]); else if (e.key === "Escape") shut(); else return; e.preventDefault(); e.stopImmediatePropagation(); if (k) draw(); });
  return box;
}
/** The field for writing. What is not sent yet stays there, also after a change of the page. */
export function writer(name, hint, send, where = "") {
  const c = clip(where), text = el("textarea", { rows: 1, placeholder: hint, "aria-label": hint }), grow = () => { text.style.height = "auto"; text.style.height = Math.min(text.scrollHeight, 224) + "px"; };
  text.value = own.get("text-" + name, "");
  const go = async () => { button.disabled = true; await c.done(); const t = text.value.trim(); if (!t && !c.ids().length) { button.disabled = false; return; } if (await send(t, c.ids()) !== null) { text.value = ""; own.set("text-" + name, ""); c.clear(); grow(); } button.disabled = false; text.focus(); };
  const button = drop("send", "", { tip: "Send\nEnter sends, Shift and Enter makes a new line", onclick: go });
  const names = where ? null : suggest(text);
  text.addEventListener("input", () => { own.set("text-" + name, text.value); grow(); }); text.addEventListener("keydown", e => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing && matchMedia("(hover: hover)").matches) { e.preventDefault(); go(); } });
  const box = el("div.write", {}, names, c.list, el("div.field", {}, text, c.button, button)); box.addEventListener("dragover", e => e.preventDefault()); box.addEventListener("drop", e => { e.preventDefault(); c.add(e.dataTransfer.files); }); requestAnimationFrame(grow); return box;
}
function foot(state, route) {
  if (route.view === "place" && route.id === "news") return null;
  if (route.id === "notices") {
    const why = el("select.in", { "aria-label": "What kind of notice" }, [["rule", "A rule changed"], ["moved", "Something moved"], ["closed", "Something is closed"], ["danger", "Danger"]].map(([v, t]) => el("option", { value: v }, t)));
    return el("div", {}, el("div.why", {}, why), writer("notices", "A notice to everybody", text => act("notice", { text, why: why.value, sure: true }, "Everybody reads it before the next step.")));
  }
  if (route.id === "questions") return null;
  const about = route.view === "about", hint = about ? "Write about this" : `Write in ${state.places.find(p => p.place === route.id)?.title || route.id}`;
  return writer(route.id, hint, (text, files) => act("say", { text, files, ...(about ? { about: route.id } : { place: route.id }) }, ""));
}
/** Draws the whole talk, and gives a function that brings in what is new without touching what is being written. */
export async function talk(box, state, route, go) {
  const flow = el("div", { id: "flow", tabindex: "0", role: "log", "aria-label": "Messages" }, el("p.none", {}, "Loading")); let top = head(state, route, go), list = [], more = false;
  box.replaceChildren(...[top, flow, foot(state, route)].filter(Boolean));
  const draw = end => {
    const near = end || flow.scrollHeight - flow.scrollTop - flow.clientHeight < 90, was = flow.scrollHeight - flow.scrollTop; let last = ""; const open = route.id === "questions" && route.view === "place";
    flow.replaceChildren(...(more ? [drop(null, "Earlier messages", { small: 1, onclick: async () => { const r = await ask(url(route, list[0].clock)); list = [...r.messages, ...list]; more = r.more; draw(); flow.scrollTop = flow.scrollHeight - was; } })] : []), ...(list.length ? list.flatMap(m => { const d = day(m.at), line = d !== last ? [el("p.cut", {}, d === day(new Date()) ? "Today" : d)] : []; last = d; return [...line, message(state, m, go, route)]; }) : [el("p.none", {}, open ? "No question is open." : route.view === "about" ? "Nobody has written about this yet." : "Nothing here yet.")]));
    if (near) flow.scrollTop = flow.scrollHeight;
  };
  const load = async end => { const r = await ask(url(route)); const old = list.filter(m => r.messages.length && m.clock < r.messages[0].clock); more = old.length ? more : r.more; list = [...old, ...r.messages]; draw(end); if (route.view === "place") act("read", { place: route.id }); };
  try { await load(true); } catch (wrong) { flow.replaceChildren(el("p.none", {}, wrong.message)); }
  return async next => { state = next; const fresh = head(state, route, go); top.replaceWith(fresh); top = fresh; await load(); };
}
