"""The page server (build/api.md). It listens only on this computer, and does everything over the same commands."""
from __future__ import annotations

import json
import mimetypes
import os
import re
import secrets
import select
import socket
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, quote, unquote, urlsplit

from . import commands, drops, gitio, keeper, rules, stats, system, view
from .commands import Args, Done
from .desk import Desk
from .phone import Listener, Phones, is_private
from .record import Gone, Hall
from .search import search
from .settings import ROOT, SPEED, VERSION, Env, Refused, stamp
from .state import Entry, State, Task

Json = dict[str, Any]
PAGE = ROOT / "page"
# Which part of the page an event changes.
WHAT = {"joined": "seats", "left": "seats", "seat": "seats", "topic": "topics", "task": "topics", "taskState": "topics", "claimed": "topics", "released": "topics", "milestone": "topics", "question": "questions",
        "answer": "questions", "delivery": "deliveries", "confirmed": "deliveries", "merged": "deliveries", "refused": "deliveries", "news": "news", "setting": "settings"}


def when(at: float) -> str | None:
    return stamp(at) if at else None


# --- reading


def milestone_tree(task: Task, under: str | None = None) -> list[Json]:
    return [{"n": m.n, "under": m.under, "text": m.text, "state": m.state, "by": m.by, "at": m.at, "sentence": m.sentence, "commit": m.commit, "children": milestone_tree(task, m.n)}
            for m in task.milestones if m.under == under]


def task_json(state: State, t: Task) -> Json:
    return {"task": t.task, "topic": t.topic, "title": t.title, "goal": t.goal, "state": "hold" if t.blocked and t.state == "open" else t.state, "reason": t.reason, "agents": t.agents, "seats": [h.seat for h in t.holders], "files": t.files,
            "proof": t.proof, "minutes": t.minutes, "usedMinutes": system.used_minutes(t), "waitsFor": t.waits_for, "freeMilestones": t.free, "confirm": t.confirm, "saved": [r.receipt for r in state.open_receipts(t.task)],
            "place": t.task, "attached": t.attached, "milestones": milestone_tree(t)}


def seats_json(hall: Hall, state: State) -> list[Json]:
    people, rows = hall.people(state), []
    for seat, offered in sorted(state.seats.items()):
        h, task = people.get(seat), state.task_of(seat)
        word = ("free" if offered == "offered" else "off") if h is None else "sorting" if state.to_sort(seat) else h.state
        since = state.writers.get(h.writer, {}).get("at") if h else None
        busy = h is not None and h.busy_until > time.time()
        rows.append({"seat": seat, "state": word, "offered": offered == "offered", "since": since, "last": when(h.last) if h else None, "busyUntil": when(h.busy_until) if h and busy else None,
                     "busyWith": h.busy_with if h and busy else None, "task": task.task if task else None, "doing": h.doing if h else None, "computer": h.computer if h else None, "unread": len(state.unread(seat)) if h else 0,
                     "savedAt": when(h.saved_at) if h else None})
    return rows


def places_json(state: State) -> list[Json]:
    fixed = [("notices", "Notices"), ("news", "News"), ("general", "General"), ("questions", "Questions")]
    places = [(p, title, p) for p, title in fixed] + [(t.task, t.title, "group") for t in state.tasks.values() if not t.gone] + [(name, str(r["about"]), "meeting") for name, r in state.rooms.items()]
    unread = state.unread("owner")
    rows = []
    for place, title, kind in places:
        last = next((e for e in reversed(state.entries) if e.place == place), None)
        rows.append({"place": place, "title": title, "kind": kind, "unread": sum(e.place == place for e in unread), "lastClock": last.clock if last else 0, "last": last.at if last else None, "finished": state.finished(place)} | ({"with": state.rooms[place]["with"], "until": state.rooms[place]["until"]} if kind == "meeting" else {}))
    return rows


def question_json(state: State, name: str) -> Json:
    q = state.questions[name]
    return {"question": q.question, "by": q.by, "to": q.to, "text": q.text, "pick": q.pick, "blocked": q.blocked, "task": q.task, "milestone": q.milestone, "at": q.at, "state": q.state, "decision": q.decision, "files": q.files, "answers": q.answers}


