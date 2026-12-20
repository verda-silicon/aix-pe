#!/usr/bin/env python3
"""PE-2 Stage 4.11 (owner's decision docs/327 S410-2; preregistration docs/328): KL-1 and KL-2 by a STRUCTURAL-FIRST composition on the D-K' intermediate.

    python3 tools/pe2_s411_formal.py plan          -> results/pe2_s4/plan_formal_s411.json (builds and runs nothing)
    python3 tools/pe2_s411_formal.py run <ALLOC>   the checks of ONE size allocation, each ONCE, through tools/pe2_exec.py policy 2

Construction (docs/328 sections 2, 3):
  STRUCT  st:e2pk:<size>   E2 and the intermediate, each elaborated alone (engine as top, PART = 1, the control-abstraction stubs, proc / flatten / memory_map /
                            opt_clean only), compared by EXACT hash-consing of every register next-state cone and every output cone, anchored at the named leaves
                            (input ports, named register outputs, constants) and CUT at the acceptance wire `acc`. Purely structural: no SAT, no solver seconds
  BOUND   b:kl1 / b:kl2     two-copy formal/pe2_p1/kl_top.sv (unchanged) with the boundary observer formal/pe2_p1/kl_bnd.sv: acc and st_refused (and the refusal) in
                            cycle 0 of an arbitrary equal state pair, by yosys-smtbmc (counted solver seconds)
  CONTROLS st:e2mut (an injected next-state delta and a start leak in a verification-only mutant copy), b:kl1mut (an injected admission delta), b:kl2c (E2 in
                            both copies), all at 4x4
Allocations (docs/327 section 4; hard ceilings, no transfer): S411-4 180 s / 6 elaborations; S411-16 240 s / 6; S411-64 480 s / 6. Structural checks cost 0 solver
seconds; their wall time is recorded (ledger `wall`, and the elaboration ledger). The larger sizes are released only when every check of the smaller size has
its required class. Like the Stage 4.5 to 4.10 runners this runner PATCHES NOTHING. No retry."""
import json, os, re, shutil, subprocess, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__)]
import pe2_s42_formal as T  # noqa: E402
import pe2_s44_formal as S44  # noqa: E402
import pe2_s45_formal as S45  # noqa: E402
import pe2_s46_formal as S46  # noqa: E402
import pe2_s47_formal as S47  # noqa: E402
import pe2_s48_formal as S48  # noqa: E402
import pe2_s49_formal as S49  # noqa: E402
import pe2_s410_formal as S410  # noqa: E402
V, CP, X, F, S4, FR = T.V, T.CP, T.X, T.F, T.S4, T.FR

STAGE = "4.11"
SIZES = ("4x4k4", "16x16k128", "64x64k128")
ALLOC_OF = {"4x4k4": "S411-4", "16x16k128": "S411-16", "64x64k128": "S411-64"}
CAPS = {"S411-4": 180, "S411-16": 240, "S411-64": 480}
ELAB_CAPS = {"S411-4": 6, "S411-16": 6, "S411-64": 6}
PER_JOB = {"S411-4": 120, "S411-16": 120, "S411-64": 180}
ALLOCD = {a: dict(total=CAPS[a], per_job=PER_JOB[a]) for a in CAPS}
P1 = "formal/pe2_p1/"; PK = S49.PK; KLTOP = S49.KLTOP; KLBND = P1 + "kl_bnd.sv"
BUILDD = os.path.join(ROOT, "build", T.STAGE, "formal411")
ELAB = os.path.join(T.RES, "p1d_elaborations.jsonl")
PLAND = os.path.join(T.RES, "plan_formal_s411.json"); PREREG = "docs/328_pe2_stage4_11_preregistration.md"
SRCD = S410.SRC410 + ["tools/pe2_s411_formal.py", KLBND]
CUT = "acc"                                                    # the only cut: E2 / D-K' text differs only in pos_ok, which reaches nothing but cfg_ok -> acc, st_refused
BOUNDARY_OUT = {"st_refused"}                                  # compared by the boundary lemmas
EXCLUDED_OUT = {"out_data", "out1_data"}                       # free under the control abstraction (stub $anyseq), not compared by KL-1 / KL-2
FREE_TYPES = ("$anyseq", "$anyconst", "$allseq", "$allconst")
SLICE_PARAMS = ("ARST_VALUE", "SRST_VALUE", "INIT")            # per-bit FF parameters; every other parameter is compared whole
# verification-only mutants (docs/328 section 4): text replacements on a COPY of the intermediate in build/, each occurring exactly once
MUT_NS = [("else dr[p] <= dr[p] + 1'b1;", "else dr[p] <= dr[p] + 2'd2;"),                    # injected next-state delta (drain pointer)
          ("else done[p] <= 1'b1;", "else done[p] <= !start[p];")]                            # injected start leak into a register's next state (done)
MUT_ADM = [("(k0 <= KMAX) && (n0 != 0)", "(k0 < KMAX) && (n0 != 0)")]                        # injected admission delta: partition 0 refuses k0 = KMAX


# ---------------------------------------------------------------- the elaboration ledger
def elaborations():
    return [json.loads(l) for l in open(ELAB)] if os.path.exists(ELAB) else []


