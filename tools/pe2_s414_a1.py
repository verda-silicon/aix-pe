#!/usr/bin/env python3
"""PE-2 Stage 4.14 A1 (owner's decision docs/340 section 2; preregistration docs/341): KL-1 and KL-2 by structural correspondence ON THE PROOF MODELS THEMSELVES.

    python3 tools/pe2_s414_a1.py plan          -> results/pe2_s4/plan_formal_s414a1.json (builds and runs nothing)
    python3 tools/pe2_s414_a1.py run <ALLOC>   the checks of ONE size allocation, each ONCE, through tools/pe2_exec.py policy 2

Each two-copy boundary model (formal/pe2_p1/kl_top.sv with the observer formal/pe2_p1/kl_bnd.sv, unchanged; the docs/328 B-model flow, unchanged) additionally writes
its FINAL design as JSON in the same yosys run, IMMEDIATELY before `write_smt2` (docs/341 section 1, premises P-1 to P-3). The comparator (compare_final) matches the
cones of copy u0 against copy u1 in that netlist:
  leaves      kl_top input ports (shared by the copies); the paired public register names of the observer's equal-state assumption a_seq (u0.X[i] and u1.X[i] the
              same leaf); kl_top's own public registers (shared); the cut u0.acc[i] / u1.acc[i] by POSITION; constants 0, 1, and literal x and z as two further
              shared tokens (write_smt2 encodes both as 0; docs/338 section 2); free cells, undriven bits and unowned flip-flop outputs unique to their bit (FREE)
  state       every flip-flop bit must be OWNED by exactly one paired public register bit: directly (its Q is the public net) or through the single reset
              multiplexer async2sync puts in front of it (arst ? reset value : internal Q), and an owned internal Q may have no other reader (docs/341 P-6)
  keys        per paired public register bit: its owner chain (reset multiplexer, flip-flop type and parameters, clock, D cone); per compared output pair (kl_top's
              kept *_a / *_b wires, out_data / out1_data excluded, st_refused the boundary)
Variants: a1:kl1 (u0 = E2, u1 = the intermediate: theorem S on the proof model), a1:kl2 (u0 = u1 = the intermediate, u1 sees start & lg: the start-free identity),
a1:cs (control C-S: u1 = the docs/328 verification-only mutant), and the solver-only controls a1:kl1mut, a1:kl2c. Allocations: the Stage 4.11 allocations
(S411-4 / -16 / -64), the failed Stage 4.11 elaboration still counted. Like every runner since Stage 4.5 this runner PATCHES NOTHING. No retry."""
import gzip, json, os, re, shutil, subprocess, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__)]
import pe2_s42_formal as T  # noqa: E402
import pe2_s49_formal as S49  # noqa: E402
import pe2_s410_formal as S410  # noqa: E402
import pe2_s411_formal as S411  # noqa: E402
import pe2_s412_formal as S412  # noqa: E402
V, CP, X, F, S4, FR = T.V, T.CP, T.X, T.F, T.S4, T.FR

STAGE = "4.14-A1"
SIZES = S411.SIZES; ALLOC_OF = S411.ALLOC_OF; CAPS = S411.CAPS; ELAB_CAPS = S411.ELAB_CAPS; PER_JOB = S411.PER_JOB; ALLOCD = S411.ALLOCD; LIM = S411.LIM
BUILDD = os.path.join(ROOT, "build", T.STAGE, "formal414a1")
PLAND = os.path.join(T.RES, "plan_formal_s414a1.json"); PREREG = "docs/341_pe2_stage4_14_a1_preregistration.md"
SRCD = S411.SRCD + ["tools/pe2_s414_a1.py"]
USED_BEFORE = {"S411-4": 1, "S411-16": 0, "S411-64": 0}      # the failed Stage 4.11 elaboration stays counted (docs/340 section 4)
KLTOP = S411.KLTOP; KLBND = S411.KLBND; PK = S411.PK
BDEF = {"cs": "P1_KL1", "kl1": "P1_KL1", "kl1mut": "P1_KL1", "kl2": "P1_KL2", "kl2c": "P1_KL2C"}
BMODS = {"cs": ("mx_stream_p", "mx_stream_pk"), "kl1": ("mx_stream_p", "mx_stream_pk"), "kl1mut": ("mx_stream_p", "mx_stream_pk"), "kl2": ("mx_stream_pk",), "kl2c": ("mx_stream_p",)}
BASSERT = {"cs": S411.BASSERT["kl1"], **S411.BASSERT}; BASSUME = {"cs": S411.BASSUME["kl1"], **S411.BASSUME}
EXCLUDED = {"out_data", "o1d"}                                # kl_top's names of out_data / out1_data (docs/318, docs/328: not compared)
BOUNDARY = {"st_refused"}
FREE_TYPES = ("$anyseq", "$anyconst", "$allseq", "$allconst")
FF_FINAL = {"$dff", "$ff", "$anyinit"}                                    # the only state cells allowed in the final design (after async2sync and dffunmap)
SINK_TYPES = {"$assert", "$assume", "$cover", "$check", "$live", "$fair", "$print", "$scopeinfo"}
COMB = S411.COMB_TYPES - {"$bmux", "$demux"}                  # write_smt2 runs bmuxmap / demuxmap: their cells are NOT allowed (fail closed; docs/341 P-3)


def kl_outputs():
    """the engine-output pairs kl_top keeps (setattr keep *_a / *_b): every `<name>_a` wire of kl_top.sv with its `<name>_b`"""
    t = open(os.path.join(ROOT, KLTOP)).read(); names = []
    for l in t.splitlines():
        l = re.sub(r"//.*", "", l)
        if re.match(r"\s*wire\b", l) and "_a" in l:
            for n in re.findall(r"\b(\w+)_a\b", re.sub(r"\[[^\]]*\]", "", l)):
                if re.search(rf"\b{n}_b\b", t): names.append(n)
    return sorted(set(names))


