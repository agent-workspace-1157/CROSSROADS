"""The only entry of CROSSROADS: reads the words, calls the command, and gives the exit code."""
from __future__ import annotations

import os
import sys
from typing import Any

if sys.version_info < (3, 11):
    sys.exit("CROSSROADS needs Python 3.11 or newer.\nDo this: install it from https://www.python.org")

from core import bell, commands, gitio, keeper, setup
from core.record import Hall
from core.settings import ROOT, Env, Refused, read_env

MANY = ("file", "deleted")
ONE = ("about", "label", "to", "pick", "blocked", "under", "before", "why", "as", "again", "port", "minutes")
FLAGS = ("all", "done", "copy", "yes", "log")


def parse(words: list[str], more: tuple[str, ...] = ()) -> commands.Args:
    """Words and options. An option that nobody knows is refused, and never taken for text."""
    args, rest = commands.Args([]), list(words)
    while rest:
        word = rest.pop(0)
        name, _, value = word[2:].partition("=")
        if not word.startswith("--") or " " in name or not name:
            args.words.append(word)
        elif name in FLAGS:
            args.options[name] = True
        elif name in ONE + MANY + more:
            if "=" not in word:
                if not rest:
                    raise Refused(f"After --{name}, a value is missing.", "help")
                value = rest.pop(0)
            args.options[name] = [*args.options.get(name, []), value] if name in MANY else value
        else:
            raise Refused(f"There is no option --{name}.", "help")
    return args


def leads() -> bool:
    try:
        return read_env().role == "master"
    except Refused:
        return False


def help_text(name: str) -> str:
    """Out of docs/, so that every command has only one description. Those of the drop are only for the computer of the master (O2)."""
    files = ["commands.md", "drop.md"] if leads() else ["commands.md"]
    rows = [r for f in files for r in (ROOT / "docs" / f).read_text(encoding="utf-8").splitlines() if r.startswith("| `")]
    found = []
    for row in rows:
        left, _, right = row.strip("| ").rpartition(" | ")
        if not name or any(part.split()[0].strip("`") == name for part in left.split("`")[1::2]):
            found.append(f"{left.replace('`', '')}\n    {right.replace('`', '')}")
    if not found:
        raise Refused(f"There is no command {name}.", "help")
    return "\n".join(found)


def out(text: str, env: Env | None, secret: bool = False) -> None:
    print(text if secret else gitio.scrub(text, env), flush=True)


def special(name: str, args: commands.Args) -> int | None:
    """Commands that need no seat, and the processes in the background."""
    if name in ("help", "--help", "-h"):
        out(help_text(args.words[0] if args.words else ""), None)
    elif name == "setup":
        out(setup.setup(args.word(0, "the code of the invitation", "setup CR1-...")), None)
    elif name == "check":
        text, code = setup.check(bool(args.options.get("log")))
        out(text, None)
        return code
    elif name == "_keeper":
        keeper.run(read_env(), args.words[0])
    elif name == "_job":
        keeper.job(read_env(), *args.words[:3])
    elif name == "page":
        from core.server import serve
        serve(read_env(), int(args.options.get("port") or 0))
    else:
        return None
    return 0


def with_seat(name: str, args: commands.Args) -> int:
    env = read_env()
    hall = Hall(env)
    try:
        if name != "join":
            hall.seat = commands.who(env, hall, args.options.pop("as", None))
        done = commands.run(hall, name, args)
        out(done.text, env, secret=name == "invite")
        if hall.seat and hall.writer and not hall.get("gone"):
            if hall.seat != "owner":
                keeper.wake(hall)
            line = bell.take(hall, hall.load()) if name not in ("read", "wait") else None
            if line:
                out(line, env)
        return done.code
    except gitio.Offline as error:
        out(f"Not reached: {gitio.scrub(str(error), env)}\nDo this: try it again in a minute. Your messages and your files are kept.", env)
        return 2
    except Refused as error:
        out(f"{error.why}\nDo this: {error.do}", env)
        return error.code
    except gitio.GitError as error:
        out(f"{error}\nDo this: check", env)
        return 1
    finally:
        hall.close()


def main(words: list[str]) -> int:
    bell.streams()
    name: Any = words[0] if words else "help"
    try:
        os.getcwd()
    except FileNotFoundError:  # The folder of a finished task was taken away, and somebody still stands in it.
        os.chdir(ROOT)
    try:
        args = parse(words[1:], ("change",) if name == "drop" and leads() else ())
        code = special(name, args)
        return with_seat(name, args) if code is None else code
    except Refused as error:
        out(f"{error.why}\nDo this: {error.do}", None)
        return error.code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
