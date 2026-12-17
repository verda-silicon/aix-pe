#!/usr/bin/env python3
"""PE-2 P4.1 Study B (long products) and Study C (head-of-line blocking): MODEL-ONLY runs of pe2-m1 (docs/118 items 8, 9; docs/119 sections 3, 4).

    python3 tools/pe2_p41_cyc.py list            the preregistered matrices         -> results/pe2_p41/cyc_plan.json
    python3 tools/pe2_p41_cyc.py prepare         plan the bases in the read-only snapshot (the pinned planner; NO simulation) -> cyc_bases.json
    python3 tools/pe2_p41_cyc.py run B|C         every configuration of the study once -> cyc_B.csv / cyc_C.csv, ledger_cyc.jsonl
    python3 tools/pe2_p41_cyc.py dev B|C '<config json>'   a development run: it is LEDGERED AND COUNTED against the study's budget

Budgets: B 96, C 64 distinct model configurations, development runs included. No RTL simulation, no formal, no synthesis.
"""
import csv, hashlib, json, os, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
RES = os.path.join(ROOT, "results", "pe2_p41")
LIMIT = dict(B=96, C=64)
STEADY = "256 steady"
PROFILE = {"2/4": dict(SAFW=2, SAFR=2, SACR=4), "4/8": dict(SAFW=4, SAFR=4, SACR=8), "8/16": dict(SAFW=8, SAFR=8, SACR=16)}
KB = (4096, 8192, 16384, 29568, 32768)


def grp(count, m, shared=0):
    return dict(count=count, m=m, k=128, n=64, res="fresh", arr=0, **({"shared": 1} if shared else {}))


def bases():
    """name -> (spec, layout). Long product: G = K / 128 blocks of 64 x 128 x 64. Short product: one job of 64 x 128 x 64. In SPLIT each is two halves of 32 rows."""
    B = {}
    for K in KB:
        g = K // 128
        B[f"lp{K}"] = (dict(seed=4100 + g, kind="gauss", segs=[dict(full=1, parts={"0": [grp(g, 64)]})]), {"0": [g]})
    for mix, (nl, kl_, ns) in dict(M1=(1, 4096, 16), M2=(1, 16384, 16), M3=(2, 4096, 32)).items():
        g = kl_ // 128; L = [g] * nl; S = [1] * ns; h = ns // 2
        full = lambda n: dict(seed=4200 + g + nl, kind="gauss", segs=[dict(full=1, parts={"0": [grp(n, 64)]})])
        split = lambda n0, n1, sh: dict(seed=4300 + g + nl, kind="gauss", segs=[dict(full=0, parts={"0": [grp(n0, 32)], "1": [grp(n1, 32, sh)]})])
        B[f"{mix}_F_LF"] = (full(g * nl + ns), {"0": L + S})                                   # FULL, long first (arrival order)
        B[f"{mix}_F_SF"] = (full(g * nl + ns), {"0": S + L})                                   # FULL, shorts first
        alt = (S[:h] + L[:1] + S[h:] + L[1:]) if nl == 1 else ([g] + S[:h] + [g] + S[h:])
        B[f"{mix}_F_ALT"] = (full(g * nl + ns), {"0": alt})                                    # FULL, shorts served at product boundaries
        B[f"{mix}_S_R1"] = (split(2 * g * nl, 2 * ns, 0), {"0": [g] * (2 * nl), "1": [1] * (2 * ns)})      # SPLIT, ONE live product in the PE: long halves one after the other in partition 0, shorts in partition 1
        B[f"{mix}_S_R2LF"] = (split(g * nl + ns, g * nl + ns, 1), {"0": L + S, "1": L + S})    # SPLIT, a live product in EACH partition (the two halves, shared B), then the shorts
        B[f"{mix}_S_R2SF"] = (split(g * nl + ns, g * nl + ns, 1), {"0": S + L, "1": S + L})
    return B


