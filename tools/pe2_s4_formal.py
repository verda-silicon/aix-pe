#!/usr/bin/env python3
"""PE-2 Stage 4 formal and structural checks (preregistration docs/272; contract S4C r3; matrix docs/269).

    python3 tools/pe2_s4_formal.py plan             -> results/pe2_s4/plan_formal.json (builds and runs nothing)
    python3 tools/pe2_s4_formal.py run <ALLOC>      the checks of ONE allocation, each ONCE, in the preregistered order, through tools/pe2_exec.py policy 2

Allocations in solver-seconds, separate and non-transferable (docs/269 section 4): MA-2 760, MA-3 750, MA-4 1,040, MA-5 760, MA-6 1,050, MA-7 1,440, MA-8 570, MA-1 2,520;
MA-9 is structural (no solver; cost 0). 300 s per check at most. There is no retry entry: a reformulated check is a NEW name in a committed amendment (AMEND below).
PREFLIGHT: tools; plan, preregistration, harness and tools committed unchanged; every model of the batch built and audited (property counts, assumption names, cut points,
configuration read-back) before the first solver process. Models: the control abstraction formal/pe2_pd/stubs.sv around an instrumented copy of ENG-P (one include line
before `endmodule`); the cell model is the pinned mx_cell. ENG-P has exactly the parameter list of ENG-R: its read-back is checked against the candidate entry of
mx_stream_r in the Stage 3 parameter map."""
import json, os, re, shutil, subprocess, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__)]
import vinfra as V, cprov as CP, pe2_exec as X, pe2_s3_formal as F, pe2_s3c as C, pe2_s3f as Fn, pe2_cc as CC, pe2_fc_struct as S  # noqa: E402

STAGE = "pe2_s4"; RES = os.path.join(ROOT, "results", STAGE); BUILD = os.path.join(ROOT, "build", STAGE, "formal"); LEDGER = os.path.join(RES, "formal_ledger.jsonl")
ALLOC = {"MA-1": dict(total=2520, per_job=600), "MA-2": dict(total=760, per_job=300), "MA-3": dict(total=750, per_job=300), "MA-4": dict(total=1040, per_job=300), "MA-5": dict(total=760, per_job=300),
         "MA-6": dict(total=1050, per_job=300), "MA-7": dict(total=1440, per_job=300), "MA-8": dict(total=570, per_job=300), "MA-9": dict(total=0, per_job=0), "SA-1": dict(total=1800, per_job=300), "DG": dict(total=600, per_job=100)}
F4 = "formal/pe2_s4/"; ENGP = "pe2/stage4/rtl/mx_stream_p.v"; TOP = F4 + "fc_top_p.sv"; CTOP = F4 + "ctl_top_p.sv"; PROPS = F4 + "engp_props.vh"; CELLB = F4 + "cell_bound_p.sv"; STUBS = F.STUBS; SNAPR = F.SNAPR
ENV = ["a_reset", "a_shape0", "a_shape1"]; SYM = ["dut.a_ixr", "dut.a_ixc"]; SIZES = F.SIZES
ROOTS = Fn.ROOTS + ["ack_ok", "ack_refused", "prod_state", "ka_state"]
NLIST = 31                                                          # lines of the lifecycle list per partition (formal/pe2_s4/engp_props.vh, `S4_L): 60 in a model
# property groups: (define, own assertions per model, covers per model, the lifecycle list is asserted here)
GROUPS = {"lc": ("S4_LC", 2 * 8, 2 * 3, True), "k": ("S4_K", 2 * 14, 2 * 3, False), "sc": ("S4_SC", 2 * 16, 2 * 2, False), "fl": ("S4_FL", 2 * 11, 2 * 2, False),
          # Stage 4.1 (docs/275): the split scale-association models and the ghost group; define lists
          "sca": (["S4_SC", "S4_SCA"], 2 * 5, 2 * 1, False), "scb": (["S4_SC", "S4_SCB"], 2 * 1, 2 * 1, False), "scc": (["S4_SC", "S4_SCC"], 2 * 2, 2 * 1, False), "scd": (["S4_SC", "S4_SCD"], 2 * 5, 2 * 1, False),
          "gh": ("S4_GH", 2 * 20, 2 * 3, False)}
CUTS = {"4x4k4": [], "16x16k128": [], "64x64k128": C.CUT1}           # route T-b at 64 x 64: the row-conflict stall is a free input (a sound over-approximation; abstraction AB-1 of Stage 3)
SRC = ["tools/pe2_s4_formal.py", "tools/pe2_exec.py", "tools/pe2_s3f.py", "tools/pe2_s3c.py", "tools/pe2_s3_formal.py", "tools/pe2_cc.py", "tools/pe2_fc_struct.py", "tools/vinfra.py", "tools/cprov.py", CP.MAP_FILE_S3, CP.CAND_FILE,
       ENGP, TOP, CTOP, PROPS, CELLB, STUBS, F4 + "pm1_top.sv", F4 + "pm2_top.sv", F4 + "pm_obs.sv", F.ENGR, "formal/pe2_fc/stubs_leaf.sv", SNAPR + "mx_stream.v", "formal/pe2_pd/cell_ctl.vh", SNAPR + "mx_cell.v", SNAPR + "win2f32.v"]
A2 = "docs/272 amendment 2"
AMEND = [                                                           # reformulated checks: NEW names, committed before they are started, each with its reason
    dict(name="lc_cover_4x4k4__r2", allocation="MA-2", model="lc:4x4k4", mode="cover", depth=26, limit=60, needs=[], reason=A2 + ": lc_cover_4x4k4 was classified VACUOUS by a RUNNER defect: covers were counted by source line, which merges the two partitions; the solver log shows all six reached and status PASSED. Counting is now by cover cell. The recorded class stays VACUOUS"),
    dict(name="cb_base__r2", allocation="MA-4", model="cell", mode="bmc", depth=2, limit=100, needs=[], reason=A2 + ": cb_base (depth 6) TIMED OUT at 30 s; the base case of a depth-2 induction needs depth 2 only"),
    dict(name="cb_ind__r2", allocation="MA-4", model="cell", mode="induction", depth=2, limit=100, needs=["cb_base__r2"], reason=A2 + ": the step was preregistered at depth 1, which has no induction hypothesis (a mistake recorded in Stage 3 as S3-A1 and repeated here)"),
    dict(name="pm1_ind_4x4k4__r2", allocation="MA-1", model="pm1:4x4k4", mode="induction", depth=2, limit=30, needs=["pm1_base_4x4k4"], reason=A2 + ": pm1_ind_4x4k4 FAILED at depth 1, which has no induction hypothesis (Stage 3 S3-A1, repeated)"),
    dict(name="pm2_ind_4x4k4__r2", allocation="MA-1", model="pm2:4x4k4", mode="induction", depth=2, limit=30, needs=["pm2_base_4x4k4"], reason=A2 + ": as pm1_ind_4x4k4__r2"),
    # ---- Stage 4.1 (plan of record docs/275)
    dict(name="pm2_ind_4x4k4__trace", allocation="MA-1", model="pm2:4x4k4", mode="induction", depth=2, limit=30, needs=[], trace=True, expect="NEGATIVE",
         reason="docs/275 T1: DIAGNOSTIC. The identical model and depth of pm2_ind_4x4k4__r2 (which FAILED on e_data) with the counterexample written; expected to fail again (expect NEGATIVE). Its result is a diagnosis, never evidence for a criterion"),
]


