#!/usr/bin/env python3
"""PE-2 Stage 3 FINAL FORMAL COMPLETION and the three reproducibility executions (owner's decision docs/237 sections 5 to 9; preregistration docs/239).

    python3 tools/pe2_s3f.py plan                 -> results/pe2_s3f/plan.json (builds and runs nothing)
    python3 tools/pe2_s3f.py run A|B|C|D|RP       the jobs of ONE allocation, each ONCE, in the preregistered order, through the shared fail-fast policy tools/pe2_exec.py

Solver allocations (seconds; separate, non-transferable; 300 per check): A 600 missing base cases; B 1,200 scale snapshot and failed launch; C 1,200 abstraction
correspondence (the checks planned are STRUCTURAL: Yosys elaboration and signatures, no solver, cost 0); D 600 abort. RP: exactly three executions (two simulations, one
synthesis), unit = runs. There is no retry entry. PREFLIGHT as in tools/pe2_s3c.py: every formal model and every structural elaboration of a batch is built and audited
before the first job of the batch starts."""
import json, os, re, shutil, subprocess, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__)]
import vinfra as V, cprov as CP, pe2_exec as X, pe2_s3_formal as F, pe2_s3c as C, pe2_cc as CC, pe2_fc_struct as S  # noqa: E402

STAGE = "pe2_s3f"; RES = os.path.join(ROOT, "results", STAGE); BUILD = os.path.join(ROOT, "build", STAGE)
ALLOC = {"A": dict(total=600, per_job=300), "B": dict(total=1200, per_job=300), "C": dict(total=1200, per_job=300), "D": dict(total=600, per_job=300),
         "RP1": dict(total=1, per_job=1), "RP2": dict(total=1, per_job=1), "RP3": dict(total=1, per_job=1)}      # RP: exactly three executions, one each, so that a difference found by one does not stop the others
FF = "formal/pe2_s3f/"; ENGR = F.ENGR; TOP = F.F3 + "fc_top_r.sv"; STUBS = F.STUBS; SNAPR = F.SNAPR; PROPS = FF + "engr_props_f.vh"; CTOP = FF + "ctl_top_rf.sv"; LEAF = "formal/pe2_fc/stubs_leaf.sv"; JL = "formal/pe2_pd/mx_stream_inst.vh"
ENV = ["a_reset", "a_shape0", "a_shape1"]; SYM = ["dut.a_ixr", "dut.a_ixc"]; CUT1 = C.CUT1; CUT2 = C.CUT2
ROOTS = CC.CTRL + ["cf_ok", "cf_refused", "st_refused", "lc_fail", "abt_done", "cfg_state", "slk_valid", "slk_row", "slk_col"]      # every control, status and refinement output of ENG-R
# new property models: (defines, cut points, expected counts, converted group-L assumptions)
MODELS = {
    "ss":        (["S3F_SS", "PD_RST_FREE"], CUT2, dict(asserts=14, assumes=33, covers=2), 28),
    "ss_canary": (["S3F_SS", "S3F_CANARY", "PD_RST_FREE"], CUT2, dict(asserts=15, assumes=33, covers=2), 28),
    "fl":        (["S3F_FL", "PD_RST_FREE"], CUT1, dict(asserts=19, assumes=5, covers=2), 0),
    "fl_canary": (["S3F_FL", "S3F_CANARY", "PD_RST_FREE"], CUT1, dict(asserts=20, assumes=5, covers=2), 0),
    "ab":        (["S3F_AB", "PD_RST_FREE"], CUT2, dict(asserts=14, assumes=5, covers=2), 0),
    "ab_canary": (["S3F_AB", "S3F_CANARY", "PD_RST_FREE"], CUT2, dict(asserts=15, assumes=5, covers=2), 0),
}
STEP_OF = {"s3:f4:16x16k128": "f4_ind_16x16k128", "s3:f3:16x16k128": "f3_ind_16x16k128", "s3:f5:16x16k128": "f5_ind_16x16k128", "s3:f5:64x64k128": "f5_ind_64x64k128"}      # the recorded inductive step each base case belongs to
RP = {"rp_c1r_s64_split_shared": dict(kind="sim_tied", original="c1r_s64_split_shared", historical="c1r_s64_split_shared__r2", reference="c1o_s64_split_shared__r2"),
      "rp_sc_c_64_tmix": dict(kind="sim_ref", original="sc_c_64_tmix", historical="sc_c_64_tmix"),
      "rp_y_mx_stream_r_w56": dict(kind="synth", original="y_mx_stream_r_w56", historical="y_mx_stream_r_w56")}


