#!/usr/bin/env python3
"""docs/78_pe1_5f_results.md, generated from results/pe1_5f/ (PE-1.5 stage f; decisions docs/76, plan docs/77).

    python3 tools/pe1_5f_report.py [--check]

Every number is read from a result file; the analysis is in docs/fragments/78_*.md. Also writes results/pe1_5f/formal/revisions.json (which files, by hash, and
which commit each formal record ran on).
"""
import csv, json, math, os, re, subprocess, sys, importlib.util

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__)]
import pe1_5d_report as D  # noqa: E402
RES = os.path.join(ROOT, "results", "pe1_5f")
J = lambda *n: json.load(open(os.path.join(RES, *n))) if os.path.exists(os.path.join(RES, *n)) else None
CSV = lambda *n: list(csv.DictReader(open(os.path.join(ROOT, "results", *n)))) if os.path.exists(os.path.join(ROOT, "results", *n)) else []
gm = lambda v: math.exp(sum(math.log(a) for a in v) / len(v)) if v else float("nan")
table = D.table
I = lambda r, k: int(r.get(k) or 0)
LINES = [("boundary", "registered-boundary formal", 8, ("rb", "rbbugs")), ("progress", "agent forward-progress formal", 6, ("prog",)),
         ("regression", "candidate RTL regression", 6, ("reg", "own", "cfg", "guardb", "engb", "dmain", "pathcfg", "ownpath", "ownl1", "bugs", "ctl", "hint", "agent", "ebugs")), ("contingency", "contingency", 4, ("decomp",))]
GNAME = dict(rb="the registered request boundary", rbbugs="seeded bugs of the boundary", prog="the agent's progress lemmas and stall covers", decomp="decomposition attempt for the stage-d timeouts (the L1 alone)",
             reg="registered interfaces of PE-1.5d.1", own="the region table", cfg="validated configuration", guardb="read-out guard, variant B", engb="read-out engine, variant B", dmain="DMA-IN controller",
             pathcfg="DMA-OUT path with validated configuration", ownpath="DMA-OUT path under ownership", ownl1="the table with the two-port L1, bound 12", bugs="seeded bugs of stages d and d.1", ctl="the control arbiter's bound",
             hint="the two-port composition with arbitration levels free", agent="the agent's conservation and bounded progress", ebugs="seeded bugs of stage e")
SHA = lambda p: subprocess.run(["git", "hash-object", p], cwd=ROOT, capture_output=True, text=True).stdout.strip()


STAGE_COMMIT = "95d27bb"      # the final commit of stage f: its records are compared with ITS files


def sha_at(f):
    import hashlib
    return hashlib.sha256(subprocess.run(["git", "show", f"{STAGE_COMMIT}:{f}"], cwd=ROOT, capture_output=True).stdout).hexdigest()[:16]


def checks():
    sys.argv, keep = ["x", "--list"], sys.argv
    sp = importlib.util.spec_from_file_location("d", os.path.join(ROOT, "formal", "pe1_5d.py")); m = importlib.util.module_from_spec(sp)
    import io, contextlib
    with contextlib.redirect_stdout(io.StringIO()):
        sp.loader.exec_module(m); m.load_checks()
    sys.argv = keep
    return {c["name"]: c["group"] for c in m.A.CHECKS}, m.A


