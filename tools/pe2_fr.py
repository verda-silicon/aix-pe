#!/usr/bin/env python3
"""PE-2 final formal residue (docs/175 items 2 and 4; preregistration and results docs/176). Solver checks and structural checks only: no simulation, no synthesis, no functional RTL change.

    python3 tools/pe2_fr.py list                    the preregistered plan -> results/pe2_fr/plan.json
    python3 tools/pe2_fr.py elab name [...]         build the model of the named checks and audit the property counts (Yosys; NO solver, nothing ledgered)
    python3 tools/pe2_fr.py run name [...]          the named checks, each once, ledgered (results/pe2_fr/ledger.jsonl); structural checks cost 0

Budget: 3,600 solver-seconds, at most 900 s per check; a timed-out check is never run again; a name is never run twice. NOT in the plan: the depth-20 bounded check, the monolithic job-length
induction, the whole-engine miters, a repetition of the interface-assertion inductions.

Two parts.
  CORR  correspondence between the ORIGINAL Stage 1 harness (formal/pe2_s1/mxs_fv.sv) and the RESTATED assertions (formal/pe2_pd/mx_stream_inst.vh), both unchanged, in ONE model: the harness
        instantiating the instrumented engine copy. A coupling observer (formal/pe2_fr/sc_couple.sv) is connected to both by ONE inserted cell in the flattened RTLIL text.
  JD    the job-length invariant at 64 x 64, candidate parameters, decomposed by assertion groups of the ACTUAL full model: G0 (job controller and row chain) and one group per row.
        A group's model is the full flattened model with the other groups' property cells removed (and, for a row, G0's turned into assumptions), then reduced to the cone of what is left."""
import hashlib, json, os, re, subprocess, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__)]
import vinfra as V
import pe2_pd as PD

STAGE = "pe2_fr"; BUDGET = dict(formal=3600); MAXT = 900
SNAPR = PD.SNAPR; INST = PD.INST; BUILD = os.path.join(ROOT, "build", STAGE)
HARN = "formal/pe2_s1/mxs_fv.sv"; STUBS = "formal/pe2_pd/stubs.sv"; COUPLE = "formal/pe2_fr/sc_couple.sv"; INSTVH = "formal/pe2_pd/mx_stream_inst.vh"
LABELS = ["g_onehot", "g_bound0", "g_bound1", "g_tag0", "g_tag1", "g_last0", "g_last1", "g_busy0", "g_busy1", "g_quiet0", "g_quiet1", "g_ready1", "g_done0", "g_done1", "g_mode", "g_reset"]
CTRL = PD.CTRL
DEF = dict(NC=2, NCB=1, CARB=0, NBW=1, TW=4)          # the engine parameters of the ORIGINAL Stage 1 harness (mx_stream defaults for NCB, CARB, NBW; the harness's TW = 4)
CAND = dict(NC=2, NCB=1, CARB=1, NBW=2, TW=8)         # the candidate configuration's engine parameters (spec/pe1_5/candidate_configuration.yaml)
CFG = {"d4x4k4": ((4, 4, 4), DEF, "formal/pe2_pd/pd_top.sv", "pd_top"), "c4x4k4": ((4, 4, 4), CAND, "formal/pe2_fc/fc_top.sv", "fc_top"), "c8x8k128": ((8, 8, 128), CAND, "formal/pe2_fc/fc_top.sv", "fc_top"),
       "c16x16k128": ((16, 16, 128), CAND, "formal/pe2_fc/fc_top.sv", "fc_top"), "c64x64k128": ((64, 64, 128), CAND, "formal/pe2_fc/fc_top.sv", "fc_top")}
JSIZES = {"4x4k4": (4, 4, 4), "64x64k128": (64, 64, 128)}
lg = lambda x: (x - 1).bit_length() + 1


def eng(r, c, k):
    return dict(R=r, C=c, KMAX=k, RW=lg(r), CW=lg(c), KW=lg(k))


def ys(script, work, tag):
    os.makedirs(work, exist_ok=True); p = os.path.join(work, tag + ".ys"); open(p, "w").write(script)
    r = subprocess.run(["yosys", "-q", "-s", p], capture_output=True, text=True, cwd=ROOT)
    if r.returncode:
        raise V.InfraError("yosys failed: " + (r.stdout + r.stderr)[-1500:])


# ---------------------------------------------------------------- RTLIL text (write_rtlil -readable of ONE flattened module)
def cells(text):
    """-> list of items: ('raw', [lines]) or ('cell', dict(type, name, lines, flavor, conn))"""
    out = []; pend = []; lines = text.split("\n"); i = 0
    while i < len(lines):
        l = lines[i]
        if l.startswith("  attribute "):
            pend.append(l); i += 1; continue
        m = re.match(r"^  cell (\S+) (\S+)$", l)
        if m:
            j = i
            while lines[j] != "  end":
                j += 1
            body = lines[i:j + 1]; conn = {}; flavor = None
            for b in body:
                mc = re.match(r"^    connect (\S+) (.*)$", b)
                if mc:
                    conn[mc.group(1).lstrip("\\")] = mc.group(2)
                mf = re.match(r'^    parameter \\FLAVOR "(\w+)"$', b)
                if mf:
                    flavor = mf.group(1)
            out.append(("cell", dict(type=m.group(1), name=m.group(2), lines=pend + body, flavor=flavor, conn=conn))); pend = []; i = j + 1; continue
        out.append(("raw", pend + [l])); pend = []; i += 1
    return out


