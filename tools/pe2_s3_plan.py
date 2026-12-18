#!/usr/bin/env python3
"""PE-2 Stage 3 (governing contract docs/226; preregistration docs/227): THE PLAN, as data. Nothing is built or run by this file.

    python3 tools/pe2_s3_plan.py        -> results/pe2_s3/plan.json

Simulation: 188 planned runs in eight groups; formal checks per obligation F-1 to F-6 with their limits; four synthesis runs. Names are fixed here; a name is run once."""
import json, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BUDGET = dict(sim=235, formal=9900, synth=6); SIM_PLANNED = 188; MAXT = 900
S1 = ["two_tiles", "long_sequence", "resident_operands", "weight_reuse", "activation_reuse", "short_k", "one_by_one", "irregular_full", "special_values", "split_independent", "split_shared_weights", "split_shared_resident",
      "split_irregular", "split_shared_mix", "split_p1_only", "mode_transitions", "backpressure_0", "backpressure_split_0", "backpressure_1", "backpressure_split_1", "backpressure_2", "backpressure_split_2", "random_stalls",
      "stalls_resident", "input_stalls", "fifo_1", "reset_mid_run", "reset_split", "small_array", "rect_array", "s16_stream_full", "s16_split_shared", "s16_special_irregular", "s16_mode_transitions", "s16_stalls_backpressure",
      "s16_reset_mid_run", "s16_resident_weight", "s16_wide_exponents", "s64_stream_full", "s64_split_shared", "s64_special_irregular", "s64_mode_transitions", "s64_stalls_backpressure", "s64_reset_mid_run"]
H2 = ["two_tiles", "long_sequence", "resident_operands", "special_values", "split_shared_mix", "split_p1_only", "mode_transitions", "backpressure_split_1", "random_stalls", "stalls_resident", "input_stalls", "fifo_1", "reset_mid_run",
      "reset_split", "s16_wide_exponents", "s64_special_irregular"]
C14 = ["two_tiles", "resident_operands", "split_independent", "split_shared_weights", "split_shared_mix", "split_p1_only", "mode_transitions", "backpressure_split_1", "random_stalls", "input_stalls", "reset_split", "reset_mid_run",
       "s64_stream_full", "s64_split_shared"]                                    # docs/222 section 4, accepted by docs/224 section 10
BH = ["two_tiles", "long_sequence", "resident_operands", "weight_reuse", "activation_reuse", "short_k", "one_by_one", "irregular_full", "special_values", "split_independent", "split_shared_weights", "split_irregular",
      "split_shared_mix", "mode_transitions", "backpressure_1", "backpressure_split_2", "random_stalls", "rect_array", "s16_special_irregular", "s64_stream_full"]
BC = ["two_tiles", "resident_operands", "split_independent", "split_shared_weights", "split_shared_mix", "split_p1_only", "mode_transitions", "backpressure_split_1", "random_stalls", "s64_split_shared"]
SC = ["8_t1", "8_t2", "8_t8", "8_t23", "8_t24", "8_t25", "8_t40", "8_tmix", "8_tmax", "8_split_tmix", "16_tmix", "64_tmix"]       # size, slack profile: every reference t above its block maximum (clipped at 254); tmix: 0 to 30 per reference; tmax: every reference 254
SD_C = ["ir1_row_first", "ir1_row_last", "ir1_col_first", "ir1_col_last", "ir2_illegal_value", "ir3_missing", "ir4_wrong_length", "ir5_duplicate", "ir6_invalid_index", "ir7_partial", "ir8_in_use", "ir9_reconfiguration",
        "ir10_mode_change", "ir11_reset_open", "ir11_reset_committed", "ir11_reset_in_use", "ir13_abort_idle", "ir13_abort_in_use", "ir13_abort_other_partition", "ir14_start_without_references_while_configured"]
SD_H = ["ir1_row_first", "ir2_illegal_value", "ir3_missing", "ir5_duplicate", "ir8_in_use", "ir10_mode_change", "ir11_reset_in_use", "ir13_abort_in_use"]
SE = [("h", "k_zero"), ("h", "k_above_kmax"), ("c", "m_out_of_range"), ("c", "n_out_of_range")]


