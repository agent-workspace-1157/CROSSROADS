"""One short test for each law with a bold number (build/laws.md). The name begins with the number."""
from __future__ import annotations

import http.server
import json
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from helper import GIT, PYTHON, ROOT, Desk, World, forward, git, master_of, name_in, task_of, until

from core import bell, commands, drops, gitio, keeper, phone, rules, server, setup, stats, system, work
from core.record import Gone, Hall
from core.settings import Env, Refused
from core.state import compute

KEY = "github_pat_" + "Qx7" * 12
SENTENCE = "I read every changed line and it is what the task asks for."


class Laws(unittest.TestCase):
    def setUp(self) -> None:
        own = self._testMethodName[4:6] in ("W1", "B1", "S1", "P1", "P2", "P4", "P8", "K1", "K4")
        self.w = World(ready=os.environ.get("CR_BARE" if own else "CR_FULL", ""))
        self.addCleanup(self.w.close)
        self.addCleanup(os.chdir, ROOT)

    def far_log(self, writer: str) -> list[dict]:
        names = git(self.w.far, "ls-tree", "--name-only", f"refs/crossroads/log/{writer}").split()
        return [json.loads(row) for n in names if n.endswith("jsonl") for row in git(self.w.far, "show", f"refs/crossroads/log/{writer}:{n}").split("\n")]

    def everything_far(self) -> bytes:
        return subprocess.run([GIT, "cat-file", "--batch-all-objects", "--batch"], cwd=self.w.far, capture_output=True).stdout

    # --- K

    def testK1_no_key_in_any_output_or_file(self) -> None:
        heads, lines = [], []

        class Door(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                heads.append(self.headers.get("Authorization") or "")
                self.send_response(403)
                self.end_headers()
                self.wfile.write(KEY.encode())

            def log_message(self, *a: object) -> None:
                pass
        server = http.server.HTTPServer(("127.0.0.1", 0), Door)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        env = Env(f"http://127.0.0.1:{server.server_port}/x.git", "main", "master", KEY, KEY + "r", KEY + "w", self.w.place / "k")
        real = subprocess.Popen
        with mock.patch.object(subprocess, "Popen", lambda args, **k: (lines.append(str(args)), real(args, **k))[1]):
            rows: list[str] = []
            setup.remote(env, lambda name, good, todo: rows.append(f"{name} {todo}"))
            hall = Hall(env, "owner")
            hall.begin()
            self.assertFalse(hall.sync())
            hall.append("message", place="general", text="x")
            self.assertFalse(hall.send())
            try:
                gitio.git(["fetch", env.repo], cwd=hall.bare, net=env)
            except gitio.Offline as error:
                rows.append(str(error))
            keeper.note(hall, f"error with {KEY}")
            hall.close()
        self.assertTrue(any(gitio.basic(KEY) in h for h in heads), "the key did not reach the remote in the head")
        seen = "\n".join(rows + lines + [repr(env)]).encode() + b"".join(p.read_bytes() for p in env.home.rglob("*") if p.is_file())
        for secret in (KEY, gitio.basic(KEY)):
            self.assertNotIn(secret.encode(), seen, "the key stands in an output, a command line or a file")

    def testK2_nothing_with_a_key_leaves(self) -> None:
        m = master_of(self.w)
        t, a = task_of(m, "a.txt"), Desk(self.w, "a", "A")
        a.do("claim", t)
        a.write("a.txt", f"x = {KEY}\n")
        said = a.refused("step", "1", "done")
        self.assertIn("a.txt", said)
        self.assertNotIn(KEY, said)
        a.refused("say", "general", f"my key is {KEY}")
        (self.w.place / "f.txt").write_text(KEY)
        a.refused("say", "general", "a file", file=[str(self.w.place / "f.txt")])
        a.write(".env", "CROSSROADS_TOKEN=abc\n")
        a.do("save")
        self.assertEqual({"a.txt", ".env"}, set(a.hall.get("saved")["left"]))
        self.assertNotIn(KEY.encode(), self.everything_far())
        self.assertNotIn(b"CROSSROADS_TOKEN", self.everything_far())

    def testK4_setup_never_overwrites(self) -> None:
        file = self.w.place / ".env"
        text = setup.invitation(Env(str(self.w.far), "main", "master"), "C")
        self.assertIn("git clone -c credential.helper= ", text, "the clone must never save the key as the login of the computer")
        code = text.split("setup ")[1].split("\n")[0]
        with mock.patch.object(setup, "ENV_FILE", file):
            file.write_text("CROSSROADS_REPO=else\n")
            self.assertRaises(Refused, setup.setup, code)
            self.assertEqual("CROSSROADS_REPO=else\n", file.read_text())
            file.unlink()
            setup.setup(code)
            self.assertIn("already", setup.setup(code))

    # --- R

    def testR2_same_events_same_state(self) -> None:
        m = master_of(self.w)
        t, a, b = task_of(m, "a.txt", steps=3), Desk(self.w, "a", "A"), Desk(self.w, "b", "B")
        a.do("claim", t)
        a.do("step", "add", "x")
        a.do("ask", "what?", pick="this", blocked="milestone")
        b.do("say", "general", "hello")
        a.write("a.txt", "new\n")
        for n in ("2", "3", "4"):
            a.do("step", n, "is done")
        m.hall.sync()
        m.do("answer", next(iter(m.hall.load().questions)), "yes")
        a.do("read")
        a.do("step", "1", "is done")
        b.do("confirm", name_in(a.do("deliver"), "D"), "yes", SENTENCE)
        m.hall.sync()
        events = [json.loads(x) for (x,) in m.hall.base.execute("SELECT body FROM events")]
        for first in [dict(e) for e in events if e["kind"] in ("claimed", "merged", "milestone")]:  # the same claim, merge or milestone once more, by somebody else
            events.append({**first, "id": f"B-ffffff:{len(events)}", "by": "B", "as": "agent"})

        def shown(rows: list[dict]) -> str:
            return repr(vars(compute(rows)))
        want = shown(sorted(events, key=str))
        for seed in range(25):
            random.Random(seed).shuffle(events)
            self.assertEqual(want, shown(events), "another order of arrival gave another state")

    def testR3_no_event_is_lost_after_a_kill(self) -> None:
        a = Desk(self.w, "m", "master", "master")
        script = ("import sys,json;sys.path[:0]=[sys.argv[1]];from pathlib import Path;from core.record import Hall;from core.settings import Env\n"
                  "h=Hall(Env(sys.argv[2],'main','master',home=Path(sys.argv[3])),'master')\n"
                  "while 1:\n for i in range(5): print(h.append('message',place='general',text='x')['id'],flush=True)\n h.send()")
        made: list[str] = []
        for wait in (0.1, 0.4, 0.9):
            p = subprocess.Popen([PYTHON, "-c", script, str(ROOT), str(self.w.far), str(a.env.home)], stdout=subprocess.PIPE, text=True)
            made += [p.stdout.readline().strip() for _ in range(4)]  # type: ignore[union-attr]
            time.sleep(wait)
            p.kill()
            made += [x for x in p.communicate()[0].split("\n")[:-1] if x]
        away = self.w.place / "away"

        def moved() -> bool:  # A Git that the killed program had started can still hold the folder for a moment.
            try:
                self.w.far.rename(away)
            except PermissionError:
                return False
            return True
        self.assertTrue(until(moved))
        a.again()
        made.append(a.hall.append("message", place="general", text="no network")["id"])
        self.assertFalse(a.hall.send())
        away.rename(self.w.far)
        self.assertTrue(a.hall.send())
        self.assertGreater(len(made), 5)
        self.assertEqual(set(), set(made) - {e["id"] for e in self.far_log(a.hall.writer)})

    def testR8_the_first_fetch_takes_what_the_clone_has(self) -> None:
        home, clone = self.w.place / "r8", self.w.place / "r8clone"
        git(self.w.place, "clone", "-q", "--template=", str(self.w.far), str(clone))
        hall = Hall(Env(str(self.w.far), "main", "agent", home=home, bell="off"))
        self.addCleanup(hall.close)
        os.chdir(clone)
        hall.take_from_clone()
        self.assertEqual(self.w.main(), hall.main())  # Without any word of the remote
        git(clone, "remote", "set-url", "origin", "https://x:key@example.org/other.git")
        other = Hall(Env(str(self.w.far), "main", "agent", home=self.w.place / "r8b", bell="off"))
        self.addCleanup(other.close)
        other.take_from_clone()
        self.assertIsNone(other.main())

    def testR4_nothing_is_there_twice(self) -> None:
        a = Desk(self.w, "m", "master", "master")
        real = gitio.push
        for cut in ("before", "after", "after"):
            a.hall.append("message", place="general", text=cut)

            def half(*words: object, **k: object) -> dict[str, str]:
                if cut == "after":
                    real(*words, **k)  # type: ignore[arg-type]
                raise gitio.Offline("cut off")
            with mock.patch.object(gitio, "push", half):
                self.assertFalse(a.hall.send())
            a.again()
            a.hall.send()
        a.hall.send()
        numbers = [int(e["id"].split(":")[1]) for e in self.far_log(a.hall.writer)]
        self.assertEqual(list(range(1, len(numbers) + 1)), numbers)

    def testR5_no_branches_and_no_files_for_the_user(self) -> None:
        m = master_of(self.w)
        t, a = task_of(m, "a.txt"), Desk(self.w, "a", "A")
        a.do("claim", t)
        a.write("a.txt", "new\n")
        a.do("step", "1", "is done")
        a.do("save")
        self.assertEqual("refs/heads/main", git(self.w.far, "for-each-ref", "--format=%(refname)", "refs/heads", "refs/tags"))
        self.assertEqual("1", git(self.w.far, "rev-list", "--count", "main"))
        self.assertEqual("", git(a.clone, "status", "--porcelain", "--ignored"))
        self.assertEqual("main", git(a.clone, "branch", "--format=%(refname:short)"))

    # --- S

    def testS1_one_seat_one_writer(self) -> None:
        m = master_of(self.w)
        desks = [Desk(self.w, f"c{i}") for i in range(4)]
        for seat in "AB":
            won: list[str] = []

            def take(d: Desk) -> None:
                d.hall.seat = seat
                if work.take_seat(d.hall, "", {}):
                    won.append(d.hall.writer)
            threads = [threading.Thread(target=take, args=(d,)) for d in desks]
            [t.start() for t in threads]
            [t.join() for t in threads]
            m.hall.sync()
            self.assertEqual([m.hall.seat_writer(seat)], won)

    def testS4_free_after_its_minutes_and_never_before(self) -> None:
        m, a = master_of(self.w), Desk(self.w, "a", "A")
        b = Desk(self.w, "b", "B")

        def there(seat: str) -> bool:
            m.hall.push()
            try:
                b.hall.push()
            except Gone:
                pass
            m.turn()
            m.hall.sync()
            return seat in m.hall.refs("seat")
        b.do("busy", "60", "a long test")
        m.hall.sync()
        forward(14)
        self.assertTrue(there("A"), "the seat of a lost one was freed before its 15 minutes")
        forward(2)
        self.assertFalse(there("A"), "the seat of a lost one was not freed after 15 minutes")
        for _ in range(4):
            forward(10)
            there("B")
        self.assertTrue(there("B"), "busy did not count as work")
        for _ in range(2):
            forward(10)
            there("B")
        self.assertTrue(there("B"), "a quiet seat was freed before its 30 minutes")
        for _ in range(2):
            forward(10)
            there("B")
        self.assertFalse(there("B"), "a quiet seat was not freed")

    def testS5_who_lost_its_seat_writes_only_its_last_save(self) -> None:
        m = master_of(self.w)
        t, a = task_of(m, "a.txt"), Desk(self.w, "a", "A")
        a.do("claim", t)
        before, writer = self.far_log(a.hall.writer), a.hall.writer
        m.do("free", "A")
        Desk(self.w, "b", "A")
        a.write("a.txt", "the last words\n")
        a.hall.append("message", place="general", text="too late")
        self.assertRaises(Gone, a.hall.push)
        self.assertIn("another computer", a.refused("say", "general", "hello"))
        keeper.Keeper(a.hall).last_save()
        self.assertEqual(before, self.far_log(writer))
        self.assertEqual("the last words", self.w.show("a.txt", f"refs/crossroads/save/{writer}"))

    def testS5_a_seat_that_left_with_a_task_joins_again(self) -> None:
        _, a, _ = self.worker()
        a.write("a.txt", "new\n")
        a.do("step", "1", "done")
        a.do("leave")
        a.do("join", "A")
        self.assertEqual(a.hall.writer, json.loads(git(self.w.far, "show", "refs/crossroads/seat/A:seat.json"))["writer"])

    def testS8_nobody_speaks_as_somebody_above(self) -> None:
        m, a = master_of(self.w), Desk(self.w, "a", "A")
        self.assertIn("not for agents", Desk(self.w, "x").refused("join", "master"))
        for more in ({"as": "master"}, {"as": "owner", "by": "owner"}, {"as": "system"}, {"as": "master", "by": "master"}, {}):
            e = {"v": 1, "id": f"{a.hall.writer}:{100 + len(str(more))}", "clock": 900, "at": "2027-01-01T00:00:00Z", "by": "A", "as": "agent", "kind": "notice", "notice": "N-AAAA", "text": "false", "why": "rule", "state": "there", **more}
            s = compute([e, {**e, "id": e["id"] + "1", "kind": "setting", "name": "quietMinutes", "value": 1}])
            self.assertEqual(([], 10), (s.entries, s.settings["quietMinutes"]), f"this event counted: {more}")
        del m

    # --- T

    def testT1_never_more_agents_than_allowed(self) -> None:
        m = master_of(self.w)
        t, desks = task_of(m, "a.txt", agents=2), [Desk(self.w, s, s) for s in "ABC"]
        results: list[str] = []

        def take(d: Desk) -> None:
            try:
                work.claim(d.hall, t)
                results.append("yes")
            except Refused:
                results.append("no")
        threads = [threading.Thread(target=take, args=(d,)) for d in desks]
        [x.start() for x in threads]
        [x.join() for x in threads]
        m.hall.sync()
        self.assertEqual((["no", "yes", "yes"], 2), (sorted(results), len(m.hall.load().tasks[t].holders)))
        one, free = task_of(m, "b.txt"), next(d for d in desks if not d.hall.load().task_of(d.hall.seat))
        busy = next(d for d in desks if d is not free)
        busy.do("back", "next")
        free.hall.sync()
        busy.do("claim", one)
        real, old = Hall.sync, [True]
        with mock.patch.object(Hall, "sync", lambda self, timeout=8: old.pop() if old else real(self, timeout)):  # Its first look is an old one: the slot seems to be free.
            self.assertRaises(Refused, work.claim, free.hall, one)
        m.hall.sync()
        self.assertEqual([busy.hall.writer], [body["writer"] for name, (_, body, _) in m.hall.refs("claim").items() if name.startswith(one)])

    def testT3_second_agent_only_when_no_task_is_alone(self) -> None:
        m = master_of(self.w)
        big, small = task_of(m, "a.txt", agents=3), task_of(m, "b.txt")
        a, b, c = (Desk(self.w, s, s) for s in "ABC")
        a.do("claim", big)
        self.assertIn(small, b.refused("claim", big))
        b.do("claim", small)
        c.do("claim", big)
        for d in (a, b, c):
            d.do("back", "next")
        with mock.patch.object(Hall, "send", lambda self: True):  # The claim of A is there, and its word is still on the way.
            work.claim(a.hall, big)
        self.assertIn(small, b.refused("claim", big))

    def testT3_the_word_of_the_master_goes_first(self) -> None:
        m = master_of(self.w)
        big, small = task_of(m, "a.txt", agents=3), task_of(m, "b.txt")
        a, b, c = (Desk(self.w, s, s) for s in "ABC")
        a.do("claim", big)
        m.do("give", big, "B")
        b.do("claim", big)
        self.assertIn(small, c.refused("claim", big))

    def testT9_the_next_one_gets_the_work(self) -> None:
        m = master_of(self.w)
        t, a, b = task_of(m, "a.txt n.txt"), Desk(self.w, "a", "A"), Desk(self.w, "b", "B")
        a.do("claim", t)
        a.write("a.txt", "given back\n")
        a.do("back", "no time")
        b.do("claim", t)
        self.assertEqual("given back\n", (b.folder / "a.txt").read_text())
        b.write("n.txt", "lost\n")
        b.turn()
        forward(16)
        m.turn()
        forward(1)
        c = Desk(self.w, "c", "C")
        c.do("claim", t)
        self.assertEqual(("given back\n", "lost\n"), ((c.folder / "a.txt").read_text(), (c.folder / "n.txt").read_text()))

    # --- M

    def testM1_everything_is_new_exactly_once(self) -> None:
        m = master_of(self.w)
        a, b, c = (Desk(self.w, s, s) for s in "ABC")
        c.hall.append("message", place="general", text="slow, with a small clock")
        for i in range(5):
            m.do("say", "general", f"fast {i}")
        m.hall.send()
        first = a.do("read")
        self.assertIn("fast 4", first)
        self.assertNotIn("slow", first)
        c.hall.send()
        second = a.do("read")
        self.assertIn("slow", second, "a late message with a small clock was never shown")
        self.assertNotIn("fast", second)
        a.hall.send()
        m.do("free", "A")
        again = Desk(self.w, "a2", "A")
        self.assertEqual("Nothing is new.", again.do("read"), "the new computer shows it once more")
        del b

    def testM2_too_long_is_refused_and_kept(self) -> None:
        m, a = master_of(self.w), Desk(self.w, "a", "A")
        text = "ä" * 1001
        said = a.refused("say", "general", text)
        self.assertIn(text, Path(re.search(r"kept in (\S+\.md)", said)[1]).read_text("utf-8"))  # type: ignore[index]
        a.do("say", "general", "ä" * 1000)
        m.do("notice", "ü" * 5000, why="rule")

    def testM3_notices_only_from_above_with_a_reason(self) -> None:
        m, a = master_of(self.w), Desk(self.w, "a", "A")
        a.refused("notice", "x", why="rule")
        m.refused("notice", "x")
        m.refused("notice", "x", why="praise")
        m.do("notice", "x", why="rule")
        self.assertEqual(1, sum(e.place == "notices" for e in m.hall.load().entries))

    def testM5_no_question_without_a_pick(self) -> None:
        master_of(self.w)
        a = Desk(self.w, "a", "A")
        a.refused("ask", "what?", blocked="none")
        a.refused("ask", "what?", pick="this")
        self.assertEqual({}, a.hall.load().questions)
        a.do("ask", "what?", pick="this", blocked="none")

    def testM8_a_finished_chat_is_in_no_list(self) -> None:
        from core import server
        m, a = master_of(self.w), Desk(self.w, "a", "A")
        t = task_of(m, "a.txt")
        m.hall.send()
        a.hall.sync()
        a.do("claim", t)
        a.do("say", t, "only some talk")
        a.do("say", t, "@master a word for you")
        a.hall.send()
        m.hall.sync()
        place = next(p for p in server.places_json(m.hall.load()) if p["place"] == t)
        self.assertEqual((False, True), (place["finished"], place["unread"] > 1))
        m.hall.append("taskState", task=t, state="done", reason="enough")
        m.hall.append("message", message="M-TEST", place=t, text="the last word", label=None, to=["A"], files=[], about=None)
        m.hall.send()
        place = next(p for p in server.places_json(m.hall.load()) if p["place"] == t)
        self.assertEqual((True, 0), (place["finished"], place["unread"]))
        first = m.do("read")
        self.assertIn("a word for you", first)
        self.assertNotIn("only some talk", first)
        self.assertNotIn("a word for you", m.do("read"))
        self.assertIn("only some talk", m.do("read", t))
        a.hall.sync()
        self.assertIn("the last word", a.do("read"))
        self.assertNotIn("the last word", a.do("read"))
        self.assertIn("only some talk", a.do("read", t))

    def testT10_what_is_removed_is_in_no_list(self) -> None:
        m, a = master_of(self.w), Desk(self.w, "a", "A")
        one, two = task_of(m, "one.txt"), task_of(m, "two.txt")
        a.hall.sync()
        a.do("claim", one)
        a.hall.send()
        m.hall.sync()
        self.assertIn("works on", m.refused("remove", "P-AAAA"))
        a.refused("remove", two)
        m.do("remove", two)
        a.do("back", "not now")
        a.hall.send()
        m.hall.sync()
        m.do("remove", "P-AAAA")
        m.hall.send()
        a.hall.sync()
        for desk in (m, a):
            listed = desk.do("tasks", all=True) + json.dumps(server.state_json(desk.hall)["topics"]) if desk is m else desk.do("tasks")
            for name in (one, two, "P-AAAA"):
                self.assertNotIn(name, listed)
        a.refused("claim", one)
        self.assertRaises(Refused, task_of, m, "three.txt")

    # --- W

    def testW1_saved_within_two_times(self) -> None:
        self.w.speed = 6  # saveSeconds is 10 seconds here
        m, a = self.w.computer("m", "master"), self.w.computer("a")
        m.run("join")
        m.run("seat", "add", "A")
        m.run("seat", "offer", "A")
        topic = name_in(m.run("topic", "x"), "P")
        file = Path(m.run("write", "task").split("\n")[0])
        file.write_text(f"<!-- crossroads task -->\ntitle: t\ntopic: {topic}\ngoal and why: g\nfiles: a.txt\nproof: git --version\nminutes: 60\nagents: 1\nwaits for: nothing\nfree milestones: yes\nconfirm: agents\nmilestones:\n")
        t = name_in(m.run("post"), "T")
        a.run("join", "A")
        a.run("claim", t)
        (a.folder / "a.txt").write_text("new words\n")
        began = time.time()

        def saved() -> bool:
            refs = git(self.w.far, "for-each-ref", "--format=%(refname)", "refs/crossroads/save").split()
            return any(self.w.show("a.txt", r) == "new words" for r in refs)
        self.assertTrue(until(saved, 40), "it was never saved")
        self.assertLess(time.time() - began, 20, "two times saveSeconds are over")

    def worker(self, files: str = "a.txt", **more: object) -> tuple[Desk, Desk, str]:
        m = master_of(self.w)
        t, a = task_of(m, files, **more), Desk(self.w, "a", "A")  # type: ignore[arg-type]
        a.do("claim", t)
        return m, a, t

    def testW2_a_save_touches_nothing_of_the_agent(self) -> None:
        _, a, _ = self.worker()
        a.write("a.txt", "staged\n")
        git(a.folder, "add", "a.txt")
        a.write("a.txt", "and more\n")
        a.write("new.txt", "new\n")

        def picture() -> tuple[object, ...]:
            index = Path(git(a.folder, "rev-parse", "--path-format=absolute", "--git-path", "index")).read_bytes()
            return index, (a.folder / ".git").read_bytes(), git(a.clone, "for-each-ref"), {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in a.folder.iterdir() if p.is_file()}
        before = picture()
        self.assertTrue(work.save(a.hall))
        self.assertEqual(before, picture())
        self.assertEqual("and more", git(a.hall.bare, "show", f"{a.hall.own('save')}:a.txt"))

    def testW3_saved_work_comes_back_byte_by_byte(self) -> None:
        _, a, t = self.worker("a.txt b.txt c.txt d/")
        data = {"d/bin": bytes(random.Random(1).randbytes(70000)), "d/crlf.txt": b"one\r\ntwo\nthree\r\n", "d/Ünï cödé.txt": "größe 漢字\n".encode(), "a.txt": b"\r\n\r\nmixed\n"}
        for name, raw in data.items():
            a.write(name, raw)
        (a.folder / "c.txt").unlink()
        a.do("step", "note", "c is not needed", deleted=["c.txt"])
        a.write("d/crlf.txt", data["d/crlf.txt"] + b"more\r\n")
        data["d/crlf.txt"] += b"more\r\n"
        (a.folder / "b.txt").unlink()
        a.do("back", "no time")
        b = Desk(self.w, "b", "B")
        b.do("claim", t)
        self.assertEqual(data, {name: (b.folder / name).read_bytes() for name in data})
        self.assertTrue((b.folder / "b.txt").exists(), "a file that nobody named as deleted is gone")
        self.assertFalse((b.folder / "c.txt").exists(), "a file that was named as deleted came back")

    def testW4_a_step_takes_only_files_of_the_task(self) -> None:
        _, a, _ = self.worker("a.txt d/")
        a.write("a.txt", "good\n")
        a.write("b.txt", "not mine\n")
        head, status = git(a.folder, "rev-parse", "HEAD"), git(a.folder, "status", "--porcelain")
        self.assertIn("b.txt", a.refused("step", "1", "done"))
        self.assertEqual((head, status), (git(a.folder, "rev-parse", "HEAD"), git(a.folder, "status", "--porcelain")))
        a.write("b.txt", "b\n")
        a.do("step", "1", "done")
        self.assertEqual("a.txt", git(a.folder, "show", "--name-only", "--format="))

    def testW5_a_missing_file_must_be_named(self) -> None:
        _, a, _ = self.worker("a.txt b.txt")
        (a.folder / "a.txt").unlink()
        self.assertIn("a.txt", a.refused("step", "1", "done"))
        a.refused("step", "1", "done", deleted=["b.txt"])
        a.do("step", "1", "done", deleted=["a.txt"])
        self.assertNotIn("a.txt", git(a.folder, "ls-tree", "--name-only", "HEAD").split())

    def testW6_nobody_commits_by_hand(self) -> None:
        m = master_of(self.w)
        t, a = task_of(m, "a.txt"), Desk(self.w, "b")
        hook = a.clone / ".git" / "hooks" / "pre-commit"
        hook.write_text("#!/bin/sh\necho x >> \"$(git rev-parse --git-common-dir)/called\"\n", newline="\n")
        hook.chmod(0o755)
        for n, v in (("user.name", "x"), ("user.email", "x@x")):
            git(a.clone, "config", n, v)
        before = git(a.clone, "config", "--local", "--list"), git(a.clone, "worktree", "list")
        a.do("join", "B")
        a.do("claim", t)
        a.write("a.txt", "new\n")
        for where in (a.folder, a.clone):
            for words in (["commit", "--allow-empty", "-am", "by hand"], ["push", "origin", "HEAD:refs/heads/mine"]):
                done = subprocess.run([GIT, *words], cwd=where, capture_output=True, text=True)
                self.assertNotEqual(0, done.returncode, f"git {words} went through")
                self.assertIn("CROSSROADS", done.stderr)
        a.do("step", "1", "done")
        self.assertTrue((a.clone / ".git" / "called").exists(), "the hook of the user was not called")
        a.do("leave")
        self.assertEqual(before, (git(a.clone, "config", "--local", "--list"), git(a.clone, "worktree", "list")))
        git(a.clone, "commit", "--allow-empty", "-m", "by hand")

    def testW6_a_hook_never_calls_itself(self) -> None:
        a = Desk(self.w, "b")
        hook = a.clone / ".git" / "hooks" / "pre-commit"
        hook.write_text("#!/bin/sh\nexit 0\n", newline="\n")
        a.do("join", "B")
        own = Path(work.old_hooks(a.clone) or "")
        for lost in ("DELETE FROM clones", f"UPDATE clones SET hooks='{own.as_posix()}'"):  # The second one is what an older version left behind.
            a.hall.outbox.execute(lost)
            work.hands_off(a.hall, a.clone)
            for made in own.iterdir():
                self.assertNotIn(own.as_posix(), made.read_text(encoding="utf-8"), "the hook calls itself")
            self.assertIn(hook.as_posix(), (own / "pre-commit").read_text(encoding="utf-8"))
        a.do("leave")
        self.assertIsNone(work.old_hooks(a.clone))

    def testW8_save_works_when_everything_is_broken(self) -> None:
        m, a, _ = self.worker()
        a.write("a.txt", "mine\n")
        a.do("step", "1", "done")
        first = self.w.place / "first"
        (first / "a.txt").write_text("theirs\n")
        git(first, "-c", "user.name=x", "-c", "user.email=x@x", "commit", "-qam", "theirs")
        git(first, "push", "-q", "origin", "HEAD:main")
        self.assertIn("a.txt", a.refused("deliver"))
        m.do("notice", "unread", why="rule")
        a.hall.sync()
        a.hall.base.close()
        (a.env.home / "state.db").write_bytes(b"this is no database" * 100)
        a.again()
        a.do("save")
        self.assertIn("<<<<<<<", self.w.show("a.txt", f"refs/crossroads/save/{a.hall.writer}"))
        self.assertIn("sort", a.refused("deliver"))

    def testW10_an_automatic_save_finishes_nothing(self) -> None:
        m, a, t = self.worker()
        a.write("a.txt", "only saved\n")
        before, main = repr(vars(a.hall.load().tasks[t])), self.w.main()
        a.turn()
        m.hall.sync()
        self.assertEqual("only saved", self.w.show("a.txt", f"refs/crossroads/save/{a.hall.writer}"))
        state = m.hall.load()
        self.assertEqual((before, {}, main), (repr(vars(state.tasks[t])), state.deliveries, self.w.main()))
        self.assertIn("Not committed", a.refused("deliver"))

    # --- D

    def delivered(self, desk: Desk, file: str, text: str) -> str:
        desk.write(file, text)
        desk.do("step", "1", f"{file} is done")
        name = name_in(desk.do("deliver"), "D")
        desk.hall.sync()
        return name

    def testD1_only_proven_and_confirmed_work(self) -> None:
        m = master_of(self.w)
        check = "import pathlib,sys; t=[pathlib.Path(x).read_text() for x in ('a.txt','b.txt')]; sys.exit('bad' in t[0] or t==['new\\n','new\\n'])"
        proof = f'"{PYTHON}" -c "{check}"'.replace("\\n", "\\n")
        t1, t2 = task_of(m, "a.txt", proof), task_of(m, "b.txt", proof)
        a, b, c = (Desk(self.w, s, s) for s in "ABC")
        start = self.w.main()
        a.do("claim", t1)
        b.do("claim", t2)
        bad = self.delivered(a, "a.txt", "bad\n")
        self.assertEqual("refused", a.hall.load().deliveries[bad].state)
        c.refused("confirm", bad, "yes", SENTENCE)
        a.write("a.txt", "new\n")
        a.do("step", "note", "right now")
        a.do("read")
        good, other = name_in(a.do("deliver"), "D"), self.delivered(b, "b.txt", "new\n")
        a.refused("confirm", good, "yes", SENTENCE)
        c.refused("confirm", good, "yes", "ok")
        self.assertEqual(start, self.w.main())
        c.do("confirm", good, "yes", SENTENCE)
        self.assertEqual("new", self.w.show("a.txt"))
        with mock.patch.object(work, "run_proof", side_effect=AssertionError("the proof ran again")):
            c.do("confirm", other, "yes", SENTENCE)  # The main version has moved, and nobody else changed b.txt.
        self.assertEqual("new", self.w.show("b.txt"))

    def testD1_the_proof_runs_again_for_a_file_that_two_changed(self) -> None:
        m = master_of(self.w)
        first, lines = self.w.place / "first", [f"line {n}\n" for n in range(9)]

        def others(text: str) -> None:
            (first / "a.txt").write_text(text)
            git(first, "-c", "user.name=x", "-c", "user.email=x@x", "commit", "-qam", "a")
            git(first, "push", "-q", "origin", "HEAD:main")
        others("".join(lines))
        check = "import sys; t=open('a.txt').read(); sys.exit('mine' in t and 'theirs' in t)"
        a, c = Desk(self.w, "A", "A"), Desk(self.w, "C", "C")
        a.do("claim", task_of(m, "a.txt", f'"{PYTHON}" -c "{check}"'))
        name = self.delivered(a, "a.txt", "".join(["mine\n", *lines[1:]]))
        others("".join([*lines[:8], "theirs\n"]))
        said = c.do("confirm", name, "yes", SENTENCE)  # Each one is right alone, and the joined file is not.
        self.assertIn("was not taken", said)
        self.assertIn("a.txt too", said)
        self.assertNotIn("mine", self.w.show("a.txt"))

    def testD2_main_only_moves_forward(self) -> None:
        m = master_of(self.w)
        t, a, b = task_of(m, "a.txt"), Desk(self.w, "a", "A"), Desk(self.w, "b", "B")
        a.do("claim", t)
        name, first, real, tips, specs = self.delivered(a, "a.txt", "new\n"), self.w.place / "first", gitio.push, [], []

        def race(env: Env, bare: Path, words: list[str], *more: object, **k: object) -> dict[str, str]:
            if words[0].endswith("refs/heads/main"):
                specs.append(words[0])
                if len(tips) < 2:  # Somebody else is faster, two times.
                    (first / "c.txt").write_text(f"c{len(tips)}\n")
                    git(first, "-c", "user.name=x", "-c", "user.email=x@x", "commit", "-qam", "faster")
                    git(first, "push", "-q", "origin", "HEAD:main")
                    tips.append(self.w.main())
            return real(env, bare, words, *more, **k)  # type: ignore[arg-type]
        with mock.patch.object(gitio, "push", race):
            b.do("confirm", name, "yes", SENTENCE)
        self.assertEqual(("new", "c1", 3), (self.w.show("a.txt"), self.w.show("c.txt"), len(specs)))
        self.assertFalse([s for s in specs if s.startswith("+")])
        for tip in tips:
            git(self.w.far, "merge-base", "--is-ancestor", tip, "main")

    def testD3_a_merge_takes_nothing_back(self) -> None:
        m, a, _ = self.worker()
        a.write("a.txt", "new\n")
        a.do("step", "1", "done")
        first = self.w.place / "first"
        (first / "b.txt").write_text("the work of somebody else\n")
        git(first, "-c", "user.name=x", "-c", "user.email=x@x", "commit", "-qam", "b")
        git(first, "push", "-q", "origin", "HEAD:main")
        a.hall.sync()
        work.join_main(a.hall, a.hall.load().task_of("A"))  # type: ignore[arg-type]
        a.write("b.txt", "b\n")
        a.refused("step", "note", "b as it was")
        with mock.patch.dict(os.environ, {"CROSSROADS_INSIDE": "1"}):
            git(a.folder, "-c", "user.name=A", "-c", "user.email=A@x", "commit", "-qam", "takes b back")
        self.assertIn("b.txt", a.refused("deliver"))
        d = m.hall.load()
        a.hall.append("delivery", delivery="D-AAAA", task=d.holder(a.hall.writer)[0].task if d.holder(a.hall.writer) else a.hall.get("folderTask"), commit=work.keep_head(a.hall, a.hall.get("folderTask")), base=a.hall.main())  # type: ignore[index]
        a.hall.append("delivery", delivery="D-AAAA", task=a.hall.get("folderTask"), commit=git(a.folder, "rev-parse", "HEAD"), base=a.hall.main(), proof={"exit": 0, "seconds": 1, "last": ""})
        a.hall.send()
        self.assertIn("b.txt", Desk(self.w, "b", "B").do("confirm", "D-AAAA", "yes", SENTENCE))
        self.assertEqual("the work of somebody else", self.w.show("b.txt"))

    def testD4_no_delivery_with_unread_things(self) -> None:
        m, a, _ = self.worker()
        a.write("a.txt", "new\n")
        a.do("step", "1", "done")
        for words, more in ((("notice", "a rule"), {"why": "rule"}), (("say", "general", "for you"), {"to": "A"})):
            m.do(*words, **more)
            m.hall.send()
            self.assertIn("unread", a.refused("deliver"))
            a.do("read")
        m.do("say", "general", "for nobody")
        m.hall.send()
        a.do("deliver")

    def testD7_update_brings_the_main_version_and_nothing_else(self) -> None:
        _, a, t = self.worker("a.txt n.txt", steps=2)
        first = self.w.place / "first"

        def others(name: str, text: str) -> None:
            (first / name).write_text(text)
            git(first, "add", name)
            git(first, "-c", "user.name=x", "-c", "user.email=x@x", "commit", "-qm", name)
            git(first, "push", "-q", "origin", "HEAD:main")

        def events() -> int:
            return int(a.hall.outbox.execute("SELECT count(*) FROM events").fetchone()[0])
        before = events()
        self.assertIn("already", a.do("update"))
        others("kit.txt", "the kit\n")
        a.write("a.txt", "mine\n")
        said = a.refused("update")
        self.assertIn("Not committed yet: a.txt", said)
        self.assertIn("then: update", said)
        self.assertFalse((a.folder / "kit.txt").exists())
        a.do("step", "note", "half of it")
        self.assertIn("1 commits, 1 files (kit.txt)", a.do("update"))
        self.assertEqual("the kit\n", (a.folder / "kit.txt").read_text())
        self.assertIn("already", a.do("update"))
        self.assertEqual((before, {}), (events(), a.hall.load().deliveries))
        a.write("n.txt", "after it\n")
        a.do("step", "1", "a step directly after update")
        others("a.txt", "theirs\n")
        said = a.refused("update")
        self.assertIn("a.txt", said)
        self.assertIn("then: update", said)
        self.assertNotIn("deliver", said)
        self.assertIn("Not committed yet", a.refused("update"))
        a.write("a.txt", "mine and theirs\n")
        a.do("step", "2", "joined the main version")
        self.assertIn("already", a.do("update"))
        name = name_in(a.do("deliver"), "D")
        a.hall.sync()
        d = a.hall.load().deliveries[name]
        self.assertEqual(("waits", ["a.txt", "n.txt"]), (d.state, sorted(f["file"] for f in d.files)))
        Desk(self.w, "b", "B").do("confirm", name, "yes", SENTENCE)
        self.assertEqual(("mine and theirs", "the kit", "after it"), tuple(self.w.show(f) for f in ("a.txt", "kit.txt", "n.txt")))

    # --- B

    def testB1_it_rings_everywhere(self) -> None:
        self.w.speed = 6
        m, a = self.w.computer("m", "master"), self.w.computer("a")
        m.run("join")
        m.run("seat", "add", "A")
        m.run("seat", "offer", "A")
        a.run("join", "A")
        waiter = a.start("wait")
        time.sleep(2)
        self.assertIsNone(waiter.poll(), "wait ended without a reason")
        m.run("say", "general", "come here", "--to", "A")
        self.assertIn("one is for you: master: come here", a.end(waiter))
        m.run("say", "general", "and once more", "--to", "A")
        bell_file = a.home / "bell" / "A"
        self.assertTrue(until(lambda: bell_file.exists() and bell_file.read_bytes(), 30), "the file for the programs in front stays empty")
        self.assertIn("[CROSSROADS] 2 new", a.run("hall").split("\n")[-2])
        self.assertNotIn("[CROSSROADS]", a.run("hall"), "the same bell rang twice")
        a.run("read")
        self.assertFalse(bell_file.exists())

    def front(self) -> tuple[Path, Path, dict[str, str], str]:
        """A program in front of a real one, and the shell that runs it. Windows has the shell of Git."""
        shell = shutil.which("sh") or str(Path(GIT).parents[2] / "bin" / "sh.exe")
        place, line = self.w.place / "front", self.w.place / "line"
        (self.w.place / "real").mkdir()
        place.mkdir()
        real = self.w.place / "real" / "tool"
        real.write_text("#!/bin/sh\nprintf 'out:%s\\n' \"$@\"\nwhile IFS= read -r l; do printf 'in:%s\\n' \"$l\"; done\necho err >&2\nexit 7\n", newline="\n")
        (place / "tool").write_text(bell.script(Path(line.as_posix()), real.as_posix()).replace("'" + str(Path(line.as_posix())) + "'", "'" + line.as_posix() + "'"), newline="\n")
        for p in (real, place / "tool"):
            p.chmod(0o755)
        env = {**os.environ, "PATH": os.pathsep.join([str(place), str(place), str(real.parent), str(Path(shell).parent), os.environ["PATH"]])}
        return line, real, env, shell

    def testB2_a_program_in_front_changes_nothing(self) -> None:
        line, real, env, shell = self.front()
        words, text = ["a b", "*", "", "-n", "$x", "ü"], "one\n  two \\n\n".encode()

        def go(command: str) -> tuple[int, bytes, bytes]:
            done = subprocess.run([shell, "-c", f"{command} \"$@\"", "x", *words], input=text, capture_output=True, env=env)
            return done.returncode, done.stdout, done.stderr
        want = go(f"'{real.as_posix()}'")
        self.assertEqual(7, want[0])
        self.assertEqual(want, go("tool"))
        line.write_bytes("[CROSSROADS] 1 new: 'x' %s $y \\n\n".encode())
        self.assertEqual((want[0], want[1], b"[CROSSROADS] 1 new: 'x' %s $y \\n\n" + want[2]), go("tool"))
        self.assertEqual(want, go("tool"), "it rang twice")

    def testB5_a_program_in_front_never_calls_itself(self) -> None:
        _, _, env, shell = self.front()
        done = subprocess.run([shell, "-c", "tool x"], input=b"", capture_output=True, env=env, timeout=10)
        self.assertEqual((7, b"out:x\n"), (done.returncode, done.stdout))
        place = self.w.place / "front"
        end = ".exe" if os.name == "nt" else ""
        (place / f"git{end}").write_text(bell.script(place / "x", "/usr/bin/git"))
        (place / f"git{end}").chmod(0o755)
        with mock.patch.dict(os.environ, {"PATH": env["PATH"]}):
            self.assertNotEqual(place, Path(str(gitio.real_program("git"))).parent, "the program takes its own file for the real one")

    def testB6_a_tag_calls_exactly_these(self) -> None:
        m, a = master_of(self.w), Desk(self.w, "a", "A")
        m.do("seat", "offered", "B")
        for text, called in (("@A look", "A"), ("please, @a and @B.", "A B"), ("(@everyone)", "A B master owner"), ("@agents begin", "A B"), ("@master? @owner!", "master owner"), ("mail a@B.de, `@A`, @types/node, @nobody, @A.py", "")):
            m.do("say", "general", text)
            m.hall.send()
            a.hall.sync()
            state = a.hall.load()
            last = next(e for e in reversed(state.entries) if e.text == text)
            self.assertEqual(called.split(), [s for s in ("A", "B", "master", "owner") if state.calls(s, last)], text)
        self.assertIn("call everybody", a.refused("say", "general", "@everyone stop"))
        self.assertIn("call everybody", a.refused("say", "general", "stop", to="agents"))

    def testB7_a_meeting_of_some_seats_is_only_for_them(self) -> None:
        m, a, b = master_of(self.w), Desk(self.w, "a", "A"), Desk(self.w, "b", "B")
        m.do("meeting", "the secretplan", to="@A", minutes="20")
        for desk in (a, b):
            desk.hall.sync()
        room = next(iter(a.hall.load().rooms))
        self.assertIn("secretplan", a.do("read"))
        self.assertNotIn("secretplan", b.do("read"))
        a.do("say", room, "the secretanswer")
        b.refused("say", room, "let me in")
        a.hall.send()
        b.hall.sync()
        m.hall.sync()
        self.assertNotIn("secretanswer", b.do("read"))
        self.assertIn("secretanswer", m.do("read"))
        m.do("meeting", "everybody now", to="everyone")
        b.hall.sync()
        self.assertEqual(1, len(b.hall.load().rooms))
        self.assertIn("everybody now", b.do("read"))

    # --- Y

    def testY1_an_absent_master_answers_at_once(self) -> None:
        m, a, t = self.worker(steps=2)
        b = task_of(m, "b.txt")
        self.assertNotIn("is not active", a.do("ask", "one?", pick="this", blocked="none"))
        forward(11)
        said = a.do("ask", "two?", pick="this", blocked="milestone")
        self.assertIn("is not active", said)
        self.assertIn("2: m2", said)
        said = a.do("ask", "three?", pick="this", blocked="task")
        self.assertIn(f"claim {b}", said)
        self.assertEqual("", a.folder.name.removesuffix("None-A"))
        self.assertIn("away:" + name_in(said, "Q"), {e.get("key") for e in self.far_log(a.hall.writer)}, "the answer was not in the same push")
        self.assertNotIn(b, [x.task for x in rules.claimable(a.hall.load(), "A") if x.task == t])

    def testY2_system_says_each_thing_once(self) -> None:
        m, a, t = self.worker(minutes=5)
        b, c = Desk(self.w, "b", "B"), Desk(self.w, "c", "C")
        a.do("ask", "what?", pick="this", blocked="none")
        forward(16)
        for d in (b, c, m):
            d.hall.push()
        m.hall.sync()
        self.assertTrue(m.hall.take_away("seat/A", m.hall.refs("seat")["A"][0]))
        for d in (b, c, m):
            d.hall.sync()
        with mock.patch.object(Hall, "sync", lambda self, timeout=8: True):  # None of them sees what the others write.
            for d in (b, c, m):
                system.duties(d.hall)
        for d in (b, c, m):
            d.hall.send()
        m.hall.sync()
        keys = [json.loads(x).get("key") for (x,) in m.hall.base.execute("SELECT body FROM events")]
        said = [e.text for e in m.hall.load().entries if e.by == "SYSTEM"]
        twice = [k for k in set(keys) if k and keys.count(k) > 1]
        self.assertTrue(twice, "the test itself is wrong: nobody said anything twice")
        self.assertEqual(len(said), len(set(said)), "SYSTEM said something twice")
        self.assertEqual(0, len(m.hall.load().tasks[t].holders))

    def testY6_no_merge_before_the_yes(self) -> None:
        m, a, _ = self.worker()
        b = Desk(self.w, "b", "B")
        a.do("ask", "red or blue?", pick="red", blocked="none")
        name = self.delivered(a, "a.txt", "red\n")
        self.assertIn("nobody has decided", b.refused("confirm", name, "yes", SENTENCE))
        self.assertEqual("a", self.w.show("a.txt"))
        m.hall.sync()
        m.do("answer", next(iter(m.hall.load().questions)), "yes")
        b.do("confirm", name, "yes", SENTENCE)
        self.assertEqual("red", self.w.show("a.txt"))

    # --- P

    def page(self) -> tuple[str, str]:
        m = self.w.computer("m", "master")
        process = m.start("page", "--port", "0")
        self.addCleanup(process.stdout.close)  # type: ignore[union-attr]
        line = process.stdout.readline().decode()  # type: ignore[union-attr]
        found = re.search(r"(http://127\.0\.0\.1:\d+)/#key=(\w{32})", line)
        assert found, line
        return found[1], found[2]

    def ask(self, address: str, key: str = "", body: object = None, **heads: str) -> tuple[int, dict]:
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(address, data, {"X-Crossroads-Key": key, **{k.replace("_", "-"): v for k, v in heads.items()}})
        try:
            with urllib.request.urlopen(request, timeout=30) as answer:
                return answer.status, json.loads(answer.read())
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.loads(error.read())

    def testP1_only_on_this_computer(self) -> None:
        import socket
        address, _ = self.page()
        port = int(address.rsplit(":", 1)[1])
        others = {i[4][0] for i in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)} - {"127.0.0.1"}
        self.assertTrue(others)
        for other in others:
            with socket.socket() as s:
                s.settimeout(3)
                self.assertNotEqual(0, s.connect_ex((other, port)), f"it can be reached at {other}")

    def testP2_only_with_the_key(self) -> None:
        address, key = self.page()
        self.assertEqual(200, self.ask(address + "/api/state", key)[0])
        for where, given, heads in (("/api/state", "", {}), ("/api/state", key[:-1] + "!", {}), ("/api/state", key, {"Host": "evil.example"}), ("/api/state", key, {"Origin": "http://evil.example"}), ("/api/do", "", {}), ("/api/stream", "", {})):
            code, answer = self.ask(address + where, given, {} if where == "/api/do" else None, **heads)
            self.assertEqual((403, False), (code, answer["ok"]), f"{where} {heads}")
            self.assertEqual({"ok", "why", "do"}, set(answer))

    def phone_doors(self) -> tuple[str, str, str]:
        """The page in this process, with the phone switched on at an address that only this computer has."""
        for p in (mock.patch.object(phone, "own_address", lambda: "127.0.0.2"), mock.patch.dict(os.environ, {"CROSSROADS_DESK": "off"})):
            p.start()
            self.addCleanup(p.stop)
        door, watcher, key = server.doors(Env(str(self.w.far), "main", "master", home=self.w.place / "p"), 0)
        threading.Thread(target=door.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (watcher.phones.switch(False, server.Handler), door.shutdown(), door.server_close()))
        base = f"http://127.0.0.1:{door.server_port}"
        self.assertFalse(self.ask(base + "/api/phones", key)[1]["on"], "the phone is on at the beginning")
        return base, key, self.ask(base + "/api/do", key, {"command": "phone", "on": True})[1]["address"].rstrip("/")

    def testP1_the_phone_gets_nothing_without_a_key(self) -> None:
        base, key, far = self.phone_doors()
        for given, heads in (("", {}), (key, {})):
            self.assertEqual(403, self.ask(far + "/api/state", given, **heads)[0])
        code = self.ask(base + "/api/do", key, {"command": "phoneCode"})[1]["code"]
        own = self.ask(far + "/api/pair", "", {"code": code, "name": "my phone"})[1]["key"]
        self.assertEqual(200, self.ask(far + "/api/state", own)[0])
        self.assertEqual([403, 403, 403], [self.ask(far + "/api/state", own, **{h: v})[0] for h, v in (("Host", "evil.example"), ("Origin", base), ("Origin", "http://evil.example"))])
        self.assertEqual([403] * 4, [self.ask(far + "/api/phones", own)[0], *(self.ask(far + "/api/do", own, {"command": c})[0] for c in ("phone", "phoneCode", "phoneOff"))])
        self.assertEqual(403, self.ask(base + "/api/state", own)[0], "the key of a phone opens the door of the computer")
        with mock.patch.object(server, "is_private", lambda a: False):
            self.assertEqual(403, self.ask(far + "/api/state", own)[0])
        self.assertNotIn(own, (self.w.place / "p" / "phones.json").read_text())
        self.ask(base + "/api/do", key, {"command": "phone", "on": False})
        self.assertRaises(urllib.error.URLError, self.ask, far + "/api/state", own)

    def testP8_a_code_works_once(self) -> None:
        base, key, far = self.phone_doors()

        def code() -> str:
            return str(self.ask(base + "/api/do", key, {"command": "phoneCode"})[1]["code"])

        def pair(c: str) -> int:
            return self.ask(far + "/api/pair", "", {"code": c, "name": "x"})[0]
        first = code()
        own = self.ask(far + "/api/pair", "", {"code": first, "name": "x"})[1]["key"]
        self.assertEqual(403, pair(first))
        old = code()
        forward(6)
        self.assertEqual(403, pair(old))
        tried = code()
        self.assertEqual([403] * 6, [pair("x") for _ in range(5)] + [pair(tried)])
        stream = urllib.request.urlopen(f"{far}/api/stream?key={own}", timeout=20)
        stream.readline()
        self.ask(base + "/api/do", key, {"command": "phoneOff", "id": self.ask(base + "/api/phones", key)[1]["phones"][0]["id"]})
        stream.read()  # It ends, or this waits until the time is over.
        self.assertEqual(403, self.ask(far + "/api/state", own)[0])

    def testP4_the_page_goes_the_way_of_a_command(self) -> None:
        address, key = self.page()

        def do(**body: object) -> tuple[int, dict]:
            return self.ask(address + "/api/do", key, body)
        self.assertEqual(200, do(command="say", place="general", text="hello")[0])
        self.assertEqual(400, do(command="say", place="general", text="x" * 1001)[0])
        self.assertEqual(400, do(command="notice", text="x", why="praise")[0])
        self.assertEqual(400, do(command="confirm", delivery="D-AAAA", decision="yes", sentence="x")[0])
        self.assertEqual(200, do(command="notice", text="x", why="rule")[0])
        found = self.ask(address + "/api/place/general", key)[1]["messages"]
        self.assertEqual([("owner", "owner", "hello")], [(x["by"], x["as"], x["text"]) for x in found])
        logs = git(self.w.far, "for-each-ref", "--format=%(refname:lstrip=3)", "refs/crossroads/log")
        self.assertTrue(logs.startswith("owner-"), logs)

    def testP7_the_numbers_are_honest(self) -> None:
        m, a, t = self.worker(steps=2)
        b = Desk(self.w, "b", "B")
        a.write("a.txt", "one\ntwo\n")                 # counted by hand: +2 -1
        a.turn()
        a.do("step", "1", "two lines")
        b.do("confirm", name_in(a.do("deliver"), "D"), "no", "the third line is missing")
        a.hall.sync()
        a.do("read")
        a.write("a.txt", "one\ntwo\nthree\n")          # +1 -0
        a.turn()
        a.do("step", "2", "the third line")
        m.do("say", "general", "hello")
        first = self.w.place / "first"                  # somebody else, past the program: +1 -1, so the merge is a real one
        (first / "b.txt").write_text("other\n")
        git(first, "-c", "user.name=x", "-c", "user.email=x@x", "commit", "-qam", "b")
        git(first, "push", "-q", "origin", "HEAD:main")
        b.do("confirm", name_in(a.do("deliver"), "D"), "yes", SENTENCE)
        a.write("a.txt", "x\n" * 50)                    # only saved: no lines of its own
        for d in (a, b, m):
            d.hall.push()
        m.hall.sync()
        saves = sum(git(self.w.far, "log", "--first-parent", "--format=%s", r).count('{"id"') for r in git(self.w.far, "for-each-ref", "--format=%(refname)", "refs/crossroads/save").split())
        found = stats.stats(m.hall, {})
        want = {"commits": 4, "saves": saves, "plus": 3 + 2 + 1 + 1, "minus": 2, "files": 3, "tasksDone": 1, "milestonesDone": 2, "messages": 1, "questions": 0}  # the first commit has 3 files with 1 line
        self.assertEqual(want, found["totals"])
        self.assertGreaterEqual(saves, 2)
        own = found["tasks"][0]
        self.assertEqual((2, 3, 1, 2, 1, 2), (own["commits"], own["plus"], own["minus"], own["deliveries"], own["sentBack"], len(own["milestonesDone"])))
        self.assertEqual({"commits": 2, "plus": 3, "minus": 1}, {k: stats.stats(m.hall, {"task": t})["totals"][k] for k in ("commits", "plus", "minus")})
        self.assertEqual(found["totals"], stats.stats(m.hall, {})["totals"], "the second count is another one")
        self.assertEqual({"working"}, {s["state"] for row in found["seats"] for s in row["spans"]})

    # --- O

    def dropped(self) -> tuple[Desk, Desk, str]:
        """A drop of the owner with a file, and a draft of the master. Gives both and the name of the drop."""
        m = master_of(self.w)
        o = Desk(self.w, "o", role="master")
        o.hall.close()
        o.env, o.hall = m.env, Hall(m.env, "owner")
        o.hall.begin()
        file = drops.keep_file(m.hall.home, b"quokkafile \x00\xff\r\n", "plan.bin")
        name = str(drops.new(m.hall.home, "owner", "the quokkaword stands here", None, [file["file"]])["id"])
        form = self.w.place / "form.md"
        form.write_text("title: Quokkatitle\ntopic: P-AAAA\ngoal and why: a quokkagoal\nand a second line\nfiles: z.txt, z/\nproof: git --version\nminutes: 45\nagents: 2\nwaits for: nothing\nfree milestones: no\nconfirm: master\nmilestones:\n- one\n  - below\n- two\n")
        m.do("drop", "draft", name, str(form))
        return m, o, name

    def testO1_nothing_of_a_drop_leaves_before_its_release(self) -> None:
        m, o, name = self.dropped()
        m.do("drop", "say", name, "is the quokkaword right?")
        task_of(m, "z.txt")
        self.assertIn("belongs to", o.refused("drop", "release", name))  # A refused release must leave nothing outside either.
        draft = drops.load(m.hall.home, name)["drafts"][0]
        self.assertEqual(("draft", True), (draft["state"], "belongs to" in draft["reason"]))
        for d in (m, o):
            d.do("say", "general", "hello")
            d.hall.push()
        m.turn()
        far = self.everything_far()
        self.assertIn(b"hello", far)
        self.assertNotIn(b"quokka", far.lower())
        self.assertNotIn(name.encode(), far)

    def testO2_for_an_agent_the_drop_does_not_exist(self) -> None:
        m, _, name = self.dropped()
        a = Desk(self.w, "a", "A")
        for words in (("drops",), ("drop", name), ("drop", "say", name, "x"), ("drop", "release", name)):
            self.assertEqual(a.refused("nothing").replace("nothing", words[0]), a.refused(*words))
        self.assertIn(name, m.do("drops"))
        skill = self.w.computer("x")
        self.assertEqual(skill.run("help", "nothing", code=1).replace("nothing", "drop"), skill.run("help", "drop", code=1))
        self.assertEqual(skill.run("nothing", "--change", "1", code=1), skill.run("drop", "--change", "1", code=1))
        for text in (skill.run("help"), a.do("card"), a.do("tasks"), a.refused("set"), setup.invitation(a.env, "B")):
            self.assertNotRegex(text, r"(?i)\bdrops?\b(?! <n>| or later)")

    def testO3_only_a_release_makes_a_task(self) -> None:
        m, o, name = self.dropped()
        self.assertEqual({}, m.hall.load().tasks)
        self.assertIn("owner releases", m.refused("drop", "release", name))
        m.do("set", "releaseBy", "master")
        m.do("drop", "release", name)
        self.assertEqual(1, len(m.hall.load().tasks))

    def testO4_the_task_is_the_draft_and_is_made_once(self) -> None:
        m, o, name = self.dropped()
        real = drops.touched

        def killed(*_: object) -> None:
            raise KeyboardInterrupt  # The task is made, and the program dies before this is written down.
        with mock.patch.object(drops, "touched", killed):
            self.assertRaises(KeyboardInterrupt, o.do, "drop", "release", name)
        self.assertEqual("draft", drops.load(m.hall.home, name)["drafts"][0]["state"])
        drops.touched = real
        o.again()
        o.do("drop", "release", name)
        m.hall.sync()
        found = m.hall.load().tasks
        draft = drops.load(m.hall.home, name)["drafts"][0]
        self.assertEqual(([draft["task"]], "out"), (list(found), draft["state"]))
        t = found[draft["task"]]
        self.assertEqual(("Quokkatitle", "P-AAAA", "a quokkagoal\nand a second line", ["z.txt", "z/"], "git --version", 45, 2, None, False, "master"),
                         (t.title, t.topic, t.goal, t.files, t.proof, t.minutes, t.agents, t.waits_for, t.free, t.confirm))
        self.assertEqual([("1", "one"), ("1.1", "below"), ("2", "two")], [(x.n, x.text) for x in t.milestones])
        a = Desk(self.w, "a", "A")
        a.hall.sync()
        self.assertEqual(b"quokkafile \x00\xff\r\n", a.hall.attached(t.attached[0]["file"]))

    # --- X

    def testX3_after_a_kill_the_next_command_works(self) -> None:
        m = master_of(self.w)
        a, real = Desk(self.w, "a", "A"), gitio.git
        calls = [0, 0]

        class Kill(BaseException):
            pass

        def killed(*words: object, **k: object) -> object:
            calls[0] += 1
            if calls[0] == calls[1]:
                raise Kill
            return real(*words, **k)  # type: ignore[arg-type]
        for at in (3, 6, 9, 12, 16):
            t = task_of(m, f"f{at}.txt")
            calls[:] = [0, at]
            with mock.patch.object(gitio, "git", killed), mock.patch.object(work, "git", killed):
                try:
                    a.do("claim", t)
                except Kill:
                    pass
            a.again()
            a.do("card")
            a.do("claim", t)
            self.assertTrue((a.folder / "a.txt").exists(), f"no folder after a kill at call {at}")
            m.hall.sync()
            self.assertEqual(["A"], [h.seat for h in m.hall.load().tasks[t].holders])
            a.do("back", "next")
            m.do("hold", t, "over")
            a.hall.sync()
            a.do("read")


assert commands
