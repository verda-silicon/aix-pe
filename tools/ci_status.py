#!/usr/bin/env python3
"""Record the result of a CI run in results/pe0/ci_status.json (read by the acceptance table):  python3 tools/ci_status.py [run id]

Needs the GitHub CLI with access to the repository. Without an id: the latest completed run of workflow `ci` on main.
The file names the commit the run was on; a later commit (such as the one that adds this file) has its own run.
"""
import json, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def gh(*a):
    return json.loads(subprocess.run(["gh"] + list(a), cwd=ROOT, capture_output=True, text=True, check=True).stdout)


def main():
    outdir = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else os.path.join("results", "pe0")      # PE-1.1: --out results/pe1_1 (the PE-0 record is not overwritten)
    sys.argv = [x for i, x in enumerate(sys.argv) if x != "--out" and (i == 0 or sys.argv[i - 1] != "--out")]
    rid = sys.argv[1] if len(sys.argv) > 1 else str(next(r for r in gh("run", "list", "--workflow", "ci", "--branch", "main", "--limit", "10", "--json", "databaseId,status") if r["status"] == "completed")["databaseId"])
    r = gh("run", "view", rid, "--json", "databaseId,headSha,conclusion,status,url,createdAt,jobs")
    jobs = [dict(name=j["name"], conclusion=j["conclusion"]) for j in r["jobs"]]
    ran = [j for j in jobs if j["conclusion"] != "skipped"]
    ok = r["conclusion"] == "success" and all(j["conclusion"] == "success" for j in ran)
    out = dict(run_id=r["databaseId"], url=r["url"], commit=r["headSha"], created=r["createdAt"], conclusion=r["conclusion"], success=ok, jobs=jobs,
               summary=f"CI run {r['databaseId']} on commit `{r['headSha'][:12]}`: {r['conclusion']}; {sum(j['conclusion'] == 'success' for j in ran)} of {len(ran)} jobs passed" + (f" ({len(jobs) - len(ran)} manual job skipped)" if len(jobs) != len(ran) else ""))
    json.dump(out, open(os.path.join(ROOT, outdir, "ci_status.json"), "w"), indent=1)
    print(out["summary"])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
