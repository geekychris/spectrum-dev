"""The arcade: every game with a projects/<p>/arcade.json, on an SD card for the Next.

    ./zx arcade [--no-build] [--headless]    build the games + menu, make build/arcade/arcade.mmc, open it
    ./zx arcade --update-docs                rewrite the committed docs/arcade.md + pictures, nothing else

The SD image holds NextZXOS (from ZEsarUX's tbblue.mmc, trimmed) and /arcade/:
the menu (projects/arcade, machine code), games.dat (the list), pictures,
stats.dat (plays, sort order) and the games: .nex files as they are, 48K
.taps as .sna snapshots taken at their entry point. nextzxos/autoexec.bas
loads the menu, runs it with USR and starts the game it returns the way
NextZXOS's own browser does (.nexload, or SPECTRUM for a snapshot). Reset
brings the menu back.

A game's arcade.json (machine and file come from its Makefile):

    {"title": "Nova Defense",               # max 20 characters
     "description": "One or two sentences.",  # max ~160, wrapped to the menu
     "controls": "O/P move, SPACE fire",      # one line, max 40
     "picture": "screenshots/play.png",       # a ./zx shot (352x304 or 704x608 with border)
     "ready": "nova: ready"}                  # log line at the title (tests wait for it)
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image

from .emu import Emulator, repo_root

ROOT = repo_root()
sys.path.insert(0, str(ROOT / "sdk" / "tools"))
import fatimg  # noqa: E402
import nextbasic  # noqa: E402
sys.path.insert(0, str(ROOT / "scripts"))
import buildcache  # noqa: E402

OUT = ROOT / "build" / "arcade"
MAX_GAMES = 64                           # the menu's MAX_GAMES (projects/arcade/src/main.c)
OLD_GAMES = 32                           # stats.dat before 64 games: 32 counters + sort + last
REC = 256
PIC_W, PIC_H = 160, 120
CHOICE_ADDR = 32767                      # where the menu leaves the chosen game
TRIM = ["games", "demos", "docs", "src", "rpi", "tools", "nextzxos/cpmbase.p3d"]


class ArcadeError(RuntimeError):
    pass


def base_image() -> Path:
    return ROOT / "third_party" / "zesarux" / "src" / "tbblue.mmc"


def _make_var(makefile: Path, var: str) -> str | None:
    m = re.search(rf"^{var}\s*:?=\s*(\S+)", makefile.read_text(), re.M)
    return m.group(1) if m else None


def games(root: Path | None = None) -> list[dict]:
    """The registered games, by title, each with its project, machine, program path and fields."""
    root = root or ROOT
    out, shorts = [], set()
    for meta in sorted((root / "projects").glob("*/arcade.json")):
        proj = meta.parent
        try:
            g = json.loads(meta.read_text())
        except json.JSONDecodeError as ex:
            raise ArcadeError(f"{meta}: {ex}") from None
        missing = [k for k in ("title", "description", "controls", "picture", "ready") if not g.get(k)]
        if missing:
            raise ArcadeError(f"{meta}: missing {', '.join(missing)}")
        name = _make_var(proj / "Makefile", "NAME") or proj.name
        target = _make_var(proj / "Makefile", "TARGET") or "zx"
        short = re.sub(r"[^a-z0-9]", "", proj.name.lower())[:8] or "game"
        while short in shorts:
            short = short[:7] + str(len(shorts) % 10)
        shorts.add(short)
        out.append({
            "project": proj.name, "title": g["title"][:20], "description": g["description"],
            "controls": g["controls"][:40], "ready": g["ready"],
            "machine": "next" if target == "zxn" else "48k",
            "program": str(proj / "build" / f"{name}.{'nex' if target == 'zxn' else 'tap'}"),
            "picture": str(proj / g["picture"]), "short": short,
        })
    out.sort(key=lambda g: g["title"].lower())
    if len(out) > MAX_GAMES:
        raise ArcadeError(f"{len(out)} games; the menu holds {MAX_GAMES}")
    return out


def _readme_blurb(proj: Path) -> tuple[str | None, str]:
    """A project's README: its first heading and first paragraph (or None, "")."""
    f = proj / "README.md"
    if not f.exists():
        return None, ""
    title, para = None, []
    for line in f.read_text(errors="replace").splitlines():
        s = line.strip()
        if title is None and s.startswith("#"):
            title = s.lstrip("#").strip()
            continue
        if s.startswith(("!", "|", "```", "#", "<")):
            if para:
                break
            continue
        if not s:
            if para:
                break
            continue
        para.append(s)
    return title, " ".join(para)[:300]


