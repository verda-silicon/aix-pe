#!/usr/bin/env python3
"""Unit bench of the system-side agent (PE-1.5 stage e, experiment XE5; docs/72 section 1).

    python3 tools/agent_unit.py [--seeds N] [--cycles N]      -> results/pe1_5e/agent_unit.json

rtl/sys/sys_agent.v in Verilator (sim/cpp/agent_sim.cpp) between three random parties played here, in lockstep: the SOFTWARE (operations of every kind, held
until taken; responses taken or not), an L1 PORT (requests accepted or refused with any code; words offered and taken at any rate; acknowledgments; control answers
in the same cycle or two later; flushes; L1 resets) and an EXTERNAL SERVICE (requests taken or not; words at any rate). The rules of docs/72 section 1 are
checked in every cycle and at the end, from what the three parties saw; nothing of the agent's internals is read except its observation outputs:

  P1  every accepted operation gets exactly one response, with its tag; none comes without an operation
  P2  the status is what happened: DENIED / REFUSED exactly for a data operation whose L1 request was refused (ownership code / docs/39 code), with that code;
      OK exactly for one whose words all moved (and, a refill, that was acknowledged); ABORTED exactly for one in flight at a flush or an L1 reset;
      a control operation carries the control channel's answer
  P3  AUTHORIZATION BEFORE EXTERNAL EFFECT: an external request is issued only for an operation whose L1 request was accepted, once, with its length and direction
  P4  CREDITS: held = external requests accepted whose last word has not moved; never more than CR; the mode's rule at every grant; a refused operation holds none;
      after an abort none is held
  P5  DATA: the words a refill gives the L1 are the external service's words for that operation, in order; a drain's are the L1's
  P6  ORDER: within each class (refills, drains, control) the L1 requests and the responses are in the order the operations were given
  P7  limits: at most FW refills and FR drains in flight
"""
import json, os, random, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BUILD = os.environ.get("PE_BUILD") or os.path.join(ROOT, "build")
NI = NO = 4; TKW, RW, GW, AW1, PW, NP, TGW = 7, 3, 4, 8, 1, 2, 8
OK, AB, REF, DEN = 0, 1, 2, 3
IN = ("flag rst_n o_valid o_kind o_addr o_words o_tok o_tag o_lo o_hi o_wr o_rdm r_ready rq_ready rq_err rq_code ig_count ig_data wq_ready wq_err wq_code p_epoch eg_take k_valid rc_ready rc_rvalid rc_err rc_code "
      "rc_state rc_gout cfg_ok cfg_err fl_done p_open x_ready xi_count xi_data xo_take").split()
OUT = ("o_ready r_valid r_tag r_status r_code r_state r_gen rq_valid rq_addr rq_words rq_tok ig_take wq_valid wq_addr wq_words wq_tok wq_id eg_count eg_data rc_valid rc_op rc_ent rc_lo rc_hi rc_wr rc_rdm rc_gen "
       "cfg_valid cfg_wlo cfg_whi cfg_manage fl_req x_valid x_dir x_words x_tag x_flush xi_take xo_count xo_data o_crw o_crr o_fw o_fr o_wcred o_wresp").split()


