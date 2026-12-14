#!/usr/bin/env python3
"""Seeded bugs of PE-1.4 (docs/29 requirement F12, docs/32): text mutations of the L1 RTL, one per obligation of the L1 side of the link.

    python3 tools/pe1_4_bugs.py [--out results/pe1_4/seeded_bugs.json] [name ...]

A mutation is detected when a named check fails on the mutated RTL and passes on the original. Vehicles here: the unit bench (scoreboard,
link monitor, limits, final image) at the listed hardware points, and the listed directed tests. formal/pe1_4.py adds the formal check of
each mutation where one applies. A mutation whose source line no longer exists is an error, not a pass.
"""
import json, os, shutil, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
import l1_unit as U  # noqa: E402

RD, WR, XB = "rtl/l1/l1_rd.v", "rtl/l1/l1_wr.v", "rtl/l1/l1_xbar.v"
# name -> (file, old text, new text, what, obligation, grid points, directed tests)
BUGS = {
    "rd_window_ignored": (RD, "l_win[j] = (l_d < RB);", "l_win[j] = 1'b1;", "a read is issued although its place in the reorder store is not free", "O-1 (a), F1", ["RB4", "NLR8"], []),
    "rd_one_word_too_many": (RD, "l_act[j] = c_valid && (l_w[j] < {1'b0, c_words});", "l_act[j] = c_valid && (l_w[j] <= {1'b0, c_words});", "a read request is answered with one word more than asked", "E-1 (a)", ["centre"], []),
    "rd_taken_word_stays": (RD, "      sv[tx] <= 1'b0;\n", "", "a word taken on the stream stays valid in the store (duplicate)", "E-1 (a), E-2", ["centre"], []),
    "rd_last_word_bytes": (RD, "x >= sb[tx]) md[x*8 +: 8] = 8'h00;", "x > sb[tx]) md[x*8 +: 8] = 8'h00;", "one byte too many of a partial last word is sent", "O-1 (a) (data)", ["centre", "WB64_MASKG64"], []),
    "rd_runtime_limit_ignored": (RD, "assign rq_ready = rst_n && !flush && (rc < RQ) && (rc < cfg_rmax);", "assign rq_ready = rst_n && !flush && (rc < RQ);", "the runtime limit of outstanding read requests is ignored", "C-4", [], ["one_request_outstanding"]),
    "rd_stale_after_reset": (RD, "hs <= {SQ{1'b0}}; sv <= {RB{1'b0}}; sl <= {RB{1'b0}}; sr <= {RB{1'b0}}; st_illegal <= 1'b0;", "hs <= {SQ{1'b0}}; sl <= {RB{1'b0}}; sr <= {RB{1'b0}}; st_illegal <= 1'b0;", "words stored before a reset are offered after it", "R-1", [], ["reset_in_flight_mid_1r1w", "reset_in_flight_twice_1r1w", "reset_in_flight_early_1r1w", "reset_in_flight_late_1r1w"]),
    "wr_ack_one_word_early": (WR, "(q_rem[qh] == 17'd0);", "(q_rem[qh] <= 17'd1);", "a write request is acknowledged while one word is not yet in the bank", "T-1, T-2", ["centre", "TP0"], []),
    "wr_ack_wrong_identifier": (WR, "assign k_id = qi[qh];", "assign k_id = qi[de];", "the acknowledgment carries the identifier of another request", "I-1, O-3 (a)", ["centre", "RQ8_WQ8"], []),
    "wr_fifo_overflow": (WR, "    if ({{(FPW+1){1'b0}}, et} > {{(OW){1'b0}}, room}) et = room[OW-1:0];\n", "", "words are taken although the receive FIFO has no place", "C-3", ["WF4", "NLW1"], []),
    "wr_take_without_request": (WR, "    if ({{21{1'b0}}, et} > {{(OW){1'b0}}, exw}) et = exw[OW-1:0];\n", "", "words are taken that no accepted request expects", "C-3, O-2", ["centre", "NP2_POL1"], []),
    "wr_partial_word_mask": (WR, "|| (x * MASKG < lb);", "|| 1'b1;", "a partial last word is written whole", "C-2", ["centre", "WB16"], []),
    "wr_address_of_word": (WR, "l_a[k] <= qa[de] + woff;", "l_a[k] <= qa[de] + {1'b0, d_off};", "the words of one cycle are written to one address", "C-2", ["centre"], []),
    "wr_runtime_limit_ignored": (WR, "assign wq_ready = rst_n && !flush && (wc < WQ) && (wc < cfg_wmax);", "assign wq_ready = rst_n && !flush && (wc < WQ);", "the runtime limit of outstanding write requests is ignored", "C-4", [], ["one_request_outstanding"]),
    "xbar_write_order": (XB, "(|wf) ? (wf & (~wf + 1'b1)) : (wh & (~wh + 1'b1));", "(wh & (~wh + 1'b1));", "two words of one channel for one bank are written lowest lane first instead of oldest first", "C-2 (stream order)", [],
                         ["same_address_writes_under_contention_1rw", "same_address_writes_under_contention_1rw_2banks", "same_address_writes_under_contention_1rw_static", "same_address_writes_under_contention_1rw_3ports"]),
    "xbar_single_port_two_accesses": (XB, ".fire(|{wreq, rreq}), .sel({wsel, rsel}));", ".fire(|{wreq, rreq}), .sel());\n        assign rsel = rreq & (~rreq + 1'b1); assign wsel = wreq & (~wreq + 1'b1);",
                                      "a single-port bank is read and written in one cycle", "MO, F7", ["TP0", "NP2_TP0_POL1"], []),
    "xbar_response_tag_stage": (XB, "assign rs_tag[gx*TGW +: TGW] = t[(RLAT-1)*TGW +: TGW];", "assign rs_tag[gx*TGW +: TGW] = t[0 +: TGW];", "with read latency 2 a response carries the tag of the following grant", "O-1 (a)", ["RLAT2", "TP0_RLAT2"], []),
}
GRID = dict(U.GRID)


