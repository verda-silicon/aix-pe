"""pe2-a0: the PE-2 analytical and roofline model (P2; docs/102 section 2, docs/105 item 9). ANALYTICAL: closed forms; nothing is simulated.

Two parts.
(1) `limits(w, ...)`: LOWER BOUNDS of the cycles of a workload file on its hardware, grouped into the five limits of docs/102. The terms of the pinned
    PE-1.5 model (model/analytical/memory_bounds.py, imported unchanged) are reused; three terms are new. Every term is a bound: on a correct RTL run the
    measured cycles are never below it (checked on every record by tools/pe2_analytical.py).
        A-C  compute          matrix   the array: tiles of a partition at least k + n - 1 apart; the last drains m rows            (pinned)
                              feeder   one operand-load port: the loads of all tiles are serial; a block still in a context is not reloaded   (NEW)
        A-L  L1 bandwidth     dma_in, dma_out, l1_banks                                                                            (pinned)
        A-X  external bandw.  external the refilled words through the external interface, with its duty                           (pinned)
        A-S  storage          l1_fill  the L1 must hold what is resident at once: words refilled into a region that is reused cannot pass faster
                                       than the region is freed; reported as the capacity ratio, and as a bound only through the plan  (see `storage`)
        A-H  latency hiding   ext_slots every refill holds one of min(in-flight, credits) places for at least latency + its data time:
                                       sum(latency + words / width) / places                                                        (NEW)
(2) closed forms on CLASS DEFINITIONS (no workload file), for the scaling table and the requirements of docs/105 item 9: `tile`, `kacc`, `requirements`,
    `scale_point`. Units: cycles, bytes, 16-bit operand elements (2 bytes), binary32 results (4 bytes), accumulator elements (48-bit window; stored as
    ACC_BYTES when spilled: an ASSUMPTION of this model, the window plus its flags rounded up to whole bytes).
APPLICABILITY: the bounds hold for the existing subsystem and any sequencer (they do not depend on the order of independent tiles). The class forms
assume FULL mode, one partition, tiles of one shape, and are for trends across sizes, not for a prediction of cycles.
"""
import math

from model.analytical import memory_bounds as MB, traffic as TF
from model.config import WorkloadView

VERSION = "pe2-a0.1"
ELEMENT_BYTES, RESULT_BYTES, ACC_BYTES = 2, 4, 8      # ACC_BYTES: 48-bit window + sticky flags, stored in 8 bytes (assumption)
GROUP = {"matrix": "A-C compute", "feeder": "A-C compute", "dma_in": "A-L L1 bandwidth", "dma_out": "A-L L1 bandwidth", "l1_banks": "A-L L1 bandwidth", "external": "A-X external bandwidth",
         "ext_slots": "A-H latency hiding"}


