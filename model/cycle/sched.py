"""Independent memory-scheduling cycle model of the PE's L0 / L1 / external hierarchy (PE-1.5b; docs/54 section 6.2, docs/56 section 4.2; AC-52, AC-52b).

    r = run(w, plan=None, ext=None, relax=(), k=None)      w: a workload (tools/workload.py); -> totals, per-event times, counters, wait attribution

WHAT DECIDES. No RTL trace is an input. Every time in a run is computed here from: the workload's dependencies (which tile needs which operand
block, which transfer may overwrite which L0 slot after which tile, which read-out follows which tile and which later tile it holds), the residency
of blocks in the L0 and of words in the L1, the two operand contexts of the engine, the queues and limits of the DMA engines and of the L1 ports
(descriptors in flight, outstanding requests, reservation window, receive FIFO), bank contention, the service of the DMA links and of the external
interface, and the PLAN of the system side: which words are refilled into which L1 region and drained from it, in which order and after what
(model/planner/plan.py makes plans from policies; the closure's static rings are one of them).

WHAT IS SIMULATED per cycle: the sequencer's gates per partition; the DMA-IN descriptor queue and its L1 read requests; the read-out descriptors and
their L1 write requests; the L1 (model/cycle/l1cyc.py, the independent cycle model of the closure, unchanged: lanes, window, banks, policies, both
ports); the system-side agent on L1 port 1 with the external interface (width, availability pattern, request latency, a shared or a split link).

WHAT IS ABSTRACTED (and calibrated, constants in `K`): the matrix engine and the L0. A tile's operand loads take one cycle per beat of the workload's
operand schedule; injection, the pipeline and the drain take k + m - 2, k + n - 1 and m cycles (the closed forms of the streaming engine, checked
against every tile of the calibration traces by tools/pe1_5b.py); L0 bank arbitration among the feeder, the result writer, the DMA and the read-out
engine is NOT simulated (their words are assumed to pass at the engines' rates); the synthetic vector client is NOT modelled: a workload with vector
operations is run without them and flagged (`scope`). Evidence class of every number: MODEL (calibrated), never RTL-SIMULATED.

ATTRIBUTION (AC-54). A partition WAITS in a cycle when the array could inject its next tile (the tile before it has left the injection stage) and
does not. Every such cycle has exactly one PRIMARY class from the state of the chain that blocks the next tile; secondary conditions true in the
same cycle are counted apart and never added to the total. A cycle no rule names is counted as `unattributed`.
"""
from model.cycle import l1cyc as M
from model.config import PEConfig, WorkloadView

K = dict(
    # ---- matrix-execution abstraction (cycles)
    gate=1,          # a gate of the sequencer opens (operand resident, read-out released, previous tile accepted) -> the sequencer acts
    load_tail=2,     # the last beat of an operand load requested -> the load has ended
    accept=1,        # the loads have ended -> the tile is accepted by the engine
    inject=2,        # accepted -> first injection, if the array is free
    ctx_a=2,         # last injection -> the M x K context can be claimed again
    ctx_b=1,         # first drained row -> the K x N context can be claimed again
    commit=2,        # the last row drained -> its last word committed to the L0 (the tile is complete)
    seg=1,           # the last tile of a segment complete -> the tiles of the next segment are considered
    # ---- DMA-IN controller
    dma_first=3,     # reset -> the first descriptor can be accepted
    dma_elig=1,      # the tile a transfer follows is accepted / its refill acknowledged -> the descriptor is eligible
    dma_acc=1,       # eligible -> accepted
    dma_next=2,      # accepted -> the next descriptor can be accepted, at the earliest
    in_issue=1,      # accepted -> its L1 read request presented            (model/cycle/trace.py, fitted in the closure)
    in_done=1,       # last word taken from the L1 -> the block is in the L0
    in_gap=2,        # idle cycles of the DMA-IN stream between two descriptors
    # ---- read-out engine
    eg_acc=1,        # eligible -> accepted
    out_req=1,       # accepted -> its L1 write request presented
    out_first=5,     # L1 write request accepted -> first word on the egress link (the L0 read path)
    out_done=0,      # L1 acknowledgment -> completion
    # ---- system-side agent
    xs_issue=1)      # the dependencies of an operation hold -> its request is presented (plus the external request latency)

PRIMARY = ("operand_arrival", "link_credit", "bank_conflict", "L0_space", "result_drain", "external_availability", "external_bandwidth", "l1_space", "refill_policy", "l0_load", "engine", "not_released", "unattributed")
SECONDARY = ("bank_conflict_present", "read_window_full", "write_fifo_full", "external_off", "dma_in_streaming", "read_out_active", "refill_active", "drain_active")
RELAX = ("operand_arrival", "L0_space", "result_drain", "link_credit", "bank_conflict", "external_availability")
BIG = 10 ** 9


