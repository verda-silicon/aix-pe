#!/usr/bin/env python3
"""PE-2 final targeted formal activity (docs/170 item 2, docs/171): structural signatures, second version. Same idea as tools/pe2_pd_struct.py (which is unchanged and remains
the tool of the recorded docs/163 checks), extended for what the read-out / interconnect premise and the refinement checks need:

  named free values   a free-valued cell ($anyseq) that drives a net with a public name is a LEAF named by that net: "whatever this module outputs"
  memories            a read port is a combinational function of the memory's identity and of its address; every write port of a memory met is followed like a state element
  relabelling         leaf and state names may be rewritten by a function (to compare a register with its copy under another name; to treat the bits of a vector alike)
  net roots           roots may be nets selected by name (the inputs a stub module keeps alive)
  leaves of a cone    the named leaves a root bit depends on, without crossing state

No solver. Used on Yosys JSON after `proc; flatten`."""
import hashlib, json, re

H = lambda *x: hashlib.sha256(repr(x).encode()).hexdigest()[:24]
FREE = ("$anyseq", "$anyconst", "$allseq", "$allconst")
PROPS = ("$check", "$assert", "$assume", "$cover", "$live", "$fair")
is_ff = lambda t: t.startswith("$") and ("ff" in t.lower() or "latch" in t.lower()) and not t.startswith("$mem")


def slices(c):
    """for a cell that works bit by bit (a multiplexer, a bitwise gate), the input bits that output bit i depends on; None for every other cell.
    -> function i -> [(port, [bits])], and the parameters that do not describe the width"""
    t = c["type"]; cn = c["connections"]; P = c.get("parameters", {})
    if t == "$mux" and len(cn["A"]) == len(cn["B"]) == len(cn["Y"]):
        return (lambda i: [("A", [cn["A"][i]]), ("B", [cn["B"][i]]), ("S", cn["S"])]), ()
    if t == "$pmux" and len(cn["B"]) == len(cn["A"]) * len(cn["S"]) and len(cn["A"]) == len(cn["Y"]):
        w = len(cn["A"]); return (lambda i: [("A", [cn["A"][i]]), ("B", [cn["B"][k * w + i] for k in range(len(cn["S"]))]), ("S", cn["S"])]), (("S_WIDTH", str(P.get("S_WIDTH"))),)
    if t in ("$and", "$or", "$xor", "$xnor") and len(cn["A"]) == len(cn["B"]) == len(cn["Y"]):
        return (lambda i: [("A", [cn["A"][i]]), ("B", [cn["B"][i]])]), ()
    if t in ("$not", "$pos") and len(cn["A"]) == len(cn["Y"]):
        return (lambda i: [("A", [cn["A"][i]])]), ()
    return None


