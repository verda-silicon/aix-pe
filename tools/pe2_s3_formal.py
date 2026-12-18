#!/usr/bin/env python3
"""PE-2 Stage 3 formal checks (docs/226 section 6; preregistration docs/227 section 4; plan tools/pe2_s3_plan.py).

    python3 tools/pe2_s3_formal.py run name [...]       the named checks, each ONCE, in the order given; a batch stops at its first unexpected outcome
    python3 tools/pe2_s3_formal.py retry name           a reformulated or corrected check under the name <name>__r<n>

Budget: 9,900 solver-seconds, 900 s per check, and per obligation its PLANNED allocation (F-1: its conditional 900 s). A check is started only if the obligation's used seconds
plus the check's limit fit. A timed-out check is never run again. Every model's engine parameters are read back from its own elaboration (a JSON written before `flatten`)
and compared with the candidate through the Stage 3 parameter map before the solver starts; label, configuration hash and model hash go into the ledger line."""
import hashlib, json, os, re, subprocess, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__)]
import vinfra as V, cprov as CP, pe2_pd as PD, pe2_fr as FR, pe2_fc_struct as S, pe2_s3_plan as PL  # noqa: E402

STAGE = "pe2_s3"; RES = os.path.join(ROOT, "results", STAGE); BUILD = os.path.join(ROOT, "build", STAGE, "formal"); BUDGET = dict(sim=PL.BUDGET["sim"], formal=PL.BUDGET["formal"], synth=PL.BUDGET["synth"])
SNAPR = PD.SNAPR; FP = "formal/pe2_pd/"; F3 = "formal/pe2_s3/"; ENGR = "pe2/stage3/rtl/mx_stream_r.v"; STUBS = FP + "stubs.sv"      # ENGR: rtl/matrix/mx_stream_r.v when the recorded checks ran (same bytes; amendment S3-A6). The S3-A6 edit had left the definition of STUBS inside this comment: corrected, docs/232
SIZES = {"4x4k4": (4, 4, 4), "16x16k128": (16, 16, 128), "64x64k128": (64, 64, 128)}
lg = lambda x: (x - 1).bit_length() + 1
PROV = dict(a_reset="harness: reset in the first cycle (reset-free variants: and again at any time)", a_shape0="NA-K: ENVIRONMENT, assumed, not discharged; IO-K OPEN", a_shape1="the same for partition 1",
            a_noabort="scope of the adapted interface assertions (A-9): aborts excluded", a_terms="at most KMAX = 128 terms between two `first`: the job-length invariant, proved for ENG-R by the f2_jl / f2_jd checks; ASSUMED in the cell check")
W56 = "the stage's width W = 56 (B56); the candidate and production default is W = 48"
EXPECTED = ("ESTABLISHED", "CANARY FOUND (non-vacuous)")
CTRL_SCALAR = ["pv", "pac", "pbc", "psh", "hv", "hac", "hbc", "hsh", "sv", "wsl", "dsl", "own", "rr", "done", "mode"]
CTRL_ARRAY = r"^(pm|pk|pn|ptag|hk|hkl|hm|dr|sm|sn|stag|scd|sel)\[\d+\]$"
CTRL_ROW = r"^g_row\[\d+\]\.g_stage\.(sv_|sk_|sm_|sc_)$"; CTRL_COL = r"^g_bfeed\[\d+\]\.g_stage\.(s0v|s0k|s0c|s1v|s1k|s1c|s1s)$"; CTRL_CELL = r"^g_row\[\d+\]\.g_col\[\d+\]\.u_cell\.(v_r|f_r)$"
DATA = r"^(sea|seb|ea_max|eb_max0|eb_max1|bufA|bufB0|bufB1)(\[\d+\])?$"                # data registers: arbitrary, independent in the two instances, reach only the converter scale and the operands
TIED = r"^(cst|pu|hu|su|sq|wra|wrb|lc_fail|abt_done|slk_valid|g_row\[\d+\]\.g_stage\.su_|g_bfeed\[\d+\]\.g_stage\.(s0u|s1u))$"
FREE_R = r"^(cm|cn)\[\d+\]$|^(slk_row|slk_col)$|^(rra|rrb)(\[\d+\])?$"                # refinement registers that are not constrained when tied off (never read while no job uses references)
OUTS = ["ready", "busy", "done", "mode", "out_valid", "out_row", "out_last", "out_tag", "out1_row", "out1_last", "out1_tag", "a_use", "b_use"]


