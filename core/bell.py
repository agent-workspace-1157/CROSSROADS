"""The bell: one line for a seat, and the programs in front that bring it into every other command."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from . import drops
from .gitio import MARK, is_ours, real_program
from .record import Hall
from .settings import ROOT, WINDOWS
from .state import Entry, State

NAMES = ("git", "ls", "cat", "grep", "python", "python3", "node", "npm", "make")


def me() -> str:
    """How an agent calls the program, in one line for every shell."""
    return f"python {(ROOT / 'crossroads.py').as_posix()}"


def ringing(state: State, seat: str) -> list[Entry]:
    """What rings: everything for this seat, and the others in its own group when three of them wait."""
    new, own = state.unread(seat), state.task_of(seat)
    calls = [e for e in new if state.calls(seat, e)]
    group = [e for e in new if own and e.place == own.task and e not in calls]
    return calls + (group if len(group) >= 3 else [])


def line(state: State, seat: str) -> str | None:
    """At most 200 signs."""
    found = ringing(state, seat)
    if not found:
        return None
    first, new = next((e for e in found if state.calls(seat, e)), found[0]), len(state.unread(seat))
    calls = sum(state.calls(seat, e) for e in found)
    whom = "" if not calls else ", one is for you" if calls == 1 else f", {calls} are for you"
    head, end = f"[CROSSROADS] {new} new{whom}: {first.by}: ", f" Read: {me()} read"
    text = " ".join(first.text.split())
    room = max(20, 198 - len(head) - len(end))
    return head + (text if len(text) <= room else text[:room - 3] + "...") + end


def line_of(hall: Hall, state: State) -> str | None:
    """The line for this seat, out of the hall, and for the master also out of the drops."""
    return line(state, hall.seat) or (drops.line(hall.home, me()) if hall.seat == "master" else None)


def place_of(hall: Hall, seat: str | None = None) -> Path:
    return hall.home / "bell" / (seat or hall.seat)


def update(hall: Hall, state: State) -> None:
    """The keeper puts the line into the bell file. An empty file means: it rang at this time. No file: nothing is there."""
    file, last = place_of(hall), hall.get("rang") or ""
    text = line_of(hall, state)
    file.parent.mkdir(parents=True, exist_ok=True)
    if text is None:
        file.unlink(missing_ok=True)
        return
    if text == last and file.exists() and (file.stat().st_size or time.time() - file.stat().st_mtime < state.seconds("bellSeconds")):
        return
    fresh = file.with_name(f"{file.name}.{os.getpid()}.new")  # The keeper and a command can write at the same moment.
    fresh.write_text(text + "\n", encoding="utf-8", newline="\n")
    os.replace(fresh, file)
    hall.put(rang=text)


def look_again(hall: Hall) -> None:
    """After something was read, the line is another one, or gone."""
    try:
        update(hall, hall.load())
    except OSError:
        pass


def take(hall: Hall, state: State) -> str | None:
    """The line for the end of a command, and never twice within `bellSeconds` (B3)."""
    try:
        update(hall, state)
        file = place_of(hall)
        if not file.exists() or not file.stat().st_size:
            return None
        file.write_bytes(b"")
    except OSError:  # The keeper has just taken or changed the file. A bell never breaks a command.
        return None
    return line_of(hall, state)


# --- the programs in front


def script(bell: Path, real: str) -> str:
    """Only words of the shell inside, so it can never call itself (B5)."""
    def quote(text: str) -> str:
        return "'" + text.replace("'", "'\\''") + "'"
    return f"""#!/bin/sh
{MARK}
b={quote(str(bell))}
if [ -s "$b" ] && [ -z "$CROSSROADS_QUIET$CROSSROADS_INSIDE" ]; then
  IFS= read -r l < "$b" && : > "$b" && printf '%s\\n' "$l" >&2
fi
exec {quote(real)} "$@"
"""


def wanted(hall: Hall) -> bool:
    return not WINDOWS and (hall.env.role == "agent" and hall.env.bell != "off" or hall.env.bell == "on")


def put_in_front(hall: Hall) -> list[str]:
    """Writes the programs in front into the first folder of PATH that fits. A file that is not ours is never overwritten (B4)."""
    if not wanted(hall):
        return []
    made: list[str] = list(hall.get("front") or [])
    folders = list(dict.fromkeys(Path(f).absolute() for f in os.environ.get("PATH", "").split(os.pathsep) if f))
    for name in NAMES:
        real = real_program(name)
        if real is None:
            continue
        for folder in folders:
            file = folder / name
            if str(file) == real:
                break
            if file.exists() and not is_ours(file) or not folder.is_dir() or not os.access(folder, os.W_OK):
                continue
            fresh = folder / f".{name}.crossroads"
            fresh.write_text(script(place_of(hall), real), encoding="utf-8")
            fresh.chmod(0o755)
            os.replace(fresh, file)  # At once, because somebody can run the old one at this moment.
            made = [*dict.fromkeys([*made, str(file)])]
            break
    hall.put(front=made)
    return made


def take_out(hall: Hall) -> None:
    for name in hall.get("front") or []:
        if is_ours(Path(name)):
            Path(name).unlink(missing_ok=True)
    hall.put(front=None)
    place_of(hall).unlink(missing_ok=True)


def streams() -> None:
    """Every text comes in and goes out unchanged, also on a Windows console (X2)."""
    for stream in (sys.stdout, sys.stderr, sys.stdin):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