def plan():
    P = []
    def j(name, alloc, model, mode, depth, limit, needs=(), **kw):
        P.append(dict(name=name, allocation=alloc, model=model, mode=mode, depth=depth, limit=limit, needs=list(needs), **kw))
    # MA-4: the cell-level bound to 32,768 terms (M-5, premise B-1); independent of everything else
    j("cb_base", "MA-4", "cell", "bmc", 6, 30); j("cb_ind", "MA-4", "cell", "induction", 1, 30, needs=["cb_base"]); j("cb_cover", "MA-4", "cell", "cover", 8, 30); j("cb_canary", "MA-4", "cell_canary", "bmc", 8, 30, expect="NEGATIVE")
    # MA-9: abstraction correspondence of ENG-P (M-12), structural: negative control first, then small to large
    j("st_neg_4x4k4", "MA-9", "refneg:4x4k4", "structural", 0, 0, expect="NEGATIVE")
    for s in SIZES:
        j(f"st_ref_{s}", "MA-9", f"ref:{s}", "structural", 0, 0); j(f"st_xc_{s}", "MA-9", f"xc:{s}", "structural", 0, 0)
        if s != "16x16k128": j(f"st_inst_{s}", "MA-9", f"inst:{s}", "structural", 0, 0)
    # MA-1: product machines (M-1: ENG-P tied off against the existing engine; M-2: ENG-P with free shared references against ENG-R). The one 600 s limit (pm1 step at
    # 64 x 64) is the exception justified in docs/272 section 3: the same property kind completed in 396.8 s (Stage 3 f1_eq_ind_64x64k128); no other check exceeds 300 s
    for v in ("pm1", "pm2"):
        j(f"{v}_base_4x4k4", "MA-1", f"{v}:4x4k4", "bmc", 6, 30); j(f"{v}_ind_4x4k4", "MA-1", f"{v}:4x4k4", "induction", 1, 30, needs=[f"{v}_base_4x4k4"])
        j(f"{v}_cover_4x4k4", "MA-1", f"{v}:4x4k4", "cover", 14, 30); j(f"{v}_canary_4x4k4", "MA-1", f"{v}_canary:4x4k4", "bmc", 14, 30, expect="NEGATIVE")
        j(f"{v}_base_16x16k128", "MA-1", f"{v}:16x16k128", "bmc", 2, 60, needs=[f"{v}_ind_4x4k4__r2"]); j(f"{v}_ind_16x16k128", "MA-1", f"{v}:16x16k128", "induction", 2, 60, needs=[f"{v}_base_16x16k128"])      # amendment 2: depth 2; the 4 x 4 step is __r2
        j(f"{v}_base_64x64k128", "MA-1", f"{v}:64x64k128", "bmc", 2, 300, needs=[f"{v}_ind_16x16k128"]); j(f"{v}_ind_64x64k128", "MA-1", f"{v}:64x64k128", "induction", 2, 600 if v == "pm1" else 300, needs=[f"{v}_base_64x64k128"])
    # property groups: lifecycle first (its list is assumed by the others)
    for g, alloc in (("lc", "MA-2"), ("k", "MA-3"), ("sc", "MA-6"), ("fl", "MA-7")):
        lc = (lambda s: [f"lc_base_{s}", f"lc_ind_{s}"]) if g != "lc" else (lambda s: [])      # every check of a group that ASSUMES the lifecycle list needs it established at that size (review finding 4)
        j(f"{g}_base_4x4k4", alloc, f"{g}:4x4k4", "bmc", 10, 30, needs=lc("4x4k4")); j(f"{g}_ind_4x4k4", alloc, f"{g}:4x4k4", "induction", 2, 30, needs=[f"{g}_base_4x4k4"] + lc("4x4k4"))
        j(f"{g}_cover_4x4k4", alloc, f"{g}:4x4k4", "cover", 26, 60, needs=lc("4x4k4")); j(f"{g}_canary_4x4k4", alloc, f"{g}_canary:4x4k4", "bmc", 26, 30, expect="NEGATIVE", needs=lc("4x4k4"))
        j(f"{g}_base_16x16k128", alloc, f"{g}:16x16k128", "bmc", 4, 60, needs=[f"{g}_ind_4x4k4"] + lc("16x16k128")); j(f"{g}_ind_16x16k128", alloc, f"{g}:16x16k128", "induction", 2, 60, needs=[f"{g}_base_16x16k128"] + lc("16x16k128"))
        j(f"{g}_base_64x64k128", alloc, f"{g}:64x64k128", "bmc", 4, 100, needs=[f"{g}_ind_16x16k128"] + lc("64x64k128")); j(f"{g}_ind_64x64k128", alloc, f"{g}:64x64k128", "induction", 2, 280, needs=[f"{g}_base_64x64k128"] + lc("64x64k128"))
    P += [dict(p) for p in AMEND]
    P += plan41()
    for a, v in ALLOC.items():
        L = [p["limit"] for p in P if p["allocation"] == a and "reason" not in p and p.get("stage") != "4.1"]
        assert not L or (max(L) <= v["per_job"] and sum(L) <= v["total"]), a
    assert [p["name"] for p in P if p["limit"] > 300] == ["pm1_ind_64x64k128", "e2_pm1_ind_64x64k128", "e2_pm2m_ind_64x64k128"]      # amendment 5: the pm2m 64 x 64 step (justified in plan41)
    assert not check_plan_depths(P), check_plan_depths(P)
    for a, v in ALLOC.items():                                      # with the amendments: still inside each allocation (Stage 4.1 checks against the released remainder, in plan41)
        assert sum(p["limit"] for p in P if p["allocation"] == a and p.get("stage") != "4.1") <= v["total"], a
    assert len({p["name"] for p in P}) == len(P)
    return P


# ---------------------------------------------------------------- Stage 4.1 (plan of record docs/275): checks on the final engine E2, preregistered here
REMAINDER = {"MA-1": 1959.3, "MA-2": 682.6, "MA-3": 719.5 + 320.0, "MA-4": 958.3, "MA-5": 760.0, "MA-6": 930.0, "MA-7": 1412.3, "MA-8": 570.0, "MA-9": 0}      # released by docs/274 section 14 (after the Stage 4 attempts and the T1 diagnostic)
SUPERSEDED_41 = {"sc_ind_4x4k4", "sc_base_16x16k128", "sc_ind_16x16k128", "sc_base_64x64k128", "sc_ind_64x64k128", "pm2_base_16x16k128", "pm2_ind_16x16k128", "pm2_base_64x64k128", "pm2_ind_64x64k128"}      # never started; replaced by Stage 4.1 checks


