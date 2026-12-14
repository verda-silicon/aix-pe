#!/usr/bin/env python3
"""Seeded bugs of the PE-1.4 closure: the eighteen required categories (plan section 13.11; docs/36 section 4).

    python3 tools/pe1_4c_bugs.py [--out results/pe1_4_closure/seeded_bugs.json] [--only NAME ...] [--no-formal] [--jobs N]

Every mutation is one deliberate change of the RTL (a text replacement, applied to a copy of the file). It must be detected twice:
  in simulation   by a named test that the unmutated RTL passes: a point or a directed test of the L1 unit bench under port contract version 1
                  (tools/l1_unit.py) or version 2 (tools/l1_unit_v2.py), a protocol scenario of the closed path with its reference checker
                  (tools/pe1_4c_protocol.py), or the arbitration wait test below
  formally        by a named check of formal/pe1_4.py, formal/pe1_4c.py or formal/pe1_3.py, which must FAIL on the mutated file in a bounded run
                  from reset (an invariant broken only in an unreachable state would not count)
The sixteen mutations of PE-1.4 (tools/pe1_4_bugs.py) are used again where they are the category; the others are new. RTL mutations are kept apart
from removed assumptions: the latter are the `cex` checks of formal/pe1_4c.py, not in this file.
"""
import importlib.util, json, os, sys, tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
import l1_unit as U, l1_unit_v2 as U2, pe1_4_bugs as B4, pe1_4c_protocol as PR, gen_params as GP, pe_run as P  # noqa: E402
from fwd_stimulus import SplitMix64  # noqa: E402
from model.reference import v3_contract as VC  # noqa: E402


def _load(path, name):
    s = importlib.util.spec_from_file_location(name, os.path.join(ROOT, path)); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    return m


