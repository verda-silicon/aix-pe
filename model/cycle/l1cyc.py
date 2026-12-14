"""Cycle model of the L1 memory subsystem (PE-1.4 closure, package E3; section 8 stage B and section 15 of the plan).

An INDEPENDENT model: written from the contract documents (docs/30, docs/31, docs/39), not derived from the RTL text; it holds no data, only
counts and cycles. It models, per cycle: the request and acknowledgment limits of every port (outstanding requests), the read lanes with their
reservation window in the reorder store, the bank read latency, the in-order read stream and its link, the write stream with its receive FIFO and
write lanes, one read and one write per 1R1W bank and one access per 1RW bank, and the bank arbitration policies R0 to R4 over the channels.
It is NOT cycle-exact by construction: the pipeline constants in `K` are calibrated against the RTL (tools/pe1_4c_model.py), and what remains is
reported there as error. Evidence class of anything computed with it: MODEL (calibrated), never RTL-SIMULATED.

    m = L1(hw, ports, links); res = m.run(ops)      ops as tools/l1_unit.py: idx, port, kind 'R' / 'W', addr (words), words, deps, nb, gap
"""
K = dict(open=3,          # cycles from the end of the reset to the first acceptance on a port (the flush handshake of port contract version 2; 0 for version 1)
         rd_load=2,       # acceptance of a read request -> its first lane request
         rd_store=1,      # a response reaches the reorder store -> the word is offered on the link
         wr_first=1,      # acceptance of a write request -> the first word of its stream is offered by the producer
         wr_lane=1,       # a word taken from the link -> may move from the receive FIFO to its lane
         wr_ack=1,        # the last word of a request written -> its acknowledgment
         rd_gap=0,        # port 0 only: cycles its read stream's consumer takes nothing after the last word of a request (the DMA-IN engine of the PE between descriptors; 0 for a plain client)
         phase=0)         # the cycle number the bench's link patterns count from, relative to the first cycle after the reset (only matters for gated and random links)


def xs(x):
    x ^= (x << 13) & 0xFFFFFFFF; x ^= x >> 17; x ^= (x << 5) & 0xFFFFFFFF
    return x & 0xFFFFFFFF


class Link:
    """the consumer of a read stream or the producer of a write stream: `w` words per cycle, available `on` of every `per` cycles, unavailable with probability thr / 256"""
    def __init__(self, w=4, on=0, per=0, thr=0, seed=1):
        self.w, self.on, self.per, self.thr, self.s = w, on, per, thr, (seed | 1)
        self.cyc, self.av = -1, True

    def width(self, cyc):
        """the generator advances once per cycle, as the unit bench's (sim/cpp/l1_sim.cpp): the same sequence for the same seed"""
        while self.cyc < cyc:
            self.cyc += 1
            self.av = (self.per == 0 or (self.cyc % self.per) < self.on) and not (self.thr and ((self.s >> 8) & 0xFF) < self.thr)
            self.s = xs(self.s)
        return self.w if self.av else 0


class Arb:
    """one bank arbiter over `n` channels: policy 0 R0, 1 R1, 2 R2, 3 R3 (levels, bound), 4 R4 (urgent bit and round robin)"""
    def __init__(self, n, pol, bnd):
        self.n, self.pol, self.bnd, self.ptr, self.rev, self.age = n, pol, bnd, 0, 0, [0] * n

    def pick(self, req, pri):
        n = self.n
        if not any(req):
            return -1
        if self.pol == 2:
            order = range(n)
        elif self.pol == 0:
            order = range(n - 1, -1, -1) if self.rev else range(n)
        elif self.pol == 3:
            old = [c for c in range(n) if req[c] and self.age[c] >= self.bnd]
            if old:
                return max(old, key=lambda c: (self.age[c], -c))
            lv = min(pri[c] for c in range(n) if req[c])
            order = [c for c in range(n) if pri[c] == lv]
        elif self.pol == 4:
            ur = [(self.ptr + i) % n for i in range(n) if req[(self.ptr + i) % n] and pri[(self.ptr + i) % n] == 0]
            if ur:
                return ur[0]
            order = [(self.ptr + i) % n for i in range(n)]
        else:
            order = [(self.ptr + i) % n for i in range(n)]
        for c in order:
            if req[c]:
                return c
        return -1

    def done(self, req, g):
        if g >= 0:
            if sum(req) > 1:
                self.rev ^= 1
            self.ptr = (g + 1) % self.n
        for c in range(self.n):
            self.age[c] = 0 if (c == g or not req[c]) else self.age[c] + 1


