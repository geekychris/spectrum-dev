# Boing Twist - walkthrough

Twist bands and flip halves of the Boing ball until its picture is whole: 17 pictures, 10 rooms, 4 levels.

## Controls

QA band, OP twist, ZX half, SPACE flip

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough boing_twist`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough boing_twist --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/boing_twist/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title screen: the Boing ball bounces
2. SPACE opens the picture and level choice
3. ENTER plays the Boing ball on Easy: it is scrambled
4. The scrambled ball
5. Right twists the chosen band
6. Down picks the next band
7. and Left twists it the other way
8. Two bands have been twisted and the move count shows it

![title](screenshots/wt_title.png)

![select](screenshots/wt_select.png)

![scrambled](screenshots/wt_scrambled.png)

![twisted](screenshots/wt_twisted.png)
