"""What agents and people see: card, hall, tasks and single things. The most important thing stands first."""
from __future__ import annotations

import time

from . import drops, gitio, rules, system, work
from .record import Hall
from .settings import SPEED, Refused, stamp
from .state import LEADS, Entry, State, Task

ROOM = 6000


def ago(at: float) -> str:
    if not at:
        return "never"
    minutes = (time.time() - at) * SPEED / 60
    return "now" if minutes < 1 else f"{minutes:.0f} min ago" if minutes < 120 else f"{minutes / 60:.0f} h ago"


def entry(e: Entry, full: bool = True) -> str:
    """One message, such as `[questions] C to master 05:12 (Q-9F2A): ...`."""
    name = f"{e.name}, about {e.about}" if e.name and e.about not in (None, e.name) else e.name or e.about
    to = f" to {', '.join({'*': 'everybody', 'agents': 'all agents'}.get(t, t) for t in e.to)}" if e.to else ""
    label = f" <{e.label}>" if e.label and e.label != "none" else ""
    files = "".join(f"\n  file: {f['name']} ({f['size']} bytes): look {f['file'][:12]}" for f in e.files)
    text = e.text if full or len(e.text) < 200 else e.text[:197] + "..."
    return f"[{e.place}] {e.by}{to} {e.at[11:16]}{f' ({name})' if name else ''}{label}: {text}{files}"


def milestones(task: Task, under: str | None = None, deep: int = 0) -> list[str]:
    marks = {"open": "[ ]", "done": "[x]", "dropped": "[-]", "wait": "[?]"}
    lines = []
    for m in task.milestones:
        if m.under == under:
            more = f" (waits for {m.waits})" if m.state == "wait" else f" (for {m.by})" if m.by and m.state == "open" else f" ({m.by}: {m.sentence})" if m.sentence else ""
            lines.append(f"{'  ' * deep}{marks[m.state]} {m.n}. {m.text}{more}")
            lines += milestones(task, m.n, deep + 1)
    return lines


def task_text(hall: Hall, state: State, task: Task) -> str:
    saved = ", ".join(r.receipt for r in state.open_receipts(task.task))
    rows = [f"{task.task} \"{task.title}\" ({'hold' if task.blocked else task.state}), topic {task.topic} \"{state.topics.get(task.topic, {}).get('title', '')}\"", f"Goal and why: {task.goal}", f"Files you can change: {', '.join(task.files)}",
            f"Proof: {task.proof}", f"Minutes: {task.minutes}, used {system.used_minutes(task)}. Agents: {len(task.holders)} of {task.agents} ({', '.join(h.seat for h in task.holders) or 'nobody'})",
            f"Waits for: {task.waits_for or 'nothing'}. Confirm: {task.confirm}. Milestones are {'free: step add' if task.free else 'fixed'}", *(f"File: {f['name']}: look {f['file'][:12]}" for f in task.attached), *([f"Saved work that waits: {saved}"] if saved else []),
            "Milestones:", *(milestones(task) or ["  none yet"])]
    return "\n".join(rows)


def card(hall: Hall, state: State) -> str:
    seat, task = hall.seat, state.task_of(hall.seat)
    folder = work.folder_of(hall, task.task) if task else None
    rows = [f"You are {seat}." + (f" Your task: {task.task} \"{task.title}\". Your folder: {folder}" if task else "")]
    rows.append("What comes next: " + what_next(hall, state, task))
    if seat == "master" and (dropped := drops.waiting(hall.home, "master")):
        rows.append(f"{len(dropped)} drops of the owner wait for you: drops")
    new = state.unread(seat)
    rows += [entry(e) for e in new if e.place == "notices"]
    others = len(new) - sum(e.place == "notices" for e in new)
    if others:
        rows.append(f"{others} new messages: read")
    if task:
        rows += [f"Goal: {task.goal}", f"Files: {', '.join(task.files)}", f"Proof: {task.proof}", f"Minutes: {system.used_minutes(task)} of {task.minutes}", *milestones(task)]
    rows += [f"Open question {q.question}: {q.text} (pick: {q.pick}, blocked: {q.blocked})" for q in state.questions.values() if q.by == seat and q.state == "open"]
    rows += [f"Delivery {d.delivery}: {d.state}" + (f", {d.reason[:200]}" if d.state == "refused" else "") for d in state.deliveries.values() if d.by == seat and (d.state != "merged")][-3:]
    if task:
        last = [e for e in state.entries if e.place == task.task][-5:]
        rows += ["Last messages of the group:"] * bool(last) + [entry(e, False) for e in last]
    if state.newer:
        rows.append(f"{state.newer} events need a newer version of CROSSROADS. Replace the files of the skill.")
    return "\n".join(rows)


