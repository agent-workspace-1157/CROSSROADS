"""The numbers for the charts of the page, out of the events and out of Git.

A commit counts once, also after it was merged. Automatic saves count only as saves. What was not recorded is left out, and never guessed (P7).
"""
from __future__ import annotations

import json
import re
import time
from collections import defaultdict
from typing import Any

from .gitio import Offline, git
from .record import FAR, Hall
from .settings import stamp, unstamp
from .state import State
from .system import used_minutes

Json = dict[str, Any]
Commit = tuple[float, str | None, str | None, dict[str, list[int]]]


def refresh(hall: Hall) -> None:
    """Fetches the steps and the saves, at most once in a minute."""
    if time.time() - hall.known("statsFetched") < 60:
        return
    try:
        git(["fetch", "-q", "--prune", "--no-tags", "--no-write-fetch-head", hall.env.repo, f"+{FAR}/task/*:refs/tasks/*", f"+{FAR}/save/*:refs/saves/*"], cwd=hall.bare, net=hall.env, timeout=60)
        hall.meta(statsFetched=time.time())
    except Offline:
        pass  # Then the numbers are those that this computer knows.


def count(hall: Hall) -> None:
    """Counts each commit that is new here, and keeps the result, so that it is never counted again."""
    main = hall.main()
    tasks = git(["for-each-ref", "--format=%(refname)", "refs/tasks"], cwd=hall.bare).text.splitlines()
    roots = [*([main] if main else []), *tasks]
    known = {sha for (sha,) in hall.base.execute("SELECT sha FROM commits")}
    fresh = [sha for sha in git(["rev-list", "--no-merges", *roots, "--"], cwd=hall.bare).text.splitlines() if sha not in known] if roots else []
    if fresh:
        out = git(["log", "--no-walk=unsorted", "--stdin", "--no-renames", "--numstat", "-z", "--format=%x01%H%x02%ct%x02%ae%x02%B%x02"], cwd=hall.bare, data="\n".join(fresh).encode(), timeout=600).out.decode("utf-8", "replace")
        hall.base.executemany("INSERT OR IGNORE INTO commits VALUES(?,?,?,?,?)", [commit_row(part) for part in out.split("\x01")[1:]])
    saves = git(["for-each-ref", "--format=%(refname)", "refs/saves"], cwd=hall.bare).text.splitlines()
    rows = []
    for ref in saves:
        for row in git(["log", "--first-parent", "--format=%H%x02%ct%x02%B%x01", ref, "--"], cwd=hall.bare).text.split("\x01"):
            part = row.strip("\n").split("\x02")
            if len(part) == 3 and part[2].startswith("{"):
                body = json.loads(part[2])
                rows.append((part[0], float(part[1]), body.get("seat"), body.get("task")))
    hall.base.executemany("INSERT OR IGNORE INTO saves VALUES(?,?,?,?)", rows)


def commit_row(part: str) -> tuple[str, float, str | None, str | None, str]:
    sha, at, mail, text, numbers = part.split("\x02", 4)
    files = {}
    for row in numbers.strip("\0\n").split("\0"):
        bits = row.strip("\n").split("\t", 2)
        if len(bits) == 3:
            files[bits[2]] = [int(b) if b.isdigit() else 0 for b in bits[:2]]
    task = re.search(r"^CROSSROADS task (T-\w{4})$", text, re.M)
    return sha, float(at), mail.split("@")[0] if mail.endswith("@crossroads.invalid") else None, task[1] if task else None, json.dumps(files)


class Wanted:
    """The filters of a request."""

    def __init__(self, state: State, q: dict[str, str]) -> None:
        self.state = state
        self.start = unstamp(q["from"]) if q.get("from") else 0.0
        self.end = unstamp(q["to"]) if q.get("to") else time.time()
        self.topic, self.task, self.seat = q.get("topic"), q.get("task"), q.get("seat")

    def topic_of(self, task: str | None) -> str | None:
        return self.state.tasks[task].topic if task in self.state.tasks else None

    def takes(self, at: float, seat: str | None, task: str | None) -> bool:
        return self.start <= at <= self.end and self.thing(seat, task)

    def thing(self, seat: str | None, task: str | None) -> bool:
        return (not self.seat or seat == self.seat) and (not self.task or task == self.task) and (not self.topic or self.topic_of(task) == self.topic)


