"""Cycle model of the DMA read-out path of PE-1.3 (docs/25_bidirectional_dma.md, docs/26_l0_read_arbitration.md).

    run(hw, cfg, descriptors) -> dict(trace, stats, l1 image, ...)

It models, cycle by cycle and state by state, what sim/top/dmao_unit_top.sv contains: the read arbitration of rtl/memory/l0_banked_rx.v
(rtl/memory/l0_rarb.v, policies R0 to R3) with 1R1W banks that accept every cycle, the read latency, rtl/dma/l0_dma_out.v with both issue
organisations and the optional egress FIFO (candidate C: model/reference/ingress_models.py), two synthetic read clients
(sim/models/rd_traffic.sv) and the write side of the behavioural L1 model (sim/models/l1_model.sv). tools/dmao_unit.py requires the
per-cycle trace of the RTL to be identical to this model's; the screening of PE-1.3 (tools/pe1_3_dse.py, stage S1) then runs the model alone.

Evidence class of what is computed here: CYCLE reference (not hardware). The synthetic clients are not the matrix engine or a vector unit.
"""
import os, sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from model.reference.ingress_models import Ingress  # noqa: E402

HW = dict(NB=4, WB=8, DEPTH=64, RLAT=1, MAP=0, NL=4, RPOL=0, RBND=8, ISS=0, NLO=4, ORW=16, EGQ=0, NO=4, DQ=2, CQ=4, ASEL=1)      # ASEL: two forms of the same issue logic in the RTL; the model has one
CFG = dict(t0_en=0, t0_nw=1, t0_gap=0, t0_base=0, t0_span=16, t0_stride=1, t0_beats=0, t1_en=0, t1_nw=1, t1_gap=0, t1_base=0, t1_span=16, t1_stride=1, t1_beats=0,
           rp0=0, rp1=1, rpd=2, wlat=1, klat=1, ew=4, cw=4, wmax=4, wfifo=64, eon=0, eper=0, ethr=0, eseed=1, estall_at=0, estall_len=0, max=200000, l1top=4096)
RQ, FQ, NCM, SW = 16, 256, 4, 20


def pattern(a, b):
    return ((a * 131 + b * 17 + 7) ^ (a >> 3)) & 0xFF


def word(a, WB):
    return bytes(pattern(a, b) for b in range(WB))


def xs(x):
    x ^= (x << 13) & 0xFFFFFFFF
    x ^= x >> 17
    return (x ^ (x << 5)) & 0xFFFFFFFF


def phys(u, g, o, NB, AWD):
    return (((u >> g) * NB) + o + (u & ((1 << g) - 1))) & ((1 << AWD) - 1)


def bad_descriptor(d, hw):
    nbl = hw["NB"].bit_length() - 1
    return d["words"] == 0 or d["glg"] > nbl or d["g0"] + (1 << d["glg"]) > hw["NB"] or d["last"] > hw["WB"] or ((d["base"] + d["words"] - 1) >> d["glg"]) >= hw["DEPTH"]


def expected_l1(descs, hw, top):
    """FUNCTIONAL reference of the L1 image, independent of any timing: every legal descriptor's bytes at its address, in descriptor order"""
    AWD = (hw["NB"] * hw["DEPTH"] - 1).bit_length()
    m = bytearray(top)
    for d in descs:
        if bad_descriptor(d, hw):
            continue
        for k in range(d["words"]):
            w = word(phys(d["base"] + k, d["glg"], d["g0"], hw["NB"], AWD), hw["WB"])
            n = d["last"] if (k == d["words"] - 1 and d["last"]) else hw["WB"]
            for b in range(n):
                if d["l1"] + k * hw["WB"] + b < top:
                    m[d["l1"] + k * hw["WB"] + b] = w[b]
    return m