def edit(text, rule, insert=""):
    """rule(cell) -> 'keep' | 'drop' | 'assume' for every $check cell; `insert` is placed before the final `end` of the module. -> new text, {action: [names]}"""
    assert len(re.findall(r"^module ", text, re.M)) == 1, "expected one flattened module"
    out = []; done = {"keep": [], "drop": [], "assume": []}
    for kind, it in cells(text):
        if kind == "raw":
            out += it; continue
        act = rule(it) if it["type"] == "$check" else "keep"
        if it["type"] == "$check":
            done[act].append(it["name"])
        if act == "drop":
            continue
        ls = it["lines"]
        if act == "assume":
            assert it["flavor"] == "assert"; ls = [l.replace('parameter \\FLAVOR "assert"', 'parameter \\FLAVOR "assume"') for l in ls]; assert ls != it["lines"]
        out += ls
    k = max(i for i, l in enumerate(out) if l == "end"); out[k:k] = insert.split("\n") if insert else []
    return "\n".join(out), done


pub = lambda name: name[1:] if name.startswith("\\") else name


# ---------------------------------------------------------------- CORR models
def corr_base(cfg, defs, work):
    """the harness instantiating the instrumented copy, flattened; the four ghost queues as registers. -> RTLIL text, JSON module"""
    (r, c, k), ep, _, _ = CFG[cfg]; p = dict(eng(r, c, k), TW=ep["TW"]); d = " ".join("-D" + x for x in ["PD_S1"] + list(defs))
    work = os.path.join(BUILD, "corrbase", cfg + "".join("_" + x for x in defs)); il = os.path.join(work, "base.il"); js = os.path.join(work, "base.json")
    engdef = f"chparam -set NCB {ep['NCB']} -set CARB {ep['CARB']} -set NBW {ep['NBW']} mx_stream\n"      # the harness names R, C, KMAX, RW, CW, KW, PART, NC, TW only: the other engine parameters are the module's defaults
    if not os.path.exists(os.path.join(work, "ok")):
        ys(f"read_verilog -formal -sv {d} {HARN} {INST} {STUBS}\n{engdef}chparam {' '.join(f'-set {a} {b}' for a, b in p.items())} mxs_fv\nprep -top mxs_fv\nflatten\n"
           "memory_map c:qt c:qm c:dut.pd_qt c:dut.pd_qm\nopt_clean\n" + f"write_rtlil -readable {il}\nwrite_json {js}\n", work, "base"); open(os.path.join(work, "ok"), "w").write("1")
    return open(il).read(), json.load(open(js))["modules"]["mxs_fv"]