def _other_kind(name: str) -> str:
    if name == "arcade":
        return "the arcade's own menu program"
    if "test" in name:
        return "an SDK / emulator test"
    return "a demo or SDK example"


def catalog(root: Path | None = None) -> dict:
    """Every project, for the DevBench's arcade page: the games (projects with an
    arcade.json), each saying whether it is on the built SD image (playable from
    the menu) or only playable on its own, and the other projects (tests, demos,
    the menu) with why they aren't in the arcade. Never raises for one bad
    project: its "problem" says what is wrong."""
    root = root or ROOT
    out_dir = root / "build" / "arcade"
    image = out_dir / "arcade.mmc"
    built_games = {}
    if (out_dir / "games.json").exists():
        try:
            built_games = {g["project"]: g for g in json.loads((out_dir / "games.json").read_text())["games"]}
        except (json.JSONDecodeError, KeyError, TypeError):
            built_games = {}
    image_time = image.stat().st_mtime if image.exists() else None
    gs, others = [], []
    for proj in sorted(p for p in (root / "projects").iterdir() if (p / "Makefile").exists()):
        target = _make_var(proj / "Makefile", "TARGET") or "zx"
        name = _make_var(proj / "Makefile", "NAME") or proj.name
        program = proj / "build" / f"{name}.{'nex' if target == 'zxn' else 'tap'}"
        machine = "next" if target == "zxn" else "48k"
        meta = proj / "arcade.json"
        if not meta.exists():
            title, blurb = _readme_blurb(proj)
            shots = sorted((proj / "screenshots").glob("*.png")) if (proj / "screenshots").is_dir() else []
            others.append({"project": proj.name, "title": title or proj.name, "description": blurb,
                           "machine": machine, "built": program.exists(), "kind": _other_kind(proj.name),
                           "reason": f"no arcade.json: {_other_kind(proj.name)}",
                           "picture": str(shots[0]) if shots else None})
            continue
        g = {"project": proj.name, "title": proj.name, "description": "", "controls": "",
             "machine": machine, "built": program.exists(), "picture": None, "problem": None}
        try:
            j = json.loads(meta.read_text())
            missing = [k for k in ("title", "description", "controls", "picture", "ready") if not j.get(k)]
            g.update(title=(j.get("title") or proj.name)[:20], description=j.get("description", ""),
                     controls=(j.get("controls") or "")[:40], ready=j.get("ready"))
            if j.get("picture"):
                pic = proj / j["picture"]
                if pic.exists():
                    g["picture"] = str(pic)
                else:
                    missing.append(f"picture file {j['picture']}")
            if missing:
                g["problem"] = "arcade.json is missing " + ", ".join(missing)
        except json.JSONDecodeError as ex:
            g["problem"] = f"arcade.json: {ex}"
        b = built_games.get(proj.name)
        on_image = bool(b) and image.exists()
        g["on_image"] = on_image
        g["index"] = b.get("index") if on_image else None
        if on_image and b.get("image_picture") and Path(b["image_picture"]).exists():
            g["image_picture"] = b["image_picture"]
        g["stale"] = bool(on_image and image_time and program.exists()
                          and program.stat().st_mtime > image_time)
        if not on_image:
            g["note"] = ("not on the SD image yet: it plays on its own; Rebuild adds it to the menu"
                         if image.exists() else "the SD image isn't built: it plays on its own")
        elif g["stale"]:
            g["note"] = "built since the SD image: the menu has the older build until Rebuild"
        gs.append(g)
    gs.sort(key=lambda g: g["title"].lower())
    return {"image": str(image) if image.exists() else None, "built": image.exists(),
            "games": gs, "others": others,
            "missing_from_image": [g["project"] for g in gs if not g["on_image"]]}