def delivery_json(state: State, name: str) -> Json:
    d = state.deliveries[name]
    return {"delivery": d.delivery, "task": d.task, "by": d.by, "state": d.state, "at": d.at, "proof": d.proof, "files": d.files, "confirmed": d.confirmed, "reason": d.reason, "commit": d.commit, "base": d.base, "merged": d.merged}


def state_json(hall: Hall) -> Json:
    state, env = hall.load(), hall.env
    master, away = hall.people(state).get("master"), hall.away(state)
    topics = [{**t, "tasks": [task_json(state, k) for k in state.tasks.values() if k.topic == t["topic"] and not k.gone]} for t in state.topics.values() if t["state"] != "removed"]
    project = env.repo.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1].removesuffix(".git")
    return {"ok": True, "clock": state.clock, "version": VERSION, "now": stamp(), "me": {"by": "owner", "project": project, "main": env.main, "mainCommit": (hall.main() or "")[:9] or None},
            "online": {"reached": not hall.known("failed"), "last": when(hall.known("reached")), "waiting": hall.waiting()},
            "master": {"seat": "master", "name": state.settings["masterName"], "state": master.state if master else "free", "last": when((master or away or rules.Health("", True)).last), "away": away is not None},
            "seats": seats_json(hall, state), "topics": topics, "places": places_json(state), "questions": [question_json(state, q) for q in state.questions], "deliveries": [delivery_json(state, d) for d, one in state.deliveries.items() if not state.tasks[one.task].gone],
            "news": list(state.news.values()), "box": view.box(state), "drops": {"unread": len(drops.waiting(hall.home, "owner")), "ready": sum(drops.state_of(d, state) == "ready" for d in drops.every(hall.home))}, "settings": state.settings}


def message_json(e: Entry) -> Json:
    return {"id": e.name or e.ids[0], "clock": e.clock, "at": e.at, "by": e.by, "as": e.role, "kind": e.kind, "text": e.text, "label": e.label, "to": ", ".join({"*": "everybody", "agents": "all agents"}.get(t, t) for t in e.to) or None, "files": e.files, "about": e.about,
            "gone": e.gone}


def place_json(hall: Hall, place: str, before: int, limit: int) -> Json:
    state = hall.load()
    if place not in ("notices", "news", "general", "questions") and place not in state.tasks and place not in state.rooms:
        raise LookupError
    return messages_json([e for e in state.entries if e.place == place], before, limit)


def messages_json(entries: list[Entry], before: int, limit: int) -> Json:
    """The newest entries before this clock, the newest last."""
    found = [e for e in entries if e.clock < before]
    return {"ok": True, "messages": [message_json(e) for e in found[-limit:]], "more": len(found) > limit}


def thing_json(hall: Hall, name: str) -> Json:
    state = hall.load()
    if name in state.tasks:
        return {"ok": True, "kind": "task", **task_json(state, state.tasks[name])}
    if name in state.questions:
        return {"ok": True, "kind": "question", **question_json(state, name)}
    if name in state.deliveries:
        return {"ok": True, "kind": "delivery", **delivery_json(state, name)}
    raise LookupError


def drops_json(hall: Hall) -> Json:
    state, rows = hall.load(), []
    for d in drops.every(hall.home):
        rows.append({"id": d["id"], "by": d["by"], "at": d["at"], "last": d["last"], "text": d["text"][:300], "topic": d["topic"], "state": drops.state_of(d, state), "files": len(d["files"]), "notes": len(d["notes"]),
                     "unread": bool(drops.fresh(d, "owner")), "drafts": [{"n": x["n"], "title": x.get("title"), "state": x["state"], "task": x["task"]} for x in d["drafts"]]})
    return {"ok": True, "drops": rows}


def drop_json(hall: Hall, name: str) -> Json:
    """One drop completely. The owner has read it then."""
    d = drops.read(hall.home, name, "owner")
    return {"ok": True, **{k: d[k] for k in ("id", "by", "at", "last", "text", "topic", "files")}, "state": drops.state_of(d, hall.load()), "closed": d["closed"]["reason"] if d["closed"] else None,
            "notes": [{k: n[k] for k in ("by", "at", "text", "files")} for n in d["notes"]], "drafts": [{k: x.get(k) for k in ("n", "state", "reason", "task", "by", "at", *drops.FIELDS)} for x in d["drafts"]]}


