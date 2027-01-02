# Drone Courier - walkthrough

Fly a parcel drone over a 3D city: collect at the depot, land on customers' roofs against the clock.

## Controls

QAOP fly, SPACE climb, B auto, H help

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough drone_courier`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough drone_courier --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/drone_courier/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title, with the autopilot flying behind it
2. SPACE starts day 1
3. Hold SPACE to climb
4. B hands the drone to the autopilot
5. The autopilot flies towards the delivery

![title](screenshots/wt_title.png)

![day1](screenshots/wt_day1.png)

![climbed](screenshots/wt_climbed.png)

![auto](screenshots/wt_auto.png)
