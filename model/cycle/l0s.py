"""Phase 5.2.4b compiler track (docs/55): a lightweight executable tile scheduler on top of the memory contract.

Not a compiler back end. Given the tiles of a workload (in the order they are to run) and a memory contract, `plan`
decides where every operand block lives in L0 and when the DMA brings it there, and emits what the RTL bench executes:

  slots        L0 is divided into NS equal slots (each fits the largest operand block of the workload) followed by the
               result regions. A block instance occupies one slot from its transfer until the slot is given to another
               block.
  residency    L0 residency (the block is in a slot) is distinct from operand-context residency (the engine holds the
               block in one of its operand contexts after a tile loaded it). A tile reads a block from L0 only if the
               tile before it in its partition used another block of that kind; otherwise it reuses the context
               (weight-stationary and activation-stationary workloads fall out of this rule, no special case).
  release      when a slot may be overwritten: `early` = when the last tile that READS the instance from L0 has been
               accepted by the engine (the block is then in an operand context, L0 no longer needs it); `last` = when the
               last tile that USES the block at all has been accepted.
  transfers    one DMA transfer per block instance, in the order the tiles need them (which alternates the partitions
               of a SPLIT workload: staggered partition scheduling). A transfer carries a precondition: the tile whose
               acceptance frees its slot (-1: the slot is empty). That precondition is the overwrite protection: the DMA
               sequencer does not hand the transfer to the DMA before it holds.
  prefetch     with more slots than one tile needs, transfers run ahead of the tiles (double buffering = slots for two
               tiles' operands).
  dependencies a chained tile's A block is its producer's result region (no slot, no transfer); the sequencer holds the
               tile until the producer has committed.

Policies (`POLICIES`): `naive` (one tile's operands in L0 at a time, a slot is kept until the block's last use),
`compiler` (double buffering, early release), and explicit reference schedules given by hand per workload.

Evidence class of `stats`: ANALYTICAL. The schedules are executed by tb/mx/tb_mxs.sv (RTL_SIMULATED) and by the cycle
model (CYCLE_SIMULATED).
"""
from __future__ import annotations

import math

from . import l0c

ELEM = l0c.ELEM


def _ctx_key(j, kind):
    """the operand contexts a tile's block goes into: the engine reuses a block that the previous tile of the same key used"""
    if kind == "A":
        return ("A", "full" if j["full"] else j["part"])
    return ("B", 1 if (j["part"] == 1 and not j["shared"]) else 0)


def footprint(kind, rows, cols, C, bus):
    """bytes of a block in a slot under the padded layout: an A row per beat, B rows in slots of C elements"""
    align = lambda x, a: (x + a - 1) // a * a
    stride = align(ELEM * cols, bus) if kind == "A" else ELEM * C
    return stride, align(stride * rows, bus)


def needs_per_tile(jobs):
    """operand blocks one round of the workload reads at most (FULL: A and B; SPLIT: both partitions)"""
    return 2 * len({j["part"] for j in jobs})


