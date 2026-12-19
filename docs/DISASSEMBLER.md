# Disassembler (RETROKIT-10)

Page `/disasm`, REST `/api/disasm/*`, MCP `disasm_range`, `disasm_xrefs`, `disasm_annotate`, `disasm_export`,
`disasm_coverage`. `disasm.py` is a pure recursive decoder (Z80 + Z80N): it separates code from data by walking
from entry points and symbols (speculative walks from symbol heads are kept only if every path ends cleanly),
finds text runs (<= 64 bytes, >= 3 distinct chars), builds xrefs and exports sjasmplus source.

## Sources (`loaders.py`)

`.sna` (48K/128K), `.tap` CODE blocks, `.nex` (banks 5/2/0 view, Z80N), raw `.bin` with `load=ADDR`, a project's build
(`project=`), or the live emulator memory. Symbols come from `.map`/`.sld`/`.sym`. Paths are confined to the repo.
The page can upload an image (`POST /api/disasm/upload`, into `build/disasm-uploads/`).

## Annotations

Labels and comments are saved next to the image (`<image>.disasm.json`), keyed by the image's sha1, so they follow
the bytes, not the name. `disasm_export` honours them.

## Coverage trace (`zxh-cov`)

`emulator/ext/zxh.c` has `zxh-cov on|off|clear|status|dump|ring [N]`: a 64K executed-address bitmap plus a ring of the last
4096 PCs, fed from the input poll. The `coverage` session command (capture/start/stop/take/clear/status) marks traced rows
in the listing and adds indirect-jump edges. **Rebuild the emulator (`scripts/build-emulator.sh`) to get it**; without it
the command falls back to cpu-step sampling and says `trace_quality: sampled`.

## Round-trip test

`tests/test_disasm_roundtrip.py`: build with sjasmplus, disassemble, export, reassemble: byte-identical for the
`dbasm` fixture and `asm48` (43007 bytes each). hello48, sdktestnext and dbtest are skipped when z88dk builds are absent
(none were available here, so those three are **not verified**).

## Limits

Data that looks like code is only caught when no path reaches it; computed jumps need coverage to be seen; a `defm`/`db`
line is capped at 128 bytes (an sjasmplus limit) so long text is split.

## Where files are written (security)

`disasm_export(path=...)` (session command and MCP tool) writes only under the repo's `build/` directory: `path`
is relative to it, absolute paths, `..` escapes and symlinks leaving `build/` are refused. Annotations are only
written to `projects/<project>/disasm.json`; a project name is a single path component (no `/`, no leading `.`),
checked for live sessions too. `GET /api/disasm/export` returns the text and writes nothing.