F4, F4C, F3 = _load("formal/pe1_4.py", "f_pe1_4"), _load("formal/pe1_4c.py", "f_pe1_4c"), _load("formal/pe1_3.py", "f_pe1_3")
RD, WR, XB, GD = "rtl/l1/l1_rd.v", "rtl/l1/l1_wr.v", "rtl/l1/l1_xbar.v", "rtl/l1/l1_guard.v"
DI, OG, DO, RARB = "rtl/dma/l0_dma_in.v", "rtl/dma/l0_dma_out_guard.v", "rtl/dma/l0_dma_out.v", "rtl/memory/l0_rarb.v"
M = lambda cat, name, f, pairs, what, sim, formal: dict(cat=cat, name=name, file=f, pairs=pairs, what=what, sim=sim, formal=formal)
OLD = lambda cat, name: dict(cat=cat, name=name, pe1_4=True)            # a mutation of tools/pe1_4_bugs.py: its own simulation tests and formal check
# sim: ("unit1", [points], [directed]) | ("unit2", [points]) | ("unit2d", [directed]) | ("proto", [scenarios]) | ("arb", policy)
# formal: (driver, check name)
MUT = [
    OLD(1, "xbar_single_port_two_accesses"),
    M(2, "xbar_bank_select_of_writes", XB, [("assign whit[gx] = wr_valid[gx] && (wr_addr[gx*AW +: BWD] == gb);", "assign whit[gx] = wr_valid[gx] && (wr_addr[gx*AW +: BWD] == (NB - 1 - gb));")],
      "a write is decoded to another bank than its address names (reads are decoded correctly)", ("unit1", ["centre", "NB16"], []), ("pe1_4", "xbar_data_1r1w")),
    M(2, "xbar_row_address_of_reads", XB, [("for (m = 0; m < TR; m = m + 1) if (rg[m]) ra = ra | ((DEPTH > 1) ? rq_addr[m*AW + ((NB > 1) ? BWD : 0) +: DW] : 1'b0);", "for (m = 0; m < TR; m = m + 1) if (rg[m]) ra = ra | ((DEPTH > 1) ? rq_addr[m*AW +: DW] : 1'b0);")],
      "the row of a read is taken from the low address bits (the bank bits) instead of the row bits", ("unit1", ["centre", "TP0"], []), ("pe1_4", "xbar_data_1r1w")),
    OLD(3, "wr_partial_word_mask"),
    M(3, "dma_in_partial_last_word_written_whole", DI, [("lm[i] <= ({{(32-LW){1'b0}}, left} == kof[i] + 32'd1) ? pm : {MKW{1'b1}};", "lm[i] <= {MKW{1'b1}};")],
      "DMA-IN writes a partial last word whole: the L0 bytes outside the transfer are overwritten", ("proto", ["partial_last_words_into_nonzero_memory"]), ("pe1_4c", "dma_in_end_to_end")),
    M(4, "rd_response_dropped", RD, [("    for (k = 0; k < NLR; k = k + 1) if (ls_valid[k]) begin\n      tx = ls_tag[k*TGW +: TGW];", "    for (k = 0; k < NLR; k = k + 1) if (ls_valid[k] && !(k != 0 && ls_valid[0])) begin\n      tx = ls_tag[k*TGW +: TGW];")],
      "a read response is dropped when lane 0 has one in the same cycle", ("unit1", ["centre", "NLR8"], []), ("pe1_4", "rd_invariant")),
    OLD(5, "rd_taken_word_stays"),
    M(6, "xbar_response_to_another_port", XB, [("      assign rs_valid[gx] = v[RLAT-1];\n      assign rs_tag[gx*TGW +: TGW] = t[(RLAT-1)*TGW +: TGW];\n      assign rs_data[gx*WB*8 +: WB*8] = bq_all[k[(RLAT-1)*BWD +: BWD]*WB*8 +: WB*8];",
                                                "      assign rs_valid[(gx + NLR) % TR] = v[RLAT-1];\n      assign rs_tag[((gx + NLR) % TR)*TGW +: TGW] = t[(RLAT-1)*TGW +: TGW];\n      assign rs_data[((gx + NLR) % TR)*WB*8 +: WB*8] = bq_all[k[(RLAT-1)*BWD +: BWD]*WB*8 +: WB*8];")],
      "a read response is delivered to the same lane of the next port", ("unit1", ["NP2_POL1", "NP3_TP0_POL1"], []), ("pe1_4", "xbar_grants_1r1w")),
    OLD(7, "rd_window_ignored"),
    M(8, "rd_request_credit_returned_early", RD, [("      sd[tx] <= md; sv[tx] <= 1'b1; sr[tx] <= 1'b0;\n    end\n    // the words taken\n    nlast = 8'd0;\n",
                                                   "      sd[tx] <= md; sv[tx] <= 1'b1; sr[tx] <= 1'b0;\n    end\n    // the words taken\n    nlast = 8'd0;\n    for (k = 0; k < NLR; k = k + 1) if (ls_valid[k] && sl[ls_tag[k*TGW +: TGW]]) nlast = nlast + 8'd1;\n"),
                                                  ("      if (sl[tx]) nlast = nlast + 8'd1;\n", "")],
      "the credit of a read request is returned when its last word arrives in the reorder store, not when it is taken from the stream (docs/39 section 4.3)", ("unit1", [], ["one_request_outstanding", "consumer_stalls_500_cycles"]), ("pe1_4", "rd_invariant")),
    M(9, "wr_build_limit_ignored", WR, [("assign wq_ready = rst_n && !flush && (wc < WQ) && (wc < cfg_wmax);", "assign wq_ready = rst_n && !flush && (wc < cfg_wmax);")],
      "the write channel accepts requests beyond its WQ places: the counter and the queue pointers run over", ("unit1", ["RQ1_WQ1", "RQ2_WQ2", "min"], []), ("pe1_4", "wr_invariant")),
    M(9, "rd_build_limit_ignored", RD, [("assign rq_ready = rst_n && !flush && (rc < RQ) && (rc < cfg_rmax);", "assign rq_ready = rst_n && !flush && (rc < cfg_rmax);")],
      "the read channel accepts requests beyond its RQ places", ("unit1", ["RQ1_WQ1", "RQ2_WQ2", "min"], []), ("pe1_4", "rd_invariant")),
    M(9, "dma_in_table_limit_ignored", DI, [("  assign t_ready = rst_n && link_up && !lkab && (n_tot != DQ);", "  assign t_ready = rst_n && link_up && !lkab;")],
      "the DMA-IN controller accepts descriptors beyond its table", ("proto", ["outcomes_under_back_pressure", "duplicate_identifiers"]), ("pe1_4c", "dma_in_invariant")),
    M(10, "dma_in_l0_address_of_word", DI, [("la[i] <= phys(cur + kof[i][AWD-1:0], glg, g0);", "la[i] <= phys(cur, glg, g0);")],
      "DMA-IN writes the words taken in one cycle to one L0 address", ("proto", ["transfers_in_and_out"]), ("pe1_4c", "dma_in_end_to_end")),
    M(11, "dma_in_completion_before_last_grant", DI, [("  wire done_now = act && (left == {LW{1'b0}}) && ((lv & ~w_grant) == {NWL{1'b0}});", "  wire done_now = act && (left == {LW{1'b0}});")],
      "a DMA-IN descriptor completes when its last word has entered a lane, before its bank has granted it", ("proto", ["regions_of_one_bank"]), ("pe1_4c", "dma_in_end_to_end")),
    OLD(12, "wr_ack_one_word_early"),
    M(13, "dma_out_source_released_before_the_last_grant", DO, [("  assign sr_valid = done_iss; assign sr_id = aid;", "  reg sr_q; always @(posedge clk or negedge rst_n) if (!rst_n) sr_q <= 1'b0; else sr_q <= act && (left == {LW{1'b0}});\n  assign sr_valid = act && (left == {LW{1'b0}}) && !sr_q; assign sr_id = aid;")],
      "the source of a read-out descriptor is released when its last read is requested, not when it is granted", ("proto", ["regions_of_one_bank"]), ("pe1_4c", "dma_out_source_release_ordered")),
    OLD(14, "rd_stale_after_reset"),
    M(14, "rd_flush_keeps_stored_words", RD, [("      hs <= {SQ{1'b0}}; sv <= {RB{1'b0}}; sl <= {RB{1'b0}}; sr <= {RB{1'b0}};\n      for (k = 0; k < NLR; k = k + 1) l_w[k] <= k[16:0];\n    end\n  end\n",
                                               "      hs <= {SQ{1'b0}}; sl <= {RB{1'b0}}; sr <= {RB{1'b0}};\n      for (k = 0; k < NLR; k = k + 1) l_w[k] <= k[16:0];\n    end\n  end\n")],
      "a flush of the port leaves the words in the reorder store valid: they are delivered after the port has opened again", ("unit2", ["centre", "TP0_RLAT2"]), ("pe1_4c", "top2_roundtrip_1r1w")),
    M(15, "guard_duplicate_identifier_accepted", GD, [("  always @* begin w_dup = 1'b0; for (d = 0; d < WQ; d = d + 1) if (ov[d] && oi[d] == wq_id) w_dup = 1'b1; end", "  always @* begin w_dup = 1'b0; end")],
      "the L1 accepts a write request whose identifier an outstanding write request has", ("unit2d", ["duplicate_identifier_while_outstanding"]), ("pe1_4c", "guard_invariant")),
    M(15, "dma_in_duplicate_identifier_accepted", DI, [("if (vd < n_tot && qi[vx] == t_id) v_dup = 1'b1;", "")],
      "the DMA-IN controller accepts a descriptor whose identifier an outstanding descriptor has", ("proto", ["duplicate_identifiers"]), ("pe1_4c", "dma_in_invariant")),
    M(15, "dma_out_guard_duplicate_identifier_accepted", OG, [("if (vd < n_tot && qi[vx] == g_id) v_dup = 1'b1;", "")],
      "the read-out guard accepts a descriptor whose identifier an outstanding descriptor has", ("proto", ["duplicate_identifiers"]), ("pe1_4c", "dma_out_guard_invariant")),
    M(16, "arbiter_waited_the_bound_not_promoted", RARB, [("l0_warb #(.NWC(NC), .PW(PW), .WBND(BND), .AGW(AGW)) u", "l0_warb #(.NWC(NC), .PW(PW), .WBND(0), .AGW(AGW)) u")],
      "R3: a channel that has waited the bound is not put before the levels (the aging counter has no effect)", ("arb", 3), ("pe1_4", "arb_wait_4_R3_bound_4")),
    M(17, "arbiter_round_robin_pointer_stuck", RARB, [("        for (k = 0; k < NC; k = k + 1) if (sel[k]) ptr <= (k == NC - 1) ? {CW{1'b0}} : k[CW-1:0] + 1'b1;\n", "")],
      "R1: the pointer never moves, so the policy is a fixed order and a later channel starves under contention", ("arb", 1), ("pe1_4", "arb_wait_4_R1")),
    OLD(18, "xbar_write_order"),
    M(18, "dma_out_outcome_before_completion", OG, [("  wire fin = d_valid && (n_tot != n_fin);", "  wire fin = (n_tot != n_fin);")],
      "a read-out descriptor is reported OK as soon as it is accepted, before the acknowledgment of its last commit: a consumer of the destination would be released early",
      ("proto", ["transfers_in_and_out", "outcomes_under_back_pressure"]), ("pe1_4c", "dma_out_guard_invariant")),
]
CATS = {1: "Two operations granted to a 1RW bank in the same cycle", 2: "Incorrect bank address decoding", 3: "Incorrect byte write mask", 4: "Lost read response", 5: "Duplicate read response",
        6: "Response routed to the wrong client", 7: "Missing response reservation", 8: "Premature credit return", 9: "Outstanding counter overflow", 10: "DMA-IN destination address corruption",
        11: "DMA-IN early completion", 12: "DMA-OUT acknowledgment before L1 write commit", 13: "Premature source release", 14: "Stale response accepted after reset", 15: "Transaction ID aliasing",
        16: "Incorrect aging counter behavior", 17: "Starvation caused by a broken fairness policy", 18: "Violation of a required memory-ordering dependency"}
