#!/usr/bin/env python3
"""Formal checks of the PE-1.4 closure (docs/39, docs/37 package M4): Yosys + yosys-smtbmc + z3.

    python3 formal/pe1_4c.py [--only GROUP] [--quick] [--out results/pe1_4_closure/formal]

  guard   rtl/l1/l1_guard.v: legality of what reaches a channel, identifier uniqueness, the flush, epoch and window, by induction, every input free
  link    rtl/dma/dma_link.v against rtl/l1/l1_guard.v with independent resets: safety by induction; forward progress of the handshake, bounded
  dmain   rtl/dma/l0_dma_in.v: table, identifier uniqueness, word conservation, by induction, every input free; the path from a descriptor to its L0
          commits with a symbolic L1 word, bounded
  dmaog   rtl/dma/l0_dma_out_guard.v: table, identifier uniqueness, legality of what reaches the engine, by induction
  dmao    rtl/dma/l0_dma_out.v (PE-1.3, unchanged): the source release against the read grants, bounded
  top2    rtl/l1/l1_top.v with CV = 2: round trip of a symbolic word with flushes, refusals and a window (bounded)
  cex     expected counterexamples: what fails when the quiescence of the flush is removed
Every check also runs its cover statements (reachability). A property is reported INDUCTIVE only if the induction passed, BOUNDED if only the bounded
run passed; a timeout or an unknown result is reported as such and never as a pass. The checks of PE-1.4 (formal/pe1_4.py) are unchanged and are
run again by their own driver.
"""
import importlib.util, json, os, re, shutil, subprocess, sys, tempfile, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
R = lambda *p: os.path.join(ROOT, *p)
_s = importlib.util.spec_from_file_location("formal_pe1_3", R("formal", "pe1_3.py")); F3 = importlib.util.module_from_spec(_s); _s.loader.exec_module(F3)
H = lambda f: R("formal", "pe1_4c", f)
ARB = [R("rtl", "memory", "l0_rarb.v"), R("rtl", "memory", "l0_warb.v"), R("rtl", "l1", "l1_arb4.v")]
L1 = [R("rtl", "l1", f) for f in ("l1_top.v", "l1_guard.v", "l1_rd.v", "l1_rd_lb.v", "l1_wr_ll.v", "l1_wr.v", "l1_xbar.v", "l1_bank.v")]
MON = R("rtl", "interfaces", "l1_link_monitor.sv")
FILES = dict(guard=[H("l1_guard_ind.sv"), R("rtl", "l1", "l1_guard.v")], link=[H("link_fv.sv"), R("rtl", "l1", "l1_guard.v"), R("rtl", "dma", "dma_link.v")],
             dmain=[H("l0_dma_in_ind.sv"), R("rtl", "dma", "l0_dma_in.v")], dmae=[H("l0_dma_in_fv.sv"), R("rtl", "dma", "l0_dma_in.v")], dmaog=[H("l0_dma_out_guard_ind.sv"), R("rtl", "dma", "l0_dma_out_guard.v")],
             top2=[H("l1_top_v2_fv.sv")] + L1 + ARB + [MON],
             arb4=[R("rtl", "l1", "l1_arb4.v")],
             rdlb_ind=[R("formal", "pe1_4", "l1_rd_ind.sv"), R("rtl", "l1", "l1_rd_lb.v")], rdlb=[R("formal", "pe1_4", "l1_rd_fv.sv"), R("rtl", "l1", "l1_rd_lb.v")],
             wrll_ind=[R("formal", "pe1_4", "l1_wr_ind.sv"), R("rtl", "l1", "l1_wr_ll.v")], dmao=[H("dmao_release_fv.sv"), R("rtl", "dma", "l0_dma_out.v"), R("rtl", "dma", "l0_ingress_lanes.v")])
