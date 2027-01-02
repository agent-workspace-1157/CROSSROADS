"""The folders of the tasks, saves, steps, proofs and merges."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from . import gitio, rules
from .gitio import git
from .record import FAR, MAIN, Hall, closing_lock
from .settings import ROOT, WINDOWS, Refused, chance, stamp
from .state import Delivery, Holder, Receipt, State, Task

LARGEST = 20 * 2**20
HOOKS = {"pre-commit": "step 1 \"what you did\"", "pre-merge-commit": "deliver", "pre-push": "deliver"}


def folder_of(hall: Hall, task: str) -> Path:
    return hall.home / "work" / f"{task}-{hall.seat}"


def clone_of(hall: Hall) -> Path:
    return Path(str(hall.get("clone")))


def is_env(path: str) -> bool:
    name = path.rsplit("/", 1)[-1].lower()
    return name == ".env" or name.startswith(".env.") and name != ".env.example"


# --- taking a seat and a task


def seat_commit(hall: Hall, ref: str, name: str, body: dict[str, Any]) -> None:
    text = json.dumps(body)
    gitio.import_commits(hall.bare, [(ref, None, text, {name: text.encode()})])


def take_seat(hall: Hall, old: str, computer: dict[str, str]) -> bool:
    """Claims the seat, with the word `joined` in the same push. The remote decides who was first (S1)."""
    hall.begin()
    hall.put(computer=computer.get("system", ""))
    hall.append("joined", writer=hall.writer, computer=computer)
    seat_commit(hall, hall.own("seat"), "seat.json", {"writer": hall.writer, "since": stamp(), "t": time.time()})
    hall.put(seatSha=gitio.parse(hall.own("seat"), hall.bare))
    ref = f"{FAR}/seat/{hall.seat}"
    try:
        answer = hall.push({hall.own("seat"): ref}, {ref: old})
    except gitio.Offline:
        hall.put(writer=None)
        raise
    if answer.get(ref) != "ok":
        hall.put(writer=None)
        return False
    return True


def claim(hall: Hall, task_id: str) -> tuple[Task, Receipt | None]:
    """Takes the lowest free slot of a task, and makes the folder. Saved work comes along (T9)."""
    for _ in range(6):
        if not hall.sync():
            raise gitio.Offline("the remote was not reached")
        state = hall.load()
        held = state.holder(hall.writer)
        if held and held[0].task == task_id:
            if hall.waiting():
                hall.send()
            return held[0], make_folder(hall, state, held[0], held[1])
        slots = {name: body for name, (_, body, _) in hall.refs("claim").items() if name.startswith(task_id + "/")}
        own = next(((int(name.split("/")[1]), body) for name, body in slots.items() if body.get("writer") == hall.writer and body["receipt"] not in state.receipts), None)
        task = rules.can_claim(state, task_id, hall.seat)
        if own:
            slot, receipt = own[0], str(own[1]["receipt"])
        else:
            free = [n for n in range(1, task.agents + 1) if f"{task_id}/{n}" not in slots]
            if not free:
                raise Refused(f"{task_id} was just taken by somebody else.", "tasks")
            begun = {name.split("/")[0] for name, (_, body, _) in hall.refs("claim").items() if body.get("receipt") not in state.receipts}
            alone = [t.task for t in rules.claimable(state, hall.seat) if not t.holders and t.task not in begun]
            if task_id in begun and alone and task.reserved != hall.seat:  # Somebody took it a moment ago, and only the word about it is still on its way (T3).
                raise Refused(f"{task_id} was just taken by somebody else, and another task has nobody.", f"claim {alone[0]}")
            slot, receipt = free[0], hall.name("S", state)
            ref = f"{FAR}/claim/{task_id}/{slot}"
            seat_commit(hall, hall.own("claim"), "claim.json", {"writer": hall.writer, "receipt": receipt, "t": time.time()})
            # No "+" in front: it would count more than the condition, and take the slot from somebody else.
            if hall.push({hall.own("claim"): ref}, {ref: ""}).get(ref) != "ok":
                continue
        saved = state.open_receipts(task_id)
        hall.append("claimed", task=task_id, slot=slot, receipt=receipt, took=saved[-1].receipt if saved else None)
        hall.put(doing=f"begins with \"{task.title}\"", dirtySince=None, claimedAt=time.time(), taskRef=None, taskPushed=None, active=time.time(), timeKey=None)
        hall.send()
        state = hall.load()
        held = state.holder(hall.writer)
        if held:
            return held[0], make_folder(hall, state, *held)
    raise Refused(f"{task_id} is wanted by many at this moment.", "tasks")


def make_folder(hall: Hall, state: State, task: Task, holder: Holder) -> Receipt | None:
    """The folder of a task: on the newest main version, or on the saved work of the one before."""
    folder, clone = folder_of(hall, task.task), clone_of(hall)
    took = state.receipts.get(state.receipts[holder.receipt].took or "")
    if folder.is_dir() and hall.get("folderOf") == holder.receipt:
        return took
    found = find_save(hall, state, took) if took else None
    if folder.exists():
        if took and hall.get("folderOf") == took.receipt:  # The same computer came back: its folder is the newest state of this work.
            hall.put(folderTask=task.task, folderOf=holder.receipt, base=hall.get("base") or hall.main())
            return took
        git(["worktree", "move", str(folder), f"{folder}-old-{chance.randrange(16**6):06x}"], cwd=clone, check=False)
        if folder.exists():
            folder.rename(f"{folder}-old-{chance.randrange(16**6):06x}")
    main = hall.main()
    if not main:
        raise Refused(f"The main version {hall.env.main} has no commit yet.", "ask the owner to push a first commit")
    start = str(found[1]["base"]) if found else main
    git(["fetch", "-q", "--no-tags", "--no-write-fetch-head", str(hall.bare), start], cwd=clone)
    git(["worktree", "prune"], cwd=clone, check=False)
    folder.parent.mkdir(parents=True, exist_ok=True)
    git(["worktree", "add", "-q", "--detach", str(folder), start], cwd=clone, timeout=600)
    if found:
        put_back(hall, folder, *found)
    hall.put(folderTask=task.task, folderOf=holder.receipt, base=main if not found else found[1].get("main") or start)
    save(hall)
    return took if found else None


def drop_folder(hall: Hall, task: str) -> None:
    """Takes the folder away. Only after its work is on the remote."""
    folder, clone = folder_of(hall, task), clone_of(hall)
    if Path.cwd().is_relative_to(folder):
        os.chdir(clone)
    git(["worktree", "remove", "--force", str(folder)], cwd=clone, check=False)
    gitio.remove_tree(folder)
    git(["worktree", "prune"], cwd=clone, check=False)
    hall.put(folderOf=None, folderTask=None)


# --- saving


def save(hall: Hall) -> str | None:
    """A snapshot of the folder in the bare repository. The index, the branch and the files of the agent are never touched (W2).

    It asks nobody, and reads no events, so it works when everything else is broken (W8). Gives the commit, or None when nothing is new.
    """
    task, receipt = hall.get("folderTask"), hall.get("folderOf")
    if not task or not receipt or not (folder_of(hall, task) / ".git").exists():
        return None
    with closing_lock(hall.home, f"save-{hall.seat}", 60):
        return snapshot(hall, folder_of(hall, task), task, receipt)


def snapshot(hall: Hall, folder: Path, task: str, receipt: str) -> str | None:
    bare = hall.bare
    index = hall.home / "work" / f".index-{hall.seat}"
    env = {"GIT_DIR": str(bare), "GIT_WORK_TREE": str(folder), "GIT_INDEX_FILE": str(index)}
    head = git(["rev-parse", "HEAD"], cwd=folder).text
    if gitio.parse(head, bare) is None:
        git(["fetch", "-q", "--no-tags", "--no-write-fetch-head", str(folder), f"+HEAD:{hall.own('head')}"], cwd=bare)
    last = hall.get("saved") or {}
    if last.get("receipt") != receipt or last.get("head") != head or not index.exists():
        index.unlink(missing_ok=True)
        git(["read-tree", head], cwd=folder, env=env)
    gone = git(["ls-files", "-z", "-d"], cwd=folder, env=env).names
    changed = [p for p in git(["ls-files", "-z", "-m", "-o", "--exclude-standard"], cwd=folder, env=env).names if p not in set(gone)]
    left = [p for p in dict.fromkeys(changed) if left_out(hall, folder, p)]
    take = [p for p in changed if p not in set(left)]
    if gone or take:
        git(["update-index", "--add", "--remove", "-z", "--stdin"], cwd=folder, env=env, data=b"".join(p.encode("utf-8", "surrogateescape") + b"\0" for p in [*gone, *take]))
    tree = git(["write-tree"], cwd=folder, env=env).text
    now = {"receipt": receipt, "head": head, "tree": tree, "left": left}
    if {k: last.get(k) for k in now} == now:
        return None
    base = str(hall.get("base") or head)
    missing = git(["diff", "--name-only", "--no-renames", "--diff-filter=D", "-z", head, tree], cwd=bare).names
    deleted = git(["diff", "--name-only", "--no-renames", "--diff-filter=D", "-z", base, head], cwd=bare).names if gitio.parse(base, bare) else []
    merge = git(["rev-parse", "-q", "--verify", "MERGE_HEAD"], cwd=folder, check=False).text
    body = {"id": receipt, "writer": hall.writer, "seat": hall.seat, "task": task, "base": head, "main": base, "time": stamp(), "leftOut": left, "missing": missing, "deleted": deleted, "merge": merge,
            "state": "open"}
    parent = gitio.parse(hall.own("save"), bare)
    made = git(["commit-tree", tree, *(["-p", parent] if parent else []), "-p", head, "-F", "-"], cwd=bare, env=gitio.seat_author(hall.seat), data=json.dumps(body, ensure_ascii=False).encode()).text
    git(["update-ref", hall.own("save"), made], cwd=bare)
    if last.get("tree") not in (None, tree):
        hall.put(active=time.time())
    hall.put(saved={**now, "commit": made}, savedAt=time.time())
    return made


def left_out(hall: Hall, folder: Path, path: str) -> bool:
    """What never leaves this computer: keys, and what is too large."""
    file = folder / path
    try:
        if is_env(path) or not file.is_symlink() and file.stat().st_size > LARGEST:
            return True
        return not file.is_symlink() and gitio.holds_key(file.read_bytes(), hall.env)
    except OSError:
        return True


def find_save(hall: Hall, state: State, receipt: Receipt | None) -> tuple[str, dict[str, Any]] | None:
    """The newest snapshot of a receipt. Is there none, the one that it began with counts."""
    while receipt:
        ref = f"refs/saves/{receipt.writer}"
        fetched = git(["fetch", "-q", "--no-tags", "--no-write-fetch-head", hall.env.repo, f"+{FAR}/save/{receipt.writer}:{ref}"], cwd=hall.bare, check=False, net=hall.env, timeout=300)
        own = f"refs/own/{receipt.writer}/save"
        for name in (own, ref) if gitio.parse(own, hall.bare) else (ref,) if fetched.code == 0 else ():
            for row in git(["log", "--first-parent", "--format=%H%x00%B%x01", name], cwd=hall.bare).text.split("\x01"):
                commit, _, text = row.strip("\n").partition("\0")
                if text.startswith("{"):  # Behind the first snapshot of the chain begins the history of the repository.
                    body = json.loads(text)
                    if body["id"] == receipt.receipt:
                        return commit, body
        receipt = state.receipts.get(receipt.took or "")
    return None


def put_back(hall: Hall, folder: Path, commit: str, body: dict[str, Any]) -> None:
    """Puts a snapshot into a fresh folder, byte by byte. A missing file goes only when the receipt names it as deleted (W3)."""
    index = folder.parent / f".back-{hall.seat}"
    env = {"GIT_DIR": str(hall.bare), "GIT_WORK_TREE": str(folder), "GIT_INDEX_FILE": str(index)}
    git(["read-tree", commit], cwd=folder, env=env)
    paths = git(["ls-files", "-z", "-m"], cwd=folder, env=env).out  # Everything that is not there yet, or not with the same bytes.
    git(["checkout-index", "-f", "-z", "--stdin"], cwd=folder, env=env, data=paths)
    index.unlink(missing_ok=True)
    for path in git(["diff", "--name-only", "--no-renames", "--diff-filter=D", "-z", str(body["base"]), commit], cwd=hall.bare).names:
        if path in body["deleted"] or body.get("merge") and not git(["ls-tree", "--name-only", str(body["merge"]), "--", path], cwd=hall.bare).out:
            (folder / path).unlink(missing_ok=True)
    if body.get("merge"):
        git(["fetch", "-q", "--no-tags", "--no-write-fetch-head", str(hall.bare), str(body["merge"])], cwd=folder)
        git(["update-ref", "MERGE_HEAD", str(body["merge"])], cwd=folder)


# --- steps


def changes(folder: Path) -> tuple[list[str], list[str]]:
    """Changed files and missing files. An own .env that Git does not know does not count (K3)."""
    changed: list[str] = []
    missing: list[str] = []
    rows = git(["status", "--porcelain=v1", "-z", "-uall", "--no-renames"], cwd=folder).names
    # Other line ends alone are no change, but `status` names such a file when its size is another one.
    real = set(git(["diff", "--name-only", "-z"], cwd=folder).names) if any(r.startswith(" M") for r in rows) else set()
    for row in rows:
        path = row[3:]
        if row.startswith("??") and is_env(path) or row.startswith(" M") and path not in real:
            continue
        (changed if (folder / path).exists() or (folder / path).is_symlink() else missing).append(path)
    return changed, missing


def commit_step(hall: Hall, task: Task, sentence: str, deleted: list[str]) -> str | None:
    """Commits into the folder. A wrong file refuses all of it, before anything is changed (W4, W5)."""
    folder = folder_of(hall, task.task)
    changed, missing = changes(folder)
    merge = git(["rev-parse", "-q", "--verify", "MERGE_HEAD"], cwd=folder, check=False).text
    named = {p.replace("\\", "/").strip("/") for p in deleted}
    fits = [p for p in (*changed, *missing) if not rules.in_list(p, task.files)]
    strange = [p for p in fits if not (merge and same_as(folder, p, merge))]
    if strange:
        raise Refused(f"Not in the list of this task: {few(strange)}. Nothing was committed.", f"take it back (git checkout -- <file>, or delete a new one), or: ask \"may I change {strange[0]}?\" --pick \"...\" --blocked none")
    gone = [p for p in missing if not rules.in_list(p, list(named)) and not (merge and same_as(folder, p, merge))]
    if gone:
        raise Refused(f"This deletes files: {few(gone)}. Nothing was committed.", f"bring it back: git checkout HEAD -- {gone[0]}. On purpose? Then the same step with --deleted {gone[0]}")
    for path in changed:
        if is_env(path) or not (folder / path).is_symlink() and (folder / path).is_file() and gitio.holds_key((folder / path).read_bytes(), hall.env):
            raise Refused(f"A key stands in {path}, or something that looks like one. Nothing was committed.", "take it out, then step again")
        if merge and (folder / path).is_file() and re.search(rb"^(<<<<<<<|>>>>>>>) ", (folder / path).read_bytes(), re.M):
            raise Refused(f"The same lines were changed in {path}, and the marks still stand there.", "put the file right, then step again")
    if not changed and not missing and not merge:
        return None
    paths = b"".join(p.encode("utf-8", "surrogateescape") + b"\0" for p in [*changed, *missing])
    if paths:
        git(["--literal-pathspecs", "add", "-A", "--pathspec-from-file=-", "--pathspec-file-nul"], cwd=folder, data=paths)
    git(["commit", "-q", "--allow-empty", "--cleanup=verbatim", "-F", "-"], cwd=folder, env=gitio.seat_author(hall.seat), data=f"{sentence}\n\nCROSSROADS task {task.task}\n".encode(), timeout=600)
    return keep_head(hall, task.task)


def same_as(folder: Path, path: str, commit: str) -> bool:
    """Is this file exactly as in the other version? Then it came from there, and not from the agent."""
    far = git(["rev-parse", "-q", "--verify", f"{commit}:{path}"], cwd=folder, check=False).text
    if not (folder / path).exists():
        return not far
    return far == git(["hash-object", "--path", path, str(folder / path)], cwd=folder, check=False).text


def keep_head(hall: Hall, task: str) -> str:
    """The newest commit of the folder goes out with the next push."""
    folder = folder_of(hall, task)
    git(["fetch", "-q", "--no-tags", "--no-write-fetch-head", str(folder), f"+HEAD:{hall.own('task')}"], cwd=hall.bare)
    hall.put(taskRef=f"{FAR}/task/{task}/{hall.seat}", dirtySince=None)
    return git(["rev-parse", "HEAD"], cwd=folder).text


def few(paths: list[str]) -> str:
    return ", ".join(paths[:8]) + (f" and {len(paths) - 8} more" if len(paths) > 8 else "")


# --- deliveries


def join_main(hall: Hall, task: Task, then: str = "deliver") -> tuple[str, str]:
    """Merges the newest main version into the folder. Gives the commit and the main version. `then` is the command to give again after a conflict."""
    folder, main = folder_of(hall, task.task), hall.main()
    assert main
    git(["fetch", "-q", "--no-tags", "--no-write-fetch-head", str(hall.bare), main], cwd=folder)
    done = git(["merge", "-q", "-m", f"the newest {hall.env.main}", main], cwd=folder, env=gitio.seat_author(hall.seat), check=False, timeout=600)
    if done.code:
        both = git(["diff", "--name-only", "--diff-filter=U", "-z"], cwd=folder).names
        raise Refused(f"The same lines were changed by somebody else: {few(both) or done.err[-300:]}", f'put these files right in your folder, then: step note "joined the main version", then: {then}')
    commit = keep_head(hall, task.task)
    hall.put(base=main)
    return commit, main


def outside(hall: Hall, task: Task, base: str, commit: str) -> list[str]:
    """Files that this work changes, and that are not in the list of its task (D3)."""
    return [p for p in git(["diff", "--name-only", "--no-renames", "-z", base, commit], cwd=hall.bare).names if not rules.in_list(p, task.files)]


def counted(hall: Hall, base: str, commit: str) -> list[dict[str, Any]]:
    rows = git(["diff", "--numstat", "--no-renames", "-z", base, commit], cwd=hall.bare).names
    parts = [row.split("\t", 2) for row in rows if row.count("\t") == 2]
    return [{"file": p, "plus": int(a) if a.isdigit() else 0, "minus": int(b) if b.isdigit() else 0} for a, b, p in parts][:500]


def writers_of(hall: Hall, d: Delivery) -> set[str]:
    """Who wrote a step of this delivery."""
    fetch_task(hall, d)
    names = git(["log", "--format=%ae", f"{d.base}..{d.commit}"], cwd=hall.bare).text.splitlines()
    return {n.split("@")[0] for n in names if n.endswith("@crossroads.invalid")}


def fetch_task(hall: Hall, d: Delivery) -> None:
    if not gitio.parse(d.commit, hall.bare):
        git(["fetch", "-q", "--no-tags", "--no-write-fetch-head", hall.env.repo, f"+{FAR}/task/{d.task}/*:refs/tasks/{d.task}/*"], cwd=hall.bare, net=hall.env, timeout=300)
    if not gitio.parse(d.commit, hall.bare):
        raise Refused(f"The commit of {d.delivery} is not on the remote any more.", "tasks")


def run_proof(folder: Path, command: str, limit: float) -> dict[str, Any]:
    """Runs the proof, a command line of the user, and ends it with all its children when it takes too long (D5)."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "CROSSROADS_INSIDE"} | {"CROSSROADS_QUIET": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    began = time.monotonic()
    with tempfile.TemporaryFile() as out:
        process = subprocess.Popen(command, shell=True, cwd=folder, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, **gitio.no_window())
        late = ""
        try:
            code = process.wait(limit)
        except subprocess.TimeoutExpired:
            code, late = 124, "\nThe proof took too long and was ended."
        if late or not WINDOWS:
            gitio.end_tree(process)
        out.seek(max(0, out.seek(0, 2) - 6000))
        text = out.read().decode("utf-8", "replace")
    return {"exit": code, "seconds": round(time.monotonic() - began, 1), "last": "\n".join((text + late).strip().splitlines()[-20:])[-2000:]}


