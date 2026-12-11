#!/usr/bin/env python3
"""PE-1.2: synthesis and path analysis of the ingress organisations (docs/22_pe1_2_ingress_dse.md).

    python3 synth/ingress.py [--quick]      -> results/pe1_2/synthesis/ingress_synth.json, ingress_synthesis.csv, critical_paths.json

The generic flow of synth/run.py (the same script, the same gate-equivalent weights) on each organisation alone, port of 4 words in and out:
    reduced scale  8-byte words     target scale  64-byte words
    16 slots (the 1 KiB candidate at the target), the native minimal buffer, and for a framed organisation the array that guarantees 16 words
Reported apart: payload storage (bits; flip-flops in this flow whatever a real implementation would use), logic gate equivalents WITHOUT the
payload storage (multiplexers, pointers, counters, per-frame metadata), control flip-flops, NAND2 levels of the longest path, and the longest
path of each class (input to register, register to output, ...) from synth/critpath.py.
Evidence: SYNTHESIZED to generic gates; path composition ANALYTICAL. Not an area, not a timing: no library, no memory macro, no wires.
"""
import csv, json, os, shutil, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import run as SR  # noqa: E402
import critpath as CP  # noqa: E402

OUT = os.path.join(ROOT, "results", "pe1_2", "synthesis")
NI = NO = 4
ORGS = {  # organisation -> (top, sources, parameters besides WB / QW / NI / NO, payload organisation)
    "A": ("l0_ingress", ["rtl/dma/l0_ingress.v"], {}, "one array, 4 writes and 4 reads per cycle at rotating positions: registers, or a 4W4R memory"),
    "B": ("l0_ingress_framed", ["rtl/dma/l0_ingress_framed.v"], {"G": 4}, "4 slot columns; a column takes 1 write and up to 2 reads per cycle: 1W2R memories possible"),
    "C": ("l0_ingress_lanes", ["rtl/dma/l0_ingress_lanes.v"], {"STYLE": 0, "NL": 4}, "4 lanes; a lane takes 1 write and 1 read per cycle: 1W1R memories possible"),
    "D": ("l0_ingress_lanes", ["rtl/dma/l0_ingress_lanes.v"], {"STYLE": 1, "NL": 4}, "4 lanes of shift registers: registers only"),
    "E": ("l0_ingress_framed", ["rtl/dma/l0_ingress_framed.v"], {"G": 2}, "2 slot columns of frames; a column takes up to 2 writes and 2 reads per cycle: registers, or 2W2R memories"),
}
NATIVE = dict(A=4, B=8, C=4, D=8, E=8)
GUAR = dict(B=64, E=32)


def jobs(quick=False):
    out = {}
    for org, (top, src, extra, pay) in ORGS.items():
        sizes = [(16, "nominal_16"), (NATIVE[org], "native_minimal")] + ([(GUAR[org], "guaranteed_16")] if org in GUAR else []) + ([] if quick else [(8, "nominal_8"), (32, "nominal_32")])
        seen = {}
        for q, cls in sizes:
            seen.setdefault(q, []).append(cls)
        for q, cls in seen.items():
            for wb in ((8,) if quick else (8, 64)):
                if wb == 64 and q in (8, 32) and "native_minimal" not in cls and "guaranteed_16" not in cls:
                    continue
                params = dict(WB=wb, QW=q, NI=NI, **extra); params["NO"] = NO
                out[f"ingress_{org}_q{q}_wb{wb}"] = dict(top=top, sources=src, params=params, storage=dict(regfile=q * wb * 8), group=["pe1_2"], organisation=org, slots=q, word_bytes=wb, capacity_class="+".join(cls), payload=pay,
                                                        what=f"ingress organisation {org}: {q} slots of {wb} bytes, 4 words in, 4 words out")
    return out


GROUPS = dict(link_in=("i_count", "cfg_pw"), link_data=("i_data",), reader_take=("o_take",))                 # startpoints: input ports by role (and the registers)
ENDS = dict(link_take=("i_take", "free"), reader_data=("o_data",), reader_count=("o_count", "level"))          # endpoints: output ports by role (and the registers)


