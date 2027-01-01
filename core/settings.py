"""The file .env, the settings with their first values, and the places on this computer."""
from __future__ import annotations

import hashlib
import os
import random
import re
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from types import TracebackType
from typing import IO

VERSION = "1.0.0"
ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".env"
WINDOWS = sys.platform == "win32"
NAMES = ("CROSSROADS_REPO", "CROSSROADS_MAIN", "CROSSROADS_ROLE", "CROSSROADS_TOKEN", "CROSSROADS_INVITE_READ_TOKEN", "CROSSROADS_INVITE_WRITE_TOKEN", "CROSSROADS_HOME", "CROSSROADS_BELL")
Value = int | str | bool
DEFAULTS: dict[str, Value] = {
    "masterName": "the master", "quietMinutes": 10, "lostMinutes": 3, "freeAfterLost": 15, "freeAfterQuiet": 30, "saveSeconds": 60,
    "stepMinutes": 10, "milestoneMinutes": 20, "messageSigns": 1000, "bellSeconds": 120, "giveMinutes": 5, "meetingMinutes": 15,
    "noticesPerHour": 2, "sameGroupMayConfirm": True, "proofMinutes": 30, "deskMessages": "waits, lost", "releaseBy": "owner",
    "sounds": True, "soundLoud": 70, **{part + kind: True for kind in ("Message", "Question", "Notice", "Done", "Lost") for part in ("card", "sound")},
}
LETTERS = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
chance = random.Random(os.environ.get("CROSSROADS_SEED") or None)
# For tests only: each minute and each second of the settings is so many times shorter.
SPEED = float(os.environ.get("CROSSROADS_SPEED") or 1)


class Refused(Exception):
    """A command that is not allowed: what is wrong, and what to do. `code` is the end of the program."""

    def __init__(self, why: str, do: str, code: int = 1) -> None:
        super().__init__(why)
        self.why, self.do, self.code = why, do, code


@dataclass(frozen=True)
class Env:
    repo: str
    main: str
    role: str
    token: str = field(repr=False, default="")
    read_token: str = field(repr=False, default="")
    write_token: str = field(repr=False, default="")
    home: Path = Path()
    bell: str = ""
    unknown: tuple[str, ...] = ()

    @property
    def local(self) -> bool:
        return is_local(self.repo)

    @property
    def keys(self) -> tuple[str, ...]:
        return tuple(k for k in (self.token, self.read_token, self.write_token) if k)


def is_local(repo: str) -> bool:
    return repo.startswith("file://") or not re.match(r"^([a-z][a-z0-9+.-]*://|[^/\\]{2,}@|[\w.-]{2,}:)", repo, re.I)


def parse_env(text: str) -> dict[str, str]:
    pairs = (line.split("=", 1) for line in text.splitlines() if "=" in line and not line.lstrip().startswith("#"))
    return {name.strip(): value.strip() for name, value in pairs}


def read_env() -> Env:
    """Reads .env. Without a good one, every command ends with 3."""
    fix = "read docs/setup.md, then run: check"
    if not ENV_FILE.is_file():
        raise Refused("CROSSROADS is not set up: there is no file .env in the folder of the skill.", fix, 3)
    raw = parse_env(ENV_FILE.read_text(encoding="utf-8-sig"))
    repo = raw.get("CROSSROADS_REPO", "")
    if not repo:
        raise Refused("CROSSROADS is not set up: the line CROSSROADS_REPO in .env is empty.", fix, 3)
    if not is_local(repo) and (not repo.startswith(("https://", "http://127.0.0.1")) or "@" in repo.split("://", 1)[1].split("/")[0]):
        raise Refused("CROSSROADS_REPO in .env must begin with https:// and hold no name and no key.", "write the key into CROSSROADS_TOKEN instead", 3)
    role = raw.get("CROSSROADS_ROLE") or "agent"
    if role not in ("agent", "master"):
        raise Refused("CROSSROADS_ROLE in .env must be agent or master.", fix, 3)
    if not is_local(repo) and (SPEED != 1 or os.environ.get("CROSSROADS_SEED")):
        raise Refused("CROSSROADS_SPEED and CROSSROADS_SEED are only for tests with a local folder.", "take them out of the environment", 3)
    place = os.environ.get("CROSSROADS_HOME") or raw.get("CROSSROADS_HOME")
    home = Path(place).expanduser() if place else Path.home() / ".crossroads" / hashlib.sha256(repo.encode()).hexdigest()[:12]
    return Env(repo, raw.get("CROSSROADS_MAIN") or "main", role, raw.get("CROSSROADS_TOKEN", ""), raw.get("CROSSROADS_INVITE_READ_TOKEN", ""),
               raw.get("CROSSROADS_INVITE_WRITE_TOKEN", ""), home.absolute(), os.environ.get("CROSSROADS_BELL") or raw.get("CROSSROADS_BELL", ""),
               tuple(n for n in raw if n not in NAMES))


def to_value(name: str, text: str) -> Value:
    """The text of a setting as its right kind, or a refusal."""
    first = DEFAULTS.get(name)
    if first is None:
        raise Refused(f"There is no setting {name}.", "set (it shows all names)")
    if isinstance(first, bool):
        if text.lower() not in ("yes", "no", "true", "false"):
            raise Refused(f"{name} is yes or no.", f"set {name} yes")
        return text.lower() in ("yes", "true")
    if isinstance(first, int):
        if name == "soundLoud" and text.isdigit() and int(text) <= 100:
            return int(text)
        if name == "soundLoud":
            raise Refused("soundLoud is a number from 0 to 100.", "set soundLoud 70")
        if not text.isdigit() or int(text) < 1:
            raise Refused(f"{name} is a whole number from 1 on.", f"set {name} {first}")
        return int(text)
    if name == "releaseBy" and text not in ("owner", "master"):
        raise Refused("releaseBy is owner or master.", "set releaseBy owner")
    return text


def short_name(letter: str) -> str:
    return letter + "-" + "".join(chance.choice(LETTERS) for _ in range(4))


def writer_name(seat: str) -> str:
    return f"{seat}-{''.join(chance.choice('0123456789abcdef') for _ in range(6))}"


def stamp(at: float | None = None) -> str:
    return datetime.fromtimestamp(time.time() if at is None else at, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def unstamp(text: str) -> float:
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()


class Lock:
    """A lock file that the system frees when the process dies."""

    def __init__(self, home: Path, name: str, wait: float = 0) -> None:
        self.path, self.wait = home / "locks" / name, wait
        self.file: IO[bytes] | None = None

    def take(self) -> bool:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        end = time.monotonic() + self.wait
        file = open(self.path, "a+b")
        while True:
            try:
                if sys.platform == "win32":
                    import msvcrt
                    file.seek(0)
                    msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                self.file = file
                return True
            except OSError:
                if time.monotonic() >= end:
                    file.close()
                    return False
                time.sleep(0.05)

    def free(self) -> None:
        if self.file:
            self.file.close()
            self.file = None

    def __enter__(self) -> bool:
        return self.take()

    def __exit__(self, kind: type[BaseException] | None, error: BaseException | None, trace: TracebackType | None) -> None:
        self.free()
