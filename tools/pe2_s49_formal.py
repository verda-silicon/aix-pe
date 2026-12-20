#!/usr/bin/env python3
"""PE-2 Stage 4.9 (owner's decision docs/317; preregistration docs/318): the RF-1b diagnostic trace and P1a (D-K' KL-0, KL-1, KL-2 and its control).

    python3 tools/pe2_s49_formal.py plan                 -> results/pe2_s4/plan_formal_s49.json (builds and runs nothing)
    python3 tools/pe2_s49_formal.py lint <SIZE>          ONE lint / parameter-check elaboration of the D-K' intermediate at a size (counted)
    python3 tools/pe2_s49_formal.py build <MODEL>        ONE formal-model elaboration (counted; refused beyond the cap; memoized afterwards)
    python3 tools/pe2_s49_formal.py elaborations         the elaboration ledger
    python3 tools/pe2_s49_formal.py run <ALLOC>          the checks of ONE allocation, each ONCE, through tools/pe2_exec.py policy 2

Allocations (docs/317 sections 1, 2; no transfer):
    MA-7  30 s   exactly one diagnostic trace of s48_m8t_ind_4x4k4 (the identical Stage 4.8 model, sha checked)
    P1A   575 s  KL-0, KL-1, KL-2 and the KL-2 control; 13 elaborations: 3 lint / parameter-check + at most 10 formal models. EVERY elaboration is counted in
                 results/pe2_s4/p1_elaborations.jsonl, failed attempts and control variants included; a memoized model reused for another check is not a new elaboration.
Like the Stage 4.5 to 4.8 runners this runner PATCHES NOTHING. No retry."""
import json, os, re, shutil, subprocess, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__)]
import pe2_s42_formal as T  # noqa: E402
import pe2_s44_formal as S44  # noqa: E402
import pe2_s45_formal as S45  # noqa: E402
import pe2_s46_formal as S46  # noqa: E402
import pe2_s47_formal as S47  # noqa: E402
import pe2_s48_formal as S48  # noqa: E402
V, CP, X, F, S4, FR = T.V, T.CP, T.X, T.F, T.S4, T.FR

STAGE49 = "4.9"
CAPS = {"MA-7": 30, "P1A": 575}
ELAB_CAPS = {"lint": 3, "model": 10}
USED_AT_PREREG = {"MA-7": 196.9 + 11.2 + 11.7}                                       # ledger use of MA-7 before Stage 4.9 (1,470 lines)
ALLOC49 = {"MA-7": dict(total=round(USED_AT_PREREG["MA-7"] + 30, 1), per_job=30), "P1A": dict(total=575, per_job=180)}
P1 = "formal/pe2_p1/"; PK = "pe2/stage4.7/dk/mx_stream_pk.v"; TOPK = P1 + "fc_top_pk.sv"; KLTOP = P1 + "kl_top.sv"; KLOBS = P1 + "kl_obs.sv"; KLPROPS = P1 + "kl_props.vh"
BUILD49 = os.path.join(ROOT, "build", T.STAGE, "formal49")
ELAB = os.path.join(T.RES, "p1_elaborations.jsonl")
PLAN49 = os.path.join(T.RES, "plan_formal_s49.json"); PREREG = "docs/318_pe2_stage4_9_preregistration.md"
SRC49 = S48.SRC48 + ["tools/pe2_s49_formal.py", PK, TOPK, KLTOP, KLOBS, KLPROPS]
TRACE_OF = "s48_m8t_ind_4x4k4"; TRACE_MODEL = "g48:m8t:4x4k4"
TRACE_SHA = "78e46c88c7983df4"                                                    # prefix; the full sha is taken from the ledger at preflight (plan test checks the prefix)
SIZES = ("4x4k4", "16x16k128", "64x64k128")
OUTN = ["ready", "busy", "done", "mode", "out_valid", "out_row", "out_last", "out_tag", "o1r", "o1l", "o1t", "a_use", "b_use", "cf_ok", "cf_refused", "lc_fail", "abt_done",
        "cfg_state", "slk_valid", "slk_row", "slk_col", "ack_ok", "ack_refused", "prod_state", "ka_state"]       # every output but out_data / out1_data (free data) and st_refused (compared apart)
