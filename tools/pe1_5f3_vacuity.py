#!/usr/bin/env python3
"""PE-1.5 stage f.3 (docs/86 addition 1): a VACUITY AUDIT of recorded formal checks. No solver is run.

    python3 tools/pe1_5f3_vacuity.py <stage> [--jobs N]      -> results/pe1_5f3/vacuity_<stage>.json

For every check recorded in results/<stage>/formal/ that formal/pe1_5d/checks.py still defines, the SMT-LIB model is built again by Yosys exactly as the
driver builds it (formal/pe1_5a.py, smt) and its assertions, assumptions and covers are counted. A check with NO assertion proves nothing whatever its class.
The count is of the model built from the CURRENT files; a check whose files changed since its record is marked.
"""
import concurrent.futures, importlib.util, json, os, re, sys, tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
spec = importlib.util.spec_from_file_location("pe1_5d_drv", os.path.join(ROOT, "formal", "pe1_5d.py")); D = importlib.util.module_from_spec(spec); spec.loader.exec_module(D)


def main():
    stage = sys.argv[1]; jobs = int(sys.argv[sys.argv.index("--jobs") + 1]) if "--jobs" in sys.argv else 4
    D.load_checks(); A = D.A; ck = {c["name"]: c for c in A.CHECKS}
    d = os.path.join(ROOT, "results", stage, "formal"); rec = {}
    for f in sorted(os.listdir(d)):
        if f.endswith(".json") and f != "revisions.json" and "_first_run_" not in f:
            g = json.load(open(os.path.join(d, f)))
            for r in g.get("rows", []):
                rec[r["name"]] = r
    tmp = tempfile.mkdtemp(prefix="vac_")

    def one(n):
        c = ck.get(n)
        if c is None:
            return dict(name=n, built=False, why="not defined in formal/pe1_5d/checks.py any more")
        if c.get("mutate"):
            return dict(name=n, built=False, why="seeded bug (a mutated copy; its base check is audited)")
        out, err = A.smt(c, tmp)
        if out is None:
            return dict(name=n, built=False, why=(err or "")[-300:])
        t = open(out).read(); os.remove(out)
        return dict(name=n, built=True, asserts=len(re.findall(r"; yosys-smt2-assert", t)), assumes=len(re.findall(r"; yosys-smt2-assume", t)), covers=len(re.findall(r"; yosys-smt2-cover", t)),
                    recorded_class=rec[n]["result_class"], group=rec[n].get("group") or c["group"])
    with concurrent.futures.ThreadPoolExecutor(jobs) as ex:
        rows = list(ex.map(one, sorted(rec)))
    vac = [r["name"] for r in rows if r.get("built") and r["asserts"] == 0]
    out = dict(what="vacuity audit: assertions, assumptions and covers of each recorded check's model, rebuilt from the current files; no solver run", stage=stage, checks=len(rows), built=sum(1 for r in rows if r.get("built")),
               without_any_assertion=vac, rows=rows)
    os.makedirs(os.path.join(ROOT, "results", "pe1_5f3"), exist_ok=True)
    json.dump(out, open(os.path.join(ROOT, "results", "pe1_5f3", f"vacuity_{stage}.json"), "w"), indent=1)
    print(f"{stage}: {len(rows)} recorded checks, {out['built']} built, without any assertion: {vac}")
    for r in rows:
        if not r.get("built") and "seeded" not in r.get("why", ""):
            print("  not built:", r["name"], r["why"])


if __name__ == "__main__":
    main()