def build():
    grp, A = checks()
    F = {}
    for g in GNAME:
        F[g] = J("formal", g + ".json") or J("formal", f"partial_{g}_{g}.json")
    led = [json.loads(l) for l in open(os.path.join(RES, "formal", "ledger.jsonl")) if l.strip()]
    line_of = {g: ln for ln, _, _, gs in LINES for g in gs}
    for e in led:      # a development run of a check that was later renamed or dropped: its line by its name
        if e["check"] not in grp:
            grp[e["check"]] = "prog" if e["check"].startswith("prog_") else "rb" if e["check"].startswith(("rb_", "bug_rb")) else "decomp" if e["check"].startswith("decomp") else "reg"
    man, unit, prot, sbb, syn, synd, synx = J("run_manifest.json"), J("agent_unit.json"), J("protocol", "protocol.json"), J("protocol", "seeded_bugs_boundary.json"), J("synthesis.json"), J("synthesis_depth.json"), J("synthesis_exploratory_rb_pr.json")
    X4, X6, X6B, X7, X8, X9, M, OFF = CSV("pe1_5f", "xf4.csv"), CSV("pe1_5f", "xf6.csv"), CSV("pe1_5f", "xf6b.csv"), CSV("pe1_5f", "xf7.csv"), CSV("pe1_5f", "xf8.csv"), CSV("pe1_5f", "xf9.csv"), CSV("pe1_5f", "model.csv"), J("off.json")
    # ---- revisions
    rev = {}
    for g, d in F.items():
        if d:
            files = {}
            for r in d["rows"]:
                files.update(r.get("files", {}))
            cur = {f: sha_at(f) for f in files}      # the files of the stage's final commit (later stages change some of them)
            rev[g] = dict(budget_line=line_of[g], started=d.get("started"), ended=d.get("ended"), files=files, files_equal_to_the_working_tree=all(files[f] == cur[f] for f in files),
                          files_changed_since=[f for f in files if files[f] != cur[f]])
    json.dump(dict(note="for every recorded formal group of stage f: the source files it read, by content hash (sha256, as formal/pe1_5a.py records them), and whether they equal the files of the commit this report is generated on",
                   groups=rev), open(os.path.join(RES, "formal", "revisions.json"), "w"), indent=1)
    L = []; A_ = L.append
    A_("# 78. PE-1.5 stage f: results. Registered request boundary, system-port saturation, denial and retry, agent forward progress, model at long latency, formal ledger")
    A_("")
    A_("Generated by `tools/pe1_5f_report.py` from `results/pe1_5f/`; analysis in `docs/fragments/78_*.md`. Decisions: docs/76. Plan, thresholds and budgets, recorded before execution: docs/77 and `results/pe1_5f/run_manifest.json`. "
       "Review document: docs/79. Nothing is frozen; no PASS is declared.")
    A_("")
    A_("<!-- FRAGMENT SUMMARY -->")
    A_("")
    A_("## 1. The registered request boundary (XF4; docs/60 section 19)")
    A_("")
    if syn and synd:
        by, byd = {r["name"]: r for r in syn["rows"]}, {r["name"]: r for r in synd["rows"]}
        A_("**Structure, two proxies kept apart, neither of them timing.** (a) " + syn["evidence"] + ". (b) " + synd["evidence"] + ". The acceptance logic of two ports, 8 entries (`synth/tops/l1_port_own.v`):")
        A_("")
        rows = []
        for n, lab in (("port_off", "mechanisms off (the guards of the tag)"), ("port_r8_comb", "combinational reference"), ("port_r8_rc", "registered control (the provisional baseline)"), ("port_r8_rb", "registered boundary, combinational control"),
                       ("port_r8_rc_rb", "registered control + registered boundary"), ("port_cfgv_rb", "validated configuration + boundary, no table")):
            a, b = by[n], byd[n]; da, db = a["depth_by_path"], b["depth_by_path"]; g = lambda d, k: d.get(k, "none")
            rows.append([lab, a["flip_flops"], f"{a['logic_nand2_equivalents']:,}", f"{b['two_input_functions']:,}", f"{g(da, 'request -> registers')} / {g(db, 'request -> registers')}", f"{g(da, 'request -> request_answer')} / {g(db, 'request -> request_answer')}",
                         f"{g(da, 'registers -> registers')} / {g(db, 'registers -> registers')}", f"{g(da, 'registers -> request_answer')} / {g(db, 'registers -> request_answer')}", f"{g(da, 'request -> client_ready')} / {g(db, 'request -> client_ready')}",
                         f"{g(da, 'request -> control_answer')} / {g(db, 'request -> control_answer')}", f"{a['depth_nand2_levels']} / {b['depth_two_input_levels']}"])
        A_(table(["configuration", "flip-flops", "logic, NAND2 eq. (a)", "two-input functions (b)", "request -> registers (a) / (b)", "request -> answer", "registers -> registers", "registers -> answer", "request -> client's ready", "request -> control answer", "LONGEST path group"], rows))
        A_("")
        A_("Sensitivity, proxy (b): longest path group / request -> registers / registers -> registers / flip-flops:")
        A_("")
        rows = []
        for lab, k in (("2 entries, 2 ports", "port_r2_{}"), ("8 entries, 2 ports", "port_r8_{}"), ("16 entries, 2 ports", "port_r16_{}"), ("8 entries, 1 port", "port_r8_p1_{}"), ("8 entries, 4 ports", "port_r8_p4_{}")):
            row = [lab]
            for m in ("rc", "rc_rb"):
                r = byd[k.format(m)]; d = r["depth_by_path"]; row.append(f"{r['depth_two_input_levels']} / {d.get('request -> registers')} / {d.get('registers -> registers')} / {r['flip_flops']:,}")
            rows.append(row)
        A_(table(["table and ports", "registered control (baseline)", "registered control + boundary"], rows))
        A_("")
        if synx:
            r = synx["result"]; A_(f"**Exploratory, NOT implemented and NOT verified** (`synthesis_exploratory_rb_pr.json`): the boundary with the registered table verdict of PE-1.5d.1 behind it (two cycles per request): longest path group "
                                   f"{r['depth_two_input_levels']} levels, registers -> registers {r['depth_by_path'].get('registers -> registers')}, {r['flip_flops']:,} flip-flops, proxy (b). No gain over the boundary alone.")
            A_("")
    if X4:
        P1 = {r["id"]: r for r in CSV("pe1_5d1", "perf.csv")}; P0 = {r["id"]: r for r in CSV("pe1_5d", "perf.csv")}
        A_(f"**Workload runs (XF4)**: {len(X4)} listed, {sum(1 for r in X4 if r['run'] == 'run')} run, **{sum(1 for r in X4 if str(r['passed']) == 'True')} pass**. Total cycles of `registered control + boundary` against the recorded rows of the baseline (`results/pe1_5d1/perf.csv`) and of the combinational reference (`results/pe1_5d/perf.csv`), not run again:")
        A_("")
        rows = []
        for part, ext, lab in (("A", "256 steady", "6 workloads, steady interface"), ("A", "256, half of every 4,096", "6 workloads, gated interface"), ("H", "256 steady", "2 short held-out workloads")):
            v, d, v0 = [], [], []
            for r in X4:
                if r["part"] == part and r["external"] == ext:
                    a, b, c = int(r["cycles"]), int(P1[r["reference_rc"]]["cycles"]), int(P0[r["reference_rc"].replace("__own_rc", "__own")]["cycles"]); v.append(a / b); d.append(a - b); v0.append(a / c)
            rows.append([lab, f"{(gm(v) - 1) * 100:+.3f} % ({min(d):+d} to {max(d):+d} cycles)", f"{(gm(v0) - 1) * 100:+.3f} %"])
        A_(table(["group", "against the baseline (registered control)", "against the combinational reference"], rows))
        A_("")
    if prot:
        A_(f"**Protocol scenarios in two benches** (`tools/pe1_5d_protocol.py --f`): {prot['runs']} runs ({len(prot['points'])} hardware points: 2 x the modes `rb` and `rc_rb`; {len({r['scenario'] for r in prot['rows']})} scenarios), **{prot['passed']} pass**, "
           f"C++ and SystemVerilog logs identical in {sum(1 for r in prot['rows'] if r['cpp_equals_sv'])}; {sum(len(r['expectations']) for r in prot['rows'])} expectations, {sum(len(r['failed']) for r in prot['rows'])} not met.")
        A_("")
    if sbb:
        A_(f"**Seeded bugs of the boundary in simulation**: {sbb['bugs']} seeded, {sbb['detected']} detected:")
        A_("")
        A_(table(["seeded bug", "directed scenario", "detected in simulation"], [[r["what"], f"`{r['directed_scenario']}`" if r["directed_scenario"] else "none", "yes" if r["scenarios_that_fail"] else "**NO**"] for r in sbb["rows"]]))
        A_("")
    A_("<!-- FRAGMENT BOUNDARY -->")
    A_("")
    A_("## 2. System-port saturation (XF6, XF6B; AC-70)")
    A_("")
    for name, rows, head in (("XF6", X6, "the list of docs/77; single-port banks; lane-level wait monitor"), ("XF6B", X6B, "ADDITIONAL, recorded with its reason before its runs: the channel-level wait monitor (the level at which the arbiters' bounds are stated)")):
        if rows:
            A_(f"**{name}** ({head}; {sum(1 for r in rows if str(r['passed']) == 'True')} of {len(rows)} pass):")
            A_("")
            A_(table(["workload", "system traffic and bank policy", "total cycles", "cycles a lane of the PE / of the system port asks", "longest wait of one LANE request: PE read, write; system read, write", "longest wait of a CHANNEL at a bank: PE read, write; system read, write",
                      "lane grants PE / system", "scratch words written / read", "PE: bank-wait cycles per request", "matrix wait for operands"],
                     [[f"`{r['base']}`", r["config"], f"{I(r, 'cycles'):,}", f"{I(r, 'p0_lane_asking_cycles'):,} / {I(r, 'p1_lane_asking_cycles'):,}",
                       f"{I(r, 'p0_read_lane_wait_max')}, {I(r, 'p0_write_lane_wait_max')}; {I(r, 'p1_read_lane_wait_max')}, {I(r, 'p1_write_lane_wait_max')}",
                       (f"{I(r, 'p0_read_channel_wait_max')}, {I(r, 'p0_write_channel_wait_max')}; {I(r, 'p1_read_channel_wait_max')}, {I(r, 'p1_write_channel_wait_max')}" if "p0_read_channel_wait_max" in r else "not measured in this list"),
                       f"{I(r, 'p0_lane_grants'):,} / {I(r, 'p1_lane_grants'):,}", f"{I(r, 'sat_words_written'):,} / {I(r, 'sat_words_read'):,}",
                       f"{(I(r, 'p0_read_bank_wait_cycles') + I(r, 'p0_write_bank_wait_cycles')) / max(1, I(r, 'p0_read_requests') + I(r, 'p0_write_requests')):.1f}", f"{I(r, 'wait_dma'):,}"] for r in rows]))
            A_("")
    A_("<!-- FRAGMENT SATURATION -->")
    A_("")
    A_("## 3. DENIED and retry at workload level through the agent (XF7)")
    A_("")
    if X7:
        A_(f"{len(X7)} listed, **{sum(1 for r in X7 if str(r['passed']) == 'True')} pass**.")
        A_("")
        A_(table(["workload", "conditions, software", "total cycles", "DENIED responses", "operations denied at least once", "of them ended OK", "retries given", "external requests", "data operations ended OK", "cycles a response waited for a place in the response queue"],
                 [[f"`{r['base']}`", r["config"], f"{I(r, 'cycles'):,}", I(r, "sa_denied"), I(r, "sa_denied_operations"), I(r, "sa_denied_then_ok"), I(r, "sa_retries"), I(r, "sa_external_requests"), I(r, "sa_data_operations_ok"), I(r, "sa_wait_response_place_cycles")] for r in X7]))
        A_("")
    A_("<!-- FRAGMENT DENIAL -->")
    A_("")
    A_("## 4. The agent's forward progress")
    A_("")
    if unit:
        by = {}
        for r in unit["rows"]:
            by.setdefault(r["response_stage"], []).append(r)
        A_(f"**Unit bench in both response stages** (`tools/agent_unit.py --f`): **{unit['passed']} of {unit['runs']} runs keep the rules P1 to P7** (" + "; ".join(f"{k}: {sum(1 for r in v if r['ok'])} of {len(v)}" for k, v in by.items()) + f"); {unit['operations']:,} operations.")
        A_("")
    if X9:
        e5 = {(r["base"], r["config"]): r for r in CSV("pe1_5e", "xe5.csv")}
        A_("**The candidate agent on workloads (XF9, ADDITIONAL, recorded before its runs)**: " + "; ".join(f"`{r['base']}` {I(r, 'cycles'):,} cycles (fixed order, XE5: {I(e5[(r['base'], 'base')], 'cycles'):,}), {'pass' if str(r['passed']) == 'True' else 'FAIL'}" for r in X9) + ".")
        A_("")
    A_("<!-- FRAGMENT PROGRESS -->")
    A_("")
    A_("## 5. The scheduling model at long external latency (XF8; docs/77 section 4)")
    A_("")
    if M:
        A_("`tools/pe1_5f.py model`. The frozen model with the extension of stage e (unchanged, nothing refitted), and a DIAGNOSTIC variant that is NOT adopted (`model/cycle/sched_e.py`, class `_Overlapped`: the latency of each of the next `in flight` operations "
           "of a direction starts when its own dependencies hold; nothing fitted). RTL rows: XE5 of stage e (2 in flight) and XF8 (4 and 8 in flight).")
        A_("")
        A_(table(["workload", "configuration", "external latency", "in flight per direction", "RTL cycles", "frozen model: error", "diagnostic variant: error", "validated domain of the frozen model", "RTL: cycles waiting for a credit", "RTL: operation waited at a full queue", "RTL: external requests waiting out the latency", "RTL: matrix wait for operands"],
                 [[f"`{r['base']}`", r["config"], r["external_latency"], r["in_flight_per_direction"], f"{I(r, 'rtl_cycles'):,}", f"{float(r['model_error']) * 100:+.1f} %", f"{float(r['diagnostic_error']) * 100:+.1f} %", "in" if r["validated_domain"] == "in" else "**OUT**",
                   f"{I(r, 'rtl_wait_credit_cycles'):,}", f"{I(r, 'rtl_queue_full_cycles'):,}", f"{I(r, 'rtl_external_latency_wait_cycles'):,}", f"{I(r, 'rtl_matrix_wait_dma'):,}"] for r in M]))
        A_("")
        for dom, lab in (("in", "IN the validated domain (latency up to 64 cycles)"), ("OUT", "OUT of the validated domain (latency 256)")):
            v = [abs(float(r["model_error"])) for r in M if r["validated_domain"] == dom]; d = [abs(float(r["diagnostic_error"])) for r in M if r["validated_domain"] == dom]
            A_(f"- {lab}, {len(v)} runs: frozen model mean {sum(v) / len(v) * 100:.2f} %, largest {max(v) * 100:.1f} %; diagnostic variant mean {sum(d) / len(d) * 100:.2f} %, largest {max(d) * 100:.1f} %.")
        A_("")
    A_("<!-- FRAGMENT MODEL -->")
    A_("")
    A_("## 6. Formal: ledger by budget line, results, source revisions")
    A_("")
    rows = []; tot = 0.0
    for ln, lab, hours, gs in LINES:
        es = [e for e in led if line_of.get(grp.get(e["check"])) == ln]; sec = sum(e["seconds"] for e in es); tot += sec
        rows.append([lab, f"{hours} h", f"{sec / 3600:.2f} h", len([e for e in es if not e.get('dev')]), len([e for e in es if e.get('dev')]), sum(1 for e in es if e["result"] == "TIMEOUT"), ", ".join(f"`{g}`" for g in gs)])
    un = [e for e in led if grp.get(e["check"]) not in line_of]
    rows.append(["**total**", "24 h", f"**{tot / 3600:.2f} h**", len([e for e in led if not e.get('dev')]), len([e for e in led if e.get('dev')]), sum(1 for e in led if e["result"] == "TIMEOUT"), f"{len(un)} ledger lines of checks in no line" if un else ""])
    A_("Separate ledger `results/pe1_5f/formal/ledger.jsonl`; a solver-hour is the sum of the checks' seconds. Largest single check: " + f"{max(e['seconds'] for e in led):.0f} s of 3,600.")
    A_("")
    A_(table(["budget line (docs/76)", "budget", "used", "recorded solver invocations", "development invocations", "timeouts", "groups"], rows))
    A_("")
    A_("**Exact sources of every record** (`results/pe1_5f/formal/revisions.json`; each row of each group's JSON carries the hash of every file it read):")
    A_("")
    A_(table(["group", "what", "budget line", "run", "checks", "as planned", "files it read equal the files of this commit"], [[f"`{g}`", GNAME[g], rev[g]["budget_line"], f"{rev[g]['started']} to {rev[g]['ended']}", len(F[g]["rows"]), sum(1 for r in F[g]["rows"] if r["as_planned"]),
             "yes" if rev[g]["files_equal_to_the_working_tree"] else "**NO**: " + ", ".join(rev[g]["files_changed_since"])] for g in GNAME if F[g]]))
    A_("")
    allr = [r for g in GNAME if F[g] for r in F[g]["rows"]]; cls = {}
    for r in allr:
        k = r["result_class"].split(" (")[0]; cls[k] = cls.get(k, 0) + 1
    A_(f"**{len(allr)} checks recorded, {sum(1 for r in allr if r['as_planned'])} as planned.** By class: " + "; ".join(f"{k} {v}" for k, v in sorted(cls.items())) + ".")
    A_("")
    A_("Not as planned, each reported as it is:")
    A_("")
    A_(table(["check", "group", "result", "note"], [[f"`{r['name']}`", g, r["result_class"], (r["what"][:230] + " ...") if len(r["what"]) > 230 else r["what"]] for g in GNAME if F[g] for r in F[g]["rows"] if not r["as_planned"]]))
    A_("")
    D_F = D.FORMAL_GROUPS; D.FORMAL_GROUPS = [(g, GNAME[g]) for g in GNAME]
    for g in ("rb", "prog", "decomp"):
        if F[g]:
            A_(D.formal_table(F, g)); A_("")
    D.FORMAL_GROUPS = D_F
    if F["rbbugs"]:
        A_("**Seeded bugs of the boundary, formally:**")
        A_("")
        A_(table(["seeded bug", "result", "refuted in step"], [[r["what"].split(": ", 1)[1] if ": " in r["what"] else r["what"], r["result_class"], r.get("failed_in_step", "")] for r in F["rbbugs"]["rows"]]))
        A_("")
    A_("**Regression of the earlier groups on the candidate RTL** (each a recorded run of the whole group; the checks' tables are those of docs/67, docs/71 and docs/74 and are not repeated):")
    A_("")
    A_(table(["group", "what", "checks", "as planned", "INDUCTIVE", "BOUNDED", "EXPECTED COUNTEREXAMPLE", "other", "seconds"], [[f"`{g}`", GNAME[g], len(F[g]["rows"]), sum(1 for r in F[g]["rows"] if r["as_planned"]),
             sum(1 for r in F[g]["rows"] if r["result_class"].startswith("INDUCTIVE")), sum(1 for r in F[g]["rows"] if r["result_class"].startswith("BOUNDED")), sum(1 for r in F[g]["rows"] if r["result_class"].startswith("EXPECTED")),
             sum(1 for r in F[g]["rows"] if not r["result_class"].startswith(("INDUCTIVE", "BOUNDED", "EXPECTED"))), f"{sum(r['seconds'] for r in F[g]['rows']):.0f}"] for g in LINES[2][3] if F[g]]))
    A_("")
    A_("<!-- FRAGMENT FORMAL -->")
    A_("")
    if OFF:
        A_("**The mechanisms off on the candidate RTL**: " + "; ".join(f"{s}: {v['identical_records']} of {v['listed']} records identical to stage b" for s, v in OFF["sets"].items()) + f"; differences: {len(OFF['differences'])}.")
        A_("")
    if man:
        n = sum(len(v) for v in man["lists"].values()); dv = len(man.get("development_runs_outside_the_lists", []))
        A_(f"**Workload runs against the cap of 60:** {n} listed (" + ", ".join(f"{k} {len(v)}" for k, v in man["lists"].items()) + f") + {dv} development runs outside the lists = **{n + dv}**.")
        A_("")
    A_("## 7. Reproduction")
    A_("")
    A_("```\npython3 tools/pe1_5d_protocol.py --f ; python3 tools/pe1_5d_protocol.py bugs --f      # the boundary's scenarios and seeded bugs -> results/pe1_5f/protocol/\npython3 synth/pe1_5d.py --f ; python3 synth/pe1_5d.py --f --depth                     # structure, two proxies\n"
       "python3 tools/pe1_5f.py manifest ; python3 tools/pe1_5f.py run XF4|XF6|XF6B|XF7|XF8|XF9 ; python3 tools/pe1_5f.py model\npython3 tools/agent_unit.py --f\nPE_OFF_OUT=$PWD/results/pe1_5f python3 tools/pe1_5d.py off\n"
       "PE_FORMAL_OUT=$PWD/results/pe1_5f/formal python3 formal/pe1_5d.py --group GROUP      # rb rbbugs prog decomp, and the regression groups\npython3 tools/pe1_5f_report.py [--check]\n```")
    A_("")
    txt = "\n".join(L)

    def frag(m):
        f = os.path.join(ROOT, "docs", "fragments", f"78_{m.group(1).lower()}.md")
        return open(f).read().strip() if os.path.exists(f) else f"*(no fragment {os.path.basename(f)})*"
    return re.sub(r"<!-- FRAGMENT (\w+) -->", frag, txt) + "\n"


if __name__ == "__main__":
    t = build(); p = os.path.join(ROOT, "docs", "78_pe1_5f_results.md")
    if "--check" in sys.argv:
        ok = os.path.exists(p) and open(p).read() == t
        print("docs/78:", "up to date" if ok else "DIFFERS from the results"); sys.exit(0 if ok else 1)
    open(p, "w").write(t); print("docs/78 written,", len(t.splitlines()), "lines")