def plan41():
    P = []
    def j(name, alloc, model, mode, depth, limit, needs=(), **kw):
        P.append(dict(name=name, allocation=alloc, model=model, mode=mode, depth=depth, limit=limit, needs=list(needs), stage="4.1", **kw))
    lc = lambda s: [f"e2_lc2_base_{s}", f"e2_lc2_ind_{s}"]
    def ladder(pre, g, alloc, L, assumes_lc=True):                 # L: 4x4 (base, ind, cover, canary), 16 (base, ind), 64 (base, ind)
        need = lc if assumes_lc else (lambda s: [])
        j(f"{pre}_base_4x4k4", alloc, f"{g}:4x4k4", "bmc", 10, L[0], need("4x4k4")); j(f"{pre}_ind_4x4k4", alloc, f"{g}:4x4k4", "induction", 2, L[1], [f"{pre}_base_4x4k4"] + need("4x4k4"))
        j(f"{pre}_cover_4x4k4", alloc, f"{g}:4x4k4", "cover", 26, L[2], need("4x4k4")); j(f"{pre}_canary_4x4k4", alloc, f"{g}_canary:4x4k4", "bmc", 26, L[3], need("4x4k4"), expect="NEGATIVE")
        j(f"{pre}_base_16x16k128", alloc, f"{g}:16x16k128", "bmc", 4, L[4], [f"{pre}_ind_4x4k4"] + need("16x16k128")); j(f"{pre}_ind_16x16k128", alloc, f"{g}:16x16k128", "induction", 2, L[5], [f"{pre}_base_16x16k128"] + need("16x16k128"))
        j(f"{pre}_base_64x64k128", alloc, f"{g}:64x64k128", "bmc", 4, L[6], [f"{pre}_ind_16x16k128"] + need("64x64k128")); j(f"{pre}_ind_64x64k128", alloc, f"{g}:64x64k128", "induction", 2, L[7], [f"{pre}_base_64x64k128"] + need("64x64k128"))
    ladder("e2_lc2", "lc", "MA-2", (30, 30, 60, 30, 60, 60, 100, 240), assumes_lc=False)      # amendment 3: the lifecycle list with p_slot_su (e2_lc_* 4 x 4 recorded below, superseded)
    for nm, mode, d, lim, ex in (("e2_lc_base_4x4k4", "bmc", 10, 30, "PASS"), ("e2_lc_ind_4x4k4", "induction", 2, 30, "PASS"), ("e2_lc_cover_4x4k4", "cover", 26, 60, "PASS"), ("e2_lc_canary_4x4k4", "bmc", 26, 30, "NEGATIVE")):
        j(nm, "MA-2", "lc_canary:4x4k4" if "canary" in nm else "lc:4x4k4", mode, d, lim, expect=ex, superseded_by="e2_lc2")
    ladder("e2_fl", "fl", "MA-7", (30, 30, 60, 30, 60, 60, 100, 240))
    ladder("s41_gh", "gh", "MA-7", (30, 30, 60, 30, 60, 60, 100, 280))
    ladder("s41_sca", "sca", "MA-5", (30, 30, 60, 30, 40, 60, 40, 130)); ladder("s41_scc", "scc", "MA-5", (30, 30, 60, 30, 40, 60, 40, 50))
    ladder("s41_scb", "scb", "MA-6", (30, 30, 60, 30, 40, 60, 40, 130)); ladder("s41_scd", "scd", "MA-6", (30, 30, 60, 30, 40, 60, 40, 130))
    for v, alloc, l64 in (("pm1", "MA-1", 600), ("pm2", "MA-1", 300), ("rel", "MA-3", 300)):     # pm1 at 64 x 64: the 600 s exception of docs/272 section 3 (completed in 487.5 s on E1)
        # amendment 3: pm2 and rel with the launch-comparison memories compared (e2_pm2_* / s41_rel_* 4 x 4 recorded below)
        pre = {"pm1": "e2_pm1", "pm2": "e2_pm2m", "rel": "s41_relm"}[v]; b64 = 80 if v == "rel" else 60 if v == "pm1" else 300      # rel: 130 -> 80 by amendment (before its start), to fit MA-3 with the diagnostic and the cover rerun
        j(f"{pre}_base_4x4k4", alloc, f"{v}:4x4k4", "bmc", 6, 30); j(f"{pre}_ind_4x4k4", alloc, f"{v}:4x4k4", "induction", 2, 30, [f"{pre}_base_4x4k4"])
        j(f"{pre}_cover_4x4k4", alloc, f"{v}:4x4k4", "cover", 14, 60 if v == "rel" else 30); j(f"{pre}_canary_4x4k4", alloc, f"{v}_canary:4x4k4", "bmc", 14, 30, expect="NEGATIVE")
        j(f"{pre}_base_16x16k128", alloc, f"{v}:16x16k128", "bmc", 2, 60, [f"{pre}_ind_4x4k4"]); j(f"{pre}_ind_16x16k128", alloc, f"{v}:16x16k128", "induction", 2, 60, [f"{pre}_base_16x16k128"])
        j(f"{pre}_base_64x64k128", alloc, f"{v}:64x64k128", "bmc", 2, b64, [f"{pre}_ind_16x16k128"]); j(f"{pre}_ind_64x64k128", alloc, f"{v}:64x64k128", "induction", 2, l64, [f"{pre}_base_64x64k128"])
    for pre, v, alloc in (("e2_pm2", "pm2", "MA-1"), ("s41_rel", "rel", "MA-3")):          # the started 4 x 4 checks of the superseded models, kept as records
        j(f"{pre}_base_4x4k4", alloc, f"{v}:4x4k4", "bmc", 6, 30, superseded_by=pre + "m"); j(f"{pre}_ind_4x4k4", alloc, f"{v}:4x4k4", "induction", 2, 30, superseded_by=pre + "m")
        j(f"{pre}_cover_4x4k4", alloc, f"{v}:4x4k4", "cover", 14, 60 if v == "rel" else 30, superseded_by=pre + "m"); j(f"{pre}_canary_4x4k4", alloc, f"{v}_canary:4x4k4", "bmc", 14, 30, expect="NEGATIVE", superseded_by=pre + "m")
    j("e2_st_neg_4x4k4", "MA-9", "refneg:4x4k4", "structural", 0, 0, expect="NEGATIVE")
    for s in SIZES:
        j(f"e2_st_ref_{s}", "MA-9", f"ref:{s}", "structural", 0, 0); j(f"e2_st_xc_{s}", "MA-9", f"xc:{s}", "structural", 0, 0)
        if s != "16x16k128": j(f"e2_st_inst_{s}", "MA-9", f"inst:{s}", "structural", 0, 0)
    for nm, alloc, model in (("e2_lc_ind_4x4k4", "MA-2", "lc:4x4k4"), ("e2_pm2_ind_4x4k4", "MA-1", "pm2:4x4k4"), ("s41_rel_ind_4x4k4", "MA-3", "rel:4x4k4")):      # amendment: the three failed steps, re-run with the counterexample written
        j(nm + "__trace", alloc, model, "induction", 2, 30, trace=True, expect="NEGATIVE", reason=f"DIAGNOSTIC of {nm} (failed): the identical model and depth with the counterexample written; never evidence")
    for v, alloc in (("e2_pm1", "MA-1"),):                                              # amendment, erratum E-3: the cover classified VACUOUS by the runner (the solver reached every cover); pm2 and rel: covered by their new ladders
        j(f"{v}_cover_4x4k4__r2", alloc, f"{v.split('_')[1]}:4x4k4", "cover", 14, 30, reason="erratum E-3: runner miscount of labelled covers")
    for s in ("4x4k4", "64x64k128"):                                 # amendment: the property file was edited while e2_st_inst_* ran; which version their models used cannot be shown: run again on the final file
        j(f"e2_st_inst_{s}__r2", "MA-9", f"inst:{s}", "structural", 0, 0, reason="e2_st_inst_* ran while the property file was being edited (manifest hash 2e641f7b; the model may have been built from 87f8e61f); repeated on the committed file")
    # ---- Stage 4.2 (decision docs/278 section 4): the approved transfer MA-3 + 320 s / SA-1 - 320 s (SA-1: 1,800 -> 1,480; supporting work only, no mandatory criterion
    # depends on it) and the K-accounting reproof on E2, preregistered in docs/275 amendment 1. The K group of docs/272 unchanged; limits within the adjusted MA-3
    # (the same group needed 30.5 s in all on E1)
    ladder("e2_k", "k", "MA-3", (30, 30, 60, 30, 60, 60, 100, 250))
    # ---- amendment 4 (docs/276 section 8), committed before any of these is started. Each reformulation is a NEW name with a discriminating reason (docs/274 sections 8, 14);
    # every log is now the check's own (erratum E-4) and a timeout records the last step started. No assumption, assertion or harness line changes.
    A4 = "docs/276 section 8 amendment 4: "
    j("s41_gh_ind_4x4k4__trace", "MA-7", "gh:4x4k4", "induction", 2, 30, trace=True, expect="NEGATIVE", reason=A4 + "DIAGNOSTIC of s41_gh_ind_4x4k4 (failed on gh_release_once): the identical model and depth with the counterexample written; never evidence")
    j("s41_relm_base_4x4k4__r2", "MA-3", "rel:4x4k4", "bmc", 3, 40, reason=A4 + "s41_relm_base_4x4k4 (depth 6) TIMED OUT at 30 s; the base case of a depth-2 step needs depth 3 at most (precedent cb_base__r2); the log now shows the step reached")
    j("s41_relm_ind_4x4k4__r2", "MA-3", "rel:4x4k4", "induction", 2, 150, ["s41_relm_base_4x4k4__r2"], reason=A4 + "never started (its base timed out); limit 30 -> 150 before its start: the step of the memory-compared product machine (e2_pm2m) did not complete in 30 s")
    j("s41_relm_canary_4x4k4__r2", "MA-3", "rel_canary:4x4k4", "bmc", 8, 40, expect="NEGATIVE", reason=A4 + "s41_relm_canary_4x4k4 (depth 14) TIMED OUT at 30 s; the relation's covers are all reached by step 6 (s41_relm_cover_4x4k4), so depth 8 holds the first divergence an accepted-in-A-only action can cause")
    j("e2_pm2m_ind_4x4k4__r2", "MA-1", "pm2:4x4k4", "induction", 2, 240, ["e2_pm2m_base_4x4k4"], reason=A4 + "e2_pm2m_ind_4x4k4 TIMED OUT at 30 s (its kept log was another check's: erratum E-4); the step has never completed with the memories compared: one attempt at 240 s whose log records the step reached (the discriminating datum: a step that stalls in step 0 or 1 versus a slow final solve)")
    j("s41_scd_base_4x4k4__r2", "MA-6", "scd:4x4k4", "bmc", 3, 60, lc("4x4k4"), reason=A4 + "s41_scd_base_4x4k4 (depth 10) TIMED OUT at 30 s; depth 3 suffices for the base of a depth-2 step")
    j("s41_scd_canary_4x4k4__r2", "MA-6", "scd_canary:4x4k4", "bmc", 10, 90, lc("4x4k4"), expect="NEGATIVE", reason=A4 + "s41_scd_canary_4x4k4 (depth 26) TIMED OUT at 30 s; the identical false assertion fails at step 8 in the sca, scb and scc models, so depth 10 suffices")
    j("s41_scc_cover_4x4k4__r2", "MA-5", "scc:4x4k4", "cover", 20, 240, lc("4x4k4"), reason=A4 + "s41_scc_cover_4x4k4 (depth 26) TIMED OUT at 60 s with no record of its progress; one attempt whose log records the step reached (c_sc_row needs a FINAL product's row; c_sca and c_gh covers are reached by step 11)")
    j("s41_scc_base_64x64k128__r2", "MA-5", "scc:64x64k128", "bmc", 3, 150, ["s41_scc_ind_16x16k128"] + lc("64x64k128"), reason=A4 + "s41_scc_base_64x64k128 (depth 4) TIMED OUT at 40 s; depth 3 suffices for the base of a depth-2 step")
    # ---- amendment 5 (docs/276 section 9), committed before any of these is started; non-author review R-3 of the two harness corrections before the first of them
    A5 = "docs/276 section 9 amendment 5: "
    ladder("s41_gh2", "gh", "MA-7", (30, 30, 60, 30, 60, 60, 100, 280))       # the ghost group with ONE previous-slot-flag register (trace diagnosis of s41_gh_ind_4x4k4); s41_gh_* 16 x 16 / 64 x 64 withdrawn
    j("s41_relm_canary_4x4k4__r3", "MA-3", "rel_canary:4x4k4", "bmc", 8, 60, expect="NEGATIVE", reason=A5 + "erratum E-5: both earlier relation controls ran on the PLAIN relation model (the define did not reach rel_top.sv); the first effective control")
    j("s41_relm_base_16x16k128__r2", "MA-3", "rel:16x16k128", "bmc", 2, 150, ["s41_relm_ind_4x4k4__r2"], reason=A5 + "s41_relm_base_16x16k128 TIMED OUT at 40 s before the solver began step 0 (its log): one attempt at 150 s that discriminates set-up cost from a hard base case")
    j("e2_pm2m_ind_16x16k128__r2", "MA-1", "pm2:16x16k128", "induction", 2, 300, ["e2_pm2m_base_16x16k128"], reason=A5 + "e2_pm2m_ind_16x16k128 TIMED OUT at 60 s inside step 0 (its log); the 4 x 4 step needed 66.9 s, so 60 s at 16 x 16 could not have sufficed: one attempt at 300 s")
    j("s41_gh2_ind_4x4k4__trace", "MA-7", "gh:4x4k4", "induction", 2, 30, trace=True, expect="NEGATIVE", reason="docs/276 section 11 amendment 6: DIAGNOSTIC of s41_gh2_ind_4x4k4 (failed on gh_rel_slot): the identical model and depth with the counterexample written; never evidence")
    ladder("s41_gh3", "gh", "MA-7", (30, 30, 60, 30, 60, 60, 100, 280))       # amendment 7 (docs/276 section 12): the release count reset one cycle after a FIRST's acceptance (trace of s41_gh2_ind_4x4k4); s41_gh2 16 x 16 / 64 x 64 withdrawn
    j("s41_gh3_ind_4x4k4__trace", "MA-7", "gh:4x4k4", "induction", 2, 30, trace=True, expect="NEGATIVE", reason="docs/276 section 13 amendment 8: DIAGNOSTIC of s41_gh3_ind_4x4k4 (failed on gh_rel_slot): identical model and depth, counterexample written; never evidence; the last ghost diagnostic of Stage 4.1")
    ladder("s41_gh4", "gh", "MA-7", (30, 30, 60, 30, 60, 60, 100, 280))       # amendment 9 (docs/276 section 13): strengthening gh_first_noslot from the amendment 8 trace; s41_gh3 16 x 16 / 64 x 64 withdrawn
    for q in P:                                                     # amendment 4: before its start a check's limit may be raised (never lowered below a started cost); the planned ladder entries below never started
        if q["name"] in ("s41_scd_ind_4x4k4",): q["limit"] = 60
        if q["name"] == "s41_scc_ind_64x64k128": q["limit"] = 150
        if q["name"] == "s41_relm_base_16x16k128": q["limit"] = 40
        if q["name"] == "s41_relm_base_64x64k128": q["limit"] = 60
        if q["name"] == "s41_relm_ind_64x64k128": q["limit"] = 240
        if q["name"] == "s41_relm_ind_16x16k128": q["limit"] = 200             # amendment 5, before its start (the 4 x 4 step needed 87.8 s)
        if q["name"] == "e2_pm2m_ind_64x64k128": q["limit"] = 600              # amendment 5: the 600 s maximum, justified: the same property kind on pm1 needed 373.2 s on E2 (487.5 s on E1); pm2m also compares the memories
    WITHDRAWN_A5 = {"s41_relm_ind_16x16k128", "s41_gh3_base_16x16k128", "s41_gh3_ind_16x16k128", "s41_gh3_base_64x64k128", "s41_gh3_ind_64x64k128", "s41_gh2_base_16x16k128", "s41_gh2_ind_16x16k128", "s41_gh2_base_64x64k128", "s41_gh2_ind_64x64k128", "s41_gh_base_16x16k128", "s41_gh_ind_16x16k128", "s41_gh_base_64x64k128", "s41_gh_ind_64x64k128", "s41_relm_base_64x64k128", "s41_relm_ind_64x64k128"}      # never started; the relation at 64 x 64 does not fit MA-3 after the corrections
    P = [q for q in P if q["name"] not in WITHDRAWN_A5]
    names = {q["name"] for q in P}
    for q in P:                                                     # a prerequisite superseded by a reformulation is the reformulation (never the reverse)
        q["needs"] = [n + "__r2" if n + "__r2" in names and q["name"] != n + "__r2" else n for n in q["needs"]]
    started = {}                                                    # amendment 3: started checks count with their ACTUAL cost (failures included), the others with their limit
    if os.path.exists(LEDGER):
        L = [json.loads(l) for l in open(LEDGER)]; res = {e["name"]: e for e in L if e["event"] == "result"}
        started = {e["name"]: (res[e["name"]]["cost"] if e["name"] in res else e["limit"]) for e in L if e["event"] == "attempt"}
    P = [p for p in P if p["name"] in started or not p.get("superseded_by")]
    for a in REMAINDER:
        tot = sum(started.get(p["name"], p["limit"]) for p in P if p["allocation"] == a and (p["name"] in started or not superseded_by_r(p["name"], names))); assert tot <= REMAINDER[a], (a, tot)
    assert not check_plan_depths(P) and [p["name"] for p in P if p["limit"] > 300] == ["e2_pm1_ind_64x64k128", "e2_pm2m_ind_64x64k128"] and max(p["limit"] for p in P) <= 600
    assert all(p["name"] in started for p in P if p.get("superseded_by"))
    return P


