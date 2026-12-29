# Uranus Lander - walkthrough

Land on the pads of Uranus: thrust gently, touch down slow and upright before the fuel runs out.

## Controls

O/P turn, Q/fire thrust, Z autopilot

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough uranus_lander`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough uranus_lander --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/uranus_lander/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title screen
2. SPACE starts level 1
3. Z hands the ship to the autopilot
4. A clean landing on a double-score pad

![title](screenshots/wt_title.png)

![descent](screenshots/wt_descent.png)

![autopilot](screenshots/wt_autopilot.png)

![landed](screenshots/wt_landed.png)
