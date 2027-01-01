"""What rings for the owner: one thing once, on the page when it is seen, and otherwise as a card on the desktop."""
from __future__ import annotations

import json
import os
import re
import struct
import subprocess
import sys
import threading
import time
import wave
import webbrowser
from pathlib import Path
from typing import Any, Callable

from . import drops, gitio, view
from .settings import ROOT, SPEED, WINDOWS
from .state import LEADS, State

Ring = dict[str, Any]
KINDS = ("message", "question", "notice", "done", "lost")
SEEN = 45  # The page says every 20 seconds that it is seen. After two missing words, it counts as hidden.


def rings(state: State, home: Path) -> dict[str, Ring]:
    """Everything that can ring, each thing with a name that never changes."""
    extra = set(re.split(r"[\s,]+", str(state.settings["deskMessages"])))
    found: dict[str, Ring] = {}

    def ring(name: str, kind: str, title: str, text: str, place: str, seat: str | None = None) -> None:
        found[name] = {"id": name, "kind": kind, "title": title, "text": " ".join(text.split())[:300], "place": place, "state": seat}
    for e in state.entries:
        if e.by == "owner" or e.role == "system":
            continue
        where = state.title_of(e.place)
        if e.kind == "notice":
            ring(e.ids[0], "notice", f"Notice of {e.by}", e.text, "notices")
        elif e.kind == "message" and e.name and ("owner" in e.to or "*" in e.to or e.place in extra):
            ring(e.ids[0], "message", f"{e.by} in {where}", e.text, e.place)
    for q in state.questions.values():
        if q.to in LEADS and q.by != "owner":
            ring(q.question, "question", f"{q.by} asks", f"{q.text} Pick: {q.pick}", q.question)
    for drop in drops.every(home):
        for what, row in [("note", n) for n in drop["notes"]] + [("draft", d) for d in drop["drafts"]]:
            if row["by"] == "master" and (what == "note" or row["state"] == "draft"):
                ring(f"{drop['id']}:{row['rev']}", "question", "The master writes in the drop" if what == "note" else "A draft waits for you", str(row.get("text") or row.get("title") or ""), str(drop["id"]))
    for b in view.box(state) if "waits" in extra else []:
        if b["what"] in ("news", "time") or b["what"] == "delivery" and state.tasks[state.deliveries[str(b["id"])].task].confirm == "master":
            ring(f"waits:{b['id']}", "question", f"{str(b['what']).capitalize()} waits for you", str(b["first"]), str(b["id"]))
    for t in state.tasks.values():
        if t.state == "done" and not t.gone:
            ring(f"done:{t.task}", "done", "Task finished", t.title, t.task)
    if "lost" in extra:
        for key in state.keys:
            if key.startswith("lost:") and key.count(":") == 1:
                ring(key, "lost", f"Seat {key[5:].rsplit('-', 1)[0]}", "No sign from its computer. The work is saved.", "general", "lost")
        for d in state.deliveries.values():
            if d.state == "refused" and d.decided:
                ring(f"refused:{d.delivery}", "lost", f"{d.delivery} of {d.by} was not taken", d.reason, d.delivery)
    return found


