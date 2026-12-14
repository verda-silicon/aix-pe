#!/usr/bin/env python3
"""Unit bench of the L1 memory subsystem of PE-1.4 (docs/32): `make pe1_4` step `unit`, tests/unit/test_pe1_4.py.

    python3 tools/l1_unit.py [--out results/pe1_4/unit.json] [--quick] [--jobs N]

Per hardware point of the declared grid (every parameter of docs/29 section 4) and per stimulus: sim/top/l1_unit_top.sv under
sim/cpp/l1_sim.cpp. The bench's scoreboard checks every read word, every acknowledgment, the monitors, every limit and the final image
against its own byte model; this script checks the final image a second time against a reference computed here from the program alone.
Explicit generator state (SplitMix64); nothing depends on a simulator's random function.
"""
import hashlib, json, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
from fwd_stimulus import SplitMix64  # noqa: E402

BUILD = os.environ.get("PE_BUILD") or os.path.join(ROOT, "build")
SRC = ["sim/top/l1_unit_top.sv", "rtl/l1/l1_top.v", "rtl/l1/l1_guard.v", "rtl/l1/l1_rd.v", "rtl/l1/l1_rd_lb.v", "rtl/l1/l1_wr_ll.v", "rtl/l1/l1_wr.v", "rtl/l1/l1_xbar.v", "rtl/l1/l1_arb4.v", "rtl/l1/l1_bank.v", "rtl/memory/l0_rarb.v", "rtl/memory/l0_warb.v",
       "rtl/interfaces/l1_link_monitor.sv", "rtl/interfaces/ct_monitor.sv"]
HW = dict(NB=4, DEPTH=64, WB=8, MASKG=1, TP=1, RLAT=1, NP=1, NI=4, NO=4, NLR=4, NLW=4, RQ=4, WQ=4, RB=16, WF=16, POL=1, BND=16, CV=1, ORG=0)      # the centre of the unit grid (a point, not a recommendation)
LINK = dict(rw=4, ron=0, rper=0, rthr=0, rseed=1, ww=4, won=0, wper=0, wthr=0, wseed=1, eager=0)
PORT = dict(iw=None, ew=None, rmax=255, wmax=255, pr=0, pw=0)


def build(hw, overlay=None, tag=""):
    """-> the bench executable of a hardware point. overlay: a directory whose files replace the sources of the same name (seeded bugs)."""
    h = dict(HW, **hw)
    d = os.path.join(BUILD, "l1_unit", "_".join(f"{k}{v}" for k, v in sorted(h.items())) + tag)
    exe, stamp = os.path.join(d, "l1_sim"), os.path.join(d, "stamp")
    srcs = [os.path.join(overlay, os.path.basename(s)) if overlay and os.path.exists(os.path.join(overlay, os.path.basename(s))) else os.path.join(ROOT, s) for s in SRC + ["sim/cpp/l1_sim.cpp"]]
    newest = max(os.path.getmtime(s) for s in srcs)
    if os.path.exists(exe) and os.path.exists(stamp) and os.path.getmtime(stamp) >= newest:
        return exe
    os.makedirs(d, exist_ok=True)
    cmd = ["verilator", "--cc", "--exe", "--build", "-j", "2", "-Wno-fatal", "-Wno-WIDTH", "-Wno-UNOPTFLAT", "-Wno-UNUSED", "-Wno-MULTIDRIVEN", "-Wno-BLKSEQ", "-Wno-CASEINCOMPLETE", "-Wno-PINMISSING", "--top-module", "l1_unit_top"] + \
          [f"-G{k}={v}" for k, v in h.items()] + ["--Mdir", d, "-CFLAGS", f"-std=c++17 -O1 -I{ROOT}/sim/include"] + srcs + ["-o", "l1_sim"]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stdout[-2500:] + r.stderr[-2500:])
    open(stamp, "w").write(" ".join(cmd))
    return exe


def ibyte(a, b):
    return ((a * 131 + b * 17 + 7) ^ (a >> 3)) & 0xFF


def wbyte(op, w, b):
    return (((op + 1) * 151 + w * 31 + b * 13 + 5) ^ ((w >> 2) + (op >> 1))) & 0xFF


