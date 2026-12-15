"""Arena-level planning for the feasibility study PE-1.5d.0 (docs/63 section 7; docs/64). EXPLORATORY: a software planner under the restrictions an
ownership table of a few entries would impose; no hardware exists for it.

    plan = make_plan(w, cfg)        the same plan format as model/planner/plan.py (which is unchanged), so that PL.apply, the checker and the models run it

An ARENA is one entry of the proposed region table (docs/60): a contiguous range that is acquired, written, SEALED and released as a whole.
  - nothing in an arena is readable before the arena is sealed: a transfer waits for the LAST refill of its arena, a drain for the LAST read-out of its arena;
  - nothing in an arena is rewritten before the arena is released: a refill or a read-out into a reused arena waits for every reader of its last generation;
  - at most `entries` arenas exist at one time, by construction: the table is divided into operand arenas, weight-cache arenas and result arenas.

cfg:  operand_arenas, operand_tiles      stream arenas: the blocks that `operand_tiles` consecutive tiles first need go into one arena generation
      result_arenas, result_readouts     `result_readouts` consecutive read-outs per arena generation
      cache_arenas                       0: every operand block is streamed. More: K x N blocks (weights) live in `cache_arenas` arenas of equal size with
                                         whole-arena least-recently-used eviction and reuse by content; the M x K blocks stay in the stream arenas
"""
from model.planner.plan import PlanError, objects, _up


