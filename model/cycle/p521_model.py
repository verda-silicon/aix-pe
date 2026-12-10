"""Phase 5.2.1: the analytical streaming model, written as closed forms and calibrated against the RTL runs (docs/51).

Two layers, both ANALYTICAL:

  `candidate_equations`  the equations proposed in the phase-5.2 brief, evaluated literally for one tile shape;
  `predict`              the calibrated closed forms (the terms the RTL schedule actually has), per engine configuration,
                         for a sequence of tiles of one partition and the number of partitions sharing the load port.

The exact recurrence of the FULL-mode schedule is model/aixv2/mx_stream_model.py (phase 5.1; equal to the RTL cycle for
cycle). The closed forms here are its steady state plus the shared-port and result-path terms, kept simple on purpose:
tb/p521_report.py prints prediction, simulation and difference side by side, and every difference is explained there.

Symbols: tile m x k x n on an array with C columns; la / lb = the tile loads a new A / B block; g = idle cycles between
two slices on the load port; P = partitions loading through the one port; F = result FIFO rows; rho = share of cycles
the sink is ready.
"""
from __future__ import annotations

import math

MODES = ("M0", "M1", "M2")
OPERAND_BYTES = 2          # BF16
RESULT_BYTES = 4           # binary32


def load_cycles(m, k, la, lb, g=0):
    """Cycles the load port is occupied by one tile's operands (first to last slice), one A row or one B row per slice."""
    n = (m if la else 0) + (k if lb else 0)
    return (n - 1) * (1 + g) + 1 if n else 0


def candidate_equations(m, k, n, P=1, la=True, lb=True) -> dict:
    """The brief's candidates, literally. II_drain and II_writeback are rows per tile at one row per cycle (ideal sink)."""
    L_A, L_B = (m if la else 0), (k if lb else 0)
    return dict(C_latency=k + m + n - 2, II_matrix=k + n - 1, Bytes_A=m * k * OPERAND_BYTES, Bytes_B=k * n * OPERAND_BYTES, L_A=L_A, L_B=L_B, L_shared=L_A + L_B,
                II_operand=P * (L_A + L_B), II_drain=P * m, II_writeback=P * m,
                II_effective=max(k + n - 1, P * (L_A + L_B), P * m))


def row_period(F=4, rho=1.0):
    """Mean cycles per row through a full result path. F >= 2: the sink's rate. F = 1: drain_fwd cannot push into a full
    one-row FIFO in the cycle it pops, so the FIFO alternates and a row takes max(2, G) cycles, G geometric(rho)."""
    return (1.0 / rho + rho) if F == 1 else 1.0 / rho


def drain_cycles(m, F=4, rho=1.0):
    """Cycles the engine needs to hand m rows to the result path: one per cycle while the FIFO (F rows) and the epilogue
    register (1 row) have room; beyond that one row per `row_period`, plus the two register stages a row passes before the
    sink can take it. Mean-rate approximation, no variance term."""
    return max(float(m), (m - (F + 1)) * row_period(F, rho) + 2) if rho < 1.0 else float(m)


def sink_cycles(m, F=4, rho=1.0):
    """Cycles from the first drained row until the m-th row has been taken by the sink."""
    return max(drain_cycles(m, F, rho), m * row_period(F, rho) + 2) if rho < 1.0 else float(m)


def release(m, k, C, la):
    """Cycles after a tile's first product until the operand context it reads may be rewritten: the A context when the last
    row has read its last element (m + k), the B context when the last column has (k + C)."""
    return (m + k) if la else (k + C)


def interval_terms(mode, m, k, n, C, la=True, lb=True, P=1, g=0, F=4, rho=1.0) -> dict:
    """Steady-state initiation interval of a stream of identical tiles as the maximum of named terms (cycles per tile)."""
    nsl = (m if la else 0) + (k if lb else 0)
    span, pitch = load_cycles(m, k, la, lb, g), nsl * (1 + g)
    blocked = drain_cycles(m, F, rho) - m                       # cycles the drain is late against one row per cycle
    T = {}
    if mode == "M0":
        T["serial"] = span + (k + m + n - 2) + drain_cycles(m, F, rho) + 1     # load, compute, drain, done - one after the other
    else:
        T["matrix"] = k + n - 1 + blocked                       # the next wavefront follows the drain; a late drain freezes it (row ownership)
        if nsl:
            turn = release(m, k, C, la) + span + 1              # context free, then the load, then one cycle to stage the job
            T["operand_context"] = turn if mode == "M1" else turn / 2          # two contexts alternate in M2
    if nsl:
        T["load_port"] = P * pitch                              # every partition's slices pass the one port
    return T


def interval(mode, *a, **kw) -> tuple[float, str]:
    T = interval_terms(mode, *a, **kw)
    name = max(T, key=lambda x: T[x])
    return T[name], name


