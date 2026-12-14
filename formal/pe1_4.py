#!/usr/bin/env python3
"""Formal checks of PE-1.4 (docs/29 section 8, docs/32): Yosys + yosys-smtbmc + z3.

    python3 formal/pe1_4.py [--quick] [--only prefix] [--bugs] [--out dir] [--no-bugs]     -> results/pe1_4/formal/pe1_4.json
    (tools/pe1_4.py step `formal` runs the five groups and the seeded bugs side by side and merges them)

Groups (requirement of docs/29 section 8 in brackets):
  xbar   rtl/l1/l1_xbar.v, harness formal/pe1_4/l1_xbar_fv.sv: per-cycle grant rules, response timing and tag by induction; the data of a
         response for a symbolic word, bounded  [F7]
  rd     rtl/l1/l1_rd.v: the reservation and counting invariant stated inside the module, by induction with every input free (wrapper
         l1_rd_ind.sv)  [F1, F3]; the reference model of the stream, bounded (l1_rd_fv.sv)  [F2, F3, F11]
  wr     rtl/l1/l1_wr.v: the FIFO and counting invariant inside the module, by induction with every input free (l1_wr_ind.sv)  [F3, F4, F5];
         the link monitor and a symbolic word of the bank, bounded (l1_wr_fv.sv)  [F4, F5, F6, F11]
  arb    rtl/memory/l0_rarb.v at the client counts the L1 uses (2, 4 and 6 channels): safety, the bound on waiting by induction, and the
         two policies without a bound shown by a counterexample (expect = FAIL: a finding, not a defect of the check)  [F8]
  top    rtl/l1/l1_top.v, one port, small (l1_top_fv.sv): the link monitor and write-then-read of a symbolic word, bounded  [F9, F10, F11]
Every result says how far it goes: `bmc` is a bounded check from reset to the depth given; `induction` PASS means the assertions hold in
every reachable state of the reduced-size module under the assumptions the harness states; anything else is reported as it came out.
Seeded bugs (tools/pe1_4_bugs.py, requirement F12): each mutation is run through the check named for it and must make it fail.
"""
import importlib.util, json, os, shutil, sys, tempfile, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.join(ROOT, "tools"), ROOT]
_s = importlib.util.spec_from_file_location("formal_pe1_3", os.path.join(ROOT, "formal", "pe1_3.py")); F3 = importlib.util.module_from_spec(_s); _s.loader.exec_module(F3)      # smt() and solve() of PE-1.3, unchanged
R = lambda *p: os.path.join(ROOT, *p)
H = lambda f: R("formal", "pe1_4", f)
L1 = [R("rtl", "l1", f) for f in ("l1_top.v", "l1_guard.v", "l1_rd.v", "l1_rd_lb.v", "l1_wr_ll.v", "l1_wr.v", "l1_xbar.v", "l1_bank.v")]
ARB = [R("rtl", "memory", "l0_rarb.v"), R("rtl", "memory", "l0_warb.v"), R("rtl", "l1", "l1_arb4.v")]
MON = R("rtl", "interfaces", "l1_link_monitor.sv")
FILES = dict(xbar=[H("l1_xbar_fv.sv"), R("rtl", "l1", "l1_xbar.v"), R("rtl", "l1", "l1_bank.v")] + ARB, rd_ind=[H("l1_rd_ind.sv"), R("rtl", "l1", "l1_rd.v")], rd=[H("l1_rd_fv.sv"), R("rtl", "l1", "l1_rd.v")],
             wr_ind=[H("l1_wr_ind.sv"), R("rtl", "l1", "l1_wr.v")], wr=[H("l1_wr_fv.sv"), R("rtl", "l1", "l1_wr.v"), MON], arb=ARB, top=[H("l1_top_fv.sv")] + L1 + ARB + [MON])
