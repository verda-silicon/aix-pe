#!/usr/bin/env python3
"""PE-1.5a: the assumption-guarantee matrix as a checked record (docs/54 section 3.2; row FA6 of docs/52).

    python3 tools/pe1_5a_ag.py [--results results/pe1_5a/pe1_5a.json]      -> results/pe1_5a/ag_matrix.json; exit 1 if a rule is broken

What this script does, and what it does not. It is a TRACEABILITY mechanism:
  T1  every `assume (...)` statement of the files the argument rests on (formal/pe1_5a/ag_matrix.yaml, `files`) is matched by an entry of the matrix;
  T2  every assumption of kind `module` names at least one discharging check, and that check has a result of the class the entry needs;
  T3  a guarantee that is only BOUNDED is carried: the assumption is marked bounded, and so is every claim that needs it;
  T4  the proof order has no cycle: check -> assumption it uses -> discharging check -> ... never returns to its start;
  T5  no check of formal/pe1_5a.py passes a define to the RTL that would switch on a module's own assumptions, except where the matrix lists it.
It does NOT prove that an assumption and its guarantee mean the same thing. That argument is written per assumption in the matrix (`compatibility`:
parameters, temporal meaning, reset domain, identity) and is asserted, where a composed harness exists, at the boundary in that harness.
"""
import importlib.util, json, os, re, sys
import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
R = lambda *p: os.path.join(ROOT, *p)
ORDER = {"INDUCTIVE": 2, "BOUNDED": 1}


def norm(t):
    return re.sub(r"\s+", " ", t).strip()


TAG = "pe1_4-closure"