class Net:
    def __init__(self, mod, relabel=None):
        self.mod = mod; self.rel = relabel or (lambda n: n); self.pub = {}; self.inp = {}; self.drv = {}; self.sig = {}; self.problems = []; self.mems = set(); self.state = set(); self.free_unnamed = set(); self._anon_busy = set()
        for n, w in mod["netnames"].items():
            if w.get("hide_name", 0) or n.startswith("$"):
                continue
            for i, b in enumerate(w["bits"]):
                if isinstance(b, int):
                    nm = n if len(w["bits"]) == 1 else f"{n}[{i}]"
                    if b not in self.pub or nm < self.pub[b]:
                        self.pub[b] = nm
        for n, p in mod["ports"].items():
            if p["direction"] == "input":
                for i, b in enumerate(p["bits"]):
                    if isinstance(b, int):
                        self.inp[b] = (n, i)
        self.memwr = {}
        for cn, c in mod["cells"].items():
            if c["type"].startswith(("$memwr", "$meminit")):
                self.memwr.setdefault(str(c["parameters"].get("MEMID")), []).append(cn)
            for port, d in c.get("port_directions", {}).items():
                if d == "output":
                    for i, b in enumerate(c["connections"][port]):
                        if isinstance(b, int):
                            if b in self.drv:
                                self.problems.append(f"net bit {b} has two drivers")
                            self.drv[b] = (cn, port, i)

    def ins(self, cn):
        c = self.mod["cells"][cn]
        return [(p, c["connections"][p]) for p in sorted(c["connections"]) if c.get("port_directions", {}).get(p) != "output"]

    def leaf(self, b):
        """the leaf signature of a bit, or None if the bit is the output of ordinary combinational logic"""
        if b in self.inp:
            return ("in",) + self.inp[b]
        if b not in self.drv:
            self.problems.append(f"undriven bit {self.pub.get(b, b)}"); return ("undriven", self.pub.get(b, "?"))
        cn, port, idx = self.drv[b]; t = self.mod["cells"][cn]["type"]
        if is_ff(t):
            if b not in self.pub:                                 # a register the front end created (a `$past` delay): identified by what it registers, not by a generated name
                if cn in self._anon_busy:
                    self.problems.append(f"unnamed state element {t} in a feedback loop"); return ("q", "?" + cn)
                self._anon_busy.add(cn); c = self.mod["cells"][cn]
                r = ("delay", H(t, sorted((k, str(v)) for k, v in c.get("parameters", {}).items()), [(p, [self.signature(x) for x in bits]) for p, bits in self.ins(cn)]), idx)
                self._anon_busy.discard(cn); return r
            self.state.add(cn)
            return ("q", self.rel(self.pub[b]))
        if t in FREE:
            if b in self.pub:
                return ("free", self.rel(self.pub[b]))
            self.free_unnamed.add(cn)
        return None

    def signature(self, bit):
        if not isinstance(bit, int):
            return ("c", bit)
        stack = [bit]
        while stack:
            b = stack[-1]
            if b in self.sig:
                stack.pop(); continue
            lf = self.leaf(b)
            if lf is not None:
                self.sig[b] = lf; stack.pop(); continue
            cn, port, idx = self.drv[b]; c = self.mod["cells"][cn]; t = c["type"]; sl = slices(c)
            if sl:                                                # a bitwise cell: output bit i is a function of the input bits of index i (and of the select), whatever the width
                ins_i = sl[0](idx); pend = [x for _, bits in ins_i for x in bits if isinstance(x, int) and x not in self.sig]
                if pend:
                    stack.extend(pend); continue
                self.sig[b] = ("o", H(t, sl[1], [(p, [self.sig[x] if isinstance(x, int) else ("c", x) for x in bits]) for p, bits in ins_i]), port); stack.pop(); continue
            pend = [x for _, bits in self.ins(cn) for x in bits if isinstance(x, int) and x not in self.sig]
            if pend:
                stack.extend(pend); continue
            if t.startswith("$memrd"):
                self.mems.add(str(c["parameters"].get("MEMID")))
            ch = H(t, sorted((k, str(v)) for k, v in c.get("parameters", {}).items()), [(p, [self.sig[x] if isinstance(x, int) else ("c", x) for x in bits]) for p, bits in self.ins(cn)])
            for o, d in c["port_directions"].items():
                if d == "output":
                    for i, x in enumerate(c["connections"][o]):
                        if isinstance(x, int):
                            self.sig[x] = ("o", ch, o, i)
            stack.pop()
        return self.sig[bit]

    def leaves(self, bit):
        """named leaves (inputs, state outputs, named free values, memories) of the combinational cone of one bit"""
        out = set(); seen = set(); st = [bit]
        while st:
            b = st.pop()
            if b in seen or not isinstance(b, int):
                continue
            seen.add(b); lf = self.leaf(b)
            if lf is not None:
                out.add(lf); continue
            cn, port, idx = self.drv[b]; c = self.mod["cells"][cn]; sl = slices(c)
            if c["type"].startswith("$memrd"):
                out.add(("mem", str(c["parameters"].get("MEMID"))))
            st.extend(x for _, bits in (sl[0](idx) if sl else self.ins(cn)) for x in bits)
        return out

    def nets(self, pattern):
        """{name: bits} of the nets whose name matches the regular expression"""
        rx = re.compile(pattern); return {n: w["bits"] for n, w in self.mod["netnames"].items() if rx.search(n)}

    def close(self):
        """follow every state element and memory met so far through all of its inputs, until nothing new appears -> {name: signature}"""
        out = {}; done = set()
        while True:
            todo = [("ff", c) for c in self.state if ("ff", c) not in done] + [("mem", m) for m in self.mems if ("mem", m) not in done]
            if not todo:
                return out
            for kind, x in todo:
                done.add((kind, x))
                if kind == "ff":
                    c = self.mod["cells"][x]; qn = " ".join(self.rel(self.pub.get(b, "?")) for b in c["connections"]["Q"] if isinstance(b, int))
                    s = H(c["type"], sorted((k, str(v)) for k, v in c.get("parameters", {}).items()), [(p, [self.signature(b) for b in bits]) for p, bits in self.ins(x)])
                    if qn in out and out[qn] != s:
                        self.problems.append(f"two different state elements named {qn[:60]}")
                    out[qn] = s
                else:
                    ws = sorted(H(self.mod["cells"][w]["type"], sorted((k, str(v)) for k, v in self.mod["cells"][w].get("parameters", {}).items()), [(p, [self.signature(b) for b in bits]) for p, bits in self.ins(w)]) for w in self.memwr.get(x, []))
                    out["memory " + self.rel(x)] = H(ws)


