#!/usr/bin/env python3
"""PE-2 Stage 2.1 (docs/149 item 4, docs/153): corrected control-cone evidence check. POST-PROCESSING OF EXISTING ARTIFACTS ONLY: no simulation, no solver, no synthesis,
no Yosys run. It replaces nothing: the recorded `control_cone` result of Stage 2 (NOT ESTABLISHED) stays in results/pe2_s2/ledger.jsonl.

    python3 tools/pe2_s21_cone.py run        the ONE authorized execution -> results/pe2_s21/control_cone.json (refuses to run twice)

Part S (the 4 x 4 selection files saved by the recorded run, build/pe2_s2/cone/): the wire list of the cone read with the two defects corrected.
Part N (the mapped netlists saved by the Stage 2 synthesis runs, 8 x 8 and 16 x 16 at both widths): the transitive fan-in cone of every control output,
through combinational cells AND through flip-flops (data, enable, reset and clock inputs), computed here on the netlist graph, independent of signal names for
its traversal; names are used only to classify what was reached."""
import collections, hashlib, json, os, re, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CTRL = ["ready", "busy", "done", "mode", "out_valid", "out_row", "out_last", "out_tag", "out1_row", "out1_last", "out1_tag", "a_use", "b_use"]       # as preregistered in docs/139 (tools/pe2_s2.py)
DATA = ["acc", "a_sel", "out_data", "out1_data"]                                                                                           # as preregistered in docs/139
DATA_OUT = ["out_data", "out1_data"]
OUT = os.path.join(ROOT, "results", "pe2_s21"); sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()


# ------------------------------------------------------------------ the two corrected readings (defects 1 and 2 of docs/146 section 2)
def wire_names(select_list_text):
    """`select -list` prints `<module>/<object>`. DEFECT 1: the module name of a parameterized, flattened design contains `$` (`$paramod$<hash>\\top`), so a test for `$` on the
    whole line calls every wire non-public. Corrected: the module prefix (everything up to the FIRST `/`) is removed before a name is classified."""
    out = []
    for l in select_list_text.splitlines():
        l = l.strip()
        if l:
            out.append(l.split("/", 1)[1] if "/" in l else l)
    return out


def is_public(name):
    return not name.startswith("$")


def data_named(names, patterns=DATA):
    """DEFECT 2: `@cone w:*p1* w:*p2* ... %u %i` unites only the top two selections. Corrected: a name is data-named if it matches ANY pattern (the union of all of them), and the
    result is the intersection of that union with the cone, computed here. A pattern matches a hierarchical name component: `acc` matches `x.u_cell.acc` and `acc[3]`, not `accept`."""
    rx = re.compile(r"(^|\.)(" + "|".join(re.escape(p) for p in patterns) + r")(\[\d+\])*$")
    return sorted(n for n in names if rx.search(n))


def stat_counts(stat_text):
    g = lambda pat: (lambda m: int(m.group(1)) if m else None)(re.search(pat, stat_text, re.M))
    return dict(wires=g(r"^\s+(\d+) wires$"), public_wires=g(r"^\s+(\d+) public wires$"), cells=g(r"^\s+(\d+) cells$"), cell_types={a: int(n) for n, a in re.findall(r"^\s+(\d+)\s+(\$\w+)\s*$", stat_text, re.M)})


def check_selection(w48, w56, s48, s56):
    """Part S -> record with `pass`"""
    r = {}
    for w, wt, st in ((48, w48, s48), (56, w56, s56)):
        names = wire_names(wt); pub = sorted(n for n in names if is_public(n)); sc = stat_counts(st)
        r[str(w)] = dict(wires=len(names), public_wires=pub, data_named_in_cone=data_named(pub), stat=sc, control_outputs_in_list=sorted(c for c in CTRL if c in pub))
    a, b = r["48"], r["56"]
    crit = dict(S1_public_count_matches_yosys_stat=all(len(x["public_wires"]) == x["stat"]["public_wires"] and x["wires"] == x["stat"]["wires"] for x in (a, b)),
                S2_cone_not_trivial=all(len(x["public_wires"]) > 20 and x["control_outputs_in_list"] == sorted(CTRL) for x in (a, b)),
                S3_no_data_named_signal=not a["data_named_in_cone"] and not b["data_named_in_cone"],
                S4_same_public_signals_at_both_widths=a["public_wires"] == b["public_wires"],
                S5_same_cell_types_at_both_widths=a["stat"]["cell_types"] == b["stat"]["cell_types"] and a["stat"]["cells"] == b["stat"]["cells"] and bool(a["stat"]["cell_types"]))
    return dict(criteria=crit, **{"pass": all(crit.values())}, widths=r)


# ------------------------------------------------------------------ the netlist graph
def load(mod):
    """one module of a Yosys JSON netlist -> (aliases of every net bit, driver inputs of every driven bit, flip-flop Q bits, ports)"""
    alias = collections.defaultdict(list)
    for n, w in mod["netnames"].items():
        for i, b in enumerate(w["bits"]):
            if isinstance(b, int):
                alias[b].append(n if len(w["bits"]) == 1 else f"{n}[{i}]")
    drv = {}; ff = set()
    for c in mod["cells"].values():
        outs = [k for k, d in c.get("port_directions", {}).items() if d == "output"]
        if not outs:
            continue                                               # $scopeinfo and other cells without an output carry no logic
        ins = [b for k, v in c["connections"].items() if k not in outs for b in v if isinstance(b, int)]
        for o in outs:
            for b in c["connections"][o]:
                if isinstance(b, int):
                    if b in drv:
                        raise ValueError(f"net bit {b} has more than one driver")
                    drv[b] = ins
                    if "DFF" in c["type"] or "dff" in c["type"] or c["type"] in ("$ff", "$_FF_", "$adff", "$sdff", "$dffe", "$adffe", "$sdffe", "$dlatch"):
                        ff.add(b)
    return alias, drv, ff, mod["ports"]


