"""Every "allowed or not", without network and without files. A refusal says what is wrong and what to do."""
from __future__ import annotations

import re
from dataclasses import dataclass
from fnmatch import fnmatchcase
from typing import Any

from .settings import SPEED, WINDOWS, Refused
from .state import LEADS, Delivery, State, Task

LABELS = ("none", "found", "free", "stuck", "handover")
REASONS = ("rule", "moved", "closed", "danger")
ALWAYS = ("step", "save", "read", "card", "busy", "leave", "wait", "help", "check", "join")
WHILE_SORTING = ("card", "read", "sort", "save", "wait", "help", "check")
LEAD_ONLY = ("box", "topic", "change", "notice", "time", "split", "hold", "go", "free", "seat", "invite", "meeting", "remove", "set", "page", "task", "milestone", "overrule", "sendback")
AGENT_ONLY = ("claim", "back", "step", "busy", "ask", "keep", "update", "deliver")


@dataclass(frozen=True)
class Health:
    """How a seat stands, out of its sign of life."""
    state: str
    free: bool
    last: float = 0
    writer: str = ""
    doing: str = ""
    busy_until: float = 0
    busy_with: str = ""
    computer: str = ""
    saved_at: float = 0


def health(state: State, sign: dict[str, Any], seen: float, now: float, writers: int) -> Health:
    """Working, quiet or lost. `seen` is when this computer saw the sign change for the last time."""
    there, active, busy = float(sign["t"]), float(sign.get("active", sign["t"])), float(sign.get("busyUntil") or 0)
    silent = max(0.0, min(now - seen, now - there))
    rest = there + silent - max(active, min(busy, there + silent))
    lost_after = max(state.seconds("lostMinutes"), 3 * push_every(state, writers))
    lost = silent >= lost_after
    quiet = rest >= state.seconds("quietMinutes")
    free = lost and silent >= state.seconds("freeAfterLost") or rest >= state.seconds("freeAfterQuiet")
    return Health("lost" if lost else "quiet" if quiet else "working", free, max(active, there if not quiet else active), str(sign.get("writer", "")), str(sign.get("doing", "")),
                  busy, str(sign.get("busyWith", "")), str(sign.get("computer", "")), float(sign.get("savedAt") or 0))


def push_every(state: State, writers: int) -> float:
    return state.seconds("saveSeconds") * max(1.0, writers / 6)


def may_run(command: str, seat: str) -> None:
    if command in LEAD_ONLY and seat not in LEADS:
        raise Refused(f"Only the game master and the owner can use {command}.", 'ask "your question" --pick "your proposal" --blocked none')
    if command in AGENT_ONLY and seat in LEADS:
        raise Refused(f"{command} is only for agents. You lead.", "help")


def seat_name(name: str) -> str:
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]{0,11}", name) or name.lower() in (*LEADS, "system", "con", "prn", "aux", "nul") or re.fullmatch(r"(?i)(com|lpt)\d", name):
        raise Refused(f"{name!r} cannot be the name of a seat: 1 to 12 letters and digits, a letter first, and not master, owner or system.", "seat add C")
    return name


def can_join(state: State, seat: str, role: str, health_of: Health | None, free: list[str]) -> None:
    other = f"join {free[0]}" if free else "wait until the master offers a seat, then run: join"
    if seat == "master":
        if role != "master":
            raise Refused("The seat of the master is not for agents.", other)
    elif state.seats.get(seat) != "offered":
        raise Refused(f"There is no seat {seat} on offer.", other)
    if health_of and not health_of.free:
        raise Refused(f"The seat {seat} is taken ({health_of.state}).", other)


def in_list(path: str, patterns: list[str]) -> bool:
    def fold(text: str) -> str:
        return text.lower() if WINDOWS else text
    return any(fold(path) == fold(p) or fold(path).startswith(fold(p.rstrip("/")) + "/") or any(c in p for c in "*?[") and fnmatchcase(fold(path), fold(p)) for p in patterns)


def takes(state: State, task: Task, seat: str) -> str | None:
    """Why this seat cannot take this task now, or None. T3 is asked apart."""
    if task.state == "done":
        return "is done"
    if task.state == "hold":
        return f"is on hold: {task.reason}"
    if task.waits_for and state.tasks.get(task.waits_for) and state.tasks[task.waits_for].state != "done":
        return f"waits for {task.waits_for}"
    if task.blocked:
        return f"waits for the answer to {task.blocked}"
    if len(task.holders) >= task.agents:
        return "has all its agents"
    if task.reserved and task.reserved != seat:
        return f"is for {task.reserved}"
    return None


def claimable(state: State, seat: str) -> list[Task]:
    """What this seat can take now, the best one first. A second agent only when no task is without one, or when the master named this seat (T3)."""
    could = [t for t in state.tasks.values() if takes(state, t, seat) is None]
    alone = [t for t in could if not t.holders or t.reserved == seat]
    return sorted(alone or could, key=lambda t: (t.reserved != seat, not state.open_receipts(t.task), t.clock))


def can_claim(state: State, task_id: str, seat: str) -> Task:
    task, own = state.tasks.get(task_id), state.task_of(seat)
    if task is None:
        raise Refused(f"There is no task {task_id}.", "tasks")
    if own:
        raise Refused(f"You have a task already: {own.task} \"{own.title}\". One at a time.", 'finish it, or: back "reason"')
    why = takes(state, task, seat)
    if why:
        raise Refused(f"{task_id} {why}.", "tasks")
    if task not in claimable(state, seat):
        raise Refused(f"{task_id} has an agent already, and another task has none.", f"claim {claimable(state, seat)[0].task}")
    return task