def _elab_begin(ident, size):
    a = ALLOC_OF[size]; used = [e for e in elaborations() if e["event"] == "begin" and e["alloc"] == a]
    if len(used) >= ELAB_CAPS[a]: raise V.InfraError(f"ELABORATION CAP: {a} {len(used)} of {ELAB_CAPS[a]} used; {ident} refused")
    if [e for e in elaborations() if e["event"] == "begin" and e["ident"] == ident]: raise V.InfraError(f"{ident}: already elaborated once; not elaborated again")
    os.makedirs(T.RES, exist_ok=True)
    with open(ELAB, "a") as f: f.write(json.dumps(dict(event="begin", alloc=a, ident=ident, n=len(used) + 1, time=time.strftime("%Y-%m-%dT%H:%M:%S"))) + "\n")


def _elab_end(ident, size, outcome, **kw):
    with open(ELAB, "a") as f: f.write(json.dumps(dict(event="end", alloc=ALLOC_OF[size], ident=ident, outcome=outcome, time=time.strftime("%Y-%m-%dT%H:%M:%S"), **kw)) + "\n")


def mutant(kind):
    """a verification-only copy of the intermediate with the declared replacements (never instantiated outside this round's control models)"""
    src = open(os.path.join(ROOT, PK)).read()
    for a, b in (MUT_NS if kind == "ns" else MUT_ADM):
        assert src.count(a) == 1, (kind, a); src = src.replace(a, b)
    p = os.path.join(BUILDD, "src", f"mut_{kind}", "mx_stream_pk.v"); os.makedirs(os.path.dirname(p), exist_ok=True)
    if not os.path.exists(p) or open(p).read() != src: open(p, "w").write(src)
    return os.path.relpath(p, ROOT)


# ---------------------------------------------------------------- the structural comparison
# review R-20 finding 4 (a): an ALLOW-LIST of cell types; anything else is a finding (never hashed as a stateless cell)
COMB_TYPES = {"$not", "$pos", "$neg", "$and", "$or", "$xor", "$xnor", "$reduce_and", "$reduce_or", "$reduce_xor", "$reduce_xnor", "$reduce_bool", "$logic_not", "$logic_and",
              "$logic_or", "$shl", "$shr", "$sshl", "$sshr", "$shift", "$shiftx", "$lt", "$le", "$eq", "$ne", "$eqx", "$nex", "$ge", "$gt", "$add", "$sub", "$mul", "$div",
              "$mod", "$divfloor", "$modfloor", "$pow", "$mux", "$pmux", "$bmux", "$demux", "$bwmux", "$concat", "$slice", "$alu", "$lcu", "$macc"}
FF_TYPES = {"$dff", "$dffe", "$adff", "$adffe", "$sdff", "$sdffe", "$sdffce", "$dffsr", "$dffsre", "$aldff", "$aldffe"}
IGNORED_TYPES = {"$scopeinfo"}                                 # flatten's attribute holders: no outputs, no semantics (checked)


def reg_names(mod):
    """the register naming rule of S49.pair_registers (review R-20 finding 2): public wires ALL of whose bits are flip-flop outputs. -> ({bit: (name, i)} with the first
    sorted name per bit, [(name, i)] every such wire bit)"""
    ffq = set()
    for c in mod["cells"].values():
        if c["type"] in FF_TYPES: ffq |= {b for b in c["connections"]["Q"] if isinstance(b, int)}
    first, every = {}, []
    for n in sorted(mod["netnames"]):
        w = mod["netnames"][n]
        if w.get("hide_name", 0) or "$" in n or not w["bits"] or not all(isinstance(b, int) and b in ffq for b in w["bits"]): continue
        for i, b in enumerate(w["bits"]):
            every.append((n, i)); first.setdefault(b, (n, i))
    return first, every


class Net:
    """one flattened engine netlist (yosys JSON) with its leaves: input ports, named register outputs, constants, the cut `acc`"""
    def __init__(self, mod, tag):
        self.m, self.tag = mod, tag; self.f = []
        self.inb = {}; self.outp = {}; self.inp = {}
        for pn, p in mod["ports"].items():
            if p["direction"] == "input": self.inp[pn] = p["bits"]; self.inb.update({b: (pn, i) for i, b in enumerate(p["bits"]) if isinstance(b, int)})
            elif p["direction"] == "output": self.outp[pn] = p["bits"]
            else: self.f.append(f"{tag}: port {pn} direction {p['direction']}")
        self.name, self.every = reg_names(mod)
        self.drv = {}; self.ffq = {}; self.mems = []; self.types = {}
        for cn, c in mod["cells"].items():
            t = c["type"]; self.types[t] = self.types.get(t, 0) + 1
            if t.startswith("$mem"): self.mems.append(cn)
            if t not in COMB_TYPES | FF_TYPES | IGNORED_TYPES | set(FREE_TYPES): self.f.append(f"{tag}: cell {cn} of type {t} outside the allow-list")
            if "port_directions" not in c: self.f.append(f"{tag}: cell {cn} has no port directions"); continue
            if t in IGNORED_TYPES and any(d == "output" for d in c["port_directions"].values()): self.f.append(f"{tag}: {t} cell {cn} has outputs")
            if t in FF_TYPES:
                for k, b in enumerate(c["connections"]["Q"]):
                    if isinstance(b, int): self.ffq[b] = (cn, k)
            for pn, d in c["port_directions"].items():
                if d == "output":
                    for k, b in enumerate(c["connections"][pn]):
                        if isinstance(b, int):
                            if b in self.drv or b in self.inb: self.f.append(f"{tag}: bit {b} has more than one driver ({cn}.{pn})")      # R-20 finding 4 (b)
                            self.drv[b] = (cn, pn, k)
        cb = mod["netnames"].get(CUT, {}).get("bits", [])
        self.cut = {b: i for i, b in enumerate(cb) if isinstance(b, int)}             # R-20 finding 1: the cut leaf is the bit's POSITION in `acc`
        if len(cb) != 2 or len(self.cut) != 2 or any(b in self.inb or b not in self.drv for b in self.cut): self.f.append(f"{tag}: the cut `{CUT}` is not a 2-bit internally driven net")


