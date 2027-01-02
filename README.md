<p align="center">
  <img src="assets/logo.png" alt="Spectrum Dev logo" width="180">
</p>

# spectrum-dev — a ZX Spectrum / Spectrum Next dev kit with a scriptable, debuggable emulator

Write software for the **ZX Spectrum 48K/128K** and the **Spectrum Next** on a
modern Mac or Linux machine. One command builds a cross-compile toolchain
(z88dk + sjasmplus, in Docker), a patched [ZEsarUX](https://github.com/chernandezba/zesarux)
emulator that programs, scripts and AI agents can drive deterministically,
and a Python host with a CLI, an MCP server for Claude Code and a web
DevBench. The result is a fast **edit → build → boot → observe → test → debug**
loop.

![hello48 (48K, left) and hellonext (Spectrum Next, Layer 2, right)](docs/images/hello-both.png)

> Both programs above were built, run headless, driven with key presses and
> screenshotted by `./zx selftest`.

---

## Contents

- [One-line install](#one-line-install)
- [Manual install](#manual-install)
- [First steps](#first-steps)
- [How it works](#how-it-works)
- [Everyday commands](#everyday-commands)
- [Working with Claude Code (MCP)](#working-with-claude-code-mcp)
- [Writing programs](#writing-programs)
- [Games](#games)
- [Arcade](#arcade)
- [Play the games in a browser (DevBench arcade)](#play-the-games-in-a-browser-devbench-arcade)
- [Repository layout](#repository-layout)
- [Documentation](#documentation)
- [Continuous integration](#continuous-integration)
- [Licensing and credits](#licensing-and-credits)

---

## One-line install

Once the repo is published:

```sh
curl -fsSL https://raw.githubusercontent.com/geekychris/spectrum-dev/main/scripts/install.sh | bash
```

It checks prerequisites, clones to `~/spectrum-dev`, runs `./setup.sh`
(toolchain image, emulator, Python env, full test suite; a few minutes, most
of it the first Docker pull) and opens hello48 in a window. Knobs are in the
header of [`scripts/install.sh`](scripts/install.sh).

## Manual install

**Prerequisites**

| | macOS | Debian / Ubuntu |
|---|---|---|
| git, make, C compiler | `xcode-select --install` | `sudo apt install git build-essential` |
| SDL2 (emulator window; headless works without) | `brew install sdl2` | `sudo apt install libsdl2-dev` |
| Docker (any engine) | Docker Desktop, Rancher Desktop, OrbStack or colima | `sudo apt install docker.io` (+ `docker` group) |
| Python ≥ 3.10 (or [uv](https://docs.astral.sh/uv/)) | `brew install uv` | `sudo apt install python3 python3-venv` |

```sh
git clone <this repo> spectrum-dev && cd spectrum-dev
./setup.sh             # idempotent; --quick skips the tests
./zx doctor            # checks every piece and says how to fix anything broken
./zx run hello48       # 48K hello in a window
```

## First steps

```sh
./zx run hello48               # window: type on your keyboard, the Spectrum sees it
./zx run hellonext             # Spectrum Next: 28 MHz, Layer 2
./zx new mygame                # 48K project from sdk/template   (--next for a .nex)
$EDITOR projects/mygame/src/main.c
./zx run mygame                # rebuilds, boots, opens a window
./zx test mygame               # headless test (projects/mygame/test.py)
./zx log mygame --frames 300 --press P@200     # what the program logged
./zx shot mygame -o shot.png --until "mygame: ready"
./zx devbench --open           # the arcade page on http://127.0.0.1:3580/arcade (+ web UI on /)
```

## How it works

```
 your C / asm ──▶ bin/zx-make ──docker──▶ z88dk (zcc +zx / +zxn) or sjasmplus ──▶ build/<p>.tap | .nex | .sna
                                                                                  + .map / .sym symbols
                                                                                        │
 ┌──────────────────── session process (zxdev serve) ─────────────────────────────────▼───────┐
 │  Emulator (Python) ──ZRCP/TCP──▶ ZEsarUX 13.0 + zxh patch (native, SDL2 window or headless) │
 │   ├─ control port (JSON lines)  ◀── ./zx ctl, test.py, MCP server (Claude), DevBench        │
 │   ├─ debug log: guest OUTs to the ZXI port ─▶ captured, run_until("text")                   │
 │   ├─ screen: rendered frame ─▶ PNG       input: keyboard matrix + Kempston/Sinclair         │
 │   └─ debugger: breakpoints, watchpoints, step, regs, memory, symbols, snapshots             │
 └─────────────────────────────────────────────────────────────────────────────────────────────┘
```

1. **Toolchain.** The official [z88dk](https://github.com/z88dk/z88dk) image
   (pinned) plus [sjasmplus](https://github.com/z00m128/sjasmplus), built
   into `zx-dev-toolchain:2` (z88dk `sha-a12bc07`, pinned by digest); native on arm64 and amd64. C builds with zsdcc
   and newlib produce a `.tap` (48K, autoloads) or `.nex` (Next) plus a
   `.map`.
2. **Emulator.** ZEsarUX 13.0 at a pinned commit, built natively. It already
   has a remote protocol (ZRCP) with memory, registers, breakpoints,
   snapshots and machine selection; our ~30-line patch plus a 300-line
   extension (`emulator/ext/zxh.c`) adds **deterministic frame stepping** at
   9–44x real time, a **guest debug log** (the program `OUT`s text to
   ZEsarUX's ZXI debug port, a no-op on real hardware), **run until a log
   line**, and fixes for driving it from another thread on macOS. Details:
   [emulator/patches/README.md](emulator/patches/README.md).
3. **Sessions.** The `zxdev` Python package starts ZEsarUX and drives it over
   ZRCP. A session process shares one emulator with any number of clients
   through a JSON control port and a registry in `build/sessions/`.
4. **Agents.** An MCP server (stdio for Claude Code via `.mcp.json`, and
   HTTP at DevBench's `/mcp`) exposes build, boot, run-until, look, press,
   memory, breakpoints, watchpoints, stepping and snapshots.

Paused (headless) sessions are deterministic: two emulators loading the same
program reach the same log line on the same frame with the same registers.

What the harness covers (each item has checks in `./zx selftest`):

| | |
|---|---|
| input | keys and CAPS/SYM combos, timed press/hold/release at given frames, typed text, Kempston / Sinclair 1+2 / Cursor joysticks, the Next's extra keys (matrix + NextReg 0xB0/0xB1); headless and in the window |
| debugging | breakpoints by address, symbol or condition, read/write watchpoints, step, step over, continue with a frame limit, all registers, 128K banks and Next MMU pages, disassembly, stack backtrace, where/why it stopped |
| screens | native PNG of the composited display incl. border; ULA, Layer 2 and sprite layers rendered separately; GIF/MP4 recording |
| restart | soft/hard reset, reload, power cycle, machine switch, reboot a wedged session |
| replay | input log with exact frame/T-state, replay with screen-hash checkpoints, .zsf/.z80/.sna snapshots |
| logging | `zx_log` from the guest, run until a log line (stops on the instruction), frame counting |

## Everyday commands

| | |
|---|---|
| `./zx build <p>` | compile → `projects/<p>/build/<p>.tap` or `.nex` (+ `.map`) |
| `./zx run <p>` | window, free-running; `./zx ctl` and Claude can attach |
| `./zx test <p>` | `projects/<p>/test.py`, else pass on `ZX:DONE` / fail on `ZX:FAIL` in the log |
| `./zx log <p> [--frames N] [--press KEYS@FRAME]` | print the guest log |
| `./zx shot <p> -o x.png [--until TEXT] [--press ...] [--no-border] [--scale 2] [--layer L]` | screenshot (composite or one layer) |
| `./zx video <p> -o x.gif\|x.mp4 [--until TEXT] [--frames N]` | record frames |
| `./zx log <p> --press K@F ... --record r.json` / `./zx replay r.json` | record an input log, replay it with screen-hash checks |
| `./zx serve <p> [--window]` / `./zx sessions` / `./zx ctl <cmd> k=v` | sessions and remote control (`./zx ctl help`) |
| `./zx symbols <p> [regex]` | symbols from the map |
| `./zx new <name> [--next]` | new project from the template |
| `./zx devbench [--open]` | web UI + REST + MCP over HTTP on :3580 |
| `./zx arcade [--no-build]` | every game + a menu on an SD card with NextZXOS, in a window ([Arcade](#arcade)) |
| `./zx selftest` | build and test everything (CI entry point) |
| `./zx doctor` | environment check with fixes |

`<p>` is a project name or a `.tap/.nex/.sna/.z80/.zsf` path, or an `.mmc` SD
image (the Next boots NextZXOS from it).
Remote control and debugging: [docs/emulator-harness.md](docs/emulator-harness.md).

## Working with Claude Code (MCP)

Open the repo with `claude`; `.mcp.json` registers the **zx** MCP server
(`.venv/bin/zxdev-mcp`). The inner loop:

```
build("mygame") → emu_boot("mygame") → emu_run_until("mygame: ready")
  → emu_press("P") / emu_look() / emu_log() / emu_read_mem("score")
  → emu_break("update_player") → emu_continue() → emu_regs() / emu_disasm()
```

`emu_boot(p, window=True)` opens a window the user can watch and play;
`emu_attach()` joins one started with `./zx run`; `arcade_play("stakattack")`
boots the arcade's SD card and starts a game from its menu. All the tools are listed by
`emu_cmd("help")` and in [CLAUDE.md](CLAUDE.md).

## Writing programs

Start from the template (`./zx new mygame`, or `--next`): a 50 Hz main loop
on `HALT`, keyboard (QAOP/SPACE) and Kempston input, text with the ROM font,
and `zx_log` lines that `test.py` waits for. Log state changes so tests and
agents can see them:

```c
#include "zxlog.h"
zx_log("mygame: score=%u lives=%u\n", score, lives);
```

SDK reference: [sdk/README.md](sdk/README.md). Examples: `projects/hello48`
(48K, attributes, keys), `projects/hellonext` (Next registers, 28 MHz,
Layer 2 through an MMU slot), `projects/asm48` (sjasmplus `.sna`).

## Games

Ports of games from `amiga_mcp/examples`, keeping each game's rules, levels,
scoring and feel, with graphics redrawn for the machine. Each one has a
`test.py` in which a bot plays a whole game through the harness (start, score,
lose, game over, high-score entry, title), followed by a replay-determinism check.
They are part of `./zx selftest`.

| | | |
|---|---|---|
| [Nova Defense](projects/nova_defense/README.md) | 48K `.tap` | ![](docs/images/nova_defense.gif) |
| [Frank the Frog](projects/frank_the_frog/README.md) | 48K `.tap` | ![](docs/images/frank_the_frog.gif) |
| [Rock Blaster](projects/rock_blaster/README.md) | 48K `.tap`: XOR vector wireframes, the original's MOD on a 128K's AY | ![](docs/images/rock_blaster.gif) |
| [Uranus Lander](projects/uranus_lander/README.md) | 48K `.tap`: the original's terrain and 16.16 physics, line-drawn ship, an autopilot (Z); AY on a 128K | ![](docs/images/uranus_lander.gif) |
| [Sky Knights](projects/sky_knights/README.md) | 48K `.tap`: one or two players, the per-frame loops in asm (checked against the original C) | ![](docs/images/sky_knights.gif) |
| [Jump Quest](projects/jump_quest/README.md) | 48K `.tap`: side-scrolling platformer (the view jumps half a screen), the original's logic at 50 Hz with its unwinnable jump fixed, one or two players, a demo of all three levels; AY tune on a 128K | ![](docs/images/jump_quest.gif) |
| [Miner Meteor](projects/miner_meteor/README.md) | 48K `.tap`: single-screen platformer, sprites composed per cell over the tiles (no flicker, colour per cell), a demo of all six caverns | ![](docs/images/miner_meteor.gif) |
| [Dot Chase](projects/dot_chase/README.md) | 48K `.tap`: shadow-screen sprites, 49.5 fps | ![](docs/images/dot_chase.gif) |
| [Bullion Dash](projects/bullion_dash/README.md) | 48K `.tap`: the original's 150 levels (repaired so they can be won) arithmetic-coded into 8 KB, guards' pathfinding from one cached distance field, the level editor; tested against a host build of its own rules | ![](docs/images/bullion_dash.gif) |
| [Emberkeep](projects/emberkeep/README.md) | Next `.nex`: the lantern's light is Layer 2's and the sprites' clip windows, shaped by the copper; the original's tile sheet in 256 colours | ![](docs/images/emberkeep.gif) |
| [StakAttack](projects/stakattack/README.md) | Next `.nex`: Layer 2, hardware sprites, TurboSound music | ![](docs/images/stakattack.gif) |
| [Boing Pinball](projects/boing_pinball/README.md) | Next `.nex`: the original's physics and rules in 16-bit, 320x256 Layer 2, sprites, banked code | ![](docs/images/boing_pinball.gif) |
| [Pea Shooter Blast](projects/pea_shooter_blast/README.md) | Next `.nex`: side-scrolling tank game on hardware-scrolled 320x256 Layer 2 (only new columns drawn), copper gradients, zoomed 4-bit sprites, tilemap HUD, the original's MOD on TurboSound, banked code; the original's rules unchanged (host-hash checked), made finishable (ORIGINAL_BUGS.md) | ![](docs/images/pea_shooter_blast.gif) |
| [Block Breaker 3D](projects/block_breaker_3d/README.md) | Next `.nex`: breakout down a tunnel; the original's rules bit-exact (its tests pass in the game), the tunnel on 320x256 Layer 2 with a palette-lit depth ring, bricks drawn with a depth plane, 4-bit sprites masked behind bricks, tilemap HUD, DMA, TurboSound, banked code | ![](docs/images/block_breaker_3d.gif) |
| [Spectral Keep](projects/spectral_keep/README.md) | Next `.nex`: isometric rooms on 320x256 Layer 2, sprites masked behind scenery, tilemap HUD, copper, DMA, TurboSound, banked code | ![](docs/images/spectral_keep.gif) |
| [Rotoball](projects/rotoball/README.md) | Next `.nex`: split screen for one or two players; the perspective floor moved by palette rotation and the copper, per-pane sprite clipping, zoomed sprites, tilemap HUD, DMA, TurboSound | ![](docs/images/rotoball.gif) |
| [Lunar Rider](projects/lunar_rider/README.md) | Next `.nex`: 320x256 Layer 2 in three copper-scrolled parallax bands, tilemap far mountains, sprites, TurboSound, banked code | ![](docs/images/lunar_rider.gif) |
| [ScAIry Fun](projects/scairy_fun/README.md) | Next `.nex`: the original simulation (bit-identical), road segments on Layer 2 (asm bands and polygons), copper line doubling and sky, sprites streamed by DMA, tilemap HUD, banked code | ![](docs/images/scairy_fun.gif) |
| [Marble Tilt](projects/marble_tilt/README.md) | Next `.nex`: the original's 16.16 rules bit for bit, a 3D board filled from host-projected tables, a board cache shown by NextReg 0x12, the marble a masked sprite, tilemap HUD, copper, TurboSound | ![](docs/images/marble_tilt.gif) |
| [Planet Chomp](projects/planet_chomp/README.md) | Next `.nex`: a maze round a sphere in real-time perspective 3D (Z80N `MUL` transform, Layer 2 polygons), the original's rules bit for bit, sprites from its textures, tilemap HUD, TurboSound, banked code | ![](docs/images/planet_chomp.gif) |
| [Tank Duel](projects/tank_duel/README.md) | Next `.nex`: first-person 3D on Layer 2 (Z80N `MUL` transform, the original's models, copper line doubling and sky), the original's 16.16 rules bit for bit, tilemap HUD, radar sprites, TurboSound, banked code | ![](docs/images/tank_duel.gif) |
| [Stack Tower](projects/stack_tower/README.md) | Next `.nex`: a 3D tower of bricks drawn on the host for every view, blitted on 320x256 Layer 2 and cached; the drop guide by the copper; sprite text, tilemap help, TurboSound MOD | ![](docs/images/stack_tower.gif) |
| [Warden Keep](projects/warden_keep/README.md) | Next `.nex`: a Filmation-style isometric room on 320x256 Layer 2 from the original's geometry, objects as sprite groups in its painter's order, tilemap screens, TurboSound | ![](docs/images/warden_keep.gif) |
| [Orb Hunter](projects/orb_hunter/README.md) | Next `.nex`: flip-screen cavern platformer; rooms on 320x256 Layer 2, everything moving as 4-bit sprites, the original's rules from a code bank over the ROM, TurboSound MOD | ![](docs/images/orb_hunter.gif) |
| [Orbit Docking](projects/orbit_docking/README.md) | Next `.nex`: dock with a spinning station in real-time 3D; the original's 16.16 rules bit for bit (its autopilot game's hash on the Next), each plane of the station projected as a turned and scaled shape (Z80N `MUL`), Layer 2 polygons at half height by the copper, sprite instruments, tilemap HUD, TurboSound | ![](docs/images/orbit_docking.gif) |
| [Boing Twist](projects/boing_twist/README.md) | Next `.nex`: a twisty puzzle on the Boing ball; the original's rules (its self-test hash on the Next), the textured, lit ball drawn from per-pixel tables made on the host from its camera (sdk `texview`, Layer 2 write paging), twists and flips as turns of the texture, 17 pictures and 10 rooms, copper line doubling, tilemap text, TurboSound | ![](docs/images/boing_twist.gif) |
| [Lander 3D](projects/lander_3d/README.md) | Next `.nex`: land in 3D on the Moon, Mars and an asteroid; the original's 16.16 rules bit for bit (its flights' hashes on the Next), its levels made at build time by its own code (816K of banks), the ground drawn near to far by columns (Z80N `MUL` and barrel-shift projection), Layer 2 at half height by the copper, sprite and tilemap HUD, the original's MOD on TurboSound | ![](docs/images/lander_3d.gif) |
| [Rolling Steel](projects/rolling_steel/README.md) | Next `.nex` (2 MB): six isometric courses drawn on the host from the original's geometry and lighting, scrolled as a 320x256 Layer 2 ring; the original's 32-bit physics in Z80N asm, exact (its attract demo's hash on the Next) in exact mode, or at 25 Hz with a doubled step in play mode, near real time; moving scenery as sprites, tilemap HUD shaded by the copper, TurboSound | ![](docs/images/rolling_steel.gif) |
| [Terra Strike](projects/terra_strike/README.md) | Next `.nex`: a Zarch-style shooter over a wrapping fractal island; the original's simulation tick for tick against its host build, its terrain and models made at build time by its own code, the landscape and models in perspective 3D (Z80N `MUL`, Layer 2 polygons at half height by the copper), shots as sprites, tilemap HUD and radar, the original's MOD on TurboSound | ![](docs/images/terra_strike.gif) |
| [Harbour Crane](projects/harbour_crane/README.md) | Next `.nex`: the original's 16.16 rules unchanged (its 15,000-tick hash on the Next), the rolling ship and swinging load as depth-sorted polygons over a DMA'd backdrop, the sea by palette, the crane's near side as sprites, tilemap HUD, TurboSound, banked code | ![](docs/images/harbour_crane.gif) |
| [Orbital Patrol](projects/orbital_patrol/README.md) | Next `.nex`: the original's 320x256 1:1 on Layer 2, the playfield hardware-scrolled row by row by the copper (fixed scanner and HUD), parallax stars on the tilemap, everything that moves in sprites, the original's logic checked against itself built on the host, its MOD on TurboSound | ![](docs/images/orbital_patrol.gif) |
| [Ace Pilot](projects/ace_pilot/README.md) | Next `.nex`: a wireframe dogfight on Layer 2, one or two players (split view); the original's rules checked tick by tick (its autopilot game's hashes on the Next), `angle_to`'s search and the hit tests in Z80N asm, tilemap HUD, the original's MOD and effects on TurboSound from the interrupt, banked code | ![](docs/images/ace_pilot.gif) |
| [RJ's Birthday Bash](projects/rj_birthday/README.md) | Next `.nex`: a 1920-pixel house streamed into a hardware-scrolled Layer 2 ring under a copper-split HUD, sprites, scrolling tilemap text, the original's MODs on TurboSound | ![](docs/images/rj_birthday.gif) |
| [Drone Courier](projects/drone_courier/README.md) | Next `.nex`: fly a parcel drone over a 3D city; the original's 16.16 rules unchanged (its tests and autopilot hash on the Next), a chase camera over towers drawn with l2poly at 96 rows shown twice by the copper (sdk `l2double`), the transform in Z80N asm, the drone as pre-rendered sprites, tilemap HUD, TurboSound, banked code | ![](docs/images/drone_courier.gif) |
| [Canyon Rail](projects/canyon_rail/README.md) | Next `.nex`: a rail shooter down a 3D canyon; the original's rules (four whole autopilot games trace the same as its C on the host), the canyon painted far to near with l2poly at 96 rows shown twice by the copper, the camera in Z80N asm, targets and the guardian as sprites drawn on the host from its models, copper sky, tilemap HUD, banked code | ![](docs/images/canyon_rail.gif) |

How the two machines compare as targets, and what each game uses:
[docs/48k-vs-next.md](docs/48k-vs-next.md).

The shared game layer is in `sdk/include/zxgame.h` (8.8 fixed point, trig,
random numbers, IM 2 frame timer, latched input with Kempston support,
beeper/AY sound and music, 48K sprites/text, high scores and the initials
editor), `line48.h` / `vec48.h` (48K lines, wireframe polygons, rotation
tables), `hit48.h` (circle collisions), `fixmath.h` (16-bit fixed point, Z80N MUL,
Q14 sine, 2D point rotation), the 48K modules `bitline.h` (lines into any bitmap),
`dots48.h`, `hmap48.h` (heightmap terrain), `gauge48.h`, `attrtint.h` (colour for
moving objects), `font5.h`, `modplay.h`
(MOD music), `nextgfx.h` (Layer 2 in both modes, sprites, palettes,
TurboSound, DMA), the Next modules `l2rle.h` (RLE pictures), `texview.h` (pictures drawn through per-pixel tables made on the host), `nextspr.h`
(sprite groups and masking), `isosort.h`, `nextcopper.h`, `nexttile.h`
(tilemap text), `palfx.h`, `aystream.h` (TurboSound streams), `nextsplit.h`
(copper split screens), `input2.h` (two-player input), `zxrle.h`, `gridpack.h`
(level sets packed by arithmetic coding), `gridbfs.h` (chasers' pathfinding), and
the tools in `sdk/tools`; see [sdk/README.md](sdk/README.md).

## Arcade

```sh
./zx arcade
```

builds every game and a menu into an SD card image with NextZXOS
(`build/arcade/arcade.mmc`) and opens it in a window: the Next boots into
the **Spectrum Arcade**, a Layer 2 menu with the list on the left and the
selected game's picture and description on the right (sorted A-Z or by
plays), and starts the game you pick, Next `.nex` or 48K, the way NextZXOS's
own browser would (`.nexload`, or `SPECTRUM` for a 48K snapshot). Reset
brings the menu back.

![The arcade menu on the Next](docs/images/arcade.gif)

A game joins by having a `projects/<p>/arcade.json` (title, description,
controls, picture, the log line its title prints); the menu, the list in
[docs/arcade.md](docs/arcade.md), DevBench's page (<http://127.0.0.1:3580/arcade>,
a Play button per game) and the MCP tools (`arcade_games`, `arcade_play(game)`)
all come from those files. A build changes no\ntracked file: after adding a game or changing its `arcade.json` or screenshot,\n`./zx arcade --update-docs` rewrites [docs/arcade.md](docs/arcade.md) and its\npictures, to commit. How the card, the menu, loading and returning
work: [projects/arcade/README.md](projects/arcade/README.md).

## Play the games in a browser (DevBench arcade)

```sh
./setup.sh                 # once
./zx devbench --open       # opens http://127.0.0.1:3580/arcade
```

The arcade page lists every game in `projects/` (every project with an
`arcade.json`) with its picture, description, machine (48K or Spectrum Next)
and controls:

- **Play here** runs the game headless and shows it live in the page. Click
  the screen and play: letters and digits are Spectrum keys, Space, Enter,
  Shift = CAPS SHIFT, Alt = SYMBOL SHIFT, arrows + Ctrl = joystick + fire.
  Pause, Restart, Stop; *Debug it in the DevBench* opens the main page
  (registers, disassembly, breakpoints, memory, guest log) on the same session.
- **Play in a window** opens it in a ZEsarUX window.
- A game on the SD image (`build/arcade/arcade.mmc`) starts from the arcade
  menu on NextZXOS; one that isn't on it yet (merged since the last build, or
  the image isn't built) starts on its own, built first if need be, and the
  page says so. **Rebuild** (`./zx arcade --image-only`, a few minutes; the
  build cache makes unchanged games instant) puts every game on the image;
  **Open the menu** boots it in a window.
- *Other projects* lists the projects that aren't games (SDK tests, demos,
  the menu itself), with why, and runs them the same way.
- `/arcade#play=<project>` is a link that starts a game.

The main DevBench page (`/`) is the debugger; its header links to the
arcade. REST: `GET /api/arcade` (every project: on the image or not, built or
not, any arcade.json problem), `POST /api/arcade/play {"game": "nova_defense",
"window": false, "resume": true}`, then `GET /api/sessions/<pid>/screen.png`
and `POST /api/sessions/<pid>/cmd/hold {"keys": "O+SPACE"}` / `release`. See
[docs/devbench.md](docs/devbench.md).

## Releases

```sh
./zx release              # build every arcade game, then dist/release/: <game>-spectrum.zip,
                          # spectrum-games.zip and manifest.json (for the website's /games/ page)
gh release create games-YYYY-MM-DD dist/release/*.zip dist/release/manifest.json
```

Each zip holds the `.tap` and a `.sna` (48K games) or the `.nex` (Next games)
and a README; `spectrum-games.zip` adds the arcade's files for a real Next's
card. NextZXOS is never included (its licence wants the whole distribution).

## Repository layout

| | |
|---|---|
| `zx` | the CLI (bash; dispatches to `bin/zx-make` and the Python `zxdev`) |
| `setup.sh`, `scripts/` | setup, doctor, toolchain image, emulator build, Python env, installer; pins in `scripts/lib.sh` |
| `docker/Dockerfile` | toolchain image (z88dk + sjasmplus) |
| `emulator/ext/zxh.{c,h}`, `emulator/patches/` | our ZEsarUX extension and patches |
| `tools/zxdev/` | Python package: `emu.py` (Emulator), `zrcp.py`, `session.py`, `control.py`, `cli.py`, `mcp_server.py`, `devbench.py` + `web/`, `symbols.py`, `keys.py`; `tests/` |
| `sdk/` | `project.mk`, the game layer (`zxgame.h`, `nextgfx.h`), `zx_log`, `zx_print_at`, template |
| `projects/` | games (`nova_defense`, `frank_the_frog`, `miner_meteor`, `bullion_dash`, `emberkeep`, `sky_knights`, `rock_blaster`, `uranus_lander`, `dot_chase`, `stakattack`, `boing_pinball`, `spectral_keep`, `rotoball`, `marble_tilt`, `orbital_patrol`, `warden_keep`, `rj_birthday`, `scairy_fun`, `block_breaker_3d`, `planet_chomp`, `stack_tower`, `pea_shooter_blast`, `lunar_rider`, `orb_hunter`, `orbit_docking`, `lander_3d`, `rolling_steel`, `boing_twist`, `harbour_crane`, `drone_courier`, `canyon_rail`), the `arcade` menu, examples (`hello48`, `hellonext`, `inputtest`, `asm48`) and SDK tests (`sdktest`, `sdktest48gfx`, `sdktestroom`, `sdktestgrid`, `sdktestnext`, `nextlibtest`, `nextruntest`, `splittest`, `geomtest`, `scrolltest`, `l2pictest`, `fix16test`, `texttest`, `texviewtest`, `ringtest`), each with a `test.py` |
| `docs/` | harness, DevBench, images |
| `third_party/zesarux/` | fetched by setup, not committed |

## Documentation

- [docs/emulator-harness.md](docs/emulator-harness.md) — sessions, control API, input, log, debugger, Python
- [docs/devbench.md](docs/devbench.md) — web UI, REST, MCP over HTTP
- [docs/48k-vs-next.md](docs/48k-vs-next.md) — the 48K and the Next as targets, what the games use
- [emulator/patches/README.md](emulator/patches/README.md) — what the patch changes and why
- [sdk/README.md](sdk/README.md) — build rules, helpers, z88dk notes
- [CLAUDE.md](CLAUDE.md) — commands and rules learned the hard way
- [PROGRESS.md](PROGRESS.md) — what's done, what's next

## Licensing and credits

The code in this repository (scripts, `tools/`, `sdk/`, projects, docs) is MIT
licensed; `emulator/` (patches and `zxh.c`, compiled into ZEsarUX) is
GPL-3.0-or-later. See [LICENSE](LICENSE). Third-party components keep their
licenses and are fetched at setup, not redistributed here:

- **[ZEsarUX](https://github.com/chernandezba/zesarux)** by César Hernández
  Bañó, GPL-3.0. ROMs and firmware are not in this repo: they come with
  ZEsarUX's source tree, fetched into `third_party/zesarux/src` by setup
  (`48.rom`, `128.rom`, `p3*.rom` etc.; Amstrad allows the Sinclair/Amstrad
  Spectrum ROMs to be redistributed for emulation). For the Next, ZEsarUX
  ships its TBBlue boot ROM (`tbblue_loader.rom`) and an SD image with the
  NextZXOS distribution (`tbblue.mmc`); `.nex` programs load directly without
  it.
- **NextZXOS** (System/Next distribution 1.3.2: NextZXOS 2.06H, firmware 1.29b,
  esxDOS, ROMs, dot commands) by Garry Lancaster, SpecNext Ltd and the
  contributors named in it, under "The Next License" (Phoebus Dokos / SpecNext
  Ltd, CC BY-SA; `LICENSE.md` at the root of the card): free to copy whole,
  never sold, and each part under its own licence. `./zx arcade` builds its SD
  card from ZEsarUX's copy on your machine, at build time, into
  `build/arcade/arcade.mmc`; no part of it is in this repository, and the
  trimmed card it makes is for your own use, not for passing on (share the
  full distribution instead: <https://www.specnext.com/latestdistro/>).
- **[z88dk](https://github.com/z88dk/z88dk)** (Clarified Artistic License) and
  **[sjasmplus](https://github.com/z00m128/sjasmplus)** (BSD-3), in the
  toolchain image.

## Debugger, disassembler, walkthroughs

`./zx devbench` serves `/debug` (source-level debugger with rewind and hardware inspectors), `/disasm` and `/arcade`
(Watch walkthrough). `./zx walkthrough <game>`. See docs/DEBUGGER.md, docs/DISASSEMBLER.md, docs/WALKTHROUGHS.md.

## Continuous integration

Jenkins' `pr-check` runs [`cloudstack.build.yaml`](cloudstack.build.yaml) on pull requests (there are no GitHub Actions
workflows). To run the same checks locally, in a fresh clone:

```sh
cws build run setup verify
```

Name both steps: `cws build run` alone runs only `verify`, without installing anything. With Docker or Podman on `PATH`,
`cws` runs the steps in the sandbox image, otherwise on the host. Without `cws`, run the file's `setup` and `verify`
commands:

```sh
python3 -m venv .venv && .venv/bin/pip install --disable-pip-version-check --cache-dir .pip-cache pytest pillow numpy starlette uvicorn "mcp>=2.3,<3" && (.venv/bin/pip install --disable-pip-version-check --cache-dir .pip-cache "playwright>=1.49,<2" "httpx>=0.27,<1" || true) && bash scripts/ci-provision.sh
PRCHECK_STRICT=1 PRCHECK_ALLOW_UI_SKIP_NO_LIBS=1 bash scripts/ci-prcheck.sh
```

Setup is for Linux (the z88dk it unpacks is a Linux build). It needs `python3`, `git`, `make`, a C/C++ compiler and network access, but no Docker. It installs sjasmplus,
z88dk, ZEsarUX and Chromium inside the checkout (skipping any compiler already on `PATH`). Use a fresh clone because
setup reuses an existing `.venv`, and one that `./setup.sh` made with uv may have no `pip`.

- `PRCHECK_FAST=1 bash scripts/ci-prcheck.sh` runs only the unit and SDK tool tests, without emulator or compilers.
- `PRCHECK_STRICT=1` makes a skipped test a failure. The one exception in CI is the UI tests on an agent whose image
  lacks Chromium's system libraries, reported as `SKIP*`.
- The gate does not run the other projects' game tests: the log lists them as `not run:`. `./zx selftest` runs them
  (it needs the `./setup.sh` install).

## Retro Launcher

[Retro Launcher](https://github.com/geekychris/retro-launcher), the full-screen
menu for the retro machines, finds [`retro-launcher.toml`](retro-launcher.toml)
when this repository is in its projects folder and shows the ZX Spectrum as a card:
Enter boots `./zx arcade --no-build` (the arcade SD card), and its Power Engineer mode starts and links the DevBench
(`./zx devbench --port 3580`) and its MCP endpoint. The file is a system descriptor; the format is
in Retro Launcher's README ("Writing a system descriptor").
