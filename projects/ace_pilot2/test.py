"""Ace Pilot 2 - plays the game through the harness (the original's rules, banked on the Next).

1. Boots to the title, the autopilot flying behind it. Its state hash must be the host's (tools/trace.c,
   built here with cc: the original's rules with a 32-bit int): mission 1 at ticks 300 and 600, then
   missions 2-8 at tick 300.
2. Recorded from reset: SPACE, the briefing, B gives the Swallow to the autopilot, which takes off and
   flies the patrol line to its first marker (100 points). The recording is replayed twice: every frame
   hash must match.
3. The same game on until it has 300 points; then B off and Q held: into the ground, three times. A life
   lost each time, game over, the initials BOT, the high scores and the title.
The rules are in 16K banks 16-19, 21 and 23, the view in bank 20, the front end in bank 22 (Makefile
BANKED, sdk/include/zxbank.h): checked in the map.
"""
import re
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "zxdev" / "src"))

from zxdev.emu import Emulator  # noqa: E402

HERE = Path(__file__).resolve().parent
NEX = HERE / "build" / "ace_pilot2.nex"
MAP = HERE / "build" / "ace_pilot2.map"
SHOTS = HERE / "screenshots"
REC = HERE / "build" / "bot-game.json"
TRACE = HERE / "build" / "trace"
failures = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'} {name}{f'  ({detail})' if detail and not ok else ''}")
    if not ok:
        failures.append(name)


def probe(e):
    """ap_probe in main.c (shell.h)"""
    v = struct.unpack("<8Biii", e.read_mem("ap_probe", 20))
    keys = ("state", "lives", "mission", "autopilot", "phase", "hp", "won", "over", "score", "tick", "alt")
    return dict(zip(keys, v))


def build_trace():
    """tools/trace.c with the rules, for the host (the command in tools/host_check.c)."""
    sdk = ROOT / "sdk"
    TRACE.parent.mkdir(exist_ok=True)
    subprocess.run(["cc", "-O2", f"-I{sdk / 'include'}", f"-I{sdk / 'vendor/retro-cores/z80/include'}",
                    f"-I{HERE / 'src'}", "-o", str(TRACE), str(HERE / "tools" / "trace.c"),
                    *map(str, sorted((HERE / "src").glob("ap_*.c"))),
                    *(str(sdk / "src" / f"fix16{s}.c") for s in ("", "_tab", "_atan", "_exp"))], check=True)


def host_hash(mission, tick):
    out = subprocess.run([str(TRACE), str(tick), str(mission)], check=True, capture_output=True, text=True).stdout
    m = re.search(rf"^tick={tick} hash=(\w{{8}})", out, re.M)
    return m and m.group(1)


def same_as_host(e, mission, tick, since=None):
    want = host_hash(mission, tick)
    e.run_until(f"trace tick={tick} hash=", 3000, since=since)
    e.run(5)
    m = re.search(rf"trace tick={tick} hash=(\w{{8}})", e.log_text(0 if since is None else since))
    check(f"mission {mission}, tick {tick}: the state hash is the host's", m is not None and m.group(1) == want,
          f"{m and m.group(1)} != {want}")


def shot(e, name):
    SHOTS.mkdir(exist_ok=True)
    e.screenshot(SHOTS / name)


mp = MAP.read_text() if MAP.exists() else ""
check("built", NEX.exists() and NEX.read_bytes()[:4] == b"Next" and bool(mp))
for sym, bank in (("_ap_fly_b", 16), ("_fighter_b", 17), ("_ap_bot_b", 18), ("_ap_load_mission_b", 19),
                  ("_render_view", 20), ("_guns_b", 21), ("_front_frame", 22), ("_ap_tick_b", 23)):
    m = re.search(rf"^{sym}\s+= \$([0-9A-F]+) ;.*BANK_{bank},", mp, re.M)
    check(f"{sym[1:]} is linked in bank {bank} at 0x0000-0x3FFF", m is not None and int(m.group(1), 16) & 0xFFFF < 0x4000)
