"""Phase 5.2.2: models of operand delivery into the streaming matrix engine (docs/52).

Three layers. None of them is an RTL simulation and none of them moves data.

  `simulate`        CYCLE_SIMULATED. The control of the streaming engine (rtl/mx/mx_stream.v: staging, head feeders, job
                    slots, row and column chains, row ownership, the shared converter bank), of the operand feeder
                    (rtl/mx/mx_feed.v: beats, B packing, staging) and of the sequencer that stands for the PE
                    (tb/mx/tb_mxs.sv), stepped cycle by cycle. Ideal sink, no injected stalls. It is a second
                    implementation of the same rules, written from the RTL: where it agrees with the RTL to the cycle
                    it shows that the timing follows from these rules alone; it is used for the predictions that were
                    committed before the phase-5.2.2 RTL runs and for configurations that were not simulated in RTL.
  `terms`           ANALYTICAL. The steady-state initiation interval of a stream of identical tiles as the maximum of
                    named closed-form terms: matrix, operand context, load port, operand source, converter.
  `storage`         ANALYTICAL. Bytes and bits of the operand buffers and of the interface for an array and a tile shape.

A feeder is {NP, BW, PF, BWR, TOPO, DENSE} as in rtl/mx/mx_feed.v (BW in 16-bit elements per beat; BW = 0 means
max(KMAX, C)); the sequencer options are {ldgap, ldpol, ldord, ldskip, srcmb, srclat, uncon} as the bench's plusargs.
"""
from __future__ import annotations

import math

D_NEXT, D_LOAD, D_ISSUE, D_DONE = 0, 2, 6, 7
A_NONE, A_NOJOB, A_WAITSEG, A_ARR, A_WAITCTX, A_LOAD, A_PORT, A_GAP, A_ISSUE, A_SRC, A_RDY, A_LAND, A_L0, A_DEP, A_DMA, A_CVW = range(16)
S_OFF, S_LOAD, S_DONE = 0, 2, 3
RANK = {A_LOAD: 6, A_PORT: 5, A_GAP: 4, A_SRC: 3, A_RDY: 2}
ACT = ["NONE", "NO_JOB", "WAIT_SEGMENT", "ARRIVAL", "WAIT_CONTEXT", "LOAD", "WAIT_PORT", "PORT_GAP", "ISSUE", "WAIT_SOURCE", "WAIT_FEEDER", "WAIT_LANDING", "WAIT_L0", "WAIT_DEPENDENCY", "WAIT_DMA", "WAIT_CONVERTER_SLOT"]


def feed_defaults(feed, KMAX, C):
    f = dict(NP=1, BW=0, PF=1, BWR=1, TOPO=0, DENSE=0)
    f.update({k: v for k, v in (feed or {}).items() if k in f and v})
    if not f["BW"]:
        f["BW"] = max(KMAX, C)
    f["AW"] = min(f["BW"], KMAX)
    return f


def jobs_of(spec: dict) -> list[dict]:
    """The tile list of a workload spec (tb/p51.py build_workload) without the data: fixed dimensions only."""
    jobs, na, nb = [], 0, 0
    for si, seg in enumerate(spec["segs"]):
        full = int(seg.get("full", 1))
        per, b0 = {0: [], 1: []}, []
        for p in (0, 1):
            for g in seg.get("parts", {}).get(str(p), []):
                res = g.get("res", "fresh")
                a_keep = b_keep = None
                pool, a_pool, b_pool = int(g.get("pool", 0)), [], []
                for t in range(g["count"]):
                    m, k, n = g["m"], g["k"], g["n"]
                    assert all(isinstance(v, int) for v in (m, k, n)) and isinstance(g.get("arr", 0), int), "fixed tile shapes only"
                    shared = int(g.get("shared", 0)) if p == 1 else 0
                    if shared:
                        b = b0[len(per[p])][0]; k, n = b0[len(per[p])][1:]
                    elif res in ("weight", "resident") and b_keep is not None and b_keep[1:] == (k, n):
                        b = b_keep[0]
                    elif pool and len(b_pool) == pool and b_pool[t % pool][1:] == (k, n):
                        b_keep = b_pool[t % pool]; b = b_keep[0]
                    else:
                        b = nb; nb += 1; b_keep = (b, k, n); b_pool.append(b_keep)
                    src = None
                    if g.get("chain") and t > 0:
                        a = na; na += 1; src = per[p][-1]
                    elif res in ("act", "resident") and a_keep is not None and a_keep[1:] == (m, k):
                        a = a_keep[0]
                    elif pool and len(a_pool) == pool and a_pool[t % pool][1:] == (m, k):
                        a_keep = a_pool[t % pool]; a = a_keep[0]
                    else:
                        a = na; na += 1; a_keep = (a, m, k); a_pool.append(a_keep)
                    per[p].append(dict(seg=si, part=p, full=full, shared=shared, m=m, k=k, n=n, a=a, b=b, arr=g.get("arr", 0) + int(g.get("arr_at", {}).get(str(t), 0))))
                    if src is not None:
                        per[p][-1]["_src"] = src
                    if p == 0:
                        b0.append((b, k, n))
        for i in range(max(len(per[0]), len(per[1]))):
            for p in (0, 1):
                if i < len(per[p]):
                    jobs.append(per[p][i])
    for t, j in enumerate(jobs):
        j["tile"] = t
    for j in jobs:
        src = j.pop("_src", None)
        if src is not None:
            j["src"] = src["tile"]
    return jobs


def _lfsr(x):
    return ((x << 1) & 0xFFFFFFFF) | (((x >> 31) ^ (x >> 21) ^ (x >> 1) ^ x) & 1)


