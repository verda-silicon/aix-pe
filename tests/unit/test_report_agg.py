"""tools/report_agg.py version 1.0 (docs/168): exact half-way cases, aggregation-order independence, independence of the interpreter's float summation, display."""
import itertools, math, os, random, sys
from decimal import Decimal
from fractions import Fraction

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools"))
import report_agg as A

OWN = [19.3, 86.6, 5.5, 38.5, 91.0, 21.9, 7.3, 1.4]                       # the eight recorded durations of docs/87, group `own`


def test_the_docs_87_cell_is_a_tie_and_rounds_to_even_whatever_the_order():
    assert A.total(OWN) == Fraction(543, 2) and A.fmt(A.total(OWN)) == "272"
    naive = 0.0
    for x in OWN:
        naive += x
    assert naive == 271.49999999999994 and f"{naive:.0f}" == "271"          # the historical arithmetic, preserved in docs/87; not this module's
    rnd = random.Random(87)
    for _ in range(200):
        p = OWN[:]; rnd.shuffle(p); assert A.fmt(A.total(p)) == "272"
    assert {A.fmt(A.total(p)) for p in itertools.islice(itertools.permutations(OWN), 2000)} == {"272"}
    assert len({f"{sum_left(p):.0f}" for p in itertools.islice(itertools.permutations(OWN), 2000)}) == 2   # binary64 left-to-right depends on the order: both 271 and 272 occur


def sum_left(p):
    s = 0.0
    for x in p:
        s += x
    return s


def test_exact_half_way_cases_round_to_even_at_every_place_and_sign():
    for x, want in ((0.5, "0"), (1.5, "2"), (2.5, "2"), (3.5, "4"), (-0.5, "0"), (-1.5, "-2"), (-2.5, "-2"), (271.5, "272"), (272.5, "272"), (1e15 + 0.5, "1000000000000000"), ("12345678901234567890.5", "12345678901234567890")):
        assert A.fmt(x) == want, (x, A.fmt(x))
    for x, places, want in ((0.125, 2, "0.12"), (0.375, 2, "0.38"), (2.675, 2, "2.68"), (1.005, 2, "1.00"), (0.05, 1, "0.0"), (0.15, 1, "0.2"), (0.25, 1, "0.2"), (-0.25, 1, "-0.2"), (0.45, 1, "0.4"), ("0.0005", 3, "0.000"), ("0.0015", 3, "0.002")):
        assert A.fmt(x, places) == want, (x, places, A.fmt(x, places))
    assert A.fmt(2.675, 2) != f"{2.675:.2f}"                                 # binary64 holds 2.67499999...; the recorded decimal is 2.675, a tie, to even: 2.68
    assert A.fmt(0.4999999999999999) == "0" and A.fmt(0.5000000000000001) == "1" and A.fmt(Fraction(1, 3), 4) == "0.3333" and A.fmt(Fraction(2, 3), 4) == "0.6667"
    assert A.fmt(Fraction(1, 2)) == "0" and A.fmt(Fraction(3, 2)) == "2" and A.fmt(Fraction(-1, 8), 2) == "-0.12" and A.fmt(-0.004, 2) == "0.00"


def test_sums_do_not_depend_on_order_or_on_the_float_summation_of_the_interpreter():
    rnd = random.Random(1)
    for _ in range(300):
        v = [round(rnd.uniform(-1, 1) * 10 ** rnd.randint(-3, 12), rnd.randint(0, 4)) for _ in range(rnd.randint(1, 40))]
        t = A.total(v); w = v[:]; rnd.shuffle(w); assert A.total(w) == t and A.total(reversed(v)) == t and A.total(sorted(v)) == t
        assert t == sum(Fraction(Decimal(repr(x))) for x in v)
    v = [1e16, 1.0, -1e16, 0.1, 0.2, 0.3]                                    # float sums lose the 1.0 or differ by order; the exact sum is 1.6
    assert A.total(v) == Fraction(8, 5) and A.fmt(A.total(v), 1) == "1.6" and sum_left(v) != sum_left(sorted(v)) and math.fsum(v) != 1.6 or A.total(v) == Fraction(8, 5)
    assert A.total([0.1] * 10) == 1 and sum_left([0.1] * 10) != 1.0 and A.total([0.1, 0.2]) == Fraction(3, 10) and A.total([]) == 0
    assert A.total([1, 2, 3]) == 6 and A.total(["1.50", Decimal("2.5"), 1]) == 5 and A.total([3600.0, 900.0, 162.7, 3600.1]) == Fraction(82628, 10)


def test_ratios_percentages_and_refusals():
    assert A.pct(103, 117) == "+13.6 %" and A.pct(272, 263) == "-3.3 %" and A.pct(0, 5) == "-" and A.pct(200, 201, 1) == "+0.5 %" and A.pct(8, 9, 1) == "+12.5 %" and A.pct(1000, 1005, 0) == "+0 %"
    assert A.fmt(A.ratio(61705, 249856) * 100, 1) == "24.7" and A.fmt(A.ratio(1, 8), 2) == "0.12" and A.fmt(A.ratio(3, 8), 2) == "0.38"
    for bad in (float("nan"), float("inf"), True, "abc"):
        try:
            A.value(bad); assert False, bad
        except (ValueError, TypeError, ArithmeticError):
            pass
    try:
        A.ratio(1, 0); assert False
    except ZeroDivisionError:
        pass
    assert A.VERSION == "1.0"
