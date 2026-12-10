#!/usr/bin/env python3
"""Import of the validated sources from verda-silicon/aix-arch (docs/01_source_provenance.md).

    python3 tools/migrate.py import <aix-arch checkout> [commit]    copy every file of MAP at that commit, byte for byte; write provenance/manifest.json; build legacy/
    python3 tools/migrate.py check [<aix-arch checkout>]            every imported file still has the recorded SHA-256 (and, with a checkout, equals the blob of the recorded commit)
    python3 tools/migrate.py links                                  rebuild the legacy/ view (symbolic links only)

Nothing is edited on the way: the bytes come from `git show <commit>:<path>`. The harness scripts of aix-arch address files by
their old paths (rtl/mx/..., tb/mx/..., results/phase5_...), so legacy/ holds a view of this repository under the old layout, made
of symbolic links; the scripts are run through that view and need no change. The source repository is only read.
"""
import hashlib, json, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SOURCE_URL = "https://github.com/verda-silicon/aix-arch"
MANIFEST = os.path.join(ROOT, "provenance", "manifest.json")

RTL = {  # source -> (destination, class, what)
    "rtl/mx/mx_cell.v": ("rtl/matrix/mx_cell.v", "validated synthesizable RTL", "matrix compute cell"),
    "rtl/mx/win2f32.v": ("rtl/matrix/win2f32.v", "validated synthesizable RTL", "accumulator window to FP32 conversion"),
    "rtl/mx/mx_engine.v": ("rtl/matrix/mx_engine.v", "validated synthesizable RTL", "phase-4 serialized partitionable matrix engine"),
    "rtl/mx/mx_stream.v": ("rtl/matrix/mx_stream.v", "validated synthesizable RTL", "partitionable streaming matrix engine, operand contexts"),
    "rtl/mx/mx_feed.v": ("rtl/matrix/mx_feed.v", "validated synthesizable RTL", "matrix operand feeder"),
    "rtl/l0/l0_bank.v": ("rtl/memory/l0_bank.v", "simulation-only behavioral model", "one L0 bank: behavioural 1R1W memory (stands for an SRAM macro)"),
    "rtl/l0/l0_banked.v": ("rtl/memory/l0_banked.v", "validated synthesizable RTL", "banked L0 interconnect, read / write arbitration"),
    "rtl/l0/l0_warb.v": ("rtl/memory/l0_warb.v", "validated synthesizable RTL", "per-bank write arbiter with priority levels and wait bound"),
    "rtl/l0/l0_reader.v": ("rtl/memory/l0_reader.v", "validated synthesizable RTL", "L0 reader: beat assembly from bank words"),
    "rtl/l0/l0_wback.v": ("rtl/memory/l0_wback.v", "validated synthesizable RTL", "result writeback into L0"),
    "rtl/l0/l0_dma.v": ("rtl/dma/l0_dma.v", "experimental synthesizable RTL", "DMA write side: transfer descriptors to L0 words"),
    "rtl/l0/l0_ingress.v": ("rtl/dma/l0_ingress.v", "experimental synthesizable RTL", "DMA ingress buffer"),
    "rtl/l0/l0_vsyn.v": ("rtl/vector/l0_vsyn.v", "experimental synthesizable RTL", "synthetic vector-unit memory client (traffic generator, not a vector unit)"),
    "rtl/fwd/drain_fwd.v": ("rtl/epilogue/drain_fwd.v", "validated synthesizable RTL", "result FIFO, fixed epilogue register, forward select"),
    "rtl/sem/sem_engine.v": ("rtl/control/sem_engine.v", "validated synthesizable RTL", "semaphore engine"),
    "rtl/pe/pe_top.v": ("rtl/pe_top.v", "validated synthesizable RTL", "phase-4 minimum PE: mx_engine + drain_fwd + sem_engine + four instruction queues"),
}
BENCH = {f"tb/{d}/{f}": (f"sim/sv/{d}/{f}", "testbench infrastructure", w) for d, f, w in [
    ("mx", "tb_mx.sv", "phase-4 matrix engine bench"), ("mx", "gen.py", "vectors for tb_mx"), ("mx", "tb_mxs.sv", "phase-5 bench of the matrix / L0 subsystem: sequencer, checker, profiler"),
    ("fwd", "tb_fwd.sv", "drain_fwd bench"), ("l0", "tb_l0.sv", "banked L0 bench"), ("l0", "tb_dma.sv", "DMA bench"), ("l0", "tb_vs.sv", "synthetic vector client bench"), ("l0", "tb_wb.sv", "writeback bench"),
    ("pe", "tb_pe.sv", "phase-4 PE bench"), ("pe", "gen.py", "vectors for tb_pe"), ("sem", "tb_sem.sv", "semaphore engine bench"), ("sem", "gen.py", "vectors for tb_sem")]}