def configs():
    C = []

    def add(study, block, base, **k):
        c = dict(base=base, kacc="resident", width=4, profile="4/8", xlat=0, meta="none", hw={}, on=0, period=0)
        c.update(k); C.append((study, block, c))
    for K in KB:                                                          # B1: every product length, resident (B) against conversion per block combined in the PE (A)
        for lat in (0, 128):
            for m in ("resident", "b32"):
                add("B", "B1 product length", f"lp{K}", kacc=m, xlat=lat)
    for K in (4096, 29568, 32768):                                        # B2: hypothetical link capacities 1.25x, 1.5x, 2x
        for wd in (5, 6, 8):
            for lat in (0, 128):
                add("B", "B2 link capacity", f"lp{K}", width=wd, xlat=lat)
    for wd in (5, 6, 8):
        add("B", "B2 link capacity", "lp32768", width=wd, kacc="b32")
    for K in (4096, 32768):                                               # B3: reference metadata and operand pre-scan
        for meta in ("delivered", "sidecar", "prescan"):
            for lat in (0, 128):
                add("B", "B3 metadata", f"lp{K}", meta=meta, xlat=lat)
    for pr in ("2/4", "4/8", "8/16"):                                     # B4: external latency and concurrency profiles
        for lat in (0, 128, 512):
            add("B", "B4 latency and profiles", "lp32768", profile=pr, xlat=lat)
    for pr, lat in (("2/4", 128), ("2/4", 512), ("8/16", 128), ("8/16", 512), ("4/8", 512)):
        add("B", "B4 latency and profiles", "lp4096", profile=pr, xlat=lat)
    for lat in (0, 128):                                                  # B5: L1 arbitration and service limits; a gated external link
        add("B", "B5 L1 and service", "lp32768", hw=dict(L1TP=0), xlat=lat)
        add("B", "B5 L1 and service", "lp32768", hw=dict(L1RLAT=4), xlat=lat)
        add("B", "B5 L1 and service", "lp32768", hw=dict(L1TP=0, L1RLAT=4), xlat=lat)
        add("B", "B5 L1 and service", "lp32768", on=128, period=256, xlat=lat)
    for mix in ("M1", "M2", "M3"):                                        # C1: arrangements of long and short products
        for arr in ("F_LF", "F_SF", "F_ALT", "S_R1", "S_R2LF", "S_R2SF"):
            for lat in (0, 128):
                add("C", "C1 arrangements", f"{mix}_{arr}", xlat=lat)
    for arr in ("F_LF", "S_R1", "S_R2LF"):                                # C2: external-service contention
        for pr in ("2/4", "8/16"):
            add("C", "C2 contention", f"M1_{arr}", profile=pr, xlat=128)
    for arr in ("F_LF", "S_R1"):                                          # C3: the same mixture under architecture A's mechanism (conversion per block)
        add("C", "C3 conversion per block", f"M1_{arr}", kacc="b32")
    return C


def key(c):
    return hashlib.sha256(json.dumps(c, sort_keys=True).encode()).hexdigest()[:16]


def prepare(only=None):
    import pe2_run as R
    p = os.path.join(RES, "cyc_bases.json"); out = json.load(open(p)) if os.path.exists(p) else {}
    for b, (spec, layout) in bases().items():
        if b in out or (only and b not in only):
            continue
        t0 = time.time(); tiles = sum(sum(v) for v in layout.values())
        sp = dict(R=64, C=64, klass="p41", held_out=False, what=f"64x64 PE-2 P4.1 base {b}: {tiles} tiles of 64 or 32 x 128 x 64, every operand new", spec=spec)
        r = R.child("plan", dict(id=f"p41__{b}", base=f"p41_{b}", depth=1024, ext=STEADY, hw={}, opt=dict(xlat=0, xshared=0), spec=sp))
        ok = r.get("run") == "planned"
        out[b] = dict(workload=r.get("workload"), flat=r.get("flat"), sha=r.get("workload_sha256"), tiles=r.get("tiles"), layout=layout, planned=ok, errors=None if ok else str(r.get("errors"))[:300], seconds=round(time.time() - t0, 1))
        json.dump(out, open(p, "w"), indent=1); print(b, "planned" if ok else "FAILED", out[b]["tiles"], out[b]["seconds"], flush=True)
    return 0


def workload(base, width, on, period):
    """the base with ONLY the final result of every item read out and exported, planned again with the pinned planner's code (as tools/pe2_dse.py kblk_workload)"""
    import workload as WL, pe1_5e as PE
    from model.planner import plan as PL, arena as AR, regions as RG
    from model.pe2 import long_p41 as LP
    B = json.load(open(os.path.join(RES, "cyc_bases.json")))[base]
    fw = WL.load(B["flat"]); kpos, items = LP.layout_kpos(fw, B["layout"])
    final = {ids[-1] for _, ids in items}
    eg = [dict(e) for e in fw["egress"] if e["after_tile"] in final]
    for i, e in enumerate(eg):
        e["id"] = i
    fw["egress"] = eg
    pl = AR.make_plan(fw, PE.ARENA)
    w = PL.apply(fw, pl, dict(words_per_cycle=width, on=on, period=period, name=STEADY if not period else f"gated {on}/{period}"), name=f"{base}__p41")
    RG.annotate(w, pl)
    w["hardware"] = dict(WL.load(B["workload"])["hardware"])
    return w, kpos, items