def plan():
    P = []
    def j(name, alloc, model, mode, depth, limit, essential=True, **kw):
        P.append(dict(name=name, allocation=alloc, model=model, mode=mode, depth=depth, limit=limit, essential=essential, **kw))
    # A: the four missing base cases, on the models of the recorded inductive steps (formal/pe2_s3/engr_props.vh, unchanged)
    j("f5_base_64x64k128", "A", "s3:f5:64x64k128", "bmc", 4, 150); j("f5_base_16x16k128", "A", "s3:f5:16x16k128", "bmc", 4, 100)
    j("f4_base_16x16k128", "A", "s3:f4:16x16k128", "bmc", 4, 150); j("f3_base_16x16k128", "A", "s3:f3:16x16k128", "bmc", 4, 200)
    # B: scale snapshot (group SS, group L assumed) and failed launch (group FL, nothing assumed), 64 x 64
    j("fl_base_64x64k128", "B", "fl", "bmc", 4, 60); j("fl_ind_64x64k128", "B", "fl", "induction", 2, 240, needs=["fl_base_64x64k128"])      # FL first: it assumes nothing and must not be forfeited by SS
    j("ss_base_64x64k128", "B", "ss", "bmc", 4, 60); j("ss_ind_64x64k128", "B", "ss", "induction", 2, 240, needs=["ss_base_64x64k128"])
    j("ss_cover_64x64k128", "B", "ss", "cover", 16, 100); j("ss_canary_64x64k128", "B", "ss_canary", "bmc", 16, 100, expect="NEGATIVE")
    j("fl_cover_64x64k128", "B", "fl", "cover", 12, 250); j("fl_canary_64x64k128", "B", "fl_canary", "bmc", 12, 150, expect="NEGATIVE")      # the model with the engine's own comparison: the slowest non-vacuity checks, last
    # C: abstraction correspondence of ENG-R, structural (no solver): negative control first, then small to large
    j("c_ref_neg_4x4k4", "C", "refneg:4x4k4", "structural", 0, 0, expect="NEGATIVE")
    for s in ("4x4k4", "16x16k128", "64x64k128"):
        j(f"c_ref_{s}", "C", f"ref:{s}", "structural", 0, 0); j(f"c_xc_{s}", "C", f"xc:{s}", "structural", 0, 0)
        if s != "16x16k128": j(f"c_inst_jl_{s}", "C", f"inst:{s}", "structural", 0, 0)
    # D: abort (group AB, nothing assumed), 64 x 64
    j("ab_base_64x64k128", "D", "ab", "bmc", 4, 100); j("ab_ind_64x64k128", "D", "ab", "induction", 2, 200, needs=["ab_base_64x64k128"])
    j("ab_cover_64x64k128", "D", "ab", "cover", 16, 100); j("ab_canary_64x64k128", "D", "ab_canary", "bmc", 16, 100, expect="NEGATIVE")
    # RP: exactly three reproducibility executions at the committed source location (unit: runs)
    for i, (n, v) in enumerate(RP.items()): j(n, f"RP{i + 1}", "rp:" + v["kind"], "execution", 0, 1, False, **{k: v[k] for k in v if k != "kind"})
    for a, v in ALLOC.items():
        L = [p["limit"] for p in P if p["allocation"] == a]; assert max(L) <= v["per_job"] and sum(L) <= v["total"], a
    assert len({p["name"] for p in P}) == len(P)
    return P


def inst(inc, tag):
    """a copy of ENG-R with ONE inserted include line before `endmodule` (properties only)"""
    src = open(os.path.join(ROOT, ENGR)).read(); assert src.count("endmodule") == 1; i = src.rindex("endmodule")
    out = src[:i] + f'`include "{inc}"\n' + src[i:]; p = os.path.join(BUILD, "src", tag, "mx_stream_r.v"); os.makedirs(os.path.dirname(p), exist_ok=True)
    if not os.path.exists(p) or open(p).read() != out:
        open(p, "w").write(out)
    return os.path.relpath(p, ROOT)


TOOLS = [os.path.join(ROOT, "tools", x) for x in ("pe2_s3f.py", "pe2_s3c.py", "pe2_s3_formal.py", "pe2_cc.py", "pe2_fc_struct.py", "cprov.py", "vinfra.py")]


