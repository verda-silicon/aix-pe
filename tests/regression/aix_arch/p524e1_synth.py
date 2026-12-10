#!/usr/bin/env python3
"""Phase 5.2.4e.1: incremental Yosys cell counts of the write arbitration and the ingress buffer (docs/59).

    python3 tb/p524e1_synth.py     -> results/phase5_2_4e_1/synth.json, synthesis_summary.csv      (needs yosys on PATH)

Flow and gate-equivalent weights are those of rtl_est/synth.py. Evidence class: SYNTHESIZED to a generic gate library:
no cell library, no SRAM macro, no wires, no timing. What is counted:
  - rtl/l0/l0_warb.v, one bank's write arbiter: three and four clients, without and with a wait bound, 8-bit and 5-bit ages;
  - rtl/l0/l0_banked.v with a read client of five lanes, a second read client and three write clients of four lanes
    (result writer, DMA, vector unit), four and eight banks: the phase-5.2.4e arbitration (WARB = 0), priority levels
    (WARB = 4), priority levels with a bound; the banks' storage (a depth of four words here) is subtracted;
  - rtl/l0/l0_ingress.v control: pointers, counters, the input and output selection, at 16 words of storage (the storage
    of a real buffer is a memory and is reported in bits);
  - rtl/l0/l0_vsyn.v with the criticality bit is not re-synthesized: the bit adds a flip-flop per queue entry and one more.
Results already in synth.json are kept; delete the file to redo all.
"""
from __future__ import annotations

import csv, json, math, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "rtl_est"))
import synth as S  # noqa: E402

OUT = os.path.join(ROOT, "results", "phase5_2_4e_1")
L0 = [os.path.join(ROOT, "rtl", "l0", f) for f in ("l0_banked.v", "l0_bank.v", "l0_warb.v")]
lg = lambda x: max(1, math.ceil(math.log2(x)))
ARB = {"c3": dict(NWC=3, WBND=0, AGW=8), "c3_b16": dict(NWC=3, WBND=16, AGW=8), "c3_b16_a5": dict(NWC=3, WBND=16, AGW=5), "c4": dict(NWC=4, WBND=0, AGW=8), "c4_b16": dict(NWC=4, WBND=16, AGW=8), "c4_b16_a5": dict(NWC=4, WBND=16, AGW=5)}
BANKED = {f"b{nb}x64_{k}": (nb, kw, f"{nb} x 64 1R1W, two read clients, three write clients: {d}") for nb in (4, 8)
          for k, kw, d in (("w0", dict(WARB=0), "result writer, DMA, vector unit in client order (phase 5.2.4e)"), ("rr", dict(WARB=1), "round robin"), ("fa", dict(WARB=3), "FIFO-aware round robin"),
                           ("w2", dict(WARB=4, WBND=0), "priority levels (W1, W2)"), ("w3", dict(WARB=4, WBND=16), "priority levels with a wait bound of 16 (W3)"))}
ING = {"q16_i4": dict(QW=16, NI=4, NO=4), "q16_i1": dict(QW=16, NI=1, NO=4), "q16_i16": dict(QW=16, NI=16, NO=4), "q64_i4": dict(QW=64, NI=4, NO=4)}


