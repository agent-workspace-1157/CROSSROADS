"""Every call of Git, and nowhere else. A key reaches Git only over the environment of the child process."""
from __future__ import annotations

import base64
import os
import re
import shutil
import signal
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

from .settings import WINDOWS, Env

MARK = "# CROSSROADS bell"
KEY_LIKE = re.compile(rb"ghp_\w{16}|github_pat_\w{16}|gho_\w{16}|\bsk-[\w-]{20}|\bAKIA[0-9A-Z]{12}|\bxox[a-z]-[\w-]{8}|-----BEGIN [A-Z ]*PRIVATE KEY-----")


class GitError(Exception):
    """Git said no. The text holds no key."""


class Offline(Exception):
    """The remote was not reached."""


@dataclass(frozen=True)
class Result:
    code: int
    out: bytes
    err: str

    @property
    def text(self) -> str:
        return self.out.decode("utf-8", "replace").rstrip("\n")

    @property
    def names(self) -> list[str]:
        """The parts of an output that was asked with -z."""
        return [p.decode("utf-8", "surrogateescape") for p in self.out.split(b"\0") if p]


def secrets(env: Env) -> list[str]:
    return [s for key in env.keys for s in (key, basic(key))]


def basic(key: str) -> str:
    return base64.b64encode(f"x-access-token:{key}".encode()).decode()


def scrub(text: str, env: Env | None) -> str:
    """Takes every key out of a text, before anybody sees it."""
    for secret in secrets(env) if env else []:
        text = text.replace(secret, "[key]")
    return re.sub(r"://[^/@\s]+@", "://", text)


def holds_key(data: bytes, env: Env) -> bool:
    return any(key.encode() in data for key in env.keys) or KEY_LIKE.search(data) is not None


def real_program(name: str) -> str | None:
    """The complete path of a program, past our own programs in front."""
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        for end in (".exe", ".cmd") if WINDOWS else ("",):
            path = Path(folder or ".") / (name + end)
            if path.is_file() and os.access(path, os.X_OK) and not is_ours(path):
                return str(path.absolute())
    return None


def is_ours(path: Path) -> bool:
    try:
        with open(path, "rb") as file:
            return MARK.encode() in file.read(200)
    except OSError:
        return False


def find_git() -> str:
    """On Windows, the `git` in PATH only starts the real one behind it, and that costs more than the work itself."""
    found = real_program("git") or "git"
    behind = [folder / "mingw64" / "bin" / "git.exe" for folder in Path(found).parents[:2]] if WINDOWS else []
    return next((str(p) for p in behind if p.is_file()), found)


GIT = find_git()


def no_window() -> dict[str, Any]:
    if sys.platform == "win32":
        return {"creationflags": subprocess.CREATE_NO_WINDOW}
    return {"start_new_session": True}


def end_tree(process: subprocess.Popen[bytes]) -> None:
    """Ends a process with everything that it started."""
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True, **no_window())
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    if process.poll() is None:
        process.kill()


def git(args: Sequence[str], *, cwd: Path | None = None, env: Mapping[str, str] | None = None, data: bytes | None = None, timeout: float = 120, check: bool = True,
        net: Env | None = None) -> Result:
    """Runs Git. With `net`, it speaks with the remote of this Env, and a failure to reach it is Offline."""
    if net and net.local:  # A folder on this computer has no network that can hang. It is only slow when the computer is full.
        timeout *= 10
    config = [("core.longpaths", "true"), ("core.quotepath", "false"), ("gc.auto", "0"), ("maintenance.auto", "false"), ("credential.helper", "")]
    if net and net.token and not net.local:
        config.append((f"http.{net.repo}.extraHeader", f"Authorization: Basic {basic(net.token)}"))
    full = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    full |= {"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never", "GIT_ASKPASS": "", "SSH_ASKPASS": "", "GIT_OPTIONAL_LOCKS": "0", "LC_ALL": "C", "CROSSROADS_INSIDE": "1",
             "GIT_MERGE_AUTOEDIT": "no", "GIT_CONFIG_COUNT": str(len(config))}
    for i, (name, value) in enumerate(config):
        full |= {f"GIT_CONFIG_KEY_{i}": name, f"GIT_CONFIG_VALUE_{i}": value}
    full |= env or {}
    process = subprocess.Popen([GIT, *args], cwd=cwd, env=full, stdin=subprocess.DEVNULL if data is None else subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **no_window())
    try:
        out, err = process.communicate(data, timeout)
    except subprocess.TimeoutExpired:
        end_tree(process)
        process.communicate()
        if net:
            raise Offline("the remote did not answer in time") from None
        raise GitError(f"git {args[0]} took longer than {timeout:.0f} seconds") from None
    result = Result(process.returncode, out, scrub(err.decode("utf-8", "replace").strip(), net))
    if result.code and check:
        if net:
            raise Offline(result.err[-400:])
        raise GitError(f"git {args[0]}: {result.err[-400:] or result.code}")
    return result


