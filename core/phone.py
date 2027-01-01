"""The page on a phone in the own network: off at the beginning, a code that works once, and a list of devices (P1, P8).

It is kept in `<home>/phones.json` and never in the record, because it belongs to this computer. The network itself is not encrypted.
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import secrets
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable

from .drops import write_whole
from .settings import WINDOWS, Refused, stamp

PORT, MINUTES, TRIES = 4319, 5, 5


def own_address() -> str:
    """The private address of this computer. Nothing is sent: the system only says which one it would take."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as line:
        try:
            line.connect(("10.255.255.255", 1))
            found = str(line.getsockname()[0])
        except OSError:
            found = ""
    if not found or not is_private(found) or found.startswith("127."):
        raise Refused("This computer has no address in an own network.", "connect it to your network, then switch it on again")
    return found


def is_private(address: str) -> bool:
    return ipaddress.ip_address(address).is_private


def digest(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


class Listener(ThreadingHTTPServer):
    """On Windows, "reuse" lets two programs listen on the same port, and nobody knows which one answers."""
    allow_reuse_address = not WINDOWS
    daemon_threads = True
    request_queue_size = 64  # A browser asks for many files at once. With the 5 of Python, Windows refuses some of them.


class Phones:
    def __init__(self, home: Path, changed: Callable[[], None]) -> None:
        self.path, self.changed, self.guard = home / "phones.json", changed, threading.RLock()
        self.server: Listener | None = None
        self.code, self.until, self.tries = "", 0.0, 0
        self.kept: dict[str, Any] = json.loads(self.path.read_text(encoding="utf-8")) if self.path.is_file() else {"on": False, "phones": []}

    def keep(self) -> None:
        write_whole(self.path, json.dumps(self.kept, ensure_ascii=False).encode())

    def switch(self, on: bool, door: type[BaseHTTPRequestHandler]) -> None:
        with self.guard:
            if on and not self.server:
                address = own_address()
                for port in range(PORT, PORT + 50):
                    try:
                        self.server = Listener((address, port), door)
                        break
                    except OSError:
                        continue
                if not self.server:
                    raise Refused("No port is free for the phone.", "try it again later")
                threading.Thread(target=self.server.serve_forever, daemon=True).start()
            elif not on and self.server:
                self.server.shutdown()
                self.server.server_close()
                self.server, self.code = None, ""
            self.kept["on"] = on
            self.keep()
        self.changed()

    @property
    def host(self) -> str:
        return f"{str(self.server.server_address[0])}:{self.server.server_port}" if self.server else ""

    def json(self) -> dict[str, Any]:
        return {"ok": True, "on": self.server is not None, "address": f"http://{self.host}/" if self.server else None, "phones": [{k: p[k] for k in ("id", "name", "since", "last")} for p in self.kept["phones"]]}

    def new_code(self) -> dict[str, Any]:
        if not self.server:
            raise Refused("The phone is switched off.", "switch it on first")
        with self.guard:
            self.code, self.until, self.tries = f"{secrets.randbelow(10**6):06}", time.time() + MINUTES * 60, 0
            return {"ok": True, "code": self.code, "until": stamp(self.until)}

    def pair(self, code: str, name: str) -> str | None:
        """Gives a key for the right code. The code is dead afterward, and also after five wrong ones."""
        with self.guard:
            if not self.code or time.time() > self.until:
                return None
            if not secrets.compare_digest(code.encode(), self.code.encode()):
                self.tries += 1
                self.code = "" if self.tries >= TRIES else self.code
                return None
            self.code, key = "", secrets.token_hex(16)
            self.kept["phones"].append({"id": secrets.token_hex(4), "name": name.strip()[:60] or "phone", "since": stamp(), "last": stamp(), "hash": digest(key)})
            self.keep()
            return key

    def knows(self, key: str) -> bool:
        """Is this the key of a device that is still on the list, while the switch is on?"""
        found = next((p for p in self.kept["phones"] if secrets.compare_digest(p["hash"], digest(key))), None) if self.server else None
        if found and found["last"][:16] != stamp()[:16]:
            with self.guard:
                found["last"] = stamp()
                self.keep()
        return found is not None

    def take_away(self, name: str) -> None:
        with self.guard:
            if name not in [p["id"] for p in self.kept["phones"]]:
                raise LookupError(name)
            self.kept["phones"] = [p for p in self.kept["phones"] if p["id"] != name]
            self.keep()
        self.changed()
