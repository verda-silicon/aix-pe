"""Independent legality checker of a planned workload, and the residency accounting (PE-1.5c; docs/52 rows VC2, VC5; docs/56 section 5.1).

    r = check(w)                     w: a workload with a plan (l1_system, l1_phys, after_sys): -> dict(legal, violations, quantities)
    q = residency(w, times)          times: the event times of a run (model/cycle/sched.py with record=True): -> bytes resident over time, by kind

It shares no code with the planner (model/planner/plan.py) and reads only the workload file, as the RTL harness does. What it checks holds for EVERY
timing the dependencies allow, because it reasons on the dependencies and on the order in which the hardware serves each list, not on a simulation:

  C1  every L1 range of the plan lies inside the L1; every L0 range of a transfer inside the L0                      (capacity never exceeded)
  C2  a transfer reads a refill that wrote exactly its range, and the refill's words are the block's words          (no use of what is not resident)
  C3  nothing overwrites a refilled range before every transfer that reads it is done                                (no eviction of a block in use)
  C4  every result has exactly one drain, of its range, released by its own or a later read-out                      (every result drained)
  C5  a read-out or a refill that reuses a result's range waits for that result's drain
  C6  a refill of a content that was resident before follows a refill that overwrote it, or is a first fetch         (a re-fetch has a cause)
      C6 is about WASTE, not safety: `legal` needs every rule, `safe` every rule but C6. A reuse-unaware policy breaks C6 on purpose wherever a
      content is used twice while it is still resident; that is reported, never hidden
  C7  the dependencies of plan and workload together have no cycle                                                    (the plan can complete)
  C8  L0: a tile's operand block is the last block written to its slot before the tile; a transfer overwrites a slot only after the tiles
      that use the block in it                                                                                        (the L0 plan, taken from the imported planner)

Quantities (VC5), each computed here and reported apart: LIVE WORKING SET (what the workload needs resident at one time, at tile granularity, whatever
the plan), ADDRESS FOOTPRINT (distinct L1 bytes the plan touches; and what unique addresses would need), CUMULATIVE TRANSFERRED BYTES per boundary,
and (from a run's times) ACTUAL RESIDENCY.
"""
ELEMENT_BYTES = 2


def _ov(a0, a1, b0, b1):
    return a0 < b1 and b0 < a1


