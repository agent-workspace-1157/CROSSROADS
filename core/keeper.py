"""The background program of a seat: saves, pushes, fetches, rings, and goes on with what was cut off."""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from . import bell, gitio, rules, system, work
from .record import Gone, Hall
from .settings import ROOT, SPEED, Env, Lock, Refused, stamp
from .state import State

FETCH = max(3.0, 30 / SPEED)
HOURS = 12 * 3600
PAUSES = (5, 10, 20, 40, 60)


def start(home: Path, *words: str) -> None:
    """Starts this program by itself, so that it does not die with the command that started it."""
    program = getattr(sys, "_base_executable", "") or sys.executable  # In a virtual environment on Windows, python.exe only starts this one.
    command, options = [program, "-X", "utf8", str(ROOT / "crossroads.py"), *words], dict[str, Any]()
    home.mkdir(parents=True, exist_ok=True)
    options.update(cwd=home, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
    if sys.platform != "win32":
        subprocess.Popen(command, start_new_session=True, **options)
        return
    flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
    try:
        subprocess.Popen(command, creationflags=flags | subprocess.CREATE_BREAKAWAY_FROM_JOB, **options)
    except OSError:
        subprocess.Popen(command, creationflags=flags, **options)


def wake(hall: Hall) -> None:
    """Starts the keeper when it is dead."""
    lock = Lock(hall.home, f"keeper-{hall.seat}")
    if lock.take():
        lock.free()
        start(hall.home, "_keeper", hall.seat)


def note(hall: Hall, text: str) -> None:
    """The log: at most 1 MB, and never a key."""
    path = hall.home / "keeper.log"
    if path.exists() and path.stat().st_size > 2**20:
        path.write_bytes(path.read_bytes()[-(2**19):])
    with open(path, "a", encoding="utf-8") as file:
        file.write(f"{stamp()} {hall.seat} {gitio.scrub(text, hall.env)}\n")


def run(env: Env, seat: str) -> None:
    """One for each seat on this computer. The lock is free again when the process dies."""
    lock = Lock(env.home, f"keeper-{seat}", 1)
    if not lock.take():
        return
    hall = Hall(env, seat)
    try:
        Keeper(hall).loop()
    finally:
        hall.close()
        lock.free()


class Keeper:
    def __init__(self, hall: Hall) -> None:
        self.hall, self.fails = hall, 0
        self.next_fetch = self.next_push = self.next_look = 0.0

    def loop(self) -> None:
        hall, writer = self.hall, self.hall.writer
        note(hall, "begins")
        while writer and hall.writer == writer:
            try:
                if hall.get("gone"):
                    self.last_save()
                    break
                if time.time() - float(hall.get("lastCommand") or 0) > HOURS:
                    break
                self.turn()
                self.fails = 0
            except Gone:
                continue
            except gitio.Offline as error:
                pause = PAUSES[min(self.fails, 4)] / SPEED
                self.fails += 1
                self.next_push = self.next_fetch = time.time() + pause
                note(hall, f"not reached, again in {pause:.0f} seconds: {error}")
            except Exception as error:  # noqa: BLE001  (the keeper must live on, whatever one turn brings)
                note(hall, f"{type(error).__name__}: {error}")
                self.next_push = self.next_fetch = time.time() + 2
            time.sleep(0.25 if SPEED > 1 else 1)
        note(hall, "ends")

    def turn(self) -> None:
        hall, now = self.hall, time.time()
        if now >= self.next_push:
            state = hall.load()
            self.next_push = now + rules.push_every(state, len(hall.refs("seat")))
            self.look_after_work(state)
            hall.push(timeout=60)
        if now >= self.next_fetch:
            self.next_fetch = now + FETCH
            if not hall.sync(30):
                raise gitio.Offline("fetch")
            if hall.get("gone"):
                return
            system.duties(hall)
            self.go_on()
        if now >= self.next_look:
            self.next_look = now + 1
            bell.update(hall, hall.load())

    def look_after_work(self, state: State) -> None:
        """Saves the folder, and remembers since when it has changes without a step."""
        hall, task = self.hall, hall_task(self.hall)
        work.save(hall)
        if not task:
            return
        folder, held = work.folder_of(hall, task), state.holder(hall.writer)
        if not (folder / ".git").exists():
            return
        changed = any(work.changes(folder))
        if held and held[0].task == task:
            hall.put(dirtySince=(hall.get("dirtySince") or time.time()) if changed else None)
        elif task in state.tasks and hall.get("saved"):
            hall.push(timeout=60)
            hall.put(dirtySince=None)
            if changed:
                hall.put(folderOf=None, folderTask=None)
            else:
                work.drop_folder(hall, task)

    def last_save(self) -> None:
        """The seat is gone: save once more, and nothing else (S5)."""
        for pause in (*PAUSES, *(60,) * 60):
            try:
                work.save(self.hall)
                self.hall.push_last_save()
                return
            except gitio.Offline:
                time.sleep(pause / SPEED)

    def go_on(self) -> None:
        """Proofs and merges that were cut off begin again."""
        for name, kind in self.hall.outbox.execute("SELECT id, kind FROM jobs WHERE open=1 AND seat=?", (self.hall.seat,)).fetchall():
            lock = Lock(self.hall.home, f"job-{name}")
            if lock.take():
                lock.free()
                start(self.hall.home, "_job", self.hall.seat, kind, name)


def hall_task(hall: Hall) -> str:
    return str(hall.get("folderTask") or "")


# --- proofs and merges, in a process of their own


def job(env: Env, seat: str, kind: str, name: str) -> None:
    lock = Lock(env.home, f"job-{name}")
    if not lock.take():
        return
    hall = Hall(env, seat)
    try:
        row = hall.outbox.execute("SELECT open FROM jobs WHERE id=?", (name,)).fetchone()
        if row and row[0]:
            proof(hall, name) if kind == "proof" else bring_in(hall, name)
            hall.outbox.execute("UPDATE jobs SET open=0 WHERE id=?", (name,))
            hall.send()
    except gitio.Offline as error:
        note(hall, f"{kind} {name}: not reached, the keeper begins it again: {error}")
    except Refused as error:
        hall.outbox.execute("UPDATE jobs SET open=0, note=? WHERE id=?", (error.why, name))
        note(hall, f"{kind} {name}: {error.why}")
    except Exception as error:  # noqa: BLE001
        note(hall, f"{kind} {name}: {type(error).__name__}: {error}")
    finally:
        hall.close()
        lock.free()


def proof(hall: Hall, name: str) -> None:
    d = hall.load().deliveries[name]
    if d.state != "proving":
        return
    result, why = work.prove(hall, d)
    if hall.load().deliveries[name].state != "proving":
        return
    if why:
        refuse(hall, name, why)
    else:
        hall.append("delivery", delivery=name, task=d.task, commit=d.commit, base=d.base, proof=result, files=work.counted(hall, d.base, d.commit))


def refuse(hall: Hall, name: str, why: str) -> None:
    todo = "repair it in your folder, then step, then deliver."
    hall.append("refused", as_system=f"refused:{name}", delivery=name, reason=why, text=system.text("refused.md", delivery=name, reason=why, todo=todo))


def bring_in(hall: Hall, name: str) -> None:
    """The merge of a delivery that this seat has confirmed. Cut off and begun again, it does nothing twice."""
    hall.sync(20)
    state = hall.load()
    d = state.deliveries[name]
    if d.state != "merging":
        return
    for q in state.undecided(d.task):
        raise Refused(f"{q.question} is not decided", "")
    sentence = next((str(c["sentence"]) for c in d.confirmed if c["by"] == hall.seat), "")
    commit, why = work.merge(hall, d, state.tasks[d.task].title, sentence)
    if why:
        refuse(hall, name, why)
        return
    hall.append("merged", delivery=name, commit=commit)
    hall.send()
    hall.sync()
    after = hall.load()
    if after.tasks[d.task].state == "done":
        for ref, (sha, _, _) in hall.refs("claim").items():
            if ref.startswith(d.task + "/"):
                hall.take_away(f"claim/{ref}", sha)
        rows = gitio.git(["ls-remote", hall.env.repo, f"refs/crossroads/task/{d.task}/*"], cwd=hall.bare, net=hall.env, timeout=20).text.splitlines()
        for sha, ref in (row.split("\t") for row in rows):
            hall.take_away(ref[len("refs/crossroads/"):], sha)