WORK = os.path.join(U.BUILD, "pe1_4c_bugs")


def mutate(m):
    d = os.path.join(WORK, "mut", m["name"]); os.makedirs(d, exist_ok=True)
    s = open(os.path.join(ROOT, m["file"])).read()
    for old, new in m["pairs"]:
        if s.count(old) != 1:
            raise RuntimeError(f"{m['name']}: the mutated text occurs {s.count(old)} times in {m['file']}")
        s = s.replace(old, new)
    open(os.path.join(d, os.path.basename(m["file"])), "w").write(s)
    return d


# ---------------------------------------------------------------- the arbitration wait test (categories 16 and 17)
def arb_test(pol, overlay=None, tag=""):
    """One single-port bank, two ports, all four channels asking it in every cycle (long reads and long writes on both ports); R1, or R3 with bound 4 and the
    levels 0 for port 0 and 3 for port 1. The longest run of cycles a channel asks the bank without being granted (measured by the bench) must not exceed what
    the policy guarantees when the bank serves somebody whenever somebody asks: clients - 1 with R1, bound + clients - 1 with R3 (docs/26, RA3)."""
    hw = dict(NB=1, DEPTH=256, TP=0, NP=2, POL=pol, BND=4, NLR=1, NLW=1, NI=1, NO=1, RB=2, WF=2)
    bound = 3 if pol == 1 else 4 + 3
    ops = []
    for i in range(12):
        ops += [dict(idx=4 * i, port=0, kind="R", addr=0, words=40), dict(idx=4 * i + 1, port=0, kind="W", addr=64, words=40), dict(idx=4 * i + 2, port=1, kind="R", addr=128, words=40), dict(idx=4 * i + 3, port=1, kind="W", addr=192, words=40)]
    for o in ops:
        o.update(id=o["idx"] & 255, epoch=0)
    U.order(ops)
    exe = U.build(hw, overlay, tag)
    d = os.path.join(U.BUILD, "l1_unit", "stim"); os.makedirs(d, exist_ok=True)
    sp = os.path.join(d, f"arb_wait_R{pol}{tag}.txt")
    U.write_stimulus(sp, hw, ops, {0: dict(pr=0, pw=0), 1: dict(pr=3, pw=3)}, None)
    r = U.run(exe, hw, sp)
    waits = [r["stats"].get(f"p{p}_{k}_arbitration_wait_max", 0) for p in (0, 1) for k in ("read", "write")]
    ok = r["rc"] == 0 and r["finished"] and r["errors"] == 0 and max(waits) <= bound
    return dict(passed=ok, longest_wait=max(waits), waits=waits, bound=bound, finished=r["finished"], messages=r["messages"][:2])


