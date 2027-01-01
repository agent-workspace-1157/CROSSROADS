"""Measures how fast CROSSROADS is on this computer. Everything runs against a local repository, so the time of a network comes on top.

    python tests/bench.py [events]      10,000 events when nothing is said. It takes a few minutes, and prints one line for each number.

Close other programs first: a busy computer makes every number worse.
"""
from __future__ import annotations

import json
import os
import platform
import re
import statistics
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

from helper import PYTHON, ROOT, Computer, World, name_in

from core.gitio import git as run_git
from core.record import Hall
from core.settings import Env

TIMES = 9


def show(what: str, value: str) -> None:
    print(f"{what:62} {value}", flush=True)


def timed(one: Computer, *words: str) -> float:
    """The middle time of a command in seconds, with the start of Python."""
    took = []
    for _ in range(TIMES):
        began = time.perf_counter()
        one.run(*words, code=None)
        took.append(time.perf_counter() - began)
    return statistics.median(took)


def asked(address: str, key: str) -> tuple[float, int]:
    took, size = [], 0
    for _ in range(TIMES):
        began = time.perf_counter()
        with urllib.request.urlopen(urllib.request.Request(address, headers={"X-Crossroads-Key": key}), timeout=120) as answer:
            size = len(answer.read())
        took.append(time.perf_counter() - began)
    return statistics.median(took), size


def keeper_use(one: Computer) -> tuple[float, float]:
    """Seconds of the processor until now, and megabytes, of the background program of one seat."""
    if sys.platform == "win32":
        script = "Get-CimInstance Win32_Process | ? { $_.CommandLine -and $_.CommandLine.Contains($env:CR_MARK) -and $_.CommandLine.Contains('_keeper') -and $_.Name -like 'python*' } | % { $p = Get-Process -Id $_.ProcessId; \"$([string]::Format([cultureinfo]::InvariantCulture, '{0} {1}', $p.CPU, $p.WorkingSet64))\" }"
        out = subprocess.run(["powershell", "-NoProfile", "-Command", script], env={**os.environ, "CR_MARK": str(one.skill)}, capture_output=True, text=True).stdout
        rows = [tuple(map(float, row.split())) for row in out.splitlines() if row.strip()]
        return sum(r[0] for r in rows), sum(r[1] for r in rows) / 2**20
    found = subprocess.run(["pgrep", "-f", f"{one.skill}.*_keeper"], capture_output=True, text=True).stdout.split()
    used = memory = 0.0
    for pid in found:
        fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        used += (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")
        memory += int(fields[21]) * os.sysconf("SC_PAGE_SIZE") / 2**20
    return used, memory


def message_way(m: Computer, a: Computer) -> list[float]:
    """Seconds from `say` at one computer until `wait` ends at another one."""
    found = []
    for n in range(5):
        a.run("read", code=None)
        waiter = a.start("wait", "5")
        time.sleep(2 + 3 * n)  # Another moment between two looks of the background program each time
        began = time.perf_counter()
        m.run("say", "general", f"@A number {n}")
        waiter.communicate(timeout=300)
        found.append(time.perf_counter() - began)
    return found


def main() -> int:
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 10_000
    show("Python, Git, system", f"{platform.python_version()}, {run_git(['--version'], cwd=ROOT).text.split()[2]}, {platform.system()} {platform.release()}")
    world = World(1)
    try:
        m, a = world.computer("m", "master"), world.computer("a")
        m.run("join")
        m.run("seat", "add", "A")
        m.run("seat", "offer", "A")
        topic = name_in(m.run("topic", "Runner"), "P")
        a.run("join", "A")
        show("An empty Python program, for comparison", f"{statistics.median(blank() for _ in range(TIMES)) * 1000:.0f} ms")
        for words in (("card",), ("read",), ("hall",), ("say", "general", "a short message")):
            show(f"cr {words[0]}, in a new hall", f"{timed(m, *words) * 1000:.0f} ms")
        way = message_way(m, a)
        show("A message rings at another computer after", f"{statistics.median(way):.0f} s (from {min(way):.0f} to {max(way):.0f})")
        before, began = keeper_use(a)[0], time.time()
        time.sleep(60)
        used, memory = keeper_use(a)
        show("The background program of one seat, when nothing happens", f"{(used - before) / (time.time() - began) * 100:.1f} % of one core, {memory:.0f} MB")

        writer = Hall(Env(str(world.far), "main", "master", home=m.home, bell="off"), "master")
        began = time.perf_counter()
        for n in range(count):
            writer.append("message", message=writer_name(n), place="general", text=f"Message {n}: the table of the codes is complete, and the proof ran without a mistake.", label=None, to=[], files=[], about=topic if n % 5 == 0 else None)
        show(f"{count:,} events written and safe on the disk", f"{count / (time.perf_counter() - began):,.0f} in a second")
        began = time.perf_counter()
        writer.send()
        show(f"{count:,} events sent in one push", f"{time.perf_counter() - began:.1f} s")
        writer.close()
        reader = Hall(Env(str(world.far), "main", "agent", home=world.place / "new", bell="off"), "B")
        began = time.perf_counter()
        reader.sync()
        reader.load()
        show(f"A new computer fetches and reads {count:,} events", f"{time.perf_counter() - began:.1f} s")
        reader.close()
        for words in (("card",), ("hall",), ("say", "general", "a short message")):
            show(f"cr {words[0]}, after {count:,} events", f"{timed(m, *words) * 1000:.0f} ms")
        page = subprocess.Popen([PYTHON, "-X", "utf8", str(m.skill / "crossroads.py"), "page", "--port", "0"], cwd=m.clone, env=m.env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
        threading.Timer(600, page.kill).start()
        assert page.stdout
        found = next(f for f in (re.search(r"(http://[\d.:]+/)#key=(\w+)", row) for row in page.stdout) if f)
        for what, path in (("The page: everything for the first picture", "api/state"), ("The page: the 50 newest messages of a place", "api/place/general?limit=50"), ("The page: a search", "api/search?q=table+codes&limit=60"), ("The page: all statistics", "api/stats")):
            took, size = asked(found[1] + path, found[2])
            show(f"{what}, after {count:,} events", f"{took * 1000:.0f} ms, {size / 1024:.0f} KB")
        page.kill()
        show("The skill on the disk, without the sketches of the page", f"{sum(f.stat().st_size for part in ('core', 'texts', 'docs', 'page') for f in (ROOT / part).rglob('*') if f.is_file() and not {'sketch', '__pycache__'} & set(f.parts)) / 2**20:.1f} MB")
        return 0
    finally:
        world.close()
        os._exit(0)


def writer_name(n: int) -> str:
    return f"M-B{n:05}"


def blank() -> float:
    began = time.perf_counter()
    subprocess.run([PYTHON, "-c", "pass"])
    return time.perf_counter() - began


if __name__ == "__main__":
    sys.exit(main())
