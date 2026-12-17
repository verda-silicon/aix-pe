#!/usr/bin/env python3
"""PE-2 final targeted formal activity (docs/170 item 2; preregistration and results docs/171). Solver checks and structural checks only: no simulation, no synthesis, no functional RTL change.

    python3 tools/pe2_fc.py list                    the preregistered plan -> results/pe2_fc/plan.json
    python3 tools/pe2_fc.py elab [name ...]         elaboration only (Yosys; NO solver, nothing ledgered)
    python3 tools/pe2_fc.py formal name [...]       the named solver checks, each once, ledgered (results/pe2_fc/ledger.jsonl)
    python3 tools/pe2_fc.py struct name [...]       the named structural checks (Yosys elaboration + tools/pe2_fc_struct.py; no solver), each once, ledgered at cost 0

Budget: 3,600 solver-seconds, at most 900 s per check; a timed-out check is never run again; a name is never run twice. The depth-20 bounded check and the whole-engine miters are not in the plan.
CANDIDATE ENGINE PARAMETERS (spec/pe1_5/candidate_configuration.yaml): NC = 2, NCB = 1, CARB = 1, operand write side AW = KMAX, NAW = 1, NBW = 2; TW = 8; product size R = C = 64, KMAX = 128."""
import hashlib, json, os, re, subprocess, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__)]
import vinfra as V
import pe2_pd as PD

STAGE = "pe2_fc"; BUDGET = dict(formal=3600); MAXT = 900
SNAPR = PD.SNAPR; F = "formal/pe2_fc/"; FP = "formal/pe2_pd/"; BUILD = os.path.join(ROOT, "build", STAGE); INST = PD.INST
CAND = dict(NC=2, NCB=1, CARB=1, NBW=2, TW=8)
PROV = dict(PD.PROV, a_terms="the engine job-length invariant (docs/163 8.2; here jlc_*) under k <= KMAX at acceptance: at most 128 terms between two `first` (S2_B56: at most 32,768, a candidate product length)")
CTRL = PD.CTRL
SIZES = {"4x4k4": (4, 4, 4), "8x8k128": (8, 8, 128), "16x16k128": (16, 16, 128), "64x64k128": (64, 64, 128)}


def eng(r, c, k):
    lg = lambda x: (x - 1).bit_length() + 1; return dict(R=r, C=c, KMAX=k, RW=lg(r), CW=lg(c), KW=lg(k))