def port_depths(job):
    """MEASURED on the mapped netlist of the generic flow (the same script as synth/run.py: synth; abc -g NAND; opt_clean): the longest path, in
    cells, from each group of startpoints to each group of endpoints. `ltp` gives only the maximum over all of them; a buffer's paths
    continue in different neighbours (the link, the DMA and through it the bank arbiters), so they are needed apart."""
    import subprocess, tempfile
    from collections import defaultdict, deque
    tmp = tempfile.mkdtemp()
    reads = "\n".join(f"read_verilog -sv {q}" for q in SR._prepared(job, tmp))
    js = os.path.join(tmp, "g.json")
    r = subprocess.run(["yosys", "-q", "-p", f"{reads}\nhierarchy -top {job['top']}\nproc\nflatten\nsynth -top {job['top']}\nabc -g NAND\nopt_clean\nwrite_json {js}"], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout).strip().splitlines()[-1][:300])
    m = json.load(open(js))["modules"][job["top"]]
    drv, sinks, comb, regq, regd = {}, defaultdict(list), {}, set(), set()
    for n, c in m["cells"].items():
        pd = c["port_directions"]
        if c["type"].startswith(("$_DFF", "$_SDFF", "$_ADFF", "$_ALDFF", "$_DLATCH")):
            for pn, bits in c["connections"].items():
                for b in bits:
                    if isinstance(b, int):
                        (regq if pd[pn] == "output" else regd).add(b) if pn not in ("C", "R", "S", "CLK", "ARST") else None
        else:
            ins = [b for pn, bits in c["connections"].items() if pd[pn] == "input" for b in bits if isinstance(b, int)]
            outs = [b for pn, bits in c["connections"].items() if pd[pn] == "output" for b in bits if isinstance(b, int)]
            comb[n] = (ins, outs)
            for b in outs:
                drv[b] = n
            for b in ins:
                sinks[b].append(n)
    indeg = {n: sum(1 for b in ins if b in drv) for n, (ins, _) in comb.items()}
    order, q = [], deque(n for n, d in indeg.items() if d == 0)
    while q:
        n = q.popleft(); order.append(n)
        for b in comb[n][1]:
            for s_ in sinks[b]:
                indeg[s_] -= 1
                if indeg[s_] == 0:
                    q.append(s_)
    assert len(order) == len(comb), "combinational loop in the mapped netlist"
    ports = m["ports"]
    pbits = lambda names: {b for n in names if n in ports for b in ports[n]["bits"] if isinstance(b, int)}
    starts = {k: pbits(v) for k, v in GROUPS.items()}; starts["registers"] = regq
    ends = {k: pbits(v) for k, v in ENDS.items()}; ends["registers"] = regd
    res = {}
    for sn, sb in starts.items():
        lvl = {b: 0 for b in sb}
        for n in order:
            ins, outs = comb[n]
            d = max((lvl[b] for b in ins if b in lvl), default=None)
            if d is not None:
                for b in outs:
                    lvl[b] = d + 1
        res[sn] = {en: max((lvl[b] for b in eb if b in lvl), default=None) for en, eb in ends.items()}
    return res