def inst():
    src = open(os.path.join(ROOT, ENGP)).read(); assert src.count("endmodule") == 1; i = src.rindex("endmodule")
    out = src[:i] + f'`include "{PROPS}"\n' + src[i:]; p = os.path.join(BUILD, "src", "props", "mx_stream_p.v"); os.makedirs(os.path.dirname(p), exist_ok=True)
    if not os.path.exists(p) or open(p).read() != out: open(p, "w").write(out)
    return os.path.relpath(p, ROOT)


def records(rb, size):
    """ENG-P against the candidate entry of mx_stream_r (the same parameter list); the Stage 4 harness modules under the names the Stage 3 record function knows.
    A model without the engine (the cell model) is checked for its cell only."""
    rb = {{"mx_stream_p": "mx_stream_r", "cell_bound_p": "cell_bound"}.get(k, k): v for k, v in rb.items()}
    return F.records(rb, size, mods=("mx_stream_r",) if "mx_stream_r" in rb else ())


def canary_lines():
    """file:line prefixes of the deliberately false assertions of the property file (tag [p_canary])"""
    return [f"engp_props.vh:{i + 1}." for i, l in enumerate(open(os.path.join(ROOT, PROPS))) if l.rstrip().endswith("// [p_canary]")]


TOOLS = [os.path.join(ROOT, "tools", x) for x in ("pe2_s4_formal.py", "pe2_s3f.py", "pe2_s3c.py", "pe2_s3_formal.py", "pe2_cc.py", "pe2_fc_struct.py", "cprov.py", "vinfra.py")]