# --- doing


def words(*names: str) -> Callable[[Json], Args]:
    """The fields of a request as the words of a command. The others become options."""
    def made(d: Json) -> Args:
        rest = {k: v for k, v in d.items() if k not in names and k != "command" and v is not None}
        return Args([str(d[n]) for n in names if d.get(n) not in (None, "")], rest)
    return made


def do_task(hall: Hall, d: Json) -> Done:
    fields = {k: d.get(k) for k in ("title", "topic", "goal", "proof", "confirm")}
    try:
        fields |= {"minutes": int(d.get("minutes") or 0), "agents": int(d.get("agents") or 1)}
    except (TypeError, ValueError):
        raise Refused("The minutes and the agents are numbers.", "change them") from None
    files = d.get("files") if isinstance(d.get("files"), list) else []
    fields |= {"files": [str(f).strip() for f in files or [] if str(f).strip()], "waitsFor": d.get("waitsFor") or None, "freeMilestones": bool(d.get("freeMilestones", True)), "confirm": d.get("confirm") or "agents",
               "attached": commands.files_of(hall, Args([], {"file": [known_file(hall, f) for f in d.get("attached") or []]})), "milestones": [m if isinstance(m, str) else str(m.get("text", "")) for m in d.get("milestones") or []]}
    return commands.put_task(hall, fields, d.get("task"))


DO: dict[str, tuple[str, Callable[[Json], Args]]] = {
    "say": ("say", words("place", "text")), "answer": ("answer", words("question", "text")), "notice": ("notice", words("text")), "topic": ("topic", words("title")), "milestone": ("milestone", words("task", "text")),
    "time": ("time", words("task", "minutes")), "hold": ("hold", words("task", "reason")), "go": ("go", words("task")), "free": ("free", lambda d: Args([str(d.get("task") or d.get("seat") or "")])),
    "give": ("give", words("task", "seat")), "seat": ("seat", words("state", "seat")), "invite": ("invite", words("seat")), "confirm": ("confirm", words("delivery", "decision", "sentence")),
    "back": ("sendback", words("delivery", "reason")), "news": ("news", words("id", "decision")), "overrule": ("overrule", words("what", "text")), "meeting": ("meeting", words("about")), "set": ("set", words("name", "value")),
    "remove": ("remove", words("what")),
}


def task_fields(d: Json) -> Json:
    """The fields of a task that stand in a request, each one as its right kind."""
    made: Json = {k: str(d[k] or "") for k in ("title", "topic", "goal", "proof", "confirm") if k in d}
    try:
        made |= {k: int(d[k] or 0) for k in ("minutes", "agents") if k in d}
    except (TypeError, ValueError):
        raise Refused("The minutes and the agents are numbers.", "change them") from None
    made |= {k: [str(f).strip() for f in d[k] or [] if str(f).strip()] for k in ("files",) if k in d}
    made |= {"waitsFor": d["waitsFor"] or None} if "waitsFor" in d else {}
    made |= {"freeMilestones": bool(d["freeMilestones"])} if "freeMilestones" in d else {}
    made |= {"milestones": commands.clean_rows(d["milestones"] or [])} if "milestones" in d else {}
    return made | ({"attached": list(d["attached"] or [])} if "attached" in d else {})


def do_drop(hall: Hall, name: str, d: Json) -> Done:
    """What the owner does with a drop. Nothing of it leaves this computer, except what a release makes."""
    home, drop, text = hall.home, str(d.get("id") or ""), str(d.get("text") or "")
    n = int(d["n"]) if d.get("n") is not None else None
    if name == "drop":
        commands.check_topic(hall, d.get("topic"))
        made = drops.new(home, "owner", text, d.get("topic"), d.get("files") or [])
        return Done(f"{made['id']} is there, and the master sees it.", str(made["id"]))
    drops.load(home, drop)
    if name == "dropSay":
        drops.say(home, drop, "owner", text, d.get("files") or [])
    elif name == "dropDraft":
        if n is None:
            raise Refused("The number of the draft is missing.", "choose a draft")
        drops.put_draft(home, drop, "owner", task_fields(d), n)
    elif name == "dropBack":
        drops.send_back(home, drop, "owner", n or 0, str(d.get("reason") or ""))
    elif name == "dropClose":
        drops.close(home, drop, "owner", str(d.get("reason") or ""))
    else:
        return commands.release(hall, drop, n)
    return Done(f"{drop} is changed.", drop)


