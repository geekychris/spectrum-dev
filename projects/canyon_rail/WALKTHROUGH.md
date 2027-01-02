# Canyon Rail - walkthrough

Ride down a winding canyon shooting turrets, drones and their bolts, then each stage's guardian.

## Controls

QAOP/cursor sight, SPACE fire, P pause, B auto

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough canyon_rail`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough canyon_rail --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/canyon_rail/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title over the canyon
2. SPACE starts the ride at stage 1
3. B turns on the autopilot
4. The autopilot shoots down bolts and scores
5. Further down the canyon, with a higher multiplier

![title](screenshots/wt_title.png)

![ride](screenshots/wt_ride.png)

![shooting](screenshots/wt_shooting.png)

![further](screenshots/wt_further.png)