class LoopError(Exception):
    pass


class Hasher:
    """exact hash-consing shared by the designs compared: equal ids <=> identical structure over identical leaves. Flags per id: START (reads the input `start`),
    WRITE (reads an operand write port), FREE (reads a free cell, an undriven bit, or an x / z constant), CUT (reads `acc`)"""
    START, WRITE, FREE, CUTF = 1, 2, 4, 8
    def __init__(self):
        self.tab = {}; self.flags = []; self.xz = 0
    def intern(self, key, fl):
        i = self.tab.get(key)
        if i is None: i = self.tab[key] = len(self.flags); self.flags.append(fl)
        return i
    def const(self, net, s, where):
        if s in "01": return self.intern(("K", s), 0)
        self.xz += 1
        return self.intern(("XZ", net.tag, where, s), self.FREE)                      # R-20 finding 4 (d): an x / z constant never matches (design- and position-unique)
    def bits(self, net, memo, cmemo, roots):
        """ids of the given bits, iteratively (cones of 64x64 are deep); a combinational loop is an error (R-20 finding 4 (c))"""
        stack = [b for b in roots if isinstance(b, int)]; open_ = set()
        while stack:
            b = stack[-1]
            if b in memo: stack.pop(); open_.discard(b); continue
            leaf = self.leaf(net, b)
            if leaf is not None: memo[b] = leaf; stack.pop(); continue
            cn, pn, k = net.drv[b]; c = net.m["cells"][cn]
            if c["type"] in FREE_TYPES:
                memo[b] = self.intern(("FREE", net.tag, cn, pn, k), self.FREE); stack.pop(); continue
            ins = [(p, c["connections"][p]) for p in sorted(c["connections"]) if c["port_directions"][p] == "input"]
            pend = [x for _, bs in ins for x in bs if isinstance(x, int) and x not in memo]
            if pend:
                if b in open_: raise LoopError(f"{net.tag}: combinational loop through bit {b} ({cn})")
                open_.add(b)
                for x in pend:
                    if x in open_: raise LoopError(f"{net.tag}: combinational loop through bit {x} ({cn})")
                stack.extend(pend); continue
            if cn not in cmemo:
                ids = tuple((p, tuple(self.const(net, x, (cn, p, j)) if isinstance(x, str) else memo[x] for j, x in enumerate(bs))) for p, bs in ins)
                fl = 0
                for _, t in ids:
                    for i in t: fl |= self.flags[i]
                cmemo[cn] = (ids, fl)
            ids, fl = cmemo[cn]
            memo[b] = self.intern(("C", c["type"], tuple(sorted(c["parameters"].items())), pn, k, ids), fl); stack.pop(); open_.discard(b)
        return [memo[b] if isinstance(b, int) else self.const(net, b, ("root", i)) for i, b in enumerate(roots)]
    def leaf(self, net, b):
        if b in net.cut: return self.intern(("CUT", CUT, net.cut[b]), self.CUTF)
        if b in net.inb:
            pn, i = net.inb[b]; return self.intern(("IN", pn, i), self.START if pn == "start" else self.WRITE if pn.startswith(("wa_", "wb_")) else 0)
        if b in net.ffq:
            return self.intern(("Q",) + net.name[b], 0) if b in net.name else self.intern(("QANON", net.tag, b), self.FREE)
        if b not in net.drv: return self.intern(("UNDRIVEN", net.tag, b), self.FREE)
        return None


def ff_keys(h, net, memo, cmemo):
    """per named register bit: the exact key of its flip-flop (type, parameters, per-bit inputs). -> ({(name, i): id}, findings)"""
    out, f = {}, []
    for b, (cn, k) in net.ffq.items():
        if b not in net.name: f.append(f"{net.tag}: register bit {b} of {cn} has no public register name"); continue
        c = net.m["cells"][cn]; w = int(c["parameters"]["WIDTH"], 2)
        par = tuple(sorted((p, (v[len(v) - 1 - k] if p in SLICE_PARAMS and len(v) == w else v)) for p, v in c["parameters"].items() if p != "WIDTH"))
        ins = []
        for p in sorted(c["connections"]):
            if c["port_directions"][p] != "input": continue
            bs = c["connections"][p]
            ins.append((p, tuple(h.bits(net, memo, cmemo, [bs[k]] if len(bs) == w else bs))))
        fl = 0
        for _, t in ins:
            for i in t: fl |= h.flags[i]
        out[net.name[b]] = h.intern(("FF", c["type"], par, tuple(ins)), fl)
    return out, f


