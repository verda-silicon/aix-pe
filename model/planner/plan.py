"""The new L1 planner of PE-1.5c (docs/49 stage c; docs/56 section 5; AC-56, AC-57): placement, residency, eviction, re-fetch and the order of the
system side's refills and drains, as a STATIC PLAN with dependencies.

    plan = make_plan(w, policy)            w: a derived workload with unique L1 addresses (tools/pe1_3_dse.py derive); nothing of it is changed
    w2 = apply(w, plan, ext)               the workload with the plan and the external interface, as the RTL harness and the scheduling model execute it

It is beside the imported planner (aix-arch tb/p524e.py through legacy/, read-only), which decides the L0: slots, transfers and their `after_tile`.
This planner takes that L0 plan as its input and decides the level above it: where every operand block and every result lives in the L1, what is
kept resident for a later use, what is evicted and fetched again from the external interface, how far refills run ahead, and when results are
drained. It does not re-plan the L0 (the operand schedule of a workload is tied to the imported planner's slots).

A plan is software scheduling. It is executed by hardware that knows nothing of it: the harness's system-side agent issues the operations in list
order, each when the completions it names have happened. Nothing here is protection: an illegal plan is caught by the independent checker
(model/planner/legality.py), not by the hardware (hardware-enforced ownership is stage d).

Policy (every field optional):
    alloc          "ring" (the closure's static rings, tools/pe1_4c_dse.py capacity_plan, re-implemented) or "cache" (an object store with eviction)
    reuse          cache only: a block whose content is already resident is not fetched again (objects: w["objects"], content identities)
    evict          cache only: "fifo", "lru", or "belady" (farthest next use: needs the future, an analytical bound and not an implementable scheduler)
    ahead          refill-ahead depth in blocks: the refill of the n-th fetched block waits for the DMA transfer of the (n - ahead)-th; None: no limit
    drain          "eager", ("batch", n) or ("lazy", fraction of the result region)
    result_region  "quarter" (the closure's rule) or "fit" (the least the drain policy needs: capacity-aware sizing)
"""
POLICY = dict(alloc="ring", reuse=False, evict="fifo", ahead=None, drain="eager", result_region="quarter")
ALIGN = 64          # words: the closure's rings are sized in multiples of 64 words


class PlanError(Exception):
    """a workload that cannot be planned at this capacity; the message says why"""