def build_projects(names, log=print, jobs: int = 4):
    """zx-make each project, `jobs` at a time (a cache hit takes ~0.1 s; misses build in parallel)"""
    from concurrent.futures import ThreadPoolExecutor

    def one(n):
        return n, subprocess.run([str(ROOT / "bin" / "zx-make"), "-C", str(ROOT / "projects" / n)],
                                 capture_output=True, text=True)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for n, r in pool.map(one, names):
            log(f"  build {n}: {r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ''}")
            if r.returncode:
                raise ArcadeError(f"build of {n} failed:\n{r.stdout[-2000:]}{r.stderr[-2000:]}")


def snapshot_48k(tap: Path, out: Path):
    """A .sna of a 48K tape at the moment its code starts: the first instruction
    the CPU runs in RAM (the BASIC loader's USR), before any of it has run."""
    with Emulator(machine="48k") as e:
        e.load(tap)
        e.break_if("PC>23295")
        r = e.continue_(3000)
        if (r or {}).get("why") != "breakpoint":
            raise ArcadeError(f"{tap.name}: its code never started ({r})")
        e.delete()
        e.save_state(out)
    Path(str(out) + ".beam").unlink(missing_ok=True)


def cached_snapshot(tap: Path, out: Path, log=print):
    """snapshot_48k, through the shared build cache (keyed by the tape's bytes)"""
    c = buildcache.cache_dir()
    entry = c / "_snapshots" / f"{buildcache.hash_file(tap)}.sna" if c else None
    if entry and entry.exists():
        shutil.copyfile(entry, out)
        return
    log(f"  snapshot {tap.name} -> {out.name}")
    snapshot_48k(tap, out)
    if entry:
        entry.parent.mkdir(parents=True, exist_ok=True)
        tmp = entry.with_name(f".{entry.name}.{os.getpid()}")
        shutil.copyfile(out, tmp)
        tmp.replace(entry)                      # atomic


_common_key: dict = {}


def _launch_common(menu_bin: Path) -> str:
    """the part of the launch key every game shares: the menu, NextZXOS's card,
    this file (the launch line's form), the emulator binary, and the SDK's
    sources (sdk/src, sdk/include, the vendored core: input, file, Layer 2 code the menu and
    the games use), once per run"""
    import hashlib
    k = str(menu_bin)
    if k not in _common_key:
        h = hashlib.sha256(b"arcade-launch 2\0")
        emu = ROOT / "third_party" / "zesarux" / "src" / "zesarux"
        for p in (menu_bin, base_image(), Path(__file__), emu):
            h.update(buildcache.hash_file(p).encode())
        for top in (ROOT / "sdk" / "src", ROOT / "sdk" / "include", ROOT / "sdk" / "vendor"):
            for f in sorted(top.rglob("*")):
                if f.is_file():
                    h.update(str(f.relative_to(ROOT)).encode() + buildcache.hash_file(f).encode())
        _common_key[k] = h.hexdigest()
    return _common_key[k]


def launch_key(g: dict, menu_bin: Path) -> str:
    """What decides whether a game starts from the menu: the menu, the card,
    the launch line's form, the emulator, the SDK, the game's machine and its
    program's bytes (not its place in the list). Same key: the same result
    (the emulator is deterministic), so a launch that worked needn't be
    repeated; any change to those starts the game again."""
    import hashlib
    h = hashlib.sha256(_launch_common(menu_bin).encode())
    h.update(g["machine"].encode())
    h.update(buildcache.hash_file(Path(g["program"])).encode())
    return h.hexdigest()[:32]


