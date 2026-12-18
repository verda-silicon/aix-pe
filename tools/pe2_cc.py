#!/usr/bin/env python3
"""PE-2 full-candidate formal campaign (owner: docs/203 item 8, docs/210 item 3; preregistration docs/212). Structural checks and solver checks only: no simulation, no synthesis, no functional RTL change.

    python3 tools/pe2_cc.py list             the preregistered plan -> results/pe2_cc/plan.json (nothing elaborated)
    python3 tools/pe2_cc.py run name [...]   the named checks, each ONCE, in the order given

Limits (enforced here): 13 structural checks, 8 solver checks, 7,200 solver-seconds in all, at most 900 s per check; a name is never run twice (also after a crash: results/pe2_cc/attempts.jsonl is written first);
a timed-out check is never run again; no retry, no contingency.
CONFIGURATION PROVENANCE (tools/cprov.py, CP-1 to CP-8 of docs/189): no engine parameter value is typed in this file. Every value comes from the candidate file through the parameter map, except the DECLARED
differences (reduced size; W = 56, the design direction under comparison; TW = 8 on the comparison side of the tag-width checks). Every model's parameters are READ BACK from the elaboration the check itself
uses (a JSON written inside the check's own Yosys script before `flatten`) and compared with the candidate BEFORE the comparison or the solver starts. A configuration that is refused is not verified.
STOP RULE: an outcome that shows a defect of the infrastructure (ERROR, AUDIT FAILED, REFUSED: CONFIGURATION) stops the campaign: no further name is started. A substantive outcome (NOT ESTABLISHED,
TIMEOUT, VACUITY) is recorded and the remaining, independent checks are still run once each.
The recipes of the comparisons are those of the recorded checks (tools/pe2_fc.py kinds idnc, ref, xc2; tools/pe2_fr.py correspondence models), which are imported, not edited."""
import hashlib, json, os, re, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__)]
import vinfra as V, cprov as CP, pe2_pd as PD, pe2_fr as FR, pe2_fc_struct as S

STAGE = "pe2_cc"; BUDGET = dict(formal=7200); MAXT = 900; MAX_STRUCT = 13; MAX_SOLVER = 8
RES = os.path.join(ROOT, "results", STAGE); BUILD = os.path.join(ROOT, "build", STAGE)
SNAPR = PD.SNAPR; INST = PD.INST; F = "formal/pe2_fc/"; FP = "formal/pe2_pd/"; HARN = FR.HARN; STUBS = FR.STUBS; CTRL = PD.CTRL
SIZES = {"4x4k4": (4, 4, 4), "16x16k128": (16, 16, 128), "64x64k128": (64, 64, 128)}
DESIGN = {"mx_stream": SNAPR + "mx_stream.v", "mx_cell": SNAPR + "mx_cell.v", "win2f32": SNAPR + "win2f32.v"}          # the design modules of the isolated engine (mx_feed is not part of it)
HARNESS = {"fc_top", "ctl_top_c", "mxs_fv"}                                                                              # verification tops: their parameters are what the plan passes, not design parameters
CAND_SHA = "305a637633c13249658ed14c2a2b12fed7113220db7e7f89af11f0564ddc2c28"; MAP_SHA = "e04f1eb62c9faedd0e03b09e2b04d9be1fecd221d6291976e794cd9bb37d9a13"      # preregistered (docs/212)
TAGRX = r"(^|[ .\\])(tag0|tag1|ptag|stag|out_tag|out1_tag|o1t|pd_qt|qt)(\[|$| )"                                         # the tag path of the engine, the harness's copy of out1_tag, the ghost tag queues
W56 = "the selected design direction under comparison: W = 56 (B56); the candidate and production default is W = 48"
TW8 = "the historical formal configuration, TW = 8 (erratum E-TW): the comparison side of a tag-width check, never labelled candidate"
lg = lambda x: (x - 1).bit_length() + 1
STOPPING = ("ERROR", "AUDIT FAILED", "REFUSED: CONFIGURATION")


