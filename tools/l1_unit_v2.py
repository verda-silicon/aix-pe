#!/usr/bin/env python3
"""Unit bench of the L1 memory subsystem under port contract version 2 (PE-1.4 closure, docs/39): refusal, windows, flush, epoch.

    python3 tools/l1_unit_v2.py [--out results/pe1_4_closure/l1_unit_v2.json] [--quick] [--jobs N]

The bench (sim/cpp/l1_sim.cpp, built with CV=2) and the stimulus format are those of tools/l1_unit.py. Per hardware point and seed, four runs:
  legal     a legal program. Run twice, on the version 1 and on the version 2 build: the event logs (acceptance, last word, acknowledgment, each with
            its cycle) must be identical: the guard changes no timing of legal traffic.
  illegal   the same kind of program inside a window, with illegal requests of every kind mixed in. Every one must be refused with the code the
            bench's own model computes, a legal one never; the final image must be the image of the program without the refused requests.
  flush     a legal program with flushes of single ports at seeded cycles (some with a new window), the other ports running.
  reset     a legal program with resets of the L1; every port is opened again by the handshake.
and directed tests. Nothing in results/pe1_4/ is written.
"""
import json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
import l1_unit as U  # noqa: E402
from fwd_stimulus import SplitMix64  # noqa: E402

POINTS = [("centre", {}), ("NB1", dict(NB=1, DEPTH=256)), ("NB16", dict(NB=16, DEPTH=16)), ("WB64_MASKG64", dict(WB=64, MASKG=64)), ("WB8_MASKG8", dict(MASKG=8)), ("WB1", dict(WB=1)), ("TP0", dict(TP=0)),
          ("TP0_RLAT2", dict(TP=0, RLAT=2)), ("RLAT2", dict(RLAT=2)), ("NI1_NO1", dict(NI=1, NO=1)), ("NI8_NO8", dict(NI=8, NO=8, NLR=8, NLW=8)), ("RQ1_WQ1", dict(RQ=1, WQ=1)), ("RQ16_WQ16", dict(RQ=16, WQ=16)),
          ("RB4", dict(RB=4)), ("WF4", dict(WF=4)), ("NP2_POL1", dict(NP=2)), ("NP2_TP0_POL3_BND4", dict(NP=2, TP=0, POL=3, BND=4)), ("NP3_TP0_POL1", dict(NP=3, TP=0)), ("NP2_TP0_RLAT2_NB2", dict(NP=2, TP=0, RLAT=2, NB=2, DEPTH=128)),
          ("min", dict(NB=1, DEPTH=64, NI=1, NO=1, NLR=1, NLW=1, RQ=1, WQ=1, RB=2, WF=2)), ("target_like", dict(NB=8, DEPTH=512, WB=64))]
QUICK = ["centre", "TP0_RLAT2", "NP2_TP0_POL3_BND4", "min", "WB64_MASKG64"]
SEEDS = [21, 22, 23, 24]
CODES = {1: "ZERO", 2: "ALIGN", 3: "LAST", 4: "RANGE", 5: "DUPID", 6: "EPOCH"}
OV = [None, ""]      # (overlay directory, build tag): a seeded bug replaces RTL files of the version 2 build (tools/pe1_4c_bugs.py); the version 1 build is never mutated


def legal(seed, hw, n):
    ops = U.program(seed, hw, n=n)
    for o in ops:
        o["id"], o["epoch"] = o["idx"] & 255, 0
    return ops


def static_code(o, h, win):
    """the refusal code of a request from the request alone (everything but DUPID, which depends on what is outstanding)"""
    WB, k = h["WB"], o["kind"] == "W"
    byte = o["addr"] * WB + o.get("byte_offset", 0)
    wa, lo, hi = byte // WB, win[o["port"]][0], min(win[o["port"]][1], h["NB"] * h["DEPTH"])
    if o["words"] == 0: return 1
    if byte % WB: return 2
    if o.get("last", 0) > WB or (k and h["MASKG"] > 1 and o.get("last", 0) % h["MASKG"]): return 3
    if wa < lo or wa + o["words"] > hi: return 4
    if k and (o.get("epoch", 0) & 3): return 6
    return 0


