"""The record: make events, keep them in the outbox, push them, fetch the logs of all others."""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Iterator

from . import gitio, rules
from .settings import Env, Lock, Refused, short_name, stamp, unstamp, writer_name
from .state import LEADS, Event, State, compute, order, seat_of

FAR = "refs/crossroads"
MAIN = "refs/main"
PER_FILE = 500
OUTBOX = """
CREATE TABLE IF NOT EXISTS events(writer TEXT, n INTEGER, body TEXT, PRIMARY KEY(writer, n));
CREATE TABLE IF NOT EXISTS pushed(writer TEXT PRIMARY KEY, n INTEGER);
CREATE TABLE IF NOT EXISTS mine(seat TEXT, name TEXT, value TEXT, PRIMARY KEY(seat, name));
CREATE TABLE IF NOT EXISTS files(writer TEXT, sha TEXT, name TEXT, size INTEGER, PRIMARY KEY(writer, sha));
CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, seat TEXT, kind TEXT, open INTEGER, note TEXT);
CREATE TABLE IF NOT EXISTS clones(path TEXT PRIMARY KEY, hooks TEXT);
"""
STATE = """
CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY, body TEXT);
CREATE TABLE IF NOT EXISTS logs(writer TEXT PRIMARY KEY, tip TEXT, n INTEGER);
CREATE TABLE IF NOT EXISTS refs(name TEXT PRIMARY KEY, sha TEXT, body TEXT, seen REAL);
CREATE TABLE IF NOT EXISTS meta(name TEXT PRIMARY KEY, value REAL);
CREATE TABLE IF NOT EXISTS commits(sha TEXT PRIMARY KEY, at REAL, seat TEXT, task TEXT, files TEXT);
CREATE TABLE IF NOT EXISTS saves(sha TEXT PRIMARY KEY, at REAL, seat TEXT, task TEXT);
"""
_cache: dict[str, tuple[tuple[int, int, str], State]] = {}
_guard = threading.Lock()


class Gone(Refused):
    """The seat of this computer was given to another one (S5)."""

    def __init__(self, seat: str) -> None:
        super().__init__("Your seat was given to another computer. Your work is saved.", f"join {seat}, or: join")