def check_signs(text: str, state: State) -> None:
    limit = state.number("messageSigns")
    if len(text) > limit:
        raise Refused(f"The message has {len(text)} signs, and at most {limit} go through.", "make it shorter, or send it as a file: --file path")


def check_ask(text: str, pick: str | None, blocked: str | None) -> None:
    example = 'ask "the question" --pick "your own proposal" --blocked none'
    if not text.strip():
        raise Refused("The question is empty.", example)
    if not pick or not pick.strip():
        raise Refused("A question needs your own proposal.", example)
    if blocked not in ("none", "milestone", "task"):
        raise Refused("Say what is blocked: none, milestone or task.", example)


def check_notice(state: State, why: str | None, recent: int, sure: bool) -> None:
    if why not in REASONS:
        raise Refused("A notice needs one of four reasons: rule, moved, closed or danger. Everything else is an answer, a task or a message.", 'notice "..." --why rule')
    if recent >= state.number("noticesPerHour") and not sure:
        raise Refused(f"There were {recent} notices in the last hour. Each one stops everybody until it is read, and a hall with many notices reads none.", "say general \"...\", or the same command with --yes")


def overlap(a: str, b: str) -> bool:
    return in_list(a, [b]) or in_list(b, [a])


def check_task(state: State, fields: dict[str, Any], own: str | None) -> None:
    """Each field is there (T7), and no open task has the same file (T4)."""
    names = {"title": "title", "topic": "topic", "goal": "goal and why", "files": "files", "proof": "proof", "minutes": "minutes", "agents": "agents", "confirm": "confirm"}
    for name, shown in names.items():
        if not fields.get(name):
            raise Refused(f"The field \"{shown}\" is empty.", "fill it in, then: post")
    if state.topics.get(fields["topic"], {}).get("state", "removed") == "removed":
        raise Refused(f"There is no topic {fields['topic']}.", 'topic "its title"')
    if fields["confirm"] not in ("agents", "master"):
        raise Refused("The field \"confirm\" is agents or master.", "change it, then: post")
    waits = fields.get("waitsFor")
    if waits and (waits not in state.tasks or waits == own):
        raise Refused(f"The field \"waits for\" names {waits}, and there is no such task.", "write nothing, or the name of a task")
    if not fields["freeMilestones"] and not fields.get("milestones") and not own:
        raise Refused("The field \"milestones\" is empty, and the agent cannot write its own.", "write milestones, or: free milestones: yes")
    for path in fields["files"]:
        if path.startswith(("/", "../")) or "/../" in path or re.match(r"[A-Za-z]:", path) or "\\" in path:
            raise Refused(f"The field \"files\" names {path}. Paths begin at the folder of the repository and use /.", "change it, then: post")
    for other in state.tasks.values():
        if other.task == own or other.state == "done" or waits == other.task or own and other.waits_for == own:
            continue
        both = next((p for p in fields["files"] if any(overlap(p, q) for q in other.files)), None)
        if both:
            raise Refused(f"{both} belongs to {other.task} \"{other.title}\" already.", f"take it out, or write: waits for: {other.task}")


def check_depth(task: Task, under: str | None) -> None:
    if under and task.find(under) is None:
        raise Refused(f"There is no milestone {under}.", f"look {task.task}")
    if under and under.count(".") >= 2:
        raise Refused("Milestones are at most three levels deep.", "step add \"...\" without --under")
    parent = task.find(under) if under else None
    if parent and parent.state == "done":
        raise Refused(f"The milestone {under} is done, and a finished one never changes.", "step add \"...\"")


def can_confirm(state: State, d: Delivery | None, seat: str, yes: bool, sentence: str, writers: set[str]) -> Delivery:
    if d is None:
        raise Refused("There is no such delivery.", "tasks")
    task = state.tasks[d.task]
    if d.state not in ("waits", "merging"):
        raise Refused(f"{d.delivery} does not wait for a confirmation. It is: {d.state}.", "tasks")
    if seat == d.by or seat in writers:
        raise Refused(f"You wrote a part of {d.delivery}. Somebody else must look at it.", "tasks")
    if task.confirm == "master" and seat not in LEADS:
        raise Refused(f"Only the master confirms {task.task}.", "tasks")
    if not state.settings["sameGroupMayConfirm"] and any(h.seat == seat for h in task.holders):
        raise Refused("Somebody of the same task cannot confirm here.", "tasks")
    if len(sentence.strip()) < (40 if yes else 10):
        raise Refused("Say what you looked at and what you saw, in at least 40 signs. A no needs its reason.", f"confirm {d.delivery} {'yes' if yes else 'no'} \"I read ... and ran ...\"")
    if yes:
        for q in state.undecided(d.task):
            raise Refused(f"{d.delivery} holds work with the pick of {q.question}, and nobody has decided it.", f"look {q.question}. It goes on when {q.to} has answered")
    return d


def hold_back(command: str, dirty_since: float, now: float, state: State) -> None:
    """After too long with changes and without a step, the next command waits (W7)."""
    if command not in ALWAYS and dirty_since and now - dirty_since > state.seconds("stepMinutes"):
        raise Refused(f"You have changes since {(now - dirty_since) * SPEED / 60:.0f} minutes, without a word about them.", 'step note "where you stand", or step <n> "what was done"')
