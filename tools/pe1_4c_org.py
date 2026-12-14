#!/usr/bin/env python3
"""PE-1.4 closure, package O1 (docs/43): the alternative organisations of the L1 channels' stores against the reference, in the unit bench.

    python3 tools/pe1_4c_org.py [--quick] [--jobs N]      -> results/pe1_4_closure/org.json

  unit_v1     the unit bench of port contract version 1 (tools/l1_unit.py: scoreboard, final image, monitors) on the lane-banked read store (ORG = 1)
              beside the reference, every point of its grid the organisation exists for
  unit_v2     the unit bench of version 2 (tools/l1_unit_v2.py: legal, illegal, flush and reset runs) on both alternatives (ORG = 3), every point
              the organisations exist for, and its directed tests
  mutations   seeded bugs in the two alternative files: each must make the unit bench fail (the bench is clean without it)
  s1          (--s1) the screening experiments of PE-1.4 (tools/pe1_4_dse.py stage S1: every point of the L1 design space the organisations exist for,
              fourteen traffic families) under port contract version 2 with the reference channels and with ORG = 3: the sustained words per cycle
              of the two, side by side -> results/pe1_4_closure/org_s1.csv; with --org 1 or --org 2 one alternative alone -> org_s1_org<N>.csv
An alternative keeps the contract, not the cycle: cycle counts are reported beside the reference's. Evidence: SIMULATED.
"""
import csv, json, math, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
import l1_unit as U, l1_unit_v2 as U2, pe1_4_dse as S  # noqa: E402

WORK = os.path.join(U.BUILD, "pe1_4c_org")
RD, WR = "rtl/l1/l1_rd_lb.v", "rtl/l1/l1_wr_ll.v"
M = lambda name, file, old, new, what: dict(name=name, file=file, pairs=[(old, new)], what=what)
MUTATIONS = [
    M("lb_reservation_ignored", RD, "      l_room[j] = (l_cg < DP);", "      l_room[j] = 1'b1;", "a lane reads although its store has no place to reserve"),
    M("lb_residue_not_advanced", RD, "c_last <= ql[qh]; c_r <= c_valid ? c_r + c_words[LNW-1:0] : c_r;", "c_last <= ql[qh]; c_r <= c_r;", "the next request starts at the residue of the one before it"),
    M("lb_head_not_advanced", RD, "    hr <= (NLR == 1) ? {LNW{1'b0}} : hr + tk[LNW-1:0];", "    hr <= hr;", "the stream's head residue stays after words were taken"),
    M("lb_last_word_bytes", RD, "ix_ >= sb[ip]) im[ix_*8 +: 8] = 8'h00;", "ix_ >= sb[ip]) im[ix_*8 +: 8] = im[ix_*8 +: 8];", "the bytes behind the valid ones of a last word are not zero"),
    M("lb_last_flag_one_early", RD, "      sl[pl] <= (l_w[k] == {1'b0, c_words} - 17'd1); sb[pl] <= c_last;", "      sl[pl] <= (l_w[k] + 17'd1 >= {1'b0, c_words} - 17'd1); sb[pl] <= c_last;", "the word before the last is marked last too (the outstanding count drops early)"),
    M("ll_request_barrier_removed", WR, "(hc != 0) && (fe[hp] == wr_e) && (wn != 0)", "(hc != 0) && (wn != 0)", "lanes write words of a later request while an earlier one has unwritten words (order across requests)"),
    M("ll_partial_word_mask", WR, "|| (xm * MASKG < xlb);", "|| 1'b1;", "a partial last word is written with a full mask"),
    M("ll_address_of_next_request", WR, "in_a[xlane] = xcur ? ac_p[xi] : na_p[xn[OW-1:0]];", "in_a[xlane] = xcur ? ac_p[xi] : na_p[xi];", "a word of the next request taken in the same cycle gets the wrong address"),
    M("ll_ack_one_word_early", WR, "(wc != 8'd0) && (q_rem[qh] == 17'd0);", "(wc != 8'd0) && (q_rem[qh] <= 17'd1);", "the acknowledgment one word before the last commit"),
    M("ll_store_overflow", WR, "if (trun && (ti < tlim) && (tc < DL)) et = et + 1'b1;", "if (trun && (ti < tlim)) et = et + 1'b1;", "a word is taken into a full lane store"),
    M("ll_span_two_requests_ignored", WR, "    if (tlim > tspan) tlim = tspan;\n", "", "a cycle takes words beyond the request after the current one"),
]


