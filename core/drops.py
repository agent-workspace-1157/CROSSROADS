"""The drop: a long text and files of the owner, before they are tasks. Only the owner and the master reach it (O2).

Nothing of it ever leaves this computer before its release (O1): it lies in `<home>/drops/`, and nothing in this file knows the record or the remote.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from .settings import Lock, Refused, short_name, stamp
from .state import State, Task

Drop = dict[str, Any]
SIGNS = 1_000_000
BYTES = 20 * 2**20
FIELDS = ("title", "topic", "goal", "files", "proof", "minutes", "agents", "waitsFor", "freeMilestones", "confirm", "milestones", "attached")


def place(home: Path, name: str = "") -> Path:
    return home / "drops" / name


def load(home: Path, name: str) -> Drop:
    """One drop. A name that is not there is a LookupError."""
    if not re.fullmatch(r"W-\w{4}", name) or not (place(home, name) / "drop.json").is_file():
        raise LookupError(name)
    found: Drop = json.loads((place(home, name) / "drop.json").read_text(encoding="utf-8"))
    return found


def every(home: Path) -> list[Drop]:
    """All drops, the one with the newest change first."""
    names = [p.name for p in place(home).glob("W-*") if (p / "drop.json").is_file()]
    return sorted((load(home, n) for n in names), key=lambda d: (d["last"], d["id"]), reverse=True)


def write_whole(path: Path, data: bytes) -> None:
    """Under another name first, so that a kill never leaves half of a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = path.with_name(f"{path.name}.{os.getpid()}.new")
    with open(fresh, "wb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())
    os.replace(fresh, path)


@contextmanager
def changing(home: Path, name: str) -> Iterator[Drop]:
    """One drop, for this process alone. It is written when nothing went wrong."""
    lock = Lock(home, f"drop-{name}", 60)
    load(home, name)
    if not lock.take():
        raise Refused(f"{name} is being changed by somebody else.", "try it again in a minute")
    try:
        drop = load(home, name)
        yield drop
        write_whole(place(home, name) / "drop.json", json.dumps(drop, ensure_ascii=False, indent=1).encode())
    finally:
        lock.free()


def touched(drop: Drop, by: str) -> dict[str, Any]:
    """Marks that something happened. `rev` counts up, and says what somebody has not seen yet. Who writes has seen everything."""
    drop["rev"] += 1
    drop["last"], drop["seen"][by] = stamp(), drop["rev"]
    return {"by": by, "at": drop["last"], "rev": drop["rev"]}


def check_text(text: str) -> None:
    if not text.strip():
        raise Refused("The text is empty.", "write what you want to have")
    if len(text) > SIGNS:
        raise Refused(f"The text has {len(text)} signs, and at most {SIGNS} go in.", "add the rest as a file")


# --- files


def keep_file(home: Path, data: bytes, name: str) -> dict[str, Any]:
    """Keeps a file for a drop that is not there yet. It never goes to the files that are pushed."""
    if len(data) > BYTES:
        raise Refused(f"{name} is larger than 20 MB.", "send a smaller one")
    made: dict[str, Any] = {"file": hashlib.sha256(data).hexdigest(), "name": Path(name).name, "size": len(data)}
    write_whole(place(home, "new") / made["file"], data)
    write_whole(place(home, "new") / f"{made['file']}.json", json.dumps(made).encode())
    return made


def file_path(home: Path, sha: str) -> Path | None:
    """Where a file lies: with its drop, or with those that wait for one."""
    if not re.fullmatch(r"[0-9a-f]{64}", sha):
        return None
    return next((p for p in (place(home, "new") / sha, *place(home).glob(f"W-*/files/{sha}")) if p.is_file()), None)


def take_files(home: Path, drop: Drop, items: list[Any]) -> list[dict[str, Any]]:
    """Puts files to their drop: the ids of uploaded ones, or what is known about them."""
    made = []
    for item in items:
        sha = str(item["file"] if isinstance(item, dict) else item)
        path, note = file_path(home, sha), place(home, "new") / f"{sha}.json"
        if path is None:
            raise Refused("This file is not known.", "upload it again")
        known = item if isinstance(item, dict) and item.get("name") else json.loads(note.read_text(encoding="utf-8")) if note.is_file() else \
            next((f for d in every(home) for f in all_files(d) if f["file"] == sha), {"name": "file"})
        target = place(home, str(drop["id"])) / "files" / sha
        if not target.is_file():
            write_whole(target, path.read_bytes())
        made.append({"file": sha, "name": Path(str(known["name"])).name, "size": target.stat().st_size})
    return made


def all_files(drop: Drop) -> list[dict[str, Any]]:
    """Every file of a drop once."""
    rows = [*drop["files"], *(f for n in drop["notes"] for f in n["files"]), *(f for d in drop["drafts"] for f in d["attached"])]
    return list({f["file"]: f for f in rows}.values())


# --- what is done with a drop


def new(home: Path, by: str, text: str, topic: str | None, files: list[Any]) -> Drop:
    check_text(text)
    while place(home, name := short_name("W")).exists():
        pass
    drop: Drop = {"id": name, "by": by, "at": stamp(), "last": "", "text": text, "topic": topic or None, "files": [], "notes": [], "drafts": [], "closed": None, "rev": 0, "seen": {"owner": 0, "master": 0}, "opened": by == "master"}
    drop["rev_of_text"] = touched(drop, by)["rev"]
    drop["files"] = take_files(home, drop, files)
    write_whole(place(home, name) / "drop.json", json.dumps(drop, ensure_ascii=False, indent=1).encode())
    return drop


def read(home: Path, name: str, who: str) -> Drop:
    """Gives a drop to the owner or the master, who has read it then."""
    drop = load(home, name)
    if drop["seen"][who] >= drop["rev"] and (drop["opened"] or who != "master"):
        return drop
    with changing(home, name) as drop:
        drop["seen"][who], drop["opened"] = drop["rev"], drop["opened"] or who == "master"
    return drop


def say(home: Path, name: str, by: str, text: str, files: list[Any]) -> None:
    check_text(text)
    with changing(home, name) as drop:
        drop["notes"].append({"text": text, "files": take_files(home, drop, files), **touched(drop, by)})


def find(drop: Drop, n: int) -> Drop:
    found: Drop | None = next((d for d in drop["drafts"] if d["n"] == n), None)
    if found is None:
        raise Refused(f"{drop['id']} has no draft {n}.", "look at it again")
    return found


def put_draft(home: Path, name: str, by: str, fields: dict[str, Any], n: int | None) -> int:
    """A new draft, or other fields for one that is not out yet."""
    with changing(home, name) as drop:
        if drop["closed"]:
            raise Refused(f"{name} is closed.", "open a new one")
        if "attached" in fields:
            fields["attached"] = take_files(home, drop, fields["attached"])
        if n is None:
            n = max((d["n"] for d in drop["drafts"]), default=0) + 1
            draft = {"n": n, "attached": drop["files"], "task": None, "asked": None}
            drop["drafts"].append(draft)
        else:
            draft = find(drop, n)
            if draft["state"] == "out":
                raise Refused(f"Draft {n} is a task already: {draft['task']}.", f"change {draft['task']}")
        draft.update({k: v for k, v in fields.items() if k in FIELDS})
        draft.update(state="draft", reason="", **touched(drop, by))
    return n


def send_back(home: Path, name: str, by: str, n: int, reason: str) -> None:
    if not reason.strip():
        raise Refused("The reason is empty.", "say what must be another way")
    with changing(home, name) as drop:
        draft = find(drop, n)
        if draft["state"] == "out":
            raise Refused(f"Draft {n} is a task already: {draft['task']}.", "change the task")
        draft.update(state="back", reason=reason, **touched(drop, by))


def close(home: Path, name: str, by: str, reason: str) -> None:
    with changing(home, name) as drop:
        drop["closed"] = {"reason": reason, **touched(drop, by)}


# --- looking


def state_of(drop: Drop, state: State) -> str:
    """How far a drop is. It is never written down, so it cannot be wrong."""
    drafts = [d["state"] for d in drop["drafts"]]
    if drop["closed"]:
        return "closed"
    if "draft" in drafts:
        return "ready"
    if drafts and "back" not in drafts:
        tasks: list[Task | None] = [state.tasks.get(str(d["task"])) for d in drop["drafts"]]
        return "done" if all(t is not None and t.state == "done" for t in tasks) else "out"
    return "talk" if drop["opened"] else "new"


def fresh(drop: Drop, who: str) -> list[tuple[str, dict[str, Any]]]:
    """What somebody else did, and `who` has not read: `text`, `note`, `draft`, `back`, `out` or `closed`."""
    seen = drop["seen"][who]
    rows = [("text", {"by": drop["by"], "rev": drop["rev_of_text"], "text": drop["text"]}), *(("note", n) for n in drop["notes"]), *((d["state"], d) for d in drop["drafts"])]
    rows += [("closed", drop["closed"])] if drop["closed"] else []
    return [(what, x) for what, x in rows if x["by"] != who and x["rev"] > seen]


def waiting(home: Path, who: str) -> list[Drop]:
    return [d for d in every(home) if fresh(d, who)] if place(home).is_dir() else []


def line(home: Path, call: str) -> str | None:
    """What ends `wait` of the master."""
    found = waiting(home, "master")
    if not found:
        return None
    what, row = fresh(found[0], "master")[-1]
    words = {"text": "a new drop", "note": "the owner wrote in a drop", "back": "a draft came back", "out": "a draft was released", "draft": "the owner changed a draft", "closed": "a drop was closed"}
    text = " ".join(str(row.get("text") or row.get("reason") or row.get("title") or "").split())
    return f"[CROSSROADS] {words[what]}: {text[:60]} Read: {call} drop {found[0]['id']}"


def mark(home: Path) -> str:
    """Changes when anything in any drop changes."""
    return " ".join(f"{d['id']}:{d['rev']}:{d['seen']['owner']}:{d['opened']}" for d in every(home)) if place(home).is_dir() else ""