# ---------------------------------------------------------------- the final-model comparator (docs/341 section 2)
class Final:
    """the final flattened kl_top netlist with the pairing of the observer's equal-state assumption"""
    def __init__(self, mod, sa, sb, top_regs, cut="acc", base_bits=None):
        self.m = mod; self.f = []; nn = mod["netnames"]
        self.inb = {}
        for pn, p in mod["ports"].items():
            if p.get("direction") == "input":
                for i, b in enumerate(p["bits"]):
                    if isinstance(b, int): self.inb[b] = (pn, i)
            elif p.get("direction") != "output": self.f.append(f"port {pn}: direction {p.get('direction')}")
        self.drv = {}; self.readers = {}; self.types = {}
        for cn, c in mod["cells"].items():
            t = c.get("type"); self.types[t] = self.types.get(t, 0) + 1
            if t not in COMB | FF_FINAL | set(FREE_TYPES) | SINK_TYPES | {"$initstate"}: self.f.append(f"cell {cn}: type {t} outside the allow-list")
            if "port_directions" not in c: self.f.append(f"cell {cn}: no port directions"); continue
            if t in SINK_TYPES and any(d == "output" for d in c["port_directions"].values()): self.f.append(f"sink cell {cn} ({t}) has outputs")
            for pn, d in c["port_directions"].items():
                for k, b in enumerate(c["connections"].get(pn, [])):
                    if not isinstance(b, int): continue
                    if d == "output":
                        if b in self.drv or b in self.inb: self.f.append(f"bit {b}: more than one driver ({cn}.{pn})")
                        self.drv[b] = (cn, pn, k)
                    else: self.readers.setdefault(b, []).append((cn, pn, k))
        # leaves: the paired registers, by name; aliases inside a copy resolved to the smallest name
        self.reg = {}                                          # bit -> ("R", name, i) or ("TR", name, i)
        for tag, lst in (("a", sa), ("b", sb)):
            for n, i in lst:
                w = nn.get(n)
                if not w or i >= len(w["bits"]) or not isinstance(w["bits"][i], int): self.f.append(f"observer register {n}[{i}] missing in the final netlist"); continue
                key = ("R", n[3:], i); b = w["bits"][i]
                if b in self.reg and self.reg[b] != key: key = min(key, self.reg[b])
                self.reg[b] = key
        for n, i in top_regs:
            w = nn.get(n)
            if not w or i >= len(w["bits"]): self.f.append(f"kl_top register {n}[{i}] missing in the final netlist"); continue
            b = w["bits"][i]
            if b in self.reg and self.reg[b][0] != "TR": self.f.append(f"kl_top register {n}[{i}] is the paired register {self.reg[b]} (review R-23 B-1)"); continue
            self.reg[b] = ("TR", n, i)
        self.pa = [nn[n]["bits"][i] for n, i in sa if n in nn]; self.pb = [nn[n]["bits"][i] for n, i in sb if n in nn]
        self.cut = {}
        for tag in ("u0", "u1"):
            cb = nn.get(f"{tag}.{cut}", {}).get("bits", [])
            if len(cb) != 2 or not all(isinstance(b, int) and b in self.drv for b in cb): self.f.append(f"the cut {tag}.{cut} is not a 2-bit internally driven net")
            for i, b in enumerate(cb):
                if isinstance(b, int):
                    if b in self.reg: self.f.append(f"cut bit {tag}.{cut}[{i}] is a register")
                    self.cut[b] = i
        self.own, self.chain = self._ownership()
        if base_bits is not None: self._inventory(sa, sb, base_bits)
        for n, w in nn.items():                                # no initial value on a paired register or an owned flip-flop output (R-23 B-3)
            if "init" in w.get("attributes", {}) and any(isinstance(b, int) and (b in self.reg or b in self.ownq) for b in w["bits"]): self.f.append(f"net {n[:60]} carries an init value on registered state")

    def _inventory(self, sa, sb, base_bits):
        """review R-23 B-3 (docs/340 premise 6): the original state inventory. Two base flip-flop bits of the same copy never collapse into one final bit; a
        collapse across the copies only for the same name (recorded)"""
        nn = self.m["netnames"]; seen = {}
        for tag, lst in (("a", sa), ("b", sb)):
            for n, i in lst:
                w = nn.get(n)
                if not w or i >= len(w["bits"]): continue
                fb = w["bits"][i]; bb = base_bits.get((n, i))
                if bb is None: self.f.append(f"{n}[{i}]: no base flip-flop bit"); continue
                for tag2, n2, i2, bb2 in seen.get(fb, []):
                    if tag2 == tag and bb2 != bb: self.f.append(f"in-copy collapse: {n}[{i}] and {n2}[{i2}] are different base flip-flops but one final bit")
                seen.setdefault(fb, []).append((tag, n, i, bb))
        for fb, es in seen.items():                            # a bit shared by the copies: the SAME alias set in both (review R-23 N-a)
            na = {(n[3:], i) for t, n, i, _ in es if t == "a"}; nb = {(n[3:], i) for t, n, i, _ in es if t == "b"}
            if na and nb and na != nb: self.f.append(f"cross-copy collapse of different registers: {sorted(na)[:2]} / {sorted(nb)[:2]}")
    def _ownership(self):
        """docs/341 P-6: every flip-flop bit owned by exactly one paired register bit (directly, or through one reset multiplexer); an owned internal Q read only there"""
        own, chain = {}, {}
        ffq = {}; self.ownq = set()
        for cn, c in self.m["cells"].items():
            if c["type"] in FF_FINAL:
                for k, b in enumerate(c["connections"]["Q"]):
                    if isinstance(b, int): ffq[b] = (cn, k)
        for p in self.reg:
            if p in ffq: own.setdefault(ffq[p], []).append(p); chain[p] = ("direct", ffq[p]); self.ownq.add(p); continue
            d = self.drv.get(p)
            if not d: self.f.append(f"register bit {self.reg[p]} has no driver"); continue
            cn, pn, k = d; c = self.m["cells"][cn]
            if c["type"] != "$mux": self.f.append(f"register bit {self.reg[p]}: driven by {c['type']}, neither a flip-flop nor a reset multiplexer"); continue
            w = len(c["connections"]["Y"]); A, B, S_ = c["connections"]["A"], c["connections"]["B"], c["connections"]["S"]
            qa, qb = A[k] if len(A) == w else None, B[k] if len(B) == w else None
            side = [(nm, q, other) for nm, q, other in (("A", qa, qb), ("B", qb, qa)) if isinstance(q, int) and q in ffq and isinstance(other, str) and other in "01"]
            if len(side) != 1: self.f.append(f"register bit {self.reg[p]}: its multiplexer is not a reset multiplexer of one flip-flop and a constant"); continue
            nm, q, other = side[0]
            rd = [r for r in self.readers.get(q, [])]
            if rd != [(cn, nm, k)]: self.f.append(f"register bit {self.reg[p]}: its internal flip-flop output has other readers {rd[:3]}")
            sel = S_[0] if len(S_) == 1 else None
            if sel is None or not self._inputs_only(sel): self.f.append(f"register bit {self.reg[p]}: its reset select is not a function of kl_top inputs only (review R-23 N-1)"); continue
            own.setdefault(ffq[q], []).append(p); chain[p] = ("arst", ffq[q], cn, nm, other); self.ownq.add(q)
        for ff, ps in own.items():
            ks = {self.reg[p][1:] for p in ps}
            if len(ks) != 1: self.f.append(f"flip-flop {ff[0][-60:]}[{ff[1]}] owned by different registers {sorted(ks)[:3]}")
        self.unowned = sorted({cn for b, (cn, k) in ffq.items() if (cn, k) not in own})
        eng = [cn for cn in self.unowned if cn.startswith(("u0.", "u1.", "$flatten\\u0.", "$flatten\\u1.")) or any(n.startswith(("u0.", "u1.")) and b in w["bits"] for n, w in self.m["netnames"].items() for b in self.m["cells"][cn]["connections"]["Q"])]
        if eng: self.f.append(f"engine flip-flops owned by no paired register (review R-23 N-2): {eng[:4]}")
        return own, chain

    def _inputs_only(self, bit):
        """the cone of a bit reaches kl_top input ports (and constants) only"""
        st, seen = [bit], set()
        while st:
            b = st.pop()
            if not isinstance(b, int) or b in seen: continue
            seen.add(b)
            if b in self.inb: continue
            if b in self.reg or b in self.cut or b not in self.drv: return False
            c = self.m["cells"][self.drv[b][0]]
            if c["type"] not in COMB: return False
            st += [x for p, bs in c["connections"].items() if c["port_directions"].get(p) == "input" for x in bs]
        return True