def corr_model(cfg, mode, defs=(), scdefs=(), work=None):
    """mode 'eq': every assertion and cover of harness and copy removed, the engine's control outputs cut free, the observer compares enables and conditions.
    mode 'fwd': the copy's assertions (sixteen restated and twenty invariants) become ASSUMPTIONS; the harness's sixteen stay assertions; the engine is the real abstraction.
    -> elaborated {asserts, assumes, covers}, model path, info"""
    (r, c, k), ep, _, _ = CFG[cfg]; text, _ = corr_base(cfg, defs, work); items = {pub(it["name"]): it for kind, it in cells(text) if kind == "cell" and it["type"] == "$check"}
    for l in LABELS:
        assert l in items and "dut." + l in items, f"label {l} missing"
    vec = lambda sigs: "{ " + " ".join(reversed(sigs)) + " }"
    two = lambda n, pre="": vec([f"\\{pre}{n}[0]", f"\\{pre}{n}[1]"]); eight = lambda n, pre="": vec([f"\\{pre}{n}[{i}]" for i in range(8)])
    con = dict(clk="\\clk", rst_n="\\rst_n", init="\\init", acc="\\acc", fire="\\fire", live_h="\\live", live_c="\\dut.pd_live", seenf_h="\\seen_full", seenf_c="\\dut.pd_seen_full",
               a_h=vec([items[l]["conn"]["A"] for l in LABELS]), en_h=vec([items[l]["conn"]["EN"] for l in LABELS]), a_c=vec([items["dut." + l]["conn"]["A"] for l in LABELS]), en_c=vec([items["dut." + l]["conn"]["EN"] for l in LABELS]))
    for g in ("cnt", "wp", "rp", "rc"):
        con[g + "_h"] = two(g); con[g + "_c"] = two(g, "dut.pd_")
    for g in ("qt", "qm"):
        con[g + "_h"] = eight(g); con[g + "_c"] = eight(g, "dut.pd_")
    cell = "\n".join([f"  cell \\sc_couple \\u_sc", f"    parameter \\TW {ep['TW']}", f"    parameter \\RW {lg(r)}"] + [f"    connect \\{a} {b}" for a, b in con.items()] + ["  end"])
    isdut = lambda it: pub(it["name"]).startswith("dut.") or it["name"].startswith("$flatten\\dut.")
    if mode == "eq":
        rule = lambda it: "keep" if it["flavor"] == "assume" else "drop"
    else:
        rule = lambda it: ("assume" if it["flavor"] == "assert" else "drop") if isdut(it) else "keep"
    new, done = edit(text, rule, cell); os.makedirs(work, exist_ok=True); il = os.path.join(work, "patched.il"); open(il, "w").write(new)
    cut = "cutpoint w:ready w:busy w:done w:mode w:out_valid w:out_last w:out_tag\n" if mode == "eq" else ""
    lst = {kk: os.path.join(work, kk + ".txt") for kk in ("assert", "assume", "cover")}; d = " ".join("-D" + x for x in scdefs)
    ys(f"read_rtlil {il}\nread_verilog -formal -sv {d} {COUPLE}\nhierarchy -top mxs_fv\n{cut}prep -top mxs_fv\nflatten\nopt_clean -purge\nasync2sync\nchformal -lower\ndffunmap\n" +
       "".join(f"tee -q -o {p_} select -list t:${kk}\n" for kk, p_ in lst.items()) + f"write_smt2 -wires {os.path.join(work, 'model.smt2')}\n", work, "model")
    names = lambda p_: sorted(l.strip().split("/", 1)[-1] for l in open(p_) if l.strip()) if os.path.exists(p_) else []
    return dict(asserts=names(lst["assert"]), assumes=names(lst["assume"]), covers=names(lst["cover"])), os.path.join(work, "model.smt2"), dict(converted=sorted(done["assume"]), removed=len(done["drop"]))


# ---------------------------------------------------------------- JD models
def jd_base(size, defs, work):
    """the ACTUAL full model of the job-length check at the candidate parameters, flattened (the model of jlc_*, with the reset free), as RTLIL text and JSON"""
    il = os.path.join(work, "base.il"); js = os.path.join(work, "base.json")
    if not (os.path.exists(il) and os.path.exists(js) and os.path.exists(os.path.join(work, "ok"))):
        r, c, k = JSIZES[size]; p = dict(eng(r, c, k), **CAND); d = " ".join("-D" + x for x in ["PD_JL", "PD_RST_FREE"] + list(defs))
        ys(f"read_verilog -formal -sv {d} formal/pe2_fc/fc_top.sv {INST} {STUBS}\nchparam {' '.join(f'-set {a} {b}' for a, b in p.items())} fc_top\nprep -top fc_top\nflatten\nopt_clean -purge\n"
           f"write_rtlil -readable {il}\nwrite_json {js}\n", work, "base"); open(os.path.join(work, "ok"), "w").write("1")
    return il, js


def jd_groups(js, r):
    """every property cell of the full model -> its group, from what it READS: 'g0' if its condition and enable depend on no cell counter, 'row<i>' if they depend on counters of row i only.
    -> {cell name: group}, problems"""
    import pe2_fc_struct as S
    cache = js[:-5] + ".groups.json"
    if os.path.exists(cache):
        return tuple(json.load(open(cache)))
    mod = json.load(open(js))["modules"]["fc_top"]; N = S.Net(mod); grp = {}; prob = []
    for cn, c in mod["cells"].items():
        if c["type"] != "$check":
            continue
        fl = c["parameters"].get("FLAVOR")
        if fl == "assume":
            grp[cn] = "env"; continue
        rows = set()
        for port in ("A", "EN"):
            for b in c["connections"][port]:
                if isinstance(b, int):
                    for lf in N.leaves(b):
                        m = re.match(r"^dut\.pd_row\[(\d+)\]\.pd_col\[\d+\]\.n(\[|$)", lf[1]) if lf[0] == "q" else None
                        if m:
                            rows.add(int(m.group(1)))
        if len(rows) > 1:
            prob.append(f"{cn} reads counters of rows {sorted(rows)[:4]}")
        grp[cn] = "g0" if not rows else f"row{min(rows)}"
        if fl == "cover":
            grp[cn] = "cover:" + grp[cn]
    json.dump([grp, prob + N.problems], open(cache, "w"))
    return grp, prob + N.problems


LINE = lambda name: (lambda m: int(m.group(1)) if m else pub(name).replace("dut.", ""))(re.search(r"mx_stream_inst\.vh:(\d+)\$", name))