def plan():
    P = []
    def f(name, top, srcs, mode, depth, timeout, a, u, c, prov, defines=(), params=None, want=None, group=""):
        P.append(dict(name=name, top=top, sources=srcs, params=params or {}, defines=list(defines), mode=mode, depth=depth, timeout=timeout, expect=dict(asserts=a, assumes=u, covers=c), provenance=prov,
                      post_prep=["flatten", "opt_clean -purge"], group=group, **({"want": want} if want else {})))
    # ---- CELLRST: the accepted cell proofs with the reset FREE after the first cycle (the Stage 2 harness with one assumption changed)
    pc = {"a_reset": "harness: reset in the first cycle and again at ANY time", "a_terms": PROV["a_terms"]}; cr = [F + "cell_eq_rst.sv", SNAPR + "mx_cell.v"]
    f("cellrst_base", "cell_eq_rst", cr, "bmc", 6, 120, 5, 2, 3, pc, group="CELLRST"); f("cellrst_ind", "cell_eq_rst", cr, "induction", 2, 300, 5, 2, 3, pc, group="CELLRST")
    f("cellrst_cover", "cell_eq_rst", cr, "cover", 6, 120, 5, 2, 3, pc, group="CELLRST"); f("cellrst_canary", "cell_eq_rst", cr, "bmc", 6, 120, 6, 2, 3, pc, ["S2_CANARY"], want="FAIL", group="CELLRST")
    f("b56rst_base", "cell_eq_rst", cr, "bmc", 6, 120, 2, 2, 2, pc, ["S2_B56"], group="CELLRST"); f("b56rst_ind", "cell_eq_rst", cr, "induction", 2, 600, 2, 2, 2, pc, ["S2_B56"], group="CELLRST")
    # ---- S1C / JLC: the Stage 1 interface assertions and the job-length invariant at the CANDIDATE engine parameters, at four sizes
    src = [F + "fc_top.sv", INST, FP + "stubs.sv"]; pv = PD.PROV
    def s1(tag, depth, tb, ti):
        p = dict(eng(*SIZES[tag]), **CAND)
        f(f"s1c_base_{tag}", "fc_top", src, "bmc", depth, tb, 36, 3, 3, pv, ["PD_S1"], p, group="S1C"); f(f"s1c_ind_{tag}", "fc_top", src, "induction", 2, ti, 36, 3, 3, pv, ["PD_S1"], p, group="S1C")
        f(f"s1c_ind_rst_{tag}", "fc_top", src, "induction", 2, ti, 36, 3, 3, pv, ["PD_S1", "PD_RST_FREE"], p, group="S1C")
    def jl(tag, depth, tb, ti, rst=True):
        r, c, k = SIZES[tag]; a = 2 * r * c + 2 * r + r * (c - 1) + (r - 1) + 5; p = dict(eng(r, c, k), **CAND)
        f(f"jlc_base_{tag}", "fc_top", src, "bmc", depth, tb, a, 3, 2, pv, ["PD_JL"], p, group="JLC"); f(f"jlc_ind_{tag}", "fc_top", src, "induction", 2, ti, a, 3, 2, pv, ["PD_JL"], p, group="JLC")
        if rst:
            f(f"jlc_ind_rst_{tag}", "fc_top", src, "induction", 2, ti, a, 3, 2, pv, ["PD_JL", "PD_RST_FREE"], p, group="JLC")
    s1("4x4k4", 10, 120, 120); p4 = dict(eng(4, 4, 4), **CAND)
    f("s1c_cover_4x4k4", "fc_top", src, "cover", 14, 120, 36, 3, 3, pv, ["PD_S1"], p4, group="S1C"); f("s1c_canary_4x4k4", "fc_top", src, "bmc", 14, 120, 37, 3, 3, pv, ["PD_S1", "PD_CANARY"], p4, want="FAIL", group="S1C")
    jl("4x4k4", 8, 120, 120); s1("8x8k128", 6, 300, 300); s1("16x16k128", 4, 300, 600); jl("16x16k128", 4, 300, 600)
    s1("64x64k128", 3, 600, 900)                                    # the product size
    jl("64x64k128", 3, 600, 900, rst=False)                         # attempted LAST and only if the remaining budget covers its limits (the ledger refuses otherwise)
    assert max(p["timeout"] for p in P) <= MAXT
    return P


STRUCT = {}
for _t in SIZES:
    STRUCT[f"ref_{_t}"] = dict(kind="ref", size=_t); STRUCT[f"idnc_{_t}"] = dict(kind="idnc", size=_t); STRUCT[f"xc_{_t}"] = dict(kind="xc", size=_t)
STRUCT["ghost_4x4k4"] = dict(kind="ghost", size="4x4k4")
for _t in SIZES:                                                    # amendment FC-A1 (docs/171 section 6a): XC with the accumulator leaves recognized under the name the tool gives them
    STRUCT[f"xc2_{_t}"] = dict(kind="xc2", size=_t)
GHOST = r"^dut\.pd_(cnt|wp|rp|rc|qt|qm|seen_full|seen_done)(\[|$)"
LABELS = ["g_onehot", "g_bound0", "g_bound1", "g_tag0", "g_tag1", "g_last0", "g_last1", "g_busy0", "g_busy1", "g_quiet0", "g_quiet1", "g_ready1", "g_done0", "g_done1", "g_mode", "g_reset"]


def ys(script, timeout=3000):
    r = subprocess.run(["yosys", "-q", "-p", script], capture_output=True, text=True, cwd=ROOT, timeout=timeout)
    if r.returncode:
        raise V.InfraError((r.stdout + r.stderr)[-1200:])


