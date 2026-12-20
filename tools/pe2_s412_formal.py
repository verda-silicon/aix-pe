#!/usr/bin/env python3
"""PE-2 Stage 4.12 S411-R (owner's decision docs/332; preregistration docs/333): the recovery of the Stage 4.11 structural-first KL-1 / KL-2 construction (docs/328,
UNCHANGED) with a corrected netlist loader, the re-analysis of the retained control netlists, and the Route A observations of the KL-4 premise transfer (docs/330).

    python3 tools/pe2_s412_formal.py plan          -> results/pe2_s4/plan_formal_s412.json (builds and runs nothing)
    python3 tools/pe2_s412_formal.py run <ALLOC>   the checks of ONE size allocation, each ONCE, through tools/pe2_exec.py policy 2
    python3 tools/pe2_s412_formal.py transfer      evaluates the preregistered Route A conditions from the recorded reports and ledger (builds and runs nothing)

What changes against tools/pe2_s411_formal.py (which stays as committed and is imported, never patched):
  LOADER   load_top(): the module of a yosys JSON is found by identity, not by a guessed key: exactly one module, its key the plain name (renamed builds) or the
           parameter-derived form `$paramod$<40 hex>\\<name>` (the retained Stage 4.11 netlists), its `hdlname` and `top` attributes and its source file as expected,
           the flattened module the one of the read-back JSON (same key); anything else is a FINDING (fail closed), never a guess
  BUILD    build_struct(): `rename -top <engine>` after `flatten` for every new structural elaboration; the elaboration ledger records both engines and the wall times
  REANALYSIS  reanalyse(): the retained st:e2mut:4x4k4 netlists, their sha256 checked against docs/329 before and after, analysed by the corrected loader and the
           comparator; NO elaboration (an `analysis` event in the elaboration ledger, not a `begin`)
  ROUTE A  compare2(): the docs/328 comparator generalised to a set of cuts; the structural report adds the observations of docs/333 section 4 (supports of the admission
           cones, write-port and grant reads, the comparison with the grant `g` also cut, `g`'s own cone, init attributes, every engine signal read by the transferred
           property lines). They do NOT change the docs/328 classification of a structural check
Allocations (docs/327 section 4, docs/332 section 2): the Stage 4.11 allocations S411-4 / S411-16 / S411-64 (180 / 240 / 480 s; 6 / 6 / 6 elaborations), the failed
st:e2mut:4x4k4 elaboration still counted (5 remain at 4x4). No retry, no transfer, no full-engine miter. Like every runner since Stage 4.5 this runner PATCHES NOTHING."""
import gzip, hashlib, json, os, re, shutil, subprocess, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__)]
import pe2_s42_formal as T  # noqa: E402
import pe2_s49_formal as S49  # noqa: E402
import pe2_s410_formal as S410  # noqa: E402
import pe2_s411_formal as S411  # noqa: E402
V, CP, X, F, S4, FR = T.V, T.CP, T.X, T.F, T.S4, T.FR

STAGE = "4.12"
SIZES = S411.SIZES; ALLOC_OF = S411.ALLOC_OF; CAPS = S411.CAPS; ELAB_CAPS = S411.ELAB_CAPS; PER_JOB = S411.PER_JOB; ALLOCD = S411.ALLOCD
BUILDD = S411.BUILDD; ELAB = S411.ELAB; LIM = S411.LIM
PLAND = os.path.join(T.RES, "plan_formal_s412.json"); PREREG = "docs/333_pe2_stage4_12_s411r_preregistration.md"
ROUTEA = os.path.join(T.RES, "route_a_s412.json")
SRCD = S411.SRCD + ["tools/pe2_s412_formal.py"]
ENGINES = (("a", T.ENGP, "mx_stream_p"), ("b", S411.PK, "mx_stream_pk"))
GRANT = "g"                                                    # the grant wire of the KL-4 / S42_DR models (`cutpoint w:dut.g`, tools/pe2_s46_formal.py)
CUTS1, CUTS2 = ("acc",), ("acc", "g")
USED_BEFORE = {"S411-4": 1, "S411-16": 0, "S411-64": 0}       # Stage 4.11 elaborations that stay counted (the failed st:e2mut:4x4k4; docs/332 section 2)
# the retained Stage 4.11 control netlists (docs/329 section 2, recorded before any analysis)
RETAINED_DIR = os.path.join(BUILDD, "models", "st_e2mut_4x4k4")
RETAINED = {"a.json": "3f046a791fdaf3dea254e08dbf48e94b23b0873fae5de2c55c0892669531ccf7", "b.json": "a57ee47c9b039d4a5504f3489129767b1ea7c8271c522f822904eca0edaabab9",
            "a_rb.json": "68396c714c6e176ee654ddbf3ecb750dc03632886b977ecee8c21b18b5089c76", "b_rb.json": "f225611ceda4f5de801525d84cb7ffbf2edb493ab7c808f02560e99762af7abc",
            "struct.ys": "3849b3fc8b42083bb8a954e08b228494def2097404e674b6126cd41e5cb9dc48"}
CSR_DIR = os.path.join(BUILDD, "models", "s412_csr_4x4k4")
MUT_NS_SRC = os.path.relpath(os.path.join(BUILDD, "src", "mut_ns", "mx_stream_pk.v"), ROOT)
# the transferred property lines (docs/330: the lifecycle list and S42_DR) and the signals they must not read (docs/333 section 4, T-3)
PROPS_T = (("formal/pe2_s4/engp_props.vh", "S4_L"), ("formal/pe2_s42/s42_props.vh", "S42_DRL"))
FORBIDDEN_READS = ("start", "st_refused", "out_data", "out1_data")
VKW = {"assert", "assume", "cover", "if", "else", "begin", "end", "always", "posedge", "negedge", "or", "and", "not", "wire", "reg", "signed", "localparam", "genvar",
       "integer", "generate", "endgenerate", "for", "assign"}


# ---------------------------------------------------------------- the corrected loader (docs/332 section 2)
PARAMOD = re.compile(r"\$paramod\$[0-9a-f]{40}\\(\w+)")


def _attr_true(v):
    return isinstance(v, str) and re.fullmatch(r"0*1", v) is not None or v == 1