def jd_partition(size, work):
    """structural: the groups partition the full model's assertions, with the expected number and kind in each"""
    r, c, k = JSIZES[size]; il, js = jd_base(size, (), work); grp, prob = jd_groups(js, r); by = {}
    for cn, g in grp.items():
        by.setdefault(g, []).append(LINE(cn))
    kinds = lambda g: {str(x): by.get(g, []).count(x) for x in sorted(set(by.get(g, [])), key=str)}
    g0_ok = kinds("g0") == {"30": r, "40": r - 1, "jl_h0": 1, "jl_h1": 1, "jl_m1": 1, "jl_p0": 1, "jl_p1": 1}
    rows_ok = all(kinds(f"row{i}") == {"18": c, "19": c, "29": 1, "35": c - 1} for i in range(r))
    total = sum(len(v) for g, v in by.items() if g == "g0" or g.startswith("row")); want = 3 * r * c + 2 * r + 4
    ok = g0_ok and rows_ok and total == want and not prob and sorted(by.get("env", []), key=str) == ["a_reset", "a_shape0", "a_shape1"]
    return ok, dict(assertions_in_the_full_model=total, expected=want, g0=kinds("g0"), g0_as_expected=g0_ok, every_row_group_as_expected=rows_ok, row0=kinds("row0"), groups=len([g for g in by if g.startswith("row")]) + 1,
                    covers={g: len(v) for g, v in by.items() if g.startswith("cover:")}, problems=prob[:5])


def jd_model(size, group, defs=(), keep_covers=False, work=None, basework=None):
    """group 'g0': only G0's assertions. group 'row<i>': row i's assertions, G0's as ASSUMPTIONS. Everything else removed; then reduced to the cone of what is left."""
    r, c, k = JSIZES[size]; il, js = jd_base(size, defs, basework); grp, prob = jd_groups(js, r)
    if prob:
        raise V.InfraError("grouping: " + "; ".join(prob[:3]))
    def rule(it):
        g = grp[it["name"] if it["name"].startswith("$") else pub(it["name"])]
        if g == "env" or g == group:
            return "keep"
        if g == "g0" and group != "g0":
            return "assume"
        return "keep" if (keep_covers and g == "cover:" + group) else "drop"
    new, done = edit(open(il).read(), rule); os.makedirs(work, exist_ok=True); pil = os.path.join(work, "group.il"); open(pil, "w").write(new)
    lst = {kk: os.path.join(work, kk + ".txt") for kk in ("assert", "assume", "cover")}
    ys(f"read_rtlil {pil}\nopt_clean -purge\nasync2sync\nchformal -lower\ndffunmap\n" + "".join(f"tee -q -o {p_} select -list t:${kk}\n" for kk, p_ in lst.items()) + f"write_smt2 -wires {os.path.join(work, 'model.smt2')}\n", work, "model")
    os.remove(pil)                                                 # the edited text is reproducible from the base and the rule; the model is kept
    names = lambda p_: sorted(l.strip().split("/", 1)[-1] for l in open(p_) if l.strip()) if os.path.exists(p_) else []
    return dict(asserts=names(lst["assert"]), assumes=names(lst["assume"]), covers=names(lst["cover"])), os.path.join(work, "model.smt2"), dict(converted=sorted(done["assume"]), removed=len(done["drop"]))


