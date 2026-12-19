# Disassembler (RETROKIT-10, part 2)

Adapted from the c64_dev disassembler design for the Z80 and Z80N.

* `z80tables.py` - table-driven decoder: base, CB, ED, DD/FD, DDCB/FDCB, and the Z80N ED opcodes
  (`z80n=True` only; default on for Next sessions). Undocumented forms (IXH/IXL, `sll`, ED NOPs, DDCB register
  copies, a DD/FD prefix that changes nothing) come back as `db`, so listings re-assemble byte-identically.
* `disasm.py` - `analyze(image, entries, trace, ann, symbols, z80n)`: recursive-descent discovery from entries,
  RST vectors and map symbols. Precedence: manual region > execution trace > static > data. Data is split at
  labels/xref targets into `defm` text runs, `dw` (manual `word` regions) and `db`. Xrefs: `call jp jr read
  write ptr dyn-call dyn-jump`. Names: annotation > map label > `L_XXXX`; 48K ROM entry points get `ROM_*`
  `EQU`s. `export_sjasmplus` emits `DEVICE ZXSPECTRUM48|ZXSPECTRUMNEXT`, `ORG` per range, labels, `db/dw/defm`.
* `annotations.py` - `projects/<p>/disasm.json` (version 1), keyed by the image sha1, so a rebuild never picks
  up stale labels. Labels are validated (identifier, not a register/mnemonic, unique).
* Session/MCP: `disasm_range`, `disasm_xrefs`, `disasm_annotate`, `disasm_export` over **live memory** (64K CPU view).

## Testing

`tests/unit/test_z80tables.py`, `test_disasm.py`, `test_disasm_export.py` (runs in CI): length tables,
golden listings, and an inverse encoder that rebuilds every decoded instruction's bytes from its operands.
The sjasmplus round trip of real builds (needs Docker) is **not yet written**.

## Not yet done

`zxh-cov` execution-trace capture in the emulator patch (until then `trace=` is only fed by callers),
`/disasm` page, file sources (`.tap/.sna/.z80/.nex`), `/api/disasm/*` routes, sjasmplus round-trip test.