def inst(kind):
    """a copy of ENG-R with ONE inserted include line before `endmodule` (properties only)"""
    inc = {"props": F3 + "engr_props.vh", "jl": FP + "mx_stream_inst.vh", "s1": F3 + "engr_s1_inst.vh"}[kind]; src = open(os.path.join(ROOT, ENGR)).read(); i = src.rindex("endmodule"); assert src.count("endmodule") == 1
    out = src[:i] + f'`include "{inc}"\n' + src[i:]; p = os.path.join(BUILD, "src", kind, "mx_stream_r.v"); os.makedirs(os.path.dirname(p), exist_ok=True)
    if not os.path.exists(p) or open(p).read() != out:
        open(p, "w").write(out)
    return os.path.relpath(p, ROOT), inc


def params(size, w=56):
    r, c, k = SIZES[size]; cv = CP.candidate(map_file=CP.MAP_FILE_S3)["values"]["mx_stream_r"]
    return dict(R=r, C=c, KMAX=k, RW=lg(r), CW=lg(c), KW=lg(k), NC=cv["NC"], NCB=cv["NCB"], CARB=cv["CARB"], NBW=cv["NBW"], TW=cv["TW"], W=w)


def records(rb, size, mods=("mx_stream_r",)):
    """consistency of every design module of one elaboration with the candidate (Stage 3 map); raises CP.Refused"""
    cand = CP.candidate(map_file=CP.MAP_FILE_S3); out = []; srcs = {"mx_stream_r": ENGR, "mx_stream": SNAPR + "mx_stream.v", "mx_cell": SNAPR + "mx_cell.v", "win2f32": SNAPR + "win2f32.v"}
    extra = sorted(set(rb) - set(srcs) - {"fc_top", "f1_top", "ctl_top_c", "cell_bound", "f1_obs"})
    if extra:
        raise CP.Refused(f"parameterized modules outside the design list and the harness tops: {extra}")
    for mod in list(mods) + ["mx_cell", "win2f32"]:
        vs = rb.get(mod, [])
        if mod in mods and len(vs) != 1:
            raise CP.Refused(f"{mod}: {len(vs)} elaborated variants, exactly one expected")
        for v in vs:
            cv = cand["values"][mod]; dd = {}; it = {}
            for q in v:
                if q in ("R", "C", "KMAX", "RW", "CW", "KW", "AW") and v[q] != cv[q]:
                    dd[q] = f"declared reduced size {size}"; it[q] = ("override", f"declared reduced size {size}")
                elif q in ("R", "C", "KMAX", "RW", "CW", "KW", "NC", "NCB", "CARB", "NBW", "TW"):
                    it[q] = ("candidate", "taken through the Stage 3 parameter map")
            if v.get("W") != cv["W"]:
                dd["W"] = W56; it["W"] = ("override", W56)
            if "PART" in v: it["PART"] = ("harness", "fixed to 1 by the harness top")
            out.append(CP.consistency(mod, v, it, CP.declared_parameters(os.path.join(ROOT, srcs[mod]), mod), cand, dd))
    return out


def cached(ident, key, make):
    work = os.path.join(BUILD, "models", ident); memo = os.path.join(work, "built.json")
    if os.path.exists(memo):
        d = json.load(open(memo))
        if d["key"] == key and CP.sha(os.path.join(work, "model.smt2")) == d["model_sha256"]:
            return d, work
        import shutil; shutil.rmtree(work)                           # a source or tool of the model changed since it was built: it is built again (the ledger line carries the hash of the model actually solved)
    os.makedirs(work, exist_ok=True); d = make(work); d["key"] = key; d["model_sha256"] = CP.sha(os.path.join(work, "model.smt2")); json.dump(d, open(memo, "w")); return d, work