class Clean:
    """A folder of its own with exactly one commit, so that a proof sees nothing else (D1)."""

    def __init__(self, hall: Hall, name: str, commit: str) -> None:
        self.hall, self.commit, self.path = hall, commit, hall.home / "work" / f"{name}-{chance.randrange(16**6):06x}"

    def __enter__(self) -> Path:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        git(["worktree", "prune"], cwd=self.hall.bare, check=False)
        git(["worktree", "add", "-q", "--detach", str(self.path), self.commit], cwd=self.hall.bare, timeout=600)
        return self.path

    def __exit__(self, *_: object) -> None:
        for _try in range(5):
            gitio.remove_tree(self.path)
            if not self.path.exists():
                break
            time.sleep(0.3)
        git(["worktree", "prune"], cwd=self.hall.bare, check=False)


def clean_proof(text: str, hall: Hall) -> str:
    """The last lines of a proof without anything that looks like a key."""
    return "[the output held a key and is not shown]" if gitio.holds_key(text.encode(), hall.env) else text


def prove(hall: Hall, d: Delivery) -> tuple[dict[str, Any], str]:
    """The proof of a delivery on exactly its commit. Gives the result, and why it is refused, or ""."""
    state = hall.load()
    task = state.tasks[d.task]
    with Clean(hall, "proof", d.commit) as folder:
        proof = run_proof(folder, task.proof, state.seconds("proofMinutes"))
    proof["last"] = clean_proof(proof["last"], hall)
    return proof, "" if proof["exit"] == 0 else f"the proof ended with {proof['exit']}:\n{proof['last']}"


