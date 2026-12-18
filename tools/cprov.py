#!/usr/bin/env python3
"""Configuration provenance for PE-2 verification (requirements CP-1 to CP-8 of docs/189; specification docs/201; authorized by docs/203 item 7).

Components (docs/201 section 2):
  C-0  candidate()            the candidate configuration file and the parameter map (tools/cprov_parameter_map.yaml): the candidate value of EVERY declared parameter of a design module
  C-1  resolved_yosys()       the parameter values the tool ELABORATED, read back from the elaborated design (not from what the caller intended)
       resolved_verilator()   the same from the simulator's elaboration (--json-only: no model is built, nothing is simulated)
  C-2  classify()             the source of every resolved value: candidate | default | harness | override
  C-3  consistency()          EQUAL | DIFFERENT BY DECLARATION | DIFFERENT UNDECLARED per parameter; any undeclared difference or unmapped parameter REFUSES the configuration
  C-4  config_hash()          over resolved values with sources, the candidate file's hash and the map's hash
  C-5  label()                CANDIDATE | CANDIDATE-REDUCED(...) | DEFAULT(...) | CUSTOM(...), computed, never written by hand
  C-6  model_binding()        sha256 of the model file a solver read; cache_key() over source hashes, tool hashes and the configuration hash
  C-7  sources_closure()      every file that reaches the elaboration, `include targets as well
  C-8  doc_check()            every result a document cites resolves to a ledger line and carries the label and hash the infrastructure computed

This module runs no solver and no simulation. A project elaboration made through record_pass() is counted (cumulative limit ten: docs/203 item 7 and docs/210 item 2) and every attempt is kept in results/pe2_cprov/attempts.jsonl (the first six, frozen) and attempts_r2.jsonl.
tools/vinfra.py and the recorded stage runners are NOT modified (their hashes are in recorded manifests); new campaigns call this module from new runner files."""
import hashlib, json, os, re, subprocess, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CAND_FILE = "spec/pe1_5/candidate_configuration.yaml"; MAP_FILE = "tools/cprov_parameter_map.yaml"      # docs/201 named spec/pe2/parameter_map.yaml; it is kept out of spec/ because a historical record test requires spec/ to stay byte-identical (docs/208)
VERSION = "cprov-1.3"                 # 1.3 (Stage 3, docs/224 section 8): MAP_FILE_S3 (pmap-1.2) and the explicit CC-1 override note in `how` and in every consistency record; the default map and every earlier behaviour unchanged. 1.0: docs/208 (commit eec92aa). 1.2 (before the campaign of docs/210 item 3): parse_yosys_json() split out of resolved_yosys(), no change of behaviour; the four passes of docs/210 item 2 were made with 1.1. 1.1: docs/210 item 2 and item 10: cumulative pass limit ten; second attempts file; refusal of any pass after a failed one (fail-fast); versioned scope
SCOPE = "PE-2 verification executed AFTER commit eec92aa. Records made before it (every ledger and manifest of results/pe2_s1, pe2_s2, pe2_s21, pe2_pd, pe2_fc, pe2_fr, pe2_t1a and earlier) are PRE-CP: this module does not relabel, rewrite or re-hash them"
MAP_FILE_S3 = "tools/cprov_parameter_map_s3.yaml"                                # pmap-1.2: Stage 3 (CC-1 recorded on RW, CW, KW; mx_stream_r). The default MAP_FILE (pmap-1.1) stays frozen
ATTEMPTS_1 = os.path.join(ROOT, "results", "pe2_cprov", "attempts.jsonl")          # the six passes of docs/208: FROZEN, never appended to again (a record test reads it)
ATTEMPTS = os.path.join(ROOT, "results", "pe2_cprov", "attempts_r2.jsonl")         # the passes authorized by docs/210 item 2
PASS_LIMIT = 10                                                                    # cumulative: six (docs/203 item 7) and four (docs/210 item 2)


