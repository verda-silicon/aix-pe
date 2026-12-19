"""Stage 4.4 package M-6 (MA-6, ceiling 180 s; docs/290 section 2, docs/291): the selected derivation, frame and association checks (formal/pe2_s44/m6_props.vh):
M6-L1 snapshot path at 16 x 16 (review R-9; the symbolic-column reference path is withdrawn as a repeat of a timed-out formulation), M6-L3 split into its structural part (no lifecycle list, 16 x 16 and 64 x 64)
and its lifecycle part (16 x 16 and 64 x 64), M6-L2 (the established Stage 4.2 model g42:m6a) at 16 x 16. Temporal association is the composition recorded in docs/291."""
ALLOC = "MA-6"; CAP = 180
PROPS44 = "formal/pe2_s44/m6_props.vh"
SRC = [PROPS44]

GROUPS = {
    "m6ds": dict(define="S44_M6DS", counts=lambda size, canary: (2 + (2 if canary else 0), 2 * 14, 0), assumes=["S42_DR_A"]),
    "m6dp": dict(define="S44_M6DP", counts=lambda size, canary: (2 + (2 if canary else 0), 2 * 14, 0), assumes=["S42_DR_A"]),
    "m6fs": dict(define="S44_M6FS", counts=lambda size, canary: (2 * 6 + (2 if canary else 0), 0, 0), cut=False, lc=False),
    "m6fl": dict(define="S44_M6FL", counts=lambda size, canary: (2 + (2 if canary else 0), 0, 2), cut=False),
}
BUILDERS = {}
NEG_OK = {}


def plan(j, lc, est):
    dr = est("s42_dr")
    # M6-L1: the symbolic-column reference-path line (S44_M6DS) is [sc_scale] of Stage 4.1, which timed out at 64 x 64: WITHDRAWN (review R-9 B1, no repeat of a timed-out
    # formulation). Added: the snapshot-path derivation (review R-9 B3) at 16 x 16, where the per-column reference path is established (s42_m6d_ind_16x16k128); control at 4 x 4
    j("s44_m6dp_canary_4x4k4", ALLOC, "g44:m6dp_canary:4x4k4", "bmc", 20, 15, lc("4x4k4") + dr("4x4k4"), expect="NEGATIVE")
    j("s44_m6dp_ind_16x16k128", ALLOC, "g44:m6dp:16x16k128", "induction", 2, 20, lc("16x16k128") + dr("16x16k128"))
    # M6-L3 structural frame (no lifecycle list: holds in every state) and its lifecycle part
    j("s44_m6fs_canary_4x4k4", ALLOC, "g44:m6fs_canary:4x4k4", "bmc", 6, 5, [], expect="NEGATIVE")
    for s, L in (("16x16k128", 8), ("64x64k128", 10)):
        j(f"s44_m6fs_ind_{s}", ALLOC, f"g44:m6fs:{s}", "induction", 2, L, [])
    j("s44_m6fl_canary_4x4k4", ALLOC, "g44:m6fl_canary:4x4k4", "bmc", 10, 5, lc("4x4k4"), expect="NEGATIVE")
    for s, L in (("16x16k128", 12), ("64x64k128", 15)):
        j(f"s44_m6fl_ind_{s}", ALLOC, f"g44:m6fl:{s}", "induction", 2, L, lc(s))
    # M6-L2 association at 16 x 16 (the Stage 4.2 model; its 4 x 4 control s42_m6a_canary_4x4k4 is established and found)
    sca = lambda s: [f"s41_sca_base_{s}", f"s41_sca_ind_{s}"]
    j("s44_m6a_base_16x16k128", ALLOC, "g42:m6a:16x16k128", "bmc", 4, 15, lc("16x16k128") + sca("16x16k128"))
    j("s44_m6a_ind_16x16k128", ALLOC, "g42:m6a:16x16k128", "induction", 2, 30, ["s44_m6a_base_16x16k128"] + lc("16x16k128") + sca("16x16k128"))
