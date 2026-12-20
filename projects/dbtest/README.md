# dbtest

The small program the DevBench debugger is tested against (`docs/DEBUGGER.md`): a recursive `fib()`, a
`counter` global, a C-to-asm call (`helper_scale` in `src/helper.asm`), a border that follows the counter
and `zx_log` lines. It builds with `-O0 -debug`, so `build/dbtest.map` has C line symbols
(`__C_LINE_*`) and the page at `/debug?project=dbtest` shows and steps `src/main.c`.

    ./zx build dbtest
    ./zx test dbtest
    ./zx devbench     # then open /debug?project=dbtest&ready=dbtest:%20ready, Attach

The emulator tests (`tools/zxdev/tests/test_debugger.py`, `tests/ui/`) use `tools/zxdev/tests/fixtures/dbasm.asm`,
the same program in sjasmplus assembly, so they need no Docker/z88dk beyond sjasmplus.
