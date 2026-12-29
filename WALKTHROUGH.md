# Walkthroughs

Each game with a `projects/<game>/walkthrough.inputs` has a `WALKTHROUGH.md`, `wt_*` screenshots and a replay test
(`test_walkthrough.py`) that pr-check builds and runs (`scripts/ci-prcheck.sh`). How they work and how to record one:
[docs/WALKTHROUGHS.md](docs/WALKTHROUGHS.md). The projects below have none. No game is left out for missing sources,
ROMs or licensing.

## Not covered

| project | reason |
|---|---|
| `ace_pilot2` | work in progress, does not link: CODE runs past 0xFFFF (`projects/ace_pilot2/WIP`; RETROKIT-40) |
| `boing_twist` | its `src/gfx_data.asm` takes z88dk-z80asm (the pinned toolchain) past the 8 GiB memory limit of the pr-check workspace: the build ends `Killed` / `make: *** [.../sdk/project.mk:187: build/obj/gfx_data.asm.o] Error 1`, also when built alone with one job. No walkthrough was recorded. |
| `ridge_runner` | work in progress, does not link: CODE runs past 0xFFFF (`projects/ridge_runner/WIP`; RETROKIT-39) |
| `rolling_steel` | its `src/data_banks.asm` takes z88dk-z80asm (the pinned toolchain) past the 8 GiB memory limit of the pr-check workspace: the build ends `Killed` / `make: *** [.../sdk/project.mk:187: build/obj/data_banks.asm.o] Error 1`, also when built alone with one job. No walkthrough was recorded. |
| `stack_tower` | its `src/gfx_data.asm` takes z88dk-z80asm (the pinned toolchain) past the 8 GiB memory limit of the pr-check workspace: the build ends `Killed` / `make: *** [.../sdk/project.mk:187: build/obj/gfx_data.asm.o] Error 1`, also when built alone with one job. No walkthrough was recorded. |

The three memory failures are a limit of the build machine, not of the walkthrough tooling: with more memory they can
be recorded as described in the docs. `lander_3d` is covered, but its build also comes within a few hundred MiB of
8 GiB, so pr-check builds it with a single job.

## Not games

SDK and tool test programs or demos (no `arcade.json`; `./zx selftest` runs them) and the launcher.

| project | reason |
|---|---|
| `arcade` | the menu launcher of the arcade SD image |
| `banktest` | SDK / tool test program or demo |
| `dbtest` | SDK / tool test program or demo |
| `fix16test` | SDK / tool test program or demo |
| `geomtest` | SDK / tool test program or demo |
| `hello48` | SDK / tool test program or demo |
| `hellonext` | SDK / tool test program or demo |
| `inputtest` | SDK / tool test program or demo |
| `l2pictest` | SDK / tool test program or demo |
| `nextlibtest` | SDK / tool test program or demo |
| `nextruntest` | SDK / tool test program or demo |
| `ringtest` | SDK / tool test program or demo |
| `scrolltest` | SDK / tool test program or demo |
| `sdktest` | SDK / tool test program or demo |
| `sdktest48gfx` | SDK / tool test program or demo |
| `sdktestgrid` | SDK / tool test program or demo |
| `sdktestnext` | SDK / tool test program or demo |
| `sdktestroom` | SDK / tool test program or demo |
| `splittest` | SDK / tool test program or demo |
| `texttest` | SDK / tool test program or demo |
| `texviewtest` | SDK / tool test program or demo |
