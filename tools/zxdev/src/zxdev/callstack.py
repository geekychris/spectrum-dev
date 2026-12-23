"""Best-effort call stack from the Z80 stack (and the IX frame chain).

CALL pushes the address after itself, so a stack word ``w`` is a return
address when the instruction ending at ``w`` is CALL nn / CALL cc,nn (3 bytes:
``C4 CC D4 DC E4 EC F4 FC CD``) or RST n (1 byte, ``C7 CF .. FF``). Words that
merely look like one are rejected when the call target is a known function
that is not the one the frame above is running (``fn_of``), and when a known
function's caller would be a CALL outside every known function.

Limits: interrupt frames, tail jumps (JP instead of CALL), pushed data that
happens to follow a CALL, and code running in a different bank than the one
read are not understood. z88dk ``sdcc_ix`` code keeps a frame pointer in IX;
``ix_frames`` follows it as a second, independent source.
"""
from __future__ import annotations

CALLS = {0xCD, 0xC4, 0xCC, 0xD4, 0xDC, 0xE4, 0xEC, 0xF4, 0xFC}


def _call_at(read, ret: int):
    """(call address, target) when a CALL/RST ends at ret, else None"""
    c3 = (ret - 3) & 0xFFFF
    if read(c3) in CALLS:
        return c3, read(c3 + 1) | read(c3 + 2) << 8
    c1 = (ret - 1) & 0xFFFF
    op = read(c1)
    if op & 0xC7 == 0xC7:
        return c1, op & 0x38
    return None


def build_callstack(regs: dict, read, name_of, fn_of=None, items: int = 8, line_of=None,
                    limit: int = 512) -> list[dict]:
    """regs: pc, sp (any case). read(addr)->byte.

    Frame 0 is ``{pc, symbol}``, then one ``{return, call, symbol, sp}`` per
    caller, innermost first (``symbol`` = function containing the call).
    """
    r = {k.lower(): v for k, v in regs.items() if isinstance(v, int)}
    fn_of = fn_of or (lambda a: None)
    pc = r["pc"]
    f0 = {"pc": pc, "symbol": name_of(pc)}
    if line_of and line_of(pc):
        f0["line"] = line_of(pc)
    out = [f0]
    inner = fn_of(pc)
    sp = r["sp"]
    i = 0
    while i < limit and len(out) <= items and sp + i < 0xFFFF:
        a = (sp + i) & 0xFFFF
        w = read(a) | read(a + 1) << 8
        hit = _call_at(read, w)
        if hit:
            call, target = hit
            tf = fn_of(target)
            # a known function is not called from code we know nothing of (the ROM, data): a
            # word straddling the saved IX and a return address looked like a ROM CALL and hid
            # the real caller (dbtest on z88dk sha-a12bc07)
            stray = inner is not None and tf is None and fn_of(call) is None
            if not stray and (inner is None or tf is None or tf == inner or target == pc):
                fr = {"return": w, "call": call, "symbol": name_of(call), "sp": a}
                if line_of and line_of(call):
                    fr["line"] = line_of(call)
                out.append(fr)
                inner = fn_of(call)
                i += 2
                continue
        i += 1
    return out


def ix_frames(ix: int, read, name_of, items: int = 8) -> list[dict]:
    """Follow the sdcc_ix frame chain: [ix] = caller's IX, [ix+2] = return address."""
    out, seen = [], set()
    while ix and ix not in seen and len(out) < items and ix < 0xFFFC:
        seen.add(ix)
        ret = read(ix + 2) | read(ix + 3) << 8
        hit = _call_at(read, ret)
        if not hit:
            break
        out.append({"ix": ix, "return": ret, "call": hit[0], "symbol": name_of(hit[0])})
        nxt = read(ix) | read(ix + 1) << 8
        if nxt <= ix:
            break
        ix = nxt
    return out
