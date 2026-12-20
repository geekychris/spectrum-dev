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
    expect: str | None = None      # guest log text that must have appeared by this frame


def parse(text: str, allow_unhashed: bool = False) -> list[Event]:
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
                   d.get("checkpoint"), d.get("screen_hash"), d.get("expect"))
        if ev.action is not None:
            if ev.action not in ACTIONS:
                raise WalkthroughError(f"line {n}: unknown action {ev.action!r} (one of {', '.join(ACTIONS)})")
            if ev.action != "release" and not ev.keys:
                raise WalkthroughError(f"line {n}: action {ev.action!r} needs 'keys'")
        if ev.checkpoint is not None and not ev.screen_hash and not allow_unhashed:
            raise WalkthroughError(f"line {n}: checkpoint {ev.checkpoint!r} needs 'screen_hash'")
        if ev.action is None and ev.checkpoint is None and ev.caption is None and ev.expect is None:
            raise WalkthroughError(f"line {n}: nothing to do (no action, checkpoint, expect or caption)")
        out.append(ev)
    return out


def load(game_dir, allow_unhashed: bool = False) -> list[Event]:
    p = Path(game_dir) / "walkthrough.inputs"
    if not p.exists():
        raise FileNotFoundError(f"{p} not found")
    return parse(p.read_text(), allow_unhashed)


def dump(events: list[Event], header: str = "") -> str:
    """events -> the file text (JSON lines, keys in a fixed order, header lines as # comments)"""
    out = [f"# {ln}" if ln else "#" for ln in header.splitlines()]
    for e in events:
        d = {"frame": e.frame}
        for k in ("action", "keys", "caption", "checkpoint", "screen_hash", "expect"):
            v = getattr(e, k)
            if v is not None:
                d[k] = v
        out.append(json.dumps(d, ensure_ascii=False))
    return "\n".join(out) + "\n"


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


def play(emu, events: list[Event], on_caption=None, until_frame: int | None = None, on_checkpoint=None) -> dict:
    """Replay events; a mismatch of a checkpoint hash or a missing ``expect`` text is reported, not raised.
    Returns {"frames", "checkpoints": [{name, frame, ok, expected, got}], "expects": [{text, frame, ok}], "ok"}.
    on_checkpoint(event, got_hash) is called for every checkpoint (the recorder takes screenshots there)."""
    cps, exps = [], []
    for e in events:
        if until_frame is not None and e.frame > until_frame:
            break
        emu.run_to(e.frame)
        if e.caption and on_caption:
            on_caption(e.frame, e.caption)
        apply(emu, e)
        if e.expect is not None:
            exps.append({"text": e.expect, "frame": e.frame, "ok": e.expect in emu.log_text()})
        if e.checkpoint is not None:
            got = emu.screen_hash()
            cps.append({"name": e.checkpoint, "frame": e.frame, "ok": e.screen_hash in (None, "") or got == e.screen_hash,
                        "expected": e.screen_hash, "got": got})
            if on_checkpoint:
                on_checkpoint(e, got)
    return {"frames": events[-1].frame if events else 0, "checkpoints": cps, "expects": exps,
            "ok": all(c["ok"] for c in cps) and all(x["ok"] for x in exps)}


def record_gif(emu, events: list[Event], path, start: int, frames: int = 150, every: int = 3):
    """A GIF of the walkthrough from frame ``start`` for ``frames`` frames (a picture every ``every``),
    inputs applied on schedule, on a freshly loaded emulator."""
    shots, todo = [], list(events)
    for f in range(start, start + frames + 1, every):
        while todo and todo[0].frame <= f:
            e = todo.pop(0)
            emu.run_to(e.frame)
            apply(emu, e)
        emu.run_to(f)
        shots.append(emu.screenshot().convert("RGB"))
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    shots[0].save(p, save_all=True, append_images=shots[1:], loop=0, duration=int(1000 * every / 50), optimize=True)
    return {"path": str(p), "pictures": len(shots), "bytes": p.stat().st_size}


def record_pass(emu, events: list[Event], out_dir) -> list[Event]:
    """the hash/screenshot pass of record(): on a fresh load, play and note the hashes"""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    seen = {}

    def shot(e, got):
        seen[e.checkpoint] = got
        emu.screenshot(out / f"wt_{e.checkpoint}.png", border=True, scale=1)
    play(emu, events, on_checkpoint=shot)
    for e in events:
        if e.checkpoint is not None:
            e.screen_hash = seen[e.checkpoint]
    return events


class Player:
    """Incremental playback for the DevBench: advance(frames) runs the script a step at a time, so the
    session lock is free between steps and the page can fetch screenshots while it plays."""

    def __init__(self, emu, events: list[Event]):
        self.emu, self.events, self.idx, self.at = emu, events, 0, 0
        self.checkpoints: list[dict] = []
        self.expects: list[dict] = []

    def advance(self, frames: int = 25) -> dict:
        target = self.at + max(1, int(frames))
        while self.idx < len(self.events) and self.events[self.idx].frame <= target:
            e = self.events[self.idx]
            self.idx += 1
            self.emu.run_to(e.frame)
            apply(self.emu, e)
            if e.expect is not None:
                self.expects.append({"text": e.expect, "frame": e.frame, "ok": e.expect in self.emu.log_text()})
            if e.checkpoint is not None:
                got = self.emu.screen_hash()
                self.checkpoints.append({"name": e.checkpoint, "frame": e.frame, "got": got,
                                         "ok": e.screen_hash in (None, "") or got == e.screen_hash})
        self.emu.run_to(target)
        self.at = target
        done = self.idx >= len(self.events)
        return {"frame": target, "caption": caption_at(self.events, target), "done": done,
                "total": duration(self.events),
                "ok": all(c["ok"] for c in self.checkpoints) and all(x["ok"] for x in self.expects)}


def list_games(root) -> list[dict]:
    out = []
    for p in sorted(Path(root).glob("projects/*/walkthrough.inputs")):
        d = p.parent
        meta = {}
        if (d / "arcade.json").exists():
            try:
                meta = json.loads((d / "arcade.json").read_text())
            except ValueError:
                pass
        out.append({"game": d.name, "title": meta.get("title", d.name), "has_doc": (d / "WALKTHROUGH.md").exists(),
                    "has_gif": (d / "screenshots" / "wt_walkthrough.gif").exists(),
                    "frames": duration(parse(p.read_text()))})
    return out
