"""Traffic of a workload across every memory boundary of the PE (PE-1.5b, XB0; docs/56 section 4.1). ANALYTICAL: counted from the workload file and
the plan, no simulation. Units: bytes (and words of `word_bytes` where a link moves words).

Boundaries, outside to inside:   external -> L1 (refill)   L1 -> L0 (DMA-IN)   L0 -> array (operand loads)   array -> L0 (result writeback)
                                 L0 -> L1 (read-out)       L1 -> external (drain)
Kinds: WEIGHT = K x N operands (kind B), ACTIVATION = M x K operands (kind A), RESULT = M x N products (binary32).
"""
from model.config import WorkloadView, ELEMENT_BYTES

RESULT_BYTES = 4      # a result element is a binary32


def traffic(w):
    v = w if isinstance(w, WorkloadView) else WorkloadView(w)
    cfg, WB = v.cfg, v.cfg.word_bytes
    used = v.operand_bytes_used()
    tw = v.transfer_words()
    ops = v.w.get("l1_system") or []
    kind_of = {d["id"]: d["kind"] for d in v.transfers}
    ref = dict(A=0, B=0)
    for o in ops:
        if o["kind"] == "W":
            ref[kind_of.get(o.get("dma"), "B")] += o["words"]
    drained = sum(o["words"] for o in ops if o["kind"] == "R")
    # operand loads from the L0: a block that is still in an engine context is not loaded again (two contexts per kind; consecutive use of one block)
    loads = dict(A=0, B=0); last = {}
    for t in v.tiles:
        for kind, blk, nbytes in (("A", t["a"], t["m"] * t["k"] * ELEMENT_BYTES), ("B", t["b"], t["k"] * t["n"] * ELEMENT_BYTES)):
            key = (kind, t["partition"] if kind == "A" or not t.get("shared_b") else 0)
            if last.get(key) != blk:
                loads[kind] += nbytes
            last[key] = blk
    res = sum(t["m"] * t["n"] for t in v.tiles) * RESULT_BYTES
    b = dict(
        external_to_l1=dict(weight=ref["B"] * WB, activation=ref["A"] * WB),
        l1_to_l0=dict(weight=tw["B"] * WB, activation=tw["A"] * WB),
        l0_to_array=dict(weight=loads["B"], activation=loads["A"]),
        array_to_l0=dict(result=res),
        l0_to_l1=dict(result=v.result_words() * WB),
        l1_to_external=dict(result=drained * WB))
    tot = {k: sum(x.values()) for k, x in b.items()}
    macs = v.useful_macs
    div = lambda a, c: (a / c) if c else None
    return dict(useful_macs=macs, bytes=b, total_bytes=tot, operand_bytes_used_by_the_tiles=used,
                arithmetic_intensity_macs_per_byte={k: div(macs, x) for k, x in tot.items()},
                reuse=dict(l0_operand_reuse=div(used["weight"] + used["activation"], (tw["A"] + tw["B"]) * WB),      # bytes the tiles use per byte the DMA brings into the L0
                           weight_reuse_in_l0=div(used["weight"], tw["B"] * WB), activation_reuse_in_l0=div(used["activation"], tw["A"] * WB),
                           l1_reuse=div((tw["A"] + tw["B"]), ref["A"] + ref["B"]),                                  # words the DMA reads from the L1 per word refilled into it (1: a staging store; more: the L1 as a cache)
                           context_reuse=div(used["weight"] + used["activation"], loads["A"] + loads["B"])),
                padding_bytes=dict(l1_to_l0=(tw["A"] + tw["B"]) * WB - sum(d.get("payload_bytes", d["words"] * WB) for d in v.transfers if not d["initial"])))