def make_plan(w, cfg, capw=None):
    h = w["hardware"]; WB = h["L0WB"]
    capw = capw or h["L1NB"] * h["L1DEPTH"]
    xf = sorted(w.get("dma", {}).get("transfers", []), key=lambda d: d["id"])
    if any(d["initial"] for d in xf):
        raise PlanError("a block is in the L0 from the start: the staging plan needs every operand to pass the L1")
    eg = w.get("egress", [])
    tiles = w["tiles"]
    Ro, nt, Rr, nr, Rc = cfg["operand_arenas"], cfg["operand_tiles"], cfg["result_arenas"], cfg["result_readouts"], cfg.get("cache_arenas", 0)
    # seal = "progressive": an ALTERNATIVE to whole-arena sealing that is NOT in the contract (docs/64 section 6): a block is readable as soon as it is in
    # (a sealed-up-to mark per arena); acquisition, eviction and release stay per arena
    prog = cfg.get("seal") == "progressive"
    # ---- the tile that first needs a transfer: arena generations follow tile boundaries, so that the tiles of a generation need only its blocks
    first = {}
    for d in xf:
        f = "a" if d["kind"] == "A" else "b"
        us = [t["id"] for t in tiles if t[f] == d["block"] and t["id"] > d.get("after_tile", -1)]
        first[d["id"]] = min(us) if us else (max(first.values()) if first else 0)
    order = {t["id"]: n for n, t in enumerate(sorted(tiles, key=lambda t: t["id"]))}
    stream = [d for d in xf if not (Rc and d["kind"] == "B")]
    cache = [d for d in xf if Rc and d["kind"] == "B"]
    gens = {}
    for d in stream:
        gens.setdefault(order[first[d["id"]]] // nt, []).append(d)
    gl = [gens[k] for k in sorted(gens)]
    S_op = _up(max([sum(d["words"] for d in g) for g in gl] or [0])) if gl else 0
    rg = [list(range(i, min(i + nr, len(eg)))) for i in range(0, len(eg), nr)]
    S_res = _up(max([sum(eg[j]["words"] for j in g) for g in rg] or [0])) if rg else 0
    if not eg:
        Rr = 0
    used = (Ro * S_op if gl else 0) + Rr * S_res
    S_c, cw = 0, 0
    if Rc:
        bw = max([d["words"] for d in cache] or [0])
        if cache and len({d["words"] for d in cache}) != 1:
            raise PlanError("the weight-cache arenas need K x N blocks of one size")
        cw = ((capw - used) // Rc) // bw if bw else 0          # blocks per cache arena
        S_c = cw * bw
        if cache and cw < 1:
            raise PlanError(f"no room for a weight block in a cache arena ({capw - used} words left for {Rc} arenas of blocks of {bw})")
    if used + Rc * S_c > capw or (gl and Ro < 1) or (eg and Rr < 1):
        raise PlanError(f"the arenas need {used + Rc * S_c} words of {capw}")
    base_op, base_c, base_res = 0, Ro * S_op if gl else 0, (Ro * S_op if gl else 0) + Rc * S_c
    # ---- events in transfer order: an arena generation is refilled when its first transfer comes up
    ev = {}                                    # transfer id -> the refills to emit before it: [(transfer, address, deps)]
    dma = {}
    arenas = []                                # for the statistics: (kind, arena, [transfer ids], words)
    last_readers = {}                          # arena key -> transfer ids that read its last generation
    seal_of = {}                               # transfer id -> the transfer whose refill is the last of its arena generation
    for n, g in enumerate(gl):
        a = n % Ro
        dep = sorted(last_readers.get(("o", a), []))[-1:]
        off = 0
        for d in g:
            ev.setdefault(g[0]["id"], []).append((d, base_op + a * S_op + off, dep))
            dma[d["id"]] = dict(l1_phys=(base_op + a * S_op + off) * WB)
            seal_of[d["id"]] = d["id"] if prog else g[-1]["id"]
            off += d["words"]
        last_readers[("o", a)] = [d["id"] for d in g]
        arenas.append(("operand", a, [d["id"] for d in g], off))
    st = dict(refills=0, hits=0, evictions=0, refetches=0, evicted_before_reuse=0, hole_words_max=0, operand_regions_max=Ro + Rc, result_regions_max=Rr)
    if cache:
        obj = objects(w)
        ident = [obj.get((d["kind"], d["block"]), f"B#{d['id']}") for d in cache]
        C = [dict(objs={}, used=-1, readers=[], last=None, fresh=set()) for _ in range(Rc)]      # objs: identity -> (address, the transfer whose refill wrote it)
        ever = set()
        i = 0
        while i < len(cache):
            d, key = cache[i], ident[i]
            hit = next((c for c in C if key in c["objs"]), None)
            if hit is not None:
                addr, src = hit["objs"][key]
                dma[d["id"]] = dict(l1_phys=addr * WB, reads=src); seal_of[d["id"]] = src if prog else hit["last"]
                hit["readers"].append(d["id"]); hit["used"] = i
                if key in hit["fresh"]:
                    hit["fresh"].discard(key)          # the first use of a block that was fetched ahead with its arena: not a reuse
                else:
                    st["hits"] += 1
                i += 1
                continue
            # a miss: a new generation of the least recently used arena, filled with this block and the next distinct blocks that are not resident
            v = min(range(Rc), key=lambda c: C[c]["used"])
            if C[v]["objs"]:
                st["evictions"] += len(C[v]["objs"])
            resident = {k for c in C if c is not C[v] for k in c["objs"]}
            take, seen = [], set()
            for j in range(i, len(cache)):
                if ident[j] not in resident and ident[j] not in seen:
                    take.append(j); seen.add(ident[j])
                    if len(take) == cw:
                        break
            dep = sorted(C[v]["readers"])[-1:]
            objs = {}
            for n_, j in enumerate(take):
                x = cache[j]
                addr = base_c + v * S_c + n_ * x["words"]
                ev.setdefault(d["id"], []).append((x, addr, dep))
                objs[ident[j]] = (addr, x["id"])
                if ident[j] in ever:
                    st["refetches"] += 1
                ever.add(ident[j])
            st["evicted_before_reuse"] += len(C[v]["fresh"])          # blocks fetched ahead and evicted unread
            C[v] = dict(objs=objs, used=i, readers=[], last=cache[take[-1]]["id"], fresh=set(objs))
            arenas.append(("weight cache", v, [cache[j]["id"] for j in take], len(take) * d["words"]))
    # ---- the refills in list order (the system side issues them in order); a transfer waits for the last refill of its arena generation
    ops, op_of = [], {}
    for d in xf:
        for x, addr, dep in ev.get(d["id"], []):
            ops.append(dict(kind="W", address=addr * WB, words=x["words"], data_offset=x["data_offset"], dma=x["id"], after_dma=list(dep)))
            op_of[x["id"]] = len(ops) - 1; st["refills"] += 1
    for d in xf:
        dma[d["id"]]["after_sys"] = op_of[seal_of[d["id"]]]
        dma[d["id"]].pop("reads", None)
    nw = len(ops)
    egp, trig = {}, {}
    for n, g in enumerate(rg):
        a = n % Rr
        prev = rg[n - Rr] if n >= Rr else []
        off = 0
        for j in g:
            egp[j] = dict(l1_phys=(base_res + a * S_res + off) * WB, after_sys=[nw + prev[-1]] if prev else [])
            trig[j] = g[-1]
            off += eg[j]["words"]
        arenas.append(("result", a, list(g), off))
    for j, e in enumerate(eg):
        ops.append(dict(kind="R", address=egp[j]["l1_phys"], words=e["words"], egress=j, after_egress=trig[j], virtual=e["l1_address"]))
    gen = len(arenas)
    st.update(drains=len(eg), drains_released_early_for_space=0, arena_generations=gen, control_operations=3 * gen,
              operand_arena_words=S_op, cache_arena_words=S_c, cache_arena_blocks=cw, result_arena_words=S_res, words_in_arenas=used + Rc * S_c,
              arena_fill_mean=round(sum(a[3] for a in arenas) / max(1, sum({"operand": S_op, "weight cache": S_c, "result": S_res}[a[0]] for a in arenas)), 4))
    return dict(policy=dict(cfg, alloc="arena"), l1_words=capw, operand_region_words=base_res, result_region_words=Rr * S_res, operations=ops, dma=dma, egress=egp, statistics=st,
                operand_words=sum(d["words"] for d in xf), result_words=sum(e["words"] for e in eg), arenas=[dict(kind=a[0], arena=a[1], members=a[2], words=a[3]) for a in arenas])
