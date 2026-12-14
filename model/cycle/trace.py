"""Trace-driven cycle model of a workload on the closed DMA path (PE-1.4 closure, package E3; sections 8 and 15 of the plan).

What it is. A workload's timeline is a graph of events: a DMA-IN descriptor becomes eligible, is accepted, delivers its first word, is done; a tile
starts and commits; a read-out descriptor becomes eligible, is accepted, is complete. The DEPENDENCIES are the workload's own (which tile needs which
operand block, which read-out follows which tile, which tile waits for which read-out): they are read from the workload file. The TIMES of one run
(the reference run: the reference L1, 256 / 256 bytes per cycle) give every event its lag behind the predecessor that bound it. To predict another
configuration the memory transfers are NOT taken from the trace: every DMA-IN descriptor is a read request and every read-out a write request of the
L1 cycle model (model/cycle/l1cyc.py) with the configuration's banks, port organisation, latency, lanes, stores, outstanding limits, link widths,
runtime limits, policy and second-port traffic; the matrix side (the time a tile computes once its operands are there) keeps its reference lags.

What it is not. The matrix engine, the L0 and the vector client are not modelled: a tile's duration is the reference run's. A configuration that
changes the matrix side (L0 banks, the L0 read policy) is outside this model. An operand that arrives while its tile already computes is treated as
binding only if it was in the reference run. Evidence class: MODEL (calibrated; tools/pe1_4c_model.py reports its error against the RTL).
"""
import csv, os

from model.cycle import l1cyc as M

K = dict(in_gap=1,        # idle cycles of the DMA-IN stream between the last word of a descriptor and the first of the next
         in_issue=2,      # a DMA-IN descriptor accepted -> its L1 read request presented
         in_done=1,       # the last word taken from the L1 -> the descriptor done (its last word written to the L0)
         out_req=1,       # a read-out descriptor accepted -> its L1 write request presented
         out_first=5,     # the L1 write request accepted -> the first word of the read-out offered on the egress link (the L0 read path)
         out_done=0)      # the acknowledgment of the L1 -> the completion of the descriptor


def read_trace(prefix):
    """the timeline files of sim/cpp/pe_sim (--profile): -> dict(D, E, T, total)"""
    rd = lambda ext: list(csv.DictReader(open(prefix + ext))) if os.path.exists(prefix + ext) else []
    D = {int(r["id"]): dict(elig=int(r["eligible_cycle"]), acc=int(r["descriptor_cycle"]), first=int(r["first_word_cycle"]), done=int(r["done_cycle"]), words=int(r["words"])) for r in rd(".dtx")}
    E = {int(r["id"]): dict(elig=int(r["eligible_cycle"]), acc=int(r["accepted_cycle"]), first=int(r["first_link_cycle"]), commit=int(r["last_commit_cycle"]), done=int(r["completion_cycle"]), words=int(r["words"])) for r in rd(".etx")}
    T = {}
    for r in rd(".ev"):      # a tile starts with its first event (the load of an operand, or its acceptance if both operands are resident)
        t = int(r["tile"])
        if t >= 0:
            x = T.setdefault(t, dict(start=10 ** 9, commit=-1)); x["start"] = min(x["start"], int(r["cycle"]))
    for r in rd(".wtx"):
        t = int(r["tile_id"])
        if t >= 0 and r["client"] == "result":
            x = T.setdefault(t, dict(start=10 ** 9, commit=-1)); x["commit"] = max(x["commit"], int(r["commit_cycle"]))
    return dict(D=D, E=E, T=T)