def load_top(path, name, src, form, rb_path=None):
    """the engine module of a flattened yosys JSON, by identity. form: 'renamed' (key must be `name`) or 'paramod' (key must be `$paramod$<hash>\\name`). -> (module or
    None, key, findings). Fail closed: any malformed, ambiguous or unexpected content is a finding and no module is returned"""
    f = []
    try:
        j = json.load(open(path))
    except Exception as e:
        return None, None, [f"{path}: not a readable JSON netlist: {type(e).__name__}: {str(e)[:200]}"]
    mods = j.get("modules") if isinstance(j, dict) else None
    if not isinstance(mods, dict) or not mods: return None, None, [f"{path}: no `modules` object"]
    if len(mods) != 1: return None, None, [f"{path}: {len(mods)} modules, exactly one expected after flatten: {sorted(mods)[:4]}"]
    key, mod = next(iter(mods.items()))
    if form == "renamed":
        if key != name: f.append(f"{path}: module key {key!r}, expected {name!r} (renamed top)")
    elif form == "paramod":
        m = PARAMOD.fullmatch(key)
        if not m or m.group(1) != name: f.append(f"{path}: module key {key!r}, expected the parameter-derived form of {name!r}")
    else:
        f.append(f"unknown loader form {form!r}")
    if not isinstance(mod, dict) or not all(isinstance(mod.get(k), dict) for k in ("ports", "cells", "netnames")): return None, key, f + [f"{path}: module {key!r} malformed"]
    a = mod.get("attributes", {})
    if a.get("hdlname") != name: f.append(f"{path}: hdlname {a.get('hdlname')!r}, expected {name!r}")
    if not _attr_true(a.get("top")): f.append(f"{path}: module {key!r} is not marked top")
    if not str(a.get("src", "")).startswith(src + ":"): f.append(f"{path}: source {a.get('src')!r}, expected {src}")
    if rb_path is not None:                                    # the read-back (pre-flatten) JSON of the same design: its single top is this module (same key, or before `rename -top`)
        try:
            rb = json.load(open(rb_path))["modules"]
            tops = [k for k, v in rb.items() if _attr_true(v.get("attributes", {}).get("top"))]
            ok = len(tops) == 1 and (tops[0] == key if form == "paramod" else (tops[0] == name or (PARAMOD.fullmatch(tops[0]) is not None and PARAMOD.fullmatch(tops[0]).group(1) == name)))
            if not ok: f.append(f"{rb_path}: top modules {tops}, expected exactly the module of {path}")
            elif rb[tops[0]].get("attributes", {}).get("hdlname") != name: f.append(f"{rb_path}: top {tops[0]!r} hdlname {rb[tops[0]].get('attributes', {}).get('hdlname')!r}")
        except Exception as e:
            f.append(f"{rb_path}: not a readable read-back netlist: {type(e).__name__}: {str(e)[:200]}")
    if rb_path is not None and not any("read-back" in x for x in f):   # review R-21 finding 7: the flattened module's parameters are the read-back top's
        try:
            rbm = json.load(open(rb_path))["modules"]; rt = [v for v in rbm.values() if _attr_true(v.get("attributes", {}).get("top"))]
            if len(rt) == 1 and mod.get("parameter_default_values") != rt[0].get("parameter_default_values"): f.append(f"{path}: parameter values differ from the read-back top's")
        except Exception as e:
            f.append(f"{rb_path}: {type(e).__name__}: {str(e)[:200]}")
    for pn, p in mod["ports"].items():
        if not isinstance(p, dict) or p.get("direction") not in ("input", "output", "inout") or not isinstance(p.get("bits"), list): f.append(f"{path}: port {pn} malformed")
    for cn, c in mod["cells"].items():
        if not isinstance(c, dict) or not isinstance(c.get("connections"), dict) or not isinstance(c.get("type"), str): f.append(f"{path}: cell {cn} malformed"); break
    return (None if f else mod), key, f


# ---------------------------------------------------------------- the comparator, generalised to a set of cuts (docs/328 section 2.1 for cuts = (acc,))
class Net(S411.Net):
    """S411.Net (unchanged: ports, register names, drivers, the acc cut check) plus further cuts by name and position"""
    def __init__(self, mod, tag, cuts=CUTS1):
        super().__init__(mod, tag)
        self.cuts = {}
        for cname in cuts:
            if cname == "acc":                                 # S411.Net checks acc (review R-21 finding 8: not twice)
                self.cuts.update({b: ("acc", i) for b, i in self.cut.items()}); continue
            cb = mod["netnames"].get(cname, {}).get("bits", [])
            pos = {b: (cname, i) for i, b in enumerate(cb) if isinstance(b, int)}
            if len(cb) != 1 or len(pos) != 1 or any(b in self.inb or b not in self.drv for b in pos): self.f.append(f"{tag}: the cut `{cname}` is not a 1-bit internally driven net")
            if set(pos) & set(self.cuts): self.f.append(f"{tag}: the cut `{cname}` shares a bit with another cut")
            self.cuts.update(pos)


class Hasher(S411.Hasher):
    """S411.Hasher with one flag per cut (CUTF for acc, GRANTF for g) and the reverse table (for supports)"""
    GRANTF = 16
    def __init__(self):
        super().__init__(); self.keys = []
    def intern(self, key, fl):
        i = self.tab.get(key)
        if i is None: i = self.tab[key] = len(self.flags); self.flags.append(fl); self.keys.append(key)
        return i
    def leaf(self, net, b):
        if b in net.cuts:
            cname, i = net.cuts[b]; return self.intern(("CUT", cname, i), self.CUTF if cname == "acc" else self.GRANTF)
        return super().leaf(net, b)
    def support(self, ids):
        """the leaves under the given ids: sorted 'in:<port>', 'reg:<name>', 'cut:<name>', 'const', 'free:<kind>'"""
        seen, out, st = set(), set(), list(ids)
        while st:
            i = st.pop()
            if i in seen: continue
            seen.add(i); k = self.keys[i]
            if k[0] == "C": st += [x for _, t in k[5] for x in t]
            elif k[0] == "FF": st += [x for _, t in k[3] for x in t]
            elif k[0] == "IN": out.add(f"in:{k[1]}")
            elif k[0] == "Q": out.add(f"reg:{k[1]}")
            elif k[0] == "CUT": out.add(f"cut:{k[1]}")
            elif k[0] == "K": out.add("const")
            else: out.add(f"free:{k[0]}")
        return sorted(out)


def _ff_keys(h, net, memo, cmemo):
    return S411.ff_keys(h, net, memo, cmemo)