C = lambda name, group, top, files, params, depth, k, what, **kw: dict(name=name, group=group, top=top, files=files, defines=kw.pop("defines", ["FORMAL", "FORMAL_L1", "FORMAL_DMAI"]), params=params, depth=depth, k=k, what=what, **kw)
CHECKS = [
    C("guard_invariant", "guard", "l1_guard_ind", "guard", dict(), 12, 1, "INDUCTIVE. Two-byte words, read latency 2, 2 outstanding writes, a capacity of 8 words, every input free: G1 to G5 of rtl/l1/l1_guard.v", cover=30),
    C("guard_invariant_latency_1_wq3", "guard", "l1_guard_ind", "guard", dict(RLAT=1, WQ=3, WB=1, AW=2, CAPW=3), 12, 1, "INDUCTIVE. The same with read latency 1, 3 outstanding writes, one-byte words, a capacity that is not a power of two", cover=24),
    C("guard_invariant_mask_granule", "guard", "l1_guard_ind", "guard", dict(WB=4, MASKG=2, WQ=4, CAPW=6), 12, 1, "INDUCTIVE. The same with four-byte words, a mask granule of two bytes, 4 outstanding writes", cover=30),
    C("link_safety_latency_1", "link", "link_fv", "link", dict(RLAT=1, CHK3=0), 30, 2, "INDUCTIVE (k = 2). The link controller against the port guard, both resets and link errors free: H1 (up only while the port is open), H2 (the port was "
      "closed between any reset or abort and the next time the link is up), H4", defines=["FORMAL"]),
    C("link_safety_latency_2", "link", "link_fv", "link", dict(RLAT=2, CHK3=0), 30, 2, "INDUCTIVE (k = 2). The same with read latency 2 (a flush of two cycles)", defines=["FORMAL"]),
    C("link_progress_latency_1", "link", "link_fv", "link", dict(RLAT=1), 40, 0, "BOUNDED (40 cycles). H3: after RLAT + 5 = 6 cycles without a reset of either side and without a link error the link is up and the port open. "
      "ASSUMED: nothing but that quiet period", cover=24, defines=["FORMAL"]),
    C("link_progress_latency_2", "link", "link_fv", "link", dict(RLAT=2), 40, 0, "BOUNDED (40 cycles). H3 with read latency 2: 7 cycles", cover=24, defines=["FORMAL"]),
    C("dma_in_invariant", "dmain", "l0_dma_in_ind", "dmain", dict(), 10, 1, "INDUCTIVE. A table of 3, 2 issued, 2 lanes, two-byte words, every input free: I1 to I4 of rtl/dma/l0_dma_in.v (table, identifier uniqueness, word conservation)", cover=16),
    C("dma_in_invariant_one_at_a_time", "dmain", "l0_dma_in_ind", "dmain", dict(DQ=4, OQ=1, NWL=1), 10, 1, "INDUCTIVE. A table of 4, one descriptor at a time, one lane", cover=14),
    C("dma_in_invariant_mask_granule", "dmain", "l0_dma_in_ind", "dmain", dict(DQ=2, OQ=2, WB=4, MASKG=2, IDW=1), 10, 1, "INDUCTIVE. Four-byte words with a mask granule of two bytes, one-bit identifiers", cover=14),
    C("dma_in_end_to_end", "dmain", "l0_dma_in_fv", "dmae", dict(), 11, 0, "BOUNDED. The DMA-IN path from descriptor to L0 commit with a symbolic L1 word (plan section 13.4): two lanes, two descriptors issued, two-byte words, lengths up to 7: "
      "E1 to E5 of formal/pe1_4c/l0_dma_in_fv.sv (every write inside the descriptor's region and once, the data of its L1 source under the mask of the valid bytes, completion only after the last grant, "
      "read requests and outcomes in descriptor order). ASSUMED: the stream delivers the words of the issued requests in order and never more than they owe (shown for the L1 read channel: rd_stream)", defines=["FORMAL"], budget=5400, cover=11),
    C("dma_in_end_to_end_one_at_a_time", "dmain", "l0_dma_in_fv", "dmae", dict(OQ=1, NWL=1), 12, 0, "BOUNDED. The same with one lane and one descriptor at a time", defines=["FORMAL"], budget=5400, cover=12),
    C("dma_in_end_to_end_mask_granule", "dmain", "l0_dma_in_fv", "dmae", dict(WB=4, MASKG=2, NWL=1), 11, 0, "BOUNDED. The same with four-byte words and a mask granule of two bytes: partial last words of two bytes", defines=["FORMAL"], budget=5400, cover=11),
    C("dma_out_guard_invariant", "dmaog", "l0_dma_out_guard_ind", "dmaog", dict(), 8, 1, "INDUCTIVE. A table of 3, every input free: O1 to O3 of rtl/dma/l0_dma_out_guard.v. ASSUMED: the engine completes only what it was given (PE-1.3, CP5)", cover=12),
    C("dma_out_guard_invariant_4", "dmaog", "l0_dma_out_guard_ind", "dmaog", dict(NT=4, WB=4, MASKG=2, IDW=2), 8, 1, "INDUCTIVE. A table of 4, four-byte words with a mask granule of two", cover=12),
    C("dma_out_source_release_ordered", "dmao", "dmao_release_fv", "dmao", dict(), 12, 0, "BOUNDED. The read-out engine of PE-1.3 (unchanged), ordered issue: S1, S2 of formal/pe1_4c/dmao_release_fv.sv: the source is released in the cycle of the "
      "descriptor's last read grant, never earlier, once, with its identifier (rule MO6; plan section 3.4)", defines=["FORMAL"], cover=12),
    C("dma_out_source_release_tagged", "dmao", "dmao_release_fv", "dmao", dict(ISS=1), 12, 0, "BOUNDED. The same with tagged issue", defines=["FORMAL"], cover=12),
    C("top2_roundtrip_1r1w", "top2", "l1_top_v2_fv", "top2", dict(), 13, 0, "BOUNDED. l1_top with CV = 2, two 1R1W banks of two one-byte words, one port; requests, flushes, the window free: D1 to D3 of formal/pe1_4c/l1_top_v2_fv.sv "
      "(the link monitor, the round trip of a symbolic word across flushes, refusal exactly of what is illegal)", defines=["FORMAL"], budget=5400, cover=13),
    C("top2_roundtrip_1rw_latency_2", "top2", "l1_top_v2_fv", "top2", dict(TP=0, RLAT=2), 13, 0, "BOUNDED (13 cycles). The same with single-port banks and read latency 2 (a flush of two cycles, responses in flight when it begins). LIMIT: with this latency a checked read delivers its word only from cycle 14 on, "
      "so within 13 cycles the round-trip property D2 is exercised on the flush, refusal and write side only; the next check goes deeper", defines=["FORMAL"], budget=5400),
    C("top2_roundtrip_1rw_latency_2_deep", "top2deep", "l1_top_v2_fv", "top2", dict(TP=0, RLAT=2), 16, 0, "BOUNDED (16 cycles), EXTENDED: the same to the depth at which a checked read delivers its word (the covers must be reached). Hours of solver time; without a result within its budget it is NOT ESTABLISHED",
      defines=["FORMAL"], budget=14400, cover=16),
    C("top2_roundtrip_resets", "top2", "l1_top_v2_fv", "top2", dict(RESETS=1, MAXW=2), 12, 0, "BOUNDED. The same with a reset of the L1 in any cycle", defines=["FORMAL"], budget=5400),
    # ---- expected counterexamples: an assumption of the contract removed (not a seeded bug of the RTL as it is; plan section 13.6)
    C("cex_flush_without_quiescence", "cex", "l1_top_v2_fv", "top2", dict(TP=0, RLAT=2), 16, 0, "COUNTEREXAMPLE (expect FAIL). The quiescence of the flush removed: the port goes from OPEN to CLOSED at once instead of waiting the read latency "
      "(rtl/l1/l1_guard.v changed in a copy). With read latency 2 a response of a read granted before the flush returns after the port has opened again and is delivered as a word of a new request: the round trip D2 fails. "
      "No identifier and no epoch on the read stream could tell that word from a new one: it is the flush, not a width, that makes the reopened port safe", defines=["FORMAL"], budget=7200, expect="FAIL",
      mutate=("l1_guard.v", "      S_OPEN:   if (fl_req) begin st <= S_FLUSH; dr <= RLAT[1:0] - 2'd1; end", "      S_OPEN:   if (fl_req) st <= S_CLOSED;")),
    # ---- package O1 (docs/43): the alternative organisations of the channels' stores. The harnesses are those of the reference, read with the other module in place of it
    C("org_rd_invariant", "org", "l1_rd_ind", "rdlb_ind", dict(), 10, 1, "INDUCTIVE. rtl/l1/l1_rd_lb.v (lane-banked read store), two lanes, store of 4 words, 2 requests, every input free: the invariant stated in the module (per store: taken <= filled <= reserved <= taken + depth; responses in flight = reserved and not filled)", variant=[("l1_rd_ind.sv", "  l1_rd #(", "  l1_rd_lb #(")], budget=1800),
    C("org_rd_invariant_latency_2", "org", "l1_rd_ind", "rdlb_ind", dict(FRLAT=2), 10, 1, "INDUCTIVE. The same with read latency 2", variant=[("l1_rd_ind.sv", "  l1_rd #(", "  l1_rd_lb #(")], budget=1800),
    C("org_rd_stream", "org", "l1_rd_fv", "rdlb", dict(AW=2, MAXW=4), 10, 0, "BOUNDED. The reference model of the read stream (formal/pe1_4/l1_rd_fv.sv, unchanged) on rtl/l1/l1_rd_lb.v: every offered word is the next owed word of the oldest request", variant=[("l1_rd_fv.sv", "  l1_rd #(", "  l1_rd_lb #(")], defines=["FORMAL"], budget=2400),
    C("org_rd_stream_latency_2_resets", "org", "l1_rd_fv", "rdlb", dict(AW=2, MAXW=3, RLAT=2, RESETS=1), 9, 0, "BOUNDED. The same with read latency 2 and a reset in any cycle", variant=[("l1_rd_fv.sv", "  l1_rd #(", "  l1_rd_lb #(")], defines=["FORMAL"], budget=2400),
    C("org_rd_stream_two_byte_words", "org", "l1_rd_fv", "rdlb", dict(AW=2, MAXW=3, WB=2), 9, 0, "BOUNDED. Two-byte words and any count of valid last bytes", variant=[("l1_rd_fv.sv", "  l1_rd #(", "  l1_rd_lb #(")], defines=["FORMAL"], budget=2400),
    C("org_wr_no_overflow", "org", "l1_wr_ind", "wrll_ind", dict(), 8, 1, "INDUCTIVE. rtl/l1/l1_wr_ll.v (lane-local write stores), two lanes, stores of 2 words, 2 requests, every input free: no lane store overflows, no more taken than offered and allowed. (The counting invariant of the reference is NOT shown for this organisation.)", variant=[("l1_wr_ind.sv", "  l1_wr #(", "  l1_wr_ll #(")], defines=["FORMAL_L1"], budget=1800),
    C("org_top2_roundtrip_1r1w", "org", "l1_top_v2_fv", "top2", dict(), 13, 0, "BOUNDED. The round trip of top2_roundtrip_1r1w (D1 to D6, the same harness) on l1_top with ORG = 3: both alternative organisations", variant=[("l1_top_v2_fv.sv", ".BND(4), .CV(2)) dut", ".BND(4), .CV(2), .ORG(3)) dut")], defines=["FORMAL"], budget=5400, cover=13),
    C("org_top2_roundtrip_1rw_latency_2", "org", "l1_top_v2_fv", "top2", dict(TP=0, RLAT=2), 13, 0, "BOUNDED. The same with single-port banks and read latency 2", variant=[("l1_top_v2_fv.sv", ".BND(4), .CV(2)) dut", ".BND(4), .CV(2), .ORG(3)) dut")], defines=["FORMAL"], budget=7200),
    C("org_top2_roundtrip_resets", "org", "l1_top_v2_fv", "top2", dict(RESETS=1, MAXW=2), 12, 0, "BOUNDED. The same with a reset of the L1 in any cycle", variant=[("l1_top_v2_fv.sv", ".BND(4), .CV(2)) dut", ".BND(4), .CV(2), .ORG(3)) dut")], defines=["FORMAL"], budget=5400),
    # ---- package E4: the fourth arbitration policy, R4 = urgent bit and round robin (rtl/l1/l1_arb4.v)
    C("arb4_safety_4", "arb4", "l1_arb4", "arb4", dict(NC=4, FFREE=1), 16, 1, "INDUCTIVE. R4, four channels, levels free in every cycle, a bank free to refuse: one channel selected at most, only one that asks, somebody whenever anybody asks, and an urgent channel that asks is never passed by one that is not", defines=["FORMAL_RARB"]),
    C("arb4_urgent_wait_2", "arb4", "l1_arb4", "arb4", dict(NC=2, FBND=1, FMASK=3), 20, 1, "INDUCTIVE. R4, two channels: a channel that asks and is urgent waits at most 1 cycle from becoming urgent. ASSUMED: the bank is used in every cycle in which somebody asks; a request persists until granted", defines=["FORMAL_RARB"]),
    C("arb4_urgent_wait_4", "arb4", "l1_arb4", "arb4", dict(NC=4, FBND=3, FMASK=15), 24, 1, "INDUCTIVE. R4, four channels (two ports on single-port banks): at most 3 cycles", defines=["FORMAL_RARB"]),
    C("arb4_urgent_wait_6", "arb4", "l1_arb4", "arb4", dict(NC=6, FBND=5, FMASK=63), 24, 1, "INDUCTIVE. R4, six channels: at most 5 cycles", defines=["FORMAL_RARB"]),
    C("arb4_no_bound_for_a_channel_that_is_not_urgent", "arb4", "l1_arb4", "arb4", dict(NC=4, FBND=40, FMASK=15, FNU=1), 46, 0, "COUNTEREXAMPLE (expect FAIL). R4, four channels: a channel that is not urgent waits more than 40 cycles while urgent channels keep asking. R3 bounds that wait (BND + NC - 1); R4 does not", defines=["FORMAL_RARB"], expect="FAIL"),
]
QUICK = ["guard_invariant", "link_safety_latency_2", "link_progress_latency_1", "dma_in_invariant", "dma_out_guard_invariant"]