DF = ["FORMAL", "FORMAL_L1"]
C = lambda name, group, top, files, params, depth, k, what, **kw: dict(name=name, group=group, top=top, files=files, defines=kw.pop("defines", DF), params=params, depth=depth, k=k, what=what, **kw)
CHECKS = [
    # ---- interconnect
    C("xbar_grants_1r1w", "xbar", "l1_xbar_fv", "xbar", dict(TP=1, DATA=0), 8, 3, "F7, INDUCTIVE. Two ports, two banks, 1R1W, two lanes per channel: a grant only to a lane that asks; per bank one read and one write at most; a bank somebody asks for is used; the write lane is the "
      "channel's oldest; a response exactly one cycle after its grant with the grant's tag; lane requests, pointers, levels and resets free"),
    C("xbar_grants_1rw_latency_2", "xbar", "l1_xbar_fv", "xbar", dict(TP=0, RLAT=2, DATA=0), 8, 4, "F7, INDUCTIVE. The same with single-port banks (one access per bank and cycle, never a read and a write) and read latency 2"),
    C("xbar_grants_3_ports_r1", "xbar", "l1_xbar_fv", "xbar", dict(TP=0, NP=3, POL=1, DATA=0), 6, 3, "F7, INDUCTIVE. Three ports (six channels on one arbiter), single-port banks, policy R1"),
    C("xbar_grants_3_ports_r3", "xbar", "l1_xbar_fv", "xbar", dict(TP=0, NP=3, POL=3, DATA=0), 6, 3, "F7, INDUCTIVE. Three ports, single-port banks, policy R3 with free levels. ASSUMED here and only here (by the formal block of the R3 arbiter rtl/memory/l0_warb.v, "
      "which every formal read of that file switches on): a channel that asked for a bank and was not granted keeps asking - what l1_rd and l1_wr do", defines=DF + ["FORMAL_FREE"]),
    C("xbar_grants_4_banks_4_lanes", "xbar", "l1_xbar_fv", "xbar", dict(NB=4, NP=1, NLR=4, NLW=4, DATA=0), 6, 3, "F7, INDUCTIVE. One port, four banks, four lanes per channel, 1R1W"),
    C("xbar_data_1r1w", "xbar", "l1_xbar_fv", "xbar", dict(TP=1, DATA=1), 9, 0, "F7, BOUNDED. A symbolic word: the response of a read granted for it carries the word as the granted writes left it at the grant (a write of the same cycle is not seen)"),
    C("xbar_data_1rw_latency_2", "xbar", "l1_xbar_fv", "xbar", dict(TP=0, RLAT=2, DATA=1), 9, 0, "F7, BOUNDED. The same with single-port banks and read latency 2"),
    # ---- read channel
    C("rd_invariant", "rd", "l1_rd_ind", "rd_ind", dict(), 10, 1, "F1, F3, INDUCTIVE. Two lanes, store of 4 words, 2 requests, every input free (requests up to 65,535 words, takes, grants, limits, resets): a response finds its place reserved and empty; "
      "a granted read's place is free; the places in use are exactly the positions issued and not taken; stored + in flight <= store; outstanding requests <= the limit. ASSUMED: a granted read returns after one cycle with its tag (xbar_grants)"),
    C("rd_invariant_latency_2", "rd", "l1_rd_ind", "rd_ind", dict(FRLAT=2), 10, 1, "F1, F3, INDUCTIVE. The same with read latency 2 (two reads in flight per lane)"),
    C("rd_invariant_4_lanes", "rd", "l1_rd_ind", "rd_ind", dict(NLR=4, NI=2, RB=4, RQ=2), 6, 1, "F1, F3, INDUCTIVE. Four lanes (lane j reads the words j, j + 4, ...), a link of two words, store of 4 words", budget=1800),
    C("rd_stream", "rd", "l1_rd_fv", "rd", dict(AW=2, MAXW=4), 10, 0, "F2, F3, BOUNDED. Reference model of the stream over a symbolic memory of four words: every offered word is the next owed word of the oldest request; never more than owed, than the "
      "widths; nothing accepted at the limit; requests of 0 to 4 words free. Depth 10: a request is answered 4 cycles after its acceptance", budget=1500),
    C("rd_stream_latency_2_resets", "rd", "l1_rd_fv", "rd", dict(AW=2, MAXW=3, RLAT=2, RESETS=1), 9, 0, "F2, F11, BOUNDED. The same with read latency 2 and a reset in any cycle: after a reset no word of the time before it is offered", budget=1500),
    C("rd_stream_two_byte_words", "rd", "l1_rd_fv", "rd", dict(AW=2, MAXW=3, WB=2), 9, 0, "F2, BOUNDED. Two-byte words and any count of valid last bytes: the bytes behind the valid ones of a last word are zero", budget=1500),
    # ---- write channel
    C("wr_invariant", "wr", "l1_wr_ind", "wr_ind", dict(), 8, 1, "F3, F4, F5, INDUCTIVE. Two lanes, FIFO of 4 words, 2 requests, every input free: the FIFO never overflows; expected + stored words = words not yet on a lane; a request's count of "
      "unwritten words = its words not on a lane + the lanes that hold one: an acknowledgment only when every word was granted its bank write; outstanding requests <= the limit", budget=1500),
    C("wr_invariant_4_lanes", "wr", "l1_wr_ind", "wr_ind", dict(NLW=4, NO=4, WF=4, WQ=2), 6, 1, "F3, F4, F5, INDUCTIVE. Four lanes, a link of four words, FIFO of 4 words", budget=2400),
    C("wr_contract", "wr", "l1_wr_fv", "wr", dict(), 9, 0, "F4, F5, F6, BOUNDED. The link monitor (take only what is offered and expected; acknowledgment for the oldest request, with its identifier and epoch, after its last word was taken; limits) and a "
      "symbolic word of the bank: at an acknowledgment the request's words are in the bank at address + index, a last word under its valid bytes, in stream order. Two-byte words. Depth 9: a request is acknowledged 4 cycles after its acceptance", budget=2400),
    C("wr_contract_resets", "wr", "l1_wr_fv", "wr", dict(RESETS=1, MAXW=3), 8, 0, "F11, BOUNDED. The same with a reset in any cycle: nothing in a reset; what was in flight is dropped", budget=2400),
    # ---- the bank arbiter at the client counts of the L1
    C("arb_safety_4_R0", "arb", "l0_rarb", "arb", dict(NC=4, POL=0, FFREE=1), 16, 1, "F8, INDUCTIVE. Four channels (two ports on single-port banks), R0, a bank free to refuse: one channel selected at most, only one that asks, somebody whenever anybody asks", defines=["FORMAL_RARB"]),
    C("arb_safety_4_R1", "arb", "l0_rarb", "arb", dict(NC=4, POL=1, FFREE=1), 16, 1, "F8, INDUCTIVE. R1: the same safety", defines=["FORMAL_RARB"]),
    C("arb_safety_4_R2", "arb", "l0_rarb", "arb", dict(NC=4, POL=2, FFREE=1), 16, 1, "F8, INDUCTIVE. R2: the same safety", defines=["FORMAL_RARB"]),
    C("arb_safety_4_R3", "arb", "l0_rarb", "arb", dict(NC=4, POL=3, BND=4, AGW=4, FFREE=1), 16, 1, "F8, INDUCTIVE. R3 (bound 4): the same safety", defines=["FORMAL_RARB", "FORMAL_FREE"]),
    C("arb_wait_2_R1", "arb", "l0_rarb", "arb", dict(NC=2, POL=1, FBND=1, FMASK=3), 20, 1, "F8, INDUCTIVE. R1, two channels (two ports on 1R1W banks: the two read channels, or the two write channels): no channel waits more than 1 cycle. "
      "ASSUMED: the bank is used in every cycle in which somebody asks, and a request persists until granted", defines=["FORMAL_RARB"]),
    C("arb_wait_4_R1", "arb", "l0_rarb", "arb", dict(NC=4, POL=1, FBND=3, FMASK=15), 24, 1, "F8, INDUCTIVE. R1, four channels: no channel waits more than 3 cycles (same assumptions)", defines=["FORMAL_RARB"]),
    C("arb_wait_6_R1", "arb", "l0_rarb", "arb", dict(NC=6, POL=1, FBND=5, FMASK=63), 24, 1, "F8, INDUCTIVE. R1, six channels (three ports on single-port banks): no channel waits more than 5 cycles", defines=["FORMAL_RARB"]),
    C("arb_wait_4_R3_bound_4", "arb", "l0_rarb", "arb", dict(NC=4, POL=3, BND=4, AGW=4, FBND=7, FMASK=15), 30, 10, "F8, INDUCTIVE. R3 with bound 4, four channels, free levels: no channel waits more than 4 + 3 cycles", defines=["FORMAL_RARB"], budget=1500),
    C("arb_wait_4_R3_bound_16", "arb", "l0_rarb", "arb", dict(NC=4, POL=3, BND=16, AGW=8, FBND=19, FMASK=15), 40, 22, "F8, INDUCTIVE. R3 with bound 16 (the centre's value), four channels: no channel waits more than 16 + 3 cycles", defines=["FORMAL_RARB"], budget=2400),
    C("arb_nobound_4_R2", "arb", "l0_rarb", "arb", dict(NC=4, POL=2, FBND=40, FMASK=14), 46, 0, "F8, COUNTEREXAMPLE (expect FAIL). R2 static order, four channels: a channel other than the first waits more than 40 cycles", defines=["FORMAL_RARB"], expect="FAIL"),
    C("arb_nobound_4_R0", "arb", "l0_rarb", "arb", dict(NC=4, POL=0, FBND=40, FMASK=6), 46, 0, "F8, COUNTEREXAMPLE (expect FAIL). R0, four channels: a middle channel waits more than 40 cycles", defines=["FORMAL_RARB"], expect="FAIL"),
    # ---- the subsystem, small
    C("top_roundtrip_1r1w", "top", "l1_top_fv", "top", dict(), 12, 0, "F9, F10, BOUNDED. l1_top with two banks of two one-byte words, one port: the link monitor (the L1 obligations on the port), and a symbolic word: a read request accepted with "
      "no write request outstanding returns what the write stream last put there. Depth 12: a write is acknowledged 4 cycles after its acceptance, a read answered 4 cycles after its", defines=["FORMAL"], budget=2400),
    C("top_roundtrip_1rw_latency_2", "top", "l1_top_fv", "top", dict(TP=0, RLAT=2), 13, 0, "F9, F10, BOUNDED. The same with single-port banks and read latency 2", defines=["FORMAL"], budget=7200),      # the time budget only (PE-1.4: 3000 s; the check took 2790 s alone and ran out of it beside other jobs during the closure)
    C("top_roundtrip_resets", "top", "l1_top_fv", "top", dict(RESETS=1, MAXW=2), 11, 0, "F11, BOUNDED. The same with a reset in any cycle: nothing in a reset; after it the word counts as unknown until written again", defines=["FORMAL"], budget=3000),
]
QUICK = ["xbar_grants_1r1w", "xbar_grants_1rw_latency_2", "rd_invariant", "arb_safety_4_R1", "arb_wait_4_R1", "arb_wait_2_R1"]
# seeded bug -> the formal check that must fail on it (bounded; its depth) -- tools/pe1_4_bugs.py has the mutations and the simulation side
BUG_CHECK = {
    "rd_window_ignored": "rd_invariant", "rd_one_word_too_many": "rd_stream", "rd_taken_word_stays": "rd_invariant", "rd_last_word_bytes": "rd_stream_two_byte_words", "rd_runtime_limit_ignored": "rd_stream",
    "rd_stale_after_reset": "rd_stream_latency_2_resets", "wr_ack_one_word_early": "wr_invariant", "wr_ack_wrong_identifier": "wr_contract", "wr_fifo_overflow": "wr_invariant", "wr_take_without_request": "wr_invariant",
    "wr_partial_word_mask": "wr_contract", "wr_address_of_word": "wr_contract", "wr_runtime_limit_ignored": "wr_contract", "xbar_write_order": "xbar_grants_1r1w", "xbar_single_port_two_accesses": "xbar_grants_1rw_latency_2",
    "xbar_response_tag_stage": "xbar_grants_1rw_latency_2",
}


