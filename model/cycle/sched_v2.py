"""Scheduling model, VERSION 2, PROPOSED (PE-1.5 stage f.2; docs/80 item 4, docs/81 section 5). NOT frozen, NOT adopted.

`model/cycle/sched.py` (version 1, frozen with its H2 results) is imported and not changed; this module overrides ONE step of it, the system-side agent's.

    VERSION = "v2-proposed"
    cycles(w, hw, opt, ext, kl) -> the run of a workload behind the RTL system-side agent

Differences from version 1, and nothing else:
  latency overlap   V1 starts the external request latency of an operation only when it is the oldest not yet issued of its direction, so consecutive latencies
                    add. V2 starts the latency of an operation as soon as (a) its own dependencies hold, (b) the operation before it in its direction has started,
                    (c) fewer than F operations of its direction are between start and end (F: in flight per direction), (d) a credit is free. Up to F latencies
                    of a direction overlap; the order of a direction is kept. With latency 0 or F = 1 this is V1.
  credits           a credit is held from an operation's start to its end. FIXED: CR / 2 for refills, the rest for drains. SHARED: one pool of CR.
                    SHARED WITH A RESERVE: one pool, the last free credit kept for the direction that holds none. (V1: a limit per direction only.)
Assumptions (docs/81 section 5): the credit and the in-flight place are held from the START (the RTL takes the credit at the external grant, a few cycles later);
the agent's operation and response queues, software's response taking and control operations are not modelled; the external service and the banks as in V1.
Constants: V1's, and AGENT_ISSUE of stage e (model/cycle/sched_e.py). Nothing is fitted here.
"""
from model.cycle import sched as SC
from model.cycle.sched_e import AGENT_ISSUE

VERSION = "v2-proposed"


class SchedV2(SC.Sched):
    def __init__(self, *a, credits=4, credit_mode=1, **k):
        super().__init__(*a, **k)
        self.v2_cr, self.v2_crm = credits, credit_mode

    def _v2_can(self, held, d):
        cr, m = self.v2_cr, self.v2_crm
        if m == 0:
            return held[d] < (cr // 2 if d == 0 else cr - cr // 2)
        if m == 1:
            return held[0] + held[1] < cr
        return held[0] + held[1] + 1 + (1 if held[1 - d] == 0 else 0) <= cr

    def _agent(self, c):
        e = self.ext
        lists = ((self.sw, "swn", e.write_outstanding), (self.sr, "srn", e.read_outstanding))
        held = [sum(1 for o in lst if o["ready"] >= 0 and o["done"] < 0) for lst, _, _ in lists]      # started and not ended: holds a place and a credit
        order = (0, 1) if (c & 1) else (1, 0)                                                         # with one credit left the directions take turns
        blocked = [False, False]
        for d in order:
            lst, name, lim = lists[d]
            n = getattr(self, name)
            j = n
            while j < len(lst) and lst[j]["ready"] >= 0:      # those already started and not yet issued
                j += 1
            while j < len(lst) and held[d] < lim and self._v2_can(held, d) and self._sys_ready(lst[j], c):
                lst[j]["ready"] = c; held[d] += 1; j += 1
            blocked[d] = n < len(lst) and lst[n]["ready"] < 0      # the oldest not issued has not started: V1's step must not start it either
        keep = (e.write_outstanding, e.read_outstanding)
        if blocked[0]:
            e.write_outstanding = 0
        if blocked[1]:
            e.read_outstanding = 0
        try:
            return super()._agent(c)
        finally:
            e.write_outstanding, e.read_outstanding = keep


def cycles(w, hw, opt, ext, kl):
    """ext: dict(width, on, period) of the external interface (tools/pe1_5c.py EXT)"""
    fw, fr = hw.get("SAFW", 2), hw.get("SAFR", 2)
    k = dict(SC.K); k["xs_issue"] = SC.K["xs_issue"] + (AGENT_ISSUE if hw.get("SYSA") else 0)
    e = SC.Ext(width=ext["width"], on=ext.get("on", 0), period=ext.get("period", 0), latency=opt.get("xlat", 0), shared=bool(opt.get("xshared", 0)), write_outstanding=fw, read_outstanding=fr)
    return SchedV2(w, ext=e, k=k, kl=kl, credits=hw.get("SACR", 4), credit_mode=hw.get("SACRM", 1)).run(None)