def closure(mod, root_outputs=(), root_nets=None, property_roots=False, relabel=None):
    N = Net(mod, relabel); roots = {}
    for o in root_outputs:
        if o not in mod["ports"] or mod["ports"][o]["direction"] != "output":
            N.problems.append(f"missing output port {o}")
        else:
            roots["out:" + o] = mod["ports"][o]["bits"]
    for pat in root_nets or []:
        found = N.nets(pat)
        if not found:
            N.problems.append(f"no net matches {pat}")
        roots.update({"net:" + N.rel(k): v for k, v in found.items()})
    nprops = 0
    if property_roots:
        for cn, c in mod["cells"].items():
            if c["type"] in PROPS:
                nprops += 1; roots[f"prop:{nprops}"] = [x for _, bits in N.ins(cn) for x in bits]
    rs = {lab: H([N.signature(b) for b in bits]) for lab, bits in roots.items()}; st = N.close()
    return dict(roots=rs, state=st, state_elements=len(st), free_unnamed=len(N.free_unnamed), properties=nprops, problems=sorted(set(N.problems))), N


def same(a, b):
    d = []
    for part in ("roots", "state"):
        ka, kb = set(a[part]), set(b[part])
        d += [f"{part}: only in the first: {k[:90]}" for k in sorted(ka - kb)[:8]] + [f"{part}: only in the second: {k[:90]}" for k in sorted(kb - ka)[:8]] + [f"{part}: differs: {k[:90]}" for k in sorted(ka & kb) if a[part][k] != b[part][k]][:16]
    d += ["problem (first): " + p for p in a["problems"][:5]] + ["problem (second): " + p for p in b["problems"][:5]]
    return not d, d


def bit_uniform(N, vec_bits, leaf_pattern):
    """vec_bits: the bits of one vector (index order). leaf_pattern: regular expression with ONE group for the bit index of the leaves that are to be treated alike.
    -> (ok, detail): every bit i depends, among the matching leaves, only on leaves of index i; and after replacing the index by `*` all bits have the same signature."""
    rx = re.compile(leaf_pattern); bad = []
    for i, b in enumerate(vec_bits):
        idx = {int(m.group(1)) for lf in N.leaves(b) if lf[0] in ("q", "free") for m in [rx.search(lf[1])] if m}
        if idx != {i}:
            bad.append((i, sorted(idx)[:6]))
    G = Net(N.mod, lambda n: (lambda m: n[:m.start(1)] + "*" + n[m.end(1):] if m else n)(rx.search(n)))
    sigs = [G.signature(b) for b in vec_bits]
    return (not bad and len(set(map(repr, sigs))) == 1), dict(bits=len(vec_bits), bits_depending_on_another_index=bad[:5], distinct_generic_signatures=len(set(map(repr, sigs))), generic_signature=H(sigs[0]) if sigs else None)


def load(path):
    m = json.load(open(path))["modules"]; assert len(m) == 1, "expected one flattened module"
    return next(iter(m.values()))