def build_group(ident):
    g, size = ident.split(":"); canary = g.endswith("_canary"); g = g.replace("_canary", ""); define, na, nc, proves_list = GROUPS[g]; cuts = CUTS[size]; work = os.path.join(BUILD, "models", ident.replace(":", "_")); memo = os.path.join(work, "built.json")
    defs = (define if isinstance(define, list) else [define]) + ["S4_ANY", "PD_RST_FREE"] + (["S4_CANARY"] if canary else [])
    key = CP.cache_key(CP.sources_closure([TOP, ENGP, STUBS, "formal/pe2_pd/cell_ctl.vh", PROPS]), TOOLS, CP.H([F.params(size), defs, cuts]))
    if os.path.exists(memo) and json.load(open(memo))["key"] == key and CP.sha(os.path.join(work, "model.smt2")) == json.load(open(memo))["sha"]:
        d = json.load(open(memo))
    else:
        if os.path.exists(work): shutil.rmtree(work)
        os.makedirs(work); rb = os.path.join(work, "rb.json"); cl = os.path.join(work, "cut.log"); t0 = time.time()
        post = [f"write_json {rb}", "flatten"] + ([f"select -assert-count 1 w:dut.{c}" for c in cuts] + [f"tee -o {cl} cutpoint " + " ".join(f"w:dut.{c}" for c in cuts)] if cuts else []) + ["opt_clean -purge"]
        el, model = V.elaborate(dict(top="fc_top", sources=[TOP, inst(), STUBS], params=F.params(size), defines=defs, post_prep=post), work)
        d = dict(key=key, sha=CP.sha(model), el=el, rb=CP.parse_yosys_json(rb), cut_made=re.findall(r"Making wire fc_top\.dut\.(\w+) a cutpoint", open(cl).read()) if cuts else [], build_seconds=round(time.time() - t0, 1)); os.remove(rb); json.dump(d, open(memo, "w"))
        rec_build(ident, d["build_seconds"], d["sha"])
    f = []; el = d["el"]; exp = dict(asserts=na + (2 if canary else 0) + (2 * NLIST if proves_list else 0), assumes=len(ENV) + len(SYM) + (0 if proves_list else 2 * NLIST), covers=nc)
    for k in ("asserts", "assumes", "covers"):
        if len(el[k]) != exp[k]: f.append(f"{ident}: PROPERTY COUNT {k}: expected {exp[k]}, elaborated {len(el[k])}")
    named = sorted(a for a in el["assumes"] if "engp_props.vh:" not in a)
    if named != sorted(ENV + SYM): f.append(f"{ident}: ENVIRONMENT ASSUMPTIONS {named}, expected {sorted(ENV + SYM)}")
    if sorted(d["cut_made"]) != sorted(cuts): f.append(f"{ident}: cut points made {d['cut_made']}, expected {cuts}")
    label = h = "-"
    try: h, label = CP.combine(records(d["rb"], size))
    except CP.Refused as e: f.append(f"{ident}: CONFIGURATION REFUSED: {str(e)[-300:]}")
    return dict(model=os.path.join(work, "model.smt2"), sha=d["sha"], el={k: len(v) for k, v in el.items()}, label=label, hash=h, cuts=cuts, defines=defs, size=size, findings=f, kind="props")


def build_cell(ident):
    canary = ident.endswith("_canary"); work = os.path.join(BUILD, "models", ident); t0 = time.time(); rb = os.path.join(work, "rb.json")
    if os.path.exists(work): shutil.rmtree(work)
    os.makedirs(work); defs = ["S4_CANARY"] if canary else []
    el, model = V.elaborate(dict(top="cell_bound_p", sources=[CELLB, SNAPR + "mx_cell.v"], params=dict(W=56), defines=defs, post_prep=[f"write_json {rb}", "flatten", "opt_clean -purge"]), work)
    d = CP.parse_yosys_json(rb); os.remove(rb); f = []; exp = dict(asserts=4 if canary else 3, assumes=2, covers=2); rec_build(ident, round(time.time() - t0, 1), CP.sha(model))
    for k in exp:
        if len(el[k]) != exp[k]: f.append(f"{ident}: PROPERTY COUNT {k}: expected {exp[k]}, elaborated {len(el[k])}")
    if sorted(el["assumes"]) != ["a_reset", "a_terms"]: f.append(f"{ident}: assumptions {el['assumes']}")
    label = h = "-"
    try: h, label = CP.combine(records(d, "cell"))
    except CP.Refused as e: f.append(f"{ident}: CONFIGURATION REFUSED: {str(e)[-300:]}")
    return dict(model=model, sha=CP.sha(model), el={k: len(v) for k, v in el.items()}, label=label, hash=h, cuts=[], defines=defs, size="cell", findings=f, kind="props")


def build_struct(ident):
    kind, size = ident.split(":"); work = os.path.join(BUILD, "struct", kind + "_" + size); recs = []; m = {}; real = [ENGP, SNAPR + "mx_cell.v", SNAPR + "win2f32.v"]; absd = [ENGP, STUBS]; t0 = time.time()
    if kind == "ref":
        for tag, src, w in (("concrete56", real, 56), ("abstract56", absd, 56), ("concrete48", real, 48)):
            m[tag], rb = CC.js10(work, tag, [CTOP] + src, "ctl_top_c", F.params(size, w)); recs += records(rb, size)
    elif kind == "inst":                                            # the instrumented copy of the property models against the plain engine, both on the abstraction
        m["plain"], rb = CC.js10(work, "plain", [CTOP] + absd, "ctl_top_c", F.params(size, 56)); recs += records(rb, size)
        m["inst"], rb = CC.js10(work, "inst", [CTOP, inst(), STUBS], "ctl_top_c", F.params(size, 56), defs="-DS4_ANY -DS4_SC -DS4_LC"); recs += records(rb, size)
    elif kind == "xc":                                              # the recipe of the recorded xc checks: converter inputs from the accumulators of their column only; cell chain; W 48 = W 56
        for w in (48, 56):
            m[w], rb = CC.js10(work, f"x_{w}", [ENGP, "formal/pe2_fc/stubs_leaf.sv"], "mx_stream_p", dict(F.params(size, w), PART=1), pre="opt_clean"); recs += records(rb, size)
    else:                                                           # negative control of the comparison: the abstraction with ONE engine parameter changed (CARB = 0)
        m["concrete56"], rb = CC.js10(work, "concrete56", [CTOP] + real, "ctl_top_c", F.params(size, 56)); recs += records(rb, size)
        m["wrong"], _ = CC.js10(work, "wrong", [CTOP] + absd, "ctl_top_c", dict(F.params(size, 56), CARB=0))
    h, label = CP.combine(recs); rec_build(ident, round(time.time() - t0, 1), "-")
    return dict(mods=m, label=label, hash=h, size=size, kind=kind, findings=[], el={}, cuts=[], defines=[], sha="-", model=None)


def ex_struct(b):
    if b["kind"] == "xc":
        return Fn.ex_struct(b)
    m = b["mods"]; pairs = {"ref": [("concrete56", "abstract56"), ("concrete56", "concrete48")], "inst": [("plain", "inst")], "refneg": [("concrete56", "wrong")]}[b["kind"]]
    cl = {t: S.closure(m[t], root_outputs=ROOTS)[0] for t in m}; out = {t: CC.brief(v) for t, v in cl.items()}; ok = True; diffs = []
    for a_, b_ in pairs:
        same, diff = S.same(cl[a_], cl[b_]); out[f"{a_}_equals_{b_}"] = same; ok = ok and same; diffs += diff[:6]
    sane = all(v["state_elements"] > 20 and len(v["roots"]) == len(ROOTS) and v["free_unnamed"] == 0 and not v["problems"] for v in cl.values())
    if not sane: raise X.Infra("closure not well formed: " + json.dumps({t: (v["state_elements"], len(v["roots"]), v["free_unnamed"], v["problems"][:3]) for t, v in cl.items()}))
    return ("PASS" if ok else "FAIL"), 0, dict(out, differences=diffs[:10], roots=ROOTS, detail=str(diffs[:3]) if not ok else "")


