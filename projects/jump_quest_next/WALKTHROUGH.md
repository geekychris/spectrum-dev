# Jump Quest Next - walkthrough

RJ and Dale's platformer on the Next: tilemap scrolling, hardware sprites, AY music; three levels.

## Controls

O/P walk, Q or SPACE jump, Kempston

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough jump_quest_next`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough jump_quest_next --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/jump_quest_next/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.
