# Harbour Crane - walkthrough

Work a gantry crane: swing containers onto a rolling ship and keep her level. Eight levels.

## Controls

A/D trolley, W/S winch, SPACE grab

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough harbour_crane`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough harbour_crane --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/harbour_crane/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title over the harbour
2. SPACE starts level 1
3. D runs the trolley out along the jib
4. S lets the hook down
5. The hook hangs over the quay

![title](screenshots/wt_title.png)

![level1](screenshots/wt_level1.png)

![hook-down](screenshots/wt_hook-down.png)