# ---------------------------------------------------------------- structural checks of CORR
def env_check(cfg, work, h_eng=None):
    """the ENVIRONMENT of the engine is the same in the original harness and in the top module the restated properties were proved under: every input of the engine instance, the three
    assumptions (condition, enable, kind, sampling), and the engine's control outputs with the state behind them (which also shows the two instances have the same parameters)"""
    import pe2_fc_struct as S
    (r, c, k), ep, tsrc, ttop = CFG[cfg]; hp = h_eng or ep; hdr = open(os.path.join(ROOT, SNAPR, "mx_stream.v")).read(); hdr = hdr[hdr.index("module mx_stream"):]; hdr = hdr[:hdr.index("\n);")]
    ins = re.findall(r"input\s+wire\s+(?:\[[^\]]*\]\s*)?(\w+)", hdr); out = {}; ok = len(ins) == 29
    for var, hd, td in (("first_cycle_reset", [], []), ("free_reset", ["S1_RST_FREE"], ["PD_RST_FREE"])):
        res = []
        for tag, top, src, esrc, dd, par in (("h", "mxs_fv", HARN, SNAPR + "mx_stream.v", hd, dict(eng(r, c, k), TW=ep["TW"])), ("t", ttop, tsrc, INST, td + ["PD_S1"], dict(eng(r, c, k), **({"TW": ep["TW"]} if ttop == "pd_top" else ep)))):
            js = os.path.join(work, f"{var}_{tag}.json"); engdef = f"chparam -set NCB {hp['NCB']} -set CARB {hp['CARB']} -set NBW {hp['NBW']} mx_stream\n" if top == "mxs_fv" else ""
            ys(f"read_verilog -formal -sv {' '.join('-D' + x for x in dd)} {src} {esrc} {STUBS}\n{engdef}chparam {' '.join(f'-set {a} {b}' for a, b in par.items())} {top}\nhierarchy -top {top}\nproc\nflatten\nwrite_json {js}\n", work, f"{var}_{tag}")
            mod = json.load(open(js))["modules"][top]; N = S.Net(mod); roots = {}
            for i_ in ins:
                roots["in:" + i_] = [N.signature(b) for b in mod["netnames"]["dut." + i_]["bits"]]
            for o_ in CTRL:
                roots["out:" + o_] = [N.signature(b) for b in mod["netnames"]["dut." + o_]["bits"]]
            for a_ in ("a_reset", "a_shape0", "a_shape1"):
                cc = mod["cells"][a_]; roots["assume:" + a_] = [[N.signature(b) for b in cc["connections"][p_]] for p_ in ("A", "EN", "TRG")] + [str(cc["parameters"].get(q)) for q in ("FLAVOR", "TRG_ENABLE", "TRG_POLARITY", "TRG_WIDTH")]
            st = N.close(); res.append(dict(roots={a_: S.H(b) for a_, b in roots.items()}, state=st, problems=sorted(set(N.problems)), free_unnamed=len(N.free_unnamed), flavors=[mod["cells"][a_]["parameters"].get("FLAVOR") for a_ in ("a_reset", "a_shape0", "a_shape1")],
                                        widths={i_: len(mod["netnames"]["dut." + i_]["bits"]) for i_ in ("wb_valid", "tag0")}))
        h, t = res; diff = [a_ for a_ in h["roots"] if h["roots"][a_] != t["roots"].get(a_)] + [a_ for a_ in set(h["state"]) ^ set(t["state"])] + [a_ for a_ in h["state"] if a_ in t["state"] and h["state"][a_] != t["state"][a_]]
        good = not diff and not h["problems"] and not t["problems"] and h["free_unnamed"] == 0 == t["free_unnamed"] and len(h["state"]) > 20 and h["flavors"] == ["assume"] * 3 and h["widths"] == dict(wb_valid=2 * hp["NBW"], tag0=ep["TW"])
        ok = ok and good; out[var] = dict(identical=not diff, differences=diff[:8], roots_compared=len(h["roots"]), state_elements=len(h["state"]), engine_inputs=len(ins), widths=h["widths"], problems=(h["problems"] + t["problems"])[:4])
    return ok, out


def samp_check(cfg, work):
    """the sixteen pairs of property cells are the same KIND of check, sampled by the same event: flavour, trigger enable, polarity, width, and the trigger signal"""
    import pe2_fc_struct as S
    _, mod = corr_base(cfg, ["S1_RST_FREE"], work); N = S.Net(mod); bad = []; par = ("FLAVOR", "TRG_ENABLE", "TRG_POLARITY", "TRG_WIDTH")
    for l in LABELS:
        a, b = mod["cells"].get(l), mod["cells"].get("dut." + l)
        if not (a and b and a["type"] == b["type"] == "$check" and all(str(a["parameters"].get(q)) == str(b["parameters"].get(q)) for q in par) and a["parameters"]["FLAVOR"] == "assert"
                and [N.signature(x) for x in a["connections"]["TRG"]] == [N.signature(x) for x in b["connections"]["TRG"]] == [("in", "clk", 0)]):
            bad.append(l)
    return not bad, dict(pairs_compared=len(LABELS), pairs_that_differ=bad, trigger="posedge clk (input clk), enabled, for all 32 cells" if not bad else "see pairs_that_differ")


# ---------------------------------------------------------------- the plan
PROV_ENV = {"a_reset": "harness: reset in the first cycle (S1_RST_FREE / PD_RST_FREE: and again at any time)", "a_shape0": "ENVIRONMENT, not enforced by the engine: the job contract at acceptance, including 1 <= k <= KMAX (IO-K: OPEN; assumed, not discharged)", "a_shape1": "the same for partition 1"}


