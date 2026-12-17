#!/usr/bin/env python3
"""PE-2 P2 (docs/105 item 9): the analytical model pe2-a0 (model/pe2/analytical.py) on the records and on the class definitions. ANALYTICAL; no simulation.

    python3 tools/pe2_analytical.py bounds      the five limits of every RTL record of this stage (baseline, D, H where run): bound <= measured?   -> analytical_bounds.csv
    python3 tools/pe2_analytical.py tables      scaling across 8 to 128, K-block accumulation, latency-hiding requirements                          -> analytical_tables.json
"""
import csv, glob, json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
RES = os.path.join(ROOT, "results", "pe2")
PIN = os.path.join(ROOT, "build", "pin_pe1_5")


def bounds():
    import workload as WL, pe1_5c as C
    from model.pe2 import analytical as A
    from model.cycle import sched as SC
    rows = []

    def one(kind, i, path, cycles, ext, opt, scale, klass=""):
        w = WL.load(path); hw = w["hardware"]; e = C.EXT[ext]
        x = SC.Ext(width=e["width"], on=e.get("on", 0), period=e.get("period", 0), latency=opt.get("xlat", 0), shared=bool(opt.get("xshared", 0)))
        L = A.limits(w, x, latency=opt.get("xlat", 0), in_flight=hw.get("SAFW", 2), credits=hw.get("SACR", 4))
        rows.append(dict(kind=kind, id=i, scale=scale, klass=klass, external=ext, latency=opt.get("xlat", 0), rtl_cycles=cycles, lower_bound=L["lower"], bound_holds=L["lower"] <= cycles, bound_over_measured=round(L["lower"] / cycles, 4),
                         binding_term=L["binding_term"], binding_limit=L["binding_limit"], **{"term_" + k: v for k, v in L["terms"].items()}, refill_to_capacity=L["storage"]["refill_to_capacity"],
                         useful_macs=L["useful_macs"], utilisation_measured=round(L["useful_macs"] / (L["peak_macs_per_cycle"] * cycles), 4), utilisation_at_bound=round(L["useful_macs"] / (L["peak_macs_per_cycle"] * L["lower"]), 4)))
    man = json.load(open(os.path.join(PIN, "results", "pe1_5f2", "run_manifest.json"))); by = {x["id"]: x for l in man["lists"].values() for x in l}
    for b in json.load(open(os.path.join(RES, "baseline.json")))["rows"]:
        p = os.path.join(PIN, "build", "pe1_5", "workloads_d", b["id"] + ".json")
        if b["id"] in by and os.path.exists(p):
            one("E (existing record, reproduced)", b["id"], p, b["cycles"], by[b["id"]]["ext"], by[b["id"]]["opt"], 64)
    for which, kind in (("D", "D (development)"), ("H", "H (holdout)")):
        mp = os.path.join(RES, f"manifest_{which}.json")
        for x in (json.load(open(mp))["rows"] if os.path.exists(mp) else []):
            p = os.path.join(RES, "raw", x["id"] + ".json")
            if os.path.exists(p):
                r = json.load(open(p))["result"]; one(kind, x["id"], r["workload"], r["cycles"], x["ext"], x["opt"], x["scale"], x["klass"])
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    w = csv.DictWriter(open(os.path.join(RES, "analytical_bounds.csv"), "w", newline=""), fieldnames=keys, restval=""); w.writeheader(); w.writerows(rows)
    bad = [r["id"] for r in rows if not r["bound_holds"]]
    print(len(rows), "records; bound above the measured cycles on:", bad or "none")
    import collections
    print(collections.Counter((r["scale"], r["binding_limit"]) for r in rows))
    return 1 if bad else 0


def tables():
    from model.pe2 import analytical as A
    T = dict(version=A.VERSION, what="closed forms on class definitions; ANALYTICAL; 128 x 128 is EXPLORATORY: no RTL configuration of that size exists (the configuration schema ends at 64) and KMAX = 128 caps one job's k",
             assumptions=dict(element_bytes=A.ELEMENT_BYTES, result_bytes=A.RESULT_BYTES, accumulator_bytes_when_spilled=A.ACC_BYTES, organisation="8 banks of s-byte words, 4 lanes, links of 4 words per cycle, external 4 words per cycle, L1 of 1024 words per bank (what the generator and the candidate give each scale)"))
    T["scaling"] = [A.scale_point(s, kl, latency=lat) for s in (8, 16, 32, 64, 128) for kl in ("stream", "weight", "result") for lat in (0, 128)]
    T["k_blocks"] = [dict(size=s, k_total=K, k_block=kb, mode=mode, **A.kacc(s, s, K, kb, mode)) for s in (16, 64) for K in (128, 256, 512, 1024) for kb in (32, 64, 128) if kb < K or mode == "single"
                     for mode in (("single",) if False else ("export", "b32", "resident", "spill"))]
    T["k_blocks"] += [dict(size=s, k_total=128, k_block=128, mode="single", **A.kacc(s, s, 128, 128, "single")) for s in (16, 64)]
    T["latency_hiding"] = [dict(size=s, latency=lat, **A.scale_point(s, "stream", latency=lat)["latency_hiding"]) for s in (8, 16, 32, 64, 128) for lat in (32, 64, 128, 256, 512)]
    json.dump(T, open(os.path.join(RES, "analytical_tables.json"), "w"), indent=1)
    print("scaling", len(T["scaling"]), "k_blocks", len(T["k_blocks"]), "latency_hiding", len(T["latency_hiding"]))
    return 0


if __name__ == "__main__":
    sys.exit(dict(bounds=bounds, tables=tables)[sys.argv[1]]())
