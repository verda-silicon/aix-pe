"""pe2-m0: the PE-2 transaction / cycle-level model (P3; docs/102 section 3, docs/105 item 3, docs/106 section 6).

Cycle-stepped, transaction-granular. Its memory, engine and external components are Model V2's (model/cycle/sched_v2.py over model/cycle/sched.py and
l1cyc.py), IMPORTED UNCHANGED: this file subclasses SchedV2 and edits nothing there.

REFERENCE MODE (nctx = 2, lookahead = 0, kacc = "export"): Model V2 plus ONE constant, SYS_START: the system side issues no operation in the first
SYS_START cycles (the candidate's start-up: port opening, valid configuration, first region control). With SYS_START = 0 the class is exactly SchedV2
(asserted by tools/pe2_model.py on every workload it is run on). The reference mode is what the RTL runs of the pinned subsystem validate, per scale.

EXTENSIONS, each MODEL-ONLY (no RTL has the behaviour):
  nctx        operand contexts per operand buffer (the engine has 2). Any number: the sequencer's context rules are V2's, over a longer or shorter list.
  lookahead   tile-sequencing policy. 0: the partition's tiles in the workload's order (what the harness replays). L > 0: when the head tile cannot be
              issued (an operand not resident, a read-out it must wait for), the sequencer issues the first of the next L tiles of the same segment that
              can be, if that tile does not need a result of a tile it would overtake and is not inside a K-block product.
  kacc        K-block accumulation of a PRODUCT (consecutive tiles of a partition marked by `kpos`: position, size):
                "export"    every K-block is a job whose converted result is drained and leaves the PE (the existing behaviour; KA-3 of docs/100)
                "b32"       every K-block is drained and converted; the partial results are combined in binary32 inside the PE (KA-2; the pinned
                            architecture's rule): the timing of "export" on a plan that exports only the final result
                "resident"  the accumulator rows stay owned by the product between its K-blocks (KA-1): a non-final block is not drained, the next
                            block's first product follows its last one (interval k instead of k + n - 1), nothing is committed until the final block
                "spill"     every block is drained at ACCUMULATOR precision into PE-local storage and reloaded before the next block continues:
                            the drain of "export", plus m + load_tail cycles of reload before a continuation block injects
              For "b32", "resident" and "spill" the workload must be planned with only the final results exported (tools/pe2_model.py kblk_workload).
ASSUMPTIONS of the extensions are listed in docs/108; the L0's own arbitration is not simulated (as in V2), so L0 traffic of "b32" and "spill" is counted
analytically, not timed.
"""
from model.cycle import sched as SC, sched_v2 as V2
from model.cycle.sched_e import AGENT_ISSUE

VERSION = "pe2-m0.2"
SYS_START = 30     # cycles before the system side's first operation (0: Model V2 exactly). CALIBRATED on the 36 development runs only (docs/106 addition 2);
                   # frozen before the holdout block was run. The one constant by which the reference mode differs from Model V2
KACC = ("export", "b32", "resident", "spill")


