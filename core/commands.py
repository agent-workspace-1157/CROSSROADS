"""One function for each command. The page calls the same functions, so the same rules count for it (P4)."""
from __future__ import annotations

import json
import platform
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from . import bell, drops, gitio, keeper, rules, system, view, work
from .record import Gone, Hall
from .settings import SPEED, VERSION, Env, Refused, to_value, unstamp
from .state import LEADS, OPEN_PLACES, Milestone, State, Task, next_number


@dataclass
class Args:
    words: list[str]
    options: dict[str, Any] = field(default_factory=dict)

    def word(self, i: int, what: str, example: str) -> str:
        if len(self.words) <= i or not self.words[i].strip():
            raise Refused(f"Here is missing: {what}.", example)
        return self.words[i]

    def rest(self, i: int) -> str:
        return " ".join(self.words[i:])


@dataclass
class Done:
    text: str
    id: str = ""
    code: int = 0


KEPT = "The remote was not reached. Everything is kept, and goes out by itself when it can be reached."


def need(hall: Hall) -> State:
    """The newest state, or Offline."""
    if not hall.sync():
        raise gitio.Offline("the remote was not reached")
    if hall.get("gone"):
        raise Gone(hall.seat)
    return hall.load()


def sent(hall: Hall, text: str, name: str = "", *, now: bool = True) -> Done:
    """Pushes, when the command is one that does it at once. What cannot go out is kept."""
    ok = hall.send() if now else not hall.known("failed")
    return Done(text if ok else f"{text}\n{KEPT}", name, 0 if ok else 2)


def files_of(hall: Hall, a: Args) -> list[dict[str, Any]]:
    """Attached files: paths of a command, or ids of the page."""
    made = []
    for item in a.options.get("file") or []:
        if isinstance(item, dict):
            made.append({"file": str(item["file"]), "name": str(item["name"]), "size": int(item["size"])})
            continue
        path = Path(item)
        if not path.is_file():
            raise Refused(f"There is no file {item}.", "give the path of a file: --file path")
        made.append(hall.attach(path.read_bytes(), path.name))
    return made


def own_task(hall: Hall, state: State) -> Task:
    task = state.task_of(hall.seat)
    if task is None:
        raise Refused("You have no task.", "tasks")
    if not (work.folder_of(hall, task.task) / ".git").exists():
        raise Refused("The folder of your task is not on this computer.", f"claim {task.task}")
    return task


def get_task(state: State, name: str) -> Task:
    if name not in state.tasks:
        raise Refused(f"There is no task {name}.", "tasks --all")
    return state.tasks[name]


# --- seats


def c_join(hall: Hall, a: Args) -> Done:
    role, state = hall.env.role, need_or_first(hall)
    system.free_seats(hall)
    people, state = hall.people(state), hall.load()
    free = [s for s in sorted(state.seats) if state.seats[s] == "offered" and (s not in people or people[s].free)]
    seat = a.words[0] if a.words else "master" if role == "master" else ""
    if not seat:
        rows = [f"Free seats: {', '.join(free)}", f"Do this: join {free[0]}"] if free else ["No seat is free at this moment.", "Do this: ask the owner to offer one, then run: join"]
        return Done("\n".join(rows), code=0 if free else 1)
    if seat in hall.mine() and not hall.get("gone", seat):
        hall.seat = seat
        return Done(f"You have this seat already.\n{view.card(hall, state)}")
    rules.can_join(state, seat, role, people.get(seat), free)
    clone = gitio.git(["rev-parse", "--show-toplevel"], cwd=Path.cwd(), check=False).text
    if seat != "master" and (not clone or Path(clone).is_relative_to(hall.home)):
        raise Refused("You do not stand in a clone of the repository.", "go into the folder of the repository, then run: join " + seat)
    hall.seat = seat
    old = hall.refs("seat").get(seat)
    if not work.take_seat(hall, old[0] if old else "", {"system": platform.system(), "python": platform.python_version(), "version": VERSION}):
        hall.sync()
        raise Refused(f"Somebody else has just taken the seat {seat}.", "join")
    return settle(hall, state, clone)


def need_or_first(hall: Hall) -> State:
    if not hall.sync(30):
        raise gitio.Offline("the remote was not reached")
    return hall.load()


def settle(hall: Hall, state: State, clone: str) -> Done:
    """Everything after the seat was won: hooks, bell, keeper, and the old work."""
    seat = hall.seat
    hall.put(clone=str(Path(clone)) if clone else None)
    if seat != "master":
        work.hands_off(hall, Path(clone))
        bell.put_in_front(hall)
    hall.sync()
    system.free_seats(hall)
    keeper.wake(hall)
    rows = [system.text("welcome.md", seat=seat)]
    lost = [r for r in hall.load().receipts.values() if r.seat == seat and r.state == "open" and r.reason == "lost"]
    if lost and seat != "master":
        before = hall.refs("alive").get(lost[-1].writer)
        try:
            task, _ = work.claim(hall, lost[-1].task)
            minutes = system.minutes_since(float(before[1].get("active") or before[1]["t"])) if before else 0
            rows = [system.text("back.md", seat=seat, minutes=minutes, next=system.next_step(task, seat)), *left_out_note(hall)]
        except Refused as error:
            rows.append(f"Your old task was not taken again: {error.why}")
    state = hall.load()
    standing = [e for e in state.entries if e.place == "notices" and not e.gone and state.is_read(seat, e)][-5:]
    rows += ["Notices that hold:"] * bool(standing) + [view.entry(e) for e in standing]
    return Done("\n".join([*rows, view.card(hall, state)]), seat)


def left_out_note(hall: Hall) -> list[str]:
    left = (hall.get("saved") or {}).get("left")
    return [f"Left out of the saves, because of a key or the size: {', '.join(left)}"] if left else []


def c_leave(hall: Hall, a: Args) -> Done:
    clone = hall.get("clone")
    receipt = work.give_back(hall, "left")
    hall.append("left", writer=hall.writer)
    if not hall.send():
        raise gitio.Offline("leave needs the remote")
    found = hall.refs("seat").get(hall.seat)
    hall.take_away(f"seat/{hall.seat}", found[0] if found else str(hall.get("seatSha")))
    bell.take_out(hall)
    if clone and hall.seat != "master":
        work.hands_free(hall, Path(clone))
    hall.put(writer=None)
    return Done(f"You gave the seat {hall.seat} back." + (f" Your work is saved as {receipt}." if receipt else ""))


def c_card(hall: Hall, a: Args) -> Done:
    hall.sync()
    return Done(view.card(hall, hall.load()))


def c_hall(hall: Hall, a: Args) -> Done:
    hall.sync()
    return Done(view.hall_text(hall, hall.load()))


def c_busy(hall: Hall, a: Args) -> Done:
    example = 'busy 40 "the large test"'
    minutes = a.word(0, "the minutes", example)
    if not minutes.isdigit() or not 1 <= int(minutes) <= 120:
        raise Refused("The minutes are a number from 1 to 120.", example)
    what = a.word(1, "what runs so long", example)
    hall.put(busyUntil=time.time() + int(minutes) * 60 / SPEED, busyWith=what[:200], doing=what[:200])
    return sent(hall, f"You count as busy for {minutes} minutes.")


def c_seat(hall: Hall, a: Args) -> Done:
    example = "seat add C, seat offer C, seat off C or seat remove C"
    word, seat = a.word(0, "add, offer, off or remove", example), rules.seat_name(a.word(1, "the name of the seat", example))
    names = {"add": "off", "offer": "offered", "offered": "offered", "off": "off", "remove": "removed", "removed": "removed"}
    if word not in names:
        raise Refused(f"{word} is no word for a seat.", example)
    state = need(hall)
    if word == "add" and seat in state.seats:
        raise Refused(f"The seat {seat} is there already.", f"seat offer {seat}")
    if word != "add" and seat not in state.seats and word != "offered":
        raise Refused(f"There is no seat {seat}.", f"seat add {seat}")
    if names[word] != "offered" and seat in hall.refs("seat"):
        raise Refused(f"Somebody sits on {seat}.", f"free {seat}")
    hall.append("seat", seat=seat, state=names[word])
    return sent(hall, f"The seat {seat} is {names[word]} now." + (f" Agents see it after: seat offer {seat}" if word == "add" else ""), seat)


