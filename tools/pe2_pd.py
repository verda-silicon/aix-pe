#!/usr/bin/env python3
"""PE-2 proof decomposition (docs/161 item 2; preregistration and results docs/163). Formal and structural checks only: no simulation, no synthesis, no functional RTL change.

    python3 tools/pe2_pd.py list                    the preregistered plan -> results/pe2_pd/plan.json
    python3 tools/pe2_pd.py elab [name ...]         elaboration only (Yosys; NO solver, nothing ledgered): property counts of each check
    python3 tools/pe2_pd.py formal name [...]       the named solver checks, each once, ledgered (results/pe2_pd/ledger.jsonl)
    python3 tools/pe2_pd.py struct name [...]       the named structural checks (Yosys elaboration and selection; no solver), each once, ledgered at cost 0

Budget: 7,200 solver-seconds in all, at most 1,800 s per check; a timed-out check is never run again; a check name is never run twice.
The engine source is the pinned rtl/matrix/mx_stream.v of the snapshot build/pin_pe1_5 (tag pe1_5-conditional-closure), either unmodified, or as a GENERATED COPY with one
inserted line that includes formal/pe2_pd/mx_stream_inst.vh (ghost registers and properties only) before `endmodule`."""
import hashlib, json, os, re, subprocess, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__)]
import vinfra as V

STAGE = "pe2_pd"; BUDGET = dict(formal=7200); MAXT = 1800
SNAPR = "build/pin_pe1_5/rtl/matrix/"; F = "formal/pe2_pd/"; BUILD = os.path.join(ROOT, "build", STAGE)
INST = "build/pe2_pd/src/mx_stream.v"
PROV = {"a_reset": "harness: reset in the first cycle (PD_RST_FREE: and again at any time)",
        "a_shape0": "ENVIRONMENT, not enforced by the engine: the job contract at acceptance, 1 <= m <= R (FULL) or R/2 (SPLIT), 1 <= k <= KMAX, 1 <= n <= C (E-1 of docs/132)", "a_shape1": "the same for partition 1"}
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()


def instrumented():
    """the generated copy: the pinned text with ONE inserted line before the final `endmodule`"""
    src = open(os.path.join(ROOT, SNAPR, "mx_stream.v")).read(); i = src.rindex("endmodule"); assert src.count("endmodule") == 1
    out = src[:i] + '`include "formal/pe2_pd/mx_stream_inst.vh"\n' + src[i:]
    p = os.path.join(ROOT, INST); os.makedirs(os.path.dirname(p), exist_ok=True)
    if not os.path.exists(p) or open(p).read() != out:
        open(p, "w").write(out)
    a, b = src.splitlines(), out.splitlines(); assert len(b) == len(a) + 1 and [l for l in b if l not in a] == ['`include "formal/pe2_pd/mx_stream_inst.vh"']
    return p


def eng(r, c, k):
    lg = lambda x: max(1, (x - 1).bit_length()); return dict(R=r, C=c, KMAX=k, RW=lg(r), CW=lg(c), KW=lg(k) if k > 1 else 1)