PM_TOP = {"pm1": F4 + "pm1_top.sv", "pm2": F4 + "pm2_top.sv", "rel": F4 + "rel_top.sv"}; PM_U0 = {"pm1": (SNAPR + "mx_stream.v", "mx_stream"), "pm2": (F.ENGR, "mx_stream_r"), "rel": (None, "mx_stream_p")}
REFR = r"^(cst|pu|hu|su|sq|wra|wrb|lc_fail|abt_done|slk_valid|slk_row|slk_col|g_row\[\d+\]\.g_stage\.su_|g_bfeed\[\d+\]\.g_stage\.(s0u|s1u))$|^(cm|cn)\[\d+\]$"      # the refinement registers
DATAR = r"^(ea_max|eb_max0|eb_max1|rra|rrb)(\[\d+\])?$"           # data reaching the launch comparison (M-2: compared, equal at cycle 0)
PRODR = r"^(pst|ppos|hn|psl|pslv|cln|snf|rpr|g_row\[\d+\]\.g_stage\.sn_)$|^(pkt|pka|prtag)\[\d+\]$"      # ENG-P's product registers: held at zero when the product inputs are
FREED = r"^(bufA|bufB0|bufB1|sea|seb)(\[\d+\])?$"                   # data reaching only the abstraction's free data (operands of the stub cells; converter scale)


def pm_base(v, size, defs, work):
    """the flattened product machine with the observer cell inserted (the recipe of tools/pe2_s3_formal.py f1_base, with the register classes of ENG-P)"""
    import pe2_fr as FR
    q = F.params(size); os.makedirs(work, exist_ok=True); il = os.path.join(work, "base.il"); js = os.path.join(work, "base.json"); rb = os.path.join(work, "rb.json"); u0src, u0mod = PM_U0[v]
    mm = {"pm2": ("ea_max", "rra", "rrb"), "rel": ("ea_max", "rra", "rrb", "sea", "seb")}.get(v, ())      # Stage 4.1 (traces e2_pm2 / s41_rel): these MEMORIES feed the launch comparison (and in rel the scale): mapped to registers and compared; the operand buffers stay memories (they reach only the abstraction's free data)
    mml = ("memory_collect\nmemory_map " + " ".join(f"pm_top/u{i}.{x}" for x in mm for i in (0, 1)) + "\n") if mm else ""
    FR.ys(f"read_verilog -formal -sv {' '.join('-D' + x for x in defs)} {PM_TOP[v]} {u0src or ''} {ENGP} {STUBS}\nchparam {' '.join(f'-set {a} {b}' for a, b in q.items())} pm_top\nhierarchy -top pm_top\nproc\nwrite_json {rb}\nflatten\nrename -top pm_top\n{mml}"
          f"write_rtlil -readable {il}\nwrite_json {js}\n", work, "base")
    par = CP.parse_yosys_json(rb); os.remove(rb); mod = json.load(open(js))["modules"]["pm_top"]; ffq = set()
    if mm:                                                          # review R-2: the memories left UNMAPPED must be exactly those that reach only free data; anything else refuses the build
        left_mem = sorted(c["parameters"].get("MEMID", "").lstrip("\\") for c in mod["cells"].values() if c["type"].startswith("$mem"))
        want = sorted(f"u{i}.{x}" for x in (("bufA", "bufB0", "bufB1") + (("sea", "seb") if v == "pm2" else ())) for i in (0, 1))
        if left_mem != want: raise V.InfraError(f"{v} memories left unmapped: {left_mem}, expected {want}")
    for cn, c in mod["cells"].items():
        if S.is_ff(c["type"]): ffq |= {b for b in c["connections"]["Q"] if isinstance(b, int)}
    reg = {n: len(wv["bits"]) for n, wv in mod["netnames"].items() if not wv.get("hide_name", 0) and not n.startswith("$") and wv["bits"] and all(isinstance(b, int) and b in ffq for b in wv["bits"])}
    grp = {k: [] for k in ("s", "a", "r", "c", "l", "x", "d", "z")}; bad = []
    cls = lambda s: "s" if s in F.CTRL_SCALAR else "a" if re.match(F.CTRL_ARRAY, s) else "r" if re.match(F.CTRL_ROW, s) else "c" if re.match(F.CTRL_COL, s) else "l" if re.match(F.CTRL_CELL, s) else ("x" if v in ("pm2", "rel") and re.match(REFR, s) else "x" if v == "rel" and re.match(PRODR, s) else "d" if v in ("pm2", "rel") and re.match(DATAR, s) else "d" if v == "rel" and re.match(FREED, s) else None)
    for n in sorted(reg):
        if n.startswith("u0.") and cls(n[3:]):
            if reg.get("u1." + n[3:]) != reg[n]: bad.append(f"{n}: no counterpart of the same width in u1")
            grp[cls(n[3:])].append((n[3:], reg[n]))
        elif v != "rel" and n.startswith("u1.") and (re.match(PRODR, n[3:]) or (v == "pm1" and re.match(F.TIED, n[3:]))): grp["z"].append((n[3:], reg[n]))
    miss = [s for s in F.CTRL_SCALAR if s not in [x[0] for x in grp["s"]]] + ([s for s in ("cst", "pu", "hu", "su", "sq", "wra", "wrb") if s not in [x[0] for x in grp["x"]]] if v == "pm2" else [])
    if bad or miss: raise V.InfraError(f"{v} register selection: " + "; ".join((bad + [f"expected register not found: {m}" for m in miss])[:8]))
    outs = [(o, len(mod["netnames"]["u0." + o]["bits"])) for o in F.OUTS]; assert all(len(mod["netnames"]["u1." + o]["bits"]) == w for o, w in outs)
    if v in ("pm2", "rel"):
        ro = ("cf_ok", "cf_refused", "st_refused", "lc_fail", "abt_done", "cfg_state", "slk_valid", "slk_row", "slk_col") if v == "pm2" else ("lc_fail", "abt_done", "cfg_state", "slk_valid", "slk_row", "slk_col")      # rel: the refusal diagnostics and the acceptance pulse differ by construction (docs/274 section 9 permits it): not compared; their effect is in the state
        r_outs = [(o, len(mod["netnames"]["u0." + o]["bits"])) for o in ro if "u0." + o in mod["netnames"]]
        assert len(r_outs) == len(ro), r_outs; outs += r_outs
    vec = lambda pre, L: "{ " + " ".join(f"\\{pre}{s}" for s, _ in reversed(L)) + " }" if L else "1'0"; wd = lambda L: max(1, sum(w for _, w in L))
    con = dict(clk="\\clk", rst_n="\\rst_n", ao=vec("u0.", outs), bo=vec("u1.", outs), z=vec("u1.", grp["z"]), d0="\\u0.done [0]", d1="\\u0.done [1]", md="\\u0.mode")
    for g, a_, b_ in (("s", "as", "bs"), ("a", "aa", "ba"), ("r", "ar", "br"), ("c", "ac", "bc"), ("l", "al", "bl"), ("x", "ax", "bx"), ("d", "ad", "bd")):
        con[a_] = vec("u0.", grp[g]); con[b_] = vec("u1.", grp[g])
    P = dict(NO=wd(outs), NS=wd(grp["s"]), NA=wd(grp["a"]), NR=wd(grp["r"]), NC=wd(grp["c"]), NL=wd(grp["l"]), NX=wd(grp["x"]), ND=wd(grp["d"]), NZ=wd(grp["z"]))
    cell = "\n".join(["  cell \\pm_obs \\u_obs"] + [f"    parameter \\{a} {b}" for a, b in P.items()] + [f"    connect \\{a} {b}" for a, b in con.items()] + ["  end"])
    new, done = FR.edit(open(il).read(), lambda it: "keep", cell); pil = os.path.join(work, "patched.il"); open(pil, "w").write(new)
    lst = {kk: os.path.join(work, kk + ".txt") for kk in ("assert", "assume", "cover")}; d = " ".join("-D" + x for x in defs)
    FR.ys(f"read_rtlil {pil}\nread_verilog -formal -sv {d} {F4}pm_obs.sv\nhierarchy -top pm_top\nprep -top pm_top\nflatten\nopt_clean\nwrite_json {js}\nopt_clean -purge\nasync2sync\nchformal -lower\ndffunmap\n" +
          "".join(f"tee -q -o {p_} select -list t:${kk}\n" for kk, p_ in lst.items()) + f"write_smt2 -wires {os.path.join(work, 'model.smt2')}\n", work, "model")
    m2 = json.load(open(js))["modules"]["pm_top"]; pub = {}; left = {}
    for n, wv in m2["netnames"].items():
        if not wv.get("hide_name", 0) and not n.startswith("$"):
            for b in wv["bits"]:
                if isinstance(b, int): pub.setdefault(b, []).append(n)
    known = lambda n: (n[:3] in ("u0.", "u1.") and (cls(n[3:]) or re.match(FREED, n[3:]) or re.match(DATAR, n[3:]) or re.match(PRODR, n[3:]) or re.match(F.TIED, n[3:]) or re.match(F.FREE_R, n[3:]))) or n in ("init", "out_ready") or n.startswith("u_obs.")
    nff = 0
    for cn, c in m2["cells"].items():
        if S.is_ff(c["type"]):
            for b in c["connections"]["Q"]:
                if isinstance(b, int):
                    nff += 1
                    if not any(known(n) for n in pub.get(b, [])): left[" | ".join(sorted(pub.get(b, ["<unnamed> " + cn]))[:3])[:120]] = 1
    if left: raise V.InfraError(f"{v} completeness: registers neither compared, held at zero, nor named: " + "; ".join(sorted(left)[:8]))
    os.remove(pil); os.remove(il); os.remove(js)
    names = lambda p_: sorted(l.strip().split("/", 1)[-1] for l in open(p_) if l.strip()) if os.path.exists(p_) else []
    return dict(el=dict(asserts=names(lst["assert"]), assumes=names(lst["assume"]), covers=names(lst["cover"])), rb=par, compared={k: len(x) for k, x in grp.items()}, compared_bits=P, register_bits_in_the_model=nff)