def build_props(ident):
    """a model of the new property file: the recorded elaboration with the read-back between `prep` and `flatten`, the cut points on the flattened model, then the clean-up"""
    defs, cuts, exp, nconv = MODELS[ident]; size = "64x64k128"; work = os.path.join(BUILD, "models", ident); memo = os.path.join(work, "built.json"); env = ENV + SYM
    key = CP.cache_key(CP.sources_closure([TOP, ENGR, STUBS, "formal/pe2_pd/cell_ctl.vh", PROPS, C.FC + "life_list.vh"]), TOOLS, CP.H([F.params(size), defs, cuts]))
    if os.path.exists(memo) and json.load(open(memo))["key"] == key and CP.sha(os.path.join(work, "model.smt2")) == json.load(open(memo))["sha"]:
        d = json.load(open(memo))
    else:
        if os.path.exists(work): shutil.rmtree(work)
        os.makedirs(work); rb = os.path.join(work, "rb.json"); cl = os.path.join(work, "cut.log"); t0 = time.time()
        post = [f"write_json {rb}", "flatten"] + [f"select -assert-count 1 w:dut.{c}" for c in cuts] + [f"tee -o {cl} cutpoint " + " ".join(f"w:dut.{c}" for c in cuts), "opt_clean -purge"]
        el, model = V.elaborate(dict(top="fc_top", sources=[TOP, inst(PROPS, "props"), STUBS], params=F.params(size), defines=defs, post_prep=post), work)
        d = dict(key=key, sha=CP.sha(model), el=el, rb=CP.parse_yosys_json(rb), cut_made=re.findall(r"Making wire fc_top\.dut\.(\w+) a cutpoint", open(cl).read()), build_seconds=round(time.time() - t0, 1)); os.remove(rb); json.dump(d, open(memo, "w"))
    f = []; el = d["el"]
    for k in ("asserts", "assumes", "covers"):
        if len(el[k]) != exp[k]: f.append(f"{ident}: PROPERTY COUNT {k}: expected {exp[k]}, elaborated {len(el[k])}")
    conv = [a for a in el["assumes"] if "life_list.vh:" in a]; named = sorted(a for a in el["assumes"] if "life_list.vh:" not in a)
    if named != sorted(env): f.append(f"{ident}: ENVIRONMENT ASSUMPTIONS {named}, expected {sorted(env)}")
    if len(conv) != nconv: f.append(f"{ident}: {len(conv)} converted group-L assumptions, expected {nconv}")
    if sorted(d["cut_made"]) != sorted(cuts): f.append(f"{ident}: cut points made {d['cut_made']}, expected {cuts}")
    label = h = "-"
    try:
        h, label = CP.combine(F.records(d["rb"], size))
    except CP.Refused as e:
        f.append(f"{ident}: CONFIGURATION REFUSED: {str(e)[-300:]}")
    return dict(model=os.path.join(work, "model.smt2"), sha=d["sha"], el={k: len(v) for k, v in el.items()}, label=label, hash=h, cuts=cuts, defines=defs, size=size, findings=f)


def build_s3(ident):
    """the model of a recorded Stage 3 check (tools/pe2_s3_formal.py b_props, formal/pe2_s3/engr_props.vh, unchanged): the base case is run on the model of the recorded step"""
    _, kind, size = ident.split(":"); old_dir = os.path.join(F.BUILD, "models", f"{kind}_{size}")
    if os.path.isdir(old_dir) and not os.path.exists(old_dir + ".stage3_recorded"): shutil.copytree(old_dir, old_dir + ".stage3_recorded")      # the model directory of the recorded step (with its solver log) is kept: the rebuild below replaces it
    recs, mi, exp, prov = F.b_props(dict(kind=kind, size=size)); f = [f"{ident}: {x}" for x in V.audit(dict(expect=exp, provenance={k: F.PROV[k] for k in prov}), mi["el"])]; h, label = CP.combine(recs)
    L = [json.loads(l) for l in open(os.path.join(ROOT, "results", "pe2_s3", "ledger.jsonl"))]; old = [e for e in L if e["event"] == "planned" and e.get("name") == STEP_OF[ident]]
    if len(old) != 1: f.append(f"{ident}: recorded step {STEP_OF[ident]} not found once")
    return dict(model=os.path.join(mi["work"], "model.smt2"), sha=mi["model_sha256"], el={k: len(v) for k, v in mi["el"].items()}, label=label, hash=h, cuts=[], defines=["S3_" + kind.upper()] + (["S3_F4"] if kind == "f3" else []), size=size, findings=f,
                recorded_step=STEP_OF[ident], recorded_step_model_sha256=old[0].get("model_sha256") if old else None, same_model_as_the_recorded_step=bool(old) and old[0].get("model_sha256") == mi["model_sha256"],
                same_configuration_as_the_recorded_step=bool(old) and old[0].get("config_hash") == h)