def open_base(path: Path, script: str, careful: bool) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    base = sqlite3.connect(path, timeout=15, isolation_level=None, check_same_thread=False)
    try:
        base.execute(f"PRAGMA synchronous={'FULL' if careful else 'OFF'}")
        there = base.execute("SELECT count(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
    except sqlite3.DatabaseError:
        base.close()
        raise
    if not there or "commits" in script:
        base.executescript(script)  # The state can be of an older version, and lack a table.
    return base


class Hall:
    """Everything that one seat on this computer needs to read and to write the record."""

    def __init__(self, env: Env, seat: str = "") -> None:
        self.env, self.seat, self.home, self.bare = env, seat, env.home, env.home / "git"
        gitio.make_bare(self.bare)
        self.outbox = open_base(self.home / "outbox.db", OUTBOX, True)
        try:
            self.base = open_base(self.home / "state.db", STATE, False)
        except sqlite3.DatabaseError as error:
            if "locked" in str(error):
                raise
            (self.home / "state.db").unlink(missing_ok=True)
            self.base = open_base(self.home / "state.db", STATE, False)
        if not self.base.execute("SELECT 1 FROM meta WHERE name='absorbed'").fetchone():
            self.absorb()

    def close(self) -> None:
        self.outbox.close()
        self.base.close()

    # --- what this computer knows about its own seat

    def get(self, name: str, seat: str | None = None) -> Any:
        row = self.outbox.execute("SELECT value FROM mine WHERE seat=? AND name=?", (seat or self.seat, name)).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, **values: Any) -> None:
        self.outbox.executemany("INSERT OR REPLACE INTO mine VALUES(?,?,?)", [(self.seat, k, json.dumps(v)) for k, v in values.items()])

    def mine(self) -> list[str]:
        """The seats that live on this computer."""
        return [s for (s,) in self.outbox.execute("SELECT seat FROM mine WHERE name='writer' AND value!='null' ORDER BY seat")]

    @property
    def writer(self) -> str:
        return str(self.get("writer") or "")

    @property
    def role(self) -> str:
        return self.seat if self.seat in LEADS else "agent"

    def begin(self) -> None:
        """A new writer for this seat on this computer."""
        for name in ("gone", "busyUntil", "busyWith", "dirtySince", "saved", "doing", "taskRef", "taskPushed"):
            self.put(**{name: None})
        self.put(writer=writer_name(self.seat), active=time.time(), lastCommand=time.time())

    # --- making events

    def append(self, kind: str, *, as_system: str = "", **fields: Any) -> Event:
        """Makes an event. When this returns, it is on the disk and is never lost (R3). `as_system` is the key of SYSTEM."""
        body = {"kind": kind, **fields}
        if gitio.holds_key(json.dumps(body, ensure_ascii=False).encode("utf-8", "replace"), self.env):
            raise Refused("A key stands in this text, or something that looks like one. Nothing was sent.", "take it out, and send it again")
        if self.get("gone"):
            raise Gone(self.seat)
        writer = self.writer
        self.outbox.execute("BEGIN IMMEDIATE")
        try:
            number = self.outbox.execute("SELECT coalesce(max(n),0)+1 FROM events WHERE writer=?", (writer,)).fetchone()[0]
            own = self.outbox.execute("SELECT value FROM mine WHERE seat='' AND name='clock'").fetchone()
            known = self.base.execute("SELECT value FROM meta WHERE name='clock'").fetchone()
            clock = int(max(json.loads(own[0]) if own else 0, known[0] if known else 0)) + 1
            event: Event = {"v": 1, "id": f"{writer}:{number}", "clock": clock, "at": stamp(), "by": "SYSTEM" if as_system else self.seat, "as": "system" if as_system else self.role, **body}
            if as_system:
                event["key"] = as_system
            self.outbox.execute("INSERT INTO events VALUES(?,?,?)", (writer, number, json.dumps(event, ensure_ascii=False)))
            self.outbox.execute("INSERT OR REPLACE INTO mine VALUES('','clock',?)", (str(clock),))
            self.outbox.execute("COMMIT")
        except BaseException:
            self.outbox.execute("ROLLBACK")
            raise
        if not as_system and kind != "read":
            self.put(active=time.time())
        return event

    def name(self, letter: str, state: State) -> str:
        known = {*state.names, *state.tasks, *state.topics, *state.questions, *state.deliveries, *state.news, *state.receipts}
        while (made := short_name(letter)) in known:
            pass
        return made

    def attach(self, data: bytes, name: str) -> dict[str, Any]:
        """Keeps a file, so that the next push takes it along."""
        if Path(name).name.lower().startswith(".env") or gitio.holds_key(data, self.env):
            raise Refused(f"A key stands in {name}, or something that looks like one. Nothing was sent.", "take it out, and send it again")
        if len(data) > 20 * 2**20:
            raise Refused(f"{name} is larger than 20 MB.", "send a smaller one")
        sha = hashlib.sha256(data).hexdigest()
        place = self.home / "files" / sha
        place.parent.mkdir(exist_ok=True)
        place.write_bytes(data)
        self.outbox.execute("INSERT OR REPLACE INTO files VALUES(?,?,?,?)", (self.writer, sha, Path(name).name, len(data)))
        made = {"file": sha, "name": Path(name).name, "size": len(data)}
        self.put(**{f"file {sha}": made})
        return made

    def attached(self, sha: str) -> bytes | None:
        place = self.home / "files" / sha
        if place.is_file():
            return place.read_bytes()
        for (writer,) in self.base.execute("SELECT writer FROM logs"):
            found = gitio.git(["cat-file", "blob", f"{FAR}/log/{writer}:files/{sha}"], cwd=self.bare, check=False)
            if found.code == 0:
                return found.out
        return None

    # --- pushing

    def waiting(self) -> int:
        """How many events of this computer did not reach the remote yet. Those of a seat that is gone stay here."""
        gone = {s for s in self.mine() if self.get("gone", s)}
        rows = self.outbox.execute("SELECT e.writer, count(*) FROM events e LEFT JOIN pushed p ON p.writer=e.writer WHERE e.n > coalesce(p.n,0) GROUP BY e.writer")
        live = {self.get("writer", s) for s in self.mine() if s not in gone}
        return sum(n for w, n in rows if w in live)

    def own(self, what: str) -> str:
        return f"refs/own/{self.writer}/{what}"

    def own_refs(self) -> dict[str, str]:
        """What this writer has on this computer: log, save and task. The log on the remote counts when the own one is gone."""
        found = {what: gitio.parse(self.own(what), self.bare) for what in ("log", "save", "task")}
        found["log"] = found["log"] or gitio.parse(f"{FAR}/log/{self.writer}", self.bare)
        return {what: sha for what, sha in found.items() if sha}

    def log_commit(self, number: int, parent: str | None) -> tuple[str, str | None, str, dict[str, bytes]] | None:
        """The next commit of the log. Its files are written again out of the outbox, so nothing can be in it twice (R4)."""
        done = self.outbox.execute("SELECT n FROM pushed WHERE writer=?", (self.writer,)).fetchone()
        first = (done[0] if done else 0) // PER_FILE
        if number <= (done[0] if done else 0):
            return None
        files: dict[str, bytes] = {}
        for i in range(first, (number - 1) // PER_FILE + 1):
            rows = self.outbox.execute("SELECT body FROM events WHERE writer=? AND n>? AND n<=? ORDER BY n", (self.writer, i * PER_FILE, min(number, (i + 1) * PER_FILE)))
            files[f"{i + 1:04}.jsonl"] = "".join(body + "\n" for (body,) in rows).encode()
        for (sha,) in self.outbox.execute("SELECT sha FROM files WHERE writer=?", (self.writer,)):
            files[f"files/{sha}"] = (self.home / "files" / sha).read_bytes()
        return self.own("log"), parent, f"{number} events", files

    def sign(self) -> dict[str, Any]:
        number = int(self.get("signs") or 0) + 1
        self.put(signs=number)
        names = {"active": "active", "busyUntil": "busyUntil", "busyWith": "busyWith", "doing": "doing", "computer": "computer", "savedAt": "savedAt"}
        return {"n": number, "t": time.time(), "writer": self.writer, "seat": self.seat, **{k: self.get(v) for k, v in names.items() if self.get(v) is not None}}

    def push(self, more: dict[str, str] | None = None, leases: dict[str, str] | None = None, timeout: float = 10) -> dict[str, str]:
        """One push takes everything together: the log, the sign of life, the save, and `more` (local reference: remote one).

        The seat stands in it with its old value as condition. Somebody else has it now? Then nothing at all is written (S5).
        """
        if self.get("gone"):
            raise Gone(self.seat)
        with closing_lock(self.home, "net", 12):
            number = self.outbox.execute("SELECT coalesce(max(n),0) FROM events WHERE writer=?", (self.writer,)).fetchone()[0]
            have = self.own_refs()
            log = self.log_commit(number, have.get("log"))
            sign = json.dumps(self.sign())
            commits = [(self.own("alive"), None, sign, {"alive.json": sign.encode()})]
            gitio.import_commits(self.bare, commits + ([log] if log else []))
            specs = {f"+{self.own('alive')}": f"{FAR}/alive/{self.writer}"}
            for what in ("log", "save"):
                if what in have or what == "log" and log:
                    specs[self.own(what)] = f"{FAR}/{what}/{self.writer}"
            if self.get("taskRef") and have.get("task") != self.get("taskPushed"):
                specs["+" + self.own("task")] = str(self.get("taskRef"))
            specs |= more or {}
            conditions = dict(leases or {})
            if self.seat != "owner":
                seat, sha = f"{FAR}/seat/{self.seat}", str(self.get("seatSha"))
                specs.setdefault(self.own("seat"), seat)
                conditions.setdefault(seat, sha)
            answer = gitio.push(self.env, self.bare, [f"{a}:{b}" for a, b in specs.items()], conditions, atomic=True, timeout=timeout)
            self.meta(reached=time.time(), failed=0)
            if answer.get(str(self.get("taskRef"))) == "ok":
                self.put(taskPushed=have.get("task"))
            if answer.get(f"{FAR}/log/{self.writer}") == "ok":
                self.outbox.executemany("DELETE FROM files WHERE writer=? AND sha=?", [(self.writer, name[6:]) for name in (log[3] if log else {}) if name.startswith("files/")])
                self.outbox.execute("INSERT OR REPLACE INTO pushed VALUES(?,?)", (self.writer, number))
            if self.seat != "owner" and "stale" in answer.get(f"{FAR}/seat/{self.seat}", "") and not (more and self.own("seat") in more):
                self.put(gone=time.time())
                raise Gone(self.seat)
            return answer

    def push_last_save(self) -> None:
        """The only thing that a computer without its seat still writes."""
        if gitio.parse(self.own("save"), self.bare):
            with closing_lock(self.home, "net", 12):
                gitio.push(self.env, self.bare, [f"{self.own('save')}:{FAR}/save/{self.writer}"])

    def send(self) -> bool:
        """Pushes now. Without a network, everything is kept, and the keeper sends it later."""
        if not self.env.local and time.time() - self.known("failed") < 10:
            return False  # The fetch of this command has just failed. Waiting a second time helps nobody (X4).
        try:
            return "ok" in self.push().get(f"{FAR}/log/{self.writer}", "ok")
        except gitio.Offline:
            self.meta(failed=time.time())
            return False

    def take_away(self, ref: str, old: str) -> bool:
        """Deletes a reference when it still has its old value. Only one computer succeeds."""
        with closing_lock(self.home, "net", 12):
            return gitio.push(self.env, self.bare, [f":{FAR}/{ref}"], {f"{FAR}/{ref}": old}).get(f"{FAR}/{ref}") == "ok"

    # --- fetching

    def meta(self, **values: float) -> None:
        self.base.executemany("INSERT OR REPLACE INTO meta VALUES(?,?)", list(values.items()))

    def known(self, name: str) -> float:
        row = self.base.execute("SELECT value FROM meta WHERE name=?", (name,)).fetchone()
        return float(row[0]) if row else 0.0

    def sync(self, timeout: float = 8) -> bool:
        """Fetches the record and the main version. False: the remote was not reached."""
        asked = time.time()
        with closing_lock(self.home, "net", 12):
            if self.known("synced") > asked:
                return True
            if not self.known("synced"):
                self.take_from_clone()
            specs = [f"+{FAR}/{part}/*:{FAR}/{part}/*" for part in ("log", "seat", "alive", "claim")]
            try:
                began = time.time()
                gitio.git(["fetch", "--prune", "--no-tags", "--no-write-fetch-head", "-q", self.env.repo, *specs, f"+refs/heads/{self.env.main}*:{MAIN}/{self.env.main}*"], cwd=self.bare,
                          timeout=timeout if self.known("synced") else 600, net=self.env)
            except gitio.Offline:
                self.meta(failed=time.time())
                return False
            self.meta(reached=time.time(), failed=0)
            self.absorb()
            self.meta(synced=began)
        if self.seat and self.seat != "owner" and self.get("writer") and not self.get("gone") and self.get("seatSha") and self.seat_writer(self.seat) != self.writer:
            self.put(gone=time.time())
        return True

    def take_from_clone(self) -> None:
        """Before the first fetch: the main version out of the clone in which the command was started. So a large repository is not downloaded twice."""
        here, far = Path.cwd(), f"refs/remotes/origin/{self.env.main}"
        origin = gitio.git(["remote", "get-url", "origin"], cwd=here, check=False).text
        if re.sub(r"://[^/@]*@", "://", origin) != self.env.repo or not gitio.parse(far, here):
            return
        gitio.git(["fetch", "-q", "--no-tags", "--no-write-fetch-head", str(here), f"+{far}:{MAIN}/{self.env.main}"], cwd=self.bare, check=False, timeout=300)

    def main(self) -> str | None:
        """The newest main version that this computer knows."""
        return gitio.parse(f"{MAIN}/{self.env.main}", self.bare)

    def absorb(self) -> None:
        """Takes the fetched references into the database."""
        rows = gitio.git(["for-each-ref", "--format=%(refname)%00%(objectname)%00%(contents)%01", FAR], cwd=self.bare).out.decode("utf-8", "replace").split("\x01")
        refs: dict[str, tuple[str, str]] = {}
        for row in rows:
            part = row.strip("\n").split("\0")
            if len(part) == 3:
                refs[part[0][len(FAR) + 1:]] = (part[1], part[2].strip())
        logs = {name[4:]: sha for name, (sha, _) in refs.items() if name.startswith("log/")}
        have = {w: (tip, n) for w, tip, n in self.base.execute("SELECT writer, tip, n FROM logs")}
        fresh = {w: tip for w, tip in logs.items() if have.get(w, ("", 0))[0] != tip}
        found = list(self.read_logs({w: (tip, have.get(w, ("", 0))[1]) for w, tip in fresh.items()})) if fresh else []
        now = time.time()
        old = {name: (sha, seen) for name, sha, seen in self.base.execute("SELECT name, sha, seen FROM refs")}
        self.base.execute("BEGIN IMMEDIATE")
        self.base.executemany("INSERT OR IGNORE INTO events VALUES(?,?)", [(e["id"], json.dumps(e, ensure_ascii=False)) for e in found])
        for writer, tip in fresh.items():
            most = max((order(e)[2] for e in found if str(e["id"]).startswith(writer + ":")), default=have.get(writer, ("", 0))[1])
            self.base.execute("INSERT OR REPLACE INTO logs VALUES(?,?,?)", (writer, tip, most))
        self.base.execute("DELETE FROM refs")
        for name, (sha, body) in refs.items():
            if name.split("/")[0] in ("seat", "alive", "claim"):
                seen = now if name in old and old[name][0] != sha else old[name][1] if name in old else min(now, first_sight(body, now))
                self.base.execute("INSERT INTO refs VALUES(?,?,?,?)", (name, sha, body, seen))
        clock = max((int(e["clock"]) for e in found), default=0)
        self.base.execute("INSERT OR REPLACE INTO meta VALUES('clock', ?)", (max(clock, self.known("clock")),))
        self.base.execute("INSERT OR REPLACE INTO meta VALUES('absorbed', 1)")
        self.base.execute("COMMIT")

    def read_logs(self, wanted: dict[str, tuple[str, int]]) -> Iterator[Event]:
        """The new events of these logs: for each writer the tip, and how many events are known."""
        asked = [(writer, f"{tip}:{i + 1:04}.jsonl") for writer, (tip, known) in wanted.items() for i in range(known // PER_FILE, known // PER_FILE + 200)]
        while asked:
            batch, asked = [a for a in asked if a[1].endswith(asked[0][1][-10:])], [a for a in asked if not a[1].endswith(asked[0][1][-10:])]
            out = gitio.git(["cat-file", "--batch"], cwd=self.bare, data="".join(name + "\n" for _, name in batch).encode()).out
            place, ended = 0, set()
            for writer, name in batch:
                line = out.index(b"\n", place)
                head, place = out[place:line], line + 1
                if head.endswith(b"missing"):
                    ended.add(writer)
                    continue
                size = int(head.rsplit(b" ", 1)[1])
                yield from good_events(out[place:place + size], writer)
                place += size + 1
            asked = [a for a in asked if a[0] not in ended]

    # --- reading

    def refs(self, part: str) -> dict[str, tuple[str, dict[str, Any], float]]:
        """The references below `part`: name, hash, what stands in it, and when it changed for the last time."""
        found = {}
        for name, sha, body, seen in self.base.execute("SELECT name, sha, body, seen FROM refs WHERE name LIKE ?", (part + "/%",)):
            try:
                found[name[len(part) + 1:]] = (sha, json.loads(body), seen)
            except ValueError:
                continue
        return found

    def seat_writer(self, seat: str) -> str | None:
        found = self.refs("seat").get(seat)
        return str(found[1].get("writer")) if found else None

    def load(self) -> State:
        """The state out of all events: the fetched ones, and the own ones that wait in the outbox."""
        live = [self.get("writer", s) for s in self.mine() if not self.get("gone", s)]
        count = self.base.execute("SELECT count(*) FROM events").fetchone()[0]
        marks = ",".join("?" * len(live))
        own = self.outbox.execute(f"SELECT count(*) FROM events WHERE writer IN ({marks})", live).fetchone()[0]
        signature, place = (count, own, ",".join(live)), str(self.home)
        with _guard:
            if place in _cache and _cache[place][0] == signature:
                return _cache[place][1]
        bodies = [b for (b,) in self.base.execute("SELECT body FROM events")] + [b for (b,) in self.outbox.execute(f"SELECT body FROM events WHERE writer IN ({marks})", live)]
        state = compute(json.loads("[" + ",".join(bodies) + "]"))
        with _guard:
            _cache[place] = (signature, state)
        return state

    def people(self, state: State) -> dict[str, rules.Health]:
        """How each taken seat stands."""
        seats, signs, found = self.refs("seat"), self.refs("alive"), {}
        for seat, (_, body, seen) in seats.items():
            writer = str(body.get("writer"))
            _, sign, seen = signs.get(writer, ("", {"t": body.get("t", 0), "writer": writer}, seen))
            if writer == self.get("writer", seat) and not self.get("gone", seat):
                sign, seen = sign | {k: self.get(k, seat) for k in ("active", "busyUntil", "busyWith", "doing") if self.get(k, seat) is not None}, max(seen, time.time() - 1)
                sign["t"] = time.time()
            found[seat] = rules.health(state, {**sign, "writer": writer}, seen, time.time(), len(seats))
        return found

    def away(self, state: State) -> rules.Health | None:
        """The last sign of the master when it is not there, or None when it is there."""
        master = self.people(state).get("master")
        if master and master.state == "working":
            return None
        return master or rules.Health("free", True, max((unstamp(w["at"]) for w in state.writers.values() if w["seat"] == "master"), default=0))


def first_sight(body: str, now: float) -> float:
    """A computer that has just begun to look takes the time inside of the sign."""
    try:
        return float(json.loads(body).get("t", now))
    except (ValueError, TypeError, AttributeError):
        return now


def good_events(data: bytes, writer: str) -> Iterator[Event]:
    for line in data.decode("utf-8", "replace").split("\n"):
        try:
            event = json.loads(line)
            if str(event["id"]).rsplit(":", 1)[0] == writer and seat_of(writer) and event["kind"] and order(event):
                yield event
        except (ValueError, KeyError, TypeError, IndexError):
            continue


class closing_lock:
    """Never more than one speaks with the remote at a time on this computer."""

    def __init__(self, home: Path, name: str, wait: float) -> None:
        self.lock = Lock(home, name, wait)

    def __enter__(self) -> None:
        if not self.lock.take():
            raise gitio.Offline("another command of this computer still speaks with the remote")

    def __exit__(self, *_: object) -> None:
        self.lock.free()
