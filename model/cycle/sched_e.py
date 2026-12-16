"""Stage-e EXTENSION of the scheduling model (PE-1.5e; docs/72 section 5). The frozen model model/cycle/sched.py is not changed and is used as it is.

    cycles(w, hw, opt, ext, kl) -> the model's run of a workload behind the RTL system-side agent

What the frozen model already has as parameters and is given here from the run's configuration: the external request latency, one link for both directions, the
outstanding limits. What it does not have, and how this module supplies it WITHOUT any RTL scheduling decision or trace:

  agent pipeline     an operation the software gives passes the agent's queue, its L1 request (the authorization) and its external request before its first word:
                     the constant AGENT_ISSUE, added to the model's `xs_issue`. ONE number, fitted on ONE run (the base configuration of one workload) and
                     validated on all others (tools/pe1_5e.py model says which is which).
  registered control an ACQUIRE, SEAL or RELEASE is answered CONTROL cycles after the software gives it. The frozen model has no control operations: its plan
                     dependencies stand for them, so their latency is not modelled; it is part of the validation error and is reported as such.
  credits            `CR` external requests outstanding in all. The frozen model has one outstanding limit per direction: FIXED gives each direction its share;
                     SHARED and SHARED WITH A RESERVE give each direction the whole pool (less the reserve), which is exact only while the other direction holds none:
                     an OPTIMISTIC bound, stated here and visible in the validation where both directions compete.
Outside its validated domain (docs/74) no ranking is made with it.
"""
from model.cycle import sched as SC

AGENT_ISSUE = 2      # cycles; fitted on XE5 base, rv_i_layered_g8_m8 (tools/pe1_5e.py model); not refitted


def outstanding(hw):
    cr, crm, fw, fr = hw.get("SACR", 4), hw.get("SACRM", 1), hw.get("SAFW", 2), hw.get("SAFR", 2)
    if crm == 0:
        return min(fw, cr // 2), min(fr, cr - cr // 2)
    if crm == 1:
        return min(fw, cr), min(fr, cr)
    return min(fw, max(1, cr - 1)), min(fr, max(1, cr - 1))


def cycles(w, hw, opt, ext, kl, agent_issue=AGENT_ISSUE):
    """ext: dict(width, on, period) of the external interface (tools/pe1_5c.py EXT)"""
    wo, ro = outstanding(hw)
    k = dict(SC.K); k["xs_issue"] = SC.K["xs_issue"] + (agent_issue if hw.get("SYSA") else 0)
    e = SC.Ext(width=ext["width"], on=ext.get("on", 0), period=ext.get("period", 0), latency=opt.get("xlat", 0), shared=bool(opt.get("xshared", 0)), write_outstanding=wo, read_outstanding=ro)
    return SC.run(w, ext=e, k=k, kl=kl)


class _Overlapped(SC.Sched):
    """DIAGNOSTIC VARIANT, NOT ADOPTED (PE-1.5 stage f, docs/77 section 4). The frozen model starts the external request latency of an operation only when that
    operation is the oldest not yet issued of its direction, so the latencies of consecutive operations of a direction follow one another (SERIALIZED). The RTL
    agent has up to `in flight` requests of a direction outstanding at once, so their latencies OVERLAP. This variant changes that one thing: the latency of
    each of the next `limit` operations of a direction starts as soon as its own dependencies hold. Nothing is fitted; it exists to test the diagnosis."""
    def _agent(self, c):
        e = self.ext
        for lst, name, lim in ((self.sw, "swn", e.write_outstanding), (self.sr, "srn", e.read_outstanding)):
            n = getattr(self, name)
            out = sum(1 for x in lst[:n] if x["done"] < 0)
            for o in lst[n + 1:n + max(0, lim - out)]:
                if o["ready"] < 0 and self._sys_ready(o, c):
                    o["ready"] = c
        return super()._agent(c)


def cycles_overlapped(w, hw, opt, ext, kl, agent_issue=AGENT_ISSUE):
    """the diagnostic variant; same arguments as cycles()"""
    wo, ro = outstanding(hw)
    k = dict(SC.K); k["xs_issue"] = SC.K["xs_issue"] + (agent_issue if hw.get("SYSA") else 0)
    e = SC.Ext(width=ext["width"], on=ext.get("on", 0), period=ext.get("period", 0), latency=opt.get("xlat", 0), shared=bool(opt.get("xshared", 0)), write_outstanding=wo, read_outstanding=ro)
    return _Overlapped(w, ext=e, k=k, kl=kl).run(None)
