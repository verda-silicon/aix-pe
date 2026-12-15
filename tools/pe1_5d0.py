#!/usr/bin/env python3
"""PE-1.5d.0: arena feasibility study (docs/63 section 7) -> results/pe1_5d0/, docs/64. EXPLORATORY, MODEL ONLY: no RTL run, no hardware.

    python3 tools/pe1_5d0.py manifest | run | summary | report [--check]

Question: if hardware ownership is kept per ARENA with a table of 2, 4, 8 or 16 entries (docs/60 revision 2), what do the schedules of stage c lose
against the unrestricted block-level planner at the same capacity and external interface? The arena planner is model/planner/arena.py; the
block-level baselines are run again here with the same files. Workloads: the revisit set RV (18) and set K of the closure (4). The blind set H2 is
not used. The scheduling model is used as validated in docs/58; arena plans are batched refills and batched drains, the kind of plan validated there
(refill-ahead and batched-drain policies on RTL), but NO arena plan has run on RTL: that is stage f (docs/63 section 8.3).
"""
import csv, json, math, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
import workload as WL, pe1_5_wl as W5, pe1_5b as B, pe1_5c as C  # noqa: E402
from model.cycle import sched as SC  # noqa: E402
from model.planner import plan as PL, arena as AR, legality as LG  # noqa: E402

RES = os.path.join(ROOT, "results", "pe1_5d0")
EXTS = ["256 steady", "64 steady", "256, half of every 4,096"]
STREAM = {2: [(1, 1)], 4: [(3, 1), (2, 2)], 8: [(6, 2), (4, 4)], 16: [(12, 4), (8, 8)]}      # table entries -> (operand arenas, result arenas)
CACHE = {4: [(2, 1, 1)], 8: [(4, 2, 2), (5, 2, 1)], 16: [(12, 2, 2), (10, 2, 4)]}             # -> (weight-cache arenas, activation stream arenas, result arenas)
NT, NR = (1, 2, 4), (1, 4)
BLOCK = ["static", "lru", "lru_quarter"]
gm = lambda v: math.exp(sum(math.log(a) for a in v) / len(v)) if v else float("nan")
esc = lambda s: str(s).replace("|", "\\|")


def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(esc(c) for c in r) + " |" for r in rows])


