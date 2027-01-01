"""Bakes the wood, the paper, the cracks, the light, the clip and the logo of the sketch into pictures: page/art/. Needs Edge or Chrome. Run it again after a change of materials.js or art.html.

    python page/sketch/bake.py [wood paper small logo]
"""
import base64
import html
import json
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE, ART = Path(__file__).resolve().parent, Path(__file__).resolve().parents[1] / "art"
BROWSER = next((p for p in map(Path, (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Google\Chrome\Application\chrome.exe", "/usr/bin/chromium", "/usr/bin/google-chrome")) if p.exists()), None)


def bake(what: str) -> str:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as own:
        common = [str(BROWSER), "--headless=new", "--no-first-run", "--allow-file-access-from-files", f"--user-data-dir={own}", "--virtual-time-budget=20000"]
        address = (HERE / "art.html").as_uri() + f"?what={what}"
        if what == "logo":
            subprocess.run([*common, "--hide-scrollbars", "--default-background-color=00000000", "--force-device-scale-factor=3", "--window-size=420,116", f"--screenshot={ART / 'logo.png'}", address], capture_output=True, timeout=100)
            return "logo.png"
        page = subprocess.run([*common, "--dump-dom", address], capture_output=True, timeout=100).stdout.decode("utf-8", "replace")
    found = re.search(r'<pre id="out">(.*?)</pre>', page, re.S)
    if not found:
        return f"{what}: nothing came"
    made = json.loads(html.unescape(found[1]))
    for name, data in made.items():
        (ART / name).write_bytes(base64.b64decode(data.split(",", 1)[1]))
    return ", ".join(f"{n} {(ART / n).stat().st_size // 1024} KB" for n in made)


if __name__ == "__main__":
    ART.mkdir(exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        for line in pool.map(bake, sys.argv[1:] or ["wood", "paper", "small", "logo"]):
            print(line, flush=True)