def launch_verified(key: str) -> bool:
    c = buildcache.cache_dir()
    return bool(c) and (c / "_arcade_launch" / key).exists()


def mark_launch_verified(key: str, title: str):
    c = buildcache.cache_dir()
    if not c:
        return
    d = c / "_arcade_launch"
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / f".{key}.{os.getpid()}"
    tmp.write_text(title)
    tmp.replace(d / key)


def picture(src: Path) -> tuple[bytes, Image.Image]:
    """A screenshot -> 160 x 120 Layer 2 bytes (RRRGGGBB, column-major) + the
    picture as it will look. The 320 x 240 middle of the 352 x 304 frame
    (all of a 320 x 256 Layer 2 game, a 48K screen with some border), halved."""
    img = Image.open(src).convert("RGB")
    if img.size != (352, 304):
        img = img.resize((352, 304), Image.NEAREST if img.size == (704, 608) else Image.BILINEAR)
    img = img.crop((16, 32, 336, 272)).resize((PIC_W, PIC_H), Image.BOX)
    px = img.load()
    data = bytearray(PIC_W * PIC_H)
    shown = Image.new("RGB", (PIC_W, PIC_H))
    for x in range(PIC_W):
        for y in range(PIC_H):
            r, g, b = px[x, y]
            r3, g3, b2 = (r * 7 + 127) // 255, (g * 7 + 127) // 255, (b * 3 + 127) // 255
            v = r3 << 5 | g3 << 2 | b2
            if v == 0xE3:                     # the global transparent colour
                v = 0xE2
            data[x * PIC_H + y] = v
            shown.putpixel((x, y), ((v >> 5) * 255 // 7, (v >> 2 & 7) * 255 // 7, (v & 3) * 255 // 3))
    return bytes(data), shown


def wrap(text: str, width: int = 26, lines: int = 4) -> list[str]:
    out, cur = [], ""
    for word in text.split():
        if cur and len(cur) + 1 + len(word) > width:
            out.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}" if cur else word
    if cur:
        out.append(cur)
    if len(out) > lines:
        out = out[:lines]
        out[-1] = out[-1][:width - 3].rstrip() + "..."
    return [line[:width] for line in out]


def games_dat(gs: list[dict]) -> bytes:
    out = bytearray(b"ZXARC1" + bytes([len(gs), 0]))
    for g in gs:
        rec = bytearray(REC)
        rec[0:24] = g["title"].encode("latin-1", "replace")[:23].ljust(24, b"\0")
        rec[24] = 1 if g["machine"] == "next" else 0
        rec[32:80] = g["controls"].encode("latin-1", "replace")[:47].ljust(48, b"\0")
        desc = "\n".join(wrap(g["description"])).encode("latin-1", "replace")[:175]
        rec[80:256] = desc.ljust(176, b"\0")
        out += rec
    return bytes(out)


def stats_dat(plays: list[int], sort: int = 0, last: int = 0) -> bytes:
    plays = (plays + [0] * MAX_GAMES)[:MAX_GAMES]
    return b"".join(min(p, 0xFFFF).to_bytes(2, "little") for p in plays) + bytes([sort, last])


def read_stats(data: bytes) -> dict:
    """stats.dat in either layout: MAX_GAMES counters (current) or OLD_GAMES (before 64 games)."""
    n = {MAX_GAMES * 2 + 2: MAX_GAMES, OLD_GAMES * 2 + 2: OLD_GAMES}.get(len(data))
    if n is None:
        raise ValueError(f"stats.dat: {len(data)} bytes")
    plays = [int.from_bytes(data[i * 2:i * 2 + 2], "little") for i in range(n)]
    return {"plays": plays + [0] * (MAX_GAMES - n), "sort": data[n * 2], "last": data[n * 2 + 1]}


def game_file(g: dict) -> str:
    return f"{g['short']}.{'nex' if g['machine'] == 'next' else 'sna'}"


def autoexec(gs: list[dict]) -> bytes:
    """NextBASIC: load + run the menu, then start what it chose (line 1000 + 10 * n)."""
    lines = [f'10 CLEAR {CHOICE_ADDR - 1}: LOAD "c:/arcade/menu.bin" CODE 32768',
             f"20 RANDOMIZE USR 32768: IF PEEK {CHOICE_ADDR}=255 THEN STOP",
             f"30 GO TO 1000+10*PEEK {CHOICE_ADDR}"]
    clear = "LAYER CLEAR: SPRITE CLEAR: PALETTE CLEAR: CLS"
    for i, g in enumerate(gs):
        if g["machine"] == "next":     # dot commands take esxDOS paths (no "c:")
            lines.append(f"{1000 + 10 * i} {clear}: .nexload /arcade/{game_file(g)}")
        else:                          # SPECTRUM "x.sna": NextZXOS's 48K snapshot loader
            lines.append(f'{1000 + 10 * i} RUN AT 0: {clear}: SPECTRUM "c:/arcade/{game_file(g)}"')
    return nextbasic.plus3dos_basic(nextbasic.tokenize("\n".join(lines)), autostart=10)


def make_image(gs: list[dict], menu_bin: Path, files: dict, out: Path, keep_stats_from: Path | None = None):
    """The SD image: trimmed NextZXOS + /arcade/ + our autoexec.bas."""
    tree = fatimg.drop(fatimg.read_image(base_image()), TRIM)
    cfg = fatimg.find(tree, "machines/next/config.ini")
    if cfg:   # timing=8 runs the video mode test on every boot: pick mode 0
        tree[cfg] = re.sub(rb"timing=\d", b"timing=0", tree[cfg])
    fatimg.put(tree, "nextzxos/autoexec.bas", autoexec(gs))
    fatimg.put(tree, "arcade/menu.bin", nextbasic.plus3dos_code(menu_bin.read_bytes(), 32768))
    fatimg.put(tree, "arcade/games.dat", games_dat(gs))
    for name, data in files.items():
        fatimg.put(tree, f"arcade/{name}", data)
    # plays and sort order survive a rebuild (matched by title)
    plays, sort, last = [0] * len(gs), 0, 0
    if keep_stats_from and keep_stats_from.exists():
        try:
            old = fatimg.FatImage(keep_stats_from.read_bytes())
            st = read_stats(old.read("arcade/stats.dat"))
            raw = old.read("arcade/games.dat")
            titles = [raw[8 + i * REC:8 + i * REC + 24].split(b"\0")[0].decode("latin-1") for i in range(raw[6])]
            for i, t in enumerate(titles):
                for j, g in enumerate(gs):
                    if g["title"] == t:
                        plays[j] = st["plays"][i]
                        if st["last"] == i:
                            last = j
            sort = st["sort"]
        except (FileNotFoundError, ValueError, IndexError, KeyError):
            pass
    fatimg.put(tree, "arcade/stats.dat", stats_dat(plays, sort, last))
    tmp = out.with_suffix(".tmp")
    fatimg.write_image(tree, tmp, size_mb=32)
    tmp.replace(out)


def fresh_copy(src: Path, dst: Path):
    """A copy of an arcade image with no plays recorded (A-Z, first game selected)."""
    tree = fatimg.read_image(src)
    fatimg.put(tree, "arcade/stats.dat", stats_dat([]))
    fatimg.write_image(tree, dst, size_mb=32)


def docs(gs: list[dict]) -> str:
    rows = ["# Arcade games", "",
            "Generated by `./zx arcade --update-docs` from each project's `arcade.json`; the menu on the",
            "Next shows the same list (see the Arcade section of the README).", "",
            "| | Game | Machine | Controls |", "|---|---|---|---|"]
    for g in gs:
        pic = f"images/arcade/{g['short']}.png"
        rows.append(f"| ![]({pic}) | **[{g['title']}](../projects/{g['project']}/README.md)**<br>"
                    f"{g['description']} | {'Spectrum Next' if g['machine'] == 'next' else '48K'} "
                    f"| {g['controls']} |")
    return "\n".join(rows) + "\n"


def _same_pixels(path: Path, img: Image.Image) -> bool:
    if not path.exists():
        return False
    with Image.open(path) as old:
        return old.size == img.size and old.convert("RGB").tobytes() == img.tobytes()


def update_docs(root: Path | None = None, log=print) -> list[Path]:
    """Bring the committed docs/images/arcade pictures and docs/arcade.md up to date with
    each game's arcade.json and screenshot; returns the files written. Only this writes
    them: build() leaves tracked files alone. A picture whose pixels already match is
    kept, so another Pillow version's PNG encoding isn't a change."""
    root = root or ROOT
    gs = games(root)
    docs_pics = root / "docs" / "images" / "arcade"
    docs_pics.mkdir(parents=True, exist_ok=True)
    written = []
    for g in gs:
        if not Path(g["picture"]).is_file():
            raise ArcadeError(f"{g['project']}: no picture {g['picture']}")
        shown = picture(Path(g["picture"]))[1].resize((PIC_W * 2, PIC_H * 2), Image.NEAREST)
        out = docs_pics / f"{g['short']}.png"
        if not _same_pixels(out, shown):
            shown.save(out)
            written.append(out)
    page, text = root / "docs" / "arcade.md", docs(gs)
    if not page.exists() or page.read_text() != text:
        page.write_text(text)
        written.append(page)
    for p in written:
        log(f"  wrote {p.relative_to(root)}")
    return written


def build(do_build: bool = True, log=print, out_dir: Path = OUT) -> dict:
    """Build everything and write out_dir/arcade.mmc (+ games.json, pictures). Returns the manifest.
    Writes no tracked file (see update_docs)."""
    gs = games()
    if not gs:
        raise ArcadeError("no projects/*/arcade.json")
    if do_build:
        build_projects([g["project"] for g in gs] + ["arcade"], log)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "pics").mkdir(exist_ok=True)
    menu = ROOT / "projects" / "arcade" / "build" / "arcade.bin"
    if not menu.exists():
        raise ArcadeError("menu not built (./zx build arcade)")
    files = {}
    for i, g in enumerate(gs):
        prog = Path(g["program"])
        if not prog.exists():
            raise ArcadeError(f"{g['project']}: {prog.name} not built")
        if g["machine"] == "48k":
            sna = out_dir / f"{g['short']}.sna"
            if not sna.exists() or sna.stat().st_mtime < prog.stat().st_mtime:
                cached_snapshot(prog, sna, log)
            files[game_file(g)] = sna.read_bytes()
        else:
            files[game_file(g)] = prog.read_bytes()
        data, shown = picture(Path(g["picture"]))
        files[f"pic{i:02d}.l2"] = data
        shown.save(out_dir / "pics" / f"{g['short']}.png")
        g["index"] = i
        g["image_picture"] = str(out_dir / "pics" / f"{g['short']}.png")
    image = out_dir / "arcade.mmc"
    make_image(gs, menu, files, image, keep_stats_from=image)
    shutil.copy(ROOT / "projects" / "arcade" / "build" / "arcade.map", out_dir / "arcade.map")
    manifest = {"image": str(image), "games": gs}
    (out_dir / "games.json").write_text(json.dumps(manifest, indent=2))
    log(f"  {len(gs)} games -> {image}")
    return manifest


