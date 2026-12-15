"""Hierarchical Roofline of the PE (PE-1.5b, XB0; docs/54 section 6.1, docs/56 section 4.1; AC-52a). ANALYTICAL.

Three things are kept apart, in useful MACs per cycle:
  THEORETICAL PEAK        R * C: every cell of the array multiplies in every cycle. Reached by no workload.
  MAPPING BOUND           what the tiles of this workload can reach on this array if memory were free: a tile of M x K x N occupies the array for
                          K + N - 1 cycles per tile in steady state (injection plus the skew of the N columns) and does M * K * N MACs. Small M
                          leaves R - M rows idle: this is the small-M limit, a property of the mapping and not of the memory.
  BANDWIDTH ROOFS         at every memory boundary b: arithmetic intensity (MACs per byte across b) times the boundary's bandwidth (bytes per cycle),
                          read and write directions separately; a combined roof where one resource serves both (single-port banks; a shared external link).
The roofline of the workload is the minimum. It is a BOUND on the average rate over the run, not an estimate: overlap, latency and dependencies only
lower the rate. A roof enters it only if the run cannot end before the traffic it counts has passed: operand transfers, read-outs and refills do; the
DRAINS of the last results may end after the run's last cycle, so the drain roof and a duty-averaged external roof are reported as STEADY-STATE roofs
(what a long run converges to) and are not part of the bound. Measured (RTL) and estimated (cycle model) rates are reported beside it by tools/pe1_5b.py, never in its place.
A frequency projection multiplies a rate by an ASSUMED clock frequency; it is not a timing result (no physical timing closure is claimed).
"""
from model.config import WorkloadView
from model.analytical.traffic import traffic


def mapping(v):
    """-> dict(steady_cycles, mapping_rate, mapping_efficiency, mean_rows_used): the array's occupation by the tiles alone"""
    seg = {}
    for t in v.tiles:
        seg.setdefault(t["segment"], {}).setdefault(t["partition"], 0)
        seg[t["segment"]][t["partition"]] += t["k"] + t["n"] - 1
    cyc = sum(max(p.values()) for p in seg.values())
    cfg = v.cfg
    occ = sum((t["k"] + t["n"] - 1) * t["m"] * t["n"] for t in v.tiles) / max(1, sum(t["k"] + t["n"] - 1 for t in v.tiles))
    return dict(steady_cycles=cyc, mapping_rate=v.useful_macs / cyc if cyc else 0.0, mapping_efficiency=(v.useful_macs / cyc / cfg.peak_macs_per_cycle) if cyc else 0.0,
                mean_cells_used=occ, mean_cell_fraction=occ / cfg.peak_macs_per_cycle,
                small_m=dict(mean_m=sum(t["m"] for t in v.tiles) / max(1, len(v.tiles)), rows=cfg.R, row_fraction=sum(t["m"] for t in v.tiles) / max(1, len(v.tiles)) / cfg.R))


def bandwidths(cfg, ext=None, plan=False):
    """bytes per cycle each boundary can move, per direction; None where the boundary is not in the experiment"""
    WB = cfg.word_bytes
    bank = cfg.l1_banks                                           # one read (and, with 1R1W banks, one write) per bank and cycle
    r = dict(l1_to_l0=min(cfg.dma_in_width, cfg.l1_read_lanes, bank) * WB, l0_to_l1=min(cfg.dma_out_width, cfg.l1_write_lanes, bank) * WB,
             l1_shared_accesses=None if cfg.l1_two_port else bank * WB,
             external_to_l1=None, l1_to_external=None, external_shared=None)
    if plan:
        width = ext.width if ext is not None else cfg.ext_width
        duty = ext.duty() if ext is not None else cfg.ext_duty()
        r["external_to_l1"] = min(width, cfg.dma_out_built, cfg.l1_write_lanes, bank) * WB * duty
        r["l1_to_external"] = min(width, cfg.dma_in_built, cfg.l1_read_lanes, bank) * WB * duty
        if ext is not None and ext.shared:
            r["external_shared"] = width * WB * duty
    return r


def roofline(w, ext=None, frequency_hz=None):
    v = w if isinstance(w, WorkloadView) else WorkloadView(w)
    cfg = v.cfg
    tr = traffic(v)
    plan = bool(v.w.get("l1_system"))
    bw = bandwidths(cfg, ext, plan)
    tb, macs = tr["total_bytes"], v.useful_macs
    mp = mapping(v)
    roofs = dict(theoretical_peak=float(cfg.peak_macs_per_cycle), mapping_bound=mp["mapping_rate"])
    for b in ("l1_to_l0", "l0_to_l1"):
        if bw[b] and tb[b]:
            roofs[b] = macs / tb[b] * bw[b]
    if plan and tb["external_to_l1"]:
        # the refills must be in the L1 before the run can end. An interface that is available in intervals is not a rate: the roof uses the cycles it takes
        # until the words have passed (a run shorter than one period may see the interface available all the time), as model/analytical/memory_bounds.py does
        from model.analytical.memory_bounds import _avail_time
        on, per = (ext.on, ext.period) if ext is not None else (cfg.ext_on, cfg.ext_period)
        thr = ext.thr if ext is not None else 0
        width = min(ext.width if ext is not None else cfg.ext_width, cfg.dma_out_built, cfg.l1_write_lanes, cfg.l1_banks)
        cyc = _avail_time(-(-(tb["external_to_l1"] // cfg.word_bytes) // width), on, per)
        if cyc and not thr:
            roofs["external_to_l1"] = macs / cyc
    if bw["l1_shared_accesses"]:
        tot = tb["l1_to_l0"] + tb["l0_to_l1"] + (tb["external_to_l1"] if plan else 0)
        if tot:
            roofs["l1_single_port_banks"] = macs / tot * bw["l1_shared_accesses"]
    rate = min(roofs.values())
    binding = min(roofs, key=roofs.get)
    # NOT roofs of the measured rate: a run's cycles end with its last tile and its last read-out, and the drains of the last results may end later. Reported for the steady state
    steady = {}
    if plan and bw["l1_to_external"] and tb["l1_to_external"]:
        steady["l1_to_external"] = macs / tb["l1_to_external"] * bw["l1_to_external"]
    if plan and bw["external_to_l1"] and tb["external_to_l1"]:
        steady["external_to_l1_duty_average"] = macs / tb["external_to_l1"] * bw["external_to_l1"]
    if bw["external_shared"] and tb["external_to_l1"] + tb["l1_to_external"]:
        steady["external_shared_link"] = macs / (tb["external_to_l1"] + tb["l1_to_external"]) * bw["external_shared"]
    out = dict(useful_macs=macs, roofs_macs_per_cycle=roofs, roofline_macs_per_cycle=rate, binding_roof=binding, roofline_cycles=macs / rate if rate else None, roofline_utilisation=rate / cfg.peak_macs_per_cycle,
               steady_state_roofs_macs_per_cycle=steady, steady_state_roofline=min([rate] + list(steady.values())),
               mapping=mp, bandwidth_bytes_per_cycle=bw, traffic=tr, units="useful MACs per cycle; bytes; bytes per cycle")
    if frequency_hz:
        out["projection"] = dict(assumed_frequency_hz=frequency_hz, roofline_macs_per_second=rate * frequency_hz, note="an ASSUMED frequency; not a timing result")
    return out