HARNESS = {f"tb/{f}": (f"tests/regression/aix_arch/{f}", "testbench infrastructure", "aix-arch regression / experiment harness") for f in
           ["run.py", "regress.py", "p51.py", "p521.py", "p521_report.py", "p521_svg.py", "p522.py", "p522_report.py", "p522_synth.py", "p523.py", "p523_report.py", "p523_synth.py", "p524a.py", "p524a_report.py",
            "p524a_synth.py", "p524b.py", "p524b_report.py", "p524b_synth.py", "p524c.py", "p524c_synth.py", "p524d.py", "p524d_synth.py", "p524e.py", "p524e_report.py", "p524e1.py", "p524e1_synth.py"]}
MODEL = {
    "model/aixv2/__init__.py": ("model/aixv2_init.py", "analytical or cycle-level model", "package marker of the aix-arch models"),
    "model/aixv2/numerics.py": ("model/reference/numerics.py", "analytical or cycle-level model", "bit-accurate numerical reference of the matrix datapath"),
    "model/aixv2/p521_model.py": ("model/cycle/p521_model.py", "analytical or cycle-level model", "operand delivery model"),
    "model/aixv2/p522_model.py": ("model/cycle/p522_model.py", "analytical or cycle-level model", "cycle model of engine, feeder, L0 and its clients"),
    "model/aixv2/l0c.py": ("model/cycle/l0c.py", "analytical or cycle-level model", "L0 layout and schedule generation"),
    "model/aixv2/l0s.py": ("model/cycle/l0s.py", "analytical or cycle-level model", "L0 residency / DMA schedule generation"),
    # the reference models of the phase-4 benches (stimulus and expected values of tb_sem and tb_pe)
    "model/aixv2/sem_model.py": ("model/reference/sem_model.py", "analytical or cycle-level model", "reference model of the semaphore engine (closed-loop stimulus of tb_sem)"),
    "model/aixv2/fsim/__init__.py": ("model/reference/fsim/__init__.py", "analytical or cycle-level model", "functional simulator package (phase 4)"),
    "model/aixv2/fsim/machine.py": ("model/reference/fsim/machine.py", "analytical or cycle-level model", "functional PE machine: macro-instructions, semaphores (expected results of tb_pe)"),
    "model/aixv2/fsim/rvv.py": ("model/reference/fsim/rvv.py", "analytical or cycle-level model", "functional vector semantics used by the machine; no RTL counterpart"),
}
OTHER = {
    "rtl_est/synth.py": ("synth/aix_arch_synth.py", "testbench infrastructure", "the generic Yosys flow of aix-arch (abc -g NAND, gate-equivalent range)"),
    "formal/run.py": ("formal/sem_bmc.py", "testbench infrastructure", "bounded model checking of the semaphore engine"),
    "formal/warb.py": ("formal/warb.py", "testbench infrastructure", "BMC and k-induction of the write arbiter"),
}
HISTORICAL = {  # (commit, source) -> (destination, class, what): an earlier revision of a file, kept only to repeat a record that was made with it
    ("2c20fdeb", "rtl/mx/mx_stream.v"): ("synth/historical/mx_stream_2c20fdeb.v", "historical revision (synthesis comparison only)",
                                         "mx_stream as of aix-arch phase 5.1: the revision the record results/synth.json mx_stream_8x8_nc2 was synthesized from; not simulated, not part of any top"),
}
RESULT_SKIP = ("report.html",)


def sh(*a, cwd=None, text=True):
    return subprocess.run(a, cwd=cwd, capture_output=True, text=text, check=True).stdout


def result_files(src, commit):
    out = {}
    for p in sh("git", "ls-tree", "-r", "--name-only", commit, "results", cwd=src).split("\n"):
        parts = p.split("/")
        keep = (len(parts) == 2 and (parts[1].startswith("p4_") or parts[1] == "synth.json")) or (len(parts) == 3 and parts[1].startswith("phase5_") and parts[2] not in RESULT_SKIP)
        if keep:
            out[p] = ("results/aix_arch/" + "/".join(parts[1:]), "recorded result", "result record of aix-arch, the expected value of the reproduction")
    return out