KLDEF = {"kl1": "P1_KL1", "kl2": "P1_KL2", "kl2c": "P1_KL2C"}
KLMODS = {"kl1": ("mx_stream_p", "mx_stream_pk"), "kl2": ("mx_stream_pk",), "kl2c": ("mx_stream_p",)}
KEEP = "setattr -set keep 1 kl_top/w:*_a kl_top/w:*_b kl_top/w:lg"      # review R-17 finding 1: the observed nets (and so the engines' cones) survive opt_clean before the observer exists
KLNAMED = {"kl1": ["a_shape0", "a_shape1", "u_obs.a_seq"], "kl2": ["u_obs.a_seq"], "kl2c": ["u_obs.a_seq"]}


# ---------------------------------------------------------------- the elaboration ledger (docs/317 section 2)
def elaborations():
    return [json.loads(l) for l in open(ELAB)] if os.path.exists(ELAB) else []


def _elab_begin(kind, ident):
    used = [e for e in elaborations() if e["event"] == "begin" and e["kind"] == kind]
    if len(used) >= ELAB_CAPS[kind]: raise V.InfraError(f"ELABORATION CAP: {kind} {len(used)} of {ELAB_CAPS[kind]} used; {ident} refused")
    os.makedirs(T.RES, exist_ok=True)
    with open(ELAB, "a") as f: f.write(json.dumps(dict(event="begin", kind=kind, ident=ident, n=len(used) + 1, time=time.strftime("%Y-%m-%dT%H:%M:%S"))) + "\n")


def _elab_end(kind, ident, outcome, **kw):
    with open(ELAB, "a") as f: f.write(json.dumps(dict(event="end", kind=kind, ident=ident, outcome=outcome, time=time.strftime("%Y-%m-%dT%H:%M:%S"), **kw)) + "\n")


# ---------------------------------------------------------------- sources
def inst_pk_props():
    src = open(os.path.join(ROOT, PK)).read(); assert src.count("endmodule") == 1; i = src.rindex("endmodule")
    out = src[:i] + f'`include "{KLPROPS}"\n' + src[i:]
    p = os.path.join(BUILD49, "src", "pk_props", "mx_stream_pk.v"); os.makedirs(os.path.dirname(p), exist_ok=True)
    if not os.path.exists(p) or open(p).read() != out: open(p, "w").write(out)
    return os.path.relpath(p, ROOT)


def provenance(rb, size, mods):
    """the parameters of every engine module of the elaboration against the candidate (the Stage 4 record function, one engine module at a time); PART = 1 and R even
    for the D-K' intermediate (docs/317 section 2). -> (findings, label, hash)"""
    f = []; recs = []
    rb = {k: v for k, v in rb.items() if k not in ("fc_top", "kl_top")}
    for m in mods:
        vs = rb.get(m, [])
        if len(vs) != 1: f.append(f"{m}: {len(vs)} elaborated parameter variants, exactly one expected"); continue
        if m == "mx_stream_pk" and (vs[0].get("PART") != 1 or vs[0].get("R", 1) % 2 != 0): f.append(f"mx_stream_pk outside the D-K' domain: PART={vs[0].get('PART')} R={vs[0].get('R')}")
        try: recs += S4.records({"mx_stream_p": vs, **{k: v for k, v in rb.items() if k in ("mx_cell", "win2f32")}}, size)
        except CP.Refused as e: f.append(f"{m}: CONFIGURATION REFUSED: {str(e)[-300:]}")
    extra = sorted(set(rb) - set(mods) - {"mx_cell", "win2f32"})
    if extra: f.append(f"parameterized modules outside the design list: {extra}")
    label = h = "-"
    if recs and not f:
        try: h, label = CP.combine(recs)
        except CP.Refused as e: f.append(f"CONFIGURATION REFUSED: {str(e)[-300:]}")
    return f, label, h


