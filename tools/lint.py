#!/usr/bin/env python3
"""Verilator lint of the RTL tops for every configuration: `make lint`.

matrix_subsystem_top with each config/*.yaml (with and without the simulation probes) and the phase-4 pe_top. The warning classes that the
simulation builds switch off (as aix-arch does) are switched off here too; anything else, and any error, fails.
"""
import glob, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import gen_params as GP  # noqa: E402

OFF = ["-Wno-WIDTH", "-Wno-UNOPTFLAT", "-Wno-UNUSED", "-Wno-CASEINCOMPLETE", "-Wno-MULTIDRIVEN", "-Wno-BLKSEQ", "-Wno-DECLFILENAME", "-Wno-PINCONNECTEMPTY", "-Wno-GENUNNAMED", "-Wno-VARHIDDEN", "-Wno-UNDRIVEN",
       "-Wno-PINMISSING", "-Wno-SYNCASYNCNET", "-Wno-WIDTHEXPAND", "-Wno-WIDTHTRUNC", "-Wno-ASCRANGE", "-Wno-TIMESCALEMOD", "-Wno-EOFNEWLINE", "-Wno-UNSIGNED", "-Wno-CMPCONST", "-Wno-SELRANGE", "-Wno-LATCH"]


def lint(top, files, generics, defines=()):
    # --unroll-count: Verilator 5.020 (CI) unrolls loops of at most 64 iterations by default and rejects non-blocking array writes in longer ones (the 64-row configurations)
    cmd = ["verilator", "--lint-only", "-Wall", "--unroll-count", "4096", "--unroll-stmts", "1000000"] + OFF + list(defines) + [f"-G{k}={v}" for k, v in generics.items()] + ["--top-module", top, "-f", files]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    msgs = [l for l in r.stderr.splitlines() if l.startswith("%")]
    return r.returncode, msgs


def main():
    bad = 0
    for p in sorted(glob.glob(os.path.join(ROOT, "config", "*.yaml"))):
        if p.endswith("schema.yaml"):
            continue
        c = GP.load(p)
        for d, lab in (((), "hardware"), (("-DPE_SIM_PROBES",), "probes"), (("-DPE_SIM_PROBES", "-DPE_PROTOCOL_MONITORS", "rtl/interfaces/rv_monitor.sv", "rtl/interfaces/ct_monitor.sv", "rtl/interfaces/completion_monitor.sv", "rtl/interfaces/out_completion_monitor.sv", "rtl/interfaces/l1_link_monitor.sv"), "monitors"),
                       (("-DPE_SIM_PROBES", "-DPE_PROTOCOL_MONITORS", "-DPE_L1_MODEL", "rtl/interfaces/rv_monitor.sv", "rtl/interfaces/ct_monitor.sv", "rtl/interfaces/completion_monitor.sv", "rtl/interfaces/out_completion_monitor.sv",
                         "rtl/interfaces/l1_link_monitor.sv", "sim/models/l1_model.sv", "sim/models/l1_sys_traffic.sv", "sim/models/l1_rtl_obs.sv", "sim/models/l1_client_open.sv"), "sim")):
            if lab == "sim" and not c["rtl"]["L1"]:      # the simulation glue of the L1 RTL (PE-1.4); without the L1 RTL that build holds the behavioural model, which is not linted
                continue
            rc, msgs = lint("matrix_subsystem_top", "rtl/files.f", GP.generics(c), d)
            print(f"matrix_subsystem_top {c['name']:16s} {lab:8s}: {'clean' if not rc and not msgs else 'FAIL'}")
            bad += bool(rc or msgs)
            for m in msgs[:8]:
                print("   ", m)
    for p in sorted(glob.glob(os.path.join(ROOT, "config", "pe14c_*.yaml"))):      # PE-1.4 closure, package O1: the alternative organisations of the L1 channels (docs/43) on the closed-path configurations
        c = GP.load(p)
        rc, msgs = lint("matrix_subsystem_top", "rtl/files.f", dict(GP.generics(c), L1ORG=3))
        print(f"matrix_subsystem_top {c['name']:16s} L1ORG=3 : {'clean' if not rc and not msgs else 'FAIL'}")
        bad += bool(rc or msgs)
        for m in msgs[:8]:
            print("   ", m)
    for p in sorted(glob.glob(os.path.join(ROOT, "config", "pe14c_*.yaml"))):      # PE-1.5d: validated configuration and region ownership on the closed-path configurations (docs/60)
        c = GP.load(p)
        for extra in (dict(L1CFGV=1), dict(L1CFGV=1, L1OWN=1), dict(L1OWN=1, L1OWNR=2, L1OWNGW=2, DOBYP=1), dict(L1CFGV=1, L1OWN=1, L1OWNPR=1, L1OWNRC=1), dict(L1CFGV=1, L1OWN=1, L1OWNRC=1, SYSA=1, SACRM=2), dict(L1CFGV=1, L1OWN=1, L1OWNRC=1, SYSA=1, SARSRR=1), dict(L1CFGV=1, L1OWN=1, L1OWNRC=1, L1OWNRB=1), dict(L1CFGV=1, L1OWNRB=1)):
            rc, msgs = lint("matrix_subsystem_top", "rtl/files.f", dict(GP.generics(c), **extra))
            print(f"matrix_subsystem_top {c['name']:16s} {' '.join(f'{k}={v}' for k, v in extra.items())}: {'clean' if not rc and not msgs else 'FAIL'}")
            bad += bool(rc or msgs)
            for m in msgs[:8]:
                print("   ", m)
    rc, msgs = lint("pe_top", "rtl/files_p4.f", {})
    print(f"pe_top (phase 4)                          : {'clean' if not rc and not msgs else 'FAIL'}")
    bad += bool(rc or msgs)
    for m in msgs[:8]:
        print("   ", m)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
