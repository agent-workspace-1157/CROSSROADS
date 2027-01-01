"""What SYSTEM says and does: answers for a master that is away, free seats, helpers, meetings, the time of a task.

Each event of SYSTEM carries a key, and the first one with this key counts. So several computers can see the same thing (Y2).
"""
from __future__ import annotations

import re
import time
from typing import Any

from . import rules
from .record import Hall
from .settings import ROOT, SPEED, stamp, unstamp
from .state import LEADS, Question, State, Task

WORDS = {
    "away.md": "master last question files next task todo", "back.md": "seat minutes next", "help.md": "worker helper left task proposal minutes", "lost.md": "seat minutes task receipt",
    "meeting.md": "about master minutes", "meeting-room.md": "about people room minutes", "new-message.md": "signs", "new-task.md": "", "refused.md": "delivery reason todo", "time.md": "minutes task master more", "waiting.md": "reader question asker minutes first",
    "welcome.md": "seat",
}


def text(file: str, tags: tuple[str, ...] = (), **words: object) -> str:
    """A text of `texts/`. A line that begins with [tag] only stands there when it was asked for."""
    lines = []
    for row in (ROOT / "texts" / file).read_text(encoding="utf-8").rstrip("\n").splitlines():
        found = re.match(r"\[(\w+)\] ", row)
        if found and found[1] not in tags:
            continue
        lines.append(row[found.end():] if found else row)
    return re.sub(r"\{(\w+)\}", lambda m: str(words.get(m[1], m[0])), "\n".join(lines))


def wrong_texts() -> list[str]:
    """Texts that are missing, or that hold an unknown word in {}."""
    wrong = []
    for file, words in WORDS.items():
        path = ROOT / "texts" / file
        if not path.is_file():
            wrong.append(f"texts/{file} is missing")
            continue
        wrong += [f"texts/{file} holds the unknown word {{{w}}}" for w in re.findall(r"\{(\w+)\}", path.read_text(encoding="utf-8")) if w not in words.split()]
    return wrong


def minutes_since(at: float) -> int:
    return max(0, int((time.time() - at) * SPEED / 60))


def used_minutes(task: Task) -> int:
    now = time.time()
    return int((task.used + sum(now - unstamp(h.since) for h in task.holders)) * SPEED / 60)


def next_step(task: Task | None, seat: str) -> str:
    """The milestone that this seat does next."""
    left = [m for m in task.left() if m.state == "open" and m.by in (None, seat)] if task else []
    return f"{left[0].n}: {left[0].text}" if left else "none is left, so: deliver"


# --- answers


def answer_for_master(hall: Hall, state: State, q: Question, todo: str) -> str | None:
    """The answer of SYSTEM when the master is away (Y1), or None when the master is there."""
    away = hall.away(state) if q.to == "master" else None
    if away is None:
        return None
    task = state.tasks.get(q.task or "")
    said = text("away.md", (q.blocked,), master=state.settings["masterName"], last=stamp(away.last) if away.last else "never", question=q.question, files=len(q.files),
                next=next_step(task, q.by), task=task.title if task else "", todo=todo)
    hall.append("message", as_system=f"away:{q.question}", place="questions", text=said, to=[q.by], about=q.question)
    return said


def find_work(hall: Hall, state: State, seat: str) -> str:
    """Something useful for somebody who is free: a task, a delivery, a part of a large task, or a meeting."""
    busy = state.task_of(seat) is not None
    could = [] if busy else rules.claimable(state, seat)
    if could and not could[0].holders:
        return f"claim {could[0].task} (\"{could[0].title}\")."
    for d in state.deliveries.values():
        if d.state == "waits" and d.by != seat and state.tasks[d.task].confirm != "master" and not state.undecided(d.task):
            return f"look {d.delivery}, then confirm it: it is the work of {d.by} for \"{state.tasks[d.task].title}\"."
    for task in sorted(could, key=lambda t: -len(t.left())):
        said = propose(hall, task, seat, state)
        if said:
            return said
    if busy:
        return "start `wait` in the background. It wakes you when your delivery has its answer."
    return call_meeting(hall, state)


