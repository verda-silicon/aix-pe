#!/usr/bin/env python3
"""PE-2 proof decomposition, amendment PD-A1 (docs/163): STRUCTURAL IDENTITY of logic cones, independent of generated names and of the order in which a netlist is written.

A Yosys JSON netlist (after `proc; flatten`) is read as a graph. The SIGNATURE of a net bit is defined recursively: a constant; a primary input (port name, index); the output of a
state element (the public name of its output bit); or the output of a combinational cell = hash(cell type, parameters, signatures of all its input bits in port order). The CLOSURE of
a set of root bits is: the signatures of the roots, and, for every state element met, the signature of each of its inputs (data, enable, reset, clock) with its type and parameters,
continued until no new state element appears. Two designs have the same closure exactly when the logic and state that can influence the roots are the same expression graph over
the same inputs and the same named state. No solver; no reliance on cell or wire names that the tool generated."""
import hashlib, json

H = lambda *x: hashlib.sha256(repr(x).encode()).hexdigest()[:24]
STATE = ("ff", "latch")
FREE = ("$anyseq", "$anyconst", "$allseq", "$allconst")
PROPS = ("$check", "$assert", "$assume", "$cover", "$live", "$fair")


def is_state(t):
    return "Q" and (t.startswith("$") and any(s in t.lower() for s in STATE)) or t.startswith("$mem")


class Net:
    def __init__(self, mod):
        self.mod = mod; self.pub = {}; self.inp = {}; self.drv = {}; self.sig = {}; self.problems = []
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
        for cn, c in mod["cells"].items():
            for port, d in c.get("port_directions", {}).items():
                if d == "output":
                    for i, b in enumerate(c["connections"][port]):
                        if isinstance(b, int):
                            if b in self.drv:
                                self.problems.append(f"net bit {b} has two drivers")
                            self.drv[b] = (cn, port, i)

    def cell_inputs(self, cn):
        c = self.mod["cells"][cn]
        return [(p, c["connections"][p]) for p in sorted(c["connections"]) if c.get("port_directions", {}).get(p) != "output"]

    def signature(self, bit, met_state, met_free, met_types):
        """iterative post-order over the combinational DAG"""
        if not isinstance(bit, int):
            return ("c", bit)
        stack = [bit]
        while stack:
            b = stack[-1]
            if b in self.sig:
                stack.pop(); continue
            if b in self.inp:
                self.sig[b] = ("in",) + self.inp[b]; stack.pop(); continue
            if b not in self.drv:
                self.sig[b] = ("undriven", self.pub.get(b, "?")); self.problems.append(f"undriven bit {self.pub.get(b, b)}"); stack.pop(); continue
            cn, port, idx = self.drv[b]; c = self.mod["cells"][cn]; t = c["type"]
            if is_state(t):
                name = self.pub.get(b)
                if name is None:
                    self.problems.append(f"state element {t} output without a public name"); name = "?" + cn
                self.sig[b] = ("q", name); stack.pop(); continue
            pend = [x for _, bits in self.cell_inputs(cn) for x in bits if isinstance(x, int) and x not in self.sig]
            if pend:
                if len(stack) > 4000000:
                    raise RuntimeError("combinational loop or runaway recursion")
                stack.extend(pend); continue
            ch = H(t, sorted(c.get("parameters", {}).items()), [(p, [self.sig[x] if isinstance(x, int) else ("c", x) for x in bits]) for p, bits in self.cell_inputs(cn)])
            for o, d in c["port_directions"].items():
                if d == "output":
                    for i, x in enumerate(c["connections"][o]):
                        if isinstance(x, int):
                            self.sig[x] = ("o", ch, o, i)
            stack.pop()
        # what the cone of this bit contains (walk again, cheaply, over the visited structure)
        seen = set(); st = [bit]
        while st:
            b = st.pop()
            if b in seen or not isinstance(b, int) or b not in self.drv:
                continue
            seen.add(b); cn, port, idx = self.drv[b]; t = self.mod["cells"][cn]["type"]
            if is_state(t):
                met_state.add(cn); continue
            met_types[t] = met_types.get(t, 0); met_types.setdefault("__cells__", set()).add(cn)
            if t in FREE:
                met_free.add(cn)
            st.extend(x for _, bits in self.cell_inputs(cn) for x in bits)
        return self.sig[bit]


def closure(mod, roots=None, root_outputs=None, property_roots=False):
    """roots: {label: [bits]}. root_outputs: names of output ports to add. property_roots: the inputs of every property cell.
    -> dict(roots, state, free_cells, cells, problems)"""
    N = Net(mod); R = dict(roots or {})
    for o in root_outputs or []:
        if o not in mod["ports"] or mod["ports"][o]["direction"] != "output":
            N.problems.append(f"missing output port {o}")
        else:
            R["out:" + o] = mod["ports"][o]["bits"]
    nprops = 0
    if property_roots:
        for cn, c in mod["cells"].items():
            if c["type"] in PROPS:
                nprops += 1; R[f"prop:{nprops}"] = [x for _, bits in N.cell_inputs(cn) for x in bits]
    ms, mf, mt = set(), set(), {}
    out = {lab: H([N.signature(b, ms, mf, mt) for b in bits]) for lab, bits in R.items()}
    state = {}; todo = list(ms); done = set()
    while todo:
        cn = todo.pop()
        if cn in done:
            continue
        done.add(cn); c = mod["cells"][cn]; before = set(ms)
        qn = tuple(N.pub.get(b, "?") for b in c["connections"].get("Q", c["connections"].get("RD_DATA", [])) if isinstance(b, int))
        if c["type"].startswith("$mem"):
            N.problems.append(f"memory cell {c['type']} in the cone: not supported, treated as a difference")
        sig = H(c["type"], sorted(c.get("parameters", {}).items()), [(p, [N.signature(x, ms, mf, mt) for x in bits]) for p, bits in N.cell_inputs(cn)])
        if qn in state:
            N.problems.append(f"two state elements with the same output names {qn[:2]}")
        state[qn] = sig; todo.extend(ms - before)
    cells = mt.pop("__cells__", set())
    return dict(roots=out, state={" ".join(k): v for k, v in state.items()}, state_bits=sum(len(k) for k in state), free_cells=len(mf), comb_cells=len(cells), properties=nprops, problems=sorted(set(N.problems)))


def same(a, b):
    """-> (identical, list of differences)"""
    d = []
    for part in ("roots", "state"):
        ka, kb = set(a[part]), set(b[part])
        d += [f"{part}: only in the first: {k[:80]}" for k in sorted(ka - kb)[:10]] + [f"{part}: only in the second: {k[:80]}" for k in sorted(kb - ka)[:10]]
        d += [f"{part}: differs: {k[:80]}" for k in sorted(ka & kb) if a[part][k] != b[part][k]][:20]
    d += ["problem (first): " + p for p in a["problems"][:5]] + ["problem (second): " + p for p in b["problems"][:5]]
    return not d, d


def load(path):
    m = json.load(open(path))["modules"]; assert len(m) == 1, "expected one flattened module"
    return next(iter(m.values()))