def remove_tree(path: Path) -> None:
    """Takes a folder away. Git writes files that Windows does not delete without a change of their mode first."""
    def again(call: Any, name: str, _: object) -> None:
        try:
            os.chmod(name, 0o700)
            call(name)
        except OSError:
            pass
    shutil.rmtree(path, onerror=again)


def seat_author(seat: str) -> dict[str, str]:
    mail = f"{seat}@crossroads.invalid"
    return {"GIT_AUTHOR_NAME": seat, "GIT_AUTHOR_EMAIL": mail, "GIT_COMMITTER_NAME": seat, "GIT_COMMITTER_EMAIL": mail}


def make_bare(path: Path) -> None:
    """The bare repository for the record. In it, no file is ever changed on its way in or out: saves come back byte by byte."""
    if (path / "HEAD").is_file() and (path / "info" / "attributes").is_file():
        return
    path.mkdir(parents=True, exist_ok=True)
    git(["init", "-q", "--bare", "--template=", str(path)])
    with open(path / "config", "a", encoding="utf-8", newline="\n") as file:
        file.write(f"[uploadpack]\n\tallowAnySHA1InWant = true\n[core]\n\tautocrlf = false\n\tlogAllRefUpdates = false\n\tfileMode = {'false' if WINDOWS else 'true'}\n")
    (path / "info").mkdir(exist_ok=True)
    (path / "info" / "attributes").write_text("* -text -eol -ident -filter -working-tree-encoding\n", encoding="utf-8")


def import_commits(bare: Path, commits: Sequence[tuple[str, str | None, str, Mapping[str, bytes]]]) -> None:
    """Makes commits in one call: reference, parent, message, files. The reference moves."""
    parts: list[bytes] = []
    for ref, parent, message, files in commits:
        text = message.encode()
        parts.append(f"commit {ref}\ncommitter crossroads <crossroads@crossroads.invalid> now\ndata {len(text)}\n".encode() + text + b"\n")
        if parent:
            parts.append(f"from {parent}\n".encode())
        for name, content in files.items():
            parts.append(f"M 100644 inline {name}\ndata {len(content)}\n".encode() + content + b"\n")
    git(["fast-import", "--quiet", "--force", "--date-format=now"], cwd=bare, data=b"".join(parts) + b"done\n")


def push(env: Env, bare: Path, specs: Sequence[str], leases: Mapping[str, str] | None = None, *, atomic: bool = False, timeout: float = 12) -> dict[str, str]:
    """Pushes, and says for each reference on the remote "ok" or why not."""
    words = ["push", "--porcelain", "--no-verify", *(["--atomic"] if atomic else []), *(f"--force-with-lease={ref}:{old}" for ref, old in (leases or {}).items())]
    result = git([*words, env.repo, *specs], cwd=bare, timeout=timeout, check=False, net=env)
    found: dict[str, str] = {}
    for line in result.out.decode("utf-8", "replace").splitlines():
        part = line.split("\t")
        if len(part) == 3 and ":" in part[1]:
            found[part[1].rsplit(":", 1)[1]] = "ok" if part[0] != "!" else part[2]
    if not found:
        raise Offline(result.err[-400:] or "the remote gave no answer")
    return found


def parse(ref: str, where: Path) -> str | None:
    """The commit of a name, or None. In the bare repository, a reference is a small file, and no process is needed to read it."""
    if ref.startswith("refs/") and (where / "HEAD").is_file():
        if (where / ref).is_file():
            return (where / ref).read_text(encoding="ascii").strip()
        if not (where / "packed-refs").exists():
            return None
    return git(["rev-parse", "-q", "--verify", ref + "^{commit}"], cwd=where, check=False).text or None


def is_ancestor(old: str, new: str, where: Path) -> bool:
    return git(["merge-base", "--is-ancestor", old, new], cwd=where, check=False).code == 0
