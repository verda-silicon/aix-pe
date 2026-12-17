#!/usr/bin/env python3
"""Storage cleanup of the audited allowlist entries A1 to A5 of docs/147 (owner's authorization: docs/149 item 7).

    python3 tools/storage_cleanup.py check             safety check of every entry, read-only; writes results/storage_cleanup/check.json
    python3 tools/storage_cleanup.py delete A1 [...]   re-checks, then removes the directories of the named entries that pass; appends to results/storage_cleanup/manifest.jsonl

An ENTRY that fails any check is not deleted (no partial deletion of a failed entry). Nothing outside the listed directories is touched; `build/` is never removed as a whole;
symbolic links are never followed (a link inside a tree is removed as a link; a listed path that is itself a link fails the check)."""
import collections, json, os, re, shutil, subprocess, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
B = os.path.join(ROOT, "build"); OUT = os.path.join(ROOT, "results", "storage_cleanup")
PROTECTED = ("pin_pe1_5", "docker_pe1_5", "auto", "pe2_s1", "pe2_s2", "pe2_infra_selftest")
# file kinds that would be evidence (logs of runs, traces, counterexamples, manifests, results, stimuli, workloads); CMake's own bookkeeping files are named explicitly
EVIDENCE_EXT = {".jsonl", ".fst", ".vcd", ".cx", ".ev", ".cyc", ".txn", ".smt2", ".csv", ".yaml", ".yml", ".stim", ".vec", ".dma", ".sched", ".l0img", ".resmap", ".gvu", ".md", ".sv", ".v", ".py", ".out", ".trace", ".yw", ".aiw", ".il", ".ys"}
CMAKE_OK = re.compile(r"(^|/)(CMakeFiles/|CMakeCache\.txt$|cmake_install\.cmake$|Makefile$|compile_commands\.json$|\.cmake/)")
COMPILER_EXT = {".cpp", ".h", ".o", ".d", ".gch", ".a", ".mk", ".cmake", ".make", ".internal", ".dat", ".marks", ".includecache", ".bin", ".stamp", ".check_cache", ".ts", ".rsp", ".c", ".cxx", ".dir"}


# A1 trees WITHHELD from deletion by the final safety check (docs/155): (1) named as the executable in recorded command lines (docs/147 section 2); (2) the kept configuration build/auto/<h>/config.yaml
# no longer generates the tree's parameter set with the present tools/gen_params.py (keys that the present schema does not have, or the generator fails)
CITED = "20ada76fe3 290a650fef 2b72cd753f 2cfb91383c 33498bc09d 45a93337b1 5213ba0dd8 53c88053ef 6827a59f3a 69a5208cf2 734cb85fc4 73cf730434 9fd68bc446 a485e5e374 aab04da1e3 ac47d514e7 c40c4b0097 ca50010485 cf82721765 db0a6dcbfb e28ddf866f f68ec4c3ab fcff2586e1 fe762bfb77".split()
_W = os.path.join(OUT, "a1_withheld.json")
KEEP_A1 = set(CITED) | set(json.load(open(_W))["not_regenerable"] if os.path.exists(_W) else [])
GENERATED_OK = re.compile(r"^(gen/(config\.json|params\.vc|pe_params\.py|pe_params\.svh|pe_params\.h|sv_bench\.vc)|(sv/)?stamp|Makefile)$")       # parameter files written by tools/gen_params.py; the unit tools' own build-command stamp


def entries():
    ls = lambda d: sorted(os.listdir(d)) if os.path.isdir(d) else []
    return {
        "A1": dict(pattern="build/auto_[0-9a-f]{10} exactly, minus the trees withheld by the final safety check (KEEP_A1)", paths=[os.path.join(B, n) for n in ls(B) if re.fullmatch(r"auto_[0-9a-f]{10}", n) and n[5:] not in KEEP_A1],
                   rebuild="tools/pe_run.py tools/gen_params.py CMakeLists.txt", needs_config=True, withheld=sorted(KEEP_A1)),
        "A2": dict(pattern="build/l1_unit/* except stim, stim_v2, mut", paths=[os.path.join(B, "l1_unit", n) for n in ls(os.path.join(B, "l1_unit")) if n not in ("stim", "stim_v2", "mut")], rebuild="tools/l1_unit.py"),
        "A3": dict(pattern="build/dmao_unit/*", paths=[os.path.join(B, "dmao_unit", n) for n in ls(os.path.join(B, "dmao_unit"))], rebuild="tools/dmao_unit.py"),
        "A4": dict(pattern="build/l1_sv/* except work", paths=[os.path.join(B, "l1_sv", n) for n in ls(os.path.join(B, "l1_sv")) if n != "work"], rebuild="tools/l1_sv.py"),
        "A5": dict(pattern="build/own_unit/*, build/ing_unit/*, build/agent_unit/*", paths=[os.path.join(B, u, n) for u in ("own_unit", "ing_unit", "agent_unit") for n in ls(os.path.join(B, u))], rebuild="tools/own_unit.py tools/ingress_unit.py tools/agent_unit.py"),
    }


