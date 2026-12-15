"""The regions of an arena plan: what the ownership table of docs/60 has to hold for it (PE-1.5 stage d). EXPERIMENTAL.

    regions(w, plan)      -> the plan's arena generations as regions, in the order of the plan
    annotate(w, plan)     -> the workload with `l1_regions` and with the region of every refill, transfer, read-out and drain

model/planner/arena.py (unchanged) makes the plan; nothing is planned here. A region is one GENERATION of one arena:

    entry          the table entry: the operand (activation stream) arenas first, then the weight-cache arenas, then the result arenas
    [lo, hi)       the arena's whole range in word addresses, the same for every generation of the arena
    writer         1 the system side (refills of an operand or weight-cache arena); 0 the PE (read-outs into a result arena)
    reader_mask    the other side
    writes         the refills (indices of `l1_system`) of the generation; `egress`: the read-outs of a result generation, the last of which carries the seal flag
    reads_dma      the transfers that read the generation (for a weight-cache arena also those that find their block resident in it)
    reads_ops      the drains of a result generation
    after_region   the generation before it on the same entry: it must be released, and its retirement complete, before this one can be acquired

The progressive seal of docs/64 is not in the contract (docs/65 section 6: no sealed-up-to mark in stage d) and is refused here.
"""
from model.planner.plan import PlanError


def regions(w, plan):
    pol, st = plan["policy"], plan["statistics"]
    if pol.get("alloc") != "arena":
        raise PlanError("regions are defined for arena plans (model/planner/arena.py)")
    if pol.get("seal") == "progressive":
        raise PlanError("the progressive seal is not part of the ownership contract")
    WB = w["hardware"]["L0WB"]
    ops = plan["operations"]
    opw = {o["dma"]: i for i, o in enumerate(ops) if o["kind"] == "W"}
    opr = {o["egress"]: i for i, o in enumerate(ops) if o["kind"] == "R"}
    Ro, Rc = pol["operand_arenas"], pol.get("cache_arenas", 0)
    has_op = any(a["kind"] == "operand" for a in plan["arenas"])
    size = {"operand": st["operand_arena_words"], "weight cache": st["cache_arena_words"], "result": st["result_arena_words"]}
    first = {"operand": 0, "weight cache": Ro if has_op else 0, "result": (Ro if has_op else 0) + Rc}
    by_seal = {}
    for d, x in plan["dma"].items():
        by_seal.setdefault(x["after_sys"], []).append(d)
    out, last = [], {}
    for a in plan["arenas"]:
        e = first[a["kind"]] + a["arena"]
        if a["kind"] == "result":
            lo = plan["egress"][a["members"][0]]["l1_phys"] // WB
            r = dict(kind=a["kind"], entry=e, lo=lo, hi=lo + size[a["kind"]], writer=0, reader_mask=2, egress=list(a["members"]), reads_ops=[opr[j] for j in a["members"]])
        else:
            wr = [opw[m] for m in a["members"]]
            lo = ops[wr[0]]["address"] // WB
            r = dict(kind=a["kind"], entry=e, lo=lo, hi=lo + size[a["kind"]], writer=1, reader_mask=1, writes=wr, reads_dma=sorted(by_seal.get(wr[-1], [])))
        r["after_region"] = last.get(e, -1)
        last[e] = len(out); out.append(r)
    # every generation of an entry has the entry's range; the entries' ranges are disjoint and inside the capacity (what ACQUIRE will check)
    rng = {}
    for r in out:
        assert rng.setdefault(r["entry"], (r["lo"], r["hi"])) == (r["lo"], r["hi"]), "an arena changed its range between generations"
    iv = sorted(rng.values())
    assert all(a[1] <= b[0] for a, b in zip(iv, iv[1:])) and (not iv or iv[-1][1] <= plan["l1_words"]), "arena ranges overlap or leave the L1"
    return out


def annotate(w, plan):
    """in place: `l1_regions` and the region of every operation"""
    rg = regions(w, plan)
    for g, r in enumerate(rg):
        for i in r.get("writes", []) + r.get("reads_ops", []):
            assert "region" not in w["l1_system"][i]; w["l1_system"][i]["region"] = g
        for j in r.get("egress", []):
            w["egress"][j]["region"] = g; w["egress"][j]["seal"] = int(j == r["egress"][-1])
    by_id = {d["id"]: d for d in w["dma"]["transfers"]}
    for g, r in enumerate(rg):
        for d in r.get("reads_dma", []):
            assert "region" not in by_id[d]; by_id[d]["region"] = g
    assert all("region" in o for o in w["l1_system"]) and all("region" in d for d in w["dma"]["transfers"]) and all("region" in e for e in w.get("egress", []))
    w["l1_regions"] = rg
    return w
