; helper.asm - a small asm module for the debugger test: uint8_t helper_scale(uint8_t) __z88dk_fastcall
; (the argument and the result are in L): returns 3 * v.
        SECTION code_user
        PUBLIC _helper_scale

_helper_scale:
        ld a,l
        add a,a
        add a,l
        ld l,a
        ret