def do(hall: Hall, d: Json) -> Json:
    """One request of the page, the same way as a command, with the same rules (P4)."""
    name = str(d.get("command"))
    if name == "read":
        done = read_place(hall, str(d.get("place")))
    elif name == "task":
        done = do_task(hall, d)
    elif name in ("drop", "dropSay", "dropDraft", "dropRelease", "dropBack", "dropClose"):
        done = do_drop(hall, name, d)
    elif name in DO:
        command, made = DO[name]
        args = made({k: ("yes" if v else "no") if isinstance(v, bool) and name == "set" else v for k, v in d.items()})
        args.options["file"] = args.options.pop("files", None) or []
        if any(not isinstance(f, dict) for f in args.options["file"]):
            args.options["file"] = [known_file(hall, f) for f in args.options["file"]]
        args.options["yes"] = bool(args.options.pop("sure", False))
        done = commands.run(hall, command, args)
    else:
        raise LookupError
    if name == "invite":
        return {"ok": True, "id": done.id, "text": "The invitation is ready.", "invitation": done.text}
    if done.code == 2:
        raise gitio.Offline(done.text)
    return {"ok": True, "id": done.id, "text": gitio.scrub(done.text, hall.env)}


def known_file(hall: Hall, item: Any) -> Json:
    """A file that was uploaded before, by its id alone."""
    if isinstance(item, dict):
        return item
    found = hall.get(f"file {item}")
    if not isinstance(found, dict):
        raise Refused("This file is not known.", "upload it again")
    return found


def read_place(hall: Hall, place: str) -> Done:
    upto: dict[str, int] = {}
    ids: list[str] = []
    for e in hall.load().unread("owner"):
        if e.place == place:
            writer, number = e.ids[0].rsplit(":", 1)
            upto[writer] = max(upto.get(writer, 0), int(number))
            ids += e.ids[1:]
    if upto:
        hall.append("read", place=place, upto=upto, ids=ids)
    return Done(f"{place} is read.")


# --- the server


class Watcher:
    """Fetches and pushes for the owner, and tells every open page what has changed."""

    def __init__(self, env: Env) -> None:
        self.env, self.change = env, threading.Condition()
        self.number, self.events = 0, list[Json]()
        self.seen: set[str] = set()
        self.seats: list[Json] = []
        self.mark = drops.mark(env.home)
        self.streams: list[tuple[list[Json], socket.socket]] = []
        self.ringing = threading.Lock()
        self.phones = Phones(env.home, self.wake)
        self.desk = Desk(env.home, self.note)

    def hall(self) -> Hall:
        hall = Hall(self.env, "owner")
        if not hall.writer:
            hall.begin()
        return hall

    def wake(self) -> None:
        """Open streams look again if they are still allowed."""
        with self.change:
            self.change.notify_all()

    def note(self, text: str) -> None:
        hall = self.hall()
        keeper.note(hall, text)
        hall.close()

    def look(self) -> None:
        """Compares with the last look, and tells the pages."""
        hall = self.hall()
        try:
            state = hall.load()
            bodies = [*hall.base.execute("SELECT id, body FROM events"), *hall.outbox.execute("SELECT writer||':'||n, body FROM events WHERE writer=?", (hall.writer,))]
            fresh = [json.loads(body) for name, body in bodies if name not in self.seen]
            what = {WHAT[e["kind"]] for e in fresh if e["kind"] in WHAT} | {f"place:{x.place}" for x in state.entries if any(i not in self.seen for i in x.ids)}
            seats = [{k: v for k, v in s.items() if k not in ("last", "savedAt")} for s in seats_json(hall, state)]
            mark = drops.mark(hall.home)
            if mark != self.mark:
                what.add("drops")
                self.mark = mark
            if seats != self.seats:
                what.add("seats")
            with self.change:
                self.seen |= {name for name, _ in bodies}
                self.seats = seats
                if what:
                    self.number += 1
                    self.events = [*self.events[-50:], {"number": self.number, "clock": state.clock, "what": sorted(what)}]
                    self.change.notify_all()
            with self.ringing:
                self.desk.ring(state, self.to_page)
        finally:
            hall.close()

    def to_page(self, ring: Json) -> bool:
        """Gives a ring to the page that was opened last, so that two open pages do not ring both."""
        with self.change:
            living = [rings for rings, line in self.streams if not is_closed(line)]
            if not living:
                return False
            living[-1].append(ring)
            self.change.notify_all()
            return True

    def run(self) -> None:
        pushed = 0.0
        while True:
            hall = self.hall()
            try:
                if hall.sync(30):
                    system.duties(hall)
                    if hall.waiting() and time.time() - pushed > hall.load().seconds("saveSeconds") / 2:
                        pushed = time.time()
                        hall.push(timeout=60)
                    for name, kind in hall.outbox.execute("SELECT id, kind FROM jobs WHERE open=1 AND seat='owner'").fetchall():
                        keeper.start(hall.home, "_job", "owner", kind, name)
            except gitio.Offline:
                pass
            except Exception as error:  # noqa: BLE001  (the page must live on)
                keeper.note(hall, f"page: {type(error).__name__}: {error}")
            finally:
                hall.close()
            self.look()
            time.sleep(keeper.FETCH if SPEED > 1 else 15)


