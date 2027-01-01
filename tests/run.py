"""Runs the tests of the laws at the same time, each one in a process of its own, and names each broken law."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from helper import PYTHON, make_ready

HERE = Path(__file__).resolve().parent


def one(name: str) -> tuple[str, str, float]:
    began = time.time()
    try:
        done = subprocess.run([PYTHON, "-X", "utf8", "-W", "ignore", "-m", "unittest", f"test_laws.Laws.{name}"], cwd=HERE, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
                              env={**os.environ, "PYTHONPATH": str(HERE)})
        return name, "" if done.returncode == 0 else done.stderr, time.time() - began
    except subprocess.TimeoutExpired:
        return name, "it took longer than 300 seconds", time.time() - began


def main(words: list[str]) -> int:
    began, text = time.time(), (HERE / "test_laws.py").read_text(encoding="utf-8")
    names = [n for n in re.findall(r"def (test\w+)", text) if not words or any(n.startswith("test" + w) for w in words)]
    laws = set(re.findall(r"^\| \*\*(\w+)\*\*", (HERE.parent / "build" / "laws.md").read_text(encoding="utf-8"), re.M))
    slow = ("testW1", "testB1", "testX3", "testD1")
    bare, full = make_ready()
    os.environ |= {"CR_BARE": str(bare.place), "CR_FULL": str(full.place)}
    with ThreadPoolExecutor(max(4, os.cpu_count() or 4)) as pool:
        results = []
        for done in as_completed([pool.submit(one, n) for n in sorted(names, key=lambda n: not n.startswith(slow))]):
            results.append(done.result())
            print(f"{'BROKEN' if results[-1][1] else 'holds '} {results[-1][0][4:]} ({results[-1][2]:.0f} s)" + (f"\n{results[-1][1][-2500:]}" if results[-1][1] else ""), flush=True)
    bare.close()
    full.close()
    bad = [r for r in results if r[1]]
    missing = laws - {re.match(r"test([A-Z]\d+)", n)[1] for n in names} if not words else set()  # type: ignore[index]
    if missing:
        print(f"Without a test: {', '.join(sorted(missing))}")
    print(f"{len(results) - len(bad)} of {len(results)} laws hold, in {time.time() - began:.0f} seconds. The slowest: {', '.join(f'{n[4:]} {t:.0f}' for n, _, t in sorted(results, key=lambda r: -r[2])[:5])}")
    return 1 if bad or missing else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