def merge(hall: Hall, d: Delivery, title: str, sentence: str) -> tuple[str, str]:
    """Brings a confirmed delivery into the main version, without force (D2). Gives the commit, or "" and why not."""
    state = hall.load()
    task = state.tasks[d.task]
    for _ in range(5):
        if not hall.sync(20):
            raise gitio.Offline("the remote was not reached")
        fetch_task(hall, d)
        main = hall.main()
        assert main
        if gitio.is_ancestor(d.commit, main, hall.bare):
            found = git(["rev-list", "--merges", "--ancestry-path", f"{d.commit}..{main}"], cwd=hall.bare).text.splitlines()
            return (found[-1] if found else main), ""
        if gitio.is_ancestor(main, d.commit, hall.bare):
            tree = git(["rev-parse", d.commit + "^{tree}"], cwd=hall.bare).text
        else:
            tree, why = merge_apart(hall, d, task, main, state.seconds("proofMinutes"))
            if why:
                return "", why
        wrong = outside(hall, task, main, tree)
        if wrong:
            return "", f"it would change files outside of the task: {few(wrong)}"
        text = f"{title}\n\nDelivery {d.delivery} of {d.by}, task {d.task}\nConfirmed by {hall.seat}: {sentence}\n"
        made = git(["commit-tree", tree, "-p", main, "-p", d.commit, "-F", "-"], cwd=hall.bare, env=gitio.seat_author(hall.seat), data=text.encode()).text
        target = f"refs/heads/{hall.env.main}"
        with closing_lock(hall.home, "net", 20):
            answer = gitio.push(hall.env, hall.bare, [f"{made}:{target}"], timeout=60)
        if answer.get(target) == "ok":
            git(["update-ref", f"{MAIN}/{hall.env.main}", made], cwd=hall.bare)
            return made, ""
    return "", "the main version moved five times in between"