def compare(mod_a, mod_b):
    """docs/328 section 2: the complete structural correspondence of two engine netlists cut at `acc`. -> report"""
    A, B = Net(mod_a, "a"), Net(mod_b, "b"); h = Hasher(); f = A.f + B.f
    for N in (A, B):
        if N.mems: f.append(f"{N.tag}: memories left after memory_map: {N.mems[:4]}")
    if {k: len(v) for k, v in A.inp.items()} != {k: len(v) for k, v in B.inp.items()}: f.append("input ports differ")
    if {k: len(v) for k, v in A.outp.items()} != {k: len(v) for k, v in B.outp.items()}: f.append("output ports differ")
    if sorted(A.every) != sorted(B.every): f.append("register name lists differ")
    if f and any("cut" in x or "allow-list" in x or "driver" in x for x in f):
        return dict(findings=f, registers=0, register_bits_unmatched=[], outputs={}, output_bits_unmatched=[], start_leak=dict(a=[], b=[]), free_in_compared=[],
                    delta_seen={}, boundary_reads_write_ports={}, nodes=0, xz=0, register_list=[], cell_types=dict(a=A.types, b=B.types))
    ma, ca, mb, cb = {}, {}, {}, {}
    try:
        fa, x = ff_keys(h, A, ma, ca); f += x
        fb, x = ff_keys(h, B, mb, cb); f += x
    except LoopError as e:
        f.append(str(e)); fa = fb = {}
    if set(fa) != set(fb): f.append(f"register sets differ: only a {sorted(set(fa) - set(fb))[:6]}, only b {sorted(set(fb) - set(fa))[:6]}")
    regs = sorted(set(fa) & set(fb))
    reg_un = [r for r in regs if fa[r] != fb[r]]
    out_cls = {}; out_un = []; leak = {"a": [], "b": []}; free_bad = []; wr = {}; ids_out = {}
    for pn in sorted(A.outp):
        if pn not in B.outp: continue
        ia = h.bits(A, ma, ca, A.outp[pn]); ib = h.bits(B, mb, cb, B.outp[pn]); ids_out[pn] = (ia, ib)
        cls = "EXCLUDED" if pn in EXCLUDED_OUT else "BOUNDARY" if pn in BOUNDARY_OUT else "MATCHED" if ia == ib else "UNMATCHED"
        out_cls[pn] = cls
        if cls == "UNMATCHED": out_un += [f"{pn}[{i}]" for i, (p, q) in enumerate(zip(ia, ib)) if p != q]
        if cls in ("MATCHED", "UNMATCHED"):
            for tag, ids in (("a", ia), ("b", ib)):
                if any(h.flags[i] & h.START for i in ids): leak[tag].append(pn)
                if any(h.flags[i] & h.FREE for i in ids): free_bad.append(f"{tag}:{pn}")
        if pn in BOUNDARY_OUT: wr[pn] = bool(any(h.flags[i] & h.WRITE for i in ia + ib))
    for tag, fk in (("a", fa), ("b", fb)):
        for r, i in fk.items():
            if h.flags[i] & h.START: leak[tag].append(f"{r[0]}[{r[1]}]")
            if h.flags[i] & h.FREE: free_bad.append(f"{tag}:{r[0]}[{r[1]}]")
    def drv_in(N, memo, cm):                                  # R-20 findings 3, 5: the inputs of acc's driver cells (the cut leaves hide the cone itself)
        cells = sorted({N.drv[b][0] for b in N.cut})
        return [i for cn in cells for p in sorted(N.m["cells"][cn]["connections"]) if N.m["cells"][cn]["port_directions"][p] == "input"
                for i in h.bits(N, memo, cm, N.m["cells"][cn]["connections"][p])]
    da, db = drv_in(A, ma, ca), drv_in(B, mb, cb)
    wr["acc"] = bool(any(h.flags[i] & h.WRITE for i in da + db))
    delta = dict(acc_driver_differs=da != db, st_refused_differs=("st_refused" in ids_out and ids_out["st_refused"][0] != ids_out["st_refused"][1]))
    return dict(findings=f, registers=len(regs), register_bits_unmatched=[f"{r[0]}[{r[1]}]" for r in reg_un], outputs=out_cls, output_bits_unmatched=out_un,
                start_leak=leak, free_in_compared=free_bad, delta_seen=delta, boundary_reads_write_ports=wr, nodes=len(h.flags), xz=h.xz,
                register_list=sorted(A.every), cell_types=dict(a=A.types, b=B.types))


def struct_ok(rep):
    """docs/328 section 2.1 (with R-20 finding 5: the D-K' delta must be SEEN behind the cut: acc's driver and st_refused differ between the engines)"""
    return (not rep["findings"] and not rep["register_bits_unmatched"] and not rep["output_bits_unmatched"] and not rep["start_leak"]["a"] and not rep["start_leak"]["b"]
            and not rep["free_in_compared"] and rep["delta_seen"].get("acc_driver_differs") and rep["delta_seen"].get("st_refused_differs"))