def graph(w, tr):
    """events and their predecessors from the workload; lags from the reference trace. -> {event: dict(t_ref, preds=[(event, lag)], bind)}"""
    D, E, T = tr["D"], tr["E"], tr["T"]
    ev = {}
    tiles = {t["id"]: t for t in w["tiles"]}
    xf = w.get("dma", {}).get("transfers", [])
    eg = w.get("egress", [])
    part = {}
    for t in sorted(tiles):
        part.setdefault(tiles[t]["partition"], []).append(t)
    for d in xf:
        i = d["id"]
        if i not in D:
            continue
        p = [("T%d.commit" % d["after_tile"])] if d.get("after_tile", -1) >= 0 else []
        if i - 1 in D:
            p.append("D%d.acc" % (i - 1))
        # the tile this transfer feeds first, and what lets that tile be scheduled: the tiles before it in its partition, a read-out it waits for
        use = [t for t in sorted(tiles) if t > d.get("after_tile", -1) and tiles[t]["b" if d["kind"] == "B" else "a"] == d["block"]]
        if use:
            u = use[0]; q = part[tiles[u]["partition"]]
            for back in (1, 2, 3):
                if q.index(u) - back >= 0:
                    p += ["T%d.start" % q[q.index(u) - back], "T%d.commit" % q[q.index(u) - back]]
            for e in eg:
                if u in e.get("hold_tiles", []):
                    p.append("E%d.done" % e["id"])
        ev["D%d.elig" % i] = dict(t=D[i]["elig"], cand=p)
        ev["D%d.acc" % i] = dict(t=D[i]["acc"], cand=["D%d.elig" % i], kind="acc")
        ev["D%d.done" % i] = dict(t=D[i]["done"], cand=[], kind="mem", op=("R", i))
    for e in eg:
        i = e["id"]
        if i not in E:
            continue
        p = [("T%d.commit" % e["after_tile"])] if e.get("after_tile", -1) >= 0 else []
        if e.get("after_dma", -1) >= 0:
            p.append("D%d.done" % e["after_dma"])
        if i - 1 in E:
            p.append("E%d.acc" % (i - 1))
        ev["E%d.elig" % i] = dict(t=E[i]["elig"], cand=p)
        ev["E%d.acc" % i] = dict(t=E[i]["acc"], cand=["E%d.elig" % i], kind="acc")
        ev["E%d.done" % i] = dict(t=E[i]["done"], cand=[], kind="mem", op=("W", i))
    last = {}                                  # (kind, block) -> the latest transfer of that block before a tile needs it
    by_after = sorted(xf, key=lambda d: d["id"])
    for t in sorted(tiles):
        if t not in T or T[t]["commit"] < 0:
            continue
        tl = tiles[t]
        p = []
        for kind, blk in (("A", tl["a"]), ("B", tl["b"])):
            c = [d for d in by_after if d["kind"] == kind and d["block"] == blk and d["id"] in D and D[d["id"]]["acc"] <= T[t]["commit"]]
            if c:
                p.append("D%d.done" % c[-1]["id"])
        q = part[tl["partition"]]
        if q.index(t) > 0 and q[q.index(t) - 1] in T:
            p += ["T%d.start" % q[q.index(t) - 1], "T%d.commit" % q[q.index(t) - 1]]
        for e in eg:
            if t in e.get("hold_tiles", []) and e["id"] in E:
                p.append("E%d.done" % e["id"])
        ev["T%d.start" % t] = dict(t=T[t]["start"], cand=p)
        ev["T%d.commit" % t] = dict(t=T[t]["commit"], cand=["T%d.start" % t] + [x for x in p if x.startswith("D")], kind="commit")
    for n, e in ev.items():
        c = [(x, ev[x]["t"]) for x in e["cand"] if x in ev and ev[x]["t"] <= e["t"]]
        e["later"] = [x for x in e["cand"] if x in ev and ev[x]["t"] > e["t"]]      # a candidate that happened after the event in the reference run did not constrain it
        if c:
            b = max(c, key=lambda x: x[1])
            e["bind"], e["lag"], e["others"] = b[0], e["t"] - b[1], [x[0] for x in c if x[0] != b[0]]
        else:
            e["bind"], e["lag"], e["others"] = None, e["t"], []
    return ev


class SysTraffic:
    """the behavioural traffic source of port 1 (sim/models/l1_sys_traffic.sv) as requests: short appended writes and long reads of the acknowledged prefix, one of each at a time"""
    def __init__(self, o, idx0):
        self.rlen, self.wlen, self.gap, self.span = o.get("l1srlen", 96), o.get("l1swlen", 8), o.get("l1sgap", 2), o.get("l1sspan", 4096)
        self.idx, self.wp, self.rp, self.acked, self.w, self.r, self.wfree, self.rfree = idx0, 0, 0, 0, None, None, 0, 0

    def step(self, m, cyc):
        if self.w is not None and self.w["done"] >= 0:
            self.acked = self.wp; self.wfree = self.w["done"] + self.gap; self.w = None
        if self.r is not None and self.r["done"] >= 0:
            self.rfree = self.r["done"] + 1; self.r = None
        if self.wp >= self.span and self.w is None and self.r is None:      # the region is full: the next pass
            self.wp = self.rp = self.acked = 0
        if self.w is None and cyc >= self.wfree and self.wp < self.span:
            n = min(self.wlen, self.span - self.wp)
            self.w = m.add(dict(idx=self.idx, port=1, kind="W", addr=self.wp, words=n, nb=cyc)); self.idx += 1; self.wp += n
        if self.r is None and cyc >= self.rfree and self.acked > 0:
            n = min(self.rlen, self.acked)
            if self.rp + n > self.acked:
                self.rp = 0
            self.r = m.add(dict(idx=self.idx, port=1, kind="R", addr=self.rp, words=n, nb=cyc)); self.idx += 1; self.rp += n


