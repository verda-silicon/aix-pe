"""The checks of PE-1.5 stage d (docs/61 section 4). Read by formal/pe1_5d.py, which supplies C (add a check), H (a harness of formal/pe1_5d/), HA (a harness of
formal/pe1_5a/), R (a repository file) and the file lists. Reduced configurations, each named as such in its text: a table of 2 (or 4) entries, 2 ports,
generation width 2, an L1 of 6 words, 2 outstanding requests per port and direction."""

def cover_key(path, text):
    """the name yosys-smtbmc gives the cover statement of `path` that contains `text` (file:line.column-line.column)"""
    import os
    hits = [(n + 1, l) for n, l in enumerate(open(path).read().split("\n")) if "cover (" in l and text in l]
    assert len(hits) == 1, (path, text, len(hits))
    n, l = hits[0]; a = l.index("cover ("); b = l.index(";", a)
    return f"{os.path.basename(path)}:{n}.{a + 1}-{n}.{b + 1}"


OWN = [H("own_ind.sv"), R("rtl", "l1", "l1_own.v")]
OWNT = ("rtl/l1/l1_own.v alone, EVERY input free (requests with any token, address and length on every port; any control operation; openings, flushes and ends in any "
        "cycle). REDUCED configuration: {r} entries, {p} ports, generation width {g}, {c} words, {q} outstanding requests per port and direction. T1 to T8 of the module's formal block: "
        "OI-1 disjoint ranges; OI-7 exact counts; OI-6 FREE means nothing outstanding; OI-5 SEALED means no write outstanding; OI-2, OI-3, OI-4 the permissions; CT-2, CT-3, CT-6 one control "
        "operation per cycle, ACQUIRE disjoint, no SEAL beside an accepted write; CT-7, AQ-4, AQ-5, AQ-8 the transitions and the generation; a watched request keeps its entry, generation and "
        "range until it ends (FD4, FD14); a watched token is refused within 2^GW - 1 frees (FD5)")
ROWS = "FD1-FD6,FD9,FD12-FD14,FD19,FD20"
for tag, par in (("r2_p2", dict()), ("r4_p2", dict(R=4, CAPW=8)), ("r2_p1", dict(NP=1)), ("r2_p3_gw1", dict(NP=3, GW=1)), ("r3_p2_q3", dict(R=3, RQ=3, WQ=3, CAPW=7))):
    f = dict(dict(NP=2, R=2, GW=2, CAPW=6, RQ=2, WQ=2), **par)
    C(f"own_table_{tag}", ROWS, "own", "own_ind", OWN, par, 12, 1, "INDUCTIVE. " + OWNT.format(r=f["R"], p=f["NP"], g=f["GW"], c=f["CAPW"], q=f["RQ"]), rtl_defines=["FORMAL_OWN"], cover=24,
      cover_not_in_configuration=({cover_key(R("rtl", "l1", "l1_own.v"), "mgr[fe] != fp"): "one port: there is no other port whose write could be outstanding at the manager's flush"} if f["NP"] == 1 else {}))
C("own_table_l1_reset", "FD6", "own", "own_ind", OWN, dict(RESETS=1), 12, 1, "INDUCTIVE. The same with the L1's reset in any cycle: every entry FREE, every generation zero, every count and watched request cleared (RS-4, RS-7); "
  "the token holder discards its token at the reset (TK-2, ASSUMED of the holder)", rtl_defines=["FORMAL_OWN"], cover=24)
C("own_token_wraparound", "FD5", "own", "own_ind", OWN, dict(TKALIAS=1, GW=1), 20, 0, "EXPECTED COUNTEREXAMPLE (docs/65 section 4, first). The token-lifetime assumption TK-2 REMOVED: a token kept across 2^GW frees of its entry "
  "(GW = 1: two) is accepted again. The generation check cannot tell; only the holder's duty to discard prevents it. What the hardware guarantees without any token is T7", rtl_defines=["FORMAL_OWN"], expect="FAIL")
C("own_token_across_l1_reset", "FD5", "own", "own_ind", OWN, dict(TKRESET=1, RESETS=1), 20, 0, "EXPECTED COUNTEREXAMPLE (docs/65 section 4, second). The reset-invalidation part of TK-2 REMOVED: a token kept across an L1 reset is "
  "accepted again when its entry is acquired (generations restart at zero, RS-4). The recovery contract RS-8 makes the surviving holder discard it", rtl_defines=["FORMAL_OWN"], expect="FAIL")


def seeded(name, base, fn, old, new, what, row=None, depth=None, expect="FAIL"):
    b = next(c for c in CHECKS if c["name"] == base)
    kw = {k: b[k] for k in ("probes", "variant", "rtl_defines") if k in b}
    C("bug_" + name, row or b["row"], "ebugs" if b["group"] in ("agent", "ctl", "hint") else "bugs", b["top"], b["files"], b["params"], depth or b["depth"], b["k"], (f"SEEDED BUG (expect a counterexample from reset), refuted by {base}: {what}" if expect == "FAIL" else f"CHANGE PREDICTED NOT TO BE REFUTED by {base}: {what}"),
      defines=b["defines"], mutate=[(fn, old, new)], expect=expect, **kw)


# ---------------------------------------------------------------- seeded bugs of the region table (docs/61 section 4; docs/65 section 9)
T = "own_table_r2_p2"
seeded("own_acquire_without_overlap_check", T, "l1_own.v", "(!p_manage[x_p] || !c_wrok) ? 4'd8 : c_ovl ? 4'd12 : (st[c_x] != S_FREE) ? 4'd14 : 4'd0;", "(!p_manage[x_p] || !c_wrok) ? 4'd8 : (st[c_x] != S_FREE) ? 4'd14 : 4'd0;",
       "double ownership: ACQUIRE without the overlap check (FD1)", row="FD1")
seeded("own_read_state_term_dropped", T, "l1_own.v", "!r_own ? 4'd8 : !r_st ? 4'd9 : (g != gen[rx])", "!r_own ? 4'd8 : (g != gen[rx])",
       "permission escalation: the state term dropped from the read check, so a reader reads a WRITING region (FD2)", row="FD2")
seeded("own_seal_with_write_outstanding", T, "l1_own.v", "(c_gen != gen[c_x]) ? 4'd10 : (c_wout || c_wsame) ? 4'd13 : 4'd0;", "(c_gen != gen[c_x]) ? 4'd10 : 4'd0;",
       "release before completion: a SEAL accepted while a write of the region is outstanding; also the seal at the first completion with another writer descriptor outstanding (FD3, FD18)", row="FD3,FD18")
seeded("own_seal_beside_accepted_write", T, "l1_own.v", "(c_gen != gen[c_x]) ? 4'd10 : (c_wout || c_wsame) ? 4'd13 : 4'd0;", "(c_gen != gen[c_x]) ? 4'd10 : c_wout ? 4'd13 : 4'd0;",
       "a SEAL accepted in the cycle in which a write of its region is accepted (FD19, CT-3)", row="FD19")
seeded("own_free_at_release", T, "l1_own.v", "|| (c_do && c_op == OP_REL && c_x == n)) st[n] <= S_RET;", "|| (c_do && c_op == OP_REL && c_x == n)) begin st[n] <= S_FREE; gen[n] <= gen[n] + 1'b1; end",
       "the entry FREE at once at RELEASE and at the manager's flush, the generation incremented then (the behaviour of contract revision 1): a range reusable while old requests can complete (FD4, FD12, FD14)", row="FD4,FD12,FD14")
seeded("own_free_without_waiting", T, "l1_own.v", "else if (st[n] == S_RET && zero) begin", "else if (st[n] == S_RET) begin",
       "a RETIRING entry becomes FREE in the next cycle whatever is outstanding (FD4, FD20)", row="FD4,FD20")
seeded("own_generation_not_incremented", T, "l1_own.v", "begin st[n] <= S_FREE; gen[n] <= gen[n] + 1'b1; end", "begin st[n] <= S_FREE; end",
       "token reuse alias: the generation is not incremented when the entry becomes FREE (FD5)", row="FD5")
seeded("own_write_count_not_cleared_by_flush", T, "l1_own.v", "if (p_fldone[p]) begin cr[n*NP + p] <= {CRW{1'b0}}; cw[n*NP + p] <= {CWW{1'b0}}; end", "if (p_fldone[p]) begin cr[n*NP + p] <= {CRW{1'b0}}; end",
       "a count not cleared by its port's flush (FD9)", row="FD9")
seeded("own_counts_cleared_at_flush_start", T, "l1_own.v", "if (p_fldone[p]) begin cr[n*NP + p] <= {CRW{1'b0}}; cw[n*NP + p] <= {CWW{1'b0}}; end", "if (!p_open[p]) begin cr[n*NP + p] <= {CRW{1'b0}}; cw[n*NP + p] <= {CWW{1'b0}}; end",
       "the counts cleared when the flush starts instead of when it is done: a granted write of the flushing port can still commit (FD20)", row="FD20")
seeded("own_retiring_left_out_of_overlap", T, "l1_own.v", "if (st[b] != S_FREE && lo[b] < c_hi && c_lo < hi[b]) c_ovl = 1'b1;", "if ((st[b] == S_WR || st[b] == S_SEAL) && lo[b] < c_hi && c_lo < hi[b]) c_ovl = 1'b1;",
       "RETIRING left out of the overlap check: a range acquired again while its old generation retires (FD13)", row="FD13")
seeded("own_seal_revives_retiring", T, "l1_own.v", "(wrp[c_x] != x_p) ? 4'd8 : (st[c_x] != S_WR) ? 4'd9 : (c_gen != gen[c_x]) ? 4'd10 : (c_wout", "(wrp[c_x] != x_p) ? 4'd8 : (st[c_x] == S_SEAL) ? 4'd9 : (c_gen != gen[c_x]) ? 4'd10 : (c_wout",
       "a SEAL (or a completion carrying the seal flag) accepted for a RETIRING region, which returns to SEALED (AQ-8, docs/65 section 3)", row="FD18")
seeded("own_write_to_sealed", T, "l1_own.v", "(wrp[wx] != pp) ? 4'd8 : (st[wx] != S_WR) ? 4'd9 :", "(wrp[wx] != pp) ? 4'd8 : (st[wx] == S_RET) ? 4'd9 :",
       "a write accepted for a SEALED region (PM-4)", row="FD3")
seeded("own_bounds_upper", T, "l1_own.v", "w_bnd = (l < {{(XW-AW-1){1'b0}}, lo[wx]}) || (h > {{(XW-AW-1){1'b0}}, hi[wx]});", "w_bnd = (l < {{(XW-AW-1){1'b0}}, lo[wx]});",
       "the upper bound of a write is not checked against the region (PM-1: the WHOLE range)", row="FD1")
seeded("own_writer_index_not_checked", "own_table_r2_p3_gw1", "l1_own.v", "(!p_manage[x_p] || !c_wrok) ? 4'd8 : c_ovl", "!p_manage[x_p] ? 4'd8 : c_ovl",
       "an ACQUIRE naming a writer that is no port is accepted (the behaviour of revision 3; AQ-1 of revision 4, docs/69 section 3.1)", row="FD1")