def compare2(mod_a, mod_b, cuts=CUTS1, observe=()):
    """the complete structural correspondence of two engine netlists with the given cuts; for cuts = (acc,) exactly the docs/328 comparison (S411.compare's fields and
    verdicts; tested). `observe`: engine net names whose ids are reported (docs/333 section 4, T-3). -> report"""
    A, B = Net(mod_a, "a", cuts), Net(mod_b, "b", cuts); h = Hasher(); f = A.f + B.f
    for N in (A, B):
        if N.mems: f.append(f"{N.tag}: memories left after memory_map: {N.mems[:4]}")
    if {k: len(v) for k, v in A.inp.items()} != {k: len(v) for k, v in B.inp.items()}: f.append("input ports differ")
    if {k: len(v) for k, v in A.outp.items()} != {k: len(v) for k, v in B.outp.items()}: f.append("output ports differ")
    if sorted(A.every) != sorted(B.every): f.append("register name lists differ")
    base = dict(cuts=list(cuts), registers=0, register_bits_unmatched=[], outputs={}, output_bits_unmatched=[], start_leak=dict(a=[], b=[]), free_in_compared=[], delta_seen={},
                boundary_reads_write_ports={}, boundary_reads_grant={}, support={}, observed={}, nodes=0, xz=0, register_list=[], cell_types=dict(a=A.types, b=B.types))
    if f and any("cut" in x or "allow-list" in x or "driver" in x for x in f):
        return dict(base, findings=f)
    ma, ca, mb, cb = {}, {}, {}, {}
    try:
        fa, x = _ff_keys(h, A, ma, ca); f += x
        fb, x = _ff_keys(h, B, mb, cb); f += x
    except S411.LoopError as e:
        f.append(str(e)); fa = fb = {}
    if set(fa) != set(fb): f.append(f"register sets differ: only a {sorted(set(fa) - set(fb))[:6]}, only b {sorted(set(fb) - set(fa))[:6]}")
    regs = sorted(set(fa) & set(fb)); reg_un = [r for r in regs if fa[r] != fb[r]]
    out_cls = {}; out_un = []; leak = {"a": [], "b": []}; free_bad = []; wr = {}; gr = {}; sup = {}; ids_out = {}
    for pn in sorted(A.outp):
        if pn not in B.outp: continue
        ia = h.bits(A, ma, ca, A.outp[pn]); ib = h.bits(B, mb, cb, B.outp[pn]); ids_out[pn] = (ia, ib)
        cls = "EXCLUDED" if pn in S411.EXCLUDED_OUT else "BOUNDARY" if pn in S411.BOUNDARY_OUT else "MATCHED" if ia == ib else "UNMATCHED"
        out_cls[pn] = cls
        if cls == "UNMATCHED": out_un += [f"{pn}[{i}]" for i, (p, q) in enumerate(zip(ia, ib)) if p != q]
        if cls in ("MATCHED", "UNMATCHED"):
            for tag, ids in (("a", ia), ("b", ib)):
                if any(h.flags[i] & h.START for i in ids): leak[tag].append(pn)
                if any(h.flags[i] & h.FREE for i in ids): free_bad.append(f"{tag}:{pn}")
        if pn in S411.BOUNDARY_OUT:
            wr[pn] = bool(any(h.flags[i] & h.WRITE for i in ia + ib)); gr[pn] = bool(any(h.flags[i] & h.GRANTF for i in ia + ib))
            sup[pn] = dict(a=h.support(ia), b=h.support(ib))
    for tag, fk in (("a", fa), ("b", fb)):
        for r, i in fk.items():
            if h.flags[i] & h.START: leak[tag].append(f"{r[0]}[{r[1]}]")
            if h.flags[i] & h.FREE: free_bad.append(f"{tag}:{r[0]}[{r[1]}]")
    def drv_in(N, memo, cm, cname):                           # the inputs of the driver cells of a cut (the cut leaves hide the cone itself)
        cells = sorted({N.drv[b][0] for b, (c, _) in N.cuts.items() if c == cname})
        return [i for cn in cells for p in sorted(N.m["cells"][cn]["connections"]) if N.m["cells"][cn]["port_directions"][p] == "input"
                for i in h.bits(N, memo, cm, N.m["cells"][cn]["connections"][p])]
    da, db = drv_in(A, ma, ca, "acc"), drv_in(B, mb, cb, "acc")
    wr["acc"] = bool(any(h.flags[i] & h.WRITE for i in da + db)); gr["acc"] = bool(any(h.flags[i] & h.GRANTF for i in da + db))
    sup["acc"] = dict(a=h.support(da), b=h.support(db))
    delta = dict(acc_driver_differs=da != db, st_refused_differs=("st_refused" in ids_out and ids_out["st_refused"][0] != ids_out["st_refused"][1]))
    nodes, xz = len(h.flags), h.xz                            # docs/328 fields before any observation (review R-21 finding 8)
    obs = {}
    for n in observe:                                         # docs/333 section 4 (T-3, T-5): the engine nets read by the transferred lines, and g's own cone
        try: obs[n] = _observe(h, n, (A, ma, ca), (B, mb, cb))
        except Exception as e: obs[n] = dict(error=f"{type(e).__name__}: {str(e)[:200]}")   # review R-21 finding 6: an observation never changes the S verdict
    return dict(base, findings=f, registers=len(regs), register_bits_unmatched=[f"{r[0]}[{r[1]}]" for r in reg_un], outputs=out_cls, output_bits_unmatched=out_un,
                start_leak=leak, free_in_compared=free_bad, delta_seen=delta, boundary_reads_write_ports=wr, boundary_reads_grant=gr, support=sup, observed=obs,
                nodes=nodes, xz=xz, register_list=sorted(A.every))


def elements(mod, n):
    """the netlist names of engine net `n`: `n` itself, or (an unpacked array after memory_map / mem2reg) every `n[<int>]`, by index (review R-21 finding 1)"""
    if n in mod["netnames"]: return [n]
    el = [(int(m.group(1)), k) for k in mod["netnames"] for m in [re.fullmatch(re.escape(n) + r"\[(\d+)\]", k)] if m]
    return [k for _, k in sorted(el)]


def _observe(h, n, a, b):
    (A, ma, ca), (B, mb, cb) = a, b
    ea, eb = elements(A.m, n), elements(B.m, n)
    if not ea or not eb or ea != eb: return dict(found=dict(a=bool(ea), b=bool(eb)), elements=dict(a=ea[:8], b=eb[:8]))
    ia = [i for e in ea for i in h.bits(A, ma, ca, A.m["netnames"][e]["bits"])]; ib = [i for e in eb for i in h.bits(B, mb, cb, B.m["netnames"][e]["bits"])]
    fl = 0
    for i in ia + ib: fl |= h.flags[i]
    return dict(found=dict(a=True, b=True), elements=ea, width=len(ia), matched=ia == ib, start=bool(fl & h.START), free=bool(fl & h.FREE), write=bool(fl & h.WRITE),
                reads_acc=bool(fl & h.CUTF), reads_grant=bool(fl & h.GRANTF))


def init_attrs(mod):
    return sorted(n for n, w in mod["netnames"].items() if "init" in w.get("attributes", {}))


