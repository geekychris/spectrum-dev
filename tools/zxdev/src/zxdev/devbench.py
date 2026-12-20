"""DevBench: web UI + REST API + MCP over HTTP, on one port (default :3580).

    ./zx devbench [--port 3580] [--open]     (--open opens the arcade page in a browser)

    /                                        web UI (screen, log, input, debugger, console)
    /api/health
    /api/commands                            every session command with help
    /api/projects                            projects and their build output
    /api/projects/{name}/build   POST        build (z88dk in Docker)
    /api/projects/{name}/test    POST        ./zx test <name>
    /api/sessions                GET|POST    list | start {"project", "window", "machine"}
    /api/sessions/{pid}          DELETE      stop a session
    /api/sessions/{pid}/select   POST        make it the default for /api/cmd
    /api/cmd/{command}           GET|POST    run a session command (JSON body or ?k=v)
    /api/sessions/{pid}/cmd/{command}        ... on a specific session
    /api/screen.png                          current frame (?scale=2&border=0)
    /arcade                                  the arcade: every game with its picture, Play buttons
    /api/arcade                              every project: the games (arcade.json) with on_image / built /
                                             note / problem, the other projects (tests, demos) with why
    /api/arcade/picture/{game}.png           a game's menu picture (or another project's screenshot)
    /api/arcade/build            POST        ./zx arcade --image-only (games, menu, SD image)
    /api/arcade/play             POST        {"game", "window": true, "scratch": false, "direct": false,
                                             "resume": false}: boot the SD image and choose the game from the
                                             menu; a game not on the image (or "direct") runs on its own,
                                             built first if need be. scratch: plays aren't saved to the image;
                                             resume: a headless session free-runs once the game is up
    /mcp                                     the MCP server (streamable HTTP)
"""
from __future__ import annotations

import base64
import json
import os
import subprocess
import threading
from pathlib import Path

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Route

from .control import ProtocolError, SessionClient, list_sessions
from .emu import repo_root
from .session import resolve_program

ROOT = repo_root()
WEB = Path(__file__).parent / "web"


class Bench:
    def __init__(self):
        self.lock = threading.Lock()
        self.clients: dict[int, SessionClient] = {}
        self.locks: dict[int, threading.Lock] = {}
        self.selected: int | None = None

    def pid_for(self, pid: int | None) -> int:
        ss = list_sessions()
        pids = [s["pid"] for s in ss]
        if pid is None:
            pid = self.selected if self.selected in pids else (pids[-1] if pids else None)
        if pid is None:
            raise LookupError("no running session: start one (POST /api/sessions) or ./zx run <project>")
        if pid not in pids:
            raise LookupError(f"no session {pid}")
        return pid

    def client(self, pid: int) -> tuple[SessionClient, threading.Lock]:
        with self.lock:
            c = self.clients.get(pid)
            if c is None or not c.alive:
                info = next(s for s in list_sessions() if s["pid"] == pid)
                c = SessionClient(info["control_port"])
                c.info = info
                self.clients[pid] = c
                self.locks[pid] = threading.Lock()
            return c, self.locks[pid]

    def call(self, pid: int | None, cmd: str, args: dict):
        pid = self.pid_for(pid)
        c, lk = self.client(pid)
        with lk:
            try:
                return c.call(cmd, **args)
            except (OSError, ProtocolError) as ex:
                if isinstance(ex, OSError):
                    self.clients.pop(pid, None)
                raise


bench = Bench()


def ok(data, status: int = 200):
    return JSONResponse(data, status_code=status)


def err(msg: str, status: int):
    return JSONResponse({"error": msg}, status_code=status)


def _coerce(v: str):
    try:
        return json.loads(v)
    except json.JSONDecodeError:
        return v


async def args_of(request: Request) -> dict:
    args = {k: _coerce(v) for k, v in request.query_params.items()}
    if request.method == "POST":
        body = await request.body()
        if body.strip():
            data = json.loads(body)
            if not isinstance(data, dict):
                raise ValueError("body must be a JSON object")
            args.update(data)
    return args