def pair_registers(mod):
    """every flip-flop bit of the flattened two-copy model, paired by name between u0 and u1. -> (sa, sb, findings)"""
    ffq = set()
    for c in mod["cells"].values():
        if T.S.is_ff(c["type"]): ffq |= {b for b in c["connections"]["Q"] if isinstance(b, int)}
    reg = {n: w["bits"] for n, w in mod["netnames"].items() if not w.get("hide_name", 0) and "$" not in n and w["bits"] and all(isinstance(b, int) and b in ffq for b in w["bits"])}
    f = []; sa = []; sb = []; covered = set()
    for n in sorted(reg):
        if n.startswith("u0."):
            m = "u1." + n[3:]
            if m not in reg or len(reg[m]) != len(reg[n]): f.append(f"register {n}: no counterpart of the same width in u1"); continue
            sa += [(n, i) for i in range(len(reg[n]))]; sb += [(m, i) for i in range(len(reg[m]))]; covered |= set(reg[n]) | set(reg[m])
        elif n.startswith("u1.") and "u0." + n[3:] not in reg: f.append(f"register {n}: no counterpart in u0")
        elif not n.startswith(("u0.", "u1.")): covered |= set(reg[n])
    left = ffq - covered
    if left:
        hidden = sorted({n for n, w in mod["netnames"].items() if any(isinstance(b, int) and b in left for b in w["bits"])})[:6]
        f.append(f"{len(left)} flip-flop bits without a paired public name (e.g. bits {sorted(left)[:4]}, names {hidden})")
    return sa, sb, f


def lint(size):
    """ONE lint / parameter-check elaboration at a size (counted): the intermediate inside each P1a top (KL-0 single, KL-1, KL-2, KL-2c two-copy), read, elaborated
    (hierarchy -check, proc), the two-copy tops also flattened and memory-mapped, the parameter read-back and the register pairing checked. Writes no model."""
    ident = f"lint:{size}"; _elab_begin("lint", ident); t0 = time.time()
    work = os.path.join(BUILD49, "lint", size)
    if os.path.exists(work): shutil.rmtree(work)
    os.makedirs(work); q = F.params(size); ch = lambda top: f"chparam {' '.join(f'-set {a} {b}' for a, b in q.items())} {top}"
    cfgs = [("kl0", "fc_top", f"read_verilog -formal -sv -DPD_RST_FREE -DP1_NOSHAPE -DP1_KL0 {TOPK} {inst_pk_props()} {T.STUBS}")] + \
           [(v, "kl_top", f"read_verilog -formal -sv -D{KLDEF[v]} {KLTOP} {T.ENGP} {PK} {T.STUBS}") for v in ("kl1", "kl2", "kl2c")]
    ys = ""
    for v, top, rd in cfgs:
        ys += f"design -reset\ndesign -reset-vlog\n{rd}\n{ch(top)}\nhierarchy -check -top {top}\nproc\nwrite_json {os.path.join(work, v + '_rb.json')}\n"
        if top == "kl_top": ys += f"{KEEP}\nflatten\nopt_clean\nmemory_collect\nmemory_map\nopt_clean\nwrite_json {os.path.join(work, v + '_flat.json')}\n"
    f = []
    try: FR.ys(ys, work, "lint")
    except Exception as e:
        _elab_end("lint", ident, "FAILED", error=str(e)[-600:], wall_s=round(time.time() - t0, 1)); raise
    try:
        _lint_post(cfgs, work, size, f)
    except Exception as e:
        _elab_end("lint", ident, "FAILED", error=f"{type(e).__name__}: {e}"[-600:], wall_s=round(time.time() - t0, 1)); raise
    _elab_end("lint", ident, "OK" if not f else "FINDINGS", findings=f, wall_s=round(time.time() - t0, 1))
    return f