def plan():
    P = []
    def add(name, kind, mode="structural", depth=0, timeout=0, expect=None, want=None, **kw):
        P.append(dict(name=name, kind=kind, mode=mode, depth=depth, timeout=timeout, expect=expect, **({"want": want} if want else {}), **kw))
    E = lambda a, u, c: dict(asserts=a, assumes=u, covers=c)
    bdepth = {"d4x4k4": 10, "c4x4k4": 10, "c8x8k128": 6, "c16x16k128": 4, "c64x64k128": 3}; big = lambda cfg: 300 if "64" in cfg else 120
    # ---- CORR, structural
    for cfg in CFG:
        add(f"env_{cfg}", "env", cfg=cfg); add(f"samp_{cfg}", "samp", cfg=cfg)
    add("envneg_4x4k4", "envneg", cfg="c4x4k4")                    # amendment FR-A1 (docs/176 section 7a): negative control of ENV; must be reported NOT identical
    add("refd_4x4k4", "refd", cfg="d4x4k4")                        # amendment FR-A2 (docs/176 section 7b): concrete-to-abstract control refinement at the DEFAULT parameters (docs/171 REF was at the candidate's)
    # ---- CORR-EQ: enables and conditions pointwise, engine outputs cut free, harness reset free after the first cycle (the plain reset is a special case)
    for cfg in CFG:
        add(f"eq_base_{cfg}", "corr", "bmc", 8, 120, E(39, 3, 24), cfg=cfg, cmode="eq", defs=["S1_RST_FREE"], scdefs=["SC_EQ"])
        add(f"eq_ind_{cfg}", "corr", "induction", 2, 120, E(39, 3, 24), cfg=cfg, cmode="eq", defs=["S1_RST_FREE"], scdefs=["SC_EQ"])
    for cfg in ("d4x4k4", "c4x4k4"):
        add(f"eq_cover_{cfg}", "corr", "cover", 8, 120, E(39, 3, 24), cfg=cfg, cmode="eq", defs=["S1_RST_FREE"], scdefs=["SC_EQ"])
    add("eq_canary_d4x4k4", "corr", "bmc", 8, 120, E(40, 3, 24), want="FAIL", cfg="d4x4k4", cmode="eq", defs=["S1_RST_FREE"], scdefs=["SC_EQ", "SC_CANARY"])
    # ---- CORR-FWD: restated properties ASSUMED, original sixteen proved, on the real abstraction
    for cfg in CFG:
        add(f"fwd_base_{cfg}", "corr", "bmc", bdepth[cfg], big(cfg), E(24, 39, 5), cfg=cfg, cmode="fwd", defs=[], scdefs=["SC_FWD"])
        add(f"fwd_ind_{cfg}", "corr", "induction", 2, big(cfg), E(24, 39, 5), cfg=cfg, cmode="fwd", defs=[], scdefs=["SC_FWD"])
        add(f"fwd_base_rst_{cfg}", "corr", "bmc", bdepth[cfg], big(cfg), E(24, 39, 6), cfg=cfg, cmode="fwd", defs=["S1_RST_FREE"], scdefs=["SC_FWD"])
        add(f"fwd_ind_rst_{cfg}", "corr", "induction", 2, big(cfg), E(24, 39, 6), cfg=cfg, cmode="fwd", defs=["S1_RST_FREE"], scdefs=["SC_FWD"])
    add("fwd_cover_d4x4k4", "corr", "cover", 20, 300, E(24, 39, 5), cfg="d4x4k4", cmode="fwd", defs=[], scdefs=["SC_FWD"])
    add("fwd_rst_cover_d4x4k4", "corr", "cover", 16, 300, E(24, 39, 6), cfg="d4x4k4", cmode="fwd", defs=["S1_RST_FREE"], scdefs=["SC_FWD"])
    add("fwd_canary_d4x4k4", "corr", "bmc", 20, 300, E(25, 39, 5), want="FAIL", cfg="d4x4k4", cmode="fwd", defs=["S1_CANARY"], scdefs=["SC_FWD"])
    # ---- JD: the job-length invariant by groups of the full model, candidate parameters, reset free after the first cycle
    for size, (r, c, k) in JSIZES.items():
        s64 = size.startswith("64"); bd = 3 if s64 else 8
        add(f"jd_part_{size}", "jdpart", size=size)
        add(f"jd_g0_base_{size}", "jd", "bmc", bd, 300 if s64 else 120, E(2 * r + 4, 3, 0), size=size, group="g0")
        add(f"jd_g0_ind_{size}", "jd", "induction", 2, 600 if s64 else 120, E(2 * r + 4, 3, 0), size=size, group="g0")
        for i in range(r):
            add(f"jd_row{i}_base_{size}", "jd", "bmc", bd, 60, E(3 * c, 3 + 2 * r + 4, 0), size=size, group=f"row{i}")
            add(f"jd_row{i}_ind_{size}", "jd", "induction", 2, 120, E(3 * c, 3 + 2 * r + 4, 0), size=size, group=f"row{i}")
        if not s64:
            add(f"jd_row{r - 1}_cover_{size}", "jd", "cover", 14, 120, E(3 * c, 3 + 2 * r + 4, 1), size=size, group=f"row{r - 1}", keep_covers=True)      # a job of KMAX terms reaches the last cell, with G0 assumed
            add(f"jd_row{r // 2}_cover_{size}", "jd", "cover", 14, 120, E(3 * c, 3 + 2 * r + 4, 1), size=size, group=f"row{r // 2}", keep_covers=True)   # a partition-1 job feeds its first row in SPLIT
            add(f"jd_row{r - 1}_canary_{size}", "jd", "bmc", 14, 120, E(3 * c + 1, 3 + 2 * r + 4, 0), want="FAIL", size=size, group=f"row{r - 1}", defs=["PD_CANARY"])
    assert max(p["timeout"] for p in P) <= MAXT and len({p["name"] for p in P}) == len(P)
    return P


