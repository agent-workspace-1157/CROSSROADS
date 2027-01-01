"""The first steps on a computer: `setup`, `check`, and the text of `invite`."""
from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import sys
import zlib
from pathlib import Path

from . import gitio, system
from .settings import ENV_FILE, NAMES, ROOT, WINDOWS, Env, Refused, parse_env, read_env


def invitation(env: Env, seat: str) -> str:
    """The text of docs/setup.md, section 6. The first key can only read, the second one goes into the code of `setup`."""
    if not env.local and not (env.read_token and env.write_token):
        raise Refused("The keys for the invitations are missing in .env.", "fill in CROSSROADS_INVITE_READ_TOKEN and CROSSROADS_INVITE_WRITE_TOKEN (docs/setup.md, section 2)")
    address = env.repo if env.local else env.repo.replace("://", f"://x-access-token:{env.read_token}@", 1)
    values = {"CROSSROADS_REPO": env.repo, "CROSSROADS_MAIN": env.main, "CROSSROADS_ROLE": "agent", "CROSSROADS_TOKEN": env.write_token}
    code = "CR1-" + base64.urlsafe_b64encode(zlib.compress(json.dumps(values).encode())).decode().rstrip("=")
    top = gitio.git(["rev-parse", "--show-toplevel"], cwd=Path.cwd(), check=False).text
    skill = ROOT.relative_to(top).as_posix() if top and ROOT.is_relative_to(top) and ROOT != Path(top) else "<folder of the skill>"
    folder = env.repo.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1].removesuffix(".git")
    return "\n".join([f"CROSSROADS invitation for seat {seat}", f"1. git clone -c credential.helper= {address}", f"2. cd {folder}", f"3. python {skill}/crossroads.py setup {code}",
                      "4. Read SKILL.md in the folder of the skill, and do what it says for an agent."])


def copy(text: str) -> bool:
    """Puts a text into the clipboard, without any command line that shows it."""
    for command in (["clip"], ["pbcopy"], ["wl-copy"], ["xclip", "-selection", "clipboard"]):
        if shutil.which(command[0]):
            return subprocess.run(command, input=text.encode("utf-16" if WINDOWS else "utf-8"), **gitio.no_window()).returncode == 0
    return False


def setup(code: str) -> str:
    """Writes .env out of an invitation, and never over another one (K4)."""
    again = "copy the whole line out of the invitation: setup CR1-..."
    try:
        if not code.startswith("CR1-"):
            raise ValueError
        raw = code[4:]
        values = json.loads(zlib.decompress(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4))))
        if not isinstance(values, dict) or not all(k in NAMES and isinstance(v, str) and "\n" not in v for k, v in values.items()):
            raise ValueError
    except (ValueError, zlib.error):
        raise Refused("This is no complete code of an invitation.", again) from None
    if ENV_FILE.exists():
        old = {k: v for k, v in parse_env(ENV_FILE.read_text(encoding="utf-8-sig")).items() if v}
        if old != {k: v for k, v in values.items() if v}:
            raise Refused("There is a file .env already, and it says something else. It was not touched.", "move it away yourself when you want the new one, then run setup again")
        return "The file .env says this already.\nDo this now: join"
    with open(os.open(ENV_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as file:
        file.write("# The keys of this computer. They never leave it.\n" + "".join(f"{k}={v}\n" for k, v in values.items()))
    return "This computer is set up.\nDo this now: join"


def check(log: bool) -> tuple[str, int]:
    """Looks at everything, and says for each point "ok" or what to do. It never shows a key."""
    rows: list[str] = []
    bad = 0

    def point(name: str, good: bool, todo: str) -> bool:
        nonlocal bad
        bad += not good
        rows.append(f"{'ok  ' if good else 'NO  '} {name}" + ("" if good else f"\n     Do this: {todo}"))
        return good

    point(f"Python {sys.version.split()[0]}", sys.version_info >= (3, 11), "install Python 3.11 or newer from https://www.python.org")
    version = gitio.git(["--version"], check=False).text if gitio.real_program("git") else ""
    numbers = [int(n) for n in version.split()[2].split(".")[:2]] if version else [0, 0]
    point(version or "Git is not there", numbers >= [2, 31], "install Git 2.31 or newer from https://git-scm.com")
    for wrong in system.wrong_texts():
        point(wrong, False, "take the file from a fresh copy of the skill")
    try:
        env = read_env()
    except Refused as error:
        point(error.why, False, f"an agent runs the line `setup CR1-...` of its invitation. On the computer of the master, copy .env.example to .env in {ROOT}, and fill it in as docs/setup.md says")
        return "\n".join(rows), 3
    point(f"the file .env ({env.role})", True, "")
    rows += [f"     (.env has a line {name} that nobody knows. It does nothing)" for name in env.unknown]
    if log:
        path = env.home / "keeper.log"
        return "\n".join(path.read_text(encoding="utf-8").splitlines()[-50:]) if path.exists() else "The background program has written nothing yet.", 0
    remote(env, point)
    return "\n".join([*rows, "Everything is right. Do this now: join" if not bad else f"{bad} things are missing."]), 3 if bad else 0


def remote(env: Env, point: object) -> None:
    """The place for the own files, the repository, reading and writing."""
    assert callable(point)
    try:
        gitio.make_bare(env.home / "git")
        point(f"the place for the own files: {env.home}", True, "")
    except (OSError, gitio.GitError) as error:
        point(f"the place for the own files cannot be written: {error}", False, "set CROSSROADS_HOME in .env to a folder that you can write")
        return
    bare = env.home / "git"
    try:
        heads = gitio.git(["ls-remote", env.repo, f"refs/heads/{env.main}"], cwd=bare, timeout=15, net=env).text
        point("the repository can be read", True, "")
    except gitio.Offline as error:
        point(f"the repository cannot be read: {error}", False, "look at CROSSROADS_REPO and at the network. Is the key right? It needs Contents: Read and write (docs/setup.md, section 2)")
        return
    point(f"the main version {env.main}", bool(heads), f"push a first commit to {env.main}, or write the right name into CROSSROADS_MAIN. Without it, nobody can take a task")
    gitio.import_commits(bare, [("refs/own/check", None, "check", {"check": b"check"})])
    try:
        gitio.git(["push", "--dry-run", "-q", env.repo, "refs/own/check:refs/crossroads/check"], cwd=bare, timeout=15, net=env)
        point("the repository can be written", True, "")
    except gitio.Offline as error:
        point(f"the key cannot write: {error}", False, "make a key with Contents: Read and write, and write it into CROSSROADS_TOKEN")
    desk = WINDOWS or shutil.which("notify-send") or shutil.which("osascript")
    if (env.home / "phones.json").is_file() and '"on": true' in (env.home / "phones.json").read_text(encoding="utf-8"):
        point("the page can be opened on a phone in the own network. This network is not encrypted", True, "")
    point("messages on the desktop" if desk else "no messages on the desktop (everything else works)", True, "")