class Hasher:
    START, FREE, CUTF = 1, 4, 8
    def __init__(self, N):
        self.N = N; self.tab = {}; self.flags = []; self.memo = {}; self.cmemo = {}; self.ffq = {}
        for cn, c in N.m["cells"].items():
            if c["type"] in FF_FINAL:
                for k, b in enumerate(c["connections"]["Q"]):
                    if isinstance(b, int): self.ffq[b] = (cn, k)
    def intern(self, key, fl):
        i = self.tab.get(key)
        if i is None: i = self.tab[key] = len(self.flags); self.flags.append(fl)
        return i
    def const(self, s):
        if s in "01": return self.intern(("K", s), 0)
        if s == "x": return self.intern(("KX",), 0)                # literal x: shared, distinct from 0 and from z (write_smt2 encodes both as 0; docs/338)
        if s == "z": return self.intern(("KZ",), 0)
        return self.intern(("KOTHER", s), self.FREE)
    def leaf(self, b):
        N = self.N
        if b in N.cut: return self.intern(("CUT", N.cut[b]), self.CUTF)
        if b in N.reg: return self.intern(N.reg[b], 0)
        if b in N.inb:
            pn, i = N.inb[b]; return self.intern(("IN", pn, i), self.START if pn == "start" else 0)
        if b in self.ffq: return self.intern(("QANON", b), self.FREE)          # an unowned flip-flop output read in a cone: not covered by a_seq
        if b not in N.drv: return self.intern(("UNDRIVEN", b), self.FREE)
        cn = N.drv[b][0]
        if N.m["cells"][cn]["type"] in FREE_TYPES or N.m["cells"][cn]["type"] == "$initstate": return self.intern(("FREE", b), self.FREE)
        return None
    def bits(self, roots):
        stack = [b for b in roots if isinstance(b, int)]; open_ = set(); memo = self.memo
        while stack:
            b = stack[-1]
            if b in memo: stack.pop(); open_.discard(b); continue
            lf = self.leaf(b)
            if lf is not None: memo[b] = lf; stack.pop(); continue
            cn, pn, k = self.N.drv[b]; c = self.N.m["cells"][cn]
            ins = [(p, c["connections"][p]) for p in sorted(c["connections"]) if c["port_directions"][p] == "input"]
            pend = [x for _, bs in ins for x in bs if isinstance(x, int) and x not in memo]
            if pend:
                if b in open_ or any(x in open_ for x in pend): raise S411.LoopError(f"combinational loop through bit {b} ({cn})")
                open_.add(b); stack.extend(pend); continue
            if cn not in self.cmemo:
                ids = tuple((p, tuple(self.const(x) if isinstance(x, str) else memo[x] for x in bs)) for p, bs in ins)
                fl = 0
                for _, t in ids:
                    for i in t: fl |= self.flags[i]
                self.cmemo[cn] = (ids, fl)
            ids, fl = self.cmemo[cn]
            memo[b] = self.intern(("C", c["type"], tuple(sorted(c.get("parameters", {}).items())), pn, k, ids), fl); stack.pop(); open_.discard(b)
        return [memo[b] if isinstance(b, int) else self.const(b) for b in roots]
    def ffkey(self, ff):
        cn, k = ff; c = self.N.m["cells"][cn]; w = len(c["connections"]["Q"])
        par = tuple(sorted((p, (v[len(v) - 1 - k] if p in S411.SLICE_PARAMS and len(v) == w else v)) for p, v in c.get("parameters", {}).items() if p != "WIDTH"))
        ins = []
        for p in sorted(c["connections"]):
            if c["port_directions"][p] != "input": continue
            bs = c["connections"][p]; ins.append((p, tuple(self.bits([bs[k]] if len(bs) == w else bs))))
        fl = 0
        for _, t in ins:
            for i in t: fl |= self.flags[i]
        return self.intern(("FF", c["type"], par, tuple(ins)), fl)
    def regkey(self, p):
        """the next-value key of a paired register bit: its owner chain (docs/341 section 2)"""
        ch = self.N.chain.get(p)
        if not ch: return self.intern(("NOCHAIN", p), self.FREE)
        if ch[0] == "direct": return self.ffkey(ch[1])
        _, ff, cn, side, other = ch; c = self.N.m["cells"][cn]; k = self.N.drv[p][2]
        s = self.bits([c["connections"]["S"][0] if len(c["connections"]["S"]) == 1 else c["connections"]["S"][k]])[0]
        fk = self.ffkey(ff); fl = self.flags[s] | self.flags[fk]
        return self.intern(("ARST", side, other, s, fk), fl)