# ---------------------------------------------------------------- detection in simulation
def sim_unit1(m, ov, tag):
    pts, dts = m["sim"][1], m["sim"][2]
    D = U.directed(); G = dict(U.GRID); found, clean = [], True
    for p in pts:
        for s in (12, 13, 14):
            clean &= U.one((p, G[p], s))["passed"]
            exe = U.build(G[p], ov, tag)
            h = dict(U.HW, **G[p]); ops = U.program(s * 7919 + 3, G[p], n=70 if h["NB"] * h["DEPTH"] >= 256 else 40, style=("mixed", "mixed", "read", "write", "mixed", "mixed", "mixed", "mixed")[s % 8])
            links = U.link_of(s, G[p])
            ports = {q: dict(rmax=(1 + (s + q) % h["RQ"]) if s % 3 == 0 else 255, wmax=(1 + (s + 2 * q) % h["WQ"]) if s % 3 == 1 else 255, iw=(1 + s % h["NI"]) if s % 4 == 2 else None, ew=(1 + s % h["NO"]) if s % 4 == 3 else None,
                         pr=(s + q) % 4, pw=(s + 3 * q + 1) % 4) for q in range(h["NP"])}
            sp = os.path.join(WORK, f"{m['name']}_{p}_{s}.txt"); U.write_stimulus(sp, G[p], ops, ports, links)
            r = U.run(exe, G[p], sp)
            if not (r["rc"] == 0 and r["finished"] and r["errors"] == 0 and r["image"] == U.final_image(ops, G[p])):
                found.append(dict(test=f"unit bench, point {p}, seed {s}", message=(r["messages"] or ["not finished" if not r["finished"] else "final image is not the reference"])[0]))
                break
    for t in dts:
        clean &= U.run_directed(t, D[t])["passed"]
        r = U.run_directed(t, D[t], ov, tag)
        if not r["passed"]:
            found.append(dict(test=f"directed test {t}", message=(r["messages"] or ["not finished" if not r["finished"] else "flags"])[0]))
    return clean, found


