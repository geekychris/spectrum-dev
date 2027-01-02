# Emberkeep - walkthrough

Explore dark caverns by lantern light: take the runes, keep the oil up, reach the portal.

## Controls

QAOP/cursor move, SPACE begin, Kempston

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough emberkeep`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough emberkeep --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/emberkeep/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title: the deepest delvers and what to look for
2. SPACE begins in the first chamber
3. Hold P to walk right by lantern light
4. A rune is picked up: one of three, 100 points

![title](screenshots/wt_title.png)

![chamber](screenshots/wt_chamber.png)

![first-rune](screenshots/wt_first-rune.png)