def struct_control_ok(rep):
    """docs/328 section 4, control C-S: the mutant's two injected deltas are detected, and nothing else is reported"""
    un = rep["register_bits_unmatched"]
    return (not rep["findings"] and not rep["output_bits_unmatched"] and not rep["free_in_compared"] and not rep["start_leak"]["a"]
            and any(u.startswith("dr[") for u in un) and any(u.startswith("done[") for u in un) and all(u.startswith(("dr[", "done[")) for u in un)
            and rep["start_leak"]["b"] and all(u.startswith("done[") for u in rep["start_leak"]["b"])
            and rep["delta_seen"].get("acc_driver_differs") and rep["delta_seen"].get("st_refused_differs"))


def struct_report(size):
    p = os.path.join(BUILDD, "models", f"st_e2pk_{size}", "report.json")
    return json.load(open(p)) if os.path.exists(p) else None


def build_struct(ident):
    _, pair, size = ident.split(":"); work = os.path.join(BUILDD, "models", ident.replace(":", "_"))
    gate = PK if pair == "e2pk" else mutant("ns")
    _elab_begin(ident, size); t0 = time.time()
    if os.path.exists(work): shutil.rmtree(work)
    os.makedirs(work); q = dict(F.params(size), PART=1); ys = ""
    for tag, src, top in (("a", T.ENGP, "mx_stream_p"), ("b", gate, "mx_stream_pk")):       # R-20 finding 2: the pass order of the kl_top models (opt_clean after flatten)
        ys += (f"design -reset\ndesign -reset-vlog\nread_verilog -formal -sv {src} {T.STUBS}\nchparam {' '.join(f'-set {a} {b}' for a, b in q.items())} {top}\n"
               f"hierarchy -check -top {top}\nproc\nwrite_json {os.path.join(work, tag + '_rb.json')}\nflatten\nopt_clean\nmemory_collect\nmemory_map\nopt_clean\nwrite_json {os.path.join(work, tag + '.json')}\n")
    try:
        FR.ys(ys, work, "struct")
        f = []; params = {}
        for tag, mod_ in (("a", "mx_stream_p"), ("b", "mx_stream_pk")):
            rb = CP.parse_yosys_json(os.path.join(work, tag + "_rb.json"))
            pf, _, _ = S49.provenance(rb, size, (mod_,)); f += [f"{tag}: {x}" for x in pf]
            vs = rb.get(mod_, [])
            if len(vs) != 1 or vs[0].get("PART") != 1 or vs[0].get("R", 1) % 2: f.append(f"{tag}: {mod_} parameters {vs}: PART = 1 and even R required")        # R-20 finding 9
            params[mod_] = vs[0] if vs else {}
        ja = json.load(open(os.path.join(work, "a.json")))["modules"]["mx_stream_p"]; jb = json.load(open(os.path.join(work, "b.json")))["modules"]["mx_stream_pk"]
        t1 = time.time(); rep = compare(ja, jb); rep["findings"] = f + rep["findings"]; rep["compare_wall_s"] = round(time.time() - t1, 1); rep["parameters"] = params
        for tag in ("a", "b"):                                 # R-20 finding 7: the netlists are kept (compressed) with their sha256
            pth = os.path.join(work, tag + ".json"); rep[f"netlist_{tag}_sha256"] = CP.sha(pth)
            subprocess.run(["gzip", "-9", "-f", pth], check=True); os.remove(os.path.join(work, tag + "_rb.json"))
    except Exception as e:
        _elab_end(ident, size, "FAILED", error=f"{type(e).__name__}: {e}"[-600:], wall_s=round(time.time() - t0, 1)); raise
    rep["wall_s"] = round(time.time() - t0, 1); json.dump(rep, open(os.path.join(work, "report.json"), "w"), indent=1)
    _elab_end(ident, size, "OK" if not rep["findings"] else "FINDINGS", findings=rep["findings"][:6], wall_s=rep["wall_s"], compare_wall_s=rep["compare_wall_s"], registers=rep["registers"])
    return rep


# ---------------------------------------------------------------- the boundary models (two-copy kl_top.sv, observer kl_bnd.sv)
BDEF = {"kl1": "P1_KL1", "kl1mut": "P1_KL1", "kl2": "P1_KL2", "kl2c": "P1_KL2C"}
BMODS = {"kl1": ("mx_stream_p", "mx_stream_pk"), "kl1mut": ("mx_stream_p", "mx_stream_pk"), "kl2": ("mx_stream_pk",), "kl2c": ("mx_stream_p",)}
BASSERT = {"kl1": ["u_obs.b_acc", "u_obs.b_ref"], "kl1mut": ["u_obs.b_acc", "u_obs.b_ref"], "kl2": ["u_obs.b_acc", "u_obs.b_ref", "u_obs.b_uref"], "kl2c": ["u_obs.b_acc", "u_obs.b_ref", "u_obs.b_uref"]}
BASSUME = {"kl1": ["a_shape0", "a_shape1", "u_obs.a_seq"], "kl1mut": ["a_shape0", "a_shape1", "u_obs.a_seq"], "kl2": ["u_obs.a_seq"], "kl2c": ["u_obs.a_seq"]}