def std_model(ident, top, srcs, q, defines, size, mods=("mx_stream_r",)):
    """the recorded elaboration (tools/vinfra.py elaborate) with the read-back JSON written between `prep` and `flatten`"""
    def make(work):
        rb = os.path.join(work, "rb.json"); el, _ = V.elaborate(dict(top=top, sources=srcs, params=q, defines=defines, post_prep=[f"write_json {rb}", "flatten", "opt_clean -purge"]), work)
        r = CP.parse_yosys_json(rb); os.remove(rb); return dict(el=el, rb=r)
    d, work = cached(ident, CP.cache_key(CP.sources_closure(srcs), [os.path.join(ROOT, "tools", x) for x in ("pe2_s3_formal.py", "cprov.py", "vinfra.py")], CP.H([q, defines])), make)
    return d, work, records(d["rb"], size, mods)


# ---------------------------------------------------------------- builders: -> (records, model info dict, expected counts)
def cnt_f(kind, r, c):
    return {"f4": (2 * (5 * r + 5 * c + 12), 3, 2), "f3": (2 * (r + c + 2), 3, 4), "f5": (15, 3, 0)}[kind]


def b_props(p):
    kind = p["kind"]; r, c, k = SIZES[p["size"]]; q = params(p["size"]); src, inc = inst("props")
    defs = (["S3_F4"] if kind == "f3" else []) + ["S3_" + kind.upper()] + (["PD_RST_FREE"] if p.get("rst_free") else []) + (["S3_CANARY"] if p.get("want") == "FAIL" else [])      # F-3's gate property needs the configuration invariants of F-4 as its induction hypothesis: they are asserted in the same model
    d, work, recs = std_model(f"{kind}_{p['size']}" + "".join("_" + x for x in defs if x not in ("S3_F4", "S3_F3", "S3_F5")), "fc_top", [F3 + "fc_top_r.sv", src, STUBS], q, defs, p["size"])
    a, u, cv = cnt_f(kind, r, c)
    if kind == "f3": a += cnt_f("f4", r, c)[0]; cv += cnt_f("f4", r, c)[2]
    return recs, dict(d, work=work), dict(asserts=a + (1 if p.get("want") == "FAIL" else 0), assumes=u, covers=cv), ["a_reset", "a_shape0", "a_shape1"]


def b_f6(p):
    w = p.get("w", 56); defs = ["S3_CANARY"] if p.get("want") == "FAIL" else []
    def make(work):
        rb = os.path.join(work, "rb.json"); el, _ = V.elaborate(dict(top="cell_bound", sources=[F3 + "cell_bound.sv", SNAPR + "mx_cell.v"], params=dict(W=w), defines=defs, post_prep=[f"write_json {rb}", "flatten", "opt_clean -purge"]), work)
        r = CP.parse_yosys_json(rb); os.remove(rb); return dict(el=el, rb=r)
    d, work = cached(f"f6_w{w}" + "".join("_" + x for x in defs), CP.cache_key(CP.sources_closure([F3 + "cell_bound.sv", SNAPR + "mx_cell.v"]), [os.path.join(ROOT, "tools", "pe2_s3_formal.py")], CP.H([w, defs])), make)
    cand = CP.candidate(map_file=CP.MAP_FILE_S3); v = d["rb"]["mx_cell"][0]; assert len(d["rb"]["mx_cell"]) == 1
    recs = [CP.consistency("mx_cell", v, {"W": ("override", W56)} if w != 48 else {"W": ("candidate", "the candidate width")}, CP.declared_parameters(os.path.join(ROOT, SNAPR + "mx_cell.v"), "mx_cell"), cand, {"W": W56} if w != 48 else {})]
    return recs, dict(d, work=work), dict(asserts=3 + (1 if defs else 0), assumes=2, covers=2), ["a_reset", "a_terms"]