def _lint_post(cfgs, work, size, f):
    for v, top, _ in cfgs:
        rb = CP.parse_yosys_json(os.path.join(work, v + "_rb.json"))
        pf, label, h = provenance(rb, size, ("mx_stream_pk",) if v == "kl0" else KLMODS[v]); f += [f"{v}: {x}" for x in pf]
        if top == "kl_top":
            mod = json.load(open(os.path.join(work, v + "_flat.json")))["modules"]["kl_top"]
            if [c for c in mod["cells"].values() if c["type"].startswith("$mem")]: f.append(f"{v}: memories left after memory_map")
            sa, sb, pf = pair_registers(mod); f += [f"{v}: {x}" for x in pf]
            if not sa: f.append(f"{v}: no register paired")


# ---------------------------------------------------------------- the formal models
def _key(ident):
    """review R-17 finding 6: the memo key covers the sources, the tools and the parameters, not only the model file"""
    files = [TOPK, KLTOP, KLOBS, KLPROPS, PK, T.ENGP, T.STUBS, "formal/pe2_pd/cell_ctl.vh"]
    return CP.cache_key(CP.sources_closure(files), T.TOOLS + [os.path.abspath(__file__)], CP.H([F.params(ident.split(":")[1]), ident]))


def _memo(work, ident):
    memo = os.path.join(work, "built.json")
    if os.path.exists(memo):
        d = json.load(open(memo))
        if d.get("key") == _key(ident) and os.path.exists(d["model"]) and CP.sha(d["model"]) == d["sha"]: return d
    return None


def lint_ok(size):
    ends = [e for e in elaborations() if e["event"] == "end" and e["kind"] == "lint" and e["ident"] == f"lint:{size}"]
    return bool(ends) and ends[-1]["outcome"] == "OK"


def build_kl0(ident):
    """kl0:<size>: the intermediate on formal/pe2_p1/fc_top_pk.sv without NA-K (P1_NOSHAPE), the KL-0 lines of kl_props.vh (counted elaboration; memoized)"""
    _, size = ident.split(":"); work = os.path.join(BUILD49, "models", ident.replace(":", "_"))
    d = _memo(work, ident)
    if d: return d
    if not lint_ok(size): raise V.InfraError(f"{ident}: the lint of {size} is not OK; no model elaboration")
    _elab_begin("model", ident); t0 = time.time()
    if os.path.exists(work): shutil.rmtree(work)
    os.makedirs(work); rb = os.path.join(work, "rb.json"); defs = ["PD_RST_FREE", "P1_NOSHAPE", "P1_KL0"]
    try: el, model = V.elaborate(dict(top="fc_top", sources=[TOPK, inst_pk_props(), T.STUBS], params=F.params(size), defines=defs, post_prep=[f"write_json {rb}", "flatten", "opt_clean -purge"]), work)
    except Exception as e:
        _elab_end("model", ident, "FAILED", error=str(e)[-600:], wall_s=round(time.time() - t0, 1)); raise
    try: f, label, h = provenance(CP.parse_yosys_json(rb), size, ("mx_stream_pk",)); os.remove(rb)
    except Exception as e:
        _elab_end("model", ident, "FAILED", error=str(e)[-600:], wall_s=round(time.time() - t0, 1)); raise
    named = sorted(a for a in el["assumes"] if "props.vh:" not in a and "kl_props" not in a)
    if named != ["a_reset"] or len(el["assumes"]) != 1: f.append(f"{ident}: assumptions {el['assumes']}, expected only a_reset")
    if len(el["asserts"]) != 2 or not all("kl_props.vh:" in a for a in el["asserts"]): f.append(f"{ident}: assertions {el['asserts']}, expected the two KL-0 lines")
    if el["covers"]: f.append(f"{ident}: covers {el['covers']}")
    d = dict(model=model, sha=CP.sha(model), el={k: len(v) for k, v in el.items()}, label=label, hash=h, findings=f, size=size, defines=defs, cuts=[], top=TOPK, kind="props", key=_key(ident))
    json.dump(d, open(os.path.join(work, "built.json"), "w")); S4.rec_build(ident, round(time.time() - t0, 1), d["sha"])
    _elab_end("model", ident, "OK" if not f else "FINDINGS", findings=f, sha=d["sha"], wall_s=round(time.time() - t0, 1))
    return d


