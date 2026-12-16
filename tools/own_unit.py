#!/usr/bin/env python3
"""Unit bench of the ownership table against the reference checker (PE-1.5d, experiment XD1; docs/52 row VD1).

    python3 tools/own_unit.py [--seeds N] [--cycles N] [--jobs N]      -> results/pe1_5d/own_unit.json

rtl/l1/l1_own.v in Verilator (sim/cpp/own_sim.cpp) against model/reference/own_contract.py, which was written from the contract before the RTL
(docs/60, step D1). Random legal and illegal sequences of control operations, requests with right and wrong tokens, ports, states and ranges, request
ends, port flushes and re-openings, at every table size and port count of the manifest (regions 2, 4, 8, 16; ports 1, 2, 4), 20 seeds each.
Compared in EVERY cycle: the code of every presented request, which control operation is served and its answer, and the whole table (state and
generation of every entry) after the clock edge. A first difference stops the run and is reported with its cycle.
"""
import json, os, random, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
from model.reference import own_contract as O  # noqa: E402

BUILD = os.environ.get("PE_BUILD") or os.path.join(ROOT, "build")
AW, GW, RQ, WQ = 6, 4, 4, 4
CAP = 1 << AW
XW = AW + 2
REGIONS, PORTS = (2, 4, 8, 16), (1, 2, 4)
ST = {O.FREE: 0, O.WRITING: 1, O.SEALED: 2, O.RETIRING: 3}
OPS = [O.ACQUIRE, O.SEAL, O.RELEASE, O.QUERY]