def merge_apart(hall: Hall, d: Delivery, task: Task, main: str, limit: float) -> tuple[str, str]:
    """The main version has moved: merge in a folder of its own. The proof of the delivery counts. Only when somebody else
    changed a file that this delivery changes too, the joined file was never proven, and the proof runs again (D1)."""
    with Clean(hall, "merge", main) as folder:
        done = git(["merge", "-q", "--no-commit", "--no-ff", d.commit], cwd=folder, env=gitio.seat_author(hall.seat), check=False, timeout=600)
        if done.code:
            both = git(["diff", "--name-only", "--diff-filter=U", "-z"], cwd=folder).names
            return "", f"the same lines were changed by somebody else: {few(both) or done.err[-300:]}"
        tree = git(["write-tree"], cwd=folder).text
        base = git(["merge-base", main, d.commit], cwd=hall.bare).text
        theirs, mine = (set(git(["diff", "--name-only", "--no-renames", "-z", base, end], cwd=hall.bare).names) for end in (main, d.commit))
        if not theirs & mine:
            return tree, ""
        proof = run_proof(folder, task.proof, limit)
        if proof["exit"]:
            return "", f"somebody else changed {few(sorted(theirs & mine))} too, and the proof ended with {proof['exit']} there:\n{clean_proof(proof['last'], hall)}"
    return tree, ""