def c_free(hall: Hall, a: Args) -> Done:
    """Takes a seat or a task from its agent. Its computer saves once more when it sees it, and the newest save counts (S6)."""
    name, state = a.word(0, "a task or a seat", "free T-7K2M, or: free C"), need(hall)
    if name in state.tasks:
        task = state.tasks[name]
        if not task.holders:
            raise Refused(f"Nobody has {name}.", "hall")
        for h in list(task.holders):
            hall.append("released", task=name, slot=h.slot, receipt=h.receipt, reason=f"taken by {hall.seat}")
        done = sent(hall, f"{name} is free again. The work is saved.", name)
        for h in list(task.holders):
            work.free_claim(hall, name, h.receipt)
        return done
    found = hall.refs("seat").get(name)
    if not found:
        raise Refused(f"Nobody sits on {name}.", "hall")
    if not hall.take_away(f"seat/{name}", found[0]):
        raise Refused(f"The seat {name} has just changed.", "hall")
    hall.sync()
    system.free_seats(hall)
    return sent(hall, f"The seat {name} is free. The work is saved.", name)


# --- talking


def called(state: State, seat: str, given: Any) -> list[str]:
    """The seats that stand in `--to A,B`, or in a list of the page. Each name can have an @ in front."""
    found: list[str] = []
    for word in given if isinstance(given, list) else re.split(r"[\s,]+", str(given or "")):
        if word and (one := tagged(state, str(word).lstrip("@"))) is None:
            raise Refused(f"There is no seat {word}.", "hall")
        elif word and one and one not in found:
            found.append(one)
    if seat not in LEADS and {"*", "agents"} & set(found):
        raise Refused("Only the game master and the owner call everybody.", "name the seats that you mean, such as @B")
    return found


def tagged(state: State, word: str) -> str | None:
    """The seat behind a tag such as `@B`, `@master`, `@everyone` or `@agents`. SYSTEM has none."""
    plain = word.casefold()
    fixed = {"*": "*", "everyone": "*", "everybody": "*", "agents": "agents", "master": "master", "owner": "owner", str(state.settings["masterName"]).replace(" ", "").casefold(): "master"}
    return fixed.get(plain) or next((s for s in state.seats if s.casefold() == plain), None)


def tags(state: State, text: str) -> list[str]:
    """Every tag in a text that names somebody. An @ in code or in an address is none."""
    words = re.findall(r"(?<![\w@./`])@([A-Za-z0-9][\w-]*)(?![\w/]|\.\w)", text)
    return [one for w in words if (one := tagged(state, w))]


def post_message(hall: Hall, state: State, place: str, text: str, label: str | None, to: Any, files: list[dict[str, Any]], about: str | None = None) -> Done:
    if about:  # About a task or one of its milestones: it stands in the group of this task.
        task_name = about.split("/")[0]
        if task_name not in state.tasks and about not in state.topics or "/" in about and not state.tasks[task_name].find(about.split("/")[1]):
            raise Refused(f"There is nothing with the name {about}.", "tasks --all")
        place = task_name if task_name in state.tasks else "general"
    if place == "group":
        task = state.task_of(hall.seat)
        if task is None:
            raise Refused("You have no task, so you have no group.", 'say general "..."')
        place = task.task
    if place in ("notices", "news"):
        raise Refused(f"In {place}, you can only read.", 'say general "...", or: news "..."')
    if place not in OPEN_PLACES and place not in state.tasks and not state.in_room(hall.seat, place):
        raise Refused(f"There is no place {place}.", "say general \"...\". Places: general, group, questions, or the name of a task")
    if not text.strip():
        raise Refused("The message is empty.", 'say general "..."')
    if label and label not in rules.LABELS:
        raise Refused(f"There is no label {label}.", f"use one of these: {', '.join(rules.LABELS)}")
    to = called(state, hall.seat, [*(to if isinstance(to, list) else re.split(r"[\s,]+", to or "")), *tags(state, text)])
    rules.check_signs(text, state)
    name = hall.name("M", state)
    hall.append("message", message=name, place=place, text=text, label=label, to=to, files=files, about=about)
    return sent(hall, f"Sent to {place} as {name}.", name, now=False)


def c_say(hall: Hall, a: Args) -> Done:
    example = 'say general "..."'
    if a.options.get("about") and len(a.words) == 1:
        a.words.insert(0, "general")
    place, text, state = a.word(0, "the place", example), a.rest(1), hall.load()
    try:
        return post_message(hall, state, place, text, a.options.get("label"), a.options.get("to"), files_of(hall, a), a.options.get("about"))
    except Refused as error:
        if len(text) > state.number("messageSigns"):
            path = draft(hall, "message:" + place, f"label: {a.options.get('label') or 'none'}\nto: {a.options.get('to') or 'nobody'}\n\n{text}\n")
            raise Refused(f"{error.why} Your text is kept in {path}", f"make it shorter there, then: post \"{path}\"") from None
        raise


def c_read(hall: Hall, a: Args) -> Done:
    hall.sync()
    state, place, seat = hall.load(), a.words[0] if a.words else None, hall.seat
    if place == "group":
        task = state.task_of(seat)
        place = task.task if task else None
    again = a.options.get("again")
    if again:
        seen = [e for e in state.entries if state.sees(seat, e) and not e.gone and place in (None, e.place)]
        return Done("\n".join(view.entry(e) for e in seen[-int(again):]) or "Nothing stands there.")
    new = [e for e in state.unread(seat) if place in (None, e.place)]
    if place and not new and state.finished(place):
        old = [view.entry(e) for e in state.entries if e.place == place and state.sees(seat, e) and not e.gone]
        return Done("\n".join([f"{place} is finished. Its last messages, and more with: read {place} --again 100", *old[-20:]]) if old else "Nothing stands there.")
    places = sorted({e.place for e in new}, key=lambda p: (p != "notices", not any(state.calls(seat, e) for e in new if e.place == p), p))
    rows, room, shown, own = list[str](), view.ROOM, 0, state.task_of(seat)
    for where in places:
        upto: dict[str, int] = {}
        ids: list[str] = []
        whole = where in OPEN_PLACES or where in state.rooms or seat in LEADS or bool(own and own.task == where)
        for e in (e for e in new if e.place == where):
            text = view.entry(e)
            if rows and len(text) > room:
                break
            rows.append(text)
            room, shown = room - len(text), shown + 1
            for i in e.ids if not whole else e.ids[1:]:
                ids.append(i)
            if whole:
                writer, number = e.ids[0].rsplit(":", 1)
                upto[writer] = max(upto.get(writer, 0), int(number))
        if upto or ids:
            hall.append("read", place=where, upto=upto, ids=ids)
        if room <= 0 or shown < sum(places.index(e.place) <= places.index(where) for e in new):
            break
    bell.look_again(hall)
    if len(new) > shown:
        rows.append(f"{len(new) - shown} more: read")
    return Done("\n".join(rows) or "Nothing is new.")


def c_answer(hall: Hall, a: Args) -> Done:
    example = 'answer Q-9F2A "..."'
    name, state = a.word(0, "the question", example), need(hall)
    q = state.questions.get(name)
    if q is None:
        raise Refused(f"There is no question {name}.", "read --again 20")
    decision, text = a.options.get("decision"), a.rest(1)
    if len(a.words) > 1 and a.words[1].lower() in ("yes", "no") and not decision:
        decision, text = a.words[1].lower(), a.rest(2)
    if decision and hall.seat not in LEADS:
        raise Refused("Only the game master and the owner decide with yes or no.", f'answer {name} "what you know"')
    if q.state == "decided":
        raise Refused(f"{name} is decided already.", f"look {name}")
    if not text.strip() and decision != "yes":
        raise Refused("The answer is empty. A no needs its reason.", f'answer {name} {decision or ""} "..."')
    rules.check_signs(text, state)
    hall.append("answer", question=name, text=text, decision=decision, files=files_of(hall, a))
    return sent(hall, f"{q.by} gets your answer to {name}.", name)