def run_check(c, tmp, files=None, quick=False, only_bmc=False):
    s, err = F3.smt(c["top"], files or FILES[c["files"]], c["defines"], c["params"], tmp, c["name"])
    if not s:
        return dict(bmc="ERROR", detail=err)
    return F3.solve(s, c["depth"], 0 if only_bmc else c["k"], budget=c.get("budget", 900))


def main():
    a = sys.argv[1:]
    quick, only = "--quick" in a, (a[a.index("--only") + 1] if "--only" in a else None)
    only_bugs = "--bugs" in a
    out = a[a.index("--out") + 1] if "--out" in a else R("results", "pe1_4", "formal")
    os.makedirs(out, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="pe1_4_formal_")
    rows, ok = [], True
    for c in CHECKS:
        if (quick and c["name"] not in QUICK) or (only and not c["name"].startswith(only)) or only_bugs:
            continue
        t0 = time.time()
        r = run_check(c, tmp)
        exp = c.get("expect", "PASS")
        good = (r.get("bmc") == exp) and (exp == "FAIL" or not c["k"] or r.get("induction") == "PASS")
        kind = "counterexample" if exp == "FAIL" else ("inductive" if c["k"] and r.get("induction") == "PASS" else "bounded" if r.get("bmc") == "PASS" else "none")
        rows.append(dict(name=c["name"], group=c["group"], top=c["top"], parameters=c["params"], defines=c["defines"], what=c["what"], expect=exp, established=kind, as_planned=good, seconds=round(time.time() - t0, 1), **r))
        ok &= good
        print(f"{'ok  ' if good else 'DIFF'} {c['name']:34s} bmc {r.get('bmc')} to {r.get('bmc_depth')}" + (f", induction (k = {r.get('induction_k')}) {r.get('induction')}" if c["k"] and "induction" in r else "") + f"  [{rows[-1]['seconds']} s]", flush=True)
    bugs = []
    if only_bugs or (not quick and "--no-bugs" not in a and not only):
        import pe1_4_bugs as BG
        byname = {c["name"]: c for c in CHECKS}
        for b, cn in BUG_CHECK.items():
            c = byname[cn]
            d = BG.mutate(b, os.path.join(tmp, "mut_" + b))
            mf = os.path.join(d, os.path.basename(BG.BUGS[b][0]))
            files = [mf if os.path.basename(f) == os.path.basename(mf) else f for f in FILES[c["files"]]]
            r = run_check(dict(c, name="mut_" + b), tmp, files=files, only_bmc=True)
            det = r.get("bmc") == "FAIL"
            if not det and c["k"]:      # an invariant the mutation breaks only in an unreachable start state would not count: the bounded run from reset must fail
                pass
            bugs.append(dict(bug=b, what=BG.BUGS[b][3], obligation=BG.BUGS[b][4], check=cn, detected=det, bmc=r.get("bmc"), failed_in_step=r.get("failed_in_step"), detail=r.get("detail")))
            ok &= det
            print(f"{'detected    ' if det else 'NOT DETECTED'} {b:32s} by {cn} (bmc {r.get('bmc')}" + (f", step {r.get('failed_in_step')}" if det else "") + ")", flush=True)
    doc = dict(tools="yosys + yosys-smtbmc + z3", quick=quick, checks=len(rows), as_planned=sum(r["as_planned"] for r in rows), inductive=sum(r["established"] == "inductive" for r in rows), bounded=sum(r["established"] == "bounded" for r in rows),
               counterexamples=sum(r["established"] == "counterexample" for r in rows), rows=rows, seeded_bugs=bugs, seeded_bugs_detected=sum(b["detected"] for b in bugs))
    json.dump(doc, open(os.path.join(out, "pe1_4_bugs.json" if only_bugs else "pe1_4.json" if not only else f"pe1_4_{only}.json"), "w"), indent=1)
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"formal: {doc['as_planned']} of {len(rows)} checks as planned ({doc['inductive']} inductive, {doc['bounded']} bounded, {doc['counterexamples']} counterexamples); seeded bugs detected: {doc['seeded_bugs_detected']} of {len(bugs)}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