def fanin_cone(drv, roots):
    """every net bit from which a root is reachable, through combinational cells and through storage elements (all of a cell's inputs, including clock, enable and reset)"""
    seen = set(); stack = [b for b in roots if isinstance(b, int)]
    while stack:
        b = stack.pop()
        if b in seen:
            continue
        seen.add(b); stack.extend(x for x in drv.get(b, ()) if x not in seen)
    return seen


def cone_record(mod, ctrl=CTRL, data_out=DATA_OUT):
    alias, drv, ff, ports = load(mod); missing = [c for c in ctrl + data_out if c not in ports or ports[c]["direction"] != "output"]
    roots = [b for c in ctrl if c in ports for b in ports[c]["bits"]]; cone = fanin_cone(drv, roots)
    names = lambda bits: sorted({n for b in bits for n in alias.get(b, []) if is_public(n)})
    inbits = {b for p in ports.values() if p["direction"] == "input" for b in p["bits"] if isinstance(b, int)}
    cone_ff = cone & ff; pub = names(cone); dcone = fanin_cone(drv, [b for c in data_out if c in ports for b in ports[c]["bits"]])
    unnamed_ff = sum(1 for b in cone_ff if not any(is_public(n) for n in alias.get(b, [])))
    return dict(missing_ports=missing, control_output_bits=len(roots), cone_bits=len(cone), cone_flipflops=len(cone_ff), cone_flipflops_without_public_name=unnamed_ff, cone_flipflop_names=names(cone_ff),
                cone_inputs=names(cone & inbits), data_named_in_cone=data_named(pub), flipflops_total=len(ff),
                accumulator_flipflops_total=sum(1 for b in ff if data_named(alias.get(b, []), ["acc"])), accumulator_flipflops_in_cone=sum(1 for b in cone_ff if data_named(alias.get(b, []), ["acc"])),
                positive_control_accumulator_flipflops_in_cone_of_data_outputs=sum(1 for b in dcone & ff if data_named(alias.get(b, []), ["acc"])),
                cells_in_cone=sum(1 for b in cone if b in drv))


def check_pair(m48, m56):
    """Part N for one size -> record with `pass`"""
    a, b = cone_record(m48), cone_record(m56)
    crit = dict(N1_all_ports_present=not a["missing_ports"] and not b["missing_ports"],
                N2_cone_not_trivial=min(a["cone_flipflops"], b["cone_flipflops"]) > 20 and min(a["control_output_bits"], b["control_output_bits"]) >= len(CTRL),
                N3_no_accumulator_flipflop_in_cone=a["accumulator_flipflops_in_cone"] == 0 and b["accumulator_flipflops_in_cone"] == 0,
                N4_no_data_named_signal_in_cone=not a["data_named_in_cone"] and not b["data_named_in_cone"],
                N5_traversal_can_find_accumulators=min(a["positive_control_accumulator_flipflops_in_cone_of_data_outputs"], b["positive_control_accumulator_flipflops_in_cone_of_data_outputs"]) > 0
                and a["accumulator_flipflops_total"] > 0 and b["accumulator_flipflops_total"] > a["accumulator_flipflops_total"],
                N6_same_cone_flipflops_at_both_widths=a["cone_flipflop_names"] == b["cone_flipflop_names"] and a["cone_flipflops"] == b["cone_flipflops"] and a["cone_flipflops_without_public_name"] == b["cone_flipflops_without_public_name"],
                N7_same_cone_inputs_at_both_widths=a["cone_inputs"] == b["cone_inputs"])
    return dict(criteria=crit, **{"pass": all(crit.values())}, w48=a, w56=b)


def run():
    os.makedirs(OUT, exist_ok=True); out = os.path.join(OUT, "control_cone.json")
    if os.path.exists(out):
        sys.exit("results/pe2_s21/control_cone.json exists: the one authorized execution has been made")
    t0 = time.time(); B = os.path.join(ROOT, "build", "pe2_s2"); rd = lambda p: open(p).read(); files = {}
    def f(p):
        files[os.path.relpath(p, ROOT)] = sha(p); return p
    S = check_selection(rd(f(os.path.join(B, "cone", "wires_48.txt"))), rd(f(os.path.join(B, "cone", "wires_56.txt"))), rd(f(os.path.join(B, "cone", "cells_48.txt"))), rd(f(os.path.join(B, "cone", "cells_56.txt"))))
    N = {}
    for size in ("eng8", "eng16"):
        mods = [next(iter(json.load(open(f(os.path.join(B, "synth", f"{size}_w{w}", "netlist.json"))))["modules"].values())) for w in (48, 56)]
        N[size] = check_pair(*mods); del mods
        print(size, N[size]["pass"], N[size]["criteria"], flush=True)
    doc = dict(what="PE-2 Stage 2.1 corrected control-cone evidence check (docs/153); post-processing of existing artifacts", time=time.strftime("%Y-%m-%dT%H:%M:%S"), seconds=round(time.time() - t0, 1), inputs_sha256=files,
               control_outputs=CTRL, data_patterns=DATA, part_S_selection_4x4=S, part_N_netlists=N, outcome="ESTABLISHED (within the stated scope)" if S["pass"] and all(n["pass"] for n in N.values()) else "NOT ESTABLISHED")
    json.dump(doc, open(out, "w"), indent=1, sort_keys=True); print("part S", S["pass"], S["criteria"]); print("OUTCOME", doc["outcome"])


if __name__ == "__main__":
    if sys.argv[1:] == ["run"]:
        run()
    else:
        sys.exit(__doc__)