def what_next(hall: Hall, state: State, task: Task | None) -> str:
    receipts = state.to_sort(hall.seat)
    if receipts:
        return f"saved work waits for your word: sort {receipts[0].receipt} take, drop or later"
    if hall.seat in LEADS:
        return f"{len(box(state))} things wait for you: box"
    if task is None:
        return "tasks shows what can be taken"
    if not (work.folder_of(hall, task.task) / ".git").exists():
        return f"your folder is missing: claim {task.task}"
    if any(d.task == task.task and d.by == hall.seat and d.state in ("proving", "waits", "merging") for d in state.deliveries.values()) and not [m for m in task.left() if m.by in (None, hall.seat)]:
        return "your delivery is on its way. Until then: tasks"
    return "milestone " + system.next_step(task, hall.seat)


def hall_text(hall: Hall, state: State) -> str:
    people, rows = hall.people(state), []
    for seat in ["master", *sorted(state.seats)]:
        h, task = people.get(seat), state.task_of(seat)
        offered = state.seats.get(seat, "offered")
        if h is None:
            rows.append(f"{seat:8} {'free' if offered == 'offered' else 'off'}")
            continue
        busy = f", busy until {stamp(h.busy_until)[11:16]}: {h.busy_with}" if h.busy_until > time.time() else ""
        rows.append(f"{seat:8} {h.state:8} {ago(h.last):12} {task.task + ' ' + task.title if task else 'no task'}{': ' + h.doing if h.doing else ''}{busy}")
    alone = [t for t in state.tasks.values() if t.state == "open" and not t.holders]
    rows += [f"Nobody works on {t.task} \"{t.title}\"" for t in alone[:10]]
    return "\n".join(rows)


def tasks(hall: Hall, state: State, everything: bool) -> str:
    seat, rows = hall.seat, []
    if everything or seat in LEADS:
        for topic in (t for t in state.topics.values() if t["state"] != "removed"):
            rows.append(f"{topic['topic']} \"{topic['title']}\" ({topic['state']})")
            rows += [f"  {t.task} {'hold' if t.blocked else t.state:5} \"{t.title}\" {', '.join(h.seat for h in t.holders) or 'nobody'}; {len(t.left())} milestones left" for t in state.tasks.values() if t.topic == topic["topic"] and not t.gone]
        return "\n".join(rows) or "There is no topic yet: topic \"its title\""
    for t in rules.claimable(state, seat) if not state.task_of(seat) else []:
        saved = "  (saved work waits here)" if state.open_receipts(t.task) else ""
        rows.append(f"{t.task} \"{t.title}\" {t.minutes} min, {len(t.left())} milestones{saved}\n   {t.goal}")
    return "\n".join(rows[:12] + ([f"{len(rows) - 12} more: tasks --all"] if len(rows) > 12 else []) + ([f"Do this: claim {rows[0].split()[0]}"] if rows else []))


def box(state: State) -> list[dict[str, object]]:
    """What waits for the master and the owner, the most blocking first."""
    weight = {"task": 3, "milestone": 2, "none": 1}
    found: list[dict[str, object]] = [{"what": "question", "id": q.question, "weight": weight.get(q.blocked, 1), "first": f"{q.by}: {q.text} (pick: {q.pick})"} for q in state.questions.values() if q.to in LEADS and q.state != "decided"]
    found += [{"what": "delivery", "id": d.delivery, "weight": 2 if state.tasks[d.task].confirm == "master" else 1, "first": f"{d.by}: {state.tasks[d.task].title}"} for d in state.deliveries.values() if d.state == "waits"]
    found += [{"what": "news", "id": n["id"], "weight": 1, "first": f"{n['by']}: {n['text']}"} for n in state.news.values() if n["state"] == "asked"]
    found += [{"what": "time", "id": t.task, "weight": 2, "first": f"The {t.minutes} minutes of \"{t.title}\" are over"} for t in state.tasks.values() if t.holders and system.used_minutes(t) >= t.minutes]
    return sorted(found, key=lambda b: -int(str(b["weight"])))


