"""The configuration is the one source of hardware parameters: schema, generated definitions, agreement of the consumers."""
import glob, json, os, re, tempfile

import pytest
import yaml

from conftest import ROOT
import gen_params as GP

CONFIGS = sorted(p for p in glob.glob(os.path.join(ROOT, "config", "*.yaml")) if not p.endswith("schema.yaml"))


def test_four_configurations_are_valid():
    names = {GP.load(p)["name"] for p in CONFIGS}
    assert {"baseline", "baseline_target", "dev", "pe"} <= names


@pytest.mark.parametrize("path", CONFIGS, ids=[os.path.basename(p) for p in CONFIGS])
def test_generated_definitions_agree(path):
    d = tempfile.mkdtemp()
    cfg = GP.write(path, d)
    g = GP.generics(cfg)
    h = dict(re.findall(r"constexpr int (\w+) = (-?\d+);", open(os.path.join(d, "pe_params.h")).read()))
    sv = dict(re.findall(r"`define PE_(\w+) (-?\d+)", open(os.path.join(d, "pe_params.svh")).read()))
    vc = dict(l.strip()[2:].split("=") for l in open(os.path.join(d, "params.vc")))
    py = {}
    exec(open(os.path.join(d, "pe_params.py")).read(), py)
    for k, v in g.items():
        assert int(h[k]) == int(sv[k]) == int(vc[k]) == py[k] == v, k
    assert json.load(open(os.path.join(d, "config.json")))["rtl"] == cfg["rtl"]
    bench = dict(l.strip()[2:].split("=") for l in open(os.path.join(d, "sv_bench.vc")))
    assert bench["OVL"] == str(cfg["rtl"]["NC"]) and bench["WBK"] == "1" and all(bench[k] == str(v) for k, v in cfg["rtl"].items() if k not in ("NC", "INGORG") + PE13) and "INGORG" not in bench and not set(PE13) & set(bench)


PE13 = ("L0RX", "L0RPOL", "DMAO", "DOISS", "DONL", "DORW", "DOEGQ", "DONO", "DMADQ", "DODQ", "DOCQ",      # PE-1.3 parameters: not parameters of the imported bench
        "L1", "L1NB", "L1DEPTH", "L1MASKG", "L1TP", "L1RLAT", "L1NP", "L1NLR", "L1NLW", "L1RQ", "L1WQ", "L1RB", "L1WF", "L1POL", "L1BND", "L1CV", "L1ORG", "DMAC", "DIDQ", "DIOQ")      # nor are those of PE-1.4 (the L1 memory subsystem)
PE13_DEFAULT = {k: GP.SCHEMA["rtl"][k]["default"] for k in PE13}      # a historical configuration is the subsystem without them


def test_the_rtl_top_has_exactly_the_configured_parameters():
    top = open(os.path.join(ROOT, "rtl", "matrix_subsystem_top.sv")).read()
    head = top[top.index("module matrix_subsystem_top"):top.index("// derived (do not override)")]
    assert set(re.findall(r"parameter (\w+) =", head)) == set(GP.generics(GP.load(CONFIGS[0])))


def test_invalid_configurations_are_refused():
    base = yaml.safe_load(open(os.path.join(ROOT, "config", "baseline.yaml")))
    for change in (dict(R=15), dict(L0WB=24), dict(NP=2), dict(INGQ=16, DMA=0), dict(L0RLAT=3)):
        bad = dict(base, rtl=dict(base["rtl"], **change))
        with pytest.raises(AssertionError):
            GP.validate(bad)
    with pytest.raises(AssertionError):
        GP.validate(dict(base, rtl={k: v for k, v in base["rtl"].items() if k != "F"}))
    assert GP.validate(dict(base, rtl={k: v for k, v in base["rtl"].items() if k != "INGORG"}))["rtl"]["INGORG"] == 0      # optional: absent = the reference organisation
    with pytest.raises(AssertionError):
        GP.validate(dict(base, rtl=dict(base["rtl"], INGORG=1)))                                                          # another organisation needs an ingress buffer
    with pytest.raises(AssertionError):
        GP.validate(dict(base, architecture=dict(l2_capacity=1)))


def test_target_candidates_of_the_brief():
    r, a = GP.load(os.path.join(ROOT, "config", "pe.yaml"))["rtl"], GP.load(os.path.join(ROOT, "config", "pe.yaml"))["architecture"]
    assert (r["R"], r["C"], r["KMAX"], r["NC"], r["F"]) == (64, 64, 128, 2, 4)
    assert r["L0NB"] * r["L0WB"] * r["L0DEPTH"] == 256 * 1024 and r["L0WB"] == 64 and r["L0NB"] in (4, 8) and r["L0TP"] == 1
    assert 2 * r["BW"] == 256 and r["INGQ"] * r["L0WB"] == 1024 and r["INGNI"] * r["L0WB"] <= 256
    assert (r["L0WARB"], r["L0WBND"], r["NCB"], r["CARB"]) == (4, 16, 1, 1)
    assert a["target_clock_ghz"] == 1.5 and a["l1_capacity_bytes"] == 1 << 20


def test_historical_baseline_is_the_source_configuration():
    """config/baseline*.yaml against the run the unchanged aix-arch generator prepares"""
    import suites as SU, workload as WL
    for cid, name in (("fresh_post2__b4x64_d128_q1024_v2_f4_ra0_wa0_i_sh_do", "baseline"), ("t_split_post__b4x64_d192_q1024_v2_f4_ra0_wa0_i_sh_do", "baseline_target")):
        ent = next(e for e in SU.entries("baseline") if e[1] == cid)
        run = SU.prepared_run("baseline", ent, os.path.join(ROOT, "build", "legacy_work", "baseline"))
        hw = dict(R=run["R"], C=run["C"], KMAX=run["KMAX"], F=run["F"], NC=2, **{k: run["feed"].get(k, d) for k, d in WL.HW_DEFAULT.items()})
        assert GP.load(os.path.join(ROOT, "config", name + ".yaml"))["rtl"] == dict(hw, INGORG=0, **PE13_DEFAULT)


def test_the_pe_point_workloads_are_for_exactly_config_pe():
    """the two workloads of suite pe_point name the hardware of config/pe.yaml, parameter for parameter"""
    import suites as SU, workload as WL
    pe = GP.load(os.path.join(ROOT, "config", "pe.yaml"))["rtl"]
    for ent in SU.entries("pe_point"):
        run = SU.prepared_run("pe_point", ent, os.path.join(ROOT, "build", "legacy_work", "pe_point"))
        feed = dict(run["feed"], **ent[4]["hw"])
        assert dict(R=run["R"], C=run["C"], KMAX=run["KMAX"], F=run["F"], NC=2, INGORG=0, **PE13_DEFAULT, **{k: feed.get(k, d) for k, d in WL.HW_DEFAULT.items()}) == pe
        o = run["opts"]
        assert (o["prw"], o["pgc"], o["pdm"], o["pgi"]) == (0, 1, 2, 3) and o["lkpw"] * pe["L0WB"] == 256      # W3 levels; a 256 B/cycle link