def predict(mode, tiles, R, C, P=1, g=0, F=4, rho=1.0) -> dict:
    """tiles: [(m, k, n, la, lb)] of ONE partition, in order; P partitions run the same sequence (SPLIT, independent
    operands) and share the load port tile by tile. A recurrence on the compute starts with the same terms as
    `interval_terms`, so that tiles which differ (weight-group boundaries) are handled; returns the quantities compared
    with the RTL in the report. Times are cycles as counted by the bench (the first slice is driven in cycle 2)."""
    step = 1 + g
    cs, acc, de, lim = [], [], [], []
    port_free = 2
    for i, (m, k, n, la, lb) in enumerate(tiles):
        nsl = (m if la else 0) + (k if lb else 0)
        d = drain_cycles(m, F, rho)
        pm, pk, pn = tiles[i - 1][:3] if i else (0, 0, 0)
        pblk = (drain_cycles(pm, F, rho) - pm) if i else 0
        why = "first"
        if mode == "M0":
            t = (de[i - 1] + 2) if i else 2
            if nsl:
                if port_free > t:
                    why = "load_port"
                t = max(t, port_free); last = t + (nsl - 1) * step; port_free = last + step + (P - 1) * nsl * step
                a = last
            else:
                a = (de[i - 1] + 1) if i else 2
            c0 = a + 1
            if i and why != "load_port":
                why = "serial"
            ds = c0 + k + m + n - 2
        else:
            j = i - (1 if mode == "M1" else 2)                  # the tile whose operand contexts this one rewrites
            t_drv = (acc[i - 1] + 1) if i else 2
            last, cause = None, "operand_context"
            if nsl:
                rel = (cs[j] + release(tiles[j][0], tiles[j][1], C, la)) if j >= 0 else 0
                t = max(t_drv, port_free, rel)
                if port_free >= max(t_drv, rel) and i:
                    cause = "load_port"
                if la and lb and j >= 0:
                    tb = max(t + m * step, cs[j] + tiles[j][1] + C); last = tb + (k - 1) * step
                else:
                    last = t + (nsl - 1) * step
                port_free = last + step + (P - 1) * nsl * step
            a = max(last if last is not None else t_drv, cs[i - 1] if i else 0)
            c0 = a + 2
            if i:
                why = cause if c0 > cs[i - 1] + pk + pn - 1 + pblk else "matrix"
                c0 = max(c0, cs[i - 1] + pk + pn - 1 + pblk)
            if i >= 2 and de[i - 2] + 2 > c0:
                c0 = de[i - 2] + 2; why = "job_slot"
            ds = max(c0 + k + n - 1, (de[i - 1] + 1) if i else 0)
        acc.append(a); cs.append(c0); de.append(ds + d - 1); lim.append(why)
    m0, k0, _, la0, lb0 = tiles[0]
    ml = tiles[-1][0]
    tail = sink_cycles(ml, F, rho) - drain_cycles(ml, F, rho)
    shift = ((m0 if la0 else 0) + (k0 if lb0 else 0)) * step if P > 1 else 0      # the other partition's first load follows this one's
    elapsed = de[-1] + 2 + tail + shift
    first = de[0] + 2 + (sink_cycles(m0, F, rho) - drain_cycles(m0, F, rho)) - 1
    ii = [b - a for a, b in zip(cs, cs[1:])]
    macs = P * sum(m * k * n for m, k, n, _, _ in tiles)
    rows = P * sum(t[0] for t in tiles)
    hidden = 0.0
    if mode != "M0":
        for (m, k, n, _, _), v in zip(tiles, ii):               # rows of this tile drained while the next one already computes
            hidden += min(m, max(0.0, (k + n - 1) + m - v))
    return dict(first_tile_latency=first, intervals=ii, limiters=lim[1:], initiation_interval=(sum(ii) / len(ii)) if ii else None, elapsed_cycles=elapsed,
                compute_starts=cs, drain_ends=de, completion_interval=((de[-1] - de[0]) / (len(de) - 1)) if len(de) > 1 else None, useful_macs=macs, utilization=macs / (R * C * elapsed),
                operand_delivery_cycles=P * sum((m if la else 0) + (k if lb else 0) for m, k, _, la, lb in tiles), drain_cycles=rows,
                drain_overlap=P * hidden / rows if rows else 0.0)


# ---------------------------------------------------------------- operand feeder candidates for phase 5.2.2 (NOT built; arithmetic on the calibrated terms)

def feeder_interval(m, k, n, C, P, la, lb, ports_a=1, ports_b=0, b_rows_per_beat=1, per_partition=False, contexts=2) -> dict:
    """Initiation interval of full streaming with a different operand feeder. ports_b = 0: A and B share `ports_a` ports.
    b_rows_per_beat: B rows packed into one transaction. per_partition: every partition has its own set of ports."""
    LA = m if la else 0
    LB = math.ceil(k / b_rows_per_beat) if lb else 0
    Pp = 1 if per_partition else P
    if ports_b:
        port = max(Pp * LA / ports_a, Pp * LB / ports_b); L = max(LA, LB)
    else:
        port = Pp * (LA + LB) / ports_a; L = LA + LB
    T = dict(matrix=k + n - 1)
    if L:
        T["load_port"] = port
        T["operand_context"] = (release(m, k, C, la) + L + 1) / contexts
    name = max(T, key=lambda x: T[x])
    return dict(interval=T[name], limiter=name, terms=T, utilization_of_partition=m * k * n / ((T[name]) * m * C) if m else 0.0)
