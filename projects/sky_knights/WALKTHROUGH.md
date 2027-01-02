# Sky Knights - walkthrough

Joust on flying mounts: strike enemy knights from above and catch their pods. 1 or 2 players.

## Controls

O/P move, Q/SPACE flap, 1/2 players

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough sky_knights`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough sky_knights --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/sky_knights/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title screen
2. SPACE starts wave 1 for one player
3. Hold P to fly right, SPACE flaps
4. A joust is won and a pod caught

![title](screenshots/wt_title.png)

![wave1](screenshots/wt_wave1.png)

![joust](screenshots/wt_joust.png)
