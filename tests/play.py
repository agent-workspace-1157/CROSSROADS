"""The play: four agents and one master, each a computer of its own, work for 60 seconds (or as long as you say) on one repository in a random order.

Two times, one of them is killed with everything that it started, and comes back as a new computer.
At the end, this script looks from outside, with Git alone, if a law was broken.
`python tests/play.py 7` plays number 7, and `python tests/play.py 7 120` gives a busy computer more time.
"""
from __future__ import annotations

import json
import random
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

from helper import PYTHON, Computer, World, git

PROOF = "import pathlib; [int(l) for p in pathlib.Path('.').glob('f*.txt') for l in p.read_text().split()]"
SENTENCE = "I read every line of this change and it is only numbers."


class Play:
    def __init__(self, number: int, seconds: float) -> None:
        self.number, self.seconds = number, seconds
        self.w = World(60, {f"f{i}.txt": "0\n" for i in range(6)})
        self.stop, self.guard, self.out = 0.0, threading.Lock(), list[str]()
        self.words: dict[str, str] = {}
        self.count: dict[str, int] = {}
        self.strange: list[str] = []
        self.made = 0

    def act(self, c: Computer, *words: str) -> str:
        """One command. Everything but 0, 1 and 2, and every traceback, is a mistake of the program."""
        text = c.run(*words, code=None)
        with self.guard:
            self.count[words[0]] = self.count.get(words[0], 0) + 1
            self.out.append(f"{time.time():.1f} {c.name} {words} -> {text[:600]}")
            if "Traceback" in text or "database is locked" in text:
                self.strange.append(f"{c.name} {words}: {text[-800:]}")
        return text

    def task(self, m: Computer, topic: str, n: int) -> None:
        file = Path(self.act(m, "write", "task").split("\n")[0])
        agents = 2 if n % 3 == 0 else 1
        file.write_text(f"<!-- crossroads task -->\ntitle: Numbers {n}\ntopic: {topic}\ngoal and why: more numbers\nfiles: f{n}.txt, d{n}/\nproof: \"{PYTHON}\" -c \"{PROOF}\"\nminutes: 60\nagents: {agents}\n"
                        "waits for: nothing\nfree milestones: yes\nconfirm: agents\nmilestones:\n- one\n- two\n", encoding="utf-8")
        self.act(m, "post", str(file))

    def prepare(self) -> tuple[Computer, list[Computer]]:
        m = self.w.computer("m", "master", CROSSROADS_SEED=f"{self.number}m")
        self.act(m, "join")
        self.act(m, "set", "saveSeconds", "240")  # 4 seconds here: at 1 second, the background programs alone fill a small computer.
        for s in "ABCD":
            self.act(m, "seat", "add", s)
            self.act(m, "seat", "offer", s)
        found = re.search(r"P-\w{4}", self.act(m, "topic", "Numbers"))
        assert found
        for n in range(4):
            self.task(m, found[0], n)
        return m, [self.w.computer(f"{s}0") for s in "ABCD"]

    def master(self, m: Computer) -> None:
        dice = random.Random(f"{self.number}m")
        while time.time() < self.stop:
            text = self.act(m, "box")
            for q in re.findall(r"question (Q-\w{4})", text):
                self.act(m, "answer", q, "yes")
            self.act(m, "read")
            if dice.random() < 0.15:
                self.act(m, "say", "general", "go on", "--to", dice.choice("ABCD"))
            time.sleep(0.5)

    def agent(self, c: Computer, seat: str, alive: threading.Event) -> None:
        dice = random.Random(f"{self.number}{seat}{c.name}")
        while time.time() < self.stop and not alive.is_set():
            if "You are" in self.act(c, "join", seat):
                break
            time.sleep(1)
        while time.time() < self.stop and not alive.is_set():
            self.turn(c, seat, dice)

    def turn(self, c: Computer, seat: str, dice: random.Random) -> None:
        card = self.act(c, "card")
        task = re.search(r"Your task: (T-\w{4}) \"Numbers (\d)", card)
        if "another computer" in card or "no seat on this" in card:
            self.act(c, "join", seat)
        elif "saved work waits" in card:
            self.act(c, "sort", "take")
        elif not task:
            text = self.act(c, "tasks")
            claim, look = re.search(r"claim (T-\w{4})", text), re.search(r"look (D-\w{4})", text)
            if claim:
                self.act(c, "claim", claim[1])
            elif look:
                self.act(c, "look", look[1])
                self.act(c, "confirm", look[1], "yes", SENTENCE)
        else:
            self.work(c, seat, dice, task[1], int(task[2]), card)

    def work(self, c: Computer, seat: str, dice: random.Random, task: str, n: int, card: str) -> None:
        if not (c.folder / f"f{n}.txt").exists():
            self.act(c, "claim", task)
            return
        left = re.search(r"What comes next: milestone ([\d.]+):", card)
        if left or dice.random() < 0.2:
            word = str(dice.randrange(10**9, 10**10))
            (c.folder / f"d{n}").mkdir(exist_ok=True)
            (c.folder / f"d{n}" / f"{word}.txt").write_text(word + "\n")
            if "is done" in self.act(c, "step", left[1], word) if left else "Noted" in self.act(c, "step", "note", word):
                with self.guard:
                    self.words[word] = f"d{n}/{word}.txt"
        else:
            self.act(c, "read")
            text = self.act(c, "deliver")
            found = re.search(r"(D-\w{4}): the proof", text)
            if "same lines" in text:
                self.strange.append(text)
            time.sleep(1)
            look = re.search(r"look (D-\w{4})", self.act(c, "tasks")) if found else None
            if look:
                self.act(c, "confirm", look[1], "yes", SENTENCE)
        kind = dice.random()
        if kind < 0.15:
            self.act(c, "ask", "may I go on?", "--pick", "yes", "--blocked", dice.choice(["none", "milestone"]))
        elif kind < 0.25:
            self.act(c, "say", "group", "half of it is there")
        elif kind < 0.3:
            self.act(c, "save")
            self.act(c, "sort", "take")

    def go(self) -> bool:
        try:
            m, agents = self.prepare()
            self.stop = time.time() + self.seconds
            dice, ends = random.Random(self.number), [threading.Event() for _ in "ABCD"]
            threads = [threading.Thread(target=self.master, args=(m,))] + [threading.Thread(target=self.agent, args=(c, s, e)) for c, s, e in zip(agents, "ABCD", ends)]
            for t in threads:
                t.start()
            for i, k in enumerate(dice.sample(range(4), 2)):
                time.sleep(self.seconds * 0.3)
                self.out.append(f"{time.time():.1f} ---- {agents[k].name} is killed")
                agents[k].kill()
                ends[k].set()
                threads[k + 1].join()
                agents[k].kill()
                new = self.w.computer(f"{'ABCD'[k]}{i + 1}")
                ends[k] = threading.Event()
                threads[k + 1] = threading.Thread(target=self.agent, args=(new, "ABCD"[k], ends[k]))
                threads[k + 1].start()
            for t in threads:
                t.join()
            time.sleep(4)
            broken = self.judge() + self.strange
        finally:
            for c in self.w.computers:
                c.kill()
            place = Path(__import__("tempfile").gettempdir()) / f"play-{self.number}.txt"
            place.write_text("\n".join(self.out), encoding="utf-8")
        print(f"play {self.number}: {len(self.words)} pieces of work, {git(self.w.far, 'rev-list', '--count', '--merges', 'main')} merges, commands {dict(sorted(self.count.items()))}. Everything: {place}")
        for b in broken:
            print(f"BROKEN {b}")
        print(f"play {self.number} is {'clean' if not broken else 'NOT clean'}")
        self.w.close()
        return not broken

    # --- from outside

    def judge(self) -> list[str]:
        far, broken = self.w.far, []
        refs = git(far, "for-each-ref", "--format=%(refname)").split()
        events = [json.loads(row) for r in refs if r.startswith("refs/crossroads/log/") for f in git(far, "ls-tree", "--name-only", r).split() if f.endswith("jsonl") for row in git(far, "show", f"{r}:{f}").split("\n")]
        ids = [e["id"] for e in events]
        if len(ids) != len(set(ids)):
            broken.append("R4: an event is there twice")
        broken += self.lost_work(refs) + self.judge_events(events) + self.judge_main(events)
        if [r for r in refs if r.startswith("refs/heads/") and r != "refs/heads/main"]:
            broken.append("R5: there is a second branch")
        return broken

    def lost_work(self, refs: list[str]) -> list[str]:
        """Each piece of work whose step was confirmed by the program stands in some reference, or on the living computer that wrote it."""
        have = set()
        for r in refs:
            if r.startswith(("refs/heads/", "refs/crossroads/task/", "refs/crossroads/save/")):
                have |= set(git(self.w.far, "log", "--name-only", "--format=", "-m", r).split())
        return [f"T9: the work {w} is lost" for w, f in self.words.items() if f not in have and not any(c.home.joinpath("work").exists() and list(c.home.glob(f"work/T-*/{f}")) for c in self.w.computers)]

    def judge_events(self, events: list[dict]) -> list[str]:
        """Two writers of one seat never write at the same time, and no task has too many agents."""
        broken, tasks, held = [], {e["task"]: e["agents"] for e in events if e["kind"] == "task"}, dict[str, dict[str, str]]()
        order = sorted(events, key=lambda e: (e["clock"], e["id"].split(":")[0], int(e["id"].split(":")[1])))
        over = set()
        for e in order:
            if e["kind"] == "claimed":
                mine = held.setdefault(e["task"], {})
                mine[e["receipt"]] = e["by"]
                if len(mine) > tasks[e["task"]]:
                    broken.append(f"T1: {e['task']} has {len(mine)} agents and {tasks[e['task']]} are allowed: {mine}")
            elif e["kind"] == "released":
                held.get(e["task"], {}).pop(e["receipt"], None)
                over.add(e["receipt"])
            elif e["kind"] == "merged":
                task = next(x["task"] for x in events if x["kind"] == "delivery" and x["delivery"] == e["delivery"])
                if f"T-{task}" in over:
                    continue
                self.forget_done(task, held, order, e)
        for seat in "ABCD":
            spans = sorted((min(x["clock"] for x in rows), max(x["clock"] for x in rows), w) for w in {e["id"].split(":")[0] for e in events} if w.startswith(seat + "-") for rows in [[x for x in events if x["id"].startswith(w + ":") and x["as"] == "agent"]] if rows)
            broken += [f"S1: {a[2]} and {b[2]} wrote at the same time" for a, b in zip(spans, spans[1:]) if b[0] <= a[1]]
        return broken

    def forget_done(self, task: str, held: dict[str, dict[str, str]], order: list[dict], merged: dict) -> None:
        """A task whose last milestone is merged has no agents any more."""
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from core.state import compute
        state = compute(order[:order.index(merged) + 1])
        if state.tasks[task].state == "done":
            held[task] = {}

    def judge_main(self, events: list[dict]) -> list[str]:
        """Each step of the main version is the merge of a delivery with a proof and the yes of somebody else."""
        broken, far = [], self.w.far
        proven = {e["delivery"]: e for e in events if e["kind"] == "delivery" and (e.get("proof") or {}).get("exit") == 0}
        chain = git(far, "rev-list", "--first-parent", "main").split()
        for commit in chain[:-1]:
            found = re.search(r"Delivery (D-\w{4})", git(far, "log", "-1", "--format=%B", commit))
            parents = git(far, "log", "-1", "--format=%P", commit).split()
            d = proven.get(found[1]) if found else None
            if not d or len(parents) != 2 or parents[1] != d["commit"]:
                broken.append(f"D1: {commit[:10]} stands in the main version without a proven delivery")
                continue
            steps = set(git(far, "log", "--format=%an", f"{d['base']}..{d['commit']}").split("\n")) | {d["by"]}
            if not any(e["kind"] == "confirmed" and e["delivery"] == d["delivery"] and e["decision"] == "yes" and e["by"] not in steps for e in events):
                broken.append(f"D1: {d['delivery']} has no yes of somebody else")
        seen = [e["commit"] for e in events if e["kind"] == "merged"]
        broken += [f"D2: {c[:10]} is not in the main version any more" for c in seen if subprocess.run(["git", "merge-base", "--is-ancestor", c, "main"], cwd=far).returncode]
        return broken


if __name__ == "__main__":
    sys.exit(0 if Play(int(sys.argv[1]) if len(sys.argv) > 1 else 1, float(sys.argv[2]) if len(sys.argv) > 2 else 60).go() else 1)
