# Rolling Steel - walkthrough

Roll the marble down six floating isometric courses against one clock: ice, sand, acid, sweepers, chasers.

## Controls

Q/A/O/P or cursor push, SPACE start, ENTER pause, X exact/play mode, Kempston

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough rolling_steel`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough rolling_steel --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/rolling_steel/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title screen, with the courses' attract demo
2. SPACE starts on course 1
3. The marble waits at the top of the first course
4. Hold Q to push the marble away from the camera
5. B hands the marble to the autopilot
6. The autopilot rolls down the course against the clock

![title](screenshots/wt_title.png)

![start](screenshots/wt_start.png)

![rolling](screenshots/wt_rolling.png)