def is_closed(line: socket.socket) -> bool:
    """Has the page on the other side gone? A closed line can be read, and nothing comes."""
    try:
        return bool(select.select([line], [], [], 0)[0]) and not line.recv(1, socket.MSG_PEEK)
    except (OSError, ValueError):
        return True


class Handler(BaseHTTPRequestHandler):
    key = ""
    phone = False
    given = ""
    watcher: Watcher
    protocol_version = "HTTP/1.1"
    server_version = "CROSSROADS"
    sys_version = ""

    def log_message(self, format: str, *args: Any) -> None:
        """Nothing: an address can hold the key."""

    def answer(self, code: int, body: bytes, kind: str = "application/json; charset=utf-8", **heads: str) -> None:
        self.send_response(code)
        for name, value in {"Content-Type": kind, "Content-Length": str(len(body)), "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", **{k.replace("_", "-"): v for k, v in heads.items()}}.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def json(self, code: int, body: Json) -> None:
        self.answer(code, json.dumps(body, ensure_ascii=False).encode())

    def allowed(self, query: dict[str, list[str]], open_file: bool) -> bool:
        """Only the own page with the key of this start (P2)."""
        port = self.server.server_port  # type: ignore[attr-defined]
        hosts = (self.watcher.phones.host,) if self.phone else (f"127.0.0.1:{port}", f"localhost:{port}")
        if self.phone and not is_private(str(self.client_address[0])):
            return False
        origin = self.headers.get("Origin")
        if self.headers.get("Host") not in hosts or origin and origin not in [f"http://{h}" for h in hosts]:
            return False
        given = self.given = self.headers.get("X-Crossroads-Key") or (query.get("key") or [""])[0]
        if self.phone:
            return open_file or self.watcher.phones.knows(given)
        return open_file or secrets.compare_digest(given.encode(), self.key.encode())

    def serve(self, work: Callable[[str, dict[str, list[str]]], None]) -> None:
        """Checks the door, does the work, and turns every refusal into the right code."""
        parts = urlsplit(self.path)
        path, query = unquote(parts.path), parse_qs(parts.query)
        size = self.headers.get("Content-Length") or "0"
        length = int(size) if size.isdigit() else 0
        pairs = self.phone and self.command == "POST" and path == "/api/pair" and length < 2000
        if not self.allowed(query, pairs or self.command == "GET" and not path.startswith("/api")):
            self.close_connection = True
            self.rfile.read(min(length, 2**20))  # An answer before the end of the question would be lost on Windows.
            self.json(403, {"ok": False, "why": "The key of this start is missing.", "do": "open the page again with start"})
            return
        if length > 20 * 2**20 + 1000:
            self.close_connection = True
            self.json(400, {"ok": False, "why": "This is larger than 20 MB.", "do": "send a smaller one"})
            return
        self.body = self.rfile.read(length) if length else b""
        try:
            work(path, query)
        except (Refused, Gone) as error:
            self.json(400, {"ok": False, "why": gitio.scrub(error.why, self.watcher.env), "do": error.do})
        except LookupError:
            self.json(404, {"ok": False, "why": "This is not known.", "do": "load the page again"})
        except gitio.Offline as error:
            self.json(503, {"ok": False, "why": f"The remote was not reached. The text is kept. {gitio.scrub(str(error), self.watcher.env)[:300]}", "do": "nothing: it goes out by itself"})
        except (ValueError, TypeError, AttributeError, gitio.GitError) as error:
            self.json(400, {"ok": False, "why": gitio.scrub(f"This request cannot be read: {error}", self.watcher.env)[:500], "do": "look at build/api.md"})

    def do_GET(self) -> None:
        self.serve(self.get)

    def do_POST(self) -> None:
        self.serve(self.post)

    def get(self, path: str, query: dict[str, list[str]]) -> None:
        if not path.startswith("/api/"):
            self.page_file(path)
            return
        if path == "/api/stream":
            self.stream()
            return
        if path == "/api/phones":
            if self.only_here():
                self.json(200, self.watcher.phones.json())
            return
        hall = self.watcher.hall()
        try:
            part = path.split("/", 3)[2:]
            name = part[1] if len(part) > 1 else ""
            one = {k: v[0] for k, v in query.items()}
            before, limit = int(one.get("before") or 2**62), max(1, min(500, int(one.get("limit") or 50)))
            if part[0] == "state":
                self.json(200, state_json(hall))
            elif part[0] == "place":
                self.json(200, place_json(hall, name, before, limit))
            elif part[0] == "about":
                self.json(200, messages_json(hall.load().about(path.split("/", 3)[3] if name else ""), before, limit))
            elif part[0] == "search":
                self.json(200, search(hall.load(), one.get("q", ""), one.get("by"), max(1, min(500, int(one.get("limit") or 60)))))
            elif part[0] == "drops":
                self.json(200, drops_json(hall))
            elif part[0] == "drop":
                self.json(200, drop_json(hall, name))
            elif part[0] == "stats":
                self.json(200, stats.stats(hall, one))
            elif part[0] == "thing":
                self.json(200, thing_json(hall, name))
            elif part[0] == "diff":
                if name not in hall.load().deliveries:
                    raise LookupError
                text, cut = view.diff(hall, hall.load(), name, one.get("file"), 500000)
                self.json(200, {"ok": True, "text": text, **({"cut": True} if cut else {})})
            elif part[0] == "file":
                self.file(hall, name, one.get("name") or "file")
            else:
                raise LookupError
        finally:
            hall.close()

    def only_here(self) -> bool:
        """What only the computer itself can do, and no phone."""
        if self.phone:
            self.json(403, {"ok": False, "why": "Only the page on the computer can do this.", "do": "go to the computer"})
        return not self.phone

    def pair(self) -> None:
        asked = json.loads(self.body or b"{}")
        key = self.watcher.phones.pair(str(asked.get("code")), str(asked.get("name") or ""))
        self.json(200 if key else 403, {"ok": True, "key": key} if key else {"ok": False, "why": "This code is wrong or too old.", "do": "make a new code on the computer"})

    def do_phone(self, asked: Json) -> None:
        phones = self.watcher.phones
        if asked["command"] == "phoneCode":
            self.json(200, phones.new_code())
            return
        if asked["command"] == "phone":
            phones.switch(bool(asked.get("on")), type("PhoneDoor", (type(self),), {"phone": True, "key": ""}))
        else:
            phones.take_away(str(asked.get("id")))
        self.json(200, {**phones.json(), "text": "The network itself is not encrypted. Use it only in a network that you trust."})

    def post(self, path: str, query: dict[str, list[str]]) -> None:
        if self.phone and path == "/api/pair":
            self.pair()
            return
        hall = self.watcher.hall()
        try:
            if path == "/api/upload":
                given = (query.get("name") or ["file"])[0]
                made = drops.keep_file(hall.home, self.body, given) if query.get("for") == ["drop"] else hall.attach(self.body, given)
                self.json(200, {"ok": True, **made})
            elif path == "/api/seen":
                self.watcher.desk.seen(bool(json.loads(self.body or b"{}").get("seen")))
                self.json(200, {"ok": True})
            elif path == "/api/do":
                asked = json.loads(self.body or b"{}")
                if not isinstance(asked, dict):
                    raise ValueError("no object")
                if asked.get("command") in ("phone", "phoneCode", "phoneOff"):
                    if self.only_here():
                        self.do_phone(asked)
                    return
                answer = do(hall, asked)
                self.json(200, answer)
                threading.Thread(target=self.watcher.look, daemon=True).start()
            else:
                raise LookupError
        finally:
            hall.close()

    def page_file(self, path: str) -> None:
        """Files below page/, and no path leads out of there (P3)."""
        name = "index.html" if path == "/" else path.removeprefix("/page/").removeprefix("/")
        file = (PAGE / name).resolve()
        if "\0" in name or not file.is_relative_to(PAGE.resolve()) or not file.is_file():
            self.answer(404, b"There is no such file.", "text/plain; charset=utf-8")
            return
        kind = {".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css", ".html": "text/html", ".svg": "image/svg+xml"}.get(file.suffix.lower()) or mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        self.answer(200, file.read_bytes(), kind + ("; charset=utf-8" if kind.startswith("text/") else ""))

    def file(self, hall: Hall, sha: str, name: str) -> None:
        data = hall.attached(sha) if re.fullmatch(r"[0-9a-f]{64}", sha) else None
        own = drops.file_path(hall.home, sha) if data is None else None
        if own:
            data = own.read_bytes()
        if data is None:
            raise LookupError
        self.answer(200, data, "application/octet-stream", Content_Disposition=f"attachment; filename*=UTF-8''{quote(Path(name).name)}")

    def taken_away(self) -> bool:
        return self.phone and not self.watcher.phones.knows(self.given)

    def stream(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        watcher, last, rings = self.watcher, self.watcher.number, list[Json]()
        with watcher.change:
            watcher.streams.append((rings, self.connection))
        try:
            self.wfile.write(b": ping\n\n")
            self.wfile.flush()
            while True:
                with watcher.change:
                    watcher.change.wait_for(lambda: watcher.number > last or bool(rings) or self.taken_away(), 15)
                    if self.taken_away():
                        return
                    fresh = [e for e in watcher.events if e["number"] > last]
                    last, loud = watcher.number, list(rings)
                    rings.clear()
                for e in fresh:
                    self.wfile.write(f"event: change\ndata: {json.dumps({'clock': e['clock'], 'what': e['what']})}\n\n".encode())
                for r in loud:
                    self.wfile.write(f"event: ring\ndata: {json.dumps(r)}\n\n".encode())
                if not fresh and not loud:
                    self.wfile.write(b": ping\n\n")
                self.wfile.flush()
        except OSError:
            return
        finally:
            with watcher.change:
                watcher.streams = [s for s in watcher.streams if s[0] is not rings]


def doors(env: Env, port: int) -> tuple[Listener, Watcher, str]:
    """The listener on this computer alone, and the one for the phone when the owner has switched it on (P1)."""
    if env.role != "master":
        raise Refused("The page is only for the computer of the master and the owner.", "card")
    key, watcher = secrets.token_hex(16), Watcher(env)
    watcher.hall().close()
    made = type("Door", (Handler,), {"key": key, "watcher": watcher})
    try:
        server = Listener(("127.0.0.1", port), made)
    except OSError:
        server = Listener(("127.0.0.1", 0), made)
    if watcher.phones.kept["on"]:
        try:
            watcher.phones.switch(True, type("PhoneDoor", (made,), {"phone": True, "key": ""}))
        except Refused as error:
            print(f"The phone cannot be reached now: {error.why}", flush=True)
    return server, watcher, key


def serve(env: Env, port: int, show: bool = True) -> None:
    """Starts the server, and opens the browser."""
    server, watcher, key = doors(env, port)
    address = f"http://127.0.0.1:{server.server_address[1]}/#key={key}"
    watcher.desk.begin(address)
    threading.Thread(target=watcher.run, daemon=True).start()
    print(f"The page is open at {address}\nThis window must stay open. End it with Ctrl+C.", flush=True)
    if show and os.environ.get("CROSSROADS_BROWSER") != "off":
        webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("The page is closed.")