def lists():
    rv = list(W5.specs("RV")); L = []
    for b in rv + B.KBASES:
        for ext in EXTS:
            for cap in (C.RTL_CAPS if b in rv else ["512 KiB"]):
                for pol in (BLOCK if b in rv else ["static"]):
                    L.append(dict(id=f"block__{b}__{cap}__{pol}__{ext}", kind="block", base=b, capacity=cap, external=ext, policy=pol, entries="", cfg={}))
            for R, splits in STREAM.items():
                for ro, rr in splits:
                    for nt in NT:
                        for nr in NR:
                            L.append(dict(id=f"stream__{b}__{ext}__{R}_{ro}_{rr}_{nt}_{nr}", kind="stream arenas", base=b, capacity="512 KiB", external=ext, policy=f"{ro} operand + {rr} result arenas; {nt} tile(s), {nr} read-out(s) per arena", entries=R,
                                          cfg=dict(operand_arenas=ro, operand_tiles=nt, result_arenas=rr, result_readouts=nr)))
        if b in rv:
            for ext in EXTS:
                for cap in C.RTL_CAPS:
                    for R, splits in CACHE.items():
                        for rc, ro, rr in splits:
                            L.append(dict(id=f"cache__{b}__{cap}__{ext}__{R}_{rc}_{ro}_{rr}", kind="cache arenas", base=b, capacity=cap, external=ext, policy=f"{rc} weight-cache + {ro} activation + {rr} result arenas", entries=R,
                                          cfg=dict(cache_arenas=rc, operand_arenas=ro, operand_tiles=2, result_arenas=rr, result_readouts=4)))
    # ADDED AFTER THE FIRST RESULTS (labelled; not in the list committed before the first runs). (1) The cache lists gave every result arena four read-outs,
    # so on the gated interface they repeat the small-result-region loss of docs/59 and say nothing about weight-cache arenas: the same lists with sixteen
    # read-outs per result arena, gated interface only. (2) Whole-arena sealing costs more the larger the arenas: an alternative with a sealed-up-to mark
    # per arena (a block is readable once it is in), steady interfaces, to quantify what a simpler mechanism than a larger table would recover.
    for b in rv:
        for cap in C.RTL_CAPS:
            for R, splits in CACHE.items():
                for rc, ro, rr in splits:
                    L.append(dict(id=f"cache16__{b}__{cap}__{R}_{rc}_{ro}_{rr}", kind="cache arenas, 16 read-outs per result arena (added)", base=b, capacity=cap, external="256, half of every 4,096",
                                  policy=f"{rc} weight-cache + {ro} activation + {rr} result arenas", entries=R, cfg=dict(cache_arenas=rc, operand_arenas=ro, operand_tiles=2, result_arenas=rr, result_readouts=16)))
                    for ext in ("256 steady", "64 steady"):
                        L.append(dict(id=f"cachep__{b}__{cap}__{ext}__{R}_{rc}_{ro}_{rr}", kind="cache arenas, progressive seal (added)", base=b, capacity=cap, external=ext,
                                      policy=f"{rc} weight-cache + {ro} activation + {rr} result arenas; sealed-up-to mark", entries=R, cfg=dict(cache_arenas=rc, operand_arenas=ro, operand_tiles=2, result_arenas=rr, result_readouts=4, seal="progressive")))
    return L


def timed(w, plan, T):
    """from a run's event times: arenas active at one time, their lifetime, and the cycles blocks were in the L1 and not yet readable (their arena not sealed)"""
    ops = w["l1_system"]; opw = {o["dma"]: i for i, o in enumerate(ops) if o["kind"] == "W"}
    nw = sum(1 for o in ops if o["kind"] == "W")
    by_seal = {}
    for d in w["dma"]["transfers"]:
        by_seal.setdefault(d["after_sys"], []).append(d["id"])
    iv, wait = [], 0
    for a in plan["arenas"]:
        if a["kind"] == "result":
            s = min(T["egress"][j]["acc"] for j in a["members"]); e = max(T["sys"][nw + j]["done"] for j in a["members"])
        else:
            seal = opw[a["members"][-1]]
            s = min(T["sys"][opw[x]]["issue"] for x in a["members"]); e = max(T["dma"][r]["done"] for r in by_seal.get(seal, a["members"]))
            wait += sum(T["sys"][seal]["done"] - T["sys"][opw[x]]["done"] for x in a["members"])
        iv.append((s, e))
    evs = sorted([(s, 1) for s, e in iv] + [(e, -1) for s, e in iv], key=lambda x: (x[0], x[1]))
    cur = mx = 0
    for _, dl in evs:
        cur += dl; mx = max(mx, cur)
    return dict(arenas_active_max=mx, arena_lifetime_mean=round(sum(e - s for s, e in iv) / max(1, len(iv)), 1), unsealed_block_cycles=wait)