# ---------------------------------------------------------------- configuration: values, sources, declared differences
def engine_params(size, w=48, tw=None, declare_tw=True, cand=None):
    """-> (parameters to pass, intent {param: (source, note)}, declared differences {param: reason})"""
    r, c, k = SIZES[size] if isinstance(size, str) else size; cv = (cand or CP.candidate())["values"]["mx_stream"]; p = {}; it = {}; dd = {}
    for n, v in (("R", r), ("C", c), ("KMAX", k), ("RW", lg(r)), ("CW", lg(c)), ("KW", lg(k))):
        p[n] = v
        if v == cv[n]:
            it[n] = ("candidate", "equals the candidate value; taken through the parameter map")
        else:
            it[n] = ("override", f"declared reduced size {r}x{c}, KMAX {k}"); dd[n] = f"declared reduced size {r}x{c}, KMAX {k}"
    if k != cv["KMAX"]:
        dd["AW"] = "the module default AW = KMAX follows the declared reduced KMAX"
    for n in ("NC", "NCB", "CARB", "NBW", "TW"):
        p[n] = cv[n]; it[n] = ("candidate", "taken through the parameter map")
    p["W"] = w
    if w == cv["W"]:
        it["W"] = ("candidate", "equals the candidate value")
    else:
        it["W"] = ("override", W56); dd["W"] = W56
    it["PART"] = ("harness", "fixed to 1 by the harness top or by the check's recipe")
    if tw is not None:
        p["TW"] = tw
        if declare_tw:
            it["TW"] = ("override", TW8); dd["TW"] = TW8
    return p, it, dd


def records(rb, it, dd, design=None, cand=None, expect_sha=CAND_SHA):
    """consistency of EVERY design module of one elaboration against the candidate; raises CP.Refused. -> [records]"""
    design = design or DESIGN; cand = cand or CP.candidate(); out = []; top = next(iter(design))
    extra = sorted(set(rb) - set(design) - HARNESS)
    if extra:
        raise CP.Refused(f"parameterized modules outside the design list and the harness tops: {extra}")
    if len(rb.get(top, [])) != 1:
        raise CP.Refused(f"{top}: {len(rb.get(top, []))} elaborated variants in one model, exactly one expected")
    for mod, src in design.items():
        decl = CP.declared_parameters(src if os.path.isabs(src) else os.path.join(ROOT, src), mod)
        for v in rb.get(mod, []):
            leaf = mod != top
            out.append(CP.consistency(mod, v, {a: b for a, b in it.items() if not leaf or a in ("W", "S")}, decl, cand, {a: b for a, b in dd.items() if not leaf or a in ("W", "S")}, expect_candidate_sha=expect_sha))
    return out


def brief_cfg(recs):
    return [dict(module=r["module"], label=r["label"], config_hash=r["config_hash"], values={a: b["value"] for a, b in r["parameters"].items()}, not_equal={a: b["status"] for a, b in r["parameters"].items() if b["status"] != "EQUAL"}) for r in recs]


# ---------------------------------------------------------------- elaboration with read-back
def js10(work, tag, reads, top, params, pre="opt_clean -purge", defs="", front=None, pre_lines=()):
    """one model: read, parameters, elaborate, WRITE THE UNFLATTENED JSON (the read-back), flatten, reduce, write the flattened JSON. -> (flattened module, {module: [parameter sets]})"""
    os.makedirs(work, exist_ok=True); o = os.path.join(work, tag + ".json"); rb = os.path.join(work, tag + ".rb.json")
    par = f"chparam {' '.join(f'-set {a} {b}' for a, b in params.items())} {top}\n" if params else ""
    FR.ys(f"read_verilog -formal -sv {defs} {' '.join(reads)}\n" + "".join(l + "\n" for l in pre_lines) + f"{par}{front or f'hierarchy -top {top}' + chr(10) + 'proc'}\nwrite_json {rb}\nflatten\n{pre}\nwrite_json {o}\n", work, tag)
    r = CP.parse_yosys_json(rb); os.remove(rb)                         # the unflattened JSON is large and reproducible; its parameter content is kept in the ledger line
    return S.load(o), r


def tag_in_cone(cl, N):
    """elements of the tag path among the state, memories and inputs of a closure -> sorted names"""
    return sorted({k for k in cl["state"] if re.search(TAGRX, k)} | {"input " + v[1] for v in N.sig.values() if isinstance(v, tuple) and v and v[0] == "in" and re.search(TAGRX, v[1])})[:12]