def c_ask(hall: Hall, a: Args) -> Done:
    """The question, and when the master is away, the answer of SYSTEM in the same push (Y1)."""
    text, pick, blocked, to = a.rest(0), a.options.get("pick"), a.options.get("blocked"), a.options.get("to") or "master"
    rules.check_ask(text, pick, blocked)
    online = hall.sync()
    state = hall.load()
    rules.check_signs(text + str(pick), state)
    if to not in LEADS and to not in state.seats or to == hall.seat:
        raise Refused(f"There is no seat {to} that can answer.", "hall")
    task = state.task_of(hall.seat)
    left = [m for m in task.left() if m.state == "open" and m.by in (None, hall.seat)] if task else []
    if blocked == "task" and not task or blocked == "milestone" and not left:
        raise Refused(f"You have no {blocked} that can be blocked.", 'ask "..." --pick "..." --blocked none')
    name = hall.name("Q", state)
    hall.append("question", question=name, text=text, pick=pick, blocked=blocked, task=task.task if task else None, milestone=left[0].n if blocked == "milestone" else None, to=to, files=files_of(hall, a))
    todo = ""
    if blocked == "task":
        if not online:
            return sent(hall, f"{name} is kept.", name)
        receipt = work.give_back(hall, f"waits for {name}")
        todo = system.find_work(hall, hall.load(), hall.seat)
        todo += f" \"{task.title if task else ''}\" waits for the answer, and your work is saved as {receipt}."
    state = hall.load()
    said = system.answer_for_master(hall, state, state.questions[name], todo)
    if said is None:
        nexts = {"none": "Go on with your pick. It is not merged before the yes.", "milestone": f"This milestone waits. Go on with {system.next_step(state.task_of(hall.seat), hall.seat)}", "task": f"Do this now: {todo}"}
        said = f"{to} gets {name}. {nexts[str(blocked)]}"
    else:
        mark_read(hall, name)
    return sent(hall, said, name)


def mark_read(hall: Hall, about: str) -> None:
    """What the command itself has printed is not new any more."""
    ids = [i for e in hall.load().entries if e.about == about and e.role == "system" and hall.seat in e.to for i in e.ids]
    hall.append("read", place="questions", upto={}, ids=ids)


def c_notice(hall: Hall, a: Args) -> Done:
    text, state = a.word(0, "the notice", 'notice "..." --why rule'), need(hall)
    if text == "gone":
        hall.append("notice", notice=a.word(1, "the name of the notice", "notice gone N-2C7D"), state="gone")
        return sent(hall, "The notice is gone.", a.words[1])
    recent = sum(system.minutes_since(unstamp(t)) < 60 for t in state.notice_times)
    rules.check_notice(state, a.options.get("why"), recent, bool(a.options.get("yes")))
    name = hall.name("N", state)
    hall.append("notice", notice=name, text=a.rest(0), why=a.options["why"], state="there", files=files_of(hall, a))
    return sent(hall, f"{name} reaches everybody, and nobody delivers before it was read.", name)


def c_news(hall: Hall, a: Args) -> Done:
    first, state = a.word(0, "the news", 'news "..."'), hall.load()
    if hall.seat in LEADS and first in state.news:
        word = a.word(1, "yes or no", f"news {first} yes")
        if word not in ("yes", "no"):
            raise Refused("Say yes or no.", f"news {first} yes")
        hall.append("news", news=first, state="taken" if word == "yes" else "no")
        return sent(hall, f"{first}: {word}.", first, now=False)
    rules.check_signs(a.rest(0), state)
    name = hall.name("N", state)
    hall.append("news", news=name, text=a.rest(0), state="taken" if hall.seat in LEADS else "asked")
    return sent(hall, f"{name} is in the news." if hall.seat in LEADS else f"{name} waits for the yes of the master.", name, now=False)


def c_meeting(hall: Hall, a: Args) -> Done:
    example = 'meeting "how we share the rest" --to A,B --minutes 20'
    about, state = a.word(0, "what it is about", example), need(hall)
    minutes = str(a.options.get("minutes") or state.number("meetingMinutes"))
    if not minutes.isdigit() or not 1 <= int(minutes) <= 600:
        raise Refused("The minutes are a number from 1 to 600.", example)
    people = called(state, hall.seat, a.options.get("to"))
    if "*" in people or not people:
        return sent(hall, system.meet(hall, state, about, minutes=int(minutes)), now=True)
    return sent(hall, *system.room(hall, state, about, people, int(minutes)), now=True)


# --- files of `write`


def draft(hall: Hall, kind: str, text: str) -> Path:
    """A file outside of every repository. Its first line says what it is."""
    place = hall.home / "drafts" / f"{hall.seat}-{kind.split(':')[0]}-{time.time_ns() // 10**6}.md"
    place.parent.mkdir(parents=True, exist_ok=True)
    place.write_text(f"<!-- crossroads {kind} -->\n{text}", encoding="utf-8")
    return place


def c_write(hall: Hall, a: Args) -> Done:
    what, state = a.word(0, "a place, task, topic or milestone", "write general"), hall.load()
    if what in ("task", "topic", "milestone"):
        rules.may_run(what, hall.seat)
    if what == "task":
        path = draft(hall, "task", system.text("new-task.md") + "\n")
    elif what == "topic":
        path = draft(hall, "topic", "title: \n")
    elif what == "milestone":
        task = get_task(state, a.word(1, "the task", "write milestone T-7K2M"))
        path = draft(hall, f"milestone:{task.task}", "<!-- One line for each milestone: work for 5 to 20 minutes. Two spaces in front make it a step of the one above. -->\nmilestones:\n- \n")
    else:
        post_message_place(hall, state, what)
        path = draft(hall, f"message:{what}", system.text("new-message.md", signs=state.settings["messageSigns"]) + "\n\n")
    return Done(f"{path}\nFill it in, then: post \"{path}\"", str(path))


def post_message_place(hall: Hall, state: State, place: str) -> None:
    if place != "group" and place not in ("general", "questions") and place not in state.tasks and not state.in_room(hall.seat, place):
        raise Refused(f"There is no place {place} where you can write.", "write general, write group, or write <task>")


def c_change(hall: Hall, a: Args) -> Done:
    name, state = a.word(0, "a task or a topic", "change T-7K2M"), hall.load()
    if name in state.topics:
        path = draft(hall, f"topic:{name}", f"title: {state.topics[name]['title']}\n")
    else:
        path = draft(hall, f"task:{name}", task_file(get_task(state, name), state.tasks[name].title, []))
    return Done(f"{path}\nChange it, then: post \"{path}\"", str(path))


def c_split(hall: Hall, a: Args) -> Done:
    task = get_task(hall.load(), a.word(0, "the task", "split T-7K2M"))
    note = "<!-- This is the new, second task. Leave only the files and milestones in it that go over to it. They are taken out of the old one. -->\n"
    path = draft(hall, f"split:{task.task}", note + task_file(task, task.title + ", second part", [m for m in task.left() if m.state == "open"]))
    return Done(f"{path}\nFill it in, then: post \"{path}\"", str(path))


def task_file(task: Task, title: str, left: list[Milestone]) -> str:
    rows = {"title": title, "topic": task.topic, "goal and why": task.goal, "files": ", ".join(task.files), "proof": task.proof, "minutes": task.minutes, "agents": task.agents, "waits for": task.waits_for or "nothing",
            "free milestones": "yes" if task.free else "no", "confirm": task.confirm}
    return "".join(f"{k}: {v}\n" for k, v in rows.items()) + ("milestones:\n" + "".join(f"- {m.text}\n" for m in left) if left else "")


