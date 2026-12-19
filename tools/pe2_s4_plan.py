#!/usr/bin/env python3
"""PE-2 Stage 4 (contract S4C r3, docs/268; matrix docs/269; release docs/270): THE SIMULATION PLAN, as data (preregistration docs/271). Nothing is built or run by this file.

    python3 tools/pe2_s4_plan.py        -> results/pe2_s4/plan_sim.json

206 planned mandatory runs in seven groups and 6 supporting observation runs; ceiling 236 attempts (24 contingency, mandatory groups only). A name is started once."""
import json, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CEILING = 236; PLANNED = dict(mandatory=206, supporting=6, contingency=24)
ALLOC = {"SIM-M": dict(total=230, per_job=1), "SIM-S": dict(total=6, per_job=1),
         # Stage 4.1 (owner docs/274 section 14: at most 40 further attempts, in these ceilings; plan of record docs/275 section 4.2)
         "S41-M2": dict(total=6, per_job=1), "S41-LIFE": dict(total=12, per_job=1), "S41-K": dict(total=8, per_job=1), "S41-SPLIT": dict(total=8, per_job=1), "S41-MON": dict(total=6, per_job=1)}
CEILING_S41 = 40      # SIM-M: the 206 planned mandatory runs and their contingency of 24; SIM-S: supporting observation
H16 = ["two_tiles", "long_sequence", "resident_operands", "special_values", "split_shared_mix", "split_p1_only", "mode_transitions", "backpressure_split_1", "random_stalls", "stalls_resident", "input_stalls", "fifo_1", "reset_mid_run",
       "reset_split", "s16_wide_exponents", "s64_special_irregular"]
C14 = ["two_tiles", "resident_operands", "split_independent", "split_shared_weights", "split_shared_mix", "split_p1_only", "mode_transitions", "backpressure_split_1", "random_stalls", "input_stalls", "reset_split", "reset_mid_run",
       "s64_stream_full", "s64_split_shared"]
SC = ["8_t1", "8_t2", "8_t8", "8_t23", "8_t24", "8_t25", "8_t40", "8_tmix", "8_tmax", "8_split_tmix", "16_tmix", "64_tmix"]
SD = ["ir1_row_first", "ir3_missing", "ir5_duplicate", "ir8_in_use", "ir9_reconfiguration", "ir10_mode_change", "ir11_reset_in_use", "ir13_abort_in_use", "ir13_abort_other_partition", "ir14_start_without_references_while_configured"]
BH = ["two_tiles", "special_values", "split_shared_mix", "mode_transitions"]; BC = ["two_tiles", "split_independent", "random_stalls", "s64_split_shared"]
ALLK = ["mid", "special", "wide", "low", "high", "near"]
# Diagnostic runs (contingency attempts, committed before they are started): they do not replace a failed run and never change its classification
DIAG = [dict(name="px_abort_wait_then_start_8_c", size="8", args=dict(case="abort_then_start", wait=1), diagnostic_of="px_abort_then_start_8_c",
             reason="px_abort_then_start_8_c FAILED its preregistered monitor criterion (2 cycles with a term of reference-using work aligned below its operand) with every tuple correct. Hypothesis: the flagged terms are terms of the ABORTED product still running out of the array, aligned against the next product's newly written references; they are discarded. This variant configures the next product only after the aborted work has gone: if the monitor reads zero, the hypothesis is supported; otherwise it is refuted. The failed run stays FAILED"),
        dict(name="px_abort_staged_resident_8_c", size="8", args=dict(case="abort_staged", resident=1), diagnostic_of="px_abort_staged_8_c__r2",
             reason="px_abort_staged_8_c__r2 (on the corrected engine) FAILED on a bench timeout only: under total backpressure the scenario waited for an operand context that a stalled stream still read; every tuple and event otherwise as expected. SCENARIO defect. This variant loads the staged product's operands first and lets the earlier jobs share the other context. Last contingency attempt; the failed run stays FAILED")]