class Desk:
    """Remembers what has rung, and sends each new thing to exactly one place (P5)."""

    def __init__(self, home: Path, log: Callable[[str], None]) -> None:
        self.home, self.log, self.address = home, log, ""
        self.known: set[str] | None = None
        self.seen_at = 0.0
        self.process: subprocess.Popen[bytes] | None = None
        self.guard = threading.Lock()

    def seen(self, yes: bool) -> None:
        self.seen_at = time.time() if yes else 0.0

    def ring(self, state: State, page: Callable[[Ring], bool]) -> None:
        """`page` gives a ring to one open page, and says if there was one. At the first look, nothing is new."""
        now = rings(state, self.home)
        fresh = [r for name, r in now.items() if self.known is not None and name not in self.known]
        self.known = (self.known or set()) | set(now)
        for r in fresh:
            name, loud = str(r["kind"]).capitalize(), int(state.settings["soundLoud"])
            sound = bool(state.settings["sounds"] and state.settings["sound" + name] and loud)
            if time.time() - self.seen_at < SEEN and page({**r, "sound": sound, "loud": loud}):
                continue
            show = bool(state.settings["card" + name])
            if show or sound:
                self.card({**r, "show": show, "sound": str(self.sound(str(r["kind"]), loud)) if sound else None})

    def sound(self, kind: str, loud: int) -> Path | None:
        """The sound as loud as the owner wants it. It is made once and kept."""
        made, first = self.home / "sounds" / f"{kind}-{loud}.wav", ROOT / "page" / "sounds" / f"{kind}.wav"
        if not first.is_file():
            return None
        if not made.exists() or made.stat().st_mtime < first.stat().st_mtime:
            made.parent.mkdir(parents=True, exist_ok=True)
            with wave.open(str(first), "rb") as old, wave.open(str(made), "wb") as new:
                new.setparams(old.getparams())
                count = old.getnframes()
                new.writeframes(struct.pack(f"<{count}h", *(v * loud // 100 for v in struct.unpack(f"<{count}h", old.readframes(count)))))
        return made

    # --- the cards

    def start(self) -> bool:
        """Starts the program of the cards once, hidden. It ends by itself when this process ends."""
        if self.process and self.process.poll() is None:
            return True
        if not WINDOWS:
            return False
        command = ["powershell", "-NoProfile", "-Sta", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "core" / "card.ps1")]
        try:
            self.process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, **gitio.no_window())
        except OSError:
            return False
        assert self.process.stdout
        if b"ready" not in self.process.stdout.readline():  # It can also end at once: then the answer is empty.
            self.process.kill()
            return False
        threading.Thread(target=self.listen, args=(self.process,), daemon=True).start()
        return True

    def listen(self, process: subprocess.Popen[bytes]) -> None:
        """A press on a card opens the page at this place."""
        assert process.stdout
        for line in process.stdout:
            try:
                place = json.loads(line).get("open")
            except (ValueError, AttributeError):
                continue
            if place is not None and self.address and os.environ.get("CROSSROADS_BROWSER") != "off":
                webbrowser.open(self.address + (f"&at={place}" if place else ""))

    def card(self, ring: Ring) -> None:
        """Text goes in as data, and never as a part of a command."""
        with self.guard:
            if os.environ.get("CROSSROADS_DESK") == "off":
                self.log(f"card {ring['id']}")
                return
            if self.start() and self.process and self.process.stdin:
                try:
                    self.process.stdin.write(json.dumps(ring).encode("ascii") + b"\n")
                    self.process.stdin.flush()
                    return
                except OSError:
                    pass
        if ring["show"]:
            plain(str(ring["title"]), str(ring["text"]))

    def begin(self, address: str) -> None:
        self.address = address
        if WINDOWS and SPEED == 1 and os.environ.get("CROSSROADS_DESK") != "off":
            threading.Thread(target=self.warm, daemon=True).start()

    def warm(self) -> None:
        with self.guard:
            self.start()


def plain(title: str, text: str) -> None:
    """The message of the system itself: the second way on Windows, and the only one on Linux and macOS. When nothing for it is there, nothing happens."""
    env = {**os.environ, "CR_TITLE": title, "CR_TEXT": text[:200]}
    if sys.platform == "win32":
        script = ("[Windows.UI.Notifications.ToastNotificationManager,Windows.UI.Notifications,ContentType=WindowsRuntime]|Out-Null;"
                  "$x=[Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent(2);$t=$x.GetElementsByTagName('text');"
                  "$t.Item(0).AppendChild($x.CreateTextNode($env:CR_TITLE))|Out-Null;$t.Item(1).AppendChild($x.CreateTextNode($env:CR_TEXT))|Out-Null;"
                  "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\\WindowsPowerShell\\v1.0\\powershell.exe').Show([Windows.UI.Notifications.ToastNotification]::new($x))")
        command = ["powershell", "-NoProfile", "-Command", script]
    elif sys.platform == "darwin":
        command = ["osascript", "-e", 'display notification (system attribute "CR_TEXT") with title (system attribute "CR_TITLE")']
    else:
        command = ["notify-send", "--", title, text[:200]]
    try:
        subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **gitio.no_window())
    except OSError:
        pass
