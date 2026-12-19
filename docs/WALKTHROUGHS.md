# Game walkthroughs (RETROKIT-10, part 3)

Follows c64_dev PR #5: per game `WALKTHROUGH.md` + `walkthrough.inputs` + a replay test, each emulator check in
its own subprocess (ZEsarUX ports collide).

`walkthrough.inputs` is JSON lines, frames counted since load (format in `zxdev/walkthrough.py`):

    {"frame": 30, "action": "press", "keys": "ENTER", "caption": "Start the game"}
    {"frame": 400, "checkpoint": "level1", "screen_hash": "<md5>"}

Landed: parser, `play()` against any emulator-like object, `list_games`, session commands `walkthrough_list` /
`walkthrough(game, action=captions|play)`, MCP `walkthrough_list` / `walkthrough_play`, REST `GET
/api/walkthroughs`, `GET /api/walkthrough/{game}`.

Not yet done: the per-game content (35 games), `./zx walkthrough --record`, the arcade "Watch walkthrough"
button, `POST /api/walkthrough/{game}/play`, per-game replay tests. These need real builds and an emulator.