def build_pm(ident):
    v, size = ident.split(":"); canary = v.endswith("_canary"); v = v.replace("_canary", ""); defs = (["S4_RELCANARY"] if v == "rel" else ["S4_CANARY"]) if canary else []; work = os.path.join(BUILD, "models", ident.replace(":", "_")); t0 = time.time()
    d = pm_base(v, size, defs, work); rec_build(ident, round(time.time() - t0, 1), CP.sha(os.path.join(work, "model.smt2"))); f = []
    exp = dict(asserts=9 + (1 if canary and v != "rel" else 0), assumes=4, covers=6 if v == "rel" else 2)
    for k in exp:
        if len(d["el"][k]) != exp[k]: f.append(f"{ident}: PROPERTY COUNT {k}: expected {exp[k]}, elaborated {len(d['el'][k])}")
    if v == "pm1" and (d["compared_bits"]["NX"] != 1 or d["compared_bits"]["ND"] != 1): f.append(f"{ident}: refinement or data groups not empty in M-1")
    rb = dict(d["rb"]); top = rb.pop("pm_top", None); label = h = "-"
    try:                                                             # each engine of the machine against the candidate on its own; the cells and converters once
        eng = [("mx_stream", rb.pop("mx_stream"))] if v == "pm1" else [("mx_stream_r", rb.pop("mx_stream_r"))] if v == "pm2" else [("mx_stream_r", rb.get("mx_stream_p"))]
        recs = F.records(dict({k: x for k, x in rb.items() if k != "mx_stream_p"}, **dict(eng)), size, mods=(eng[0][0],))
        if v != "rel": recs += F.records({"mx_stream_r": rb["mx_stream_p"]}, size)
        h, label = CP.combine(recs)
    except CP.Refused as e: f.append(f"{ident}: CONFIGURATION REFUSED: {str(e)[-300:]}")
    return dict(model=os.path.join(work, "model.smt2"), sha=CP.sha(os.path.join(work, "model.smt2")), el={k: len(x) for k, x in d["el"].items()}, label=label, hash=h, cuts=[], defines=defs, size=size, findings=f, kind="props", compared=d["compared"], compared_bits=d["compared_bits"])


HISTORICAL_DEPTH1 = {"pm1_ind_4x4k4", "pm2_ind_4x4k4", "cb_ind"}   # depth-1 steps of docs/272 as first preregistered (no hypothesis; recorded, superseded)


def cover_cells(log):
    """Stage 4.1 T0: reached and unreached covers counted by COVER CELL from a solver log, and the solver's own status line"""
    reached = sorted(set(c or nm for nm, c in re.findall(r"Reached cover statement (?:in step \d+ )?at \S+: (\S+)(?: \((\S+)\))?", log)))      # erratum E-3: a LABELLED cover is logged by name only
    unreached = sorted(set(re.findall(r"Unreached cover statement at \S+: \S+(?: \((\S+)\))?", log)))
    st = "PASSED" if re.search(r"Status: (passed|PASSED)", log) else "FAILED" if re.search(r"Status: (failed|FAILED)", log) else None
    return reached, unreached, st


def log_status(log):
    """the solver's own verdict from its log: PASS | FAIL | None (no status line)"""
    return "PASS" if re.search(r"Status: (passed|PASSED)", log) else "FAIL" if re.search(r"Status: (failed|FAILED)", log) else None


KILLED = "## RUNNER: the solver process group was killed at the check's limit; the lines above are its partial output (docs/276 erratum E-4)"


def solve_kept(cmd, limit, log):
    """Stage 4.1 amendment 4 (erratum E-4): one solver job whose OWN log is always written to `log` (partial output on a timeout, with the KILLED footer).
    Same process-group handling as formal/solver.py (a timeout ends this job's processes only); unbuffered so that partial output survives the kill.
    -> (stdout, timed_out)"""
    if os.path.exists(log): os.remove(log)                              # a log of an earlier check can never be taken for this one's
    env = dict(os.environ, PYTHONUNBUFFERED="1")
    with open(log, "w") as f:
        p = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT, text=True, start_new_session=True, env=env)
        try:
            p.wait(timeout=limit); to = False
        except subprocess.TimeoutExpired:
            try: os.killpg(p.pid, 9)
            except ProcessLookupError: pass
            p.wait(); to = True
    if to:
        with open(log, "a") as f: f.write("\n" + KILLED + "\n")
    return open(log).read(), to


def smtbmc_kept(model, mode, depth, limit, log, vcd=None):
    """the result tuple of vinfra.smtbmc (identical command line and parsing) with the log kept by solve_kept"""
    cmd = ["yosys-smtbmc", "-s", "z3", "-t", str(depth)] + (["-i"] if mode == "induction" else ["-c"] if mode == "cover" else []) + (["--dump-vcd", vcd] if vcd else []) + [model]
    t0 = time.time(); out, to = solve_kept(cmd, limit, log); sec = round(time.time() - t0, 1)
    shutil.copyfile(log, os.path.join(os.path.dirname(model), f"smtbmc_{mode}.log"))
    if to: return "TIMEOUT", sec, dict(command=" ".join(cmd), last_step=last_step(out))
    steps = {n: int(st_) for st_, n in re.findall(r"Reached cover statement in step (\d+) at \S+: (\S+)", out)}
    reached = sorted(set(re.findall(r"Reached cover statement (?:in step \d+ )?at \S+: (\S+)", out))); unreached = sorted(set(re.findall(r"Unreached cover statement at \S+: (\S+)", out)))
    failed = sorted(set(re.findall(r"Assert failed in \S+: (\S+)", out)))
    st = "PASS" if log_status(out) == "PASS" else "FAIL" if log_status(out) == "FAIL" else "ERROR"
    return st, sec, dict(command=" ".join(cmd), covers_reached=reached, covers_unreached=unreached, asserts_failed=failed, cover_steps=steps, tail=out[-400:] if st == "ERROR" else "")


def last_step(log):
    """the last step the solver started, from a (partial) log: the discriminating datum of a timeout (amendment 4)"""
    s = re.findall(r"(Checking assertions in step|Trying induction in step|Checking cover reachability in step) (\d+)", log)
    return f"{s[-1][0]} {s[-1][1]}" if s else None


def dep_order(P):
    """amendment 4 (batch-order defect): a stable order in which every job comes after the jobs of the batch it needs (a reformulation is appended to the plan after its dependents)"""
    out, seen, names = [], set(), {p["name"] for p in P}; by = {p["name"]: p for p in P}
    def visit(p, stack=()):
        if p["name"] in seen: return
        assert p["name"] not in stack, ("dependency cycle", p["name"])
        for d in p["needs"]:
            if d in names: visit(by[d], stack + (p["name"],))
        seen.add(p["name"]); out.append(p)
    for p in P: visit(p)
    return out


def superseded_by_r(name, names):
    """a check is superseded when a reformulation name + '__r<n>' is in the plan (AMEND or plan41)"""
    return any(re.fullmatch(re.escape(name) + r"__r\d+", n) for n in names)


def check_plan_depths(P):
    """Stage 4.1 T0: an induction step needs depth >= 2 (depth 1 gives the step no hypothesis: Stage 3 S3-A1, repeated in docs/272). Returns findings"""
    return [f"{p['name']}: induction at depth {p['depth']} has no hypothesis" for p in P if p["mode"] == "induction" and p["depth"] < 2 and p["name"] not in HISTORICAL_DEPTH1]