def check(w):
    h = w["hardware"]; WB = h["L0WB"]
    capw = h.get("L1NB", 0) * h.get("L1DEPTH", 0)
    l0w = h["L0NB"] * h["L0DEPTH"]
    V = []
    bad = lambda rule, msg: V.append(f"{rule}: {msg}") if len(V) < 200 else None
    tiles = w["tiles"]
    xf = w.get("dma", {}).get("transfers", [])
    data = w.get("dma", {}).get("data", [])
    eg = w.get("egress", [])
    ops = w.get("l1_system", [])
    Wops = [(i, o) for i, o in enumerate(ops) if o["kind"] == "W"]
    Rops = [(i, o) for i, o in enumerate(ops) if o["kind"] == "R"]
    byid = {d["id"]: d for d in xf}
    rng = lambda o: (o["address"] // WB, o["address"] // WB + o["words"])
    # ---- C1
    for i, o in enumerate(ops):
        a, b = rng(o)
        if o["address"] % WB or a < 0 or b > capw:
            bad("C1", f"operation {i} uses words {a} to {b} of an L1 of {capw} words")
    for d in xf:
        if d["base"] < 0 or d["base"] + d["words"] > l0w:
            bad("C1", f"transfer {d['id']} writes L0 words {d['base']} to {d['base'] + d['words']} of {l0w}")
    # ---- C2, C3: readers of every refill
    readers = {i: [] for i, _ in Wops}
    for d in xf:
        if d["initial"] or not ops:
            continue
        s = d.get("after_sys", -1)
        if s not in readers:
            bad("C2", f"transfer {d['id']} names no refill"); continue
        # the refill it reads: the last one, up to the operation it waits for, that wrote exactly its range. A transfer may wait for a LATER refill than its
        # own (an arena is readable when the last block of the arena is in: PE-1.5d.0); it may not wait for an earlier one
        own = [i for i, q in Wops if i <= s and q["address"] == d.get("l1_phys") and q["words"] == d["words"]]
        if not own:
            o = ops[s]
            bad("C2", f"transfer {d['id']} reads {d['words']} words at {d.get('l1_phys')}; refill {s} wrote {o['words']} at {o['address']}, and no refill up to it wrote that range"); continue
        s = own[-1]; o = ops[s]
        if data[o["data_offset"]:o["data_offset"] + o["words"]] != data[d["data_offset"]:d["data_offset"] + d["words"]]:
            bad("C2", f"transfer {d['id']} reads refill {s}, whose words are not those of its block")
        readers[s].append(d["id"])
    for n, (i, o) in enumerate(Wops):
        a0, a1 = rng(o)
        if not readers[i]:
            bad("C6", f"refill {i} is read by no transfer (a fetch without a use)")
        need = -1
        for j, q in Wops[:n]:
            b0, b1 = rng(q)
            if _ov(a0, a1, b0, b1) and readers[j]:
                need = max(need, max(readers[j]))
        have = max([-1] + [x for _, q in Wops[:n + 1] for x in q.get("after_dma", [])])      # the agent issues refills in list order: a refill waits for what the refills before it waited for
        if need > have:
            bad("C3", f"refill {i} overwrites words that transfer {need} still reads (it waits for transfer {have})")
        for x in o.get("after_dma", []):
            if x not in byid:
                bad("C3", f"refill {i} waits for a transfer {x} that does not exist")
    # ---- C4, C5: results
    drain_of = {}
    for i, o in Rops:
        e = o.get("egress", -1)
        if e < 0 or e >= len(eg):
            bad("C4", f"drain {i} names no read-out"); continue
        if e in drain_of:
            bad("C4", f"read-out {e} has two drains")
        drain_of[e] = i
        if o["address"] != eg[e].get("l1_phys", eg[e]["l1_address"]) or o["words"] != eg[e]["words"]:
            bad("C4", f"drain {i} does not read the range read-out {e} wrote")
        if not (e <= o.get("after_egress", -1) < len(eg)):
            bad("C4", f"drain {i} is released by read-out {o.get('after_egress')}, before its own read-out {e}")
    for e in range(len(eg)):
        if ops and e not in drain_of:
            bad("C4", f"read-out {e} is never drained")
    rpos = {i: n for n, (i, _) in enumerate(Rops)}
    erng = lambda e: (e.get("l1_phys", e["l1_address"]) // WB, e.get("l1_phys", e["l1_address"]) // WB + e["words"])
    if ops:
        for j, e in enumerate(eg):
            a0, a1 = erng(e)
            if a0 < 0 or a1 > capw:
                bad("C1", f"read-out {j} writes words {a0} to {a1} of an L1 of {capw} words")
            for q in range(j):
                b0, b1 = erng(eg[q])
                if _ov(a0, a1, b0, b1) and q in drain_of:
                    if not any(x in rpos and rpos[x] >= rpos[drain_of[q]] for k_ in range(j + 1) for x in eg[k_].get("after_sys", [])):      # read-outs are accepted in list order
                        bad("C5", f"read-out {j} overwrites the result of read-out {q} without waiting for its drain")
            for i, o in Wops:
                b0, b1 = rng(o)
                if _ov(a0, a1, b0, b1):
                    if not (j in drain_of and any(x in rpos and rpos[x] >= rpos[drain_of[j]] for x in o.get("after_ops", []))) and not (readers[i] and e.get("after_dma", -1) >= max(readers[i])):
                        bad("C5", f"read-out {j} and refill {i} use the same words with no order between them")
    # ---- C6: a re-fetch has a cause
    content = {}
    for n, (i, o) in enumerate(Wops):
        key = tuple(data[o["data_offset"]:o["data_offset"] + o["words"]])
        if key in content:
            j = content[key]; a0, a1 = rng(ops[j])
            if not any(_ov(a0, a1, *rng(q)) for x, q in Wops[:n] if x > j):
                bad("C6", f"refill {i} fetches again what refill {j} wrote and nothing has overwritten")
        content[key] = i
    # ---- C8: the L0
    part = {t["id"]: t["partition"] for t in tiles}
    users = {}
    for t in tiles:
        users.setdefault(("A", t["a"]), []).append(t["id"]); users.setdefault(("B", t["b"]), []).append(t["id"])
    by_block = {}
    for d in xf:
        by_block.setdefault((d["kind"], d["block"]), []).append(d)
    chained = {(k, b) for k in "AB" for b, _ in w.get("dependencies", {}).get(k, [])}
    order = {}
    for t in tiles:
        order.setdefault(t["partition"], []).append(t)

    def in_context(u, kind, at):
        """tile u finds the block in the engine's operand context: the tiles of its partition back to one that loaded it before `at` all use the same block"""
        q_ = order[part[u]]; i = next(n for n, t in enumerate(q_) if t["id"] == u); f = "a" if kind == "A" else "b"
        if kind == "B" and q_[i].get("shared_b") and any(t["b"] == q_[i]["b"] and t["id"] <= at for t in tiles if t["partition"] != part[u]):
            return True                                  # the K x N context both partitions share: the other partition loaded the block
        while i > 0 and q_[i - 1][f] == q_[i][f]:
            i -= 1
            if q_[i]["id"] <= at:
                return True
        return False

    for d in xf:
        if d["initial"]:
            continue
        for q in xf:
            if q["id"] >= d["id"] or not _ov(d["base"], d["base"] + d["words"], q["base"], q["base"] + q["words"]):
                continue
            later = [x for x in by_block[(q["kind"], q["block"])] if q["id"] < x["id"] < d["id"]]
            us = [u for u in users.get((q["kind"], q["block"]), []) if u > q.get("after_tile", -1)] if not later else []
            at = d.get("after_tile", -1)
            for u in us:
                if not (u == at or (at >= 0 and part[u] == part[at] and u < at) or in_context(u, q["kind"], at)) and not any(x["id"] > q["id"] and x["id"] < d["id"] and _ov(x["base"], x["base"] + x["words"], q["base"], q["base"] + q["words"]) for x in xf):
                    bad("C8", f"transfer {d['id']} overwrites L0 words of block {q['kind']}{q['block']} that tile {u} uses; it waits for tile {at}")
    for t in tiles:
        for key in (("A", t["a"]), ("B", t["b"])):
            if key in chained or key not in by_block:
                continue
            if not any(d.get("after_tile", -1) < t["id"] for d in by_block[key]):
                bad("C8", f"tile {t['id']} uses block {key[0]}{key[1]}, which no transfer brings before it")
    # ---- C7: no cycle in the dependencies
    cyc = _cycle(w, ops, Wops, Rops, xf, eg, tiles, by_block, chained)
    if cyc:
        bad("C7", "the dependencies are circular: " + " <- ".join(cyc[:12]))
    # C6 is a rule about waste, the others about safety: a plan that only breaks C6 fetches something it did not need to, and corrupts nothing
    return dict(legal=not V, safe=not any(not v.startswith("C6") for v in V), refetches_without_cause=sum(1 for v in V if v.startswith("C6")), violations=V, quantities=quantities(w), checked=dict(refills=len(Wops), drains=len(Rops), transfers=len(xf), read_outs=len(eg), tiles=len(tiles)))


def _cycle(w, ops, Wops, Rops, xf, eg, tiles, by_block, chained):
    """the dependency graph of the run: node -> what it needs. -> a cycle as a list of node names, or None"""
    need = {}
    add = lambda v, u: need.setdefault(v, []).append(u)
    part = {}
    for t in tiles:
        part.setdefault(t["partition"], []).append(t["id"])
    hold = {}
    for j, e in enumerate(eg):
        for u in e.get("hold_tiles", []):
            hold.setdefault(u, []).append(j)
    for t in tiles:
        v = f"tile {t['id']} accepted"
        need.setdefault(v, [])
        q = part[t["partition"]]; i = q.index(t["id"])
        if i:
            add(v, f"tile {q[i - 1]} accepted")
        for key in (("A", t["a"]), ("B", t["b"])):
            c = [d for d in by_block.get(key, []) if not d["initial"] and d.get("after_tile", -1) < t["id"]]
            if c:
                add(v, f"transfer {c[-1]['id']} done")
        for j in hold.get(t["id"], []):
            add(v, f"read-out {j} done")
        add(f"tile {t['id']} complete", v)
    prev = None
    for d in xf:
        if d["initial"]:
            continue
        v = f"transfer {d['id']} done"
        need.setdefault(v, [])
        if prev is not None:
            add(v, f"transfer {prev} done")
        prev = d["id"]
        if d.get("after_tile", -1) >= 0:
            add(v, f"tile {d['after_tile']} accepted")
        if ops and d.get("after_sys", -1) >= 0:
            add(v, f"operation {d['after_sys']} done")
    for j, e in enumerate(eg):
        v = f"read-out {j} done"
        need.setdefault(v, [])
        if j:
            add(v, f"read-out {j - 1} done")
        if e.get("after_tile", -1) >= 0:
            add(v, f"tile {e['after_tile']} complete")
        if e.get("after_dma", -1) >= 0:
            add(v, f"transfer {e['after_dma']} done")
        if ops:
            for x in e.get("after_sys", []):
                add(v, f"operation {x} done")
    for lst in (Wops, Rops):
        for n, (i, o) in enumerate(lst):
            v = f"operation {i} done"
            need.setdefault(v, [])
            if n:
                add(v, f"operation {lst[n - 1][0]} done")
            for x in o.get("after_dma", []):
                add(v, f"transfer {x} done")
            for x in o.get("after_ops", []):
                add(v, f"operation {x} done")
            if o.get("after_egress", -1) >= 0:
                add(v, f"read-out {o['after_egress']} done")
    state = {}
    for root in list(need):
        if state.get(root):
            continue
        stack = [(root, iter(need.get(root, [])))]
        state[root] = 1
        while stack:
            v, it = stack[-1]
            nxt = next(it, None)
            if nxt is None:
                state[v] = 2; stack.pop(); continue
            s = state.get(nxt, 0)
            if s == 1:
                names = [x[0] for x in stack]
                return names[names.index(nxt):] + [nxt]
            if s == 0:
                state[nxt] = 1; stack.append((nxt, iter(need.get(nxt, []))))
    return None


def quantities(w):
    """the three untimed quantities of VC5 and the decomposition of the live working set (docs/56 section 5.1); bytes"""
    h = w["hardware"]; WB = h["L0WB"]
    tiles = w["tiles"]
    xf = [d for d in w.get("dma", {}).get("transfers", []) if not d["initial"]]
    data = w.get("dma", {}).get("data", [])
    eg = w.get("egress", [])
    ops = w.get("l1_system", [])
    # ---- content identities, from the data (not from what a planner was told)
    ident, seen = {}, {}
    for d in xf:
        key = (d["kind"], tuple(data[d["data_offset"]:d["data_offset"] + d["words"]]))
        ident[d["id"]] = seen.setdefault(key, len(seen))
    size = {}
    for d in xf:
        size[ident[d["id"]]] = (d["kind"], d["words"] * WB)
    # ---- the live working set at tile granularity: an object is live from the tile that first needs it to the tile that last needs it
    use = {}                                   # identity -> tile ids that use a block of that content
    blk = {}
    for d in xf:
        blk.setdefault((d["kind"], d["block"]), ident[d["id"]])
    for t in tiles:
        for key in (("A", t["a"]), ("B", t["b"])):
            if key in blk:
                use.setdefault(blk[key], []).append(t["id"])
    res_bytes = {t["id"]: 0 for t in tiles}
    for e in eg:
        if e.get("after_tile", -1) in res_bytes:
            res_bytes[e["after_tile"]] += e["words"] * WB
    prof = []
    for t in tiles:
        i = t["id"]
        lw = sum(size[o][1] for o, u in use.items() if size[o][0] == "B" and min(u) <= i <= max(u))
        la = sum(size[o][1] for o, u in use.items() if size[o][0] == "A" and min(u) <= i <= max(u))
        prof.append(dict(tile=i, weights=lw, activations=la, results=res_bytes[i]))
    tot = [p["weights"] + p["activations"] + p["results"] for p in prof] or [0]
    pk = prof[tot.index(max(tot))] if prof else dict(weights=0, activations=0, results=0)
    mx_e = max([e["words"] for e in eg] or [0]) * WB
    reuse = sum(1 for o, u in use.items() if len(u) > 1)
    # ---- footprints and traffic
    spans = sorted((o["address"] // WB, o["address"] // WB + o["words"]) for o in ops) if ops else []
    touched, end = 0, -1
    for a, b in spans:
        if b > end:
            touched += b - max(a, end); end = b
    top = max([b for a, b in spans] or [0])
    q = dict(live_working_set_peak=max(tot), live_working_set_mean=round(sum(tot) / len(tot)), live_at_peak=dict(resident_weights=pk["weights"], resident_activations=pk["activations"], live_results=pk["results"]),
             double_buffering_requirement=2 * mx_e + max([d["words"] for d in xf] or [0]) * WB,
             distinct_operand_bytes=sum(s for _, s in size.values()), distinct_weight_bytes=sum(s for k, s in size.values() if k == "B"), distinct_activation_bytes=sum(s for k, s in size.values() if k == "A"),
             objects=len(size), objects_used_more_than_once=reuse,
             address_footprint_planned=touched * WB, address_extent_planned=top * WB, address_footprint_unique=(sum(d["words"] for d in xf) + sum(-(-e["words"] * WB // 64) * 64 // WB for e in eg)) * WB,
             cumulative_external_to_l1=sum(o["words"] for o in ops if o["kind"] == "W") * WB, cumulative_l1_to_l0=sum(d["words"] for d in xf) * WB, cumulative_l0_to_l1=sum(e["words"] for e in eg) * WB,
             cumulative_l1_to_external=sum(o["words"] for o in ops if o["kind"] == "R") * WB,
             useful_operand_bytes=sum(t["m"] * t["k"] + t["k"] * t["n"] for t in tiles) * ELEMENT_BYTES, l1_bytes=h.get("L1NB", 0) * h.get("L1DEPTH", 0) * WB, l0_bytes=h["L0NB"] * h["L0DEPTH"] * WB)
    q["alignment_overhead"] = q["cumulative_l1_to_l0"] - sum(d.get("payload_bytes", d["words"] * WB) for d in xf)      # words padded to the word size
    return q


def residency(w, times, total=None):
    """ACTUAL RESIDENCY of the L1 from the event times of a run: bytes by state over time (time-weighted mean, peak, and the state at the peak).
    States, exclusive: reserved_unfilled (a refill issued and not acknowledged), in_flight (a refilled block a DMA transfer is reading, or a result being
    written by a read-out or read by a drain), live_weights / live_activations (refilled, a transfer will still read them), live_results (written, the
    drain not yet started), dead (refilled, every reader done, not yet overwritten), free."""
    h = w["hardware"]; WB = h["L0WB"]
    capw = h["L1NB"] * h["L1DEPTH"]
    ops = w["l1_system"]; xf = {d["id"]: d for d in w["dma"]["transfers"]}; eg = w.get("egress", [])
    T = times
    end = total or max([v["done"] for v in T["sys"].values()] + [v["done"] for v in T["egress"].values()] + [v["complete"] for v in T["tiles"].values()])
    ev = []
    seg = lambda a, b, st, n: (ev.append((a, st, n)), ev.append((b, st, -n))) if b > a else None
    Wops = [(i, o) for i, o in enumerate(ops) if o["kind"] == "W"]
    rd = {i: [] for i, _ in Wops}
    for d in xf.values():
        if not d["initial"] and d.get("after_sys", -1) in rd:
            rd[d["after_sys"]].append(d["id"])
    for n, (i, o) in enumerate(Wops):
        t = T["sys"][i]
        a0, a1 = o["address"] // WB, o["address"] // WB + o["words"]
        over = [T["sys"][j]["issue"] for j, q in Wops[n + 1:] if q["address"] // WB < a1 and a0 < q["address"] // WB + q["words"]]
        gone = min(over) if over else end
        kind = "live_weights" if xf[o["dma"]]["kind"] == "B" else "live_activations"
        seg(t["issue"], t["done"], "reserved_unfilled", o["words"])
        cur = t["done"]
        for r in sorted(rd[i], key=lambda r: T["dma"][r]["acc"]):
            a, b = T["dma"][r]["acc"], T["dma"][r]["done"]
            seg(cur, max(cur, a), kind, o["words"]); seg(max(cur, a), max(cur, b), "in_flight", o["words"]); cur = max(cur, b)
        seg(cur, max(cur, gone), "dead", o["words"])
    for i, o in enumerate(ops):
        if o["kind"] != "R":
            continue
        e = T["egress"][o["egress"]]; t = T["sys"][i]
        seg(e["acc"], e["done"], "in_flight", o["words"]); seg(e["done"], max(e["done"], t["issue"]), "live_results", o["words"]); seg(max(e["done"], t["issue"]), max(e["done"], t["done"]), "in_flight", o["words"])
    ev.sort()
    names = ("reserved_unfilled", "in_flight", "live_weights", "live_activations", "live_results", "dead")
    cur = {k: 0 for k in names}; area = {k: 0 for k in names}; last = 0
    peak, at_peak, upeak, at_upeak = -1, None, -1, None
    for t, st, n in ev:
        if t > last:
            for k in names:
                area[k] += cur[k] * (t - last)
            occ = sum(cur.values()); useful = occ - cur["dead"]
            if occ > peak:
                peak, at_peak = occ, dict(cur)
            if useful > upeak:
                upeak, at_upeak = useful, dict(cur)
            last = t
        cur[st] += n
    B = lambda x: x * WB
    mean = {k: round(B(area[k]) / max(1, end)) for k in names}
    return dict(l1_bytes=B(capw), duration_cycles=end, mean_bytes=mean, mean_useful_bytes=sum(v for k, v in mean.items() if k != "dead"), mean_occupied_bytes=sum(mean.values()),
                peak_occupied_bytes=B(max(peak, 0)), at_peak_occupied={k: B(v) for k, v in (at_peak or {}).items()}, peak_useful_bytes=B(max(upeak, 0)), at_peak_useful={k: B(v) for k, v in (at_upeak or {}).items()},
                free_bytes_mean=B(capw) - sum(mean.values()))
