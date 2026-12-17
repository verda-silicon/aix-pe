"""pe2-m1: the P4.1 extension of the PE-2 cycle model for LONG PRODUCTS and product MIXTURES (Study B, Study C; docs/118 items 8, 9; docs/119).

model/pe2/cycle.py (pe2-m0.2, the Gate B model) and Model V2 are IMPORTED UNCHANGED. This file adds, all MODEL-ONLY:
  kpos by layout   products are named explicitly (a layout per partition), so that single jobs and K-blocks of equal shape can be mixed
  start-up cost    of the product-wide reference exponents, as a delay of the system side's first operation (single-product workloads):
                     "delivered"  one extra operation of two words before the first operand: issue + latency + 1 cycle (NOT overlapped: an upper bound)
                     "sidecar"    the same, moving (m + n) bytes per K-block
                     "prescan"    a second pass over ALL operands of the product at the link's rate before the first block (latency + bytes / rate)
  link capacity    words per cycle of the external link, of DMA-IN / DMA-OUT and of the L1 lanes, set together (4 = the candidate; 5, 6, 8 hypothetical)
  per-item times   injection and completion of every tile, for occupancy and latency statistics
Nothing here is RTL-correlated: no RTL has a sequencer, resident accumulation, a wider link, or reference metadata.
"""
from model.cycle import sched as SC
from model.cycle.sched_e import AGENT_ISSUE
from model.pe2 import cycle as P2

VERSION = "pe2-m1.0"


def layout_kpos(w, layout):
    """layout: {partition: [blocks of item 0, blocks of item 1, ...]} in the order of the partition's tiles -> (kpos, items: [(partition, [tile ids])])"""
    by = {}
    for t in w["tiles"]:
        by.setdefault(str(t["partition"]), []).append(t["id"])
    kpos, items = {}, []
    for p, sizes in layout.items():
        q = by[str(p)]; assert sum(sizes) == len(q), (p, sum(sizes), len(q))
        i = 0
        for g in sizes:
            ids = q[i:i + g]; items.append((int(p), ids)); i += g
            if g > 1:
                for x, t in enumerate(ids):
                    kpos[t] = (x, g)
    return kpos, items


def link_hw(hw, width):
    hw = dict(hw); hw.update(INGNI=width, DONO=width, L1NLR=max(hw.get("L1NLR", 4), width), L1NLW=max(hw.get("L1NLW", 4), width), INGQ=max(hw.get("INGQ", 16), 4 * width))
    return hw


def meta_delay(meta, w, hw, xlat, width):
    if meta in (None, "none"):
        return 0
    issue = SC.K["xs_issue"] + (AGENT_ISSUE if hw.get("SYSA") else 0) + 1
    wb = hw["L0WB"]; rate = width * wb
    if meta == "delivered":
        return issue + xlat + 1
    blocks = len(w["tiles"]); t = w["tiles"][0]
    if meta == "sidecar":
        return issue + xlat + -(-blocks * (t["m"] + t["n"]) // rate)
    if meta == "prescan":
        return issue + xlat + -(-sum(2 * (x["m"] * x["k"] + x["k"] * x["n"]) for x in w["tiles"]) // rate)
    raise ValueError(meta)


def run(w, hw, kl, kpos, kacc="resident", xlat=0, width=4, on=0, period=0, meta="none"):
    k = dict(SC.K); k["xs_issue"] = SC.K["xs_issue"] + (AGENT_ISSUE if hw.get("SYSA") else 0)
    e = SC.Ext(width=width, on=on, period=period, latency=xlat, shared=False, write_outstanding=hw.get("SAFW", 2), read_outstanding=hw.get("SAFR", 2))
    d = meta_delay(meta, w, hw, xlat, width)
    m = P2.PE2Sched(w, ext=e, k=k, kl=kl, credits=hw.get("SACR", 4), credit_mode=hw.get("SACRM", 1), nctx=2, lookahead=0, kacc=kacc, kpos=kpos, record=False, sys_start=P2.SYS_START + d)
    r = m.run(None)
    r["p41"] = dict(version=VERSION, base_model=P2.VERSION, meta=meta, meta_delay=d, width=width)
    r["tiles_t"] = {t: dict(inj=x["inj"], inj_last=x["inj_last"], complete=x["complete"]) for t, x in m.T.items()}
    return r