def exists(hw, org):
    h = dict(U.HW, **hw)
    ok = True
    if org & 1:
        ok &= h["NI"] <= h["NLR"] and h["RB"] % h["NLR"] == 0 and (h["NLR"] & (h["NLR"] - 1)) == 0
    if org & 2:
        ok &= h["NO"] <= h["NLW"] and h["WF"] % h["NLW"] == 0
    return ok


def mutate(m):
    d = os.path.join(WORK, "mut", m["name"]); os.makedirs(d, exist_ok=True)
    s = open(os.path.join(ROOT, m["file"])).read()
    for old, new in m["pairs"]:
        assert s.count(old) == 1, f"{m['name']}: the mutated text occurs {s.count(old)} times in {m['file']}"
        s = s.replace(old, new)
    open(os.path.join(d, os.path.basename(m["file"])), "w").write(s)
    return d


def v2(point, hw, seed):
    r = U2.one((point + "_org3", dict(hw, ORG=3), seed))
    if "error" in r:
        return dict(point=point, seed=seed, passed=False, error=r["error"][-300:])
    bad = [k for k in ("legal", "illegal", "flush", "reset") if not r[k]["passed"]]
    return dict(point=point, seed=seed, passed=bool(r["passed"]), reference_cycles=r["legal"]["cycles_v1"], alternative_cycles=r["legal"]["cycles_v2"], failed_runs=bad, message=(r[bad[0]]["messages"] or ["failed"])[0] if bad else None)