def sim():
    P = []
    def a(name, group, cfg, design, w, bench, ref, **kw):
        P.append(dict(name=name, group=group, config=cfg.upper(), design=design, W=w, bench=bench, reference=ref, **kw))
    for n in S1: a(f"h1_{n}", "S-H1", "h", "ENG-R tied off", 48, "legacy", f"Stage 1 record `{n}` (results/pe2_s1/ledger.jsonl)", workload=n)
    for n in H2: a(f"h2_{n}", "S-H2", "h", "ENG-R tied off", 56, "legacy", f"Stage 2 record `a_{n}` (results/pe2_s2/ledger.jsonl)", workload=n)
    for n in C14:
        a(f"c1o_{n}", "S-C1", "c", "mx_stream (unmodified)", 48, "legacy", "the bench's reference model; this run is the reference of the next", workload=n)
        a(f"c1r_{n}", "S-C1", "c", "ENG-R tied off", 48, "legacy", f"run `c1o_{n}` of this stage: equal record", workload=n)
    for n in C14: a(f"c2_{n}", "S-C2", "c", "ENG-R tied off", 56, "legacy", f"run `c1o_{n}` of this stage: equal record", workload=n)
    for n in BH: a(f"bh_{n}", "S-B", "h", "ENG-R, references = block maxima through WRITE and COMMIT", 56, "legacy + auto-reference wrapper", "the bench's reference model (the job without references)", workload=n)
    for n in BC: a(f"bc_{n}", "S-B", "c", "ENG-R, references = block maxima through WRITE and COMMIT", 56, "legacy + auto-reference wrapper", "the bench's reference model", workload=n)
    for c in ("h", "c"):
        for n in SC: a(f"sc_{c}_{n}", "S-C", c, "ENG-R with references", 56, "directed", "pe2-n2.0 with the same references", profile=n)
    for n in SD_C: a(f"sd_c_{n}", "S-D", "c", "ENG-R with references", 56, "directed", "required outcome of the case (docs/226 section 3.2)", case=n)
    for n in SD_H: a(f"sd_h_{n}", "S-D", "h", "ENG-R with references", 56, "directed", "required outcome of the case", case=n)
    for c, n in SE: a(f"se_{c}_{n}", "S-E", c, "ENG-R", 56, "directed", "none: observation only, no pass criterion", case=n)
    assert len(P) == SIM_PLANNED == len({p["name"] for p in P}), len(P)
    return P


