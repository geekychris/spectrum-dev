# Orbital Patrol - walkthrough

Defend the humans from waves of abductors over a scrolling planet; smart bombs, hyperspace.

## Controls

QAOP fly, SPACE fire, Z bomb, X hyper

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough orbital_patrol`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough orbital_patrol --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/orbital_patrol/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title: controls and the high score
2. SPACE starts wave 1
3. Hold P to fly right, SPACE fires
4. Raiders dive on the humans below
5. A collision costs a ship; the patrol respawns

![title](screenshots/wt_title.png)

![wave1](screenshots/wt_wave1.png)

![firing](screenshots/wt_firing.png)

![respawn](screenshots/wt_respawn.png)