def manifest() -> dict:
    """The last build's games.json, else the games as registered (not built)."""
    p = OUT / "games.json"
    if p.exists():
        return json.loads(p.read_text())
    return {"image": None, "games": games()}


def find_game(gs: list[dict], name: str) -> dict:
    n = name.lower()
    for g in gs:
        if n in (g["project"].lower(), g["title"].lower(), g["short"]):
            return g
    raise ArcadeError(f"no game {name!r}; one of {', '.join(g['project'] for g in gs)}")


def menu_ready(emu: Emulator, max_frames: int = 3000) -> int | None:
    """Run until the menu is up; the game number it selected, or None."""
    start = emu.log_cursor()
    if not emu.run_until("arcade: ready", max_frames):
        return None
    for _ in range(10):                         # the rest of the line
        m = re.findall(r"arcade: ready games=\d+ sort=\d sel=(\d+)[^\n]*\n", emu.log_text(since=start))
        if m:
            return int(m[-1])
        emu.run(1)
    return None


def menu_select(emu: Emulator, index: int, sel: int, count: int) -> bool:
    """Move the menu's cursor (now on game `sel`) to game `index`, watching its
    "arcade: sel=" lines: down until it gets there or stops at the end, then up."""
    key = "A"
    for _ in range(2 * count + 2):
        if sel == index:
            return True
        start = emu.log_cursor()
        emu.press(key, hold_frames=2, release_frames=2)
        if emu.run_until("arcade: sel=", 50, since=start):
            emu.run(1)                          # the rest of the line
            sel = int(re.findall(r"arcade: sel=(\d+)", emu.log_text(since=start))[-1])
        else:
            key = "Q" if key == "A" else "A"    # at an end of the list
    return sel == index