def twi_compare(m_new, m_old):
    """the property cone (every property cell's inputs, and all state and memories behind them) of two models: identical? does the first contain any element of the tag path?"""
    a, Na = S.closure(m_new, property_roots=True); b, Nb = S.closure(m_old, property_roots=True)
    ra, rb_ = sorted(a["roots"].values()), sorted(b["roots"].values()); st = sorted(k for k in set(a["state"]) | set(b["state"]) if a["state"].get(k) != b["state"].get(k))
    same = ra == rb_ and not st and a["problems"] == b["problems"]
    sig = lambda c: hashlib.sha256(json.dumps([sorted(c["roots"].values()), c["state"]], sort_keys=True).encode()).hexdigest()
    return dict(identical=same, properties=[a["properties"], b["properties"]], state_elements=[a["state_elements"], b["state_elements"]], state_that_differs=st[:8], roots_equal=ra == rb_, signature_new=sig(a), signature_old=sig(b),
                tag_path_in_the_cone_new=tag_in_cone(a, Na), tag_path_in_the_cone_old=tag_in_cone(b, Nb), problems=a["problems"][:5], free_unnamed=[a["free_unnamed"], b["free_unnamed"]])


brief = lambda c: dict(roots=len(c["roots"]), state_elements=c["state_elements"], free_unnamed=c["free_unnamed"], problems=c["problems"][:5], signature=hashlib.sha256(json.dumps([c["roots"], c["state"]], sort_keys=True).encode()).hexdigest())


# ---------------------------------------------------------------- structural checks: build (elaborate + read back + consistency) -> (records, model info, execute)
def b_idnc(p, work):
    absd = [SNAPR + "mx_stream.v", FP + "stubs.sv"]; T = F + "ctl_top_c.sv"; recs = []; mods = {}
    for w in (48, 56):
        q, it, dd = engine_params(p["size"], w); mods[w], rb = js10(work, f"ctl_{w}", [T] + absd, "ctl_top_c", q); recs += records(rb, it, dd)
    def ex():
        a, _ = S.closure(mods[48], root_outputs=CTRL); b, _ = S.closure(mods[56], root_outputs=CTRL); same, diff = S.same(a, b)
        ok = same and a["state_elements"] > 20 and len(a["roots"]) == len(CTRL) and a["free_unnamed"] == 0
        return "ESTABLISHED" if ok else "NOT ESTABLISHED", dict(w48=brief(a), w56=brief(b), identical=same, differences=diff[:10])
    return recs, {}, ex


def b_idncneg(p, work):
    absd = [SNAPR + "mx_stream.v", FP + "stubs.sv"]; T = F + "ctl_top_c.sv"
    q, it, dd = engine_params(p["size"], 48); ma, rb = js10(work, "ctl_48_cand", [T] + absd, "ctl_top_c", q); recs = records(rb, it, dd)
    q8, it8, dd8 = engine_params(p["size"], 56, tw=8, declare_tw=False); mb, rb8 = js10(work, "ctl_56_tw8", [T] + absd, "ctl_top_c", q8)
    try:                                                              # first as the earlier tools presented it: TW typed in, nothing declared. It must be REFUSED on the elaborated value
        records(rb8, dict(it8, TW=("override", "typed in; no plan entry declares it")), dd8); refusal = None
    except CP.Refused as e:
        refusal = dict(reasons=e.record["refused"], label=e.record["label"], config_hash=e.record["config_hash"])
    _, it8d, dd8d = engine_params(p["size"], 56, tw=8); recs += records(rb8, it8d, dd8d)      # then with the difference DECLARED: only so may the structural comparison be made at all
    def ex():
        a, _ = S.closure(ma, root_outputs=CTRL); b, _ = S.closure(mb, root_outputs=CTRL); same, diff = S.same(a, b)
        found = (not same) and refusal is not None and len(refusal["reasons"]) == 1 and "mx_stream.TW: elaborated 8" in refusal["reasons"][0] and any("out_tag" in d or "tag" in d for d in diff)
        return "CANARY FOUND (non-vacuous)" if found else "VACUITY: CANARY NOT FOUND", dict(provenance_refusal_of_the_undeclared_side=refusal, structurally_identical=same, differences=diff[:10], candidate_side=brief(a), tw8_side=brief(b))
    return recs, {}, ex


