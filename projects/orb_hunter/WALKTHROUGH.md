# Orb Hunter - walkthrough

Explore the lost caverns room by room, shoot their creatures, find power-ups to get further.

## Controls

O/P run, Q jump, A roll, SPACE fire, Kempston

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough orb_hunter`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough orb_hunter --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/orb_hunter/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title screen
2. SPACE starts in room 2,2
3. Hold P to run right and Q to jump
4. SPACE fires; touching a creature costs health

![title](screenshots/wt_title.png)

![start](screenshots/wt_start.png)

![next-room](screenshots/wt_next-room.png)

![hurt](screenshots/wt_hurt.png)
