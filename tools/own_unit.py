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


def build(R, NP, overlay=None):
    d = os.path.join(BUILD, "own_unit", f"r{R}_p{NP}" + ("_" + os.path.basename(overlay) if overlay else ""))
    exe = os.path.join(d, "Vl1_own")
    src = os.path.join(overlay, "l1_own.v") if overlay else os.path.join(ROOT, "rtl", "l1", "l1_own.v")
    os.makedirs(d, exist_ok=True)
    if not os.path.exists(exe) or os.path.getmtime(exe) < max(os.path.getmtime(src), os.path.getmtime(os.path.join(ROOT, "sim", "cpp", "own_sim.cpp"))):
        r = subprocess.run(["verilator", "--cc", "--exe", "--build", "-j", "2", "-Wno-fatal", "-Wno-WIDTH", "-Wno-BLKSEQ", "-Wno-UNUSED", "-CFLAGS", "-std=gnu++17", "--top-module", "l1_own", f"-GNP={NP}", f"-GR={R}", f"-GGW={GW}", f"-GAW={AW}", f"-GCAPW={CAP}",
                            f"-GRQ={RQ}", f"-GWQ={WQ}", f"-GXW={XW}", "--Mdir", d, src, os.path.join(ROOT, "sim", "cpp", "own_sim.cpp")], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(r.stdout[-1500:] + r.stderr[-1500:])
    return exe


def one(R, NP, seed, cycles=1500, overlay=None):
    rng = random.Random(seed * 1000 + R * 10 + NP)
    RW, PW = max(1, (R - 1).bit_length()), max(1, (NP - 1).bit_length())
    m = O.Own(R, NP, CAP, gw=GW, cfgv=1)
    manage = [rng.random() < 0.8 or p == 0 for p in range(NP)]
    m.step(cfg={p: (0, CAP, manage[p]) for p in range(NP)})
    state = ["CLOSED"] * NP; fl = [0] * NP
    lines, exp = ["0 " * 24] * 2, [None, None]
    pk = lambda vals, w: sum((v & ((1 << w) - 1)) << (i * w) for i, v in enumerate(vals))
    for cyc in range(cycles):
        kw = dict(opening=[], flush_start=[], flush_done=[], rd={}, wr={}, ctl={}, rd_end=[], wr_end=[])
        for p in range(NP):                      # the ports' own life: open, flushing for one to three cycles, closed
            if state[p] == "OPEN" and rng.random() < 0.01:
                state[p] = "FLUSH"; fl[p] = rng.randint(1, 3); kw["flush_start"].append(p)
            elif state[p] == "FLUSH":
                fl[p] -= 1
                if fl[p] == 0:
                    state[p] = "CLOSED"; kw["flush_done"].append(p)
            elif state[p] == "CLOSED" and rng.random() < 0.3:
                kw["opening"].append(p)
        op_ = [state[p] == "OPEN" and p not in kw["flush_start"] for p in range(NP)]
        f = dict(rd_ent=[0] * NP, rd_gen=[0] * NP, rd_lo=[0] * NP, rd_hi=[0] * NP, wr_ent=[0] * NP, wr_gen=[0] * NP, wr_lo=[0] * NP, wr_hi=[0] * NP, rc_op=[0] * NP, rc_ent=[0] * NP, rc_lo=[0] * NP, rc_hi=[0] * NP,
                 rc_wr=[0] * NP, rc_rdm=[0] * NP, rc_gen=[0] * NP)
        pres = dict(rd=0, wr=0); rcv = 0
        live = [n for n, x in enumerate(m.e) if x["state"] != O.FREE]
        for p in range(NP):
            if not op_[p]:
                continue
            for kind, q, lim in (("rd", m.rdq, RQ), ("wr", m.wrq, WQ)):
                if rng.random() < 0.45 and len(q[p]) < lim:
                    e = rng.choice(live) if live and rng.random() < 0.85 else rng.randrange(1 << RW)
                    x = m.e[e] if e < R else None
                    g = x["gen"] if x and rng.random() < 0.9 else rng.randrange(1 << GW)
                    if x and x["state"] != O.FREE and rng.random() < 0.85:
                        a = rng.randint(x["lo"], x["hi"] - 1); n_ = rng.randint(1, x["hi"] - a)
                    else:
                        a = rng.randrange(CAP); n_ = rng.randint(1, CAP - a)
                    kw[kind][p] = (e, g, a, n_)
                    f[kind + "_ent"][p], f[kind + "_gen"][p], f[kind + "_lo"][p], f[kind + "_hi"][p] = e, g, a, a + n_
                    pres[kind] |= 1 << p
            if rng.random() < 0.4:
                o = rng.choices(OPS, [4, 3, 3, 1])[0]
                e = rng.choice(live) if live and o != O.ACQUIRE and rng.random() < 0.85 else rng.randrange(1 << RW)
                x = m.e[e] if e < R else None
                lo = rng.randrange(CAP); hi = min(CAP + 3, lo + rng.choice([0, 1, 2, 4, 8, 12])) if rng.random() < 0.9 else rng.randrange(CAP + 2)
                g = x["gen"] if x and rng.random() < 0.9 else rng.randrange(1 << GW)
                wrp = rng.randrange(1 << PW) if rng.random() < 0.3 else rng.randrange(NP); rdm = [q for q in range(NP) if rng.random() < 0.6]
                kw["ctl"][p] = (o, e, lo, hi, wrp, rdm, g)
                f["rc_op"][p], f["rc_ent"][p], f["rc_lo"][p], f["rc_hi"][p], f["rc_wr"][p], f["rc_rdm"][p], f["rc_gen"][p] = OPS.index(o), e, lo, hi, wrp, pk([1 if q in rdm else 0 for q in range(NP)], 1), g
                rcv |= 1 << p
            if m.rdq[p] and rng.random() < 0.3:
                kw["rd_end"].append(p)
            if m.wrq[p] and rng.random() < 0.3:
                kw["wr_end"].append(p)
        want_open = pk([1 if op_[p] else 0 for p in range(NP)], 1)
        fld = pk([1 if (state[p] == "CLOSED") else 0 for p in range(NP)], 1)
        lines.append(" ".join(f"{v:x}" for v in (1, want_open, fld, pk([1 if (manage[p] and m.window[p]) else 0 for p in range(NP)], 1),
                                                 pk(f["rd_ent"], RW), pk(f["rd_gen"], GW), pk(f["rd_lo"], XW), pk(f["rd_hi"], XW), pres["rd"], pk(f["wr_ent"], RW), pk(f["wr_gen"], GW), pk(f["wr_lo"], XW), pk(f["wr_hi"], XW), pres["wr"],
                                                 pk([1 if p in kw["rd_end"] else 0 for p in range(NP)], 1), pk([1 if p in kw["wr_end"] else 0 for p in range(NP)], 1),
                                                 rcv, pk(f["rc_op"], 2), pk(f["rc_ent"], RW), pk(f["rc_lo"], AW + 1), pk(f["rc_hi"], AW + 1), pk(f["rc_wr"], PW), pk(f["rc_rdm"], NP), pk(f["rc_gen"], GW))))
        out = m.step(**kw)
        for p in kw["opening"]:
            state[p] = "OPEN"
        m.invariants()
        exp.append(dict(out=out, kw=kw, table=[(ST[x["state"]], x["gen"]) for x in m.e]))
    r = subprocess.run([build(R, NP, overlay)], input="\n".join(lines) + "\n", capture_output=True, text=True)
    got = r.stdout.splitlines()
    if len(got) != len(lines):
        return dict(ok=False, why=f"{len(got)} output lines for {len(lines)} cycles: {r.stderr[-200:]}")
    n_req = n_ctl = n_ref = 0; cov = {}; prev = None
    for c, (ln, e) in enumerate(zip(got, exp)):
        if e is None:
            continue
        v = [int(x, 16) for x in ln.split()]
        rd_code, wr_code, rc_ready, rc_err, rc_code, rc_state, rc_gout, o_state, o_gen = v[1], v[3], v[4], v[5], v[6], v[7], v[8], v[9], v[10]
        for kind, code in (("rd", rd_code), ("wr", wr_code)):
            for p, want in e["out"][kind].items():
                n_req += 1; n_ref += want != 0; cov[f"{kind}_code_{want}"] = cov.get(f"{kind}_code_{want}", 0) + 1
                if (code >> (4 * p)) & 15 != want:
                    return dict(ok=False, why=f"cycle {c}: {kind} request of port {p} {e['kw'][kind][p]}: code {(code >> (4 * p)) & 15}, the contract says {want}")
        for p, want in e["out"]["ctl"].items():
            srv = (rc_ready >> p) & 1
            if (want is not None) != bool(srv):
                return dict(ok=False, why=f"cycle {c}: control operation of port {p} {'served' if srv else 'not served'}; the contract says the opposite")
            if want is not None:
                n_ctl += 1; k_ = f"{e['kw']['ctl'][p][0]}_code_{want[0]}"; cov[k_] = cov.get(k_, 0) + 1
                code = (rc_code >> (4 * p)) & 15
                if code != want[0] or bool((rc_err >> p) & 1) != (want[0] != 0):
                    return dict(ok=False, why=f"cycle {c}: control operation {e['kw']['ctl'][p]} of port {p}: code {code}, the contract says {want[0]}")
                if want[1] is not None and (((rc_state >> (2 * p)) & 3) != ST[want[1]] or ((rc_gout >> (GW * p)) & ((1 << GW) - 1)) != want[2]):
                    return dict(ok=False, why=f"cycle {c}: control operation of port {p}: state or generation in the answer differ from the contract")
        for n, (s_, g_) in enumerate(e["table"]):
            if ((o_state >> (2 * n)) & 3) != s_ or ((o_gen >> (GW * n)) & ((1 << GW) - 1)) != g_:
                return dict(ok=False, why=f"cycle {c}: entry {n} is state {(o_state >> (2 * n)) & 3} generation {(o_gen >> (GW * n)) & 15}; the contract says {s_}, {g_}")
    for e in exp:
        if e is None:
            continue
        if prev:
            for (s0, g0), (s1, g1) in zip(prev, e["table"]):
                if s0 != s1:
                    cov[f"state_{s0}_to_{s1}"] = cov.get(f"state_{s0}_to_{s1}", 0) + 1
                if g1 < g0:
                    cov["generation_wrapped"] = cov.get("generation_wrapped", 0) + 1
        prev = e["table"]
    return dict(ok=True, coverage=cov, requests=n_req, refused=n_ref, control_operations=n_ctl, cycles=cycles)


def main():
    a = sys.argv[1:]
    seeds = int(a[a.index("--seeds") + 1]) if "--seeds" in a else 20
    cycles = int(a[a.index("--cycles") + 1]) if "--cycles" in a else 1500
    rows = []
    for R in REGIONS:
        for NP in PORTS:
            build(R, NP)
            for s in range(seeds):
                r = one(R, NP, s, cycles); rows.append(dict(regions=R, ports=NP, seed=s, **r))
                if not r["ok"]:
                    print("FAIL", R, NP, s, r["why"])
    ok = sum(1 for r in rows if r["ok"]); cov = {}
    for r in rows:
        for k, v in r.pop("coverage", {}).items():
            cov[k] = cov.get(k, 0) + v
    doc = dict(evidence="RTL-SIMULATED: rtl/l1/l1_own.v against the reference checker model/reference/own_contract.py, compared in every cycle", parameters=dict(AW=AW, CAP=CAP, GW=GW, RQ=RQ, WQ=WQ), runs=len(rows), passed=ok, coverage=dict(sorted(cov.items())),
               requests=sum(r.get("requests", 0) for r in rows), requests_refused=sum(r.get("refused", 0) for r in rows), control_operations=sum(r.get("control_operations", 0) for r in rows), cycles=sum(r.get("cycles", 0) for r in rows), rows=rows)
    out = os.path.join(ROOT, "results", os.environ.get("PE_OWN_UNIT_OUT", "pe1_5d1")); os.makedirs(out, exist_ok=True)      # results/pe1_5d/own_unit.json is the closed record of stage d
    json.dump(doc, open(os.path.join(out, "own_unit.json"), "w"), indent=1)
    print(f"{ok} of {len(rows)} runs agree with the contract in every cycle; {doc['requests']} requests ({doc['requests_refused']} refused), {doc['control_operations']} control operations, {doc['cycles']} cycles")
    return 0 if ok == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
