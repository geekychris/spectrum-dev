"""Disassembler sources for the DevBench page and API: a project's built image, a file (.sna .tap
.nex or a raw .bin with load=), or the live session memory. Annotations live in
projects/<project>/disasm.json (files elsewhere: <file>.disasm.json), keyed by the image file's sha1,
so labels survive rebuilds only when the bytes are the same (a new build starts clean, the old
annotations stay in the file)."""
from __future__ import annotations

import hashlib
from pathlib import Path

from . import annotations as ann_mod
from . import disasm
from .loaders import LoadError, load_file
from .symbols import Symbols

IMAGE_EXT = (".nex", ".tap", ".sna")


class SourceError(ValueError):
    pass


def check_project(project) -> str:
    """a project name is one path component under projects/ (no separators, no leading dot)"""
    if (not isinstance(project, str) or not project or "/" in project or "\\" in project
            or "\0" in project or project.startswith(".")):
        raise SourceError("bad project name")
    return project


def confine_build_path(root: Path, path) -> Path:
    """where an export may be written: a relative path that resolves inside <root>/build/ (symlinks followed);
    absolute paths and .. escapes are refused"""
    if not isinstance(path, str) or not path or "\0" in path or Path(path).is_absolute():
        raise SourceError("path must be relative to the repo's build/ directory")
    base = (Path(root) / "build").resolve()
    p = (base / path).resolve()
    if p == base or base not in p.parents:
        raise SourceError("path must stay inside the repo's build/ directory")
    return p


def project_image(root: Path, project: str) -> Path:
    check_project(project)
    d = Path(root) / "projects" / project / "build"
    c = [p for e in IMAGE_EXT for p in d.glob(f"*{e}")]
    if not c:
        raise SourceError(f"nothing built for project {project!r} (./zx build {project})")
    return max(c, key=lambda p: p.stat().st_mtime)


def safe_file(root: Path, file: str) -> Path:
    """a file inside the repo (build outputs, uploads), never outside it"""
    root = Path(root).resolve()
    p = (root / file).resolve()
    if root != p and root not in p.parents or not p.is_file():
        raise SourceError(f"no such file inside the repo: {file}")
    return p


def symbols_for(image: Path) -> dict[str, int]:
    out: dict[str, int] = {}
    for ext in (".map", ".sym"):
        s = Symbols.load(image.with_suffix(ext))
        out.update({n: a for n, a in s.addr.items() if a <= 0xFFFF and not n.startswith(("l_", "i_", "__"))})
    return out


def ann_path(root: Path, image: Path | None, project: str | None) -> Path | None:
    if project:
        check_project(project)
        base = (Path(root) / "projects").resolve()
        p = (base / project / "disasm.json").resolve()
        if base not in p.parents:
            raise SourceError("annotation path escapes projects/")
        return p
    if image is not None:
        return image.with_name(image.name + ".disasm.json")
    return None


def build(root, spec: dict, live=None) -> dict:
    """spec: project | file (+load) | live (live() -> dict from the session's memdump + trace); z80n override.
    Returns {listing, ann, sha, ann_path, meta}."""
    root = Path(root)
    z = spec.get("z80n")
    trace, edges, quality = (), (), None
    entries: list[int] = []
    if spec.get("live"):
        if live is None:
            raise SourceError("no live session")
        d = live()
        img = disasm.Image.flat(0, bytes.fromhex(d["hex"]))
        prog = Path(d["program"]) if d.get("program") else None
        project = check_project(spec["project"]) if spec.get("project") else _project_of(prog)
        sha = _file_sha(prog) or ann_mod.image_sha1(img.blob())
        syms = symbols_for(prog) if prog else {}
        entries = [d["pc"]]
        z = d["z80n"] if z is None else z
        trace, edges, quality = d.get("trace", ()), d.get("edges", ()), d.get("trace_quality")
        notes, name, ap = [], "live memory", ann_path(root, prog, project)
    else:
        if spec.get("project"):
            f = project_image(root, spec["project"])
            project = spec["project"]
        elif spec.get("file"):
            f = safe_file(root, spec["file"])
            project = _project_of(f)
        else:
            raise SourceError("give project=, file= or live=true")
        try:
            L = load_file(f, _num(spec.get("load")))
        except LoadError as ex:
            raise SourceError(str(ex)) from None
        img = L.image
        z = L.z80n if z is None else z
        entries = [L.entry] if L.entry is not None else []
        syms = {n: a for n, a in symbols_for(f).items() if img.present(a)}
        sha, notes, name, ap = _file_sha(f), L.notes, f.name, ann_path(root, f, project)
    an = ann_mod.load(ap, sha) if ap else ann_mod.Annotations()
    lst = disasm.analyze(img, entries=entries, ann=an, symbols=syms, z80n=bool(z), trace=trace, trace_edges=edges)
    return {"listing": lst, "ann": an, "sha": sha, "ann_path": ap,
            "meta": {"source": name, "z80n": bool(z), "entries": entries, "notes": notes,
                     "trace_quality": quality, "items": len(lst.items), "project": project,
                     "annotated": bool(an.labels or an.comments or an.regions)}}


def _num(v):
    if v in (None, ""):
        return None
    return int(str(v), 0) if not isinstance(v, int) else v


def _file_sha(p) -> str | None:
    return hashlib.sha1(Path(p).read_bytes()).hexdigest() if p and Path(p).is_file() else None


def _project_of(p) -> str | None:
    if p is None:
        return None
    for par in Path(p).resolve().parents:
        if par.parent.name == "projects":
            return par.name
    return None


def window(lst: disasm.Listing, offset: int = 0, count: int = 400, start: int | None = None) -> dict:
    items = lst.items
    if start is not None:
        offset = next((i for i, it in enumerate(items) if it.addr + len(it.data) > start), len(items))
    lines = lst.lines()[offset:offset + max(1, min(int(count), 2000))]
    return {"offset": offset, "total": len(items), "lines": lines}


def annotate(root, spec: dict, a: dict, live=None) -> dict:
    b = build(root, spec, live)
    if b["ann_path"] is None:
        raise SourceError("annotations need a project or a file")
    an = b["ann"]
    if a.get("addr") is not None:
        ad = _num(a["addr"])
        if "label" in a:
            an.set_label(ad, a["label"] or None)
        if "comment" in a:
            an.set_comment(ad, a["comment"] or None)
    if a.get("region") is not None:
        an.set_region(_num(a["start"]), _num(a["end"]), None if a["region"] == "clear" else a["region"])
    if a.get("entry") is not None:
        an.entries = sorted(set(an.entries) | {_num(a["entry"])})
    ann_mod.save(b["ann_path"], b["sha"], an)
    return an.to_json()