def plan():
    P = []
    def f(name, top, srcs, mode, depth, timeout, a, u, c, prov, defines=(), params=None, want=None, group=""):
        P.append(dict(name=name, top=top, sources=srcs, params=params or {}, defines=list(defines), mode=mode, depth=depth, timeout=timeout, expect=dict(asserts=a, assumes=u, covers=c), provenance=prov,
                      post_prep=["flatten", "opt_clean -purge"], group=group, **({"want": want} if want else {})))
    rst = {"a_reset": PROV["a_reset"]}
    # ---- CELLCTL: the abstraction's valid / first registers equal the real cell's (W = 48 and 56)
    cc = [F + "cellctl_eq.sv", SNAPR + "mx_cell.v"]
    f("cellctl_base", "cellctl_eq", cc, "bmc", 6, 120, 2, 1, 1, rst, group="CELLCTL")
    f("cellctl_ind", "cellctl_eq", cc, "induction", 2, 120, 2, 1, 1, rst, group="CELLCTL")
    f("cellctl_cover", "cellctl_eq", cc, "cover", 6, 120, 2, 1, 1, rst, group="CELLCTL")
    f("cellctl_canary", "cellctl_eq", cc, "bmc", 6, 120, 3, 1, 1, rst, ["PD_CANARY"], want="FAIL", group="CELLCTL")
    # ---- JL: no cell receives more than KMAX terms between two `first`, on the control abstraction
    absrc = [F + "pd_top.sv", INST, F + "stubs.sv"]
    def jl(tag, r, c, k, t_ind):
        n = r * c; a = 2 * n + 2 * r + r * (c - 1) + (r - 1) + 5; cov = 2; p = dict(eng(r, c, k), TW=4)
        f(f"jl_base_{tag}", "pd_top", absrc, "bmc", 8, 600, a, 3, cov, PROV, ["PD_JL"], p, group="JL")
        f(f"jl_ind_{tag}", "pd_top", absrc, "induction", 2, t_ind, a, 3, cov, PROV, ["PD_JL"], p, group="JL")
        f(f"jl_ind_rst_{tag}", "pd_top", absrc, "induction", 2, t_ind, a, 3, cov, PROV, ["PD_JL", "PD_RST_FREE"], p, group="JL")
        return a, p
    a4, p4 = jl("4x4k4", 4, 4, 4, 600)
    f("jl_cover_4x4k4", "pd_top", absrc, "cover", 14, 600, a4, 3, 2, PROV, ["PD_JL"], p4, group="JL")
    f("jl_canary_4x4k4", "pd_top", absrc, "bmc", 14, 600, a4 + 1, 3, 2, PROV, ["PD_JL", "PD_CANARY"], p4, want="FAIL", group="JL")
    jl("4x4k128", 4, 4, 128, 900)                                   # the product's KMAX at a reduced array
    jl("8x8k128", 8, 8, 128, 1800)                                  # a larger array
    # ---- S1: the sixteen interface assertions of Stage 1
    s1 = [F.replace("pe2_pd", "pe2_s1") + "mxs_fv.sv", SNAPR + "mx_stream.v", F + "stubs.sv"]; pv = PROV
    f("s1abs_bmc_d20", "mxs_fv", s1, "bmc", 20, 1800, 16, 3, 5, pv, group="S1-bounded")                       # the Stage 1 harness and depths, UNMODIFIED engine source, abstraction's cells and converter
    f("s1abs_rst_bmc_d16", "mxs_fv", s1, "bmc", 16, 1800, 16, 3, 6, pv, ["S1_RST_FREE"], group="S1-bounded")
    f("s1abs_cover_d20", "mxs_fv", s1, "cover", 20, 900, 16, 3, 5, pv, group="S1-bounded")
    f("s1abs_canary", "mxs_fv", s1, "bmc", 20, 600, 17, 3, 5, pv, ["S1_CANARY"], want="FAIL", group="S1-bounded")
    for i in range(1, 7):                                           # the invariant set of mx_stream_inst.vh; attempts 2 to 6 exist only if the preceding one fails (docs/163 section 5)
        f(f"s1inv_base_a{i}", "pd_top", absrc, "bmc", 10, 600, 36, 3, 3, PROV, ["PD_S1"], dict(eng(4, 4, 4), TW=4), group="S1-induction")
        f(f"s1inv_ind_a{i}", "pd_top", absrc, "induction", 2, 600, 36, 3, 3, PROV, ["PD_S1"], dict(eng(4, 4, 4), TW=4), group="S1-induction")
        f(f"s1inv_ind_rst_a{i}", "pd_top", absrc, "induction", 2, 600, 36, 3, 3, PROV, ["PD_S1", "PD_RST_FREE"], dict(eng(4, 4, 4), TW=4), group="S1-induction")
    f("s1inv_cover", "pd_top", absrc, "cover", 14, 600, 36, 3, 3, PROV, ["PD_S1"], dict(eng(4, 4, 4), TW=4), group="S1-induction")
    f("s1inv_canary", "pd_top", absrc, "bmc", 14, 600, 37, 3, 3, PROV, ["PD_S1", "PD_CANARY"], dict(eng(4, 4, 4), TW=4), want="FAIL", group="S1-induction")
    for i in range(1, 5):                                           # JL attempts 2 to 5, only if the first invariant set fails
        pass
    assert max(p["timeout"] for p in P) <= MAXT
    return P


STRUCT = {"abs_exact_4x4k4": dict(kind="abs", size=(4, 4, 4)), "abs_exact_8x8k128": dict(kind="abs", size=(8, 8, 128)),
          "idn_4x4k4": dict(kind="idn", size=(4, 4, 4)), "idn_8x8k128": dict(kind="idn", size=(8, 8, 128)), "idn_16x16k128": dict(kind="idn", size=(16, 16, 128)), "idn_64x64k128": dict(kind="idn", size=(64, 64, 128)),
          "inst_noninterference_4x4k4": dict(kind="inst", size=(4, 4, 4))}
