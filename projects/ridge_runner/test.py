"""Ridge Runner - plays the game through the harness (banked on the Next).

1. Recorded from reset: the title (the autopilot racing behind it), SPACE
   starts a race, B hands the bike to the autopilot, which takes gates and
   scores. The recording is replayed twice: every frame hash must match.
2. The same game on: the autopilot finishes in the first three and goes on
   to track 2. Left alone after that, the clock runs out (its last second is
   poked in, to save minutes): a life lost, the track again, and so to game
   over, the initials BOT, the high scores and the title.
The rules (rr_core.c) are in 16K bank 16, the view in bank 17, the front end
in bank 18 (Makefile BANKED, sdk/include/zxbank.h): checked in the map.
"""
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "zxdev" / "src"))

from zxdev.emu import Emulator  # noqa: E402

HERE = Path(__file__).resolve().parent
NEX = HERE / "build" / "ridge_runner.nex"
MAP = HERE / "build" / "ridge_runner.map"
SHOTS = HERE / "screenshots"
REC = HERE / "build" / "bot-game.json"
TIME_LEFT = 100                          # RRGame.time_left's offset (src/rr.h), in ticks
failures = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'} {name}{f'  ({detail})' if detail and not ok else ''}")
    if not ok:
        failures.append(name)


def probe(e):
    """rr_probe in main.c (shell.h)"""
    v = struct.unpack("<8Biii", e.read_mem("rr_probe", 20))
    keys = ("state", "lives", "track", "autopilot", "gate", "place", "won", "boosting", "score", "z", "ticks")
    return dict(zip(keys, v))


def shot(e, name):
    SHOTS.mkdir(exist_ok=True)
    e.screenshot(SHOTS / name)


mp = MAP.read_text() if MAP.exists() else ""
check("built", NEX.exists() and NEX.read_bytes()[:4] == b"Next" and bool(mp))
for sym, bank in (("_rr_tick", 16), ("_view_build", 17), ("_front_frame", 18)):
    m = re.search(rf"^{sym}\s+= \$([0-9A-F]+) ;.*BANK_{bank},", mp, re.M)
    check(f"{sym[1:]} is linked in bank {bank} at 0x0000-0x3FFF", m is not None and int(m.group(1), 16) & 0xFFFF < 0x4000)
m = re.search(r"^__BSS_END_tail\s+= \$([0-9A-F]+)", mp, re.M)
check("resident code and data end below 0xF000", m is not None and int(m.group(1), 16) < 0xF000, m and m.group(1))

# ------------------------------------------------------------ 1. the bot races (recorded), then the replays
with Emulator(machine="next") as e:
    e.load(NEX)
    check("boots to the title", e.run_until("rr: ready", 3000))
    e.record_input("start", from_reset=True)
    e.run(100)
    shot(e, "title.png")
    e.press("SPACE")
    check("SPACE starts a race with three lives", e.run_until("rr: start lives=3", 100))
    e.run(40)
    shot(e, "countdown.png")
    check("the countdown ends", e.run_until("rr: go", 300))
    e.press("B")
    check("B gives the bike to the autopilot", e.run_until("rr: autopilot=1", 50))
    check("the bot makes progress: its third gate", e.run_until("rr: gate n=3 ", 1200))
    e.run(20)                                # (the probe is filled once a game frame)
    p = probe(e)
    check("... and scores", p["score"] >= 300 and p["z"] >= 2400, str(p))
    shot(e, "race.png")
    rec = e.record_input("save", REC)
    print(f"  recorded {rec['frames']} frames, {rec['events']} input changes")

    # ---------------------------------------------------- 2. on: a finish, three lives lost, initials
    check("the bot finishes the race", e.run_until("rr: finish place=", 4000))
    e.run(20)                                # (the rest of the line)
    m = re.search(r"finish place=(\d+) score=(\d+)", e.log_text(0))
    check("... in the first three, with the finishing bonus",
          m is not None and int(m.group(1)) <= 3 and int(m.group(2)) >= 2000, m and m.group(0))
    check("... and goes on to track 2", e.run_until("rr: track=2", 600))
    e.run(40)
    shot(e, "track2.png")
    e.press("B")
    check("B takes the bike back", e.run_until("rr: autopilot=0", 50))

    score = probe(e)["score"]
    for left in (2, 1, 0):
        e.write_mem(e.addr("_g") + TIME_LEFT, struct.pack("<i", 25))     # a second on the clock
        check(f"the clock runs out: lives {left}", e.run_until(f"rr: life lost lives={left} why=timeout", 400))
        if left:
            e.run(20)
            if left == 2:
                shot(e, "lost.png")
            check("... and the track is raced again", e.run_until("rr: go", 500))
    check("no lives left: game over", e.run_until("rr: gameover", 50))
    e.run(20)
    p = probe(e)
    check("the score is kept from life to life", p["score"] >= score and p["lives"] == 0, str(p))
    e.run(20)
    shot(e, "gameover.png")
    check("a high score asks for initials", e.run_until("rr: hiscore rank=", 400))
    e.run(20)
    e.type("BOT", hold_frames=10, gap_frames=10)
    check("initials entered", e.run_until("rr: name=BOT", 200))
    e.run(30)
    shot(e, "initials.png")
    check("back to the title", e.run_until("rr: title", 600))

seqs = []
for i in range(2):
    with Emulator(machine="next") as e:
        r = e.replay(REC)
        seqs.append([h for _, h in r["hashes"]])
        check(f"replay {i + 1}: every frame hash matches the recorded race", r["ok"],
              f"{r.get('mismatches')} mismatches, first at {r.get('first_mismatch')}")
check("two replays give identical screens", seqs[0] == seqs[1] and len(seqs[0]) > 100)

print(f"{'FAIL' if failures else 'PASS'}: ridge_runner")
sys.exit(1 if failures else 0)