def table(src=None, commit=None):
    t = {}
    for m in (RTL, BENCH, HARNESS, MODEL, OTHER):
        t.update(m)
    if src:
        t.update(result_files(src, commit))
    return t


LINKS = {  # legacy path -> repository path (directories are linked whole where the old directory maps to one new directory)
    "rtl/mx": "rtl/matrix", "rtl/fwd": "rtl/epilogue", "rtl/sem": "rtl/control", "rtl/pe/pe_top.v": "rtl/pe_top.v",
    "results": "results/aix_arch", "rtl_est/synth.py": "synth/aix_arch_synth.py", "formal/run.py": "formal/sem_bmc.py", "formal/warb.py": "formal/warb.py",
    "model/aixv2/__init__.py": "model/aixv2_init.py",
}


def links():
    L = dict(LINKS)
    # the bench directories are real directories of per-file links: their generators find the root as <their directory>/../.., which
    # through a linked directory would resolve to the directory the link points into
    for s, (d, _, _) in {**RTL, **BENCH, **HARNESS, **MODEL}.items():
        if not any(s == k or s.startswith(k + "/") for k in LINKS):
            L[s] = d
    for s, d in sorted(L.items()):
        p = os.path.join(ROOT, "legacy", s)
        if os.path.islink(os.path.dirname(p)):      # a directory link of an earlier layout of this view
            os.unlink(os.path.dirname(p))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        if os.path.islink(p):
            os.unlink(p)
        os.symlink(os.path.relpath(os.path.join(ROOT, d), os.path.dirname(p)), p)
    return L


def digest(b):
    return hashlib.sha256(b).hexdigest()


def do_import(src, commit="HEAD"):
    commit = sh("git", "rev-parse", commit, cwd=src).strip()
    files = []
    for s, (d, cls, what) in sorted(table(src, commit).items()):
        b = subprocess.run(["git", "show", f"{commit}:{s}"], cwd=src, capture_output=True, check=True).stdout
        p = os.path.join(ROOT, d)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as fh:
            fh.write(b)
        files.append(dict(source=s, path=d, sha256=digest(b), bytes=len(b), **({"class": cls, "what": what} if cls != "recorded result" else {"class": cls})))
    for (c, src_path), (d, cls, what) in sorted(HISTORICAL.items()):
        c = sh("git", "rev-parse", c, cwd=src).strip()
        blob = subprocess.run(["git", "show", f"{c}:{src_path}"], cwd=src, capture_output=True, check=True).stdout
        p = os.path.join(ROOT, d)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as fh:
            fh.write(blob)
        files.append({"source": src_path, "path": d, "sha256": digest(blob), "bytes": len(blob), "class": cls, "what": what, "source_commit": c})
    os.makedirs(os.path.dirname(MANIFEST), exist_ok=True)
    json.dump(dict(source_repository=SOURCE_URL, source_commit=commit, source_commit_date=sh("git", "show", "-s", "--format=%cI", commit, cwd=src).strip(),
                   rule="every file is the blob of the source commit (or of the commit named in its own source_commit), unmodified", files=files), open(MANIFEST, "w"), indent=1)
    links()
    print(f"imported {len(files)} files from {commit}")


def check(src=None):
    m = json.load(open(MANIFEST))
    bad = 0
    for f in m["files"]:
        b = open(os.path.join(ROOT, f["path"]), "rb").read()
        if digest(b) != f["sha256"]:
            bad += 1; print("MODIFIED", f["path"])
        if src:
            o = subprocess.run(["git", "show", f"{f.get('source_commit', m['source_commit'])}:{f['source']}"], cwd=src, capture_output=True, check=True).stdout
            if o != b:
                bad += 1; print("DIFFERS FROM SOURCE", f["path"])
    for s, d in links().items():
        if not os.path.exists(os.path.join(ROOT, "legacy", s)):
            bad += 1; print("BROKEN LINK", s)
    print(f"{len(m['files'])} imported files, source commit {m['source_commit'][:12]}{', compared with the source blobs' if src else ''}: {'all identical' if not bad else str(bad) + ' problems'}")
    return 1 if bad else 0


if __name__ == "__main__":
    c = sys.argv[1] if len(sys.argv) > 1 else "check"
    sys.exit(do_import(*sys.argv[2:4]) if c == "import" else (links() and 0) if c == "links" else check(*sys.argv[2:3]))