seeded("own_release_by_non_manager", T, "l1_own.v", "OP_REL:  c_code = (st[c_x] == S_FREE) ? 4'd9 : (mgr[c_x] != x_p) ? 4'd8 :", "OP_REL:  c_code = (st[c_x] == S_FREE) ? 4'd9 :",
       "a RELEASE accepted from a port that is not the manager", row="FD4")

# ---------------------------------------------------------------- step D2: validated configuration (mechanism M1; FD8, FD17, FD21; finding F-1)
CFG, GRD = R("rtl", "l1", "l1_cfg.v"), R("rtl", "l1", "l1_guard.v")
for tag, par in (("cap6", dict()), ("cap8_power_of_two", dict(CAPW=8)), ("cap1", dict(AW=1, CAPW=1))):
    C(f"cfg_valid_{tag}", "FD8,FD17", "cfg", "cfg_ind", [H("cfg_ind.sv"), CFG], par, 10, 1, "INDUCTIVE. rtl/l1/l1_cfg.v alone, every input free: K1 the pending configuration is valid; K2 an invalid update changes no register (CF-3); "
      "K3 no opening without a configuration (CF-5); K4 the active copy is valid (OI-8); and, written again in the harness, what a valid update IS, with its six boundary cases (docs/60 section 3). " + tag, rtl_defines=["FORMAL_CFG"], cover=10)
for tag, par in (("latency_1", dict()), ("latency_2_cap8", dict(RLAT=2, CAPW=8))):
    C(f"cfg_guard_{tag}", "FD8,FD17", "cfg", "cfg_guard_ind", [H("cfg_guard_ind.sv"), CFG, GRD], par, 14, 1, "INDUCTIVE. rtl/l1/l1_cfg.v in front of rtl/l1/l1_guard.v (unchanged), every input free: C1 the window of an open port is valid, "
      "so the guard never clips; C2 the active copy the PE's controllers read is the guard's window; C3 open only with a valid configuration; C4 an open port with the empty window accepts nothing. " + tag, rtl_defines=["FORMAL_CFG"], cover=16)
C("cfg_invalid_changes_nothing", "FD21", "cfg", "cfg_miter", [H("cfg_miter.sv"), CFG, GRD], dict(), 12, 1, "INDUCTIVE. Two copies of rtl/l1/l1_cfg.v with the same inputs; one is given invalid updates in addition, in any cycle: every output, "
  "and with it every register, of the two is equal in every cycle; the only difference is the error answer (CF-3, CF-7). Every other module sees the configuration only through these outputs", cover=10)
C("cfg_invalid_changes_nothing_with_traffic", "FD21", "cfg", "cfg_miter", [H("cfg_miter.sv"), CFG, GRD], dict(GUARD=1), 24, 0, "BOUNDED with COVERS. The same with the port guard behind each copy and free traffic (requests, "
  "channel readies, acknowledgments, flushes): every output of the guard equal in every cycle of the bound, an invalid update beside an accepted write request and during a flush included", cover=24)
seeded("cfg_stored_before_the_check", "cfg_valid_cap6", "l1_cfg.v", "    if (cfg_valid && ok) begin pv <= 1'b1;", "    if (cfg_valid) begin pv <= 1'b1;", "activation before the check: an invalid update becomes the pending configuration (FD8)", row="FD8")
seeded("cfg_capacity_not_checked", "cfg_guard_latency_1", "l1_cfg.v", "wire ok = (cfg_wlo <= cfg_whi) && (cfg_whi <= capw);", "wire ok = (cfg_wlo <= cfg_whi);",
       "clipping instead of an error: a limit beyond the capacity is accepted and left to the guard to clip (the behaviour of the tag; finding F-1) (FD8)", row="FD8")
seeded("cfg_upper_bound_strict", "cfg_valid_cap6", "l1_cfg.v", "wire ok = (cfg_wlo <= cfg_whi) && (cfg_whi <= capw);", "wire ok = (cfg_wlo <= cfg_whi) && (cfg_whi < capw);", "`<` in place of `<=` at the upper bound: the whole capacity is refused (FD17)", row="FD17")
seeded("cfg_empty_window_beyond_capacity", "cfg_valid_cap6", "l1_cfg.v", "wire ok = (cfg_wlo <= cfg_whi) && (cfg_whi <= capw);", "wire ok = ((cfg_wlo <= cfg_whi) && (cfg_whi <= capw)) || (cfg_wlo == cfg_whi);",
       "the empty window at CAP + 1 accepted (FD17)", row="FD17")
seeded("cfg_opening_without_configuration", "cfg_guard_latency_1", "l1_cfg.v", "assign g_fl_req = fl_req || !pv;", "assign g_fl_req = fl_req;", "a port opens without a valid configuration (CF-5)", row="FD8")
seeded("cfg_invalid_update_closes_the_port", "cfg_invalid_changes_nothing_with_traffic", "l1_cfg.v", "assign g_fl_req = fl_req || !pv;", "assign g_fl_req = fl_req || !pv || cfg_err;",
       "an invalid update that closes its port: the outstanding transactions of that port are flushed (FD21)", row="FD21")
seeded("cfg_active_copy_follows_pending", "cfg_guard_latency_1", "l1_cfg.v", "    if (!g_open) begin a_manage <= pm; a_wlo <= plo; a_whi <= phi; end", "    begin a_manage <= pm; a_wlo <= plo; a_whi <= phi; end",
       "the window the PE's controllers read follows the pending configuration of an open port: they and the guard disagree again", row="FD8")

# ---------------------------------------------------------------- obligation C4 / FF8: the composed path of stage a with validated configuration and without assumption E1
DMAO = [R("rtl", "dma", f) for f in ("l0_dma_out.v", "l0_dma_out_guard.v", "dma_link.v", "l0_ingress_lanes.v")]
FRONT = [R("rtl", "l1", f) for f in ("l1_front.v", "l1_cfg.v", "l1_own.v")]


def path_probes(NB=2, DEPTH=2):
    return [("p_lwd", "u_l1.lw_data")] + [(f"p_mem[{(b*DEPTH + r + 1)*8 - 1}:{(b*DEPTH + r)*8}]", f"u_l1.u_x.g_bank[{b}].u.mem[{r}]") for b in range(NB) for r in range(DEPTH)]


PATHC = ("BOUNDED. The composed DMA-OUT path of stage a (formal/pe1_5a/dmao_path_fv.sv: the engine behind its transaction guard, the link controller, rtl/l1/l1_top.v under port contract version 2; one symbolic L1 "
         "word address; X1 to X3, D1 to D5 unchanged) with rtl/l1/l1_front.v, CFGV = 1, between the PE side and the L1 as in the subsystem top. The environmental assumption E1 of stage a (the window's "
         "upper limit inside the capacity) is REMOVED: a configuration update, valid or not, is free in every cycle. X2 (the L1 never refuses a write request the transaction guard passed) was false at the "
         "tag without E1 (finding F-1). ")
C("path_cfg_1r1w", "C4,FD8", "pathcfg", "path_cfg_fv", [H("path_cfg_fv.sv")] + DMAO + L1 + FRONT, dict(), 16, 0, PATHC + "1R1W banks, read latency 1", probes=path_probes(), cover=18)
C("path_cfg_1rw_latency_2", "C4,FD8", "pathcfg", "path_cfg_fv", [H("path_cfg_fv.sv")] + DMAO + L1 + FRONT, dict(TP=0, RLAT=2), 16, 0, PATHC + "Single-port banks, read latency 2", probes=path_probes(), cover=19)
C("path_cfg_resets", "C4,FD8,FD21", "pathcfg", "path_cfg_fv", [H("path_cfg_fv.sv")] + DMAO + L1 + FRONT, dict(RESETS=1), 14, 0, PATHC + "With a reset of the PE side and, independently, of the L1 in any cycle: after an L1 "
  "reset the port opens again only after a new valid update (RS-8)", probes=path_probes(), cover=18)
seeded("path_cfg_capacity_not_checked", "path_cfg_1r1w", "l1_cfg.v", "wire ok = (cfg_wlo <= cfg_whi) && (cfg_whi <= capw);", "wire ok = (cfg_wlo <= cfg_whi);",
       "the configuration check without its capacity term: the tag's behaviour, finding F-1 itself (the L1 refuses late what the transaction guard passed)", row="C4,FD8", depth=14)
seeded("path_cfg_controllers_read_the_pins", "path_cfg_1r1w", "path_cfg_fv.sv", ".link_up(link_up), .lkab(lkab), .cfg_wlo(a_wlo), .cfg_whi(a_whi),", ".link_up(link_up), .lkab(lkab), .cfg_wlo(cfg_wlo), .cfg_whi(cfg_whi),",
       "the transaction guard validates against the configuration INPUTS instead of the active window (the wiring of the tag): the two sides disagree whenever an update is pending or invalid", row="C4,FD8", depth=14)

# ---------------------------------------------------------------- the composed DMA-OUT path under region ownership (FD10, FD15, FD16, FD18)
DMAOB = [R("rtl", "dma", f) for f in ("l0_dma_out_b.v", "l0_dma_out_guard_b.v", "dma_link.v", "l0_ingress_lanes.v")]
PATHO = ("BOUNDED. The composed DMA-OUT path under region ownership: rtl/dma/l0_dma_out_b.v behind rtl/dma/l0_dma_out_guard_b.v, rtl/dma/dma_link.v, rtl/l1/l1_front.v (CFGV = 1, OWN = 1) and rtl/l1/l1_top.v, "
         "wired as in the subsystem top with L1OWN = 1; REDUCED: 2 table entries, generation width 2, one port. Free in every cycle: descriptors with any token and seal flag, configuration updates, "
         "region control operations of a manager. The reference of stage a counted from AUTHORIZATION: X1, X3, D1 to D5; X2 no refusal for a reason of docs/39; O1 nothing read and no source released "
         "without an authorized descriptor (DA-2); O2 a refusal for ownership aborts nothing and DENIED outcomes never exceed such refusals (RF-3); O3 sealed only with OK; O4 no sticky fault. ")
C("own_path_1r1w", "FD10,FD15,FD16,FD18", "ownpath", "own_path_fv", [H("own_path_fv.sv")] + DMAOB + L1 + FRONT, dict(), 16, 0, PATHO + "1R1W banks, read latency 1", probes=path_probes(), cover=22)
C("own_path_1r1w_bypass", "FD15,FD16", "ownpath", "own_path_fv", [H("own_path_fv.sv")] + DMAOB + L1 + FRONT, dict(BYP=1), 16, 0, PATHO + "The engine with BYP = 1 (the reads start in the cycle of the authorization)", probes=path_probes(), cover=22)
C("own_path_1rw_latency_2", "FD15,FD16", "ownpath", "own_path_fv", [H("own_path_fv.sv")] + DMAOB + L1 + FRONT, dict(TP=0, RLAT=2), 16, 0, PATHO + "Single-port banks, read latency 2", probes=path_probes(), cover=22)
C("own_path_resets", "FD6,FD15,FD16", "ownpath", "own_path_fv", [H("own_path_fv.sv")] + DMAOB + L1 + FRONT, dict(RESETS=1), 14, 0, PATHO + "With a reset of the PE side and, independently, of the L1 in any cycle: an L1 reset while the "
  "token-bearing PE survives (RS-8): the link aborts, every descriptor ends, the table is empty and the port needs a new valid configuration", probes=path_probes(), cover=22)