def main():
    quick = "--quick" in sys.argv
    os.makedirs(OUT, exist_ok=True)
    CP.OUT = OUT; CP.CACHE = os.path.join(OUT, "operator_depths.json")      # the PE-1.1 results are not touched: a copy of its operator cache is extended here
    if not os.path.exists(CP.CACHE):
        shutil.copy(os.path.join(ROOT, "results", "pe1_1", "operator_depths.json"), CP.CACHE)
    J = jobs(quick)
    SR.JOBS.update(J)
    path = os.path.join(OUT, "ingress_synth.json")
    doc = json.load(open(path)) if os.path.exists(path) else dict(jobs={})
    rows = []
    for n, j in J.items():
        r = doc["jobs"].get(n)
        if not r or "error" in r or "port_depths" not in r:
            r = SR.run(n)
            try:
                a = CP.analyse(j)
                a.pop("_ports", None)
                best = {}
                for p in a["paths"]:
                    if p["path_class"] not in best:
                        best[p["path_class"]] = dict(estimated_depth_nand2=p["estimated_depth_nand2"], startpoint=p["startpoint"], endpoint=p["endpoint"], kind=p["kind"], depth_by_structure=p["depth_by_structure"],
                                                     wide_multiplexers=p["wide_multiplexers"], operators=p["operators"])
                r.update(paths=best, widest_multiplexers=a["widest_multiplexers"], word_level=a["word_level"])
                g = CP.gate_path(j)
                r["gate_path"] = {k: g.get(k) for k in ("depth_nand2", "startpoint", "endpoint", "endpoint_kind")}
            except Exception as e:      # the path analysis is an addition to the synthesis: its failure is recorded, not hidden
                r["paths"] = {}; r["path_error"] = str(e)[:300]
            r["port_depths"] = port_depths(j)
            r["port_depths_max"] = max(v for d in r["port_depths"].values() for v in d.values() if v is not None)
            r.update(organisation=j["organisation"], slots=j["slots"], word_bytes=j["word_bytes"], capacity_class=j["capacity_class"], payload_organisation=j["payload"])
            doc["jobs"][n] = r
            json.dump(doc, open(path, "w"), indent=1)
        pd = lambda a_, b_: (lambda v: "" if v is None else v)(r["port_depths"][a_][b_])
        rows.append(dict(job=n, organisation=r["organisation"], word_bytes=r["word_bytes"], slots=r["slots"], capacity_class=r["capacity_class"], payload_bits=r["slots"] * r["word_bytes"] * 8, nand2=r.get("nand2"), inverters=r.get("inv"),
                         flip_flops=r.get("ff"), control_flip_flops=r.get("ff_logic"), ge_high_without_payload=r.get("ge_high_logic"), ge_low_without_payload=r.get("ge_low_logic"), ge_high_with_payload_as_flip_flops=r.get("ge_high"),
                         depth_nand2=r.get("depth_nand2"), longest_path_start=(r.get("gate_path") or {}).get("startpoint", ""), longest_path_end=(r.get("gate_path") or {}).get("endpoint", ""),
                         depth_register_to_register=pd("registers", "registers"), depth_register_to_reader_data=pd("registers", "reader_data"), depth_register_to_reader_count=pd("registers", "reader_count"),
                         depth_reader_take_to_register=pd("reader_take", "registers"), depth_link_offer_to_link_take=pd("link_in", "link_take"), depth_register_to_link_take=pd("registers", "link_take"),
                         depth_link_offer_to_register=pd("link_in", "registers"), depth_link_data_to_register=pd("link_data", "registers"), depth_reader_take_to_link_take=pd("reader_take", "link_take"),
                         depth_reader_take_to_reader_data=pd("reader_take", "reader_data"), depth_measured_max_of_these=r["port_depths_max"],
                         payload_organisation=r["payload_organisation"], runtime_s=r.get("runtime_s"), evidence="SYNTHESIZED (generic gates)" if "ge_high" in r else f"FAILED: {r.get('error')}"))
        print(n, {k: rows[-1][k] for k in ("ge_high_without_payload", "control_flip_flops", "depth_nand2", "depth_measured_max_of_these", "depth_register_to_register", "depth_register_to_reader_data", "depth_reader_take_to_register", "depth_link_offer_to_link_take", "depth_link_offer_to_register", "depth_link_data_to_register", "depth_reader_take_to_link_take")}, flush=True)
    doc.update(tool=__import__("subprocess").run(["yosys", "-V"], capture_output=True, text=True).stdout.strip(), evidence="SYNTHESIZED (generic gates: no cell library, no memory macro, no wires, no timing); path classes ANALYTICAL composition")
    json.dump(doc, open(path, "w"), indent=1)
    with open(os.path.join(ROOT, "results", "pe1_2", "ingress_synthesis.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n"); w.writeheader(); w.writerows(rows)
    return 1 if any(r["nand2"] is None for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