def js(work, tag, reads, top, params, pre="opt_clean -purge", defs=""):
    import pe2_fc_struct as S
    o = os.path.join(work, tag + ".json"); par = f"chparam {' '.join(f'-set {a} {b}' for a, b in params.items())} {top}\n" if params else ""
    ys(f"read_verilog -formal -sv {defs} {' '.join(reads)}\n{par}hierarchy -top {top}\nproc\nflatten\n{pre}\nwrite_json {o}\n")
    return S.load(o)


def struct(names):
    import pe2_fc_struct as S
    led = V.Ledger(STAGE, BUDGET); done = {e["name"] for e in led.lines() if e["event"] == "planned"}; PD.instrumented()
    brief = lambda c: dict(roots=len(c["roots"]), state_elements=c["state_elements"], free_unnamed=c["free_unnamed"], problems=c["problems"][:5], signature=hashlib.sha256(json.dumps([c["roots"], c["state"]], sort_keys=True).encode()).hexdigest())
    for name in names:
        s = STRUCT[name]
        if name in done:
            print(name, "already executed"); continue
        r, c, k = SIZES[s["size"]]; p = dict(eng(r, c, k), **CAND); work = os.path.join(BUILD, "struct", name); os.makedirs(work, exist_ok=True)
        real = [SNAPR + "mx_stream.v", SNAPR + "mx_cell.v", SNAPR + "win2f32.v"]; absd = [SNAPR + "mx_stream.v", FP + "stubs.sv"]
        m = V.manifest(STAGE, "struct__" + name, [os.path.join(ROOT, x) for x in real + [FP + "stubs.sv", F + "stubs_leaf.sv", F + "ctl_top_c.sv", "tools/pe2_fc_struct.py"]], dict(s, params=p), f"python3 tools/pe2_fc.py struct {name}")
        rid = led.plan("formal", m["key"], 0, dict(name=name, manifest=m["name"], mode="structural", depth=0)); t0 = time.time()
        try:
            if s["kind"] == "ref":                               # CONCRETE engine (real cell and converter) against the control abstraction: the same control closure
                a, _ = S.closure(js(work, "concrete", [F + "ctl_top_c.sv"] + real, "ctl_top_c", dict(p, W=48)), root_outputs=CTRL); b, _ = S.closure(js(work, "abstract", [F + "ctl_top_c.sv"] + absd, "ctl_top_c", dict(p, W=48)), root_outputs=CTRL)
                a56, _ = S.closure(js(work, "concrete56", [F + "ctl_top_c.sv"] + real, "ctl_top_c", dict(p, W=56)), root_outputs=CTRL)
                same, diff = S.same(a, b); same56, diff56 = S.same(a, a56)
                ok = same and same56 and a["state_elements"] > 20 and len(a["roots"]) == len(CTRL) and a["free_unnamed"] == 0 == b["free_unnamed"]
                out = dict(concrete_w48=brief(a), abstraction_w48=brief(b), concrete_w56=brief(a56), concrete_equals_abstraction=same, concrete_w48_equals_concrete_w56=same56, differences=(diff + diff56)[:10])
            elif s["kind"] == "idnc":                            # control identity W = 48 / W = 56 on the abstraction at the candidate parameters
                a, _ = S.closure(js(work, "ctl_48", [F + "ctl_top_c.sv"] + absd, "ctl_top_c", dict(p, W=48)), root_outputs=CTRL); b, _ = S.closure(js(work, "ctl_56", [F + "ctl_top_c.sv"] + absd, "ctl_top_c", dict(p, W=56)), root_outputs=CTRL)
                same, diff = S.same(a, b); ok = same and a["state_elements"] > 20 and len(a["roots"]) == len(CTRL) and a["free_unnamed"] == 0; out = dict(w48=brief(a), w56=brief(b), identical=same, differences=diff[:10])
            elif s["kind"] in ("xc", "xc2"):                     # interconnect identity including the read-out selection
                x2 = s["kind"] == "xc2"                           # FC-A1: a cell's accumulator output is named by its smallest public alias, the engine's array `acc_w[<row * C + column>][<bit>]`
                pat = r"^acc_w\[\d+\]\[(\d+)\]$" if x2 else r"u_cell\.acc_l\[(\d+)\]"; gen = lambda n: (lambda mm: n[:mm.start(1)] + "*" + n[mm.end(1):] if mm else n)(re.search(pat, n)); res = {}
                sinks = [r"\.u_cell\.(a_s|b_s|v_s|f_s|en_s|rst_s)$", r"\.u_conv\.(ebase_s|fl_s)$"]
                for w in (48, 56):
                    mod = js(work, f"x_{w}", [SNAPR + "mx_stream.v", F + "stubs_leaf.sv"], "mx_stream", dict(p, W=w, PART=1), pre="opt_clean")
                    cl, N = S.closure(mod, root_outputs=CTRL + ["out_data", "out1_data"], root_nets=sinks, relabel=gen)
                    N0 = S.Net(mod); cols = {}; bad = []
                    for nm, bits in sorted(N0.nets(r"g_conv\[\d+\]\.u_conv\.acc_s$").items()):
                        j = int(re.search(r"g_conv\[(\d+)\]", nm).group(1)); okb, d = S.bit_uniform(N0, bits, pat)
                        if x2:
                            fl = sorted(int(re.match(r"acc_w\[(\d+)\]", lf[1]).group(1)) for lf in N0.leaves(bits[0]) if lf[0] == "free" and lf[1].startswith("acc_w[")); rows = [i // c for i in fl]; colset = {i % c for i in fl}
                            for rr in range(r):                   # the name really is that cell's output: the bit of `acc_w[rr * c + j]` is the bit of the leaf net of cell (rr, j)
                                if mod["netnames"][f"acc_w[{rr * c + j}]"]["bits"] != mod["netnames"][f"g_row[{rr}].g_col[{j}].u_cell.acc_l"]["bits"]:
                                    rows = ["alias mismatch"]
                        else:
                            lv = {lf[1] for lf in N0.leaves(bits[0]) if lf[0] == "free" and "acc_l" in lf[1]}; rows = sorted(int(re.search(r"g_row\[(\d+)\]", x).group(1)) for x in lv); colset = {int(re.search(r"g_col\[(\d+)\]", x).group(1)) for x in lv}
                        if not (okb and len(bits) == w and rows == list(range(r)) and colset == {j}):
                            bad.append((j, d, rows[:4], sorted(colset)[:4]))
                        cols[j] = d["generic_signature"]
                    ncell = len(N0.nets(r"\.u_cell\.a_s$")); nconv = len(cols)
                    res[w] = dict(closure=cl, cols=cols, bad=bad, cells=ncell, converters=nconv, problems=cl["problems"] + N0.problems)
                same, diff = S.same(res[48]["closure"], res[56]["closure"])
                ok = same and not res[48]["bad"] and not res[56]["bad"] and res[48]["cols"] == res[56]["cols"] and res[48]["cells"] == r * c == res[56]["cells"] and res[48]["converters"] == c == res[56]["converters"] and not res[48]["problems"] and not res[56]["problems"]
                out = dict(interconnect_identical=same, differences=diff[:10], readout_bit_uniform_and_from_the_right_cells=dict(w48=not res[48]["bad"], w56=not res[56]["bad"], failures=(res[48]["bad"] + res[56]["bad"])[:3]),
                           readout_per_bit_function_identical_at_both_widths=res[48]["cols"] == res[56]["cols"], cells=res[48]["cells"], converters=res[48]["converters"], w48=brief(res[48]["closure"]), w56=brief(res[56]["closure"]))
            else:                                                # the restated ghost bookkeeping and the sixteen conditions inside the instrumented copy against the Stage 1 harness
                mod = js(work, "ghost", ["formal/pe2_s1/mxs_fv.sv", INST, FP + "stubs.sv"], "mxs_fv", {}, pre="opt_clean", defs="-DPD_S1")
                rel = lambda n: re.sub(r"^dut\.pd_", "", n) if re.search(GHOST, n) else n
                N = S.Net(mod, rel); names = {}
                for cn, cc in mod["cells"].items():
                    if S.is_ff(cc["type"]):
                        for b in cc["connections"]["Q"]:
                            if isinstance(b, int) and b in N.pub:
                                N.signature(b)
                st = N.close(); N0 = S.Net(mod); inner = sorted({re.sub(r"^dut\.pd_", "", v) for v in N0.pub.values() if re.search(GHOST, v)}); outer = {v for v in N0.pub.values() if not v.startswith("dut.")}
                missing = [x for x in inner if x not in outer]; clash = [x for x in N.problems if "two different state elements" in x]
                cond = {}
                for lab in LABELS:
                    ch, ci = mod["cells"].get(lab), mod["cells"].get("dut." + lab)
                    cond[lab] = None if not (ch and ci) else [N.signature(x) for x in ch["connections"]["A"]] == [N.signature(x) for x in ci["connections"]["A"]]
                ok = not missing and not clash and len(inner) > 30 and all(v is True for v in cond.values())
                out = dict(ghost_register_bits_compared=len(inner), ghost_bits_without_a_harness_counterpart=missing[:5], ghost_registers_that_differ=clash[:5], assertion_conditions_identical=cond, other_problems=[x for x in N.problems if x not in clash][:5])
        except Exception as e:
            led.result(rid, m["key"], "ERROR", 0, dict(name=name, error=f"{type(e).__name__}: {e}"[-700:], seconds=round(time.time() - t0, 1))); print(name, "ERROR", str(e)[-500:], flush=True); continue
        led.result(rid, m["key"], "ESTABLISHED" if ok else "NOT ESTABLISHED", 0, dict(name=name, solver_status="structural (Yosys elaboration; signatures; no solver)", seconds=round(time.time() - t0, 1), **out)); print(name, "ESTABLISHED" if ok else "NOT ESTABLISHED", json.dumps(out)[:700], flush=True)


def formal(names):
    led = V.Ledger(STAGE, BUDGET); done = {e["name"] for e in led.lines() if e["event"] == "planned"}; PD.instrumented(); P = {p["name"]: p for p in plan()}
    for n in names:
        if n in done:
            print(n, "already executed"); continue
        try:
            r = V.formal_check(led, {k: v for k, v in P[n].items() if k != "group"})
        except V.InfraError as e:
            print(n, "NOT RUN:", str(e)[-200:], flush=True); continue
        print(n, r["outcome"], r.get("seconds"), (r.get("findings") or r.get("asserts_failed") or r.get("covers_unreached") or (r.get("error") or "")[-600:] or ""), flush=True)


def elab(names):
    PD.instrumented()
    for p in plan():
        if names and p["name"] not in names:
            continue
        try:
            el, _ = V.elaborate(p, os.path.join(BUILD, "elab", p["name"])); print(p["name"], {k: len(v) for k, v in el.items()}, "expected", p["expect"], V.audit(p, el) or "audit ok", flush=True)
        except V.InfraError as e:
            print(p["name"], "ELABORATION ERROR", str(e)[-700:])


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "list":
        os.makedirs(os.path.join(ROOT, "results", STAGE), exist_ok=True); P = plan()
        json.dump(dict(stage=STAGE, budget=BUDGET, max_timeout=MAXT, candidate_engine_parameters=CAND, sizes=SIZES, formal=[{k: p[k] for k in ("name", "group", "top", "sources", "defines", "params", "mode", "depth", "timeout", "expect")} | ({"want": p["want"]} if "want" in p else {}) for p in P],
                       structural=STRUCT), open(os.path.join(ROOT, "results", STAGE, "plan.json"), "w"), indent=1)
        print(len(P), "solver checks, limits sum", sum(p["timeout"] for p in P), "s;", len(STRUCT), "structural checks")
    else:
        {"elab": elab, "formal": formal, "struct": struct}[a[0]](a[1:])
