#!/usr/bin/env python3
"""One configuration file -> the parameter definitions of every consumer (docs/04_configuration.md).

    python3 tools/gen_params.py <config.yaml> <out dir>     writes pe_params.h (C++), pe_params.svh (SystemVerilog), pe_params.py, params.vc (Verilator -G arguments),
                                                            sv_bench.vc (the same point for the SV bench tb_mxs) and config.json
    python3 tools/gen_params.py --check <config.yaml>...    validate against config/schema.yaml

As a module: load(path) -> validated configuration; generics(cfg) -> {name: value} with the derived widths.
"""
import json, math, os, sys
import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCHEMA = yaml.safe_load(open(os.path.join(ROOT, "config", "schema.yaml")))


D5 = SCHEMA["rtl_pe1_5d"]      # PE-1.5 stage d: optional parameters outside `rtl` (see the schema)


def _log2(x):
    return max(1, math.ceil(math.log2(x)))


def validate(cfg, name="configuration"):
    assert cfg.get("schema") == SCHEMA["schema"], f"{name}: schema {cfg.get('schema')!r}, expected {SCHEMA['schema']!r}"
    rtl = cfg.setdefault("rtl", {})
    for k, s in SCHEMA["rtl"].items():      # optional parameters (added after PE-0): absent = the default, so that the historical files stay as they are
        if "default" in s:
            rtl.setdefault(k, s["default"])
    missing, unknown = sorted(set(SCHEMA["rtl"]) - set(rtl)), sorted(set(rtl) - set(SCHEMA["rtl"]) - set(D5))
    assert not missing and not unknown, f"{name}: rtl parameters missing {missing}, unknown {unknown}"
    for k, s in SCHEMA["rtl"].items():
        v = rtl[k]
        assert isinstance(v, int) and not isinstance(v, bool), f"{name}: {k} must be an integer"
        assert "min" not in s or v >= s["min"], f"{name}: {k} = {v} below {s['min']}"
        assert "max" not in s or v <= s["max"], f"{name}: {k} = {v} above {s['max']}"
        assert "choices" not in s or v in s["choices"], f"{name}: {k} = {v} not in {s['choices']}"
        assert not s.get("even") or v % 2 == 0, f"{name}: {k} must be even"
    for k, s in D5.items():                 # PE-1.5 stage d: optional and NOT filled in (a configuration without them stays as it is); generics() gives the defaults
        if k in rtl:
            v = rtl[k]
            assert isinstance(v, int) and not isinstance(v, bool) and ("min" not in s or v >= s["min"]) and ("max" not in s or v <= s["max"]) and ("choices" not in s or v in s["choices"]), f"{name}: {k} = {v!r} not allowed"
    assert not (rtl.get("L1CFGV") or rtl.get("L1OWN")) or (rtl["L1"] and rtl["L1CV"] == 2), f"{name}: L1CFGV and L1OWN need the L1 with L1CV = 2"
    assert not rtl.get("L1OWN") or (rtl["DMAC"] and rtl["L1NP"] >= 2), f"{name}: L1OWN = 1 needs DMAC = 1 and a second L1 port (the manager)"
    for k, v in (cfg.get("architecture") or {}).items():
        assert k in SCHEMA["architecture"], f"{name}: unknown architecture parameter {k}"
        t = SCHEMA["architecture"][k]["type"]
        assert isinstance(v, {"int": int, "number": (int, float), "str": str}[t]), f"{name}: architecture.{k} must be {t}"
    bwe = rtl["BW"] or max(rtl["KMAX"], rtl["C"])
    assert bwe >= rtl["C"] and rtl["KMAX"] % min(bwe, rtl["KMAX"]) == 0 and rtl["BWR"] <= rtl["PF"] and rtl["PF"] == rtl["BWR"], f"{name}: feeder geometry not supported by the L0 path"
    assert rtl["NP"] == (1 if rtl["TOPO"] == 0 else 2), f"{name}: NP does not match TOPO"
    assert not rtl["INGQ"] or rtl["DMA"], f"{name}: an ingress buffer needs the DMA"
    if rtl["INGORG"]:
        nwl = (rtl["C"] * 4 + rtl["L0WB"] - 1) // rtl["L0WB"]
        g_ = rtl["INGNI"] if rtl["INGORG"] == 1 else max(1, rtl["INGNI"] // 2) if rtl["INGORG"] == 4 else max(rtl["INGNI"], nwl)
        assert rtl["INGQ"] and rtl["INGQ"] % g_ == 0, f"{name}: INGQ must be a multiple of {g_} for this ingress organisation"
        assert rtl["INGORG"] in (2, 3) or nwl <= 2 * g_, f"{name}: a framed ingress presents at most two frames per cycle"
    # PE-1.3: lane counts, port widths, capacities and pointer widths of the lane buffers and of the read-out engine (the modules refuse the same at elaboration)
    pow2 = lambda v: v >= 1 and v & (v - 1) == 0
    nwl = (rtl["C"] * 4 + rtl["L0WB"] - 1) // rtl["L0WB"]
    if rtl["INGORG"] in (2, 3):
        nl = max(rtl["INGNI"], nwl)
        assert pow2(nl), f"{name}: a lane ingress needs a power-of-two lane count, max(INGNI, write lanes) = {nl}"
    assert pow2(rtl["L0NB"]) or not rtl["L0RX"], f"{name}: the extended interconnect needs a power-of-two bank count"
    assert rtl["L0RLAT"] != 4 or rtl["L0RX"], f"{name}: read latency 4 needs L0RX = 1"
    assert not rtl["L0RPOL"] or rtl["L0RX"], f"{name}: L0RPOL needs L0RX = 1"
    assert rtl["L0RPOL"] != 3 or 1 <= rtl["L0RBND"] <= 250, f"{name}: R3 needs a bound of 1 to 250 cycles"
    if rtl["DMAO"]:
        assert rtl["L0RX"], f"{name}: the read-out engine needs L0RX = 1"
        assert rtl["L0NB"] * rtl["L0DEPTH"] <= 65536, f"{name}: the read-out engine's length field covers 65,535 words"
        assert rtl["DONO"] <= (rtl["DONL"] if rtl["DOISS"] == 0 else rtl["DORW"]), f"{name}: the egress port is wider than the response store can present"
        assert rtl["DOISS"] == 1 or rtl["DORW"] % rtl["DONL"] == 0, f"{name}: with ordered issue DORW must be a multiple of the lanes"
        assert not rtl["DOEGQ"] or rtl["DOEGQ"] % rtl["DONO"] == 0, f"{name}: DOEGQ must be a multiple of the egress port"
    # PE-1.4: the L1 memory subsystem (the modules refuse the same at elaboration)
    if rtl["L1"]:
        assert rtl["DMA"] and rtl["INGQ"], f"{name}: the L1 needs the DMA with its ingress buffer"
        assert pow2(rtl["L1DEPTH"]), f"{name}: L1DEPTH must be a power of two"
        assert rtl["L0WB"] % rtl["L1MASKG"] == 0, f"{name}: L1MASKG must divide the word size"
        assert rtl["L1RB"] >= max(rtl["L1NLR"], rtl["INGNI"]) and pow2(rtl["INGNI"]), f"{name}: the reorder store is smaller than the read lanes or the link port"
        assert rtl["L1WF"] >= max(rtl["L1NLW"], rtl["DONO"]), f"{name}: the receive FIFO is smaller than the write lanes or the egress port"
    # PE-1.4 closure (docs/39)
    assert rtl["L1CV"] == 1 or rtl["L1"], f"{name}: L1CV = 2 needs the L1"
    assert not rtl["DMAC"] or (rtl["L1"] and rtl["L1CV"] == 2 and rtl["DMAO"]), f"{name}: DMAC = 1 needs L1 = 1, L1CV = 2 and DMAO = 1"
    assert rtl["DIOQ"] <= rtl["DIDQ"], f"{name}: DIOQ cannot exceed DIDQ"
    if rtl["L1ORG"] & 1:
        assert rtl["L1"] and pow2(rtl["L1NLR"]) and rtl["L1RB"] % rtl["L1NLR"] == 0 and rtl["INGNI"] <= rtl["L1NLR"], f"{name}: L1ORG bit 0 needs L1NLR a power of two, L1RB a multiple of it and INGNI <= L1NLR"
    if rtl["L1ORG"] & 2:
        assert rtl["L1"] and rtl["L1CV"] == 2 and rtl["L1WF"] % rtl["L1NLW"] == 0 and rtl["DONO"] <= rtl["L1NLW"], f"{name}: L1ORG bit 1 needs L1CV = 2, L1WF a multiple of L1NLW and DONO <= L1NLW"
    # parameter safety (plan section 3.3; the modules refuse the same at elaboration)
    assert not rtl["DMAO"] or rtl["DOCQ"] <= 9, f"{name}: the read-out engine's stream position covers at most 9 started descriptors of full length (DOCQ)"
    assert not rtl["L1"] or rtl["L1WQ"] <= 32, f"{name}: the L1 write channel's count of expected words covers at most 32 requests of full length (L1WQ)"
    return cfg


def load(path):
    return validate(yaml.safe_load(open(path)), os.path.basename(path))


def generics(cfg):
    """the parameters of matrix_subsystem_top, with the widths derived as aix-arch tb/p51.py derives them"""
    g = dict(cfg["rtl"])
    for k, s in D5.items():
        g.setdefault(k, s["default"])
    g.update(RW=_log2(g["R"]) + 1, CW=_log2(g["C"]) + 1, KW=_log2(g["KMAX"]) + 1, FW=_log2(g["F"] + 1), TW=10)
    return g


CLOSURE = ("L1CV", "L1ORG", "DMAC", "DIDQ", "DIOQ")      # PE-1.4 closure: parameters of the top that the benches of the earlier contract versions do not have


def bench_generics(cfg):
    """the same hardware point as parameters of the SV bench tb_mxs (OVL = operand contexts, result writeback on)"""
    g = generics(cfg)
    nc = g.pop("NC"); g.pop("TW")
    for k in ("L0RX", "L0RPOL", "DMAO", "DOISS", "DONL", "DORW", "DOEGQ", "DONO", "DMADQ", "DODQ", "DOCQ"):      # PE-1.3: not parameters of the imported bench
        g.pop(k, None)
    for k in [k for k in g if k == "L1" or k.startswith("L1")] + ["DMAC", "DIDQ", "DIOQ", "DOBYP", "SYSA", "SAOPQ", "SARSQ", "SAFW", "SAFR", "SACR", "SACRM"]:      # PE-1.4 and its closure: not parameters of the imported bench
        g.pop(k, None)
    g.pop("INGORG", None)      # the bench instantiates l0_ingress by name; another organisation is given to it as a module of that name (tools/pe_run.py ingress_overlay)
    g.update(OVL=nc, WBK=1)
    return g


def fnv1a(b):
    h = 1469598103934665603
    for c in b:
        h = ((h ^ c) * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return h


def capacity(cfg):
    r = cfg["rtl"]
    return r["L0NB"] * r["L0WB"] * r["L0DEPTH"]


def write(path, out):
    cfg, g = load(path), None
    g = generics(cfg)
    os.makedirs(out, exist_ok=True)
    h = fnv1a(open(path, "rb").read())
    head = f"generated by tools/gen_params.py from {os.path.relpath(os.path.abspath(path), ROOT)}; do not edit"
    with open(os.path.join(out, "pe_params.h"), "w") as f:
        f.write(f"// {head}\n#pragma once\n#include <cstdint>\nnamespace P {{\n" + "".join(f"constexpr int {k} = {v};\n" for k, v in g.items()) +
                f'constexpr const char* CONFIG_NAME = "{cfg["name"]}";\nconstexpr uint64_t CONFIG_HASH = 0x{h:016x}ull;\n}}\n')
    with open(os.path.join(out, "pe_params.svh"), "w") as f:
        f.write(f"// {head}\n`ifndef PE_PARAMS_SVH\n`define PE_PARAMS_SVH\n" + "".join(f"`define PE_{k} {v}\n" for k, v in g.items()) + "`endif\n")
    with open(os.path.join(out, "pe_params.py"), "w") as f:
        f.write(f"# {head}\n" + "".join(f"{k} = {v}\n" for k, v in g.items()) + f"CONFIG_NAME = {cfg['name']!r}\nL0_CAPACITY_BYTES = {capacity(cfg)}\n")
    open(os.path.join(out, "params.vc"), "w").write("".join(f"-G{k}={v}\n" for k, v in g.items()))
    open(os.path.join(out, "sv_bench.vc"), "w").write("".join(f"-G{k}={v}\n" for k, v in bench_generics(cfg).items()))
    json.dump(dict(name=cfg["name"], source=os.path.relpath(os.path.abspath(path), ROOT), hash=f"{h:016x}", rtl=cfg["rtl"], generics=g, architecture=cfg.get("architecture") or {},
                   l0_capacity_bytes=capacity(cfg)), open(os.path.join(out, "config.json"), "w"), indent=1)
    return cfg


if __name__ == "__main__":
    if sys.argv[1] == "--check":
        for p in sys.argv[2:]:
            c = load(p)
            print(f"{p}: ok ({c['name']}: {c['rtl']['R']}x{c['rtl']['C']}, KMAX {c['rtl']['KMAX']}, L0 {c['rtl']['L0NB']} x {c['rtl']['L0WB']} B x {c['rtl']['L0DEPTH']} = {capacity(c) // 1024} KiB)")
    else:
        write(sys.argv[1], sys.argv[2])