def box_text(state: State, more: list[dict[str, object]]) -> str:
    todo = {"question": "answer {} yes, or no \"...\", or \"...\"", "delivery": "look {}, then confirm", "news": "news {} yes or no", "time": "time {} <minutes>, split, or free", "drop": "drop {}"}
    return "\n".join(f"{b['what']} {b['id']}: {str(b['first'])[:300]}\n   {todo[str(b['what'])].format(b['id'])}" for b in sorted([*more, *box(state)], key=lambda b: -int(str(b["weight"])))[:20]) or "Nothing waits for you."


def delivery_text(hall: Hall, state: State, name: str) -> str:
    d = state.deliveries[name]
    proof = f"Proof: exit {d.proof['exit']} after {d.proof['seconds']} seconds\n{d.proof['last']}" if d.proof else "Proof: not finished"
    rows = [f"{d.delivery} of {d.by} for {d.task} \"{state.tasks[d.task].title}\": {d.state}{' because ' + d.reason if d.reason else ''}", f"Goal: {state.tasks[d.task].goal}",
            *(f"  {f['file']} +{f['plus']} -{f['minus']}" for f in d.files), proof, *(f"{c['by']} said {c['decision']}: {c['sentence']}" for c in d.confirmed)]
    try:
        text, cut = diff(hall, state, name, None, 20000)
        rows += ["", text + ("\n... longer. In your folder: git diff " + d.base[:10] + " " + d.commit[:10] if cut else "")]
    except (gitio.GitError, gitio.Offline, Refused) as error:
        rows.append(f"(the changes cannot be shown: {error})")
    return "\n".join(rows)


def diff(hall: Hall, state: State, name: str, file: str | None, most: int) -> tuple[str, bool]:
    d = state.deliveries[name]
    work.fetch_task(hall, d)
    text = gitio.git(["--literal-pathspecs", "diff", "--no-ext-diff", "--no-textconv", d.base, d.commit, *(["--", file] if file else [])], cwd=hall.bare).text
    return text[:most], len(text) > most


def look(hall: Hall, state: State, name: str) -> str:
    if name in state.tasks:
        return task_text(hall, state, state.tasks[name])
    if name in state.deliveries:
        return delivery_text(hall, state, name)
    if name in state.questions:
        q = state.questions[name]
        return "\n".join([f"{q.question} of {q.by} to {q.to}, {q.state}, {q.at}", q.text, f"Pick: {q.pick}", f"Blocked: {q.blocked} {q.milestone or ''} {q.task or ''}", *(f"File: {f['name']}: look {f['file'][:12]}" for f in q.files),
                          *(f"{a['by']}: {(a['decision'] or '').upper()} {a['text']}" for a in q.answers)])
    if name in state.receipts:
        found = work.find_save(hall, state, state.receipts[name])
        r = state.receipts[name]
        more = f"Files:\n{gitio.git(['diff', '--stat', str(found[1]['base']), found[0]], cwd=hall.bare).text}\nLeft out: {found[1]['leftOut'] or 'nothing'}. Missing: {found[1]['missing'] or 'nothing'}" if found else "No changed file is in it."
        return f"{r.receipt} of {r.seat} for {r.task}: {r.state}\n{more}"
    for e in state.entries:
        if name in (e.name, *e.ids):
            return entry(e)
        for f in e.files:
            if len(name) >= 12 and f["file"].startswith(name):
                data = hall.attached(f["file"])
                if data is None:
                    raise Refused(f"The file {f['name']} did not arrive yet.", "try again in a minute")
                place = hall.home / "files" / f"{f['file'][:12]}-{f['name']}"
                place.parent.mkdir(exist_ok=True)
                place.write_bytes(data)
                return f"{place}\n{data[:5000].decode('utf-8', 'replace')}"
    raise Refused(f"There is nothing with the name {name}.", "tasks --all, or: read --again 20")