def main():
    ver = subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.strip()
    path = os.path.join(OUT, "synth.json")
    old = json.load(open(path)) if os.path.exists(path) else {}
    out = dict(tool=ver, evidence="SYNTHESIZED (generic gates; no cell library, no SRAM macro, no wires, no timing)", method="rtl_est/synth.py run(): yosys synth; abc -g NAND", arbiter={}, banked={}, ingress={})
    keep = lambda sec, k: old.get("tool") == ver and old.get(sec, {}).get(k, {}).get("ge_high") is not None

    def save():
        os.makedirs(OUT, exist_ok=True)
        json.dump(out, open(path, "w"), indent=1)

    for k, par in ARB.items():
        if keep("arbiter", k):
            out["arbiter"][k] = old["arbiter"][k]; continue
        r = S.run(f"l0_warb_{k}", "l0_warb", [L0[2]], dict(par, PW=2), timeout=1800)
        r.update(description=f"one bank's write arbiter: {par['NWC']} clients, " + (f"wait bound {par['WBND']}" if par["WBND"] else "no bound") + f", {par['AGW']}-bit ages", clients=par["NWC"], wait_bound=par["WBND"], age_bits=par["NWC"] * par["AGW"])
        out["arbiter"][k] = r; save()
        print("arbiter", k, {x: r.get(x) for x in ("nand2", "ff", "ge_low", "ge_high", "error")}, flush=True)
    for k, (nb, kw, desc) in BANKED.items():
        if keep("banked", k):
            out["banked"][k] = old["banked"][k]; continue
        depth = 4
        par = dict(NB=nb, WB=64, DEPTH=depth, AWD=lg(nb * depth), RLAT=1, TP=1, MAP=0, NRC=2, NL=5, TGW=3, MASKG=1, RDW=0, ARB=0, ACC=1, FIXED=0, NWC=3, NWL=4, WARB=kw["WARB"], WFIX=0, RARB=0, WBND=kw.get("WBND", 0))
        r = S.run(f"l0_banked_{k}", "l0_banked", L0, par, timeout=7200)
        if "ff" in r:
            stor = nb * depth * 64 * 8
            r.update(storage_bits_subtracted=stor, ff_without_storage=r["ff"] - stor, ge_high_without_storage=round(r["ge_high"] - 5.5 * stor), ge_low_without_storage=round(r["ge_low"] - 4.5 * stor))
        r.update(description=desc, banks=nb, write_clients=3, write_lanes=12, read_clients=2, read_lanes=10)
        out["banked"][k] = r; save()
        print("banked", k, {x: r.get(x) for x in ("nand2", "ff", "ff_without_storage", "ge_low_without_storage", "ge_high_without_storage", "error")}, flush=True)
    for k, par in ING.items():
        if keep("ingress", k):
            out["ingress"][k] = old["ingress"][k]; continue
        r = S.run(f"l0_ingress_{k}", "l0_ingress", [os.path.join(ROOT, "rtl", "l0", "l0_ingress.v")], dict(par, WB=64), timeout=7200)
        if "ff" in r:
            stor = par["QW"] * 64 * 8
            r.update(storage_bits_subtracted=stor, ff_without_storage=r["ff"] - stor, ge_high_without_storage=round(r["ge_high"] - 5.5 * stor), ge_low_without_storage=round(r["ge_low"] - 4.5 * stor))
        r.update(description=f"ingress buffer of {par['QW']} words of 64 bytes, input port of {par['NI']} word(s) per cycle ({par['NI'] * 64} B/cycle), output of {par['NO']}", words=par["QW"], input_words_per_cycle=par["NI"],
                 interface_bits=par["NI"] * 512)
        out["ingress"][k] = r; save()
        print("ingress", k, {x: r.get(x) for x in ("nand2", "ff", "ff_without_storage", "ge_low_without_storage", "ge_high_without_storage", "error")}, flush=True)
    save()
    with open(os.path.join(OUT, "synthesis_summary.csv"), "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["block", "variant", "description", "nand2", "flip_flops", "ge_low", "ge_high", "storage_bits_subtracted", "ge_low_without_storage", "ge_high_without_storage", "evidence"])
        for sec in ("arbiter", "banked", "ingress"):
            for k, r in out[sec].items():
                w.writerow([sec, k, r.get("description"), r.get("nand2"), r.get("ff"), r.get("ge_low"), r.get("ge_high"), r.get("storage_bits_subtracted", 0), r.get("ge_low_without_storage", r.get("ge_low")),
                            r.get("ge_high_without_storage", r.get("ge_high")), "SYNTHESIZED" if "ge_high" in r else str(r.get("error"))])
    return 0


if __name__ == "__main__":
    sys.exit(main())
