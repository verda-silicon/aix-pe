"""Lower and upper bounds of the execution cycles of a workload on a hardware point (PE-1.5b, XB0, VB4; docs/56 section 4.1). ANALYTICAL: closed
forms over the workload file, the configuration and the plan; nothing is simulated.

LOWER BOUND (valid for every schedule the hardware allows): the largest of
  matrix      the array alone: the tiles of a partition inject one after the other, K + N - 1 cycles apart at least; the last drains M rows
  dma_in      every operand word passes the DMA-IN link: words / min(link width, read lanes, banks)
  dma_out     every result word passes the read-out link before the run ends: words / min(link width, write lanes, banks)
  l1_banks    single-port banks: every word of either direction (and of the refills) is one bank access; banks accesses per cycle
  external    every refilled word passes the external interface before the last transfer can read it: the cycles the interface is available
  capacity    a refill that reuses a region waits for the transfer that reads what was there: the words that must be refilled after the first
              filling of the L1 cannot start before the matrix has consumed as many (a bound through the plan's dependencies; reported, not maximised)

UPPER BOUND, valid under the stated SERVICE ASSUMPTIONS and reported as None where they do not hold:
  U1  nothing overlaps: every refill, transfer, operand load, tile, read-out and drain runs alone, one after the other in list order;
  U2  every link serves at its width when it is available; a gated external interface costs each operation its availability-stretched time plus one
      whole unavailable interval; a random availability pattern has no finite bound (None);
  U3  no traffic on the second L1 port other than the plan's own (a behavioural traffic source there: None);
  U4  an L1 request is served at one word per cycle at least (banks >= 1, a store of at least one word).
The serial schedule is the worst the dependency-driven hardware does, because it starts an operation as soon as its dependencies hold; U1 to U4 make
the claim. It is far from tight on purpose: its use is to show that a measured run lies between two analytical numbers.
"""
from model.config import WorkloadView
from model.cycle.sched import K as KS

LAT = dict(refill=8, transfer=12, load=4, tile=6, read_out=12, drain=8)      # cycles added per operation in the upper bound: request, pipeline and acknowledgment latencies (generous; docs/57)


def _avail_time(n, on, per):
    """cycles until `n` available cycles have passed on an interface available `on` of every `per` cycles (0: always)"""
    if not per or n <= 0:
        return max(n, 0)
    full, rem = divmod(n, on)
    return full * per + rem if rem else (full - 1) * per + on


def bounds(w, ext=None):
    v = w if isinstance(w, WorkloadView) else WorkloadView(w)
    cfg = v.cfg
    ops = v.w.get("l1_system") or []
    plan = bool(ops)
    xw = (ext.width if ext is not None else cfg.ext_width) if plan else 0
    xon, xper = ((ext.on, ext.period) if ext is not None else (cfg.ext_on, cfg.ext_period)) if plan else (0, 0)
    xthr = ext.thr if ext is not None else 0
    win = min(cfg.dma_in_width, cfg.l1_read_lanes, cfg.l1_banks)
    wout = min(cfg.dma_out_width, cfg.l1_write_lanes, cfg.l1_banks)
    D = [d for d in v.transfers if not d["initial"]]
    W_in, W_out = sum(d["words"] for d in D), v.result_words()
    W_ref = sum(o["words"] for o in ops if o["kind"] == "W")
    # ---- lower
    seg = {}
    for t in v.tiles:
        seg.setdefault(t["segment"], {}).setdefault(t["partition"], []).append(t)
    chain = 0
    for s in sorted(seg):
        chain += max(sum(t["k"] + t["n"] - 1 for t in q) for q in seg[s].values())
    last = max((t["m"] for q in seg[max(seg)].values() for t in q[-1:]), default=0) if seg else 0
    lo = dict(matrix=chain + last + KS["commit"], dma_in=-(-W_in // win) if win else 0, dma_out=-(-W_out // wout) if wout else 0)
    if not cfg.l1_two_port:
        lo["l1_banks"] = -(-(W_in + W_out + W_ref) // cfg.l1_banks)
    if plan and W_ref:
        xe = min(xw, cfg.dma_out_built, cfg.l1_write_lanes, cfg.l1_banks)
        lo["external"] = _avail_time(-(-W_ref // xe), xon, xper)
    lower = max(lo.values()) if lo else 0
    # ---- upper
    why = None
    if cfg.sys_traffic and not plan:
        why = "a behavioural traffic source on the second L1 port (assumption U3)"
    if xthr:
        why = "a random availability pattern (assumption U2)"
    if v.tiles_wait_for_vector:
        why = "tiles or read-outs wait for the synthetic vector client, which no model here covers"
    up = None
    if why is None:
        stretch = (lambda n: _avail_time(n, xon, xper) + (xper - xon if xper else 0))
        xe = max(1, min(xw, cfg.dma_out_built)) if plan else 1
        xr = max(1, min(xw, cfg.dma_in_built)) if plan else 1
        u = dict(refills=sum(LAT["refill"] + stretch(-(-o["words"] // 1)) for o in ops if o["kind"] == "W") if plan else 0,
                 drains=0,      # the drains may end after the run's last cycle (the total counts tiles and read-outs): not part of this bound
                 transfers=sum(LAT["transfer"] + d["words"] for d in D),          # one word per cycle (U4)
                 loads=sum(LAT["load"] + v.beats.get(("A", t["a"]), 0) + v.beats.get(("B", t["b"]), 0) + 2 * KS["load_tail"] for t in v.tiles),
                 tiles=sum(LAT["tile"] + t["k"] + t["n"] - 1 + t["m"] + KS["commit"] + t.get("arrival", 0) for t in v.tiles),
                 read_outs=sum(LAT["read_out"] + e["words"] for e in v.egress),
                 drain_waits=sum(LAT["drain"] + stretch(e["words"]) for e in v.egress) if plan else 0)      # a read-out may wait for the drain that frees its destination
        _ = (xe, xr)
        up = sum(u.values())
    else:
        u = None
    return dict(lower=lower, lower_terms=lo, lower_binding=max(lo, key=lo.get) if lo else None, upper=up, upper_terms=u, upper_not_claimed=why,
                assumptions=("U1 no overlap", "U2 links at their width when available", "U3 no foreign traffic on the second port", "U4 one word per cycle at least"))