def stage_text(path):
    """The text stage a's record is about. Stage a was verification only: its RTL is that of the tag. A file of the tag is therefore read AT THE TAG, so that this
    record stays what was reviewed when a later stage edits the file (PE-1.5 stage f.2 added formal statements to rtl/l1/l1_rd.v and rtl/l1/l1_wr.v; they are
    accounted for in that stage's own obligation matrix, docs/82, not here). A file the tag does not have (the harnesses of stage a) is read from the tree."""
    import subprocess
    rel = os.path.relpath(path, ROOT)
    r = subprocess.run(["git", "show", f"{TAG}:{rel}"], cwd=ROOT, capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else open(path).read()


def assumes_in(path):
    """-> the assume statements of a file, each as normalized text from `assume` (or from the start of its statement) to the semicolon"""
    out = []
    for n, line in enumerate(stage_text(path).splitlines(), 1):
        code = line.split("//")[0]
        for m in re.finditer(r"assume\s*\(", code):
            j = code.find(";", m.start())
            out.append((n, norm(code[m.start():j + 1 if j >= 0 else len(code)]), norm(code)))
    return out


def main():
    a = sys.argv[1:]
    res_path = a[a.index("--results") + 1] if "--results" in a else R("results", "pe1_5a", "pe1_5a.json")
    M = yaml.safe_load(open(R("formal", "pe1_5a", "ag_matrix.yaml")))
    results = {}
    if os.path.exists(res_path):
        for r in json.load(open(res_path))["rows"]:
            results[r["name"]] = r["result_class"]
    for name, c in M["cited"].items():
        d = json.load(open(R(c["result"])))
        row = next((r for r in d["rows"] if r["name"] == name), None)
        got = None if row is None else ("INDUCTIVE" if row.get("established") == "inductive" else "BOUNDED" if row.get("established") == "bounded" else str(row.get("established")))
        results[name] = got if (row is not None and row.get("as_planned")) else f"NOT AS PLANNED ({got})"
        c["found"] = results[name]
    errors, notes = [], []
    # ---- T1
    listed = {}
    for e in M["assumptions"]:
        for f in [e["file"]] + e.get("also_in", []):
            for t in e.get("text", []) + e.get("alt_text", []):
                listed.setdefault(f, []).append((norm(t), e["id"]))
    seen = []
    for f in M["files"]:
        for n, stmt, line in assumes_in(R(f)):
            hit = [i for t, i in listed.get(f, []) if stmt in t or t in line or stmt in norm(t)]
            seen.append(dict(file=f, line=n, statement=stmt, entry=hit[0] if hit else None))
            if not hit:
                errors.append(f"T1: {f}:{n}: `{stmt}` is not listed in the matrix")
    # ---- T2, T3
    bounded = set()
    for e in M["assumptions"]:
        if e["kind"] != "module":
            continue
        if not e.get("discharged_by"):
            errors.append(f"T2: {e['id']} has no discharging check"); continue
        best = 0
        for d in e["discharged_by"]:
            got = results.get(d["check"])
            d["found"] = got
            if got is None:
                errors.append(f"T2: {e['id']}: discharging check {d['check']} has no result")
            elif ORDER.get(got, 0) < ORDER[d["class_needed"]]:
                errors.append(f"T2: {e['id']}: {d['check']} is {got}, the entry needs {d['class_needed']}")
            best = max(best, ORDER.get(got or "", 0))
        e["guarantee_class"] = {2: "INDUCTIVE", 1: "BOUNDED", 0: "NONE"}[best]
        if best < 2:
            bounded.add(e["id"])
    for c in M["claims"]:
        cls = [results.get(x) or results.get(next((k for k in results if k.startswith(x)), ""), None) for x in c["rests_on"]]
        c["found"] = dict(zip(c["rests_on"], cls))
        c["bounded_by_assumption"] = sorted(set(c.get("needs", [])) & bounded)
    # ---- T4: the proof order. Edges: check -> assumption (the check's proof uses it) -> discharging check
    uses = {}
    for e in M["assumptions"]:
        if e["kind"] == "module":
            for u in e.get("used_by", []):
                uses.setdefault(u, set()).update(d["check"] for d in e["discharged_by"])
    def cyc(n, path):
        if n in path:
            return path[path.index(n):] + [n]
        for m in sorted(uses.get(n, ())):
            c = cyc(m, path + [n])
            if c:
                return c
        return None
    for n in sorted(uses):
        c = cyc(n, [])
        if c:
            errors.append("T4: a cycle in the proof order: " + " -> ".join(c)); break
    # ---- T5
    spec = importlib.util.spec_from_file_location("pe1_5a", R("formal", "pe1_5a.py")); D = importlib.util.module_from_spec(spec); spec.loader.exec_module(D)
    D.load_checks()
    active = {}
    for c in D.CHECKS:
        for d in c.get("rtl_defines", []):
            active.setdefault(d, []).append(c["name"])
    allowed = {"FORMAL_L1": {"A2"}, "FORMAL_RARB": {"R1"}, "FORMAL": set()}      # FORMAL on the RTL: the link monitor's assertions only (no module of the checked files has an assumption under it but l0_warb, POL = 3)
    for d, names in active.items():
        if d not in allowed:
            errors.append(f"T5: checks {names[:3]} pass the define {d} to the RTL; the matrix does not account for it")
        notes.append(f"define {d} on the RTL: {len(names)} checks ({', '.join(sorted(names)[:6])}{' ...' if len(names) > 6 else ''}); assumptions thereby in force: {sorted(allowed.get(d, [])) or 'none'}")
    out = dict(what="the assumption-guarantee matrix of PE-1.5a, checked by tools/pe1_5a_ag.py (traceability, not proof of semantic compatibility)", rules_broken=errors, notes=notes,
               assume_statements=seen, assumptions=M["assumptions"], boundaries=M["boundaries"], claims=M["claims"], cited=M["cited"], proof_order={k: sorted(v) for k, v in uses.items()})
    os.makedirs(R("results", "pe1_5a"), exist_ok=True)
    json.dump(out, open(R("results", "pe1_5a", "ag_matrix.json"), "w"), indent=1)
    print(f"assume statements found {len(seen)}, unlisted {sum(1 for s in seen if not s['entry'])}; module assumptions {sum(1 for e in M['assumptions'] if e['kind'] == 'module')}, with a bounded guarantee only: {sorted(bounded)}")
    for e in errors:
        print("  BROKEN", e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