def sim_unit2(m, ov, tag, directed):
    found, clean = [], True
    names = m["sim"][1]
    if directed:
        D = U2.directed()
        for t in names:
            U2.OV[:] = [None, ""]; clean &= U2.run_directed(t, D[t])["passed"]
            U2.OV[:] = [ov, tag]; r = U2.run_directed(t, D[t]); U2.OV[:] = [None, ""]
            if not r["passed"]:
                found.append(dict(test=f"directed test {t} (port contract version 2)", message=(r["messages"] or [f"refusals {r['refused']}, expected {r['refused_expected']}"])[0]))
    else:
        G = dict(U2.POINTS)
        for p in names:
            for s in (21, 22):
                U2.OV[:] = [None, ""]; clean &= U2.one((p, G[p], s))["passed"]
                U2.OV[:] = [ov, tag]; r = U2.one((p, G[p], s)); U2.OV[:] = [None, ""]
                if not r["passed"]:
                    k = next(k for k in ("legal", "illegal", "flush", "reset") if not r[k]["passed"])
                    found.append(dict(test=f"unit bench under port contract version 2, point {p}, seed {s}, {k} run", message=(r[k]["messages"] or ["failed"])[0])); break
    return clean, found


def sim_proto(m, ov):
    hw = dict(PR.DEV); cfg = P.config_for(hw); S = PR.scenarios(hw)
    good, bad = PR.build_cpp(cfg), PR.build_cpp(cfg, overlay=ov)
    import subprocess
    found, clean = [], True
    for name in m["sim"][1]:
        stim = os.path.join(WORK, f"{name}.stim"); open(stim, "w").write(S[name]["text"])
        for exe, tag in ((good, "ref"), (bad, m["name"])):
            lg = os.path.join(WORK, f"{name}.{tag}.log")
            subprocess.run([exe, "--stim", stim, "--out", lg], capture_output=True, text=True)
            F = VC.check(S[name]["text"], open(lg).read().splitlines(), hw) if os.path.exists(lg) else ["no log"]
            if tag == "ref": clean &= not F
            elif F: found.append(dict(test=f"protocol scenario {name} (closed path), reference checker", message=F[0]))
    return clean, found