def fnv(b):
    h = 1469598103934665603
    for c in b:
        h = ((h ^ c) * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return h


class Arb:
    """l0_rarb: one bank"""
    def __init__(self, NC, pol, bnd):
        self.NC, self.pol, self.bnd, self.rev, self.ptr, self.age = NC, pol, bnd, 0, 0, [0] * NC

    def sel(self, req, pri):
        NC = self.NC
        if self.pol == 3:
            found, bx, bl, ba, bp = False, 0, 0, 0, False
            for c in range(NC):
                if not req[c]:
                    continue
                if not found:
                    found, bx, bl, ba, bp = True, c, pri[c], self.age[c], self.age[c] >= self.bnd
                elif self.age[c] >= self.bnd:
                    if not bp or self.age[c] > ba:
                        bx, bl, ba, bp = c, pri[c], self.age[c], True
                elif not bp and pri[c] < bl:
                    bx, bl, ba = c, pri[c], self.age[c]
            return bx if found else None
        order = [(NC - 1 - i if self.rev else i) if self.pol == 0 else ((self.ptr + i) % NC if self.pol == 1 else i) for i in range(NC)]
        return next((c for c in order if req[c]), None)

    def clock(self, req, s, fire):
        if self.pol == 3:
            for i in range(self.NC):
                self.age[i] = 0 if (not req[i] or (fire and s == i)) else min(255, self.age[i] + 1)
        elif fire:
            if any(req[c] for c in range(self.NC) if c != s):
                self.rev ^= 1
            self.ptr = (s + 1) % self.NC


class Traffic:
    """rd_traffic"""
    def __init__(self, NL, AWD, en, nw, gap, base, span, stride, beats):
        self.NL, self.mask, self.en, self.nw, self.cgap, self.base, self.span, self.stride, self.cbeats = NL, (1 << AWD) - 1, en, nw, gap, base, span, stride, beats
        self.pend, self.pos, self.gap, self.beats, self.wait, self.maxwait, self.age = [False] * NL, 0, 0, 0, 0, 0, [0] * NL

    def req(self):
        return [(self.pend[j], (self.base + ((self.pos + j) % self.span)) & self.mask) for j in range(self.NL)]

    def idle(self):
        return not any(self.pend) and not (self.en and (self.cbeats == 0 or self.beats < self.cbeats))

    def clock(self, grant):
        left = [self.pend[j] and not grant[j] for j in range(self.NL)]
        more = self.en and (self.cbeats == 0 or self.beats < self.cbeats)
        for j in range(self.NL):
            if left[j]:
                self.age[j] += 1; self.wait += 1; self.maxwait = max(self.maxwait, self.age[j])
            else:
                self.age[j] = 0
        if any(self.pend):
            self.pend = left
            if not any(left):
                self.beats += 1; self.pos = (self.pos + self.stride) % self.span; self.gap = self.cgap
        elif self.gap:
            self.gap -= 1
        elif more:
            self.pend = [j < self.nw for j in range(self.NL)]


class L1Write:
    """the write side of l1_model"""
    def __init__(self, c, WB, NO):
        self.c, self.WB, self.NO = c, WB, NO
        self.hq, self.woff, self.wout, self.fifo, self.acks, self.tick, self.cyc, self.elf = [], 0, 0, [], [], 0, 0, (c["eseed"] | 1) & 0xFFFFFFFF
        self.mem = bytearray(c["l1top"]); self.commit_lat = []; self.committed = 0

    def e_win(self):
        c = self.c
        return (c["eper"] == 0 or (self.cyc % c["eper"]) < c["eon"]) and not (c["ethr"] and ((self.elf >> 8) & 0xFF) < c["ethr"]) and not (c["estall_len"] and c["estall_at"] <= self.cyc < c["estall_at"] + c["estall_len"])

    def comb(self, eg_count):
        c = self.c
        ex = min(self.NO, sum(h[1] for h in self.hq) - self.woff)
        room = min(c["wfifo"] - len(self.fifo), FQ - len(self.fifo))
        et = min(eg_count, c["ew"], max(room, 0), ex)
        win = self.e_win()
        if not win:
            et = 0
        self.why = dict(unavail=eg_count != 0 and not win, fifo=eg_count != 0 and win and room <= 0, nohdr=eg_count != 0 and win and room > 0 and ex == 0)
        wq_ready = self.wout < c["wmax"] and len(self.hq) < RQ and len(self.acks) + len(self.hq) < RQ
        k = self.acks[0] if (self.acks and self.tick >= self.acks[0][1]) else None
        return et, wq_ready, (k[0] if k else None)

    def clock(self, eg_take, words, hdr, k_valid):
        c = self.c
        n = 0
        for _ in range(min(NCM, c["cw"])):
            if self.fifo and self.tick >= self.fifo[0][5]:
                d, a, nb, last, i, _, t0 = self.fifo.pop(0)
                for z in range(nb):
                    if a + z < len(self.mem):
                        self.mem[a + z] = d[z]
                self.commit_lat.append(self.tick - t0); self.committed += 1
                if last:
                    self.acks.append((i, self.tick + c["klat"]))
                n += 1
        if k_valid:
            self.acks.pop(0); self.wout -= 1
        self.cyc += 1; self.elf = xs(self.elf)
        for x in range(eg_take):
            h = self.hq[0]
            last = self.woff == h[1] - 1
            self.fifo.append((words[x], h[0] + self.woff * self.WB, h[2] if (last and h[2]) else self.WB, last, h[3], self.tick + c["wlat"], self.tick))
            self.woff += 1
            if last:
                self.woff = 0; self.hq.pop(0)
        if hdr is not None:
            self.hq.append(list(hdr)); self.wout += 1
        self.tick += 1
        return n


def run(hw=None, cfg=None, descs=(), trace=True):
    hw, c = dict(HW, **(hw or {})), dict(CFG, **(cfg or {}))
    NB, WB, DEPTH, RLAT, NL, NLO, ISS, ORW, EGQ, NO, DQ, CQ = (hw[k] for k in ("NB", "WB", "DEPTH", "RLAT", "NL", "NLO", "ISS", "ORW", "EGQ", "NO", "DQ", "CQ"))
    AWD = (NB * DEPTH - 1).bit_length()
    bank = (lambda w: w % NB) if hw["MAP"] == 0 else (lambda w: w // DEPTH)
    DP = ORW // NLO if ISS == 0 else ORW
    TL, base_o = 2 * NL + NLO, 2 * NL
    arb = [Arb(3, hw["RPOL"], hw["RBND"]) for _ in range(NB)]
    tr = [Traffic(NL, AWD, c[f"t{i}_en"], c[f"t{i}_nw"], c[f"t{i}_gap"], c[f"t{i}_base"], c[f"t{i}_span"], c[f"t{i}_stride"], c[f"t{i}_beats"]) for i in range(2)]
    l1 = L1Write(c, WB, NO)
    eg = Ingress(2, EGQ, NO, NO) if EGQ else None
    pri = [c["rp0"], c["rp1"], c["rpd"]]
    descs = [dict(d) for d in descs]
    # engine state
    q, act, cur, left, glg, g0, aid = [], False, 0, 0, 0, 0, 0
    lv, la, lt, il = [False] * NLO, [0] * NLO, [0] * NLO, 0
    sc, fl, store, rl = [0] * NLO, [0] * NLO, [[] for _ in range(NLO)], 0
    hp = tp = ac = 0
    rv, rf, rob = [False] * ORW, [False] * ORW, [None] * ORW
    hv, hdr, cq, spos, sent = False, None, [], 0, 0
    pipe = [[None] * RLAT for _ in range(NLO)]                 # per read-out lane: (tag, address) of the grants of the last RLAT cycles
    di = done = refused = 0
    T = []
    st = dict(words=0, arb_wait=0, self_conflict=0, credit_wait=0, backpressure=0, hol=0, occ_max=0, occ_sum=0, resv_max=0, total_max=0, eg_max=0, eg_sum=0, active=0, first=None, last=None,
              done_cycles=[], acc_cycles=[], sr_cycles=[], stall_unavail=0, stall_fifo=0, stall_nohdr=0, grants=0, bank_rd=[0] * NB, t_grants=[0, 0])
    cyc, fin, oage = 0, False, [0] * NLO
    st["dma_wait_max"] = 0
    while cyc < c["max"] and not fin:
        # ---- requests and arbitration
        rq = tr[0].req() + tr[1].req() + [(lv[j], la[j]) for j in range(NLO)]
        cl = lambda x: x // NL if x < base_o else 2
        grant, sels, breq = [False] * TL, [None] * NB, []
        for b in range(NB):
            req = [any(v and bank(a) == b and cl(x) == k for x, (v, a) in enumerate(rq)) for k in range(3)]
            breq.append(req)
            s = arb[b].sel(req, pri)
            sels[b] = s
            if s is not None:
                gx = next(x for x, (v, a) in enumerate(rq) if v and bank(a) == b and cl(x) == s)
                grant[gx] = True; st["bank_rd"][b] += 1
        og = grant[base_o:]
        # ---- responses of this cycle
        rs = [pipe[j][RLAT - 1] for j in range(NLO)]
        rok = [rs[j] is not None and ((fl[j] != 0) if ISS == 0 else (rs[j][0] < ORW and rf[rs[j][0]])) for j in range(NLO)]
        drop = any(rs[j] is not None and not rok[j] for j in range(NLO))
        # ---- the ordered output of the response store, the egress FIFO, the link
        if ISS == 0:
            sn = 0
            while sn < NO and sc[(rl + sn) % NLO] != 0:
                sn += 1
            swords = [store[(rl + a) % NLO][0] for a in range(sn)]
            occ, resv = sum(sc), sum(fl) + sum(lv)
        else:
            sn = 0
            while sn < NO and rv[(hp + sn) % ORW]:
                sn += 1
            swords = [rob[(hp + a) % ORW] for a in range(sn)]
            occ = sum(rv); resv = ac - occ
        if eg:
            s_take, _, e_count, ewords, eglevel = eg.comb(sn, NO)
        else:
            e_count, ewords, eglevel = sn, swords, 0
        e_take, wq_ready, kid = l1.comb(e_count)
        if not eg:
            s_take = e_take
        # ---- the descriptor port
        off = di < len(descs) and cyc >= descs[di].get("nb", 0)
        t_ready = len(q) != DQ
        acc = off and t_ready
        bad = acc and bad_descriptor(descs[di], hw)
        # ---- issue
        free = [(not lv[j]) or og[j] for j in range(NLO)]
        k, fill, kof, stop, cw = 0, [False] * NLO, [0] * NLO, False, False
        for l in range(NLO):
            j = (il + l) % NLO if ISS == 0 else l
            kof[j] = k
            if ISS == 0:
                if not stop and act and k < left and free[j] and sc[j] + fl[j] + lv[j] < DP:
                    fill[j] = True; k += 1
                else:
                    if not stop and act and k < left and free[j]:
                        cw = True
                    stop = True
            else:
                if act and k < left and free[j] and ac + k < ORW:
                    fill[j] = True; k += 1
                elif act and k < left and free[j]:
                    cw = True
        nfill = k
        done_iss = act and left == 0 and not any(lv[j] and not og[j] for j in range(NLO))
        comp = bool(cq) and kid is not None and kid == cq[0][0] and ((sent - cq[0][1]) % (1 << SW)) < (1 << (SW - 1))
        start = (not act or done_iss) and bool(q) and (not hv or wq_ready) and len(cq) != CQ
        oh_fire = hv and wq_ready
        flags = (1 if (acc and not bad) else 0) | (2 if bad else 0) | (4 if oh_fire else 0) | (8 if kid is not None else 0) | (16 if comp else 0) | (32 if done_iss else 0) | (64 if drop else 0) | \
                (128 if (kid is not None and not comp) else 0) | (256 if cw else 0)
        gv = sum(1 << x for x, (v, _) in enumerate(rq) if v); gg = sum(1 << x for x in range(TL) if grant[x])
        if trace and (gv or flags or e_count or occ or resv or eglevel):
            T.append((cyc, gv, gg, e_count, e_take, flags, occ, resv, eglevel))
        # ---- statistics (of the cycle that ends here)
        if act or any(lv) or occ or resv or eglevel or cq:
            st["active"] += 1
        for j in range(NLO):
            oage[j] = oage[j] + 1 if (lv[j] and not og[j]) else 0
            st["dma_wait_max"] = max(st["dma_wait_max"], oage[j])
            if lv[j] and not og[j]:
                b = bank(la[j])
                if sels[b] == 2:
                    st["self_conflict"] += 1
                else:
                    st["arb_wait"] += 1
        st["grants"] += sum(og); st["t_grants"][0] += sum(grant[:NL]); st["t_grants"][1] += sum(grant[NL:base_o])
        st["credit_wait"] += cw; st["backpressure"] += e_count > e_take
        st["hol"] += sn < min(NO, occ) and (eg is None or s_take == sn)
        st["occ_max"] = max(st["occ_max"], occ); st["occ_sum"] += occ; st["resv_max"] = max(st["resv_max"], resv); st["total_max"] = max(st["total_max"], occ + resv)
        st["eg_max"] = max(st["eg_max"], eglevel); st["eg_sum"] += eglevel
        st["stall_unavail"] += l1.why["unavail"]; st["stall_fifo"] += l1.why["fifo"]; st["stall_nohdr"] += l1.why["nohdr"]
        if e_take:
            st["words"] += e_take; st["first"] = cyc if st["first"] is None else st["first"]; st["last"] = cyc
        if comp:
            st["done_cycles"].append((cq[0][0], cyc))
        if done_iss:
            st["sr_cycles"].append((aid, cyc))
        if acc and not bad:
            st["acc_cycles"].append((descs[di]["id"], cyc))
        # ---- clock edge
        for b in range(NB):
            arb[b].clock(breq[b], sels[b], sels[b] is not None)
        tr[0].clock(grant[:NL]); tr[1].clock(grant[NL:base_o])
        l1.clock(e_take, ewords, hdr if oh_fire else None, kid is not None)
        if eg:
            eg.clock(swords, s_take, e_take)
        for j in range(NLO):
            pipe[j] = [((lt[j] if ISS else 0), la[j]) if (lv[j] and og[j]) else None] + pipe[j][:-1]
        # engine
        n_q = list(q)
        if acc and not bad:
            n_q.append(descs[di])
        if acc:
            refused += bad; di += 1
        if ISS == 0:
            for j in range(NLO):
                if rok[j]:
                    store[j].append(word(rs[j][1], WB))
                if ((j - rl) % NLO) < s_take:
                    store[j].pop(0)
                sc[j] += int(rok[j]) - int(((j - rl) % NLO) < s_take)
                fl[j] += int(lv[j] and og[j]) - int(rok[j])
            rl = (rl + s_take) % NLO
        else:
            for m in range(NLO):
                if lv[m] and og[m]:
                    rf[lt[m]] = True
            for m in range(NLO):
                if rok[m]:
                    rf[rs[m][0]] = False; rv[rs[m][0]] = True; rob[rs[m][0]] = word(rs[m][1], WB)
            for m in range(s_take):
                rv[(hp + m) % ORW] = False
            hp, n_tp, ac = (hp + s_take) % ORW, (tp + nfill) % ORW, ac + nfill - s_take
        for i in range(NLO):
            if fill[i]:
                lv[i], la[i], lt[i] = True, phys((cur + kof[i]) & ((1 << AWD) - 1), glg, g0, NB, AWD), (tp + kof[i]) % ORW
            elif og[i]:
                lv[i] = False
        if ISS == 1:
            tp = n_tp
        il = (il + nfill) % NLO
        if comp:
            cq.pop(0); done += 1
        sent = (sent + e_take) % (1 << SW)
        if start:
            d = n_q.pop(0)
            act, cur, left, glg, g0, aid = True, d["base"], d["words"], d["glg"], d["g0"], d["id"]
            hv, hdr = True, (d["l1"], d["words"], d["last"], d["id"])
            cq.append((d["id"], (spos + d["words"]) % (1 << SW))); spos = (spos + d["words"]) % (1 << SW)
        else:
            if oh_fire:
                hv = False
            if done_iss:
                act = False
            elif act:
                cur, left = (cur + nfill) & ((1 << AWD) - 1), left - nfill
        q = n_q
        tr_idle = (not c["t0_beats"] or tr[0].idle()) and (not c["t1_beats"] or tr[1].idle())
        cyc += 1
        busy = act or bool(q) or bool(cq)
        if di == len(descs) and done + refused == len(descs) and not busy and tr_idle:
            fin = True
    for _ in range(4):
        l1.clock(0, [], None, False)
    st.update(cycles=cyc, done=done, refused=refused, finished=fin, traffic=[(t.beats, t.wait, t.maxwait) for t in tr], commit_latency_mean=round(sum(l1.commit_lat) / len(l1.commit_lat), 3) if l1.commit_lat else None,
              commit_latency_max=max(l1.commit_lat) if l1.commit_lat else None, committed=l1.committed)
    return dict(trace=T, l1=l1.mem, l1_hash=fnv(l1.mem), **st)
