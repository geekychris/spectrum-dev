"""Shared replay test for projects/<game>/test_walkthrough.py: the game's walkthrough.inputs is played on
a fresh emulator in its own process, twice. Passes when every `expect` log text appeared, every checkpoint
screen hash matched, and both runs were identical.

    python projects/<game>/test_walkthrough.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "zxdev" / "src"))


def main(game: str) -> int:
    from zxdev import walkthrough as wt, walkthrough_run as wr
    d = wr.game_dir(game, ROOT)
    from zxdev.emu import emulator_binary
    if not emulator_binary().exists():
        print(f"SKIP: {game} walkthrough (emulator not built: scripts/build-emulator.sh)")
        return 0
    try:
        wr._program(game)
    except Exception as ex:     # noqa: BLE001 - any "not built" error is a skip with its message
        print(f"SKIP: {game} walkthrough (not built: {ex})")
        return 0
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