# ---------------------------------------------------------------- the PE's controllers under ownership, each alone (FD10, FD15, FD16, FD18)
OGB, ENGB, DIN = R("rtl", "dma", "l0_dma_out_guard_b.v"), R("rtl", "dma", "l0_dma_out_b.v"), R("rtl", "dma", "l0_dma_in.v")
for tag, par in (("3", dict()), ("4_granule_2", dict(NT=4, WB=4, MASKG=2))):
    C(f"guard_b_invariant_{tag}", "FD10,FD16,FD18", "guardb", "guard_b_ind", [H("guard_b_ind.sv"), OGB], par, 10, 1, "INDUCTIVE. rtl/dma/l0_dma_out_guard_b.v alone, every input free (the engine's completions and denials, the control "
      "channel's answers, aborts): Q1 the table of reportable, finished and live descriptors; Q2 distinct identifiers; Q3 what reaches the engine is legal; Q4 OK only at the engine's completion, DENIED only "
      "after the engine reported the refusal; Q5 a seal is asked only for a descriptor that ended OK with the flag, and `sealed` is reported only then. ASSUMED: the engine completes only what it was given. Table of " + tag,
      rtl_defines=["FORMAL_OGB"], cover=16)
for tag, par, k in (("ordered", dict(NB=2, DEPTH=4, AWD=3, NLO=2, ORW=4, NO=2, TGW=2, DQ=2, CQ=2, LW=4, IDW=2, WB=1), 1), ("tagged", dict(NB=2, DEPTH=4, AWD=3, NLO=2, ORW=4, NO=2, TGW=2, DQ=2, CQ=2, LW=4, IDW=2, WB=1, ISS=1), 1),
                    ("ordered_bypass", dict(NB=2, DEPTH=4, AWD=3, NLO=2, ORW=4, NO=2, TGW=2, DQ=2, CQ=2, LW=4, IDW=2, WB=1, BYP=1), 1)):
    C(f"engine_b_{tag}", "FD15", "engb", "l0_dma_out_b", [ENGB, R("rtl", "dma", "l0_ingress_lanes.v")], par, 12, k, "INDUCTIVE. rtl/dma/l0_dma_out_b.v alone, every input free (descriptors, the L0's grants and responses, the L1's "
      "ready, refusal and acknowledgment): the reservation and control invariants of the PE-1.3 engine, carried into the variant text for text, and of the variant: the slot holds exactly the authorized "
      "descriptor that has not started; the reads of a descriptor never start before its request is accepted (DA-2); a refused descriptor is not authorized. " + tag, rtl_defines=["FORMAL_DMAO"], defines=["FORMAL"], cover=14)
C("dma_in_own_invariant", "FD10,FD15,FD16", "dmain", "dma_in_own_ind", [H("dma_in_own_ind.sv"), DIN], dict(), 10, 1, "INDUCTIVE. rtl/dma/l0_dma_in.v with OWN = 1, every input free: I1 to I4 of the closure (table, identifier "
  "uniqueness, word conservation; the descriptor being written has no status, so a DENIED descriptor writes nothing), N1 a refusal for ownership is not a link error", rtl_defines=["FORMAL_DMAI"], cover=14)
C("dma_in_own_off_invariant", "FD11", "dmain", "l0_dma_in_ind", [R("formal", "pe1_4c", "l0_dma_in_ind.sv"), DIN], dict(), 10, 1, "INDUCTIVE. The closure's check dma_in_invariant on the file as it is now with OWN = 0 (the default): "
  "the stage-d edit of rtl/dma/l0_dma_in.v leaves I1 to I4 inductive", rtl_defines=["FORMAL_DMAI"], cover=10)
seeded("guard_b_denies_the_oldest", "guard_b_invariant_3", "l0_dma_out_guard_b.v", "if (xe < n_tot - n_fin && x_valid && qi[xx] == x_id) begin", "if (xe == 0 && n_tot != n_fin && x_valid) begin",
       "the denial is given to the OLDEST live descriptor instead of the one the engine names: DENIED for a descriptor that may have committed words (FD16)", row="FD16")
seeded("guard_b_seals_whatever_the_status", "guard_b_invariant_3", "l0_dma_out_guard_b.v", "wire need = pend && qf[sp] && (qs[sp] == 2'd0);", "wire need = pend && qf[sp];",
       "a seal is issued for a descriptor that ended ABORTED or DENIED (AQ-3)", row="FD18")
seeded("guard_b_ok_without_completion", "guard_b_invariant_3", "l0_dma_out_guard_b.v", "wire fin_ok = d_valid && live && !qd[fn];", "wire fin_ok = live && !qd[fn];", "an outcome OK without the engine's completion (FD16)", row="FD16")
seeded("engine_b_reads_before_authorization", "engine_b_ordered", "l0_dma_out_b.v", "wire start = rfree && (av || (BYP != 0 && h_acc));", "wire start = rfree && (av || (qc != 0 && !av));",
       "source release before authorization: the reads of a descriptor start as soon as it is queued (the behaviour of the original engine) (FD15)", row="FD15")
seeded("engine_b_refusal_taken_as_acceptance", "engine_b_ordered", "l0_dma_out_b.v", "wire h_acc = h_fire && !h_ref;", "wire h_acc = h_fire;", "a refused descriptor is executed all the same (FD16)", row="FD16")
seeded("dma_in_denied_is_a_link_error", "dma_in_own_invariant", "l0_dma_in.v", "assign lk_err = issue && rq_err && !den;", "assign lk_err = issue && rq_err;",
       "a refusal for ownership aborts the link: every outstanding descriptor of both directions ends ABORTED (FD10)", row="FD10")
seeded("own_path_denied_aborts_the_link", "own_path_1r1w", "own_path_fv.sv", ".lk_err(h_valid && cw_ready && a_wq_err && !den),", ".lk_err(h_valid && cw_ready && a_wq_err),",
       "the read-out side raises a link error for a refusal for ownership (FD10)", row="FD10", depth=14)
seeded("own_path_reads_before_authorization", "own_path_1r1w", "l0_dma_out_b.v", "wire start = rfree && (av || (BYP != 0 && h_acc));", "wire start = rfree && (av || (qc != 0 && !av));",
       "source release before authorization, in the composition (FD15)", row="FD15", depth=14)
seeded("own_path_refusal_taken_as_acceptance", "own_path_1r1w", "l0_dma_out_b.v", "wire h_acc = h_fire && !h_ref;", "wire h_acc = h_fire;", "a descriptor the L1 refused is read out and its source released, in the composition (FD15, FD16)", row="FD15,FD16", depth=14)
seeded("own_path_denial_for_the_oldest", "own_path_1r1w", "l0_dma_out_guard_b.v", "if (xe < n_tot - n_fin && x_valid && qi[xx] == x_id) begin", "if (xe == 0 && n_tot != n_fin && x_valid) begin",
       "DENIED after a committed effect: the outcome DENIED is given to the oldest live descriptor, which is authorized and writing (FD16)", row="FD16", depth=16)
seeded("own_path_write_permission_ignored", "own_path_1r1w", "l1_front.v", "assign i_wq_valid[gp] = wq_valid[gp] && w_go && ((PR != 0) ? wr_ok[gp] : (w_leg || wr_ok[gp]));", "assign i_wq_valid[gp] = wq_valid[gp] && w_go;",
       "the front passes a write request the table does not permit (the descriptor is reported DENIED and written all the same)", row="FD1,FD16", depth=14)

# ---------------------------------------------------------------- the region table composed with the L1 (FD1, FD2, FD3, FD7, FD12, FD14 at the banks)
OWNL1 = ("BOUNDED. rtl/l1/l1_front.v (CFGV = 1, OWN = 1) in front of rtl/l1/l1_top.v (unchanged), two ports, NOTHING assumed: configuration updates, flushes, requests with any token, "
         "the words offered and taken, region control operations, all free on both ports. REDUCED: 2 entries, generation width 2, 4 words, 1 read and 2 write requests outstanding per port. The reference is built from the "
         "control channel alone. One symbolic word address: B1 a bank write for a port only under an entry that is WRITING or RETIRING, covers the address and names the port as writer; B2 a bank read for a port "
         "only under an entry that covers the address, by the writer while WRITING, by a reader or the writer afterwards (no read by a dependent consumer before the seal; a refused request causes no bank "
         "access); B3 disjoint ranges; B4 an entry is acquired again only when FREE; B5 the front's count of outstanding reads never overflows. ")
C("own_l1_1r1w", "FD1,FD2,FD3,FD7,FD12,FD14", "ownl1", "own_l1_fv", [H("own_l1_fv.sv")] + L1 + FRONT, dict(), 18, 0, OWNL1 + "1R1W banks, read latency 1", probes=[("p_lqa", "u_l1.lq_addr")], cover=22)
C("own_l1_1rw_latency_2", "FD1,FD2,FD3,FD7,FD12,FD14", "ownl1", "own_l1_fv", [H("own_l1_fv.sv")] + L1 + FRONT, dict(TP=0, RLAT=2), 18, 0, OWNL1 + "Single-port banks, read latency 2", probes=[("p_lqa", "u_l1.lq_addr")], cover=24)
C("own_l1_l1_reset", "FD6", "ownl1", "own_l1_fv", [H("own_l1_fv.sv")] + L1 + FRONT, dict(RESETS=1), 16, 0, OWNL1 + "With the L1's reset in any cycle", probes=[("p_lqa", "u_l1.lq_addr")], cover=22)
seeded("own_l1_read_state_term_dropped", "own_l1_1r1w", "l1_own.v", "!r_own ? 4'd8 : !r_st ? 4'd9 : (g != gen[rx])", "!r_own ? 4'd8 : (g != gen[rx])",
       "permission escalation at the banks: a reader's request for a WRITING region is accepted and its bank read happens before the seal (FD2, FD7)", row="FD2,FD7", depth=16)
seeded("own_l1_free_at_release", "own_l1_1r1w", "l1_own.v", "|| (c_do && c_op == OP_REL && c_x == n)) st[n] <= S_RET;", "|| (c_do && c_op == OP_REL && c_x == n)) begin st[n] <= S_FREE; gen[n] <= gen[n] + 1'b1; end",
       "old-generation commit after reuse, at the banks: the entry is FREE at RELEASE, the range is acquired again for another writer, and the old writer's outstanding request commits into it (FD12, FD14)", row="FD12,FD14", depth=18)