def scan(path):
    """size (allocated bytes), file count, kinds; never follows a link"""
    r = dict(bytes=0, files=0, links=0, ext=collections.Counter(), evidence=[], unknown=collections.Counter(), newest=0.0)
    def one(p, rel):
        st = os.lstat(p)
        if os.path.islink(p):
            r["links"] += 1; return
        r["bytes"] += st.st_blocks * 512; r["files"] += 1; r["newest"] = max(r["newest"], st.st_mtime)
        ext = os.path.splitext(p)[1].lower(); base = os.path.basename(p); r["ext"][ext or "(none)"] += 1
        if CMAKE_OK.search(rel) or GENERATED_OK.match(rel):
            return
        if ext in EVIDENCE_EXT or (ext == ".log") or (ext == ".json") or (ext == ".txt" and base not in ("link.txt", "CMakeCache.txt")):
            r["evidence"].append(rel)
        elif ext not in COMPILER_EXT and not (ext == "" and (os.access(p, os.X_OK) or st.st_size == 0)) and ext != ".txt":
            r["unknown"][ext or "(none, not executable)"] += 1
    if os.path.islink(path) or not os.path.isdir(path):
        one(path, os.path.basename(path)); return r
    for d, dn, fn in os.walk(path, followlinks=False):
        r["bytes"] += os.lstat(d).st_blocks * 512
        for n in list(dn):
            if os.path.islink(os.path.join(d, n)):
                r["links"] += 1; dn.remove(n)
        for n in fn:
            one(os.path.join(d, n), os.path.relpath(os.path.join(d, n), path))
    return r


def open_paths():
    try:
        o = subprocess.run(["lsof", "-Fn"], capture_output=True, text=True, timeout=120).stdout
    except Exception as e:
        return None, str(e)
    hit = sorted({l[1:] for l in o.splitlines() if l.startswith("n") and l[1:].startswith(B + os.sep)})
    return hit, None


def check():
    E = entries(); opened, err = open_paths(); git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout
    doc = dict(time=time.strftime("%Y-%m-%dT%H:%M:%S"), open_files_under_build=opened, lsof_error=err, head=git("rev-parse", "HEAD").strip(), entries={})
    for k, e in E.items():
        fails = []; dirs = []; tot = dict(bytes=0, files=0, links=0); ext = collections.Counter(); unk = collections.Counter(); ev = []
        for t in e["rebuild"].split():
            if not os.path.exists(os.path.join(ROOT, t)):
                fails.append(f"rebuild tool missing: {t}")
            elif git("status", "--short", "--", t).strip():
                fails.append(f"rebuild tool modified against HEAD: {t}")
        for p in e["paths"]:
            rel = os.path.relpath(p, ROOT); real = os.path.realpath(p)
            if os.path.islink(p):
                fails.append(f"{rel}: is a symbolic link"); continue
            if not real.startswith(B + os.sep) or real != p or rel.split(os.sep)[1] in PROTECTED:
                fails.append(f"{rel}: outside the entry's scope or protected"); continue
            if not os.path.isdir(p):
                fails.append(f"{rel}: not a directory"); continue
            if e.get("needs_config") and not os.path.isfile(os.path.join(B, "auto", os.path.basename(p)[5:], "config.yaml")):
                fails.append(f"{rel}: no build/auto/<h>/config.yaml to rebuild it from")
            if opened and any(o == p or o.startswith(p + os.sep) for o in opened):
                fails.append(f"{rel}: a running process has a file open inside")
            s = scan(p)
            if s["evidence"]:
                ev += [os.path.join(rel, x) for x in s["evidence"]]
            for a in ("bytes", "files", "links"):
                tot[a] += s[a]
            ext.update(s["ext"]); unk.update(s["unknown"])
            dirs.append(dict(path=rel, bytes=s["bytes"], files=s["files"], links=s["links"], newest=time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(s["newest"]))))
        if ev:
            fails.append(f"{len(ev)} file(s) of an evidence kind (log, trace, result, stimulus, source) outside CMake's own bookkeeping")
        if unk:
            fails.append(f"files of unclassified kinds: {dict(unk)}")
        if opened is None:
            fails.append("open-file check could not be made")
        doc["entries"][k] = dict(pattern=e["pattern"], rebuild=e["rebuild"], withheld=e.get("withheld", []), directories=len(dirs), gb=round(tot["bytes"] / 2**30, 2), **tot, ext=dict(ext.most_common()), evidence_files=ev[:200], evidence_count=len(ev), unknown=dict(unk),
                                 verdict="PASS" if not fails else "FAIL", fails=fails[:50], dirs=dirs)
        print(k, doc["entries"][k]["verdict"], len(dirs), "dirs", doc["entries"][k]["gb"], "GiB", "links", tot["links"], fails[:6], flush=True)
    return doc


def free():
    s = os.statvfs(ROOT); return s.f_bavail * s.f_frsize


if __name__ == "__main__":
    a = sys.argv[1:]; os.makedirs(OUT, exist_ok=True)
    if a[:1] == ["check"]:
        json.dump(check(), open(os.path.join(OUT, "check.json"), "w"), indent=1)
    elif a[:1] == ["delete"]:
        doc = check()
        for k in a[1:]:
            e = doc["entries"][k]
            if e["verdict"] != "PASS":
                print(k, "NOT DELETED: failed the safety check"); continue
            f0 = free(); t0 = time.time(); gone = []
            for d in e["dirs"]:
                p = os.path.join(ROOT, d["path"]); assert re.match(r"build/(auto_[0-9a-f]{10}|l1_unit/[^/]+|dmao_unit/[^/]+|l1_sv/[^/]+|(own|ing|agent)_unit/[^/]+)$", d["path"]) and not os.path.islink(p)
                shutil.rmtree(p); gone.append(d)
            rec = dict(entry=k, time=time.strftime("%Y-%m-%dT%H:%M:%S"), pattern=e["pattern"], directories=len(gone), bytes_measured_before=e["bytes"], files=e["files"], free_before=f0, free_after=free(), seconds=round(time.time() - t0, 1), head=doc["head"], deleted=gone)
            open(os.path.join(OUT, "manifest.jsonl"), "a").write(json.dumps(rec, sort_keys=True) + "\n")
            print(k, "deleted", len(gone), "directories;", round(e["bytes"] / 2**30, 2), "GiB measured; free space", round(f0 / 2**30, 2), "->", round(rec["free_after"] / 2**30, 2), "GiB")