class PE2Sched(V2.SchedV2):
    def __init__(self, w, *a, nctx=2, lookahead=0, kacc="export", kpos=None, sys_start=0, **k):
        assert kacc in KACC and nctx >= 1 and lookahead >= 0
        self.p2 = dict(nctx=nctx, lookahead=lookahead, kacc=kacc, kpos=dict(kpos or {}), sys_start=sys_start)
        self.p2_overtakes = 0
        super().__init__(w, *a, **k)

    def _init_state(self):
        super()._init_state()
        n = self.p2["nctx"]
        if n != 2:
            self.ctxA = {h: [dict(block=None, free=0, claim=False) for _ in range(n)] for h in ("F", 0, 1)}
            self.ctxB = {b: [dict(block=None, free=0, claim=False, ready=0) for _ in range(n)] for b in (0, 1)}

    # ---- start-up of the system side (candidate configuration: port opening, valid configuration, the first region control): no operation before it
    def _sys_ready(self, o, c):
        return c >= self.p2["sys_start"] and super()._sys_ready(o, c)

    # ---- sequencing policy
    def _issuable(self, p, t, c):
        """what the head-of-line checks of V2's sequencer require of a tile, evaluated for a tile that is not at the head"""
        k = self.k
        if t["segment"] != self.seg_cur:
            return False
        if any(not self._released(e, c - k["gate"] + 1) for e in self.v.hold.get(t["id"], [])):
            return False
        bb = 1 if (p == 1 and not t["shared_b"]) else 0
        for key, cx in ((("A", t["a"]), self._ctx_a(t)), (("B", t["b"]), self.ctxB[bb])):
            if not any(x["block"] == key[1] for x in cx) and not self._resident(key, c - k["gate"] + 1):
                return False
        return True

    def _seq(self, p, c):
        q, s, L = self.parts[p], self.seq[p], self.p2["lookahead"]
        i0 = self.pos[p]
        if L and s["state"] == "NEXT" and i0 < len(q) and not self.p2["kpos"].get(q[i0]) and not self._issuable(p, self.T[q[i0]], c):
            for j in range(i0 + 1, min(len(q), i0 + 1 + L)):
                t = self.T[q[j]]
                if self.p2["kpos"].get(q[j]):
                    break                                   # a product's K-blocks stay together and in order
                if self._issuable(p, t, c):                 # (a tile that needs the result of an overtaken tile is not issuable: that result is not there)
                    q.insert(i0, q.pop(j)); self.p2_overtakes += 1
                    break
        snapb = {id(x): x["free"] for b in self.ctxB.values() for x in b}
        r = super()._seq(p, c)
        if self.pos[p] != i0:
            self._kfix(p, self.T[q[i0]], s, snapb)
        return r

    # ---- K-block continuation: the closed form of an accepted tile, corrected for its place in a product
    def _kfix(self, p, t, s, snapb):
        kp, mode, k = self.p2["kpos"].get(t["id"]), self.p2["kacc"], self.k
        if not kp or kp[1] == 1 or mode in ("export", "b32"):
            return
        idx, size = kp
        if mode == "spill" and idx > 0:                     # reload of the accumulator rows before this block continues
            d = t["m"] + k["load_tail"]
            for f in ("inj", "inj_last", "drain", "complete"):
                t[f] += d
            self.free_at[p] = t["drain"]
            s["bx"]["free"] = max(s["bx"]["free"], t["drain"] + k["ctx_b"]); s["ax"]["free"] = max(s["ax"]["free"], t["inj_last"] + k["ctx_a"])
            self.last = max(self.last, t["complete"])
        if mode == "resident" and idx < size - 1:           # not drained: the next block's products follow at once
            t["drain"] = t["inj"] + t["k"]
            t["complete"] = t["inj_last"] + 1
            self.free_at[p] = t["drain"]
            s["bx"]["free"] = max(snapb[id(s["bx"])], t["drain"] + k["ctx_b"])


def products(w, group):
    """-> kpos: consecutive tiles of a partition with equal m, n, mode and segment form products of `group` K-blocks (a trailing shorter product keeps its size)"""
    kpos = {}
    if group <= 1:
        return kpos
    by = {}
    for t in w["tiles"]:
        by.setdefault(t["partition"], []).append(t)
    for q in by.values():
        i = 0
        while i < len(q):
            j = i + 1
            while j < len(q) and j - i < group and all(q[j][f] == q[i][f] for f in ("m", "n", "full", "segment")):
                j += 1
            for x in range(i, j):
                kpos[q[x]["id"]] = (x - i, j - i)
            i = j
    return kpos


def run(w, hw=None, opt=None, ext=None, kl=None, nctx=2, lookahead=0, kacc="export", kpos=None, record=False, sys_start=None):
    """the model on a workload. hw: the hardware section (default the workload's); opt: xlat, xshared; ext: dict(width, on, period)"""
    hw = hw if hw is not None else w["hardware"]; opt = opt or {}; ext = ext or dict(width=4)
    k = dict(SC.K); k["xs_issue"] = SC.K["xs_issue"] + (AGENT_ISSUE if hw.get("SYSA") else 0)
    e = SC.Ext(width=ext["width"], on=ext.get("on", 0), period=ext.get("period", 0), latency=opt.get("xlat", 0), shared=bool(opt.get("xshared", 0)), write_outstanding=hw.get("SAFW", 2), read_outstanding=hw.get("SAFR", 2))
    m = PE2Sched(w, ext=e, k=k, kl=kl, credits=hw.get("SACR", 4), credit_mode=hw.get("SACRM", 1), nctx=nctx, lookahead=lookahead, kacc=kacc, kpos=kpos, record=record,
                 sys_start=SYS_START if sys_start is None else sys_start)
    r = m.run(None)
    r["pe2"] = dict(version=VERSION, nctx=nctx, lookahead=lookahead, kacc=kacc, products=len({(i, s) for i, s in (kpos or {}).values() if i == 0}), overtakes=m.p2_overtakes)
    return r
