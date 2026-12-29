# Orbit Docking - walkthrough

Dock with a spinning space station: roll to match its slot, come in slowly along its axis, mind your fuel.

## Controls

QAOP move, W/S in/out, K/L roll, B auto

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough orbit_docking`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough orbit_docking --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/orbit_docking/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title screen
2. SPACE starts station 1
3. B turns on the autopilot, which flies the approach
4. Closing in on the docking port

![title](screenshots/wt_title.png)

![station1](screenshots/wt_station1.png)

![approach](screenshots/wt_approach.png)