def check(m, formal=True):
    if m.get("pe1_4"):
        r = B4.check(m["name"])
        f, c, det = (None, None, None)
        if formal:
            cn = F4.BUG_CHECK[m["name"]]; c = {x["name"]: x for x in F4.CHECKS}[cn]
            tmp = tempfile.mkdtemp(); d = B4.mutate(m["name"], os.path.join(tmp, "mut"))
            mf = os.path.join(d, os.path.basename(B4.BUGS[m["name"]][0]))
            files = [mf if os.path.basename(x) == os.path.basename(mf) else x for x in F4.FILES[c["files"]]]
            f = F4.run_check(dict(c, name="mut_" + m["name"]), tmp, files=files, only_bmc=True); det = f.get("bmc") == "FAIL"
        return dict(category=m["cat"], category_name=CATS[m["cat"]], mutation=m["name"], origin="tools/pe1_4_bugs.py (PE-1.4)", file=B4.BUGS[m["name"]][0], what=B4.BUGS[m["name"]][3], original_passes=r["original_passes"],
                    detected_in_simulation=r["detected"], simulation_test=(r["detected_by"][0]["vehicle"] if r["detected_by"] else None), first_message=(r["detected_by"][0]["first_message"] if r["detected_by"] else None),
                    formal_check=(c["name"] if c else None), detected_formally=det, formal_result=(f.get("bmc") if f else None), formal_step=(f.get("failed_in_step") if f else None))
    ov = mutate(m); tag = "_mut_" + m["name"]
    kind = m["sim"][0]
    if kind == "unit1": clean, found = sim_unit1(m, ov, tag)
    elif kind == "unit2": clean, found = sim_unit2(m, ov, tag, False)
    elif kind == "unit2d": clean, found = sim_unit2(m, ov, tag, True)
    elif kind == "proto": clean, found = sim_proto(m, ov)
    else:
        a, b = arb_test(m["sim"][1]), arb_test(m["sim"][1], ov, tag)
        clean = a["passed"]
        found = [] if b["passed"] else [dict(test=f"arbitration wait test, policy R{m['sim'][1]}", message=f"a channel waited {b['longest_wait']} cycles for the bank; the policy guarantees at most {b['bound']} (unmutated: {a['longest_wait']})" if b["finished"] else "not finished: a channel starves")]
    f, det = None, None
    if formal:
        drv, cn = m["formal"]; Fm = dict(pe1_4=F4, pe1_4c=F4C)[drv]
        c = {x["name"]: x for x in Fm.CHECKS}[cn]
        tmp = tempfile.mkdtemp(); mf = os.path.join(ov, os.path.basename(m["file"]))
        files = [mf if os.path.basename(x) == os.path.basename(mf) else x for x in Fm.FILES[c["files"]]]
        if not any(x == mf for x in files):
            raise RuntimeError(f"{m['name']}: the formal check {cn} does not read {m['file']}")
        f = Fm.run_check(dict(c, name="mut_" + m["name"], cover=None), tmp, files=files, only_bmc=True); det = f.get("bmc") == "FAIL"
    return dict(category=m["cat"], category_name=CATS[m["cat"]], mutation=m["name"], origin="PE-1.4 closure", file=m["file"], what=m["what"], original_passes=bool(clean), detected_in_simulation=bool(found),
                simulation_test=(found[0]["test"] if found else None), first_message=(found[0]["message"] if found else None), formal_check=(m["formal"][1] if formal else None), detected_formally=det,
                formal_result=(f.get("bmc") if f else None), formal_step=(f.get("failed_in_step") if f else None))