def build(CR, CRM, FW, FR, OPQ, RSQ, overlay=None, RSRR=0):
    d = os.path.join(BUILD, "agent_unit", f"c{CR}m{CRM}f{FW}{FR}q{OPQ}{RSQ}" + ("rr" if RSRR else "") + ("_" + os.path.basename(overlay) if overlay else "")); os.makedirs(d, exist_ok=True)
    exe = os.path.join(d, "Vsys_agent"); src = os.path.join(overlay, "sys_agent.v") if overlay else os.path.join(ROOT, "rtl", "sys", "sys_agent.v"); cpp = os.path.join(ROOT, "sim", "cpp", "agent_sim.cpp")
    if not os.path.exists(exe) or os.path.getmtime(exe) < max(os.path.getmtime(src), os.path.getmtime(cpp)):
        r = subprocess.run(["verilator", "--cc", "--exe", "--build", "-j", "2", "-Wno-fatal", "-Wno-WIDTH", "-Wno-BLKSEQ", "-Wno-UNUSED", "-CFLAGS", "-std=gnu++17", "--top-module", "sys_agent", "-GWB=1", f"-GNI={NI}", f"-GNO={NO}",
                            f"-GOPQ={OPQ}", f"-GRSQ={RSQ}", f"-GFW={FW}", f"-GFR={FR}", f"-GCR={CR}", f"-GCRM={CRM}", f"-GRSRR={RSRR}", f"-GTKW={TKW}", f"-GRW={RW}", f"-GGW={GW}", f"-GAW1={AW1}", f"-GPW={PW}", f"-GNP={NP}", f"-GTGW={TGW}",
                            "--Mdir", d, src, cpp], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(r.stdout[-1500:] + r.stderr[-1500:])
    return exe


def one(seed, cycles=4000, CR=4, CRM=1, FW=2, FR=2, OPQ=4, RSQ=4, rc_late=0, overlay=None, RSRR=0):
    rng = random.Random(seed * 7919 + CR * 31 + CRM)
    proc = subprocess.Popen([build(CR, CRM, FW, FR, OPQ, RSQ, overlay, RSRR)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)

    def io(flag, d):
        proc.stdin.write(" ".join(f"{(flag if k == 'flag' else d.get(k, 0)):x}" for k in IN) + "\n"); proc.stdin.flush()
        return dict(zip(OUT, (int(x, 16) for x in proc.stdout.readline().split())))
    io(1, {}); io(1, {})
    cov = {}; cnt = lambda k: cov.__setitem__(k, cov.get(k, 0) + 1)
    fail = lambda c, why: dict(ok=False, why=f"cycle {c}: {why}")
    ops = {}                                   # tag -> record of an accepted operation
    order = {0: [], 1: [], 2: []}              # per class: tags in the order given; l1[cls]: next index to reach the L1; rs[cls]: next index to be answered
    l1i = {0: 0, 1: 0, 2: 0}
    pend = None; free_tags = list(range(256)); rng.shuffle(free_tags); retry = []
    rdq, wrq = [], []                          # L1 port: accepted reads (tag, words, given); accepted writes (tag, words, taken)
    acks = []                                  # writes whose words are all taken: [tag, cycles until the acknowledgment]
    xin, xout = [], []                         # external: accepted requests per direction (tag, words, moved)
    rc_wait = []                               # control answers due: [cycles, err, code, state, gen, tag]
    openp, fl_cnt, l1rst = True, 0, 0
    n_resp = n_ops = 0; grace = 0; xf_prev = False; rst_cyc = -9
    quiet = False
    try:
        for c in range(cycles + 600):
            if c == cycles:
                quiet = True                   # the end: nothing new, everything is taken, so that every operation is answered
            d = dict(rst_n=1, p_epoch=1)
            held0 = sum(1 for q in xin + xout if q[2] < q[1])      # external requests outstanding at the start of the cycle: what the agent's credit registers show in it
            # ---- software
            if pend is None and retry and free_tags and not quiet and rng.random() < 0.3:      # SOFTWARE RETRY (docs/60 RF-2): a denied or refused data operation is given again, as a new operation with a new tag
                pend = dict(retry.pop(0), tag=free_tags.pop()); cnt("software_retries")
            if pend is None and not quiet and rng.random() < 0.5 and free_tags:
                k = rng.choices([0, 1, 2, 3, 4, 5, 6, 7], [30, 30, 5, 5, 5, 5, 1, 2])[0]
                pend = dict(kind=k, addr=rng.randrange(1 << 16), words=rng.randint(1, 9), tok=rng.randrange(1 << TKW), tag=free_tags.pop(), lo=rng.randrange(1 << AW1), hi=rng.randrange(1 << AW1), wr=rng.randrange(2), rdm=rng.randrange(4))
            if pend:
                d.update(o_valid=1, o_kind=pend["kind"], o_addr=pend["addr"], o_words=pend["words"], o_tok=pend["tok"], o_tag=pend["tag"], o_lo=pend["lo"], o_hi=pend["hi"], o_wr=pend["wr"], o_rdm=pend["rdm"])
            d["r_ready"] = 1 if quiet else int(rng.random() < 0.7)
            # ---- the L1 port: readies, refusals, the flush handshake, a reset now and then
            if l1rst == 0 and not quiet and rng.random() < 0.002:
                l1rst = 3
            d["rq_ready"] = int(openp and (quiet or rng.random() < 0.6) and len(rdq) < 3); d["wq_ready"] = int(openp and (quiet or rng.random() < 0.6) and len(wrq) + len(acks) < 3)
            re_, we_ = (not quiet and rng.random() < 0.15), (not quiet and rng.random() < 0.15)
            d.update(rq_err=int(re_), rq_code=rng.choice([4, 9, 10, 11, 8]) if re_ else 0, wq_err=int(we_), wq_code=rng.choice([4, 5, 9, 10, 11, 8]) if we_ else 0)
            d["rc_ready"] = int(openp and (quiet or rng.random() < 0.6)); d["x_ready"] = int(quiet or rng.random() < 0.5)
            ce = rng.random() < 0.3; d.update(cfg_ok=int(not ce), cfg_err=int(ce))
            d["p_open"] = int(openp); d["fl_done"] = int(not openp and fl_cnt == 0)
            if rdq and openp and (quiet or rng.random() < 0.7):
                t_, w_, g_ = rdq[0]; n = min(NI, w_ - g_, 4 if quiet else rng.randint(0, NI))
                d["ig_count"] = n; d["ig_data"] = sum((((ops[t_]["addr"] + g_ + i) * 3 + 1) & 255) << (8 * i) for i in range(n))
            xin[:] = [q for q in xin if q[2] < q[1]]; xout[:] = [q for q in xout if q[2] < q[1]]      # an external request leaves when its last word has moved
            if xin and (quiet or rng.random() < 0.7):
                t_, w_, m_ = xin[0]; n = min(NO, w_ - m_, 4 if quiet else rng.randint(0, NO))
                d["xi_count"] = n; d["xi_data"] = sum((((t_ * 7 + m_ + i) & 255) << (8 * i)) for i in range(n))
            if acks and acks[0][1] == 0 and openp:
                d["k_valid"] = 1
            due = [a for a in rc_wait if a[0] == 0]
            # ---- first evaluation: what the agent offers in this cycle; then the takes and the same-cycle control answer
            o = io(0, d)
            d["eg_take"] = min(o["eg_count"], 4 if quiet else rng.randint(0, NO)) if openp else 0
            d["xo_take"] = min(o["xo_count"], 4 if quiet else rng.randint(0, NI))
            ans = None
            if o["rc_valid"] and d["rc_ready"]:
                e_ = rng.random() < 0.3; a = [rc_late, int(e_), rng.choice([8, 9, 10, 12, 13, 14]) if e_ else 0, rng.randrange(4), rng.randrange(1 << GW), None]
                if rc_late == 0:
                    ans = a
                else:
                    rc_wait.append(a)
            if due:
                ans = due[0]; rc_wait.remove(ans)
            if ans:
                d.update(rc_rvalid=1, rc_err=ans[1], rc_code=ans[2], rc_state=ans[3], rc_gout=ans[4])
            o = io(1, d)
            # ---- what happened in this cycle
            if o["o_ready"] and pend:
                cls = 0 if pend["kind"] == 0 else 1 if pend["kind"] == 1 else 2
                ops[pend["tag"]] = dict(pend, cls=cls, state="queued", exp=None, x=0, moved=0); order[cls].append(pend["tag"]); n_ops += 1; pend = None
            # the L1 request of a data operation
            for cls, v_, rdy, err, code, key in ((0, "wq_valid", "wq_ready", "wq_err", "wq_code", "wq"), (1, "rq_valid", "rq_ready", "rq_err", "rq_code", "rq")):
                if o[v_] and d[rdy]:
                    if l1i[cls] >= len(order[cls]):
                        return fail(c, f"an L1 {key} request with no operation behind it")
                    t_ = order[cls][l1i[cls]]; r = ops[t_]; l1i[cls] += 1
                    if (o[key + "_addr"], o[key + "_words"], o[key + "_tok"]) != (r["addr"], r["words"], r["tok"]) or (cls == 0 and o["wq_id"] != t_):
                        return fail(c, f"the L1 {key} request is not that of the oldest {key} operation (P6)")
                    if r["state"] != "queued":
                        return fail(c, "an operation reaches the L1 twice")
                    if d[err]:
                        r["state"] = "refused"; r["exp"] = (DEN if d[code] >= 8 else REF, d[code]); cnt("denied" if d[code] >= 8 else "refused")
                    else:
                        r["state"] = "authorized"; (wrq if cls == 0 else rdq).append([t_, r["words"], 0])
            # in flight: from the L1's acceptance until the response is formed (the agent's own count is observed; here what the parties saw of operations still moving)
            if o["o_fw"] > FW_ or o["o_fr"] > FR_ or sum(1 for r in ops.values() if r["cls"] == 0 and r["state"] in ("authorized", "data", "moved")) > FW_ or sum(1 for r in ops.values() if r["cls"] == 1 and r["state"] in ("authorized", "data")) > FR_:
                return fail(c, "more operations in flight than the limit (P7)")
            # the external request
            if o["x_valid"] and d["x_ready"]:
                r = ops.get(o["x_tag"])
                if r is None or r["state"] != "authorized" or r["x"] or r["cls"] != o["x_dir"] or o["x_words"] != r["words"]:
                    return fail(c, f"an external request for tag {o['x_tag']} that is not an authorized operation without one (P3): {r and r['state']}")
                held = [sum(1 for q in xin if q[2] < q[1]), sum(1 for q in xout if q[2] < q[1])]
                tot = sum(held); me, other = held[o["x_dir"]], held[1 - o["x_dir"]]
                okm = (me < (CR // 2 if o["x_dir"] == 0 else CR - CR // 2)) if CRM == 0 else (tot < CR) if CRM == 1 else (tot + 1 + (1 if other == 0 else 0) <= CR)
                if not okm:
                    return fail(c, f"a credit granted against the mode's rule (P4): held {held}")
                r["x"] = 1; r["state"] = "data"; (xin if o["x_dir"] == 0 else xout).append([o["x_tag"], r["words"], 0]); cnt("external_requests")
            # data: refills (external -> L1)
            if o["xi_take"] != d["eg_take"] and o["eg_count"]:
                return fail(c, "the external stream is not taken as the L1 takes")
            if d["eg_take"]:
                if not wrq or not xin:
                    return fail(c, "words move to the L1 with no refill in its data phase")
                for i in range(d["eg_take"]):
                    q = next((q for q in xin if q[2] < q[1]), None); w = wrq[0]
                    if q is None or q[0] != w[0] or ((o["eg_data"] >> (8 * i)) & 255) != ((q[0] * 7 + q[2]) & 255):
                        return fail(c, "a refill's word is not the external service's word for that operation (P5)")
                    q[2] += 1; w[2] += 1
                    if w[2] == w[1]:
                        wrq.pop(0); acks.append([w[0], rng.randint(1, 4)]); ops[w[0]]["state"] = "moved"
            if d["xo_take"]:
                if o["ig_take"] != d["xo_take"]:
                    return fail(c, "the L1 stream is not taken as the external service takes")
                for i in range(d["xo_take"]):
                    q = next((q for q in xout if q[2] < q[1]), None); r_ = rdq[0] if rdq else None
                    if q is None or r_ is None or q[0] != r_[0] or ((o["xo_data"] >> (8 * i)) & 255) != (((ops[r_[0]]["addr"] + r_[2]) * 3 + 1) & 255):
                        return fail(c, "a drain's word is not the L1's word for that operation (P5)")
                    q[2] += 1; r_[2] += 1
                    if r_[2] == r_[1]:
                        rdq.pop(0); ops[r_[0]]["state"] = "moved"; ops[r_[0]]["exp"] = (OK, 0)
            elif o["ig_take"]:
                return fail(c, "the agent takes L1 words nobody takes from it")
            if d.get("k_valid"):
                t_ = acks.pop(0)[0]; ops[t_]["state"] = "acked"; ops[t_]["exp"] = (OK, 0)
            for a in acks:
                a[1] = max(0, a[1] - 1)
            for a in rc_wait:
                a[0] = max(0, a[0] - 1)
            # control
            if o["rc_valid"] and d["rc_ready"]:
                t_ = order[2][l1i[2]]; r = ops[t_]
                if r["kind"] not in (2, 3, 4, 5) or o["rc_op"] != r["kind"] - 2 or o["rc_ent"] != (r["tok"] & 7) or o["rc_gen"] != (r["tok"] >> RW) or (o["rc_lo"], o["rc_hi"], o["rc_wr"], o["rc_rdm"]) != (r["lo"], r["hi"], r["wr"], r["rdm"]):
                    return fail(c, "the control operation on the channel is not the oldest control operation (P6)")
                r["state"] = "rc"; cnt("control_operations")
                if rc_late:
                    rc_wait[-1][5] = t_
            if ans:
                t_ = order[2][l1i[2]]; r = ops[t_]
                if r["state"] != "rc":
                    return fail(c, "a control answer with no operation on the channel")
                r["state"] = "answered"; r["exp"] = (REF if ans[1] else OK, ans[2], ans[3], ans[4]); l1i[2] += 1
            if o["cfg_valid"]:
                t_ = order[2][l1i[2]]; r = ops[t_]
                if r["kind"] != 7 or (o["cfg_wlo"], o["cfg_whi"], o["cfg_manage"]) != (r["lo"], r["hi"], r["wr"] & 1):
                    return fail(c, "the configuration update is not the oldest control operation")
                r["state"] = "answered"; r["exp"] = (REF, 15) if d["cfg_err"] else (OK, 0); l1i[2] += 1; cnt("configurations")
            # ---- the flush handshake and the L1's reset: the PORT drops what it holds at once; the agent ends what is in flight when IT starts its abort (x_flush),
            # which for an L1 reset is a cycle or two after the port's side (it learns of the reset from the port)
            if o["fl_req"] and openp:
                openp = False; fl_cnt = 2; rdq.clear(); wrq.clear(); acks.clear(); rc_wait.clear()
            elif l1rst == 3 and openp:
                openp = False; fl_cnt = 0; rdq.clear(); wrq.clear(); acks.clear(); rc_wait.clear(); cnt("l1_resets"); rst_cyc = c
            if l1rst:
                l1rst -= 1
            aborted_now = bool(o["x_flush"]) and not xf_prev; xf_prev = bool(o["x_flush"])
            # a FLUSH operation at the head of the control class when the agent starts an abort is the abort's cause, or is served by it (an L1 reset in the same cycle)
            if aborted_now and l1i[2] < len(order[2]) and ops[order[2][l1i[2]]]["kind"] == 6 and ops[order[2][l1i[2]]]["state"] == "queued" and c != rst_cyc + 2:      # (an abort that starts two cycles after an L1 reset is the reset's)
                ops[order[2][l1i[2]]]["state"] = "flushing"; cnt("flushes")
            if aborted_now:
                for r in ops.values():
                    if r["state"] in ("authorized", "data") or (r["state"] == "moved" and r["cls"] == 0):
                        r["exp"] = (AB, 0); r["state"] = "aborted"; cnt("aborted")
                    elif r["state"] == "rc":
                        r["exp"] = (AB, 0); r["state"] = "aborted"; l1i[2] += 1; cnt("control_aborted")
                xin.clear(); xout.clear()
            grace = 4 if aborted_now else max(0, grace - 1)      # the agent learns of an L1 reset from the port, a cycle or two after the port's side has dropped everything
            if (o["o_crw"] + o["o_crr"] != held0 and not grace and not o["x_flush"]) or held0 > CR or o["o_crw"] + o["o_crr"] > CR:
                return fail(c, f"credits held {o['o_crw']} + {o['o_crr']}, external requests outstanding {held0} (P4)")
            if not openp:
                if fl_cnt:
                    fl_cnt -= 1
                elif not o["fl_req"] and l1rst == 0:
                    openp = True
            if not o["fl_req"] and l1i[2] < len(order[2]) and order[2][l1i[2]] in ops and ops[order[2][l1i[2]]]["state"] == "flushing":      # the agent's flush handshake is over: its FLUSH operation is done
                ops[order[2][l1i[2]]]["state"] = "answered"; ops[order[2][l1i[2]]]["exp"] = (OK, 0); l1i[2] += 1
            # ---- responses
            if o["r_valid"] and d["r_ready"]:
                r = ops.get(o["r_tag"])
                if r is None or r["exp"] is None:
                    return fail(c, f"a response for tag {o['r_tag']} that no finished operation has (P1): {r and r['state']}")
                if (o["r_status"], o["r_code"]) != tuple(r["exp"][:2]) and not (r["exp"][0] == OK and r["cls"] == 2 and o["r_status"] == OK) or (len(r["exp"]) == 4 and (o["r_state"], o["r_gen"]) != tuple(r["exp"][2:])):
                    return fail(c, f"response {o['r_status']} code {o['r_code']} for tag {o['r_tag']}, expected {r['exp']} (P2)")
                cls = r["cls"]; cnt(f"response_{('OK', 'ABORTED', 'REFUSED', 'DENIED')[o['r_status']]}")
                if r.get("again"):
                    cnt(f"retried_operation_ends_{('OK', 'ABORTED', 'REFUSED', 'DENIED')[o['r_status']]}")
                if cls < 2 and o["r_status"] >= 2 and len(retry) < 4 and r.get("again", 0) < 3:
                    retry.append({k: r[k] for k in ("kind", "addr", "words", "tok", "lo", "hi", "wr", "rdm")} | dict(again=r.get("again", 0) + 1))
                del ops[o["r_tag"]]; free_tags.insert(0, o["r_tag"]); n_resp += 1
        left = [r for r in ops.values()]
        if left or pend:
            return dict(ok=False, why=f"{len(left)} operations without a response at the end (P1): {[(r['kind'], r['state']) for r in left][:4]}")
    finally:
        proc.stdin.close(); proc.wait()
    return dict(ok=True, operations=n_ops, responses=n_resp, coverage=cov)


FW_, FR_ = 2, 2


def main():
    a = sys.argv[1:]
    seeds = int(a[a.index("--seeds") + 1]) if "--seeds" in a else 20
    cycles = int(a[a.index("--cycles") + 1]) if "--cycles" in a else 4000
    rows = []
    from concurrent.futures import ThreadPoolExecutor
    STAGE_F = "--f" in a      # stage f: both response stages (RSRR 0 the fixed order of stage e, 1 round robin) -> results/pe1_5f/agent_unit.json
    for RSRR in ((0, 1) if STAGE_F else (0,)):
      for CRM in (0, 1, 2):
        for CR, late in ((4, 0), (2, 2)):
            build(CR, CRM, 2, 2, 4, 4, RSRR=RSRR)
            with ThreadPoolExecutor(6) as ex:
                res = list(ex.map(lambda s_: one(s_, cycles, CR=CR, CRM=CRM, rc_late=late, RSRR=RSRR), range(seeds)))
            for s_, r in enumerate(res):
                rows.append(dict(response_stage=("fixed order", "round robin")[RSRR], credit_mode=("fixed", "shared", "shared with reserve")[CRM], credits=CR, control_answer_cycles_later=late, seed=s_, **r))
                if not r["ok"]:
                    print("FAIL", RSRR, CRM, CR, s_, r["why"])
    ok = sum(1 for r in rows if r["ok"]); cov = {}
    for r in rows:
        for k, v in r.pop("coverage", {}).items():
            cov[k] = cov.get(k, 0) + v
    out = os.path.join(ROOT, "results", "pe1_5f" if STAGE_F else "pe1_5e"); os.makedirs(out, exist_ok=True)
    json.dump(dict(evidence="RTL-SIMULATED: rtl/sys/sys_agent.v between a random software, L1 port and external service; the rules P1 to P7 of docs/72 section 1 checked in every cycle", runs=len(rows), passed=ok,
                   operations=sum(r.get("operations", 0) for r in rows), coverage=dict(sorted(cov.items())), rows=rows), open(os.path.join(out, "agent_unit.json"), "w"), indent=1)
    print(f"{ok} of {len(rows)} runs keep P1 to P7; {sum(r.get('operations', 0) for r in rows)} operations; {dict(sorted(cov.items()))}")
    return 0 if ok == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