def b_jl(p):
    r, c, k = SIZES[p["size"]]; q = params(p["size"]); src, inc = inst("jl"); defs = ["PD_JL"] + (["PD_RST_FREE"] if p.get("rst_free") else []) + (["PD_CANARY"] if p.get("want") == "FAIL" else [])
    d, work, recs = std_model(f"jl_{p['size']}" + "".join("_" + x for x in defs[1:]), "fc_top", [F3 + "fc_top_r.sv", src, STUBS], q, defs, p["size"])
    a = 2 * r * c + 2 * r + r * (c - 1) + (r - 1) + 5; return recs, dict(d, work=work), dict(asserts=a + (1 if p.get("want") == "FAIL" else 0), assumes=3, covers=2), ["a_reset", "a_shape0", "a_shape1"]


def b_s1(p):
    q = params(p["size"]); src, inc = inst("s1"); defs = ["S3_S1", "S3_NOABORT"] + (["PD_RST_FREE"] if p.get("rst_free") else []) + (["PD_CANARY"] if p.get("want") == "FAIL" else [])
    d, work, recs = std_model(f"s1_{p['size']}" + "".join("_" + x for x in defs[2:]), "fc_top", [F3 + "fc_top_r.sv", src, STUBS], q, defs, p["size"])
    return recs, dict(d, work=work), dict(asserts=36 + (1 if p.get("want") == "FAIL" else 0), assumes=4, covers=3), ["a_reset", "a_shape0", "a_shape1", "a_noabort"]


def jd_base_r(size, defs, work):
    """tools/pe2_fr.py jd_base() for the refined engine: the full job-length model (reset free), flattened, with the read-back written before `flatten`"""
    il = os.path.join(work, "base.il"); js = os.path.join(work, "base.json")
    if not (os.path.exists(il) and os.path.exists(js) and os.path.exists(os.path.join(work, "ok"))):
        q = params(size); src, _ = inst("jl"); d = " ".join("-D" + x for x in ["PD_JL", "PD_RST_FREE"] + list(defs)); rb = os.path.join(work, "rb.json")
        FR.ys(f"read_verilog -formal -sv {d} {F3}fc_top_r.sv {src} {STUBS}\nchparam {' '.join(f'-set {a} {b}' for a, b in q.items())} fc_top\nprep -top fc_top\nwrite_json {rb}\nflatten\nrename -top fc_top\nopt_clean -purge\n"
              f"write_rtlil -readable {il}\nwrite_json {js}\n", work, "base")
        json.dump(CP.parse_yosys_json(rb), open(os.path.join(work, "rb_parameters.json"), "w")); os.remove(rb); open(os.path.join(work, "ok"), "w").write("1")
    return il, js


def b_jd(p):
    FR.jd_base = jd_base_r; r, c, k = SIZES[p["size"]]; base = os.path.join(BUILD, "jdbase", p["size"]); work = os.path.join(BUILD, "models", f"jd_{p['size']}_{p['group']}"); memo = os.path.join(work, "built.json")
    if os.path.exists(memo):
        el, info = json.load(open(memo))
    else:
        el, _, info = FR.jd_model(p["size"], p["group"], (), False, work, base); json.dump([el, info], open(memo, "w"))
    recs = records(json.load(open(os.path.join(base, "rb_parameters.json"))), p["size"])
    exp = dict(asserts=2 * r + 4, assumes=3, covers=0) if p["group"] == "g0" else dict(asserts=3 * c, assumes=3 + 2 * r + 4, covers=0)
    return recs, dict(el=el, info=info, work=work, model_sha256=CP.sha(os.path.join(work, "model.smt2")), key="jd"), exp, None