def compare_final(mod, sa, sb, top_regs, outputs, base_bits=None):
    """-> report: per paired register bit the next-value key of u0 against u1; per compared output pair the ids; START and FREE flags; the delta behind the cut"""
    N = Final(mod, sa, sb, top_regs, base_bits=base_bits); f = list(N.f)
    rep = dict(findings=f, registers=len(sa), register_bits_unmatched=[], outputs={}, output_bits_unmatched=[], start_leak=dict(a=[], b=[]), free_in_compared=[], delta_seen={},
               merged_registers=sorted({N.reg[b][1] for b in set(N.pa) & set(N.pb)}), owned_flipflops=len(N.own), cell_types=N.types,
               unowned_flipflop_bits=0, unowned_flipflops=N.unowned[:40] if hasattr(N, "unowned") else [], x_constants=0, z_constants=0, register_groups_unmatched=[], leak_groups=dict(a=[], b=[]))
    if f: return rep
    h = Hasher(N)
    try:
        groups = {}                                            # review R-23 B-2: one entry per (u0 bit, u1 bit), with every name aliasing it
        for (n, i), ba, bb in zip(sa, N.pa, N.pb): groups.setdefault((ba, bb), []).append(f"{n[3:]}[{i}]")
        rep["register_groups_unmatched"] = []; rep["leak_groups"] = dict(a=[], b=[])
        for (ba, bb), names in groups.items():
            x, y = h.regkey(ba), h.regkey(bb); names = sorted(names); canon = names[0]
            if x != y: rep["register_bits_unmatched"].append(canon); rep["register_groups_unmatched"].append(names)
            for tag, z in (("a", x), ("b", y)):
                if h.flags[z] & h.START: rep["start_leak"][tag].append(canon); rep["leak_groups"][tag].append(names)
                if h.flags[z] & h.FREE: rep["free_in_compared"].append(f"{tag}:{canon}")
        nn = mod["netnames"]
        for o in outputs:
            wa, wb = nn.get(o + "_a"), nn.get(o + "_b")
            if not wa or not wb or len(wa["bits"]) != len(wb["bits"]): f.append(f"output pair {o}_a / {o}_b missing or of different widths"); continue
            ia, ib = h.bits(wa["bits"]), h.bits(wb["bits"])
            cls = "EXCLUDED" if o in EXCLUDED else "BOUNDARY" if o in BOUNDARY else "MATCHED" if ia == ib else "UNMATCHED"
            rep["outputs"][o] = cls
            if cls == "UNMATCHED": rep["output_bits_unmatched"] += [f"{o}[{i}]" for i, (p_, q_) in enumerate(zip(ia, ib)) if p_ != q_]
            if cls in ("MATCHED", "UNMATCHED"):
                for tag, ids in (("a", ia), ("b", ib)):
                    if any(h.flags[i] & h.START for i in ids): rep["start_leak"][tag].append(o)
                    if any(h.flags[i] & h.FREE for i in ids): rep["free_in_compared"].append(f"{tag}:{o}")
            if o in BOUNDARY: rep["delta_seen"]["st_refused_differs"] = ia != ib
        def drv_in(tag):
            cb = nn[f"{tag}.acc"]["bits"]; cells = sorted({N.drv[b][0] for b in cb})
            return [i for cn in cells for p in sorted(mod["cells"][cn]["connections"]) if mod["cells"][cn]["port_directions"][p] == "input" for i in h.bits(mod["cells"][cn]["connections"][p])]
        rep["delta_seen"]["acc_driver_differs"] = drv_in("u0") != drv_in("u1")
    except S411.LoopError as e:
        f.append(str(e))
    owned_bits = {ff for ff in N.own}
    rep["unowned_flipflop_bits"] = len([b for b in h.ffq if h.ffq[b] not in owned_bits])
    for c in mod["cells"].values():
        for p, bs in c["connections"].items():
            if c.get("port_directions", {}).get(p) == "input":
                rep["x_constants"] += sum(1 for b in bs if b == "x"); rep["z_constants"] += sum(1 for b in bs if b == "z")
    rep["nodes"] = len(h.flags)
    return rep