def simulate(jobs, R, C, KMAX=128, nc=2, feed=None, opts=None, max_cycles=2_000_000, l0=None, sched=None, writer=None, wback=None, dma=None, gvu=None) -> dict:
    """Cycle-level control model. jobs: [{seg, part, full, shared, m, k, n, a, b, arr}] in workload order.
    l0 (phase 5.2.3): the banked L0 between sequencer and feeder: {NB, RLAT, TP, ARB, ACC, FIXED, RB, NL} with
    sched = {(kind, block): [beat with `banks`]} (model.aixv2.l0c.schedule) and an optional background writer
    {wrmb, wrmode, wrburst, wrboff, wrgroup, WB, wrlanes}.
    wback (phase 5.2.4a): result writeback into L0 instead of the ideal sink: {F (rows of the result FIFO), NWL (write
    lanes per client), WARB, WFIX, rows: {tile: [[bank of every word] per row]}}; the result path (FIFO, epilogue register),
    the result writer's row register, write / write and read / write arbitration per bank and the tile commit are stepped;
    a tile whose A block is another tile's result (`src` in its job) is not loaded before that tile is committed.
    dma (phase 5.2.4b): the operand blocks are brought into L0 by the DMA client executing a transfer schedule:
    {ops: [{kind, blk, slot, words, banks: [bank of every word], pre (tile whose acceptance frees the region, -1), init}],
    mb (link rate, 1/1000 byte per cycle), lanes, cap (bytes the link may have ready), WB}; a tile is not loaded before its
    blocks are in L0 or in an operand context. Needs wback.
    gvu (phase 5.2.4d): the synthetic vector-unit memory client rtl/l0/l0_vsyn.v as the last read client and a write
    client between the DMA and the background writer, executing an operation list as the bench's sequencer hands it over:
    {ops: [{rd0, rd1, wr, words, sb: [[bank of every word] per source], db: [bank of every word], pre (tile whose commit
    allows it, -1), at (first cycle)}], vl, gap, loop, need: {tile: operation that must be done before the tile is
    issued}, RARB (read / read arbitration of the banks: 0 alternate, 1 the feeder first, 2 the client first)}. Needs wback.
    Phase 5.2.4e.1: wback WARB = 4 is the priority-level write arbitration of rtl/l0/l0_warb.v: WPRI = {rw, dm, gc, gi} levels of
    the result writer, the DMA, a vector-unit operation marked critical (`crit` in its descriptor) and one that is not; WBND a wait
    bound (0: none): a client that has asked a bank for WBND cycles without a grant goes first, the oldest first.
    dma `ingq` (words) with `link` = {mode: 1 steady | 2 available `on` of every `per` cycles | 3 bursty production (`burst` words per
    cycle of a burst) into an upstream queue of `uq` words with credits returned after `cl` cycles, pw: physical width in words
    per cycle}: the ingress buffer rtl/l0/l0_ingress.v between the physical refill interface and the DMA, and the sender's side.
    Returns dict(cycles, tiles=[...per tile...], beats=[...], counters)."""
    f = feed_defaults(feed, KMAX, C)
    o = dict(ldgap=0, ldpol=2, ldord=0, ldskip=0, srcmb=0, srclat=0, uncon=0, cvpol=0, cvgap=0)
    o.update({k: v for k, v in (opts or {}).items() if k in o})
    # phase 5.2.4c: converter banks and shared-bank arbitration of the engine (wback: NCB, CARB); cvpol: the sequencer holds a SPLIT
    # tile back while its predicted drain window overlaps one of the other partition's last two
    NCB = (wback or {}).get("NCB", 1); CARB = (wback or {}).get("CARB", 0)
    assert NCB == 1 or wback is not None, "two converter banks are modelled with the result FIFO (writeback)"
    rrf = 0                                      # the result FIFO's arbiter between its two inputs
    cv_l, cv_t, cv_m, cv_pend, cv_nt, cv_nm = [-1, -1], [0, 0], [0, 0], [0, 0], [0, 0], [0, 0]
    cv_debt = 0; cv_iv = [0, 0]
    NP, BW, PF, BWR, TOPO, DENSE, AW = f["NP"], f["BW"], f["PF"], f["BWR"], f["TOPO"], f["DENSE"], f["AW"]
    NU = 2 if TOPO == 2 else 1
    H, NCX = R // 2, nc
    nj = len(jobs)
    J = jobs
    pl = [[t for t in range(nj) if J[t]["part"] == p] for p in (0, 1)]
    # ---------------------------------------------------------------- engine control state (names as in mx_stream.v)
    pv, pm, pk, pn, pac, pbc, ptag = [0, 0], [0, 0], [0, 0], [0, 0], [0, 0], [0, 0], [0, 0]
    psh = 0
    hv, hk, hkl, hm, hac, hbc, htag = [0, 0], [0, 0], [0, 0], [0, 0], [0, 0], [0, 0], [0, 0]
    hsh = 0
    sv, sm, sn, stag, scd, sel = [0] * 4, [0] * 4, [0] * 4, [0] * 4, [0] * 4, [0] * 4
    wsl, dsl, dr = [0, 0], [0, 0], [0, 0]
    own = [0] * R
    mode, rr = 0, 0
    rs = [(0, 0, 0, 0)] * R                    # row chain stages 1 .. R-1: (valid, k, rows, A context)
    c0 = [(0, 0)] * C                          # column chain of partition 0, stages 1 .. C-1: (valid, B context)
    c1 = [(0, 0, 0)] * C                       # partition 1: (valid, B context, shared)
    # ---------------------------------------------------------------- sequencer outputs (registered) and state (names as in tb_mxs.sv)
    start, mode_req = [0, 0], 0
    sj = [None, None]                          # job fields driven with start: (m, k, n, a_ctx, b_ctx, tag, shared)
    beats = [None] * 2                         # per port, the beat driven in the current cycle: dict(kind, rows, hold, part, tile)
    nbeats = [None] * 2
    dstate, dj, dpos, darr, dac, dbc, dact, dbbuf = [D_NEXT] * 2, [0, 0], [0, 0], [-1, -1], [0, 0], [0, 0], [A_NONE] * 2, [0, 0]
    dlda, dldb, dissued, pla, plb = [0, 0], [0, 0], [0, 0], [0, 0], [0, 0]
    sst = [[S_OFF] * 3 for _ in range(2)]; scur = [[0] * 3 for _ in range(2)]; send = [[0] * 3 for _ in range(2)]; sseg = [[0] * 3 for _ in range(2)]
    splc = [[0] * 3 for _ in range(2)]; rqf = [[-1] * 3 for _ in range(2)]
    bland = [0, 0]
    plc = [[0, 0], [0, 0]]; plk = [[-1, -1], [-1, -1]]
    po, gapc, hold = [-1, -1], [0, 0], [None, None]
    credit = 0
    clA = [[0, 0], [0, 0]]; clB = [[0, 0], [0, 0]]; cA = [[-1, -1], [-1, -1]]; cAfull = [-1, -1]; cB = [[-1, -1], [-1, -1]]; ldB = [[-1, -1], [-1, -1]]
    grA = [[0, 0], [0, 0]]; grB = [[0, 0], [0, 0]]
    ldrr, ldown, ldlast = 0, -1, 1
    segs = [J[pl[p][0]]["seg"] for p in (0, 1) if pl[p]]
    seg_cur = min(segs) if segs else 0
    st_rem = [0, 0]                            # feeder staging units
    # ---------------------------------------------------------------- records
    T = [dict(tile_id=t, partition_id=J[t]["part"], M=J[t]["m"], K=J[t]["k"], N=J[t]["n"], full=J[t]["full"]) for t in range(nj)]
    BT = []
    cnt = dict(load_cycles=0, port_beats=[0, 0], port_hold=[0, 0], payload_bytes=0, physical_bytes=0, a_writes=0, b_rows=0, conv_contention=0, frozen=[0, 0],
               act=[[0] * 16 for _ in range(2)], l0_bank_reads=[], l0_bank_conflicts=[], l0_stall=[0, 0], l0_write_words=0, l0_write_wait=0)
    # ---------------------------------------------------------------- banked L0 (rtl/l0): reader slots per port, banks, writer
    L0 = l0 is not None
    GVON = False
    if L0:
        assert PF == BWR and not o["uncon"]
        LB, LRLAT, LTP, LARB, LACC, LFIX, LRB, LNL = l0["NB"], l0["RLAT"], l0["TP"], l0["ARB"], l0["ACC"], l0["FIXED"], l0["RB"], l0["NL"]
        cnt["l0_bank_reads"] = [0] * LB; cnt["l0_bank_conflicts"] = [0] * LB
        slots = [[], []]                       # per port, oldest first: dict(banks, sent, got_at, info)
        desc = [None, None]                    # descriptor on its way into the reader in the current cycle
        ndesc = [None, None]
        acc_c, rrc_, rrw_ = [0] * LB, [0] * LB, [0] * LB
        W = dict(wrmb=0, wrmode=0, wrburst=1, wrboff=0, wrgroup=0, WB=1, wrlanes=1); W.update(writer or {})
        wcredit, wr_left, wr_n, wrnd = 0, 0, 0, 0xC0FFEE11
        WBK = wback is not None
        NWL = wback["NWL"] if WBK else 1
        WARB, WFIX = (wback.get("WARB", 0), wback.get("WFIX", 0)) if WBK else (0, 0)
        WPRI = dict(dict(rw=0, dm=1, gc=2, gi=2), **((wback or {}).get("WPRI") or {})); WBND = (wback or {}).get("WBND", 0)
        DMAON = dma is not None
        assert not DMAON or WBK
        GVON = gvu is not None
        assert not GVON or WBK
        NWC = ((2 + int(DMAON) + int(GVON)) if WBK else 1); BGC = NWC - 1; GVC = 1 + int(DMAON)
        NRC = NP + int(GVON); RARB = gvu.get("RARB", 0) if GVON else 0; RBND = gvu.get("RBND", 8) if GVON else 8
        rwt_ = [0] * LB
        WURG = wback.get("wurg", (wback.get("F", 4) + 1) // 2) if WBK else 0
        if GVON:
            GO = gvu["ops"]; GVL, GGAP, GLOOP, GNEED = gvu["vl"], gvu.get("gap", 0), gvu.get("loop", 0), gvu.get("need", {})
            g_q = []; g_act = None; g_rl = g_cl = g_wl = 0; g_ph = 0; g_gapc = 0; g_pr = g_pw = 0
            gslots = []; glv = [None] * NWL
            gpush = gcur = 0; gt_valid = None; gt_prev = False
            cnt.update(gvu_words_read=0, gvu_words_written=0, gvu_read_wait=0, gvu_write_wait=0, gvu_busy=0, gvu_desc=0, gvu_steps=0, gvu_done=[], gvu_start=[], gvu_stall=0, gvu_wait=[0, 0],
                       gvu_bank_reads=[0] * LB, gvu_bank_writes=[0] * LB)
        if DMAON:
            DO = dma["ops"]
            resident = {(o_["kind"], o_["blk"]) for o_ in DO if o_["init"]} | {("A", j_["a"]) for j_ in J if j_.get("src") is not None}
            slot_own = {o_["slot"]: (o_["kind"], o_["blk"]) for o_ in DO if o_["init"]}
            dpush = 0
            while dpush < len(DO) and DO[dpush]["init"]:
                dpush += 1
            dcur = dpush
            dwords = [None] * len(DO); doff = 0
            for i_, o_ in enumerate(DO):
                dwords[i_] = doff
                if not o_["init"]:
                    doff += o_["words"]
            dsp = dend = 0; dcredit = 0; dt_valid = None; dt_prev = False; ds_count = 0
            ING = dma.get("ingq", 0); LK = dma.get("link") or {}
            iq = 0; lk_sent = lk_prod = lk_uq = 0; lk_cred = ING; lk_ret = [0] * 64; ig_count = 0; dwtot_ = doff
            cnt.update(link_offered=0, link_accepted=0, ing_full=0, ing_empty=0, link_bp=0, link_cstarve=0, up_pstall=0, ing_lvl_sum=0, ing_lvl_max=0, up_uq_max=0, ing_starve=0, ing_hist=[0] * 6)
            m_q = []; m_act = None; m_left = 0; m_pos = 0; dl = [None] * NWL        # the DMA: descriptor queue, active transfer, words left, next word, lane registers (bank)
            acc_t = [False] * nj
            cnt.update(dma_words=0, dma_lane_wait=0, dma_link_limited=0, dma_no_region=0, dma_wait=[0, 0], dma_done=[])
        wage = [[0] * NWC for _ in range(LB)]   # per bank and write client: cycles it has asked the bank without a grant
        WB_EDGES = (0, 1, 2, 4, 8, 16, 32, 64)  # wait histogram buckets: 0, 1, 2, 3-4, 5-8, 9-16, 17-32, 33-64, more
        cnt.update(wwait_max=[0] * NWC, wwait_hist=[[0] * 9 for _ in range(NWC)], wwait_sum=[0] * NWC)
        bgv = [None] * NWL                     # background writer: per lane, the bank of the word it holds (None: free)
        nbgv = list(bgv)
        wrr = [0] * LB
        fifo, ov, wv = [], None, None          # result FIFO (rows), epilogue register, the result writer's row register
        FR = wback.get("F", 4) if WBK else 4
        cnt.update(l0_bank_writes=[0] * LB, l0_bank_ww=[0] * LB, wbk_words=0, wbk_lane_wait=0, wbk_rows=0, wbk_hold=0, wbk_blocked=0, fifo_full=0, dep_wait=[0, 0])
        sout = [[0] * 3 for _ in range(2)]
    else:
        WBK = False
    committed = 0
    done_t = [False] * nj
    last_commit = 0
    drained = 0
    last_drain = 0
    cyc_L = [0, 0]

    def brows(j):
        r = BW // (J[j]["n"] if DENSE else C)
        r = min(r, PF)
        if r > BWR:
            r -= r % BWR
        return r

    def port_of(p, t, j):
        if TOPO == 1:
            return 1 if t == 2 else 0
        if TOPO == 2:
            return dbbuf[p] if t == 2 else (1 if t == 1 else (0 if J[j]["full"] else p))
        return 0

    c = 0
    while (committed if WBK else drained) < nj or (L0 and GVON and (g_act is not None or g_q or gt_valid is not None or gcur != gpush or (not GLOOP and gpush < len(GO)))):
        c += 1
        if c > max_cycles:
            raise RuntimeError("no progress")
        # ============================================================ signals of cycle c
        x = [None] * R
        x[0] = (hv[0], hk[0], hm[0], hac[0])
        for gi in range(1, R):
            x[gi] = (hv[1], hk[1], hm[1], hac[1]) if (gi == H and mode) else rs[gi]
        av = [0] * R; tok = [0] * R
        for gi in range(R):
            lrow = gi - H if (mode and gi >= H) else gi
            av[gi] = 1 if (x[gi][0] and lrow < x[gi][2]) else 0
            tok[gi] = av[gi] and x[gi][1] == 0
        sd = [dsl[0], 2 + dsl[1]]; sw = [wsl[0], 2 + wsl[1]]; sn_ = [1 - wsl[0], 2 + 1 - wsl[1]]
        want = [1 if (sv[sd[p]] and scd[sd[p]] == 0 and dr[p] <= sel[sd[p]]) else 0 for p in (0, 1)]
        g = rr if (want[0] and want[1]) else want[1]
        ovalid = [want[0], want[1]] if NCB == 2 else [want[0] and not g, want[1] and g]
        ffull = WBK and len(fifo) == FR
        gf = rrf if (ovalid[0] and ovalid[1]) else int(bool(ovalid[1]))      # the FIFO's own arbiter
        push2 = bool(WBK and NCB == 2 and ovalid[0] and ovalid[1] and len(fifo) + 2 <= FR)
        if push2:
            fire = [True, True]
        elif ovalid[0] and ovalid[1]:
            fire = [not ffull and gf == 0, not ffull and gf == 1]
        else:
            fire = [ovalid[0] and not ffull, ovalid[1] and not ffull]
        anyfire = fire[0] or fire[1]
        drained_row = lambda r__: (fire[0] and dr[0] == r__) or (fire[1] and H + dr[1] == r__)
        conf = [0, 0]
        for gi in range(R):
            if tok[gi] and own[gi] and not drained_row(gi):
                conf[1 if (mode and gi >= H) else 0] = 1
        enp = [not conf[0], not conf[1]]
        en = [enp[0], enp[1] if mode else enp[0]]
        launch = [bool(pv[p] and enp[p] and not sv[sw[p]] and (not sv[sn_[p]] or scd[sn_[p]] <= 1) and (not hv[p] or hk[p] + 1 == hkl[p])) for p in (0, 1)]
        all_idle = not (pv[0] or pv[1] or hv[0] or hv[1] or any(sv))
        mode_ok = (mode_req == mode) or all_idle
        ready = [bool(not pv[0] and mode_ok), bool(not pv[1] and mode_ok and mode_req)]
        # operand contexts in use
        def bits(rows, ctx):
            return any(av[gi] and x[gi][3] == ctx for gi in rows)
        lo, hi = range(0, H), range(H, R)
        st_a = [[int((pv[p] and pac[p] == cx) or (hv[p] and hac[p] == cx)) for cx in (0, 1)] for p in (0, 1)]
        rd_lo = [bits(lo, cx) for cx in (0, 1)]; rd_hi = [bits(hi, cx) for cx in (0, 1)]
        deep = [any(av[gi] and x[gi][3] == cx and x[gi][2] > H for gi in lo) for cx in (0, 1)]
        a_use = [[bool(st_a[0][cx] or rd_lo[cx]) for cx in (0, 1)],
                 [bool((st_a[1][cx] if mode else (st_a[0][cx] or deep[cx])) or rd_hi[cx]) for cx in (0, 1)]]
        y0 = [(hv[0], hbc[0])] + c0[1:]
        y1 = [(hv[1], hbc[1], hsh)] + c1[1:]
        st_b0 = [bool((pv[0] and pbc[0] == cx) or (hv[0] and hbc[0] == cx) or any(v and q == cx for v, q in y0)) for cx in (0, 1)]
        st_b1 = [bool(pv[1] and pbc[1] == cx) for cx in (0, 1)]
        rd_s1 = [any(v and s_ and q == cx for v, q, s_ in y1) for cx in (0, 1)]
        rd_b1 = [any(v and not s_ and q == cx for v, q, s_ in y1) for cx in (0, 1)]
        b_use = [[bool(st_b0[cx] or (psh and st_b1[cx]) or rd_s1[cx]) for cx in (0, 1)], [bool((not psh and st_b1[cx]) or rd_b1[cx]) for cx in (0, 1)]]
        # feeder: will the unit accept a B beat in the next cycle
        b_rdy_nxt = [True, True]
        for u in range(NU):
            pb = 0 if TOPO == 0 else (1 if TOPO == 1 else u)
            bt = beats[pb]
            acc = bt is not None and bt["kind"] == 2 and st_rem[u] == 0
            b_rdy_nxt[u] = (st_rem[u] <= BWR) if st_rem[u] else not (acc and bt["rows"] > BWR)
        # banked L0 in cycle c: word requests of the readers, per-bank arbitration, the beat that leaves, what the sequencer will see
        delivered = []
        if L0:
            req = {}
            for q in range(NP):
                for jl in range(LNL):
                    for sl in slots[q]:
                        if jl < len(sl["banks"]) and not sl["sent"][jl]:
                            req[(q, jl)] = sl
                            break
            if GVON:
                for jl in range(LNL):
                    for sl in gslots:
                        if jl < len(sl["banks"]) and not sl["sent"][jl]:
                            req[(NP, jl)] = sl
                            break
            grant, wgrant = [], set()
            wlane = [[None] * NWL for _ in range(NWC)]          # per write client and lane: the bank asked for in this cycle
            if WBK and wv is not None:
                for wl_ in range(NWL):
                    if wl_ < len(wv["banks"]) and wv["pend"][wl_]:
                        wlane[0][wl_] = wv["banks"][wl_]
            wlane[BGC] = list(bgv)
            if GVON:
                wlane[GVC] = list(glv)
            if DMAON:
                wlane[1] = list(dl)
            for b_ in range(LB):
                hit, other = None, False
                for cc_ in range(NRC):
                    cq = (NRC - 1 - cc_) if (NRC > 1 and (RARB == 2 or (RARB == 0 and rrc_[b_]) or (RARB == 3 and rwt_[b_] >= RBND))) else cc_
                    for jl in range(LNL):
                        sl = req.get((cq, jl))
                        if sl is not None and sl["banks"][jl] == b_ and (not LFIX or b_ % LNL == jl):
                            if hit is None:
                                hit = (cq, jl)
                            elif cq != hit[0]:
                                other = True
                wwant, wx, wother = False, None, False
                if WARB == 4:                          # priority levels, and the clients that have waited the bound first (the oldest of them first)
                    lv_ = [3] * NWC
                    lv_[0] = WPRI["rw"]
                    if DMAON:
                        lv_[1] = WPRI["dm"]
                    if GVON:
                        lv_[GVC] = WPRI["gc"] if (g_act is not None and GO[g_act].get("crit")) else WPRI["gi"]
                    word_ = sorted(range(NWC), key=lambda c_: (0, -wage[b_][c_], c_) if (WBND and wage[b_][c_] >= WBND) else (1, lv_[c_], c_))
                for cc_ in range(NWC):
                    wc_ = word_[cc_] if WARB == 4 else ((wrr[b_] + cc_) % NWC) if (WARB == 1 or (WARB == 3 and len(fifo) < WURG)) else ((NWC - 1 - cc_) if WARB == 2 else cc_)
                    for wl_ in range(NWL):
                        if wlane[wc_][wl_] == b_ and (not WFIX or b_ % NWL == wl_):
                            if not wwant:
                                wwant, wx = True, (wc_, wl_)
                            else:
                                wother = True
                rd_g = wr_g = False
                if acc_c[b_] == 0:
                    if LTP:
                        rd_g, wr_g = hit is not None, wwant
                    elif hit is not None and wwant:
                        if LARB == 1 or (LARB == 2 and rrw_[b_]):
                            wr_g = True
                        else:
                            rd_g = True
                        rrw_[b_] ^= 1
                    else:
                        rd_g, wr_g = hit is not None, wwant
                    if rd_g and other:
                        rrc_[b_] ^= 1
                if rd_g:
                    grant.append(hit); cnt["l0_bank_reads"][b_] += 1
                if rd_g and hit[0] != 0:
                    rwt_[b_] = 0
                elif any(cq_ > 0 and sl_["banks"][jl_] == b_ and not (rd_g and (cq_, jl_) == hit) for (cq_, jl_), sl_ in req.items()):
                    rwt_[b_] = min(255, rwt_[b_] + 1)
                if wr_g:
                    wgrant.add(wx); wrr[b_] = (wx[0] + 1) % NWC
                    cnt["l0_bank_writes"][b_] += 1; cnt["l0_bank_ww"][b_] += int(wother)
                for c_ in range(NWC):                  # the wait of every write client at this bank
                    if wr_g and wx[0] == c_:
                        a_ = wage[b_][c_]
                        cnt["wwait_hist"][c_][next((i_ for i_, e_ in enumerate(WB_EDGES) if a_ <= e_), 8)] += 1; cnt["wwait_sum"][c_] += a_
                        cnt["wwait_max"][c_] = max(cnt["wwait_max"][c_], a_)
                        wage[b_][c_] = 0
                    elif any(wlane[c_][wl_] == b_ and (not WFIX or b_ % NWL == wl_) for wl_ in range(NWL)):
                        wage[b_][c_] = min(255, wage[b_][c_] + 1)
                    else:
                        wage[b_][c_] = 0
                lost = any(wlane[wc_][wl_] == b_ and (wc_, wl_) not in wgrant for wc_ in range(NWC) for wl_ in range(NWL)) or any(sl["banks"][jl] == b_ and not (rd_g and (cq, jl) == hit) for (cq, jl), sl in req.items())
                cnt["l0_bank_conflicts"][b_] += int(lost)
                if acc_c[b_]:
                    acc_c[b_] -= 1
                elif rd_g or wr_g:
                    acc_c[b_] = LACC - 1
            pop = [None, None]; push = [desc[q] is not None for q in range(2)]
            for q in range(NP):
                if slots[q]:
                    h_ = slots[q][0]
                    if all(g_ is not None and g_ <= c - 1 for g_ in h_["got_at"]):
                        pop[q] = h_; delivered.append((q, h_))
                    else:
                        cnt["l0_stall"][q] += 1
            d_rdy_nxt = [len(slots[q]) + int(push[q]) - int(pop[q] is not None) < LRB for q in range(2)]
            cnt["l0_write_words"] += sum(1 for wl_ in range(NWL) if bgv[wl_] is not None and (BGC, wl_) in wgrant)
            cnt["l0_write_wait"] += sum(1 for wl_ in range(NWL) if bgv[wl_] is not None and (BGC, wl_) not in wgrant)
            if DMAON:                                # the DMA in cycle c: lanes granted, words taken from the link, transfer done, next transfer started
                dgr = [dl[wl_] is not None and (1, wl_) in wgrant for wl_ in range(NWL)]
                cnt["dma_words"] += sum(dgr); cnt["dma_lane_wait"] += sum(1 for wl_ in range(NWL) if dl[wl_] is not None and not dgr[wl_])
                dfree = [dl[wl_] is None or dgr[wl_] for wl_ in range(NWL)]
                d_take = min(min(iq, dma["lanes"]) if ING else ds_count, sum(dfree), m_left) if m_act is not None else 0
                ig_take = min(ig_count, LK["pw"], ING - iq) if ING else 0
                d_done = m_act is not None and m_left == 0 and all(dfree)
                d_start = (m_act is None or d_done) and bool(m_q)
                d_ready = len(m_q) < 2
                d_busy = m_act is not None or bool(m_q)
            if GVON:                                 # the vector-unit client in cycle c
                gop = GO[g_act] if g_act is not None else None
                g_rd = gop is not None and (gop["rd0"] or gop["rd1"]); g_two = gop is not None and gop["rd0"] and gop["rd1"]; g_wr = gop is not None and gop["wr"]
                ggr = [glv[wl_] is not None and (GVC, wl_) in wgrant for wl_ in range(NWL)]
                g_wfree = all(glv[wl_] is None or ggr[wl_] for wl_ in range(NWL))
                g_nwr = min(GVL, g_rl)
                g_dsc = bool(g_rd and g_rl > 0 and g_gapc == 0 and len(gslots) < LRB)
                g_head = gslots[0] if gslots and all(g_ is not None and g_ <= c - 1 for g_ in gslots[0]["got_at"]) else None
                g_take = g_head is not None and ((not g_head["last"]) or (not g_wr) or g_wfree)
                g_srw = bool(g_take and g_head["last"] and g_wr)
                g_sf = bool(gop is not None and not g_rd and g_wr and g_wl > 0 and g_gapc == 0 and g_wfree)
                g_nws = min(GVL, g_wl) if g_sf else (g_head["nw"] if g_srw else 0)
                g_done = bool(gop is not None and (not g_rd or g_cl == 0) and (not g_wr or g_wl == 0) and g_wfree)
                g_start = (g_act is None or g_done) and bool(g_q)
                g_ready = len(g_q) < 2
                g_busy = g_act is not None or bool(g_q)
                nrg_ = sum(1 for (cq, jl) in grant if cq == NP)
                cnt["gvu_words_read"] += nrg_; cnt["gvu_read_wait"] += sum(1 for (cq, jl) in req if cq == NP) - nrg_
                cnt["gvu_words_written"] += sum(ggr); cnt["gvu_write_wait"] += sum(1 for wl_ in range(NWL) if glv[wl_] is not None and not ggr[wl_])
                cnt["gvu_busy"] += int(g_busy); cnt["gvu_desc"] += int(g_dsc); cnt["gvu_steps"] += int(g_srw or g_sf or (g_take and g_head["last"] and not g_wr))
                cnt["gvu_stall"] += int(bool(gslots) and g_head is None)
                for (cq, jl) in grant:
                    if cq == NP:
                        cnt["gvu_bank_reads"][req[(cq, jl)]["banks"][jl]] += 1
                for wl_ in range(NWL):
                    if ggr[wl_]:
                        cnt["gvu_bank_writes"][glv[wl_]] += 1
            # the result path and the result writer in cycle c
            w_all = w_take = o_take = f_pop = False
            if WBK:
                if wv is not None:
                    ng_ = sum(1 for wl_ in range(len(wv["banks"])) if wv["pend"][wl_] and (0, wl_) in wgrant)
                    cnt["wbk_words"] += ng_; cnt["wbk_lane_wait"] += sum(wv["pend"]) - ng_
                    w_all = all((not wv["pend"][wl_]) or (0, wl_) in wgrant for wl_ in range(len(wv["banks"])))
                    cnt["wbk_blocked"] += int(not w_all)
                r_ready = wv is None or w_all
                o_take = ov is not None and r_ready
                cnt["wbk_hold"] += int(ov is not None and not r_ready)
                f_pop = bool(fifo) and (ov is None or o_take)
                cnt["fifo_full"] += int(ffull); cnt["fifo_max"] = max(cnt.get("fifo_max", 0), len(fifo))
                if wv is not None and w_all:
                    cnt["wbk_rows"] += 1
                    if wv["last"]:
                        T[wv["tile"]]["commit_cycle"] = c; done_t[wv["tile"]] = True; committed += 1; last_commit = c
            if "debug" in cnt:
                cnt["debug"].append((c, dact[0], dact[1], len(slots[0]), sum(1 << wlane[wc_][wl_] for (wc_, wl_) in wgrant), sum(1 << b_ for b_ in range(LB) if any(req[g_]["banks"][g_[1]] == b_ for g_ in grant)),
                                     sum(1 << jl for (cq, jl) in req), sum(1 << jl for (cq, jl) in grant)))
        # ============================================================ records of cycle c
        f_inp = [None, None]
        for p in (0, 1):
            if hv[p] and hk[p] == 0 and enp[p] and "compute_start_cycle" not in T[htag[p]]:
                T[htag[p]]["compute_start_cycle"] = c
            if fire[p]:
                t = stag[sd[p]]
                T[t].setdefault("drain_start_cycle", c); T[t]["drain_end_cycle"] = c
                if WBK:
                    f_inp[p] = dict(tile=t, row=dr[p], last=dr[p] + 1 == sm[sd[p]])
            if not enp[p]:
                cnt["frozen"][p] += 1
            cnt["act"][p][dact[p]] += 1
        cnt["conv_contention"] += int(want[0] and want[1])
        if L0:                                     # beats handed to the feeder in this cycle: accounting and block completion
            cyc_L = [0, 0]
            for q, sl in delivered:
                dp, dt, dj_, isb_, rows_, nb_ = sl["info"]
                sout[dp][dt] -= 1; cyc_L[dp] = 1
                cnt["port_beats"][q] += 1; cnt["payload_bytes"] += nb_; cnt["physical_bytes"] += 2 * BW
                tt = T[dj_]; key = "b" if isb_ else "a"
                tt.setdefault(key + "_load_start_cycle", c); tt[key + "_load_end_cycle"] = c
                if sout[dp][dt] == 0 and sst[dp][dt] == S_DONE:
                    if not isb_:
                        if sst[dp][0] == S_DONE and sst[dp][1] == S_DONE and sout[dp][0] + sout[dp][1] == 0:
                            if J[dj_]["full"]:
                                cAfull[dac[dp]] = J[dj_]["a"]
                            else:
                                cA[dp][dac[dp]] = J[dj_]["a"]
                    else:
                        bb_ = dbbuf[dp]
                        cB[bb_][dbc[dp]] = J[dj_]["b"]; ldB[bb_][dbc[dp]] = -1
        if cyc_L[0] or cyc_L[1]:
            cnt["load_cycles"] += 1
        for q in range(NP):
            if beats[q] is not None and not L0:
                if beats[q]["hold"]:
                    cnt["port_hold"][q] += 1
                else:
                    cnt["port_beats"][q] += 1
        if L0 and DMAON:                             # the bench's DMA sequencer at edge c: what happened, then what it drives in cycle c + 1
            dsp += d_take; dcredit -= 1000 * dma["WB"] * d_take
            if ING:                                  # the physical interface and the ingress buffer in cycle c, then the sender's side for cycle c + 1
                if committed < nj or c == last_commit:       # occupancy statistics over the matrix run (to the last commit)
                    cnt["link_offered"] += ig_count; cnt["link_accepted"] += ig_take; cnt["ing_full"] += int(iq == ING); cnt["ing_empty"] += int(iq == 0); cnt["link_bp"] += int(ig_count > ig_take)
                    cnt["ing_lvl_sum"] += iq; cnt["ing_lvl_max"] = max(cnt["ing_lvl_max"], iq)
                    cnt["ing_hist"][0 if iq == 0 else 5 if iq == ING else 1 if 4 * iq <= ING else 2 if 2 * iq <= ING else 3 if 4 * iq <= 3 * ING else 4] += 1
                    cnt["ing_starve"] += int(d_busy and iq == 0)
                lk_sent += ig_take
                on_ = (not LK.get("per")) or (c % LK["per"]) < LK["on"]
                if LK["mode"] == 3:
                    lk_uq -= ig_take; lk_cred -= ig_take
                    lk_ret[0] = d_take
                    lk_cred += lk_ret[LK.get("cl", 0)]
                    lk_ret = [0] + lk_ret[:-1]
                    p_ = LK["burst"] if on_ else 0
                    p_ = min(p_, dwtot_ - lk_prod)
                    if p_ > LK["uq"] - lk_uq:
                        cnt["up_pstall"] += 1; p_ = LK["uq"] - lk_uq
                    lk_uq += p_; lk_prod += p_; cnt["up_uq_max"] = max(cnt["up_uq_max"], lk_uq)
                    nig = min(lk_uq, LK["pw"])
                    if nig > lk_cred:
                        cnt["link_cstarve"] += 1; nig = lk_cred
                else:
                    nig = 0 if (LK["mode"] == 2 and not on_) else min(dwtot_ - lk_sent, LK["pw"])
            if d_done:
                resident.add((DO[dcur]["kind"], DO[dcur]["blk"])); cnt["dma_done"].append(c)
                dcur += 1
                while dcur < len(DO) and DO[dcur]["init"]:
                    dcur += 1
            dcredit = min(dcredit + (dma["mb"] if not dma.get("per") else (dma["mb"] * dma["per"] // dma["on"] if (c % dma["per"]) < dma["on"] else 0)), 1000 * dma["cap"])
            if committed < nj or c == last_commit:          # over the matrix run (to the last commit), as the bench counts it
                cnt["dma_buf_max"] = max(cnt.get("dma_buf_max", 0), dcredit); cnt["dma_buf_sum"] = cnt.get("dma_buf_sum", 0) + dcredit
            dt_prev = dt_valid is not None
            ndt = None
            elig = dpush < len(DO) and (DO[dpush]["pre"] < 0 or acc_t[DO[dpush]["pre"]])
            if dpush < len(DO) and not elig and not d_busy:
                cnt["dma_no_region"] += 1
            if elig and d_ready and not dt_prev:
                o_ = DO[dpush]
                old_ = slot_own.get(o_["slot"])
                if old_ is not None:
                    resident.discard(old_)
                slot_own[o_["slot"]] = (o_["kind"], o_["blk"])
                ndt = dpush; dend = dwords[dpush] + o_["words"]
                dpush += 1
                while dpush < len(DO) and DO[dpush]["init"]:
                    dpush += 1
            avail_ = dend - dsp
            nds = min(avail_, dma["lanes"])
            if nds * 1000 * dma["WB"] > dcredit:
                if dcur < dpush:
                    cnt["dma_link_limited"] += 1
                nds = max(0, dcredit // (1000 * dma["WB"]))
        if L0 and GVON:                              # the bench's vector-unit sequencer at edge c
            if g_done:
                cnt["gvu_done"].append(c); gcur += 1
            o_ = GO[gpush % len(GO)]
            more_ = (committed < nj) if GLOOP else (gpush < len(GO))
            elig = more_ and (o_["pre"] < 0 or done_t[o_["pre"]]) and c >= o_["at"]
            gt_prev = gt_valid is not None
            ngt = None
            if elig and g_ready and not gt_prev and gpush - gcur < 2:
                ngt = gpush % len(GO); cnt["gvu_start"].append(c + 1); gpush += 1
        if o["cvpol"] == 2 and want[0] and want[1]:
            cv_debt += 1
        if o["cvpol"]:
            for p in (0, 1):
                if launch[p] and cv_pend[p]:
                    cv_iv[p] = c - cv_l[p] if cv_l[p] >= 0 else 0
                    cv_l[p] = c; cv_t[p] = cv_nt[p]; cv_m[p] = cv_nm[p]; cv_pend[p] = 0
        # ============================================================ the sequencer at edge c (decides cycle c + 1)
        nbeats = [None, None]
        for q in range(2):
            po[q] = -1
            if gapc[q] > 0:
                gapc[q] -= 1
            if bland[q] > 0:
                bland[q] -= 1
            for cx in range(2):
                grA[q][cx] = 0; grB[q][cx] = 0
                if plc[q][cx] > 0:
                    plc[q][cx] -= 1
                    if plc[q][cx] == 0:
                        cB[q][cx] = plk[q][cx]; ldB[q][cx] = -1
        cyc_L = [0, 0]
        if o["srcmb"]:
            credit = min(0, credit + o["srcmb"])
        if L0:
            ndesc = [None, None]
            nbgv = list(bgv)
            if W["wrmb"]:
                g_ = W["wrgroup"] or LB
                wcredit += W["wrmb"]
                for wl_ in range(NWL):
                    if bgv[wl_] is not None and (BGC, wl_) in wgrant:
                        nbgv[wl_] = None
                        if wr_left > 0:
                            wr_left -= 1
                if wr_left == 0 and wcredit >= 1000 * W["WB"] * W["wrburst"]:
                    wr_left = W["wrburst"]; wcredit -= 1000 * W["WB"] * W["wrburst"]
                outst = sum(1 for v_ in nbgv if v_ is not None)
                for _ in range(W["wrlanes"]):
                    if wr_left - outst <= 0:
                        break
                    wt = _lfsr(_lfsr(wrnd))
                    n_ = wr_n if W["wrmode"] == 0 else ((wt >> 4) & 0xFFFFF)
                    bank_ = W["wrboff"] + (n_ % g_)
                    if WFIX:
                        ln = bank_ % NWL
                    else:
                        ln = next((wl_ for wl_ in range(W["wrlanes"]) if nbgv[wl_] is None), -1)
                    if ln < 0 or nbgv[ln] is not None:
                        break
                    wrnd = wt; nbgv[ln] = bank_; outst += 1; wr_n += 1
        # segment advance
        adv, nxt_seg = True, 1 << 30
        for p in (0, 1):
            if dstate[p] not in (D_NEXT, D_DONE):
                adv = False
            elif dpos[p] < len(pl[p]):
                s_ = J[pl[p][dpos[p]]]["seg"]
                if s_ <= seg_cur:
                    adv = False
                nxt_seg = min(nxt_seg, s_)
        if adv and nxt_seg != (1 << 30):
            seg_cur = nxt_seg

        def useA(h, cx):
            return cx >= NCX or a_use[h][cx] or grA[h][cx]

        def useB(b, cx):
            return cx >= NCX or b_use[b][cx] or grB[b][cx]

        def place_a(p, j):
            full = J[j]["full"]; found = -1
            for cx in range(NCX):
                if (cAfull[cx] == J[j]["a"]) if full else (cA[p][cx] == J[j]["a"]):
                    found = cx
            if found >= 0:
                dac[p] = found
                if full:
                    clA[0][found] = clA[1][found] = p + 1
                else:
                    clA[p][found] = p + 1
                sst[p][0] = sst[p][1] = S_DONE
                return True
            for cx in range(NCX - 1, -1, -1):
                if (clA[0][cx] == 0 and clA[1][cx] == 0 and not useA(0, cx) and not useA(1, cx)) if full else (clA[p][cx] == 0 and not useA(p, cx)):
                    found = cx
            if found < 0:
                return False
            dac[p] = found; dlda[p] = 1
            if full:
                clA[0][found] = clA[1][found] = p + 1; cA[0][found] = cA[1][found] = -1
            else:
                clA[p][found] = p + 1; cA[p][found] = -1
            cAfull[found] = -1
            sst[p][0] = S_LOAD; scur[p][0] = 0; send[p][0] = J[j]["m"]; sseg[p][0] = 0; splc[p][0] = c + 1; sst[p][1] = S_DONE
            if TOPO == 2 and full and J[j]["m"] > H and not o["uncon"]:
                send[p][0] = H; sst[p][1] = S_LOAD; scur[p][1] = H; send[p][1] = J[j]["m"]; sseg[p][1] = 0; splc[p][1] = c + 1
            return True

        def place_b(p, j):
            bb = 1 if (p == 1 and not J[j]["shared"]) else 0
            dbbuf[p] = bb; found = -1
            for cx in range(NCX):
                if cB[bb][cx] == J[j]["b"]:
                    found = cx
            if found >= 0:
                dbc[p] = found; clB[bb][found] |= (1 << p); sst[p][2] = S_DONE
                return True
            if any(ldB[bb][cx] == J[j]["b"] for cx in range(NCX)):
                return False
            for cx in range(NCX - 1, -1, -1):
                if clB[bb][cx] == 0 and not useB(bb, cx):
                    found = cx
            if found < 0:
                return False
            dbc[p] = found; dldb[p] = 1; clB[bb][found] = (1 << p); cB[bb][found] = -1; ldB[bb][found] = J[j]["b"]
            sst[p][2] = S_LOAD; scur[p][2] = 0; send[p][2] = J[j]["k"]; sseg[p][2] = 0; splc[p][2] = c + 1
            return True

        def serve(p, t, st):
            nonlocal credit, ldown
            if sst[p][t] != S_LOAD:
                return st
            j = dj[p]; isb = t == 2; q = port_of(p, t, j); bb = dbbuf[p]; jb = J[j]
            if isb:
                rows = (jb["k"] - scur[p][t]) if o["uncon"] else min(brows(j), jb["k"] - scur[p][t]); nb = 2 * jb["n"] * rows
            elif o["uncon"]:
                rows = send[p][t] - scur[p][t]; nb = 2 * jb["k"] * rows
            else:
                rows = 1; nb = 2 * min(AW, jb["k"] - sseg[p][t] * AW)
            up = lambda a: a if RANK.get(a, 0) > RANK.get(st, 0) else st
            if L0:
                if po[q] == p:
                    return st
                if rqf[p][t] < 0:
                    rqf[p][t] = c + 1
                if po[q] >= 0:
                    return up(A_PORT)
                if gapc[q] != 0:
                    return up(A_GAP)
                if not d_rdy_nxt[q]:
                    return up(A_SRC)
                po[q] = p; gapc[q] = o["ldgap"] + 1
                if isb:
                    e_ = sched[("B", jb["b"])][scur[p][t] // brows(j)]
                else:
                    e_ = sched[("A", jb["a"])][scur[p][t] * math.ceil(jb["k"] / AW) + sseg[p][t]]
                ndesc[q] = dict(banks=list(e_["banks"]), sent=[False] * len(e_["banks"]), got_at=[None] * len(e_["banks"]), info=(p, t, j, isb, rows, nb))
                sout[p][t] += 1
            elif not o["uncon"]:
                if po[q] == p:
                    return st
                if rqf[p][t] < 0:
                    rqf[p][t] = c + 1
                if po[q] >= 0 or (hold[q] is not None and hold[q] != (p, t)):
                    return up(A_PORT)
                if gapc[q] != 0:
                    return up(A_GAP)
                if (o["srcmb"] and credit < 0) or c + 1 < splc[p][t] + o["srclat"]:
                    return up(A_SRC)
                if isb and not b_rdy_nxt[bb if TOPO == 2 else 0]:
                    st = up(A_RDY)
                    if not o["ldskip"]:
                        po[q] = p; hold[q] = (p, t); nbeats[q] = dict(kind=2, rows=rows, hold=True, part=p, tile=j)
                    return st
                po[q] = p; gapc[q] = o["ldgap"] + 1; hold[q] = None
                if o["srcmb"]:
                    credit -= 1000 * nb
                nbeats[q] = dict(kind=2 if isb else 1, rows=rows, hold=False, part=p, tile=j)
                cnt["physical_bytes"] += 2 * BW
            elif rqf[p][t] < 0:
                rqf[p][t] = c + 1
            st = up(A_LOAD)
            ldown = p
            if not L0:
                cyc_L[p] = 1; cnt["payload_bytes"] += nb
            BT.append(dict(cycle=c + 1, partition_id=p, tile_id=j, operand="B" if isb else "A", index=scur[p][t], rows=rows, payload_bytes=nb, port_id=-1 if o["uncon"] else q,
                           wait_cycles=c + 1 - rqf[p][t]))
            tt = T[j]; key = "b" if isb else "a"
            if not L0:
                tt.setdefault(key + "_load_start_cycle", c + 1); tt[key + "_load_end_cycle"] = c + 1
            tt[key + "_load_cycles"] = tt.get(key + "_load_cycles", 0) + 1
            if not isb:
                cnt["a_writes"] += 0 if o["uncon"] else 1
                if o["uncon"]:
                    scur[p][t] = send[p][t]
                else:
                    sseg[p][t] += 1
                    if sseg[p][t] * AW >= jb["k"]:
                        sseg[p][t] = 0; scur[p][t] += 1
                if scur[p][t] == send[p][t]:
                    sst[p][t] = S_DONE
                    if not L0 and sst[p][0] == S_DONE and sst[p][1] == S_DONE:
                        if jb["full"]:
                            cAfull[dac[p]] = jb["a"]
                        else:
                            cA[p][dac[p]] = jb["a"]
            else:
                scur[p][t] += rows
                cnt["b_rows"] += 0 if o["uncon"] else rows
                if scur[p][t] == jb["k"]:
                    sst[p][t] = S_DONE
                    land = 0 if o["uncon"] else ((rows + BWR - 1) // BWR - 1)
                    if L0:
                        pass
                    elif land == 0:
                        cB[bb][dbc[p]] = jb["b"]; ldB[bb][dbc[p]] = -1
                    else:
                        plc[bb][dbc[p]] = land; plk[bb][dbc[p]] = jb["b"]; bland[p] = land
                    tt["b_landed_cycle"] = c + 1 + land
            rqf[p][t] = -1
            return st

        def seq_step(p):
            """returns True if it should be called again in this cycle"""
            nonlocal ldown, ldlast, mode_req, cv_debt
            if dstate[p] == D_DONE:
                dact[p] = A_NOJOB
                return False
            j = dj[p]
            if dstate[p] == D_NEXT:
                if dpos[p] == len(pl[p]):
                    dstate[p] = D_DONE; dact[p] = A_NOJOB
                    return False
                j = pl[p][dpos[p]]
                if J[j]["seg"] != seg_cur:
                    dact[p] = A_WAITSEG
                    return False
                if WBK and J[j].get("src") is not None and not done_t[J[j]["src"]]:
                    dact[p] = A_DEP
                    return False
                if GVON and GNEED.get(j) is not None and gcur <= GNEED[j]:
                    dact[p] = A_DEP; cnt["gvu_wait"][p] += 1
                    return False
                if L0 and DMAON:
                    a_, b_k = J[j]["a"], J[j]["b"]
                    bb_ = 1 if (p == 1 and not J[j]["shared"]) else 0
                    ia_ = (cAfull[0] == a_ or cAfull[1] == a_) if J[j]["full"] else (cA[p][0] == a_ or cA[p][1] == a_)
                    ib_ = cB[bb_][0] == b_k or cB[bb_][1] == b_k or ldB[bb_][0] == b_k or ldB[bb_][1] == b_k
                    if not ((("A", a_) in resident or ia_) and (("B", b_k) in resident or ib_)):
                        dact[p] = A_DMA
                        return False
                dj[p] = j; dlda[p] = dldb[p] = 0
                if darr[p] < 0:
                    darr[p] = J[j]["arr"]
                if darr[p] > 0:
                    darr[p] -= 1; dact[p] = A_ARR
                    return False
                darr[p] = -1; dstate[p] = D_LOAD; pla[p] = plb[p] = 0; bland[p] = 0
                for t in range(3):
                    sst[p][t] = S_OFF; rqf[p][t] = -1
                return True
            if dstate[p] == D_LOAD:
                st = -1
                if o["ldord"] == 2:
                    if not pla[p]:
                        pla[p] = place_a(p, j)
                    if not plb[p]:
                        plb[p] = place_b(p, j)
                    if not pla[p] or not plb[p]:
                        st = A_WAITCTX
                    st = serve(p, 2, st); st = serve(p, 0, st); st = serve(p, 1, st)
                else:
                    for ph in range(2):
                        isb = (o["ldord"] == 1) if ph == 0 else (o["ldord"] != 1)
                        if isb:
                            if not plb[p]:
                                plb[p] = place_b(p, j)
                                if not plb[p]:
                                    dact[p] = A_WAITCTX
                                    return False
                            st = serve(p, 2, st)
                            if sst[p][2] != S_DONE:
                                break
                        else:
                            if not pla[p]:
                                pla[p] = place_a(p, j)
                                if not pla[p]:
                                    dact[p] = A_WAITCTX
                                    return False
                            st = serve(p, 0, st); st = serve(p, 1, st)
                            if sst[p][0] != S_DONE or sst[p][1] != S_DONE:
                                break
                if st >= 0:
                    dact[p] = st
                if pla[p] and plb[p] and sst[p][0] == S_DONE and sst[p][1] == S_DONE and sst[p][2] == S_DONE:
                    if bland[p] > 0:
                        if st < 0:
                            dact[p] = A_LAND
                        return False
                    if L0 and sum(sout[p]):
                        if st < 0:
                            dact[p] = A_L0
                        return False
                    dstate[p] = D_ISSUE
                    return True
                return False
            if dstate[p] == D_ISSUE:
                if dissued[p] and start[p] and ready[p]:
                    nstart[p] = 0; dissued[p] = 0
                    T[j]["accepted_cycle"] = c
                    if L0 and DMAON:
                        acc_t[j] = True
                    bb = dbbuf[p]
                    if J[j]["full"]:
                        clA[0][dac[p]] = clA[1][dac[p]] = 0; grA[0][dac[p]] = grA[1][dac[p]] = 1
                    else:
                        clA[p][dac[p]] = 0; grA[p][dac[p]] = 1
                    clB[bb][dbc[p]] &= ~(1 << p); grB[bb][dbc[p]] = 1
                    dpos[p] += 1; dstate[p] = D_NEXT
                    return True
                if not dissued[p] and o["cvpol"] and not J[j]["full"]:
                    base_ = cv_l[p] + cv_t[p] * (1 + cv_pend[p]) if cv_l[p] >= 0 else 0
                    lc_ = max(c + 2, base_)
                    lo_ = lc_ + J[j]["k"] + J[j]["n"]; hi_ = lo_ + J[j]["m"] - 1 + o["cvgap"]
                    ov_ = p == 1 and cv_l[0] >= 0 and any(cv_l[0] + cv_t[0] * i_ + cv_m[0] + o["cvgap"] >= lo_ and cv_l[0] + cv_t[0] * i_ + 1 <= hi_ for i_ in range(1, 5))
                    if o["cvpol"] == 2:
                        ov_ = False
                        if p == 1 and cv_debt > 0 and cv_l[1] >= 0:
                            if c < cv_l[1] + max(cv_iv[1], cv_t[1]) * (1 + cv_pend[1]) + cv_debt + o["cvgap"] - 2:
                                ov_ = True
                            else:
                                cv_debt = 0
                    if ov_:
                        dact[p] = A_CVW
                        return False
                    cv_nt[p] = J[j]["k"] + J[j]["n"] - 1; cv_nm[p] = J[j]["m"]; cv_pend[p] = 1
                if ldown == p:
                    ldown = -1; ldlast = p
                nstart[p] = 1; dissued[p] = 1; mode_req = int(not J[j]["full"])
                nsj[p] = (J[j]["m"], J[j]["k"], J[j]["n"], dac[p], dbc[p], j, J[j]["shared"])
                dact[p] = A_ISSUE
                return False
            return False

        nstart, nsj = list(start), list(sj)
        mode_req_now = mode_req                   # the engine samples the registered value of this cycle
        old = [min([rqf[p][t] for t in range(3) if dstate[p] == D_LOAD and sst[p][t] == S_LOAD and rqf[p][t] >= 0] or [1 << 30]) for p in (0, 1)]
        if o["ldpol"] == 0:
            p0 = 1 if ldrr else 0
        elif o["ldpol"] == 1:
            p0 = 0
        elif o["ldpol"] == 3 and old[0] != old[1]:
            p0 = 0 if old[0] < old[1] else 1
        else:
            p0 = ldown if ldown >= 0 else 1 - ldlast
        for s_ in range(2):
            p = (1 - p0) if s_ else p0
            guard = 0
            while seq_step(p) and guard < 7:
                guard += 1
        if cyc_L[0] or cyc_L[1]:
            ldrr ^= 1
        # ============================================================ edge c: engine control, feeder, sequencer outputs
        acc_ = [bool(start[p] and ready[p]) for p in (0, 1)]
        mode_flush = (acc_[0] or acc_[1]) and (mode_req_now != mode)
        n_rs = list(rs)
        for gi in range(1, R):
            if mode_flush:
                n_rs[gi] = (0,) + tuple(rs[gi][1:])
            elif en[1 if gi >= H else 0]:
                n_rs[gi] = x[gi - 1]
        n_c0, n_c1 = list(c0), list(c1)
        if enp[0]:
            for gj in range(1, C):
                n_c0[gj] = y0[gj - 1]
        if enp[1]:
            for gj in range(1, C):
                n_c1[gj] = y1[gj - 1]
        rs, c0, c1 = n_rs, n_c0, n_c1
        for r_ in range(R):
            if tok[r_] and en[1 if r_ >= H else 0]:
                own[r_] = 1
            elif drained_row(r_):
                own[r_] = 0
        if anyfire:
            rr = g if CARB else 1 - g
            if not push2:
                rrf = 1 - gf
        for p in (0, 1):
            if enp[p] and hv[p]:
                if hk[p] + 1 == hkl[p]:
                    hv[p] = 0
                else:
                    hk[p] += 1
            for q in range(2):
                qs = 2 * p + q
                if sv[qs] and enp[p]:
                    if scd[qs] != 0:
                        scd[qs] -= 1
                    elif sel[qs] + 1 != sm[qs]:
                        sel[qs] += 1
            if fire[p]:
                qs = sd[p]
                if dr[p] + 1 == sm[qs]:
                    sv[qs] = 0; dsl[p] ^= 1; dr[p] = 0; drained += 1; last_drain = c
                else:
                    dr[p] += 1
            if launch[p]:
                qs = sw[p]
                pv[p] = 0; hv[p] = 1; hk[p] = 0; hkl[p] = pk[p]; hm[p] = pm[p]; hac[p] = pac[p]; hbc[p] = pbc[p]; htag[p] = ptag[p]
                if p == 1:
                    hsh = psh
                sv[qs] = 1; sm[qs] = pm[p]; sn[qs] = pn[p]; stag[qs] = ptag[p]; scd[qs] = pk[p] + pn[p] - 1; sel[qs] = 0
                wsl[p] ^= 1
            if acc_[p]:
                m_, k_, n_, ac_, bc_, tg_, sh_ = sj[p]
                pv[p] = 1; pm[p] = m_; pk[p] = k_; pn[p] = n_; pac[p] = ac_ if nc > 1 else 0; pbc[p] = bc_ if nc > 1 else 0; ptag[p] = tg_
                if p == 1:
                    psh = sh_
        if acc_[0] or acc_[1]:
            mode = mode_req_now
        for u in range(NU):
            pb = 0 if TOPO == 0 else (1 if TOPO == 1 else u)
            bt = beats[pb]
            if st_rem[u]:
                assert bt is None or bt["kind"] != 2 or bt["hold"], "a B beat was sent while rows were staged"
                st_rem[u] = max(0, st_rem[u] - BWR)
            elif bt is not None and bt["kind"] == 2:
                assert not bt["hold"]
                st_rem[u] = max(0, bt["rows"] - BWR)
        start, sj, beats = nstart, nsj, nbeats
        if L0:                                     # edge c of the reader, the banks' response pipes and the writer
            for (cq, jl) in grant:
                sl = req[(cq, jl)]
                sl["sent"][jl] = True; sl["got_at"][jl] = c + LRLAT
            for q in range(NP):
                if pop[q] is not None:
                    slots[q].pop(0)
                if desc[q] is not None:
                    slots[q].append(desc[q])
            desc = ndesc
            bgv = nbgv
            if GVON:                               # edge c of the vector-unit client: its reader, its lane registers, its operation
                if g_take:
                    gslots.pop(0)
                if g_dsc:
                    s_ = (g_ph if g_two else (1 if gop["rd1"] else 0))
                    bk_ = gop["sb"][s_][g_pr:g_pr + g_nwr]
                    gslots.append(dict(banks=list(bk_), sent=[False] * len(bk_), got_at=[None] * len(bk_), last=(not g_two) or bool(g_ph), nw=g_nwr))
                nglv = [None if ggr[wl_] else glv[wl_] for wl_ in range(NWL)]
                if g_srw or g_sf:
                    for i_ in range(g_nws):
                        nglv[i_] = gop["db"][g_pw + i_]
                glv = nglv
                if g_gapc:
                    g_gapc -= 1
                if g_start:
                    g_act = g_q.pop(0); g_rl = g_cl = g_wl = GO[g_act]["words"]; g_ph = 0; g_gapc = 0; g_pr = g_pw = 0
                elif g_done:
                    g_act = None
                elif g_act is not None:
                    if g_dsc:
                        if g_two and not g_ph:
                            g_ph = 1
                        else:
                            g_ph = 0; g_pr += g_nwr; g_rl -= g_nwr; g_gapc = GGAP
                    if g_take and g_head["last"]:
                        g_cl -= g_head["nw"]
                    if g_srw or g_sf:
                        g_pw += g_nws; g_wl -= g_nws
                    if g_sf:
                        g_gapc = GGAP
                if gt_valid is not None and g_ready:
                    g_q.append(gt_valid)
                gt_valid = ngt
            if DMAON:                              # edge c of the DMA client
                ndl = list(dl); k_ = 0
                for wl_ in range(NWL):
                    if dfree[wl_] and k_ < d_take:
                        ndl[wl_] = DO[m_act]["banks"][m_pos + k_]; k_ += 1
                    elif dgr[wl_]:
                        ndl[wl_] = None
                dl = ndl
                if d_start:
                    m_act = m_q.pop(0); m_left = DO[m_act]["words"]; m_pos = 0; cnt.setdefault("dma_start", []).append(c + 1)
                elif d_done:
                    m_act = None
                elif m_act is not None:
                    m_pos += d_take; m_left -= d_take
                if dt_valid is not None and d_ready:
                    m_q.append(dt_valid)
                dt_valid = ndt; ds_count = nds
                if ING:
                    iq += ig_take - d_take; ig_count = nig
            if WBK:                                # edge c of the result FIFO, the epilogue register and the writer's row register
                if anyfire:
                    for p_ in ((gf, 1 - gf) if push2 else (0, 1)):
                        if fire[p_]:
                            fifo.append(f_inp[p_])
                if wv is not None:
                    if w_all:
                        wv = None
                    else:
                        wv["pend"] = [wv["pend"][wl_] and (0, wl_) not in wgrant for wl_ in range(len(wv["banks"]))]
                if o_take:
                    rb_ = wback["rows"][ov["tile"]][ov["row"]]
                    wv = dict(tile=ov["tile"], last=ov["last"], banks=list(rb_), pend=[True] * len(rb_))
                if f_pop:
                    ov = fifo.pop(0)
                elif o_take:
                    ov = None
    for t in T:
        t["completion_cycle"] = t["commit_cycle"] if WBK else t["drain_end_cycle"] + 2
    if WBK:
        last_drain = last_commit - 2
    ii = {}
    for p in (0, 1):
        cs = [t["compute_start_cycle"] for t in T if t["partition_id"] == p]
        ii[p] = [b - a for a, b in zip(cs, cs[1:])]
    return dict(cycles=last_drain + 2, tiles=T, beats=BT, counters=cnt, intervals=ii, useful_macs=sum(j["m"] * j["k"] * j["n"] for j in J),
                utilization=sum(j["m"] * j["k"] * j["n"] for j in J) / (R * C * (last_drain + 2)), feed=f, opts=o)


def steady(ii: list) -> float | None:
    """Steady-state interval as the bench reports it: the mean without the first two intervals and the last one."""
    v = ii[2:-1] if len(ii) >= 5 else ii[-1:]
    return sum(v) / len(v) if v else None


# ---------------------------------------------------------------- closed forms (ANALYTICAL)

def beat_counts(m, k, n, C, KMAX, feed, la=True, lb=True, uncon=False) -> dict:
    """Beats and buffer-write cycles of one tile's operands. ta / tb = cycles the A rows / the B rows need on their port
    and write path when nothing else uses them: an A row is ceil(k / AW) beats; a B beat of r rows occupies its staging
    unit for ceil(r / BWR) cycles."""
    f = feed_defaults(feed, KMAX, C)
    if uncon:
        return dict(a_beats=int(la), b_beats=int(lb), ta=int(la), tb=int(lb), b_port=int(lb), rows_per_beat=k, a_segments=1)
    seg = math.ceil(k / f["AW"])
    rb = min(f["BW"] // (n if f["DENSE"] else C), f["PF"])
    if rb > f["BWR"]:
        rb -= rb % f["BWR"]
    nb = math.ceil(k / rb)
    last = k - (nb - 1) * rb
    tb = (nb - 1) * math.ceil(rb / f["BWR"]) + math.ceil(last / f["BWR"])
    return dict(a_beats=m * seg if la else 0, b_beats=nb if lb else 0, ta=m * seg if la else 0, tb=tb if lb else 0, b_port=nb if lb else 0, rows_per_beat=rb, a_segments=seg)


def terms(parts, R, C, KMAX, nc=2, feed=None, opts=None) -> dict:
    """Steady-state initiation interval of streams of identical tiles as the maximum of named terms.
    parts: one entry per active partition: dict(m, k, n, full, la, lb) - la / lb: every tile loads a new A / B block
    through this partition's requests (a partition that reads the other one's weights has lb = False).
    Terms (cycles per tile, every partition taking one tile per round):
      matrix            k + n - 1: the next wavefront follows the drain of the previous tile (row ownership)
      converter         rows drained per round at one row per cycle through the one converter bank (capacity only;
                        what in-phase collisions add is measured with the unconstrained feeder, not modelled here)
      operand_context   (release + load + 1) / contexts: a context is rewritten only after the tile that read it
      load_port         port cycles per round on the busiest physical port
      buffer_write      cycles per round the busiest B write path (staging unit) is occupied
      operand_source    payload bytes per round over the source's bytes per cycle
    and, for reference, bandwidth_ceiling: the beats a perfectly packed stream of the same bytes would need on the same
    ports (no topology or packing rule assumed)."""
    f = feed_defaults(feed, KMAX, C)
    o = dict(ldgap=0, ldpol=2, ldord=0, ldskip=0, srcmb=0, srclat=0, uncon=0)
    o.update({k: v for k, v in (opts or {}).items() if k in o})
    H = R // 2
    topo, unc = f["TOPO"], bool(o["uncon"])
    step = 1 + o["ldgap"]
    T = {}
    port = [0.0, 0.0]; unit = [0.0, 0.0]; bytes_round = 0; ideal_beats = 0.0
    ctx = []
    for pi, p in enumerate(parts):
        m, k, n = p["m"], p["k"], p["n"]
        b = beat_counts(m, k, n, C, KMAX, f, p["la"], p["lb"], unc)
        part = p.get("part", pi)
        bb = 1 if (part == 1 and not p.get("shared")) else 0
        hold = b["tb"] if not o["ldskip"] else b["b_port"]            # port cycles of the B beats: a held beat blocks the port while rows are staged
        ta, tb = b["ta"] * step, b["tb"] * step
        if not unc:
            if topo == 0:
                port[0] += (b["a_beats"] + hold) * step; unit[0] += tb
            elif topo == 1:
                port[0] += ta; port[1] += hold * step; unit[0] += tb
            else:
                if p["full"]:
                    seg = b["a_segments"]
                    port[0] += ((min(m, H) * seg if p["la"] else 0) + hold) * step; port[1] += (max(0, m - H) * seg if p["la"] else 0) * step
                    ta = max(min(m, H), max(0, m - H)) * seg * step if p["la"] else 0
                    unit[0] += tb
                else:
                    port[bb if p["lb"] else part] += 0
                    port[part] += b["a_beats"] * step
                    port[bb] += hold * step; unit[bb] += tb
        bytes_round += (2 * m * k if p["la"] else 0) + (2 * k * n if p["lb"] else 0)
        ideal_beats += (math.ceil(m * k / f["BW"]) if p["la"] else 0) + (math.ceil(k * n / f["BW"]) if p["lb"] else 0)
        # operand context turnaround of this partition alone
        rA, rB = m + k, k + C
        if p["la"] or p["lb"]:
            par = o["ldord"] == 2
            sep = (topo == 1) or (topo == 2 and p["full"] and False)
            if p["la"] and p["lb"]:
                if not par:
                    first, second = ((rA, ta), (rB, tb)) if o["ldord"] == 0 else ((rB, tb), (rA, ta))
                    turn = max(first[0] + first[1] + second[1], second[0] + second[1])
                elif sep:
                    turn = max(rA + ta, rB + tb)
                else:
                    turn = max(rA + ta, rB + tb, min(rA, rB) + ta + (hold * step))
            else:
                turn = (rA + ta) if p["la"] else (rB + tb)
            ctx.append((turn + 1) / nc)
    ks = [p["k"] + p["n"] - 1 for p in parts]
    T["matrix"] = float(max(ks))
    T["converter"] = float(sum(p["m"] for p in parts))
    if ctx:
        T["operand_context"] = max(ctx)
    if not unc and max(port) > 0:
        T["load_port"] = max(port)
        if f["PF"] > f["BWR"]:
            T["buffer_write"] = max(unit)
    if o["srcmb"] and bytes_round:
        T["operand_source"] = bytes_round * 1000 / o["srcmb"]
    name = max(T, key=lambda x: T[x])
    np_ = f["NP"]
    return dict(interval=T[name], limiter=name, terms=T, bandwidth_ceiling=None if unc else max(float(max(ks)), ideal_beats / np_ * step), payload_bytes_per_round=bytes_round,
                port_cycles_per_round=port[:np_], useful_macs_per_round=sum(p["m"] * p["k"] * p["n"] for p in parts),
                utilization=sum(p["m"] * p["k"] * p["n"] for p in parts) / (T[name] * R * C))


def classes_of(jobs) -> list[dict]:
    """The steady tile class of each active partition (shape and which operands every tile loads) and, if a partition's
    tiles fall into two classes (weight groups), the class at the group boundary."""
    out = []
    for p in (0, 1):
        ts = [j for j in jobs if j["part"] == p]
        if len(ts) < 2:
            if ts:
                out.append(dict(part=p, m=ts[0]["m"], k=ts[0]["k"], n=ts[0]["n"], full=ts[0]["full"], shared=ts[0]["shared"], la=True, lb=not ts[0]["shared"], tiles=1, boundary=None))
            continue
        cls = {}
        for a, b in zip(ts, ts[1:]):
            key = (b["m"], b["k"], b["n"], b["full"], b["shared"], b["a"] != a["a"], (b["b"] != a["b"]) and not b["shared"])
            cls[key] = cls.get(key, 0) + 1
        main = max(cls, key=lambda x: cls[x])
        other = [k for k in cls if k != main]
        d = dict(part=p, m=main[0], k=main[1], n=main[2], full=main[3], shared=main[4], la=main[5], lb=main[6], tiles=cls[main], boundary=None)
        if other:
            bk = max(other, key=lambda x: cls[x])
            d["boundary"] = dict(part=p, m=bk[0], k=bk[1], n=bk[2], full=bk[3], shared=bk[4], la=bk[5], lb=bk[6], tiles=cls[bk])
        out.append(d)
    return out


def terms_for_run(jobs, R, C, KMAX, nc, feed, opts) -> dict:
    cl = classes_of(jobs)
    main = terms(cl, R, C, KMAX, nc, feed, opts)
    out = dict(classes=[{k: v for k, v in c.items() if k != "boundary"} for c in cl], steady=main)
    if any(c["boundary"] for c in cl):
        bd = terms([c["boundary"] or c for c in cl], R, C, KMAX, nc, feed, opts)
        nb = sum(c["boundary"]["tiles"] for c in cl if c["boundary"]); nm = sum(c["tiles"] for c in cl if c["boundary"])
        out["boundary"] = bd
        out["mean_interval"] = (main["interval"] * nm + bd["interval"] * nb) / (nm + nb)
    else:
        out["mean_interval"] = main["interval"]
    return out


# ---------------------------------------------------------------- storage and interface audit (ANALYTICAL)

L0_BYTES = 256 * 1024            # planned L0 of a PE (docs/38 D5, model/aixv2/hardware.py l0_kb)
DMA_BYTES_PER_CYCLE = 64         # planned refill of L0 from L1 / the mesh (model/aixv2/hardware.py; ASSUMPTION of the plan)
ENTRY_BITS = 19                  # an operand buffer entry as built: a BF16 element prepared for the cells (sign, mantissa, exponent, NaN, Inf)


def storage(R, C, KMAX, nc=2, feed=None) -> dict:
    """Operand buffers of the streaming engine as built (rtl/mx/mx_stream.v), in BF16 payload bytes and in stored bits."""
    f = feed_defaults(feed, KMAX, C)
    a = R * KMAX; b = KMAX * C
    stage = max(0, f["PF"] - f["BWR"]) * C * (2 if f["TOPO"] == 2 else 1)
    d = dict(a_elements_per_context=a, b_elements_per_context_per_buffer=b, b_buffers=2, contexts=nc,
             payload_bytes_one_context=2 * (a + 2 * b), payload_bytes=2 * nc * (a + 2 * b), stored_bits=ENTRY_BITS * nc * (a + 2 * b), stored_bytes=ENTRY_BITS * nc * (a + 2 * b) / 8,
             exponent_maxima_bits=8 * nc * (R + 2 * C), staging_elements=stage, staging_bits=16 * stage,
             a_read_addresses_per_cycle=R, b_read_addresses_per_cycle=C + (C if True else 0),
             interface_bytes_per_port=2 * f["BW"], ports=f["NP"], aggregate_interface_bytes=2 * f["BW"] * f["NP"],
             a_write_bytes_per_cycle=2 * f["AW"] * (2 if f["TOPO"] == 2 else 1), b_write_bytes_per_cycle_per_buffer=2 * C * f["BWR"],
             b_write_data_wires_per_buffer=16 * C * f["BWR"], a_write_data_wires=16 * f["AW"] * (2 if f["TOPO"] == 2 else 1))
    d["share_of_l0"] = d["payload_bytes"] / L0_BYTES
    d["stored_share_of_l0"] = d["stored_bytes"] / L0_BYTES
    return d


def demand(m, k, n, full=True, shared=False, la=True, lb=True) -> dict:
    """Operand bytes one round needs (FULL: one tile; SPLIT: one tile per partition)."""
    P = 1 if full else 2
    a = 2 * m * k * P if la else 0
    b = (2 * k * n * (1 if (full or shared) else 2)) if lb else 0
    return dict(a_bytes=a, b_bytes=b, bytes=a + b, macs=m * k * n * P, result_bytes=4 * m * n * P)
