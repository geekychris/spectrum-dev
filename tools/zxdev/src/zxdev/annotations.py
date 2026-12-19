"""Saved disassembler annotations: ``projects/<p>/disasm.json`` (version 1).

    {"version": 1, "images": {"<sha1 of image>": {"labels": {"8000": "main"},
        "comments": {"8000": "entry"}, "regions": [{"start": 36864, "end": 36880, "type": "data"}],
        "entries": [32768]}}}

Annotations are keyed by the image's sha1, so a rebuilt program never picks up
stale labels; ``load`` for an unknown sha returns empty annotations.
Region types: code, data, text, word.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]*$")
RESERVED = set("a b c d e h l f i r af bc de hl sp ix iy ixh ixl iyh iyl nz z nc po pe p m "
               "ld add adc sub sbc and or xor cp inc dec jp jr call ret org equ db dw ds".split())
REGION_TYPES = ("code", "data", "text", "word")


def image_sha1(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()


def valid_name(name: str) -> bool:
    return bool(NAME_RE.match(name)) and name.lower() not in RESERVED


class Annotations:
    def __init__(self, labels=None, comments=None, regions=None, entries=None):
        self.labels: dict[int, str] = labels or {}
        self.comments: dict[int, str] = comments or {}
        self.regions: list[dict] = regions or []
        self.entries: list[int] = entries or []

    def set_label(self, addr: int, name: str | None):
        if name is None or name == "":
            self.labels.pop(addr, None)
            return
        if not valid_name(name):
            raise ValueError(f"invalid label name {name!r}")
        if name in self.labels.values() and self.labels.get(addr) != name:
            raise ValueError(f"label {name!r} is already used")
        self.labels[addr] = name

    def set_comment(self, addr: int, text: str | None):
        if text:
            self.comments[addr] = " ".join(text.split())
        else:
            self.comments.pop(addr, None)

    def set_region(self, start: int, end: int, typ: str | None):
        if typ is not None and typ not in REGION_TYPES:
            raise ValueError(f"region type must be one of {REGION_TYPES}")
        if end <= start:
            raise ValueError("region end must be after start")
        out = []
        for r in self.regions:           # carve the new range out of existing ones
            if r["end"] <= start or r["start"] >= end:
                out.append(r)
                continue
            if r["start"] < start:
                out.append({**r, "end": start})
            if r["end"] > end:
                out.append({**r, "start": end})
        if typ:
            out.append({"start": start, "end": end, "type": typ})
        self.regions = sorted(out, key=lambda r: r["start"])

    def to_json(self) -> dict:
        return {"labels": {f"{a:04X}": n for a, n in sorted(self.labels.items())},
                "comments": {f"{a:04X}": t for a, t in sorted(self.comments.items())},
                "regions": self.regions, "entries": sorted(set(self.entries))}

    @classmethod
    def from_json(cls, d: dict) -> "Annotations":
        return cls({int(a, 16): n for a, n in d.get("labels", {}).items()},
                   {int(a, 16): t for a, t in d.get("comments", {}).items()},
                   list(d.get("regions", [])), [int(e) for e in d.get("entries", [])])


def load(path, sha1: str) -> Annotations:
    p = Path(path)
    if not p.exists():
        return Annotations()
    doc = json.loads(p.read_text())
    return Annotations.from_json(doc.get("images", {}).get(sha1, {}))


def save(path, sha1: str, ann: Annotations):
    p = Path(path)
    doc = json.loads(p.read_text()) if p.exists() else {"version": 1, "images": {}}
    doc["images"][sha1] = ann.to_json()
    p.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