def ff_census(mod):
    """per flip-flop type: bits; and the control connections, an input-port bit by its port name, any other bit as `internal` (review R-21 finding 4: net aliases
    are not compared; the cones of the controls are part of S's register keys) (docs/333 section 4, T-6)"""
    nm = {}
    for pn, p in mod["ports"].items():
        if p["direction"] == "input":
            for b in p["bits"]:
                if isinstance(b, int): nm[b] = pn
    out = {}
    for c in mod["cells"].values():
        if c["type"] not in S411.FF_TYPES: continue
        e = out.setdefault(c["type"], dict(bits=0, controls=set())); e["bits"] += len(c["connections"]["Q"])
        for p in ("ARST", "SRST", "EN", "CE", "SET", "CLR", "CLK", "AD", "ALOAD"):
            if p in c["connections"]: e["controls"] |= {f"{p}:{nm.get(b, 'internal') if isinstance(b, int) else 'const'}" for b in c["connections"][p]}
    return {t: dict(bits=v["bits"], controls=sorted(map(str, v["controls"]))) for t, v in sorted(out.items())}


# ---------------------------------------------------------------- the signals read by the transferred property lines (text; docs/333 section 4, T-3)
def _code(p):
    return [re.sub(r"//.*", "", l) for l in open(os.path.join(ROOT, p))]


def _split_top(s):
    out, d, cur = [], 0, ""
    for ch in s:
        if ch in "({[": d += 1
        elif ch in ")}]": d -= 1
        if ch == "," and d == 0: out.append(cur); cur = ""
        else: cur += ch
    return out + [cur]


def _ids(s):
    s = re.sub(r"\d+'[sS]?[bodhBODH][0-9a-fA-FxXzZ_]+", " ", s)
    return set(re.findall(r"(?<![`$\w'.])[A-Za-z_]\w*", s))


def prop_reads(path, mac):
    """-> (the macro lines, {props-local name: its definition text}, the engine-side identifiers read, transitively through the props-local definitions)"""
    L = _code(path); lines = [l for l in L if f"`{mac} (" in l]
    local = {}
    for l in L:
        for m in re.finditer(r"(?:\(\*[^*]*\*\)\s*)?\b(wire|reg|localparam|genvar|integer)\b(\s+signed)?\s*(\[[^\]]*\])?\s*([^;]*);", l):
            for part in _split_top(m.group(4)):
                part = part.strip()
                if not part: continue
                nm = re.match(r"([A-Za-z_]\w*)", part)
                if nm: local[nm.group(1)] = (part.split("=", 1)[1] if "=" in part else "") + " " + (m.group(3) or "")
    for n in list(local):                                     # non-blocking assignments to props-local registers
        for l in L:
            mm = re.search(rf"\b{n}\s*<=\s*([^;]*);", l)
            if mm: local[n] += " " + mm.group(1)
    todo = set()
    for l in lines: todo |= _ids(l.split(f"`{mac}", 1)[1])
    seen, eng = set(), set()
    while todo:
        n = todo.pop()
        if n in seen or n in VKW: continue
        seen.add(n)
        if n in local: todo |= _ids(local[n])
        else: eng.add(n)
    return lines, local, sorted(eng)


def engine_constants(path):
    txt = "\n".join(_code(path)); out = set()
    for m in re.finditer(r"\b(?:localparam|parameter)\b\s*(?:\[[^\]]*\])?\s*([^;)]*)", txt):
        for part in _split_top(m.group(1)):
            nm = re.match(r"\s*(?:parameter\s+)?([A-Za-z_]\w*)\s*=", part)
            if nm: out.add(nm.group(1))
    return out


def observed_names():
    """every engine-side identifier read by the transferred lines, minus the engine's parameters and localparams"""
    k = engine_constants(T.ENGP); names = set()
    for p, mac in PROPS_T: names |= set(prop_reads(p, mac)[2])
    return sorted(names - k), sorted(names & k)


# ---------------------------------------------------------------- the structural checks
def _sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for blk in iter(lambda: fh.read(1 << 20), b""): h.update(blk)
    return h.hexdigest()


def _report(ja, jb, f, params, observe):
    t1 = time.time(); rep = compare2(ja, jb, CUTS1, observe); rep["findings"] = f + rep["findings"]
    try:                                                      # Route A observations: never change the S verdict (review R-21 finding 6)
        g2 = compare2(ja, jb, CUTS2, observe)                # T-5: the same netlists with the grant also cut
        rep["grant_cut"] = {k: g2[k] for k in ("cuts", "findings", "registers", "register_bits_unmatched", "outputs", "output_bits_unmatched", "start_leak", "free_in_compared",
                                               "delta_seen", "boundary_reads_write_ports", "boundary_reads_grant", "support", "observed", "nodes", "xz")}
    except Exception as e: rep["grant_cut"] = dict(observation_error=f"{type(e).__name__}: {str(e)[:300]}")
    try: rep["init_attributes"] = dict(a=init_attrs(ja), b=init_attrs(jb))
    except Exception as e: rep["init_attributes"] = dict(observation_error=f"{type(e).__name__}: {str(e)[:300]}")
    try: rep["ff_census"] = dict(a=ff_census(ja), b=ff_census(jb))
    except Exception as e: rep["ff_census"] = dict(observation_error=f"{type(e).__name__}: {str(e)[:300]}")
    rep["compare_wall_s"] = round(time.time() - t1, 1); rep["parameters"] = params
    return rep


