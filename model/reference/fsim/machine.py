"""The AIX v2 processing element as an architectural (functional, untimed) machine.

State: L0 memory holding named tiles, external memory (L1 / HBM, one flat array), 64 counting semaphores, the RVV state of
rvv.py, and one in-order queue per engine. A program is a list of macro-instructions in *program order* (the order that
defines the sequential meaning); each names its queue, up to three Pre and three Post semaphore fields, and the tiles it
reads and writes.

Execution is asynchronous: at every step the scheduler either issues the head of an idle queue whose Pres hold (atomically
decrementing them) or completes an instruction in flight (applying its effect and its Posts). The order is drawn from a seed,
so one program can be run under many interleavings. Three things turn a synchronization error into a Fault instead of a
silently wrong tensor:
  * race      an instruction issues while a conflicting instruction that precedes it in program order has not completed
  * deadlock  queues are non-empty and nothing can issue or complete
  * leak      a semaphore is nonzero at the end, a transient (forwarded) tile was stored or consumed other than exactly once,
              or a vector program wrote L0 outside the tiles it declared
Matrix numerics are the fixed-window model that the RTL is checked against (numerics.gemm_fixwin): bit-exact, not approximate.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

import numpy as np

from ..numerics import f32_to_bf16, gemm_fixwin
from .rvv import RVV

QUEUES = ("MMA0", "MMA1", "EPI", "VEC", "LD", "ST")


class Fault(Exception):
    pass


@dataclass
class Macro:
    q: str
    op: str                       # LOAD | STORE | MMA | VRUN | NOP
    args: dict = field(default_factory=dict)
    reads: tuple = ()
    writes: tuple = ()
    pre: list = field(default_factory=list)      # [(semaphore id, count)]
    post: list = field(default_factory=list)
    seq: int = -1


@dataclass
class Tile:
    addr: int
    rows: int
    cols: int
    ew: int                       # element width in bits: 16 (BF16) or 32 (binary32 / int32)
    transient: bool = False       # forwarded matrix result: never materialized in L0 by the hardware
    uses: int = 0


def synchronize(prog: list[Macro], nsem: int = 64) -> list[Macro]:
    """Insert semaphores for every cross-queue conflict: one counting semaphore per (producer queue, consumer queue) edge;
    a consumer waits for the latest conflicting producer on each other queue unless an earlier wait on that edge covers it."""
    edge, synced = {}, {}
    for i, c in enumerate(prog):
        latest = {}
        for j in range(i):
            d = prog[j]
            if d.q != c.q and (set(d.writes) & (set(c.reads) | set(c.writes)) or set(d.reads) & set(c.writes)):
                latest[d.q] = j
        for pq, j in sorted(latest.items(), key=lambda kv: kv[1]):
            if j > synced.get((pq, c.q), -1):
                sid = edge.setdefault((pq, c.q), len(edge))
                if sid >= nsem:
                    raise Fault("out of semaphore ids")
                prog[j].post.append((sid, 1)); c.pre.append((sid, 1))
                synced[(pq, c.q)] = j
    for m in prog:
        for fld in ("pre", "post"):
            agg = {}
            for sid, n in getattr(m, fld):
                agg[sid] = agg.get(sid, 0) + n
            setattr(m, fld, sorted(agg.items()))
    return prog


class Machine:
    def __init__(self, vlen: int = 2048, l0_bytes: int = 1 << 20, ext_bytes: int = 1 << 22, nsem: int = 64):
        self.rvv = RVV(vlen, l0_bytes)
        self.ext = np.zeros(ext_bytes, np.uint8)
        self.sem = [0] * nsem
        self.tiles: dict[str, Tile] = {}
        self._brk = 0
        self.trace: list[tuple] = []
        self.stats = dict(issued=0, sem_updates=0, max_sem=0)

    # ---- tiles
    def tile(self, name: str, rows: int, cols: int, ew: int = 16, transient: bool = False) -> Tile:
        size = rows * cols * ew // 8
        if self._brk + size > len(self.rvv.mem):
            raise Fault("L0 exhausted")
        self.tiles[name] = Tile(self._brk, rows, cols, ew, transient)
        self._brk += (size + 63) & ~63
        return self.tiles[name]

    def view(self, name: str, dtype=None) -> np.ndarray:
        t = self.tiles[name]
        dt = dtype or (np.uint16 if t.ew == 16 else np.float32)
        return self.rvv.mem[t.addr:t.addr + t.rows * t.cols * t.ew // 8].view(dt).reshape(t.rows, t.cols)

    # ---- instruction effects
    def _exec(self, m: Macro):
        a = m.args
        if m.op == "NOP":
            return
        if m.op == "LOAD":
            t = self.tiles[a["tile"]]; n = t.rows * t.cols * t.ew // 8
            self.rvv.mem[t.addr:t.addr + n] = self.ext[a["addr"]:a["addr"] + n]
        elif m.op == "STORE":
            t = self.tiles[a["tile"]]; n = t.rows * t.cols * t.ew // 8
            if t.transient:
                raise Fault(f"STORE of forwarded tile {a['tile']}: it was never written to L0")
            self.ext[a["addr"]:a["addr"] + n] = self.rvv.mem[t.addr:t.addr + n]
        elif m.op == "MMA":
            A, B = self.view(a["a"], np.uint16), self.view(a["b"], np.uint16)
            if A.shape[1] != B.shape[0]:
                raise Fault("MMA shape")
            c = np.array(gemm_fixwin(A.tolist(), B.tolist(), kmax=a.get("kmax", 128)), np.uint32).view(np.float32)
            with np.errstate(all="ignore"):
                for e in a.get("epi", ()):                         # streaming epilogue: row-local, binary32, in the order given
                    if e[0] == "bias":
                        c = (c + self.view(e[1], np.float32).reshape(1, -1)).astype(np.float32)
                    elif e[0] == "add":
                        c = (c + self.view(e[1], np.float32)).astype(np.float32)
                    elif e[0] == "scale":
                        c = (c * np.float32(e[1])).astype(np.float32)
                    elif e[0] == "relu":
                        c = np.where(np.isnan(c) | (c > 0), c, np.float32(0)).astype(np.float32)   # negative and -0 -> +0, NaN passes (as rtl/fwd)
                    elif e[0] == "neg":
                        c = (-c).astype(np.float32)
                    elif e[0] == "bf16":
                        c = f32_to_bf16(c).astype(np.uint16)
                    else:
                        raise Fault(f"epilogue op {e[0]} is not defined in the functional model")
            dst = self.tiles[a["c"]]
            if (dst.rows, dst.cols) != c.shape or dst.ew != c.dtype.itemsize * 8:
                raise Fault(f"MMA destination {a['c']} has the wrong shape or element width")
            self.view(a["c"], c.dtype)[:] = c
        elif m.op == "VRUN":
            r = self.rvv
            for reg, v in a.get("x", {}).items():
                r.x[reg] = self.tiles[v].addr if isinstance(v, str) else v
            for reg, v in a.get("f", {}).items():
                r.f[reg] = np.float32(v)
            before = r.mem.copy()
            r.run(a["code"])
            changed = np.flatnonzero(before != r.mem)
            for w in m.writes:
                t = self.tiles[w]
                changed = changed[(changed < t.addr) | (changed >= t.addr + t.rows * t.cols * t.ew // 8)]
            if len(changed):
                raise Fault(f"vector program wrote L0 byte {int(changed[0])} outside its declared tiles {m.writes}")
        else:
            raise Fault(f"unknown op {m.op}")
        for t in m.reads:
            if self.tiles.get(t) and self.tiles[t].transient:
                self.tiles[t].uses += 1

    # ---- asynchronous execution
    def run(self, prog: list[Macro], seed: int | None = 0, max_steps: int = 1_000_000) -> dict:
        """seed None: deterministic priority order (lowest program index first); otherwise a random interleaving."""
        rng = random.Random(seed)
        queues: dict[str, list[Macro]] = {}
        for i, m in enumerate(prog):
            m.seq = i
            if len(m.pre) > 3 or len(m.post) > 3:
                raise Fault(f"instruction {i}: more than three Pre or Post fields")
            queues.setdefault(m.q, []).append(m)
        conflicts = [[j for j in range(i) if set(prog[j].writes) & (set(m.reads) | set(m.writes)) or set(prog[j].reads) & set(m.writes)]
                     for i, m in enumerate(prog)]
        done, flight, head = [False] * len(prog), {}, {q: 0 for q in queues}
        steps = 0
        while any(head[q] < len(queues[q]) for q in queues) or flight:
            steps += 1
            if steps > max_steps:
                raise Fault("step limit")
            ev = [("complete", q) for q in flight]
            for q in queues:
                if q not in flight and head[q] < len(queues[q]):
                    m = queues[q][head[q]]
                    if all(self.sem[s] >= n for s, n in m.pre):
                        ev.append(("issue", q))
            if not ev:
                waiting = {q: (queues[q][head[q]].seq, queues[q][head[q]].pre) for q in queues if head[q] < len(queues[q])}
                raise Fault(f"deadlock: {waiting}, semaphores {[(i, v) for i, v in enumerate(self.sem) if v]}")
            kind, q = min(ev, key=lambda e: (e[0] != "complete", e[1])) if seed is None else rng.choice(ev)
            if kind == "issue":
                m = queues[q][head[q]]
                late = [j for j in conflicts[m.seq] if not done[j]]
                if late:
                    raise Fault(f"race: instruction {m.seq} ({m.q} {m.op}) issued before conflicting instruction {late[0]} ({prog[late[0]].q} {prog[late[0]].op}) completed")
                for s, n in m.pre:
                    self.sem[s] -= n
                    self.stats["sem_updates"] += 1 if n else 0
                flight[q] = m; head[q] += 1
                self.stats["issued"] += 1
            else:
                m = flight.pop(q)
                self._exec(m)
                for s, n in m.post:
                    self.sem[s] += n
                    self.stats["sem_updates"] += 1
                    self.stats["max_sem"] = max(self.stats["max_sem"], self.sem[s])
                    if self.sem[s] > 255:
                        raise Fault(f"semaphore {s} saturated")
                done[m.seq] = True
            self.trace.append((kind, m.seq))
        left = [(i, v) for i, v in enumerate(self.sem) if v]
        if left:
            raise Fault(f"leak: semaphores nonzero at the end {left}")
        for name, t in self.tiles.items():
            if t.transient and t.uses != 1:
                raise Fault(f"forwarded tile {name} consumed {t.uses} times (must be exactly once)")
        return dict(steps=steps, **self.stats)


def from_cycle_kernel(kern) -> list[Macro]:
    """The dependency skeleton of a cycle-model kernel (pesim.Kernel after finish()): same queues, tiles, Pres and Posts, no
    data. Running it here under random interleavings checks the cycle model's automatic semaphore insertion for races,
    deadlocks and leaks independently of the cycle model's own scheduler."""
    return [Macro(mi.q, "NOP", reads=tuple(mi.reads), writes=tuple(mi.writes), pre=list(mi.pre), post=list(mi.post)) for mi in kern.ins]