class Ext:
    """the external interface behind the system-side agent: `width` words per cycle, available `on` of every `period` cycles (0: always), unavailable at
    random with probability thr / 256, `latency` cycles from the agent's decision to its request, one budget for both directions if `shared`"""
    def __init__(self, width=4, on=0, period=0, thr=0, seed=1, latency=0, shared=False, feedback="none", write_outstanding=2, read_outstanding=2):
        self.width, self.on, self.period, self.thr, self.seed, self.latency, self.shared, self.feedback = width, on, period, thr, seed, latency, shared, feedback
        self.write_outstanding, self.read_outstanding = write_outstanding, read_outstanding

    @classmethod
    def from_config(cls, cfg):
        return cls(width=cfg.ext_width, on=cfg.ext_on, period=cfg.ext_period, write_outstanding=cfg.ext_write_outstanding, read_outstanding=cfg.ext_read_outstanding)

    def duty(self):
        return (1.0 if not self.period else self.on / self.period) * (1 - self.thr / 256)


class Sched:
    def __init__(self, w, plan=None, ext=None, relax=(), k=None, kl=None, record=False):
        self.v = v = w if isinstance(w, WorkloadView) else WorkloadView(w)
        self.w = w = v.w
        self.cfg = cfg = v.cfg
        self.k = dict(K, **(k or {}))
        self.relax = set(relax)
        assert self.relax <= set(RELAX), self.relax
        self.record = record
        self.scope = []
        if v.vector_operations:
            self.scope.append("synthetic vector client not modelled" + ("; tiles or read-outs wait for vector operations" if v.tiles_wait_for_vector else ""))
        # ---- the plan of the system side
        self.plan = plan if plan is not None else (w.get("l1_system") if cfg.capacity_mode else None)
        self.ext = ext or (Ext.from_config(cfg) if self.plan is not None else None)
        if "external_availability" in self.relax and self.ext:
            self.ext = Ext(width=max(self.ext.width, cfg.dma_in_built), latency=0, shared=False, write_outstanding=self.ext.write_outstanding, read_outstanding=self.ext.read_outstanding)
        # ---- the L1
        hw = cfg.l1cyc_hw(); ports = cfg.l1cyc_ports()
        if self.plan is not None:
            hw["NP"] = max(hw["NP"], 2)
            ew = self.ext.width
            ports[1] = dict(iw=min(ew, hw["NI"]), ew=min(ew, hw["NO"]), rmax=self.ext.read_outstanding, wmax=self.ext.write_outstanding, pr=cfg.sys_read_level, pw=cfg.sys_write_level)
        if "link_credit" in self.relax:
            ports[0].update(iw=hw["NI"], ew=hw["NO"], rmax=hw["RQ"], wmax=hw["WQ"])
        if "bank_conflict" in self.relax:      # a bank for every lane of every channel and no shared bank port
            hw.update(TP=1, NB=max(hw["NB"], 64))
        links = {0: dict(rw=ports[0]["iw"], ww=ports[0]["ew"])}
        if hw["NP"] > 1:
            links[1] = dict(rw=ports[1]["iw"], ww=ports[1]["ew"])
            if self.plan is not None:
                e = self.ext
                links[1].update(ron=e.on, rper=e.period, won=e.on, wper=e.period, rthr=e.thr, wthr=e.thr, rseed=e.seed, wseed=e.seed + 1)
        self.hw, self.ports = hw, ports
        self.m = M.L1(hw, ports, links, k=dict(kl or {}, rd_gap=self.k["in_gap"]), cv=cfg.l1_contract if cfg.has_l1 else 2)
        self.m.start()
        self.sysg = None
        if self.plan is None and cfg.sys_traffic:
            from model.cycle.trace import SysTraffic      # the behavioural traffic source of port 1 as requests (a traffic model, not a trace)
            self.sysg = SysTraffic(w["sim"]["options"], 1000000)
        self._init_state()

    # ------------------------------------------------------------------ state
    def _init_state(self):
        v, w, cfg = self.v, self.w, self.cfg
        WB = cfg.word_bytes
        T = self.T = {t["id"]: dict(t, acc=-1, inj=-1, inj_last=-1, drain=-1, complete=-1, load=-1) for t in v.tiles}
        self.parts = {p: list(q) for p, q in v.partitions.items()}
        self.pos = {p: 0 for p in self.parts}
        self.seq = {p: dict(state="NEXT", arr=-1, a_end=-1, b_start=-1, b_end=-1, a_placed=False, b_placed=False, a_issue=-1) for p in self.parts}
        self.seg_cur = min(t["segment"] for t in v.tiles) if v.tiles else 0
        self.seg_at = 0
        self.free_at = {p: 0 for p in self.parts}          # the cycle from which the array can inject the partition's next tile
        self.ctxA = {h: [dict(block=None, free=0, claim=False) for _ in range(2)] for h in ("F", 0, 1)}
        self.ctxB = {b: [dict(block=None, free=0, claim=False, ready=0) for _ in range(2)] for b in (0, 1)}
        # ---- blocks in the L0
        self.res = {}                                       # (kind, block) -> the cycle from which it is resident (absent: not resident)
        self.slot = {}
        self.dep = {}                                       # (kind, block) -> the tile that produces it (chained operands)
        for kind in "AB":
            for blk, tl in w.get("dependencies", {}).get(kind, []):
                self.dep[(kind, blk)] = tl
        self.D = []
        for d in v.transfers:
            if d["initial"]:
                self.res[(d["kind"], d["block"])] = 0; self.slot[d["slot"]] = (d["kind"], d["block"])
            else:
                addr = (d["l1_phys"] // WB) if d.get("l1_phys", -1) >= 0 else d.get("data_offset", 0)
                self.D.append(dict(id=d["id"], key=(d["kind"], d["block"]), slot=d["slot"], words=d["words"], after_tile=d.get("after_tile", -1), sys=d.get("after_sys", -1) if self.plan is not None else -1, addr=addr, elig=-1, acc=-1, first=-1, done=-1, op=None))
        tb = set((d["kind"], d["block"]) for d in v.transfers)
        for t in v.tiles:                                   # a block no transfer brings and no tile produces is in the L0 from the start (the memory image)
            for key in (("A", t["a"]), ("B", t["b"])):
                if key not in tb and key not in self.dep:
                    self.res.setdefault(key, 0)
        self.dpush, self.dlast_acc = 0, -BIG
        self.Dby = {d["id"]: d for d in self.D}
        self.E = []
        for i, e in enumerate(v.egress):
            addr = (e["l1_phys"] if "l1_phys" in e else e["l1_address"]) // WB
            self.E.append(dict(i=i, id=e["id"], words=e["words"], after_tile=e.get("after_tile", -1), after_dma=e.get("after_dma", -1), nb=e.get("not_before_cycle", 0), asys=list(e.get("after_sys", [])) if self.plan is not None else [], addr=addr,
                               elig=-1, acc=-1, done=-1, op=None))
        self.epush, self.elast_acc = 0, -BIG
        # ---- the plan
        self.S = []
        if self.plan is not None:
            for i, o in enumerate(self.plan):
                self.S.append(dict(i=i, kind=o["kind"], addr=o["address"] // WB, words=o["words"], dma=o.get("dma", -1), eg=o.get("egress", -1), after_dma=list(o.get("after_dma", [])), after_ops=list(o.get("after_ops", [])),
                                   after_egress=o.get("after_egress", -1), nb=o.get("not_before_cycle", 0), ready=-1, issue=-1, done=-1, op=None))
            self.sw = [o for o in self.S if o["kind"] == "W"]; self.sr = [o for o in self.S if o["kind"] == "R"]
            self.swn = self.srn = 0
        self.cyc = 0
        self.wait = {p: {c: 0 for c in PRIMARY} for p in self.parts}
        self.sec = {p: {c: 0 for c in SECONDARY} for p in self.parts}
        self.seq_wait_dma = {p: 0 for p in self.parts}; self.seq_wait_hold = {p: 0 for p in self.parts}
        self.lastacc = {}
        self.loader = {}
        self.last = 0
        self.live_max = self.live_sum = 0
        self.log = []
        self._st0 = None

    # ------------------------------------------------------------------ helpers
    def _resident(self, key, c):
        if key in self.dep:
            t = self.T[self.dep[key]]
            return 0 <= t["complete"] < c
        r = self.res.get(key)
        return r is not None and r < c

    def _released(self, ei, c):
        return 0 <= self.E[ei]["done"] < c

    def _ctx_a(self, t):
        return self.ctxA["F"] if t["full"] else self.ctxA[t["partition"]]

    def _a_free(self, t, x, c):
        """an M x K context is free: not claimed, its last user has injected; a FULL tile needs the context of both halves, a SPLIT tile only its own"""
        i = self._ctx_a(t).index(x)
        grp = [self.ctxA["F"][i], self.ctxA[0][i], self.ctxA[1][i]] if t["full"] else [self.ctxA["F"][i], x]
        return all((not y["claim"]) and y["free"] <= c for y in grp)

    def _lport(self, p):
        return p % max(1, self.cfg.hw.get("NP", 1))

    def _loader(self, p, c):
        """the operand feeder's read port is free for partition p: one load at a time per port; a partition continues its own tile's loads without the tail"""
        o = self.loader.get(self._lport(p))
        return o is None or o[0] == p or c >= o[1]

    # ------------------------------------------------------------------ the sequencer of one partition (the matrix-execution abstraction)
    def _seq(self, p, c):
        """one cycle of partition p. -> the primary class of this cycle if the array waits, the sequencer's state"""
        k, T = self.k, self.T
        q, s = self.parts[p], self.seq[p]
        if self.pos[p] >= len(q):
            return None
        t = T[q[self.pos[p]]]
        prev = T[q[self.pos[p] - 1]] if self.pos[p] else None
        beats = self.v.beats
        if s["state"] == "NEXT":
            if t["segment"] != self.seg_cur:
                return "engine"
            if prev is not None and not (0 <= prev["acc"] < c - k["gate"] + 1):
                return "engine"
            holds = [] if "result_drain" in self.relax else self.v.hold.get(t["id"], [])
            if any(not self._released(e, c - k["gate"] + 1) for e in holds):
                self.seq_wait_hold[p] += 1
                return self._why_hold(holds, c)
            ka, kb = ("A", t["a"]), ("B", t["b"])
            bb = 1 if (p == 1 and not t["shared_b"]) else 0
            ia = any(x["block"] == t["a"] for x in self._ctx_a(t))
            ib = any(x["block"] == t["b"] for x in self.ctxB[bb])
            if "operand_arrival" not in self.relax:
                miss = [key for key, inctx in ((ka, ia), (kb, ib)) if not inctx and not self._resident(key, c - k["gate"] + 1)]
                if miss:
                    self.seq_wait_dma[p] += 1
                    return self._why_operand(miss[0], c)
            if s["arr"] < 0:
                s["arr"] = t.get("arrival", 0)
            if s["arr"] > 0:
                s["arr"] -= 1
                return "not_released"
            s.update(state="LOAD", arr=-1, a_placed=False, b_placed=False, a_end=-1, b_end=-1, a_issue=-1, bb=bb, a_load=False, b_load=False)
        if s["state"] == "LOAD":
            bb = s["bb"]
            if not s["a_placed"]:
                cx = self._ctx_a(t)
                hit = [x for x in cx if x["block"] == t["a"] and not x["claim"]]
                if hit:
                    x = hit[-1]; s["a_issue"] = c; s["a_end"] = c
                else:
                    fr = [x for x in cx if self._a_free(t, x, c)]
                    if not fr:
                        return "engine"
                    if not self._loader(p, c):
                        return "l0_load"
                    x = fr[0]; x["block"] = None; x["loading"] = t["a"]
                    n = beats.get(("A", t["a"]), 0)
                    s["a_issue"] = c + n; s["a_end"] = c + n + k["load_tail"]; s["a_load"] = True
                    self.loader[self._lport(p)] = (p, s["a_end"])
                    if t["load"] < 0:
                        t["load"] = c
                x["claim"] = True; s["ax"] = x; s["a_placed"] = True
            if not s["b_placed"]:
                if c < s["a_issue"]:
                    return "l0_load"
                cx = self.ctxB[bb]
                hit = [x for x in cx if x["block"] == t["b"]]
                if hit:
                    x = hit[-1]
                    if x["ready"] > c:                      # the other partition is loading this block
                        return "l0_load"
                    s["b_end"] = c
                else:
                    if any(x.get("loading") == t["b"] for x in cx):
                        return "l0_load"
                    fr = [x for x in cx if not x["claim"] and x["free"] <= c]
                    if not fr:
                        return "engine"
                    if not self._loader(p, c):
                        return "l0_load"
                    x = fr[0]
                    n = beats.get(("B", t["b"]), 0)
                    s["b_end"] = c + n + k["load_tail"]; s["b_load"] = True
                    self.loader[self._lport(p)] = (p, s["b_end"])
                    x.update(block=t["b"], ready=s["b_end"])
                    if t["load"] < 0:
                        t["load"] = c
                x["claim"] = True; s["bx"] = x; s["b_placed"] = True
            ends = max(s["a_end"], s["b_end"])
            ready = ends + k["accept"]
            if prev is not None:
                ready = max(ready, prev["inj"])             # the engine holds one accepted tile besides the one it injects
            ready = max(ready, self.seg_at)                 # after a change of mode: the tiles of the segment before have drained
            if c < ready:
                return "l0_load" if c < ends + k["accept"] else "engine"
            # ---- accepted: the rest of the tile follows in closed form
            t["acc"] = c
            inj = max(c + k["inject"], self.free_at[p])
            t["inj"], t["inj_last"], t["drain"] = inj, inj + t["k"] + t["m"] - 2, inj + t["k"] + t["n"] - 1
            t["complete"] = t["drain"] + t["m"] + k["commit"]
            ax, bx = s["ax"], s["bx"]
            ax.update(block=t["a"], claim=False, free=max(ax["free"], t["inj_last"] + k["ctx_a"])); ax.pop("loading", None)
            if t["full"]:                                   # a FULL tile's operand occupies the context of both halves
                i = self.ctxA["F"].index(ax)
                for h in (0, 1):
                    self.ctxA[h][i].update(block=None, free=max(self.ctxA[h][i]["free"], ax["free"]))
            else:                                           # a SPLIT tile's operand: the FULL view of that context no longer holds a whole block
                self.ctxA["F"][self.ctxA[p].index(ax)]["block"] = None
            bx.update(claim=False, free=max(bx["free"], t["drain"] + k["ctx_b"]))
            self.lastacc[p] = (inj, self.free_at[p])
            self.free_at[p] = t["drain"]
            self.last = max(self.last, t["complete"])
            self.pos[p] += 1
            s["state"] = "NEXT"
            if self.record:
                self.log.append(("tile", t["id"], dict(load=t["load"], acc=t["acc"], inj=t["inj"], drain=t["drain"], complete=t["complete"])))
            return "engine"
        return "unattributed"

    # ------------------------------------------------------------------ attribution: what blocks an operand, what blocks a read-out
    def _why_operand(self, key, c):
        cand = [d for d in self.D if d["key"] == key and d["done"] < 0]
        if not cand:      # the block has arrived and the sequencer has not acted on it yet (the gate's latency), or it is a chained operand whose producer tile is still computing
            return "engine" if key in self.dep else "operand_arrival"
        d = cand[0]
        head = next(x for x in self.D if x["done"] < 0)                      # the transfers are served in order: the first one not done holds the others
        return self._why_transfer(head, c)

    def _why_transfer(self, d, c):
        if d["acc"] < 0:
            at = d["after_tile"]
            if at >= 0 and self.T[at]["acc"] < 0 and "L0_space" not in self.relax:
                return "L0_space"                                            # its L0 slot still holds a block a tile has not loaded
            if d["sys"] >= 0 and self.S[d["sys"]]["done"] < 0:
                return self._why_sys(self.S[d["sys"]], c)
            return "operand_arrival"                                         # the descriptor is on its way into the controller
        op = d["op"]
        if op is None or op["acc"] < 0 or op["first"] < 0:
            return "bank_conflict" if self._bank(0, "R") else "operand_arrival"      # request issue, lane load, bank latency: the latency of the transfer
        return "bank_conflict" if self._bank(0, "R") else "link_credit"     # the words are streaming: the width of the link and the lanes

    def _why_sys(self, o, c):
        """a refill (kind W) or a drain (kind R) of the plan that is not done"""
        e = self.ext
        if o["issue"] < 0:
            if any(x in self.Dby and self.Dby[x]["done"] < 0 for x in o["after_dma"]) or any(self.S[x]["done"] < 0 for x in o["after_ops"]):
                return "l1_space"                                            # the region it overwrites is still needed: the L1 is full for this plan
            if o["after_egress"] >= 0 and self.E[o["after_egress"]]["done"] < 0:
                return "result_drain" if o["kind"] == "R" else "refill_policy"
            if c < o["nb"]:
                return "refill_policy"
            lst, n = (self.sw, self.swn) if o["kind"] == "W" else (self.sr, self.srn)
            if lst[n] is not o:                                              # an earlier operation of the same direction is first
                return self._why_sys(lst[n], c)
            return "external_availability" if e.latency else "external_bandwidth"
        if not self._avail(c):
            return "external_availability"
        if self._bank(1, "W" if o["kind"] == "W" else "R"):
            return "bank_conflict"
        return "external_bandwidth"

    def _why_hold(self, holds, c):
        e = next(self.E[i] for i in holds if not self._released(i, c))
        if e["acc"] < 0:
            t = e["after_tile"]
            if t >= 0 and not (0 <= self.T[t]["complete"] < c):
                return "engine"                                              # the tile whose rows are read out is still computing
            pend = [self.S[x] for x in e["asys"] if self.S[x]["done"] < 0]
            if pend:
                return self._why_sys(pend[0], c)
            head = self.E[self.epush]
            if head is not e:
                return self._why_hold([head["i"]], c) if head["acc"] < 0 and head["after_tile"] >= 0 and self.T[head["after_tile"]]["complete"] >= 0 else "result_drain"
            return "result_drain"
        return "bank_conflict" if self._bank(0, "W") else "result_drain"

    def _bank(self, port, kind):
        st, s0 = self.m.st, self._st0
        key = "read_bank_wait" if kind == "R" else "write_bank_wait"
        return s0 is not None and st[key][port] > s0[key][port]

    def _avail(self, c):
        e = self.ext
        return e is None or not e.period or (c % e.period) < e.on

    # ------------------------------------------------------------------ one cycle
    def step(self):
        k, c, m = self.k, self.cyc, self.m
        # ---- completions reported by the L1 model in the cycles before
        for d in self.D:
            if d["done"] < 0 and d["op"] is not None and d["op"]["done"] >= 0 and d["op"]["done"] + k["in_done"] <= c:
                d["done"] = d["op"]["done"] + k["in_done"]; d["first"] = d["op"]["first"]
                self.res[d["key"]] = d["done"]
                if self.record:
                    self.log.append(("dma", d["id"], dict(elig=d["elig"], acc=d["acc"], first=d["first"], done=d["done"])))
        for e in self.E:
            if e["done"] < 0 and e["op"] is not None and e["op"]["done"] >= 0 and e["op"]["done"] + k["out_done"] <= c:
                e["done"] = e["op"]["done"] + k["out_done"]; self.last = max(self.last, e["done"])
                if self.record:
                    self.log.append(("egress", e["i"], dict(elig=e["elig"], acc=e["acc"], done=e["done"])))
        for o in self.S:
            if o["done"] < 0 and o["op"] is not None and o["op"]["done"] >= 0 and o["op"]["done"] < c:
                o["done"] = o["op"]["done"]
                if self.record:
                    self.log.append(("sys", o["i"], dict(kind=o["kind"], issue=o["issue"], done=o["done"])))
        # ---- segments (a change of mode): the tiles of the next segment are considered once every tile of this one is accepted; they are accepted once it has drained
        if all(0 <= t["acc"] < c for t in self.T.values() if t["segment"] == self.seg_cur):
            nxt = sorted(set(t["segment"] for t in self.T.values() if t["segment"] > self.seg_cur))
            if nxt:
                self.seg_at = max([self.seg_at] + [t["drain"] + t["m"] + k["seg"] - 1 for t in self.T.values() if t["segment"] == self.seg_cur])
                self.seg_cur = nxt[0]
        # ---- the sequencers, and the attribution of this cycle
        for p in sorted(self.parts):
            cls = self._seq(p, c)
            la = self.lastacc.get(p)
            if la is not None and c < la[0]:                # an accepted tile on its way to the array: a wait only from the cycle the array is free
                if c >= la[1]:
                    self.wait[p]["engine"] += 1; self._secondary(p, c)
            elif cls is not None and self.pos[p] < len(self.parts[p]) and c >= self.free_at[p]:
                self.wait[p][cls] += 1; self._secondary(p, c)
        # ---- DMA-IN: the next descriptor
        if self.dpush < len(self.D) and c >= k["dma_first"]:
            d = self.D[self.dpush]
            at = d["after_tile"]
            ok = at < 0 or "L0_space" in self.relax or (0 <= self.T[at]["acc"] <= c - k["dma_elig"])
            if ok and d["sys"] >= 0:
                ok = 0 <= self.S[d["sys"]]["done"] <= c - k["dma_elig"]
            if ok and d["elig"] < 0:
                d["elig"] = c
            inflight = sum(1 for x in self.D[:self.dpush] if x["done"] < 0)
            if ok and c >= d["elig"] + k["dma_acc"] and c >= self.dlast_acc + k["dma_next"] and inflight < self.cfg.dma_in_descriptors:
                d["acc"] = c; self.dlast_acc = c
                old = self.slot.get(d["slot"])
                if old is not None and old != d["key"] and "L0_space" not in self.relax:      # relaxed: an L0 with room for every block (nothing is overwritten)
                    self.res.pop(old, None)
                self.res.pop(d["key"], None)
                self.slot[d["slot"]] = d["key"]
                if "operand_arrival" in self.relax:
                    d["done"] = c; self.res[d["key"]] = c
                else:
                    d["op"] = m.add(dict(idx=d["id"], port=0, kind="R", addr=d["addr"], words=d["words"], nb=c + k["in_issue"]))
                self.dpush += 1
        # ---- read-out: the next descriptor
        if self.epush < len(self.E):
            e = self.E[self.epush]
            t = e["after_tile"]
            ok = (t < 0 or 0 <= self.T[t]["complete"] <= c) and (e["after_dma"] < 0 or 0 <= self.Dby[e["after_dma"]]["done"] <= c) and c >= e["nb"]
            if ok and any(self.S[x]["done"] < 0 or self.S[x]["done"] > c for x in e["asys"]):
                ok = False
            if ok and e["elig"] < 0:
                e["elig"] = c
            if ok and c >= e["elig"] + k["eg_acc"] and c > self.elast_acc:
                e["acc"] = c; self.elast_acc = c
                # the engine reads the source words ahead of the L1's acceptance: the first word is ready out_first cycles after the request was presented, however long the L1 took to accept it
                e["op"] = m.add(dict(idx=500000 + e["i"], port=0, kind="W", addr=e["addr"], words=e["words"], nb=c + k["out_req"] + k["out_first"] - self.m.k["wr_first"]))
                self.epush += 1
        # ---- the system-side agent
        if self.plan is not None:
            self._agent(c)
        if self.sysg:
            self.sysg.step(m, c)
        self._st0 = dict(read_bank_wait=list(m.st["read_bank_wait"]), write_bank_wait=list(m.st["write_bank_wait"]), read_window_wait=list(m.st["read_window_wait"]), write_fifo_full=list(m.st["write_fifo_full"]))
        m.step()
        self.cyc += 1

    def _secondary(self, p, c):
        s, st, s0 = self.sec[p], self.m.st, self._st0
        if s0 is not None:
            if any(st["read_bank_wait"][i] > s0["read_bank_wait"][i] or st["write_bank_wait"][i] > s0["write_bank_wait"][i] for i in range(len(st["read_bank_wait"]))):
                s["bank_conflict_present"] += 1
            if st["read_window_wait"][0] > s0["read_window_wait"][0]:
                s["read_window_full"] += 1
            if st["write_fifo_full"][0] > s0["write_fifo_full"][0]:
                s["write_fifo_full"] += 1
        if not self._avail(c):
            s["external_off"] += 1
        if any(d["acc"] >= 0 and d["done"] < 0 and d["op"] is not None and d["op"]["first"] >= 0 for d in self.D[:self.dpush]):
            s["dma_in_streaming"] += 1
        if any(e["acc"] >= 0 and e["done"] < 0 for e in self.E[:self.epush]):
            s["read_out_active"] += 1
        if self.plan is not None:
            if any(o["issue"] >= 0 and o["done"] < 0 for o in self.sw[:self.swn]):
                s["refill_active"] += 1
            if any(o["issue"] >= 0 and o["done"] < 0 for o in self.sr[:self.srn]):
                s["drain_active"] += 1

    def _sys_ready(self, o, c):
        if any(x in self.Dby and not (0 <= self.Dby[x]["done"] < c) for x in o["after_dma"]):
            return False
        if any(not (0 <= self.S[x]["done"] < c) for x in o["after_ops"]):
            return False
        if o["after_egress"] >= 0 and not (0 <= self.E[o["after_egress"]]["done"] < c):
            return False
        return c >= o["nb"]

    def _agent(self, c):
        """the system-side agent: refills in their order and drains in theirs, each when its dependencies hold and a request slot is free; the external
        interface gives every direction its width, or one shared budget divided by the feedback rule"""
        k, m, e = self.k, self.m, self.ext
        for lst, name, lim in ((self.sw, "swn", e.write_outstanding), (self.sr, "srn", e.read_outstanding)):
            n = getattr(self, name)
            if n < len(lst):
                o = lst[n]
                if sum(1 for x in lst[:n] if x["done"] < 0) < lim and self._sys_ready(o, c):
                    if o["ready"] < 0:
                        o["ready"] = c
                    if c >= o["ready"] + e.latency:
                        o["issue"] = c
                        o["op"] = m.add(dict(idx=2000000 + o["i"], port=1, kind=o["kind"], addr=o["addr"], words=o["words"], nb=c + k["xs_issue"]))
                        setattr(self, name, n + 1)
        if e.shared:                                                         # one budget of `width` words per cycle for refill and drain words together
            wr = any(o["issue"] >= 0 and o["done"] < 0 for o in self.sw[:self.swn]); rd = any(o["issue"] >= 0 and o["done"] < 0 for o in self.sr[:self.srn])
            W = e.width
            if wr and rd:
                first = "W" if (c & 1) else "R"                              # no feedback: the two directions alternate
                if e.feedback in ("occupancy", "both"):                      # the direction whose stall is nearer: a held tile needs the drain, a missing operand the refill
                    need_r = any(self._hold_pending(p, c) for p in self.parts)
                    need_w = any(d["acc"] < 0 and d["sys"] >= 0 and self.S[d["sys"]]["done"] < 0 for d in self.D[self.dpush:self.dpush + 1])
                    if need_r != need_w:
                        first = "R" if need_r else "W"
                if e.feedback in ("credits", "both"):                        # a direction whose L1 channel cannot take words now gets nothing
                    wblk = len(m.fifo[1]) >= self.hw["WF"]; rblk = not any(v_ <= c for v_ in m.arrive[1].values())
                    if wblk != rblk:
                        first = "R" if wblk else "W"
                    ww, rw = (W, 0) if first == "W" else (0, W)
                    if wblk:
                        ww, rw = 0, W
                    elif rblk:
                        ww, rw = W, 0
                else:
                    ww, rw = (W, 0) if first == "W" else (0, W)
            else:
                ww, rw = (W, 0) if wr else (0, W)
            m.lk[1][1].w, m.lk[1][0].w = ww, rw

    def _hold_pending(self, p, c):
        q = self.parts[p]
        if self.pos[p] >= len(q):
            return False
        return any(not self._released(i, c) for i in self.v.hold.get(q[self.pos[p]], []))

    # ------------------------------------------------------------------ the run
    def done(self):
        return all(self.pos[p] >= len(q) for p, q in self.parts.items()) and all(e["done"] >= 0 for e in self.E) and all(d["done"] >= 0 for d in self.D) and all(o["done"] >= 0 for o in self.S)

    def run(self, max_cycles=None):
        mx = max_cycles or max(4 * self.w["sim"].get("max_cycles", 2000000), 100000)
        mx = min(mx, 6000000)
        while not self.done() and self.cyc < mx:
            self.step()
            if self.S:
                live = sum(o["words"] for o in self.sw[:self.swn] if o["dma"] < 0 or self.Dby[o["dma"]]["done"] < 0) + sum(self.E[o["eg"]]["words"] for o in self.sr if o["eg"] >= 0 and self.E[o["eg"]]["acc"] >= 0 and o["done"] < 0)
                self.live_max = max(self.live_max, live); self.live_sum += live
        return self.result()

    def result(self):
        cfg, v, st = self.cfg, self.v, self.m.st
        fin = self.done()
        tiles_done = max([t["complete"] for t in self.T.values()] or [0])
        total = max([tiles_done] + [e["done"] for e in self.E])
        wait = {c: sum(self.wait[p][c] for p in self.parts) for c in PRIMARY}
        tw = sum(wait.values())
        return dict(finished=fin, total_cycles=total, model_cycles=self.cyc, tiles_complete_cycle=tiles_done, system_last_done=max([o["done"] for o in self.S] or [-1]), scope=list(self.scope),
                    useful_macs=v.useful_macs, matrix_utilisation=(v.useful_macs / (cfg.peak_macs_per_cycle * total)) if total else None,
                    matrix_wait_cycles=tw, wait_by_class=wait, wait_by_partition={p: dict(self.wait[p]) for p in self.parts}, secondary={c: sum(self.sec[p][c] for p in self.parts) for c in SECONDARY},
                    unattributed_fraction=(wait["unattributed"] / tw) if tw else 0.0, sequencer_wait_operand=sum(self.seq_wait_dma.values()), sequencer_wait_read_out=sum(self.seq_wait_hold.values()),
                    dma_in_words=st["read_words"][0], dma_out_words=st["write_words"][0], ext_words_refilled=st["write_words"][1] if len(st["write_words"]) > 1 else 0, ext_words_drained=st["read_words"][1] if len(st["read_words"]) > 1 else 0,
                    l1=dict(read_bank_wait=list(st["read_bank_wait"]), write_bank_wait=list(st["write_bank_wait"]), read_window_wait=list(st["read_window_wait"]), write_fifo_full=list(st["write_fifo_full"]), read_outstanding_max=list(st["rout_max"]),
                            write_outstanding_max=list(st["wout_max"]), read_store_max=list(st["store_max"]), receive_fifo_max=list(st["fifo_max"]), bank_reads=st["bank_reads"], bank_writes=st["bank_writes"]),
                    live_words_max=self.live_max, live_words_mean=(self.live_sum / self.cyc) if self.cyc else 0,
                    times=dict(tiles={i: dict(load=t["load"], acc=t["acc"], inj=t["inj"], drain=t["drain"], complete=t["complete"]) for i, t in self.T.items()}, dma={d["id"]: dict(elig=d["elig"], acc=d["acc"], first=d["first"], done=d["done"]) for d in self.D},
                               egress={e["i"]: dict(elig=e["elig"], acc=e["acc"], done=e["done"]) for e in self.E}, sys={o["i"]: dict(kind=o["kind"], issue=o["issue"], done=o["done"]) for o in self.S}) if self.record else None)


def run(w, plan=None, ext=None, relax=(), k=None, kl=None, record=False, max_cycles=None):
    return Sched(w, plan=plan, ext=ext, relax=relax, k=k, kl=kl, record=record).run(max_cycles)