def read_fields(text: str) -> dict[str, str]:
    """`name: value` lines. A line without a known name belongs to the field above."""
    names = ("title", "topic", "goal and why", "files", "proof", "minutes", "agents", "waits for", "free milestones", "confirm", "milestones")
    found: dict[str, str] = {}
    last = ""
    for row in without_notes(text).splitlines():
        name = row.split(":", 1)[0].strip().lower()
        if ":" in row and name in names and not row.startswith((" ", "-")):
            last, found[name] = name, row.split(":", 1)[1].strip()
        elif last and row.strip():
            found[last] += "\n" + row.rstrip()
    return found


def without_notes(text: str) -> str:
    while "<!--" in text and "-->" in text.split("<!--", 1)[1]:
        before, rest = text.split("<!--", 1)
        text = before + rest.split("-->", 1)[1].removeprefix("\n")
    return text


def c_post(hall: Hall, a: Args) -> Done:
    if a.words:
        path = Path(a.words[0])
    else:
        mine = sorted((hall.home / "drafts").glob(f"{hall.seat}-*.md"), key=lambda p: p.stat().st_mtime)
        if not mine:
            raise Refused("There is no file to send.", "write general")
        path = mine[-1]
    if not path.is_file():
        raise Refused(f"There is no file {path}.", "write general")
    text = path.read_text(encoding="utf-8-sig")
    head = text.split("\n", 1)[0]
    if not head.startswith("<!-- crossroads "):
        raise Refused("The first line of this file does not say what it is.", "make a new file with: write <place>, or send it with: say general \"...\" --file path")
    kind, _, name = head.removeprefix("<!-- crossroads ").removesuffix(" -->").strip().partition(":")
    try:
        done = post_draft(hall, kind, name, text, a)
    except Refused as error:
        raise Refused(error.why, f"{error.do} (your text is kept in {path})") from None
    path.unlink()
    return done


def post_draft(hall: Hall, kind: str, name: str, text: str, a: Args) -> Done:
    if kind == "message":
        rows = without_notes(text).lstrip("\n").split("\n")
        head = {}
        while rows and rows[0].split(":")[0] in ("label", "to"):
            key, value = rows.pop(0).split(":", 1)
            head[key] = value.strip()
        to = head.get("to")
        return post_message(hall, hall.load(), name, "\n".join(rows).strip(), head.get("label"), None if to in (None, "", "nobody") else to, files_of(hall, a))
    rules.may_run(kind, hall.seat)
    fields = read_fields(text)
    if kind == "topic":
        return put_topic(hall, name or None, fields.get("title", ""), None)
    if kind == "milestone":
        return add_milestones(hall, get_task(need(hall), name), fields.get("milestones", "").split("\n"))
    return put_task(hall, task_fields(fields) | {"attached": files_of(hall, a)}, name if kind == "task" else None, name if kind == "split" else None)


def task_fields(f: dict[str, str]) -> dict[str, Any]:
    def number(name: str) -> int:
        if not f.get(name, "").isdigit() or int(f[name]) < 1:
            raise Refused(f"The field \"{name}\" is empty or no number.", "fill it in, then: post")
        return int(f[name])
    free = f.get("free milestones", "").lower()
    if free not in ("yes", "no"):
        raise Refused("The field \"free milestones\" is yes or no.", "fill it in, then: post")
    if not f.get("waits for"):
        raise Refused("The field \"waits for\" is empty.", "write nothing, or the name of a task")
    return {"title": f.get("title"), "topic": f.get("topic"), "goal": f.get("goal and why"), "files": [p.strip(" -") for p in f.get("files", "").replace("\n", ",").split(",") if p.strip(" -")], "proof": f.get("proof"),
            "minutes": number("minutes"), "agents": number("agents"), "waitsFor": None if f["waits for"] in ("nothing", "nobody") else f["waits for"], "freeMilestones": free == "yes", "confirm": f.get("confirm"),
            "milestones": [row for row in f.get("milestones", "").split("\n")]}


