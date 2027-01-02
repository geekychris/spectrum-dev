# Walkthroughs

Each game with a `projects/<game>/walkthrough.inputs` has a `WALKTHROUGH.md`, `wt_*` screenshots and a replay test
(`test_walkthrough.py`) that pr-check builds and runs (`scripts/ci-prcheck.sh`). How they work and how to record one:
[docs/WALKTHROUGHS.md](docs/WALKTHROUGHS.md). The projects below have none. No game is left out for missing sources,
ROMs or licensing.

## Not covered

| project | reason |
|---|---|
| `ace_pilot2` | work in progress, does not link: CODE runs past 0xFFFF (`projects/ace_pilot2/WIP`; RETROKIT-40) |
| `ridge_runner` | work in progress, does not link: CODE runs past 0xFFFF (`projects/ridge_runner/WIP`; RETROKIT-39) |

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
