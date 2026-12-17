#!/usr/bin/env python3
"""Audit of float aggregation in the PE-1.5 report generators (docs/143 item 2, docs/144 section 2). Changes nothing in the repository.

    python3 tools/pe1_5_sum_audit.py <scratch clone of the tag>      -> results/pe1_5_docker/sum_audit.json

Every report generator of the tag's regression is run, in a scratch clone, with the built-in `sum` replaced by one of four aggregation policies; the generated documents are compared
with the committed ones. Policies (applied only where a sum has a float operand; integer sums are exact in every policy):
  naive     left-to-right binary64 additions: what `sum` does in Python <= 3.11 (the interpreter of the documents)
  neumaier  compensated summation, rounded once at the end: what `sum` does in Python >= 3.12
  fsum      math.fsum: the correctly rounded binary64 sum of the binary64 operands
  decimal   the exact sum of the DECIMAL values as recorded (shortest round-trip text of each operand, i.e. the number written in the record), then the nearest binary64
Run as `... --child <policy> <tool> [args]` for one tool."""
import builtins, hashlib, json, math, os, runpy, subprocess, sys
from decimal import Decimal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TOOLS = ["pe1_5f3_report", "pe1_5_assumptions", "pe1_5f2_report", "pe1_5_obligations", "pe1_5f_report", "pe1_5d_report", "pe1_5d1_report", "pe1_5e_report", "pe1_5a_report"]
_sum = builtins.sum; SITES = {}


def _neumaier(v):
    s = 0.0; c = 0.0
    for x in v:
        t = s + x
        c += (s - t) + x if abs(s) >= abs(x) else (x - t) + s
        s = t
    return s + c


def make(policy):
    def psum(it, start=0):
        v = list(it)
        if not any(isinstance(x, float) for x in v) or not all(isinstance(x, (int, float)) for x in v) or isinstance(start, float) and start != 0:
            return _sum(v, start)
        f = sys._getframe(1); site = f"{os.path.basename(f.f_code.co_filename)}:{f.f_lineno}"
        r = dict(naive=lambda: _sum(v, 0.0), neumaier=lambda: _neumaier(v), fsum=lambda: math.fsum(v), decimal=lambda: float(_sum((Decimal(repr(x)) for x in v), Decimal(0))))
        out = {k: g() for k, g in r.items()}; e = SITES.setdefault(site, dict(calls=0, differing=0)); e["calls"] += 1; e["differing"] += len({repr(x) for x in out.values()}) > 1
        return out[policy] + start
    return psum


if __name__ == "__main__":
    if sys.argv[1] == "--child":
        policy, tool = sys.argv[2], sys.argv[3]; builtins.sum = make(policy); sys.argv = [tool] + sys.argv[4:]
        try:
            runpy.run_path(tool, run_name="__main__")
        except SystemExit as e:
            rc = e.code
        sys.stderr.write("SITES " + json.dumps(SITES) + "\n"); sys.exit(rc or 0)
    clone = os.path.abspath(sys.argv[1]); sh = lambda c: subprocess.run(c, cwd=clone, capture_output=True, text=True)
    assert sh(["git", "rev-parse", "HEAD"]).stdout.startswith("be36f63") and not sh(["git", "status", "--porcelain"]).stdout.strip()
    out = dict(python=sys.version.split()[0], clone_revision=sh(["git", "rev-parse", "HEAD"]).stdout.strip(), policies={}, float_sum_sites={})
    for policy in ("naive", "neumaier", "fsum", "decimal"):
        res = {}
        for t in TOOLS:
            r = sh([sys.executable, os.path.join(ROOT, "tools", "pe1_5_sum_audit.py"), "--child", policy, f"tools/{t}.py"])
            for l in r.stderr.splitlines():
                if l.startswith("SITES "):
                    for k, v in json.loads(l[6:]).items():
                        out["float_sum_sites"][k] = v
            res[t] = dict(returncode=r.returncode)
        diff = [l for l in sh(["git", "diff", "-U0", "--", "docs", "spec"]).stdout.splitlines()]
        files = sh(["git", "diff", "--name-only"]).stdout.split(); changed = []
        for f in files:
            a = sh(["git", "show", f"HEAD:{f}"]).stdout.splitlines(); b = open(os.path.join(clone, f)).read().splitlines()
            for i, (x, y) in enumerate(zip(a, b)):
                if x != y:
                    cx, cy = x.split("|"), y.split("|")
                    changed.append(dict(file=f, line=i + 1, cells=[dict(committed=p.strip(), regenerated=q.strip(), row=cx[1].strip() if len(cx) > 1 else "") for p, q in zip(cx, cy) if p != q] if len(cx) == len(cy) else [dict(committed=x[:200], regenerated=y[:200])]))
            if len(a) != len(b):
                changed.append(dict(file=f, line=None, cells=[dict(committed=f"{len(a)} lines", regenerated=f"{len(b)} lines")]))
        out["policies"][policy] = dict(tools=res, files_differing=files, cells_differing=changed)
        sh(["git", "checkout", "-q", "--", "."]); assert not sh(["git", "status", "--porcelain"]).stdout.strip()
    p = os.path.join(ROOT, "results", "pe1_5_docker", "sum_audit.json"); json.dump(out, open(p, "w"), indent=1, sort_keys=True); print(json.dumps({k: v["cells_differing"] for k, v in out["policies"].items()}, indent=1)); print(json.dumps(out["float_sum_sites"]))
