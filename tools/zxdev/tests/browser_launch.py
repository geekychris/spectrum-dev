"""Launch Chromium for the UI tests on CI agents (non-root, small /dev/shm, arm64).

Every attempt gets --no-sandbox --disable-dev-shm-usage --disable-gpu. Attempts, in order: a system chromium
(ZX_CHROMIUM or PATH), Playwright's headless shell (channel chromium-headless-shell), Playwright's default.
All failures are kept (full browser stderr) and written to build/ui/chromium-launch.log.
`python browser_launch.py` is a smoke test: exit 0 when a browser starts."""
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LOG = ROOT / "build" / "ui" / "chromium-launch.log"
CHROMIUM_ARGS = ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]


class LaunchError(RuntimeError):
    """No attempt started a browser; the message holds every attempt's error text."""


def system_chromium():
    for c in (os.environ.get("ZX_CHROMIUM"), shutil.which("chromium"), shutil.which("chromium-browser"),
              shutil.which("google-chrome")):
        if c:
            return c
    return None


def _attempts(p):
    exe = system_chromium()
    if exe:
        yield f"system {exe}", dict(executable_path=exe)
    yield "playwright chromium-headless-shell", dict(channel="chromium-headless-shell")
    yield "playwright default", {}


def launch(p, log=LOG):
    """Return a started browser from playwright instance `p`, or raise LaunchError."""
    errors = []
    for name, kw in _attempts(p):
        try:
            b = p.chromium.launch(args=list(CHROMIUM_ARGS), **kw)
            _write(log, f"launched via {name}\n" + "".join(f"\n--- failed: {n}\n{e}\n" for n, e in errors))
            return b
        except Exception as ex:
            errors.append((name, str(ex)))
    text = "".join(f"--- {n}\n{e}\n" for n, e in errors)
    _write(log, text)
    raise LaunchError(text)


def _write(log, text):
    try:
        Path(log).parent.mkdir(parents=True, exist_ok=True)
        Path(log).write_text(text)
    except OSError:
        pass


def main():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        try:
            b = launch(p)
        except LaunchError as ex:
            print(ex, file=sys.stderr)
            return 1
        b.close()
    print("chromium ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