def s_ok(rep):
    """theorem S (a1:kl1) / the start-free identity (a1:kl2) on the proof model: docs/341 section 3"""
    return (not rep["findings"] and not rep["register_bits_unmatched"] and not rep["output_bits_unmatched"] and not rep["start_leak"]["a"] and not rep["start_leak"]["b"]
            and not rep["free_in_compared"] and rep["delta_seen"].get("acc_driver_differs") is True and rep["delta_seen"].get("st_refused_differs") is True
            and not [o for o, c in rep["outputs"].items() if c == "UNMATCHED"])


def cs_ok(rep):
    """control C-S on the proof model (docs/341 section 4): exactly the injected deltas (dr and done next values unmatched, a start leak in the mutant copy on done
    only), nothing else"""
    G = rep.get("register_groups_unmatched") or [[u] for u in rep["register_bits_unmatched"]]
    L = rep.get("leak_groups", {}).get("b") or [[u] for u in rep["start_leak"]["b"]]
    has = lambda g, pre: any(n.startswith(pre) for n in g)                # a group (aliases of one bit) qualifies by any of its names (review R-23 B-2)
    return (not rep["findings"] and not rep["output_bits_unmatched"] and not rep["free_in_compared"] and not rep["start_leak"]["a"]
            and any(has(g, "dr[") for g in G) and any(has(g, "done[") for g in G) and all(has(g, ("dr[", "done[")) for g in G)
            and L and all(has(g, "done[") for g in L) and not [o for o in rep["start_leak"]["b"] if o in rep.get("outputs", {})]
            and rep["delta_seen"].get("acc_driver_differs") is True and rep["delta_seen"].get("st_refused_differs") is True)


# ---------------------------------------------------------------- JSON <-> SMT correspondence (docs/341 P-1, P-2)
def smt_inventory(path):
    regs, ins, asserts, assumes = {}, [], 0, 0; ver = None
    with open(path) as fh:
        for l in fh:
            if l.startswith("; SMT-LIBv2 description generated by "): ver = l.split("generated by ", 1)[1].strip()
            elif l.startswith("; yosys-smt2-register "):
                _, _, n, w = l.split(" ", 3); regs[n] = int(w)
            elif l.startswith("; yosys-smt2-input "): ins.append(l.split(" ")[2])
            elif l.startswith("; yosys-smt2-assert "): asserts += 1
            elif l.startswith("; yosys-smt2-assume "): assumes += 1
    return dict(version=ver, registers=regs, inputs=sorted(ins), asserts=asserts, assumes=assumes)


def json_smt_tie(mod, creator, inv):
    """-> findings: the final JSON and the SMT model are the same design (docs/341 P-1). Mirrors smt2.cc's own rule (lines 965-1005): a wire is a register of the
    model iff it holds a flip-flop Q bit. Checked: the creator, the input ports, every model register is a JSON netname of the same width holding a Q bit, every Q bit
    lies on some model register, and the assertion / assumption counts"""
    f = []
    if inv["version"] is None or creator is None or inv["version"] != creator: f.append(f"versions differ: json {creator!r}, smt {inv['version']!r}")
    ins = sorted(p for p, v in mod["ports"].items() if v["direction"] == "input")
    if ins != inv["inputs"]: f.append(f"inputs differ: json {len(ins)}, smt {len(inv['inputs'])}")
    qb = set()
    for c in mod["cells"].values():
        if c["type"] in FF_FINAL: qb |= {b for b in c["connections"]["Q"] if isinstance(b, int)}
    nn = mod["netnames"]; covered = set()
    for n, w in inv["registers"].items():
        x = nn.get(n)
        if not x or len(x["bits"]) != w or not (set(b for b in x["bits"] if isinstance(b, int)) & qb): f.append(f"model register {n[:60]} ({w}) is not a JSON netname of that width holding a flip-flop output"); continue
        covered |= set(b for b in x["bits"] if isinstance(b, int)) & qb
    if covered != qb: f.append(f"{len(qb - covered)} flip-flop output bits on no model register")
    na = sum(1 for c in mod["cells"].values() if c["type"] == "$assert"); nu = sum(1 for c in mod["cells"].values() if c["type"] == "$assume")
    if (na, nu) != (inv["asserts"], inv["assumes"]): f.append(f"assertions / assumptions: json {na} / {nu}, smt {inv['asserts']} / {inv['assumes']}")
    return f


