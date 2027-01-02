# Warden Keep - walkthrough

Isometric keep: push the barrels and grab the three jewels before the clock runs out.

## Controls

Q/A/O/P or cursor step, SPACE start

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough warden_keep`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough warden_keep --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/warden_keep/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title screen
2. SPACE starts the first room
3. P steps right
4. Q steps up and pushes a block

![title](screenshots/wt_title.png)

![room1](screenshots/wt_room1.png)

![pushed](screenshots/wt_pushed.png)