seeded("own_l1_refused_request_reaches_the_channel", "own_l1_1r1w", "l1_front.v", "assign i_rq_valid[gp] = rq_valid[gp] && r_go && ((PR != 0) ? rd_ok[gp] : (r_leg || rd_ok[gp])); assign", "assign i_rq_valid[gp] = rq_valid[gp] && r_go; assign",
       "a read request the table refuses still reaches the channel: it is reported refused and served (FD2: a refusal must cause no bank access)", row="FD2", depth=16)
seeded("own_l1_read_end_at_acceptance", "own_l1_1r1w", "l1_front.v", "assign rd_end[gp] = (en != {(FW+1){1'b0}}) && !dd[SW-1] && !fl_done[gp];", "assign rd_end[gp] = (en != {(FW+1){1'b0}}) && !fl_done[gp];",
       "a read request is counted as ended one cycle after its acceptance instead of when its last word is taken: the region retires and is reused under an outstanding read (FD4, FD14)", row="FD4,FD14", depth=18)

# ADDED (labelled; recorded and committed before any of the three ran). The three compositions above have two L1 ports with their channels, the interconnect and the banks
# and a bound of 16 or 18 cycles: the first development run of own_l1_l1_reset was still running after 50 minutes of its 3,600 s. A check that times out stays
# unresolved and is not run again. So that the stage does not depend on those bounds alone, the same harness and properties with a bound of 12 cycles (covers within
# 14): a SHORTER claim, reported as such beside the others, whatever those give.
for tag, par in (("1r1w", dict()), ("1rw_latency_2", dict(TP=0, RLAT=2)), ("l1_reset", dict(RESETS=1))):
    C(f"own_l1_{tag}_bound_12", "FD1,FD2,FD3,FD7,FD12,FD14" if tag != "l1_reset" else "FD6", "ownl1", "own_l1_fv", [H("own_l1_fv.sv")] + L1 + FRONT, par, 12, 0,
      OWNL1 + "ADDED: bound 12 in the place of 16 or 18. " + {"1r1w": "1R1W banks, read latency 1", "1rw_latency_2": "Single-port banks, read latency 2", "l1_reset": "With the L1's reset in any cycle"}[tag],
      probes=[("p_lqa", "u_l1.lq_addr")], cover=14, informative=False)

# ================================================================ PE-1.5d.1: the registered interfaces (docs/70 section 3, rows FR1 to FR13; docs/60 section 18.2)
REF = ("INDUCTIVE. rtl/l1/l1_own.v alone, every input free, with {m}. T1 to T8 of stage d unchanged, and: R1 a valid registered verdict IS the combinational check of its fields on the table as it is "
       "(no time-of-check to time-of-use window: FR1 to FR4, FR11); R2 the control stage: an operation waits exactly one cycle, is answered once, to its port, one cycle after its linearization, or is "
       "cancelled with its port; accepted = answered + cancelled + in flight (FR6, FR9); a SEAL is never linearized beside an accepted write of its entry, which is held (FR7); CT-7 in the linearization cycle (FR8). "
       "REDUCED: {r} entries, {p} ports, generation width {g}. ASSUMED in addition (E-d): a write that is held is not accepted (the front's wiring)")
MODES = {"pr": (dict(PR=1), "the registered permission check (PR = 1)"), "rc": (dict(RC=1), "registered control operations (RC = 1)"), "pr_rc": (dict(PR=1, RC=1), "both registered (PR = 1, RC = 1)")}
for mt, (mp, mw) in MODES.items():
    for tag, par in (("r2_p2", dict()), ("r2_p3_gw1", dict(NP=3, GW=1)), ("r4_p2", dict(R=4, CAPW=8))):
        f = dict(dict(NP=2, R=2, GW=2), **par)
        C(f"reg_table_{mt}_{tag}", "FR1-FR11", "reg", "own_ind", OWN, dict(par, **mp), 12, 1, REF.format(m=mw, r=f["R"], p=f["NP"], g=f["GW"]), rtl_defines=["FORMAL_OWN"], cover=26)
C("reg_table_pr_rc_l1_reset", "FR2,FR6", "reg", "own_ind", OWN, dict(PR=1, RC=1, RESETS=1), 12, 1, REF.format(m="both registered and the L1's reset in any cycle (verdicts, the waiting operation and the answer are cleared)", r=2, p=2, g=2), rtl_defines=["FORMAL_OWN"], cover=26)
# stage f.2 (docs/81 section 6, addition 1, recorded before execution): the CANDIDATE's mode (RC = 1, PR = 0) with the L1's reset in any cycle. Its own group, so that
# the recorded group `reg` is not run again.
C("reg_table_rc_l1_reset", "FR2,FR6", "regrst", "own_ind", OWN, dict(RC=1, RESETS=1), 12, 1, REF.format(m="registered control operations (RC = 1, the candidate) and the L1's reset in any cycle (the waiting operation and the answer are cleared)", r=2, p=2, g=2), rtl_defines=["FORMAL_OWN"], cover=26)
C("reg_guard_b_late_answer", "FR9", "reg", "guard_b_ind", [H("guard_b_ind.sv"), OGB], dict(RCM=1), 10, 1, "INDUCTIVE. rtl/dma/l0_dma_out_guard_b.v with the seal's answer in ANY later cycle or never (free): Q1 to Q5 of stage d, and one seal per "
  "descriptor while its answer is awaited. (The guard waits for `rc_rvalid`; with registered control operations it comes two cycles after the acceptance, clause RC-5)", rtl_defines=["FORMAL_OGB"], cover=16)
C("reg_own_path_pr_rc", "FR12", "reg", "own_path_fv", [H("own_path_fv.sv")] + DMAOB + L1 + FRONT, dict(PRM=1, RCM=1), 16, 0, PATHO + "BOTH INTERFACES REGISTERED (PE-1.5d.1): the write request of a descriptor is accepted only on a valid "
  "verdict; the seal by completion is answered two cycles later", probes=path_probes(), cover=24)
C("reg_own_path_pr_rc_resets", "FR12,FR2", "reg", "own_path_fv", [H("own_path_fv.sv")] + DMAOB + L1 + FRONT, dict(PRM=1, RCM=1, RESETS=1), 14, 0, PATHO + "Both interfaces registered, with resets of the PE side and of the L1 in any cycle",
  probes=path_probes(), cover=24)
for tag, par in (("1r1w", dict()), ("l1_reset", dict(RESETS=1))):
    C(f"reg_own_l1_pr_rc_{tag}_bound_12", "FR12", "reg", "own_l1_fv", [H("own_l1_fv.sv")] + L1 + FRONT, dict(par, PRM=1, RCM=1), 12, 0, OWNL1 + "BOTH INTERFACES REGISTERED, bound 12. " + tag, probes=[("p_lqa", "u_l1.lq_addr")], cover=16)
RT = "reg_table_pr_rc_r2_p2"
seeded("reg_verdict_not_invalidated", RT, "l1_own.v", "      if (pw_v[p] && w_same[p]) begin if ({1'b0, pw_e[p]} < R && chg[pw_e[p]]) pw_v[p] <= 1'b0; end", "      if (pw_v[p] && w_same[p]) begin end",
       "time of check to time of use: a write verdict survives a change of its entry (a check that succeeded, then RELEASE, a manager flush, reuse or a generation change before admission)", row="FR1-FR4")
seeded("reg_verdict_loaded_valid_in_the_cycle_of_a_change", RT, "l1_own.v", "        pr_v[p] <= !({1'b0, rd_ent[p*RW +: RW]} < R && chg[rd_ent[p*RW +: RW]]); end", "        pr_v[p] <= 1'b1; end",
       "a read verdict computed in the cycle in which its entry changes is kept as valid", row="FR1")
seeded("reg_fields_not_compared", RT, "l1_own.v", "assign wr_vld[gp] = pw_v[gp] && w_same[gp];", "assign wr_vld[gp] = pw_v[gp];",
       "the presented fields are not compared with the verdict's: a client that changes its request is accepted on the other request's verdict", row="FR11")
seeded("reg_overlap_change_not_seen", RT, "l1_own.v", "|| (c_do && c_op != OP_QRY && c_x == cn) ||", "|| (c_do && c_op == OP_REL && c_x == cn) ||",
       "only a RELEASE invalidates verdicts: an ACQUIRE or a SEAL of the entry leaves a stale verdict (region reuse while a request is pending)", row="FR3")
seeded("reg_seal_hold_removed", RT, "l1_own.v", "assign wr_hold[gp] = (RC != 0) && x_v && (c_op == OP_SEAL) && (wr_ent[gp*RW +: RW] == c_e);", "assign wr_hold[gp] = 1'b0;",
       "SEAL pending while new writes arrive: no write is held, the SEAL succeeds beside an accepted write of its region (the long path removed without its safety)", row="FR7")
seeded("reg_answer_to_the_wrong_port", RT, "l1_own.v", "    if (RC != 0 && x_v) begin rs_v[x_p] <= 1'b1;", "    if (RC != 0 && x_v) begin rs_v[gq] <= 1'b1;",
       "the answer of a control operation goes to the port that is granted NOW, not to the one that issued it", row="FR9")
seeded("reg_cancelled_operation_takes_effect", RT, "l1_own.v", "wire x_v = (RC != 0) ? (lz_v && p_open[lz_p]) : gv;", "wire x_v = (RC != 0) ? lz_v : gv;",
       "an operation whose port closed before its linearization still takes effect (RC-3)", row="FR6,FR8", expect="FAIL")
seeded("reg_operation_linearized_twice", RT, "l1_own.v", "    lz_v <= (RC != 0) && gv;", "    lz_v <= (RC != 0) && (gv || lz_v && c_op == OP_QRY);",
       "a waiting operation stays for a second cycle: linearized and answered twice (RC-7)", row="FR6")
seeded("reg_guard_b_second_seal_while_waiting", "reg_guard_b_late_answer", "l0_dma_out_guard_b.v", "  assign rc_valid = need && !sw && link_up && !lkab;", "  assign rc_valid = need && link_up && !lkab;",
       "the guard asks for the seal again in every cycle in which its answer has not come", row="FR9")

# ================================================================ PE-1.5 stage e (docs/72 section 6): the system-side agent, the control arbiter's bound, free hints
AGT = [R("rtl", "sys", "sys_agent.v")]
AG = dict(WB=1, NI=2, NO=2, OPQ=2, RSQ=2, FW=2, FR=2, CR=2, CRM=1, TKW=3, RW=1, GW=2, AW1=3, PW=1, NP=2, TGW=3)
AGW = ("INDUCTIVE. rtl/sys/sys_agent.v alone, EVERY input free (the software, the L1 port with any refusal, word rate, acknowledgment, control answer, flush and reset pattern, the external service): A1 credit "
       "conservation (FE4: the credits held are exactly the external requests granted whose words have not all moved; never more than CR; none during an abort); A2 the stages in order; A3 operation "
       "conservation (FE6: taken = answered + queued + in flight + waiting for a response place); A4 authorization before external effect, a refused operation takes no credit; A5 the queues. REDUCED: "
       "queues of 2, 2 in flight per direction, {c} credits, credit mode {m}")
