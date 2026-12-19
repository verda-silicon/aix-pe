"""Stage 4.4 package M-8 (MA-7, ceiling 220 s; docs/290 section 2, docs/291): per-obligation groups at 4 x 4 (formal/pe2_s44/m8_props.vh):
M8-T drain timing first (foundational), then M8-L last contribution (assumes M8-T, S42_DR, S42_M5H; asserts S42_M5C with it), M8-A abort-cleanup rank, M8-K cleanup identity."""
import pe2_s42_formal as T

ALLOC = "MA-7"; CAP = 220
PROPS44 = "formal/pe2_s44/m8_props.vh"
SRC = [PROPS44]
SZ = "4x4k4"


def _m5c_asserts(size):
    return T.gcount("m5c", size, "assert")[0]


def _cnt(g):
    def f(size, canary):
        r, c, _ = T.SIZES[size]
        t = 2 * 9 + 2 * r + 4                                                                     # M8-T: 9 per partition + the per-row lines m8t_f, m8t_own (R each) and m8t_fc (4)
        if g == "m8t": return (t + (2 if canary else 0), 2 * 14, 2)                               # asserted, assumed (S42_DR 2 x 14), covers
        if g == "m8a": return (2 * 7 + (2 if canary else 0), t + 2 * 14, 2)
        if g == "m8k": return (2 * 1 + (2 if canary else 0), 2 * 14, 2)
        if g == "m8l":                                                                             # M8-L lines + the S42_M5C group asserted with it
            a = 2 * 6 + 2 * 2 * (5 + r + 2 * c) + _m5c_asserts(size) + (4 if canary else 0)
            return (a, t + 2 * 14 + 2 * 17, 4 + 1)
        raise KeyError(g)
    return f


GROUPS = {
    "m8t": dict(define="S44_M8T", counts=_cnt("m8t"), assumes=["S42_DR_A"], cut=False),
    "m8a": dict(define="S44_M8A", counts=_cnt("m8a"), assumes=["S44_M8T_A", "S42_DR_A"], cut=False),
    "m8k": dict(define="S44_M8K", counts=_cnt("m8k"), assumes=["S42_DR_A"], cut=False),
    "m8l": dict(define="S44_M8L", counts=_cnt("m8l"), assumes=["S44_M8T_A", "S42_DR_A", "S42_M5H_A", "S42_M5C"], named=["dut.a_i42", "dut.a_j42"], cut=False),
}
BUILDERS = {}
NEG_OK = {}


def plan(j, lc, est):
    s = SZ; base = lc(s) + est("s42_dr")(s)
    # M8-T (foundational: drain timing, ownership)
    j("s44_m8t_base_4x4k4", ALLOC, f"g44:m8t:{s}", "bmc", 8, 25, base)
    j("s44_m8t_ind_4x4k4", ALLOC, f"g44:m8t:{s}", "induction", 2, 20, ["s44_m8t_base_4x4k4"] + base)
    j("s44_m8t_cover_4x4k4", ALLOC, f"g44:m8t:{s}", "cover", 16, 15, base)
    j("s44_m8t_canary_4x4k4", ALLOC, f"g44:m8t_canary:{s}", "bmc", 16, 12, base, expect="NEGATIVE")
    t = ["s44_m8t_base_4x4k4", "s44_m8t_ind_4x4k4"]
    # M8-L: the last-contribution lemma (needs M8-T and the M-5 head lemma at the size)
    l = base + t + est("s42_m5h3")(s)
    j("s44_m8l_base_4x4k4", ALLOC, f"g44:m8l:{s}", "bmc", 8, 30, l)
    j("s44_m8l_ind_4x4k4", ALLOC, f"g44:m8l:{s}", "induction", 2, 30, ["s44_m8l_base_4x4k4"] + l)
    j("s44_m8l_cover_4x4k4", ALLOC, f"g44:m8l:{s}", "cover", 16, 20, l)
    j("s44_m8l_canary_4x4k4", ALLOC, f"g44:m8l_canary:{s}", "bmc", 16, 14, l, expect="NEGATIVE")
    # M8-A abort-cleanup rank (assumes M8-T)
    j("s44_m8a_base_4x4k4", ALLOC, f"g44:m8a:{s}", "bmc", 6, 12, base + t)
    j("s44_m8a_ind_4x4k4", ALLOC, f"g44:m8a:{s}", "induction", 2, 12, ["s44_m8a_base_4x4k4"] + base + t)
    j("s44_m8a_canary_4x4k4", ALLOC, f"g44:m8a_canary:{s}", "bmc", 16, 10, base + t, expect="NEGATIVE")
    # M8-K cleanup identity
    j("s44_m8k_base_4x4k4", ALLOC, f"g44:m8k:{s}", "bmc", 6, 6, base)
    j("s44_m8k_ind_4x4k4", ALLOC, f"g44:m8k:{s}", "induction", 2, 6, ["s44_m8k_base_4x4k4"] + base)
    j("s44_m8k_canary_4x4k4", ALLOC, f"g44:m8k_canary:{s}", "bmc", 16, 6, base, expect="NEGATIVE")
