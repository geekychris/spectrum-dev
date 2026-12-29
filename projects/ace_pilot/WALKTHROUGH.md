# Ace Pilot - walkthrough

Wireframe dogfight over a green grid: down biplanes and blimps, strafe ground targets. 1 or 2 players.

## Controls

QAOP fly, SPACE fire, W/S throttle, 1/2

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough ace_pilot`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough ace_pilot --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/ace_pilot/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title screen: controls, one or two players
2. B starts a game flown by the autopilot
3. The autopilot flies over the ground grid and has scored
4. Later: the second wave, a higher score

![title](screenshots/wt_title.png)

![flying](screenshots/wt_flying.png)

![wave2](screenshots/wt_wave2.png)