def build_struct(ident):
    """docs/328 section 2.1 with the corrected loader: one yosys run elaborating E2 and the intermediate (one counted elaboration; both engines recorded)"""
    _, pair, size = ident.split(":"); assert pair == "e2pk", ident
    work = os.path.join(BUILDD, "models", ident.replace(":", "_"))
    S411._elab_begin(ident, size); t0 = time.time()
    if os.path.exists(work): shutil.rmtree(work)
    os.makedirs(work); q = dict(F.params(size), PART=1); ys = ""
    for tag, src, top in ENGINES:                               # the docs/328 pass order; `rename -top` after flatten (docs/332 section 2)
        ys += (f"design -reset\ndesign -reset-vlog\nread_verilog -formal -sv {src} {T.STUBS}\nchparam {' '.join(f'-set {a} {b}' for a, b in q.items())} {top}\n"
               f"hierarchy -check -top {top}\nproc\nwrite_json {os.path.join(work, tag + '_rb.json')}\nflatten\nrename -top {top}\nopt_clean\nmemory_collect\nmemory_map\nopt_clean\n"
               f"write_json {os.path.join(work, tag + '.json')}\n")
    try:
        FR.ys(ys, work, "struct"); t_y = round(time.time() - t0, 1)
        f, params, mods = [], {}, {}
        for tag, src, top in ENGINES:
            rbp = os.path.join(work, tag + "_rb.json"); rb = CP.parse_yosys_json(rbp)
            pf, _, _ = S49.provenance(rb, size, (top,)); f += [f"{tag}: {x}" for x in pf]
            vs = rb.get(top, [])
            if len(vs) != 1 or vs[0].get("PART") != 1 or vs[0].get("R", 1) % 2: f.append(f"{tag}: {top} parameters {vs}: PART = 1 and even R required")
            params[top] = vs[0] if vs else {}
            mod, key, lf = load_top(os.path.join(work, tag + ".json"), top, src, "renamed", rbp); f += lf; mods[tag] = mod
        if mods["a"] is None or mods["b"] is None: raise V.InfraError(f"loader findings: {f[:4]}")
        obs = observed_names()[0] + [GRANT]
        rep = _report(mods["a"], mods["b"], f, params, obs)
        for tag in ("a", "b"):
            pth = os.path.join(work, tag + ".json"); rep[f"netlist_{tag}_sha256"] = CP.sha(pth)
            subprocess.run(["gzip", "-9", "-f", pth], check=True); os.remove(os.path.join(work, tag + "_rb.json"))
    except Exception as e:
        S411._elab_end(ident, size, "FAILED", error=f"{type(e).__name__}: {e}"[-600:], wall_s=round(time.time() - t0, 1), engines=[e_[2] for e_ in ENGINES]); raise
    rep["yosys_wall_s"] = t_y; rep["wall_s"] = round(time.time() - t0, 1); json.dump(rep, open(os.path.join(work, "report.json"), "w"), indent=1)
    S411._elab_end(ident, size, "OK" if not rep["findings"] else "FINDINGS", findings=rep["findings"][:6], wall_s=rep["wall_s"], yosys_wall_s=t_y, compare_wall_s=rep["compare_wall_s"],
                   registers=rep["registers"], engines=[e_[2] for e_ in ENGINES], engine_elaborations=2, counted=1)
    return rep


def retained_ok(d=None):
    """docs/332 section 2: every retained file against the docs/329 sha256. -> findings"""
    f = []; d = d or RETAINED_DIR
    for n, h in RETAINED.items():
        p = os.path.join(d, n)
        if not os.path.exists(p): f.append(f"retained {n}: missing"); continue
        got = _sha_file(p)
        if got != h: f.append(f"retained {n}: sha256 {got}, docs/329 records {h}")
    return f


def mutant_text():
    """the docs/328 C-S mutant text (S411.MUT_NS applied to the intermediate), computed without writing anything"""
    src = open(os.path.join(ROOT, S411.PK)).read()
    for a, b in S411.MUT_NS:
        assert src.count(a) == 1, a; src = src.replace(a, b)
    return src


def reanalyse(ident):
    """the retained st:e2mut:4x4k4 netlists, by the corrected loader and the docs/328 comparator. NO elaboration. -> report"""
    _, pair, size = ident.split(":"); assert ident == "st:e2mut:4x4k4", ident
    t0 = time.time(); f = retained_ok()
    if f: raise V.InfraError(f"retained artifacts: {f}")
    if mutant_text() != open(os.path.join(ROOT, MUT_NS_SRC)).read(): f.append(f"{MUT_NS_SRC}: not the docs/328 mutation of the unchanged intermediate")     # read, never rewritten
    with open(ELAB, "a") as fh: fh.write(json.dumps(dict(event="analysis", alloc=ALLOC_OF[size], ident=ident, counted=0, note="re-analysis of retained netlists (docs/332 S411-2); no elaboration", time=time.strftime("%Y-%m-%dT%H:%M:%S"))) + "\n")
    params, mods = {}, {}
    for tag, src, top in (("a", T.ENGP, "mx_stream_p"), ("b", MUT_NS_SRC, "mx_stream_pk")):
        rbp = os.path.join(RETAINED_DIR, tag + "_rb.json"); rb = CP.parse_yosys_json(rbp)
        pf, _, _ = S49.provenance(rb, size, (top,)); f += [f"{tag}: {x}" for x in pf]
        vs = rb.get(top, [])
        if len(vs) != 1 or vs[0].get("PART") != 1 or vs[0].get("R", 1) % 2: f.append(f"{tag}: {top} parameters {vs}: PART = 1 and even R required")
        params[top] = vs[0] if vs else {}
        mod, key, lf = load_top(os.path.join(RETAINED_DIR, tag + ".json"), top, src, "paramod", rbp); f += lf; mods[tag] = mod
    if mods["a"] is None or mods["b"] is None: raise V.InfraError(f"loader findings: {f[:4]}")
    t1 = time.time(); rep = compare2(mods["a"], mods["b"], CUTS1); rep["findings"] = f + rep["findings"]; rep["compare_wall_s"] = round(time.time() - t1, 1)
    rep["parameters"] = params; rep["retained_sha256"] = dict(RETAINED); rep["init_attributes"] = dict(a=init_attrs(mods["a"]), b=init_attrs(mods["b"]))
    after = retained_ok()
    if after: rep["findings"].append(f"retained artifacts changed during the analysis: {after}")
    rep["wall_s"] = round(time.time() - t0, 1)
    os.makedirs(CSR_DIR, exist_ok=True); json.dump(rep, open(os.path.join(CSR_DIR, "report.json"), "w"), indent=1)     # outside the retained directory (R-21 finding 9)
    with open(ELAB, "a") as fh: fh.write(json.dumps(dict(event="analysis_end", alloc=ALLOC_OF[size], ident=ident, counted=0, outcome="OK" if not rep["findings"] else "FINDINGS", findings=rep["findings"][:6], wall_s=rep["wall_s"], compare_wall_s=rep["compare_wall_s"], time=time.strftime("%Y-%m-%dT%H:%M:%S"))) + "\n")
    return rep


def struct_report(size):
    return S411.struct_report(size)