CTRL = ["ready", "busy", "done", "mode", "out_valid", "out_row", "out_last", "out_tag", "out1_row", "out1_last", "out1_tag", "a_use", "b_use"]


def ys(script, timeout=1800):
    r = subprocess.run(["yosys", "-q", "-p", script], capture_output=True, text=True, cwd=ROOT, timeout=timeout)
    if r.returncode:
        raise V.InfraError((r.stdout + r.stderr)[-1200:])
    return r.stdout


def struct(names):
    led = V.Ledger(STAGE, BUDGET); done = {e["name"] for e in led.lines() if e["event"] == "planned"}; instrumented()
    for name in names:
        s = STRUCT[name]
        if name in done:
            print(name, "already executed"); continue
        r, c, k = s["size"]; p = eng(r, c, k); work = os.path.join(BUILD, "struct", name); os.makedirs(work, exist_ok=True); par = lambda top, w: "".join(f"chparam -set {a} {b} {top}\n" for a, b in dict(p, TW=4, W=w).items())
        srcs = [os.path.join(ROOT, x) for x in ([F + "ctl_top.sv", SNAPR + "mx_stream.v", F + "stubs.sv"] if s["kind"] != "inst" else [F + "pd_top.sv", INST, F + "stubs.sv", SNAPR + "mx_stream.v"])]
        m = V.manifest(STAGE, "struct__" + name, srcs, dict(s, params=p), f"python3 tools/pe2_pd.py struct {name}"); rid = led.plan("formal", m["key"], 0, dict(name=name, manifest=m["name"], mode="structural", depth=0)); t0 = time.time()
        try:
            if s["kind"] == "idn":                                # the control-only netlists at W = 48 and W = 56 are the same netlist
                h = {}
                for w in (48, 56):
                    o = os.path.join(work, f"ctl_{w}.il")
                    ys(f"read_verilog -formal -sv {F}ctl_top.sv {SNAPR}mx_stream.v {F}stubs.sv\n{par('ctl_top', w)}hierarchy -top ctl_top\nproc\nflatten\nopt_clean -purge\nrename -top ctl\nselect -assert-none t:$anyseq\n"
                       f"tee -q -o {work}/stat_{w}.txt stat\nwrite_rtlil {o}\n")
                    t = re.sub(r"^attribute \\src .*\n", "", open(o).read(), flags=re.M); t = re.sub(r"^# Generated by.*\n", "", t, flags=re.M)        # source-location attributes and the generator banner are not logic
                    t = re.sub(r"^attribute \\(hdlname|top|dynports) .*\n", "", t, flags=re.M)
                    open(o + ".norm", "w").write(t); h[w] = hashlib.sha256(t.encode()).hexdigest()
                    st = open(f"{work}/stat_{w}.txt").read(); h[f"cells_{w}"] = int(re.search(r"^\s+(\d+) cells$", st, re.M).group(1))
                ok = h[48] == h[56]; out = dict(netlist_sha256_w48=h[48], netlist_sha256_w56=h[56], cells_w48=h["cells_48"], cells_w56=h["cells_56"], identical=ok, no_free_value_remains=True)
            elif s["kind"] == "abs":                              # no free value of the abstraction can reach a control output or (in the instrumented model) an assertion
                o = ys(f"read_verilog -formal -sv {F}ctl_top.sv {SNAPR}mx_stream.v {F}stubs.sv\n{par('ctl_top', 48)}hierarchy -top ctl_top\nproc\nflatten\nopt_clean\n"
                       f"tee -o {work}/free.txt select -count t:$anyseq\nselect -set fo t:$anyseq %co*\ntee -o {work}/reach.txt select -count @fo o:* %i\n")
                n_free = int(re.findall(r"(\d+) objects", open(f"{work}/free.txt").read())[-1]); reach = int(re.findall(r"(\d+) objects", open(f"{work}/reach.txt").read())[-1])
                o2 = ys(f"read_verilog -formal -sv -DPD_JL -DPD_S1 {F}pd_top.sv {INST} {F}stubs.sv\n{par('pd_top', 48)}prep -top pd_top\nflatten\nopt_clean\n"
                        f"select -set fo t:$anyseq %co*\ntee -o {work}/reach_a.txt select -count @fo t:$assert t:$assume t:$cover %u %u %i\ntee -o {work}/props.txt select -count t:$assert t:$assume t:$cover %u %u\n")
                ra = int(re.findall(r"(\d+) objects", open(f"{work}/reach_a.txt").read())[-1]); npr = int(re.findall(r"(\d+) objects", open(f"{work}/props.txt").read())[-1])
                ok = n_free > 0 and reach == 0 and ra == 0 and npr > 0; out = dict(free_value_cells=n_free, control_outputs_reached_by_a_free_value=reach, properties=npr, properties_reached_by_a_free_value=ra)
            else:                                                 # the instrumentation drives nothing of the engine: with it and without it the control-only netlist is the same
                h = {}
                for tag, src, defs in (("plain", SNAPR + "mx_stream.v", ""), ("inst", INST, "-DPD_JL -DPD_S1")):
                    o = os.path.join(work, f"{tag}.il")
                    ys(f"read_verilog -formal -sv {defs} {F}ctl_top.sv {src} {F}stubs.sv\n{par('ctl_top', 48)}hierarchy -top ctl_top\nproc\nflatten\ndelete t:$assert t:$assume t:$cover t:$check\nopt_clean -purge\nrename -top ctl\nwrite_rtlil {o}\n")
                    t = re.sub(r"^attribute \\(src|hdlname|top|dynports) .*\n", "", open(o).read(), flags=re.M); t = re.sub(r"^# Generated by.*\n", "", t, flags=re.M); h[tag] = hashlib.sha256(t.encode()).hexdigest(); open(o + ".norm", "w").write(t)
                ok = h["plain"] == h["inst"]; out = dict(netlist_sha256_plain=h["plain"], netlist_sha256_instrumented=h["inst"], identical=ok)
        except (V.InfraError, subprocess.TimeoutExpired, Exception) as e:
            led.result(rid, m["key"], "ERROR", 0, dict(name=name, error=f"{type(e).__name__}: {e}"[-700:], seconds=round(time.time() - t0, 1))); print(name, "ERROR", str(e)[-500:]); continue
        led.result(rid, m["key"], "ESTABLISHED" if ok else "NOT ESTABLISHED", 0, dict(name=name, solver_status="structural (Yosys; no solver)", seconds=round(time.time() - t0, 1), **out)); print(name, "ESTABLISHED" if ok else "NOT ESTABLISHED", out, flush=True)