def order(ops):
    """Adds to every request the earlier requests it must wait for, so that the result does not depend on timing: a read waits for every
    earlier write of its words; a write waits for every earlier read of its words and for every earlier write of them on ANOTHER port.
    Two writes of one port are ordered by the stream; the earlier one is then not compared with the bank at its acknowledgment."""
    for i, x in enumerate(ops):
        x.setdefault("deps", []); x.setdefault("chk", 1 if x["kind"] == "W" else 0); x.setdefault("last", 0)
        for y in ops[:i]:
            if y["words"] == 0 or x["words"] == 0 or not (y["addr"] < x["addr"] + x["words"] and x["addr"] < y["addr"] + y["words"]):
                continue
            if x["kind"] != y["kind"] or (x["kind"] == "W" and x["port"] != y["port"]):
                x["deps"].append(y["idx"])
            elif x["kind"] == "W":
                y["chk"] = 0
    return ops


def final_image(ops, hw):
    """the memory after the program, from the program alone (FNV-1a over all bytes, as the bench prints it)"""
    h = dict(HW, **hw); cap, WB = h["NB"] * h["DEPTH"], h["WB"]
    M = bytearray(ibyte(a, b) for a in range(cap) for b in range(WB))
    for o in ops:
        if o["kind"] == "W":
            for w in range(o["words"]):
                for b in range(WB):
                    if not (w == o["words"] - 1 and o["last"] and b >= o["last"]):
                        M[((o["addr"] + w) % cap) * WB + b] = wbyte(o["idx"], w, b)
    x = 1469598103934665603
    for v in M:
        x = ((x ^ v) * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return x


def write_stimulus(path, hw, ops, ports=None, links=None, maxc=400000, resets=(), windows=None, flushes=()):
    h = dict(HW, **hw)
    L = [f"Z {maxc}"]
    for p in range(h["NP"]):
        c = dict(PORT, **((ports or {}).get(p, {}))); l = dict(LINK, **((links or {}).get(p, {})))
        L.append(f"C {p} {c['iw'] if c['iw'] is not None else h['NI']} {c['ew'] if c['ew'] is not None else h['NO']} {c['rmax']} {c['wmax']} {c['pr']} {c['pw']}")
        L.append(f"B {p} {l['rw']} {l['ron']} {l['rper']} {l['rthr']} {l['rseed']} {l['ww']} {l['won']} {l['wper']} {l['wthr']} {l['wseed']} {l['eager']}")
    L += [f"X {a} {b}" for a, b in resets]
    L += [f"W {p} {lo} {hi}" for p, (lo, hi) in sorted((windows or {}).items())] + [f"F {p} {at} {hold}" for p, at, hold in flushes]      # port contract version 2 only (docs/39)
    for o in ops:
        L.append(f"O {o['idx']} {o['port']} {o['kind']} {o['addr'] * h['WB'] + o.get('byte_offset', 0)} {o['words']} {o.get('last', 0)} {o.get('id', o['idx'] & 255)} {o.get('epoch', 0)} {o.get('nb', 0)} {o.get('gap', 0)} {o.get('chk', 0)} {len(o.get('deps', []))} " + " ".join(map(str, o.get("deps", []))))
    open(path, "w").write("\n".join(L) + "\n")
    return hashlib.sha256("\n".join(L).encode()).hexdigest()[:16]


def run(exe, hw, stim, log=False):
    h = dict(HW, **hw)
    r = subprocess.run([exe, stim] + [f"{k}={h[k]}" for k in ("NP", "NB", "DEPTH", "WB", "NI", "NO", "NLR", "NLW", "RQ", "WQ", "RB", "WF", "CV", "MASKG", "RLAT")] + (["log=1"] if log else []), capture_output=True, text=True)
    L = r.stdout.splitlines()
    st = {l.split()[1]: int(l.split()[2]) for l in L if l.startswith("R ")}
    E = next(([int(x) for x in l.split()[1:]] for l in L if l.startswith("E ")), [0, 0, 1])
    return dict(rc=r.returncode, stats=st, cycles=E[0], finished=bool(E[1]), errors=E[2], messages=[l[2:] for l in L if l.startswith("X ")][:6], image=next((int(l.split()[1], 16) for l in L if l.startswith("L ")), None),
                events=[l.split() for l in L if l[:2] in ("a ", "d ", "k ", "f ", "r ")] if log else None, stderr=r.stderr[-300:])


def program(seed, hw, n=60, style="mixed"):
    """a random legal program: reads and writes of every port, short and long, partial last words, overlapping regions, gaps"""
    h = dict(HW, **hw); g = SplitMix64(seed); cap, WB = h["NB"] * h["DEPTH"], h["WB"]
    u = lambda m: g.u32() % m
    ops = []
    hot = [u(max(1, cap - 40)) for _ in range(3)]
    for i in range(n):
        kind = "RW"[u(2)] if style == "mixed" else ("R" if style == "read" else "W")
        r = u(10)
        words = (1 + u(3 * h["NLR"])) if r < 6 else (1 + u(3)) if r < 8 else (20 + u(min(120, max(1, cap // 2 - 20))))
        words = min(words, cap)
        addr = (hot[u(3)] + u(24)) % (cap - words + 1) if u(3) else u(cap - words + 1)
        last = (h["MASKG"] * (1 + u(max(1, WB // h["MASKG"] - 1)))) % WB if (WB > 1 and u(4) == 0) else 0
        ops.append(dict(idx=i, port=u(h["NP"]), kind=kind, addr=addr, words=words, last=last, id=u(256), epoch=u(4), nb=u(8) if u(4) == 0 else 0, gap=u(6) if u(3) == 0 else 0))
    return order(ops)


def link_of(seed, hw):
    h = dict(HW, **hw); g = SplitMix64(seed ^ 0x5151); u = lambda m: g.u32() % m
    L = {}
    for p in range(h["NP"]):
        k = u(5)
        l = dict(rseed=1 + u(1000), wseed=1 + u(1000), eager=u(2))
        if k == 1: l.update(rw=1 + u(h["NI"]), ww=1 + u(h["NO"]))
        elif k == 2: l.update(ron=3, rper=11, won=8, wper=32)
        elif k == 3: l.update(rthr=128, wthr=96)
        elif k == 4: l.update(rw=1 + u(h["NI"]), rthr=64, ron=16, rper=64, ww=1 + u(h["NO"]), wthr=200)
        L[p] = l
    return L


# the declared grid of the unit stage S0: every parameter of docs/29 section 4 takes every value of its range in at least one point
GRID = [("centre", {})]
GRID += [(f"NB{v}", dict(NB=v, DEPTH=256 // v)) for v in (1, 2, 8, 16)]
GRID += [(f"WB{v}", dict(WB=v)) for v in (1, 16, 32, 64)] + [("WB8_MASKG8", dict(MASKG=8)), ("WB64_MASKG64", dict(WB=64, MASKG=64))]
GRID += [("TP0", dict(TP=0)), ("TP0_RLAT2", dict(TP=0, RLAT=2)), ("RLAT2", dict(RLAT=2))]
GRID += [(f"NI{v}_NO{v}", dict(NI=v, NO=v, RB=max(16, v), WF=max(16, v))) for v in (1, 2, 8)]
GRID += [(f"NLR{v}", dict(NLR=v)) for v in (1, 2, 8)] + [(f"NLW{v}", dict(NLW=v)) for v in (1, 2, 8)]
GRID += [(f"RQ{v}_WQ{v}", dict(RQ=v, WQ=v)) for v in (1, 2, 8, 16)]
GRID += [(f"RB{v}", dict(RB=v)) for v in (4, 8, 64, 256)] + [(f"WF{v}", dict(WF=v)) for v in (4, 8, 64, 256)]
GRID += [(f"NP2_POL{v}", dict(NP=2, POL=v)) for v in (0, 1, 2, 3)] + [("NP2_TP0_POL1", dict(NP=2, TP=0)), ("NP2_TP0_POL3_BND4", dict(NP=2, TP=0, POL=3, BND=4)), ("NP3_TP0_POL1", dict(NP=3, TP=0)), ("NP3_POL3", dict(NP=3, POL=3)),
         ("NP2_TP0_RLAT2_NB2", dict(NP=2, TP=0, RLAT=2, NB=2, DEPTH=128))]
GRID += [("small_NB2_lanes4", dict(NB=2, DEPTH=128)), ("NB1_TP0_lanes4", dict(NB=1, DEPTH=256, TP=0)), ("NLR8_NLW8_NB4", dict(NLR=8, NLW=8, NI=8, NO=8)), ("min", dict(NB=1, DEPTH=64, NI=1, NO=1, NLR=1, NLW=1, RQ=1, WQ=1, RB=2, WF=2)),
         ("deep", dict(NB=8, DEPTH=1024, WB=8)), ("target_like", dict(NB=8, DEPTH=512, WB=64, RB=16, WF=16))]
QUICK = ["centre", "TP0", "NP2_POL3", "NP2_TP0_POL1", "min", "WB64_MASKG64", "NLR8", "RLAT2"]
SEEDS = [11, 12, 13, 14, 15, 16, 17, 18]


def one(a):
    name, hw, seed = a
    try:
        exe = build(hw)
    except Exception as e:
        return dict(point=name, seed=seed, passed=False, error="build: " + str(e)[-400:])
    h = dict(HW, **hw)
    style = ("mixed", "mixed", "read", "write", "mixed", "mixed", "mixed", "mixed")[seed % 8]
    ops = program(seed * 7919 + 3, hw, n=70 if h["NB"] * h["DEPTH"] >= 256 else 40, style=style)
    links = link_of(seed, hw)
    ports = {p: dict(rmax=(1 + (seed + p) % h["RQ"]) if seed % 3 == 0 else 255, wmax=(1 + (seed + 2 * p) % h["WQ"]) if seed % 3 == 1 else 255, iw=(1 + seed % h["NI"]) if seed % 4 == 2 else None, ew=(1 + seed % h["NO"]) if seed % 4 == 3 else None,
                     pr=(seed + p) % 4, pw=(seed + 3 * p + 1) % 4) for p in range(h["NP"])}
    d = os.path.join(BUILD, "l1_unit", "stim"); os.makedirs(d, exist_ok=True)
    sp = os.path.join(d, f"{name}_{seed}.txt")
    sha = write_stimulus(sp, hw, ops, ports, links)
    r = run(exe, hw, sp)
    ref = final_image(ops, hw)
    st = r["stats"]
    return dict(point=name, seed=seed, style=style, requests=len(ops), stimulus_sha256=sha, passed=r["rc"] == 0 and r["finished"] and r["errors"] == 0 and r["image"] == ref, finished=r["finished"], errors=r["errors"], messages=r["messages"],
                image_is_reference=r["image"] == ref, cycles=r["cycles"], read_words=sum(v for k, v in st.items() if k.endswith("_read_words")), write_words=sum(v for k, v in st.items() if k.endswith("_write_words")),
                monitor_violations=st.get("monitor_violations"), **{k: h[k] for k in HW})


# ---------------------------------------------------------------- directed tests (beside the grid): name -> (hardware, program, ports, links, resets, expected sticky flag per port)
def directed():
    D = {}
    ops = [dict(idx=0, port=0, kind="W", addr=8, words=6, last=3), dict(idx=1, port=0, kind="R", addr=8, words=0), dict(idx=2, port=0, kind="W", addr=40, words=0), dict(idx=3, port=0, kind="R", addr=8, words=6, last=5),
           dict(idx=4, port=0, kind="W", addr=250, words=12), dict(idx=5, port=0, kind="R", addr=252, words=10), dict(idx=6, port=0, kind="R", addr=0, words=8)]
    D["illegal_zero_words_and_range"] = (dict(), order(ops), None, None, (), [1])
    D["illegal_misaligned_address"] = (dict(), order([dict(idx=0, port=0, kind="W", addr=8, words=6), dict(idx=1, port=0, kind="R", addr=8, words=6, byte_offset=3)]), None, None, (), [1])
    D["legal_twin_of_the_illegal_program"] = (dict(), order([o for o in ops if o["words"] and o["addr"] + o["words"] <= 256]), None, None, (), [0])
    g = SplitMix64(4242); u = lambda m: g.u32() % m
    # pairs of one-word writes of one port to one address while another port keeps the banks busy: the later write must be what remains
    ops, i = [], 0
    for k in range(60):
        a = 16 + 4 * u(8)
        for _ in range(2 + u(2)):
            ops.append(dict(idx=i, port=0, kind="W", addr=a, words=1 + (u(4) == 0), gap=0)); i += 1
        ops.append(dict(idx=i, port=1, kind="R", addr=(a & ~3) + 64, words=24)); i += 1
        ops.append(dict(idx=i, port=1, kind="W", addr=128 + 4 * u(16), words=9)); i += 1
    for hwn, hw in (("1rw", dict(NP=2, TP=0)), ("1rw_2banks", dict(NP=2, TP=0, NB=2, DEPTH=128)), ("1r1w", dict(NP=2)), ("1rw_static", dict(NP=2, TP=0, POL=2)), ("1rw_3ports", dict(NP=3, TP=0))):
        D["same_address_writes_under_contention_" + hwn] = (hw, order([dict(o) for o in ops]), {0: dict(pw=3), 1: dict(pr=0, pw=0)}, {0: dict(ww=1 + u(4)), 1: dict()}, (), [0] * dict(HW, **hw)["NP"])
    for n, at in (("early", 9), ("mid", 61), ("late", 173), ("twice", 40)):
        rs = ((at, 3),) if n != "twice" else ((40, 2), (95, 5))
        for hwn, hw in (("1r1w", dict()), ("1rw_2ports_lat2", dict(NP=2, TP=0, RLAT=2))):
            D[f"reset_in_flight_{n}_{hwn}"] = (hw, program(900 + at, hw, n=50), None, link_of(at, hw), rs, None)
    D["consumer_stalls_500_cycles"] = (dict(), program(77, {}, n=40), None, {0: dict(ron=40, rper=540, won=30, wper=520)}, (), [0])
    D["long_requests"] = (dict(NB=8, DEPTH=1024), order([dict(idx=0, port=0, kind="W", addr=100, words=5000), dict(idx=1, port=0, kind="R", addr=0, words=6000, last=5), dict(idx=2, port=0, kind="W", addr=4000, words=4192, last=1),
                                                             dict(idx=3, port=0, kind="R", addr=3000, words=5192)]), None, {0: dict(rthr=40, wthr=40)}, (), [0])
    D["one_request_outstanding"] = (dict(NP=2), program(31, dict(NP=2), n=60), {0: dict(rmax=1, wmax=1), 1: dict(rmax=1, wmax=1)}, None, (), [0, 0])
    D["narrow_runtime_width"] = (dict(NI=8, NO=8, NLR=8, NLW=8), program(32, dict(NI=8, NO=8, NLR=8, NLW=8), n=60), {0: dict(iw=3, ew=5)}, None, (), [0])
    return D


def run_directed(name, spec, overlay=None, tag=""):
    hw, ops, ports, links, resets, ill = spec
    exe = build(hw, overlay, tag)
    d = os.path.join(BUILD, "l1_unit", "stim"); os.makedirs(d, exist_ok=True)
    sp = os.path.join(d, f"directed_{name}{tag}.txt")
    sha = write_stimulus(sp, hw, ops, ports, links, resets=resets)
    r = run(exe, hw, sp)
    h = dict(HW, **hw)
    flags = [r["stats"].get(f"p{p}_illegal") for p in range(h["NP"])]
    img = (r["image"] == final_image(ops, hw)) if not resets else None      # after a reset the unfinished writes are not predictable from the program
    ok = r["rc"] == 0 and r["finished"] and r["errors"] == 0 and (img is not False) and (ill is None or flags == ill)
    return dict(test=name, stimulus_sha256=sha, passed=ok, finished=r["finished"], errors=r["errors"], messages=r["messages"], image_is_reference=img, illegal_flags=flags, illegal_flags_expected=ill, cycles=r["cycles"],
                resets=r["stats"].get("resets"), requests=len(ops), **{k: h[k] for k in ("NB", "TP", "RLAT", "NP", "POL")})


def main():
    a = sys.argv[1:]
    quick = "--quick" in a
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 6
    out = a[a.index("--out") + 1] if "--out" in a else None
    pts = [(n, h) for n, h in GRID if not quick or n in QUICK]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max(1, jobs // 2)) as ex:
        errs = list(ex.map(lambda p: _try_build(p[1]), pts))
    with ThreadPoolExecutor(jobs) as ex:
        rows = list(ex.map(one, [(n, h, s) for n, h in pts for s in (SEEDS[:3] if quick else SEEDS)]))
    ok = sum(1 for r in rows if r["passed"])
    for r in rows:
        if not r["passed"]:
            print("FAIL", r["point"], r["seed"], r.get("error") or r.get("messages"), "finished", r.get("finished"), "image", r.get("image_is_reference"))
    drows = [] if quick else [run_directed(n, sp) for n, sp in directed().items()]
    for r in drows:
        if not r["passed"]:
            print("FAIL directed", r["test"], r["messages"], "finished", r["finished"], "flags", r["illegal_flags"])
    doc = dict(grid=[dict(point=n, **dict(HW, **h)) for n, h in pts], seeds=SEEDS[:3] if quick else SEEDS, generator="SplitMix64(seed * 7919 + 3), tools/l1_unit.py program()", runs=len(rows), passed=ok, rows=rows, directed=drows, directed_passed=sum(1 for r in drows if r["passed"]))
    if out:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        json.dump(doc, open(out, "w"), indent=1)
    print(f"L1 unit bench: {ok} of {len(rows)} runs pass on {len(pts)} hardware points (scoreboard, monitors, limits, final image = model = reference); directed: {sum(1 for r in drows if r['passed'])} of {len(drows)}")
    return 0 if ok == len(rows) and all(r["passed"] for r in drows) else 1


def _try_build(hw):
    try:
        build(hw); return None
    except Exception as e:
        return str(e)[-300:]


if __name__ == "__main__":
    sys.exit(main())
