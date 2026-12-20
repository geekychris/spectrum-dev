# Walkthroughs (RETROKIT-10)

A walkthrough is `projects/<game>/walkthrough.inputs`: JSON lines `{frame, action?, keys?, caption?, expect?, checkpoint?,
screen_hash?}` (`action` = press/hold/release/type/joystick; `expect` = guest log text that must have appeared by then;
`checkpoint` + `screen_hash` = the screen must hash to it). `walkthrough.py` parses/plays/records; unhashed checkpoints are
only allowed while recording.

    ./zx walkthrough <game>              play, print captions and results
    ./zx walkthrough <game> --check      play twice, each in its own process, must pass and be identical
    ./zx walkthrough <game> --record     fill hashes, write screenshots/wt_<checkpoint>.png and wt_walkthrough.gif (< 1 MiB)
    ./zx walkthrough <game> --scaffold   write WALKTHROUGH.md, a script skeleton and test_walkthrough.py

Replay test per game: `projects/<g>/test_walkthrough.py` (a few lines calling `projects/_walkthrough_test.py`); it is run by
`./zx selftest`. DevBench: `/arcade` shows **Watch walkthrough** on every game that has a script (boots it, plays it with caption
overlay, then hands over); `POST /api/walkthrough/{game}/play`; MCP `walkthrough_list`, `walkthrough_play`.

## Status

Done and verified (real emulator): **asm48** (`WALKTHROUGH.md`, script, hashes, screenshots, GIF, replay test
pass twice and are identical) and the UI button (Playwright test with a throwaway game).

**Scope: one recorded walkthrough (asm48).** Per-game walkthroughs for the other arcade games are tracked in RETROKIT-28.
Doing one is mechanical: `./zx build g && ./zx walkthrough g --scaffold`, edit the captions/inputs,
`./zx walkthrough g --record`, commit. No hashes or inputs are invented.

Batch helpers: `./zx walkthrough --all --scaffold` writes skeletons for every arcade game (never overwrites; they
have no hashes, so commit them only after `--record`), `--all --record` runs one subprocess per arcade game and `--all --check` one per game that has a
`walkthrough.inputs`, and both print a PASS/FAIL table. `tests/unit/test_walkthrough_coverage.py` covers exactly the games
that have a walkthrough, so recording a new game adds it automatically.