# ---------------------------------------------------------------- the plan (docs/333 section 3)
def pland():
    P = []
    def j(name, size, model, mode, depth, limit, needs=(), **kw):
        P.append(dict(name=name, allocation=ALLOC_OF[size], model=model, mode=mode, depth=depth, limit=limit, needs=list(needs), stage=STAGE, release="docs/332", preregistration="docs/333", **kw))
    s = "4x4k4"
    j("s412_csr_4x4k4", s, "st:e2mut:4x4k4", "reanalysis", 0, 0, expect="NEGATIVE", reason="control C-S re-analysed from the retained Stage 4.11 netlists (no elaboration): every docs/328 section 4 criterion")
    j("s412_cb1_4x4k4", s, "b:kl1mut:4x4k4", "bmc", 2, LIM[s]["c"], ["s412_st_4x4k4"], expect="NEGATIVE", reason=S411.pland()[1]["reason"])
    j("s412_cb2_4x4k4", s, "b:kl2c:4x4k4", "bmc", 2, LIM[s]["c"], ["s412_st_4x4k4"], expect="NEGATIVE", trace=True, reason=S411.pland()[2]["reason"])
    prev = []
    for s in SIZES:
        st, b1, b2 = f"s412_st_{s}", f"s412_b1_{s}", f"s412_b2_{s}"
        lb = LIM[s]["b"]
        j(st, s, f"st:e2pk:{s}", "structural", 0, 0, (["s412_csr_4x4k4"] if s == "4x4k4" else []) + prev)
        j(b1, s, f"b:kl1:{s}", "bmc", 2, lb, (["s412_cb1_4x4k4"] if s == "4x4k4" else []) + [st] + prev)
        j(b2, s, f"b:kl2:{s}", "bmc", 2, lb, (["s412_cb2_4x4k4"] if s == "4x4k4" else []) + [st] + prev)
        prev = prev + [p["name"] for p in P if p["allocation"] == ALLOC_OF[s]]
    # dependency order inside 4x4 as docs/328: C-S, st, the two controls, the two lemmas
    order = ["s412_csr_4x4k4", "s412_st_4x4k4", "s412_cb1_4x4k4", "s412_cb2_4x4k4", "s412_b1_4x4k4", "s412_b2_4x4k4"]
    P = sorted(P, key=lambda p: (SIZES.index(p["name"].split("_", 2)[2]), order.index(p["name"]) if p["name"] in order else 9))
    names = [p["name"] for p in P]; assert len(set(names)) == len(names)
    for a in CAPS:
        mine = [p for p in P if p["allocation"] == a]
        elab = len({p["model"] for p in mine if p["mode"] != "reanalysis"})
        assert sum(p["limit"] for p in mine) <= CAPS[a] and max(p["limit"] for p in mine) <= PER_JOB[a] and elab + USED_BEFORE[a] <= ELAB_CAPS[a], a
    return P


def released(alloc):
    P = pland(); res = {}
    for l in open(T.LEDGER):
        e = json.loads(l)
        if e.get("event") == "result": res[e["name"]] = e["class"]
    me = SIZES.index([s for s in SIZES if ALLOC_OF[s] == alloc][0])
    smaller = [p for p in P if SIZES.index([s for s in SIZES if ALLOC_OF[s] == p["allocation"]][0]) < me]
    bad = {p["name"]: res.get(p["name"], "absent") for p in smaller if res.get(p["name"]) != ("EXPECTED_NEGATIVE" if p.get("expect") == "NEGATIVE" else "PASS")}
    return not bad, bad


def pre_committedd(alloc):
    f = []
    def g(*a):
        r = subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True)
        if r.returncode: f.append(f"git {' '.join(a[:3])}: exit {r.returncode}: {r.stderr.strip()[:200]}")
        return r.stdout
    try:
        if json.loads(g("show", "HEAD:results/pe2_s4/plan_formal_s412.json"))["checks"] != json.loads(json.dumps(pland())): f.append("results/pe2_s4/plan_formal_s412.json in HEAD is not the plan of this runner")
    except Exception:
        f.append("results/pe2_s4/plan_formal_s412.json is not committed")
    if not g("log", "--format=%H", "-1", "--", PREREG).strip(): f.append(f"the preregistration {PREREG} is not committed")
    dirty = g("status", "--porcelain", "--", "tools", "formal", "pe2", "tests/fixtures", PREREG, "results/pe2_s4/plan_formal_s412.json").strip()
    if dirty: f.append(f"uncommitted runner, harness, engine or preregistration changes: {dirty[:300]}")
    ok, bad = released(alloc)
    if not ok: f.append(f"{alloc} NOT RELEASED: smaller-size checks without their required class: {bad}")
    if alloc == "S411-4": f += retained_ok()
    try: V.snapshot()
    except Exception as e: f.append(f"pinned snapshot: {e}")
    return f + [f"source missing: {x}" for x in SRCD if not os.path.exists(os.path.join(ROOT, x))]


def _summ(rep, model):
    s = {k: rep.get(k) for k in ("findings", "registers", "register_bits_unmatched", "output_bits_unmatched", "start_leak", "free_in_compared", "delta_seen", "boundary_reads_write_ports",
                                 "boundary_reads_grant", "nodes", "xz", "cell_types", "netlist_a_sha256", "netlist_b_sha256", "wall_s", "yosys_wall_s", "compare_wall_s", "init_attributes")}
    s["outputs"] = rep["outputs"]
    s["report"] = os.path.relpath(os.path.join(CSR_DIR, "report.json") if model == "st:e2mut:4x4k4" else os.path.join(BUILDD, "models", model.replace(":", "_"), "report.json"), ROOT)
    return s