def build_kl(ident):
    """kl1 | kl2 | kl2c :<size>: the two-copy model of formal/pe2_p1/kl_top.sv, flattened, memories mapped, every register bit paired by name, the observer kl_obs.sv
    inserted (counted elaboration; memoized)"""
    v, size = ident.split(":"); work = os.path.join(BUILD49, "models", ident.replace(":", "_"))
    d = _memo(work, ident)
    if d: return d
    if not lint_ok(size): raise V.InfraError(f"{ident}: the lint of {size} is not OK; no model elaboration")
    _elab_begin("model", ident); t0 = time.time()
    if os.path.exists(work): shutil.rmtree(work)
    os.makedirs(work); q = F.params(size); dd = f"-D{KLDEF[v]}"
    il = os.path.join(work, "base.il"); js = os.path.join(work, "base.json"); rb = os.path.join(work, "rb.json")
    try:
        FR.ys(f"read_verilog -formal -sv {dd} {KLTOP} {T.ENGP} {PK} {T.STUBS}\nchparam {' '.join(f'-set {a} {b}' for a, b in q.items())} kl_top\nhierarchy -check -top kl_top\nproc\nwrite_json {rb}\n"
              f"{KEEP}\nflatten\nopt_clean\nmemory_collect\nmemory_map\nopt_clean\nrename -top kl_top\nwrite_rtlil -readable {il}\nwrite_json {js}\n", work, "base")
        f, label, h = provenance(CP.parse_yosys_json(rb), size, KLMODS[v]); os.remove(rb)
        mod = json.load(open(js))["modules"]["kl_top"]
        if [c for c in mod["cells"].values() if c["type"].startswith("$mem")]: f.append(f"{ident}: memories left after memory_map")
        sa, sb, pf = pair_registers(mod); f += [f"{ident}: {x}" for x in pf]
        nets = mod["netnames"]
        oa = [(o + "_a", i) for o in OUTN for i in range(len(nets[o + "_a"]["bits"]))]; ob = [(o + "_b", i) for o in OUTN for i in range(len(nets[o + "_b"]["bits"]))]
        con = dict(clk="\\clk", sa=T.vec(sa), sb=T.vec(sb), oa=T.vec(oa), ob=T.vec(ob), ra="\\st_refused_a", rb="\\st_refused_b", lg="\\lg", st="\\start", rdy="\\ready_a")
        cell = T.cell_text("\\u_obs", "\\kl_obs", dict(NS=max(1, len(sa)), NO=max(1, len(oa))), con)
        new, _ = FR.edit(open(il).read(), lambda it: "keep", cell); pil = os.path.join(work, "patched.il"); open(pil, "w").write(new)
        lst = {kk: os.path.join(work, kk + ".txt") for kk in ("assert", "assume", "cover")}
        FR.ys(f"read_rtlil {pil}\nread_verilog -formal -sv {dd} {KLOBS}\nhierarchy -top kl_top\nprep -top kl_top\nflatten\nopt_clean\nasync2sync\nchformal -lower\ndffunmap\n" +
              "".join(f"tee -q -o {p_} select -list t:${kk}\n" for kk, p_ in lst.items()) + f"write_smt2 -wires {os.path.join(work, 'model.smt2')}\n", work, "model")
        os.remove(pil); os.remove(il); os.remove(js)
    except Exception as e:
        _elab_end("model", ident, "FAILED", error=str(e)[-600:], wall_s=round(time.time() - t0, 1)); raise
    names = lambda p_: sorted(l.strip().split("/", 1)[-1] for l in open(p_) if l.strip()) if os.path.exists(p_) else []
    el = dict(asserts=names(lst["assert"]), assumes=names(lst["assume"]), covers=names(lst["cover"])); model = os.path.join(work, "model.smt2")
    if sorted(el["asserts"]) != (["u_obs.u_out", "u_obs.u_state"] if v == "kl2c" else ["u_obs.u_out", "u_obs.u_ref", "u_obs.u_state"]): f.append(f"{ident}: assertions {el['asserts']}")
    if sorted(el["assumes"]) != sorted(KLNAMED[v]): f.append(f"{ident}: assumptions {el['assumes']}, expected {KLNAMED[v]}")
    if el["covers"]: f.append(f"{ident}: covers {el['covers']}")
    d = dict(model=model, sha=CP.sha(model), el={k: len(x) for k, x in el.items()}, label=label, hash=h, findings=f, size=size, defines=[KLDEF[v]], cuts=[], top=KLTOP, kind="props",
             paired_bits=len(sa), compared_outputs=len(oa), key=_key(ident))
    json.dump(d, open(os.path.join(work, "built.json"), "w")); S4.rec_build(ident, round(time.time() - t0, 1), d["sha"])
    _elab_end("model", ident, "OK" if not f else "FINDINGS", findings=f, sha=d["sha"], paired_bits=len(sa), wall_s=round(time.time() - t0, 1))
    return d


