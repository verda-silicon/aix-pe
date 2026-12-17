#!/usr/bin/env python3
"""Deterministic aggregation and rounding for report generators. VERSION 1.0 (docs/161 item 9, docs/168; policy of docs/144 section 2 and of the docs/87 erratum docs/159).

Policy, fixed by this version:
  VALUE     a recorded quantity is the DECIMAL number that was written in the record: an int; a Decimal; a str holding a decimal literal; or a float, taken as its shortest
            round-trip text (repr), which is what a JSON record contains. A binary64's hidden digits are not used. NaN and infinities are refused.
  SUM       exact: the mathematical sum of the decimal values. It does not depend on the order of the operands or on the interpreter version.
  RATIO     exact rational a / b of two exact values (b != 0).
  ROUNDING  once, at display, to a stated number of decimal places, to nearest, TIES TO EVEN (IEEE 754 roundTiesToEven applied to the exact value).
  DISPLAY   a fixed number of decimals; never exponent notation; "-0" is written "0".

The PE-1.5 report generators (tools/pe1_5*_report.py and their documents, part of the closure snapshot) are NOT migrated: their historical behaviour (binary64 left-to-right
`sum`, `%.0f`) is preserved and the fixed regression must keep reproducing it. This module is for generators written from PE-2 on."""
from decimal import ROUND_HALF_EVEN, Decimal, localcontext
from fractions import Fraction

VERSION = "1.0"


def value(x):
    """a recorded quantity as an exact Fraction"""
    if isinstance(x, bool):
        raise TypeError("a boolean is not a quantity")
    if isinstance(x, (int, Fraction)):
        return Fraction(x)
    if isinstance(x, float):
        if x != x or x in (float("inf"), float("-inf")):
            raise ValueError("not a finite quantity")
        x = repr(x)
    d = Decimal(x) if not isinstance(x, Decimal) else x
    if not d.is_finite():
        raise ValueError("not a finite quantity")
    return Fraction(d)


def total(values):
    """exact sum; order-independent"""
    s = Fraction(0)
    for v in values:
        s += value(v)
    return s


def ratio(a, b):
    b = value(b)
    if b == 0:
        raise ZeroDivisionError("ratio with a zero denominator")
    return value(a) / b


def rnd(x, places=0):
    """the exact value x rounded once to `places` decimals, ties to even -> Decimal"""
    f = value(x); scale = 10 ** places; n = f * scale; q, r = divmod(n.numerator, n.denominator)        # floor and remainder, exact
    twice = 2 * r
    if twice > n.denominator or (twice == n.denominator and q % 2 == 1):
        q += 1
    with localcontext() as c:
        c.prec = max(28, len(str(abs(q))) + 5)
        return (Decimal(q) / Decimal(scale)).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_EVEN) if places > 0 else Decimal(q)


def fmt(x, places=0):
    """display text of rnd(x, places)"""
    d = rnd(x, places); t = f"{d:.{places}f}" if places > 0 else str(int(d))
    return t[1:] if t.startswith("-") and float(t) == 0 else t


def pct(a, b, places=1, signed=True):
    """(b - a) / a in percent, as text with a sign; "-" if a is zero"""
    a_, b_ = value(a), value(b)
    if a_ == 0:
        return "-"
    p = (b_ - a_) * 100 / a_; t = fmt(abs(p), places)
    return (("+" if p >= 0 else "-") if signed else "") + t + " %"