def rund(alloc):
    PD = pland(); mine = [p for p in PD if p["allocation"] == alloc]
    b = X.Batch(T.STAGE, T.LEDGER, ALLOCD); started = set(b.started())
    P = [p for p in mine if p["name"] not in started]; want = sum(p["limit"] for p in P)
    left = round(ALLOCD[alloc]["total"] - b.used(alloc), 1)
    if not P: print(alloc, "nothing left to start"); return {}
    if left < want or b.used(alloc) != 0:
        print(f"{alloc}: STOP before starting: pending {want} s vs balance {left} s (used {b.used(alloc)} s; an untouched allocation expected)"); return {}
    print(f"{alloc}: pending {want} s <= balance {left} s")
    def pre_static():
        return S4.C.pre_tools() + pre_committedd(alloc)
    def job(p):
        def execute(ctx):
            if p["mode"] in ("structural", "reanalysis"):
                try: rep = reanalyse(p["model"]) if p["mode"] == "reanalysis" else build_struct(p["model"])
                except Exception as e: return "ERROR", 0.0, dict(detail=f"model {p['model']}: {'ANALYSIS' if p['mode'] == 'reanalysis' else 'BUILD'} FAILED: {type(e).__name__}: {e}"[-700:])
                summ = _summ(rep, p["model"])
                if (rep["findings"] or rep["free_in_compared"]) and p.get("expect") != "NEGATIVE":
                    return "ERROR", 0.0, dict(summ, detail=f"structural findings: {(rep['findings'] + rep['free_in_compared'])[:4]}"[-700:])
                if p.get("expect") == "NEGATIVE":                # docs/328 section 4: every criterion of C-S (S411.struct_control_ok, unchanged)
                    if S411.struct_ok(rep): return "PASS", 0.0, dict(summ, detail="control not detected")
                    return ("FAIL" if S411.struct_control_ok(rep) else "ERROR"), 0.0, dict(summ, detail="" if S411.struct_control_ok(rep) else "control: the report is not exactly the injected deltas")
                return ("PASS" if S411.struct_ok(rep) else "FAIL"), 0.0, dict(summ, detail="" if S411.struct_ok(rep) else "UNMATCHED or leaking cones (docs/328 section 6)")
            try: m = S411.build_bound(p["model"])
            except Exception as e: return "ERROR", 0.0, dict(detail=f"model {p['model']}: BUILD FAILED: {type(e).__name__}: {e}"[-700:])
            if m["findings"]: return "ERROR", 0.0, dict(detail=f"model {p['model']}: BUILD FINDINGS: {m['findings'][:4]}"[-700:])
            man = V.manifest(T.STAGE, "formal__" + p["name"], [os.path.join(ROOT, x) for x in SRCD], dict({k: v for k, v in p.items() if k != "name"}, model_sha256=m["sha"], cuts=[], defines=m["defines"]), f"python3 tools/pe2_s412_formal.py run {alloc}", out=os.path.join(T.RES, "manifests"))
            kept = os.path.join(T.RES, "solver_logs", p["name"] + ".log"); os.makedirs(os.path.dirname(kept), exist_ok=True)
            vcd = os.path.join(T.RES, "traces", p["name"] + ".vcd") if p.get("trace") else None
            if vcd:
                os.makedirs(os.path.dirname(vcd), exist_ok=True)
                if os.path.exists(vcd): os.remove(vcd)
            stt, cost, d = S4.smtbmc_kept(m["model"], p["mode"], p["depth"], p["limit"], kept, vcd)
            if vcd: d["trace"] = os.path.relpath(vcd, ROOT) if os.path.exists(vcd) else None
            d["solver_log"] = os.path.relpath(kept, ROOT); d["solver_log_sha256"] = CP.sha(kept)
            if stt in ("PASS", "FAIL") and S4.log_status(open(kept).read()) != stt: stt = "ERROR"; d["tail"] = "runner status disagrees with the solver log"
            if p.get("expect") == "NEGATIVE" and stt == "FAIL":
                if not S411.bound_ctrl_ok(p["model"], d["asserts_failed"]): stt = "ERROR"; d["tail"] = f"control: unexpected assertions failed: {d['asserts_failed'][:6]}"
                elif p.get("trace"):
                    ok, why = S410.attribution(vcd); d["attribution"] = why
                    if not ok: stt = "ERROR"; d["tail"] = f"control: failure not attributed to the injected illegal acceptance: {why}"
            return stt, cost, dict(manifest=man["name"], model_sha256=m["sha"], config_label=m["label"], config_hash=m["hash"], elaborated=m["el"], defines=m["defines"], size=m["size"], mode=p["mode"], depth=p["depth"],
                                   paired_bits=m["paired_bits"], detail=str(d.get("tail") or d.get("asserts_failed") or ""), **{k: d[k] for k in ("command", "asserts_failed", "solver_log", "solver_log_sha256", "last_step", "trace", "attribution") if k in d})
        return dict(name=p["name"], allocation=p["allocation"], limit=p["limit"], kind="structural" if p["mode"] in ("structural", "reanalysis") else "formal", expect=p.get("expect", "PASS"), essential=True,
                    needs=p["needs"], execute=execute, info=dict(model=p["model"], mode=p["mode"], depth=p["depth"]))
    out = b.run([job(p) for p in P], checks=[pre_static])
    print(json.dumps(b.accounting()[alloc]))
    return out


# ---------------------------------------------------------------- Route A: the preregistered transfer conditions (docs/333 section 4), evaluated from the records
WRITE_PORTS = ("wa_", "wb_")


E2_PREMISES = ("s45_lcw_base_4x4k4", "s45_lcw_ind_4x4k4", "s46_drc_base_4x4k4", "s46_drc_ind_4x4k4")     # the E2 evidence transferred (docs/330 section 1)
LWT, LWK, KLT = "formal/pe2_s45/fc_top_lw.sv", "docs/fragments/325_p1b_draft/fc_top_lwk.sv.txt", "formal/pe2_p1/kl_top.sv"
A_SHAPE = ("a_shape0: assume (!start[0] || (m0 >= 1 && m0 <= (mode_req ? R / 2 : R) && k0 >= 1 && k0 <= KMAX && n0 >= 1 && n0 <= C));",
           "a_shape1: assume (!start[1] || (m1 >= 1 && m1 <= R / 2 && k1 >= 1 && k1 <= KMAX && n1 >= 1 && n1 <= C));")
LG = "{(m1 >= 1 && m1 <= R / 2 && k1 >= 1 && k1 <= KMAX && n1 >= 1 && n1 <= C), (m0 >= 1 && m0 <= (mode_req ? R / 2 : R) && k0 >= 1 && k0 <= KMAX && n0 >= 1 && n0 <= C)}"
ENV_PROPS = ("formal/pe2_s4/engp_props.vh", "formal/pe2_s42/s42_props.vh", "formal/pe2_s45/s45_props.vh", "formal/pe2_s46/s46_props.vh")


def env_text_ok():
    """T-4 (review R-21 findings 3, 11), text: fc_top_lwk is fc_top_lw with exactly its header, the engine macro and a_shape0 / a_shape1 changed; a_shape is kl_top's
    lg; no other assumption of the environment or of the property files the premise models include reads start or st_refused. -> findings"""
    f = []
    rdl = lambda q: open(os.path.join(ROOT, q)).read().splitlines()
    lw, lwk = rdl(LWT), rdl(LWK)
    if not all(x in "\n".join(lw) for x in A_SHAPE): f.append("fc_top_lw: a_shape0 / a_shape1 not as expected")
    if LG not in open(os.path.join(ROOT, KLT)).read(): f.append("kl_top: lg is not NA-K's text")
    want = [l.replace("  mx_stream_p #(", "  `P1_ENG #(") for l in lw if l.strip() not in A_SHAPE]
    n = len(lwk) - len(want); core, hdr = lwk[n:], lwk[:n] if n >= 0 else lwk
    hdr = [l for l in hdr if not (l.startswith("//") or l in ("`ifdef P1_ENG_E2", "`define P1_ENG mx_stream_p", "`define P1_ENG mx_stream_pk", "`else", "`endif"))]
    if core != want or hdr: f.append("fc_top_lwk is not fc_top_lw with exactly the engine and a_shape changed")
    for q in (LWT, LWK) + ENV_PROPS:
        for l in rdl(q):
            l = re.sub(r"//.*", "", l)
            if re.search(r"\bassume\b", l) and "`define" not in l and l.strip() not in A_SHAPE and re.search(r"(?<![\w.])(start|st_refused)\b", l): f.append(f"{q}: {l.strip()[:120]}")
    return f