def rec_build(ident, sec, sha):
    os.makedirs(RES, exist_ok=True)
    with open(os.path.join(RES, "builds.jsonl"), "a") as f: f.write(json.dumps(dict(event="build", time=time.strftime("%Y-%m-%dT%H:%M:%S"), kind="formal model / structural elaboration (yosys)", build=ident, outcome="OK", wall_s=sec, model_sha256=sha)) + "\n")


def build(m):
    k = m.split(":")[0]
    return build_cell(m) if m.startswith("cell") else build_struct(m) if k in ("ref", "refneg", "inst", "xc") else build_pm(m) if (k.startswith("pm") or k.startswith("rel")) else build_group(m)


def pre_committed():
    f = []
    def g(*a):
        r = subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True)
        if r.returncode: f.append(f"git {' '.join(a[:3])}: exit {r.returncode}: {r.stderr.strip()[:200]}")
        return r.stdout
    try:
        if json.loads(g("show", "HEAD:results/pe2_s4/plan_formal.json"))["checks"] != json.loads(json.dumps(plan())): f.append("results/pe2_s4/plan_formal.json in HEAD is not the plan of this runner")
    except Exception:
        f.append("results/pe2_s4/plan_formal.json is not committed")
    if not g("log", "--format=%H", "-1", "--", "docs/272_pe2_stage4_formal_preregistration.md").strip(): f.append("the preregistration docs/272 is not committed")
    dirty = g("status", "--short", "--", "tools", "formal", "pe2", "docs/272_pe2_stage4_formal_preregistration.md").strip()
    if dirty: f.append("uncommitted changes in the tools, the harness, the engine or the preregistration: " + dirty[:300])
    try: V.snapshot()
    except Exception as e: f.append(f"pinned snapshot: {e}")
    return f + [f"source missing: {s}" for s in SRC if not os.path.exists(os.path.join(ROOT, s))]


def run(alloc, rung=None, prefix=None):
    PL = plan(); ALLN = {q["name"] for q in PL}      # amendment 4: a reformulation (name + "__r<n>") anywhere in the plan supersedes its original
    P = [p for p in PL if p["allocation"] == alloc and (rung is None or p.get("model", "").endswith(rung) or (rung == "4x4k4" and p.get("model", "").startswith("cell"))) and (prefix is None or p["name"].startswith(prefix))]; b = X.Batch(STAGE, LEDGER, ALLOC); done = set(b.started()); P = [p for p in P if p["name"] not in done and not superseded_by_r(p["name"], ALLN) and p["name"] not in SUPERSEDED_41]; P = dep_order(P); built = {}; early = []      # a name superseded by a reformulation is not scheduled (it stays NOT_RUN)      # amendment 3: also one batch per product machine
    if not P: print(alloc, "nothing left to start"); return {}
    def pre_static():
        early.extend(C.pre_tools() + pre_committed()); return list(early)
    def pre_build():
        if early: return []
        f = []
        for m in dict.fromkeys(p["model"] for p in P):
            try: built[m] = build(m); f += built[m]["findings"]
            except Exception as e: f.append(f"model {m}: BUILD FAILED: {type(e).__name__}: {e}"[-700:])
        for m in [m for m in built if m.split(":")[0].endswith("_canary")]:      # amendment 5 (erratum E-5): a negative-control model must differ from its plain model
            plain = m.replace("_canary", "")
            try:
                if plain not in built: built[plain] = build(plain); f += built[plain]["findings"]      # review R-3 minor 6: its findings count too
                if built[plain]["sha"] == built[m]["sha"]: f.append(f"{m}: NEGATIVE CONTROL INEFFECTIVE: its model is identical to {plain} (sha {built[m]['sha'][:12]})")
            except Exception as e: f.append(f"model {plain} (control comparison): BUILD FAILED: {type(e).__name__}: {e}"[-700:])
        return f
    def job(p):
        def execute(ctx):
            m = built[p["model"]]
            man = V.manifest(STAGE, "formal__" + p["name"], [os.path.join(ROOT, x) for x in SRC], dict({k: v for k, v in p.items() if k != "name"}, model_sha256=m["sha"], cuts=m["cuts"], defines=m["defines"]), f"python3 tools/pe2_s4_formal.py run {alloc}", out=os.path.join(RES, "manifests"))
            if p["mode"] == "structural":
                stt, cost, d = ex_struct(m); return stt, cost, dict(d, manifest=man["name"], config_label=m["label"], config_hash=m["hash"], size=m["size"])
            kept = os.path.join(RES, "solver_logs", p["name"] + ".log"); os.makedirs(os.path.dirname(kept), exist_ok=True)      # amendment 4 (erratum E-4): the check's own log, written by this check only
            vcd = os.path.join(RES, "traces", p["name"] + ".vcd") if p.get("trace") else None      # Stage 4.1 T1: the identical check with the counterexample written (yosys-smtbmc --dump-vcd)
            if vcd: os.makedirs(os.path.dirname(vcd), exist_ok=True)
            stt, cost, d = smtbmc_kept(m["model"], p["mode"], p["depth"], p["limit"], kept, vcd)
            if vcd: d["trace"] = os.path.relpath(vcd, ROOT) if os.path.exists(vcd) else None
            src_log = kept; d["solver_log"] = os.path.relpath(kept, ROOT); d["solver_log_sha256"] = CP.sha(kept)
            if stt in ("PASS", "FAIL"):                                # Stage 4.1 T0: the solver's own log is the authority; a disagreement is an infrastructure failure
                lg = open(src_log).read()
                if log_status(lg) != stt: stt = "ERROR"; d["tail"] = f"runner status disagrees with the solver log ({log_status(lg)})"
                elif p["mode"] == "cover":                              # amendment 2: count reached covers by CELL (the two partitions share source-line names)
                    rc, uc, _ = cover_cells(lg); d["covers_reached_cells"] = rc; d["covers_unreached"] = uc; d["covers_reached"] = rc
            cl = canary_lines()
            rel_ctl = p["model"].startswith("rel_canary")             # the relation's negative control: found when an equality assertion of the relation fails
            if p.get("expect") == "NEGATIVE" and not p.get("trace") and stt == "FAIL" and ([a for a in d["asserts_failed"] if not ((rel_ctl and re.search(r"u_obs\.e_\w+$", a)) or (not rel_ctl and (a.endswith("p_canary") or any(c in a for c in cl))))] or (rel_ctl and not [a for a in d["asserts_failed"] if re.search(r"u_obs\.e_(ref|data|scalar|job)$", a)])):      # review M6: the relation's control must fail on STATE
                stt = "ERROR"; d["tail"] = f"negative control model: assertions other than the false one failed: {d['asserts_failed'][:6]}"
            if p["mode"] == "cover" and (stt == "FAIL" or (stt == "PASS" and (d["covers_unreached"] or len(d["covers_reached"]) != m["el"]["covers"]))): stt = "VACUOUS"
            return stt, cost, dict(manifest=man["name"], model_sha256=m["sha"], config_label=m["label"], config_hash=m["hash"], elaborated=m["el"], cuts=m["cuts"], defines=m["defines"], size=m["size"], mode=p["mode"], depth=p["depth"],
                                   detail=str(d.get("asserts_failed") or d.get("covers_unreached") or d.get("tail") or ""), **{k: d[k] for k in ("command", "covers_reached", "covers_unreached", "asserts_failed", "cover_steps", "solver_log", "solver_log_sha256", "trace", "last_step") if k in d})
        return dict(name=p["name"], allocation=p["allocation"], limit=p["limit"], kind="formal", expect=p.get("expect", "PASS"), essential=True, needs=p["needs"], execute=execute, info=dict(model=p["model"], mode=p["mode"], depth=p["depth"]))
    out = b.run([job(p) for p in P], checks=[pre_static, pre_build])
    print(json.dumps(b.accounting()[alloc]))
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["plan"]:
        os.makedirs(RES, exist_ok=True); json.dump(dict(stage=STAGE, policy=X.POLICY, allocations=ALLOC, groups=GROUPS, cuts=CUTS, checks=plan()), open(os.path.join(RES, "plan_formal.json"), "w"), indent=1)
        print(len(plan()), {a_: sum(p["limit"] for p in plan() if p["allocation"] == a_) for a_ in ALLOC})
    elif len(a) in (2, 3, 4) and a[0] == "run" and a[1] in ALLOC:
        run(a[1], a[2] if len(a) >= 3 else None, a[3] if len(a) == 4 else None)                    # amendment 2: one batch per allocation AND size rung
    else:
        sys.exit(__doc__)
