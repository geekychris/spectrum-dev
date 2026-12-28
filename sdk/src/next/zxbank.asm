; zxbank.asm - the resident trampoline for banked code (sdk/include/zxbank.h)
;
;   uint16_t bank_call(uint16_t bank, void *fn, uint16_t arg)
;   uint16_t bank_mapped(void)
;
; sdcc calling convention (arguments on the stack, caller pops, result in HL).
; IX (sdcc_ix's frame pointer) is not touched. Nothing here writes a Next
; register from the interrupt; the interrupt doesn't select one either.

    SECTION code_user

    PUBLIC _bank_call
    PUBLIC _bank_mapped

; DE = MMU0 (D) and MMU1 (E); BC, A changed
read_mmu:
    ld bc,0x243B
    ld a,0x50
    out (c),a
    inc b
    in d,(c)
    dec b
    inc a
    out (c),a
    inc b
    in e,(c)
    ret

_bank_mapped:
    call read_mmu
    ex de,hl
    ret

_bank_call:
    call read_mmu
    push de                 ; the mapping to put back
    ld hl,4
    add hl,sp               ; sp+0 saved, +2 return, +4 bank, +6 fn, +8 arg
    ld a,(hl)
    add a,a                 ; 8K page = 2 * bank
    nextreg 0x50,a
    inc a
    nextreg 0x51,a
    inc hl
    inc hl
    ld e,(hl)
    inc hl
    ld d,(hl)               ; DE = fn
    inc hl
    ld a,(hl)
    inc hl
    ld h,(hl)
    ld l,a                  ; HL = arg
    push hl                 ; fn's argument
    ex de,hl
    call jp_hl
    pop de                  ; fn's argument (HL = fn's result)
    pop de                  ; the old mapping
    ld a,d
    nextreg 0x50,a
    ld a,e
    nextreg 0x51,a
    ret

jp_hl:
    jp (hl)
