# SDK

| | |
|---|---|
| `project.mk` | shared make rules; a project `Makefile` sets `NAME`, `TARGET` (`zx` = 48K/128K `.tap`, `zxn` = Next `.nex`) and includes it. `ASSEMBLER := sjasmplus` for pure assembly; `OUTPUT := bin` (Next) for plain code to load from BASIC and run with USR (projects/arcade). Options are listed at the top of the file. |
| `include/zxlog.h`, `src/zxlog.c`, `src/zxlog_s.asm` | `zx_log(fmt, ...)`, `zx_log_s(s)`, `zx_log_c(c)`: debug log to the harness (ZXI port), a no-op elsewhere |
| `include/zxlog.inc` | `ZXLOG "text\n"` macro for sjasmplus |
| `include/zxtext.h`, `src/zxtext.c` | `zx_print_at(col, row, s)`, `zx_attr_at(col, row, len, attr)`: text with the ROM font, no terminal driver needed |
| `include/sdfile.h`, `src/next/sdfile.c` | Next, from NextZXOS: files on the SD card through esxDOS: `sd_load`, `sd_save`, `sd_load_l2w` (a column-major picture straight into Layer 2 320 x 256). Tested by projects/arcade |
| `include/listui.h`, `src/next/listui.c` | Next: a scrolling list on Layer 2 320 x 256 (ROM font, selection bar, right-aligned tags, scroll marks); projects/arcade |
| `template/` | what `./zx new <name> [--next]` copies: main loop, keyboard + Kempston input, logging, `test.py` |


## Tools

