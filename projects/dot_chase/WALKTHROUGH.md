# Dot Chase - walkthrough

A ladybug in a hedge maze: eat every seed while four spiders hunt you. Flowers turn the tables.

## Controls

QAOP/cursors move, SPACE start, Kempston

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough dot_chase`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough dot_chase --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/dot_chase/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title screen lists the four spiders and the controls
2. SPACE starts a game
3. The garden is set; the ladybug is free to move
4. Hold O to walk left, eating seeds
5. Hold Q to turn up the next lane
6. In play: the score has counted the seeds eaten and the spiders are out

![title](screenshots/wt_title.png)

![playing](screenshots/wt_playing.png)