class L1:
    def __init__(self, hw, ports=None, links=None, k=None, cv=2):
        self.h = dict(NB=4, DEPTH=64, TP=1, RLAT=1, NP=1, NI=4, NO=4, NLR=4, NLW=4, RQ=4, WQ=4, RB=16, WF=16, POL=1, BND=16)
        self.h.update({a: b for a, b in hw.items() if a in self.h})
        self.k = dict(K, **(k or {}))
        if cv != 2:
            self.k["open"] = 0
        h = self.h
        self.ports = [dict(iw=h["NI"], ew=h["NO"], rmax=255, wmax=255, pr=0, pw=0) for _ in range(h["NP"])]
        for p, c in (ports or {}).items():
            self.ports[p].update({a: b for a, b in c.items() if b is not None})
        self.lk = [[Link(w=4), Link(w=4)] for _ in range(h["NP"])]
        for p, c in (links or {}).items():
            self.lk[p][0] = Link(c.get("rw", 4), c.get("ron", 0), c.get("rper", 0), c.get("rthr", 0), c.get("rseed", 1))      # the defaults of the unit bench (tools/l1_unit.py LINK): four words per cycle whatever the port's width
            self.lk[p][1] = Link(c.get("ww", 4), c.get("won", 0), c.get("wper", 0), c.get("wthr", 0), c.get("wseed", 1))

    def start(self):
        """the state after the reset; requests are given with add() (in index order per port and kind), a cycle is made with step()"""
        h = self.h
        NP, NB = h["NP"], h["NB"]
        self.O = {}
        self.todo = {(p, kd): [] for p in range(NP) for kd in "RW"}
        self.nxt = {x: 0 for x in self.todo}; self.last_acc = {x: -10 ** 9 for x in self.todo}
        self.rq = [[] for _ in range(NP)]            # read requests accepted and not yet on the lanes: [op, the cycle from which it may go there]
        self.cur = [None] * NP                       # the request on the read lanes
        self.rout = [0] * NP                         # outstanding read requests (accepted, last word not taken)
        self.taken = [0] * NP                        # words taken by the link, over all requests (a stream position)
        self.arrive = [dict() for _ in range(NP)]    # stream position -> the cycle from which the word is offered
        self.rpos = [0] * NP                         # the stream position of word 0 of the next request that comes onto the lanes
        self.ends = [[] for _ in range(NP)]          # [stream position behind the last word, op] of the accepted read requests, in order
        self.wq = [[] for _ in range(NP)]            # write requests accepted and not acknowledged
        self.fifo = [[] for _ in range(NP)]          # words taken from the link and not on a lane: [request, word index, the cycle from which it may move]
        self.lane = [[None] * h["NLW"] for _ in range(NP)]
        self.wfirst = [0] * NP                       # the lane that holds the oldest word
        self.wpos = [0] * NP                         # stream position of the next word that goes to a lane
        if h["TP"]:
            self.ra = [Arb(NP, h["POL"], h["BND"]) for _ in range(NB)]; self.wa = [Arb(NP, h["POL"], h["BND"]) for _ in range(NB)]
        else:
            self.aa = [Arb(2 * NP, h["POL"], h["BND"]) for _ in range(NB)]
        self.st = dict(read_words=[0] * NP, write_words=[0] * NP, read_bank_wait=[0] * NP, write_bank_wait=[0] * NP, read_window_wait=[0] * NP, write_fifo_full=[0] * NP, rout_max=[0] * NP, wout_max=[0] * NP,
                       store_max=[0] * NP, fifo_max=[0] * NP, bank_reads=0, bank_writes=0, last_done=[-1] * NP)
        self.left, self.cyc, self.rhold = 0, 0, 0

    def add(self, o):
        """a request: idx, port, kind 'R' / 'W', addr (words), words; optional deps (indices), nb (not before cycle), gap. -> the op record (acc, done filled in later)"""
        o = dict(o, acc=-1, done=-1, first=-1)
        self.O[o["idx"]] = o; self.todo[(o["port"], o["kind"])].append(o); self.left += 1
        return o

    def run(self, ops, max_cycles=400000):
        self.start()
        for o in sorted(ops, key=lambda o: o["idx"]):
            self.add(o)
        while self.left and self.cyc < max_cycles:
            self.step()
        return dict(finished=self.left == 0, cycles=self.cyc, ops=self.O, stats=self.st)

    def step(self):
        h, k, O = self.h, self.k, self.O
        NP, NB, RL = h["NP"], h["NB"], h["RLAT"]
        todo, nxt, last_acc, rq, cur, rout, taken, arrive, rpos, ends, wq, fifo, lane, wfirst, wpos, st = (self.todo, self.nxt, self.last_acc, self.rq, self.cur, self.rout, self.taken, self.arrive, self.rpos, self.ends, self.wq, self.fifo,
                                                                                                          self.lane, self.wfirst, self.wpos, self.st)
        cyc = self.cyc
        if True:
            # ---- acceptance of requests (one per port and kind per cycle)
            if cyc >= k["open"]:
                for p in range(NP):
                    for kd in "RW":
                        i = nxt[(p, kd)]
                        if i >= len(todo[(p, kd)]):
                            continue
                        o = todo[(p, kd)][i]
                        if cyc < o.get("nb", 0) or cyc - last_acc[(p, kd)] <= o.get("gap", 0) or any(O[d]["done"] < 0 or O[d]["done"] >= cyc for d in o.get("deps", [])):
                            continue
                        if kd == "R":
                            if rout[p] >= min(h["RQ"], self.ports[p]["rmax"]):
                                continue
                            rq[p].append([o, cyc + k["rd_load"]]); rout[p] += 1
                            ends[p].append([None, o])
                        else:
                            if len(wq[p]) >= min(h["WQ"], self.ports[p]["wmax"]):
                                continue
                            wq[p].append(dict(op=o, words=o["words"], frm=cyc + o.get("wlag", k["wr_first"]), taken=0, written=0, lastw=-1))      # wlag: a producer that offers its first word later (the read-out path of the PE)
                        o["acc"] = cyc; nxt[(p, kd)] += 1; last_acc[(p, kd)] = cyc
            # ---- lane requests
            rreq = [[None] * NB for _ in range(NP)]      # per port and bank: the lowest read lane that asks
            wreq = [[None] * NB for _ in range(NP)]
            for p in range(NP):
                if cur[p] is None and rq[p] and rq[p][0][1] <= cyc:
                    o = rq[p].pop(0)[0]
                    cur[p] = dict(op=o, base=o["addr"], words=o["words"], lw=list(range(h["NLR"])), start=rpos[p])      # its word 0 is behind every word of the requests before it
                    rpos[p] += o["words"]
                    for e in ends[p]:
                        if e[1] is o:
                            e[0] = cur[p]["start"] + o["words"]
                c = cur[p]
                if c:
                    win = False
                    for j in range(h["NLR"]):
                        w = c["lw"][j]
                        if w < c["words"]:
                            if c["start"] + w - taken[p] >= h["RB"]:
                                win = True; continue
                            b = (c["base"] + w) % NB
                            if rreq[p][b] is None:
                                rreq[p][b] = j
                    if win:
                        st["read_window_wait"][p] += 1
                order = [(wfirst[p] + j) % h["NLW"] for j in range(h["NLW"])]
                for j in order:
                    x = lane[p][j]
                    if x:
                        b = (x[0]["op"]["addr"] + x[1]) % NB
                        if wreq[p][b] is None:
                            wreq[p][b] = j
            # ---- bank grants
            rg, wg = [], []
            for b in range(NB):
                rr = [rreq[p][b] is not None for p in range(NP)]; ww = [wreq[p][b] is not None for p in range(NP)]
                if h["TP"]:
                    g = self.ra[b].pick(rr, [self.ports[p]["pr"] for p in range(NP)]); self.ra[b].done(rr, g)
                    if g >= 0:
                        rg.append((g, b))
                    g = self.wa[b].pick(ww, [self.ports[p]["pw"] for p in range(NP)]); self.wa[b].done(ww, g)
                    if g >= 0:
                        wg.append((g, b))
                else:
                    req = rr + ww
                    g = self.aa[b].pick(req, [self.ports[p]["pr"] for p in range(NP)] + [self.ports[p]["pw"] for p in range(NP)]); self.aa[b].done(req, g)
                    if g >= 0:
                        (rg if g < NP else wg).append((g % NP, b))
                for p in range(NP):
                    if rr[p] and (p, b) not in rg:
                        st["read_bank_wait"][p] += 1
                    if ww[p] and (p, b) not in wg:
                        st["write_bank_wait"][p] += 1
            for p, b in rg:
                c = cur[p]; j = rreq[p][b]; w = c["lw"][j]
                arrive[p][c["start"] + w] = cyc + RL + k["rd_store"]
                c["lw"][j] = w + h["NLR"]; st["bank_reads"] += 1
            for p in range(NP):
                c = cur[p]
                if c and all(w >= c["words"] for w in c["lw"]):
                    cur[p] = None
            for p, b in wg:
                j = wreq[p][b]; r, w, _ = lane[p][j]
                lane[p][j] = None; r["written"] += 1; r["lastw"] = cyc; st["bank_writes"] += 1; st["write_words"][p] += 1
            # ---- the read stream: in-order words to the link
            for p in range(NP):
                n = min(self.lk[p][0].width(cyc + k["phase"]), self.ports[p]["iw"], h["NI"])
                if p == 0 and cyc < self.rhold:
                    n = 0
                while n and arrive[p].get(taken[p], 10 ** 9) <= cyc:
                    del arrive[p][taken[p]]; taken[p] += 1; n -= 1; st["read_words"][p] += 1
                    e = ends[p][0]
                    if e[1]["first"] < 0:
                        e[1]["first"] = cyc
                    if e[0] is not None and taken[p] == e[0]:
                        e[1]["done"] = cyc; ends[p].pop(0); rout[p] -= 1; self.left -= 1; st["last_done"][p] = cyc
                        if p == 0 and k["rd_gap"]:
                            self.rhold = cyc + 1 + k["rd_gap"]; n = 0
                st["store_max"][p] = max(st["store_max"][p], sum(1 for v in arrive[p].values() if v <= cyc))
                st["rout_max"][p] = max(st["rout_max"][p], rout[p])
            # ---- the write stream: link -> FIFO -> lanes; acknowledgment of the oldest request
            for p in range(NP):
                n = min(self.lk[p][1].width(cyc + k["phase"]), self.ports[p]["ew"], h["NO"])
                full = False
                for r in wq[p]:
                    while n and r["taken"] < r["words"] and cyc >= r["frm"]:
                        if len(fifo[p]) >= h["WF"]:
                            full = True; break
                        fifo[p].append([r, r["taken"], cyc + k["wr_lane"]]); r["taken"] += 1; n -= 1
                    if r["taken"] < r["words"]:
                        break
                if full:
                    st["write_fifo_full"][p] += 1
                st["fifo_max"][p] = max(st["fifo_max"][p], len(fifo[p]))
                # FIFO -> lanes in stream order: stream word n goes to lane n mod NLW, and only when that lane is free (docs/30: "stream word n to lane n mod NLW")
                while fifo[p] and fifo[p][0][2] <= cyc and lane[p][wpos[p] % h["NLW"]] is None:
                    r, w, _ = fifo[p].pop(0); lane[p][wpos[p] % h["NLW"]] = (r, w, wpos[p]); wpos[p] += 1
                occ = [j for j in range(h["NLW"]) if lane[p][j] is not None]
                if occ:
                    wfirst[p] = min(occ, key=lambda j: lane[p][j][2])
                if wq[p] and wq[p][0]["written"] == wq[p][0]["words"] and cyc >= wq[p][0]["lastw"] + k["wr_ack"]:
                    r = wq[p].pop(0); r["op"]["done"] = cyc; self.left -= 1; st["last_done"][p] = cyc
                st["wout_max"][p] = max(st["wout_max"][p], len(wq[p]))
        self.cyc += 1
