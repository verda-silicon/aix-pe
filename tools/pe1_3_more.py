"""PE-1.3: the steps of tools/pe1_3.py that are not experiment stages: formal, synth, regression, traces, versions, summary."""
import csv, gzip, json, os, shutil, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
RES = os.path.join(ROOT, "results", "pe1_3")
PY = sys.executable


def sh(*a, **k):
    return subprocess.run(list(a), cwd=ROOT, **k)


def formal(jobs=None, only=None):
    """the four groups of formal/pe1_3.py side by side (each is one solver process at a time), merged into results/pe1_3/formal/pe1_3.json.
    only: run these groups again and merge them with the results of the others that are still in build/pe1_3_formal (development aid)"""
    tmp = os.path.join(ROOT, "build", "pe1_3_formal")
    G = ("miter", "dmao", "rarb", "bugs")
    if not only:
        shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp, exist_ok=True)
    P_ = [subprocess.Popen([PY, "-u", "formal/pe1_3.py", "--only", g, "--out", tmp], cwd=ROOT, stdout=open(os.path.join(tmp, g + ".log"), "w"), stderr=subprocess.STDOUT) for g in (only or G)]
    rc = [p.wait() for p in P_]
    doc = dict(checks={}, seeded_bugs=[])
    for g in G:
        print(open(os.path.join(tmp, g + ".log")).read().rstrip())
        d = json.load(open(os.path.join(tmp, f"pe1_3_{g}.json")))
        rc.append(0 if d["all_as_expected"] else 1)
        doc["checks"].update(d["checks"]); doc["seeded_bugs"] += d["seeded_bugs"]
        doc.update({k: d[k] for k in ("tool", "solver", "meaning", "quick")})
    doc["all_as_expected"] = not any(rc)
    os.makedirs(os.path.join(RES, "formal"), exist_ok=True)
    json.dump(doc, open(os.path.join(RES, "formal", "pe1_3.json"), "w"), indent=1)
    return not any(rc)


def synth(jobs=None):
    return sh(PY, "synth/pe1_3.py").returncode == 0


