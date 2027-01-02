"""The state out of the events. The same events give the same state, in whatever order they came in."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable

from .settings import DEFAULTS, SPEED, Value, unstamp

Event = dict[str, Any]
OPEN_PLACES = ("notices", "news", "general", "questions")
KNOWN_VERSION = 1
LEADS = ("master", "owner")
# Who can write an event of this kind. What is not named here, everybody can write.
ONLY_LEADS = ("topic", "task", "notice", "setting", "seat", "overruled")
SYSTEM_KINDS = ("message", "released", "proposal", "gave", "taskState", "meeting", "refused")


@dataclass
class Milestone:
    n: str
    text: str
    under: str | None = None
    state: str = "open"
    by: str | None = None
    at: str | None = None
    sentence: str | None = None
    commit: str | None = None
    clock: int = 0
    waits: str | None = None


@dataclass
class Holder:
    seat: str
    writer: str
    slot: int
    receipt: str
    since: str


@dataclass
class Task:
    task: str
    topic: str
    title: str
    goal: str
    files: list[str]
    proof: str
    minutes: int
    agents: int = 1
    waits_for: str | None = None
    free: bool = True
    confirm: str = "agents"
    attached: list[dict[str, Any]] = field(default_factory=list)
    milestones: list[Milestone] = field(default_factory=list)
    state: str = "open"
    gone: bool = False  # Removed by the master or the owner: closed, and in no list any more
    reason: str = ""
    holders: list[Holder] = field(default_factory=list)
    used: float = 0
    blocked: str | None = None
    reserved: str | None = None
    clock: int = 0
    made: str = ""
    claimed: str | None = None
    done: str | None = None
    workers: list[str] = field(default_factory=list)

    def find(self, n: str) -> Milestone | None:
        return next((m for m in self.milestones if m.n == n), None)

    def left(self) -> list[Milestone]:
        """The milestones that somebody must still do. One with steps below it is done by its steps."""
        parents = {m.under for m in self.milestones if m.state != "dropped"}
        return [m for m in self.milestones if m.state in ("open", "wait") and m.n not in parents]


@dataclass
class Receipt:
    receipt: str
    task: str
    seat: str
    writer: str
    state: str = "live"
    took: str | None = None
    reason: str = ""
    asked: bool = False
    at: str = ""


@dataclass
class Question:
    question: str
    by: str
    to: str
    text: str
    pick: str
    blocked: str
    task: str | None
    milestone: str | None
    at: str
    clock: int
    files: list[dict[str, Any]] = field(default_factory=list)
    state: str = "open"
    decision: str | None = None
    answers: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class Delivery:
    delivery: str
    task: str
    by: str
    commit: str
    base: str
    at: str
    clock: int
    state: str = "proving"
    proof: dict[str, Any] | None = None
    files: list[dict[str, Any]] = field(default_factory=list)
    confirmed: list[dict[str, Any]] = field(default_factory=list)
    merged: str | None = None
    reason: str = ""
    decided: str | None = None


@dataclass
class Entry:
    """One thing that stands in a place and can be read."""
    ids: list[str]
    clock: int
    at: str
    by: str
    role: str
    kind: str
    place: str
    text: str
    to: tuple[str, ...] = ()
    label: str | None = None
    files: list[dict[str, Any]] = field(default_factory=list)
    about: str | None = None
    name: str | None = None
    gone: bool = False


def order(event: Event) -> tuple[int, str, int]:
    writer, number = str(event["id"]).rsplit(":", 1)
    return int(event["clock"]), writer, int(number)


def named(seat: str, names: Iterable[str]) -> bool:
    """`*` is everybody, and `agents` is everybody without the game master and the owner."""
    return seat in names or "*" in names or "agents" in names and seat not in LEADS


def seat_of(writer: str) -> str:
    return writer.rsplit("-", 1)[0]


def honest(event: Event) -> bool:
    """Nobody can write in the name of somebody above: the name of the log decides who speaks (S8)."""
    seat, role, kind = seat_of(str(event["id"]).rsplit(":", 1)[0]), event.get("as"), event["kind"]
    if role == "system":
        return bool(event.get("key")) and kind in SYSTEM_KINDS
    if event.get("by") != seat or role != (seat if seat in LEADS else "agent"):
        return False
    return role in LEADS or not (kind in ONLY_LEADS or kind == "meeting" or kind == "taskState" or kind == "news" and event.get("state") != "asked")


class State:
    def __init__(self) -> None:
        self.settings: dict[str, Value] = dict(DEFAULTS)
        self.seats: dict[str, str] = {}
        self.writers: dict[str, dict[str, Any]] = {}
        self.topics: dict[str, dict[str, str]] = {}
        self.tasks: dict[str, Task] = {}
        self.questions: dict[str, Question] = {}
        self.deliveries: dict[str, Delivery] = {}
        self.news: dict[str, dict[str, Any]] = {}
        self.receipts: dict[str, Receipt] = {}
        self.proposals: dict[str, dict[str, Any]] = {}
        self.entries: list[Entry] = []
        self.marks: dict[tuple[str, str], dict[str, int]] = {}
        self.single: dict[str, set[str]] = {}
        self.keys: dict[str, Entry | None] = {}
        self.names: set[str] = set()
        self.notice_times: list[str] = []
        self.meeting: dict[str, Any] | None = None
        self.rooms: dict[str, dict[str, Any]] = {}  # Meetings of some seats, each one with a place of its own
        self.newer = 0
        self.clock = 0

    # --- settings

    def number(self, name: str) -> int:
        return int(self.settings[name])

    def seconds(self, name: str) -> float:
        """The length of a setting in seconds, shorter when a test wants it."""
        return self.number(name) * (1 if name.endswith("Seconds") else 60) / SPEED

    # --- adding events

    def add(self, event: Event) -> None:
        self.clock = max(self.clock, int(event["clock"]))
        handler = getattr(self, "on_" + str(event["kind"]), None)
        if handler is None or int(event.get("v", 1)) > KNOWN_VERSION:
            self.newer += 1
            self.entry(event, "general", f"[{event['kind']}] needs a newer version of CROSSROADS", kind="system")
            return
        if not honest(event):
            return
        key = event.get("key")
        if key:
            if key in self.keys:
                first = self.keys[key]
                if first:
                    first.ids.append(event["id"])
                return
            self.keys[key] = None
        before = len(self.entries)
        try:
            handler(event)
        except (KeyError, TypeError, ValueError, AttributeError):
            return
        if key and len(self.entries) > before:
            self.keys[key] = self.entries[-1]

    def entry(self, e: Event, place: str, text: str, *, to: Iterable[str] = (), kind: str | None = None, about: str | None = None, name: str | None = None) -> Entry:
        role = str(e.get("as"))
        made = Entry([e["id"]], int(e["clock"]), str(e.get("at")), "SYSTEM" if role == "system" else str(e.get("by")), role, kind or ("system" if role == "system" else "message"), place, text,
                     tuple(dict.fromkeys(t for t in to if t)), e.get("label"), list(e.get("files") or []) if e["kind"] in ("message", "question", "answer", "notice") else [], about, name)
        self.entries.append(made)
        if name:
            self.names.add(name)
        return made

    def on_joined(self, e: Event) -> None:
        self.writers[e["id"].rsplit(":", 1)[0]] = {"seat": e["by"], "computer": e.get("computer", {}), "at": e["at"]}

    def on_left(self, e: Event) -> None:
        pass

    def on_seat(self, e: Event) -> None:
        if e["state"] == "removed":
            self.seats.pop(e["seat"], None)
        else:
            self.seats[e["seat"]] = e["state"]

    def on_setting(self, e: Event) -> None:
        if e["name"] in DEFAULTS and type(e["value"]) is type(DEFAULTS[e["name"]]):
            self.settings[e["name"]] = e["value"]

    def on_topic(self, e: Event) -> None:
        old = self.topics.get(e["topic"], {"title": ""})
        self.topics[e["topic"]] = {"topic": e["topic"], "title": e.get("title") or old["title"], "state": e.get("state", "open"), "about": old.get("about", "") if e.get("about") is None else str(e["about"])}

    def on_task(self, e: Event) -> None:
        task = self.tasks.get(e["task"])
        fields = {"topic": e["topic"], "title": e["title"], "goal": e["goal"], "files": list(e["files"]), "proof": e["proof"], "minutes": int(e["minutes"]), "agents": int(e["agents"]),
                  "waits_for": e.get("waitsFor"), "free": bool(e["freeMilestones"]), "confirm": e["confirm"], "attached": list(e.get("attached") or [])}
        if task is None:
            task = self.tasks[e["task"]] = Task(e["task"], clock=int(e["clock"]), made=e["at"], **fields)
            for m in e.get("milestones") or []:
                task.milestones.append(Milestone(str(m["n"]), m["text"], m.get("under")))
            return
        for name, value in fields.items():
            setattr(task, name, value)
        self.entry(e, task.task, f"The task \"{task.title}\" was changed. Look at it: look {task.task}", to=self.people(task))

    def people(self, task: Task) -> list[str]:
        return [h.seat for h in task.holders]

    def on_taskState(self, e: Event) -> None:
        task = self.tasks[e["task"]]
        if e.get("state") == "removed":
            task.state, task.gone = "done", True
            self.let_go(task, e["at"])
            return
        if e.get("minutes"):
            task.minutes = int(e["minutes"])
            self.entry(e, task.task, f"\"{task.title}\" has {task.minutes} minutes now.", to=self.people(task), kind="system")
        if e.get("state") and task.state != "done":
            task.state, task.reason = e["state"], e.get("reason") or ""
            words = {"hold": f"\"{task.title}\" is on hold: {task.reason} Your work is saved. Do not go on with it.", "open": f"\"{task.title}\" goes on.", "done": f"\"{task.title}\" is closed: {task.reason}"}
            self.entry(e, task.task, words[task.state], to=self.people(task), kind="system")
            if task.state == "done":
                task.done = e["at"]
                self.let_go(task, e["at"])

    def on_claimed(self, e: Event) -> None:
        task, writer = self.tasks[e["task"]], e["id"].rsplit(":", 1)[0]
        if task.state == "done" or len(task.holders) >= task.agents or any(h.slot == e["slot"] or h.seat == e["by"] for h in task.holders):
            return
        if any(h.seat == e["by"] for t in self.tasks.values() for h in t.holders):
            return
        task.holders.append(Holder(e["by"], writer, e["slot"], e["receipt"], e["at"]))
        task.reserved, task.claimed = None, task.claimed or e["at"]
        task.workers = [*dict.fromkeys([*task.workers, e["by"]])]
        self.receipts[e["receipt"]] = Receipt(e["receipt"], task.task, e["by"], writer, took=e.get("took"), at=e["at"])
        if e.get("took") in self.receipts:
            self.receipts[e["took"]].state = "taken"

    def drop_holder(self, task: Task, holder: Holder, at: str) -> None:
        task.holders.remove(holder)
        task.used += max(0.0, unstamp(at) - unstamp(holder.since))

    def let_go(self, task: Task, at: str) -> None:
        for holder in list(task.holders):
            self.drop_holder(task, holder, at)
            self.receipts[holder.receipt].state = "done"

    def on_released(self, e: Event) -> None:
        task, receipt = self.tasks[e["task"]], self.receipts[e["receipt"]]
        holder = next((h for h in task.holders if h.receipt == e["receipt"]), None)
        if holder is None:
            return
        if e["as"] == "agent" and holder.seat != e["by"]:
            return
        self.drop_holder(task, holder, e["at"])
        receipt.state, receipt.reason = "done" if e.get("empty") else "open", e.get("reason") or ""
        for m in task.milestones:
            if m.by == holder.seat and m.state == "open":
                m.by = None
        if e["as"] in LEADS:
            self.entry(e, task.task, f"{e['by']} took \"{task.title}\" from you. Your work is saved as {receipt.receipt}. Look at the free tasks: tasks", to=[holder.seat], kind="system")

    def on_saved(self, e: Event) -> None:
        self.receipts[e["receipt"]].asked = True

    def on_sorted(self, e: Event) -> None:
        receipt = self.receipts[e["receipt"]]
        receipt.asked = False
        if receipt.state != "live":
            receipt.state = {"take": "taken", "drop": "dropped", "later": "later"}[e["word"]]

    def on_milestone(self, e: Event) -> None:
        task, state, n = self.tasks[e["task"]], e["state"], str(e.get("n") or "")
        old = task.find(n)
        if e.get("new"):
            self.new_milestone(task, e, n)
            return
        if old is None or old.state == "done" or state == "dropped" and old.state == "dropped":
            return
        if state == "text":
            old.text = e["text"]
            return
        old.state = state
        if state == "done":
            old.by, old.at, old.sentence, old.commit, old.clock = e["by"], e["at"], e.get("sentence"), e.get("commit"), int(e["clock"])
            self.close_parents(task, old, e)

    def new_milestone(self, task: Task, e: Event, n: str) -> None:
        under = e.get("under")
        if under and task.find(under) is None:
            return
        while not n or task.find(n):
            n = next_number(task, under)
        made, before = Milestone(n, e["text"], under), e.get("before")
        place = next((i for i, m in enumerate(task.milestones) if m.n == before), len(task.milestones))
        task.milestones.insert(place, made)

    def close_parents(self, task: Task, child: Milestone, e: Event) -> None:
        parent = task.find(child.under) if child.under else None
        if parent and parent.state != "done" and all(m.state in ("done", "dropped") for m in task.milestones if m.under == parent.n):
            parent.state, parent.by, parent.at, parent.sentence, parent.commit, parent.clock = "done", e["by"], e["at"], "all its steps are done", child.commit, int(e["clock"])
            self.close_parents(task, parent, e)

    def on_message(self, e: Event) -> None:
        self.entry(e, e["place"], e["text"], to=e.get("to") or [], about=e.get("about"), name=e.get("message"))

    def on_read(self, e: Event) -> None:
        mark = self.marks.setdefault((e["by"], e["place"]), {})
        for writer, number in (e.get("upto") or {}).items():
            mark[writer] = max(mark.get(writer, 0), int(number))
        self.single.setdefault(e["by"], set()).update(f"{e['place']} {i}" for i in e.get("ids") or [])

    def on_question(self, e: Event) -> None:
        if e["question"] in self.questions:
            return
        task = self.tasks.get(e.get("task") or "")
        q = Question(e["question"], e["by"], e.get("to") or "master", e["text"], e["pick"], e["blocked"], e.get("task"), e.get("milestone"), e["at"], int(e["clock"]), list(e.get("files") or []))
        self.questions[q.question] = q
        if task and q.blocked == "task":
            task.blocked = q.question
        milestone = task.find(q.milestone) if task and q.milestone else None
        if milestone and q.blocked == "milestone" and milestone.state == "open":
            milestone.state, milestone.waits = "wait", q.question
        self.entry(e, "questions", f"{q.text} (pick: {q.pick}; blocked: {q.blocked})", to=[q.to], about=q.question, name=q.question)

    def on_answer(self, e: Event) -> None:
        q = self.questions[e["question"]]
        decides = e["as"] in LEADS
        if q.state == "decided" and decides:
            return
        decision = e.get("decision") if decides else None
        q.answers.append({"by": e["by"], "at": e["at"], "text": e.get("text") or "", "decision": decision})
        self.settle(q, e, decision, "decided" if decides else "answered" if q.state == "open" else q.state)
        words = {"yes": "YES, take your pick. ", "no": "NO, not your pick. "}.get(decision or "", "")
        self.entry(e, "questions", f"{words}{e.get('text') or ''}".strip(), to=[q.by], kind="answer", about=q.question)

    def settle(self, q: Question, e: Event, decision: str | None, state: str) -> None:
        q.state, q.decision = state, decision
        task = self.tasks.get(q.task or "")
        if state == "decided" or e["by"] == q.to:
            if task and task.blocked == q.question:
                task.blocked = None
            for m in task.milestones if task else []:
                if m.waits == q.question and m.state == "wait":
                    m.state, m.waits = "open", None
        if decision == "no":
            for d in self.deliveries.values():
                if d.task == q.task and d.by == q.by and d.state in ("proving", "waits", "merging"):
                    d.state, d.reason, d.decided = "refused", f"the pick of {q.question} got a no", e["at"]

    def on_proposal(self, e: Event) -> None:
        task = self.tasks[e["task"]]
        self.proposals[f"{task.task}:{e['to']}"] = {"task": task.task, "from": e["from"], "to": e["to"], "milestones": e["milestones"], "at": e["at"], "key": e.get("key"), "state": "open"}
        self.entry(e, task.task, e["text"], to=[e["from"], e["to"]], kind="proposal")

    def on_gave(self, e: Event) -> None:
        task, given = self.tasks[e["task"]], []
        if e["as"] == "agent" and e["by"] not in self.people(task):
            return
        proposal = self.proposals.get(f"{task.task}:{e['to']}")
        if e["as"] == "system" and (not proposal or proposal["state"] != "open"):
            return
        if proposal:
            proposal["state"] = "gave"
        for n in e.get("milestones") or []:
            m = task.find(str(n))
            if m and m.state == "open":
                m.by = e["to"]
                given.append(m.n)
        if not given and e["as"] in LEADS:
            task.reserved = e["to"]
        what = f"The milestones {' '.join(given)} of" if given else "The task"
        self.entry(e, task.task, f"{what} \"{task.title}\" are for {e['to']} now. {e['to']}, do this now: claim {task.task}" if given else f"{what} \"{task.title}\" is for you. Do this now: claim {task.task}",
                   to=[e["to"], *self.people(task)], kind="proposal")

    def on_kept(self, e: Event) -> None:
        task = self.tasks[e["task"]]
        for p in self.proposals.values():
            if p["task"] == task.task and p["from"] == e["by"] and p["state"] == "open":
                p["state"] = "kept"
                self.entry(e, task.task, f"{e['by']} keeps the milestones: {e.get('reason') or ''} {p['to']}, do this now: tasks", to=[p["to"]], kind="proposal")

    def on_delivery(self, e: Event) -> None:
        d = self.deliveries.get(e["delivery"])
        if d is None:
            d = self.deliveries[e["delivery"]] = Delivery(e["delivery"], e["task"], e["by"], e["commit"], e["base"], e["at"], int(e["clock"]))
            for other in self.deliveries.values():
                if other is not d and other.task == d.task and other.by == d.by and other.state in ("proving", "waits"):
                    other.state, other.reason = "refused", f"{d.delivery} came after it"
        if d.by != e["by"] or d.commit != e["commit"] or d.state != "proving" or not e.get("proof"):
            return
        d.proof, d.files, d.state = e["proof"], list(e.get("files") or []), "waits"
        task = self.tasks[d.task]
        self.entry(e, d.task, f"{d.delivery} of {d.by} for \"{task.title}\" waits for a confirmation: look {d.delivery}", to=["master"] if task.confirm == "master" else [], kind="system", about=d.delivery)

    def on_confirmed(self, e: Event) -> None:
        d = self.deliveries[e["delivery"]]
        if d.state not in ("waits", "merging") or e["by"] == d.by:
            return
        if self.tasks[d.task].confirm == "master" and e["as"] not in LEADS:
            return
        d.confirmed.append({"by": e["by"], "at": e["at"], "decision": e["decision"], "sentence": e["sentence"]})
        d.state = "merging" if e["decision"] == "yes" else "refused"
        if e["decision"] != "yes":
            d.reason, d.decided = e["sentence"], e["at"]
            self.entry(e, d.task, f"{d.delivery} was not taken by {e['by']}: {e['sentence']} Do this now: repair it, step, deliver.", to=[d.by], about=d.delivery)

    def on_merged(self, e: Event) -> None:
        d = self.deliveries[e["delivery"]]
        if d.state == "merged":
            return
        d.state, d.merged, d.decided = "merged", e["commit"], e["at"]
        task = self.tasks[d.task]
        self.entry(e, d.task, f"{d.delivery} of {d.by} is in the main version.", to=[d.by], kind="system", about=d.delivery)
        if task.state != "done" and self.complete(task):
            task.state, task.done = "done", e["at"]
            self.let_go(task, e["at"])
            self.entry(e, "news", f"\"{task.title}\" is done.", kind="news", about=task.task).by = "SYSTEM"

    def complete(self, task: Task) -> bool:
        """Everything is done, and everything that was done is in the main version."""
        if task.left() or any(d.task == task.task and d.state in ("proving", "waits", "merging") for d in self.deliveries.values()):
            return False
        last: dict[str, int] = {}
        for d in self.deliveries.values():
            if d.task == task.task and d.state == "merged":
                last[d.by] = max(last.get(d.by, 0), d.clock)
        newest = max(last.values(), default=0)
        return all(m.clock <= last.get(m.by or "", newest) for m in task.milestones if m.state == "done")

    def on_refused(self, e: Event) -> None:
        d = self.deliveries[e["delivery"]]
        if d.state in ("merged", "refused"):
            return
        d.state, d.reason, d.decided = "refused", e["reason"], e["at"]
        self.entry(e, d.task, e.get("text") or f"{d.delivery} was not taken: {d.reason}", to=[d.by], kind="system", about=d.delivery)

    def on_news(self, e: Event) -> None:
        old = self.news.get(e["news"])
        if old is None:
            old = self.news[e["news"]] = {"id": e["news"], "text": e["text"], "state": "asked", "by": e["by"], "at": e["at"]}
        if e["state"] == "asked" or old["state"] != "asked":
            return
        old["state"] = e["state"]
        if e["state"] == "taken":
            self.entry(e, "news", old["text"], kind="news", name=old["id"])

    def on_notice(self, e: Event) -> None:
        if e["state"] == "gone":
            for old in self.entries:
                old.gone = old.gone or old.name == e["notice"]
            return
        if e["why"] in ("rule", "moved", "closed", "danger"):
            self.notice_times.append(e["at"])
            self.entry(e, "notices", e["text"], to=["*"], kind="notice", name=e["notice"]).label = e["why"]

    def on_meeting(self, e: Event) -> None:
        if e.get("room"):
            self.rooms[e["room"]] = {"about": e["about"], "until": e["until"], "at": e["at"], "with": list(e["members"])}
            self.entry(e, e["room"], e["text"], to=e["members"], kind="system", name=e["room"])
            return
        self.meeting = {"about": e["about"], "until": e["until"], "at": e["at"]}
        self.entry(e, "general", e["text"], to=["*"], kind="system")

    def on_overruled(self, e: Event) -> None:
        q, d = self.questions.get(e["what"]), self.deliveries.get(e["what"])
        to, place = ["master"], "general"
        if q:
            q.answers.append({"by": e["by"], "at": e["at"], "text": e["text"], "decision": None})
            self.settle(q, e, None, "decided")
            to, place = [q.by, "master"], "questions"
        elif d:
            to, place = [d.by, "master", *(c["by"] for c in d.confirmed)], d.task
            if d.state != "merged":
                d.state, d.reason, d.decided = "refused", e["text"], e["at"]
        elif e["what"] in self.tasks:
            to, place = [*self.people(self.tasks[e["what"]]), "master"], e["what"]
        self.entry(e, place, f"The owner decided otherwise about {e['what']}: {e['text']}", to=to, about=e["what"])

    # --- questions to the state

    def task_of(self, seat: str) -> Task | None:
        return next((t for t in self.tasks.values() if any(h.seat == seat for h in t.holders)), None)

    def holder(self, writer: str) -> tuple[Task, Holder] | None:
        return next(((t, h) for t in self.tasks.values() for h in t.holders if h.writer == writer), None)

    def sees(self, seat: str, e: Entry) -> bool:
        own = self.task_of(seat)
        return e.place in OPEN_PLACES or seat in LEADS or bool(own and own.task == e.place) or self.in_room(seat, e.place) or self.calls(seat, e) or self.finished(e.place) and seat in self.tasks[e.place].workers

    def finished(self, place: str) -> bool:
        """Is this the chat of a task that is done, closed or removed? Then it is in no list (M8)."""
        return place in self.tasks and self.tasks[place].state == "done"

    def in_room(self, seat: str, place: str) -> bool:
        return place in self.rooms and (seat in LEADS or named(seat, self.rooms[place]["with"]))

    def title_of(self, place: str) -> str:
        return self.tasks[place].title if place in self.tasks else str(self.rooms[place]["about"]) if place in self.rooms else place

    def calls(self, seat: str, e: Entry) -> bool:
        """Is this entry for this seat, and not only in a place that it reads?"""
        return named(seat, e.to)

    def is_read(self, seat: str, e: Entry) -> bool:
        mark, single = self.marks.get((seat, e.place), {}), self.single.get(seat, set())
        for i in e.ids:
            writer, number = i.rsplit(":", 1)
            if int(number) <= mark.get(writer, 0) or f"{e.place} {i}" in single:
                return True
        return False

    def unread(self, seat: str) -> list[Entry]:
        return [e for e in self.entries if not e.gone and (e.by != seat or e.role == "system") and self.sees(seat, e) and (self.calls(seat, e) or not self.finished(e.place)) and not self.is_read(seat, e)]

    def about(self, name: str) -> list[Entry]:
        """The talk about a topic, a task or a milestone (`T-7K2M/3`), and about everything below it."""
        task_name, _, n = name.partition("/")
        tasks = [t for t in self.tasks.values() if name in (t.topic, t.task) or t.task == task_name and n and t.find(n)]
        if not tasks and name not in self.topics:
            raise LookupError(name)

        def below(about: str | None) -> bool:
            return about is not None and (about == name or about.startswith(name + "." if n else name + "/"))
        if n:
            things = {q.question for q in self.questions.values() if q.task == task_name and q.milestone and (q.milestone == n or q.milestone.startswith(n + "."))}
            return [e for e in self.entries if below(e.about) or e.about in things]
        ids = {t.task for t in tasks}
        things = ids | {q.question for q in self.questions.values() if q.task in ids} | {d.delivery for d in self.deliveries.values() if d.task in ids}
        return [e for e in self.entries if e.place in ids or e.about in things or below(e.about) or (e.about or "").split("/")[0] in ids]

    def undecided(self, task: str) -> list[Question]:
        """The picks of this task that nobody has decided (Y6)."""
        return [q for q in self.questions.values() if q.task == task and q.state != "decided" and not (q.state == "answered" and q.to not in LEADS)]

    def open_receipts(self, task: str) -> list[Receipt]:
        return [r for r in self.receipts.values() if r.task == task and r.state in ("open", "later")]

    def to_sort(self, seat: str) -> list[Receipt]:
        return [r for r in self.receipts.values() if r.seat == seat and r.asked]


def next_number(task: Task, under: str | None) -> str:
    """The next free number on this level, such as 4 or 2.3."""
    used = [int(m.n.rsplit(".", 1)[-1]) for m in task.milestones if m.under == under]
    return (f"{under}." if under else "") + str(max(used, default=0) + 1)


def compute(events: Iterable[Event]) -> State:
    state, seen = State(), set()
    for event in sorted(events, key=order):
        if event["id"] not in seen:
            seen.add(event["id"])
            state.add(event)
    return state