for tag, par in (("shared", dict()), ("fixed", dict(CRM=0)), ("reserve_3_credits", dict(CRM=2, CR=3)), ("shared_4_credits_3_in_flight", dict(CR=4, FW=3, FR=3))):
    f = dict(AG, **par)
    C(f"agent_{tag}", "FE4,FE6", "agent", "sys_agent", AGT, f, 14, 1, AGW.format(c=f["CR"], m=("fixed", "shared", "shared with a reserve")[f["CRM"]]), rtl_defines=["FORMAL_AGT"], defines=["FORMAL"], cover=30)
AT = "agent_shared"
seeded("agent_credit_not_returned_at_abort", AT, "sys_agent.v", "      crw <= {CW{1'b0}}; crr <= {CW{1'b0}}; w_rem <= 16'd0; r_rem <= 16'd0;", "      w_rem <= 16'd0; r_rem <= 16'd0;", "credits lost over a flush or an L1 reset (FE4)", row="FE4")
seeded("agent_credit_taken_at_authorization", AT, "sys_agent.v", "    crw <= crw + ((x_fire && !x_sel) ? 1'b1 : 1'b0) - (w_last ? 1'b1 : 1'b0);", "    crw <= crw + (w_auth ? 1'b1 : 1'b0) - (w_last ? 1'b1 : 1'b0);",
       "a credit is taken when the L1 accepts the request instead of when the external request is granted: counted against the wrong event (FE4)", row="FE4")
seeded("agent_credit_limit_ignored", AT, "sys_agent.v", "wire w_cok = (CRM == 0) ? (crw < CR / 2) : (CRM == 1) ? (ctot < CR) :", "wire w_cok = (CRM == 0) ? (crw < CR / 2) : (CRM == 1) ? 1'b1 :", "refills take external requests beyond the credit limit (FE4)", row="FE4")
seeded("agent_external_request_before_authorization", AT, "sys_agent.v", "  wire w_want = (wc_xr != wc_all), r_want = (rc_xr != rc_all);", "  wire w_want = (wc_xr != wc_all) || (qn[0] != 0), r_want = (rc_xr != rc_all);",
       "an external request is issued for a refill that is only queued: an external effect before authorization", row="FE6")
seeded("agent_refusal_without_response", AT, "sys_agent.v", "    if (w_fire && wq_err) begin hw_v <= 1'b1;", "    if (w_fire && wq_err && wq_code[3]) begin hw_v <= 1'b1;", "a refill refused with a code of docs/39 gets no response: an operation is lost (FE6)", row="FE6")
seeded("agent_response_twice", AT, "sys_agent.v", "      if (s_hw) hw_v <= 1'b0;", "      if (s_hw && !r_pop) hw_v <= 1'b0;", "a refusal is answered twice when a response is taken in the same cycle (FE6)", row="FE6")

for n, exp in ((7, "FAIL"), (8, "PASS")):
    C(f"agent_progress_within_{n}", "FE6", "agent", "sys_agent", AGT, dict(AG, OPQ=2, RSQ=2), 30, 0,
      ("BOUNDED, 30 cycles from reset, " if exp == "PASS" else "EXPECTED COUNTEREXAMPLE (the bound is tight): ") + f"bounded progress of the agent under cooperation (docs/73 section 2.4): while it holds anything, at most {n} "
      "consecutive cycles pass without a response being formed. The L1 port, the external service and software cooperate (stated in the file); requests may be refused freely; data operations of 1 to 3 words. "
      "NOT a liveness proof and not a statement about the composed system", rtl_defines=["FORMAL_AGT", f"FORMAL_AGT_PROG={n}"], defines=["FORMAL"], expect=exp, cover=30)

# ---- FE1: the control arbiter's waiting bound (rtl/l1/l1_own.v, FORMAL_OWN_CTLW), with every property of the table on the file of stage e (the hint output added)
for tag, par in (("p2", dict()), ("p2_registered", dict(RC=1)), ("p3_registered", dict(NP=3, GW=1, RC=1)), ("p4_registered", dict(NP=4, GW=1, RC=1))):
    n = par.get("NP", 2)
    C(f"ctl_wait_{tag}", "FE1", "ctl", "own_ind", OWN, par, 12, 1, f"INDUCTIVE. rtl/l1/l1_own.v alone, every input free, {n} ports, control operations {'registered' if par.get('RC') else 'combinational'}: a port that offers a control "
      f"operation and is open is accepted after at most {n - 1} cycle(s) of waiting, whatever the other ports do. With it, every property of the table (T1 to T8, R1, R2) on the file of stage e, to which the urgency "
      "hint output was added. ASSUMED: the port keeps its operation offered and stays open (else the count starts again), and E-a to E-e", rtl_defines=["FORMAL_OWN", "FORMAL_OWN_CTLW"], cover=26)
seeded("ctl_pointer_not_advanced", "ctl_wait_p3_registered", "l1_own.v", "    if (gv) rr <= (gq == NP - 1) ? {PW{1'b0}} : gq + 1'b1;", "", "the control arbiter's pointer never moves: a fixed order, in which the last port waits without bound", row="FE1")
# ---- FE5: hints cannot break safety. The bounded composition of the table with the two-port L1 on single-port banks with the level arbiter (R4) and the levels FREE in every cycle
for tag, par in (("registered_control", dict(RCM=1)), ("combinational", dict())):
    C(f"hint_free_levels_1rw_{tag}_bound_12", "FE5", "hint", "own_l1_fv", [H("own_l1_fv.sv")] + L1 + FRONT, dict(par, TP=0, RLAT=2, POL=4, PRIF=1), 12, 0,
      OWNL1 + f"STAGE E: single-port banks, read latency 2, the level arbiter R4 with the arbitration levels of every channel FREE IN EVERY CYCLE (any hint, right or wrong, is one such sequence); control operations {tag.replace('_', ' ')}. "
      "Bound 12", probes=[("p_lqa", "u_l1.lq_addr")], cover=16)
# Both progress checks above TIMED OUT at their 3,600 s in their first (development) run, at bound 30: they are unresolved and are not run again. ADDED, recorded
# before its run, by the precedent of stage d (the bound-12 checks beside the timed-out ones): the same property to a SHORTER bound, a shorter claim, reported as such.
C("agent_progress_within_8_bound_16", "FE6", "agent", "sys_agent", AGT, dict(AG, OPQ=2, RSQ=2), 16, 0,
  "BOUNDED, 16 cycles from reset. ADDED: bound 16 in the place of 30. Bounded progress of the agent under cooperation (docs/73 section 2.4): while it holds anything, at most 8 consecutive cycles pass without a "
  "response being formed. The L1 port, the external service and software cooperate (stated in the file); requests may be refused freely; data operations of 1 to 3 words. NOT a liveness proof",
  rtl_defines=["FORMAL_AGT", "FORMAL_AGT_PROG=8"], defines=["FORMAL"], cover=16)


# ================================================================ PE-1.5 stage f (docs/77): the registered request boundary (docs/60 section 19); budget line "boundary"
FRB = [H("front_rb_ind.sv")] + FRONT
RBW = ("INDUCTIVE. rtl/l1/l1_front.v alone with the registered request boundary (RB = 1), {w}; the guard's answers (constrained only to its interface: an error only with its own handshake and a code), the clients, the port "
       "state and the control channel free. FB1: the guard, the table and the client's handshake see a request only in a cycle in which the slot is valid and equal to what the client presents, on the same fields; the three "
       "handshakes are one event (no stale request, no duplicate commit, no lost request). FB2: no handshake in two consecutive cycles; a request that is answered has been presented unchanged since the cycle before. "
       "REDUCED: {p} ports, 2 entries")
for tag, par, w in (("own", dict(), "ownership on, control combinational"), ("own_rc", dict(RC=1), "ownership on, registered control"), ("own_rc_p3", dict(RC=1, NP=3, GW=1), "ownership on, registered control"), ("cfgv_only", dict(OWN=0), "validated configuration only (no table)")):
    C(f"rb_front_{tag}", "FB1,FB2", "rb", "front_rb_ind", FRB, par, 10, 1, RBW.format(w=w, p=par.get("NP", 2)), rtl_defines=["FORMAL_RB"], cover=12)
for tag, par in (("1r1w", dict()), ("1rw_latency_2", dict(TP=0, RLAT=2)), ("l1_reset", dict(RESETS=1))):
    C(f"rb_own_l1_rc_rb_{tag}_bound_12", "FB3", "rb", "own_l1_fv", [H("own_l1_fv.sv")] + L1 + FRONT, dict(par, RCM=1, RBM=1), 12, 0,
      OWNL1 + "STAGE F: the REGISTERED REQUEST BOUNDARY with registered control operations (the candidate); the guard of rtl/l1/l1_top.v gets the slot. Bound 12. " + tag, probes=[("p_lqa", "u_l1.lq_addr")], cover=16)
C("rb_own_l1_rb_1r1w_bound_12", "FB3", "rb", "own_l1_fv", [H("own_l1_fv.sv")] + L1 + FRONT, dict(RBM=1), 12, 0, OWNL1 + "STAGE F: the registered request boundary with COMBINATIONAL control operations. Bound 12. 1r1w", probes=[("p_lqa", "u_l1.lq_addr")], cover=16)
RBT = "rb_front_own_rc"
def seeded_rb(name, old, new, what, base=RBT):
    b = next(c for c in CHECKS if c["name"] == base); kw = {k: b[k] for k in ("probes", "rtl_defines") if k in b}
    C("bug_" + name, "FB1,FB2", "rbbugs", b["top"], b["files"], b["params"], b["depth"], b["k"], f"SEEDED BUG (expect a counterexample from reset), refuted by {base}: {what}", defines=b["defines"], mutate=[("l1_front.v", old, new)], expect="FAIL", **kw)
seeded_rb("rb_commit_without_the_equality", "assign r_m = sr_v && rq_valid[gp] && (sr_a == rq_addr[gp*32 +: 32]) && (sr_n == rq_words[gp*16 +: 16]) && (sr_t == rq_tok[gp*TKW +: TKW]);", "assign r_m = sr_v && rq_valid[gp];",
          "a request that changed since the cycle before is committed with the old address, length and token: a stale request (RB-3). NOT detectable in the simulation benches, whose clients hold their requests")
seeded_rb("rb_slot_stays_valid_after_a_handshake", "sr_v <= rq_valid[gp] && !rq_ready[gp]; sw_v <= wq_valid[gp] && !wq_ready[gp];", "sr_v <= rq_valid[gp]; sw_v <= wq_valid[gp];", "the slot stays valid after a handshake: a second handshake in the next cycle (RB-5)")
seeded_rb("rb_write_token_not_registered", "assign e_wa = sw_a; assign e_wn = sw_n; assign e_wt = sw_t;", "assign e_wa = sw_a; assign e_wn = sw_n; assign e_wt = wq_tok[gp*TKW +: TKW] ^ {{(TKW-1){1'b0}}, sw_n[0]};",
          "the table is given a token that is not the slot's nor the client's: a split decision between the guard and the table")
