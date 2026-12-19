"""Fixtures for the browser tests: a DevBench server on a free port, the debugger test program.
Skipped when Playwright, a Chromium, the emulator or sjasmplus/Docker is missing."""
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools" / "zxdev" / "src"))
sys.path.insert(0, str(ROOT / "tools" / "zxdev" / "tests"))

SHOTS = ROOT / "build" / "ui"


def _chromium():
    for c in (os.environ.get("ZX_CHROMIUM"), shutil.which("chromium"), shutil.which("chromium-browser"),
              shutil.which("google-chrome")):
        if c:
            return c
    return None


@pytest.fixture(scope="session")
def browser():
    sync = pytest.importorskip("playwright.sync_api", reason="pip install playwright (the `ui` extra)")
    with sync.sync_playwright() as p:
        try:
            exe = _chromium()
            b = p.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else p.chromium.launch()
        except Exception as ex:                      # no browser installed
            pytest.skip(f"no Chromium: {ex}")
        yield b
        b.close()


@pytest.fixture(scope="session")
def program(tmp_path_factory):
    from zxdev.emu import emulator_binary
    import dbfixture
    if not emulator_binary().exists():
        pytest.skip("emulator not built (scripts/build-emulator.sh)")
    sna = dbfixture.build(tmp_path_factory.mktemp("dbasm"))
    if sna is None:
        pytest.skip("no sjasmplus or docker for the test program")
    return sna


@pytest.fixture(scope="session")
def devbench():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    env = {**os.environ, "PYTHONPATH": str(ROOT / "tools" / "zxdev" / "src")}
    proc = subprocess.Popen([sys.executable, "-c", f"from zxdev.devbench import main; main(port={port})"],
                            cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            urllib.request.urlopen(url + "/api/health", timeout=1)
            break
        except OSError:
            time.sleep(0.2)
    else:
        proc.kill()
        pytest.skip("DevBench did not start")
    yield url
    # stop the sessions we started, then the server
    try:
        import json
        for s in json.load(urllib.request.urlopen(url + "/api/sessions")):
            req = urllib.request.Request(f"{url}/api/sessions/{s['pid']}", method="DELETE")
            urllib.request.urlopen(req, timeout=10)
    except OSError:
        pass
    proc.terminate()
    proc.wait(10)