def build_bound(ident):
    _, v, size = ident.split(":"); work = os.path.join(BUILDD, "models", ident.replace(":", "_"))
    pk = mutant("adm") if v == "kl1mut" else PK; dd = f"-D{BDEF[v]}"
    _elab_begin(ident, size); t0 = time.time()
    if os.path.exists(work): shutil.rmtree(work)
    os.makedirs(work); q = F.params(size)
    il = os.path.join(work, "base.il"); js = os.path.join(work, "base.json"); rb = os.path.join(work, "rb.json")
    try:
        FR.ys(f"read_verilog -formal -sv {dd} {KLTOP} {T.ENGP} {pk} {T.STUBS}\nchparam {' '.join(f'-set {a} {b}' for a, b in q.items())} kl_top\nhierarchy -check -top kl_top\nproc\nwrite_json {rb}\n"
              f"{S49.KEEP}\nflatten\nopt_clean\nmemory_collect\nmemory_map\nopt_clean\nrename -top kl_top\nwrite_rtlil -readable {il}\nwrite_json {js}\n", work, "base")
        rbp = CP.parse_yosys_json(rb); f, label, h = S49.provenance(rbp, size, BMODS[v]); os.remove(rb)
        mod = json.load(open(js))["modules"]["kl_top"]
        if [c for c in mod["cells"].values() if c["type"].startswith("$mem")]: f.append(f"{ident}: memories left after memory_map")
        sa, sb, pf = S49.pair_registers(mod); f += [f"{ident}: {x}" for x in pf]
        rep = struct_report(size)                              # review R-20 finding 2: the registers and parameters of this model are those of the structural correspondence
        if not rep: f.append(f"{ident}: no structural report of {size}")
        else:
            if sorted({(n[3:], i) for n, i in sa}) != sorted(tuple(x) for x in rep["register_list"]): f.append(f"{ident}: the paired registers differ from the structural register list of {size}")
            for m_ in BMODS[v]:
                if [dict(x) for x in rbp.get(m_, [])] != [rep["parameters"].get(m_)]: f.append(f"{ident}: {m_} parameters {rbp.get(m_)} differ from the structural model's {rep['parameters'].get(m_)}")
        ini = sorted(n for n, w in mod["netnames"].items() if n.startswith(("u0.", "u1.")) and "init" in w.get("attributes", {}))
        if ini: f.append(f"{ident}: engine registers with an init value (the arbitrary-state premise, R-20 finding 11): {ini[:6]}")
        for n in ("u0.acc", "u1.acc", "st_refused_a", "st_refused_b", "lg", "start", "ready_a"):
            if n not in mod["netnames"]: f.append(f"{ident}: net {n} not found")
        con = dict(clk="\\clk", sa=T.vec(sa), sb=T.vec(sb), acca="\\u0.acc", accb="\\u1.acc", ra="\\st_refused_a", rb="\\st_refused_b", lg="\\lg", st="\\start", rdy="\\ready_a")
        cell = T.cell_text("\\u_obs", "\\kl_bnd", dict(NS=max(1, len(sa))), con)
        new, _ = FR.edit(open(il).read(), lambda it: "keep", cell); pil = os.path.join(work, "patched.il"); open(pil, "w").write(new)
        lst = {kk: os.path.join(work, kk + ".txt") for kk in ("assert", "assume", "cover")}
        FR.ys(f"read_rtlil {pil}\nread_verilog -formal -sv {dd} {KLBND}\nhierarchy -top kl_top\nprep -top kl_top\nflatten\nopt_clean\nasync2sync\nchformal -lower\ndffunmap\n" +
              "".join(f"tee -q -o {p_} select -list t:${kk}\n" for kk, p_ in lst.items()) + f"write_smt2 -wires {os.path.join(work, 'model.smt2')}\n", work, "model")
        os.remove(pil); os.remove(il); os.remove(js)
    except Exception as e:
        _elab_end(ident, size, "FAILED", error=f"{type(e).__name__}: {e}"[-600:], wall_s=round(time.time() - t0, 1)); raise
    names = lambda p_: sorted(l.strip().split("/", 1)[-1] for l in open(p_) if l.strip()) if os.path.exists(p_) else []
    el = dict(asserts=names(lst["assert"]), assumes=names(lst["assume"]), covers=names(lst["cover"])); model = os.path.join(work, "model.smt2")
    if el["asserts"] != sorted(BASSERT[v]): f.append(f"{ident}: assertions {el['asserts']}, expected {BASSERT[v]}")
    if el["assumes"] != sorted(BASSUME[v]): f.append(f"{ident}: assumptions {el['assumes']}, expected {BASSUME[v]}")
    if el["covers"]: f.append(f"{ident}: covers {el['covers']}")
    d = dict(model=model, sha=CP.sha(model), el={k: len(x) for k, x in el.items()}, label=label, hash=h, findings=f, size=size, defines=[BDEF[v]], cuts=[], paired_bits=len(sa), top=KLTOP)
    S4.rec_build(ident, round(time.time() - t0, 1), d["sha"])
    _elab_end(ident, size, "OK" if not f else "FINDINGS", findings=f[:6], sha=d["sha"], paired_bits=len(sa), wall_s=round(time.time() - t0, 1))
    return d


def bound_ctrl_ok(model, failed):
    allowed = set(BASSERT[model.split(":")[1]])
    return bool(failed) and set(failed) <= allowed


