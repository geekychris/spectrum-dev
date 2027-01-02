# Pea Shooter Blast - walkthrough

Side-scrolling tank: jump the spike pits, shoot the robots, beat each boss. Three levels.

## Controls

O/P move, Q jump, SPACE shoot

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough pea_shooter_blast`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough pea_shooter_blast --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/pea_shooter_blast/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title screen with the controls
2. SPACE starts level 1
3. Hold P to drive right, SPACE shoots, Q jumps
4. The tank ends up in a spike pit and loses health

![title](screenshots/wt_title.png)

![level1](screenshots/wt_level1.png)

![advancing](screenshots/wt_advancing.png)

![spikes](screenshots/wt_spikes.png)