# Contingency reruns (amendments of the plan, each committed BEFORE its rerun is started): (planned name, rerun number, reason)
RERUNS = [("pr_sc_8_t1", 2, "attempt 1 of the campaign: INFRA_FAILURE. The simulator build could not write its output directory (the process was started inside a sandbox that forbids it); nothing was simulated. Rerun started outside the sandbox"),
          ("pr_sc_8_t1", 3, "attempt 2 (pr_sc_8_t1__r2): INFRA_FAILURE again, the same message. THE REASON GIVEN FOR RERUN 2 WAS WRONG: it was not the sandbox. Cause, established by building outside any attempt: the runner did not create the parent of the simulator output directory. Corrected in tools/pe2_s4.py; every directed bench is now built in the PREFLIGHT, where a build failure starts nothing. Two attempts were consumed by this defect of verification infrastructure; nothing was simulated in either"),
          ("px_abort_live_8_c", 2, "repetition on the CORRECTED engine (commit d3c2d56, ENG-P sha256 339281682e9b...; docs/272 amendment 1, finding 1): every earlier result is on the earlier engine"),
          ("px_abort_final_8_c", 2, "repetition on the CORRECTED engine (commit d3c2d56, ENG-P sha256 339281682e9b...; docs/272 amendment 1, finding 1): every earlier result is on the earlier engine"),
          ("px_abort_staged_8_c", 2, "repetition on the CORRECTED engine (commit d3c2d56, ENG-P sha256 339281682e9b...; docs/272 amendment 1, finding 1): every earlier result is on the earlier engine"),
          ("px_abort_then_start_16_c", 2, "repetition on the CORRECTED engine (commit d3c2d56, ENG-P sha256 339281682e9b...; docs/272 amendment 1, finding 1): every earlier result is on the earlier engine"),
          ("px_fault_first_8_h_abort", 2, "repetition on the CORRECTED engine (commit d3c2d56, ENG-P sha256 339281682e9b...; docs/272 amendment 1, finding 1): every earlier result is on the earlier engine"),
          ("px_fault_cont_16_c_abort", 2, "repetition on the CORRECTED engine (commit d3c2d56, ENG-P sha256 339281682e9b...; docs/272 amendment 1, finding 1): every earlier result is on the earlier engine"),
          ("px_fault_last_8_c_split_p0_abort", 2, "repetition on the CORRECTED engine (commit d3c2d56, ENG-P sha256 339281682e9b...; docs/272 amendment 1, finding 1): every earlier result is on the earlier engine"),
          ("px_cross_p1_abort_8_c", 2, "repetition on the CORRECTED engine (commit d3c2d56, ENG-P sha256 339281682e9b...; docs/272 amendment 1, finding 1): every earlier result is on the earlier engine"),
          ("px_ack_states_8_c", 2, "repetition on the CORRECTED engine (commit d3c2d56, ENG-P sha256 339281682e9b...; docs/272 amendment 1, finding 1): every earlier result is on the earlier engine"),
          ("px_fault_cont_8_c", 2, "repetition on the CORRECTED engine (commit d3c2d56, ENG-P sha256 339281682e9b...; docs/272 amendment 1, finding 1): every earlier result is on the earlier engine"),
          ("px_earlier_completion_8_c", 2, "repetition on the CORRECTED engine (commit d3c2d56, ENG-P sha256 339281682e9b...; docs/272 amendment 1, finding 1): every earlier result is on the earlier engine"),
          ("ps_abort_p1_8_c", 2, "repetition on the CORRECTED engine (commit d3c2d56, ENG-P sha256 339281682e9b...; docs/272 amendment 1, finding 1): every earlier result is on the earlier engine"),
          ("ps_fault_p0_8_c", 2, "repetition on the CORRECTED engine (commit d3c2d56, ENG-P sha256 339281682e9b...; docs/272 amendment 1, finding 1): every earlier result is on the earlier engine"),
          ("ps_fault_p1_abort_64_c", 2, "repetition on the CORRECTED engine (commit d3c2d56, ENG-P sha256 339281682e9b...; docs/272 amendment 1, finding 1): every earlier result is on the earlier engine"),
          ("ps_random_64_c_bp", 2, "repetition on the CORRECTED engine (commit d3c2d56, ENG-P sha256 339281682e9b...; docs/272 amendment 1, finding 1): every earlier result is on the earlier engine"),
          ("pn_29_64_h", 2, "repetition on the CORRECTED engine (commit d3c2d56, ENG-P sha256 339281682e9b...; docs/272 amendment 1, finding 1): every earlier result is on the earlier engine"),
          ("ph1_two_tiles", 2, "repetition on the CORRECTED engine (commit d3c2d56, ENG-P sha256 339281682e9b...; docs/272 amendment 1, finding 1): every earlier result is on the earlier engine"),
          ("pc2_s64_split_shared", 2, "repetition on the CORRECTED engine (commit d3c2d56, ENG-P sha256 339281682e9b...; docs/272 amendment 1, finding 1): every earlier result is on the earlier engine"),
          ("pr_sd_ir13_abort_in_use", 2, "repetition on the CORRECTED engine (commit d3c2d56, ENG-P sha256 339281682e9b...; docs/272 amendment 1, finding 1): every earlier result is on the earlier engine"),
          ("ps_backpressure_8_c", 2, "the run FAILED on a bench state check (product state IDLE where FINAL was expected). Cause: a defect of the SCENARIO, not of the engine: the output hold was applied after both LAST blocks had been presented, and the small product had drained before it took effect. The scenario now applies the hold before the LAST blocks. The failed run stays recorded as it was classified")]