def covers(smt, depth, budget=900):
    """-> (reached, total, unreached lines) of the cover statements within the depth; None on a timeout"""
    try:
        r = F3.SOLVER.run(["yosys-smtbmc", "-s", "z3", "-c", "-t", str(depth), smt], budget)
    except subprocess.TimeoutExpired:
        return None
    key = lambda l: re.sub(r"^.*/", "", l.split(" (")[0].split(": ")[-1])      # file:line.column of the statement
    hit = {key(l) for l in r.stdout.splitlines() if "Reached cover statement" in l and "Unreached" not in l}
    miss = {key(l) for l in r.stdout.splitlines() if "Unreached cover statement" in l}
    return len(hit), len(hit) + len(miss), sorted(miss)


def run_check(c, tmp, files=None, only_bmc=False):
    files = files or FILES[c["files"]]
    if c.get("mutate"):      # an expected counterexample: one file is replaced by a changed copy
        fn, old, new = c["mutate"]
        src = next(f for f in files if os.path.basename(f) == fn); txt = open(src).read()
        assert txt.count(old) == 1, f"{c['name']}: the changed text occurs {txt.count(old)} times in {fn}"
        d = os.path.join(tmp, "cex_" + c["name"]); os.makedirs(d, exist_ok=True)
        open(os.path.join(d, fn), "w").write(txt.replace(old, new))
        files = [os.path.join(d, fn) if os.path.basename(f) == fn else f for f in files]
    for fn, old, new in c.get("variant", []):      # an alternative organisation: the harness of the reference, read with the other module in place of it
        src = next(f for f in files if os.path.basename(f) == fn); txt = open(src).read()
        assert txt.count(old) == 1, f"{c['name']}: the replaced text occurs {txt.count(old)} times in {fn}"
        d = os.path.join(tmp, "var_" + c["name"]); os.makedirs(d, exist_ok=True)
        open(os.path.join(d, fn), "w").write(txt.replace(old, new))
        files = [os.path.join(d, fn) if os.path.basename(f) == fn else f for f in files]
    s, err = F3.smt(c["top"], files, c["defines"], c["params"], tmp, c["name"])
    if not s:
        return dict(bmc="ERROR", detail=err)
    r = F3.solve(s, c["depth"], 0 if only_bmc else c["k"], budget=c.get("budget", 900))
    if c.get("cover") and not only_bmc and r.get("bmc") == "PASS":
        cv = covers(s, c["cover"], budget=c.get("budget", 900))
        r.update(cover_depth=c["cover"], covers_reached=cv[0] if cv else None, covers_total=cv[1] if cv else None, covers_unreached=cv[2] if cv else ["TIMEOUT"])
    return r


