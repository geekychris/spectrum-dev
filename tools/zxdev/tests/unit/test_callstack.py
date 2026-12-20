from zxdev.callstack import build_callstack, ix_frames

# main @8000: CALL fib (8004..8006), return 8007; fib @8020: CALL fib at 8024, return 8027
MEM = {0x8004: 0xCD, 0x8005: 0x20, 0x8006: 0x80, 0x8024: 0xCD, 0x8025: 0x20, 0x8026: 0x80,
       0x8010: 0xCF}  # RST 8 at 8010


def mem_with(words: dict):
    m = dict(MEM)
    for a, w in words.items():
        m[a], m[a + 1] = w & 0xFF, w >> 8
    return lambda a: m.get(a & 0xFFFF, 0)


def fn_of(a):
    return "_main" if 0x8000 <= a < 0x8020 else "_fib" if 0x8020 <= a < 0x8040 else None


def name_of(a):
    return fn_of(a)


def test_frames_skip_pushed_data():
    # SP: [0xBEEF data][ret into fib 8027][data 0x1234][ret into main 8007]
    r = mem_with({0xFF00: 0xBEEF, 0xFF02: 0x8027, 0xFF04: 0x1234, 0xFF06: 0x8007})
    out = build_callstack({"PC": 0x8030, "SP": 0xFF00}, r, name_of, fn_of)
    assert out[0] == {"pc": 0x8030, "symbol": "_fib"}
    assert [f["call"] for f in out[1:]] == [0x8024, 0x8004]
    assert [f["symbol"] for f in out[1:]] == ["_fib", "_main"]
    assert out[1]["sp"] == 0xFF02


def test_rst():
    r = mem_with({0xFF00: 0x8011})
    out = build_callstack({"PC": 0x8030, "SP": 0xFF00}, r, name_of, None)
    assert out[1]["call"] == 0x8010


def test_wrong_function_rejected():
    # a return word after a CALL into _fib, but frame 0 runs in _main => data
    r = mem_with({0xFF00: 0x8027})
    out = build_callstack({"PC": 0x8002, "SP": 0xFF00}, r, name_of, fn_of)
    assert len(out) == 1


def test_ix_chain():
    r = mem_with({0xE000: 0xE010, 0xE002: 0x8027, 0xE010: 0, 0xE012: 0x8007})
    fr = ix_frames(0xE000, r, name_of)
    assert [f["call"] for f in fr] == [0x8024, 0x8004]
