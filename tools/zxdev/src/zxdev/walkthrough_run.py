"""Run, check, record and scaffold a game's walkthrough (projects/<game>/walkthrough.inputs).

    ./zx walkthrough <game>              play it, print captions and the checkpoint/expect results
    ./zx walkthrough <game> --check      play it twice, each in its own process, and compare (what the tests do)
    ./zx walkthrough <game> --record     play on fresh emulators: fill in the checkpoint hashes, write
                                         screenshots/wt_<checkpoint>.png and screenshots/wt_walkthrough.gif
    ./zx walkthrough <game> --scaffold   write WALKTHROUGH.md and an input-script skeleton from arcade.json

Each emulator run is its own process (ZEsarUX ports collide and a wedged run must not hide the next).
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from . import walkthrough as wt
from .emu import Emulator, repo_root

GIF_MAX = 1 << 20


def game_dir(game: str, root: Path | None = None) -> Path:
    d = Path(root or repo_root()) / "projects" / game
    if not d.is_dir():
        raise FileNotFoundError(f"no project {game!r}")
    return d


def _program(game: str) -> str:
    from .session import resolve_program
    return resolve_program(game)


def _machine(prog: str) -> str:
    return "next" if prog.lower().endswith((".nex", ".snx")) else "48k"


def play_once(game: str, events=None, root=None, on_caption=None) -> dict:
    """one fresh emulator: load the game, play the script; the result of walkthrough.play + log tail"""
    d = game_dir(game, root)
    events = events if events is not None else wt.load(d)
    prog = _program(game)
    with Emulator(machine=_machine(prog)) as emu:
        emu.load(prog)
        res = wt.play(emu, events, on_caption=on_caption)
        res["log_tail"] = emu.log_text()[-300:]
    return res


def check(game: str, root=None, runs: int = 2) -> dict:
    """play the script ``runs`` times, each in a subprocess; ok when all pass and all agree"""
    results = []
    for _ in range(runs):
        r = subprocess.run([sys.executable, "-m", "zxdev.walkthrough_run", "--once", game],
                           capture_output=True, text=True, cwd=root or repo_root())
        try:
            results.append(json.loads(r.stdout.strip().splitlines()[-1]))
        except (ValueError, IndexError):
            results.append({"ok": False, "error": (r.stdout + r.stderr)[-500:]})
    sig = [json.dumps([r.get("checkpoints"), r.get("expects")], sort_keys=True) for r in results]
    return {"ok": all(r.get("ok") for r in results) and len(set(sig)) == 1, "identical": len(set(sig)) == 1,
            "runs": results}


def record(game: str, root=None, gif_from: int | None = None, gif_frames: int = 150) -> dict:
    d = game_dir(game, root)
    events = wt.load(d, allow_unhashed=True)
    shots = d / "screenshots"
    prog = _program(game)
    with Emulator(machine=_machine(prog)) as emu:
        emu.load(prog)
        wt.record_pass(emu, events, shots)
    header = "walkthrough script: ./zx walkthrough %s --record fills the screen_hash of every checkpoint" % game
    (d / "walkthrough.inputs").write_text(wt.dump(events, header))
    start = gif_from if gif_from is not None else next((e.frame for e in events if e.action), 0)
    with Emulator(machine=_machine(prog)) as emu:
        emu.load(prog)
        gif = wt.record_gif(emu, events, shots / "wt_walkthrough.gif", start, gif_frames, 3)
    if gif["bytes"] > GIF_MAX:      # keep committed GIFs under 1 MiB: half size
        from PIL import Image
        p = shots / "wt_walkthrough.gif"
        im = Image.open(p)
        fr = []
        for i in range(im.n_frames):
            im.seek(i)
            fr.append(im.convert("RGB").resize((im.width // 2, im.height // 2), Image.NEAREST))
        fr[0].save(p, save_all=True, append_images=fr[1:], loop=0, duration=60, optimize=True)
        gif["bytes"] = p.stat().st_size
    return {"checkpoints": [e.checkpoint for e in events if e.checkpoint], "gif": gif}


def scaffold(game: str, root=None) -> list[str]:
    """WALKTHROUGH.md and a script skeleton from arcade.json (never overwrites)"""
    d = game_dir(game, root)
    meta = json.loads((d / "arcade.json").read_text()) if (d / "arcade.json").exists() else {}
    written = []
    ready = meta.get("ready", f"{game}: ready")
    md = d / "WALKTHROUGH.md"
    if not md.exists():
        md.write_text(f"""# {meta.get('title', game)} - walkthrough

{meta.get('description', '')}

## Controls

{meta.get('controls', '(see the game)')}

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough {game}`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough {game} --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/{game}/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.
""")
        written.append(str(md))
    inp = d / "walkthrough.inputs"
    if not inp.exists():
        inp.write_text(wt.dump([
            wt.Event(0, expect=None, caption="Boot the game"),
            wt.Event(600, expect=ready, caption="The title screen is up"),
            wt.Event(600, checkpoint="title"),
        ], f"edit me: add press/hold/type/joystick events with captions, then ./zx walkthrough {game} --record"))
        written.append(str(inp))
    t = d / "test_walkthrough.py"
    if not t.exists():
        t.write_text(f'''"""Replay test: ./zx walkthrough {game} --check (own process per emulator run)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _walkthrough_test  # noqa: E402

sys.exit(_walkthrough_test.main("{game}"))
''')
        written.append(str(t))
    return written


def arcade_games(root=None) -> list[str]:
    base = Path(root or repo_root()) / "projects"
    return sorted(d.name for d in base.iterdir() if (d / "arcade.json").exists())


def games_with_walkthrough(root=None) -> list[str]:
    """sorted names of projects that have a recorded walkthrough (a walkthrough.inputs file)"""
    base = Path(root or repo_root()) / "projects"
    return sorted(d.name for d in base.iterdir() if (d / "walkthrough.inputs").exists())


def run_all(mode: str, root=None) -> int:
    """scaffold / record every arcade game, check every game that has a walkthrough; one subprocess per game"""
    import subprocess
    rows = []
    for g in (games_with_walkthrough(root) if mode == "check" else arcade_games(root)):
        if mode == "scaffold":
            ok = True
            try:
                scaffold(g, root)
            except Exception as ex:     # noqa: BLE001 - reported in the table
                ok = False
                print(f"{g}: {ex}", file=sys.stderr)
        else:
            flag = "--record" if mode == "record" else "--check"
            ok = subprocess.run([sys.executable, "-m", "zxdev.cli", "walkthrough", g, flag]).returncode == 0
        rows.append((g, ok))
    for g, ok in rows:
        print(f"{'PASS' if ok else 'FAIL'}  {g}")
    return 0 if all(ok for _, ok in rows) else 1


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) == 2 and argv[0] == "--once":
        try:
            print(json.dumps(play_once(argv[1])))
        except Exception as ex:             # reported as a failed run, not a traceback the parent can't parse
            print(json.dumps({"ok": False, "error": f"{type(ex).__name__}: {ex}"}))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