def sources(p):
    s = [INSTVH, STUBS, SNAPR + "mx_stream.v", INST, "tools/pe2_fr.py", "tools/vinfra.py"]
    if p["kind"] == "refd":
        return [os.path.join(ROOT, x) for x in ["formal/pe2_fc/ctl_top_c.sv", SNAPR + "mx_stream.v", SNAPR + "mx_cell.v", SNAPR + "win2f32.v", STUBS, "tools/pe2_fr.py", "tools/pe2_fc.py", "tools/pe2_fc_struct.py"]]
    if p["kind"] in ("env", "envneg", "samp", "corr"):
        s += [HARN, CFG[p["cfg"]][2]] + ([COUPLE] if p["kind"] == "corr" else []) + (["tools/pe2_fc_struct.py"] if p["kind"] != "corr" else [])
    else:
        s += ["formal/pe2_fc/fc_top.sv", "tools/pe2_fc_struct.py"]
    return [os.path.join(ROOT, x) for x in s]


def build(p):
    """one model per (configuration, mode, defines): a base case and its induction step are two solver runs on the SAME model file"""
    ident = "_".join([p["kind"], p.get("cfg") or p["size"], p.get("cmode") or p["group"]] + list(p.get("defs", ())) + list(p.get("scdefs", ())) + (["covers"] if p.get("keep_covers") else []))
    work = os.path.join(BUILD, "models", ident); memo = os.path.join(work, "built.json")
    if os.path.exists(memo):
        el, info = json.load(open(memo)); return el, os.path.join(work, "model.smt2"), info
    if p["kind"] == "corr":
        el, model, info = corr_model(p["cfg"], p["cmode"], p.get("defs", ()), p.get("scdefs", ()), work)
    else:
        el, model, info = jd_model(p["size"], p["group"], p.get("defs", ()), p.get("keep_covers", False), work, os.path.join(BUILD, "jdbase", p["size"] + ("_canary" if p.get("defs") else "")))
    json.dump([el, info], open(memo, "w")); return el, model, info


def audit(p, el, info):
    """expected against elaborated counts; every assumption is an environment assumption or a property converted by this tool (listed, with its source); activation"""
    f = []
    for kk in ("asserts", "assumes", "covers"):
        if len(el[kk]) != p["expect"][kk]:
            f.append(f"PROPERTY COUNT: {kk} expected {p['expect'][kk]}, elaborated {len(el[kk])}")
    if not el["asserts"] and not el["covers"]:
        f.append("FORMAL BLOCK INACTIVE")
    env = [a for a in el["assumes"] if a in PROV_ENV]; conv = [a for a in el["assumes"] if a not in PROV_ENV]
    if sorted(env) != sorted(PROV_ENV):
        f.append(f"ENVIRONMENT ASSUMPTIONS: {env}")
    if sorted(conv) != sorted(pub(x) if not x.startswith("$") else x for x in info["converted"]):
        f.append(f"ASSUMPTION WITHOUT PROVENANCE: {len(conv)} elaborated, {len(info['converted'])} converted by the tool")
    return f