def one(x):
    try:
        e = C.EXT[x["external"]]; ext = dict(words_per_cycle=e["width"], on=e.get("on", 0), period=e.get("period", 0))
        if x["kind"] == "block":
            w, plan = C.build(C.spec("d0", x["base"], x["capacity"], x["policy"], x["external"]))
        else:
            xs = C.spec("d0", x["base"], x["capacity"], "static", x["external"]); C.build(xs)      # makes the flat workload if it is not there
            flat = WL.load(os.path.join(C.WORK, "flat", f"{x['base']}__flat_8x{C.CAPS[x['capacity']]}_c.json"))
            plan = AR.make_plan(flat, x["cfg"]); w = PL.apply(flat, plan, ext, name=x["id"])
        lg = LG.check(w)
        r = SC.run(w, ext=SC.Ext(width=e["width"], on=e.get("on", 0), period=e.get("period", 0)), kl=B.KL, record=(x["kind"] != "block"))
        st = plan["statistics"]; cls = W5.specs().get(x["base"], {})
        row = dict(id=x["id"], kind=x["kind"], base=x["base"], family=cls.get("family", "set K (closure)"), working_set_class=cls.get("working_set_class", ""), capacity=x["capacity"], external=x["external"], entries=x["entries"], policy=x["policy"],
                   cfg=json.dumps(x["cfg"], sort_keys=True), model_cycles=r["total_cycles"], finished=r["finished"], plan_safe=lg["safe"], plan_legal=lg["legal"], waste_violations=lg["refetches_without_cause"], matrix_wait=r["matrix_wait_cycles"],
                   **{"wait_" + k: v for k, v in r["wait_by_class"].items() if v}, refills=st["refills"], reuse_hits=st["hits"], refetches=st["refetches"], evictions=st["evictions"], fetched_ahead_and_evicted_unread=st["evicted_before_reuse"],
                   bytes_external_to_l1=sum(o["words"] for o in w["l1_system"] if o["kind"] == "W") * 64, result_region_words=plan["result_region_words"], workload_sha256=WL.digest(w)[:16])
        if x["kind"] != "block":
            row.update(arena_generations=st["arena_generations"], control_operations=st["control_operations"], operand_arena_words=st["operand_arena_words"], cache_arena_words=st["cache_arena_words"], cache_arena_blocks=st["cache_arena_blocks"],
                       result_arena_words=st["result_arena_words"], words_in_arenas=st["words_in_arenas"], arena_fill_mean=st["arena_fill_mean"], **(timed(w, plan, r["times"]) if r["finished"] else {}))
        return row
    except (PL.PlanError, AssertionError) as ex:
        return dict(id=x["id"], kind=x["kind"], base=x["base"], capacity=x["capacity"], external=x["external"], entries=x["entries"], policy=x["policy"], cfg=json.dumps(x["cfg"], sort_keys=True), not_applicable=str(ex)[:160])
    except Exception:
        import traceback
        return dict(id=x["id"], kind=x["kind"], base=x["base"], capacity=x["capacity"], external=x["external"], entries=x["entries"], policy=x["policy"], error=traceback.format_exc()[-300:])


def manifest():
    L = lists(); os.makedirs(RES, exist_ok=True)
    json.dump(dict(history="First written and committed at 31205ad with the lists block, stream arenas and cache arenas, before any run. Rewritten ONCE after those three lists had run, to add two lists marked '(added)' for the reasons given in "
                           "tools/pe1_5d0.py lists(); committed before they ran. No list that had run was changed.",
                   note="PE-1.5d.0, the arena feasibility study (docs/63 section 7): EXPLORATORY, MODEL ONLY. Written and committed before the runs. Workloads: RV (18, results/pe1_5b/sets_manifest.json) and set K of the closure (4); H2 is not used. "
                        "Block-level baselines are run again with the same files; no result of stages b and c is changed.", table_entries=sorted(STREAM), stream_splits=STREAM, cache_splits=CACHE, tiles_per_operand_arena=NT, readouts_per_result_arena=NR, external_interfaces=EXTS,
                   block_level_policies=BLOCK, engineering_target="2 % mean degradation against the block-level planner: a target, not a threshold", runs=[dict(id=x["id"], kind=x["kind"], cfg=x["cfg"]) for x in L]), open(os.path.join(RES, "run_manifest.json"), "w"), indent=1, sort_keys=True)
    import collections
    print(collections.Counter(x["kind"] for x in L)); return 0


