#!/usr/bin/env python3
"""PE-2 P3 (docs/106): the PE-2 cycle model pe2-m0 against the RTL runs of the pinned subsystem; K-block workloads; the bounded model DSE.

    python3 tools/pe2_model.py val D|H        the model's reference mode on every run of a block: cycles and counters (docs/106 section 5)  -> val_<block>.csv / .json

Reference mode = Model V2 at the workload's scale (asserted equal to model/cycle/sched_v2.py on every run). MODEL results; nothing here runs RTL.
"""
import csv, json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
RES = os.path.join(ROOT, "results", "pe2")


def kl():
    import pe1_5b as B
    return B.KL


def ext_of(name):
    import pe1_5c as C
    return C.EXT[name]


def pct(a, b):
    return (a - b) / b * 100.0 if b else 0.0


def val_one(x, KL):
    import workload as WL
    from model.pe2 import cycle as P2
    from model.cycle import sched_v2 as V2
    r = x["result"]; w = WL.load(r["workload"])
    assert WL.digest(w)[:16] == x["sha"], x["id"]
    hw, opt, e = w["hardware"], x["opt"], ext_of(x["ext"])
    m = P2.run(w, hw, opt, e, KL)
    v2 = V2.cycles(WL.load(r["workload"]), hw, opt, e, KL)
    m0 = P2.run(WL.load(r["workload"]), hw, opt, e, KL, sys_start=0)
    assert m0["total_cycles"] == v2["total_cycles"] and m0["wait_by_class"] == v2["wait_by_class"], (x["id"], "pe2-m0 without its start-up constant is not V2")
    l1s, cnt, bd = r["l1s"], r["cnt"], r["bd"]; ml = m["l1"]; rc = r["cycles"]
    g = lambda d, k: d.get(k) or 0
    row = dict(id=x["id"], block=x["block"], scale=x["scale"], klass=x["klass"], setting=x["setting"], base=x["base"], l1_depth=x["depth"], passed=r["passed"], rtl_cycles=rc, model_cycles=m["total_cycles"],
               error_pct=round(pct(m["total_cycles"], rc), 3), v2_cycles=v2["total_cycles"], v2_error_pct=round(pct(v2["total_cycles"], rc), 3), model_finished=m["finished"], scope="; ".join(m["scope"]),
               # traffic: expected EQUAL
               rtl_dma_in_words=g(l1s, "p0_read_words"), model_dma_in_words=m["dma_in_words"], rtl_dma_out_words=g(l1s, "p0_write_words"), model_dma_out_words=m["dma_out_words"],
               rtl_ext_refilled=g(l1s, "p1_write_words"), model_ext_refilled=m["ext_words_refilled"], rtl_ext_drained=g(l1s, "p1_read_words"), model_ext_drained=m["ext_words_drained"],
               rtl_bank_reads=g(l1s, "bank_reads"), model_bank_reads=ml["bank_reads"], rtl_bank_writes=g(l1s, "bank_writes"), model_bank_writes=ml["bank_writes"],
               # stall causes
               rtl_wait_operand=g(cnt, "wait_dma_cycles_p0") + g(cnt, "wait_dma_cycles_p1"), model_wait_operand=m["sequencer_wait_operand"],
               rtl_wait_read_out=g(bd, "tile_wait_read_out_p0") + g(bd, "tile_wait_read_out_p1"), model_wait_read_out=m["sequencer_wait_read_out"],
               model_utilisation=round(m["matrix_utilisation"] or 0, 5), rtl_utilisation=round((m["useful_macs"] / (m["useful_macs"] / (m["matrix_utilisation"] * m["total_cycles"]) * rc)) if m["matrix_utilisation"] else 0, 5),
               model_binding_wait=max(m["wait_by_class"], key=m["wait_by_class"].get) if m["matrix_wait_cycles"] else "none")
    for p in (0, 1):      # queue occupancy and L1 waits, per port
        for rk, mk in (("read_outstanding_max", "read_outstanding_max"), ("write_outstanding_max", "write_outstanding_max"), ("read_store_max", "read_store_max"), ("write_fifo_max", "receive_fifo_max"),
                       ("read_bank_wait_cycles", "read_bank_wait"), ("write_bank_wait_cycles", "write_bank_wait"), ("read_window_wait_cycles", "read_window_wait"), ("write_fifo_full_cycles", "write_fifo_full")):
            row[f"rtl_p{p}_{mk}"] = l1s.get(f"p{p}_{rk}"); row[f"model_p{p}_{mk}"] = ml[mk][p] if p < len(ml[mk]) else None
    row["traffic_equal"] = all(row[f"rtl_{k}"] == row[f"model_{k}"] for k in ("dma_in_words", "dma_out_words", "ext_refilled", "ext_drained", "bank_reads", "bank_writes"))
    row["wait_operand_diff_pct_of_cycles"] = round((row["model_wait_operand"] - row["rtl_wait_operand"]) / rc * 100, 2); row["wait_read_out_diff_pct_of_cycles"] = round((row["model_wait_read_out"] - row["rtl_wait_read_out"]) / rc * 100, 2)
    return row


def val(which):
    from model.pe2 import cycle as P2
    man = json.load(open(os.path.join(RES, f"manifest_{which}.json"))); KL = kl(); rows = []
    for x in man["rows"]:
        p = os.path.join(RES, "raw", x["id"] + ".json")
        if os.path.exists(p):
            rows.append(val_one(json.load(open(p)), KL))
    w = csv.DictWriter(open(os.path.join(RES, f"val_{which}.csv"), "w", newline=""), fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    S = {}
    for s in sorted({r["scale"] for r in rows}):
        rr = [r for r in rows if r["scale"] == s]; e = [abs(r["error_pct"]) for r in rr]
        S[s] = dict(runs=len(rr), mean_abs_error_pct=round(sum(e) / len(e), 3), worst_abs_error_pct=max(e), runs_above_10=sum(1 for v in e if v > 10), per_run_threshold_met=all(v <= 10 for v in e), per_scale_threshold_met=sum(e) / len(e) <= 3,
                    traffic_equal_runs=sum(1 for r in rr if r["traffic_equal"]), wait_operand_within_5_points=sum(1 for r in rr if abs(r["wait_operand_diff_pct_of_cycles"]) <= 5), wait_read_out_within_5_points=sum(1 for r in rr if abs(r["wait_read_out_diff_pct_of_cycles"]) <= 5),
                    rtl_checks_failed=[r["id"] for r in rr if not r["passed"]])
    json.dump(dict(what=f"pe2-m0 reference mode against the RTL runs of block {which}; thresholds of docs/105 item 4: per run at most 10 %, per scale mean at most 3 %, no pooling", model_version=P2.VERSION,
                   manifest_model_version=man.get("model_version_to_be_evaluated"), runs=len(rows), by_scale=S), open(os.path.join(RES, f"val_{which}.json"), "w"), indent=1)
    for s, v in S.items():
        print(which, s, v)
    for r in rows:
        print(f"  {r['id']:52s} rtl {r['rtl_cycles']:7d} model {r['model_cycles']:7d} {r['error_pct']:+7.2f} %  traffic {'=' if r['traffic_equal'] else 'DIFF'}  {r['scope'][:40]}")
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "val":
        sys.exit(val(a[1]))
    import pe2_dse
    sys.exit(pe2_dse.main(a))