def run(names, solve=True):
    led = V.Ledger(STAGE, BUDGET); done = {e["name"] for e in led.lines() if e["event"] == "planned"}; PD.instrumented(); P = {p["name"]: p for p in plan()}
    for n in names:
        p = P[n]
        if solve and n in done:
            print(n, "already executed"); continue
        cfg = {kk: v for kk, v in p.items() if kk != "name"}
        if not solve:
            if p["mode"] == "structural":
                print(n, "structural: not elaborated here"); continue
            try:
                el, model, info = build(p); print(n, {kk: len(v) for kk, v in el.items()}, "expected", p["expect"], audit(p, el, info) or "audit ok", "converted", len(info["converted"]), "removed", info["removed"], flush=True)
            except Exception as e:
                print(n, "ELABORATION ERROR", f"{type(e).__name__}: {e}"[-900:], flush=True)
            continue
        m = V.manifest(STAGE, ("struct__" if p["mode"] == "structural" else "formal__") + n, sources(p), cfg, f"python3 tools/pe2_fr.py run {n}")
        try:
            rid = led.plan("formal", m["key"], p["timeout"], dict(name=n, manifest=m["name"], mode=p["mode"], depth=p["depth"]))
        except V.InfraError as e:
            print(n, "NOT RUN:", str(e)[-200:], flush=True); continue
        t0 = time.time()
        try:
            if p["mode"] == "structural":
                work = os.path.join(BUILD, "struct", n)
                if p["kind"] == "refd":                          # the recipe of the recorded `ref_*` checks (tools/pe2_fc.py, kind "ref"), with the engine parameters of the configuration
                    import pe2_fc as FC, pe2_fc_struct as S
                    (r, c, k), ep, _, _ = CFG[p["cfg"]]; q = dict(eng(r, c, k), **ep); os.makedirs(work, exist_ok=True); real = [SNAPR + "mx_stream.v", SNAPR + "mx_cell.v", SNAPR + "win2f32.v"]; absd = [SNAPR + "mx_stream.v", STUBS]; T = "formal/pe2_fc/ctl_top_c.sv"
                    a, _ = S.closure(FC.js(work, "concrete", [T] + real, "ctl_top_c", dict(q, W=48)), root_outputs=CTRL); b, _ = S.closure(FC.js(work, "abstract", [T] + absd, "ctl_top_c", dict(q, W=48)), root_outputs=CTRL)
                    a56, _ = S.closure(FC.js(work, "concrete56", [T] + real, "ctl_top_c", dict(q, W=56)), root_outputs=CTRL); same, diff = S.same(a, b); same56, diff56 = S.same(a, a56)
                    ok = same and same56 and a["state_elements"] > 20 and len(a["roots"]) == len(CTRL) and a["free_unnamed"] == 0 == b["free_unnamed"]
                    out = dict(concrete_equals_abstraction=same, concrete_w48_equals_concrete_w56=same56, state_elements=a["state_elements"], roots=len(a["roots"]), differences=(diff + diff56)[:10], engine_parameters=q)
                    led.result(rid, m["key"], "ESTABLISHED" if ok else "NOT ESTABLISHED", 0, dict(name=n, solver_status="structural (Yosys elaboration; signatures; no solver)", seconds=round(time.time() - t0, 1), **out))
                    print(n, "ESTABLISHED" if ok else "NOT ESTABLISHED", json.dumps(out)[:600], flush=True); continue
                if p["kind"] == "envneg":
                    ok, out = env_check(p["cfg"], work, dict(CAND, NCB=1, CARB=0, NBW=1)); found = not any(v["identical"] for v in out.values())
                    led.result(rid, m["key"], "CANARY FOUND (non-vacuous)" if found else "VACUITY: CANARY NOT FOUND", 0, dict(name=n, solver_status="structural negative control", seconds=round(time.time() - t0, 1), **out))
                    print(n, "CANARY FOUND (non-vacuous)" if found else "VACUITY: CANARY NOT FOUND", json.dumps(out)[:900], flush=True); continue
                ok, out = env_check(p["cfg"], work) if p["kind"] == "env" else samp_check(p["cfg"], work) if p["kind"] == "samp" else jd_partition(p["size"], os.path.join(BUILD, "jdbase", p["size"]))
                led.result(rid, m["key"], "ESTABLISHED" if ok else "NOT ESTABLISHED", 0, dict(name=n, solver_status="structural (Yosys elaboration; signatures; no solver)", seconds=round(time.time() - t0, 1), **out))
                print(n, "ESTABLISHED" if ok else "NOT ESTABLISHED", json.dumps(out)[:600], flush=True); continue
            el, model, info = build(p); f = audit(p, el, info)
            if f:
                led.result(rid, m["key"], "AUDIT FAILED", 0, dict(name=n, findings=f, elaborated={kk: len(v) for kk, v in el.items()})); print(n, "AUDIT FAILED", f, flush=True); continue
        except Exception as e:
            led.result(rid, m["key"], "ERROR", 0, dict(name=n, error=f"{type(e).__name__}: {e}"[-700:], seconds=round(time.time() - t0, 1))); print(n, "ERROR", str(e)[-500:], flush=True); continue
        st, sec, d = V.smtbmc(model, p["mode"], p["depth"], p["timeout"]); want = p.get("want", "PASS")
        if st in ("TIMEOUT", "ERROR"):
            outcome = st
        elif p["mode"] == "cover":
            outcome = "ESTABLISHED" if (st == "PASS" and not d["covers_unreached"] and len(d["covers_reached"]) == p["expect"]["covers"]) else "VACUITY: COVER NOT REACHED"
        elif want == "FAIL":
            outcome = "CANARY FOUND (non-vacuous)" if st == "FAIL" else "VACUITY: CANARY NOT FOUND"
        else:
            outcome = "ESTABLISHED" if st == "PASS" else "NOT ESTABLISHED"
        led.result(rid, m["key"], outcome, sec, dict(name=n, solver_status=st, elaborated={kk: len(v) for kk, v in el.items()}, environment_assumptions=sorted(PROV_ENV), converted_to_assumptions=len(info["converted"]), property_cells_removed=info["removed"],
                                                       elaboration_seconds=round(time.time() - t0 - sec, 1), **d))
        print(n, outcome, sec, d.get("asserts_failed") or d.get("covers_unreached") or d.get("tail") or "", flush=True)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "list":
        os.makedirs(os.path.join(ROOT, "results", STAGE), exist_ok=True); P = plan()
        json.dump(dict(stage=STAGE, budget=BUDGET, max_timeout=MAXT, default_engine_parameters=DEF, candidate_engine_parameters=CAND, configurations={c: dict(size=v[0], engine=v[1], restated_top=v[3]) for c, v in CFG.items()}, checks=P), open(os.path.join(ROOT, "results", STAGE, "plan.json"), "w"), indent=1)
        print(len([p for p in P if p["mode"] != "structural"]), "solver checks, limits sum", sum(p["timeout"] for p in P), "s;", len([p for p in P if p["mode"] == "structural"]), "structural checks")
    else:
        run(a[1:], solve=a[0] == "run")