def run(only_added=False):
    L = [x for x in lists() if ("(added)" in x["kind"]) == only_added]
    old = [r for r in csv.DictReader(open(os.path.join(RES, "runs.csv")))] if only_added else []
    C.prederive([C.spec("d0", x["base"], x["capacity"], "static", x["external"]) for x in L])
    rows = B.pool_map(one, L)
    allr = [r for r in old if "(added)" not in r["kind"]] + rows
    fields = list(dict.fromkeys(k for r in allr for k in r))
    with open(os.path.join(RES, "runs.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n", restval=""); w.writeheader(); w.writerows(allr)
    ok = [r for r in rows if r.get("model_cycles")]
    print(len(rows), "listed;", len(ok), "run;", sum(1 for r in rows if r.get("not_applicable")), "not applicable;", sum(1 for r in rows if r.get("error")), "errors;", sum(1 for r in ok if not r["plan_safe"]), "break a safety rule;", sum(1 for r in ok if not r["finished"]), "unfinished")
    for r in rows:
        if r.get("error"):
            print("  ", r["id"], r["error"][-200:])
    return 0 if not any(r.get("error") for r in rows) and all(r["plan_safe"] and r["finished"] for r in ok) else 1


def summary():
    R = [r for r in csv.DictReader(open(os.path.join(RES, "runs.csv")))]
    ok = [r for r in R if r.get("model_cycles") and r["finished"] == "True"]
    I = lambda r, k: int(float(r[k]))
    blk = {(r["base"], r["capacity"], r["external"], r["policy"]): I(r, "model_cycles") for r in ok if r["kind"] == "block"}
    bx = {(r["base"], r["capacity"], r["external"], r["policy"]): I(r, "bytes_external_to_l1") for r in ok if r["kind"] == "block"}
    doc = dict(evidence="MODEL, EXPLORATORY (no RTL run)", runs=dict(listed=len(R), run=len(ok), not_applicable=sum(1 for r in R if r.get("not_applicable")), errors=sum(1 for r in R if r.get("error")), break_a_safety_rule=sum(1 for r in ok if r["plan_safe"] != "True"),
               break_a_waste_rule_only=sum(1 for r in ok if r["plan_safe"] == "True" and r["plan_legal"] != "True" and r["kind"] != "block")))
    # ---- stream arenas against static block-level scheduling, 512 KiB
    S = [r for r in ok if r["kind"] == "stream arenas"]
    st = {}
    for ext in EXTS:
        for Rn in sorted(STREAM):
            q = [r for r in S if r["external"] == ext and int(r["entries"]) == Rn]
            rel = lambda r: I(r, "model_cycles") / blk[(r["base"], "512 KiB", ext, "static")]
            cfgs = sorted({r["cfg"] for r in q})
            single = {c: gm([rel(r) for r in q if r["cfg"] == c]) for c in cfgs if len([r for r in q if r["cfg"] == c]) == len({r["base"] for r in q})}
            bc = min(single, key=single.get) if single else None
            per = {}
            for b in sorted({r["base"] for r in q}):
                m = min((r for r in q if r["base"] == b), key=rel); per[b] = (rel(m), m)
            worst = max(per.items(), key=lambda a: a[1][0])
            fam = {}
            for b, (v, m) in per.items():
                fam.setdefault(m["family"], []).append(v)
            bq = [r for r in q if r["cfg"] == bc] if bc else []
            st[f"{ext}; {Rn} entries"] = dict(best_single_configuration=json.loads(bc) if bc else None, best_single_mean=round(single[bc], 4) if bc else None, best_single_worst=round(max(rel(r) for r in bq), 4) if bq else None,
                                               best_single_worst_workload=max(bq, key=rel)["base"] if bq else None, per_workload_best_mean=round(gm([v for v, _ in per.values()]), 4), per_workload_best_worst=round(worst[1][0], 4), worst_workload=worst[0],
                                               by_family={f: dict(mean=round(gm(v), 4), worst=round(max(v), 4)) for f, v in sorted(fam.items())}, workloads=len(per), within_2_percent=sum(1 for v, _ in per.values() if v <= 1.02),
                                               arenas_active_max=max(I(m, "arenas_active_max") for _, m in per.values()), control_operations_mean=round(sum(I(m, "control_operations") for _, m in per.values()) / len(per)),
                                               control_operations_per_tile=round(sum(I(m, "control_operations") for _, m in per.values()) / sum(len(WL.load(W5.prepare(b) if b in W5.specs() else C.E.prepare_base(b))["tiles"]) for b in per), 2),
                                               arena_lifetime_mean=round(sum(float(m["arena_lifetime_mean"]) for _, m in per.values()) / len(per)), arena_fill_mean=round(sum(float(m["arena_fill_mean"]) for _, m in per.values()) / len(per), 3),
                                               unsealed_block_cycles_per_run=round(sum(I(m, "unsealed_block_cycles") for _, m in per.values()) / len(per)), configurations_not_applicable=sum(1 for r in R if r["kind"] == "stream arenas" and r["external"] == ext and int(r["entries"]) == Rn and r.get("not_applicable")))
    doc["stream_arenas_against_static_block_level"] = st
    # ---- factor effects (512 KiB): tiles per operand arena, read-outs per result arena, the split
    fx = {}
    for ext in EXTS:
        for name, key in (("tiles per operand arena", "operand_tiles"), ("read-outs per result arena", "result_readouts"), ("operand arenas", "operand_arenas"), ("result arenas", "result_arenas")):
            vals = sorted({json.loads(r["cfg"])[key] for r in S})
            fx[f"{ext}; {name}"] = {str(v): round(gm([I(r, "model_cycles") / blk[(r["base"], "512 KiB", ext, "static")] for r in S if r["external"] == ext and json.loads(r["cfg"])[key] == v]), 4) for v in vals}
    doc["factor_effects"] = fx
    # ---- cache arenas against block-level reuse-aware residency
    cak = {}
    for kind in ("cache arenas", "cache arenas, 16 read-outs per result arena (added)", "cache arenas, progressive seal (added)"):
      K = [r for r in ok if r["kind"] == kind]
      ca = cak[kind] = {}
      for ext in EXTS:
          for cap in C.RTL_CAPS:
              for Rn in sorted(CACHE):
                  q = [r for r in K if r["external"] == ext and r["capacity"] == cap and int(r["entries"]) == Rn]
                  if not q:
                      continue
                  per = {}
                  for b in sorted({r["base"] for r in q}):
                      per[b] = min((r for r in q if r["base"] == b), key=lambda r: I(r, "model_cycles"))
                  ref = lambda b, p: blk[(b, cap, ext, p)]
                  best_block = lambda b: min(ref(b, p) for p in BLOCK)
                  v_s = [I(m, "model_cycles") / ref(b, "static") for b, m in per.items()]; v_b = [I(m, "model_cycles") / best_block(b) for b, m in per.items()]
                  wb = max(per, key=lambda b: I(per[b], "model_cycles") / best_block(b))
                  fam = {}
                  for b, m in per.items():
                      fam.setdefault(f"class {m['working_set_class']}, {m['family']}", []).append(I(m, "model_cycles") / best_block(b))
                  ca[f"{ext}; {cap}; {Rn} entries"] = dict(workloads=len(per), not_applicable=len({r["base"] for r in R if r["kind"] == kind and r["external"] == ext and r["capacity"] == cap and int(r["entries"]) == Rn}) - len(per),
                                                           against_static_block_mean=round(gm(v_s), 4), against_best_block_policy_mean=round(gm(v_b), 4), against_best_block_policy_worst=round(max(v_b), 4), worst_workload=wb,
                                                           within_2_percent_of_best_block=sum(1 for v in v_b if v <= 1.02), by_family={f: dict(mean=round(gm(v), 4), worst=round(max(v), 4)) for f, v in sorted(fam.items())},
                                                           external_bytes_against_static=round(gm([I(m, "bytes_external_to_l1") / bx[(b, cap, ext, "static")] for b, m in per.items()]), 4),
                                                           external_bytes_against_lru_quarter=round(gm([I(m, "bytes_external_to_l1") / bx[(b, cap, ext, "lru_quarter")] for b, m in per.items()]), 4),
                                                           blocks_per_cache_arena=sorted({I(m, "cache_arena_blocks") for m in per.values()}), fetched_ahead_and_evicted_unread=sum(I(m, "fetched_ahead_and_evicted_unread") for m in per.values()),
                                                           waste_rule_exceptions=sum(I(m, "waste_violations") for m in per.values()), control_operations_mean=round(sum(I(m, "control_operations") for m in per.values()) / len(per)), arenas_active_max=max(I(m, "arenas_active_max") for m in per.values()))
    doc["cache_arenas_against_block_level"] = cak["cache arenas"]
    doc["added_after_first_results"] = {k: v for k, v in cak.items() if "(added)" in k}
    ca = cak["cache arenas"]
    json.dump(doc, open(os.path.join(RES, "summary.json"), "w"), indent=1)
    for k, v in st.items():
        print(k, "| per-workload best: mean", v["per_workload_best_mean"], "worst", v["per_workload_best_worst"], v["worst_workload"], "| best single:", v["best_single_mean"], v["best_single_worst"], v["best_single_configuration"])
    for kk, cc in doc["added_after_first_results"].items():
        for k, v in cc.items():
            print(kk[:34], k, "| vs best block", v["against_best_block_policy_mean"], "worst", v["against_best_block_policy_worst"], "| vs static", v["against_static_block_mean"])
    for k, v in ca.items():
        print(k, "| vs best block", v["against_best_block_policy_mean"], "worst", v["against_best_block_policy_worst"], v["worst_workload"], "| vs static", v["against_static_block_mean"], "| ext bytes vs lru_q", v["external_bytes_against_lru_quarter"], "n/a", v["not_applicable"])
    return 0


def report():
    sm = json.load(open(os.path.join(RES, "summary.json")))
    L = []; A = L.append
    A("# 64. PE-1.5d.0: arena feasibility study (EXPLORATORY, MODEL only)")
    A("")
    A("> Status: GENERATED by `tools/pe1_5d0.py report` from `results/pe1_5d0/`. Asked for by the owner at review stop 2 (docs/63 section 7) before any ownership RTL. **EXPLORATORY and MODEL ONLY: no arena plan has run on RTL** (that is stage f, docs/63")
    A("> section 8.3), and no hardware exists for it. The scheduling model is used as validated in docs/58: an arena plan is a plan of batched refills and batched drains, the kind validated there on RTL; the limits of docs/58 section 5 apply (in particular: on the gated")
    A("> interface a single-workload difference below one off-interval is not evidence). The blind set H2 is not used. No result of stages b and c is changed; the block-level baselines are run again here on the same files. Nothing is selected or frozen.")
    A("")
    A("## 1. The question and the method")
    A("")
    A("If hardware ownership is kept per ARENA, with a region table of 2, 4, 8 or 16 entries (docs/60 revision 2), a schedule is restricted in three ways that the block-level planner of stage c is not:")
    A("")
    A("1. **Whole-arena sealing.** Nothing in an arena is readable before the arena is sealed: a block that is already in the L1 waits for the last block of its arena.")
    A("2. **Whole-arena release.** An arena is rewritten only after every reader of everything in it is done; eviction and re-fetch are per arena.")
    A("3. **A bounded number of arenas at one time**, divided by software among operand arenas, weight-cache arenas and result arenas.")
    A("")
    A("`model/planner/arena.py` plans under these restrictions (the block-level planner `plan.py` is unchanged). STREAM arenas: the blocks that `n` consecutive tiles first need form one arena generation; arenas are reused in turn. CACHE arenas: the K x N blocks live in arenas of equal size with whole-arena "
      "least-recently-used eviction and reuse by content; a miss opens a new generation that is filled with that block and the next distinct blocks that are not resident (fetched ahead, because an arena is sealed once). RESULT arenas: `m` consecutive read-outs per generation, drained when the last has completed. "
      "Every plan is checked by the independent checker, whose rule C2 was extended for this study: a transfer may wait for a later refill than its own (the seal), never an earlier one.")
    A("")
    r = sm["runs"]
    A(f"Runs (`results/pe1_5d0/runs.csv`; the list committed before the runs): {r['listed']} listed, {r['run']} run and finished, {r['not_applicable']} not applicable (the arenas do not fit the capacity), {r['errors']} errors; plans that break a safety rule: {r['break_a_safety_rule']}; arena plans that break only a waste rule: {r['break_a_waste_rule_only']} (section 5).")
    A("")
    A("What is NOT modelled: the cycles of the region-control operations themselves (ACQUIRE, SEAL, RELEASE are counted, three per arena generation, and assumed to cost nothing); the RETIRING state (no reset occurs in these runs); descriptor-level leases (every descriptor here lies in one arena).")
    A("")
    A("## 2. Stream arenas against static block-level scheduling (L1 of 512 KiB; 22 workloads)")
    A("")
    A("Cycles relative to static block-level scheduling (the performance reference). \"Per-workload best\": software picks the arena sizes and the division of the table per workload. \"One configuration\": the same division and sizes for every workload. A value of 1.02 is the 2 % engineering target.")
    A("")
    st = sm["stream_arenas_against_static_block_level"]
    A(table(["external interface; table entries", "per-workload best: mean", "worst", "worst workload", "within 2 %", "one configuration: mean", "worst", "that configuration", "arenas active at one time (largest)", "control operations per tile", "configurations that do not fit"],
            [[k, v["per_workload_best_mean"], v["per_workload_best_worst"], f"`{v['worst_workload']}`", f"{v['within_2_percent']} of {v['workloads']}", v["best_single_mean"], v["best_single_worst"],
              (f"{v['best_single_configuration']['operand_arenas']} + {v['best_single_configuration']['result_arenas']} arenas; {v['best_single_configuration']['operand_tiles']} tile(s), {v['best_single_configuration']['result_readouts']} read-out(s)" if v["best_single_configuration"] else "-"),
              v["arenas_active_max"], v["control_operations_per_tile"], v["configurations_not_applicable"]] for k, v in st.items()]))
    A("")
    A("By workload family (per-workload best; mean / worst):")
    A("")
    fams = sorted({f for v in st.values() for f in v["by_family"]})
    A(table(["external interface; table entries"] + fams, [[k] + [f"{v['by_family'][f]['mean']} / {v['by_family'][f]['worst']}" if f in v["by_family"] else "-" for f in fams] for k, v in st.items()]))
    A("")
    A("Arena lifetime, occupancy and the cost of whole-arena sealing (per-workload best; means over the workloads):")
    A("")
    A(table(["external interface; table entries", "arena lifetime (cycles)", "fill of an arena generation", "block-cycles in the L1 and not yet readable, per run", "control operations per run"], [[k, v["arena_lifetime_mean"], v["arena_fill_mean"], v["unsealed_block_cycles_per_run"], v["control_operations_mean"]] for k, v in st.items()]))
    A("")
    A("The effect of each planning factor (geometric mean over every stream run with that value, relative to static block-level):")
    A("")
    for k, v in sm["factor_effects"].items():
        A(f"- {k}: " + ", ".join(f"{a}: {b}" for a, b in v.items()))
    A("")
    A("## 3. Cache arenas against block-level residency (the 18 revisit workloads)")
    A("")
    A("Cycles relative to the BEST block-level policy of stage c for that workload, capacity and interface (`static`, `lru` or `lru_quarter`), and relative to `static`; bytes fetched from outside relative to block-level `static` and to `lru_quarter`.")
    A("")
    ca = sm["cache_arenas_against_block_level"]
    A(table(["external interface; capacity; table entries", "against the best block-level policy: mean", "worst", "worst workload", "within 2 %", "against static: mean", "bytes from outside against static", "against lru_quarter", "blocks per cache arena", "fetched ahead and evicted unread", "waste-rule exceptions", "does not fit"],
            [[k, v["against_best_block_policy_mean"], v["against_best_block_policy_worst"], f"`{v['worst_workload']}`", f"{v['within_2_percent_of_best_block']} of {v['workloads']}", v["against_static_block_mean"], v["external_bytes_against_static"], v["external_bytes_against_lru_quarter"],
              "/".join(str(x) for x in v["blocks_per_cache_arena"]), v["fetched_ahead_and_evicted_unread"], v["waste_rule_exceptions"], v["not_applicable"]] for k, v in ca.items()]))
    A("")
    A("By working-set class and shape, 64 bytes per cycle (where residency changes the cycles; mean / worst against the best block-level policy):")
    A("")
    sel = {k: v for k, v in ca.items() if k.startswith("64 steady")}
    fams = sorted({f for v in sel.values() for f in v["by_family"]})
    A(table(["capacity; table entries"] + fams, [[k.split("; ", 1)[1]] + [f"{v['by_family'][f]['mean']} / {v['by_family'][f]['worst']}" if f in v["by_family"] else "-" for f in fams] for k, v in sel.items()]))
    A("")
    A("## 4. Two lists added after the first results (labelled in the manifest; committed before they ran)")
    A("")
    A("(1) The cache lists of section 3 give every result arena four read-outs, so on the gated interface they repeat the small-result-region loss of docs/59 section 5 and say nothing about weight-cache arenas: the same lists with SIXTEEN read-outs per result arena, gated interface only. "
      "(2) An alternative that is NOT in the contract: a sealed-up-to mark per arena, so that a block is readable as soon as it is in; acquisition, eviction and release stay per arena. Steady interfaces. Same columns as section 3.")
    A("")
    for kind, cc in sm.get("added_after_first_results", {}).items():
        A(f"**{kind}**")
        A("")
        A(table(["external interface; capacity; table entries", "against the best block-level policy: mean", "worst", "worst workload", "within 2 %", "against static: mean", "bytes from outside against lru_quarter", "does not fit"],
                [[k, v["against_best_block_policy_mean"], v["against_best_block_policy_worst"], f"`{v['worst_workload']}`", f"{v['within_2_percent_of_best_block']} of {v['workloads']}", v["against_static_block_mean"], v["external_bytes_against_lru_quarter"], v["not_applicable"]] for k, v in cc.items()]))
        A("")
    f = os.path.join(ROOT, "docs", "fragments", "64_findings.md")
    A(open(f).read().strip() if os.path.exists(f) else "<!--FINDINGS-->")
    A("")
    A("## 7. Reproduction")
    A("")
    A("```")
    A("python3 tools/pe1_5d0.py manifest | run | summary | report")
    A("```")
    t = "\n".join(L) + "\n"; f = os.path.join(ROOT, "docs", "64_pe1_5d0_arena_feasibility.md")
    if "--check" in sys.argv:
        same = os.path.exists(f) and open(f).read() == t; print("docs/64:", "up to date" if same else "DIFFERS"); return 0 if same else 1
    open(f, "w").write(t); print("wrote docs/64,", len(L), "lines"); return 0


if __name__ == "__main__":
    a = sys.argv[1:2]
    sys.exit(manifest() if a == ["manifest"] else run() if a == ["run"] else run(True) if a == ["run-added"] else summary() if a == ["summary"] else report() if a == ["report"] else (print(__doc__) or 2))