def predict(w_ref, tr, w_new, k=None, kl=None, max_cycles=2000000):
    """w_ref, tr: the workload and trace of the reference run; w_new: the derived workload of the configuration to predict (its hardware and options).
    -> dict(total_cycles, D, E, T: predicted times; stats of the L1 model)"""
    k = dict(K, **(k or {}))
    h, o = w_new["hardware"], w_new["sim"]["options"]
    ev = graph(w_ref, tr)
    hw = dict(NB=h["L1NB"], DEPTH=h["L1DEPTH"], TP=h["L1TP"], RLAT=h["L1RLAT"], NP=h["L1NP"], NI=h["INGNI"], NO=h["DONO"], NLR=h["L1NLR"], NLW=h["L1NLW"], RQ=h["L1RQ"], WQ=h["L1WQ"], RB=h["L1RB"], WF=h["L1WF"], POL=h["L1POL"], BND=h["L1BND"])
    iw = min(o.get("l1iw", o.get("lkpw", h["INGNI"])), o.get("lkpw", h["INGNI"]), h["INGNI"]); ew = min(o.get("l1ew", h["DONO"]), h["DONO"])
    ports = {0: dict(iw=iw, ew=ew, rmax=min(o.get("l1rmax", 4), h.get("DIOQ", 2)), wmax=o.get("l1wmax", 4), pr=o.get("l1pr", 0), pw=o.get("l1pw", 0))}
    links = {0: dict(rw=iw, ww=ew)}
    if hw["NP"] > 1:
        ports[1] = dict(iw=min(o.get("l1siw", h["INGNI"]), o.get("l1sw", 4)), ew=min(o.get("l1sew", h["DONO"]), o.get("l1sw", 4)), rmax=o.get("l1srmax", 4), wmax=o.get("l1swmax", 4), pr=o.get("l1spr", 0), pw=o.get("l1spw", 0))
        links[1] = dict(rw=ports[1]["iw"], ww=ports[1]["ew"])
    m = M.L1(hw, ports, links, k=dict(kl or {}, rd_gap=k["in_gap"]), cv=2)
    m.start()
    sysg = SysTraffic(o, 1000000) if (o.get("l1s") and hw["NP"] > 1) else None
    words = {("R", d["id"]): d["words"] for d in w_ref.get("dma", {}).get("transfers", [])}
    words.update({("W", e["id"]): e["words"] for e in w_ref.get("egress", [])})
    addr = {("R", d["id"]): d.get("data_offset", 0) for d in w_ref.get("dma", {}).get("transfers", [])}
    WB = h["L0WB"]
    addr.update({("W", e["id"]): e["l1_address"] // WB for e in w_ref.get("egress", [])})
    t = {}                 # event -> predicted time
    ops = {}               # (kind, id) -> the op record of the L1 model
    pend = {"R": [], "W": []}; nextid = {"R": 0, "W": 0}
    ids = {"R": sorted(i for kd, i in words if kd == "R" and "D%d.elig" % i in ev), "W": sorted(i for kd, i in words if kd == "W" and "E%d.elig" % i in ev)}
    order = sorted(ev, key=lambda n: ev[n]["t"])
    todo = [n for n in order]
    cyc = 0
    last_ref = max(e["t"] for e in ev.values()) if ev else 0
    while todo and cyc < max_cycles:
        progress = True
        while progress:
            progress = False
            for n in list(todo):
                e = ev[n]
                if e.get("kind") == "mem":
                    op = ops.get(e["op"])
                    if op is not None and op["done"] >= 0:
                        t[n] = op["done"] + (k["in_done"] if e["op"][0] == "R" else k["out_done"]); todo.remove(n); progress = True
                    continue
                if e["bind"] is not None and e["bind"] not in t:
                    continue
                if any(x not in t for x in e["others"]):
                    continue
                base = (t[e["bind"]] + e["lag"]) if e["bind"] is not None else e["lag"]
                if e.get("kind") == "acc":
                    base = t[e["bind"]] + min(e["lag"], 3)      # acceptance: the reference lag, but not a wait for a full table that this configuration may not have
                tv = max([base] + [t[x] for x in e["others"]])
                t[n] = tv; todo.remove(n); progress = True
                if e.get("kind") == "acc":
                    kd, i = ("R", int(n[1:].split(".")[0])) if n[0] == "D" else ("W", int(n[1:].split(".")[0]))
                    pend[kd].append((i, tv))
        for kd in "RW":      # requests go to the L1 in descriptor order
            while nextid[kd] < len(ids[kd]):
                i = ids[kd][nextid[kd]]
                hit = [x for x in pend[kd] if x[0] == i]
                if not hit:
                    break
                tv = hit[0][1]
                o_ = dict(idx=(i if kd == "R" else 500000 + i), port=0, kind=kd, addr=addr[(kd, i)], words=words[(kd, i)], nb=tv + (k["in_issue"] if kd == "R" else k["out_req"]))
                if kd == "W":
                    o_["wlag"] = k["out_first"]
                ops[(kd, i)] = m.add(o_); nextid[kd] += 1
        if sysg:
            sysg.step(m, cyc)
        m.step(); cyc += 1
    done = not todo
    last = max(t.values()) if t else 0
    return dict(finished=done, total_cycles=last + (tr["total"] - last_ref), last_event=last, times=t, reference_times={n: e["t"] for n, e in ev.items()}, stats=m.st, model_cycles=cyc,
                sys_words_read=m.st["read_words"][1] if hw["NP"] > 1 else 0, sys_words_written=m.st["write_words"][1] if hw["NP"] > 1 else 0)