def b_ref(p, work):
    real = [SNAPR + "mx_stream.v", SNAPR + "mx_cell.v", SNAPR + "win2f32.v"]; absd = [SNAPR + "mx_stream.v", FP + "stubs.sv"]; T = F + "ctl_top_c.sv"; recs = []; m = {}
    for tag, src, w in (("concrete", real, 48), ("abstract", absd, 48), ("concrete56", real, 56)):
        q, it, dd = engine_params(p["size"], w); m[tag], rb = js10(work, tag, [T] + src, "ctl_top_c", q); recs += records(rb, it, dd)
    def ex():
        a, _ = S.closure(m["concrete"], root_outputs=CTRL); b, _ = S.closure(m["abstract"], root_outputs=CTRL); a56, _ = S.closure(m["concrete56"], root_outputs=CTRL)
        same, diff = S.same(a, b); same56, diff56 = S.same(a, a56)
        ok = same and same56 and a["state_elements"] > 20 and len(a["roots"]) == len(CTRL) and a["free_unnamed"] == 0 == b["free_unnamed"]
        return "ESTABLISHED" if ok else "NOT ESTABLISHED", dict(concrete_w48=brief(a), abstraction_w48=brief(b), concrete_w56=brief(a56), concrete_equals_abstraction=same, concrete_w48_equals_concrete_w56=same56, differences=(diff + diff56)[:10])
    return recs, {}, ex