def regression(jobs=6):
    """The historical suites (PE-0) on the unchanged default subsystem, both harnesses, monitors on, against the PE-0, PE-1.1 and PE-1.2 records;
    and the PE-1.2 experiments again: its unit bench, its CI subset of the reduced-scale points, its protocol scenarios."""
    out = os.path.join(RES, "regression")
    rc = sh(PY, "tools/reproduce.py", "suites", "baseline", "regress", "validate", "pe_point", "--jobs", str(jobs), "--out", out).returncode
    import pe1_1 as Q
    Q.OUT = RES
    rows, bad = Q.regression_table()      # against results/pe0/reproduction
    old = {(r["suite"], r["config_id"]): r for r in csv.DictReader(open(os.path.join(ROOT, "results", "pe1_2", "regression.csv")))}
    res = []
    for r in rows:
        o = old[(r["suite"], r["config_id"])]
        same = str(r["pe1_1_cycles_cpp"]) == o["pe1_2_cycles_cpp"] and str(r["pe1_1_cycles_sv"]) == o["pe1_2_cycles_sv"] and str(r["contract_monitor_violations"]) == o["contract_monitor_violations"] and \
            str(r["contract_monitor_transfers"]) == o["contract_monitor_transfers"]
        bad += not same
        d = {("pe1_3" + k[5:] if k.startswith("pe1_1") else k): v for k, v in r.items()}
        d.update(pe1_2_cycles_cpp=o["pe1_2_cycles_cpp"], identical_to_pe1_2=int(same))
        res.append(d)
    with open(os.path.join(RES, "regression.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(res[0]), lineterminator="\n"); w.writeheader(); w.writerows(res)
    print(f"regression: {len(res)} historical runs, {bad} not as PE-0 / PE-1.1 / PE-1.2")
    # the PE-1.2 experiments again (their own tools, their own committed records)
    tmp = os.path.join(ROOT, "build", "pe1_3_pe1_2_again")
    shutil.rmtree(tmp, ignore_errors=True)
    u = sh(PY, "tools/ingress_unit.py", capture_output=True, text=True)
    c = sh(PY, "tools/ingress_dse.py", "ci", "--out", tmp, capture_output=True, text=True)
    p = sh(PY, "tools/ingress_dse.py", "protocol", "--out", tmp, capture_output=True, text=True)
    prows = list(csv.DictReader(open(os.path.join(tmp, "protocol.csv")))) if os.path.exists(os.path.join(tmp, "protocol.csv")) else []
    prec = list(csv.DictReader(open(os.path.join(ROOT, "results", "pe1_2", "protocol.csv"))))
    doc = dict(evidence="RTL-SIMULATED again with the tools and records of PE-1.2", unit=u.stdout.strip().splitlines()[-1] if u.stdout.strip() else "", unit_ok=u.returncode == 0,
               reduced_ci_subset=c.stdout.strip().splitlines()[-1] if c.stdout.strip() else "", reduced_ci_ok=c.returncode == 0, protocol_runs=len(prows), protocol_rows_identical_to_record=sum(x == y for x, y in zip(prows, prec)),
               protocol_ok=p.returncode == 0 and len(prows) == len(prec) and all(x == y for x, y in zip(prows, prec)), historical_runs=len(res), historical_runs_not_as_recorded=bad)
    json.dump(doc, open(os.path.join(RES, "pe1_2_reproduction.json"), "w"), indent=1)
    print(json.dumps(doc))
    return rc == 0 and not bad and len(res) == 186 and doc["unit_ok"] and doc["reduced_ci_ok"] and doc["protocol_ok"] and historical_formal()


def historical_formal(jobs=None):
    """the formal sets of PE-1.1 and PE-1.2 again at the depth CI runs them (their seeded bugs are mutations of files this phase touched: rtl/dma/l0_ingress_lanes.v)"""
    p = os.path.join(RES, "pe1_2_reproduction.json")
    doc = json.load(open(p)) if os.path.exists(p) else {}
    for name, args in (("formal_pe1_1_quick", ["--quick"]), ("formal_pe1_2_quick", ["--set", "pe1_2", "--quick"])):
        out = os.path.join(ROOT, "build", "pe1_3_" + name)
        r = sh(PY, "formal/contracts.py", *args, "--out", out, capture_output=True, text=True)
        d = json.load(open(os.path.join(out, "contracts.json"))) if os.path.exists(os.path.join(out, "contracts.json")) else {}
        doc[name + "_ok"] = r.returncode == 0
        doc[name] = f"{sum(1 for c in d.get('checks', {}).values() if c.get('bmc') == 'PASS')} of {len(d.get('checks', {}))} checks pass, {sum(1 for b in d.get('seeded_bugs', []) if b.get('detected'))} of {len(d.get('seeded_bugs', []))} seeded bugs detected"
        print(name, doc[name])
    json.dump(doc, open(p, "w"), indent=1)
    return doc["formal_pe1_1_quick_ok"] and doc["formal_pe1_2_quick_ok"]


TRACES = [  # (name, base, hardware point, derive arguments, waveform, what it shows)
    ("concurrent_ingress_and_egress", "r8_fresh_post_b4", "R3 bound 16, ordered 16", {}, True, "transfers into L0 and read-outs to L1 at the same time, with the matrix and the vector client (double-buffered GEMM: operands refilled per tile, two result buffers)"),
    ("matrix_starved_by_dma_reads", "r16_b4_w3", "R3 bound 16, ordered 16", dict(opts=dict(rpd=0, rpm=2, rpgc=1, rpgi=3)), False, "the read levels turned round (read-out first, matrix last): the operand reader waits for the banks the read-out uses"),
    ("recovery_with_the_candidate_policy", "r16_b4_w3", "R3 bound 16, ordered 16", {}, False, "the same workload with the candidate levels (matrix first, read-out behind, bound 16)"),
    ("credit_exhaustion_and_recovery", "r8_fresh_post_b4", "R3 bound 16, ordered 8", dict(l1=dict(l1eon=3, l1eper=11)), True, "a response store of 8 words and a destination that takes words 3 of 11 cycles: issue stops for lack of free slots and resumes"),
    ("double_buffered_gemm_release_by_source", "r8_fresh_post_b4", "R3 bound 16, ordered 16", dict(release="source"), False, "a result buffer is given back to the matrix when its last read was granted, before the data are committed in L1"),
    ("long_destination_stall", "r16_b8_w3", "R3 bound 16, ordered 16", dict(l1=dict(l1eon=3, l1eper=11, l1estall_at=150, l1estall_len=400)), False, "a destination stall of 400 cycles: the stream waits, tiles whose result buffer is not read out yet wait, nothing is lost"),
    ("tagged_issue_under_bank_conflicts", "r8_irregular_red_b4", "R3 bound 16, tagged 16", {}, False, "tagged issue with the reorder buffer on irregular tiles"),
    ("target_64x64_concurrent", "t64_fresh_post2_b8", "R3 bound 16, ordered 16", {}, False, "the candidate at target scale: 64x64, eight banks, 64-byte words, both directions"),
]


def dma_timeline(bcy, etx, title):
    """Perfetto (Chrome trace) JSON of the read-out path from the harness's per-cycle file and descriptor file: one cycle = one microsecond"""
    ev = [dict(ph="M", pid=1, name="process_name", args=dict(name=title))]
    tracks = {}

    def tid(n):
        if n not in tracks:
            tracks[n] = len(tracks) + 1
            ev.append(dict(ph="M", pid=1, tid=tracks[n], name="thread_name", args=dict(name=n)))
        return tracks[n]
    for r in csv.DictReader(open(etx)):
        g = lambda k: int(r[k])
        if g("accepted_cycle") < 0:
            continue
        for name, a, b in (("read-out descriptor: accepted .. completed", "accepted_cycle", "completion_cycle"), ("reads of L0: first grant .. source released", "first_grant_cycle", "source_released_cycle"),
                           ("egress link: first .. last word", "first_link_cycle", "last_link_cycle"), ("L1: last word sent .. last commit", "last_link_cycle", "last_commit_cycle")):
            if g(a) >= 0 and g(b) >= g(a):
                ev.append(dict(ph="X", pid=1, tid=tid(name), ts=g(a), dur=max(1, g(b) - g(a)), name=f"descriptor {r['id']} ({r['words']} words)", args={k: r[k] for k in r}))
    cols = dict(stored="response store: words stored", reserved="response store: slots reserved", egress_count="egress stream: words presented", egress_take="egress stream: words taken", link_in_take="ingress link: words taken",
                committed="L1: words committed", reader_stall="matrix operand reader waits for L0", dma_in_busy="DMA into L0 busy", dma_out_busy="DMA read-out busy", engine_busy="matrix engine busy")
    last = {}
    for r in csv.DictReader(open(bcy)):
        c = int(r["cycle"])
        for k, n in cols.items():
            v = int(r[k])
            if last.get(k) != v:
                ev.append(dict(ph="C", pid=1, ts=c, name=n, args=dict(value=v))); last[k] = v
        w = bin(int(r["rd_lane_valid"]) & ~int(r["rd_lane_grant"])).count("1")
        if last.get("w") != w:
            ev.append(dict(ph="C", pid=1, ts=c, name="read-out lanes waiting for a bank", args=dict(value=w))); last["w"] = w
        f = int(r["flags"]) & 1
        if last.get("cw") != f:
            ev.append(dict(ph="C", pid=1, ts=c, name="issue waits for a free slot (credit)", args=dict(value=f))); last["cw"] = f
    return dict(traceEvents=ev, displayTimeUnit="ns", metadata=dict(note="one simulated cycle = 1 us on the time axis; RTL-SIMULATED (C++ harness); the L1 side is the behavioural model"))


def traces(jobs=None):
    import experiment as EX, pe1_3_dse as D, pe_run as P, workload as WL
    out = os.path.join(RES, "traces")
    idx = []
    for name, base, hp, kw, waves, what in TRACES:
        k = dict(kw); hw = dict(D.HPOINTS[hp], **k.pop("hw", {}))
        wp = D.derive(base, "trace_" + name, hw=hw, **k)
        e = EX.run(name, wp, out=out, waves=waves, pe1_1=True)
        raw = os.path.join(P.BUILD, "experiment", name)
        r = D.run(wp, outdir=os.path.join(D.WORK, "trace_run", name))
        d = os.path.join(out, name)
        json.dump(dict(evidence="RTL-SIMULATED (C++ harness); L1 side: behavioural model", what=what, statistics=r["bd"]), open(os.path.join(d, "bidir.json"), "w"), indent=0)
        shutil.copy(os.path.join(raw, "cpp.etx"), os.path.join(d, "egress_descriptors.csv"))
        with open(os.path.join(raw, "cpp.bcy"), "rb") as f, gzip.open(os.path.join(d, "bidir_cycles.csv.gz"), "wb") as g:
            g.write(f.read())
        json.dump(dma_timeline(os.path.join(raw, "cpp.bcy"), os.path.join(raw, "cpp.etx"), f"{name}: {what}"), open(os.path.join(d, "perfetto_dma.json"), "w"), separators=(",", ":"))
        c, b = r["cnt"], r["bd"]
        idx.append(dict(experiment=name, what=what, base=base, hardware=hp, options=json.dumps(kw, sort_keys=True), waveform=waves, passed=r["passed"] and e["passed"], cycles=r["cycles"], total_cycles=r["total_cycles"],
                        matrix_wait_l0_cycles=c.get("wait_l0_cycles_p0", 0) + c.get("wait_l0_cycles_p1", 0), read_matrix_wait_max=b.get("read_matrix_wait_max"), read_dma_out_wait_max=b.get("read_dma_out_wait_max"),
                        credit_wait_cycles=b.get("dma_out_credit_wait_cycles"), egress_backpressure_cycles=b.get("egress_backpressure_cycles"), tile_wait_read_out_cycles=b.get("tile_wait_read_out_p0", 0) + b.get("tile_wait_read_out_p1", 0),
                        load_compute_store_cycles=b.get("load_compute_store_cycles"), workload_sha256=WL.digest(WL.load(wp))[:16]))
        print(name, r["cycles"], r["total_cycles"], idx[-1]["passed"], flush=True)
    json.dump(idx, open(os.path.join(out, "index.json"), "w"), indent=1)
    w = os.path.join(RES, "protocol")      # one waveform of the protocol pair: a reset in the middle of both transfers
    sh(PY, "tools/bidir.py", "reset_during_transfers", "--only-cpp", "--waves", "reset_during_transfers", "--out", os.path.join(ROOT, "build", "pe1_3_waves"), capture_output=True, text=True)
    if os.path.exists(os.path.join(ROOT, "build", "pe1_3_waves", "reset_during_transfers.fst")):
        shutil.copy(os.path.join(ROOT, "build", "pe1_3_waves", "reset_during_transfers.fst"), os.path.join(out, "protocol_reset_during_transfers.fst"))
    return all(i["passed"] for i in idx)


def versions(jobs=None):
    """the unit bench, the protocol pair and the CI subset of the reduced-scale stage under Verilator 5.020 (the CI version) in the container of
    tools/docker, against the committed results of the development version. Without Docker: recorded as not verified."""
    out = os.path.join(RES, "verilator_5_020.json")
    img = "aix-pe-verilator-5.020"
    if subprocess.run(["docker", "image", "inspect", img], capture_output=True).returncode:
        json.dump(dict(verified=False, reason="no Docker image " + img), open(out, "w"), indent=1)
        print("versions: no container image; not verified")
        return True
    r = subprocess.run(["docker", "run", "--rm", "-v", f"{ROOT}:/w", "-w", "/w", "-e", "PE_BUILD=/tmp/b", "-e", "PE_COMMITTED_BASES=1", "-e", "PE_NO_GIT=1", img, "sh", "-c", "verilator --version && python3 tools/pe1_3.py quick --jobs 4 2>&1"], capture_output=True, text=True)
    L = r.stdout.strip().splitlines()
    doc = dict(verified=r.returncode == 0, verilator=L[0] if L else "", output=L[1:][-12:], note="tools/pe1_3.py quick: the unit bench against the cycle model, the protocol pair with its logs compared with the committed record, the interconnect equivalence, "
               "and a subset of the reduced-scale stage with its cycle counts compared with the committed record")
    json.dump(doc, open(out, "w"), indent=1)
    print(json.dumps(doc)[:600])
    return doc["verified"]


def summary(jobs=None):
    import pe1_3_report as RP
    return RP.write() == 0
