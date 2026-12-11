#!/usr/bin/env python3
"""Unit check of the DMA read-out path of PE-1.3: RTL (sim/top/dmao_unit_top.sv under sim/cpp/dmao_sim.cpp) against the cycle model
(model/cycle/dmao_model.py) and against the functional reference of the L1 image: `make pe1_3` step `unit`, tests/unit/test_pe1_3.py.

    python3 tools/dmao_unit.py [--out results/pe1_3/unit.json] [--quick]

Per hardware point (issue organisation, lanes, response store, egress FIFO, read latency, banks, mapping, read policy) and per stimulus
(descriptors, synthetic read traffic of two other clients, L1 latencies, widths, backpressure): the per-cycle trace of the RTL (requests and
grants of every read lane, egress count and take, events, occupancy, reservations) must equal the model's, and the L1 image must equal the
functional reference. Explicit generator state; nothing depends on a simulator's random function.
"""
import hashlib, json, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
from fwd_stimulus import SplitMix64  # noqa: E402
from model.cycle import dmao_model as M  # noqa: E402

BUILD = os.environ.get("PE_BUILD") or os.path.join(ROOT, "build")
SRC = ["sim/top/dmao_unit_top.sv", "sim/models/rd_traffic.sv", "sim/models/l1_model.sv", "rtl/memory/l0_banked_rx.v", "rtl/memory/l0_rarb.v", "rtl/memory/l0_warb.v", "rtl/memory/l0_bank.v", "rtl/dma/l0_dma_out.v",
       "rtl/dma/l0_ingress_lanes.v"]


def build(hw, overlay=None, tag=""):
    h = dict(M.HW, **hw)
    d = os.path.join(BUILD, "dmao_unit", "_".join(f"{k}{v}" for k, v in sorted(h.items())) + tag)
    exe, stamp = os.path.join(d, "dmao_sim"), os.path.join(d, "stamp")
    srcs = [os.path.join(overlay, os.path.basename(s)) if overlay and os.path.exists(os.path.join(overlay, os.path.basename(s))) else os.path.join(ROOT, s) for s in SRC + ["sim/cpp/dmao_sim.cpp"]]
    newest = max(os.path.getmtime(s) for s in srcs)
    if os.path.exists(exe) and os.path.exists(stamp) and os.path.getmtime(stamp) >= newest:
        return exe
    os.makedirs(d, exist_ok=True)
    cmd = ["verilator", "--cc", "--exe", "--build", "-j", "4", "-Wno-fatal", "-Wno-WIDTH", "-Wno-UNOPTFLAT", "-Wno-UNUSED", "-Wno-MULTIDRIVEN", "-Wno-BLKSEQ", "-Wno-CASEINCOMPLETE", "--top-module", "dmao_unit_top"] + \
          [f"-G{k}={v}" for k, v in h.items()] + ["--Mdir", d, "-CFLAGS", f"-std=c++17 -I{ROOT}/sim/include"] + srcs + ["-o", "dmao_sim"]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stdout[-2500:] + r.stderr[-2500:])
    open(stamp, "w").write(" ".join(cmd))
    return exe


def rtl(exe, hw, cfg, descs):
    h, c = dict(M.HW, **hw), dict(M.CFG, **cfg)
    awd = (h["NB"] * h["DEPTH"] - 1).bit_length()
    args = [f"{k}={v}" for k, v in c.items()] + [f"AWD={awd}", f"NL={h['NL']}", f"NLO={h['NLO']}", "D=" + ";".join(":".join(str(d.get(k, 0)) for k in ("nb", "base", "words", "last", "glg", "g0", "l1", "id")) for d in descs)]
    r = subprocess.run([exe] + args, capture_output=True, text=True)
    L = r.stdout.strip().splitlines()
    tr = [tuple(int(x, 16) if i in (2, 3) else int(x) for i, x in enumerate(l.split()) if i) for l in L if l.startswith("c ")]
    T = next(([int(x) for x in l.split()[1:]] for l in L if l.startswith("T ")), None)
    Lh = next((int(l.split()[1], 16) for l in L if l.startswith("L ")), None)
    E = next(([int(x) for x in l.split()[1:]] for l in L if l.startswith("E ")), None)
    return dict(rc=r.returncode, trace=tr, traffic=T, l1_hash=Lh, end=E, sha=hashlib.sha256(r.stdout.encode()).hexdigest()[:16])