# ---------------------------------------------------------------- structural correspondence (allocation C): the recorded recipes of tools/pe2_cc.py (b_ref, b_xc2) applied to ENG-R
def build_struct(ident):
    kind, size = ident.split(":"); work = os.path.join(BUILD, "struct", kind + "_" + size); r, c, k = F.SIZES[size]; recs = []; m = {}; real = [ENGR, SNAPR + "mx_cell.v", SNAPR + "win2f32.v"]; absd = [ENGR, STUBS]
    if kind == "ref":
        for tag, src, w in (("concrete56", real, 56), ("abstract56", absd, 56), ("concrete48", real, 48)):
            m[tag], rb = CC.js10(work, tag, [CTOP] + src, "ctl_top_c", F.params(size, w)); recs += F.records(rb, size)
    elif kind == "refneg":                                          # negative control of the comparison: the abstraction elaborated with ONE engine parameter changed (CARB = 0); no provenance record is made for the deliberately wrong side
        m["concrete56"], rb = CC.js10(work, "concrete56", [CTOP] + real, "ctl_top_c", F.params(size, 56)); recs += F.records(rb, size)
        m["wrong"], _ = CC.js10(work, "wrong", [CTOP] + absd, "ctl_top_c", dict(F.params(size, 56), CARB=0))
    elif kind == "inst":                                            # the instrumented copy used by the job-length checks against the plain engine, both on the abstraction
        m["plain"], rb = CC.js10(work, "plain", [CTOP] + absd, "ctl_top_c", F.params(size, 56)); recs += F.records(rb, size)
        m["inst"], rb = CC.js10(work, "inst", [CTOP, inst(JL, "jl"), STUBS], "ctl_top_c", F.params(size, 56), defs="-DPD_JL"); recs += F.records(rb, size)
    elif kind == "xc":
        for w in (48, 56):
            m[w], rb = CC.js10(work, f"x_{w}", [ENGR, LEAF], "mx_stream_r", dict(F.params(size, w), PART=1), pre="opt_clean"); recs += F.records(rb, size)
    h, label = CP.combine(recs)
    return dict(mods=m, label=label, hash=h, size=size, kind=kind, findings=[], el={}, cuts=[], defines=[], sha="-", model=None)


