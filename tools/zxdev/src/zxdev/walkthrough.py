"""Game walkthroughs: a replayable, captioned input script per game.

``projects/<game>/walkthrough.inputs`` is JSON lines, frames counted since load:

    {"frame": 30,  "action": "press",   "keys": "ENTER", "caption": "Start the game"}
    {"frame": 90,  "action": "hold",    "keys": "RIGHT"}
    {"frame": 150, "action": "release", "keys": "RIGHT"}
    {"frame": 160, "action": "type",    "keys": "HELLO"}
    {"frame": 170, "action": "joystick","keys": "Kempston"}
    {"frame": 400, "checkpoint": "level1", "screen_hash": "<md5>"}
    {"frame": 400, "caption": "Level 1 done"}        (caption only)

Lines starting with ``#`` and blank lines are ignored. Events must be in
frame order. ``play`` drives an Emulator-like object (run_to, press, hold,
release, type, joystick, screen_hash) and returns the checkpoint results.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

ACTIONS = ("press", "hold", "release", "type", "joystick")


class WalkthroughError(ValueError):
    pass


@dataclass
class Event:
    frame: int
    action: str | None = None
    keys: str | None = None
    caption: str | None = None
    checkpoint: str | None = None
    screen_hash: str | None = None


def parse(text: str) -> list[Event]:
    out, last = [], 0
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        try:
            d = json.loads(line)
        except json.JSONDecodeError as ex:
            raise WalkthroughError(f"line {n}: bad JSON ({ex.msg})") from None
        if not isinstance(d, dict) or not isinstance(d.get("frame"), int) or d["frame"] < 0:
            raise WalkthroughError(f"line {n}: needs a non-negative integer 'frame'")
        if d["frame"] < last:
            raise WalkthroughError(f"line {n}: frame {d['frame']} is before frame {last}")
        last = d["frame"]
        ev = Event(d["frame"], d.get("action"), d.get("keys"), d.get("caption"),
                   d.get("checkpoint"), d.get("screen_hash"))
        if ev.action is not None:
            if ev.action not in ACTIONS:
                raise WalkthroughError(f"line {n}: unknown action {ev.action!r} (one of {', '.join(ACTIONS)})")
            if ev.action != "release" and not ev.keys:
                raise WalkthroughError(f"line {n}: action {ev.action!r} needs 'keys'")
        if ev.checkpoint is not None and not ev.screen_hash:
            raise WalkthroughError(f"line {n}: checkpoint {ev.checkpoint!r} needs 'screen_hash'")
        if ev.action is None and ev.checkpoint is None and ev.caption is None:
            raise WalkthroughError(f"line {n}: nothing to do (no action, checkpoint or caption)")
        out.append(ev)
    return out


def load(game_dir) -> list[Event]:
    p = Path(game_dir) / "walkthrough.inputs"
    if not p.exists():
        raise FileNotFoundError(f"{p} not found")
    return parse(p.read_text())


def captions(events: list[Event]) -> list[dict]:
    return [{"frame": e.frame, "text": e.caption} for e in events if e.caption]


def caption_at(events: list[Event], frame: int) -> str | None:
    """the caption in force at a frame (the latest one at or before it)"""
    cur = None
    for e in events:
        if e.frame > frame:
            break
        if e.caption:
            cur = e.caption
    return cur


def duration(events: list[Event]) -> int:
    return events[-1].frame if events else 0


def apply(emu, e: Event):
    if e.action == "press":
        emu.press(e.keys)
    elif e.action == "hold":
        emu.hold(e.keys)
    elif e.action == "release":
        emu.release(e.keys or None)
    elif e.action == "type":
        emu.type(e.keys)
    elif e.action == "joystick":
        emu.joystick(e.keys)


def play(emu, events: list[Event], on_caption=None, until_frame: int | None = None) -> dict:
    """Replay events; a mismatch of a checkpoint hash is reported, not raised.
    Returns {"frames", "checkpoints": [{name, frame, ok, expected, got}], "ok"}."""
    cps = []
    for e in events:
        if until_frame is not None and e.frame > until_frame:
            break
        emu.run_to(e.frame)
        if e.caption and on_caption:
            on_caption(e.frame, e.caption)
        apply(emu, e)
        if e.checkpoint is not None:
            got = emu.screen_hash()
            cps.append({"name": e.checkpoint, "frame": e.frame, "ok": got == e.screen_hash,
                        "expected": e.screen_hash, "got": got})
    return {"frames": events[-1].frame if events else 0, "checkpoints": cps,
            "ok": all(c["ok"] for c in cps)}


def list_games(root) -> list[dict]:
    out = []
    for p in sorted(Path(root).glob("projects/*/walkthrough.inputs")):
        d = p.parent
        out.append({"game": d.name, "has_doc": (d / "WALKTHROUGH.md").exists(),
                    "frames": duration(parse(p.read_text()))})
    return out