def f1_base(size, defs, work):
    """the flattened product machine with the observer cell inserted; -> (elaborated properties, parameter read-back, lists of compared nets)"""
    q = params(size); os.makedirs(work, exist_ok=True); il = os.path.join(work, "base.il"); js = os.path.join(work, "base.json"); rb = os.path.join(work, "rb.json")
    FR.ys(f"read_verilog -formal -sv {F3}f1_top.sv {SNAPR}mx_stream.v {ENGR} {STUBS}\nchparam {' '.join(f'-set {a} {b}' for a, b in q.items())} f1_top\nhierarchy -top f1_top\nproc\nwrite_json {rb}\nflatten\nrename -top f1_top\n"      # no clean-up here: the two instances drive nothing until the observer is inserted, and a clean-up would remove them (second attempt)      # with twelve parameters Yosys names the derived top by a hash: it is renamed back (found by the first attempt of f1_eq_base_4x4k4)
          f"write_rtlil -readable {il}\nwrite_json {js}\n", work, "base")
    par = CP.parse_yosys_json(rb); os.remove(rb); mod = json.load(open(js))["modules"]["f1_top"]
    ffq = set()
    for cn, c in mod["cells"].items():
        if S.is_ff(c["type"]):
            ffq |= {b for b in c["connections"]["Q"] if isinstance(b, int)}
    reg = {}                                                        # every public net all of whose bits are register outputs
    for n, wv in mod["netnames"].items():
        if not wv.get("hide_name", 0) and not n.startswith("$") and wv["bits"] and all(isinstance(b, int) and b in ffq for b in wv["bits"]):
            reg[n] = len(wv["bits"])
    grp = {k: [] for k in ("s", "a", "r", "c", "l", "z")}; bad = []
    cls = lambda s: "s" if s in CTRL_SCALAR else "a" if re.match(CTRL_ARRAY, s) else "r" if re.match(CTRL_ROW, s) else "c" if re.match(CTRL_COL, s) else "l" if re.match(CTRL_CELL, s) else None
    for n in sorted(reg):                                           # the nets compared: selected by name among the registers of the uncleaned model
        if n.startswith("u0.") and cls(n[3:]):
            if reg.get("u1." + n[3:]) != reg[n]: bad.append(f"{n}: no counterpart of the same width in u1")
            grp[cls(n[3:])].append((n[3:], reg[n]))
        elif n.startswith("u1.") and re.match(TIED, n[3:]): grp["z"].append((n[3:], reg[n]))
    miss = [s for s in CTRL_SCALAR if s not in [x[0] for x in grp["s"]]]
    if bad or miss:
        raise V.InfraError("F-1 register selection: " + "; ".join((bad + [f"u0.{m}: expected control register not found" for m in miss])[:8]))
    outs = [(o, len(mod["netnames"]["u0." + o]["bits"])) for o in OUTS]; assert all(len(mod["netnames"]["u1." + o]["bits"]) == w for o, w in outs)
    vec = lambda pre, L: "{ " + " ".join(f"\\{pre}{s}" for s, _ in reversed(L)) + " }"; wd = lambda L: sum(w for _, w in L)
    con = dict(clk="\\clk", rst_n="\\rst_n", ao=vec("u0.", outs), bo=vec("u1.", outs), z=vec("u1.", grp["z"]), d0="\\u0.done [0]", d1="\\u0.done [1]", md="\\u0.mode")
    for g, a_, b_ in (("s", "as", "bs"), ("a", "aa", "ba"), ("r", "ar", "br"), ("c", "ac", "bc"), ("l", "al", "bl")):
        con[a_] = vec("u0.", grp[g]); con[b_] = vec("u1.", grp[g])
    P = dict(NO=wd(outs), NS=wd(grp["s"]), NA=wd(grp["a"]), NR=wd(grp["r"]), NC=wd(grp["c"]), NL=wd(grp["l"]), NZ=wd(grp["z"]))
    cell = "\n".join(["  cell \\f1_obs \\u_obs"] + [f"    parameter \\{a} {b}" for a, b in P.items()] + [f"    connect \\{a} {b}" for a, b in con.items()] + ["  end"])
    new, done = FR.edit(open(il).read(), lambda it: "keep", cell); pil = os.path.join(work, "patched.il"); open(pil, "w").write(new)
    lst = {kk: os.path.join(work, kk + ".txt") for kk in ("assert", "assume", "cover")}; d = " ".join("-D" + x for x in defs)
    FR.ys(f"read_rtlil {pil}\nread_verilog -formal -sv {d} {F3}f1_obs.sv\nhierarchy -top f1_top\nprep -top f1_top\nflatten\nopt_clean\nwrite_json {js}\nopt_clean -purge\nasync2sync\nchformal -lower\ndffunmap\n" +
          "".join(f"tee -q -o {p_} select -list t:${kk}\n" for kk, p_ in lst.items()) + f"write_smt2 -wires {os.path.join(work, 'model.smt2')}\n", work, "model")
    # COMPLETENESS, on the model the solver gets: every register that survives the clean-up is compared, is held at zero, or is a named data / unconstrained register
    m2 = json.load(open(js))["modules"]["f1_top"]; pub = {}; left = {}
    for n, wv in m2["netnames"].items():
        if not wv.get("hide_name", 0) and not n.startswith("$"):
            for b in wv["bits"]:
                if isinstance(b, int): pub.setdefault(b, []).append(n)
    known = lambda n: (n[:3] in ("u0.", "u1.") and (cls(n[3:]) or re.match(DATA, n[3:]) or re.match(TIED, n[3:]) or re.match(FREE_R, n[3:]))) or n in ("init", "out_ready") or n.startswith("u_obs.")
    nff = 0
    for cn, c in m2["cells"].items():
        if S.is_ff(c["type"]):
            for b in c["connections"]["Q"]:
                if isinstance(b, int):
                    nff += 1
                    if not any(known(n) for n in pub.get(b, [])): left[" | ".join(sorted(pub.get(b, ["<unnamed> " + cn]))[:3])[:120]] = 1
    if left:
        raise V.InfraError("F-1 completeness: registers in the model that are neither compared, held at zero, nor named: " + "; ".join(sorted(left)[:8]))
    os.remove(pil); os.remove(il); os.remove(js)
    names = lambda p_: sorted(l.strip().split("/", 1)[-1] for l in open(p_) if l.strip()) if os.path.exists(p_) else []
    return dict(el=dict(asserts=names(lst["assert"]), assumes=names(lst["assume"]), covers=names(lst["cover"])), rb=par,
                compared={k: len(v) for k, v in grp.items()}, compared_bits=P, register_bits_in_the_model=nff, data_registers_not_compared=sorted({re.sub(r"\[\d+\]$", "", n[3:]) for b, ns in pub.items() for n in ns if n[:3] in ("u0.", "u1.") and (re.match(DATA, n[3:]) or re.match(FREE_R, n[3:]))})[:20])