def sim():
    P = []
    def a(name, group, cfg, crit, **kw):
        P.append(dict(name=name, group=group, config=cfg, serves=crit, allocation="SIM-S" if group == "P-E" else "SIM-M", **kw))
    # ---- P-H (52): the pinned bench, ENG-P with every product input tied off, against the recorded results (M-1)
    for n in H16: a(f"ph1_{n}", "P-H", "H", "M-1", bench="legacy", kind="tied", W=48, workload=n, reference=("pe2_s1", n))
    for n in H16[:8]: a(f"ph2_{n}", "P-H", "H", "M-1", bench="legacy", kind="tied", W=56, workload=n, reference=("pe2_s2", "a_" + n))
    for n in C14: a(f"pc1_{n}", "P-H", "C", "M-1", bench="legacy", kind="tied", W=48, workload=n, reference=("pe2_s3", "c1o_" + n))
    for n in C14: a(f"pc2_{n}", "P-H", "C", "M-1", bench="legacy", kind="tied", W=56, workload=n, reference=("pe2_s3", "c1o_" + n))
    # ---- P-R (30): the Stage 3 directed and auto-reference runs on ENG-P, every start SINGLE, against the checker of Stage 3 AND against the Stage 3 record of ENG-R (M-2)
    for n in SC: a(f"pr_sc_{n}", "P-R", "C", "M-2", bench="directed3", profile=n, reference=("pe2_s3", "sc_c_" + n))
    for n in SD: a(f"pr_sd_{n}", "P-R", "C", "M-2", bench="directed3", case=n, reference=("pe2_s3", "sd_c_" + n))
    for n in BH: a(f"pr_bh_{n}", "P-R", "H", "M-2", bench="legacy", kind="auto", W=56, workload=n, reference=("pe2_s3", "bh_" + n))
    for n in BC: a(f"pr_bc_{n}", "P-R", "C", "M-2", bench="legacy", kind="auto", W=56, workload=n, reference=("pe2_s3", "bc_" + n))
    def d(name, group, size, cfg, crit, **args): a(name, group, cfg, crit, bench="directed4", size=size, args=args)
    # ---- P-L (28): product lifecycles, legal reuse, both baselines, three sizes (M-3, M-6, M-9)
    for size, n, kt in (("4", 12, 16), ("16", 8, 400), ("64", 3, 300)):
        for cfg in ("C", "H"):
            d(f"pl_{size}_{cfg.lower()}_full", "P-L", size, cfg, "M-3", n=n, kmax_total=kt); d(f"pl_{size}_{cfg.lower()}_full_bp", "P-L", size, cfg, "M-3", n=n, kmax_total=kt, bp=35)
            d(f"pl_{size}_{cfg.lower()}_split_p1", "P-L", size, cfg, "M-3", n=n, kmax_total=kt, mode="split", part=1)
            if size != "64" or cfg == "C":
                d(f"pl_{size}_{cfg.lower()}_split_p0", "P-L", size, cfg, "M-3", n=n, kmax_total=kt, mode="split", part=0, bp=20); d(f"pl_{size}_{cfg.lower()}_maxshape", "P-L", size, cfg, "M-3", n=max(2, n // 3), kmax_total=kt, maxshape=1)
    # ---- P-K (18): K accounting and local legality; the longest legal product at both signed extremes; the converter boundary (M-4, M-5, M-7)
    for size, cfg in (("4", "C"), ("8", "C"), ("8", "H"), ("16", "C")): d(f"pk_refusals_{size}_{cfg.lower()}", "P-K", size, cfg, "M-4", case="refusals")
    for size, cfg in (("4", "C"), ("4k", "C"), ("4k", "H")): d(f"pk_ext32768_{size}_{cfg.lower()}", "P-K", size, cfg, "M-5", case="ext32768")
    for size in ("4", "4k"):
        d(f"pk_ext129_{size}_c", "P-K", size, "C", "M-10", case="ext129"); d(f"pk_ext130_{size}_c", "P-K", size, "C", "M-10", case="ext130")
    d("pk_ext_mixed_16_c", "P-K", "16", "C", "M-5", case="ext_mixed", K=4096)
    d("pk_unequal_8_c", "P-K", "8", "C", "M-4", case="unequal", n=6, K=120); d("pk_unequal_16_c", "P-K", "16", "C", "M-4", case="unequal", n=4, K=1000); d("pk_unequal_64_c", "P-K", "64", "C", "M-4", case="unequal", n=2, K=500)
    d("pk_ones_4_c", "P-K", "4", "C", "M-4", case="ones", K=40); d("pk_ones_8_h", "P-K", "8", "H", "M-4", case="ones", K=64); d("pk_kmax_blocks_16_c", "P-K", "16", "C", "M-4", case="kmax_blocks", nb=8)
    # ---- P-X (36): refusal, fault, held error, acknowledgment, abort, independent completion, cross-partition (M-7, M-8, M-9, M-11)
    for c in ("first", "cont", "last"):
        d(f"px_fault_{c}_8_c", "P-X", "8", "C", "M-8", case=f"fault_{c}"); d(f"px_fault_{c}_8_h_abort", "P-X", "8", "H", "M-8", case=f"fault_{c}", how="abort", axis=1)
        d(f"px_fault_{c}_4_c", "P-X", "4", "C", "M-8", case=f"fault_{c}"); d(f"px_fault_{c}_16_c_abort", "P-X", "16", "C", "M-8", case=f"fault_{c}", how="abort", axis=1)
    d("px_fault_cont_8_c_split_p1", "P-X", "8", "C", "M-8", case="fault_cont", split=1, part=1); d("px_fault_last_8_c_split_p0_abort", "P-X", "8", "C", "M-8", case="fault_last", split=1, part=0, how="abort")
    for size, cfg in (("8", "C"), ("8", "H"), ("16", "C")): d(f"px_fault_single_ref_{size}_{cfg.lower()}", "P-X", size, cfg, "M-8", case="fault_single_ref")
    d("px_abort_live_8_c", "P-X", "8", "C", "M-8", case="abort_live"); d("px_abort_live_8_h", "P-X", "8", "H", "M-8", case="abort_live"); d("px_abort_live_16_c_split_p1", "P-X", "16", "C", "M-8", case="abort_live", split=1, part=1)
    d("px_abort_final_8_c", "P-X", "8", "C", "M-8", case="abort_final"); d("px_abort_final_16_c", "P-X", "16", "C", "M-8", case="abort_final"); d("px_abort_final_8_c_split_p1", "P-X", "8", "C", "M-8", case="abort_final", split=1, part=1)
    d("px_abort_staged_8_c", "P-X", "8", "C", "M-8", case="abort_staged"); d("px_abort_then_start_8_c", "P-X", "8", "C", "M-8", case="abort_then_start"); d("px_abort_then_start_16_c", "P-X", "16", "C", "M-8", case="abort_then_start")
    d("px_earlier_completion_8_c", "P-X", "8", "C", "M-8", case="earlier_completion"); d("px_earlier_completion_8_h", "P-X", "8", "H", "M-8", case="earlier_completion")
    d("px_ack_states_8_c", "P-X", "8", "C", "M-8", case="ack_states"); d("px_refusal_no_effect_8_c", "P-X", "8", "C", "M-7", case="refusal_no_effect_live"); d("px_refusal_no_effect_16_h", "P-X", "16", "H", "M-7", case="refusal_no_effect_live")
    d("px_mode_8_c", "P-X", "8", "C", "M-3", case="mode"); d("px_mode_16_c", "P-X", "16", "C", "M-3", case="mode")
    d("px_cross_p0_8_c", "P-X", "8", "C", "M-11", case="cross", split=1, part=0); d("px_cross_p1_abort_8_c", "P-X", "8", "C", "M-11", case="cross", split=1, part=1, how="abort"); d("px_cross_p0_last_16_c", "P-X", "16", "C", "M-11", case="cross", split=1, part=0, at=2)
    # ---- P-N (30): the bounded multi-K differential set (M-10, M-6)
    q = 0
    for size, cfg, n, K, extra in ([("4", "C", 10, 40, {}), ("4", "C", 10, 40, dict(bp=40)), ("4", "C", 8, 40, dict(split=1, part=1)), ("4", "C", 8, 129, dict(fixK=1)), ("4", "H", 10, 40, {}), ("4", "H", 8, 40, dict(split=1, part=0, bp=25)),
                                    ("8", "C", 8, 160, {}), ("8", "C", 8, 160, dict(bp=30)), ("8", "H", 8, 160, dict(split=1, part=1)), ("8", "C", 6, 300, dict(nb=None))] +
                                   [("16", "C", 5, 2000, {}), ("16", "C", 5, 1000, dict(bp=30)), ("16", "C", 5, 800, dict(split=1, part=1)), ("16", "C", 5, 800, dict(split=1, part=0, bp=20)), ("16", "C", 6, 129, dict(fixK=1)),
                                    ("16", "C", 6, 500, {}), ("16", "C", 4, 1500, {}), ("16", "C", 6, 256, dict(fixK=1)), ("16", "H", 5, 1000, {}), ("16", "H", 5, 800, dict(bp=30)), ("16", "H", 5, 600, dict(split=1, part=1)), ("16", "H", 6, 300, {})] +
                                   [("64", "C", 2, 400, {}), ("64", "C", 2, 300, dict(bp=25)), ("64", "C", 2, 300, dict(split=1, part=1)), ("64", "C", 2, 300, dict(split=1, part=0)), ("64", "C", 2, 129, dict(fixK=1)), ("64", "C", 2, 260, {}),
                                    ("64", "H", 2, 300, {}), ("64", "H", 2, 200, dict(split=1, part=1, bp=20))]):
        kinds = [ALLK[(q + i) % 6] for i in range(3)]; slacks = [["mix", 0, 1], [24, 25, "mix"], [0, 2, 40], ["mix", "mix", 8]][q % 4]
        d(f"pn_{q:02d}_{size}_{cfg.lower()}", "P-N", size, cfg, "M-10", n=n, K=K, kinds=kinds, slacks=slacks, **extra); q += 1
    # ---- P-S (12): two simultaneously live products, one per partition (M-11, docs/269 section 2.1)
    for c in ("alternate", "random", "nested", "simultaneous", "finalize_while_live", "backpressure", "mode"): d(f"ps_{c}_8_c", "P-S", "8", "C", "M-11", case=c)
    d("ps_fault_p0_8_c", "P-S", "8", "C", "M-11", case="fault", part=0); d("ps_abort_p1_8_c", "P-S", "8", "C", "M-11", case="abort", part=1); d("ps_random_16_c_bp", "P-S", "16", "C", "M-11", case="random", bp=30, n=2)
    d("ps_random_64_c_bp", "P-S", "64", "C", "M-11", case="random", bp=20, n=1); d("ps_fault_p1_abort_64_c", "P-S", "64", "C", "M-11", case="fault", part=1, how="abort", at=1)
    # ---- P-E (6, supporting): observation only
    d("pe_k_zero_8_h", "P-E", "8", "H", "VO-6", case="k_zero"); d("pe_k_above_kmax_8_h", "P-E", "8", "H", "VO-6", case="k_above_kmax")
    d("pe_leave_4k_c", "P-E", "4k", "C", "S-4", case="leave", n=2, K=300); d("pe_leave_8_c", "P-E", "8", "C", "S-4", case="leave", n=3, K=200); d("pe_leave_16_c", "P-E", "16", "C", "S-4", case="leave", n=2, K=600); d("pe_leave_64_c", "P-E", "64", "C", "S-4", case="leave", n=1, K=400)
    P0 = list(P); P = [p for p in P if "diagnostic_of" not in p]
    from collections import Counter
    c = Counter(p["group"] for p in P); assert c == Counter({"P-H": 52, "P-R": 30, "P-L": 28, "P-K": 18, "P-X": 36, "P-N": 30, "P-S": 12, "P-E": 6}), c
    assert len({p["name"] for p in P}) == len(P) == PLANNED["mandatory"] + PLANNED["supporting"] and sum(PLANNED.values()) == CEILING
    by = {p["name"]: p for p in P}
    for name, n, why in RERUNS:                                     # contingency reruns: a NEW name, the same run; each is one of the 24
        q = dict(by[name]); q["name"] = f"{name}__r{n}"; q["rerun_of"] = name; q["rerun_reason"] = why; P.append(q)
    for q in DIAG: P.append(dict(q, group="P-X", config="C", serves="M-8", allocation="SIM-M", bench="directed4"))
    # ---- Stage 4.1 (docs/275): on the final engine E2 unless `engine_rev` names another; new names; preregistered before their first attempt
    def s41(name, alloc, **kw): P.append(dict(dict(name=name, allocation=alloc, stage="4.1"), **kw))
    life = lambda case, size, cfg="C", **x: dict(group="S41-LIFE", bench="directed4", size=size, config=cfg, serves="M-8, M-6", args=dict(case=case, **x))
    for nm, kw in (("life_abort_live_8_c", life("abort_live", "8")), ("life_abort_live_16_c", life("abort_live", "16")), ("life_abort_live_64_c", life("abort_live", "64")),
                   ("life_abort_final_8_c", life("abort_final", "8")), ("life_abort_staged_8_c", life("abort_staged", "8")), ("life_fault_ack_abort_8_c", life("fault_ack_abort", "8")),
                   ("life_fault_ack_abort_8_h", life("fault_ack_abort", "8", "H")), ("life_abort_live_split_p1_8_c", life("abort_live", "8", split=1, part=1))):
        s41(nm, "S41-LIFE", **kw)
    s41("mon_abort_then_start_8_c", "S41-MON", seed_name="mon_abort_then_start", **life("abort_then_start", "8"))
    s41("mon_abort_then_start_8_c__e0", "S41-MON", seed_name="mon_abort_then_start", engine_rev="b2047b0", expect="NEGATIVE", **life("abort_then_start", "8"))      # discriminating control: the SAME script on the first engine, which lacks AM-31: the monitor must fire
    for n_, al in (("ph1_two_tiles", "S41-MON"), ("pr_sd_ir13_abort_in_use", "S41-MON"), ("pk_refusals_8_c", "S41-K"), ("pk_refusals_16_c", "S41-K"), ("px_fault_first_8_c", "S41-K"), ("px_fault_last_8_c", "S41-K"),
                   ("px_refusal_no_effect_8_c", "S41-K"), ("pk_unequal_64_c", "S41-K"), ("ps_fault_p0_8_c", "S41-SPLIT"), ("ps_abort_p1_8_c", "S41-SPLIT"), ("ps_random_8_c", "S41-SPLIT"), ("ps_nested_8_c", "S41-SPLIT"),
                   ("ps_backpressure_8_c", "S41-SPLIT"), ("ps_mode_8_c", "S41-SPLIT"), ("ps_random_64_c_bp", "S41-SPLIT"), ("ps_fault_p1_abort_64_c", "S41-SPLIT")):
        q = dict(by[n_]); q.update(name=n_ + "__e2", allocation=al, stage="4.1", rerun_of=n_, rerun_reason="Stage 4.1 re-establishment on the final engine E2"); P.append(q)
    assert sum(1 for p in P if p.get("stage") == "4.1") <= CEILING_S41 and all(sum(1 for p in P if p["allocation"] == a) <= v["total"] for a, v in ALLOC.items() if a.startswith("S41"))
    assert len(RERUNS) + len(DIAG) <= PLANNED["contingency"] and all(by[n]["group"] != "P-E" for n, _, _ in RERUNS) and len({p["name"] for p in P}) == len(P)
    return P


if __name__ == "__main__":
    os.makedirs(os.path.join(ROOT, "results", "pe2_s4"), exist_ok=True)
    json.dump(dict(ceiling=CEILING, planned=PLANNED, allocations=ALLOC, sim=sim()), open(os.path.join(ROOT, "results", "pe2_s4", "plan_sim.json"), "w"), indent=1); print(len(sim()), "runs")