def build49(m):
    if m.startswith("kl0:"): return build_kl0(m)
    if m.split(":")[0] in KLDEF: return build_kl(m)
    memo = os.path.join(S48.BUILD48, "models", m.replace(":", "_"), "built.json")        # review R-17 finding 5: the trace model only from its memo (no uncounted elaboration)
    if not (os.path.exists(memo) and json.load(open(memo))["sha"] == trace_sha()): raise V.InfraError(f"{m}: the memoized Stage 4.8 model is missing or differs from the recorded one")
    return S48.build48(m)


def negative_ok49(model, failed):
    """review R-17 finding 4: the control must fail the FRAME (u_state); u_ref is not elaborated in it"""
    return bool(failed) and model.startswith("kl2c:") and "u_obs.u_state" in failed and set(failed) <= {"u_obs.u_state", "u_obs.u_out"}


# ---------------------------------------------------------------- the plan (docs/318)
def plan49():
    P = []
    def j(name, alloc, model, mode, depth, limit, needs=(), **kw):
        P.append(dict(name=name, allocation=alloc, model=model, mode=mode, depth=depth, limit=limit, needs=list(needs), stage=STAGE49, release="docs/317", preregistration="docs/318", **kw))
    j(TRACE_OF + "__trace", "MA-7", TRACE_MODEL, "induction", 2, 30, ["s48_m8t_base_4x4k4", "e2_lc2_base_4x4k4", "e2_lc2_ind_4x4k4", "s42_dr_base_4x4k4", "s42_dr_ind_4x4k4", "s45_ilk0_base_4x4k4", "s45_ilk0_ind_4x4k4"],
      trace=True, expect="NEGATIVE", reason="docs/317 S48-2: DIAGNOSTIC of s48_m8t_ind_4x4k4 (DUT_FAILURE on m8t_pnew in Stage 4.8, preserved): the identical model (sha checked), mode and depth; never evidence")
    L = {"kl0": (10, 15, 40), "kl1": (20, 40, 150), "kl2": (20, 40, 180)}
    j("s49_kl2c_4x4k4", "P1A", "kl2c:4x4k4", "bmc", 3, 20, expect="NEGATIVE", reason="KL-2 control: E2 in both copies accepts an illegal non-reference SINGLE: the frame or the refusal must fail")
    for v, mode, depth in (("kl0", "induction", 2), ("kl1", "bmc", 3), ("kl2", "bmc", 3)):
        prev = ["s49_kl2c_4x4k4"] if v == "kl2" else []
        for s, lim in zip(SIZES, L[v]):
            n = f"s49_{v}_{s}"; j(n, "P1A", f"{v}:{s}", mode, depth, lim, prev); prev = prev + [n]
    names = [p["name"] for p in P]; assert len(set(names)) == len(names)
    old = {p["name"] for p in T.plan42()} | {p["name"] for p in S44.plan44()} | {p["name"] for p in S45.plan45()} | {p["name"] for p in S46.plan46()} | {p["name"] for p in S47.plan47()} | {p["name"] for p in S48.plan48()}
    assert not (set(names) & old), set(names) & old
    for a in CAPS:
        Ls = [p["limit"] for p in P if p["allocation"] == a]; assert Ls and max(Ls) <= ALLOC49[a]["per_job"] and sum(Ls) <= CAPS[a], (a, sum(Ls))
    assert not S4.check_plan_depths(P)
    return P