def with_illegal(seed, hw, n):
    """a program inside per-port windows with illegal requests mixed in. -> (ops, windows)"""
    h = dict(U.HW, **hw); g = SplitMix64(seed ^ 0xA5A5); u = lambda m: g.u32() % m
    cap, WB = h["NB"] * h["DEPTH"], h["WB"]
    win = {}
    for p in range(h["NP"]):
        lo = u(cap // 4); hi = cap - u(cap // 4)
        win[p] = (lo, hi) if u(4) else (0, cap + u(3))            # sometimes the whole capacity, with a limit beyond it (latched as the capacity)
    ops = []
    for i in range(n):
        p = u(h["NP"]); lo, hi = win[p][0], min(win[p][1], cap); kind = "RW"[u(2)]
        words = min(1 + u(12) if u(4) else 20 + u(60), hi - lo)
        o = dict(idx=i, port=p, kind=kind, addr=lo + u(hi - lo - words + 1), words=words, last=0, id=i & 255, epoch=0, gap=u(4) if u(3) == 0 else 0)
        r = u(100)
        if r < 6: o["words"] = 0
        elif r < 11 and WB > 1: o["byte_offset"] = 1 + u(WB - 1)
        elif r < 15:            # too many bytes (if the field can hold such a value: it has clog2(WB + 1) bits); or (write) not a multiple of the mask granule
            top = (1 << (WB).bit_length()) - 1
            if kind == "W" and h["MASKG"] > 1 and u(2): o["last"] = h["MASKG"] // 2
            elif top > WB: o["last"] = WB + 1 + u(top - WB)
        elif r < 19: o["addr"] = max(0, lo - 1 - u(4)) if lo > 0 and u(2) else hi - u(min(words, 3)) if words > 1 else hi            # one end of the run outside the window
        elif r < 22: o["addr"], o["words"] = (1 << 32) // WB - 1 - u(3), 65535 - u(4)            # the end of the run does not fit in 32 bits: no wrap
        elif r < 24: o["addr"] = cap + u(1 << 20)            # far beyond the capacity
        elif r < 28 and kind == "W": o["epoch"] = 1 + u(3)
        elif r < 33 and kind == "W" and i: o["id"] = (i - 1) & 255            # the identifier of the request before: refused if that one is a write of this port and still outstanding
        if o["kind"] == "W" and o["words"] and h["WB"] > 1 and u(5) == 0 and "byte_offset" not in o and o["last"] == 0:
            o["last"] = h["MASKG"] * (1 + u(max(1, WB // h["MASKG"] - 1))) % WB
        ops.append(o)
    # the dependencies are computed on the requests that are legal by themselves; the others touch nothing
    lg = [o for o in ops if not static_code(o, h, win)]
    U.order(lg)
    for o in ops:
        o.setdefault("deps", []); o.setdefault("chk", 0)
        if o["kind"] == "W":
            o["chk"] = 0            # a write whose identifier may be refused cannot be checked at its acknowledgment by the generator's rule; the final image is
    return ops, win


def events(r):
    return [e for e in (r["events"] or []) if e[0] in ("a", "d", "k")]


def one(a):
    name, hw, seed = a
    h = dict(U.HW, **hw); n = 60 if h["NB"] * h["DEPTH"] >= 256 else 36
    res = dict(point=name, seed=seed, **{k: h[k] for k in U.HW if k != "CV"})
    try:
        e1, e2 = U.build(dict(hw, CV=1, ORG=0)), U.build(dict(hw, CV=2), OV[0], OV[1])            # the version 1 build is always the reference organisation
    except Exception as e:
        return dict(res, passed=False, error="build: " + str(e)[-400:])
    d = os.path.join(U.BUILD, "l1_unit", "stim_v2"); os.makedirs(d, exist_ok=True)
    g = SplitMix64(seed * 104729 + 11); u = lambda m: g.u32() % m
    links = U.link_of(seed, hw)
    ports = {p: dict(pr=(seed + p) % 4, pw=(seed + 3 * p + 1) % 4, rmax=(1 + (seed + p) % h["RQ"]) if seed % 2 else 255, wmax=(1 + (seed + 2 * p) % h["WQ"]) if seed % 3 == 0 else 255) for p in range(h["NP"])}
    # ---- legal: version 1 and version 2 give the same events in the same cycles
    ops = legal(seed * 7919 + 5, hw, n)
    sp = os.path.join(d, f"{name}_{seed}_legal.txt"); sha = U.write_stimulus(sp, hw, ops, ports, links)
    r1, r2 = U.run(e1, dict(hw, CV=1, ORG=0), sp, log=True), U.run(e2, dict(hw, CV=2), sp, log=True)
    ref = U.final_image(ops, hw)
    exact = not h.get("ORG")            # an alternative organisation of the stores (package O1) keeps the contract, not the cycle: its cycle count is reported beside the reference's
    ok_legal = all(r["rc"] == 0 and r["finished"] and r["errors"] == 0 and r["image"] == ref for r in (r1, r2)) and (not exact or (events(r1) == events(r2) and r1["cycles"] == r2["cycles"])) and not any(e[0] == "r" for e in r2["events"])
    res.update(legal=dict(passed=ok_legal, stimulus_sha256=sha, cycles_v1=r1["cycles"], cycles_v2=r2["cycles"], events=len(events(r2)), same_events=events(r1) == events(r2), messages=(r1["messages"] + r2["messages"])[:4]))
    # ---- illegal requests and windows
    ops, win = with_illegal(seed * 31 + 7, hw, n + 30)
    sp = os.path.join(d, f"{name}_{seed}_illegal.txt"); sha = U.write_stimulus(sp, hw, ops, ports, links, windows=win)
    r = U.run(e2, dict(hw, CV=2), sp, log=True)
    refused = {int(e[3]): int(e[4]) for e in r["events"] if e[0] == "r"}
    stat = {o["idx"]: static_code(o, h, win) for o in ops}
    ref = U.final_image([o for o in ops if o["idx"] not in refused], hw)
    wrong = [i for i, c in stat.items() if c and refused.get(i) != c] + [i for i, c in refused.items() if not stat[i] and c != 5]
    bycode = {CODES[k]: sum(1 for c in refused.values() if c == k) for k in CODES}
    ok_ill = r["rc"] == 0 and r["finished"] and r["errors"] == 0 and r["image"] == ref and not wrong
    res.update(illegal=dict(passed=ok_ill, stimulus_sha256=sha, requests=len(ops), refused=len(refused), refused_by_code=bycode, not_as_the_request_alone_says=wrong[:6], image_is_reference=r["image"] == ref, cycles=r["cycles"], messages=r["messages"][:4],
                            sticky_flags=[r["stats"].get(f"p{p}_illegal") for p in range(h["NP"])]))
    # ---- flushes of single ports
    ops = legal(seed * 7919 + 6, hw, n + 20)
    span = max(60, r2["cycles"])
    fl = sorted((u(h["NP"]), 5 + u(span), u(6)) + ((u(8), h["NB"] * h["DEPTH"] - u(8)) if u(3) == 0 else ()) for _ in range(3 + u(4)))
    cfg = [(u(h["NP"]), 3 + u(span), u(40), 40 + u(40))] if u(2) else []            # the window inputs change while the port is open: no effect
    L = [("F",) + f for f in fl]
    sp = os.path.join(d, f"{name}_{seed}_flush.txt"); sha = U.write_stimulus(sp, hw, ops, ports, links, flushes=())
    open(sp, "a").write("".join("F " + " ".join(map(str, f)) + "\n" for f in fl) + "".join("G " + " ".join(map(str, c)) + "\n" for c in cfg))
    r = U.run(e2, dict(hw, CV=2), sp)
    st = r["stats"]
    ok_fl = r["rc"] == 0 and r["finished"] and r["errors"] == 0
    res.update(flush=dict(passed=ok_fl, stimulus_sha256=sha, flushes=sum(st.get(f"p{p}_flushes", 0) for p in range(h["NP"])), cancelled_reads=sum(st.get(f"p{p}_cancelled_reads", 0) for p in range(h["NP"])),
                          cancelled_writes=sum(st.get(f"p{p}_cancelled_writes", 0) for p in range(h["NP"])), flush_done_cycles_max=max(st.get(f"p{p}_flush_done_cycles_max", 0) for p in range(h["NP"])), bound=h["RLAT"] + 1,
                          refused=sum(v for k, v in st.items() if "_refused_code" in k), cycles=r["cycles"], messages=r["messages"][:4]))
    # ---- resets of the L1
    ops = legal(seed * 7919 + 8, hw, n)
    rs = tuple(sorted((7 + u(span), 1 + u(4)) for _ in range(2)))
    rs = (rs[0],) + ((rs[1],) if rs[1][0] > rs[0][0] + rs[0][1] + 12 else ())
    sp = os.path.join(d, f"{name}_{seed}_reset.txt"); sha = U.write_stimulus(sp, hw, ops, ports, links, resets=rs)
    r = U.run(e2, dict(hw, CV=2), sp)
    ok_rs = r["rc"] == 0 and r["finished"] and r["errors"] == 0
    res.update(reset=dict(passed=ok_rs, stimulus_sha256=sha, resets=r["stats"].get("resets"), cycles=r["cycles"], messages=r["messages"][:4]))
    res["passed"] = ok_legal and ok_ill and ok_fl and ok_rs
    return res


def directed():
    """name -> (hardware, ops, windows, extra stimulus lines, expected refusals by code per port or None)"""
    D = {}
    W = [dict(idx=0, port=0, kind="W", addr=8, words=40, id=7), dict(idx=1, port=0, kind="W", addr=60, words=4, id=7), dict(idx=2, port=0, kind="W", addr=70, words=4, id=8), dict(idx=3, port=0, kind="R", addr=8, words=40, deps=[0])]
    D["duplicate_identifier_while_outstanding"] = (dict(), W, None, [], {0: {5: 1}})
    D["same_identifier_after_the_acknowledgment"] = (dict(), [dict(idx=0, port=0, kind="W", addr=8, words=4, id=7), dict(idx=1, port=0, kind="W", addr=60, words=4, id=7, deps=[0]), dict(idx=2, port=0, kind="R", addr=60, words=4, deps=[1])], None, [], {0: {}})
    D["run_whose_end_overflows_32_bits"] = (dict(), [dict(idx=0, port=0, kind="W", addr=(1 << 29) - 1, words=65535), dict(idx=1, port=0, kind="R", addr=(1 << 29) - 2, words=3), dict(idx=2, port=0, kind="R", addr=0, words=256)], None, [], {0: {4: 2}})
    D["one_word_beyond_the_capacity"] = (dict(), [dict(idx=0, port=0, kind="W", addr=250, words=7), dict(idx=1, port=0, kind="R", addr=255, words=2), dict(idx=2, port=0, kind="W", addr=250, words=6), dict(idx=3, port=0, kind="R", addr=0, words=256, deps=[2])], None, [], {0: {4: 2}})
    D["empty_window_refuses_everything"] = (dict(), [dict(idx=i, port=0, kind="RW"[i & 1], addr=8 * i, words=4) for i in range(6)], {0: (40, 40)}, [], {0: {4: 6}})
    D["overlapping_windows_of_two_ports"] = (dict(NP=2), U.order([dict(idx=0, port=0, kind="W", addr=100, words=20, id=0), dict(idx=1, port=1, kind="R", addr=100, words=20), dict(idx=2, port=1, kind="W", addr=110, words=20, id=2),
                                                                  dict(idx=3, port=0, kind="R", addr=110, words=10), dict(idx=4, port=0, kind="R", addr=120, words=20), dict(idx=5, port=1, kind="W", addr=95, words=4, id=5)]),
                                             {0: (0, 130), 1: (100, 256)}, [], {0: {4: 1}, 1: {4: 1}})
    D["window_inputs_change_while_open_no_effect"] = (dict(), U.order([dict(idx=i, port=0, kind="RW"[i & 1], addr=200 + (i % 5), words=6, id=i, nb=4 * i) for i in range(20)]), {0: (0, 256)}, ["G 0 10 0 50"], {0: {}})
    D["new_window_latched_at_the_flush"] = (dict(), [dict(idx=0, port=0, kind="W", addr=200, words=6, id=0), dict(idx=1, port=0, kind="R", addr=200, words=6, nb=60, id=1), dict(idx=2, port=0, kind="R", addr=20, words=6, nb=60), dict(idx=3, port=0, kind="W", addr=44, words=6, nb=60, id=3)],
                                            {0: (0, 256)}, ["F 0 30 2 0 50"], {0: {4: 1}})
    D["flush_with_everything_in_flight_other_port_runs"] = (dict(NP=2, TP=0, RLAT=2), legal(5151, dict(NP=2, TP=0, RLAT=2), 90), None, ["F 0 12 0", "F 0 40 3", "F 0 41 0", "F 1 90 1", "F 0 130 5"], None)
    D["flush_of_an_idle_port"] = (dict(), [dict(idx=0, port=0, kind="W", addr=8, words=4, id=0, nb=40), dict(idx=1, port=0, kind="R", addr=8, words=4, deps=[0])], None, ["F 0 5 0", "F 0 20 9"], {0: {}})
    D["wrong_epoch_after_a_flush"] = (dict(), [dict(idx=0, port=0, kind="W", addr=8, words=4, id=0, nb=40, epoch=3), dict(idx=1, port=0, kind="W", addr=8, words=4, id=1, nb=40)], None, ["F 0 5 0"], {0: {6: 1}})
    # boundary tests of the parameter-safety review (plan section 3.3): requests of the maximum length the 16-bit field holds; the outstanding limits reached
    big = dict(NB=8, DEPTH=8192, WB=1)
    D["requests_of_65535_words"] = (big, [dict(idx=0, port=0, kind="W", addr=0, words=65535, id=0), dict(idx=1, port=0, kind="R", addr=0, words=65535, deps=[0]), dict(idx=2, port=0, kind="W", addr=1, words=65535, id=2, deps=[1]),
                                          dict(idx=3, port=0, kind="R", addr=1, words=65535, deps=[2]), dict(idx=4, port=0, kind="R", addr=0, words=65535, deps=[2])], None, [], {0: {}})
    D["sixteen_requests_outstanding_in_both_directions"] = (dict(RQ=16, WQ=16, NB=8, DEPTH=1024), U.order([dict(idx=i, port=0, kind="RW"[i & 1], addr=(37 * i) % 7000, words=300 + (i % 5) * 40, id=i) for i in range(64)]), None, [], {0: {}})
    D["partial_last_word_not_a_multiple_of_the_mask_granule"] = (dict(WB=8, MASKG=4), [dict(idx=0, port=0, kind="W", addr=8, words=3, last=2), dict(idx=1, port=0, kind="W", addr=8, words=3, last=4, id=1), dict(idx=2, port=0, kind="R", addr=8, words=3, last=9)], None, [], {0: {3: 2}})
    return D


def run_directed(name, spec):
    hw, ops, win, extra, exp = spec
    for o in ops:
        o.setdefault("id", o["idx"] & 255); o.setdefault("epoch", 0)
    exe = U.build(dict(hw, CV=2), OV[0], OV[1]); h = dict(U.HW, **hw)
    d = os.path.join(U.BUILD, "l1_unit", "stim_v2"); os.makedirs(d, exist_ok=True)
    sp = os.path.join(d, f"directed_{name}.txt"); sha = U.write_stimulus(sp, hw, ops, windows=win)
    open(sp, "a").write("".join(x + "\n" for x in extra))
    r = U.run(exe, dict(hw, CV=2), sp, log=True)
    got = {p: {k: r["stats"].get(f"p{p}_refused_code{k}", 0) for k in CODES if r["stats"].get(f"p{p}_refused_code{k}", 0)} for p in range(h["NP"])}
    ok = r["rc"] == 0 and r["finished"] and r["errors"] == 0 and (exp is None or got == {p: exp.get(p, {}) for p in range(h["NP"])})
    return dict(test=name, passed=ok, stimulus_sha256=sha, refused=got, refused_expected=exp, flushes=sum(r["stats"].get(f"p{p}_flushes", 0) for p in range(h["NP"])), cycles=r["cycles"], errors=r["errors"], messages=r["messages"][:4])


def main():
    a = sys.argv[1:]
    quick = "--quick" in a
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 6
    out = a[a.index("--out") + 1] if "--out" in a else None
    pts = [(n, h) for n, h in POINTS if not quick or n in QUICK]
    if "--rlat4" in a:      # PE-1.5 stage f.2 (AC-74): the grid of the closure and, added, points at read latency 3 and 4 (data alignment, order, backpressure with a small store, single-port banks, two and three ports, resets and flushes)
        pts = pts + [("RLAT4", dict(RLAT=4)), ("RLAT3", dict(RLAT=3)), ("TP0_RLAT4", dict(TP=0, RLAT=4)), ("RLAT4_RB4", dict(RLAT=4, RB=4)), ("RLAT4_NI1_NO1", dict(RLAT=4, NI=1, NO=1)), ("RLAT4_NI8_NO8", dict(RLAT=4, NI=8, NO=8, NLR=8, NLW=8)),
                     ("NP2_RLAT4", dict(NP=2, RLAT=4)), ("NP2_TP0_RLAT4_NB2", dict(NP=2, TP=0, RLAT=4, NB=2, DEPTH=128)), ("NP3_TP0_RLAT4", dict(NP=3, TP=0, RLAT=4)), ("RLAT4_min", dict(RLAT=4, NB=1, DEPTH=64, NI=1, NO=1, NLR=1, NLW=1, RQ=1, WQ=1, RB=2, WF=2)),
                     ("RLAT4_target_like", dict(RLAT=4, NB=8, DEPTH=512, WB=64)), ("RLAT4_ORG1", dict(RLAT=4, ORG=1))]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max(1, jobs // 2)) as ex:
        list(ex.map(lambda p: [U._try_build(dict(p[1], CV=v)) for v in (1, 2)], pts))
    with ThreadPoolExecutor(jobs) as ex:
        rows = list(ex.map(one, [(n, h, s) for n, h in pts for s in (SEEDS[:2] if quick else SEEDS)]))
    drows = [run_directed(n, sp) for n, sp in directed().items()]
    for r in rows:
        if not r["passed"]:
            print("FAIL", r["point"], r["seed"], r.get("error") or {k: (r[k]["passed"], r[k]["messages"], r[k].get("not_as_the_request_alone_says")) for k in ("legal", "illegal", "flush", "reset") if not r[k]["passed"]})
    for r in drows:
        if not r["passed"]:
            print("FAIL directed", r["test"], r["messages"], r["refused"], "expected", r["refused_expected"])
    ok = sum(r["passed"] for r in rows)
    tot = lambda k, f: sum(r[k][f] for r in rows if k in r)
    doc = dict(contract="L1 port version 2 (docs/39)", points=[dict(point=n, **dict(U.HW, **h, CV=2)) for n, h in pts], seeds=SEEDS[:2] if quick else SEEDS, runs=len(rows), passed=ok,
               totals=dict(legal_runs_with_identical_events_under_both_versions=sum(1 for r in rows if r.get("legal", {}).get("same_events")), refused=tot("illegal", "refused"),
                           refused_by_code={c: sum(r["illegal"]["refused_by_code"][c] for r in rows if "illegal" in r) for c in CODES.values()}, flushes=tot("flush", "flushes"), cancelled_reads=tot("flush", "cancelled_reads"),
                           cancelled_writes=tot("flush", "cancelled_writes"), resets=tot("reset", "resets")),
               rows=rows, directed=drows, directed_passed=sum(r["passed"] for r in drows))
    if out:
        os.makedirs(os.path.dirname(out), exist_ok=True); json.dump(doc, open(out, "w"), indent=1)
    print(f"L1 unit bench, port contract version 2: {ok} of {len(rows)} point-seeds pass (legal = version 1 event for event; illegal requests refused; flushes; resets); directed {doc['directed_passed']} of {len(drows)}; totals {doc['totals']}")
    return 0 if ok == len(rows) and doc["directed_passed"] == len(drows) else 1


if __name__ == "__main__":
    sys.exit(main())