def b_xc2(p, work):
    r, c, k = SIZES[p["size"]]; recs = []; mods = {}
    for w in (48, 56):
        q, it, dd = engine_params(p["size"], w); mods[w], rb = js10(work, f"x_{w}", [SNAPR + "mx_stream.v", F + "stubs_leaf.sv"], "mx_stream", dict(q, PART=1), pre="opt_clean"); recs += records(rb, it, dd)
    def ex():                                                         # the recipe of the recorded xc2_* checks (tools/pe2_fc.py, amendment FC-A1), unchanged
        pat = r"^acc_w\[\d+\]\[(\d+)\]$"; gen = lambda n: (lambda mm: n[:mm.start(1)] + "*" + n[mm.end(1):] if mm else n)(re.search(pat, n)); res = {}
        sinks = [r"\.u_cell\.(a_s|b_s|v_s|f_s|en_s|rst_s)$", r"\.u_conv\.(ebase_s|fl_s)$"]
        for w in (48, 56):
            mod = mods[w]; cl, N = S.closure(mod, root_outputs=CTRL + ["out_data", "out1_data"], root_nets=sinks, relabel=gen); N0 = S.Net(mod); cols = {}; bad = []
            for nm, bits in sorted(N0.nets(r"g_conv\[\d+\]\.u_conv\.acc_s$").items()):
                j = int(re.search(r"g_conv\[(\d+)\]", nm).group(1)); okb, d = S.bit_uniform(N0, bits, pat)
                fl = sorted(int(re.match(r"acc_w\[(\d+)\]", lf[1]).group(1)) for lf in N0.leaves(bits[0]) if lf[0] == "free" and lf[1].startswith("acc_w[")); rows = [i // c for i in fl]; colset = {i % c for i in fl}
                for rr in range(r):
                    if mod["netnames"][f"acc_w[{rr * c + j}]"]["bits"] != mod["netnames"][f"g_row[{rr}].g_col[{j}].u_cell.acc_l"]["bits"]:
                        rows = ["alias mismatch"]
                if not (okb and len(bits) == w and rows == list(range(r)) and colset == {j}):
                    bad.append((j, d, rows[:4], sorted(colset)[:4]))
                cols[j] = d["generic_signature"]
            res[w] = dict(closure=cl, cols=cols, bad=bad, cells=len(N0.nets(r"\.u_cell\.a_s$")), converters=len(cols), problems=cl["problems"] + N0.problems)
        same, diff = S.same(res[48]["closure"], res[56]["closure"])
        ok = same and not res[48]["bad"] and not res[56]["bad"] and res[48]["cols"] == res[56]["cols"] and res[48]["cells"] == r * c == res[56]["cells"] and res[48]["converters"] == c == res[56]["converters"] and not res[48]["problems"] and not res[56]["problems"]
        return "ESTABLISHED" if ok else "NOT ESTABLISHED", dict(interconnect_identical=same, differences=diff[:10], readout_bit_uniform_and_from_the_right_cells=dict(w48=not res[48]["bad"], w56=not res[56]["bad"], failures=(res[48]["bad"] + res[56]["bad"])[:3]),
                    readout_per_bit_function_identical_at_both_widths=res[48]["cols"] == res[56]["cols"], cells=res[48]["cells"], converters=res[48]["converters"], w48=brief(res[48]["closure"]), w56=brief(res[56]["closure"]))
    return recs, {}, ex


def b_twi(p, work):
    src = [F + "fc_top.sv", INST, FP + "stubs.sv"]; r, c, k = SIZES[p["size"]]; recs = []; m = {}
    for tag, tw in (("jl_cand", None), ("jl_tw8", 8)):                 # the model of the recorded jlc_* / jd_* checks (tools/pe2_fr.py jd_base: PD_JL, reset free), at the candidate's tag width and at 8
        q, it, dd = engine_params(p["size"], 48, tw); q.pop("W"); m[tag], rb = js10(work, tag, src, "fc_top", q, defs="-DPD_JL -DPD_RST_FREE", front="prep -top fc_top"); recs += records(rb, it, dd)
    if p.get("positive"):                                              # positive control of the detector: the S1 model, whose assertions g_tag0 / g_tag1 READ the tag path
        q, it, dd = engine_params(p["size"], 48); q.pop("W"); m["s1"], rb = js10(work, "s1_cand", src, "fc_top", q, defs="-DPD_S1", front="prep -top fc_top"); recs += records(rb, it, dd)
    def ex():
        out = twi_compare(m["jl_cand"], m["jl_tw8"]); want = 3 * r * c + 2 * r + 4 + 3 + 2      # assertions of the job-length model, three environment assumptions, two covers
        ok = out["identical"] and not out["tag_path_in_the_cone_new"] and not out["tag_path_in_the_cone_old"] and out["properties"] == [want, want] and out["state_elements"][0] > 20
        out["properties_expected"] = want
        if p.get("positive"):
            a, Na = S.closure(m["s1"], property_roots=True); out["positive_control_tag_path_found_in_the_S1_model"] = tag_in_cone(a, Na); ok = ok and bool(out["positive_control_tag_path_found_in_the_S1_model"])
        return "ESTABLISHED" if ok else "NOT ESTABLISHED", out
    return recs, {}, ex


# ---------------------------------------------------------------- solver checks
def _cached(ident, key, make):
    """one model per (kind, defines): a base case, its induction step and its cover run are solver runs on the SAME model file. The cache entry carries the key it was built under (C-6)"""
    work = os.path.join(BUILD, "models", ident); memo = os.path.join(work, "built.json")
    if os.path.exists(memo):
        d = json.load(open(memo))
        if d["key"] != key:
            raise V.InfraError(f"model cache {ident}: built under key {d['key']}, asked with {key}")
        if CP.sha(os.path.join(work, "model.smt2")) != d["model_sha256"]:
            raise V.InfraError(f"model cache {ident}: the model file changed after it was built")
        return d, work
    os.makedirs(work, exist_ok=True); d = make(work); d["key"] = key; d["model_sha256"] = CP.sha(os.path.join(work, "model.smt2")); json.dump(d, open(memo, "w")); return d, work


def b_s1c(p, work_unused):
    q, it, dd = engine_params(p["size"], 48); q.pop("W"); srcs = [F + "fc_top.sv", INST, FP + "stubs.sv"]; ident = "s1c_" + p["size"] + "".join("_" + d for d in p["defines"])
    def make(work):
        rb = os.path.join(work, "rb.json"); spec = dict(top="fc_top", sources=srcs, params=q, defines=p["defines"], post_prep=[f"write_json {rb}", "flatten", "opt_clean -purge"])
        el, _ = V.elaborate(spec, work); r = CP.parse_yosys_json(rb); os.remove(rb); return dict(el=el, rb=r)
    d, work = _cached(ident, CP.cache_key(CP.sources_closure(srcs), [os.path.join(ROOT, "tools", x) for x in ("pe2_cc.py", "cprov.py", "vinfra.py")], CP.H([q, p["defines"]])), make)
    recs = records(d["rb"], it, dd); f = V.audit(dict(expect=p["expect"], provenance=PD.PROV), d["el"])
    return recs, dict(model=os.path.join(work, "model.smt2"), el=d["el"], findings=f, model_sha256=d["model_sha256"], cache_key=d["key"], assumptions=sorted(d["el"]["assumes"])), None


def corr_base10(cfg, defs, work_unused):
    """tools/pe2_fr.py corr_base() with ONE added line, `write_json <rb>` between `prep` and `flatten`: the read-back of the elaboration the model is made from"""
    (r, c, k), ep, _, _ = FR.CFG[cfg]; q = dict(FR.eng(r, c, k), TW=ep["TW"]); d = " ".join("-D" + x for x in ["PD_S1"] + list(defs))
    work = os.path.join(BUILD, "corrbase", cfg + "".join("_" + x for x in defs)); il = os.path.join(work, "base.il"); js = os.path.join(work, "base.json"); rb = os.path.join(work, "rb.json")
    engdef = f"chparam -set NCB {ep['NCB']} -set CARB {ep['CARB']} -set NBW {ep['NBW']} mx_stream\n"
    if not os.path.exists(os.path.join(work, "ok")):
        FR.ys(f"read_verilog -formal -sv {d} {HARN} {INST} {STUBS}\n{engdef}chparam {' '.join(f'-set {a} {b}' for a, b in q.items())} mxs_fv\nprep -top mxs_fv\nwrite_json {rb}\nflatten\n"
              "memory_map c:qt c:qm c:dut.pd_qt c:dut.pd_qm\nopt_clean\n" + f"write_rtlil -readable {il}\nwrite_json {js}\n", work, "base")
        json.dump(CP.parse_yosys_json(rb), open(os.path.join(work, "rb_parameters.json"), "w")); os.remove(rb); open(os.path.join(work, "ok"), "w").write("1")
    return open(il).read(), json.load(open(js))["modules"]["mxs_fv"]


def b_fwd(p, work_unused):
    q, it, dd = engine_params(p["size"], 48); cfg = "k" + p["size"]; ident = "fwd_" + p["size"] + "".join("_" + d for d in p["defs"])
    FR.CFG[cfg] = (SIZES[p["size"]], {n: q[n] for n in ("NC", "NCB", "CARB", "NBW", "TW")}, F + "fc_top.sv", "fc_top"); FR.corr_base = corr_base10
    assert q["NC"] == 2, "the original harness fixes NC = 2"
    srcs = [HARN, INST, STUBS, FR.COUPLE]
    def make(work):
        el, model, info = FR.corr_model(cfg, "fwd", p["defs"], p["scdefs"], work)
        return dict(el=el, info=info, rb=json.load(open(os.path.join(BUILD, "corrbase", cfg + "".join("_" + x for x in p["defs"]), "rb_parameters.json"))))
    d, work = _cached(ident, CP.cache_key(CP.sources_closure(srcs), [os.path.join(ROOT, "tools", x) for x in ("pe2_cc.py", "cprov.py", "vinfra.py", "pe2_fr.py")], CP.H([q, p["defs"], p["scdefs"]])), make)
    it2 = dict(it, NC=("harness", "the original Stage 1 harness passes the literal 2"), NCB=("candidate", "set on the engine module from the parameter map"), CARB=("candidate", "set on the engine module from the parameter map"), NBW=("candidate", "set on the engine module from the parameter map")); it2.pop("W")
    recs = records(d["rb"], it2, dd); f = FR.audit(p, d["el"], d["info"])
    return recs, dict(model=os.path.join(work, "model.smt2"), el=d["el"], findings=f, model_sha256=d["model_sha256"], cache_key=d["key"], assumptions=sorted(FR.PROV_ENV), converted_to_assumptions=len(d["info"]["converted"]), property_cells_removed=d["info"]["removed"]), None


BUILDERS = dict(idnc=b_idnc, idncneg=b_idncneg, ref=b_ref, xc2=b_xc2, twi=b_twi, s1c=b_s1c, fwd=b_fwd)


# ---------------------------------------------------------------- the plan (docs/188 section 4, as preregistered in docs/212)
def plan():
    P = {}; E = lambda a, u, c: dict(asserts=a, assumes=u, covers=c)
    def st(name, kind, size, **kw):
        P[name] = dict(name=name, kind=kind, size=size, mode="structural", depth=0, timeout=0, **kw)
    def so(name, kind, mode, depth, timeout, expect, want=None, **kw):
        P[name] = dict(name=name, kind=kind, size="64x64k128", mode=mode, depth=depth, timeout=timeout, expect=expect, **({"want": want} if want else {}), **kw)
    for s in SIZES:
        st(f"idnc10_{s}", "idnc", s); st(f"ref10_{s}", "ref", s); st(f"xc210_{s}", "xc2", s); st(f"twi_{s}", "twi", s, positive=(s == "4x4k4"))
    st("idnc10neg_4x4k4", "idncneg", "4x4k4")
    so("s1c10_base", "s1c", "bmc", 3, 600, E(36, 3, 3), defines=["PD_S1"]); so("s1c10_ind", "s1c", "induction", 2, 900, E(36, 3, 3), defines=["PD_S1"])
    so("s1c10_ind_rst", "s1c", "induction", 2, 900, E(36, 3, 3), defines=["PD_S1", "PD_RST_FREE"]); so("s1c10_cover", "s1c", "cover", 48, 900, E(36, 3, 3), defines=["PD_S1"])
    so("fwd10_base", "fwd", "bmc", 3, 600, E(24, 39, 5), defs=[], scdefs=["SC_FWD"]); so("fwd10_ind", "fwd", "induction", 2, 900, E(24, 39, 5), defs=[], scdefs=["SC_FWD"])
    so("fwd10_ind_rst", "fwd", "induction", 2, 900, E(24, 39, 6), defs=["S1_RST_FREE"], scdefs=["SC_FWD"]); so("fwd10_canary", "fwd", "bmc", 12, 600, E(25, 39, 5), want="FAIL", defs=["S1_CANARY"], scdefs=["SC_FWD"])
    ns = sum(1 for p in P.values() if p["mode"] == "structural")
    assert ns == MAX_STRUCT and len(P) - ns == MAX_SOLVER and max(p["timeout"] for p in P.values()) <= MAXT and sum(p["timeout"] for p in P.values()) <= BUDGET["formal"]
    return P


ORDER = ["idnc10neg_4x4k4", "idnc10_4x4k4", "ref10_4x4k4", "xc210_4x4k4", "twi_4x4k4", "idnc10_16x16k128", "ref10_16x16k128", "xc210_16x16k128", "twi_16x16k128",
         "s1c10_base", "s1c10_ind", "s1c10_ind_rst", "s1c10_cover", "fwd10_base", "fwd10_ind", "fwd10_ind_rst", "fwd10_canary", "idnc10_64x64k128", "ref10_64x64k128", "twi_64x64k128", "xc210_64x64k128"]


def sources(p):
    s = ["tools/pe2_cc.py", "tools/cprov.py", "tools/cprov_parameter_map.yaml", CP.CAND_FILE, "tools/vinfra.py", "tools/pe2_fc_struct.py", "tools/pe2_fr.py", "tools/pe2_pd.py", SNAPR + "mx_stream.v", FP + "stubs.sv"]
    s += {"idnc": [F + "ctl_top_c.sv"], "idncneg": [F + "ctl_top_c.sv"], "ref": [F + "ctl_top_c.sv", SNAPR + "mx_cell.v", SNAPR + "win2f32.v"], "xc2": [F + "stubs_leaf.sv"], "twi": [F + "fc_top.sv", INST, FP + "mx_stream_inst.vh", FP + "cell_ctl.vh"],
          "s1c": [F + "fc_top.sv", INST, FP + "mx_stream_inst.vh", FP + "cell_ctl.vh"], "fwd": [HARN, INST, FP + "mx_stream_inst.vh", FP + "cell_ctl.vh", FR.COUPLE]}[p["kind"]]
    return [os.path.join(ROOT, x) for x in s]


def stop_reason(led):
    for e in led.lines():
        if e["event"] == "result" and e["outcome"] in STOPPING:
            return f"{e['name']}: {e['outcome']}"
    return None


def run(names, P=None, builders=None, srcs=None):
    P = P or plan(); builders = builders or BUILDERS; os.makedirs(RES, exist_ok=True); led = V.Ledger(STAGE, BUDGET, os.path.join(RES, "ledger.jsonl")); att = os.path.join(RES, "attempts.jsonl")
    cand = CP.candidate()
    if (cand["candidate_sha256"], cand["map_sha256"]) != (CAND_SHA, MAP_SHA):
        raise SystemExit("the candidate file or the parameter map is not the preregistered one: nothing is run")
    PD.instrumented()
    for n in names:
        p = P[n]; started = {json.loads(l)["name"] for l in open(att)} if os.path.exists(att) else set()
        if n in started:
            print(n, "already started once: not run again", flush=True); continue
        why = stop_reason(led)
        if why:
            print(n, "NOT STARTED: the campaign is stopped by", why, flush=True); break
        open(att, "a").write(json.dumps(dict(name=n, time=time.strftime("%Y-%m-%dT%H:%M:%S"))) + "\n")
        cfg = {k: v for k, v in p.items() if k != "name"}; struct = p["mode"] == "structural"
        m = V.manifest(STAGE, ("struct__" if struct else "formal__") + n, (srcs or sources)(p), cfg, f"python3 tools/pe2_cc.py run {n}", out=os.path.join(RES, "manifests"))
        info = dict(name=n, manifest=m["name"], mode=p["mode"], depth=p["depth"], tool_version=CP.VERSION, map_version=cand["map_version"]); t0 = time.time()
        try:
            recs, mi, ex = builders[p["kind"]](p, os.path.join(BUILD, "struct", n))
        except CP.Refused as e:
            r = e.record or {}; rid = led.plan("formal", m["key"], 0, dict(info, config_label="REFUSED: " + r.get("label", "no record"), config_hash=r.get("config_hash", "-")))
            led.result(rid, m["key"], "REFUSED: CONFIGURATION", 0, dict(name=n, reasons=str(e)[-900:], seconds=round(time.time() - t0, 1))); print(n, "REFUSED: CONFIGURATION", str(e)[-500:], flush=True); continue
        except Exception as e:
            rid = led.plan("formal", m["key"], 0, dict(info, config_label="NONE: the model was not built", config_hash="-"))
            led.result(rid, m["key"], "ERROR", 0, dict(name=n, error=f"{type(e).__name__}: {e}"[-900:], seconds=round(time.time() - t0, 1))); print(n, "ERROR", f"{type(e).__name__}: {e}"[-500:], flush=True); continue
        h, lab = CP.combine(recs); el_s = round(time.time() - t0, 1)
        rid = led.plan("formal", m["key"], p["timeout"], dict(info, config_hash=h, config_label=lab, configurations=brief_cfg(recs), **({} if struct else dict(model_sha256=mi["model_sha256"], model_cache_key=mi["cache_key"]))))
        try:
            if struct:
                outcome, data = ex(); cost = 0; data = dict(data, solver_status="structural (Yosys elaboration; signatures; no solver)")
            elif mi["findings"]:
                outcome, cost, data = "AUDIT FAILED", 0, dict(findings=mi["findings"], elaborated={k: len(v) for k, v in mi["el"].items()})
            else:
                stt, cost, d = V.smtbmc(mi["model"], p["mode"], p["depth"], p["timeout"]); want = p.get("want", "PASS")
                if stt in ("TIMEOUT", "ERROR"):
                    outcome = stt
                elif p["mode"] == "cover":
                    outcome = "ESTABLISHED" if (stt == "PASS" and not d["covers_unreached"] and len(d["covers_reached"]) == p["expect"]["covers"]) else "VACUITY: COVER NOT REACHED"
                elif want == "FAIL":
                    outcome = "CANARY FOUND (non-vacuous)" if stt == "FAIL" else "VACUITY: CANARY NOT FOUND"
                else:
                    outcome = "ESTABLISHED" if stt == "PASS" else "NOT ESTABLISHED"
                data = dict(d, solver_status=stt, elaborated={k: len(v) for k, v in mi["el"].items()}, assumptions=mi["assumptions"], **{k: mi[k] for k in ("converted_to_assumptions", "property_cells_removed") if k in mi})
        except Exception as e:
            outcome, cost, data = "ERROR", 0, dict(error=f"{type(e).__name__}: {e}"[-900:])
        led.result(rid, m["key"], outcome, cost, dict(name=n, elaboration_seconds=el_s, seconds=round(time.time() - t0, 1), **data))
        print(n, outcome, cost, lab, h, json.dumps(data)[:500], flush=True)
    print("solver-seconds used:", round(led.used("formal"), 1), "of", BUDGET["formal"], "| stopped by:", stop_reason(led))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "list":
        os.makedirs(RES, exist_ok=True); P = plan(); c = CP.candidate()
        json.dump(dict(stage=STAGE, budget=BUDGET, max_timeout=MAXT, structural_checks=MAX_STRUCT, solver_checks=MAX_SOLVER, order=ORDER, candidate_sha256=CAND_SHA, map_sha256=MAP_SHA, tool_version=CP.VERSION, map_version=c["map_version"],
                       candidate_engine_parameters=c["values"]["mx_stream"], candidate_leaf_parameters={k: c["values"][k] for k in ("mx_cell", "win2f32")}, stop_rule=list(STOPPING),
                       sizes={s: dict(zip(("passed", "declared_differences"), (engine_params(s)[0], engine_params(s)[2]))) for s in SIZES}, checks=[P[n] for n in ORDER]), open(os.path.join(RES, "plan.json"), "w"), indent=1)
        assert sorted(ORDER) == sorted(P); print(len(ORDER), "checks; solver limits sum", sum(p["timeout"] for p in P.values()), "s")
    else:
        run(a[1:])
