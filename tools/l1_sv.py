#!/usr/bin/env python3
"""The stand-alone SystemVerilog harness of the L1 against the C++ unit bench (PE-1.4 closure, docs/38 section 10; plan section 12).

    python3 tools/l1_sv.py [--out results/pe1_4_closure/l1_sv.json] [--quick] [--jobs N]

Per hardware point and stimulus: the C++ bench sim/cpp/l1_sim.cpp (with its scoreboard) and the SystemVerilog harness sim/sv/l1/tb_l1.sv replay one
stimulus file on the same top; the event logs (acceptances, refusals, last words, acknowledgments, flushes, each with its cycle) and the hash of
the final memory image must be identical. Stimuli: legal programs under both port contract versions, programs with illegal requests and windows,
programs with flushes of single ports (tools/l1_unit_v2.py generators), restricted to what the SystemVerilog harness supports: link patterns
without their random part, no eager producer, no reset of the L1 in the run.
One RTL, two drivers: this is not two implementations of the hardware.
"""
import json, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
import l1_unit as U, l1_unit_v2 as U2, pe_run as P  # noqa: E402
from fwd_stimulus import SplitMix64  # noqa: E402

POINTS = [("centre", {}), ("TP0_RLAT2", dict(TP=0, RLAT=2)), ("NP2_TP0_POL3_BND4", dict(NP=2, TP=0, POL=3, BND=4)), ("NP3_TP0_POL1", dict(NP=3, TP=0)), ("WB64_MASKG64", dict(WB=64, MASKG=64)), ("NI1_NO1", dict(NI=1, NO=1)),
          ("RQ1_WQ1", dict(RQ=1, WQ=1)), ("RB4_WF4", dict(RB=4, WF=4)), ("NB1", dict(NB=1, DEPTH=256)), ("min", dict(NB=1, DEPTH=64, NI=1, NO=1, NLR=1, NLW=1, RQ=1, WQ=1, RB=2, WF=2))]
QUICK = ["centre", "NP2_TP0_POL3_BND4", "min"]
SRC = ["sim/sv/l1/tb_l1.sv"] + U.SRC


def build_sv(hw):
    h = dict(U.HW, **hw)
    d = os.path.join(U.BUILD, "l1_sv", "_".join(f"{k}{v}" for k, v in sorted(h.items())))
    exe, stamp = os.path.join(d, "sim"), os.path.join(d, "stamp")
    newest = max(os.path.getmtime(os.path.join(ROOT, s)) for s in SRC)
    if not (os.path.exists(exe) and os.path.exists(stamp) and os.path.getmtime(stamp) >= newest):
        os.makedirs(d, exist_ok=True)
        cmd = ["verilator"] + P.SV_FLAGS + ["--unroll-count", "4096", "--unroll-stmts", "1000000"] + [f"-G{k}={v}" for k, v in h.items()] + ["--Mdir", d, "--top-module", "tb_l1"] + [os.path.join(ROOT, s) for s in SRC] + ["-o", "sim"]
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("verilator (tb_l1) failed:\n" + "\n".join(l for l in (r.stdout + r.stderr).splitlines() if "%Error" in l or "error:" in l)[-3000:])
        open(stamp, "w").write(" ".join(cmd))
    return exe


def plain_links(seed, hw):
    """link patterns the SystemVerilog harness supports: widths and on / per periods, nothing random, no eager producer"""
    h = dict(U.HW, **hw); g = SplitMix64(seed ^ 0x77); u = lambda m: g.u32() % m
    L = {}
    for p in range(h["NP"]):
        k = u(3)
        L[p] = dict(eager=0) if k == 0 else dict(eager=0, rw=1 + u(h["NI"]), ww=1 + u(h["NO"])) if k == 1 else dict(eager=0, ron=3 + u(5), rper=11 + u(9), won=4 + u(6), wper=13 + u(20))
    return L


def compare(hw, cv, stim, work, tag):
    """-> (same, C++ result, lines compared)"""
    hwv = dict(hw, CV=cv)
    cpp, sv = U.build(hwv), build_sv(hwv)
    r = U.run(cpp, hwv, stim, log=True)
    ref = [" ".join(e) for e in r["events"]] + [f"L {r['image']:016x}"]
    lg = os.path.join(work, tag + ".sv.log")
    x = subprocess.run([sv, f"+stim={stim}", f"+out={lg}"], cwd=ROOT, capture_output=True, text=True)
    got = open(lg).read().split("\n")[:-1] if os.path.exists(lg) else []
    same = x.returncode == 0 and got == ref
    first = next((i for i, (a, b) in enumerate(zip(got, ref)) if a != b), min(len(got), len(ref))) if not same else None
    return same, r, len(ref), (None if same else dict(line=first, sv=got[first] if first is not None and first < len(got) else None, cpp=ref[first] if first is not None and first < len(ref) else None, sv_lines=len(got), cpp_lines=len(ref)))