def run_one(c):
    import numpy as np, pe2_model as PM
    from model.pe2 import long_p41 as LP
    t0 = time.time()
    w, kpos, items = workload(c["base"], c["width"], c["on"], c["period"])
    hw = dict(w["hardware"]); hw.update(PROFILE[c["profile"]]); hw.update(c["hw"]); hw = LP.link_hw(hw, c["width"]) if c["width"] != 4 else hw; w["hardware"] = hw
    r = LP.run(w, hw, PM.kl(), kpos, kacc=c["kacc"], xlat=c["xlat"], width=c["width"], on=c["on"], period=c["period"], meta=c["meta"])
    T = r["tiles_t"]; WB = hw["L0WB"]; wait = r["wait_by_class"]
    tm = {t["id"]: t for t in w["tiles"]}
    it = [dict(part=p, blocks=len(ids), start=T[ids[0]]["inj"], end=T[ids[-1]]["complete"], rows=tm[ids[0]]["m"]) for p, ids in items]
    longs = [x for x in it if x["blocks"] > 1]; shorts = [x for x in it if x["blocks"] == 1]
    sl = sorted(x["end"] for x in shorts)
    occ = sum(x["end"] - x["start"] for x in longs)
    G = sum(x["blocks"] for x in longs)
    out = dict(key=key(c), **{k: (json.dumps(v, sort_keys=True) if isinstance(v, dict) else v) for k, v in c.items()}, model=r["p41"]["version"], finished=r["finished"], cycles=r["total_cycles"],
               utilisation=round(r["matrix_utilisation"] or 0, 5), matrix_wait_cycles=r["matrix_wait_cycles"], binding_wait=max(wait, key=wait.get) if r["matrix_wait_cycles"] else "none",
               **{"wait_" + k: v for k, v in wait.items() if v}, meta_delay=r["p41"]["meta_delay"], first_injection=min(x["start"] for x in it),
               long_products=len(longs), long_blocks=G, accumulator_occupancy_cycles=occ, cycles_per_block=round(occ / G, 2) if G else "",
               long_end_max=max([x["end"] for x in longs] or [0]), shorts=len(shorts), short_end_mean=round(float(np.mean(sl)), 1) if sl else "", short_end_p50=float(np.percentile(sl, 50)) if sl else "",
               short_end_p95=float(np.percentile(sl, 95)) if sl else "", short_end_max=sl[-1] if sl else "", short_end_first=sl[0] if sl else "",
               ext_refilled_bytes=r["ext_words_refilled"] * WB, ext_drained_bytes=r["ext_words_drained"] * WB, dma_in_bytes=r["dma_in_words"] * WB, l1_live_words_max=r["live_words_max"],
               useful_macs=r["useful_macs"], seconds=round(time.time() - t0, 1))
    return out


def plan():
    seen = {}; rows = []
    for study, block, c in configs():
        k = key(c); rows.append(dict(study=study, block=block, key=k, config=c)); seen.setdefault((study, k), 1)
    n = {s: len({k for (st, k) in seen if st == s}) for s in "BC"}
    assert n["B"] <= LIMIT["B"] and n["C"] <= LIMIT["C"], n
    json.dump(dict(what="Study B and Study C: the preregistered cycle-model matrices, written before any study run", limit=LIMIT, distinct=n, bases={b: l for b, (s, l) in bases().items()}, plan=rows), open(os.path.join(RES, "cyc_plan.json"), "w"), indent=1)
    print("B", n["B"], "of", LIMIT["B"], "; C", n["C"], "of", LIMIT["C"])
    return 0


def ledger():
    p = os.path.join(RES, "ledger_cyc.jsonl")
    return p, [json.loads(l) for l in open(p)] if os.path.exists(p) else []


def execute(study, todo, kind):
    from multiprocessing import Pool
    lp, L = ledger(); used = sum(1 for e in L if e["study"] == study)
    done = {e["key"] for e in L if e["study"] == study and e["kind"] == "study"}
    new = [(k, c) for k, c in todo if not (kind == "study" and k in done)]
    assert used + len(new) <= LIMIT[study], (used, len(new))
    with open(lp, "a") as f:
        for k, c in new:
            f.write(json.dumps(dict(study=study, kind=kind, key=k, config=c)) + "\n")
    with Pool(8) as pool:
        rows = pool.map(run_one, [c for _, c in new])
    out = os.path.join(RES, f"cyc_{study}{'' if kind == 'study' else '_dev'}.csv"); old = list(csv.DictReader(open(out))) if os.path.exists(out) else []
    rows = old + rows; keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    w = csv.DictWriter(open(out, "w", newline=""), fieldnames=keys, restval=""); w.writeheader(); w.writerows(rows)
    print(len(new), "run;", len(rows), "in", os.path.basename(out))
    return rows[-len(new):] if new else []


if __name__ == "__main__":
    os.makedirs(RES, exist_ok=True); a = sys.argv[1:]
    if a[0] == "list":
        sys.exit(plan())
    if a[0] == "prepare":
        sys.exit(prepare(a[1:] or None))
    if a[0] == "run":
        P = json.load(open(os.path.join(RES, "cyc_plan.json")))["plan"]; todo = {}
        for p in P:
            if p["study"] == a[1]:
                todo.setdefault(p["key"], p["config"])
        execute(a[1], list(todo.items()), "study"); sys.exit(0)
    if a[0] == "dev":
        c = json.loads(a[2])
        for r in execute(a[1], [(key(c), c)], "dev"):
            print({k: r[k] for k in ("cycles", "utilisation", "binding_wait", "cycles_per_block", "first_injection", "short_end_mean", "seconds", "finished") if k in r})
        sys.exit(0)