seeded_rb("rb_guard_gets_the_clients_address", "assign g_rq_addr[gp*32 +: 32] = e_ra;", "assign g_rq_addr[gp*32 +: 32] = rq_addr[gp*32 +: 32];", "the guard decides on a field that is not the slot's")
seeded_rb("rb_valid_to_the_guard_without_the_boundary", "wire r_go = rd_vld[gp] && r_m, w_go = wr_vld[gp] && !wr_hold[gp] && w_m;", "wire r_go = rd_vld[gp] && r_m, w_go = wr_vld[gp] && !wr_hold[gp];", "a write reaches the guard in a cycle without a matching slot: decided on a stale or empty slot")


# ================================================================ PE-1.5 stage f (docs/77 section 5): the agent's forward progress; budget line "progress"
LEM = ("{c}. rtl/sys/sys_agent.v alone, local progress lemmas (the file's block FORMAL_AGT_LEM), response stage {rs}: G1 a data phase always has words to move; G2 the external request alternates between the "
       "directions; G5 a response source that is ready (control answer, refill refusal, drain refusal, finished refill, finished drain) is passed over in at most {g} cycles with room in the response queue; G7 the abort sweep "
       "answers one operation per cycle with room and authorizes nothing. {a}. With the conservation invariants A1 to A5 as part of the induction. REDUCED: queues of 2, {fw} in flight per direction, {cr} credits")
def lem(name, par, g, exp, a="ASSUMED: L-zero only (the L1 accepts no request of zero words: its guard's code 1); every other input free", gl=0, c=None, depth=14, k=1):
    f = dict(AG, **par)
    C(name, "FE6", "prog", "sys_agent", AGT, f, depth, k, LEM.format(c=c or ("INDUCTIVE" if exp == "PASS" else "EXPECTED COUNTEREXAMPLE"), rs="ROUND ROBIN (RSRR = 1)" if f.get("RSRR") else "FIXED ORDER (RSRR = 0, stage e)", g=g, a=a, fw=f["FW"], cr=f["CR"]),
      rtl_defines=["FORMAL_AGT", f"FORMAL_AGT_LEM={gl}", f"FORMAL_AGT_GB={g}"], defines=["FORMAL"], expect=exp, cover=24)
lem("prog_lemmas_round_robin", dict(RSRR=1), 4, "PASS")
lem("prog_lemmas_round_robin_bound_3", dict(RSRR=1), 3, "FAIL", c="EXPECTED COUNTEREXAMPLE (the bound of 4 is tight)")
lem("prog_lemmas_round_robin_data_phase", dict(RSRR=1), 4, "PASS", a="ASSUMED: L-zero, and (X-data, L-data): the external side offers a word and takes a word in every cycle, and so does the L1. Then G3: in a data phase at least one word moves per cycle", gl=1)
lem("prog_lemmas_round_robin_fixed_credits", dict(RSRR=1, CRM=0), 4, "PASS")
lem("prog_lemmas_round_robin_4_credits_3_in_flight", dict(RSRR=1, CR=4, FW=3, FR=3), 4, "PASS")
lem("prog_fixed_order_starves_a_finished_operation", dict(RSRR=0), 10, "FAIL", c="EXPECTED COUNTEREXAMPLE, 30 cycles from reset: with the FIXED order of stage e a finished refill's or drain's response is passed over for more than 10 cycles with room, "
    "by control answers and refusals that keep coming (the finding that led to RSRR = 1)", depth=30, k=0)
# the covers of the bounded progress check under cooperation: which stalls are reachable (docs/76 section 6: no tightness claimed without evidence)
for rs in (0, 1):
    C(f"prog_stall_reach_bound_14_rsrr{rs}", "FE6", "prog", "sys_agent", AGT, dict(AG, OPQ=2, RSQ=2, RSRR=rs), 14, 0, "BOUNDED, 14 cycles from reset; the purpose is the COVERS: under the cooperation assumptions of the bounded progress check, which lengths of a stall "
      f"(consecutive cycles without a response while something is held) are reachable within 14 cycles. The assertion is the bound of 8. Response stage RSRR = {rs}", rtl_defines=["FORMAL_AGT", "FORMAL_AGT_PROG=8"], defines=["FORMAL"], cover=14, informative=True)

# ================================================================ PE-1.5 stage f: a decomposition ATTEMPT for the three two-port timeouts of stage d; budget line "contingency"
DEC = ("{c}. rtl/l1/l1_top.v ALONE (unchanged), two ports, everything free: W-own, a bank write to a symbolic address for port p happens only while an accepted, unacknowledged write request of p covers "
       "it. Piece (ii), write half, of the decomposition of property B1 (docs/77 section 5). Plain induction with k = {k}, NO strengthening invariant: an attempt. {t}")
for k in (1, 6):
    C(f"decomp_l1_write_ownership_k{k}", "T5", "decomp", "l1_acc_ind", [H("l1_acc_ind.sv")] + L1, dict(), 12, k, DEC.format(c="ATTEMPT (inductive if it passes)", k=k, t="1R1W banks, read latency 1"), cover=14)

# ================================================================ PE-1.5 stage f.2 (docs/81 section 6): candidate safety closure, compositional; budget line "safety"
WRF, RDF, GRD = R("rtl", "l1", "l1_wr.v"), R("rtl", "l1", "l1_rd.v"), R("rtl", "l1", "l1_guard.v")
for tag, par in (("2_lanes", dict()), ("4_lanes", dict(NLW=4, NO=4, WF=4, WQ=2))):
    C(f"s1_write_lane_ownership_{tag}", "S1", "safety", "l1_wr_s1_ind", [H("l1_wr_s1_ind.sv"), WRF], par, 8 if tag == "2_lanes" else 6, 1, "INDUCTIVE. rtl/l1/l1_wr.v ALONE, every input free (requests of any address and length, the stream, the grants, "
      "the limits, the port's flush in any cycle): S1, the word address a write lane asks for lies inside the range of the request it belongs to, and that request is accepted and not acknowledged; with the counting invariant F3 to F5 of PE-1.4 "
      "as part of the induction. " + tag, rtl_defines=["FORMAL_L1"])
for tag, par in (("latency_1", dict()), ("latency_2", dict(FRLAT=2)), ("latency_4", dict(FRLAT=4)), ("4_lanes", dict(NLR=4, NI=2, RB=4, RQ=2))):
    C(f"s2_read_lane_ownership_{tag}", "S2", "safety" if tag != "latency_4" else "rlat4", "l1_rd_s2_ind", [H("l1_rd_s2_ind.sv"), RDF], par, 10 if tag != "4_lanes" else 6, 1, "INDUCTIVE. rtl/l1/l1_rd.v ALONE, every input free (and the flush in any cycle, of at least the read latency: the guard's guarantee): S2, "
      "a read lane asks only for a word of the request on the lanes (an accepted request), at an address inside that request's range; with the reservation invariant F1, F3 of PE-1.4 "
      "as part of the induction. ASSUMED of the memory (the module's block): a granted read returns after the read latency with its tag. " + tag, rtl_defines=["FORMAL_L1"])
ALN = [H("align_fv.sv")] + FRONT + [GRD, RDF, WRF]
JWT = ("INDUCTIVE. The front with the region table and, per port, the guard, the write channel and the read channel as rtl/l1/l1_top.v wires them (interconnect and banks abstracted: lane grants and read responses free); "
       "clients, tokens, control operations, flushes free. JW: the table's outstanding WRITE count of a port equals the write channel's own count of accepted, unacknowledged requests whenever the port is open, and is never below it "
       "(both change on the same two events, the guard's acceptance and the acknowledgment; a flush empties the channel first and the table at its end). Also: the table's read count equals the front's read-end tracker. With the "
       "modules' own invariants as part of the induction. ")
for tag, par in (("2_ports", dict()), ("1_port", dict(NP=1)), ("2_ports_latency_2", dict(RLAT=2)), ("2_ports_latency_4", dict(RLAT=4)), ("2_ports_combinational_control", dict(RCM=0))):
    C(f"align_writes_{tag}", "JW", "safety" if "latency_4" not in tag else "rlat4", "align_fv", ALN, par, 12, 1, JWT + tag, rtl_defines=["FORMAL_L1", "FORMAL_ALIGN"])
C("align_reads_attempt", "JR,E-b", "safety", "align_fv", ALN, dict(NP=1, JR=1), 12, 1, "ATTEMPT (inductive if it passes). The same harness, one port, with JR asserted: the front's read-end tracker is never below the read channel's count of requests whose "
  "last word is not taken, at most 2 above it while the port is open, never above RQ + 2 (assumption E-b of the table's proof; the bound RQF = RQ + 2), and its overflow flag is never set. Plain induction; no joint invariant between "
  "the tracker's stream positions and the channel's was written", rtl_defines=["FORMAL_L1", "FORMAL_ALIGN"])
for k in (1, 3):
    C(f"s2c_request_on_the_lanes_is_counted_k{k}", "S2c", "safety", "l1_rd_s2_ind", [H("l1_rd_s2_ind.sv"), RDF], dict(), 10, k, f"ATTEMPT (inductive if it passes), induction k = {k}. rtl/l1/l1_rd.v alone: S2c, while a lane asks for a word of the request on the lanes, "
      "that request is still counted among the channel's outstanding requests (its last word is not taken). This is the step that ties S2 to the table's read count in the composition of B2", rtl_defines=["FORMAL_L1", "FORMAL_S2C"])

# ---- stage f.2: the interconnect's lemma (S3) on the candidate's files, and read latency 4 (AC-74); budget lines "safety" and "rlat4"
XB4 = [H("l1_xbar4_fv.sv"), R("rtl", "l1", "l1_xbar.v"), R("rtl", "l1", "l1_bank.v")] + [R("rtl", "memory", "l0_rarb.v"), R("rtl", "memory", "l0_warb.v"), R("rtl", "l1", "l1_arb4.v")]
XBT = ("INDUCTIVE. rtl/l1/l1_xbar.v with its banks, lane requests, pointers, levels and resets free (the harness of PE-1.4 with the response model extended to four stages): F7 / S3, a grant only to a lane that asks; per bank one "
       "read and one write at most (one access with single-port banks); A4, the response of a read grant comes exactly the read latency after it, on that lane, with the grant's tag, and no other response exists{d}. ")
for tag, par, k, grp in (("1r1w_latency_1", dict(TP=1, DATA=0), 3, "safety"), ("1rw_latency_2", dict(TP=0, RLAT=2, DATA=0), 4, "safety"), ("1r1w_latency_4", dict(TP=1, RLAT=4, DATA=0), 6, "rlat4"), ("1rw_latency_4", dict(TP=0, RLAT=4, DATA=0), 6, "rlat4")):
    C(f"s3_interconnect_grants_{tag}", "S3" if grp == "safety" else "AC-74", grp, "l1_xbar4_fv", XB4, par, 10, k, XBT.format(d="") + tag, defines=["FORMAL", "FORMAL_L1"])