m = re.search(r"^__BSS_END_tail\s+= \$([0-9A-F]+)", mp, re.M)
check("resident code and data end below 0xF000", m is not None and int(m.group(1), 16) < 0xF000, m and m.group(1))

# ------------------------------------------------------------ 1. the title's flight, against the host
build_trace()
with Emulator(machine="next") as e:
    e.load(NEX)
    check("boots to the title", e.run_until("ap: ready", 3000))
    e.run(100)
    shot(e, "title.png")
    for tick in (300, 600):
        same_as_host(e, 1, tick)
    for mission in range(2, 9):
        e.poke("title_mission", mission)
        e.run(10)                            # (the title starts that mission on its next tick)
        same_as_host(e, mission, 300, since=e.log_cursor())

# ------------------------------------------------------------ 2. the bot takes off (recorded), then the replays
with Emulator(machine="next") as e:
    e.load(NEX)
    e.run_until("ap: ready", 3000)
    e.record_input("start", from_reset=True)
    e.run(60)
    e.press("SPACE")
    check("SPACE starts the campaign with three lives", e.run_until("ap: brief mission=1 lives=3", 100))
    e.run(40)
    shot(e, "briefing.png")
    e.press("B")
    check("B gives the Swallow to the autopilot", e.run_until("ap: autopilot=1", 50))
    check("it takes off", e.run_until("ap: take off mission=1", 300))
    check("the bot makes progress: the first patrol marker", e.run_until("ap: marker n=1 score=100\n", 2500))
    e.run(20)                                # (the rest of the line; the probe is filled once a game frame)
    p = probe(e)
    check("... and scores", p["score"] >= 100, str(p))
    shot(e, "patrol.png")
    rec = e.record_input("save", REC)
    print(f"  recorded {rec['frames']} frames, {rec['events']} input changes")

    # ---------------------------------------------------- 3. on: more points, three lives lost, initials
    for _ in range(40):
        e.run(100)
        if probe(e)["score"] >= 300:
            break
    p = probe(e)
    check("the bot reaches 300 points", p["score"] >= 300, str(p))
    shot(e, "fight.png")
    e.press("B")
    check("B takes it back", e.run_until("ap: autopilot=0", 50))
    score = probe(e)["score"]
    for left in (2, 1, 0):
        e.hold("Q")                          # stick forward: into the ground
        check(f"dives into the ground: lives {left}", e.run_until(f"ap: life lost lives={left} ", 2500))
        e.release()
        if left:
            check("... and the mission is briefed again",
                  e.run_until(f"ap: brief mission=1 lives={left}", 100))
            e.run(40)
            if left == 2:
                shot(e, "again.png")
            e.press("SPACE")
            check("... SPACE takes off", e.run_until("ap: take off", 200))
    check("no lives left: game over", e.run_until("ap: gameover", 100))
    why = re.findall(r"ap: failed why=(\S+)", e.log_text(0))
    check("each crash is logged as why=0", why == ["0"] * 3, str(why))
    e.run(20)
    p = probe(e)
    check("the score is kept from life to life", p["score"] >= score and p["lives"] == 0, str(p))
    shot(e, "gameover.png")
    check("a high score asks for initials", e.run_until("ap: hiscore rank=", 500))
    e.run(20)
    e.type("BOT", hold_frames=10, gap_frames=10)
    check("initials entered", e.run_until("ap: name=BOT", 200))
    e.run(30)
    shot(e, "initials.png")
    check("back to the title", e.run_until("ap: title", 900))

seqs = []
for i in range(2):
    with Emulator(machine="next") as e:
        r = e.replay(REC)
        seqs.append([h for _, h in r["hashes"]])
        check(f"replay {i + 1}: every frame hash matches the recorded flight", r["ok"],
              f"{r.get('mismatches')} mismatches, first at {r.get('first_mismatch')}")
check("two replays give identical screens", seqs[0] == seqs[1] and len(seqs[0]) > 100)

print(f"{'FAIL' if failures else 'PASS'}: ace_pilot2")
sys.exit(1 if failures else 0)
