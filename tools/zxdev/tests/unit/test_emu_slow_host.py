"""Running to a frame on a slow or busy host (pr-check builds and replays four games at once).

No emulator: ZRCP is faked, and a reply that would take longer than the timeout the caller allows
raises ZrcpError, as zrcp.Zrcp does. No real time passes.
"""
from types import SimpleNamespace

import pytest

from zxdev.emu import Emulator
from zxdev.zrcp import ZrcpError, kv

HOST_FPS = 5        # guest frames a second: a heavy Next game on a contended CI agent


class SlowHostEmulator(Emulator):
    """An Emulator held in cpu-step mode whose zxh-run takes frames / HOST_FPS seconds."""

    def __init__(self):     # no ZEsarUX process
        self.z = SimpleNamespace(step_mode=True)
        self.paused, self.load_frame, self.mark = True, 0, 0
        self.last_stop, self.now = None, 0

    def _cmd(self, line, timeout=30.0):
        if line == "zxh-status":
            return f"frames={self.now} tstates=0"
        assert line.startswith("zxh-run "), line
        args = kv(line)
        frames, reason = int(args["frames"]), "frames"
        if "at" in args and int(args["at"].split(":")[0]) - self.now <= frames:
            frames, reason = int(args["at"].split(":")[0]) - self.now, "at"
        if frames / HOST_FPS > timeout:
            raise ZrcpError(f"ZRCP timeout after {timeout:.2f}s (partial: b'')")
        self.now += frames
        return f"frames={frames} total={self.now} tstates=0 reason={reason} pc=8000"


def test_run_to_completes_on_a_slow_host():
    emu = SlowHostEmulator()
    # the first step of projects/scairy_fun/walkthrough.inputs
    assert emu.run_to(220)["since_load"] == 220


def test_long_run_is_complete_on_a_slow_host():
    emu = SlowHostEmulator()
    res = emu.run(3000)
    assert (res["frames"], res["frame"], res["reason"]) == (3000, 3000, "frames")


def test_hung_emulator_still_times_out_however_long_the_run():
    emu = SlowHostEmulator()
    allowed = []

    def hung(line, timeout=30.0):
        allowed.append(timeout)
        raise ZrcpError(f"ZRCP timeout after {timeout:.2f}s (partial: b'')")

    emu._cmd = hung
    with pytest.raises(ZrcpError):
        emu.run(100_000)
    assert len(allowed) == 1 and allowed[0] <= 120