# ---------------------------------------------------------------- the models
def build_final(ident):
    """a1:<variant>:<size>: the docs/328 two-copy boundary model, its final design written as JSON immediately before write_smt2 (one counted elaboration)"""
    _, v, size = ident.split(":"); work = os.path.join(BUILDD, "models", ident.replace(":", "_"))
    pk = S411.mutant("adm") if v == "kl1mut" else S411.mutant("ns") if v == "cs" else PK; dd = f"-D{BDEF[v]}"
    S411._elab_begin(ident, size); t0 = time.time()
    if os.path.exists(work): shutil.rmtree(work)
    os.makedirs(work); q = F.params(size)
    il = os.path.join(work, "base.il"); js = os.path.join(work, "base.json"); rb = os.path.join(work, "rb.json"); fj = os.path.join(work, "final.json"); model = os.path.join(work, "model.smt2")
    lst = {kk: os.path.join(work, kk + ".txt") for kk in ("assert", "assume", "cover")}
    try:
        FR.ys(f"read_verilog -formal -sv {dd} {KLTOP} {T.ENGP} {pk} {T.STUBS}\nchparam {' '.join(f'-set {a} {b}' for a, b in q.items())} kl_top\nhierarchy -check -top kl_top\nproc\nwrite_json {rb}\n"
              f"{S49.KEEP}\nflatten\nopt_clean\nmemory_collect\nmemory_map\nopt_clean\nrename -top kl_top\nwrite_rtlil -readable {il}\nwrite_json {js}\n", work, "base")
        rbp = CP.parse_yosys_json(rb); f, label, h = S49.provenance(rbp, size, BMODS[v])
        base = json.load(open(js))["modules"]["kl_top"]
        sa, sb, pf = S49.pair_registers(base); f += [f"{ident}: {x}" for x in pf]
        ffq = set()
        for c in base["cells"].values():
            if T.S.is_ff(c["type"]): ffq |= {b for b in c["connections"]["Q"] if isinstance(b, int)}
        top_regs = top_registers(base, sa, sb, ffq)
        base_bits = {(n, i): base["netnames"][n]["bits"][i] for n, i in sa + sb}
        ini = sorted(n for n, w in base["netnames"].items() if n.startswith(("u0.", "u1.")) and "init" in w.get("attributes", {}))
        if ini: f.append(f"{ident}: engine registers with an init value: {ini[:6]}")
        for n in ("u0.acc", "u1.acc", "st_refused_a", "st_refused_b", "lg", "start", "ready_a"):
            if n not in base["netnames"]: f.append(f"{ident}: net {n} not found")
        con = dict(clk="\\clk", sa=T.vec(sa), sb=T.vec(sb), acca="\\u0.acc", accb="\\u1.acc", ra="\\st_refused_a", rb="\\st_refused_b", lg="\\lg", st="\\start", rdy="\\ready_a")
        cell = T.cell_text("\\u_obs", "\\kl_bnd", dict(NS=max(1, len(sa))), con)
        new, _ = FR.edit(open(il).read(), lambda it: "keep", cell); pil = os.path.join(work, "patched.il"); open(pil, "w").write(new)
        FR.ys(f"read_rtlil {pil}\nread_verilog -formal -sv {dd} {KLBND}\nhierarchy -top kl_top\nprep -top kl_top\nflatten\nopt_clean\nasync2sync\nchformal -lower\ndffunmap\n" +
              "".join(f"tee -q -o {p_} select -list t:${kk}\n" for kk, p_ in lst.items()) + f"write_json {fj}\nwrite_smt2 -wires {model}\n", work, "model")
        t_y = round(time.time() - t0, 1)
        names = lambda p_: sorted(l.strip().split("/", 1)[-1] for l in open(p_) if l.strip()) if os.path.exists(p_) else []
        el = dict(asserts=names(lst["assert"]), assumes=names(lst["assume"]), covers=names(lst["cover"]))
        if el["asserts"] != sorted(BASSERT[v]): f.append(f"{ident}: assertions {el['asserts']}, expected {BASSERT[v]}")
        if el["assumes"] != sorted(BASSUME[v]): f.append(f"{ident}: assumptions {el['assumes']}, expected {BASSUME[v]}")
        if el["covers"]: f.append(f"{ident}: covers {el['covers']}")
        jf = json.load(open(fj)); mods = jf.get("modules", {})
        if list(mods) != ["kl_top"]: f.append(f"{ident}: final netlist modules {list(mods)[:3]}, exactly kl_top expected")
        fin = mods.get("kl_top")
        tie = json_smt_tie(fin, jf.get("creator"), smt_inventory(model)) if fin else ["no final module"]
        f += [f"{ident}: JSON-SMT: {x}" for x in tie]
        obs = obs_correspondence(fin, sa, sb) if fin else ["no final module"]
        f += [f"{ident}: OBSERVER: {x}" for x in obs]
        rep = compare_final(fin, sa, sb, top_regs, kl_outputs(), base_bits) if fin else dict(findings=["no final module"])
        rep.update(pairs=len(sa), top_registers=top_regs, register_list=sorted({n[3:] for n, _ in sa}), model_sha256=CP.sha(model), yosys_wall_s=t_y,
                   inventory=dict(assertions=el, smt=smt_inventory(model) | dict(registers=len(smt_inventory(model)["registers"]))))
        for p_ in (js, fj, rb):
            if os.path.exists(p_):
                rep[os.path.basename(p_) + "_sha256"] = CP.sha(p_); subprocess.run(["gzip", "-9", "-f", p_], check=True)
        for p_ in (pil, il):
            if os.path.exists(p_): subprocess.run(["gzip", "-9", "-f", p_], check=True)
        json.dump(dict(sa=sa, sb=sb), open(os.path.join(work, "pairs.json"), "w"))
    except Exception as e:
        S411._elab_end(ident, size, "FAILED", error=f"{type(e).__name__}: {e}"[-600:], wall_s=round(time.time() - t0, 1), engines=list(BMODS[v])); raise
    rep["build_findings"] = f; rep["wall_s"] = round(time.time() - t0, 1)
    json.dump(rep, open(os.path.join(work, "report.json"), "w"), indent=1)
    S4.rec_build(ident, rep["wall_s"], rep["model_sha256"])
    S411._elab_end(ident, size, "OK" if not f else "FINDINGS", findings=f[:6], sha=rep["model_sha256"], paired_bits=len(sa), wall_s=rep["wall_s"], yosys_wall_s=t_y, engines=list(BMODS[v]), counted=1)
    return dict(model=model, sha=rep["model_sha256"], el={k: len(x) for k, x in el.items()}, label=label, hash=h, findings=f, size=size, defines=[BDEF[v]], paired_bits=len(sa), report=rep)