def plan(jobs, ct, C, slots, release="early", order="ab", warm=False, fmt="f32", explicit=None) -> dict:
    """-> {lay, sched, resmap, results, ops, stats}. slots: number of L0 slots; explicit: {(kind, block): slot} to pin blocks by hand."""
    l0, WB, bus = ct["l0"], ct["l0"]["bank_word_bytes"], ct["feeder"]["bus_bytes"]
    NB, DEPTH, MAP = l0["banks"], l0["bank_depth_words"], l0["address_map"]
    L0 = dict(NB=NB, DEPTH=DEPTH, MAP=MAP)
    T = l0c.tensors_of(jobs, C)
    TT = {(t["kind"], t["block"]): t for t in T}
    fp = {k: footprint(k[0], t["rows"], t["cols"], C, bus) for k, t in TT.items() if t.get("src") is None}
    slot_bytes = max(v[1] for v in fp.values())
    # ---- which tile reads which block from L0, and every use
    last_use, ctx_last, reads = {}, {}, []            # reads: (tile, kind, block) in the order the tiles need them
    reuse = 0
    for j in jobs:
        for kind in (("A", "B") if order == "ab" else ("B", "A")):
            blk = j["a"] if kind == "A" else j["b"]
            key = (kind, blk)
            last_use[key] = j["tile"]
            ck = _ctx_key(j, kind)
            if kind == "A" and j.get("src") is not None:
                ctx_last[ck] = blk
                continue
            if ctx_last.get(ck) == blk:
                reuse += 1
            else:
                reads.append((j["tile"], kind, blk))
            ctx_last[ck] = blk
    nxt = {}                                          # (kind, block) -> tiles that read it from L0, in order
    for t, kind, blk in reads:
        nxt.setdefault((kind, blk), []).append(t)
    # ---- slot allocation in need order
    owner = [None] * slots                            # per slot: dict(key, release) of the instance in it
    alive, ops, P = {}, [], {}
    reloads = 0
    seen = set()
    for t, kind, blk in reads:
        key = (kind, blk)
        if key in alive:                              # still in its slot: this tile reads it again
            inst = owner[alive[key]]
            inst["release"] = max(inst["release"], t if release == "early" else last_use[key])
            continue
        future = [x for x in nxt[key] if x >= t]
        rel = (t if release == "early" else last_use[key])
        if explicit and key in explicit:
            s = explicit[key]
        else:
            # the slot that is free first; among those, the one whose block is read again latest (or never)
            def cost(i):
                o = owner[i]
                if o is None:
                    return (-1, 0, i)
                later = [x for x in nxt[o["key"]] if x > t]
                return (o["release"], -(later[0] if later else 1 << 30), i)
            s = min(range(slots), key=cost)
        pre = -1 if owner[s] is None else owner[s]["release"]
        if pre >= t:
            raise ValueError(f"tile {t} needs {kind}{blk} but no slot is free before it: {slots} slots are too few")
        if owner[s] is not None:
            alive.pop(owner[s]["key"], None)
        owner[s] = dict(key=key, release=rel)
        alive[key] = s
        stride, size = fp[key]
        tt = TT[key]
        reloads += key in seen
        seen.add(key)
        P[key] = dict(tt, base=s * slot_bytes, stride=stride, size=size, group=None, swizzle=False, l0slot=s)
        words = [l0c._phys(s * slot_bytes // WB + i, L0, None, False) for i in range(size // WB)]
        ops.append(dict(id=len(ops), kind=kind, blk=blk, slot=s, base=s * slot_bytes // WB, words=size // WB, pre=pre, init=bool(warm and pre < 0), payload=tt["payload_bytes"], tile=t,
                        banks=[(w % NB) if MAP == 0 else (w // DEPTH) for w in words]))
    if len({(o["kind"], o["blk"]) for o in ops}) != len(ops):
        raise ValueError("a block would be transferred twice: the bench addresses a block by one region (use more slots or release='last')")
    # ---- result regions after the slots; chained A blocks alias them
    res = l0c.results_of(jobs, fmt)
    slot_r = ct["write"]["lanes_per_client"] * WB
    align = lambda x, a: (x + a - 1) // a * a
    cur = align(slots * slot_bytes, slot_r)
    r0 = cur
    for t in res["regions"]:
        P[("R", t["block"])] = dict(t, base=cur, stride=slot_r, size=slot_r * t["rows"], group=None, swizzle=False)
        cur += slot_r * t["rows"]
    for t in T:
        if t.get("src") is not None:
            rp = P[("R", res["of"][t["src"]])]
            assert slot_r == bus and rp["elem"] == ELEM and (rp["rows"], rp["cols"]) == (t["rows"], t["cols"])
            P[("A", t["block"])] = dict(t, base=rp["base"], stride=slot_r, size=rp["size"], group=None, swizzle=False, alias=("R", rp["block"]))
    cap = NB * DEPTH * WB
    lay = dict(policy="slots", placements=P, WB=WB, l0=L0, group=None, bytes_allocated=cur, words_used=cur // WB, capacity_words=NB * DEPTH, fits=cur <= cap, share_of_capacity=cur / cap,
               payload_bytes=sum(o["payload"] for o in ops), utilization=sum(o["payload"] for o in ops) / max(1, sum(o["words"] for o in ops) * WB),
               results=dict(row_slot_bytes=slot_r, bytes_allocated=cur - r0, payload_bytes=sum(t["payload_bytes"] for t in res["regions"]), regions=len(res["regions"]), group=None, first_word=r0 // WB,
                            words_used=(cur - r0) // WB, separate_space=False))
    sched = l0c.schedule(lay, ct)
    rm = l0c.resmap(lay, res, jobs)
    dma_bytes = sum(o["words"] for o in ops if not o["init"]) * WB
    nt = len(jobs)
    stats = dict(slots=slots, slot_bytes=slot_bytes, operand_bytes_allocated=slots * slot_bytes, result_bytes_allocated=cur - r0, capacity_bytes=cap, share_of_capacity=cur / cap, fits=cur <= cap,
                 transfers=len(ops), initial_transfers=sum(o["init"] for o in ops), initial_resident_bytes=sum(o["words"] for o in ops if o["init"]) * WB, dma_bytes=dma_bytes,
                 dma_payload_bytes=sum(o["payload"] for o in ops if not o["init"]), l0_loads=len(reads), context_reuses=reuse, reloads=reloads,
                 operand_bytes_all_tiles=sum(o["words"] for o in ops) * WB, times_l0_capacity=sum(o["words"] for o in ops) * WB / cap, dma_bytes_per_tile=dma_bytes / nt,
                 tiles_of_operands_in_slots=slots / needs_per_tile(jobs), release=release, order=order, warm=bool(warm))
    return dict(lay=lay, sched=sched, resmap=rm, results=res, ops=ops, stats=stats)


def op_words(pl_lay, key, blocks):
    """the words of one block in logical order (what the DMA's source stream carries): [bytes(WB)]"""
    lay = dict(pl_lay, placements={key: pl_lay["placements"][key]})
    mem = l0c.image(lay, blocks)
    pl, WB = pl_lay["placements"][key], pl_lay["WB"]
    return [bytes(mem.get(pl["base"] // WB + i, bytes(WB))) for i in range(pl["size"] // WB)]


def start_image(pl, blocks):
    """L0 at the start: the blocks of the initial transfers (warm start) and stale data in the result regions"""
    lay = pl["lay"]
    keep = {k: v for k, v in lay["placements"].items() if k[0] == "R" or any(o["init"] and (o["kind"], o["blk"]) == k for o in pl["ops"])}
    return l0c.image(dict(lay, placements=keep), blocks)


def write_dma(pl, blocks, path):
    """the file tb/mx/tb_mxs.sv reads with +dmafile: O id kind block slot base words pre glg g0 init payload, then one line W <hex> per word (most significant byte first)"""
    l0 = pl["lay"]["l0"]
    glg = int(math.log2(l0["NB"]))
    with open(path, "w") as fh:
        for o in pl["ops"]:
            fh.write(f"O {o['id']} {0 if o['kind'] == 'A' else 1} {o['blk']} {o['slot']} {o['base']} {o['words']} {o['pre']} {glg} 0 {int(o['init'])} {o['payload']}\n")
            if not o["init"]:
                for w in op_words(pl["lay"], (o["kind"], o["blk"]), blocks):
                    fh.write(f"W {bytes(reversed(w)).hex()}\n")


def bound(pl, jobs, rate, t_matrix):
    """the interval the DMA link allows: bytes the schedule transfers per round / link rate, against the matrix interval [ANALYTICAL]"""
    rounds = len(jobs) / len({j["part"] for j in jobs})
    per_round = pl["stats"]["dma_bytes"] / rounds
    return dict(dma_bytes_per_round=per_round, link_interval=per_round / rate if rate else None, matrix_interval=t_matrix, interval=max(t_matrix, per_round / rate) if rate else None)
