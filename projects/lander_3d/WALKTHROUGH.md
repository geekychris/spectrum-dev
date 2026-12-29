# Lander 3D - walkthrough

Land in 3D on the Moon, Mars and an asteroid: tip to steer, touch down slow and level on the pads.

## Controls

WASD tip, SPACE thrust, Q/E throttle, B auto

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough lander_3d`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough lander_3d --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/lander_3d/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title, with the autopilot flying a demo over the Moon
2. SPACE starts Moon 1
3. B turns on the autopilot
4. The lander tips and thrusts towards the pad
5. Coming down, the altitude falling

![title](screenshots/wt_title.png)

![moon1](screenshots/wt_moon1.png)

![autopilot](screenshots/wt_autopilot.png)

![descending](screenshots/wt_descending.png)