class Refused(Exception):
    """a configuration that must not be verified under the label asked for; carries the per-parameter record"""
    def __init__(self, msg, record=None):
        super().__init__(msg); self.record = record


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def H(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


# ---------------------------------------------------------------- C-0
def clog2(x):
    return max(0, (int(x) - 1).bit_length())


def _flat_candidate(path):
    import yaml
    y = yaml.safe_load(open(path)); flat = {}; where = {}
    for sec in ("set_by_the_recorded_run", "not_named_by_the_run_so_at_the_rtl_default", "named_by_the_owner"):
        for k, v in (y.get(sec) or {}).items():
            m = re.match(r"^\s*(-?\d+)", str(v))
            if m and k not in flat:
                flat[k] = int(m.group(1)); where[k] = sec
    return flat, where


def candidate(root=ROOT, cand_file=CAND_FILE, map_file=MAP_FILE):
    """-> dict(values={module: {param: candidate value}}, how={module: {param: text}}, hashes, keys)"""
    import yaml
    cp, mp = os.path.join(root, cand_file), os.path.join(root, map_file)
    flat, where = _flat_candidate(cp); pm = yaml.safe_load(open(mp)); vals = {}; how = {}; over = {}
    env = dict(flat, clog2=clog2, min=min, max=max)
    for mod, ps in pm["modules"].items():
        vals[mod] = {}; how[mod] = {}
        for p, rule in ps.items():
            if "candidate" in rule:
                if rule["candidate"] not in flat:
                    raise Refused(f"{mod}.{p}: candidate key {rule['candidate']} is not in {cand_file}")
                vals[mod][p] = flat[rule["candidate"]]; how[mod][p] = f"candidate key {rule['candidate']} ({where[rule['candidate']]})"
            elif "derive" in rule:
                vals[mod][p] = int(eval(rule["derive"], {"__builtins__": {}}, env)); how[mod][p] = f"derived: {rule['derive']} ({rule.get('cite', '')})"
                if "overrides_candidate_key" in rule:               # CC-1: the override of a literal candidate-file entry is never silent
                    k = rule["overrides_candidate_key"]; how[mod][p] += f"; OVERRIDES the candidate file's literal entry {k} = {flat.get(k)} ({rule.get('clarification', 'no clarification cited')})"; over.setdefault(mod, {})[p] = dict(candidate_key=k, literal=flat.get(k), used=vals[mod][p])
            else:
                vals[mod][p] = int(rule["fixed"]); how[mod][p] = f"fixed by the candidate build: {rule['fixed']} ({rule.get('cite', '')})"
    return dict(values=vals, how=how, candidate_sha256=sha(cp), map_sha256=sha(mp), candidate_file=cand_file, map_file=map_file, map_version=pm.get("version"), map_scope=pm.get("scope"), tool_version=VERSION, overrides=over)


def declared_parameters(source, module):
    """the parameter names and literal defaults of a module, from its declaration in the source text -> {name: default expression text}"""
    t = open(source).read(); m = re.search(r"\bmodule\s+" + re.escape(module) + r"\s*#\s*\(", t)
    if not m:
        return {}
    i = m.end(); depth = 1; j = i
    while depth:
        depth += {"(": 1, ")": -1}.get(t[j], 0); j += 1
    body = re.sub(r"//[^\n]*", "", t[i:j - 1]); out = {}
    for part in re.split(r"\bparameter\b", body)[1:]:
        mm = re.match(r"\s*(?:\[[^\]]*\]\s*)?(\w+)\s*=\s*(.*?)\s*,?\s*$", part.strip(), re.S)
        if mm:
            out[mm.group(1)] = mm.group(2).strip().rstrip(",").strip()
    return out


# ---------------------------------------------------------------- C-1
def _attempt(kind, what, ok, info):
    os.makedirs(os.path.dirname(ATTEMPTS), exist_ok=True)
    open(ATTEMPTS, "a").write(json.dumps(dict(time=time.strftime("%Y-%m-%dT%H:%M:%S"), kind=kind, what=what, ok=ok, **info), sort_keys=True) + "\n")


def _lines(path):
    return [json.loads(l) for l in open(path)] if os.path.exists(path) else []


def passes_used():
    """cumulative over both attempt files; failed passes count"""
    return sum(1 for f in (ATTEMPTS_1, ATTEMPTS) for e in _lines(f) if e["kind"].startswith("project-elaboration"))


def stopped():
    """fail-fast (docs/210 item 2): once a pass of the current authorization has failed or was marked unexpected, no further pass is made by this tool. -> the reason, or None"""
    for e in _lines(ATTEMPTS):
        if e["kind"].startswith("project-elaboration") and not e["ok"]:
            return f"pass {e.get('number')} ({e['what']}) failed"
        if e["kind"] == "unexpected-outcome":
            return f"unexpected outcome recorded for {e['what']}: {e.get('reason', '')}"
    return None


def mark_unexpected(what, reason):
    """an elaboration that ran but whose outcome is not the declared expectation: recorded; every later pass is refused"""
    _attempt("unexpected-outcome", what, False, dict(reason=reason[-500:]))


def resolved_yosys(reads, top, params=None, defines=(), pre=(), work=None, cwd=ROOT):
    """elaborate (read, chparam, hierarchy; no proc, no flatten, no solver) and read back the parameters of every parameterized module instance. `pre`: extra chparam lines exactly as the
    check's own script has them. -> {hdl module name: [ {param: int}, ... one per distinct elaborated variant ]}, script text"""
    work = work or os.path.join(ROOT, "build", "pe2_cprov", "rb_" + H([reads, top, params, list(defines), list(pre)])[:12]); os.makedirs(work, exist_ok=True); js = os.path.join(work, "elab.json")
    par = f"chparam {' '.join(f'-set {a} {b}' for a, b in (params or {}).items())} {top}\n" if params else ""
    script = f"read_verilog -formal -sv {' '.join('-D' + d for d in defines)} {' '.join(reads)}\n" + "".join(l + "\n" for l in pre) + par + f"hierarchy -top {top}\nproc\nwrite_json {js}\n"       # `proc`: the JSON backend refuses a module that still holds processes (found on the engine: attempts 1 to 4 of results/pe2_cprov/attempts.jsonl)
    open(os.path.join(work, "readback.ys"), "w").write(script)
    r = subprocess.run(["yosys", "-q", "-s", os.path.join(work, "readback.ys")], capture_output=True, text=True, cwd=cwd)
    if r.returncode:
        raise RuntimeError("yosys read-back failed: " + (r.stdout + r.stderr)[-800:])
    return parse_yosys_json(js), script


def parse_yosys_json(js):
    """the parameters of every parameterized module of a Yosys JSON written BEFORE `flatten` (after `hierarchy; proc` or `prep`): -> {hdl module name: [ {param: int}, ... one per elaborated variant ]}.
    Used by resolved_yosys() and by a campaign runner that writes this JSON inside the script of the check itself, so that the read-back is of the very elaboration the check uses"""
    out = {}
    for name, m in json.load(open(js))["modules"].items():
        pv = m.get("parameter_default_values")
        if pv is None:
            continue
        hdl = m.get("attributes", {}).get("hdlname", name).split(" ")[-1].lstrip("\\")
        vals = {}
        for k, v in pv.items():
            vals[k] = int(v, 2) if isinstance(v, str) and re.fullmatch(r"[01]+", v) else v
        out.setdefault(hdl, [])
        if vals not in out[hdl]:
            out[hdl].append(vals)
    return out


def resolved_verilator(cmd_args, cwd, out_json):
    """the simulator's elaboration only (--json-only): -> {original module name: [ {param: int} ]} (module parameters and local parameters), command"""
    cmd = ["verilator", "--json-only", "--json-only-output", out_json] + list(cmd_args)
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if r.returncode or not os.path.exists(out_json):
        raise RuntimeError("verilator elaboration failed: " + (r.stdout + r.stderr)[-800:])
    return parse_verilator_tree(out_json), " ".join(cmd)


def parse_verilator_tree(out_json, gparam_only=False):
    """read an EXISTING elaboration tree (no tool is run). gparam_only: the module's declared parameters, without its local parameters"""
    tree = json.load(open(out_json)); out = {}

    def const(v):
        mm = re.match(r"^(?:\d+)?'s?h([0-9a-fA-F_]+)$", v or "")
        return int(mm.group(1).replace("_", ""), 16) if mm else v

    def walk(x):
        if isinstance(x, dict):
            if x.get("type") == "MODULE":
                vals = {}
                for s in x.get("stmtsp", []) or []:
                    if isinstance(s, dict) and s.get("type") == "VAR" and (s.get("isGParam") or (s.get("isParam") and not gparam_only)):
                        vp = s.get("valuep") or []
                        if vp and vp[0].get("type") == "CONST":
                            vals[s["name"]] = const(vp[0].get("name"))
                if vals:
                    out.setdefault(x.get("origName", x.get("name")), [])
                    if vals not in out[x.get("origName", x.get("name"))]:
                        out[x.get("origName", x.get("name"))].append(vals)
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(tree)
    return out


def record_pass(kind, what, fn):
    """one counted elaboration-only pass of a project design; refused beyond the limit; every attempt (also a failed one) is kept"""
    n = passes_used(); why = stopped()
    if why:
        _attempt("refused-after-failure", what, False, dict(used=n, reason=why)); raise Refused(f"stopped: {why}; no further pass without a new authorization")
    if n >= PASS_LIMIT:
        _attempt("refused-over-limit", what, False, dict(used=n)); raise Refused(f"elaboration-pass limit {PASS_LIMIT} reached")
    try:
        res = fn()
    except Exception as e:
        _attempt("project-elaboration-" + kind, what, False, dict(error=f"{type(e).__name__}: {e}"[-600:], number=n + 1)); raise
    _attempt("project-elaboration-" + kind, what, True, dict(number=n + 1)); return res


# ---------------------------------------------------------------- C-2, C-3, C-4, C-5
def classify(module, resolved, intent, declared, cand):
    """intent: {param: (source, note)} for what the plan SET, source in candidate | override | harness. A value the plan did not set is `default`. -> {param: dict(value, source, note)}"""
    out = {}
    for p, v in sorted(resolved.items()):
        if p in intent:
            src, note = intent[p]
            if src == "candidate" and cand["values"].get(module, {}).get(p) != v:
                src, note = "override", f"plan claimed candidate, elaborated {v}, candidate {cand['values'].get(module, {}).get(p)}"
        else:
            d = declared.get(p, ""); src = "default"; note = f"module default `{d}`" + ("" if re.fullmatch(r"-?\d+", d) and int(d) == v else " (an expression, or not the literal: resolved by the elaborator)")
        out[p] = dict(value=v, source=src, note=note)
    return out


def consistency(module, resolved, intent, declared, cand, declared_differences=None, expect_candidate_sha=None):
    """-> record dict(module, parameters {p: dict(value, candidate, status, source, note)}, refused: [reasons]); raises Refused if any reason"""
    dd = declared_differences or {}; cl = classify(module, resolved, intent, declared, cand); cv = cand["values"].get(module); rec = {}; why = []
    if cv is None:
        why.append(f"module {module} is not in the parameter map"); cv = {}
    for p in sorted(set(declared) | set(resolved)):
        if p not in resolved:
            why.append(f"{module}.{p}: declared in the source, not read back"); continue
        if p not in cv:
            why.append(f"{module}.{p}: UNMAPPED (no entry in {cand['map_file']})"); rec[p] = dict(cl[p], candidate=None, status="UNMAPPED"); continue
        v = resolved[p]; c = cv[p]
        st = "EQUAL" if v == c else "DIFFERENT BY DECLARATION" if p in dd else "DIFFERENT UNDECLARED"
        rec[p] = dict(cl[p], candidate=c, candidate_from=cand["how"][module][p], status=st, **({"declared_reason": dd[p]} if st == "DIFFERENT BY DECLARATION" else {}))
        if st == "DIFFERENT UNDECLARED":
            why.append(f"{module}.{p}: elaborated {v} ({cl[p]['source']}: {cl[p]['note']}), candidate {c} ({cand['how'][module][p]}): UNDECLARED DIFFERENCE")
    for p in dd:
        if p in rec and rec[p]["status"] == "EQUAL":
            rec[p]["declared_but_equal"] = True
    if expect_candidate_sha and expect_candidate_sha != cand["candidate_sha256"]:
        why.append(f"candidate file hash {cand['candidate_sha256'][:12]} differs from the preregistered {expect_candidate_sha[:12]}")
    out = dict(module=module, parameters=rec, refused=why, candidate_sha256=cand["candidate_sha256"], map_sha256=cand["map_sha256"], tool_version=VERSION, map_version=cand.get("map_version"), **({"candidate_file_overrides": cand["overrides"][module]} if cand.get("overrides", {}).get(module) else {}))
    out["config_hash"] = config_hash(out); out["label"] = label(out)
    if why:
        raise Refused("; ".join(why), out)
    return out


def config_hash(rec):
    return H([rec["module"], {p: [r["value"], r["source"]] for p, r in rec["parameters"].items()}, rec["candidate_sha256"], rec["map_sha256"]])[:16]


def label(rec):
    ps = rec["parameters"]; diff = sorted(p for p, r in ps.items() if r["status"] != "EQUAL")
    if not diff:
        return "CANDIDATE"
    if all(ps[p]["status"] == "DIFFERENT BY DECLARATION" for p in diff):
        return f"CANDIDATE-REDUCED({', '.join(diff)})"
    nd = sorted(p for p, r in ps.items() if r["source"] != "default")
    if all(ps[p]["source"] == "default" for p in diff):
        return f"DEFAULT({', '.join(nd)})"
    return f"CUSTOM({', '.join(diff)})"


def combine(records):
    """one check may elaborate several configurations (W = 48 and W = 56; concrete and abstraction): -> (hash, label) of the list"""
    hs = sorted({r["config_hash"] for r in records}); ls = sorted({r["label"] for r in records})
    return (hs[0] if len(hs) == 1 else H(hs)[:16]), " + ".join(ls)


# ---------------------------------------------------------------- C-6, C-7
def model_binding(path):
    return dict(model=os.path.relpath(path, ROOT), model_sha256=sha(path), model_bytes=os.path.getsize(path))


def sources_closure(files, incdirs=(), root=ROOT):
    """every file the elaboration reads: the listed files and, recursively, their `include targets (searched beside the including file, in the given directories, and from the root)"""
    seen = []; todo = [os.path.join(root, f) if not os.path.isabs(f) else f for f in files]
    while todo:
        f = os.path.normpath(todo.pop(0))
        if f in seen:
            continue
        seen.append(f)
        for inc in re.findall(r'^\s*`include\s+"([^"]+)"', open(f).read(), re.M):
            for d in [os.path.dirname(f)] + [os.path.join(root, x) for x in incdirs] + [root]:
                if os.path.exists(os.path.join(d, inc)):
                    todo.append(os.path.join(d, inc)); break
            else:
                raise Refused(f"include {inc} of {os.path.relpath(f, root)} not found")
    return sorted(seen)


def cache_key(sources, tools, cfg_hash):
    return H([[sha(s) for s in sorted(sources)], [sha(t) for t in sorted(tools)], cfg_hash])[:16]


# ---------------------------------------------------------------- C-8
def doc_check(text, ledger_lines):
    """rows of the form | `name` | LABEL | `hash` | ... must agree with the ledger's planned line of that name. -> list of findings (empty: passed)"""
    planned = {e["name"]: e for e in ledger_lines if e.get("event") == "planned"}; f = []; rows = 0
    for m in re.finditer(r"^\|\s*`([\w.]+)`\s*\|\s*([^|]+?)\s*\|\s*`([0-9a-fPRE-]+)`\s*\|", text, re.M):
        name, lab, hsh = m.groups(); rows += 1
        if name not in planned:
            f.append(f"{name}: cited but not in the ledger"); continue
        e = planned[name]
        if "config_hash" not in e:
            if not (lab == "PRE-CP" and hsh == "PRE-CP"):
                f.append(f"{name}: recorded before configuration provenance; must be cited as PRE-CP")
            continue
        if e["config_hash"] != hsh or e["config_label"] != lab:
            f.append(f"{name}: document says {lab} / {hsh}, the ledger says {e['config_label']} / {e['config_hash']}")
    if not rows:
        f.append("no result row found")
    return f


if __name__ == "__main__":
    c = candidate(); print(json.dumps(dict(tool_version=VERSION, scope=SCOPE, map_version=c["map_version"], candidate_sha256=c["candidate_sha256"], map_sha256=c["map_sha256"], values=c["values"], passes_used=passes_used()), indent=1))
