#!/usr/bin/env python3
"""PE-1.4 closure: representative raw artifacts (package E6; section 20 of the plan; scope amendment SA-4 of docs/38: representative, not exhaustive).

    python3 tools/pe1_4c_artifacts.py      -> results/pe1_4_closure/artifacts/

  traces/<run>/   the raw transaction and event files of sim/cpp/pe_sim --profile for four representative runs of Group E: DMA-IN descriptors (dtx), read-out
                  descriptors (etx), result rows (wtx), operand beats (txn, gz), tile and DMA events (ev, gz), the read-out path per cycle (bcy, gz), and a
                  timeline in the Chrome trace format that ui.perfetto.dev opens (one cycle = one microsecond): tiles, DMA-IN descriptors, read-outs
  waves/          one FST waveform of a protocol scenario on the closed path: a reset of the PE with transfers in flight and the flush handshake of its L1 port
The runs are run again here (the stage tables keep counters, not traces); each must pass and give the cycle count of its row.
"""
import csv, gzip, json, os, shutil, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
import pe_run as P, pe1_4c_dse as E  # noqa: E402

OUT = os.path.join(ROOT, "results", "pe1_4_closure", "artifacts")
RUNS = [("e1t", lambda x: x["base"] == "t64_m16_fresh" and x["experiment"] == "physical_width" and x.get("width") == "256/256", "GEMM at 64 x 64 on the reference, 256 / 256 bytes per cycle"),
        ("e1t", lambda x: x["base"] == "cx64_result_heavy" and x["experiment"] == "physical_width" and x.get("width") == "256/64", "result-heavy at 64 x 64 with a DMA-OUT link built for 64 bytes per cycle: the read-out is the limit"),
        ("e2t", lambda x: x["base"] == "kx64_stream" and x.get("capacity") == "512 KiB" and "16,384" in x.get("external", "") and x["hardware"] == E.REF, "capacity pressure: 512 KiB of L1, the external interface available half of every 16,384 cycles"),
        ("e4h", lambda x: x["base"] == "hx64_split_fresh" and x["experiment"] == "held_out_with_system_port_traffic" and x["hardware"] == E.C1RW, "a held-out SPLIT workload on single-port banks with traffic on the second port")]
WAVE = "pe_reset_l1_survives_at_23"


def timeline(d):
    rd = lambda n: list(csv.DictReader(open(os.path.join(d, n)))) if os.path.exists(os.path.join(d, n)) else []
    ev = []
    X = lambda name, tid, a, b, args=None: ev.append(dict(name=name, ph="X", pid=1, tid=tid, ts=int(a), dur=max(1, int(b) - int(a)), args=args or {}))
    T = {}
    for r in rd("cpp.ev"):
        t = int(r["tile"])
        if t >= 0:
            T.setdefault(t, [10 ** 9, -1]); T[t][0] = min(T[t][0], int(r["cycle"])); T[t][1] = max(T[t][1], int(r["cycle"]))
    for t, (a, b) in sorted(T.items()):
        X(f"tile {t}", 1, a, b)
    for r in rd("cpp.dtx"):
        X(f"DMA-IN {r['id']} ({r['operand']}{r['block_id']}, {r['words']} words)", 2, r["descriptor_cycle"], r["done_cycle"], dict(eligible=r["eligible_cycle"], first_word=r["first_word_cycle"]))
    for r in rd("cpp.etx"):
        X(f"read-out {r['id']} ({r['words']} words)", 3, r["accepted_cycle"], r["completion_cycle"], dict(eligible=r["eligible_cycle"], first_link=r["first_link_cycle"], last_commit=r["last_commit_cycle"]))
    meta = [dict(name="thread_name", ph="M", pid=1, tid=i, args=dict(name=n)) for i, n in ((1, "tiles (first event to last event)"), (2, "DMA-IN descriptors (accepted to done)"), (3, "read-out descriptors (accepted to completion)"))]
    return dict(displayTimeUnit="ns", traceEvents=meta + ev, otherData=dict(note="one cycle = one microsecond; from the raw files beside this one (sim/cpp/pe_sim --profile)"))


def main():
    os.makedirs(OUT, exist_ok=True)
    idx = []
    for st, pick, what in RUNS:
        rows = {r["id"]: r for r in csv.DictReader(open(os.path.join(E.RES, f"e_{st}.csv")))}
        x = [y for y in E.experiments(st) if pick(y)][0]
        wp = os.path.join(E.WORK, "workloads", x["id"] + ".json")
        d = os.path.join(OUT, "traces", x["id"]); shutil.rmtree(d, ignore_errors=True)
        r = P.run_cpp(wp, d, profile=6)
        tot = [int(l.split()[2]) for l in r["stdout"].splitlines() if l.startswith("BD total_cycles ")]
        same = bool(r["ok"] and tot and str(tot[0]) == rows[x["id"]]["total_cycles"])
        json.dump(timeline(d), open(os.path.join(d, "timeline.json"), "w"))
        for f in sorted(os.listdir(d)):
            p = os.path.join(d, f)
            if f in ("cpp.cx", "cpp.cyc", "cpp.l0final", "cpp.l1final", "workload.json"):      # the widest per-cycle dump and the memory images are not kept (the images are checked by the stage)
                os.remove(p)
            elif f in ("cpp.txn", "cpp.ev", "cpp.bcy", "cpp.gtx") and os.path.getsize(p) > 20000:
                with open(p, "rb") as a, gzip.GzipFile(p + ".gz", "wb", mtime=0) as b:
                    b.write(a.read())
                os.remove(p)
        idx.append(dict(run=x["id"], stage=st, what=what, passed=bool(r["ok"]), total_cycles=tot[0] if tot else None, same_cycles_as_the_stage_table=same, files=sorted(os.listdir(d))))
        print(x["id"], "ok" if same else "DIFFERENT", tot)
    # the waveform: the protocol bench of the closed path with tracing
    wd = os.path.join(P.BUILD, "pe1_4c_waves")
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "pe1_4c_protocol.py"), WAVE, "--quick", "--only-cpp", "--waves", WAVE, "--out", wd], capture_output=True, text=True)
    fst = [os.path.join(dp, f) for dp, _, fs in os.walk(wd) for f in fs if f.endswith(".fst")]
    wv = None
    if fst:
        os.makedirs(os.path.join(OUT, "waves"), exist_ok=True)
        wv = os.path.join(OUT, "waves", WAVE + ".fst"); shutil.copyfile(fst[0], wv)
    print("waveform", wv, os.path.getsize(wv) if wv else r.stdout[-300:] + r.stderr[-300:])
    json.dump(dict(note="representative raw artifacts of the PE-1.4 closure (tools/pe1_4c_artifacts.py); not exhaustive (docs/38 scope amendment SA-4)", traces=idx,
                   waveform=dict(scenario=WAVE, file=os.path.relpath(wv, OUT) if wv else None, bytes=os.path.getsize(wv) if wv else None, bench="sim/cpp/v3_sim.cpp (closed-path protocol bench), first quick hardware point",
                                 what="a reset of the PE while descriptors of both directions are in flight; the L1 keeps running; the link controller flushes the port and reopens it; committed words stay")),
              open(os.path.join(OUT, "index.json"), "w"), indent=1)
    return 0 if all(i["same_cycles_as_the_stage_table"] for i in idx) and wv else 1


if __name__ == "__main__":
    sys.exit(main())