def screen(jobs, org=3):
    from concurrent.futures import ThreadPoolExecutor
    L = [x for x in S.screen_list() if exists(dict(S.S1_HW, **x[2]), org)]
    skipped = sorted({x[1] for x in S.screen_list() if not exists(dict(S.S1_HW, **x[2]), org)})
    uniq = {json.dumps(dict(S.S1_HW, **x[2]), sort_keys=True): dict(S.S1_HW, **x[2]) for x in L}
    with ThreadPoolExecutor(max(1, jobs)) as ex:      # every executable once, before the runs
        errs = [e for e in ex.map(U._try_build, [dict(h, CV=2, ORG=o) for h in uniq.values() for o in (0, org)]) if e]
    run = lambda o: (lambda x: S.screen_one((x[0], x[1], dict(x[2], CV=2, ORG=o)) + tuple(x[3:])))
    with ThreadPoolExecutor(jobs) as ex:
        ra, rb = list(ex.map(run(0), L)), list(ex.map(run(org), L))
    rows = []
    for x, a_, b_ in zip(L, ra, rb):
        q = round(b_["words_per_cycle"] / a_["words_per_cycle"], 4) if a_.get("words_per_cycle") and b_.get("words_per_cycle") else None
        rows.append(dict(factor=x[0], point=x[1], traffic=x[6], link_behaviour=x[4], system_traffic=x[5] or "none", reference_passed=bool(a_.get("passed")), alternative_passed=bool(b_.get("passed")), reference_cycles=a_.get("cycles"),
                         alternative_cycles=b_.get("cycles"), reference_words_per_cycle=a_.get("words_per_cycle"), alternative_words_per_cycle=b_.get("words_per_cycle"), alternative_over_reference=q, messages=b_.get("messages") or b_.get("errors") or ""))
    with open(os.path.join(ROOT, "results", "pe1_4_closure", "org_s1.csv" if org == 3 else f"org_s1_org{org}.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n"); w.writeheader(); w.writerows(rows)
    q = sorted(r["alternative_over_reference"] for r in rows if r["alternative_over_reference"])
    worst = sorted((r for r in rows if r["alternative_over_reference"]), key=lambda r: r["alternative_over_reference"])[:8]
    doc = dict(evidence="SIMULATED (unit bench, stage S1 of tools/pe1_4_dse.py under port contract version 2)", organisation=org, runs=len(rows), runs_with_identical_cycles=sum(1 for r in rows if r["reference_cycles"] == r["alternative_cycles"]), reference_passed=sum(r["reference_passed"] for r in rows), alternative_passed=sum(r["alternative_passed"] for r in rows),
               build_errors=errs[:3], points_without_the_organisation=skipped, words_per_cycle_alternative_over_reference=dict(minimum=q[0], maximum=q[-1], geometric_mean=round(math.exp(sum(map(math.log, q)) / len(q)), 4),
               runs_more_than_2_percent_slower=sum(1 for v in q if v < 0.98), runs_more_than_2_percent_faster=sum(1 for v in q if v > 1.02)),
               slowest=[{k: r[k] for k in ("factor", "point", "traffic", "link_behaviour", "system_traffic", "reference_words_per_cycle", "alternative_words_per_cycle", "alternative_over_reference")} for r in worst])
    p = os.path.join(ROOT, "results", "pe1_4_closure", "org.json")
    d = json.load(open(p)) if os.path.exists(p) else {}
    d["s1" if org == 3 else f"s1_org{org}"] = doc; json.dump(d, open(p, "w"), indent=1)
    print(f"S1 with ORG = {org} against the reference: {len(rows)} runs, passed {doc['alternative_passed']} (reference {doc['reference_passed']}); words per cycle {q[0]} to {q[-1]}, geometric mean {doc['words_per_cycle_alternative_over_reference']['geometric_mean']}; "
          f"more than 2 % slower: {doc['words_per_cycle_alternative_over_reference']['runs_more_than_2_percent_slower']}")
    return 0 if doc["alternative_passed"] == len(rows) and not errs else 1


def main():
    a = sys.argv[1:]
    if "--s1" in a:
        return screen(int(a[a.index("--jobs") + 1]) if "--jobs" in a else 4, int(a[a.index("--org") + 1]) if "--org" in a else 3)
    quick = "--quick" in a
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 4
    from concurrent.futures import ThreadPoolExecutor
    g1 = [(n, h) for n, h in U.GRID if not quick or n in U.QUICK]
    g2 = [(n, h) for n, h in U2.POINTS if not quick or n in U2.QUICK]
    s1, s2 = (U.SEEDS[:2] if quick else U.SEEDS[:4]), (U2.SEEDS[:2] if quick else U2.SEEDS)
    na1, na2 = [n for n, h in g1 if not exists(h, 1)], [n for n, h in g2 if not exists(h, 3)]

    def u1(x):
        n, h, s = x
        ra, rb = U.one((n, h, s)), U.one((n + "_lb", dict(h, ORG=1), s))
        return dict(point=n, seed=s, passed=bool(rb.get("passed")), reference_passed=bool(ra.get("passed")), reference_cycles=ra.get("cycles"), alternative_cycles=rb.get("cycles"), message=(rb.get("messages") or [rb.get("error")])[0])
    builds = [dict(h, **o) for n, h in g1 if exists(h, 1) for o in (dict(), dict(ORG=1))] + [dict(h, **o) for n, h in g2 if exists(h, 3) for o in (dict(CV=1, ORG=0), dict(CV=2, ORG=3))]
    for hw in builds:      # one after the other: two runs of one point must not build its executable at the same time
        U._try_build(hw)
    with ThreadPoolExecutor(jobs) as ex:
        r1 = list(ex.map(u1, [(n, h, s) for n, h in g1 if exists(h, 1) for s in s1]))
        r2 = list(ex.map(lambda x: v2(*x), [(n, h, s) for n, h in g2 if exists(h, 3) for s in s2]))
    D = U2.directed(); rd = []
    for t, sp in D.items():
        if exists(sp[0], 3):
            r = U2.run_directed(t, (dict(sp[0], ORG=3),) + tuple(sp[1:]))
            rd.append(dict(test=t, passed=bool(r["passed"]), cycles=r["cycles"], refused=r["refused"]))
        else:
            rd.append(dict(test=t, passed=None, note="the organisation does not exist for this hardware point"))
    # ---- seeded bugs in the alternatives
    pts = ["centre", "min", "WB64_MASKG64", "RQ1_WQ1", "TP0_RLAT2", "NB1", "WB1"]
    G = dict(U2.POINTS); mrows = []
    dtests = ["partial_last_word_not_a_multiple_of_the_mask_granule", "sixteen_requests_outstanding_in_both_directions", "same_identifier_after_the_acknowledgment"]
    for m in MUTATIONS:
        ov = mutate(m); found = None
        for p in pts:
            for s in (21, 22):
                U2.OV[:] = [ov, "_" + m["name"]]
                try:
                    r = v2(p, G[p], s)
                finally:
                    U2.OV[:] = [None, ""]
                if not r["passed"]:
                    found = dict(test=f"unit bench under port contract version 2, ORG = 3, point {p}, seed {s}" + (f", {r['failed_runs'][0]} run" if r.get("failed_runs") else ""), message=r.get("message") or r.get("error")); break
            if found:
                break
        if not found:
            for t in dtests:
                U2.OV[:] = [ov, "_" + m["name"]]
                try:
                    r = U2.run_directed(t, (dict(D[t][0], ORG=3),) + tuple(D[t][1:]))
                finally:
                    U2.OV[:] = [None, ""]
                if not r["passed"]:
                    found = dict(test=f"directed test {t}, ORG = 3", message=(r["messages"] or ["failed"])[0]); break
        mrows.append(dict(name=m["name"], file=m["file"], what=m["what"], detected=bool(found), **(found or {})))
        print(("found " if found else "MISSED") + " " + m["name"], (found or {}).get("test", ""), flush=True)
    rat = lambda rows: sorted(r["alternative_cycles"] / r["reference_cycles"] for r in rows if r.get("passed") and r.get("reference_cycles"))
    q1, q2 = rat(r1), rat(r2)
    doc = dict(evidence="SIMULATED (unit bench of the L1; C++ harness)", quick=quick,
               unit_v1=dict(organisation=1, runs=len(r1), passed=sum(r["passed"] for r in r1), points_without_the_organisation=na1, cycles_alternative_over_reference=[q1[0], q1[-1]] if q1 else None, rows=r1),
               unit_v2=dict(organisation=3, runs=len(r2), passed=sum(r["passed"] for r in r2), points_without_the_organisation=na2, cycles_alternative_over_reference=[round(q2[0], 4), round(q2[-1], 4)] if q2 else None, rows=r2),
               directed_v2=dict(organisation=3, tests=len([r for r in rd if r["passed"] is not None]), passed=sum(1 for r in rd if r["passed"]), rows=rd),
               mutations=dict(total=len(mrows), detected=sum(r["detected"] for r in mrows), rows=mrows))
    os.makedirs(os.path.join(ROOT, "results", "pe1_4_closure"), exist_ok=True)
    if not quick:
        p = os.path.join(ROOT, "results", "pe1_4_closure", "org.json")
        old = json.load(open(p)) if os.path.exists(p) else {}
        json.dump(dict(doc, **{k: v for k, v in old.items() if k.startswith("s1")}), open(p, "w"), indent=1)
    print(f"alternative organisations: version 1 bench (ORG = 1) {doc['unit_v1']['passed']} of {len(r1)}; version 2 bench (ORG = 3) {doc['unit_v2']['passed']} of {len(r2)}, cycles {doc['unit_v2']['cycles_alternative_over_reference']}; "
          f"directed {doc['directed_v2']['passed']} of {doc['directed_v2']['tests']}; seeded bugs detected {doc['mutations']['detected']} of {len(mrows)}")
    good = doc["unit_v1"]["passed"] == len(r1) and doc["unit_v2"]["passed"] == len(r2) and doc["directed_v2"]["passed"] == doc["directed_v2"]["tests"] and doc["mutations"]["detected"] == len(mrows)
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
