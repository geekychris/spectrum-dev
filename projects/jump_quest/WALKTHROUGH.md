# Jump Quest - walkthrough

RJ and Dale's platformer: three levels of beetles, flies, spiders and ants; stomp them, grab the gadgets.

## Controls

O/P walk, Q or SPACE jump, Kempston

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough jump_quest`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough jump_quest --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/jump_quest/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title: pick one or two players, RJ or Dale
2. SPACE starts level 1 as RJ
3. Hold P to walk right
4. Q jumps
5. A tumble: one life gone, the level starts again

![title](screenshots/wt_title.png)

![level1](screenshots/wt_level1.png)

![jump](screenshots/wt_jump.png)

![again](screenshots/wt_again.png)
