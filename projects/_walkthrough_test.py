"""Shared replay test for projects/<game>/test_walkthrough.py: the game's walkthrough.inputs is played on
a fresh emulator in its own process, twice. Passes when every `expect` log text appeared, every checkpoint
screen hash matched, and both runs were identical.

    python projects/<game>/test_walkthrough.py

ZX_REQUIRE_WALKTHROUGH_MATCH=1 (./zx selftest and scripts/ci-prcheck.sh set it) turns the skips (no emulator,
game not built) into failures: a selftest that replayed no walkthrough has not checked the build against its
recording (another toolchain, a stale build/).
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "zxdev" / "src"))


def _skip(why: str) -> int:
    if os.environ.get("ZX_REQUIRE_WALKTHROUGH_MATCH") == "1":
        print(f"FAIL: {why} and ZX_REQUIRE_WALKTHROUGH_MATCH=1")
        return 1
    print(f"SKIP: {why}")
    return 0


def main(game: str) -> int:
    from zxdev import walkthrough as wt, walkthrough_run as wr
    d = wr.game_dir(game, ROOT)
    from zxdev.emu import emulator_binary
    if not emulator_binary().exists():
        return _skip(f"{game} walkthrough (emulator not built: scripts/build-emulator.sh)")
    try:
        wr._program(game)
    except Exception as ex:     # noqa: BLE001 - any "not built" error is a skip with its message
        return _skip(f"{game} walkthrough (not built: {ex})")
    ev = wt.load(d)
    if not any(e.checkpoint for e in ev) or not any(e.expect for e in ev):
        print(f"FAIL: {game}: the script needs at least one `expect` and one checkpoint")
        return 1
    r = wr.check(game, ROOT)
    for i, run in enumerate(r["runs"], 1):
        bad = [c["name"] for c in run.get("checkpoints", []) if not c["ok"]] + \
              [x["text"] for x in run.get("expects", []) if not x["ok"]]
        why = f"  ({bad or run.get('error')})" if not run.get("ok") else ""
        print(f"  {'PASS' if run.get('ok') else 'FAIL'} run {i}{why}")
    print(f"  {'PASS' if r['identical'] else 'FAIL'} both runs identical")
    print(f"{'PASS' if r['ok'] else 'FAIL'}: {game} walkthrough")
    return 0 if r["ok"] else 1