def one(a):
    name, hw, seed = a
    h = dict(U.HW, **hw); n = 50 if h["NB"] * h["DEPTH"] >= 256 else 30
    work = os.path.join(U.BUILD, "l1_sv", "work"); os.makedirs(work, exist_ok=True)
    g = SplitMix64(seed * 7717 + 3); u = lambda m: g.u32() % m
    links = plain_links(seed, hw)
    ports = {p: dict(pr=(seed + p) % 4, pw=(seed + 3 * p + 1) % 4, rmax=(1 + (seed + p) % h["RQ"]) if seed % 2 else 255, wmax=(1 + (seed + 2 * p) % h["WQ"]) if seed % 3 == 0 else 255) for p in range(h["NP"])}
    res = dict(point=name, seed=seed, **{k: h[k] for k in U.HW if k != "CV"}); ok = True
    # legal, under both contract versions
    ops = U2.legal(seed * 7919 + 21, hw, n)
    sp = os.path.join(work, f"{name}_{seed}_legal.txt"); U.write_stimulus(sp, hw, ops, ports, links)
    for cv in (1, 2):
        same, r, nl, diff = compare(hw, cv, sp, work, f"{name}_{seed}_legal_v{cv}")
        res[f"legal_v{cv}"] = dict(same=same, cpp_passes=r["rc"] == 0 and r["errors"] == 0, lines=nl, first_difference=diff); ok &= same and res[f"legal_v{cv}"]["cpp_passes"]
    # illegal requests and windows
    ops, win = U2.with_illegal(seed * 31 + 9, hw, n + 20)
    sp = os.path.join(work, f"{name}_{seed}_illegal.txt"); U.write_stimulus(sp, hw, ops, ports, links, windows=win)
    same, r, nl, diff = compare(hw, 2, sp, work, f"{name}_{seed}_illegal")
    res["illegal"] = dict(same=same, cpp_passes=r["rc"] == 0 and r["errors"] == 0, lines=nl, refusals=sum(1 for e in r["events"] if e[0] == "r"), first_difference=diff); ok &= same and res["illegal"]["cpp_passes"]
    # flushes of single ports
    ops = U2.legal(seed * 7919 + 22, hw, n + 10)
    sp = os.path.join(work, f"{name}_{seed}_flush.txt"); U.write_stimulus(sp, hw, ops, ports, links)
    fl = sorted((u(h["NP"]), 5 + u(260), u(6)) + ((u(8), h["NB"] * h["DEPTH"] - u(8)) if u(3) == 0 else ()) for _ in range(3 + u(3)))
    open(sp, "a").write("".join("F " + " ".join(map(str, f)) + "\n" for f in fl))
    same, r, nl, diff = compare(hw, 2, sp, work, f"{name}_{seed}_flush")
    res["flush"] = dict(same=same, cpp_passes=r["rc"] == 0 and r["errors"] == 0, lines=nl, flushes=sum(1 for e in r["events"] if e[0] == "f"), first_difference=diff); ok &= same and res["flush"]["cpp_passes"]
    res["passed"] = bool(ok)
    return res


def main():
    a = sys.argv[1:]
    quick = "--quick" in a
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 4
    out = a[a.index("--out") + 1] if "--out" in a else None
    pts = [(n, h) for n, h in POINTS if not quick or n in QUICK]
    from concurrent.futures import ThreadPoolExecutor
    for n, h in pts:      # builds one after the other (each uses several cores)
        for cv in (1, 2):
            U.build(dict(h, CV=cv)); build_sv(dict(h, CV=cv))
    with ThreadPoolExecutor(jobs) as ex:
        rows = list(ex.map(one, [(n, h, s) for n, h in pts for s in ((31, 32) if quick else (31, 32, 33))]))
    for r in rows:
        if not r["passed"]:
            print("FAIL", r["point"], r["seed"], {k: r[k] for k in ("legal_v1", "legal_v2", "illegal", "flush") if not (r[k]["same"] and r[k]["cpp_passes"])})
    ok = sum(r["passed"] for r in rows)
    doc = dict(what="stand-alone SystemVerilog harness of the L1 (sim/sv/l1/tb_l1.sv) against the C++ unit bench: identical event logs and final images", points=[n for n, _ in pts], runs=len(rows) * 4, point_seeds=len(rows), passed=ok,
               lines_compared=sum(r[k]["lines"] for r in rows for k in ("legal_v1", "legal_v2", "illegal", "flush")), refusals=sum(r["illegal"]["refusals"] for r in rows), flushes=sum(r["flush"]["flushes"] for r in rows), rows=rows)
    if out:
        os.makedirs(os.path.dirname(out), exist_ok=True); json.dump(doc, open(out, "w"), indent=1)
    print(f"L1, SystemVerilog harness against the C++ bench: {ok} of {len(rows)} point-seeds with identical logs in all four runs ({doc['runs']} runs, {doc['lines_compared']} log lines compared; {doc['refusals']} refusals, {doc['flushes']} flushes)")
    return 0 if ok == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