def limits(w, ext=None, latency=0, in_flight=2, credits=4):
    """-> the lower-bound terms, the five limits and the binding one. ext: model.cycle.sched.Ext or None; latency: external request latency in cycles"""
    v = w if isinstance(w, WorkloadView) else WorkloadView(w)
    b = MB.bounds(v, ext)
    lo = dict(b["lower_terms"])
    # feeder: one load port per NP; loads are serial on it. A block already in a context of its kind (consecutive use) is not loaded again.
    last, beats = {}, 0
    for t in v.tiles:
        for kind, blk in (("A", t["a"]), ("B", t["b"])):
            key = (kind, t["partition"] if kind == "A" or not t.get("shared_b") else 0)
            if last.get(key) != blk:
                beats += v.beats.get((kind, blk), 0)
            last[key] = blk
    lo["feeder"] = -(-beats // max(1, v.cfg.hw.get("NP", 1)))
    ops = [o for o in (v.w.get("l1_system") or []) if o["kind"] == "W"]
    if ops:
        width = ext.width if ext is not None else v.cfg.ext_width
        places = max(1, min(in_flight, credits))
        lo["ext_slots"] = math.ceil(sum(latency + o["words"] / max(1, width) for o in ops) / places)
    five = {}
    for k, x in lo.items():
        five[GROUP[k]] = max(five.get(GROUP[k], 0), x)
    cap = v.cfg.l1_banks * v.cfg.hw.get("L1DEPTH", 0)
    refilled = sum(o["words"] for o in ops)
    storage = dict(l1_capacity_words=cap, words_refilled=refilled, refill_to_capacity=round(refilled / cap, 3) if cap else None)      # > 1: the L1 is refilled more than once: regions are reused (capacity-bound)
    lower = max(lo.values())
    return dict(version=VERSION, lower=lower, terms=lo, five=five, binding_term=max(lo, key=lo.get), binding_limit=GROUP[max(lo, key=lo.get)], storage=storage, traffic=TF.traffic(v)["total_bytes"], useful_macs=v.useful_macs,
                peak_macs_per_cycle=v.cfg.peak_macs_per_cycle)


# ---------------------------------------------------------------- closed forms on class definitions
def tile(m, k, n):
    """one engine job: bytes and cycles (the streaming engine's closed forms)"""
    return dict(macs=m * k * n, a_bytes=m * k * ELEMENT_BYTES, b_bytes=k * n * ELEMENT_BYTES, result_bytes=m * n * RESULT_BYTES, interval=k + n - 1, drain=m)


def kacc(m, n, k_total, kb, mode):
    """a product of inner dimension k_total executed as G = ceil(k_total / kb) K-blocks, per accumulation mechanism (docs/108). -> cycles of the array for the
    product in steady state, bytes crossing each boundary for RESULTS and partial sums, accumulator-precision storage, conversions (roundings) of the result"""
    G = math.ceil(k_total / kb); res = m * n * RESULT_BYTES; acc = m * n * ACC_BYTES
    if mode == "single":          # one job: only if k_total <= KMAX (the existing engine)
        return dict(blocks=1, array_cycles=k_total + n - 1, result_bytes_to_l0=res, result_bytes_exported=res, partial_bytes_l0=0, acc_storage_bytes=0, roundings=1)
    if mode == "export":          # KA-3: every block converted and exported; combined outside the PE
        return dict(blocks=G, array_cycles=G * (kb + n - 1), result_bytes_to_l0=G * res, result_bytes_exported=G * res, partial_bytes_l0=0, acc_storage_bytes=0, roundings=G)
    if mode == "b32":             # KA-2: every block converted; combined in binary32 inside the PE: read the partial, write the sum
        return dict(blocks=G, array_cycles=G * (kb + n - 1), result_bytes_to_l0=G * res, result_bytes_exported=res, partial_bytes_l0=(G - 1) * 2 * res, acc_storage_bytes=0, roundings=G)
    if mode == "resident":        # KA-1: accumulator rows stay in the engine between the blocks; one drain, one rounding
        return dict(blocks=G, array_cycles=G * kb + n - 1, result_bytes_to_l0=res, result_bytes_exported=res, partial_bytes_l0=0, acc_storage_bytes=0, roundings=1)
    if mode == "spill":           # accumulator-precision spill to PE-local storage and reload between blocks; one rounding
        return dict(blocks=G, array_cycles=G * (kb + n - 1) + (G - 1) * m, result_bytes_to_l0=res, result_bytes_exported=res, partial_bytes_l0=(G - 1) * 2 * acc, acc_storage_bytes=acc, roundings=1)
    raise ValueError(mode)


def requirements(rate_bytes, op_bytes, ext_bytes_per_cycle, latency, read_latency=1, request_words=16, word_bytes=64, lanes=4):
    """what it takes to HIDE latency at a consumption rate (bytes per cycle the array needs when it is compute-bound):
    bandwidth-delay product, in-flight operations and credits, prefetch storage, outstanding L1 requests"""
    data = op_bytes / ext_bytes_per_cycle                                   # cycles of one operation's data
    in_flight = math.ceil(rate_bytes * (latency + data) / op_bytes) if op_bytes else 0
    return dict(bandwidth_delay_product_bytes=ext_bytes_per_cycle * latency,           # bytes the link could have carried during one latency: what must already be under way
                in_flight_operations_needed=in_flight, credits_needed=in_flight,       # one credit per operation in flight
                prefetch_storage_bytes=math.ceil(rate_bytes * latency) + op_bytes,     # what must be resident ahead of use to ride out one latency
                external_bandwidth_sufficient=ext_bytes_per_cycle >= rate_bytes,
                l1_outstanding_requests_needed=max(1, math.ceil(min(lanes * word_bytes, rate_bytes) * (read_latency + 1) / (request_words * word_bytes))))


def scale_point(s, klass="stream", kmax=128, banks=8, lanes=4, link_words=4, ext_words=4, latency=0, l1_depth=1024):
    """a class at array size s x s on the organisation the generator gives each scale (banks of s-byte words): the compute rate and what each boundary can carry"""
    m, k, n = {"stream": (s, min(2 * s, kmax), s), "result": (s, max(2, s // 2), s), "weight": (max(1, s // 8), min(2 * s, kmax), s)}[klass]
    t = tile(m, k, n); WB = s
    need = dict(a=t["a_bytes"] / t["interval"], b=(t["b_bytes"] / t["interval"]) if klass != "weight" else 0.0, result=t["result_bytes"] / t["interval"])      # bytes per cycle at the compute bound
    if klass == "result":
        need["a"] = need["b"] = 0.0
    carry = dict(l1_to_l0=min(link_words, lanes, banks) * WB, l0_to_l1=min(link_words, lanes, banks) * WB, external=ext_words * WB)
    operand, result = need["a"] + need["b"], need["result"]
    ratios = dict(operand_over_dma_in=operand / carry["l1_to_l0"], result_over_dma_out=result / carry["l0_to_l1"], operand_over_external=operand / carry["external"], result_over_external=result / carry["external"])
    binding = max(ratios, key=ratios.get)
    return dict(size=s, klass=klass, tile=(m, k, n), word_bytes=WB, peak_macs_per_cycle=s * s, mapping_efficiency=round(t["macs"] / t["interval"] / (s * s), 4), interval=t["interval"], need_bytes_per_cycle={a: round(b, 2) for a, b in need.items()},
                carry_bytes_per_cycle=carry, demand_over_supply={a: round(b, 3) for a, b in ratios.items()}, compute_bound=all(v <= 1 for v in ratios.values()), tightest_boundary=binding,
                l1_bytes=banks * l1_depth * WB, tiles_of_operands_the_l1_holds=round(banks * l1_depth * WB / (t["a_bytes"] + t["b_bytes"]), 1),
                latency_hiding=requirements(operand, t["a_bytes"] + t["b_bytes"], carry["external"], latency, word_bytes=WB, lanes=lanes) if latency else None)