def trace_sha():
    for l in open(T.LEDGER):
        e = json.loads(l)
        if e.get("event") == "result" and e.get("name") == TRACE_OF: return e["data"]["model_sha256"]
    return None


def pre_committed49():
    f = []
    def g(*a):
        r = subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True)
        if r.returncode: f.append(f"git {' '.join(a[:3])}: exit {r.returncode}: {r.stderr.strip()[:200]}")
        return r.stdout
    try:
        if json.loads(g("show", "HEAD:results/pe2_s4/plan_formal_s49.json"))["checks"] != json.loads(json.dumps(plan49())): f.append("results/pe2_s4/plan_formal_s49.json in HEAD is not the plan of this runner")
    except Exception:
        f.append("results/pe2_s4/plan_formal_s49.json is not committed")
    if not g("log", "--format=%H", "-1", "--", PREREG).strip(): f.append(f"the preregistration {PREREG} is not committed")
    dirty = g("status", "--porcelain", "--", "tools", "formal", "pe2", PREREG, "results/pe2_s4/plan_formal_s49.json").strip()
    if dirty: f.append(f"uncommitted runner, harness, engine or preregistration changes: {dirty[:300]}")
    try: V.snapshot()
    except Exception as e: f.append(f"pinned snapshot: {e}")
    return f + [f"source missing: {x}" for x in SRC49 if not os.path.exists(os.path.join(ROOT, x))]