def build(R, NP, overlay=None, PR=0, RC=0):
    d = os.path.join(BUILD, "own_unit", f"r{R}_p{NP}_m{PR}{RC}" + ("_" + os.path.basename(overlay) if overlay else ""))
    exe = os.path.join(d, "Vl1_own")
    src = os.path.join(overlay, "l1_own.v") if overlay else os.path.join(ROOT, "rtl", "l1", "l1_own.v")
    os.makedirs(d, exist_ok=True)
    if not os.path.exists(exe) or os.path.getmtime(exe) < max(os.path.getmtime(src), os.path.getmtime(os.path.join(ROOT, "sim", "cpp", "own_sim.cpp"))):
        r = subprocess.run(["verilator", "--cc", "--exe", "--build", "-j", "2", "-Wno-fatal", "-Wno-WIDTH", "-Wno-BLKSEQ", "-Wno-UNUSED", "-CFLAGS", f"-std=gnu++17 -DNP_={NP} -DXW_={XW}", "--top-module", "l1_own", f"-GNP={NP}", f"-GR={R}", f"-GGW={GW}", f"-GAW={AW}", f"-GCAPW={CAP}",
                            f"-GRQ={RQ}", f"-GWQ={WQ}", f"-GXW={XW}", f"-GPR={PR}", f"-GRC={RC}", "--Mdir", d, src, os.path.join(ROOT, "sim", "cpp", "own_sim.cpp")], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(r.stdout[-1500:] + r.stderr[-1500:])
    return exe


def one(R, NP, seed, cycles=1500, overlay=None, PR=0, RC=0):
    """One run, the RTL and the checker in lockstep (a line per cycle each way). The checker is the contract's and knows nothing of the registered interfaces: it is given
    every request in the cycles in which the RTL can answer it (a valid verdict, not held) and every control operation in its linearization cycle (clauses RP-2, RC-2), and
    must then say what the RTL says: the code, the answer, the whole table. A request stays offered until answered, or is withdrawn or CHANGED while offered (FR11)."""
    rng = random.Random(seed * 1000 + R * 10 + NP + 7 * PR + 13 * RC)
    RW, PW = max(1, (R - 1).bit_length()), max(1, (NP - 1).bit_length())
    m = O.Own(R, NP, CAP, gw=GW, cfgv=1)
    manage = [rng.random() < 0.8 or p == 0 for p in range(NP)]
    m.step(cfg={p: (0, CAP, manage[p]) for p in range(NP)})
    state = ["CLOSED"] * NP; fl = [0] * NP
    pk = lambda vals, w: sum((v & ((1 << w) - 1)) << (i * w) for i, v in enumerate(vals))
    bit = lambda v, p, w=1: (v >> (p * w)) & ((1 << w) - 1)
    proc = subprocess.Popen([build(R, NP, overlay, PR, RC)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)

    def cyc_io(line):
        proc.stdin.write(line + "\n"); proc.stdin.flush()
        return [int(x, 16) for x in proc.stdout.readline().split()]
    cyc_io("0 " * 24); cyc_io("0 " * 24)
    pend = dict(rd=[None] * NP, wr=[None] * NP); pctl = [None] * NP      # what each port offers: held until answered
    lz, ans = None, None                                                   # RC: the operation accepted in the cycle before; the answer expected in this cycle (port, code, state, gen) or None
    cov = {}; n_req = n_ref = n_ctl = 0; prev = None
    cnt = lambda k: cov.__setitem__(k, cov.get(k, 0) + 1)
    try:
        for c in range(cycles):
            kw = dict(opening=[], flush_start=[], flush_done=[], rd={}, wr={}, ctl={}, rd_end=[], wr_end=[])
            for p in range(NP):
                if state[p] == "OPEN" and rng.random() < 0.01:
                    state[p] = "FLUSH"; fl[p] = rng.randint(1, 3); kw["flush_start"].append(p)
                elif state[p] == "FLUSH":
                    fl[p] -= 1
                    if fl[p] == 0:
                        state[p] = "CLOSED"; kw["flush_done"].append(p)
                elif state[p] == "CLOSED" and rng.random() < 0.3:
                    kw["opening"].append(p)
            op_ = [state[p] == "OPEN" and p not in kw["flush_start"] for p in range(NP)]
            live = [n for n, x in enumerate(m.e) if x["state"] != O.FREE]
            for p in range(NP):
                if not op_[p]:
                    pend["rd"][p] = pend["wr"][p] = pctl[p] = None; continue
                for kind, q, lim in (("rd", m.rdq, RQ), ("wr", m.wrq, WQ)):
                    if pend[kind][p] is not None and rng.random() < 0.05:
                        pend[kind][p] = None; cnt("request_withdrawn_or_changed_while_offered")      # the next lines may offer another one at once: the fields change under the verdict
                    if pend[kind][p] is None and rng.random() < 0.45:
                        e = rng.choice(live) if live and rng.random() < 0.85 else rng.randrange(1 << RW)
                        x = m.e[e] if e < R else None
                        g = x["gen"] if x and rng.random() < 0.9 else rng.randrange(1 << GW)
                        if x and x["state"] != O.FREE and rng.random() < 0.85:
                            a = rng.randint(x["lo"], x["hi"] - 1); n_ = rng.randint(1, x["hi"] - a)
                        else:
                            a = rng.randrange(CAP); n_ = rng.randint(1, CAP - a)
                        pend[kind][p] = (e, g, a, n_)
                if pctl[p] is None and rng.random() < 0.4:
                    o = rng.choices(OPS, [4, 3, 3, 1])[0]
                    e = rng.choice(live) if live and o != O.ACQUIRE and rng.random() < 0.85 else rng.randrange(1 << RW)
                    x = m.e[e] if e < R else None
                    lo = rng.randrange(CAP); hi = min(CAP + 3, lo + rng.choice([0, 1, 2, 4, 8, 12])) if rng.random() < 0.9 else rng.randrange(CAP + 2)
                    g = x["gen"] if x and rng.random() < 0.9 else rng.randrange(1 << GW)
                    pctl[p] = (o, e, lo, hi, rng.randrange(1 << PW) if rng.random() < 0.3 else rng.randrange(NP), [q for q in range(NP) if rng.random() < 0.6], g)
                if m.rdq[p] and rng.random() < 0.3:
                    kw["rd_end"].append(p)
                if m.wrq[p] and rng.random() < 0.3:
                    kw["wr_end"].append(p)
            f = {k: [0] * NP for k in ("rd_ent", "rd_gen", "rd_lo", "rd_hi", "wr_ent", "wr_gen", "wr_lo", "wr_hi", "rc_op", "rc_ent", "rc_lo", "rc_hi", "rc_wr", "rc_rdm", "rc_gen")}
            pres = dict(rd=0, wr=0); rcv = 0
            for p in range(NP):
                for kind, q, lim in (("rd", m.rdq, RQ), ("wr", m.wrq, WQ)):
                    if pend[kind][p] is not None:
                        e, g, a, n_ = pend[kind][p]
                        f[kind + "_ent"][p], f[kind + "_gen"][p], f[kind + "_lo"][p], f[kind + "_hi"][p] = e, g, a, a + n_
                        if len(q[p]) < lim:      # the channel's own limit (E-b): offered only while it could be accepted
                            pres[kind] |= 1 << p
                if pctl[p] is not None:
                    o, e, lo, hi, wrp, rdm, g = pctl[p]
                    f["rc_op"][p], f["rc_ent"][p], f["rc_lo"][p], f["rc_hi"][p], f["rc_wr"][p], f["rc_rdm"][p], f["rc_gen"][p] = OPS.index(o), e, lo, hi, wrp, pk([1 if q in rdm else 0 for q in range(NP)], 1), g
                    rcv |= 1 << p
            v = cyc_io(" ".join(f"{x:x}" for x in (1, pk([1 if o_ else 0 for o_ in op_], 1), pk([1 if state[p] == "CLOSED" else 0 for p in range(NP)], 1), pk([1 if (manage[p] and m.window[p]) else 0 for p in range(NP)], 1),
                                                    pk(f["rd_ent"], RW), pk(f["rd_gen"], GW), pk(f["rd_lo"], XW), pk(f["rd_hi"], XW), pres["rd"], pk(f["wr_ent"], RW), pk(f["wr_gen"], GW), pk(f["wr_lo"], XW), pk(f["wr_hi"], XW), pres["wr"],
                                                    pk([1 if p in kw["rd_end"] else 0 for p in range(NP)], 1), pk([1 if p in kw["wr_end"] else 0 for p in range(NP)], 1),
                                                    rcv, pk(f["rc_op"], 2), pk(f["rc_ent"], RW), pk(f["rc_lo"], AW + 1), pk(f["rc_hi"], AW + 1), pk(f["rc_wr"], PW), pk(f["rc_rdm"], NP), pk(f["rc_gen"], GW))))
            rd_code, wr_code, rc_ready, rc_err, rc_code, rc_state, rc_gout, rd_vld, wr_vld, wr_hold, rc_rv, o_state, o_gen = v[1], v[3], v[4], v[5], v[6], v[7], v[8], v[9], v[10], v[11], v[12], v[13], v[14]
            # ---- what the checker is given in this cycle
            for kind, vld in (("rd", rd_vld), ("wr", wr_vld & ~wr_hold)):
                for p in range(NP):
                    if (pres[kind] >> p) & 1 and (vld >> p) & 1:
                        kw[kind][p] = pend[kind][p]
                    elif (pres[kind] >> p) & 1:
                        cnt(f"{kind}_waits_for_its_verdict" if not ((wr_hold >> p) & 1 and kind == "wr") else "write_held_by_a_seal")
            if PR == 0 and (rd_vld != (1 << NP) - 1 or wr_vld != (1 << NP) - 1) or RC == 0 and wr_hold:
                return dict(ok=False, why=f"cycle {c}: a verdict missing or a write held with the interfaces combinational")
            acc = [p for p in range(NP) if (rc_ready >> p) & 1]
            if len(acc) > 1 or any(not ((rcv >> p) & 1 and op_[p]) for p in acc):
                return dict(ok=False, why=f"cycle {c}: control acceptance {acc} is not one offered operation of an open port")
            if not acc and any((rcv >> p) & 1 and op_[p] for p in range(NP)):
                return dict(ok=False, why=f"cycle {c}: an operation of an open port is offered and none is accepted")
            if RC:
                if lz is not None and not op_[lz[0]]:      # its port is not open in its linearization cycle (a flush began): cancelled, clause RC-3; the checker is not given it
                    lz = None; cnt("control_operation_cancelled")
                if lz is not None:
                    kw["ctl"][lz[0]] = lz[1]
            elif acc:
                kw["ctl"] = {p: pctl[p] for p in range(NP) if (rcv >> p) & 1}
            exp_ans = ans
            out = m.step(**kw)
            for p in kw["opening"]:
                state[p] = "OPEN"
            m.invariants()
            # ---- requests
            for kind, code in (("rd", rd_code), ("wr", wr_code)):
                for p, want in out[kind].items():
                    n_req += 1; n_ref += want != 0; cnt(f"{kind}_code_{want}")
                    if bit(code, p, 4) != want:
                        return dict(ok=False, why=f"cycle {c}: {kind} request of port {p} {kw[kind][p]}: code {bit(code, p, 4)}, the contract says {want}")
                    pend[kind][p] = None      # answered
            # ---- control
            if RC:
                srv = out["ctl"].get(lz[0]) if lz is not None else None
                ans = (lz[0], srv, lz[1]) if srv is not None else None
                if lz is not None and srv is None:
                    cnt("control_operation_cancelled")
                if exp_ans is None and rc_rv or exp_ans is not None and rc_rv != 1 << exp_ans[0]:
                    return dict(ok=False, why=f"cycle {c}: answers {rc_rv:b}, expected {exp_ans}")
                chk = exp_ans
                lz = (acc[0], pctl[acc[0]]) if acc else None
                if acc:
                    pctl[acc[0]] = None
            else:
                chk = None
                for p, want in out["ctl"].items():
                    if (want is not None) != (p in acc):
                        return dict(ok=False, why=f"cycle {c}: control operation of port {p} {'served' if p in acc else 'not served'}; the contract says the opposite")
                    if want is not None:
                        chk = (p, want, kw["ctl"][p]); pctl[p] = None
                        if not (rc_rv >> p) & 1:
                            return dict(ok=False, why=f"cycle {c}: no answer with the acceptance")
            if chk is not None:
                p, want, args = chk; n_ctl += 1; cnt(f"{args[0]}_code_{want[0]}")
                if bit(rc_code, p, 4) != want[0] or bool((rc_err >> p) & 1) != (want[0] != 0):
                    return dict(ok=False, why=f"cycle {c}: control operation {args} of port {p}: code {bit(rc_code, p, 4)}, the contract says {want[0]}")
                if want[1] is not None and (bit(rc_state, p, 2) != ST[want[1]] or bit(rc_gout, p, GW) != want[2]):
                    return dict(ok=False, why=f"cycle {c}: control operation of port {p}: state or generation in the answer differ from the contract")
            table = [(ST[x["state"]], x["gen"]) for x in m.e]
            for n, (s_, g_) in enumerate(table):
                if bit(o_state, n, 2) != s_ or bit(o_gen, n, GW) != g_:
                    return dict(ok=False, why=f"cycle {c}: entry {n} is state {bit(o_state, n, 2)} generation {bit(o_gen, n, GW)}; the contract says {s_}, {g_}")
            if prev:
                for (s0, g0), (s1, g1) in zip(prev, table):
                    if s0 != s1:
                        cnt(f"state_{s0}_to_{s1}")
                    if g1 < g0:
                        cnt("generation_wrapped")
            prev = table
    finally:
        proc.stdin.close(); proc.wait()
    return dict(ok=True, coverage=cov, requests=n_req, refused=n_ref, control_operations=n_ctl, cycles=cycles)


def main():
    a = sys.argv[1:]
    seeds = int(a[a.index("--seeds") + 1]) if "--seeds" in a else 10
    cycles = int(a[a.index("--cycles") + 1]) if "--cycles" in a else 1500
    regions, ports = ((2, 8), (1, 2, 3, 4)) if "--all" not in a else (REGIONS, (1, 2, 3, 4))      # XR1 (docs/70): regions 2, 8; ports 1, 2, 3, 4; the four mode combinations
    rows = []
    from concurrent.futures import ThreadPoolExecutor
    for PR, RC in ((0, 0), (1, 0), (0, 1), (1, 1)):
        for R in regions:
            for NP in ports:
                build(R, NP, None, PR, RC)
                with ThreadPoolExecutor(6) as ex:
                    res = list(ex.map(lambda s_: one(R, NP, s_, cycles, None, PR, RC), range(seeds)))
                for s_, r in enumerate(res):
                    rows.append(dict(mode=f"PR={PR} RC={RC}", regions=R, ports=NP, seed=s_, **r))
                    if not r["ok"]:
                        print("FAIL", PR, RC, R, NP, s_, r["why"])
    ok = sum(1 for r in rows if r["ok"]); modes = {}
    for r in rows:
        mm = modes.setdefault(r["mode"], dict(runs=0, passed=0, requests=0, refused=0, control_operations=0, coverage={}))
        mm["runs"] += 1; mm["passed"] += r["ok"]; mm["requests"] += r.get("requests", 0); mm["refused"] += r.get("refused", 0); mm["control_operations"] += r.get("control_operations", 0)
        for k, v in r.pop("coverage", {}).items():
            mm["coverage"][k] = mm["coverage"].get(k, 0) + v
    for mm in modes.values():
        mm["coverage"] = dict(sorted(mm["coverage"].items()))
    doc = dict(evidence="RTL-SIMULATED: rtl/l1/l1_own.v against the reference checker model/reference/own_contract.py in lockstep, compared in every cycle; the checker is given every request when the RTL can answer it and every control operation in its linearization cycle",
               parameters=dict(AW=AW, CAP=CAP, GW=GW, RQ=RQ, WQ=WQ), runs=len(rows), passed=ok, cycles=sum(r.get("cycles", 0) for r in rows), modes=modes, rows=rows)
    out = os.path.join(ROOT, "results", os.environ.get("PE_OWN_UNIT_OUT", "pe1_5d1")); os.makedirs(out, exist_ok=True)      # results/pe1_5d/own_unit.json is the closed record of stage d
    json.dump(doc, open(os.path.join(out, "own_unit.json"), "w"), indent=1)
    print(f"{ok} of {len(rows)} runs agree with the contract in every cycle; " + "; ".join(f"{k}: {v['passed']}/{v['runs']}" for k, v in modes.items()))
    return 0 if ok == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
