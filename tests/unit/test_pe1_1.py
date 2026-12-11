"""PE-1.1 closures that need no simulator: synthesis parameter handling (the feeder failure), the explicit stimulus stream, the specifications."""
import json, os, re, sys, tempfile

import yaml

from conftest import ROOT

import importlib.util

sys.path.insert(0, os.path.join(ROOT, "synth"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
_spec = importlib.util.spec_from_file_location("synth_run", os.path.join(ROOT, "synth", "run.py"))      # by path: other directories have a run.py too
SR = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(SR)


def test_parameter_defaults_are_replaced_whole():
    src = open(os.path.join(ROOT, "rtl", "matrix", "mx_feed.v")).read()
    assert "parameter AW = (BW < KMAX) ? BW : KMAX," in src                    # the declaration PE-0's rewriting broke
    old = re.sub(r"(parameter\s+(?:int\s+)?(?:\[[^\]]*\]\s*)?AW\s*=\s*)[^,)\s]+", r"\g<1>16", src)      # the rewriting of aix-arch: first token only
    assert "parameter AW = 16 < KMAX) ? BW : KMAX," in old                     # the syntax error of PE-0, reproduced
    new, done = SR.apply_params(src, dict(AW=16, NAW=1, KMAX=16))
    assert "parameter AW = 16," in new and "parameter NAW = 1," in new and "parameter KMAX = 16," in new and done == {"AW", "NAW", "KMAX"}
    t, d = SR.apply_params("module m #(parameter A = B + 1, parameter [3:0] C = {2'b0, 2'b1}, parameter D = f(1, 2)) ();", dict(A=7, C=3, D=9, Z=1))
    assert t == "module m #(parameter A = 7, parameter [3:0] C = 3, parameter D = 9) ();" and d == {"A", "C", "D"}      # Z is not declared: reported, not ignored


def test_every_synthesis_job_names_only_declared_parameters():
    for name, job in SR.JOBS.items():
        assert all(isinstance(k, str) for k in job.get("params", {})), name       # a YAML key such as NO must not have become a boolean
        SR._prepared(job, tempfile.mkdtemp())                                      # raises if a parameter is declared in no source of the job
    assert {"mx_feed_8x8", "mx_feed_8x8_staged", "mx_feed_16x16", "mx_feed_64x64"} <= set(SR.JOBS)


def test_stimulus_stream_is_explicit_and_recorded():
    import fwd_stimulus as FS
    g = FS.SplitMix64(1)
    assert [g.next() for _ in range(3)] == [0x910A2DEC89025CC1, 0xBEEB8DA1658EEC67, 0xF893A2EEFB32555E]      # SplitMix64 reference values for seed 1
    d = tempfile.mkdtemp()
    a, b = FS.generate(d, 300, 1, 8), FS.generate(tempfile.mkdtemp(), 300, 1, 8)
    assert a["stream_sha256"] == b["stream_sha256"] != FS.generate(tempfile.mkdtemp(), 300, 2, 8)["stream_sha256"]
    rec = json.load(open(os.path.join(ROOT, "results", "pe1_1", "stimulus", "tb_fwd_versions.json")))
    assert rec["host"]["stimulus"]["stream_sha256"] == a["stream_sha256"]          # the recorded runs used this stream
    f = rec["findings"]
    assert f["original_differs_between_versions"] and f["corrected_identical_between_versions"] and f["diagnostics_identical_between_versions"]["case_once"] and not f["diagnostics_identical_between_versions"]["lrm"]
    det = open(os.path.join(ROOT, "sim", "sv", "fwd", "tb_fwd_det.sv")).read()
    assert "rnd(" not in det.split("module tb_fwd_det;")[1] and "$random" not in det and "$urandom" not in det      # no side-effecting draw anywhere in the corrected bench


def test_specifications_and_monitors_are_consistent():
    c = yaml.safe_load(open(os.path.join(ROOT, "spec", "memory_contract.yaml")))
    names = re.findall(r'^\s*\{"(\w+)", "([\w-]+)"', open(os.path.join(ROOT, "sim", "include", "protocol_monitor.hpp")).read(), re.M)
    assert len(names) == 18 and all(r.split("-")[0].rstrip("0123456789") in ("RV", "CT", "CP") for _, r in names)
    top = open(os.path.join(ROOT, "rtl", "matrix_subsystem_top.sv")).read()
    assert top.count("`ifdef PE_PROTOCOL_MONITORS") == 2 and "output wire [16*18-1:0] pm_viol" in top
    for f in ("files.f", "files_p4.f"):
        assert "interfaces" not in open(os.path.join(ROOT, "rtl", f)).read()       # monitors are in no hardware file list
    syn = yaml.safe_load(open(os.path.join(ROOT, "synth", "modules.yaml")))["jobs"]
    assert not any("interfaces" in s for j in syn.values() for s in j.get("sources", []))
    assert c["version"] == 1 and len(c["channels"]) == 15
