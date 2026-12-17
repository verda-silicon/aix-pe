"""PE-2 P3 (docs/105 items 6, 10; docs/106 section 8): the bounded MODEL-ONLY design-space exploration with the cycle model pe2-m0. Called by tools/pe2_model.py.

    python3 tools/pe2_model.py dse-list       the configurations, by study (written before they are run)      -> dse_plan.json
    python3 tools/pe2_model.py dse-run        run the plan (each DISTINCT configuration once; ledger_dse.jsonl) -> dse.csv

Every result here is a MODEL result. A configuration whose every option is the reference mode's inside a validated domain is COMPONENT-CORRELATED at best;
anything with another context count, a lookahead, a K-block mechanism or K-block products is MODEL-ONLY (no RTL has the behaviour). No area, no timing.
"""
import csv, hashlib, json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
RES = os.path.join(ROOT, "results", "pe2")
LIMIT = 512
STEADY = "256 steady"


def kspec(kb, products=6, ktotal=512):
    n = products * (ktotal // kb)
    return dict(R=64, C=64, klass="kblk", held_out=False, what=f"64x64 PE-2 K-block base: {n} FULL tiles of 64 x {kb} x 64, every operand new (K-blocks of products of inner dimension {ktotal}, {products} products)",
                spec=dict(seed=6400 + kb, kind="gauss", segs=[dict(full=1, parts={"0": [dict(count=n, m=64, k=kb, n=64, res="fresh", arr=0)]})]))


BASES = {"kx64_stream": {}, "kx64_result_heavy": {}, "rv_ii_layered_g36_m4": {}, "h264_07_weight": {}, "kx16_stream": {},
         "p2k64_kb128": dict(spec=kspec(128)), "p2k64_kb64": dict(spec=kspec(64)), "p2k64_kb32": dict(spec=kspec(32))}


def prepare():
    """the planned workload and the flat workload of every DSE base (planning in the snapshot; no simulation)"""
    import pe2_run as R
    out = {}
    for b, kw in BASES.items():
        r = R.child("plan", dict(id=f"dse__{b}", base=b, depth=1024, ext=STEADY, hw={}, opt=dict(xlat=0, xshared=0), **kw))
        assert r.get("run") == "planned", (b, r.get("errors"))
        out[b] = dict(workload=r["workload"], flat=r["flat"], sha=r["workload_sha256"], tiles=r["tiles"])
    json.dump(out, open(os.path.join(RES, "dse_bases.json"), "w"), indent=1)
    return out


def kblk_workload(base, group):
    """the base with consecutive tiles grouped into products of `group` K-blocks and ONLY THE FINAL result of a product read out and exported: the flat workload
    without the read-outs of the non-final blocks, planned again with the pinned planner's code (model/planner, unchanged)"""
    import workload as WL, pe1_5e as PE
    from model.planner import plan as PL, arena as AR, regions as RG
    from model.pe2 import cycle as P2
    B = json.load(open(os.path.join(RES, "dse_bases.json")))[base]
    fw = WL.load(B["flat"]); kpos = P2.products(fw, group)
    final = {t["id"] for t in fw["tiles"] if t["id"] not in kpos or kpos[t["id"]][0] == kpos[t["id"]][1] - 1}
    eg = [dict(e) for e in fw["egress"] if e["after_tile"] in final]
    for i, e in enumerate(eg):
        e["id"] = i
    fw["egress"] = eg
    pl = AR.make_plan(fw, PE.ARENA)
    w = PL.apply(fw, pl, dict(words_per_cycle=4, on=0, period=0, name=STEADY), name=f"{base}__g{group}")
    RG.annotate(w, pl)
    w["hardware"] = dict(WL.load(B["workload"])["hardware"])
    return w, kpos


def configs():
    """the studies (docs/106 section 8): one factor at a time around the candidate, then the interactions the analytical screening names. No Cartesian product."""
    C = []

    def add(study, base, **k):
        c = dict(base=base, group=1, kacc="export", nctx=2, lookahead=0, hw={}, xlat=0)
        c.update(k); C.append((study, c))
    M = ("kx64_stream", "kx64_result_heavy", "rv_ii_layered_g36_m4", "h264_07_weight", "kx16_stream")
    for b in M:                                   # S1 operand-context count; S2 tile-sequencing policy
        for lat in (0, 128):
            for n in (1, 2, 3, 4):
                add("S1 context count", b, nctx=n, xlat=lat)
            for la in (1, 2, 4):
                add("S2 sequencing policy", b, lookahead=la, xlat=lat)
    for b in ("kx64_stream", "rv_ii_layered_g36_m4"):      # S3 outstanding operations of the external service, and credits, against latency
        for lat in (0, 128, 512):
            for f in (1, 2, 4, 8):
                for cr in (2, 4, 8, 16):
                    add("S3 in-flight and credits", b, hw=dict(SAFW=f, SAFR=f, SACR=cr), xlat=lat)
    for b in ("kx64_stream", "kx64_result_heavy"):          # S4 L1 outstanding requests and read latency, both bank organisations
        for tp in (1, 0):
            for q in (2, 4, 8):
                for rl in (1, 2, 4):
                    add("S4 L1 requests and read latency", b, hw=dict(L1RQ=q, L1WQ=q, L1RLAT=rl, L1TP=tp))
    for kb in (128, 64, 32):                                 # S5 K-block size and accumulator residency: products of K = 512, and of K = 128 against the single job
        for lat in (0, 128):
            for mode in ("export", "b32", "resident", "spill"):
                add("S5 K-blocks, K = 512", f"p2k64_kb{kb}", group=512 // kb, kacc=mode, xlat=lat)
                if kb < 128:
                    add("S5 K-blocks, K = 128", f"p2k64_kb{kb}", group=128 // kb, kacc=mode, xlat=lat)
            add("S5 K-blocks, K = 128", "p2k64_kb128", group=1, kacc="export", xlat=lat) if kb == 128 else None
    for b in ("kx64_stream", "rv_ii_layered_g36_m4"):      # S6 interactions: contexts with lookahead; resident accumulation with contexts
        for n in (1, 2, 3, 4):
            for la in (1, 2, 4):
                add("S6 contexts x policy", b, nctx=n, lookahead=la, xlat=128)
    for n in (1, 2, 3):
        for mode in ("resident", "spill"):
            add("S6 residency x contexts", "p2k64_kb128", group=4, kacc=mode, nctx=n, xlat=128)
    return C


def key(c):
    return hashlib.sha256(json.dumps(c, sort_keys=True).encode()).hexdigest()[:16]


def run_one(c):
    import workload as WL, pe2_model as PM
    from model.pe2 import cycle as P2
    B = json.load(open(os.path.join(RES, "dse_bases.json")))[c["base"]]
    if c["group"] > 1 and c["kacc"] != "export":
        w, kpos = kblk_workload(c["base"], c["group"])
    else:
        w = WL.load(B["workload"]); kpos = P2.products(w, c["group"]) if c["group"] > 1 else {}
    hw = dict(w["hardware"]); hw.update(c["hw"]); w["hardware"] = hw
    r = P2.run(w, hw, dict(xlat=c["xlat"], xshared=0), dict(width=4), PM.kl(), nctx=c["nctx"], lookahead=c["lookahead"], kacc=c["kacc"], kpos=kpos)
    WB = hw["L0WB"]; wait = r["wait_by_class"]
    ctx_bytes = c["nctx"] * (hw["R"] * hw["KMAX"] * 2 + 2 * hw["KMAX"] * hw["C"] * 2)
    products = max(1, len({t for t, (i, s) in kpos.items() if i == 0}) + sum(1 for t in w["tiles"] if t["id"] not in kpos)) if kpos else len(w["tiles"])
    cls = "MODEL-ONLY" if (c["nctx"] != 2 or c["lookahead"] or c["group"] > 1 or c["kacc"] != "export") else "COMPONENT-CORRELATED"
    return dict(key=key(c), **{k: (json.dumps(v, sort_keys=True) if isinstance(v, dict) else v) for k, v in c.items()}, prediction_class=cls, finished=r["finished"], cycles=r["total_cycles"], useful_macs=r["useful_macs"],
                utilisation=round(r["matrix_utilisation"] or 0, 5), matrix_wait_cycles=r["matrix_wait_cycles"], binding_wait=max(wait, key=wait.get) if r["matrix_wait_cycles"] else "none",
                **{"wait_" + k: v for k, v in wait.items() if v}, dma_in_bytes=r["dma_in_words"] * WB, dma_out_bytes=r["dma_out_words"] * WB, ext_refilled_bytes=r["ext_words_refilled"] * WB, ext_drained_bytes=r["ext_words_drained"] * WB,
                l1_live_words_max=r["live_words_max"], operand_context_bytes=ctx_bytes, overtakes=r["pe2"]["overtakes"], products=products, tiles=len(w["tiles"]))


def dse_list():
    C = configs(); seen = {}; plan = []
    for study, c in C:
        k = key(c)
        plan.append(dict(study=study, key=k, config=c, duplicate_of_an_earlier_study=k in seen)); seen.setdefault(k, study)
    assert len(seen) <= LIMIT, len(seen)
    json.dump(dict(what="the model-only DSE plan (docs/106 section 8), written before its runs", limit=LIMIT, listed=len(plan), distinct=len(seen), plan=plan), open(os.path.join(RES, "dse_plan.json"), "w"), indent=1)
    print(len(plan), "listed,", len(seen), "distinct, limit", LIMIT)
    return 0


def dse_run(jobs=8):
    from multiprocessing import Pool
    plan = json.load(open(os.path.join(RES, "dse_plan.json")))["plan"]
    todo = {}
    for p in plan:
        todo.setdefault(p["key"], p["config"])
    lp = os.path.join(RES, "ledger_dse.jsonl"); done = {json.loads(l)["key"] for l in open(lp)} if os.path.exists(lp) else set()
    new = [(k, c) for k, c in todo.items() if k not in done]
    assert len(done) + len(new) <= LIMIT
    with open(lp, "a") as f:
        for k, c in new:
            f.write(json.dumps(dict(key=k, config=c)) + "\n")
    with Pool(jobs) as pool:
        rows = pool.map(run_one, [c for _, c in new])
    out = os.path.join(RES, "dse.csv"); old = list(csv.DictReader(open(out))) if os.path.exists(out) else []
    rows = old + rows; keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    w = csv.DictWriter(open(out, "w", newline=""), fieldnames=keys, restval=""); w.writeheader(); w.writerows(rows)
    print(len(new), "configurations run;", len(rows), "in dse.csv")
    return 0


def main(a):
    if a[0] == "dse-prepare":
        prepare(); return 0
    if a[0] == "dse-list":
        return dse_list()
    if a[0] == "dse-run":
        return dse_run()
    raise SystemExit("unknown command")