async def call(pid, cmd: str, args: dict):
    try:
        return ok(await run_in_threadpool(bench.call, pid, cmd, args))
    except LookupError as ex:
        return err(str(ex), 404)
    except ProtocolError as ex:
        return err(str(ex), 400)
    except OSError as ex:
        return err(f"session connection failed: {ex}", 502)


async def index(request: Request):
    return FileResponse(WEB / "index.html")


async def debug_page(request: Request):
    return FileResponse(WEB / "debugger.html")


async def web_asset(request: Request):
    """debugger.js / debugger.css / disasm.js ...: only files that sit in web/"""
    name = request.path_params["name"]
    if "/" in name or name.startswith(".") or not name.endswith((".js", ".css")) or not (WEB / name).is_file():
        return err("not found", 404)
    return FileResponse(WEB / name)


async def api_debug_state(request: Request):
    return await call(None, "debug_state", {})


async def api_debug_attach(request: Request):
    """Boot a paused session on the project (or reuse the newest one running it) and run to its
    ready log line: {"project", "ready"?, "fresh"?}. Returns the debugger state."""
    a = await args_of(request)
    project = a.get("program") or a.get("project")
    if not project:
        return err("project is required", 400)
    try:
        prog = resolve_program(project)
    except FileNotFoundError as ex:
        return err(str(ex), 404)
    ss = [s for s in list_sessions() if s.get("program") == prog and not s.get("window")]
    if ss and not a.get("fresh"):
        pid = ss[-1]["pid"]
        bench.selected = pid
        res = await call(pid, "debug_state", {})
        return res

    def spawn():
        return _spawn(prog, False)
    try:
        info = await run_in_threadpool(spawn)
    except ProtocolError as ex:
        return err(str(ex), 500)
    ready = a.get("ready")
    if ready:
        await call(info["pid"], "run_until", {"text": ready, "max_frames": 3000})
    return await call(info["pid"], "debug_state", {})


def _spec(a: dict) -> dict:
    return {"project": a.get("project") or None, "file": a.get("file") or None, "load": a.get("load"),
            "live": a.get("live") in (True, "true", "1", 1), "z80n": (None if a.get("z80n") in (None, "") else a.get("z80n") in (True, "true", "1", 1))}


async def _disasm(request: Request, fn):
    from . import disasm_service as ds
    try:
        a = await args_of(request)
    except (ValueError, json.JSONDecodeError) as ex:
        return err(str(ex), 400)
    spec = _spec(a)
    pid = a.get("pid")

    def live():
        return bench.call(pid, "memdump", {})
    try:
        return ok(await run_in_threadpool(fn, ds, spec, a, live if spec["live"] else None))
    except ds.SourceError as ex:
        return err(str(ex), 404)
    except (LookupError, ProtocolError) as ex:
        return err(str(ex), 400)
    except OSError as ex:
        return err(str(ex), 502)


async def disasm_page(request: Request):
    return FileResponse(WEB / "disasm.html")


async def api_disasm_range(request: Request):
    def fn(ds, spec, a, live):
        b = ds.build(ROOT, spec, live)
        w = ds.window(b["listing"], int(a.get("offset", 0)), int(a.get("count", 400)),
                      None if a.get("start") in (None, "") else int(str(a["start"]), 0))
        return {**w, "meta": b["meta"]}
    return await _disasm(request, fn)


async def api_disasm_xrefs(request: Request):
    def fn(ds, spec, a, live):
        b = ds.build(ROOT, spec, live)
        ad = int(str(a["addr"]), 0)
        lst = b["listing"]
        return {"addr": ad, "label": lst.labels.get(ad), "xrefs": lst.xrefs.get(ad, [])}
    return await _disasm(request, fn)


async def api_disasm_annotate(request: Request):
    def fn(ds, spec, a, live):
        return ds.annotate(ROOT, spec, a, live)
    return await _disasm(request, fn)


