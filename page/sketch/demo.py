"""A small world with real data for looking at the page: a local repository, a master, four agents, topics, tasks, talk and questions.

    python page/sketch/demo.py [port]      makes it and starts the page (4318). End it with Ctrl+C, and everything is taken away.

The page is the one of this folder, so every change is there after a reload.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
from helper import PYTHON, Computer, World, name_in  # noqa: E402

FORM = """<!-- crossroads task -->
title: {title}
topic: {topic}
goal and why: {goal}
files: {files}
proof: python -c "pass"
minutes: {minutes}
agents: {agents}
waits for: nothing
free milestones: yes
confirm: agents
milestones:
{milestones}
"""


def mirror(to: Path) -> None:
    """Copies every changed file of the real page into the demo, each second. No link, so that nothing can ever be deleted through it."""
    while True:
        for one in (ROOT / "page").rglob("*"):
            target = to / one.relative_to(ROOT / "page")
            try:
                if one.is_file() and "sketch" not in one.parts and (not target.exists() or target.stat().st_mtime != one.stat().st_mtime):
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(one, target)
            except OSError:
                continue  # It is being written at this moment. The next second takes it.
        time.sleep(1)


def show(world: World, m: Computer, port: str) -> int:
    print(f"The world: {world.place}", flush=True)
    return subprocess.run([PYTHON, "-X", "utf8", str(m.skill / "crossroads.py"), "page", "--port", port], cwd=m.clone, env=m.env).returncode


def main() -> int:
    port = sys.argv[1] if len(sys.argv) > 1 else "4318"
    empty = "empty" in sys.argv  # Nothing is invented then: the page of somebody who begins today
    world = World(1, {name: "line\n" * 30 for name in ("runner/pause.py", "runner/retry.py", "runner/loop.py", "assembler/marks.py", "assembler/speed.py", "reader/brackets.py", "router/close.py")})
    try:
        m = world.computer("m", "master")
        threading.Thread(target=mirror, args=(m.skill / "page",), daemon=True).start()
        m.run("join")
        m.run("set", "masterName", "ITERA")
        if empty:
            return show(world, m, port)
        for seat in "ABCDEF":
            m.run("seat", "add", seat)
            m.run("seat", "offer", seat)
        m.run("seat", "off", "F")

        def topic(title: str, about: str) -> str:
            text = m.run("topic", title, "--about", about, code=None)
            return name_in(text if "P-" in text else m.run("topic", title), "P")

        def task(title: str, where: str, goal: str, files: str, minutes: int, steps: list[str], agents: int = 1) -> str:
            m.run("write", "task")
            form = max(m.place.rglob("*task*.md"), key=lambda f: f.stat().st_mtime if "home" in f.parts else 0)
            form.write_text(FORM.format(title=title, topic=where, goal=goal, files=files, minutes=minutes, agents=agents, milestones="\n".join("- " + s for s in steps)), encoding="utf-8")
            return name_in(m.run("post", str(form)), "T")

        runner, assembler = topic("Runner", "Carries out a script step by step, and pauses when something fails."), topic("Assembler", "Puts the finished document together out of all answers.")
        reader, router = topic("Reader", "Reads the script and names every mistake in it."), topic("Router", "Finds the right adapter for every request.")
        t1 = task("The pause names why it failed", runner, "A user sees in the pause why the last command failed.", "runner/pause.py", 60, ["Work out three cases by hand", "Write laws P41 and P45", "Repair the pause", "Law run without a mistake"])
        t2 = task("Retry after a lost answer", runner, "A lost answer does not end the run.", "runner/retry.py", 45, ["Find where the answer gets lost", "Ask again only once"])
        task("Stop in the middle of a loop", runner, "A stop leaves nothing half done.", "runner/loop.py", 30, ["Write down what is right", "Repair it"])
        t4 = task("Bold text in nested lists", assembler, "Bold text stays bold in every list.", "assembler/marks.py", 90, ["Write the broken texts as tests", "Find the head of the table", "Repair the cause"], 2)
        task("Speed of long documents", assembler, "A document with 50,000 lines is ready in two seconds.", "assembler/speed.py", 60, ["Measure it", "Repair the slowest place"])
        t6 = task("An open bracket comes first", reader, "The first mistake is named, and not the last one.", "reader/brackets.py", 20, ["Three cases", "Repair it"])
        task("Close a request in every case", router, "No request stays open after an error.", "router/close.py", 40, ["Find every way out", "Close it there"])

        people = {}
        for seat, work in (("C", t1), ("A", t4), ("B", t2), ("D", t6)):
            people[seat] = one = world.computer(seat, "agent")
            one.run("join", seat)
            one.run("read", code=None)
            one.run("claim", work)

        def step(seat: str, n: str, file: str, words: str) -> None:
            one = people[seat]
            target = one.folder / file
            target.write_text(target.read_text() + "a new line\n" * (7 * int(n) + len(words) % 9), newline="\n")
            one.run("read", code=None)
            one.run("step", n, words, code=None)

        step("C", "1", "runner/pause.py", "the three cases fail as they must")
        step("C", "2", "runner/pause.py", "both laws stand in runner.md")
        step("A", "1", "assembler/marks.py", "eleven broken texts are tests now")
        step("D", "1", "reader/brackets.py", "three cases, worked out by hand")
        step("D", "2", "reader/brackets.py", "the open bracket is named first")
        c = people["C"]
        c.run("say", t1, "Milestone 2 is done. Both laws stand in runner.md, and the three cases fail as they must.")
        ask = name_in(c.run("ask", "When a command was refused, is Retry still offered?", "--pick", "No, because it would be refused again.", "--blocked", "milestone"), "Q")
        m.run("answer", ask, "Your pick is right. No Retry after a refusal.")
        c.run("read", code=None)
        c.run("say", t1, "Understood. I build it that way.")
        m.run("say", t1, "Show me the text of the pause before you deliver.")
        people["A"].run("say", "general", "Who knows why a table in a list has two heads?")
        people["B"].run("say", "general", "The engine reads the line twice. Look at marks-nest.py.")
        people["B"].run("ask", "Shall a second lost answer end the run?", "--pick", "Yes, with the code 4013.", "--blocked", "task", code=None)
        m.run("notice", "From now on, every law has its number in the name of its test.", "--why", "rule")
        people["D"].run("read", code=None)
        people["D"].run("deliver", code=None)
        return show(world, m, port)
    except KeyboardInterrupt:
        return 0
    finally:
        world.close()


if __name__ == "__main__":
    sys.exit(main())