def route_decide(rep, res, env_f):
    """docs/333 section 4.2 (with review R-21 findings 2, 3, 10): -> (conditions {T-1..T-6: (ok, detail)}, route A | B | C | STOP, why). Pure: from a structural report,
    the ledger classes and the T-4 text findings"""
    c = {}
    g2 = rep.get("grant_cut", {}) if rep else {}
    if not rep: return {}, "STOP", "no structural report"
    t1 = bool(S411.struct_ok(rep)) and res.get("s412_st_4x4k4") == "PASS"
    c["T-1"] = (t1, dict(st=res.get("s412_st_4x4k4")))
    pre = {n: res.get(n) for n in E2_PREMISES}
    c["T-0"] = (all(v == "PASS" for v in pre.values()), pre)           # the E2 premises themselves (review R-21 finding 10)
    sup = lambda r: [x for k in ("acc", "st_refused") for t in ("a", "b") for x in (r.get("support", {}).get(k, {}).get(t) or ["free:absent"])]
    wr_part = all(r.get("boundary_reads_write_ports", {}).get(k) is False for r in (rep, g2) for k in ("acc", "st_refused")) and \
        not any(x.startswith("in:") and x[3:].startswith(WRITE_PORTS) for r in (rep, g2) for x in sup(r))
    clean_part = not any(x.startswith(("free:", "cut:g")) for r in (rep, g2) for x in sup(r)) and "observation_error" not in g2
    b_ok = res.get("s412_b1_4x4k4") == "PASS" and res.get("s412_b2_4x4k4") == "PASS"
    c["T-2"] = (wr_part and clean_part and b_ok, dict(write_part=wr_part, clean_part=clean_part, b1=res.get("s412_b1_4x4k4"), b2=res.get("s412_b2_4x4k4"),
                                                      writes=rep.get("boundary_reads_write_ports"), supports=dict(acc=rep.get("support", {}).get("acc"), st_refused=rep.get("support", {}).get("st_refused"))))
    names, consts = observed_names(); bad = []
    for n in names:
        if n in FORBIDDEN_READS: bad.append(f"{n}: forbidden read"); continue
        if n == "acc": continue                                # the cut: equal by T-2
        for tag, r in (("acc", rep), ("acc,g", g2)):
            x = r.get("observed", {}).get(n) or {}
            if not x.get("found", {}).get("a") or not x.get("found", {}).get("b") or not x.get("matched") or x.get("start") or x.get("free"): bad.append(f"{n} (cut {tag}): {x}")
    c["T-3"] = (not bad, dict(names=len(names), constants=consts, unresolved_or_unmatched=bad[:20]))
    c["T-4"] = (not env_f, dict(findings=env_f))
    t1g = bool(g2) and "observation_error" not in g2 and not g2.get("findings") and not g2.get("register_bits_unmatched") and not g2.get("output_bits_unmatched") and \
        not g2.get("start_leak", {}).get("a") and not g2.get("start_leak", {}).get("b") and not g2.get("free_in_compared")
    gr_ok = g2.get("boundary_reads_grant", {}).get("acc") is False and g2.get("boundary_reads_grant", {}).get("st_refused") is False
    go = rep.get("observed", {}).get(GRANT, {})
    c["T-5"] = (bool(t1g and gr_ok and go.get("matched") and not go.get("start") and not go.get("free")), dict(grant_cut_correspondence=t1g, admission_reads_grant=g2.get("boundary_reads_grant"), g_cone=go))
    ia = rep.get("init_attributes", {}); fc = rep.get("ff_census", {})
    c["T-6"] = (ia.get("a") == [] and ia.get("b") == [] and "observation_error" not in fc and fc.get("a") == fc.get("b") and bool(fc.get("a")), dict(init=ia))
    ok = {k: v[0] for k, v in c.items()}
    if not ok["T-1"]: return c, "STOP", "theorem S not established: KL-1 / KL-2 and the transfer both fail; no fallback (docs/333 section 4.2)"
    if not ok["T-0"]: return c, "STOP", "an E2 premise is not PASS in the ledger"
    if not b_ok: return c, "STOP", "B1 / B2 not established"
    if all(ok.values()): return c, "A", "every condition met"
    if not (ok["T-3"] and ok["T-4"] and ok["T-5"] and ok["T-6"]): return c, "C", "grant-cut, property, environment or initial-state correspondence not established structurally (docs/332 section 3)"
    if not wr_part and clean_part: return c, "B", "only the live-write condition fails: the admission cones read an operand write port"
    return c, "STOP", "T-2's support is not clean (a free leaf or the grant in an admission cone): neither fallback addresses it"


def route_a():
    """Route A is decided at 4x4 only (docs/333 section 4.2); 16x16 / 64x64 reports are observations"""
    res = {}
    for l in open(T.LEDGER):
        e = json.loads(l)
        if e.get("event") == "result": res[e["name"]] = e["class"]
    c, route, why = route_decide(struct_report("4x4k4"), res, env_text_ok())
    return dict(size="4x4k4", conditions={k: dict(ok=v[0], detail=v[1]) for k, v in c.items()}, route=route, why=why,
                observations_only={s: bool(struct_report(s)) for s in SIZES[1:]})


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["plan"]:
        os.makedirs(T.RES, exist_ok=True); P = pland(); obs, consts = observed_names()
        json.dump(dict(stage=STAGE, release="docs/332", preregistration="docs/333", policy=X.POLICY, caps=CAPS, elaboration_caps=ELAB_CAPS, per_job=PER_JOB, allocations=ALLOCD,
                       cuts=dict(theorem_s=list(CUTS1), grant=list(CUTS2)), retained=RETAINED, observed_names=obs, observed_constants=consts, forbidden_reads=list(FORBIDDEN_READS), checks=P),
                  open(PLAND, "w"), indent=1)
        print(len(P), {x: sum(p["limit"] for p in P if p["allocation"] == x) for x in CAPS})
    elif len(a) == 2 and a[0] == "run" and a[1] in CAPS:
        rund(a[1])
    elif a == ["transfer"]:
        out = route_a(); json.dump(out, open(ROUTEA, "w"), indent=1); print(json.dumps(dict(route=out["route"], why=out["why"], ok={k: c["ok"] for k, c in out["conditions"].items()})))
    else:
        sys.exit(__doc__)