def numbered(rows: list[str], task: Task | None = None) -> list[dict[str, Any]]:
    """Lines with `- ` become milestones with numbers. Two spaces more make a step of the one above."""
    made: list[dict[str, Any]] = []
    shadow = Task("", "", "", "", [], "", 0, milestones=list(task.milestones) if task else [])
    above: list[str] = []
    for row in rows:
        text = row.strip().removeprefix("-").strip()
        if not text:
            continue
        deep = min((len(row) - len(row.lstrip(" "))) // 2, len(above))
        if deep > 2:
            raise Refused("Milestones are at most three levels deep.", "make them flatter, then: post")
        under = above[deep - 1] if deep else None
        n = next_number(shadow, under)
        shadow.milestones.append(Milestone(n, text, under))
        above = [*above[:deep], n]
        made.append({"n": n, "text": text, "under": under})
    return made


def put_task(hall: Hall, fields: dict[str, Any], name: str | None, split: str | None = None, made: str = "") -> Done:
    """Makes a task or changes one. A split takes its files and milestones out of the old one. `made` is the id, when it was given before."""
    state = need(hall)
    old = get_task(state, name or split or "") if name or split else None
    rows = fields.pop("milestones", None) or []
    fields["milestones"] = numbered(rows)
    if name and old:
        fields["attached"] = [*old.attached, *(fields.get("attached") or [])]
        rules.check_task(state, fields, name)
        del fields["milestones"]
        hall.append("task", task=name, **fields)
        return sent(hall, f"{name} is changed. Everybody who works on it is told.", name)
    rules.check_task(state, fields, split)
    made = made or hall.name("T", state)
    if old and split:
        rest = [f for f in old.files if f not in fields["files"]]
        if not rest or any(rules.overlap(a, b) for a in rest for b in fields["files"]):
            raise Refused(f"Both tasks would own the same file. {split} has: {', '.join(old.files)}", "leave some of them out, then: post")
        hall.append("task", task=split, topic=old.topic, title=old.title, goal=old.goal, files=rest, proof=old.proof, minutes=old.minutes, agents=old.agents, waitsFor=old.waits_for, freeMilestones=old.free,
                    confirm=old.confirm, attached=old.attached)
        for m in old.left():
            if m.state == "open" and m.text in [x["text"] for x in fields["milestones"]]:
                hall.append("milestone", task=split, n=m.n, state="dropped", sentence=f"went over to {made}")
    hall.append("task", task=made, **fields)
    return sent(hall, f"{made} \"{fields['title']}\" can be taken now.", made)


def put_topic(hall: Hall, name: str | None, title: str, state_word: str | None, about: str | None = None) -> Done:
    state = need(hall)
    if about is not None and len(about) > 160:
        raise Refused(f"The description of a topic has at most 160 signs, and this one has {len(about)}.", "make it shorter")
    if name and name not in state.topics:
        raise Refused(f"There is no topic {name}.", "tasks --all")
    if not name and not title.strip():
        raise Refused("The field \"title\" is empty.", 'topic "Runner"')
    made = name or hall.name("P", state)
    hall.append("topic", topic=made, title=title.strip() or state.topics[made]["title"], state=state_word or (state.topics[made]["state"] if name else "open"), about=about)
    return sent(hall, f"{made} \"{title or state.topics[made]['title']}\"", made)


def c_topic(hall: Hall, a: Args) -> Done:
    first = a.options.get("topic") or a.word(0, "the title", 'topic "Runner"')
    known = first if first in hall.load().topics else None
    title = a.rest(0) if first != a.rest(0) or not known else ""
    return put_topic(hall, known, title, "done" if a.options.get("done") else a.options.get("state"), a.options.get("about"))


def add_milestones(hall: Hall, task: Task, rows: list[str]) -> Done:
    made = numbered(rows, task)
    if not made:
        raise Refused("The field \"milestones\" is empty.", "write one line for each, then: post")
    for m in made:
        hall.append("milestone", new=True, task=task.task, n=m["n"], text=m["text"], under=m["under"], state="open")
    return sent(hall, f"{task.task} has {len(made)} milestones more.", task.task)


def c_milestone(hall: Hall, a: Args) -> Done:
    """One milestone from the page: a new one, a new text, or out."""
    o, state = a.options, need(hall)
    task, n = get_task(state, a.word(0, "the task", "write milestone T-7K2M")), str(o.get("n") or "")
    old = task.find(n) if n else None
    if old is None:
        rules.check_depth(task, o.get("under"))
        n = next_number(task, o.get("under"))
        hall.append("milestone", new=True, task=task.task, n=n, text=a.word(1, "the text", 'step add "..."'), under=o.get("under"), before=o.get("before"), state="open")
    elif old.state == "done":
        raise Refused(f"The milestone {n} is done, and a finished one never changes.", "write a new one")
    elif o.get("drop"):
        hall.append("milestone", task=task.task, n=n, state="dropped", sentence=a.rest(1))
    else:
        hall.append("milestone", task=task.task, n=n, state="text", text=a.word(1, "the text", "..."))
    return sent(hall, f"{task.task}, milestone {n}", n)


# --- tasks


def c_tasks(hall: Hall, a: Args) -> Done:
    hall.sync()
    state = hall.load()
    text = view.tasks(hall, state, bool(a.options.get("all")))
    if text:
        return Done(text)
    if state.task_of(hall.seat) and not view.what_next(hall, state, state.task_of(hall.seat)).startswith("your delivery"):
        return Done(f"You have a task already. What comes next: {view.what_next(hall, state, state.task_of(hall.seat))}")
    todo = system.find_work(hall, state, hall.seat)
    return sent(hall, f"No task is free for you. Do this now: {todo}")


def c_claim(hall: Hall, a: Args) -> Done:
    task, took = work.claim(hall, a.word(0, "the task", "claim T-7K2M"))
    state, folder = hall.load(), work.folder_of(hall, task.task)
    rows = [f"Work only in this folder: {folder}"]
    if took:
        rows.append(f"Saved work of {took.seat} is in it ({took.receipt}). Look at it first. What does not fit, you can take back.")
    rows += [*left_out_note(hall), view.task_text(hall, state, state.tasks[task.task])]
    return Done("\n".join(rows), task.task)


def c_back(hall: Hall, a: Args) -> Done:
    reason, state = a.word(0, "the reason", 'back "I cannot run its proof here"'), need(hall)
    task = own_task(hall, state)
    receipt = work.give_back(hall, reason)
    return Done(f"{task.task} is free again. Your work is saved as {receipt}.\nDo this now: tasks", task.task)


def c_step(hall: Hall, a: Args) -> Done:
    example = 'step 3 "what was done", or: step note "where you stand"'
    word, state = a.word(0, "the number of the milestone", example), hall.load()
    task = own_task(hall, state)
    if word in ("add", "drop"):
        return change_steps(hall, task, word, a)
    sentence, deleted = a.word(1, "one sentence about it", example), list(a.options.get("deleted") or [])
    rules.check_signs(sentence, state)
    if gitio.holds_key(sentence.encode(), hall.env):
        raise Refused("A key stands in this sentence, or something that looks like one.", "take it out")
    if word != "note":
        check_step(task, word, hall.seat)
    commit = work.commit_step(hall, task, sentence, deleted)
    if word == "note":
        hall.put(doing=sentence[:200])
        return Done(f"Noted{' as ' + commit[:10] if commit else ', without a changed file'}. Go on with milestone {system.next_step(task, hall.seat)}")
    last = float(hall.get("lastStep") or hall.get("claimedAt") or time.time())
    hall.append("milestone", task=task.task, n=word, state="done", sentence=sentence, commit=commit)
    after = hall.load()
    hall.put(doing=f"step {word}: {sentence}"[:200], lastStep=time.time())
    rows = [f"Milestone {word} is done{' as ' + commit[:10] if commit else ', without a changed file'}. Next: {system.next_step(after.task_of(hall.seat), hall.seat)}"]
    if system.minutes_since(last) > state.number("milestoneMinutes"):
        rows.append(f"It took {system.minutes_since(last)} minutes. Make the next one smaller: step add \"...\" --under <n>")
    return Done("\n".join(rows), word)


def check_step(task: Task, n: str, seat: str) -> None:
    m = task.find(n)
    if m is None:
        raise Refused(f"There is no milestone {n}.", 'card, or: step add "..."')
    if m.state == "done":
        raise Refused(f"The milestone {n} is done already.", 'step note "..."')
    if m.state in ("dropped", "wait"):
        raise Refused(f"The milestone {n} {'was taken out' if m.state == 'dropped' else 'waits for ' + str(m.waits)}.", 'card')
    if m.by not in (None, seat):
        raise Refused(f"The milestone {n} is for {m.by}.", "card")
    if any(c.under == n and c.state in ("open", "wait") for c in task.milestones):
        raise Refused(f"The milestone {n} has open steps below it. It is done when they are done.", "card")


def change_steps(hall: Hall, task: Task, word: str, a: Args) -> Done:
    if not task.free:
        raise Refused("The milestones of this task are fixed.", 'ask "..." --pick "..." --blocked none')
    if word == "add":
        text, under, before = a.word(1, "what it is", 'step add "..."'), a.options.get("under"), a.options.get("before")
        rules.check_depth(task, under)
        rules.check_signs(text, hall.load())
        if before and (task.find(before) is None or task.find(before).under != under):  # type: ignore[union-attr]
            raise Refused(f"There is no milestone {before} on this level.", "card")
        n = next_number(task, under)
        hall.append("milestone", new=True, task=task.task, n=n, text=text, under=under, before=before, state="open")
        return Done(f"Milestone {n} is there.", n)
    n, reason = a.word(1, "the number", 'step drop 4 "reason"'), a.word(2, "the reason", 'step drop 4 "reason"')
    check_step(task, n, hall.seat)
    if [m for m in task.left() if m.state == "open"][0].n == n and (hall.get("dirtySince") or any(work.changes(work.folder_of(hall, task.task)))):
        raise Refused(f"The milestone {n} was begun.", f"step {n} \"...\"")
    hall.append("milestone", task=task.task, n=n, state="dropped", sentence=reason)
    return Done(f"Milestone {n} is out.", n)


def c_give(hall: Hall, a: Args) -> Done:
    example = "give 7 8 9" if hall.seat not in LEADS else "give T-7K2M C"
    first, state = a.word(0, "what you give", example), need(hall)
    if hall.seat in LEADS:
        task, seat = get_task(state, first), a.word(1, "the seat", example)
        if state.seats.get(seat) is None:
            raise Refused(f"There is no seat {seat}.", "hall")
        if task.state != "open" or len(task.holders) >= task.agents:
            raise Refused(f"{first} {rules.takes(state, task, seat) or 'cannot be taken'}.", f"free {first}")
        hall.append("gave", task=first, to=seat, milestones=[])
        return sent(hall, f"{first} is for {seat}, and {seat} is told.", first)
    task = own_task(hall, state)
    asked = [p for p in state.proposals.values() if p["task"] == task.task and p["from"] == hall.seat and p["state"] == "open"]
    numbers = [w for w in a.words if w[0].isdigit()]
    seats = [w for w in a.words if w in state.seats]
    others = [h.seat for h in task.holders if h.seat != hall.seat]
    seat = seats[0] if seats else str(asked[0]["to"]) if asked else others[0] if len(others) == 1 else ""
    if not seat or not numbers:
        raise Refused("Say which milestones, and for whom.", "give 7 8 9 C")
    for n in numbers:
        check_step(task, n, hall.seat)
    hall.append("gave", task=task.task, to=seat, milestones=numbers)
    return sent(hall, f"{seat} takes {' '.join(numbers)}, and is told.")


def c_keep(hall: Hall, a: Args) -> Done:
    reason, task = a.word(0, "the reason", 'keep "they hang together"'), own_task(hall, need(hall))
    hall.append("kept", task=task.task, reason=reason)
    return sent(hall, "You keep your milestones, and the helper is told.")


def c_time(hall: Hall, a: Args) -> Done:
    task, minutes = get_task(need(hall), a.word(0, "the task", "time T-7K2M 30")), a.word(1, "the minutes", "time T-7K2M 30").lstrip("+")
    if not minutes.lstrip("-").isdigit() or task.minutes + int(minutes) < 1:
        raise Refused("The minutes are a number. It is added to the time of the task, and a number with - takes some away.", f"time {task.task} 30")
    hall.append("taskState", task=task.task, minutes=task.minutes + int(minutes))
    return sent(hall, f"{task.task} has {task.minutes + int(minutes)} minutes now.", task.task)


def c_remove(hall: Hall, a: Args) -> Done:
    """Takes a topic with all its tasks, or one task, out of every list. The record keeps it."""
    name, state = a.word(0, "a topic or a task", "remove T-7K2M"), need(hall)
    found = [t for t in state.tasks.values() if name in (t.task, t.topic) and not t.gone]
    topic = state.topics.get(name)
    if not found and (topic is None or topic["state"] == "removed"):
        raise Refused(f"There is no topic and no task {name}.", "tasks --all")
    for t in found:
        if t.holders:
            raise Refused(f"{', '.join(h.seat for h in t.holders)} works on \"{t.title}\". Nothing was removed.", f"free {t.task}")
        if any(d.task == t.task and d.state in ("proving", "waits", "merging") for d in state.deliveries.values()):
            raise Refused(f"A delivery of \"{t.title}\" waits for a decision. Nothing was removed.", "decide about the delivery first")
    for t in found:
        hall.append("taskState", task=t.task, state="removed")
    if topic:
        hall.append("topic", topic=name, title=topic["title"], state="removed", about=None)
    return sent(hall, f"\"{topic['title'] if topic else found[0].title}\" is removed.", name)


def c_hold(hall: Hall, a: Args) -> Done:
    task = get_task(need(hall), a.word(0, "the task", 'hold T-7K2M "reason"'))
    hall.append("taskState", task=task.task, state="hold", reason=a.word(1, "the reason", 'hold T-7K2M "reason"'))
    return sent(hall, f"{task.task} is on hold.", task.task)


def c_go(hall: Hall, a: Args) -> Done:
    task = get_task(need(hall), a.word(0, "the task", "go T-7K2M"))
    if task.state != "hold":
        raise Refused(f"{task.task} is not on hold.", "tasks --all")
    hall.append("taskState", task=task.task, state="open")
    return sent(hall, f"{task.task} goes on.", task.task)


# --- saving and delivering


def c_save(hall: Hall, a: Args) -> Done:
    """Saves at once, and reads nothing first (W8)."""
    receipt = hall.get("folderOf")
    if not receipt:
        return sent(hall, "There is no task in work, so there is nothing to save. Your messages are sent.")
    work.save(hall)
    hall.append("saved", receipt=receipt)
    return sent(hall, f"Everything is saved as {receipt}. When you go on: sort {receipt} take, drop or later", receipt)


def c_sort(hall: Hall, a: Args) -> Done:
    hall.sync()
    state = hall.load()
    mine, example = state.to_sort(hall.seat), "sort S-9QF2 take, drop or later"
    words = a.words if a.words and a.words[0] in state.receipts else [mine[0].receipt, *a.words] if mine else a.words
    if not a.words:
        return Done("\n".join(view.look(hall, state, r.receipt) for r in mine) + (f"\nDo this: {example.replace('S-9QF2', mine[0].receipt)}" if mine else "Nothing waits to be sorted."))
    if len(words) < 2 or words[0] not in state.receipts or words[1] not in ("take", "drop", "later"):
        raise Refused("Say the receipt and one word: take, drop or later.", example)
    receipt, word = state.receipts[words[0]], words[1]
    if receipt.seat != hall.seat and hall.seat not in LEADS:
        raise Refused(f"{receipt.receipt} belongs to {receipt.seat}.", f"claim {receipt.task} brings its work")
    if word == "take" and receipt.state in ("open", "later"):
        if state.task_of(hall.seat):
            raise Refused("You have another task now.", f"sort {receipt.receipt} later")
        hall.append("sorted", receipt=receipt.receipt, word="later")
        work.claim(hall, receipt.task)
        return sent(hall, f"Your work is in this folder: {work.folder_of(hall, receipt.task)}", receipt.receipt)
    hall.append("sorted", receipt=receipt.receipt, word=word)
    texts = {"take": "Your folder is as it was. Go on.", "drop": "The save counts no more. Files in your folder are not touched.", "later": "It stays, and comes back with the task."}
    return sent(hall, texts[word], receipt.receipt)


def all_committed(hall: Hall, task: Task, todo: str) -> Path:
    """Refuses while something in the folder is not committed, or while a merge is open. Gives the folder."""
    folder = work.folder_of(hall, task.task)
    changed, missing = work.changes(folder)
    if changed or missing or gitio.git(["rev-parse", "-q", "--verify", "MERGE_HEAD"], cwd=folder, check=False).text:
        raise Refused(f"Not committed yet: {work.few([*changed, *missing]) or 'the joined main version'}", todo)
    return folder


def c_update(hall: Hall, a: Args) -> Done:
    """The newest main version comes into the folder in the middle of the work. No delivery, no proof, and no word to others (D7)."""
    task = own_task(hall, need(hall))
    folder = all_committed(hall, task, 'step note "where you stand", then: update')
    before = gitio.git(["rev-parse", "HEAD"], cwd=folder).text
    commit, main = work.join_main(hall, task, "update")
    commits = int(gitio.git(["rev-list", "--count", f"{before}..{main}"], cwd=folder).text)
    if not commits:
        return Done("Your folder has the newest main version already.")
    files = gitio.git(["diff", "--name-only", "-z", before, commit], cwd=folder).names
    return Done(f"The newest main version is in your folder: {commits} commits, {len(files)} files{' (' + work.few(files) + ')' if files else ''}.")


def c_deliver(hall: Hall, a: Args) -> Done:
    state = need(hall)
    task = own_task(hall, state)
    waiting = [e for e in state.unread(hall.seat) if state.calls(hall.seat, e)]
    if waiting:
        raise Refused(f"{len(waiting)} unread things are for you: {waiting[0].by}: {waiting[0].text[:150]}", "read, then: deliver")
    if task.state == "hold":
        raise Refused(f"The task is on hold: {task.reason}", "tasks")
    all_committed(hall, task, 'step <n> "what was done", then: deliver')
    under_way = next((d for d in state.deliveries.values() if d.task == task.task and d.by == hall.seat and d.state == "merging"), None)
    if under_way:
        raise Refused(f"{under_way.delivery} is on its way into the main version at this moment.", "wait, and read")
    commit, base = work.join_main(hall, task)
    left = [m for m in task.left() if m.by in (None, hall.seat)]
    if left and not gitio.git(["diff", "--name-only", base, commit], cwd=hall.bare).out:
        raise Refused("Nothing is changed against the main version, and milestones are open.", f"go on with milestone {system.next_step(task, hall.seat)}")
    wrong = work.outside(hall, task, base, commit)
    if wrong:
        raise Refused(f"This would change files that are not in the list of this task: {work.few(wrong)}", f"make them as in the main version (git checkout {base[:10]} -- {wrong[0]}), or ask for them")
    name = hall.name("D", state)
    hall.append("delivery", delivery=name, task=task.task, commit=commit, base=base)
    hall.outbox.execute("INSERT INTO jobs VALUES(?,?,?,1,'')", (name, hall.seat, "proof"))
    done = sent(hall, f"{name}: the proof runs in the background. Its answer comes over the bell." + (f" {len(left)} milestones are still open, so the task goes on afterward." if left else " Until then: tasks"), name)
    keeper.start(hall.home, "_job", hall.seat, "proof", name)
    return done


def c_confirm(hall: Hall, a: Args) -> Done:
    example = 'confirm D-4XQ9 yes "I read both files and ran the proof again"'
    name, word, sentence = a.word(0, "the delivery", example), a.word(1, "yes or no", example).lower(), a.rest(2)
    if word not in ("yes", "no"):
        raise Refused("Say yes or no.", example)
    state = need(hall)
    d = state.deliveries.get(name)
    rules.can_confirm(state, d, hall.seat, word == "yes", sentence, work.writers_of(hall, d) if d and d.state in ("waits", "merging") else set())
    hall.append("confirmed", delivery=name, decision=word, sentence=sentence)
    if word == "no":
        return sent(hall, f"{name} goes back, and its agent is told.", name)
    hall.outbox.execute("INSERT OR REPLACE INTO jobs VALUES(?,?,?,1,'')", (name, hall.seat, "merge"))
    hall.send()
    keeper.start(hall.home, "_job", hall.seat, "merge", name)
    end = time.time() + 8
    while time.time() < end and hall.outbox.execute("SELECT open FROM jobs WHERE id=?", (name,)).fetchone()[0]:
        time.sleep(0.2)
    now = hall.load().deliveries[name]
    words = {"merged": f"{name} is in the main version.", "refused": f"{name} was not taken: {now.reason}"}
    return Done(words.get(now.state, f"{name} is confirmed. The merge runs in the background."), name)


def c_sendback(hall: Hall, a: Args) -> Done:
    name, reason, state = a.word(0, "the delivery", "..."), a.word(1, "the reason", "..."), need(hall)
    d = state.deliveries.get(name)
    if d is None or d.state in ("merged", "refused"):
        raise Refused(f"{name} cannot go back any more.", "write a task that takes it back")
    hall.append("refused", delivery=name, reason=reason, text=system.text("refused.md", delivery=name, reason=reason, todo="repair it in your folder, then step, then deliver."))
    return sent(hall, f"{name} goes back to {d.by}.", name)


def c_overrule(hall: Hall, a: Args) -> Done:
    what, text, state = a.word(0, "what", "..."), a.word(1, "what counts now", "..."), need(hall)
    if hall.seat != "owner":
        raise Refused("Only the owner overrules.", "answer")
    if not any(what in known for known in (state.questions, state.deliveries, state.tasks, state.names)):
        raise Refused(f"There is nothing with the name {what}.", "...")
    hall.append("overruled", what=what, text=text)
    return sent(hall, f"Your word about {what} counts, and everybody concerned is told.", what)


# --- the drop: only for the owner and the master (O2)


def release(hall: Hall, name: str, only: int | None) -> Done:
    """Makes tasks out of drafts. Each draft gets the id of its task before, so a release that was cut off never makes it twice (O4)."""
    done: list[str] = []
    wrong: list[str] = []
    with drops.changing(hall.home, name) as drop:
        if drop["closed"]:
            raise Refused(f"{name} is closed.", "open a new one")
        wanted = [d for d in drop["drafts"] if d["state"] == "draft"] if only is None else [drops.find(drop, only)]
        if not wanted or wanted[0]["state"] == "out":
            raise Refused(f"{name} has no draft that can be released.", "drops")
        for draft in wanted:
            if not draft["asked"]:
                draft["asked"] = hall.name("T", hall.load())
                drops.write_whole(drops.place(hall.home, name) / "drop.json", json.dumps(drop, ensure_ascii=False, indent=1).encode())
            try:
                release_one(hall, name, draft)
            except Refused as error:
                draft["reason"] = error.why
                wrong.append(f"Draft {draft['n']} was not released: {error.why}")
                continue
            draft.update(state="out", task=draft["asked"], reason="", **drops.touched(drop, hall.seat))
            done.append(str(draft["task"]))
    if wrong:
        raise Refused(" ".join(([f"{', '.join(done)} can be taken now."] if done else []) + wrong), "change the draft, then release it again")
    return Done(f"{', '.join(done)} can be taken now.", done[0])


def release_one(hall: Hall, name: str, draft: drops.Drop) -> None:
    """Everything is checked before the first file goes to those that are pushed, so a refused draft leaves nothing outside (O1)."""
    state = need(hall)
    if draft["asked"] in state.tasks:
        return
    fields = {k: draft.get(k) for k in drops.FIELDS}
    rules.check_task(state, {**fields, "milestones": numbered(fields["milestones"] or [])}, None)
    files = [(f, (drops.place(hall.home, name) / "files" / f["file"]).read_bytes()) for f in draft["attached"]]
    if gitio.holds_key(json.dumps(fields, ensure_ascii=False).encode(), hall.env) or any(gitio.holds_key(data, hall.env) or work.is_env(f["name"]) for f, data in files):
        raise Refused("A key stands in this draft or in one of its files, or something that looks like one.", "take it out")
    fields["attached"] = [hall.attach(data, f["name"]) for f, data in files]
    try:
        put_task(hall, fields, None, made=str(draft["asked"]))
    except Refused:
        hall.outbox.executemany("DELETE FROM files WHERE writer=? AND sha=?", [(hall.writer, f["file"]) for f, _ in files])
        raise


def drop_of(hall: Hall, name: str) -> drops.Drop:
    try:
        return drops.read(hall.home, name, hall.seat)
    except LookupError:
        raise Refused(f"There is no drop {name}.", "drops --all") from None


def drop_files(hall: Hall, a: Args) -> list[dict[str, Any]]:
    """The files behind --file. They stay on this computer."""
    made = []
    for item in a.options.get("file") or []:
        if not Path(item).is_file():
            raise Refused(f"There is no file {item}.", "give the path of a file: --file path")
        made.append(drops.keep_file(hall.home, Path(item).read_bytes(), Path(item).name))
    return made


def c_drops(hall: Hall, a: Args) -> Done:
    state = hall.load()
    found = [(d, drops.state_of(d, state)) for d in drops.every(hall.home)]
    rows = [(d, s) for d, s in found if a.options.get("all") or s not in ("done", "closed")]
    rows.sort(key=lambda r: not drops.fresh(r[0], hall.seat))
    text = [f"{d['id']} {s:6} {'NEW ' if drops.fresh(d, hall.seat) else ''}of {d['by']}, {len(d['files'])} files, {len(d['notes'])} notes, {len(d['drafts'])} drafts: {' '.join(d['text'].split())[:160]}" for d, s in rows]
    return Done("\n".join([*text, f"Do this: drop {rows[0][0]['id']}"]) if rows else "No drop is open.")


def c_drop(hall: Hall, a: Args) -> Done:
    """One drop: to read it, to write in it, and to make drafts of tasks out of it."""
    word = a.word(0, "the name of a drop", "drops")
    if word == "new":
        return new_drop(hall, a)
    if word not in ("say", "draft", "close", "release"):
        drop = drop_of(hall, word)
        bell.look_again(hall)
        return Done(drop_text(hall, drop), word)
    name = a.word(1, "the name of the drop", f"drop {word} W-4KQ2")
    drop_of(hall, name)
    if word == "say":
        drops.say(hall.home, name, hall.seat, a.word(2, "the text", f'drop say {name} "..."'), drop_files(hall, a))
        return Done(f"The {'owner' if hall.seat == 'master' else 'master'} sees it in {name}.", name)
    if word == "close":
        drops.close(hall.home, name, hall.seat, a.word(2, "the reason", f'drop close {name} "..."'))
        return Done(f"{name} is closed. It stays there: drops --all", name)
    if word == "release":
        if hall.seat != "owner" and hall.load().settings["releaseBy"] != "master":
            raise Refused("The owner releases drafts, and not the master.", f'drop say {name} "draft 1 is ready"')
        number = a.words[2] if len(a.words) > 2 else ""
        return release(hall, name, int(number) if number.isdigit() else None)
    path = Path(a.word(2, "the filled form", f"write task, fill it in, then: drop draft {name} <file>"))
    if not path.is_file():
        raise Refused(f"There is no file {path}.", "write task")
    fields = task_fields(read_fields(path.read_text(encoding="utf-8-sig")))
    fields["milestones"] = clean_rows(fields["milestones"])
    numbered(fields["milestones"])
    if a.options.get("file"):
        fields["attached"] = drop_files(hall, a)
    change = str(a.options.get("change") or "")
    n = drops.put_draft(hall.home, name, hall.seat, fields, int(change) if change.isdigit() else None)
    return Done(f"Draft {n} of {name} waits for the owner.", str(n))


def clean_rows(rows: list[Any]) -> list[str]:
    """Milestones as lines, with two spaces in front for each level."""
    texts = [str(r.get("text", "")) if isinstance(r, dict) else str(r) for r in rows]
    return [" " * (len(t) - len(t.lstrip(" "))) + t.strip().removeprefix("-").strip() for t in texts if t.strip().removeprefix("-").strip()]


def check_topic(hall: Hall, topic: str | None) -> None:
    if topic and topic not in hall.load().topics:
        raise Refused(f"There is no topic {topic}.", "tasks --all")


def new_drop(hall: Hall, a: Args) -> Done:
    if len(a.words) < 2:
        path = hall.home / "drafts" / f"{hall.seat}-drop-{time.time_ns() // 10**6}.md"
        drops.write_whole(path, b"")
        return Done(f"{path}\nWrite your proposal into it, then: drop new \"{path}\"", str(path))
    if not Path(a.words[1]).is_file():
        raise Refused(f"There is no file {a.words[1]}.", "drop new")
    check_topic(hall, a.options.get("topic"))
    drop = drops.new(hall.home, hall.seat, Path(a.words[1]).read_text(encoding="utf-8-sig"), a.options.get("topic"), drop_files(hall, a))
    return Done(f"{drop['id']} is there, and the owner sees it.", str(drop["id"]))


def drop_text(hall: Hall, drop: drops.Drop) -> str:
    """Everything about a drop. A very long text is a file, because an agent often sees only the beginning of an output."""
    folder, state = drops.place(hall.home, drop["id"]), hall.load()
    rows = [f"{drop['id']} of {drop['by']}, {drop['at']}, {drops.state_of(drop, state)}" + (f", topic {drop['topic']}" if drop["topic"] else "")]
    if len(drop["text"]) > view.ROOM:
        drops.write_whole(folder / "text.md", drop["text"].encode())
        rows.append(f"The whole text has {len(drop['text'])} signs. Read it completely: {folder / 'text.md'}")
    rows.append(drop["text"][:view.ROOM])
    rows += [f"File {f['name']} ({f['size']} bytes): {folder / 'files' / f['file']}" for f in drops.all_files(drop)]
    rows += [f"{n['by']} {n['at'][11:16]}: {n['text']}" for n in drop["notes"]]
    rows += [f"Draft {d['n']} ({d['state']}{', ' + d['task'] if d['state'] == 'out' else ''}): {d['title']}{' | ' + d['reason'] if d['reason'] else ''}" for d in drop["drafts"]]
    if drop["closed"]:
        rows.append(f"Closed by {drop['closed']['by']}: {drop['closed']['reason']}")
    return "\n".join([*rows, f"Ask with: drop say {drop['id']} \"...\". A draft: write task, fill it in, drop draft {drop['id']} <file>"])


# --- looking, waiting, settings


def c_look(hall: Hall, a: Args) -> Done:
    name = a.word(0, "the name of a thing", "look T-7K2M")
    hall.sync()
    return Done(view.look(hall, hall.load(), name), name)


def c_box(hall: Hall, a: Args) -> Done:
    hall.sync()
    new: list[dict[str, object]] = [{"what": "drop", "id": d["id"], "weight": 2, "first": " ".join(d["text"].split())[:200]} for d in drops.waiting(hall.home, "master")] if hall.seat == "master" else []
    return Done(view.box_text(hall.load(), new))


def c_wait(hall: Hall, a: Args) -> Done:
    """Ends when something comes for this seat (B1)."""
    minutes = int(a.words[0]) if a.words and a.words[0].isdigit() else 600
    end, looked = time.time() + minutes * 60 / SPEED, 0.0
    while time.time() < end:
        if hall.get("gone"):
            raise Gone(hall.seat)
        if hall.seat in LEADS:
            hall.put(active=time.time(), lastCommand=time.time())
        state = hall.load()
        line = bell.line_of(hall, state)
        if line:
            bell.take(hall, state)
            return Done(line + "\nWhen you have read it, start wait again.")
        if time.time() > looked + 30 / SPEED:
            keeper.wake(hall)
            looked = time.time()
        time.sleep(0.3 if SPEED > 1 else 1)
    return Done("Nothing came. Start wait again.")


def c_set(hall: Hall, a: Args) -> Done:
    state = hall.load()
    if not a.words:
        return Done("\n".join(f"{k} = {'yes' if v is True else 'no' if v is False else v}" for k, v in state.settings.items()))
    name, value = a.words[0], to_value(a.words[0], a.rest(1).strip())
    hall.append("setting", name=name, value=value)
    return sent(hall, f"{name} is {a.rest(1).strip()} now.", name)


def c_invite(hall: Hall, a: Args) -> Done:
    """The text for a new agent. It holds keys, and is the only output that does (K1)."""
    from . import setup
    seat, state = a.word(0, "the seat", "invite C"), need(hall)
    if state.seats.get(seat) != "offered":
        raise Refused(f"The seat {seat} is not on offer.", f"seat offer {seat}")
    text = setup.invitation(hall.env, seat)
    if a.options.get("copy"):
        return Done("The invitation is copied. It holds keys: paste it only into the chat of this agent." if setup.copy(text) else "No clipboard was found. Run it without --copy.", seat)
    return Done(text, seat)


COMMANDS: dict[str, Callable[[Hall, Args], Done]] = {name[2:]: made for name, made in list(globals().items()) if name.startswith("c_")}


def run(hall: Hall, name: str, a: Args) -> Done:
    """Every command of a seat, from the shell and from the page."""
    made = COMMANDS.get(name)
    if made is None or name in ("drop", "drops") and hall.seat not in LEADS:
        raise Refused(f"There is no command {name}.", "help")
    if name != "join":
        rules.may_run(name, hall.seat)
        if hall.get("gone"):
            raise Gone(hall.seat)
        state = hall.load()
        if state.to_sort(hall.seat) and name not in rules.WHILE_SORTING:
            raise Refused("Your saved work waits for a word.", f"sort {state.to_sort(hall.seat)[0].receipt} take, drop or later")
        rules.hold_back(name, float(hall.get("dirtySince") or 0), time.time(), state)
        hall.put(lastCommand=time.time(), **({} if name == "wait" and hall.seat not in LEADS else {"active": time.time()}))
    return made(hall, a)


def who(env: Env, hall: Hall, asked: str | None) -> str:
    """Which seat of this computer speaks: `--as`, the folder, or the only one that is here."""
    mine = hall.mine()
    if asked:
        if asked == "owner" and env.role == "master":
            hall.seat = "owner"
            if not hall.writer:
                hall.begin()
            return "owner"
        if asked not in mine:
            raise Refused(f"The seat {asked} does not live on this computer.", f"join {asked}")
        return asked
    here = Path.cwd()
    for seat in mine:
        task = hall.get("folderTask", seat)
        if task and here.is_relative_to(hall.home / "work" / f"{task}-{seat}"):
            return seat
    real = [s for s in mine if s != "owner"]
    fits = [s for s in real if hall.get("clone", s) and here.is_relative_to(str(hall.get("clone", s)))]
    for group in (real, fits, [s for s in real if s in LEADS and env.role == "master"]):
        if len(group) == 1:
            return group[0]
    if not real:
        raise Refused("You have no seat on this computer yet.", "join")
    raise Refused(f"Several seats live on this computer: {', '.join(real)}.", f"go into the folder of your task, or add --as {real[0]}")