async def api_disasm_export(request: Request):
    from . import disasm as dis
    holder = {}

    def fn(ds, spec, a, live):
        b = ds.build(ROOT, spec, live)
        holder["name"] = Path(b["meta"]["source"]).stem or "export"
        return {"text": dis.export_sjasmplus(b["listing"], b["meta"]["source"])}
    res = await _disasm(request, fn)
    if res.status_code != 200:
        return res
    text = json.loads(res.body)["text"]
    return Response(text, media_type="text/plain; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{holder["name"]}.asm"'})


async def api_disasm_coverage(request: Request):
    a = await args_of(request)
    args = {k: v for k, v in a.items() if k in ("action", "frames", "steps")}
    return await call(a.get("pid"), "coverage", args)


async def api_disasm_upload(request: Request):
    """POST raw bytes (?name=game.sna): saved under build/disasm-uploads/ and usable as file="""
    name = Path(request.query_params.get("name", "")).name
    if not name.lower().endswith((".sna", ".tap", ".nex", ".bin")):
        return err("name must end in .sna .tap .nex or .bin", 400)
    data = await request.body()
    if not data or len(data) > 8 * 1024 * 1024:
        return err("empty or over 8 MiB", 400)
    d = Path(ROOT) / "build" / "disasm-uploads"
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_bytes(data)
    return ok({"file": f"build/disasm-uploads/{name}", "bytes": len(data)})


async def health(request: Request):
    return ok({"ok": True, "sessions": len(list_sessions()), "root": str(ROOT)})


async def commands(request: Request):
    return await call(None, "help", {})


async def projects(request: Request):
    out = []
    for d in sorted((ROOT / "projects").iterdir()):
        mk = d / "Makefile"
        if mk.exists():
            built = sorted(str(p.relative_to(ROOT)) for ext in ("*.tap", "*.nex") for p in (d / "build").glob(ext))
            out.append({"name": d.name, "target": "zxn" if "TARGET := zxn" in mk.read_text() else "zx",
                        "built": built, "test": (d / "test.py").exists()})
    return ok(out)


def _run(cmd, timeout=1800):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return {"ok": r.returncode == 0, "exit": r.returncode, "output": (r.stdout + r.stderr)[-20000:]}


async def build(request: Request):
    name = request.path_params["name"]
    if not (ROOT / "projects" / name / "Makefile").exists():
        return err(f"no project {name}", 404)
    return ok(await run_in_threadpool(_run, [str(ROOT / "bin" / "zx-make"), "-C", str(ROOT / "projects" / name)]))


async def test(request: Request):
    name = request.path_params["name"]
    if not (ROOT / "projects" / name / "Makefile").exists():
        return err(f"no project {name}", 404)
    return ok(await run_in_threadpool(_run, [str(ROOT / "zx"), "test", name]))


async def sessions(request: Request):
    if request.method == "GET":
        ss = list_sessions()
        for s in ss:
            s["selected"] = s["pid"] == (bench.selected or (ss[-1]["pid"] if ss else None))
        return ok(ss)
    a = await args_of(request)
    try:
        prog = resolve_program(a.get("project")) if a.get("project") else None
    except FileNotFoundError as ex:
        return err(str(ex), 404)

    def spawn():
        c = SessionClient.spawn(prog, window=bool(a.get("window")), machine=a.get("machine"))
        with bench.lock:
            bench.clients[c.info["pid"]] = c
            bench.locks[c.info["pid"]] = threading.Lock()
            bench.selected = c.info["pid"]
        return c.info
    try:
        return ok(await run_in_threadpool(spawn))
    except ProtocolError as ex:
        return err(str(ex), 500)


async def session_one(request: Request):
    pid = request.path_params["pid"]
    res = await call(pid, "quit", {})
    with bench.lock:
        c = bench.clients.pop(pid, None)
    if c is not None and c.proc is not None:
        await run_in_threadpool(c.close, True)
    return res


async def select(request: Request):
    pid = request.path_params["pid"]
    try:
        bench.pid_for(pid)
    except LookupError as ex:
        return err(str(ex), 404)
    bench.selected = pid
    return ok({"selected": pid})


# Session commands that only read state. GET is a "simple" cross-site request (an <img> can fire it), so every
# other command must be sent as POST; the bundled pages already POST. An allowlist, so a new command is
# refused on GET until someone decides it is read-only.
READONLY_CMDS = frozenset({
    "help", "status", "position", "input_log", "screen_hash", "memory_map", "log", "log_cursor", "regs",
    "read_mem", "find_mem", "disasm", "symbols", "addr2sym", "breakpoints", "backtrace",
    "mem_view", "debug_state", "hw_inspect", "memdump", "eval", "callstack", "source_at",
    "disasm_range", "disasm_xrefs", "rewind_status", "walkthrough_list",
})


async def run_cmd(request: Request):
    command = request.path_params["command"]
    if request.method != "POST" and command not in READONLY_CMDS:
        return err(f"{command!r} changes state: use POST", 405)
    try:
        a = await args_of(request)
    except (ValueError, json.JSONDecodeError) as ex:
        return err(str(ex), 400)
    return await call(request.path_params.get("pid"), command, a)


async def screen_png(request: Request):
    # t= is the pages' cache-buster, not a screenshot argument
    a = {k: _coerce(v) for k, v in request.query_params.items() if k != "t"}
    try:
        res = await run_in_threadpool(bench.call, request.path_params.get("pid"), "screenshot", a)
    except LookupError as ex:
        return err(str(ex), 404)
    except (ProtocolError, OSError) as ex:
        return err(str(ex), 400)
    return Response(base64.b64decode(res["png_b64"]), media_type="image/png",
                    headers={"Cache-Control": "no-store"})


async def arcade_page(request: Request):
    return FileResponse(WEB / "arcade.html")


def _public(g: dict) -> dict:
    """A catalog entry without host paths (has_picture instead)."""
    out = {k: v for k, v in g.items() if k not in ("picture", "image_picture", "ready")}
    out["has_picture"] = bool(g.get("image_picture") or g.get("picture"))
    return out


async def arcade_list(request: Request):
    from . import arcade
    c = await run_in_threadpool(arcade.catalog)
    return ok({**c, "games": [_public(g) for g in c["games"]], "others": [_public(g) for g in c["others"]]})


def _find(c: dict, name: str) -> dict | None:
    n = (name or "").lower()
    for g in c["games"] + c["others"]:
        if n in (g["project"].lower(), g["title"].lower()):
            return g
    return None


async def arcade_picture(request: Request):
    from . import arcade
    import io
    g = _find(await run_in_threadpool(arcade.catalog), request.path_params["game"])
    if g is None:
        return err(f"no project {request.path_params['game']!r}", 404)
    if g.get("image_picture"):
        return FileResponse(g["image_picture"], media_type="image/png")
    if not g.get("picture"):
        return err(f"{g['project']} has no picture", 404)
    if "on_image" not in g:                     # another project's screenshot, as it is
        return FileResponse(g["picture"], media_type="image/png")
    buf = io.BytesIO()
    (await run_in_threadpool(arcade.picture, g["picture"]))[1].save(buf, "PNG")
    return Response(buf.getvalue(), media_type="image/png")


async def arcade_build(request: Request):
    return ok(await run_in_threadpool(_run, [str(ROOT / "zx"), "arcade", "--image-only"]))


def _spawn(program: str, window: bool, **kw) -> dict:
    c = SessionClient.spawn(program, window=window, **kw)
    with bench.lock:
        bench.clients[c.info["pid"]] = c
        bench.locks[c.info["pid"]] = threading.Lock()
        bench.selected = c.info["pid"]
    return c.info


async def arcade_play(request: Request):
    """Play a game: from the SD image's menu when it is on the image, otherwise
    (or with "direct": true) its own program in a session, built first if need be.
    "window": false keeps it headless (the arcade page shows it live; "resume":
    true lets it free-run once it has started)."""
    from . import arcade
    a = await args_of(request)
    window = a.get("window", True) is not False
    c = await run_in_threadpool(arcade.catalog)
    g = _find(c, a["game"]) if a.get("game") else None
    if a.get("game") and g is None:
        return err(f"no game {a['game']!r}; one of {', '.join(x['project'] for x in c['games'])}", 404)
    if g is None or (g.get("on_image") and not a.get("direct")):
        image = arcade.OUT / "arcade.mmc"
        if not image.exists():
            return err("the arcade isn't built: POST /api/arcade/build (or ./zx arcade)", 404)
        try:
            info = await run_in_threadpool(_spawn, str(image), window, sd_scratch=bool(a.get("scratch")))
        except ProtocolError as ex:
            return err(str(ex), 500)
        if g is None:
            return ok({"session": info, "via": "menu"})
        res = await call(info["pid"], "arcade_play", {"game": g["project"]})
        if res.status_code != 200:
            return res
        out = {"session": info, "via": "menu", **json.loads(res.body)}
    else:
        proj = ROOT / "projects" / g["project"]
        if not g.get("built"):
            r = await run_in_threadpool(_run, [str(ROOT / "bin" / "zx-make"), "-C", str(proj)])
            if not r["ok"]:
                return err(f"{g['project']} failed to build:\n{r['output'][-1500:]}", 500)
        try:
            prog = resolve_program(g["project"])
            info = await run_in_threadpool(_spawn, prog, window)
        except (FileNotFoundError, ProtocolError) as ex:
            return err(str(ex), 500)
        out = {"session": info, "via": "direct", "game": g["title"]}
        ready = g.get("ready")
        if ready and not window:
            res = await call(info["pid"], "run_until", {"text": ready, "max_frames": 3000})
            out["started"] = res.status_code == 200 and json.loads(res.body).get("found", False)
        else:
            out["started"] = True
    if a.get("resume") and not window:
        await call(out["session"]["pid"], "resume", {})
    return ok(out)


def safe_source(project: str, file: str, root: Path | None = None) -> Path | None:
    """A source file for the debugger: relative to the project, the repo root or sdk/, and inside the repo."""
    root = Path(root or ROOT).resolve()
    if not file or "\0" in file:
        return None
    for base in (root / "projects" / project, root, root / "sdk", root / "sdk" / "include"):
        try:
            p = (base / file).resolve()
        except (OSError, ValueError):
            continue
        if p.is_file() and (p == root or root in p.parents) and p.suffix.lower() in SOURCE_EXT:
            return p
    return None


SOURCE_EXT = {".c", ".h", ".asm", ".s", ".inc", ".i", ".txt", ".md"}


async def api_source(request: Request):
    q = request.query_params
    p = safe_source(q.get("project", ""), q.get("file", ""))
    if p is None:
        return err("no such source file (must be a source file inside the repo)", 404)
    return ok({"file": q.get("file"), "path": str(p.relative_to(Path(ROOT).resolve())),
               "lines": p.read_text(errors="replace").splitlines()})


async def api_walkthroughs(request: Request):
    from . import walkthrough
    return ok({"walkthroughs": await run_in_threadpool(walkthrough.list_games, Path(ROOT))})


async def api_walkthrough_play(request: Request):
    """Boot the game headless (paused) on its own program and start its script: the page then calls
    /api/cmd/walkthrough {game, action: advance, frames} in a loop and shows the screen and captions."""
    from . import walkthrough
    game = request.path_params["game"]
    if "/" in game or game.startswith("."):
        return err("bad game name", 400)
    d = Path(ROOT) / "projects" / game
    try:
        ev = await run_in_threadpool(walkthrough.load, d)
    except FileNotFoundError:
        return err(f"{game} has no walkthrough", 404)
    except walkthrough.WalkthroughError as ex:
        return err(str(ex), 500)
    try:
        prog = resolve_program(game)
    except FileNotFoundError as ex:
        return err(f"{ex}: build it first (POST /api/projects/{game}/build)", 404)
    try:
        info = await run_in_threadpool(_spawn, prog, False)
    except ProtocolError as ex:
        return err(str(ex), 500)
    res = await call(info["pid"], "walkthrough", {"game": game, "action": "start"})
    if res.status_code != 200:
        return res
    return ok({"session": info, **json.loads(res.body), "frames": walkthrough.duration(ev)})


async def api_walkthrough(request: Request):
    from . import walkthrough
    game = request.path_params["game"]
    if "/" in game or game.startswith("."):
        return err("bad game name", 400)
    try:
        ev = await run_in_threadpool(walkthrough.load, Path(ROOT) / "projects" / game)
    except FileNotFoundError:
        return err(f"{game} has no walkthrough", 404)
    except walkthrough.WalkthroughError as ex:
        return err(str(ex), 500)
    return ok({"game": game, "captions": walkthrough.captions(ev), "frames": walkthrough.duration(ev)})


ROUTES = [
    Route("/debug", debug_page),
    Route("/disasm", disasm_page),
    Route("/api/disasm/range", api_disasm_range),
    Route("/api/disasm/xrefs", api_disasm_xrefs),
    Route("/api/disasm/annotate", api_disasm_annotate, methods=["POST"]),
    Route("/api/disasm/export", api_disasm_export),
    Route("/api/disasm/coverage", api_disasm_coverage, methods=["POST"]),
    Route("/api/disasm/upload", api_disasm_upload, methods=["POST"]),
    Route("/web/{name}", web_asset),
    Route("/api/debug/state", api_debug_state),
    Route("/api/debug/attach", api_debug_attach, methods=["POST"]),
    Route("/api/source", api_source),
    Route("/api/walkthroughs", api_walkthroughs),
    Route("/api/walkthrough/{game}/play", api_walkthrough_play, methods=["POST"]),
    Route("/api/walkthrough/{game}", api_walkthrough),
    Route("/", index),
    Route("/arcade", arcade_page),
    Route("/api/arcade", arcade_list),
    Route("/api/arcade/picture/{game}.png", arcade_picture),
    Route("/api/arcade/build", arcade_build, methods=["POST"]),
    Route("/api/arcade/play", arcade_play, methods=["POST"]),
    Route("/api/health", health),
    Route("/api/commands", commands),
    Route("/api/projects", projects),
    Route("/api/projects/{name}/build", build, methods=["POST"]),
    Route("/api/projects/{name}/test", test, methods=["POST"]),
    Route("/api/sessions", sessions, methods=["GET", "POST"]),
    Route("/api/sessions/{pid:int}", session_one, methods=["DELETE"]),
    Route("/api/sessions/{pid:int}/select", select, methods=["POST"]),
    Route("/api/sessions/{pid:int}/screen.png", screen_png),
    Route("/api/sessions/{pid:int}/cmd/{command}", run_cmd, methods=["GET", "POST"]),
    Route("/api/screen.png", screen_png),
    Route("/api/cmd/{command}", run_cmd, methods=["GET", "POST"]),
]


class GuardMiddleware:
    """A web page the user visits must not drive the DevBench: refuse non-GET /api/* requests whose Origin is
    present and not this server's own, and any request whose Host is not this server (DNS rebinding). The allowed
    values come from the configured port, never from the request. No Origin (curl, MCP clients) passes."""

    def __init__(self, app, port: int = 3580, host: str = "127.0.0.1"):
        self.app = app
        self.hosts = {f"127.0.0.1:{port}", f"localhost:{port}", f"[::1]:{port}"}
        if host not in ("0.0.0.0", "::", ""):    # an explicit --host is the operator's choice
            self.hosts.add(f"{host}:{port}" if ":" not in host else f"[{host}]:{port}")
        self.origins = {f"http://{h}" for h in self.hosts}

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            h = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
            origin = h.get("origin")
            bad = None
            if h.get("host", "").lower() not in self.hosts:
                bad = "bad Host header"
            elif (origin is not None and scope["method"] not in ("GET", "HEAD", "OPTIONS")
                  and scope["path"].startswith("/api/") and origin not in self.origins):
                bad = "cross-origin request refused"
            if bad:
                await err(bad, 403)(scope, receive, send)
                return
        await self.app(scope, receive, send)


def make_app(port: int = 3580, host: str = "127.0.0.1"):
    """Our REST routes on the MCP server's Starlette app (keeps its lifespan for /mcp)."""
    from .mcp_server import server as mcp
    app = mcp.streamable_http_app(streamable_http_path="/mcp")
    app.router.routes[0:0] = ROUTES
    app.add_middleware(GuardMiddleware, port=port, host=host)
    return app


def main(port: int = 3580, host: str = "127.0.0.1", open_browser: bool = False):
    import uvicorn
    url = f"http://{host}:{port}/"
    print(f"ZX DevBench on {url}  (REST /api, MCP /mcp)", flush=True)
    print(f"  the arcade (every game, Play buttons): {url}arcade", flush=True)
    if open_browser:     # --open lands on the arcade; its header links back to the DevBench
        page = f"{url}arcade"
        threading.Timer(1.0, lambda: os.system(f"open {page} >/dev/null 2>&1 || xdg-open {page} >/dev/null 2>&1")).start()
    uvicorn.run(make_app(port, host), host=host, port=port, log_level="warning")