def b_f1(p):
    defs = ["S3_CANARY"] if p.get("want") == "FAIL" else []; ident = f"f1_{p['size']}" + "".join("_" + x for x in defs)
    d, work = cached(ident, CP.cache_key(CP.sources_closure([F3 + "f1_top.sv", SNAPR + "mx_stream.v", ENGR, STUBS, F3 + "f1_obs.sv"]), [os.path.join(ROOT, "tools", "pe2_s3_formal.py"), os.path.join(ROOT, "tools", "pe2_fr.py")], CP.H([params(p["size"]), defs])),
                     lambda work: f1_base(p["size"], defs, work))
    recs = records(d["rb"], p["size"], mods=("mx_stream", "mx_stream_r"))
    return recs, dict(d, work=work), dict(asserts=7 + (1 if defs else 0), assumes=3, covers=2), ["a_reset", "a_shape0", "a_shape1"]


BUILDERS = dict(f1=b_f1, f6=b_f6, f4=b_props, f3=b_props, f5=b_props, f2jl=b_jl, f2s1=b_s1, f2jd=b_jd)


def structural(p, work):
    """f1s: the recorded control-closure comparison (tools/pe2_fc.py kind idnc) between the existing engine and ENG-R tied off, both after constant propagation; f2jdp: the partition check"""
    if p["kind"] == "f2jdp":
        FR.jd_base = jd_base_r; base = os.path.join(BUILD, "jdbase", p["size"]); os.makedirs(base, exist_ok=True); ok, out = FR.jd_partition(p["size"], base)
        return records(json.load(open(os.path.join(base, "rb_parameters.json"))), p["size"]), ("ESTABLISHED" if ok else "NOT ESTABLISHED"), out
    import pe2_cc as CC
    q = params(p["size"]); CTRL = PD.CTRL; pre = "opt\nopt_clean -purge"
    m0, rb0 = CC.js10(work, "orig", ["formal/pe2_fc/ctl_top_c.sv", SNAPR + "mx_stream.v", STUBS], "ctl_top_c", q, pre=pre); m1, rb1 = CC.js10(work, "tied", [F3 + "ctl_top_r.sv", ENGR, STUBS], "ctl_top_c", q, pre=pre)
    recs = records(rb0, p["size"], mods=("mx_stream",)) + records(rb1, p["size"], mods=("mx_stream_r",))
    a, _ = S.closure(m0, root_outputs=CTRL); b, _ = S.closure(m1, root_outputs=CTRL); same, diff = S.same(a, b)
    return recs, ("ESTABLISHED" if same and a["state_elements"] > 20 else "NOT ESTABLISHED"), dict(identical=same, state_elements=[a["state_elements"], b["state_elements"]], differences=diff[:10])