def top_registers(base, sa, sb, ffq):
    """kl_top's OWN registers (review R-23 B-1): public kl_top-level wires all of whose bits are flip-flop outputs and none of whose bits is a paired engine register
    bit (kl_top's output wires such as done_a are aliases of u0's registers and are NOT top registers)"""
    nn = base["netnames"]; paired = {nn[n]["bits"][i] for n, i in sa + sb if n in nn}
    return sorted((n, i) for n, w in nn.items() if not w.get("hide_name", 0) and "$" not in n and not n.startswith(("u0.", "u1.")) and w["bits"]
                  and all(isinstance(b, int) and b in ffq for b in w["bits"]) for i, b in enumerate(w["bits"]) if b not in paired)


def obs_correspondence(fin, sa, sb):
    """docs/341 P-6 / P-7 (replaces the Stage 4.11 structural-report check): the observer's sa / sb inputs in the final design are exactly the bits of the paired
    register names, in order; every pair has both names"""
    f = []; nn = fin["netnames"]
    for tag, lst in (("sa", sa), ("sb", sb)):
        w = nn.get(f"u_obs.{tag}")
        want = [nn[n]["bits"][i] if n in nn and i < len(nn[n]["bits"]) else None for n, i in lst]
        if not w: f.append(f"u_obs.{tag} not in the final netlist"); continue
        if w["bits"] != want: f.append(f"u_obs.{tag}: its bits are not the paired register bits ({sum(1 for x, y in zip(w['bits'], want) if x != y)} differ)")
    if [n[3:] for n, _ in sa] != [n[3:] for n, _ in sb]: f.append("sa / sb names do not pair")
    return f


# ---------------------------------------------------------------- the plan (docs/341 section 5)
def pland():
    P = []
    def j(name, size, model, mode, depth, limit, needs=(), **kw):
        P.append(dict(name=name, allocation=ALLOC_OF[size], model=model, mode=mode, depth=depth, limit=limit, needs=list(needs), stage=STAGE, release="docs/340", preregistration="docs/341", **kw))
    s = "4x4k4"
    j("s414_cs_4x4k4", s, "a1:cs:4x4k4", "final", 0, 0, expect="NEGATIVE", reason="control C-S on the proof model: the injected dr next-state delta and done start leak, exactly")
    j("s414_cb1_4x4k4", s, "a1:kl1mut:4x4k4", "bmc", 2, LIM[s]["c"], ["s414_cs_4x4k4"], expect="NEGATIVE", reason="control C-B1 (docs/328)")
    j("s414_cb2_4x4k4", s, "a1:kl2c:4x4k4", "bmc", 2, LIM[s]["c"], ["s414_cs_4x4k4"], expect="NEGATIVE", trace=True, reason="control C-B2 (docs/328), trace attribution")
    prev = []
    for s in SIZES:
        lb = LIM[s]["b"]; c4 = s == "4x4k4"
        j(f"s414_s1_{s}", s, f"a1:kl1:{s}", "final", 0, 0, (["s414_cs_4x4k4"] if c4 else []) + prev, reason="theorem S on the KL-1 proof model")
        j(f"s414_b1_{s}", s, f"a1:kl1:{s}", "bmc", 2, lb, (["s414_cb1_4x4k4"] if c4 else []) + [f"s414_s1_{s}"] + prev, reason="B1 (docs/328) on the same model")
        j(f"s414_s2_{s}", s, f"a1:kl2:{s}", "final", 0, 0, (["s414_cs_4x4k4"] if c4 else []) + prev, reason="the start-free identity on the KL-2 proof model")
        j(f"s414_b2_{s}", s, f"a1:kl2:{s}", "bmc", 2, lb, (["s414_cb2_4x4k4"] if c4 else []) + [f"s414_s2_{s}"] + prev, reason="B2 (docs/328) on the same model")
        prev = prev + [p["name"] for p in P if p["allocation"] == ALLOC_OF[s]]
    names = [p["name"] for p in P]; assert len(set(names)) == len(names)
    for a in CAPS:
        mine = [p for p in P if p["allocation"] == a]
        assert sum(p["limit"] for p in mine) <= CAPS[a] and max(p["limit"] for p in mine) <= PER_JOB[a] and len({p["model"] for p in mine}) + USED_BEFORE[a] <= ELAB_CAPS[a], a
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
        if json.loads(g("show", "HEAD:results/pe2_s4/plan_formal_s414a1.json"))["checks"] != json.loads(json.dumps(pland())): f.append("the A1 plan in HEAD is not the plan of this runner")
    except Exception:
        f.append("results/pe2_s4/plan_formal_s414a1.json is not committed")
    if not g("log", "--format=%H", "-1", "--", PREREG).strip(): f.append(f"the preregistration {PREREG} is not committed")
    dirty = g("status", "--porcelain", "--", "tools", "formal", "pe2", PREREG, "results/pe2_s4/plan_formal_s414a1.json").strip()
    if dirty: f.append(f"uncommitted runner, harness, engine or preregistration changes: {dirty[:300]}")
    ok, bad = released(alloc)
    if not ok: f.append(f"{alloc} NOT RELEASED: smaller-size checks without their required class: {bad}")
    try: V.snapshot()
    except Exception as e: f.append(f"pinned snapshot: {e}")
    return f + [f"source missing: {x}" for x in SRCD if not os.path.exists(os.path.join(ROOT, x))]