def formal(names):
    led = V.Ledger(STAGE, BUDGET); done = {e["name"] for e in led.lines() if e["event"] == "planned"}; instrumented(); P = {p["name"]: p for p in plan()}
    for n in names:
        if n in done:
            print(n, "already executed"); continue
        f = {k: v for k, v in P[n].items() if k != "group"}
        r = V.formal_check(led, f)
        print(n, r["outcome"], r.get("seconds"), (r.get("findings") or r.get("asserts_failed") or r.get("covers_unreached") or (r.get("error") or "")[-600:] or ""), flush=True)


def elab(names):
    instrumented(); P = plan()
    for p in P:
        if names and p["name"] not in names:
            continue
        try:
            el, _ = V.elaborate(p, os.path.join(BUILD, "elab", p["name"])); print(p["name"], {k: len(v) for k, v in el.items()}, "expected", p["expect"], V.audit(p, el) or "audit ok", flush=True)
        except V.InfraError as e:
            print(p["name"], "ELABORATION ERROR", str(e)[-900:])


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "list":
        os.makedirs(os.path.join(ROOT, "results", STAGE), exist_ok=True); P = plan()
        json.dump(dict(stage=STAGE, budget=BUDGET, max_timeout=MAXT, formal=[{k: p[k] for k in ("name", "group", "top", "sources", "defines", "params", "mode", "depth", "timeout", "expect") } | ({"want": p["want"]} if "want" in p else {}) for p in P],
                       structural=STRUCT, instrumented_copy=dict(path=INST, original=SNAPR + "mx_stream.v", original_sha256=sha(os.path.join(ROOT, SNAPR, "mx_stream.v")), copy_sha256=sha(instrumented()), inserted_lines=1)),
                  open(os.path.join(ROOT, "results", STAGE, "plan.json"), "w"), indent=1)
        print(len(P), "solver checks;", sum(p["timeout"] for p in P if not re.search(r"_a[2-6]$", p["name"])), "s reserved by the first attempts;", len(STRUCT), "structural checks")
    else:
        {"elab": elab, "formal": formal, "struct": struct}[a[0]](a[1:])