# --- hands off


def old_hooks(clone: Path) -> str | None:
    return git(["config", "--local", "core.hooksPath"], cwd=clone, check=False).text or None


def hands_off(hall: Hall, clone: Path) -> None:
    """Nobody but the program commits and pushes in this clone (W6). The hooks of the user are still called."""
    place = hall.home / "bell" / "hooks"

    def own(path: str | None) -> bool:
        return bool(path) and place.resolve() in Path(str(path)).resolve().parents
    row = hall.outbox.execute("SELECT hooks FROM clones WHERE path=?", (str(clone),)).fetchone()
    if row and not own(row[0]):
        return
    before = old_hooks(clone)
    usual = Path(git(["rev-parse", "--path-format=absolute", "--git-path", "hooks"], cwd=clone).text)
    if own(str(usual)):  # The outbox was lost after `join`. A hook must never call itself.
        before, usual = None, Path(git(["rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=clone).text) / "hooks"
    hall.outbox.execute("INSERT OR REPLACE INTO clones VALUES(?,?)", (str(clone), before))
    place = place / usual_name(clone)
    place.mkdir(parents=True, exist_ok=True)
    others = [p.name for p in usual.iterdir() if p.is_file() and not p.name.endswith(".sample")] if usual.is_dir() else []
    for name in {*HOOKS, *others}:
        lines = ["#!/bin/sh"]
        if name in HOOKS:
            todo = f"Do this: python {(ROOT / 'crossroads.py').as_posix()} {HOOKS[name]}".replace("'", "")
            lines.append(f"if [ \"$CROSSROADS_INSIDE\" != 1 ]; then printf '%s\\n' 'CROSSROADS commits and pushes here, and nobody by hand.' '{todo}' >&2; exit 1; fi")
        old = (usual / name).as_posix().replace("'", "'\\''")
        lines.append(f"if [ -x '{old}' ]; then exec '{old}' \"$@\"; fi\nexit 0")
        (place / name).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        (place / name).chmod(0o755)
    git(["config", "--local", "core.hooksPath", place.as_posix()], cwd=clone)


def usual_name(clone: Path) -> str:
    return hashlib.sha256(str(clone).encode()).hexdigest()[:8]


def hands_free(hall: Hall, clone: Path) -> None:
    """Everything as it was before `join`, when no other seat of this computer needs this clone."""
    if any(hall.get("clone", s) == str(clone) and s != hall.seat and not hall.get("gone", s) for s in hall.mine()):
        return
    row = hall.outbox.execute("SELECT hooks FROM clones WHERE path=?", (str(clone),)).fetchone()
    if row is None or not clone.is_dir():
        return
    if row[0] is None:
        git(["config", "--local", "--unset", "core.hooksPath"], cwd=clone, check=False)
    else:
        git(["config", "--local", "core.hooksPath", row[0]], cwd=clone)
    hall.outbox.execute("DELETE FROM clones WHERE path=?", (str(clone),))
    gitio.remove_tree(hall.home / "bell" / "hooks" / usual_name(clone))


def give_back(hall: Hall, reason: str) -> str | None:
    """Saves, and releases the task of this seat. Gives the receipt."""
    state = hall.load()
    found = state.holder(hall.writer)
    if not found:
        return None
    task, holder = found
    save(hall)
    folder = folder_of(hall, task.task)
    empty = folder.is_dir() and not any(changes(folder)) and git(["rev-parse", "HEAD"], cwd=folder).text == hall.get("base")
    hall.append("released", task=task.task, slot=holder.slot, receipt=holder.receipt, reason=reason, empty=empty)
    ref = f"claim/{task.task}/{holder.slot}"
    known = hall.refs("claim").get(ref[6:])
    gone = False
    if known and known[1].get("receipt") == holder.receipt:  # The word and the free slot go out together.
        gone = hall.push({"": f"{FAR}/{ref}"}, {f"{FAR}/{ref}": known[0]}).get(f"{FAR}/{ref}") == "ok"
    if not gone:
        if not hall.send():
            raise gitio.Offline("your work is saved on this computer, and goes out when the remote can be reached")
        free_claim(hall, task.task, holder.receipt)
    drop_folder(hall, task.task)
    return holder.receipt


def free_claim(hall: Hall, task: str, receipt: str) -> None:
    hall.sync()
    for name, (sha, body, _) in hall.refs("claim").items():
        if name.startswith(task + "/") and body.get("receipt") == receipt:
            hall.take_away(f"claim/{name}", sha)