| | |
|---|---|
| `tools/mod2ay.py` | ProTracker MOD -> a `modplay` song: channel routing, instruments, pitch from each sample's waveform (`--help`) |
| `tools/nextpic.py` | pictures -> Layer 2 banks (320 or 256 mode) + the `BANK_n` asm + a palette, sprite sheets -> patterns (16x16 or 32x32 quads); also a Python module (`rgb9`, `l2_bytes`, `write_banks`, `quad_patterns`; for pictures made in Python: `quantize`, `nearest`, `piece` / `rle_columns` (column RLE), `group_patterns`; boing_pinball's and spectral_keep's gen_gfx.py use it) |
| `tools/aystream.py` | AY register streams for `aystream.h`: an `Ay` you set tones/noise on frame by frame, `encode` keeps only the changes and runs of quiet frames |
| `tools/l2ring.py` | big pictures for `l2ring.h`: `encode(idx, palette, void, ox, oy)` (palette indices run-length coded by column and by row, a directory of both, 8K pages), `decode` (both views back, for tests), `screen(idx, void, x, y)` (what the screen shows) |
| `tools/gridpack.py` | many tile grids of one size (levels) with tile ids < 16 -> one set for `gridpack.h`: a binary arithmetic coder with fixed probabilities chosen by each tile's neighbours (before, above), shared by all grids; reads a `levelpack.py` level file; `pack` / `unpack` (the reference decoder) / `c_source` as a module. Bullion Dash's 150 levels: 33.6 KB of nibbles -> 7.9 KB (zxrle: ~20 KB) |
| `tools/levelpack.py` | ASCII rooms (a `size`, a `legend` of character -> tile id, `room NAME` + rows) -> zxrle-packed C maps, names and a header for `tmap_load`; `parse` / `pack_rooms` as a module (`--help`) |
| `tools/zxrle.py` | `pack` / `unpack` for `zxrle.h` (PackBits-style runs and literals) |
| `tools/texview.py` | views for `texview.h`: `Stream` (rows of (u, v, shade) records in 8K pages), `from_pixels` (a convex shape's pixels in any order), `model` (what `tv_draw` writes, for tests) |
| `tools/runimg.py` | `encode` / `decode` for `l2wrun.h`: column runs of pen offsets (shapes drawn on the host for every view, e.g. Stack Tower's 3D bricks) |
| `tools/l2pic.py` | `pack` (and `unpack_column` for tests) for `l2pic.h`: columns of a wide picture as column RLE in 8K pages, plus its index |
| `tools/fatimg.py` | SD card images: read a FAT12/16 image (with or without an MBR) into a tree, change it (`drop`, `put`), write a FAT16 image with an MBR (8.3 + long names, reproducible); `ls` / `cat` from the command line |
| `tools/nextbasic.py` | text -> tokenised (Next)BASIC (as NextZXOS stores it, dot commands kept as text), +3DOS headers for programs and code (`plus3dos_basic`, `plus3dos_code`) |
| `tools/test_tools.py` | their tests (`./zx selftest` runs them) |

## Game layer

Linked from `build/zxsdk.lib`: a program only carries the modules it calls
(one object per file, so files are split where a game might want only
part). Tests: `projects/sdktest` (48K/128K), `projects/nextruntest` (`l2wrun`, `dma_copy_pages`, `sprtext`), `projects/sdktest48gfx` (the 48K drawing modules and fixmath's sin14 / muls / rot2d, checked pixel by pixel), `projects/sdktestnext`, `projects/nextlibtest`, `projects/splittest` (split screens, two-player input), `projects/scrolltest` (l2scroll), `projects/l2pictest` (`l2pic`), `projects/geomtest` (polygons, bands, projection) and `projects/texviewtest` (texview), `projects/ringtest` (l2ring).

"core" is the shared Z80 CPU core, [retro-cores/z80](vendor/retro-cores/z80/README.md) (geekychris/retro-cores, which started as these modules), vendored at `sdk/vendor/retro-cores` with git subtree: no network fetch at build time. `project.mk` compiles its `src/` into `zxsdk.lib` with `sdk/src` in one file-name order (the library's object order from before, so every game's binary is unchanged) and puts its `include/` on the path; `zxgame.h` includes its `fix88.h`, `rnd.h`, `inputmap.h` and `hiscore.h`. Host builds that include `zxgame.h` or `fixmath.h` need `-I sdk/vendor/retro-cores/z80/include` too. New core version: `git subtree pull --prefix sdk/vendor/retro-cores https://github.com/geekychris/retro-cores.git main --squash`, then `./zx selftest`; the core's own tests: `make -C sdk/vendor/retro-cores/z80/tests Z80_IMAGE=zx-dev-toolchain:2`.

| header | module (src/) | what |
|---|---|---|
| `zxgame.h` | core: `fix88.c`, `fix88_tab.c` | 8.8 fixed point, sin/cos table, atan2, isqrt16 |
| | core: `rnd.c` | xorshift16 random numbers (deterministic) |
| | `frame.c`, `frame_isr.asm` | IM 2 frame timer, `frame_wait()` returns the frames passed (fixed-timestep loops), `frame_hook` |
| | `frame_exit.c` | `frame_exit()`: back to IM 1 (I = 0x3F) before code returns to BASIC |
| | `input.c`, `input_isr.asm` | keys (QAOP, cursor, Sinclair 1/2) + Kempston -> `IN_*` bits; presses latched in the interrupt (`input_latch`); `input_letter_pressed()` for typing |
| | `input_fast.c` | `input_fast()`: optional table decode of the keys (same bits, ~9,000 T-states less a read, ~300 bytes) |
| | `beep.asm`, `sound.c`, `ay_notes.c` | beeper effects; AY tone/noise, decaying effects, a small note-list music player |
| | `gfx48.c`, `spr_blit.asm` | 48K screen: row table, pre-shifted sprites (xor/or/clear/store), rects, tiles, attributes, big text, numbers |
| | core: `hiscore.c` (names: `include/hiscore_cfg.h`) | high-score table, the initials editor (`hs_edit_*`, any screen) |
| | `hiscore48.c` | the table and the initials screen on the 48K screen (`hs_draw`, `hs_enter`) |
| | `text_xor.c` | `text_xor`: ROM-font text XORed onto any pixel line (8x8 or 8x16), for HUDs over XOR graphics |
| `line48.h` | `line48.asm`, `line48.c` | 48K lines in asm: eight octant Bresenham loops (~80 T-states a pixel), XOR / OR / CLEAR, `line_draw`, `line_clip` (int16, clipped), `line_poly` (wraps around the screen: x mod 256, y mod 192), `plot_list`; compiled polygons (`poly_compile` / `poly_draw`, ~200 T-states an edge less) and an XOR display list (`poly_sync`: redraw only what moved). Row table at 0xF200-0xF3FF |
| `vec48.h` | `vec48.c` | vector shapes for line48: `vec_rotate`, `vec_scale`, rotation tables (`vec_rot_table`, compiled: `vec_poly_table`) |
| `hit48.h` | `hit48.asm`, `hit48.c` | circle collisions in asm: `hit_first(x, y, r, list, n)` against a list of {x, y, r, id} (16-bit coordinates) |
| `sprclip.h` | `sprclip.asm` | 48K: XOR a pre-shifted sprite at a signed x, clipped at both edges and the bottom (objects that wrap or slide off the left); ~2300 T-states for 16 x 16; `asm_sprc_xor` for assembly callers |
| `modplay.h` | `modplay.c` | plays a MOD converted by `tools/mod2ay.py`: four channels routed to TurboSound chips, tone / noise / kick instruments; leaves free channels to `ay_sfx` |
| `fixmath.h` (core) | core: `fixmath.asm`, `fixmath_isqrt.asm`, `fixmath.c` | 16-bit fixed point for physics: `mul16` (16x16 -> 32, MUL on the Z80N), `mulq14`, `mulq8`, `isqrt32`, `isqrt32_fast` (the same, ~3x faster: seed table + one Newton step, in `fixmath_isqrt.asm`), `div_q14`, `muldiv16` (a b / c for 16-bit results, Z80N `MUL`: `next/fixmath_muldiv.asm`, the Next only); inline C on a host compiler for host tests |
| | core: `fixmath_sin14.c`, `fixmath_muls.asm` | `fix_sin14` / `fix_cos14` (Q14 table), `muls` (fast multiply by a small factor, shift-and-add) |
| | core: `rot2d.c`, `rot2d.asm` | `rot2d_set(angle, sx, sy)` + `rot2d(in, out, n)`: rotate int8 point lists with separate x and y scales, in asm, ~1,000 T-states a point: for shapes rotated every frame (vec48's `vec_rotate` is the start-up, uniform-scale one) |
| `bitline.h` | `bitline.asm`, `bitline.c` | lines into any 1-bit bitmap through a row-address table (the screen, or an off-screen buffer such as a ship image), clipped to a box, no wrap-around; `bl_poly` draws each vertex once in XOR; ~45 T-states a pixel inside the box. For screen-only work with wrap-around and compiled polygons use `line48.h` |
| `dots48.h` | `dots48.asm` | XOR lists of points (stars, sparks): XOR the same list again to erase. 60 bytes, no tables (line48's `plot_list` needs its 512-byte row table) |
| `hmap48.h` | `hmap48.c`, `hmap48_fill.asm` | heightmap terrain: surface line, dithered fill below it, cells coloured sky / surface / ground |
| `gauge48.h` | `gauge48.c` | a bar gauge (fuel, energy) on a character row: only the changed pixels redrawn |
| `attrtint.h` | `attrtint.c`, `attrtint_capture.asm` | colour for moving objects: tint the plain (open-sky) cells under them, restore them after; scenery cells keep their colours (a 96-byte bitmap of plain cells) |
| `zxgame.h` | `spr16.asm` | `spr16_shift`: one of `spr_preshift`'s 8 copies of a 16-pixel sprite, made when needed (~120 T-states a line): a sprite that changes shape and position every frame keeps 2 x 3 x h bytes instead of 8 x 3 x h a frame of animation (Jump Quest; tested by projects/sdktestroom) |
| `zxgame.h` | `spr32.asm` | `spr32_shift`: shift a 32-pixel-wide image into place (draw once, blit anywhere without 8 pre-shifted copies) |
| `fix16.h` | `fix16.c`, `fix16.asm`, `fix16_tab.c`, `next/fix16_sin.asm` | the amiga3d engine's 16.16 fixed point bit for bit (`fmul`, `fdiv` in Z80N asm, `a3_sin`/`a3_cos` in two MULs on the Next, `fhypot`, `fsqrt`, `a3_sin`, `a3_angle`): amiga3d games' rules ported unchanged (Marble Tilt's whole-game hash matches its tests); `fmul` takes one to four 16 x 16 products by its operands' sizes (none for 0 or exactly 1.0); `fix16_model.h` + `tools/test_fix16.c` check the asm's steps on the host; test: `projects/fix16test` (also `a3_sin`/`a3_cos` at all 65536 angles) |
| | `fix16_atan.c`, `fix16_hyp3.c`, `fix16_exp.c` | the engine's `fatan2`, `fasin`, `a3_atan2`, `a3_atan_ratio` (arc tangents), `fhypot3` (a 3-D length) and `fexp_neg` (e^-x), bit for bit, each in its own file (Lander 3D links them into a code page); test: `projects/fix16test` |
| `vec3.h` | `vec3.asm`, `vec3.c` | Q14 3-vectors with exact 32-bit products: `v3_dot`, `v3_cross`, `v3_scale`, `v3_mat`, `v3_norm` (the usual fixed-point normalise, bit for bit), C twins on the host (Planet Chomp's rules match the original's 32-bit code with them) |
| `font5.h` | `font5.c` | a 5x7 font for drawing text yourself (Layer 2, a dot-matrix display), `font5_width` |
| `zxbank.h` | `next/zxbank.asm`, `project.mk` | banked builds on the Next: `BANKED := file.c:N` / `BANKED_BSS := file.c:N` in a project Makefile (before the include) put a file's code, constants and data, or its uninitialised tables, in 16K bank N linked at 0x0000 (CRT_ORG_BANK_N from project.mk, no zpragma lines); `bank_call(bank, fn, arg)` (a resident trampoline: maps the bank in slots 0-1, calls, puts back what was there, so one bank can call another through it), `BANK_MAP(n)` / `BANK_ROM()`, `bank_mapped()`; every link prints a `memory:` line per part (resident, each bank and page). Test: `projects/banktest` |
| `nextgfx.h` | `next/nextgfx.c` | Next: 28 MHz, Next registers, hardware sprites (`spr_show_quad` 32x32, patterns from memory pages), palettes (`pal_load`), TurboSound chip select |
| | `next/l2wide.c` | Layer 2 320x256 (`l2w_*`): mode setup, column mapping through any MMU slot, fills, 5x7 text with a dot-matrix option |
| | `next/l2wtext.c` | `l2w_text`: ROM-font text (lower case too) on 320x256, 8 or 6 pixels a character |
| | `next/nextl2.c` | Layer 2 256x192 double buffered: clear (DMA), fill, rect, blit, ROM-font text, `l2_copy_to_back` (a screen kept in other banks, by DMA) |
| | `next/dma_pages.c` | `dma_copy_pages(dst, src, n)`: 8K pages by DMA (e.g. a band of 32-column pages of the 320 mode, a cached part of the screen) |
| | `next/dma.c` | zxnDMA: `dma_copy`, `dma_fill`, whole banks (`dma_copy_banks`, `dma_fill_banks`) at ~2 T-states a byte; `dma_to_port` (memory -> sprite patterns 0x5B, attributes 0x57) |
| | `next/l2text5.c` | `l2_text5`, `l2_text5_center`: the 5x7 font on Layer 2 |
| `l2rle.h` | `next/l2rle.c`, `next/l2rle_blit.asm` | Layer 2 320x256 extras: column-RLE "pieces" (`nextpic.piece`) blitted through a colour table (asm), `l2w_span` (and/or a row: shadows with a half-bright upper palette), `l2w_clear` (DMA), `l2w_plot` |
| `l2wrun.h` | `next/l2wrun.asm` | Layer 2 320 x 256: column-run images (`tools/runimg.py`) drawn as base pen + offset, so one image draws in any colour set laid out alike in the palette; mirrored too (a shape and its mirror image from one picture); ~28 T-states a pixel. For 3D drawn on the host per view (projects/stack_tower) |
| `texview.h` | `next/texview.asm` | a picture drawn through a table made on the host (`tools/texview.py`): for every pixel of a shape, the texel it shows and its shade; pixel = texture[v][u + turn] \| shade, 68 T-states (~80 in ZEsarUX); the texture (256 x 96) read at 0x0000-0x5FFF while Layer 2's write paging (NextReg 0x13: any 16K bank) takes the writes there, so it draws into the back buffer or makes a second texture; clipped on all sides; `tv_or_span` (shadows), `tv_fill` / `tv_copy` (write-only fill, a row copied forwards or backwards through the window: memset reads back what it wrote). Boing Twist's ball. Test: `projects/texviewtest` |
| `l2pic.h` | `next/l2pic.c`, `next/l2pic_rle.asm` | Layer 2 320 x 256: a picture wider than the screen (column RLE in banks, `tools/l2pic.py`) scrolled sideways: Layer 2 is a ring of the 320 columns in view, the ones coming into view are copied in (24 T-states a pixel inside a run), the hardware X scroll shows it; rows above a given one untouched (a HUD under a copper split). For RJ's Birthday Bash's 1920-pixel house |
| `sprtext.h` | `next/sprtext.c` | big text from hardware sprites: the 5x7 font made into patterns at start-up (with a shadow), one sprite a character, zoomed x2-x8: words over a double-buffered Layer 2 that never need erasing |
| `nextspr.h` | `next/nextspr.c` | sprite groups: cols x rows 16x16 patterns uploaded by DMA, shown as one object (`sprg_show_ex`: hardware zoom, palette offset; `sprg_hide`: a range); `sprg_mask_rle` hides the parts behind a Layer 2 piece (isometric occlusion) |
| `nextcopper.h` | `next/nextcopper.c` | copper lists (`copper_wait`, `copper_move`, `copper_end` (sent by DMA), `copper_stop` / `copper_run`): per-line register writes, e.g. palette switches and gradients. The copper restarts at the vertical blank, line 248 |
| `nexttile.h` | `next/nexttile.c` | the tilemap as a 40x32 text/HUD layer over everything: 1-bit fonts -> 4-bit tiles, glyphs at 1-4x with a drop shadow (`tm_glyphnx`, `tm_glyph2x`), print / fill, a palette offset per cell |
| `palfx.h` | `next/palfx.c` | palettes loaded with an effect (`palfx_load_fx`: c * mul / 8 + add, i.e. darken, half-bright copies, flashes, fades), second palettes, `palfx_active`; `palfx_load_bytes` (raw bytes by DMA, for palettes rewritten every frame) |
| `aystream.h` | `next/aystream.c` | TurboSound register-stream player: music and effects made on the host (`tools/aystream.py`), one stream a chip, banked, looping, attenuation (ducking) |
| `input2.h` | `input2.c` | input for two players: each reads only their own key sets (QAOP, WASD, IJKL, cursor), Sinclair 1/2 and Kempston 1/2 (`in2_scan` once a frame, `in2_update(&pad)`: held + pressed); `input2_latch.c`: `in2_sample` on the frame interrupt + `in2_scan_latched`, so a tap between slow frames still counts; 48K and Next |
| `l2scroll.h` | `next/l2scroll.c` | horizontal scrolling and parallax on Layer 2's 320 x 256 mode: bands of rows, each with its own X scroll (NextReg 0x16/0x71, set by the copper at the band's top row; rows in no band get 0), over a world of any width or one that wraps (`l2s_band_wrap`); each band is a ring of 320 columns and a move draws only the columns coming into view, through a column-fill callback (`l2s_band`, `l2s_goto`, `l2s_move`, `l2s_redraw`, `l2s_col`, `l2s_copper`). Test: `projects/scrolltest` |
| `l2ring.h` | `next/l2ring.c`, `next/l2ring.asm` | a picture much bigger than the screen on Layer 2 320 x 256, scrolled any way at once: Layer 2 holds the part on screen as a ring (x mod 320, y mod 256) shown by the hardware scroll, and `lr_goto(x, y)` draws only the columns (~4,000 T-states) and rows (~9,000) that came into view, from the picture's runs down its columns and along its rows in 8K pages (`tools/l2ring.py`); off the picture is its void colour. Rolling Steel's courses (up to 2160 x 1020). Test: `projects/ringtest` |
| `colring.h` | `colring.c` | the ring under l2scroll, for any layer: n columns over a world (optional wrap), `cr_goto` / `cr_move` call fill(ring column, world column) for each column that comes into view, `cr_col` finds a world column's ring column. For a tilemap: mind the seam at sub-tile offsets (header) |
| `nextsplit.h` | `next/nextsplit.c` | split screens with the copper: horizontal panes with their own clip windows (sprites, Layer 2, tilemap) and `split_row` for register moves before a given row; a list can be rebuilt every frame and uploaded in the vertical blank |
| `shadow48.h` | `shadow48.asm`, `shadow48.c` | 48K flicker-free sprites over a static background: a shadow screen at 0x6000 (bitmap + attributes, = screen \| 0x2000), 8-pixel masked sprites shifted at draw time (`spr8_draw`, also into the shadow), restores from it (`spr8_restore`, `spr8_attr_restore`), `spr8_frame` (erase a list where it was, draw it top first ahead of the beam, each sprite colouring its cells) |
| `gridmove.h` (core) | core: `gridmove.c`, `gridmove_s.asm` | maze-chase movement on a tile grid (Dot Chase): 8.8 steps that stop on tile centres, tunnel wrap (`grid_move`, asm; the C is the reference), `grid_choose` (the open neighbour nearest a target, never reversing, ties up/left/down/right), `grid_dist2` |
| `zxrle.h` | `zxrle.c` | run-length unpacking (`rle_unpack`) of data packed by `tools/zxrle.py`: level maps and other data with long runs |
| `tmap.h` | `tmap.c` | one tile map with a row table: `tmap_load` (a `tools/levelpack.py` stream), `TMAP(c, r)`, `tmap_at` (bounds-checked), `tmap_find`, `tmap_count`, `tmap_replace`; builds on the host too |
| `plat.h` | `plat.c`, `plat_kind.asm` | platformer movement against tmap: `plat_move_x` / `plat_move_y` (move X then Y, test the box's corners, snap to the tile edge, gravity, max fall, `on_ground`), `plat_kind_at` / `plat_solid_at`; tile and body size and a solid table are parameters. It is Miner Meteor's original code, snaps included, with the original's later landing fix (feet on the tile they hit; it used to land a tile too high from an unaligned y and bob); builds on the host too |
| `gridpack.h` | `gridpack.c` | `gp_unpack(&set, i, out)`: grid i of a `tools/gridpack.py` set, row-major (~0.1 s for 28 x 16). Tests: projects/sdktestgrid |
| `gridbfs.h` | `gridbfs.c`, `gridbfs_run.asm` | chasers' pathfinding: per-cell flags (which ways a cell can be left, whether it can be entered), `gb_target`, `gb_step(x, y)` = the first step of a shortest path, the same one a BFS from (x, y) trying L R U D takes; one distance field from the target, grown only as far as a query needs, kept while nothing changes, "no path" answers carried over when the target moves (asm loop ~300 T-states a cell, 256-byte page queue). Bullion Dash's guards. Tests: projects/sdktestgrid |
| `cellspr48.h` | `cellspr48.c`, `cellspr48_spr.asm`, `cellspr48_out.asm`, `cellspr48_ref.asm`, `cellspr48_scroll.c`, `cellspr48_shift.asm`, `cellspr48_tiles.asm` | 48K tile room + sprites composed per character cell (tile, then each sprite ORed in from a pre-shifted copy, written once: no flicker; a sprite inks the cells it covers). `cs_update` redraws only the cells that changed (moved sprites, `cs_set`, `cs_mark`); `cs_refresh` rewrites a few lines of animated tiles (belts) without a compose. Scrolling and jumping views: `cs_scroll` (character strips: cells that already show the right tile are left, rows with few changes get those cells redrawn, busy rows are moved; optional `cs_scroll_same` row hints), `cs_wipe_sprites` + `cs_put_tile` (tiles straight to the screen, no composing). `CS_MAX_SPR` sprites (8; a project can set more with `-DCS_MAX_SPR=n`). Tests: projects/sdktestroom. Jump Quest uses the jumps (a 2-column `cs_scroll` step of its busy 32 x 23 view cost ~130,000 T-states). |
| `l2poly.h` | `next/l2poly.asm`, `next/l2poly_c.c` | filled convex polygons (any winding, 16-bit coordinates, clipped), spans, rectangles (whole rows by one DMA a page) and *bands* on the 256 x 192 Layer 2 back buffer, in Z80N asm: edges step in 16.8 with slopes from a reciprocal table and MUL; short spans by an unrolled store, long ones by the zxnDMA. A band fills many strips that share their top and bottom rows (a road's cross-section between two depths) in one row loop. ScAIry Fun draws its road with it. Other asm can fill a row with `l2p_fill` (B = y, DE..HL, colour in `l2p_col`), keeping its page mapping (Drone Courier's fast path for polygons wholly on the screen). Test: `projects/geomtest` |
| `l2double.h` | `next/l2double.c` | a 3D view drawn 96 rows high shown 192: `l2dbl_copper()` puts the copper moves of Layer 2's Y scroll (one every other line) into the list being built, so every row shows twice (half the rows to fill). Test: `projects/drone_courier` (its screen's line pairs) |
| `a3cam.h` | `a3cam.c` | the amiga3d engine's whole-unit camera (`cam_view`, `cam_setup`, `cam_xform`, `cam_project`, `cam_horizon`) and its `a3_hash`, bit for bit, on fix16.h (its arc tangents: `a3_atan2` in fix16_atan.c). Canyon Rail's rules; test: projects/canyon_rail's tools/check_trace.sh |
| `persp.h` | `next/persp.asm`, `next/persp.c` | perspective for pseudo-3D: `persp_scale(z)` = fov x 4096 / z (one division a depth, 16 rounds), then `persp_mul`, `persp_x1/y1`, `persp_xs`, `persp_xy` (a MUL a coordinate, clamped for l2poly); inline C on a host compiler. Test: `projects/geomtest` |
| `l2wpoly.h` | `next/l2wpoly.c` | convex polygons and rectangles on 320x256 column-major planes (Layer 2 or a copy in other pages) as vertical spans (DMA for long ones), clipped, optionally writing a depth key per pixel into a depth plane; plane-to-plane copies and fills; through any two MMU slots (`l2wp_slots`) |
| `nextsprl.h` | `next/nextsprl.c` | the frame's sprites as one list of 16x16 4-bit patterns (128 slots) with palette offsets, sent by DMA, leftovers hidden, `spl_scale` (hardware zoom), `spl_first`; `spl_zmask` (`nextsprl_z.c`) cuts a pattern where `l2wpoly`'s depth plane is nearer (sprites behind Layer 2 geometry) |
| `l2line.h` | `next/l2line.asm`, `next/l2line.c` | Layer 2 256x192 back buffer: lines (Bresenham in Z80N asm, ~30 T-states a pixel), int16 ends clipped to the screen (`l2l_ybot` for a shorter view), its own MMU slot 3 mapping (works inside `l2p_begin`/`l2p_end`); test: `projects/geomtest` (pixel-exact against a Python model) |
| `tmtext.h` | `next/tmtext.c` | text on the tilemap in slots rewritten only when they change (`tmt_say`), big letters 2-4x made on first use from the same font into a tile pool, `tmt_num`; for HUDs, titles and menus over Layer 2 (test: projects/texttest) |
| `isosort.h` | `isosort.c` | isometric draw order for boxes (separating axis + depth key, then a depth-first sort); `iso_behind` for "is this scenery in front of the sprite" |

`zxlog` and `zxtext` are linked into every z88dk project.

## Toolchain

`bin/zx-make` runs `make` in the `zx-dev-toolchain:2` image (official
`z88dk/z88dk:sha-a12bc07` image, pinned by digest, plus sjasmplus 1.24.0; native arm64/amd64).
A build records the toolchain's versions in `build/toolchain.id` and throws its objects, library
and outputs away when they change (make's timestamps don't see a new compiler). The
repo is mounted at `/work`, so `ZX_SDK` is `/work/sdk` inside the container.
Projects outside the repo work too (mounted at `/project`; keep
`ZX_SDK ?= ...` in their Makefile).

C builds use z88dk's newlib with zsdcc: `zcc +zx|+zxn -clib=sdcc_ix -SO3`,
one object per source file, linked with `-startup=31` (no terminal; set
`STARTUP=0` for a printf terminal) at `ORG=32768`, with a map file
(`-m`). Why `sdcc_ix`: it keeps IY free, which the ROM's IM 1 interrupt
handler needs, so `intrinsic_ei()` + `intrinsic_halt()` gives a 50 Hz loop.

Useful z88dk headers: `<arch/zx.h>` (screen addresses, `zx_cls`,
`zx_border`, colours), `<arch/zxn.h>` on the Next (includes `arch/zx.h`; Next
registers `ZXN_WRITE_REG/ZXN_READ_REG`, MMU), `<input.h>` (`in_inkey`,
`in_key_pressed(IN_KEY_SCANCODE_x)`, `in_stick_kempston`), `<intrinsic.h>`
(`intrinsic_ei/di/halt`), `<z80.h>` (`z80_outp/inp`). Docs:
<https://github.com/z88dk/z88dk/wiki>. Don't include both `arch/zx.h` and
`arch/zxn.h` (conflicting declarations).