def menu_line(emu: Emulator, pattern: str, since: int, max_frames: int = 50):
    """The last complete log line written after `since` that matches `pattern` (a
    regex), running up to max_frames for it: its match object, or None."""
    for _ in range(max_frames):
        lines = emu.log_text(since=since).split("\n")[:-1]     # whole lines only
        hits = [m for m in (re.search(pattern, line) for line in lines) if m]
        if hits:
            return hits[-1]
        emu.run(1)
    return None


def set_sort(emu: Emulator, want: int, tries: int = 3) -> int | None:
    """Press S until the menu sorts A-Z (0) or most played first (1), going by
    its own log rather than counting presses: the game it lists first, or None."""
    for _ in range(tries):
        start = emu.log_cursor()
        emu.press("S")
        m = menu_line(emu, r"arcade: sort=(\d) first=(\d+)", start)
        if m is None:
            continue
        if int(m.group(1)) == want:
            return int(m.group(2))
    return None


def padded_image(src: Path, dst: Path, total: int, gs: list[dict], stats: bytes | None = None) -> list[dict]:
    """A copy of an arcade image with `total` entries: the real games, then extra
    entries ("Zz Extra NN", sorted last) that start the real games again. For
    testing the menu with more games than it shows at once. Returns the entries."""
    img = fatimg.FatImage(Path(src).read_bytes())
    tree = img.tree()
    full = [dict(g) for g in gs]
    for k in range(total - len(gs)):
        g = dict(gs[k % len(gs)], title=f"Zz Extra {k + 1:02d}", index=len(full), source=k % len(gs))
        full.append(g)
        fatimg.put(tree, f"arcade/pic{g['index']:02d}.l2", img.read(f"arcade/pic{g['source']:02d}.l2"))
    fatimg.put(tree, "arcade/games.dat", games_dat(full))
    fatimg.put(tree, "nextzxos/autoexec.bas", autoexec(full))
    fatimg.put(tree, "arcade/stats.dat", stats_dat([]) if stats is None else stats)
    fatimg.write_image(tree, dst, size_mb=32)
    return full


def menu_choose(emu: Emulator, game: dict, count: int, max_frames: int = 3000,
                sel: int | None = None) -> bool:
    """Pick `game` in the menu and play it: True once its ready line shows.
    sel: the game the menu has selected now; None = wait for the menu to come up."""
    if sel is None:
        sel = menu_ready(emu, max_frames)
    if sel is None or not menu_select(emu, game["index"], sel, count):
        return False
    emu.press("ENTER")
    return emu.run_until(game["ready"], max_frames)