def main():
    a = sys.argv[1:]
    out = a[a.index("--out") + 1] if "--out" in a else None
    only = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] not in ("--out", "--jobs"))]
    formal = "--no-formal" not in a
    os.makedirs(WORK, exist_ok=True)
    rows = []
    for m in MUT:
        if only and m["name"] not in only:
            continue
        try:
            r = check(m, formal)
        except Exception as e:
            r = dict(category=m["cat"], category_name=CATS[m["cat"]], mutation=m["name"], error=str(e)[-400:], original_passes=False, detected_in_simulation=False, detected_formally=False)
        rows.append(r)
        ok = r.get("original_passes") and r.get("detected_in_simulation") and (r.get("detected_formally") or not formal)
        print(f"{'detected    ' if ok else 'NOT DETECTED'} {r['category']:2d} {r['mutation']:46s} sim: {str(r.get('simulation_test'))[:58]:58s} formal: {r.get('formal_check')} {r.get('formal_result')}" + (f" (step {r.get('formal_step')})" if r.get("formal_step") is not None else "") + (f"  ERROR {r['error'][:160]}" if r.get("error") else ""), flush=True)
    cats = {}
    for r in rows:
        ok = bool(r.get("original_passes") and r.get("detected_in_simulation") and (r.get("detected_formally") or not formal))
        cats.setdefault(r["category"], []).append(ok)
    doc = dict(source="plan section 13.11 (AIX_v2_pe_1p4.md): eighteen required categories", mutations=len(rows), detected_in_simulation=sum(bool(r.get("detected_in_simulation")) for r in rows), detected_formally=sum(bool(r.get("detected_formally")) for r in rows),
               categories={str(k): dict(name=CATS[k], mutations=len(v), all_detected=all(v)) for k, v in sorted(cats.items())}, categories_with_every_mutation_detected=sum(all(v) for v in cats.values()), categories_required=18, rows=rows)
    if out:
        os.makedirs(os.path.dirname(out), exist_ok=True); json.dump(doc, open(out, "w"), indent=1)
    print(f"seeded bugs (closure): {doc['categories_with_every_mutation_detected']} of {len(cats)} categories with every mutation detected in simulation" + (" and formally" if formal else "") + f"; {len(rows)} mutations, {doc['detected_in_simulation']} detected in simulation, {doc['detected_formally']} formally")
    return 0 if all(all(v) for v in cats.values()) and (only or len(cats) == 18) else 1


if __name__ == "__main__":
    sys.exit(main())
