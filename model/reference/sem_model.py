"""Cycle-accurate reference model of rtl/sem/sem_engine.v (docs/44): identical issue rule, post FIFO, same-ID combining,
banking and saturation. The RTL testbench replays stimulus produced with this model in closed loop and compares the issue
vector, post_ready, the FIFO level and a counter read every cycle."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class SemCfg:
    N: int = 16
    W: int = 16
    Q: int = 5
    U: int = 4
    P: int = 8
    PI: int = 2
    combine: bool = True
    banked: bool = False


class SemModel:
    def __init__(self, cfg: SemCfg):
        self.c = cfg
        self.s = [0] * cfg.N
        self.fifo: list[list[int]] = []
        self.ovf = False
        self.posts_accepted = self.decs = 0

    def post_ready(self) -> bool:
        return len(self.fifo) + self.c.PI <= self.c.P

    def step(self, heads, posts, cp=None):
        """heads: per queue None or [(id, count) x up to 3]; posts: list of (id, count) presented this cycle (<= PI).
        Returns (issue list, post_ready)."""
        c = self.c
        claimed, bank_used, ports, dec = set(), set(), 0, {}
        issue = []
        for q in range(c.Q):
            h = heads[q]
            ok = h is not None
            nd = 0
            if ok:
                decs = [(i, n) for i, n in h if n]
                for i, n in h:
                    if self.s[i] < n:
                        ok = False
                for i, n in decs:
                    if i in claimed or (c.banked and i % c.U in bank_used):
                        ok = False
                ids = [i for i, _ in decs]
                if len(set(ids)) != len(ids) or (c.banked and len({i % c.U for i in ids}) != len(ids)):
                    ok = False
                nd = len(decs)
                if ports + nd > c.U:
                    ok = False
            issue.append(ok)
            if ok:
                ports += nd
                for i, n in decs:
                    claimed.add(i); bank_used.add(i % c.U); dec[i] = n
        ready = self.post_ready()
        take, inc, pu, bu = 0, {}, ports, set(bank_used)
        for i, n in self.fifo:
            if pu >= c.U or (c.banked and i % c.U in bu) or i in claimed or i in inc:
                break
            take += 1; pu += 1; bu.add(i % c.U)
            inc[i] = n
        top = (1 << c.W) - 1
        for i in range(c.N):
            nxt = self.s[i] + inc.get(i, 0) - dec.get(i, 0)
            if cp is not None and cp[0] == i:
                self.s[i] = cp[1]
            elif nxt > top:
                self.s[i] = top; self.ovf = True
            else:
                self.s[i] = nxt
        self.decs += sum(dec.values())
        self.fifo = self.fifo[take:]
        if ready:
            for i, n in posts:
                merged = False
                if c.combine:
                    for e in self.fifo:
                        if e[0] == i and e[1] <= 255 - n:
                            e[1] += n; merged = True
                            break
                if not merged:
                    self.fifo.append([i, n])
                self.posts_accepted += n
        return issue, ready

    def conserved(self) -> bool:
        return self.ovf or sum(self.s) + sum(n for _, n in self.fifo) + self.decs == self.posts_accepted
