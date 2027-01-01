"""Computers for the tests: each one is a copy of the program with its own .env, its own home and its own clone."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.gitio import GIT  # noqa: E402

PYTHON = getattr(sys, "_base_executable", "") or sys.executable


def git(where: Path, *words: str, data: bytes | None = None) -> str:
    done = subprocess.run([GIT, *words], cwd=where, input=data, capture_output=True)
    if done.returncode:
        raise AssertionError(f"git {' '.join(words)}: {done.stderr.decode('utf-8', 'replace')}")
    return done.stdout.decode("utf-8", "replace").strip()


class World:
    """A bare repository as the remote, and its computers."""

    def __init__(self, speed: float = 60, files: dict[str, str] | None = None, ready: str = "") -> None:
        self.place, self.speed = Path(tempfile.mkdtemp(prefix="cr-")), speed
        self.far, self.computers = self.place / "far.git", list[Computer]()
        first = self.place / "first"
        if ready:
            shutil.copytree(ready, self.place, dirs_exist_ok=True)
            for config in self.place.glob("*/.git/config"):
                config.write_text(config.read_text().replace(Path(ready).as_posix(), self.place.as_posix()), newline="\n")
            config = first / ".git" / "config"
            config.write_text(re.sub(r"url = .*", lambda m: "url = " + self.far.as_posix(), config.read_text()), newline="\n")
            return
        git(self.place, "init", "-q", "--bare", "--template=", "-b", "main", str(self.far))
        git(self.place, "clone", "-q", "--template=", str(self.far), str(first))
        for name, text in (files or {"a.txt": "a\n", "b.txt": "b\n", "c.txt": "c\n"}).items():
            (first / name).parent.mkdir(parents=True, exist_ok=True)
            (first / name).write_bytes(text.encode())
        git(first, "checkout", "-q", "-B", "main")
        git(first, "add", "-A")
        git(first, "-c", "user.name=x", "-c", "user.email=x@x", "commit", "-qm", "first")
        git(first, "push", "-q", "origin", "main")

    def computer(self, name: str, role: str = "agent", **env: str) -> Computer:
        made = Computer(self, name, role, env)
        self.computers.append(made)
        return made

    def main(self) -> str:
        return git(self.far, "rev-parse", "main")

    def show(self, path: str, ref: str = "main") -> str:
        return git(self.far, "show", f"{ref}:{path}")

    def close(self) -> None:
        from core.gitio import remove_tree
        for c in self.computers:
            c.kill()
        for d in DESKS:
            d.hall.close()
        for _ in range(10):
            remove_tree(self.place)
            if not self.place.exists():
                return
            time.sleep(0.3)


class Computer:
    def __init__(self, world: World, name: str, role: str, env: dict[str, str]) -> None:
        self.world, self.name, self.place = world, name, world.place / name
        self.skill, self.home, self.clone = self.place / "skill", self.place / "home", self.place / "clone"
        self.skill.mkdir(parents=True)
        for part in ("core", "texts", "docs", "page"):
            shutil.copytree(ROOT / part, self.skill / part, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(ROOT / "crossroads.py", self.skill)
        (self.skill / ".env").write_text(f"CROSSROADS_REPO={world.far}\nCROSSROADS_MAIN=main\nCROSSROADS_ROLE={role}\n", encoding="utf-8")
        git(world.place, "clone", "-q", "--template=", str(world.far), str(self.clone))
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("CROSSROADS", "GIT_"))} | {"CROSSROADS_HOME": str(self.home), "CROSSROADS_SPEED": str(world.speed), "CROSSROADS_BROWSER": "off", "CROSSROADS_BELL": "off", "CROSSROADS_DESK": "off", **env}
        self.folder: Path = self.clone

    def start(self, *words: str) -> subprocess.Popen[bytes]:
        return subprocess.Popen([PYTHON, "-X", "utf8", str(self.skill / "crossroads.py"), *words], cwd=self.folder if self.folder.is_dir() else self.clone, env=self.env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

    def end(self, process: subprocess.Popen[bytes], code: int | None = 0, wait: float = 60) -> str:
        text = process.communicate(timeout=wait)[0].decode("utf-8", "replace").replace("\r\n", "\n")
        if code is not None and process.returncode != code:
            raise AssertionError(f"{self.name}: {process.args[4:]} ended with {process.returncode} and not with {code}:\n{text}")  # type: ignore[index]
        return text

    def run(self, *words: str, code: int | None = 0) -> str:
        text = self.end(self.start(*words), code)
        found = re.search(r"Work only in this folder: (.+)|Your folder: (.+)", text)
        if found:
            self.folder = Path((found[1] or found[2]).strip())
        elif words[0] in ("back", "leave"):
            self.folder = self.clone
        return text

    def kill(self) -> None:
        """Ends everything that this computer started, at once."""
        mark = str(self.skill)
        if sys.platform == "win32":
            script = "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and $_.CommandLine.Contains($env:CR_MARK) -and $_.ProcessId -ne $PID } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
            subprocess.run(["powershell", "-NoProfile", "-Command", script], env={**os.environ, "CR_MARK": mark}, capture_output=True)
        else:
            subprocess.run(["pkill", "-9", "-f", mark], capture_output=True)


def until(what: object, wait: float = 20, step: float = 0.3) -> bool:
    """Waits until `what()` is true."""
    assert callable(what)
    end = time.time() + wait
    while time.time() < end:
        if what():
            return True
        time.sleep(step)
    return bool(what())


def name_in(text: str, letter: str) -> str:
    found = re.search(rf"\b{letter}-[2-9A-HJ-NP-Z]{{4}}\b", text)
    assert found, f"no {letter}- name in: {text}"
    return found[0]


# --- computers inside of this process, for the tests of the laws


_shift = [0.0]
_time = time.time
time.time = lambda: _time() + _shift[0]


def forward(minutes: float) -> None:
    """The clock of every computer inside goes forward."""
    _shift[0] += minutes * 60


class Desk:
    """One seat with its own home, in this process. Its keeper only turns when `turn` is called, and its jobs run at once."""

    def __init__(self, world: World, name: str, seat: str = "", role: str = "agent", clone: Path | None = None) -> None:
        from core import keeper
        from core.record import Hall
        from core.settings import Env
        keeper.start = lambda home, *words: self.jobs(home, *words)
        self.world, self.name, self.place = world, name, world.place / name
        self.env = Env(str(world.far), "main", role, home=self.place / "home", bell="off")  # No test writes into a folder of PATH of this computer.
        self.clone = clone or self.place / "clone"
        ready = world.place / f"ready-{seat}"
        if ready.is_dir() and not clone:
            self.adopt(ready, seat)
            return
        if not clone:
            shutil.copytree(world.place / "first", self.clone)
            (self.clone / ".git" / "hooks").mkdir(exist_ok=True)
        self.hall = Hall(self.env)
        if seat:
            self.do("join", seat)

    def adopt(self, ready: Path, seat: str) -> None:
        """A seat that `run.py` has joined once for all tests: its home and its clone are copied."""
        from core.record import Hall
        shutil.rmtree(self.place, ignore_errors=True)
        ready.rename(self.place)
        (self.world.place / f"clone-{seat}").rename(self.clone)
        config = self.clone / ".git" / "config"
        config.write_text(config.read_text().replace(f"ready-{seat}/", self.name + "/"), newline="\n")
        self.hall = Hall(self.env, seat)
        self.hall.outbox.execute("UPDATE clones SET path=?", (str(self.clone),))
        self.hall.put(clone=str(self.clone), active=time.time())
        self.hall.push()
        DESKS.append(self)

    def jobs(self, home: Path, *words: str) -> None:
        from core import keeper
        if words[0] == "_job":
            keeper.job(next(d.env for d in DESKS if d.env.home == home), *words[1:4])

    @property
    def folder(self) -> Path:
        return self.hall.home / "work" / f"{self.hall.get('folderTask')}-{self.hall.seat}"

    def do(self, name: str, *words: str, **options: object) -> str:
        from core import commands
        if self not in DESKS:
            DESKS.append(self)
        os.chdir(self.clone)
        return commands.run(self.hall, name, commands.Args(list(words), options)).text

    def refused(self, name: str, *words: str, **options: object) -> str:
        """The command must be refused. Gives the two lines."""
        from core.settings import Refused
        try:
            text = self.do(name, *words, **options)
        except Refused as error:
            return f"{error.why}\n{error.do}"
        raise AssertionError(f"{name} {words} was not refused: {text}")

    def turn(self) -> None:
        from core.keeper import Keeper
        Keeper(self.hall).turn()

    def again(self) -> None:
        """The program was killed: everything in its memory is gone."""
        from core.record import Hall
        seat = self.hall.seat
        self.hall.close()
        self.hall = Hall(self.env, seat)

    def write(self, name: str, data: bytes | str) -> None:
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data if isinstance(data, bytes) else data.encode())


DESKS: list[Desk] = []


def make_ready() -> tuple[World, World]:
    """An empty world, and one in which the master and A sit already."""
    bare, full = World(), World()
    desks = [master_of(full), Desk(full, "a", "A")]
    os.chdir(ROOT)
    for desk in desks:
        desk.hall.close()
        seat = desk.hall.seat
        desk.clone.rename(full.place / f"clone-{seat}")
        desk.place.rename(full.place / f"ready-{seat}")
    for config in full.place.glob("clone-*/.git/config"):
        config.write_text(config.read_text().replace(f"{full.place.as_posix()}/a/", f"{full.place.as_posix()}/ready-A/"), newline="\n")
    return bare, full


def master_of(world: World, seats: str = "ABC") -> Desk:
    ready = (world.place / "ready-master").is_dir()
    desk = Desk(world, "m", "master", "master")
    if ready:
        return desk
    for seat in seats:
        desk.hall.append("seat", seat=seat, state="offered")
    desk.hall.append("topic", topic="P-AAAA", title="Topic", state="open")
    desk.hall.send()
    return desk


def task_of(desk: Desk, files: str, proof: str = "git --version", steps: int = 1, agents: int = 1, **more: object) -> str:
    """Makes a task, and gives its name."""
    from core import commands
    fields = {"title": "Task " + files, "topic": "P-AAAA", "goal": "a goal", "files": files.split(), "proof": proof, "minutes": 60, "agents": agents, "waitsFor": None, "freeMilestones": True, "confirm": "agents",
              "milestones": [f"- m{i + 1}" for i in range(steps)], **more}
    return commands.put_task(desk.hall, fields, None).id