def rund(alloc):
    PD = pland(); mine = [p for p in PD if p["allocation"] == alloc]
    b = X.Batch(T.STAGE, T.LEDGER, ALLOCD); started = set(b.started())
    P = [p for p in mine if p["name"] not in started]; want = sum(p["limit"] for p in P)
    left = round(ALLOCD[alloc]["total"] - b.used(alloc), 1)
    if not P: print(alloc, "nothing left to start"); return {}
    if left < want or b.used(alloc) != 0:
        print(f"{alloc}: STOP before starting: pending {want} s vs balance {left} s (used {b.used(alloc)} s)"); return {}
    print(f"{alloc}: pending {want} s <= balance {left} s")
    built = {}
    def model(m):
        if m not in built: built[m] = build_final(m)
        return built[m]
    def pre_static():
        return S4.C.pre_tools() + pre_committedd(alloc)
    def job(p):
        def execute(ctx):
            try: m = model(p["model"])
            except Exception as e: return "ERROR", 0.0, dict(detail=f"model {p['model']}: BUILD FAILED: {type(e).__name__}: {e}"[-700:])
            rep = m["report"]; summ = {k: rep.get(k) for k in ("findings", "registers", "register_bits_unmatched", "output_bits_unmatched", "start_leak", "free_in_compared", "delta_seen",
                                                               "merged_registers", "owned_flipflops", "unowned_flipflop_bits", "x_constants", "z_constants", "model_sha256", "wall_s", "yosys_wall_s")}
            summ["report"] = os.path.relpath(os.path.join(BUILDD, "models", p["model"].replace(":", "_"), "report.json"), ROOT)
            if m["findings"] or (p["mode"] == "final" and rep.get("findings")):        # review R-23 N-4: a solver check is gated on its model's findings only
                return "ERROR", 0.0, dict(summ, detail=f"model or comparison findings: {(m['findings'] + rep.get('findings', []))[:4]}"[-700:])
            if p["mode"] == "final":
                if rep["free_in_compared"]: return "ERROR", 0.0, dict(summ, detail=f"free cones compared: {rep['free_in_compared'][:4]}")
                if p.get("expect") == "NEGATIVE":
                    if s_ok(rep): return "PASS", 0.0, dict(summ, detail="control not detected")
                    return ("FAIL" if cs_ok(rep) else "ERROR"), 0.0, dict(summ, detail="" if cs_ok(rep) else "control: the report is not exactly the injected deltas")
                return ("PASS" if s_ok(rep) else "FAIL"), 0.0, dict(summ, detail="" if s_ok(rep) else "UNMATCHED or leaking cones on the proof model")
            man = V.manifest(T.STAGE, "formal__" + p["name"], [os.path.join(ROOT, x) for x in SRCD], dict({k: v for k, v in p.items() if k != "name"}, model_sha256=m["sha"], cuts=[], defines=m["defines"]), f"python3 tools/pe2_s414_a1.py run {alloc}", out=os.path.join(T.RES, "manifests"))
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
                if not S411.bound_ctrl_ok("b:" + p["model"].split(":", 1)[1], d["asserts_failed"]): stt = "ERROR"; d["tail"] = f"control: unexpected assertions failed: {d['asserts_failed'][:6]}"
                elif p.get("trace"):
                    ok, why = S410.attribution(vcd); d["attribution"] = why
                    if not ok: stt = "ERROR"; d["tail"] = f"control: failure not attributed to the injected illegal acceptance: {why}"
            return stt, cost, dict(summ, manifest=man["name"], model_sha256=m["sha"], config_label=m["label"], config_hash=m["hash"], elaborated=m["el"], defines=m["defines"], size=m["size"], mode=p["mode"], depth=p["depth"],
                                   paired_bits=m["paired_bits"], detail=str(d.get("tail") or d.get("asserts_failed") or ""), **{k: d[k] for k in ("command", "asserts_failed", "solver_log", "solver_log_sha256", "last_step", "trace", "attribution") if k in d})
        return dict(name=p["name"], allocation=p["allocation"], limit=p["limit"], kind="structural" if p["mode"] == "final" else "formal", expect=p.get("expect", "PASS"), essential=True,
                    needs=p["needs"], execute=execute, info=dict(model=p["model"], mode=p["mode"], depth=p["depth"]))
    out = b.run([job(p) for p in P], checks=[pre_static])
    print(json.dumps(b.accounting()[alloc]))
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["plan"]:
        os.makedirs(T.RES, exist_ok=True); P = pland()
        json.dump(dict(stage=STAGE, release="docs/340", preregistration="docs/341", policy=X.POLICY, caps=CAPS, elaboration_caps=ELAB_CAPS, used_before=USED_BEFORE, per_job=PER_JOB,
                       allocations=ALLOCD, outputs=kl_outputs(), excluded=sorted(EXCLUDED), boundary=sorted(BOUNDARY), checks=P), open(PLAND, "w"), indent=1)
        print(len(P), {x: sum(p["limit"] for p in P if p["allocation"] == x) for x in CAPS})
    elif len(a) == 2 and a[0] == "run" and a[1] in CAPS:
        rund(a[1])
    else:
        sys.exit(__doc__)