def mutate(name, d):
    f, old, new = BUGS[name][:3]
    s = open(os.path.join(ROOT, f)).read()
    if s.count(old) != 1:
        raise RuntimeError(f"{name}: the mutated text occurs {s.count(old)} times in {f}")
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, os.path.basename(f)), "w").write(s.replace(old, new))
    return d


def check(name, seeds=(12, 13, 14)):
    f, old, new, what, clause, pts, dts = BUGS[name]
    ov = mutate(name, os.path.join(U.BUILD, "l1_unit", "mut", name))
    D = U.directed()
    found, clean = [], True
    for p in pts:
        for s in seeds:
            base = U.one((p, GRID[p], s))
            clean &= base["passed"]
            exe = U.build(GRID[p], ov, "_mut_" + name)
            h = dict(U.HW, **GRID[p])
            sp = os.path.join(U.BUILD, "l1_unit", "stim", f"{p}_{s}.txt")      # the stimulus the original just ran
            r = U.run(exe, GRID[p], sp)
            if not (r["rc"] == 0 and r["finished"] and r["errors"] == 0):
                found.append(dict(vehicle=f"unit bench, point {p}, seed {s}", first_message=(r["messages"] or ["not finished" if not r["finished"] else "exit code"])[0]))
                break
    for t in dts:
        base = U.run_directed(t, D[t])
        clean &= base["passed"]
        r = U.run_directed(t, D[t], ov, "_mut_" + name)
        if not r["passed"]:
            found.append(dict(vehicle=f"directed test {t}", first_message=(r["messages"] or ["illegal flag / not finished"])[0]))
    shutil.rmtree(ov, ignore_errors=True)
    return dict(bug=name, file=f, what=what, obligation=clause, original_passes=clean, detected=bool(found), detected_by=found, vehicles=len(pts) * len(seeds) + len(dts))


def main():
    a = sys.argv[1:]
    out = a[a.index("--out") + 1] if "--out" in a else None
    names = [x for x in a if x in BUGS] or list(BUGS)
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(4) as ex:
        rows = list(ex.map(check, names))
    for r in rows:
        print(("detected    " if r["detected"] else "NOT DETECTED") + ("" if r["original_passes"] else " (ORIGINAL FAILS)"), r["bug"], "-", (r["detected_by"] or [{}])[0].get("vehicle", ""), "|", (r["detected_by"] or [{}])[0].get("first_message", ""))
    ok = all(r["detected"] and r["original_passes"] for r in rows)
    if out:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        json.dump(dict(bugs=len(rows), detected=sum(r["detected"] for r in rows), rows=rows), open(out, "w"), indent=1)
    print(f"seeded bugs: {sum(r['detected'] for r in rows)} of {len(rows)} detected by the unit bench or a directed test")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
