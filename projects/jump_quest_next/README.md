# Jump Quest Next

RJ and Dale's platformer (amiga_mcp/examples/jump_quest) on the Spectrum Next. The logic, levels, tune and demo
routes are the 48K [Jump Quest](../jump_quest/README.md)'s, shared line for line. This project is the Next front end:
the tilemap is the original's 320 x 256 screen, scrolled in hardware, with hardware sprites in the original's 16
colours and the tune on the AY.

Controls: O/P walk, Q or SPACE jump (UP jumps too); Sinclair and Kempston joysticks. On the title: UP/DOWN chooses
the players, LEFT/RIGHT chooses RJ or Dale, FIRE starts. BREAK gives up a game. Left alone, the title plays the demo.

Memory (`BANKED` in the Makefile, `sdk/include/zxbank.h`): the logic is in 16K bank 16 at 0x0000, mapped for good
once the ROM font is copied. The pictures are in bank 17, mapped only while they are uploaded.

Test: `./zx test jump_quest_next`. Walkthrough: [WALKTHROUGH.md](WALKTHROUGH.md).