def stats(hall: Hall, q: dict[str, str]) -> Json:
    refresh(hall)
    count(hall)
    state = hall.load()
    w = Wanted(state, q)
    commits: list[Commit] = [(at, seat, task, json.loads(files)) for at, seat, task, files in hall.base.execute("SELECT at, seat, task, files FROM commits")]
    saves = [(at, seat, task) for at, seat, task in hall.base.execute("SELECT at, seat, task FROM saves")]
    chosen = [c for c in commits if w.takes(c[0], c[1], c[2])]
    talk = [e for e in state.entries if e.kind == "message" and e.name and w.takes(unstamp(e.at), e.by, e.place if e.place in state.tasks else None)]
    steps = [(m, t) for t in state.tasks.values() for m in t.milestones if m.state == "done" and m.at and w.takes(unstamp(m.at), m.by, t.task)]
    questions = [x for x in state.questions.values() if w.takes(unstamp(x.at), x.by, x.task)]
    files: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    for c in chosen:
        for name, (plus, minus) in c[3].items():
            files[name] = [files[name][0] + plus, files[name][1] + minus, files[name][2] + 1]
    most = sorted(files.items(), key=lambda f: (-f[1][0] - f[1][1], f[0]))
    finished = [t for t in state.tasks.values() if t.done and w.start <= unstamp(t.done) <= w.end and w.thing(w.seat if w.seat in t.workers else None, t.task)]
    return {"ok": True, "from": stamp(w.start), "to": stamp(w.end),
            "totals": {"commits": len(chosen), "saves": sum(w.takes(*s) for s in saves), "plus": sum(v[0] for v in files.values()), "minus": sum(v[1] for v in files.values()), "files": len(files), "tasksDone": len(finished),
                       "milestonesDone": len(steps), "messages": len(talk), "questions": len(questions)},
            "hours": hours(w, chosen, [(unstamp(e.at), e.by, e.place) for e in talk], [(unstamp(str(m.at)), m.by, t.task) for m, t in steps]),
            "tasks": tasks(w, chosen), "seats": spans(hall, w, commits, saves), "files": [{"file": name, "plus": v[0], "minus": v[1], "commits": v[2]} for name, v in most[:100]],
            "questions": [{"question": x.question, "by": x.by, "at": x.at, "answered": x.answers[0]["at"] if x.answers else None} for x in questions],
            "deliveries": [{"delivery": d.delivery, "task": d.task, "by": d.by, "at": d.at, "state": d.state, "decided": d.decided, "proofSeconds": d.proof["seconds"] if d.proof else None} for d in state.deliveries.values()
                           if w.takes(unstamp(d.at), d.by, d.task)]}


def hours(w: Wanted, commits: list[Commit], talk: list[tuple[float, str, str]], steps: list[tuple[float, str | None, str]]) -> list[Json]:
    """Only hours in which something happened."""
    found: dict[tuple[str, str | None, str | None], Json] = {}

    def at(time_: float, seat: str | None, task: str | None) -> Json:
        task = task if task in w.state.tasks else None
        hour = stamp(time_ // 3600 * 3600)
        return found.setdefault((hour, seat, task), {"hour": hour, "seat": seat, "topic": w.topic_of(task), "task": task, "commits": 0, "plus": 0, "minus": 0, "messages": 0, "milestones": 0})
    for c in commits:
        row = at(*c[:3])
        row["commits"] += 1
        row["plus"] += sum(v[0] for v in c[3].values())
        row["minus"] += sum(v[1] for v in c[3].values())
    for e in talk:
        at(*e)["messages"] += 1
    for s in steps:
        at(*s)["milestones"] += 1
    return sorted(found.values(), key=lambda r: (r["hour"], r["seat"] or "", r["task"] or ""))


def tasks(w: Wanted, commits: list[Commit]) -> list[Json]:
    rows = []
    for t in w.state.tasks.values():
        if unstamp(t.made) > w.end or t.done and unstamp(t.done) < w.start or not w.thing(w.seat if w.seat in t.workers else None, t.task):
            continue
        own, sent = [c for c in commits if c[2] == t.task], [d for d in w.state.deliveries.values() if d.task == t.task]
        rows.append({"task": t.task, "title": t.title, "topic": t.topic, "state": "hold" if t.blocked and t.state == "open" else t.state, "planned": t.minutes, "used": used_minutes(t), "made": t.made, "claimed": t.claimed, "done": t.done,
                     "commits": len(own), "plus": sum(v[0] for c in own for v in c[3].values()), "minus": sum(v[1] for c in own for v in c[3].values()),
                     "milestones": sum(m.state != "dropped" for m in t.milestones), "milestonesDone": sorted(m.at for m in t.milestones if m.state == "done" and m.at), "deliveries": len(sent),
                     "sentBack": sum(d.state == "refused" and d.proof is not None and d.decided is not None for d in sent)})
    return rows


def spans(hall: Hall, w: Wanted, commits: list[Commit], saves: list[tuple[float, str | None, str | None]]) -> list[Json]:
    """When a seat worked: signs that were recorded, not further from each other than `quietMinutes`. Everything between is left out."""
    signs: dict[str, list[float]] = defaultdict(list)
    for (body,) in hall.base.execute("SELECT body FROM events"):
        e = json.loads(body)
        if e.get("as") == "agent":
            signs[e["by"]].append(unstamp(e["at"]))
    for at, seat in [*((c[0], c[1]) for c in commits), *((s[0], s[1]) for s in saves)]:
        if seat:
            signs[seat].append(at)
    rows, far = [], w.state.seconds("quietMinutes")
    for seat in sorted(signs):
        if w.seat and seat != w.seat:
            continue
        made: list[list[float]] = []
        for at in sorted(t for t in signs[seat] if w.start <= t <= w.end):
            if made and at - made[-1][1] <= far:
                made[-1][1] = at
            else:
                made.append([at, at])
        if made:
            rows.append({"seat": seat, "spans": [{"state": "working", "from": stamp(a), "to": stamp(b)} for a, b in made]})
    return rows
