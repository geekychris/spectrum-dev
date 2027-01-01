#!/bin/sh
# The port's rules against the original's, on the host (host_check.c): the
# port on fix16 (64-bit), the port on fix16's Z80 C, and the original on the
# amiga3d engine must print the same lines.
set -e
cd "$(dirname "$0")"
T=${TMPDIR:-/tmp}/ridge_runner_check.$$
mkdir -p "$T"
SDK=../../../sdk
printf '#include <stdint.h>\nuint32_t mulu16(uint16_t a, uint16_t b) { return (uint32_t)a * b; }\n' > "$T/mulu16.c"
cc -O2 -I../src -Iorig -I$SDK/include -I$SDK/vendor/retro-cores/z80/include host_check.c ../src/rr_core.c ../src/rr_ground.c $SDK/src/fix16.c $SDK/src/fix16_tab.c \
   $SDK/src/fix16_atan.c -o "$T/port"
cc -O2 -DFIX16_Z80_C -I../src -Iorig -I$SDK/include -I$SDK/vendor/retro-cores/z80/include host_check.c ../src/rr_core.c ../src/rr_ground.c $SDK/src/fix16.c \
   $SDK/src/fix16_tab.c $SDK/src/fix16_atan.c "$T/mulu16.c" -o "$T/port_z80"
cc -O2 -Iorig -Iorig/amiga3d host_check.c orig/rr_core.c orig/amiga3d/a3d_math.c orig/amiga3d/a3d_fix.c -o "$T/orig"
"$T/port" > "$T/port.txt"
"$T/port_z80" > "$T/port_z80.txt"
"$T/orig" > "$T/orig.txt"
cat "$T/port.txt"
if cmp -s "$T/port.txt" "$T/orig.txt" && cmp -s "$T/port_z80.txt" "$T/orig.txt" && grep -q matches "$T/port.txt"; then
    echo "PASS: the port's rules give the original's hashes"; rm -rf "$T"
else
    echo "FAIL: hashes differ"; diff "$T/orig.txt" "$T/port_z80.txt" || true; rm -rf "$T"; exit 1
fi