C("rlat4_interconnect_data_1r1w", "AC-74", "rlat4", "l1_xbar4_fv", XB4, dict(TP=1, RLAT=4, DATA=1), 12, 0, "BOUNDED, 12 cycles. " + XBT.format(d="; DATA ALIGNMENT at read latency 4: the response of a read of a symbolic address carries the word last written "
  "there completely before the grant") + "1r1w, latency 4", defines=["FORMAL", "FORMAL_L1"])
GI = [R("formal", "pe1_4c", "l1_guard_ind.sv"), GRD]
for tag, par in (("latency_4", dict(RLAT=4)), ("latency_4_wq3", dict(RLAT=4, WQ=3, WB=1, AW=2, CAPW=3)), ("latency_3", dict(RLAT=3)), ("latency_2", dict()), ("latency_1_wq3", dict(RLAT=1, WQ=3, WB=1, AW=2, CAPW=3))):
    C(f"guard_invariant_{tag}", "AC-74" if "latency_4" in tag or "latency_3" in tag else "G1-G5", "rlat4" if ("latency_4" in tag or "latency_3" in tag) else "regression", "l1_guard_ind", GI, par, 12, 1,
      "INDUCTIVE. rtl/l1/l1_guard.v alone, every input free: G1 to G5 of the file (PE-1.4 closure), among them G4: the port is flushed exactly while it is not open and a flush lasts exactly the read latency, after which no response of a read granted before "
      "can still return. " + tag, defines=["FORMAL", "FORMAL_L1"], rtl_defines=["FORMAL_L1"])      # rtl_defines ADDED in stage f.3: without it the guard's block was not compiled and the five stage-f.2 records of this check are VACUOUS (docs/86 addition 1)
for tag, par in (("1r1w", dict(RLAT=4)), ("1rw", dict(TP=0, RLAT=4)), ("l1_reset", dict(RESETS=1, RLAT=4))):
    C(f"rlat4_own_l1_candidate_{tag}_bound_12", "AC-74", "rlat4", "own_l1_fv", [H("own_l1_fv.sv")] + L1 + FRONT, dict(par, RCM=1), 12, 0, OWNL1 + "STAGE F.2, READ LATENCY 4 with registered control operations (the candidate): ownership at the bank accesses. Bound 12. " + tag,
      probes=[("p_lqa", "u_l1.lq_addr")], cover=18)

# ---- stage f.2: composed forward progress of the agent, machine-checked by a potential function; budget line "progress"
POT = ("{c}. rtl/sys/sys_agent.v alone in the CANDIDATE's response stage (round robin) and credit sizing (SHARED, {cr} credits, {fw} in flight per direction), data operations of 1 to {nm} words. A potential (an upper bound, "
       "computed from the state, on the cycles until the oldest refill / drain in flight is answered: external request, data, acknowledgment, response) falls by at least one per cycle; hence, by INDUCTION (unbounded time): the "
       "oldest refill in flight is answered within {bw} cycles of becoming the oldest, the oldest drain within {br}. CONDITIONAL on the named service assumptions (the file's block FORMAL_AGT_POT): X-req, X-data, L-data, L-ack, "
       "L-open, L-req, S-take, S-noflush, A-len, L-zero. That credits cannot bind in this sizing is proved, not assumed. {x}")
def pot(name, par, nm, c="INDUCTIVE", exp="PASS", x=""):
    f = dict(dict(AG, RSRR=1, CRM=1, CR=4), **par)
    C(name, "FP", "progress", "sys_agent", AGT, f, 14, 1, POT.format(c=c, cr=f["CR"], fw=f["FW"], nm=nm, bw=nm + 8, br=nm + 7, x=x), rtl_defines=["FORMAL_AGT", "FORMAL_AGT_LEM=1", "FORMAL_AGT_GB=4", f"FORMAL_AGT_POT={nm}"], defines=["FORMAL"], expect=exp, cover=16, informative=True)      # the covers of the file's other blocks that need an abort are excluded by the assumptions: a measurement
pot("progress_potential_3_words", dict(), 3)
pot("progress_potential_6_words", dict(), 6)
pot("progress_potential_3_in_flight_6_credits", dict(FW=3, FR=3, CR=6), 3)

# ---- stage f.2: L1ORG = 1 (AC-78); budget line "org". The organisation's own invariant (PE-1.4 closure) on the files of this stage, at latency 1, 2 and 4; the two-port composition under ownership
RDLB = [R("formal", "pe1_4", "l1_rd_ind.sv"), R("rtl", "l1", "l1_rd_lb.v")]
for tag, par in (("latency_1", dict()), ("latency_2", dict(FRLAT=2)), ("latency_4", dict(FRLAT=4))):
    C(f"org_rd_invariant_{tag}", "AC-78", "org", "l1_rd_ind", RDLB, par, 10, 1, "INDUCTIVE. rtl/l1/l1_rd_lb.v (L1ORG = 1, the lane-banked read store) alone, two lanes, a store of 4 words, 2 requests, every input free (no flush, as in PE-1.4): the invariant "
      "stated in the module (per store: taken <= filled <= issued; a response finds its place; stored + in flight never exceeds the store). " + tag, rtl_defines=["FORMAL_L1"], variant=[("l1_rd_ind.sv", "  l1_rd #(", "  l1_rd_lb #(")])
for tag, par in (("1r1w", dict()), ("1rw_latency_2", dict(TP=0, RLAT=2)), ("1r1w_latency_4", dict(RLAT=4))):
    C(f"org_own_l1_candidate_{tag}_bound_12", "AC-78", "org", "own_l1_fv", [H("own_l1_fv.sv")] + L1 + FRONT, dict(par, RCM=1, ORG=1), 12, 0, OWNL1 + "STAGE F.2, L1ORG = 1 with registered control operations: ownership at the bank accesses. Bound 12. " + tag,
      probes=[("p_lqa", "u_l1.lq_addr")], cover=16)


# ================================================================ PE-1.5 stage f.3 (docs/86): read-side ownership (OB-3), the flush statement's discharge
RDJ = ["FORMAL_L1", "FORMAL_ALIGN", "FORMAL_OWN", "FORMAL_RDJ", "FORMAL_OWN_ENV_ASSERT", "FORMAL_RD_FLUSH_ASSERT"]
RDN = [H("rdown_fv.sv")] + FRONT + [GRD, RDF, WRF]
RDT = ("INDUCTIVE. The front with the region table and, per port, the guard, the read channel and the write channel as rtl/l1/l1_top.v wires them (interconnect and banks abstracted: lane grants and read responses free); clients, tokens, "
       "control operations, flushes, word taking free. The JOINT INVARIANT of the read channel, the front's read-end tracker and the table's watched read (formal/pe1_5d/rdown_fv.sv: TA to TF, JA to JE, W1 to W5) and B2r: a read lane that asks "
       "while the watched request is on the lanes asks for an address inside that request's range, and the table still holds the request. The table's environment assumptions E-a to E-d and the read channel's flush statement are ASSERTED here, "
       "not assumed; the tracker's count never exceeds RQ. ")
def rd_probes(np_):      # the guard's state and countdown, the read channel's flush monitor (docs/86 addition 4)
    pr = []
    for p in range(np_):
        pr += [(f"p_gs[{p*8+1}:{p*8}]", f"g_port[{p}].u_g.st"), (f"p_gs[{p*8+3}:{p*8+2}]", f"g_port[{p}].u_g.dr"), (f"p_gs[{p*8+6}:{p*8+4}]", f"g_port[{p}].u_rd.f_flc"), (f"p_gs[{p*8+7}:{p*8+7}]", f"g_port[{p}].u_rd.f_fr")]
    return pr
for tag, par in (("1_port", dict(NP=1)), ("2_ports", dict()), ("2_ports_latency_2", dict(RLAT=2)), ("2_ports_latency_4", dict(RLAT=4)), ("2_ports_l1_reset", dict(RESETS=1)), ("2_ports_combinational_control", dict(RCM=0)),
                 ("1_port_wide", dict(NP=1, WIDE=1)),
                 # addition 2 of docs/86: one-port variants of the latency and reset checks, and two words per cycle on the narrow channel
                 ("1_port_latency_2", dict(NP=1, RLAT=2)), ("1_port_latency_4", dict(NP=1, RLAT=4)), ("1_port_l1_reset", dict(NP=1, RESETS=1)), ("1_port_2_words", dict(NP=1, NI=2))):
    C(f"rdown_{tag}", "OB-3", "rdown", "rdown_fv", RDN, par, 10, 1, RDT + tag, rtl_defines=RDJ, cover=20, probes=rd_probes(par.get("NP", 2)),
      cover_not_in_configuration=dict({cover_key(GRD, "f_wrapped && open"): "the epoch's wraparound needs more openings than the cover bound (a cover of the PE-1.4 closure, reached there)",
                                       cover_key(GRD, "whi == capw && cfg_whi > capw"): "with the validated configuration in front of the guard (CFGV = 1) a window beyond the capacity never reaches it (finding F-1, corrected in stage d)"},
                                      **({cover_key(R("rtl", "l1", "l1_own.v"), "mgr[fe] != fp"): "one port: there is no other port whose write could be outstanding at the manager's flush"} if par.get("NP", 2) == 1 else {})))
C("rdown_cover_lag", "OB-3", "rdown", "rdown_fv", RDN, dict(NP=1, WIDE=1, NI=3, RQ=3, LAGCOV=1), 14, 0, "BOUNDED, with a COVER: the tracker three requests behind the channel (three one-word requests taken in one cycle). Lemma JR of stage f.2 "
  "(\"at most 2 above\") was a wrong statement; what holds is the tracker's count <= RQ", rtl_defines=RDJ, cover=24, probes=rd_probes(1))
for tag, par in (("latency_1", dict(RLAT=1)), ("latency_2", dict(RLAT=2)), ("latency_3", dict(RLAT=3)), ("latency_4", dict(RLAT=4))):
    C(f"guard_flush_length_{tag}", "OB-3,A-flush", "gfl", "l1_guard_ind", GI, par, 12, 1, "INDUCTIVE. rtl/l1/l1_guard.v alone, every input and the reset free, with the read channel's flush monitor copied into its formal block: when a flush ends it "
      "lasted at least the read latency, or `flush` has been high without interruption since the reset. This is the statement rtl/l1/l1_rd.v assumes (docs/86 section 4). " + tag, defines=["FORMAL"], rtl_defines=["FORMAL_L1", "FORMAL_GFL"], cover=16,
      cover_not_in_configuration=dict({cover_key(GRD, "f_wrapped && open"): "the epoch's wraparound needs more openings than the cover bound of this check (it is a cover of the PE-1.4 closure, reached there)"},
                                      **({cover_key(GRD, "g_flq && !flush && g_fr && g_flc < RLAT"): "not reachable at read latency 1 and 2: the two flush cycles after a reset are at least the read latency"} if par["RLAT"] <= 2 else {})))