def propose(hall: Hall, task: Task, helper: str, state: State) -> str | None:
    """Proposes the last milestones that nobody has begun, at most half of them (Y5)."""
    if f"{task.task}:{helper}" in state.proposals:
        return None
    left = [m for m in task.left() if m.state == "open" and m.by is None]
    last = left[1:][-(len(left) // 2):] if len(left) > 1 else []
    if not last:
        return None
    worker, names = task.holders[0].seat, [m.n for m in last]
    said = text("help.md", worker=worker, helper=helper, left=len(task.left()), task=task.title, proposal=" ".join(names), minutes=state.settings["giveMinutes"])
    hall.append("proposal", as_system=f"help:{task.task}:{helper}", task=task.task, **{"from": worker, "to": helper}, milestones=names, text=said)
    return f"help {worker} with \"{task.title}\". Read it now: look {task.task}. {worker} has {state.settings['giveMinutes']} minutes to answer, and then your bell rings."


def call_meeting(hall: Hall, state: State) -> str:
    last = state.meeting
    wait = "start `wait` in the background. It wakes you when there is something for you."
    if last and minutes_since(unstamp(last["at"])) < 30:
        return f"There is no work at this moment, and a meeting was called already. {wait}"
    about = "somebody is free, and there is no task that can be taken"
    meet(hall, state, about, f"meeting:{int(time.time() * SPEED // 1800)}")
    return f"There is no work at this moment. A meeting was called: say in one line in general what you work on. Then {wait}"


def meet(hall: Hall, state: State, about: str, key: str = "", minutes: int = 0) -> str:
    """A meeting of everybody, in general."""
    minutes = minutes or state.number("meetingMinutes")
    said = text("meeting.md", about=about, master=state.settings["masterName"], minutes=minutes)
    hall.append("meeting", as_system=key, about=about, until=stamp(time.time() + minutes * 60 / SPEED), text=said)
    return said


def room(hall: Hall, state: State, about: str, people: list[str], minutes: int) -> tuple[str, str]:
    """A meeting of some seats, in a place of its own that only they, the game master and the owner read."""
    name = hall.name("G", state)
    said = text("meeting-room.md", about=about, people=", ".join({"agents": "all agents", "master": str(state.settings["masterName"])}.get(p, p) for p in people), room=name, minutes=minutes)
    hall.append("meeting", room=name, about=about, until=stamp(time.time() + minutes * 60 / SPEED), text=said, members=people)
    return said, name


# --- duties of every keeper


def duties(hall: Hall) -> None:
    """What each keeper looks at after each fetch."""
    free_seats(hall)
    state = hall.load()
    for p in list(state.proposals.values()):
        key = f"given:{p['task']}:{p['to']}"
        if p["state"] == "open" and key not in state.keys and time.time() - unstamp(p["at"]) > state.seconds("giveMinutes"):
            hall.append("gave", as_system=key, task=p["task"], to=p["to"], milestones=p["milestones"])
    for q in state.questions.values():
        key = f"waiting:{q.question}"
        if q.state == "open" and key not in state.keys and time.time() - unstamp(q.at) > state.seconds("quietMinutes"):
            first = q.text if len(q.text) < 80 else q.text[:77] + "..."
            said = text("waiting.md", reader=q.to, question=q.question, asker=q.by, minutes=minutes_since(unstamp(q.at)), first=first)
            hall.append("message", as_system=key, place="questions", text=said, to=[q.to], about=q.question)
    if hall.seat not in LEADS:
        watch_time(hall, state)


def watch_time(hall: Hall, state: State) -> None:
    """The minutes of the own task are over."""
    task = state.task_of(hall.seat)
    if task is None or used_minutes(task) < task.minutes:
        return
    key = f"time:{task.task}:{task.minutes}"
    if key in state.keys:
        return
    away, more = hall.away(state), max(10, task.minutes // 2)
    once = away is not None and f"more:{task.task}" not in state.keys
    said = text("time.md", ("away",) if once else (), minutes=task.minutes, task=task.title, master=state.settings["masterName"], more=more)
    hall.append("message", as_system=key, place=task.task, text=said, to=[hall.seat, "master"])
    if once:
        hall.append("taskState", as_system=f"more:{task.task}", task=task.task, minutes=task.minutes + more)


def free_seats(hall: Hall) -> None:
    """Frees seats without a sign, and the tasks of writers that have no seat any more. Every computer can do it, and one succeeds."""
    state, now = hall.load(), time.time()
    people, seats, taken = hall.people(state), hall.refs("seat"), False
    for seat, health in people.items():
        if health.free and health.writer != hall.writer:
            taken = hall.take_away(f"seat/{seat}", seats[seat][0]) or taken
    if taken:
        hall.sync()
        state, seats = hall.load(), hall.refs("seat")
    if not hall.writer:
        return
    living = {str(body.get("writer")) for _, body, _ in seats.values()} | ({hall.writer} if hall.writer and not hall.get("gone") else set())
    for task in state.tasks.values():
        for h in [h for h in task.holders if h.writer not in living]:
            last = hall.refs("alive").get(h.writer, ("", {"t": now}, now))[1]
            words: dict[str, Any] = {"seat": h.seat, "minutes": minutes_since(float(last.get("active") or last["t"])), "task": task.title, "receipt": h.receipt}
            hall.append("released", as_system=f"lost:{h.writer}:{task.task}", task=task.task, slot=h.slot, receipt=h.receipt, reason="lost")
            hall.append("message", as_system=f"lost:{h.writer}", place="general", text=text("lost.md", (), **words))
            taken = True
    if taken:
        hall.send()
        state = hall.load()
    for name, (sha, body, _) in hall.refs("claim").items():
        receipt = state.receipts.get(str(body.get("receipt")))
        over = receipt.state != "live" if receipt else str(body.get("writer")) not in living
        if over and body.get("writer") != hall.writer or receipt and receipt.state not in ("live",):
            hall.take_away(f"claim/{name}", sha)