def _up(n, a=ALIGN):
    return -(-n // a) * a


def objects(w):
    """(kind, block) -> content identity. Two transfers with the same identity carry the same words (the checker verifies it on the data)"""
    o = {}
    for kind, m in w.get("objects", {}).items():
        for blk, ident in m.items():
            o[(kind, int(blk))] = f"{kind}:{ident}"
    return o


def make_plan(w, policy=None, capw=None):
    pol = dict(POLICY, **(policy or {}))
    h = w["hardware"]
    capw = capw or h["L1NB"] * h["L1DEPTH"]
    WB = h["L0WB"]
    xf_all = w.get("dma", {}).get("transfers", [])
    if any(d["initial"] for d in xf_all):
        raise PlanError("a block is in the L0 from the start: the staging plan needs every operand to pass the L1")
    xf = sorted(xf_all, key=lambda d: d["id"])
    eg = w.get("egress", [])
    if xf and [d["id"] for d in xf] != list(range(len(xf))):
        raise PlanError("transfer identifiers are not their list positions")
    mx_d, mx_e = max([d["words"] for d in xf] or [0]), max([e["words"] for e in eg] or [0])
    drain = pol["drain"]
    batch = drain[1] if isinstance(drain, tuple) and drain[0] == "batch" else 1
    # ---- the result region
    if not eg:
        p_out = 0
    elif pol["result_region"] == "quarter":
        p_out = max(_up(-(-capw // 4)), _up(2 * mx_e))
    elif pol["result_region"] == "fit":
        p_out = _up((batch + 1) * mx_e)
    else:
        raise PlanError(f"unknown result region rule {pol['result_region']!r}")
    p_in = capw - p_out
    if p_in <= 0 or mx_d > p_in:
        raise PlanError(f"the largest operand block ({mx_d} words) does not fit the operand region ({p_in} of {capw} words)")
    if eg and mx_e > p_out:
        raise PlanError(f"the largest read-out ({mx_e} words) does not fit the result region ({p_out} words)")
    ops, dma, egp = [], {}, {}
    st = dict(refills=0, hits=0, evictions=0, refetches=0, hole_words_max=0, evicted_before_reuse=0, operand_regions_max=0, result_regions_max=0)      # *_regions_max: blocks in the region at one time, as the plan places them (not as a run times them)
    obj = objects(w)
    ident = lambda d: obj.get((d["kind"], d["block"]), f"{d['kind']}#{d['id']}") if pol["reuse"] else f"{d['kind']}#{d['id']}"
    fetched = []                 # transfer ids that needed a refill, in order (for the ahead rule)

    def ahead_dep(d):
        if pol["ahead"] is None or len(fetched) < pol["ahead"]:
            return []
        return [fetched[len(fetched) - pol["ahead"]]]

    if pol["alloc"] == "ring":
        live, ptr = [], 0        # (start, end, transfer id)
        for d in xf:
            n = d["words"]
            if ptr + n > p_in:
                ptr = 0
            over = [x for x in live if x[0] < ptr + n and ptr < x[1]]
            live = [x for x in live if x not in over] + [(ptr, ptr + n, d["id"])]
            dep = sorted({x[2] for x in over} | set(ahead_dep(d)))
            ops.append(dict(kind="W", address=ptr * WB, words=n, data_offset=d["data_offset"], dma=d["id"], after_dma=dep))
            dma[d["id"]] = dict(l1_phys=ptr * WB, after_sys=len(ops) - 1)
            fetched.append(d["id"]); st["refills"] += 1; st["evictions"] += len(over)
            st["operand_regions_max"] = max(st["operand_regions_max"], len(live))
            ptr += n
    elif pol["alloc"] == "cache":
        if pol["evict"] not in ("fifo", "lru", "belady"):
            raise PlanError(f"unknown eviction rule {pol['evict']!r}")
        ids = [ident(d) for d in xf]
        nxt = {}                 # position -> the next position that uses the same object (for the oracle)
        seen = {}
        for i in range(len(xf) - 1, -1, -1):
            nxt[i] = seen.get(ids[i], 10 ** 9); seen[ids[i]] = i
        occ = []                 # occupants: dict(start, words, obj, op, readers, loaded, used, next)
        last = []                # (start, end, readers) of what was last written to a range that is free now
        ever = set()
        for i, d in enumerate(xf):
            n, key = d["words"], ids[i]
            hit = next((x for x in occ if x["obj"] == key and x["words"] == n), None)
            if hit is not None:
                hit["readers"].append(d["id"]); hit["used"] = i; hit["next"] = nxt[i]
                dma[d["id"]] = dict(l1_phys=hit["start"] * WB, after_sys=hit["op"])
                st["hits"] += 1
                continue
            while True:          # first fit in the free space; evict by the rule until a hole fits
                edges = sorted((x["start"], x["start"] + x["words"]) for x in occ)
                pos, at = 0, None
                for a, b in edges + [(p_in, p_in)]:
                    if a - pos >= n:
                        at = pos; break
                    pos = max(pos, b)
                if at is not None:
                    break
                if not occ:
                    raise PlanError("no hole in an empty operand region")
                rule = pol["evict"]
                v = min(occ, key=(lambda x: x["loaded"]) if rule == "fifo" else (lambda x: x["used"]) if rule == "lru" else (lambda x: (-x["next"], x["loaded"])))
                occ.remove(v); last.append((v["start"], v["start"] + v["words"], list(v["readers"])))
                st["evictions"] += 1
                if v["next"] < 10 ** 9:
                    st["evicted_before_reuse"] += 1
            over = [x for x in last if x[0] < at + n and at < x[1]]
            last = [x for x in last if x not in over]
            for a, b, rd in over:      # the parts of an old range the new block does not cover keep their readers
                if a < at:
                    last.append((a, at, rd))
                if b > at + n:
                    last.append((at + n, b, rd))
            dep = sorted({r for x in over for r in x[2]} | set(ahead_dep(d)))
            ops.append(dict(kind="W", address=at * WB, words=n, data_offset=d["data_offset"], dma=d["id"], after_dma=dep))
            occ.append(dict(start=at, words=n, obj=key, op=len(ops) - 1, readers=[d["id"]], loaded=i, used=i, next=nxt[i]))
            dma[d["id"]] = dict(l1_phys=at * WB, after_sys=len(ops) - 1)
            fetched.append(d["id"]); st["refills"] += 1
            if key in ever:
                st["refetches"] += 1
            ever.add(key)
            used = sum(x["words"] for x in occ)
            top = max(x["start"] + x["words"] for x in occ)
            st["hole_words_max"] = max(st["hole_words_max"], top - used)
            st["operand_regions_max"] = max(st["operand_regions_max"], len(occ))
    else:
        raise PlanError(f"unknown allocator {pol['alloc']!r}")
    # ---- the results: a ring in [p_in, capw); a read-out waits for the drains of what its destination held
    nw = len(ops)
    ptr, live, over_of = 0, [], {}
    for i, e in enumerate(eg):
        n = e["words"]
        if ptr + n > p_out:
            ptr = 0
        over = [x for x in live if x[0] < ptr + n and ptr < x[1]]
        over_of[i] = sorted({x[2] for x in over})
        live = [x for x in live if x not in over] + [(ptr, ptr + n, i)]
        egp[i] = dict(l1_phys=(p_in + ptr) * WB, after_sys=[nw + j for j in over_of[i]])
        st["result_regions_max"] = max(st["result_regions_max"], len(live))
        ptr += n
    # ---- when each result is drained: the read-out whose completion releases its drain
    trig = {}
    if isinstance(drain, tuple) and drain[0] == "batch":
        for i in range(len(eg)):
            trig[i] = min((i // batch) * batch + batch - 1, len(eg) - 1)
    elif isinstance(drain, tuple) and drain[0] == "lazy":
        mark = drain[1] * p_out
        i = 0
        while i < len(eg):
            j, acc = i, eg[i]["words"]
            while acc < mark and j + 1 < len(eg):
                j += 1; acc += eg[j]["words"]
            for x in range(i, j + 1):
                trig[x] = j
            i = j + 1
    elif drain == "eager":
        trig = {i: i for i in range(len(eg))}
    else:
        raise PlanError(f"unknown drain rule {drain!r}")
    limited = 0
    for i in range(len(eg)):     # a read-out that reuses a destination needs the drain of what was there: that drain cannot wait for this read-out or a later one
        for j in over_of[i]:
            if trig[j] >= i:
                trig[j] = i - 1; limited += 1
    for i, e in enumerate(eg):
        ops.append(dict(kind="R", address=egp[i]["l1_phys"], words=e["words"], egress=i, after_egress=trig[i], virtual=e["l1_address"]))
    st.update(drains=len(eg), drains_released_early_for_space=limited)
    return dict(policy=pol, l1_words=capw, operand_region_words=p_in, result_region_words=p_out, operations=ops, dma=dma, egress=egp, statistics=st,
                operand_words=sum(d["words"] for d in xf), result_words=sum(e["words"] for e in eg))


def apply(w, plan, ext=None, name=None):
    """-> a new workload: the plan's addresses and dependencies, the agent's operations, the options of the capacity experiments.
    ext: dict(words_per_cycle, on, period[, name]); default: 4 words per cycle, always available"""
    import copy
    x = copy.deepcopy(w)
    capw = plan["l1_words"]
    for d in x["dma"]["transfers"]:
        d.update(plan["dma"][d["id"]])
    for i, e in enumerate(x.get("egress", [])):
        e.update(plan["egress"][i])
    x["l1_system"] = copy.deepcopy(plan["operations"])
    ext = dict(dict(words_per_cycle=4, on=0, period=0), **(ext or {}))
    o = x["sim"]["options"]
    for k in ("l1sbase", "l1sspan", "l1sgap", "l1srlen", "l1swlen"):
        o.pop(k, None)
    o.update(l1cap=1, l1s=0, xsw=ext["words_per_cycle"], xson=ext["on"], xsper=ext["period"], l1whi=capw, l1swlo=0, l1swhi=capw)
    x["capacity_plan"] = dict(l1_words=capw, l1_bytes=capw * x["hardware"]["L0WB"], operand_ring_words=plan["operand_region_words"], result_ring_words=plan["result_region_words"], operand_words=plan["operand_words"],
                              result_words=plan["result_words"], refills=plan["statistics"]["refills"], drains=plan["statistics"]["drains"], external_interface=dict(ext), policy={k: (list(v) if isinstance(v, tuple) else v) for k, v in plan["policy"].items()},
                              statistics=plan["statistics"], planner="model/planner/plan.py")
    if name:
        x["id"] = name
    return x