# ---------------------------------------------------------------- the plan (docs/328)
LIM = {"4x4k4": dict(b=30, c=20), "16x16k128": dict(b=100), "64x64k128": dict(b=170)}


def pland():
    P = []
    def j(name, size, model, mode, depth, limit, needs=(), **kw):
        P.append(dict(name=name, allocation=ALLOC_OF[size], model=model, mode=mode, depth=depth, limit=limit, needs=list(needs), stage=STAGE, release="docs/327", preregistration="docs/328", **kw))
    s = "4x4k4"
    j("s411_cs_4x4k4", s, "st:e2mut:4x4k4", "structural", 0, 0, expect="NEGATIVE", reason="control C-S: an injected next-state delta (dr) and a start leak (done) in a verification-only mutant must be detected, and nothing else")
    j("s411_cb1_4x4k4", s, "b:kl1mut:4x4k4", "bmc", 2, LIM[s]["c"], ["s411_st_4x4k4"], expect="NEGATIVE", reason="control C-B1: an injected admission delta (partition 0 refuses k0 = KMAX) must fail the KL-1 boundary lemma")
    j("s411_cb2_4x4k4", s, "b:kl2c:4x4k4", "bmc", 2, LIM[s]["c"], ["s411_st_4x4k4"], expect="NEGATIVE", trace=True, reason="control C-B2: E2 in both copies (the KL-2 control's setting) must fail the KL-2 boundary lemma, the cause attributed from the trace")
    prev = []
    for s in SIZES:
        st, b1, b2 = f"s411_st_{s}", f"s411_b1_{s}", f"s411_b2_{s}"
        lb = LIM[s]["b"]
        j(st, s, f"st:e2pk:{s}", "structural", 0, 0, (["s411_cs_4x4k4"] if s == "4x4k4" else []) + prev)
        j(b1, s, f"b:kl1:{s}", "bmc", 2, lb, (["s411_cb1_4x4k4"] if s == "4x4k4" else []) + [st] + prev)          # R-20 finding 2: every boundary model is checked against st's register list
        j(b2, s, f"b:kl2:{s}", "bmc", 2, lb, (["s411_cb2_4x4k4"] if s == "4x4k4" else []) + [st] + prev)
        prev = prev + ([p["name"] for p in P if p["allocation"] == ALLOC_OF[s]])
    names = [p["name"] for p in P]; assert len(set(names)) == len(names)
    old = {p["name"] for f in (T.plan42, S44.plan44, S45.plan45, S46.plan46, S47.plan47, S48.plan48, S49.plan49, S410.plan410) for p in f()}
    assert not (set(names) & old)
    for a in CAPS:
        mine = [p for p in P if p["allocation"] == a]
        assert sum(p["limit"] for p in mine) <= CAPS[a] and max(p["limit"] for p in mine) <= PER_JOB[a] and len({p["model"] for p in mine}) <= ELAB_CAPS[a], a
    return P


def released(alloc):
    """docs/328 section 5: a size is released only when every check of every smaller size has its required class"""
    P = pland(); res = {}
    for l in open(T.LEDGER):
        e = json.loads(l)
        if e.get("event") == "result": res[e["name"]] = e["class"]
    smaller = [p for p in P if SIZES.index([s for s in SIZES if ALLOC_OF[s] == p["allocation"]][0]) < SIZES.index([s for s in SIZES if ALLOC_OF[s] == alloc][0])]
    bad = {p["name"]: res.get(p["name"], "absent") for p in smaller if res.get(p["name"]) != ("EXPECTED_NEGATIVE" if p.get("expect") == "NEGATIVE" else "PASS")}
    return not bad, bad


def pre_committedd(alloc):
    f = []
    def g(*a):
        r = subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True)
        if r.returncode: f.append(f"git {' '.join(a[:3])}: exit {r.returncode}: {r.stderr.strip()[:200]}")
        return r.stdout
    try:
        if json.loads(g("show", "HEAD:results/pe2_s4/plan_formal_s411.json"))["checks"] != json.loads(json.dumps(pland())): f.append("results/pe2_s4/plan_formal_s411.json in HEAD is not the plan of this runner")
    except Exception:
        f.append("results/pe2_s4/plan_formal_s411.json is not committed")
    if not g("log", "--format=%H", "-1", "--", PREREG).strip(): f.append(f"the preregistration {PREREG} is not committed")
    dirty = g("status", "--porcelain", "--", "tools", "formal", "pe2", PREREG, "results/pe2_s4/plan_formal_s411.json").strip()
    if dirty: f.append(f"uncommitted runner, harness, engine or preregistration changes: {dirty[:300]}")
    ok, bad = released(alloc)
    if not ok: f.append(f"{alloc} NOT RELEASED: smaller-size checks without their required class: {bad}")
    try: V.snapshot()
    except Exception as e: f.append(f"pinned snapshot: {e}")
    return f + [f"source missing: {x}" for x in SRCD if not os.path.exists(os.path.join(ROOT, x))]