def run49(alloc):
    P49 = plan49(); mine = [p for p in P49 if p["allocation"] == alloc]
    b = X.Batch(T.STAGE, T.LEDGER, ALLOC49); started = set(b.started()); res = b.results()
    P = S4.dep_order([p for p in mine if p["name"] not in started]); want = sum(p["limit"] for p in P)
    spent = round(sum(res[p["name"]]["cost"] for p in P49 if p["allocation"] == alloc and p["name"] in res), 1)
    left = round(ALLOC49[alloc]["total"] - b.used(alloc), 1)
    if not P: print(alloc, "nothing left to start"); return {}
    if spent + want > CAPS[alloc] or left < want:
        print(f"{alloc}: STOP before starting: Stage 4.9 recorded {spent} s + pending {want} s vs cap {CAPS[alloc]} s; ledger balance {left} s"); return {}
    print(f"{alloc}: Stage 4.9 recorded {spent} s + pending {want} s <= cap {CAPS[alloc]} s; ledger balance {left} s")
    built, early = {}, []
    def pre_static():
        early.extend(S4.C.pre_tools() + pre_committed49()); return list(early)
    def pre_build():                                                   # review R-17 finding 2: no model is built here; each check builds its own model (fail-fast per obligation)
        return []
    def job(p):
        def execute(ctx):
            try:
                m = built[p["model"]] = built.get(p["model"]) or build49(p["model"])
            except Exception as e:
                return "ERROR", 0.0, dict(detail=f"model {p['model']}: BUILD FAILED: {type(e).__name__}: {e}"[-700:])
            if m["findings"]: return "ERROR", 0.0, dict(detail=f"model {p['model']}: BUILD FINDINGS: {m['findings'][:4]}"[-700:])
            if p.get("trace") and m["sha"] != trace_sha(): return "ERROR", 0.0, dict(detail=f"{p['name']}: model sha differs from the recorded {TRACE_OF} model")
            man = V.manifest(T.STAGE, "formal__" + p["name"], [os.path.join(ROOT, x) for x in SRC49], dict({k: v for k, v in p.items() if k != "name"}, model_sha256=m["sha"], cuts=m["cuts"], defines=m["defines"]), f"python3 tools/pe2_s49_formal.py run {alloc}", out=os.path.join(T.RES, "manifests"))
            kept = os.path.join(T.RES, "solver_logs", p["name"] + ".log"); os.makedirs(os.path.dirname(kept), exist_ok=True)
            vcd = os.path.join(T.RES, "traces", p["name"] + ".vcd") if p.get("trace") else None
            if vcd: os.makedirs(os.path.dirname(vcd), exist_ok=True)
            stt, cost, d = S4.smtbmc_kept(m["model"], p["mode"], p["depth"], p["limit"], kept, vcd)
            if vcd: d["trace"] = os.path.relpath(vcd, ROOT) if os.path.exists(vcd) else None
            d["solver_log"] = os.path.relpath(kept, ROOT); d["solver_log_sha256"] = CP.sha(kept)
            if stt in ("PASS", "FAIL"):
                lg = open(kept).read()
                if S4.log_status(lg) != stt: stt = "ERROR"; d["tail"] = f"runner status disagrees with the solver log ({S4.log_status(lg)})"
            if p.get("expect") == "NEGATIVE" and not p.get("trace") and stt == "FAIL" and not negative_ok49(p["model"], d["asserts_failed"]):
                stt = "ERROR"; d["tail"] = f"negative control model: assertions other than the control's own failed: {d['asserts_failed'][:6]}"
            return stt, cost, dict(manifest=man["name"], model_sha256=m["sha"], config_label=m["label"], config_hash=m["hash"], elaborated=m["el"], cuts=m["cuts"], defines=m["defines"], size=m["size"], mode=p["mode"], depth=p["depth"],
                                   detail=str(d.get("asserts_failed") or d.get("tail") or ""), **{k: d[k] for k in ("command", "asserts_failed", "solver_log", "solver_log_sha256", "last_step", "trace") if k in d},
                                   **{k: m[k] for k in ("paired_bits", "compared_outputs", "top") if k in m})
        return dict(name=p["name"], allocation=p["allocation"], limit=p["limit"], kind="formal", expect=p.get("expect", "PASS"), essential=True, needs=p["needs"], execute=execute, info=dict(model=p["model"], mode=p["mode"], depth=p["depth"]))
    out = b.run([job(p) for p in P], checks=[pre_static, pre_build])
    print(json.dumps(b.accounting()[alloc]))
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["plan"]:
        os.makedirs(T.RES, exist_ok=True); P = plan49()
        json.dump(dict(stage=STAGE49, release="docs/317", preregistration="docs/318", policy=X.POLICY, caps=CAPS, elaboration_caps=ELAB_CAPS, allocations=ALLOC49, checks=P), open(PLAN49, "w"), indent=1)
        print(len(P), {x: sum(p["limit"] for p in P if p["allocation"] == x) for x in CAPS})
    elif len(a) == 2 and a[0] == "lint" and a[1] in SIZES:
        print(json.dumps(lint(a[1]), indent=1))
    elif len(a) == 2 and a[0] == "build":
        b = build49(a[1]); print(json.dumps(b, indent=1, default=str)[:3000])
    elif a == ["elaborations"]:
        for e in elaborations(): print(json.dumps(e))
    elif len(a) == 2 and a[0] == "run" and a[1] in CAPS:
        run49(a[1])
    else:
        sys.exit(__doc__)