def formal():
    P = []
    def f(name, ob, kind, size, mode, depth, timeout, essential=True, **kw):
        P.append(dict(name=name, obligation=ob, kind=kind, size=size, mode=mode, depth=depth, timeout=timeout, essential=essential, **kw))
    # F-1 tied-off control equivalence (A-3): a structural attempt, then the inductive product machine (its 900 s are the obligation's conditional contingency)
    f("f1_struct_4x4k4", "F-1", "f1s", "4x4k4", "structural", 0, 0)
    for s, tb, ti in (("4x4k4", 30, 60), ("16x16k128", 60, 120)):
        f(f"f1_eq_base_{s}", "F-1", "f1", s, "bmc", 6, tb); f(f"f1_eq_ind_{s}", "F-1", "f1", s, "induction", 1, ti)
    f("f1_eq_cover_4x4k4", "F-1", "f1", "4x4k4", "cover", 14, 30); f("f1_eq_canary_4x4k4", "F-1", "f1", "4x4k4", "bmc", 14, 30, want="FAIL")
    f("f1_eq_ind_64x64k128", "F-1", "f1", "64x64k128", "induction", 1, 570)
    # F-6 cell accumulator bound (A-8, part i)
    for n, mode, d, extra in (("f6_cell_base_w56", "bmc", 6, {}), ("f6_cell_ind_w56", "induction", 1, {}), ("f6_cell_ind_w48", "induction", 1, dict(w=48)), ("f6_cell_cover_w56", "cover", 8, {}), ("f6_cell_canary_w56", "bmc", 8, dict(want="FAIL"))):
        f(n, "F-6", "f6", "cell", mode, d, 60, **extra)
    # F-4 reference configuration (A-4)
    f("f4_base_4x4k4", "F-4", "f4", "4x4k4", "bmc", 10, 60); f("f4_ind_4x4k4", "F-4", "f4", "4x4k4", "induction", 1, 120); f("f4_ind_rst_4x4k4", "F-4", "f4", "4x4k4", "induction", 1, 120, rst_free=True)
    f("f4_cover_4x4k4", "F-4", "f4", "4x4k4", "cover", 16, 60); f("f4_canary_4x4k4", "F-4", "f4", "4x4k4", "bmc", 16, 60, want="FAIL"); f("f4_ind_64x64k128", "F-4", "f4", "64x64k128", "induction", 1, 180)
    # F-3 launch gate (A-7, the proved part) and F-5 no row for a stopped job (A-6)
    f("f3_base_4x4k4", "F-3", "f3", "4x4k4", "bmc", 10, 60); f("f3_ind_4x4k4", "F-3", "f3", "4x4k4", "induction", 1, 120); f("f3_cover_4x4k4", "F-3", "f3", "4x4k4", "cover", 16, 60); f("f3_canary_4x4k4", "F-3", "f3", "4x4k4", "bmc", 16, 60, want="FAIL")
    f("f3_ind_16x16k128", "F-3", "f3", "16x16k128", "induction", 1, 300); f("f3_ind_64x64k128", "F-3", "f3", "64x64k128", "induction", 1, 600)
    f("f5_base_4x4k4", "F-5", "f5", "4x4k4", "bmc", 10, 60); f("f5_ind_4x4k4", "F-5", "f5", "4x4k4", "induction", 1, 120); f("f5_ind_16x16k128", "F-5", "f5", "16x16k128", "induction", 1, 240); f("f5_ind_64x64k128", "F-5", "f5", "64x64k128", "induction", 1, 480)
    # F-2 job length on ENG-R (A-8, part ii): essential. Then the interface assertions (A-9): supporting
    f("f2_jl_base_4x4k4", "F-2", "f2jl", "4x4k4", "bmc", 8, 60); f("f2_jl_ind_4x4k4", "F-2", "f2jl", "4x4k4", "induction", 2, 60); f("f2_jl_ind_rst_4x4k4", "F-2", "f2jl", "4x4k4", "induction", 2, 60, rst_free=True)
    f("f2_jl_cover_4x4k4", "F-2", "f2jl", "4x4k4", "cover", 14, 60); f("f2_jl_canary_4x4k4", "F-2", "f2jl", "4x4k4", "bmc", 14, 60, want="FAIL")
    f("f2_jd_part_64x64k128", "F-2", "f2jdp", "64x64k128", "structural", 0, 0)
    f("f2_jd_g0_base_64x64k128", "F-2", "f2jd", "64x64k128", "bmc", 3, 60, group="g0"); f("f2_jd_g0_ind_64x64k128", "F-2", "f2jd", "64x64k128", "induction", 2, 120, group="g0")
    for i in range(64):
        f(f"f2_jd_row{i}_base_64x64k128", "F-2", "f2jd", "64x64k128", "bmc", 3, 30, group=f"row{i}"); f(f"f2_jd_row{i}_ind_64x64k128", "F-2", "f2jd", "64x64k128", "induction", 2, 60, group=f"row{i}")
    for s, tb, ti in (("4x4k4", 30, 60), ("64x64k128", 60, 120)):
        f(f"f2_s1_base_{s}", "F-2", "f2s1", s, "bmc", 10 if s == "4x4k4" else 3, tb, essential=False); f(f"f2_s1_ind_{s}", "F-2", "f2s1", s, "induction", 2, ti, essential=False)
        f(f"f2_s1_ind_rst_{s}", "F-2", "f2s1", s, "induction", 2, ti, essential=False, rst_free=True)
    f("f2_s1_cover_4x4k4", "F-2", "f2s1", "4x4k4", "cover", 14, 30, essential=False); f("f2_s1_canary_4x4k4", "F-2", "f2s1", "4x4k4", "bmc", 14, 30, essential=False, want="FAIL")
    assert max(p["timeout"] for p in P) <= MAXT and len({p["name"] for p in P}) == len(P)
    return P


ALLOC = {"F-1": dict(planned=0, contingency=900), "F-2": dict(planned=2400, contingency=1200), "F-3": dict(planned=1800, contingency=900), "F-4": dict(planned=600, contingency=300), "F-5": dict(planned=900, contingency=450),
         "F-6": dict(planned=300, contingency=150)}
ORDER = ["F-1", "F-6", "F-4", "F-3", "F-5", "F-2"]      # essential obligations first; inside F-2 the job-length checks before the interface assertions
SYNTH = [dict(name=f"y_{d}_w{w}", design=d, W=w, size="16x16k128", flow="yosys generic synth; cell counts; longest topological path; NO mapped timing") for d in ("mx_stream", "mx_stream_r") for w in (48, 56)]

if __name__ == "__main__":
    S, F = sim(), formal(); g = {}
    for p in S: g[p["group"]] = g.get(p["group"], 0) + 1
    lim = {o: sum(p["timeout"] for p in F if p["obligation"] == o) for o in ALLOC}
    json.dump(dict(stage="pe2_s3", budget=BUDGET, simulation_planned=SIM_PLANNED, simulation_groups=g, formal_allocation=ALLOC, formal_order=ORDER, formal_limit_sums=lim, max_timeout=MAXT, simulation=S, formal=F, synthesis=SYNTH),
              open(os.path.join(ROOT, "results", "pe2_s3", "plan.json"), "w"), indent=1)
    print(g, sum(g.values()), len(F), lim, len(SYNTH))
