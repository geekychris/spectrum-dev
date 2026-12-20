import pytest

from zxdev.expr import Context, ExprError, evaluate

SYMS = {"_main": 0x8000, "_score": 0x9000}


def ctx(**regs):
    mem = {0x9000: 7, 0x9001: 1, 0x5C00: 0x55}

    def resolve(n):
        for k in (n, "_" + n):
            if k in SYMS:
                return SYMS[k]
        raise KeyError(n)
    base = dict(PC=0x8004, SP=0xFF00, AF=0x0541, BC=0x1234, DE=0, HL=0x9000, IX=0, IY=0)
    base.update(regs)
    return Context(base, lambda a: mem.get(a, 0), resolve)


@pytest.mark.parametrize("e,v", [
    ("1+2*3", 7), ("(1+2)*3", 9), ("$FF", 255), ("0x10 + 1", 17), ("a", 5), ("f", 0x41),
    ("b", 0x12), ("c", 0x34), ("bc", 0x1234), ("hl == _score", 1), ("hl == score", 1),
    ("byte(score)", 7), ("word(score)", 0x107), ("*$5C00", 0x55), ("fc", 1), ("fz", 1),
    ("fs", 0), ("fp", 0), ("a == 5 && fc", 1), ("a != 5 || fz", 1), ("!fc", 0), ("pc >= main", 1),
    ("1 << 4 | 1", 17), ("7 % 4", 3), ("-1 + 2", 1), ("6 & 3 ^ 1", 3), ("sp < $FFFF", 1),
])
def test_eval(e, v):
    assert evaluate(e, ctx()) == v


def test_shadow_regs():
    c = ctx(**{"AF'": 0x1200, "HL'": 0xBEEF})
    assert evaluate("af'", c) == 0x1200
    assert evaluate("hl_ == $BEEF", c) == 1


@pytest.mark.parametrize("bad", ["", "__import__('os')", "1 +", "foo", "(1", "byte(1,2)", "x.y", "1 / 0", "open(1)"])
def test_rejects(bad):
    with pytest.raises(ExprError):
        evaluate(bad, ctx())