def rund(alloc):
    PD = pland(); mine = [p for p in PD if p["allocation"] == alloc]
    b = X.Batch(T.STAGE, T.LEDGER, ALLOCD); started = set(b.started())
    P = S4.dep_order([p for p in mine if p["name"] not in started]); want = sum(p["limit"] for p in P)
    left = round(ALLOCD[alloc]["total"] - b.used(alloc), 1)
    if not P: print(alloc, "nothing left to start"); return {}
    if left < want or b.used(alloc) != 0:
        print(f"{alloc}: STOP before starting: pending {want} s vs balance {left} s (used {b.used(alloc)} s; a fresh allocation expected)"); return {}
    print(f"{alloc}: pending {want} s <= balance {left} s")
    def pre_static():
        return S4.C.pre_tools() + pre_committedd(alloc)
    def job(p):
        def execute(ctx):
            if p["mode"] == "structural":
                try: rep = build_struct(p["model"])
                except Exception as e: return "ERROR", 0.0, dict(detail=f"model {p['model']}: BUILD FAILED: {type(e).__name__}: {e}"[-700:])
                summ = {k: rep.get(k) for k in ("findings", "registers", "register_bits_unmatched", "output_bits_unmatched", "start_leak", "free_in_compared", "delta_seen", "boundary_reads_write_ports", "nodes", "xz", "cell_types", "netlist_a_sha256", "netlist_b_sha256", "wall_s", "compare_wall_s")}
                summ["outputs"] = rep["outputs"]; summ["report"] = os.path.relpath(os.path.join(BUILDD, "models", p["model"].replace(":", "_"), "report.json"), ROOT)
                if (rep["findings"] or rep["free_in_compared"]) and p.get("expect") != "NEGATIVE":       # R-20 finding 6: a free / undriven / x bit in a compared cone is a harness outcome: INFRA
                    return "ERROR", 0.0, dict(summ, detail=f"structural findings: {(rep['findings'] + rep['free_in_compared'])[:4]}"[-700:])
                if p.get("expect") == "NEGATIVE":
                    if struct_ok(rep): return "PASS", 0.0, dict(summ, detail="control not detected")
                    return ("FAIL" if struct_control_ok(rep) else "ERROR"), 0.0, dict(summ, detail="" if struct_control_ok(rep) else "control: the report is not exactly the injected deltas")
                return ("PASS" if struct_ok(rep) else "FAIL"), 0.0, dict(summ, detail="" if struct_ok(rep) else "UNMATCHED or leaking cones (docs/328 section 6)")
            try: m = build_bound(p["model"])
            except Exception as e: return "ERROR", 0.0, dict(detail=f"model {p['model']}: BUILD FAILED: {type(e).__name__}: {e}"[-700:])
            if m["findings"]: return "ERROR", 0.0, dict(detail=f"model {p['model']}: BUILD FINDINGS: {m['findings'][:4]}"[-700:])
            man = V.manifest(T.STAGE, "formal__" + p["name"], [os.path.join(ROOT, x) for x in SRCD], dict({k: v for k, v in p.items() if k != "name"}, model_sha256=m["sha"], cuts=[], defines=m["defines"]), f"python3 tools/pe2_s411_formal.py run {alloc}", out=os.path.join(T.RES, "manifests"))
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
                if not bound_ctrl_ok(p["model"], d["asserts_failed"]): stt = "ERROR"; d["tail"] = f"control: unexpected assertions failed: {d['asserts_failed'][:6]}"
                elif p.get("trace"):
                    ok, why = S410.attribution(vcd); d["attribution"] = why
                    if not ok: stt = "ERROR"; d["tail"] = f"control: failure not attributed to the injected illegal acceptance: {why}"
            return stt, cost, dict(manifest=man["name"], model_sha256=m["sha"], config_label=m["label"], config_hash=m["hash"], elaborated=m["el"], defines=m["defines"], size=m["size"], mode=p["mode"], depth=p["depth"],
                                   paired_bits=m["paired_bits"], detail=str(d.get("tail") or d.get("asserts_failed") or ""), **{k: d[k] for k in ("command", "asserts_failed", "solver_log", "solver_log_sha256", "last_step", "trace", "attribution") if k in d})
        return dict(name=p["name"], allocation=p["allocation"], limit=p["limit"], kind="structural" if p["mode"] == "structural" else "formal", expect=p.get("expect", "PASS"), essential=True,
                    needs=p["needs"], execute=execute, info=dict(model=p["model"], mode=p["mode"], depth=p["depth"]))
    out = b.run([job(p) for p in P], checks=[pre_static])
    print(json.dumps(b.accounting()[alloc]))
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["plan"]:
        os.makedirs(T.RES, exist_ok=True); P = pland()
        json.dump(dict(stage=STAGE, release="docs/327", preregistration="docs/328", policy=X.POLICY, caps=CAPS, elaboration_caps=ELAB_CAPS, per_job=PER_JOB, allocations=ALLOCD, cut=CUT,
                       boundary_outputs=sorted(BOUNDARY_OUT), excluded_outputs=sorted(EXCLUDED_OUT), mutants=dict(ns=MUT_NS, adm=MUT_ADM), checks=P), open(PLAND, "w"), indent=1)
        print(len(P), {x: sum(p["limit"] for p in P if p["allocation"] == x) for x in CAPS})
    elif len(a) == 2 and a[0] == "run" and a[1] in CAPS:
        rund(a[1])
    else:
        sys.exit(__doc__)