def main():
    a = sys.argv[1:]
    quick, only = "--quick" in a, (a[a.index("--only") + 1] if "--only" in a else None)
    out = a[a.index("--out") + 1] if "--out" in a else R("results", "pe1_4_closure", "formal")
    os.makedirs(out, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="pe1_4c_formal_")
    rows, ok = [], True
    for c in CHECKS:
        if (quick and c["name"] not in QUICK) or (only and not c["name"].startswith(only) and c["group"] != only):
            continue
        t0 = time.time()
        r = run_check(c, tmp)
        exp = c.get("expect", "PASS")
        good = (r.get("bmc") == "FAIL") if exp == "FAIL" else (r.get("bmc") == "PASS" and (not c["k"] or r.get("induction") == "PASS") and (not c.get("cover") or (r.get("covers_total") and r.get("covers_reached") == r.get("covers_total"))))
        kind = "counterexample" if exp == "FAIL" and r.get("bmc") == "FAIL" else "inductive" if c["k"] and r.get("induction") == "PASS" else "bounded" if r.get("bmc") == "PASS" and exp == "PASS" else "none"
        rows.append(dict(name=c["name"], group=c["group"], top=c["top"], parameters=c["params"], defines=c["defines"], what=c["what"], expect=exp, established=kind, as_planned=bool(good), seconds=round(time.time() - t0, 1), **r))
        ok &= bool(good)
        print(f"{'ok  ' if good else 'DIFF'} {c['name']:34s} bmc {r.get('bmc')} to {r.get('bmc_depth')}" + (f", induction (k = {r.get('induction_k')}) {r.get('induction')}" if c["k"] and "induction" in r else "") +
              (f", covers {r.get('covers_reached')} of {r.get('covers_total')} within {c['cover']}" + (f" UNREACHED {r.get('covers_unreached')[:3]}" if r.get("covers_unreached") else "") if c.get("cover") and "covers_total" in r else "") + f"  [{rows[-1]['seconds']} s]", flush=True)
    doc = dict(tools="yosys + yosys-smtbmc + z3", quick=quick, checks=len(rows), as_planned=sum(r["as_planned"] for r in rows), inductive=sum(r["established"] == "inductive" for r in rows), bounded=sum(r["established"] == "bounded" for r in rows),
               counterexamples=sum(r["established"] == "counterexample" for r in rows),
               covers_reached=sum(r.get("covers_reached") or 0 for r in rows), covers_total=sum(r.get("covers_total") or 0 for r in rows), rows=rows)
    json.dump(doc, open(os.path.join(out, "pe1_4c.json" if not only else f"pe1_4c_{only}.json"), "w"), indent=1)
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"formal (closure): {doc['as_planned']} of {len(rows)} checks as planned ({doc['inductive']} inductive, {doc['bounded']} bounded, {doc['counterexamples']} expected counterexamples); covers reached {doc['covers_reached']} of {doc['covers_total']}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
