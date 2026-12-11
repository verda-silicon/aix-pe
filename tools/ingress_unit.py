#!/usr/bin/env python3
"""Unit check of the ingress organisations: RTL (rtl/dma/l0_ingress_sel.v under sim/cpp/ing_sim.cpp) against the cycle-exact reference
models (model/reference/ingress_models.py): `make pe1_2` step `unit`, tests/protocol/test_ingress_orgs.py.

    python3 tools/ingress_unit.py [--out results/pe1_2/unit.json]

Per organisation, geometry and stimulus: the per-cycle trace (offered, taken, presented, taken by the reader, level, room) of the RTL must
equal the model's; the bench checks every word's value against its position in the stream. Identical word sequences, availability
schedules and downstream service for every organisation; each organisation's own backpressure decides when it accepts.
"""
import hashlib, json, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
from fwd_stimulus import SplitMix64  # noqa: E402
from model.reference import ingress_models as IM  # noqa: E402

BUILD = os.environ.get("PE_BUILD") or os.path.join(ROOT, "build")
SRC = ["rtl/dma/l0_ingress_sel.v", "rtl/dma/l0_ingress.v", "rtl/dma/l0_ingress_lanes.v", "rtl/dma/l0_ingress_framed.v"]


def build(org, QW, NI, NO, WB):
    d = os.path.join(BUILD, "ing_unit", f"o{org}_q{QW}_i{NI}_o{NO}_w{WB}")
    exe = os.path.join(d, "ing_sim")
    stamp = os.path.join(d, "stamp")
    newest = max(os.path.getmtime(os.path.join(ROOT, s)) for s in SRC + ["sim/cpp/ing_sim.cpp"])
    if os.path.exists(exe) and os.path.exists(stamp) and os.path.getmtime(stamp) >= newest:
        return exe
    os.makedirs(d, exist_ok=True)
    cmd = ["verilator", "--cc", "--exe", "--build", "-j", "4", "-Wno-fatal", "-Wno-WIDTH", "-Wno-UNOPTFLAT", "-Wno-UNUSED", "-Wno-MULTIDRIVEN", "-Wno-BLKSEQ", "--top-module", "l0_ingress_sel", f"-GORG={org}", f"-GQW={QW}", f"-GNI={NI}", f"-GNO={NO}",
           f"-GWB={WB}", "--Mdir", d, "-CFLAGS", f"-std=c++17 -I{ROOT}/sim/include -DP_WB={WB} -DP_NI={NI} -DP_NO={NO}"] + [os.path.join(ROOT, x) for x in SRC + ["sim/cpp/ing_sim.cpp"]] + ["-o", "ing_sim"]      # absolute: the build directory may lie outside the checkout
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stdout[-1500:] + r.stderr[-1500:])
    open(stamp, "w").write(" ".join(cmd))
    return exe


def stimuli(NI, NO):
    """name -> (offers, service, pw). Explicit generator state; the same for every organisation."""
    g = SplitMix64(12)
    rnd = lambda m, n: [g.u32() % (m + 1) for _ in range(n)]
    S = dict(full_rate=([NI], [NO], NI), reader_stalls=([NI], [NO, NO, 1, 0, NO, 2], NI), random_both=(rnd(NI, 97), rnd(NO, 89), NI), long_stall=([NI], [NO] * 20 + [0] * 60 + [NO] * 20, NI),
             gated_sender=([NI] * 6 + [0] * 10, [NO, NO - 1 if NO > 1 else 1], NI), one_word_reader=([NI], [1], NI), trickle_sender=([1, 0, 0], [NO], NI), random_reader_slow=(rnd(NI, 61), [x % 2 for x in rnd(3, 53)] + [NO], NI))
    for pw in sorted({1, max(1, NI // 2)} - {NI}):
        S[f"width_{pw}_reader_stalls"] = ([NI], [NO, NO, 1, 0, NO, 2], pw)
        S[f"width_{pw}_random"] = (rnd(NI, 71), rnd(NO, 67), pw)
    return S


GEOM = [(16, 4, 4, 8), (8, 4, 4, 8), (32, 4, 4, 2), (16, 4, 4, 64), (16, 2, 4, 8), (8, 4, 2, 8)]      # (QW, NI, NO, WB)


def main():
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else None
    rows, bad = [], 0
    for QW, NI, NO, WB in GEOM:
        for org in range(5):
            if org in (2, 3) and QW % max(NI, NO):
                continue
            G = IM.frame_size(org, NI)
            if G and (NO > 2 * G or QW % G):      # a framed organisation presents at most two frames per cycle
                continue
            exe = build(org, QW, NI, NO, WB)
            for name, (off, srv, pw) in stimuli(NI, NO).items():
                n = 600
                m = IM.run(org, QW, NI, NO, off, srv, pw, words=n)
                r = subprocess.run([exe, str(n), str(pw), ",".join(map(str, off)), ",".join(map(str, srv))], capture_output=True, text=True)
                L = r.stdout.strip().splitlines()
                tr = [tuple(int(x) for x in l.split()[:5]) for l in L[:-1]]
                end = L[-1].split()
                ok = r.returncode == 0 and tr == m["trace"] and end[3] == "0" and m["complete"]
                bad += not ok
                rows.append(dict(organisation=IM.ORGS[org], QW=QW, NI=NI, NO=NO, WB=WB, stimulus=name, link_width=pw, words=n, cycles_rtl=len(tr), cycles_model=m["cycles"], trace_identical=tr == m["trace"], data_errors=int(end[3]), passed=ok,
                                 trace_sha256=hashlib.sha256(r.stdout.encode()).hexdigest()[:16]))
                if not ok:
                    k = next((i for i, (a, b) in enumerate(zip(tr, m["trace"])) if a != b), None)
                    print("DIFFERS", IM.ORGS[org], QW, NI, NO, WB, name, "first difference at cycle", k, tr[k] if k is not None and k < len(tr) else None, m["trace"][k] if k is not None else None, end)
    print(f"{len(rows)} unit runs (5 organisations, {len(GEOM)} geometries): {len(rows) - bad} identical to the reference model with correct data, {bad} not")
    if out:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        json.dump(dict(evidence="RTL-SIMULATED against the cycle-exact reference model", runs=len(rows), passed=len(rows) - bad, rows=rows), open(out, "w"), indent=0)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