def ex_struct(b):
    kind = b["kind"]; m = b["mods"]; r, c, k = F.SIZES[b["size"]]; brief = CC.brief
    if kind in ("ref", "refneg", "inst"):
        pairs = {"ref": [("concrete56", "abstract56"), ("concrete56", "concrete48")], "refneg": [("concrete56", "wrong")], "inst": [("plain", "inst")]}[kind]; cl = {t: S.closure(m[t], root_outputs=ROOTS)[0] for t in m}; out = {t: brief(v) for t, v in cl.items()}; ok = True; diffs = []
        for a_, b_ in pairs:
            same, diff = S.same(cl[a_], cl[b_]); out[f"{a_}_equals_{b_}"] = same; ok = ok and same; diffs += diff[:6]
        sane = all(v["state_elements"] > 20 and len(v["roots"]) == len(ROOTS) and v["free_unnamed"] == 0 and not v["problems"] for v in cl.values())
        if not sane: raise X.Infra("closure not well formed: " + json.dumps({t: (v["state_elements"], len(v["roots"]), v["free_unnamed"], v["problems"][:3]) for t, v in cl.items()}))
        return ("PASS" if ok else "FAIL"), 0, dict(out, differences=diffs[:10], roots=ROOTS, detail=str(diffs[:3]) if not ok else "")
    # xc: the recipe of the recorded xc2_* checks (tools/pe2_cc.py b_xc2), unchanged, on ENG-R; plus the valid / first chain and the enables of the cells
    pat = r"^acc_w\[\d+\]\[(\d+)\]$"; gen = lambda n: (lambda mm: n[:mm.start(1)] + "*" + n[mm.end(1):] if mm else n)(re.search(pat, n)); res = {}
    sinks = [r"\.u_cell\.(a_s|b_s|v_s|f_s|en_s|rst_s)$", r"\.u_conv\.(ebase_s|fl_s)$"]
    for w in (48, 56):
        mod = m[w]; cl, N = S.closure(mod, root_outputs=ROOTS + ["out_data", "out1_data"], root_nets=sinks, relabel=gen); N0 = S.Net(mod); cols = {}; bad = []; nn = mod["netnames"]
        for nm, bits in sorted(N0.nets(r"g_conv\[\d+\]\.u_conv\.acc_s$").items()):
            j = int(re.search(r"g_conv\[(\d+)\]", nm).group(1)); okb, d = S.bit_uniform(N0, bits, pat)
            fl = sorted(int(re.match(r"acc_w\[(\d+)\]", lf[1]).group(1)) for lf in N0.leaves(bits[0]) if lf[0] == "free" and lf[1].startswith("acc_w[")); rows = [i // c for i in fl]; colset = {i % c for i in fl}
            other = sorted(lf[1] for lf in N0.leaves(bits[0]) if lf[0] == "free" and not lf[1].startswith("acc_w["))      # a converter's accumulator input must depend on NO other free value (no other cell or converter output)
            for rr in range(r):
                if nn[f"acc_w[{rr * c + j}]"]["bits"] != nn[f"g_row[{rr}].g_col[{j}].u_cell.acc_l"]["bits"]:
                    rows = ["alias mismatch"]
            if not (okb and len(bits) == w and rows == list(range(r)) and colset == {j} and not other):
                bad.append((j, d, rows[:4], sorted(colset)[:4], other[:3]))
            cols[j] = d["generic_signature"]
        lcache = {}
        def freeleaf(b_):
            if b_ not in lcache: lcache[b_] = any(lf[0] == "free" for lf in N0.leaves(b_))
            return lcache[b_]
        chain = []                                                  # the valid / first chain: cell (i, j) receives the valid and first of cell (i, j - 1); a cell's enable and reset depend on no cell or converter output
        for i in range(r):
            for jc in range(c):
                u = f"g_row[{i}].g_col[{jc}].u_cell."
                if jc and (nn[u + "v_s"]["bits"] != nn[f"g_row[{i}].g_col[{jc - 1}].u_cell.v_l"]["bits"] or nn[u + "f_s"]["bits"] != nn[f"g_row[{i}].g_col[{jc - 1}].u_cell.f_l"]["bits"]):
                    chain.append((i, jc, "valid / first not from the left neighbour"))
                for s_ in ("en_s", "rst_s") + (("v_s", "f_s") if jc == 0 else ()):
                    if any(freeleaf(b_) for b_ in nn[u + s_]["bits"] if isinstance(b_, int)):
                        chain.append((i, jc, s_ + " depends on a cell or converter output"))
        res[w] = dict(closure=cl, cols=cols, bad=bad, chain=chain, cells=len(N0.nets(r"\.u_cell\.a_s$")), converters=len(cols), problems=cl["problems"] + N0.problems)
    same, diff = S.same(res[48]["closure"], res[56]["closure"])
    ok = same and all(not res[w]["bad"] and not res[w]["chain"] and res[w]["cells"] == r * c and res[w]["converters"] == c and not res[w]["problems"] for w in (48, 56)) and res[48]["cols"] == res[56]["cols"]
    return ("PASS" if ok else "FAIL"), 0, dict(interconnect_identical_w48_w56=same, differences=diff[:10], converter_input_bit_uniform_from_the_accumulators_of_its_column_only=dict(w48=not res[48]["bad"], w56=not res[56]["bad"], failures=(res[48]["bad"] + res[56]["bad"])[:3]),
                                              valid_first_chain_and_enables=dict(w48=not res[48]["chain"], w56=not res[56]["chain"], failures=(res[48]["chain"] + res[56]["chain"])[:5]), cells=res[48]["cells"], converters=res[48]["converters"],
                                              w48=brief(res[48]["closure"]), w56=brief(res[56]["closure"]), detail=str((res[48]["bad"] + res[56]["bad"] + res[48]["chain"] + res[56]["chain"] + diff)[:3]) if not ok else "")


# ---------------------------------------------------------------- reproducibility executions (allocation RP): the recorded recipes at the committed source location, in a FRESH build directory
def s3_ledger():
    L = [json.loads(l) for l in open(os.path.join(ROOT, "results", "pe2_s3", "ledger.jsonl"))]; pl = {(e["id"], e["key"]): e for e in L if e["event"] == "planned"}
    return {pl[(e["id"], e["key"])]["name"]: (pl[(e["id"], e["key"])], e) for e in L if e["event"] == "result" and (e["id"], e["key"]) in pl}


def hist_manifest(name, kind="sim"):
    return json.load(open(os.path.join(ROOT, "results", "pe2_s3", "manifests", f"{kind}__{name}.json")))


def ex_rp(p):
    import pe2_s3 as T, pe2_s3_plan as PL
    kind = p["model"].split(":")[1]; H = s3_ledger(); hp, hr = H[p["historical"]]; name = p["name"]; cmp_ = {}
    T.BUILD = os.path.join(BUILD, "rp"); T.RES = RES; T.STAGE = STAGE                                     # a fresh build tree: nothing of the Stage 3 build cache is reused; the tools read T.ENGR = the committed location
    led = V.Ledger(STAGE, dict(sim=2, synth=1), os.path.join(RES, "rp_ledger.jsonl")); assert os.path.normpath(T.ENGR) == os.path.normpath(os.path.join(ROOT, ENGR)) and os.path.exists(T.MON)
    if kind in ("sim_tied", "sim_ref"):
        orig = {q["name"]: q for q in PL.sim()}[p["original"]]
        if kind == "sim_tied":
            out, info = T.legacy_run(led, orig, name, T.s1_suite(), lambda q: H[p["reference"]][1])
        else:
            import pe2_s3_directed as D
            out, info = D.run(led, orig, name)
        mine = [e for e in led.lines() if e.get("name") == name]; npl = [e for e in mine if e["event"] == "planned"][-1]; nres = [e for e in mine if e["event"] == "result"][-1]
        keys = T.CMP if kind == "sim_tied" else ("script_sha256", "log_sha256", "summary", "obs", "findings")
        cmp_ = {k_: nres.get(k_) == hr.get(k_) for k_ in keys}; cmp_["config_label"] = npl.get("config_label") == hp.get("config_label"); cmp_["config_hash"] = npl.get("config_hash") == hp.get("config_hash")
        cmp_["read_back_engine_parameters"] = npl.get("read_back", {}).get("engine") == hp.get("read_back", {}).get("engine")
        nm = json.load(open(os.path.join(RES, "manifests", f"sim__{name}.json"))); hm = hist_manifest(p["historical"]); es, eh = nm["config"]["engine_source"], hm["config"]["engine_source"]
        cmp_["generated_engine_copy_sha256"] = es["derived_sha256"] == eh["derived_sha256"]; cmp_["engine_source_sha256"] = es["original_sha256"] == eh["original_sha256"]; cmp_["substitutions_and_defines"] = es["substitutions"] == eh["substitutions"]
        mon = "tb/pe2_s3/engr_mon.vh"; known = (hm["sources"].get(mon), nm["sources"].get(mon)) if kind == "sim_tied" else None      # DECLARED difference (docs/239 section 5): the monitors were corrected after every tied-off run (commits 8991b8f and before); the tied run of Stage 3 used the earlier monitor text
        drop = (lambda d: {k_: v for k_, v in (d or {}).items() if not (known and os.path.basename(k_) == "engr_mon.vh")})
        cmp_["include_hashes"] = drop(es.get("includes")) == drop(eh.get("includes"))
        hs = {os.path.basename(k_): v for k_, v in hm["sources"].items() if not k_.startswith("build/pe2_s3/") and os.path.basename(k_) not in ("pe2_s3.py", "pe2_s3_directed.py")}; ns = {os.path.basename(k_): v for k_, v in nm["sources"].items() if not k_.startswith("build/pe2_s3f/") and os.path.basename(k_) not in ("pe2_s3.py", "pe2_s3_directed.py")}
        cmp_["other_source_hashes"] = drop(hs) == drop(ns)
        data = dict(outcome=out, info=info[:300], compared_with=p["historical"], equal=cmp_, engine_source_path_now=es["derived_from"], engine_source_path_then=eh["derived_from"], config_label=npl.get("config_label"), config_hash=npl.get("config_hash"),
                    wall=nres.get("wall"), tools_changed_since=["tools/pe2_s3.py (closed-stage guard; restored MON, AUTO)"], declared_difference_monitor_sha256_then_now=known, manifest_command_note="the manifest's command string is the Stage 3 recipe's; the command actually run is `python3 tools/pe2_s3f.py run RP`", detail=str([k_ for k_, v in cmp_.items() if not v]))
        if out not in ("PASS", "FAIL", "MISMATCH"): raise X.Infra(f"{out}: {info[:900]}")
        return ("PASS" if out == "PASS" and all(cmp_.values()) else "FAIL"), 1, data
    # synthesis: the recorded recipe of tools/pe2_s3_synth.py (generic flow of Stage 2), text unchanged, reading the committed source location
    top = "mx_stream_r"; w = 56; q = F.params("16x16k128", w); work = os.path.join(BUILD, "rp", "synth", name); os.makedirs(work, exist_ok=True); srcs = [ENGR, SNAPR + "mx_cell.v", SNAPR + "win2f32.v"]; rb = os.path.join(work, "rb.json")
    man = V.manifest(STAGE, "synth__" + name, [os.path.join(ROOT, s) for s in srcs + ["tools/pe2_s3f.py"]], dict(design=top, W=w, size="16x16k128", params=q), f"python3 tools/pe2_s3f.py run RP", out=os.path.join(RES, "manifests"))
    text = open(os.path.join(ROOT, srcs[0])).read()
    for a_, b_ in q.items():
        text, k_ = re.subn(r"(parameter\s+" + a_ + r"\s*=\s*)[^,)\n]+", lambda mm: mm.group(1) + str(b_), text); assert k_ == 1, (a_, k_)
    gen = os.path.join(work, os.path.basename(srcs[0])); open(gen, "w").write(text)
    ys = f"read_verilog -sv {gen} {srcs[1]} {srcs[2]}\nhierarchy -top {top}\nproc\nwrite_json {rb}\nflatten\nsynth -top {top}\nabc -g NAND\nopt_clean\ntee -o {work}/ltp.txt ltp -noff\ntee -o {work}/stat.txt stat\n"
    open(os.path.join(work, "run.ys"), "w").write(ys); t0 = time.time(); r = subprocess.run(["yosys", "-q", "-s", os.path.join(work, "run.ys")], capture_output=True, text=True, cwd=ROOT)
    if r.returncode: raise X.Infra("yosys: " + (r.stdout + r.stderr)[-1200:])
    par = CP.parse_yosys_json(rb); os.remove(rb); h, lab = CP.combine(F.records(par, "16x16k128", mods=(top,)))
    st = open(f"{work}/stat.txt").read(); lt = open(f"{work}/ltp.txt").read()
    cells = {a: int(b) for b, a in re.findall(r"^\s+(\d+)\s+(\$_\w+_|\$\w+)\s*$", st, re.M)}; tot = re.search(r"^\s+(\d+) cells$", st, re.M); ltp = re.search(r"Longest topological path in \S+ \(length=(\d+)\)", lt)
    new = dict(cells_total=int(tot.group(1)) if tot else None, flip_flops=sum(v for k_, v in cells.items() if "DFF" in k_), cells_by_type=dict(sorted(cells.items(), key=lambda kv: -kv[1])[:14]), longest_topological_path=int(ltp.group(1)) if ltp else None)
    hm = hist_manifest(p["historical"], "synth"); cmp_ = {k_: new[k_] == hr.get(k_) for k_ in new}; cmp_["config_label"] = lab == hp.get("config_label"); cmp_["config_hash"] = h == hp.get("config_hash")
    cmp_["engine_source_sha256"] = hm["sources"].get("rtl/matrix/mx_stream_r.v") == man["sources"].get(ENGR); cmp_["cell_and_converter_source_sha256"] = all(hm["sources"].get(s) == man["sources"].get(s) for s in srcs[1:])
    return ("PASS" if all(cmp_.values()) else "FAIL"), 1, dict(new, compared_with=p["historical"], equal=cmp_, config_label=lab, config_hash=h, seconds=round(time.time() - t0, 1), manifest=man["name"], engine_source_path_now=ENGR,
                                                              engine_source_path_then="rtl/matrix/mx_stream_r.v", recipe="tools/pe2_s3_synth.py at cb2eeb2, the same Yosys script text", detail=str([k_ for k_, v in cmp_.items() if not v]))


# ---------------------------------------------------------------- preflight
def pre_committed():
    f = []; g = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout
    try:
        if json.loads(g("show", "HEAD:results/pe2_s3f/plan.json"))["checks"] != plan(): f.append("results/pe2_s3f/plan.json in HEAD is not the plan of this runner")
    except Exception:
        f.append("results/pe2_s3f/plan.json is not committed")
    if not g("log", "--format=%H", "-1", "--", "docs/239_pe2_stage3_final_completion_preregistration.md").strip(): f.append("the preregistration docs/239 is not committed")
    dirty = g("status", "--short", "--", "tools", "formal", "pe2", "tb", "docs/239_pe2_stage3_final_completion_preregistration.md").strip()
    if dirty: f.append("uncommitted changes in the tools, the harness, the bench or the preregistration: " + dirty[:300])
    return f


def pre_prior(alloc):
    def check():
        f = []
        if alloc == "B":
            got = {e["name"]: e["class"] for e in (json.loads(l) for l in open(os.path.join(ROOT, "results", "pe2_s3c", "ledger.jsonl"))) if e["event"] == "result"}
            f += [f"recorded prerequisite {n}: {got.get(n)}" for n in ("rc_life_base_64x64k128", "rc_life_ind_64x64k128") if got.get(n) != "PASS"]
            man = json.load(open(os.path.join(ROOT, "results", "pe2_s3c", "manifests", "formal__rc_life_ind_64x64k128.json")))["sources"]      # group L was proved on THESE bytes of the engine, the environment, the abstraction and the property list
            f += [f"group L was established on another {s}" for s in (ENGR, TOP, STUBS, "formal/pe2_pd/cell_ctl.vh", C.FC + "life_list.vh") if man.get(s) != CP.sha(os.path.join(ROOT, s))]
        if alloc == "A":
            H = s3_ledger(); f += [f"recorded step {n}: {H.get(n, (0, {}))[1].get('outcome')}" for n in STEP_OF.values() if H.get(n, (0, {}))[1].get("outcome") != "ESTABLISHED"]
        if alloc.startswith("RP"):
            H = s3_ledger(); want = {"c1r_s64_split_shared__r2": "PASS", "c1o_s64_split_shared__r2": "PASS", "sc_c_64_tmix": "PASS", "y_mx_stream_r_w56": "REPORTED"}
            f += [f"historical record {n}: {H.get(n, (0, {}))[1].get('outcome')}" for n, o in want.items() if H.get(n, (0, {}))[1].get("outcome") != o]
            if shutil.which("verilator") is None: f.append("verilator: absent")
            if alloc == "RP1" and os.path.exists(os.path.join(BUILD, "rp")): f.append("build/pe2_s3f/rp exists: the reproducibility build tree must be fresh")
            try:
                V.snapshot()
            except Exception as e:
                f.append(f"pinned snapshot: {e}")
        old = {json.loads(l)["name"] for l in open(os.path.join(ROOT, "results", "pe2_s3", "formal_attempts.jsonl"))} | set(s3_ledger()) | {e["name"] for e in (json.loads(l) for l in open(os.path.join(ROOT, "results", "pe2_s3c", "ledger.jsonl"))) if e["event"] == "attempt"}
        return f + [f"{p['name']}: a name already used in an earlier campaign" for p in plan() if p["allocation"] == alloc and p["name"] in old]
    return check


def run(alloc):
    P = [p for p in plan() if p["allocation"] == alloc]; b = X.Batch(STAGE, os.path.join(RES, "ledger.jsonl"), ALLOC); built = {}
    def pre_build():
        f = []
        for m in dict.fromkeys(p["model"] for p in P):               # every model and every structural elaboration of the batch, before the first job
            if m.startswith("rp:"): continue
            try:
                built[m] = build_s3(m) if m.startswith("s3:") else build_props(m) if m in MODELS else build_struct(m); f += built[m]["findings"]
            except Exception as e:
                f.append(f"model {m}: BUILD FAILED: {type(e).__name__}: {e}"[-700:])
        return f
    def job(p):
        def execute(ctx):
            if p["mode"] == "execution":
                return ex_rp(p)
            m = built[p["model"]]; common = dict(config_label=m["label"], config_hash=m["hash"], size=m["size"], mode=p["mode"])
            if p["mode"] == "structural":
                stt, cost, d = ex_struct(m); return stt, cost, dict(common, solver="none: Yosys elaboration and structural signatures", **d)
            man = V.manifest(STAGE, "formal__" + p["name"], [os.path.join(ROOT, x) for x in ["tools/pe2_s3f.py", "tools/pe2_s3c.py", "tools/pe2_exec.py", "tools/pe2_s3_formal.py", "tools/vinfra.py", "tools/cprov.py", CP.MAP_FILE_S3, CP.CAND_FILE,
                             ENGR, TOP, STUBS, "formal/pe2_pd/cell_ctl.vh", PROPS, C.FC + "life_list.vh", F.F3 + "engr_props.vh"]],
                             dict({k: v for k, v in p.items() if k != "name"}, model_sha256=m["sha"], cuts=m["cuts"], defines=m["defines"]), f"python3 tools/pe2_s3f.py run {alloc}", out=os.path.join(RES, "manifests"))
            stt, cost, d = V.smtbmc(m["model"], p["mode"], p["depth"], p["limit"])
            if p.get("expect") == "NEGATIVE" and stt == "FAIL" and [a for a in d["asserts_failed"] if not a.endswith("p_canary")]:
                raise X.Infra(f"negative control: assertions other than the false one failed: {d['asserts_failed'][:6]}")      # a control must be found for its own reason
            if p["mode"] == "cover" and (stt == "FAIL" or (stt == "PASS" and (d["covers_unreached"] or len(d["covers_reached"]) != m["el"]["covers"]))): stt = "VACUOUS"
            extra = {k: m[k] for k in ("recorded_step", "recorded_step_model_sha256", "same_model_as_the_recorded_step", "same_configuration_as_the_recorded_step") if k in m}
            return stt, cost, dict(common, manifest=man["name"], model_sha256=m["sha"], elaborated=m["el"], cuts=m["cuts"], defines=m["defines"], depth=p["depth"], detail=str(d.get("asserts_failed") or d.get("covers_unreached") or d.get("tail") or ""),
                                   **extra, **{k: d[k] for k in ("command", "covers_reached", "covers_unreached", "asserts_failed", "cover_steps") if k in d})
        return dict(name=p["name"], allocation=alloc, limit=p["limit"], kind={"execution": "reproducibility", "structural": "structural"}.get(p["mode"], "formal"), expect=p.get("expect", "PASS"), essential=p["essential"], needs=p.get("needs", []), execute=execute,
                    info=dict(model=p["model"], mode=p["mode"], depth=p["depth"]))
    out = b.run([job(p) for p in P], checks=[C.pre_tools, pre_committed, pre_prior(alloc), pre_build])
    print(json.dumps(b.accounting()[alloc]))
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "plan":
        os.makedirs(RES, exist_ok=True); json.dump(dict(stage=STAGE, allocations=ALLOC, models={k: dict(include=PROPS, defines=v[0], size="64x64k128", cuts=v[1], expect=v[2], converted_group_L=v[3]) for k, v in MODELS.items()},
                                                    base_case_of_recorded_step=STEP_OF, structural_roots=ROOTS, reproducibility=RP, checks=plan()), open(os.path.join(RES, "plan.json"), "w"), indent=1)
        print(len(plan()), {a_: sum(p["limit"] for p in plan() if p["allocation"] == a_) for a_ in ALLOC})
    elif a[0] == "run" and len(a) == 2 and a[1] in ("A", "B", "C", "D", "RP"):
        for x in (("RP1", "RP2", "RP3") if a[1] == "RP" else (a[1],)): run(x)
    else:
        sys.exit(__doc__)