def compare(hw, cfg, descs, exe=None):
    """-> (passed, row). Identical trace, identical traffic statistics, L1 image = model = functional reference, every legal descriptor complete."""
    h, c = dict(M.HW, **hw), dict(M.CFG, **cfg)
    m = M.run(hw, cfg, descs)
    r = rtl(exe or build(hw), hw, cfg, descs)
    ref = M.fnv(M.expected_l1(descs, h, c["l1top"]))
    same = r["trace"] == m["trace"]
    tsame = r["traffic"] == [x for t in m["traffic"] for x in t]
    ok = r["rc"] == 0 and same and tsame and r["l1_hash"] == m["l1_hash"] == ref and r["end"] == [m["cycles"], m["done"], m["refused"], int(m["finished"])] and m["finished"]
    row = dict(trace_identical=same, traffic_identical=tsame, l1_rtl_is_reference=r["l1_hash"] == ref, l1_model_is_reference=m["l1_hash"] == ref, cycles_rtl=r["end"][0] if r["end"] else None, cycles_model=m["cycles"],
               completed=m["done"], refused=m["refused"], finished=m["finished"], words=m["words"], dropped_responses=sum(1 for t in m["trace"] if t[5] & 64), passed=ok, trace_sha256=r["sha"])
    if not ok and not same:
        k = next((i for i, (a, b) in enumerate(zip(r["trace"], m["trace"])) if a != b), min(len(r["trace"]), len(m["trace"])))
        row["first_difference"] = dict(index=k, rtl=r["trace"][k] if k < len(r["trace"]) else None, model=m["trace"][k] if k < len(m["trace"]) else None)
    return ok, row


def hardware(quick=False):
    """the hardware points of the unit check: both issue organisations around a centre, one factor at a time, and the four policies"""
    P = []
    for iss in (0, 1):
        base = dict(ISS=iss)
        P += [dict(base, RPOL=p, RBND=4) for p in range(4)]
        if quick:
            continue
        P += [dict(base, RLAT=2, RPOL=3), dict(base, RLAT=4, RPOL=1), dict(base, NB=8, DEPTH=32, RPOL=3), dict(base, MAP=1, RPOL=2), dict(base, NLO=2, NO=2, ORW=8, RPOL=3), dict(base, NLO=1, NO=1, ORW=4, RPOL=1),
              dict(base, ORW=8, RPOL=3), dict(base, ORW=32, RPOL=0, RLAT=2), dict(base, EGQ=16, RPOL=3), dict(base, EGQ=8, ORW=8, RPOL=1, RLAT=2), dict(base, WB=64, NB=8, DEPTH=16, RPOL=3), dict(base, NO=2, EGQ=8, RPOL=2),
              dict(base, DQ=1, CQ=2, RPOL=3), dict(base, NL=2, NB=8, DEPTH=32, RPOL=0)]
        P += [dict(base, ASEL=0, RPOL=3), dict(base, ASEL=0, RPOL=1, NLO=2, NO=2, ORW=8, RLAT=2)]      # the issue logic in the form of l0_dma.v: the same function
        if iss:
            P += [dict(base, ORW=4, RPOL=3), dict(base, ORW=12, RPOL=1), dict(base, ORW=64, NO=4, RPOL=3, RLAT=4)]
    return P