# ---- stage f.3 (docs/86 section 5, step 1): the agent's bound with bounded, nonzero service delays; budget line "ob8"
POTD = ("{c}. rtl/sys/sys_agent.v alone, the candidate's response stage (round robin) and credit sizing (SHARED, {cr} credits, {fw} in flight per direction), data operations of 1 to {nm} words, with BOUNDED service delays: every "
        "interface that is asked serves within D = {d} cycles (X-req, S-take, L-ack, W-move, R-move, each a separate named assumption of the file's block FORMAL_AGT_POTD); L-open, S-noflush, A-len, L-zero as before. By INDUCTION: the scaled potential "
        "(D + 2) phi + (D + 1 - stall) falls in every cycle, so the oldest refill in flight is answered within (D + 2)({nm} + 8) + D + 1 = {bw} cycles of becoming the oldest and the oldest drain within {br}. A finite bound; tightness is not claimed. "
        "That the response queue is without room for at most D + 1 cycles and that credits cannot bind are proved, not assumed. {x}")
def potd(name, d, par=None, nm=3, x=""):
    f = dict(dict(AG, RSRR=1, CRM=1, CR=4), **(par or {}))
    C(name, "OB-8", "progd", "sys_agent", AGT, f, 14, 1, POTD.format(c="INDUCTIVE", cr=f["CR"], fw=f["FW"], nm=nm, d=d, bw=(d + 2) * (nm + 8) + d + 1, br=(d + 2) * (nm + 7) + d + 1, x=x),
      rtl_defines=["FORMAL_AGT", "FORMAL_AGT_LEM=0", "FORMAL_AGT_GB=4", f"FORMAL_AGT_POTD={d}", f"FORMAL_AGT_NM={nm}"], defines=["FORMAL"], cover=22, informative=True)
potd("progress_delay_d1", 1)
potd("progress_delay_d2", 2)
potd("progress_delay_d4", 4)
potd("progress_delay_d2_3_in_flight_6_credits", 2, dict(FW=3, FR=3, CR=6))

# ---- stage f.3 (docs/86 section 5, step 3): the L1 channels' service guarantees under bounded lane grants; budget line "ob8"
SVW = ("INDUCTIVE. rtl/l1/l1_wr.v ALONE, every input free (the flush in any cycle). ASSUMED: a lane that asks is granted within G = {g} cycles (L-grant). V1: an offered, expected stream word is taken within G + 1 cycles. V2: once the oldest request "
       "has received all its words it is acknowledged within (G + 2) WF + G + 1 = {b} cycles (a potential that falls in every cycle). Finite bounds; tightness is not claimed. {t}")
for tag, par, g in (("g1", dict(), 1), ("g3", dict(), 3), ("g7_4_lanes", dict(NLW=4, NO=4, WF=4, WQ=2), 7)):
    f = dict(dict(WF=2), **par)
    C(f"l1svc_wr_{tag}", "OB-8", "l1svc", "l1_wr_s1_ind", [H("l1_wr_s1_ind.sv"), WRF], par, 8, 1, SVW.format(g=g, b=(g + 2) * f["WF"] + g + 1, t=tag), rtl_defines=["FORMAL_L1", f"FORMAL_WR_SVC={g}"], cover=30)
SVR = ("INDUCTIVE. rtl/l1/l1_rd.v ALONE, every input free (the flush in any cycle, as the guard gives it). ASSUMED: a lane that asks is granted within G = {g} cycles (L-grant), and of the memory that a granted read returns after the read latency. "
       "V3: while a request is outstanding the oldest stream word not taken is in the store within G + latency + 2 = {b} cycles (a potential that falls in every cycle). A finite bound; tightness is not claimed. {t}")
for tag, par, g in (("g1_latency_1", dict(), 1), ("g3_latency_2", dict(FRLAT=2), 3), ("g3_latency_4", dict(FRLAT=4), 3)):
    C(f"l1svc_rd_{tag}", "OB-8", "l1svc", "l1_rd_s2_ind", [H("l1_rd_s2_ind.sv"), RDF], par, 10, 1, SVR.format(g=g, b=g + par.get("FRLAT", 1) + 2, t=tag), rtl_defines=["FORMAL_L1", f"FORMAL_RD_SVC={g}"], cover=30)
# ---- stage f.3 (docs/86 section 6; AC-70): what channel-level round robin gives one lane request; budget line "ac70"
LWT = ("INDUCTIVE. rtl/l1/l1_xbar.v with its banks and round-robin arbiters and, for port 0, the real {ch} channel; the lanes of the other port, requests, streams, flush and reset free; one symbolic lane; the arbiters' pointers probed. "
       "{p} Nothing is assumed of any client. {t}")
def lane(name, par, rd):
    f = dict(dict(TP=1, NP=2, NB=2, NLR=2, NLW=2, RLAT=1), **par); nc = f["NP"] if f["TP"] else 2 * f["NP"]; arb = ("g_tp.g_arb.g_r03." + ("u_r" if rd else "u_w")) if f["TP"] else "g_sp.g_r03.u_a"; cw = max(1, (nc - 1).bit_length())
    pr = [(f"p_ptr[{b * cw + cw - 1}:{b * cw}]", f"dut.g_bank[{b}].{arb}.g_r012.ptr") for b in range(f["NB"])]
    C(name, "AC-70", "lane", "lane_wait_fv", [H("lane_wait_fv.sv"), R("rtl", "l1", "l1_xbar.v"), R("rtl", "l1", "l1_bank.v"), R("rtl", "memory", "l0_rarb.v"), R("rtl", "memory", "l0_warb.v"), R("rtl", "l1", "l1_arb4.v"), RDF if rd else WRF],
      dict(par, RD=1 if rd else 0), 10, 1, LWT.format(ch="read" if rd else "write", t=name,
      p=(f"READ: two lanes of one channel never ask for the same bank (NLR divides NB); a lane request waits at most NC - 1 = {nc - 1} cycles." if rd else
         f"WRITE: wait + NC x (older lanes of the channel at the same bank) + (places from the bank's pointer) <= NLW x NC - 1; a lane request waits at most {f['NLW'] * nc - 1} cycles.")),
      rtl_defines=["FORMAL_L1"], probes=pr, cover=12,
      cover_not_in_configuration=({} if rd else {cover_key(H("lane_wait_fv.sv"), "v && w == NLW * NC - 1"): "tightness of the lane bound: not claimed; reported as reached or not"}))
lane("lane_wait_write_1r1w", dict(), 0)
lane("lane_wait_write_1rw", dict(TP=0), 0)
lane("lane_wait_write_1r1w_4_lanes", dict(NLW=4), 0)
lane("lane_wait_read_1r1w", dict(), 1)
lane("lane_wait_read_1rw", dict(TP=0), 1)
lane("lane_wait_read_1rw_latency_2", dict(TP=0, RLAT=2), 1)

# ---- stage f.3: seeded bugs of the read-side joint invariant (docs/86 section 3), each in a copy, refuted from reset by rdown_1_port
RD1 = "rdown_1_port"
seeded("rdown_tracker_ends_one_word_early", RD1, "l1_front.v", "ce[et] <= acp + {{(SW-16){1'b0}}, e_rn}; acp <=", "ce[et] <= acp + {{(SW-16){1'b0}}, e_rn} - 1'b1; acp <=",
       "the read-end tracker records a request's end one word early: the table would end a read whose last word is still to be taken", row="OB-3")
seeded("rdown_end_without_the_last_word", RD1, "l1_front.v", "assign rd_end[gp] = (en != {(FW+1){1'b0}}) && !dd[SW-1] && !fl_done[gp];", "assign rd_end[gp] = (en != {(FW+1){1'b0}}) && !fl_done[gp];",
       "the tracker ends its oldest request in every cycle, whether its words were taken or not: a pending read loses the table's protection", row="OB-3")
seeded("rdown_lane_word_beyond_the_request", RD1, "l1_rd.v", "l_act[j] = c_valid && (l_w[j] < {1'b0, c_words});", "l_act[j] = c_valid && (l_w[j] <= {1'b0, c_words});",
       "the read channel issues one lane word beyond its request: a bank read outside the authorized range", row="OB-3")
seeded("rdown_lane_word_beyond_the_request_bound_14", RD1, "l1_rd.v", "l_act[j] = c_valid && (l_w[j] < {1'b0, c_words});", "l_act[j] = c_valid && (l_w[j] <= {1'b0, c_words});",
       "the read channel issues one lane word beyond its request, searched to 14 cycles (docs/86 addition 4: within 10 cycles of the reset no request has all its words issued, so the 10-cycle check could not reach the bug)", row="OB-3", depth=14)
seeded("rdown_read_count_not_raised", RD1, "l1_own.v", "rqn[p] <= rqn[p] + (rd_acc[p] ? 1'b1 : 1'b0) - (r_end[p] ? 1'b1 : 1'b0);", "rqn[p] <= rqn[p] - (r_end[p] ? 1'b1 : 1'b0);",
       "the table does not count an accepted read: the entry could be freed under it", row="OB-3")
seeded("s2_lane_word_beyond_the_request", "s2_read_lane_ownership_latency_1", "l1_rd.v", "l_act[j] = c_valid && (l_w[j] < {1'b0, c_words});", "l_act[j] = c_valid && (l_w[j] <= {1'b0, c_words});",
       "the read channel issues one lane word beyond its request (two lanes: a lane that has finished asks again while the other has not; docs/86 addition 5)", row="OB-3")

# ---- stage f.3, addition 6 of docs/86: one REAL port beside an ABSTRACT one (the table and the front are those of two ports)
RDA = [H("rdown_abs_fv.sv")] + FRONT + [GRD, RDF, WRF]
for tag, par in (("port_0", dict(REALP=0)), ("port_1", dict(REALP=1)), ("port_0_latency_4", dict(REALP=0, RLAT=4)), ("port_0_l1_reset", dict(REALP=0, RESETS=1)), ("port_0_combinational_control", dict(REALP=0, RCM=0))):
    rp = par["REALP"]
    C(f"rdown_abs_{tag}", "OB-3", "rdown", "rdown_abs_fv", RDA, par, 10, 1, "INDUCTIVE. " + RDT[11:] + "TWO ports at the table and the front, ONE of them real (its guard and channels, every invariant above); what the other port's guard and channels give is FREE "
      "within the statements the real port is shown to keep (ready only while open; a flush done only while not open; never more outstanding requests than the table counts places for). " + tag, rtl_defines=RDJ, cover=20,
      probes=[("p_gs[1:0]", f"g_port[{rp}].g_r.u_g.st"), ("p_gs[3:2]", f"g_port[{rp}].g_r.u_g.dr"), ("p_gs[6:4]", f"g_port[{rp}].g_r.u_rd.f_flc"), ("p_gs[7:7]", f"g_port[{rp}].g_r.u_rd.f_fr")],
      cover_not_in_configuration={cover_key(GRD, "f_wrapped && open"): "the epoch's wraparound needs more openings than the cover bound", cover_key(GRD, "whi == capw && cfg_whi > capw"): "CFGV = 1: a window beyond the capacity never reaches the guard"})