def ob_used(led, ob, P):
    L = led.lines(); res = {(e["id"], e["key"]): e for e in L if e["event"] == "result"}
    return sum((res[(e["id"], e["key"])]["cost"] if (e["id"], e["key"]) in res else e["reserve"]) for e in L if e["event"] == "planned" and e["kind"] == "formal" and e.get("obligation") == ob)


def run(names, retry=False):
    import pe2_exec; pe2_exec.closed(STAGE)                         # docs/230 section 2, docs/231: the Stage 3 budgets have expired; this runner starts nothing any more
    os.makedirs(RES, exist_ok=True); led = V.Ledger(STAGE, BUDGET, os.path.join(RES, "ledger.jsonl")); P = {p["name"]: p for p in PL.formal()}; att = os.path.join(RES, "formal_attempts.jsonl")
    P["f1_eq_base_64x64k128"] = dict(name="f1_eq_base_64x64k128", obligation="F-1", kind="f1", size="64x64k128", mode="bmc", depth=2, timeout=440, essential=True, amendment="S3-A3")      # docs/227 section 10
    P["f4_ind_16x16k128"] = dict(name="f4_ind_16x16k128", obligation="F-4", kind="f4", size="16x16k128", mode="induction", depth=2, timeout=300, essential=True, amendment="S3-A4")
    for n in names:
        p = dict(P[n]); started = [json.loads(l)["name"] for l in open(att)] if os.path.exists(att) else []; name = n
        if p["mode"] == "induction" and p["depth"] == 1:            # amendment S3-A1 (docs/227 section 10, committed before any check it changes): one hypothesis step is `-t 2`
            p["depth"] = 2; p["amendment"] = "S3-A1" 
        if retry:
            k = 2
            while f"{n}__r{k}" in started: k += 1
            name = f"{n}__r{k}"; assert n in started
        elif n in started:
            print(n, "already started once: not run again", flush=True); continue
        ob = p["obligation"]; alloc = PL.ALLOC[ob]["planned"] + (PL.ALLOC[ob]["contingency"] if ob == "F-1" or retry else 0)
        if any(e["event"] == "result" and e["outcome"] == "TIMEOUT" and e["name"].split("__")[0] == n for e in led.lines()):
            print(n, "timed out before: never run again"); continue
        if ob_used(led, ob, P) + p["timeout"] > alloc:
            print(name, f"NOT RUN: obligation {ob} has used {round(ob_used(led, ob, P), 1)} s of its {alloc} s; this check's limit is {p['timeout']} s", flush=True); break
        open(att, "a").write(json.dumps(dict(name=name, time=time.strftime("%Y-%m-%dT%H:%M:%S"))) + "\n")
        struct = p["mode"] == "structural"; work = os.path.join(BUILD, "struct", name)
        m = V.manifest(STAGE, ("struct__" if struct else "formal__") + name, [os.path.join(ROOT, x) for x in ("tools/pe2_s3_formal.py", "tools/pe2_s3_plan.py", "tools/cprov.py", CP.MAP_FILE_S3, CP.CAND_FILE, "tools/vinfra.py", "tools/pe2_fr.py", "tools/pe2_fc_struct.py",
                       ENGR, SNAPR + "mx_stream.v", SNAPR + "mx_cell.v", STUBS, F3 + "fc_top_r.sv", F3 + "f1_top.sv", F3 + "f1_obs.sv", F3 + "ctl_top_r.sv", F3 + "cell_bound.sv", F3 + "engr_props.vh", F3 + "engr_s1_inst.vh", FP + "mx_stream_inst.vh", FP + "cell_ctl.vh")],
                       {k: v for k, v in p.items() if k != "name"}, f"python3 tools/pe2_s3_formal.py run {name}", out=os.path.join(RES, "manifests"))
        info = dict(name=name, obligation=ob, essential=p["essential"], manifest=m["name"], mode=p["mode"], depth=p["depth"], tool_version=CP.VERSION); t0 = time.time(); out = None
        try:
            if struct:
                recs, outcome, data = structural(p, work); h, lab = CP.combine(recs)
                rid = led.plan("formal", m["key"], 0, dict(info, config_hash=h, config_label=lab)); led.result(rid, m["key"], outcome, 0, dict(name=name, seconds=round(time.time() - t0, 1), solver_status="structural (no solver)", **data)); out = (outcome, 0, json.dumps(data)[:500])
            else:
                recs, mi, exp, prov = BUILDERS[p["kind"]](p); h, lab = CP.combine(recs); el = mi["el"]
                if p["kind"] == "f2jd":
                    f = FR.audit(dict(expect=exp), el, mi["info"])
                else:
                    f = V.audit(dict(expect=exp, provenance={k: PROV[k] for k in prov}), el)
                rid = led.plan("formal", m["key"], p["timeout"], dict(info, config_hash=h, config_label=lab, model_sha256=mi["model_sha256"], expect=exp, **({"compared": mi["compared"], "compared_bits": mi["compared_bits"], "data_registers_not_compared": mi["data_registers_not_compared"]} if p["kind"] == "f1" else {})))
                if f:
                    led.result(rid, m["key"], "AUDIT FAILED", 0, dict(name=name, findings=f, elaborated={k: len(v) for k, v in el.items()})); out = ("AUDIT FAILED", 0, str(f)[:600])
                else:
                    stt, cost, d = V.smtbmc(os.path.join(mi["work"], "model.smt2"), p["mode"], p["depth"], p["timeout"]); want = p.get("want", "PASS")
                    outcome = stt if stt in ("TIMEOUT", "ERROR") else ("ESTABLISHED" if (stt == "PASS" and not d["covers_unreached"] and len(d["covers_reached"]) == exp["covers"]) else "VACUITY: COVER NOT REACHED") if p["mode"] == "cover" else \
                        ("CANARY FOUND (non-vacuous)" if stt == "FAIL" else "VACUITY: CANARY NOT FOUND") if want == "FAIL" else ("ESTABLISHED" if stt == "PASS" else "NOT ESTABLISHED")
                    led.result(rid, m["key"], outcome, cost, dict(name=name, solver_status=stt, elaborated={k: len(v) for k, v in el.items()}, assumptions=sorted(el["assumes"])[:8], elaboration_seconds=round(time.time() - t0 - cost, 1), **d))
                    out = (outcome, cost, str(d.get("asserts_failed") or d.get("covers_unreached") or d.get("tail") or "")[:400])
        except CP.Refused as e:
            rid = led.plan("formal", m["key"], 0, dict(info, config_label="REFUSED", config_hash="-")); led.result(rid, m["key"], "REFUSED: CONFIGURATION", 0, dict(name=name, reasons=str(e)[-900:])); out = ("REFUSED: CONFIGURATION", 0, str(e)[-400:])
        except Exception as e:
            rid = led.plan("formal", m["key"], 0, dict(info, config_label="NONE: the model was not built", config_hash="-")); led.result(rid, m["key"], "ERROR", 0, dict(name=name, error=f"{type(e).__name__}: {e}"[-1500:])); out = ("ERROR", 0, f"{type(e).__name__}: {e}"[-900:])
        print(name, *out, flush=True)
        if out[0] not in EXPECTED:
            print("BATCH STOPPED at", name); break
    print("solver-seconds used:", round(led.used("formal"), 1), "of", BUDGET["formal"], {o: round(ob_used(led, o, P), 1) for o in PL.ALLOC})


if __name__ == "__main__":
    a = sys.argv[1:]; run(a[1:], retry=(a[0] == "retry"))