def stimuli(h, seed=7):
    """name -> (cfg, descriptors). The same list for every hardware point (scaled to its memory)."""
    g = SplitMix64(seed)
    N, NBK, WB = h["NB"] * h["DEPTH"], h["NB"], h["WB"]
    lg = NBK.bit_length() - 1
    r = lambda n: g.u32() % n
    D = lambda i, base, words, nb=0, last=0, glg=lg, g0=0, l1=None: dict(id=i, nb=nb, base=base, words=words, last=last, glg=glg, g0=g0, l1=(i * 512 if l1 is None else l1))
    half = N // 2
    mat = dict(t0_en=1, t0_nw=min(h["NL"], 3), t0_gap=0, t0_base=half, t0_span=half // 2, t0_stride=3)
    vec = dict(t1_en=1, t1_nw=2, t1_gap=2, t1_base=half + half // 2, t1_span=half // 2, t1_stride=2)
    S = {}
    S["one_long"] = (dict(l1top=8192), [D(1, 0, min(half, 96))])
    S["short_and_long"] = (dict(l1top=8192), [D(1, 0, 1), D(2, 8, 2, last=max(1, WB // 2)), D(3, 16, 37), D(4, 64, 3), D(5, 72, 1, last=1), D(6, 80, 20)])
    S["matrix_traffic"] = (dict(mat, l1top=8192), [D(1, 0, 64), D(2, 64, 40)])
    S["matrix_and_vector_traffic"] = (dict(mat, **vec, l1top=8192), [D(1, 0, 64), D(2, 64, 40)])
    S["same_banks_as_matrix"] = (dict(mat, t0_base=0, t0_span=NBK, t0_stride=0, t0_nw=min(h["NL"], 2), l1top=8192), [D(1, 0, 48)])
    S["one_bank_region"] = (dict(mat, l1top=8192), [D(1, 0, 16, glg=0, g0=NBK - 1), D(2, 0, 12, glg=max(0, lg - 1), g0=0)])
    S["narrow_link"] = (dict(vec, ew=1, l1top=8192), [D(1, 0, 40)])
    S["slow_commit"] = (dict(wlat=16, klat=8, cw=1, wfifo=6, l1top=8192), [D(1, 0, 30), D(2, 32, 30)])
    S["l1_latency_32"] = (dict(mat, wlat=32, klat=32, wmax=2, l1top=8192), [D(i + 1, 8 * i, 7) for i in range(8)])
    S["outstanding_limit_1"] = (dict(wmax=1, wlat=4, l1top=8192), [D(i + 1, 4 * i, 3) for i in range(10)])
    S["destination_window"] = (dict(mat, eon=3, eper=11, l1top=8192), [D(1, 0, 72)])
    S["destination_random"] = (dict(mat, **vec, ethr=140, eseed=0x1234567 + seed, l1top=8192), [D(1, 0, 50), D(2, 50, 22, last=min(WB, 3))])
    S["long_destination_stall"] = (dict(mat, estall_at=20, estall_len=300, l1top=8192), [D(1, 0, 80)])
    S["refused_descriptors"] = (dict(l1top=8192), [D(1, 0, 4), D(2, 0, 0), D(3, 0, 4, glg=lg + 1), D(4, N - 2, 8), D(5, 4, 6, nb=30), D(6, 0, 3, glg=0, g0=NBK), D(7, 16, 5)])
    S["late_descriptors"] = (dict(vec, l1top=8192), [D(1, 0, 9, nb=5), D(2, 16, 9, nb=60), D(3, 32, 9, nb=61), D(4, 48, 9, nb=200)])
    S["random_mix"] = (dict(dict(mat, **vec), t0_gap=r(3), t1_gap=r(4), wlat=1 + r(8), klat=1 + r(6), ew=1 + r(h["NO"]), cw=1 + r(4), wfifo=4 + r(40), wmax=1 + r(4), ethr=r(120), eseed=g.u32(), l1top=8192),
                       [D(i + 1, r(half - 24), 1 + r(23), nb=r(40) * (i % 3 == 0), last=r(WB + 1) if i % 2 else 0) for i in range(12)])
    S["finite_traffic_after_dma"] = (dict(mat, t0_beats=120, l1top=8192), [D(1, 0, 16)])
    return S


def main():
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else None
    quick = "--quick" in sys.argv
    rows, bad = [], 0
    for hw in hardware(quick):
        h = dict(M.HW, **hw)
        exe = build(hw)
        for name, (cfg, descs) in stimuli(h).items():
            ok, row = compare(hw, cfg, descs, exe)
            bad += not ok
            rows.append(dict(hardware={k: v for k, v in h.items()}, stimulus=name, **row))
            if not ok:
                print("DIFFERS", hw, name, {k: v for k, v in row.items() if k != "trace_sha256"})
    print(f"{len(rows)} unit runs ({len(hardware(quick))} hardware points): {len(rows) - bad} identical to the cycle model with the reference L1 image, {bad} not")
    if out:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        json.dump(dict(evidence="RTL-SIMULATED against the cycle model and the functional reference of the L1 image", runs=len(rows), passed=len(rows) - bad, hardware_points=len(hardware(quick)), rows=rows), open(out, "w"), indent=0)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
