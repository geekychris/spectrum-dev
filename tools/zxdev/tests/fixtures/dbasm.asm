; dbasm - assembler fixture for the debugger emulator tests (sjasmplus, 48K).
; fib() is recursive; counter/result are the globals the tests watch.
        DEVICE ZXSPECTRUM48
        INCLUDE "zxlog.inc"
        ORG 0x8000

start:
        di
        ld sp,0xFF00
        im 1
        ei
        ZXLOG "dbtest: ready\n"
main_loop:
        halt                    ; 50 Hz
        ld a,(counter)
        inc a
        ld (counter),a
        and 7
        out (0xFE),a            ; border follows the counter
        ld a,6
        call fib
        ld (result),a
        call helper
        jr main_loop

; fib(a) -> a, preserves bc
fib:
        cp 2
        ret c
        push bc
        ld b,a
        dec a
        call fib
        ld c,a
        ld a,b
        sub 2
        call fib
        add a,c
        pop bc
        ret

helper:
        ld hl,counter
        ld a,(hl)
        ret

counter: db 0
result:  db 0

        SAVESNA "build/dbasm.sna", start
