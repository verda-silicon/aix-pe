import gzip, json, sys
sys.path.insert(0, "/Users/kevinli/Documents/workspace/verda-silicon/aix-pe/tools")
import pe2_s414_a1 as A
d = "/Users/kevinli/Documents/workspace/verda-silicon/aix-pe/build/pe2_s4/formal414a1/models/a1_cs_4x4k4/"
mod = json.load(gzip.open(d + "final.json.gz"))["modules"]["kl_top"]; pr = json.load(open(d + "pairs.json"))
sa = [tuple(x) for x in pr["sa"]]; sb = [tuple(x) for x in pr["sb"]]
N = A.Final(mod, sa, sb, []); h = A.Hasher(N); nn = mod["netnames"]
names = {}
for n, w in nn.items():
    for b in w["bits"]:
        if isinstance(b, int): names.setdefault(b, []).append(n)
def first_div(ba, bb, depth=0):
    """walk two bits with different ids down to the first cell pair whose own type/params/port differ or whose inputs are leaves that differ"""
    ia, ib = h.bits([ba])[0], h.bits([bb])[0]
    if ia == ib: return None
    da, db = N.drv.get(ba), N.drv.get(bb)
    if not da or not db or ba in N.reg or bb in N.reg or ba in N.inb or bb in N.inb or ba in N.cut or bb in N.cut:
        return ("leaf", ba, bb, h.keys[ia] if hasattr(h, "keys") else None)
    ca, cb = mod["cells"][da[0]], mod["cells"][db[0]]
    if ca["type"] != cb["type"] or ca.get("parameters") != cb.get("parameters") or da[1:] != db[1:]:
        return ("cell", da[0], ca["type"], db[0], cb["type"], ca.get("attributes", {}).get("src"), cb.get("attributes", {}).get("src"))
    for p in sorted(ca["connections"]):
        if ca["port_directions"][p] != "input": continue
        xa, xb = ca["connections"][p], cb["connections"][p]
        if len(xa) != len(xb): return ("width", da[0], db[0], p, len(xa), len(xb))
        for x, y in zip(xa, xb):
            if isinstance(x, str) or isinstance(y, str):
                if x != y: return ("const", da[0], p, x, y)
                continue
            r = first_div(x, y, depth + 1)
            if r: return r
    return ("same-cell-diff?", da[0])
for o in ("cf_ok", "a_use"):
    a, b = nn[o + "_a"]["bits"][0], nn[o + "_b"]["bits"][0]
    print(o, first_div(a, b))
    for x in (a, b): pass
r = first_div(nn["u0.cm[0]"]["bits"][0], nn["u1.cm[0]"]["bits"][0]) if False else None
# register cm: compare the D of the owned ff
for reg in ("cm[0]", "cfg_state", "g_bfeed[1].g_stage.s0v"):
    pa, pb = nn["u0." + reg]["bits"][0], nn["u1." + reg]["bits"][0]
    ca, cb = N.chain[pa], N.chain[pb]
    fa, fb = ca[1], cb[1]
    Da = mod["cells"][fa[0]]["connections"]["D"]; Db = mod["cells"][fb[0]]["connections"]["D"]
    print(reg, ca[0], first_div(Da[fa[1]] if len(Da) > 1 else Da[0], Db[fb[1]] if len(Db) > 1 else Db[0]))
import collections
rep = json.load(open(d + "report.json")); tally = collections.Counter(); ex = {}
for g in rep["register_groups_unmatched"]:
    n0 = g[0]; base, idx = n0.rsplit("[", 1); idx = int(idx[:-1])
    pa, pb = nn["u0." + base]["bits"][idx], nn["u1." + base]["bits"][idx]
    ca, cb = N.chain[pa], N.chain[pb]; fa, fb = ca[1], cb[1]
    Da = mod["cells"][fa[0]]["connections"]["D"]; Db = mod["cells"][fb[0]]["connections"]["D"]
    r = first_div(Da[fa[1]] if len(Da) > 1 else Da[0], Db[fb[1]] if len(Db) > 1 else Db[0])
    k = (r[0], r[2] if r[0] == "cell" else "", (r[5] or "").split(":")[1].split(".")[0] if r[0] == "cell" and r[5] else "") if r else ("none",)
    tally[k] += 1; ex.setdefault(k, (n0, r))
for k, v in tally.most_common(): print(v, k, str(ex[k][0]))
