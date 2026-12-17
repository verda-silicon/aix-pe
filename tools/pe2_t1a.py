#!/usr/bin/env python3
"""PE-2 T-1A (docs/161 item 5; prerequisites, preregistration and results docs/166): isolated, proxy-library, technology-mapped synthesis and static timing of the accumulator feedback path.
W = 48 against W = 56 at S = 24, the pinned unmodified modules, parameters only. PROXY LIBRARY (ASAP7, predictive): no N4P statement follows from any number here.

    python3 tools/pe2_t1a.py env              record tools, library files and their hashes -> results/pe2_t1a/environment.json (no execution)
    python3 tools/pe2_t1a.py list             the preregistered executions -> results/pe2_t1a/plan.json
    python3 tools/pe2_t1a.py run name [...]   the named executions, each once, ledgered (results/pe2_t1a/ledger.jsonl); every attempt counts

One execution = ONE Yosys mapping (one script, one ABC mapping; no sweep inside) + ONE OpenSTA analysis of the mapped netlist. Budget: 24 executions in all
(6 cell, 6 engine 8 x 8, 6 engine 16 x 16, 6 development / failed / contingency). No placement, no routing, no wire model, no RTL change."""
import hashlib, json, os, re, subprocess, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__)]
import vinfra as V

STAGE = "pe2_t1a"; BUDGET = dict(synth=24); SNAPR = "build/pin_pe1_5/rtl/matrix/"; B = os.path.join(ROOT, "build", STAGE); LIBD = os.path.join(B, "lib"); RES = os.path.join(ROOT, "results", STAGE)
ORFS = "c803ad6d0034267747b28f3bdcf41dca2471da12"                    # The-OpenROAD-Project/OpenROAD-flow-scripts, flow/platforms/asap7/lib/NLDM
LIBS = {"asap7sc7p5t_SIMPLE_RVT_TT_nldm_211120.lib": "fa92e6ab1481810602811b1eea54bc016a341f11fb5188d7512c026599adf038", "asap7sc7p5t_INVBUF_RVT_TT_nldm_220122.lib": "a4ceb32e418e1aac8667e28fbd8e9e46baf520180be4db075598a4d7c681a56e",
        "asap7sc7p5t_AO_RVT_TT_nldm_211120.lib": "b1ece108c0a2acd8d01c05cee6daee2834425037b1d9aad625d6f1dd640f1940", "asap7sc7p5t_OA_RVT_TT_nldm_211120.lib": "6529c6c72465cd133dfbfb03952327ab2774bb6aa4be866d78fd7bc6c58c9f6f",
        "asap7sc7p5t_SEQ_RVT_TT_nldm_220123.lib": "57a0b403485b99ebd676942af4673ac086b86c7c75fbdc3e5c0038501dd22ba3"}
SEQ = "asap7sc7p5t_SEQ_RVT_TT_nldm_220123.lib"; COMB = [l for l in LIBS if l != SEQ]
STA_IMAGE = "openroad/opensta@sha256:e24696d1d6b33af148f1be0c8d4e2fb9bcd66e2b728cbb041b38d24474c7efd8"
PERIOD = 2000                                                        # ps; the constraint of the timing analysis (identical for every execution); minimum period = PERIOD - worst slack
LIMITS = dict(yosys_seconds=5400, sta_seconds=3600, rss_gb=20)
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
PROFILES = {"A": dict(what="area-oriented: `synth -flatten` (with its generic ABC restructuring), then `abc -liberty` without a delay target and without constraints", synth="synth -top {top} -flatten", abc="abc {libs}"),
            "T": dict(what="timing-oriented: `synth -flatten -noabc` (the arithmetic structures of the technology-independent mapping are kept), then `abc -liberty -D 1 -constr` (delay target 1 ps, i.e. as fast as the mapper gets in ONE mapping; "
                           "driving cell BUFx2, load 3.898 fF; buffering and sizing enabled by the constraint file)", synth="synth -top {top} -flatten -noabc", abc="abc {libs} -D 1 -constr {constr}")}


def designs():
    lg = lambda x: (x - 1).bit_length() + 1
    eng = lambda r, k: dict(R=r, C=r, KMAX=k, RW=lg(r), CW=lg(r), KW=lg(k))
    D = {"cell": dict(top="mx_cell", sources=["mx_cell.v"], params={}, acc="acc_*", group="cell", scale="one mx_cell"),
         "eng8": dict(top="mx_stream", sources=["mx_stream.v", "mx_cell.v", "win2f32.v"], params=eng(8, 16), acc="*u_cell.acc_*", group="eng8", scale="engine 8 x 8, KMAX 16 (the module's default size), two contexts"),
         "eng16": dict(top="mx_stream", sources=["mx_stream.v", "mx_cell.v", "win2f32.v"], params=eng(16, 16), acc="*u_cell.acc_*", group="eng16", scale="engine 16 x 16, KMAX 16")}
    return D


def plan():
    P = []
    for d, spec in designs().items():
        for w in (48, 56):
            for pr in ("A", "T"):
                P.append(dict(name=f"{d}_w{w}_{pr}", design=d, W=w, S=24, profile=pr, **spec))
                if d != "cell":                                      # amendment T1A-A1: the ONE repetition of each engine execution that failed in the script before any mapping
                    P.append(dict(name=f"{d}_w{w}_{pr}_r", design=d, W=w, S=24, profile=pr, rerun=True, **spec))
    return P


def env():
    os.makedirs(RES, exist_ok=True)
    for l, h in LIBS.items():
        assert sha(os.path.join(LIBD, l)) == h, l
    y = subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.strip(); a = subprocess.run(["yosys-abc", "-c", "version"], capture_output=True, text=True).stdout.strip().splitlines()[-1:]
    img = subprocess.run(["docker", "image", "inspect", STA_IMAGE, "--format", "{{.Id}} {{.Architecture}} {{.Os}} {{.Size}} {{.Created}}"], capture_output=True, text=True).stdout.strip()
    d = dict(yosys=y, abc=a, sta=dict(tool="OpenSTA (Parallax Software), version printed by the tool in every run", image=STA_IMAGE, image_inspect=img, platform="linux/amd64 under emulation on Apple silicon (speed only)"),
             library=dict(name="ASAP7 7.5-track standard cells, RVT, typical corner TT 0.7 V 25 C, NLDM", licence="BSD 3-Clause (text in the header of every library file; Arizona State University)", predictive=True,
                          source="github.com/The-OpenROAD-Project/OpenROAD-flow-scripts, flow/platforms/asap7/lib/NLDM, commit " + ORFS + " (platform package version 1.7)", files=LIBS, library_revision_field="1.0", date_field="Fri Nov 27 12:11:00 2020"),
             snapshot=V.snapshot_info() if hasattr(V, "snapshot_info") else "build/pin_pe1_5 at tag pe1_5-conditional-closure", period_ps=PERIOD, limits=LIMITS, profiles={k: v["what"] for k, v in PROFILES.items()})
    json.dump(d, open(os.path.join(RES, "environment.json"), "w"), indent=1); print(json.dumps(d)[:600])


def run_one(job):
    work = os.path.join(B, "runs", job["name"]); os.makedirs(work, exist_ok=True); pr = PROFILES[job["profile"]]; top = job["top"]
    libs = " ".join(f"-liberty {os.path.join(LIBD, l)}" for l in COMB); constr = os.path.join(work, "abc.constr"); open(constr, "w").write("set_driving_cell BUFx2_ASAP7_75t_R\nset_load 3.898\n")
    reads = "\n".join(f"read_verilog -sv {os.path.join(ROOT, SNAPR, s)}" for s in job["sources"]); par = "".join(f"chparam -set {k} {v} {top}\n" for k, v in dict(job["params"], W=job["W"], S=job["S"]).items())
    net = os.path.join(work, "mapped.v")
    syn = pr["synth"].format(top=top)
    if job.get("rerun"):                                             # amendment T1A-A1 (docs/166 section 6a): after `hierarchy` the parameterized top carries a derived name; it is renamed back and `synth` takes the current top
        syn = f"rename -top {top}\n" + syn.replace(f" -top {top}", "")
    script = (f"{reads}\n{par}hierarchy -top {top}\n{syn}\nautoname\ndfflibmap -liberty {os.path.join(LIBD, SEQ)}\n{pr['abc'].format(libs=libs, constr=constr)}\nopt_clean -purge\n"
              f"hilomap -hicell TIEHIx1_ASAP7_75t_R H -locell TIELOx1_ASAP7_75t_R L\nstat {libs} -liberty {os.path.join(LIBD, SEQ)}\nwrite_verilog -noattr -noexpr -nohex -nodec {net}\n")
    open(os.path.join(work, "run.ys"), "w").write(script); t0 = time.time(); log = os.path.join(work, "yosys.log")
    try:
        with open(log, "w") as lf:
            r = subprocess.run(["yosys", "-s", os.path.join(work, "run.ys")], stdout=lf, stderr=subprocess.STDOUT, cwd=work, timeout=LIMITS["yosys_seconds"])
    except subprocess.TimeoutExpired:
        return dict(outcome="INCOMPLETE", reason=f"yosys timeout {LIMITS['yosys_seconds']} s", yosys_seconds=round(time.time() - t0, 1))
    ysec = round(time.time() - t0, 1); out = open(log, errors="replace").read()
    if r.returncode:
        return dict(outcome="ERROR", reason=([l for l in out.splitlines() if "ERROR" in l] or ["yosys failed"])[-1][:300], returncode=r.returncode, yosys_seconds=ysec)
    tail = out[out.rfind("Printing statistics"):]; cells = {}
    for m in re.finditer(r"^\s+(\S+)\s+(\S+)\s+(\w+_ASAP7_75t_R)\s*$", tail, re.M):
        cells[m.group(3)] = (float(m.group(1)), float(m.group(2)))
    area = re.search(r"Chip area for module.*?:\s*([\d.eE+-]+)", tail); seqa = re.search(r"of which used for sequential elements:\s*([\d.eE+-]+)", tail)
    ff = {k: v for k, v in cells.items() if k.startswith(("DFF", "SDF", "DHL", "DLL"))}; tie = {k: v for k, v in cells.items() if k.startswith("TIE")}
    # ---- static timing
    tcl = os.path.join(work, "sta.tcl"); grp = [("worst", ""), ("acc_to_acc", "-from $acc -to $acc"), ("any_to_acc", "-to $acc"), ("acc_to_any", "-from $acc")]
    if top == "mx_stream":
        grp += [("acc_to_out_data", "-from $acc -to [get_ports out_data*]"), ("any_to_out_data", "-to [get_ports out_data*]"), ("nonacc_to_nonacc", "-from $non -to $non")]
    open(tcl, "w").write("foreach f [lsort [glob /asap7/*.lib]] { read_liberty $f }\nread_verilog /work/mapped.v\nlink_design " + top + f"\ncreate_clock -name clk -period {PERIOD} [get_ports clk]\n"
                         "set_input_delay 0 -clock clk [all_inputs]\nset_output_delay 0 -clock clk [all_outputs]\n"
                         f"set acc [get_cells {job['acc']}]\nset allr [all_registers -cells]\nset non {{}}\nforeach c $allr {{ if {{![string match {{{job['acc']}}} [get_full_name $c]]}} {{ lappend non $c }} }}\n"
                         "puts \"T1A_COUNT acc [llength $acc] registers [llength $allr] nonacc [llength $non]\"\nputs \"T1A_VERSION [sta::version]\"\n" +
                         "".join(f"puts \"T1A_GROUP {g}\"\nreport_checks -path_delay max {opt} -format full -digits 2 -group_path_count 1\n" for g, opt in grp) + "puts \"T1A_END\"\nexit\n")
    t1 = time.time(); slog = os.path.join(work, "sta.log")
    try:
        with open(slog, "w") as lf:
            r = subprocess.run(["docker", "run", "--rm", "--platform", "linux/amd64", "-v", f"{LIBD}:/asap7:ro", "-v", f"{work}:/work", STA_IMAGE, "-no_init", "-exit", "/work/sta.tcl"], stdout=lf, stderr=subprocess.STDOUT, timeout=LIMITS["sta_seconds"])
    except subprocess.TimeoutExpired:
        return dict(outcome="INCOMPLETE", reason=f"OpenSTA timeout {LIMITS['sta_seconds']} s", yosys_seconds=ysec, sta_seconds=round(time.time() - t1, 1))
    ssec = round(time.time() - t1, 1); st = open(slog, errors="replace").read()
    if "T1A_END" not in st or r.returncode:
        return dict(outcome="ERROR", reason="OpenSTA did not complete: " + st.strip().splitlines()[-1][:300] if st.strip() else "no output", yosys_seconds=ysec, sta_seconds=ssec)
    cnt = re.search(r"T1A_COUNT acc (\d+) registers (\d+) nonacc (\d+)", st); paths = parse_sta(st)
    return dict(outcome="DONE", yosys_seconds=ysec, sta_seconds=ssec, sta_version=(re.search(r"T1A_VERSION (\S+)", st) or [None, None])[1], area=float(area.group(1)) if area else None, sequential_area=float(seqa.group(1)) if seqa else None,
                cells_total=int(sum(v[0] for v in cells.values())), flipflops=int(sum(v[0] for v in ff.values())), flipflop_area=round(sum(v[1] for v in ff.values()), 4), tie_cells=int(sum(v[0] for v in tie.values())),
                combinational_cells=int(sum(v[0] for k, v in cells.items() if k not in ff and k not in tie)), flipflop_types={k: int(v[0]) for k, v in ff.items()}, acc_registers=int(cnt.group(1)) if cnt else None, registers=int(cnt.group(2)) if cnt else None,
                paths=paths, netlist_sha256=sha(net), netlist_bytes=os.path.getsize(net), yosys_log_sha256=sha(log), sta_log_sha256=sha(slog),
                abc_script=[l.split("ABC: + ", 1)[1].strip() for l in out[out.rfind("Executing ABC pass"):].splitlines() if "ABC: + " in l][:20])


def parse_sta(st):
    """the path groups of a saved OpenSTA log (the same parser the runner uses)"""
    paths = {}
    for g, body in re.findall(r"T1A_GROUP (\w+)\n(.*?)(?=T1A_GROUP|T1A_END)", st, re.S):
        blocks = [x for x in re.split(r"(?=^Startpoint: )", body, flags=re.M) if "Path Group: clk" in x]; body = blocks[0] if blocks else ""
        sp = re.search(r"Startpoint: (\S+)", body); ep = re.search(r"Endpoint: (\S+)", body); arr = re.search(r"^\s*([\d.-]+)\s+data arrival time", body, re.M); sl = re.search(r"^\s*([\d.-]+)\s+slack", body, re.M)
        lv = len(re.findall(r"^\s*[\d.-]+\s+[\d.-]+ [v^] \S+/\w+ \(\w+_ASAP7_75t_R\)", body, re.M)); setup = re.search(r"^\s*(-?[\d.]+)\s+[\d.]+\s+library setup time", body, re.M)
        ext = re.search(r"^\s*(-?[\d.]+)\s+[\d.]+\s+output external delay", body, re.M); kind = "input port" if sp and re.search(r"Startpoint: \S+ \(input port", body) else "register"
        paths[g] = dict(startpoint=sp.group(1), start_kind=kind, endpoint=ep.group(1) if ep else None, arrival_ps=float(arr.group(1)) if arr else None, slack_ps=float(sl.group(1)) if sl else None,
                        min_period_ps=round(PERIOD - float(sl.group(1)), 2) if sl else None, setup_ps=-float(setup.group(1)) if setup else None, cells_on_path=max(lv - (1 if kind == "register" else 0), 0) if lv else None) if sp else dict(none=True)
    return paths


def post():
    """POST-PROCESSING (no execution): the path groups of every completed execution re-read from its saved OpenSTA log with the corrected parser -> results/pe2_t1a/paths.json"""
    led = V.Ledger(STAGE, BUDGET); out = {}
    for e in led.lines():
        if e["event"] == "result" and e["outcome"] == "DONE":
            lg = os.path.join(B, "runs", e["name"], "sta.log"); assert sha(lg) == e["sta_log_sha256"], e["name"]; out[e["name"]] = parse_sta(open(lg, errors="replace").read())
    json.dump(out, open(os.path.join(RES, "paths.json"), "w"), indent=1, sort_keys=True)
    for n, p in out.items():
        print(n, {g: (x.get("arrival_ps"), x.get("min_period_ps"), x.get("cells_on_path"), (x.get("startpoint") or "")[:22], (x.get("endpoint") or "")[:22]) for g, x in p.items()})


def run(names, kind="synth"):
    led = V.Ledger(STAGE, BUDGET); done = {e["name"] for e in led.lines() if e["event"] == "planned"}; P = {p["name"]: p for p in plan()}
    for n in names:
        if n in done:
            print(n, "already executed"); continue
        j = P[n]
        m = V.manifest(STAGE, "t1a__" + n, [os.path.join(ROOT, SNAPR, s) for s in j["sources"]] + [os.path.join(LIBD, l) for l in LIBS], dict(top=j["top"], params=dict(j["params"], W=j["W"], S=j["S"]), profile=j["profile"], profile_text=PROFILES[j["profile"]]["what"],
                       period_ps=PERIOD, sta_image=STA_IMAGE, limits=LIMITS), f"python3 tools/pe2_t1a.py run {n}")
        rid = led.plan(kind, m["key"], 1, dict(name=n, manifest=m["name"], design=j["design"], W=j["W"], profile=j["profile"], group=j["group"]))
        r = run_one(j); led.result(rid, m["key"], r.pop("outcome"), 1, dict(name=n, design=j["design"], W=j["W"], profile=j["profile"], **r))
        print(n, {k: r.get(k) for k in ("area", "flipflops", "combinational_cells", "yosys_seconds", "sta_seconds", "reason")}, {g: (p.get("arrival_ps"), p.get("min_period_ps"), p.get("cells_on_path")) for g, p in (r.get("paths") or {}).items()}, flush=True)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "env":
        env()
    elif a[0] == "post":
        post()
    elif a[0] == "list":
        os.makedirs(RES, exist_ok=True); P = plan()
        json.dump(dict(stage=STAGE, budget=BUDGET, period_ps=PERIOD, limits=LIMITS, profiles=PROFILES, executions=[{k: p.get(k) for k in ("name", "design", "W", "S", "profile", "top", "sources", "params", "scale", "acc", "rerun")} for p in P],
                       not_executed=dict(W64_S32="blocked: needs a functional RTL modification of mx_cell (docs/166 section 2)")), open(os.path.join(RES, "plan.json"), "w"), indent=1); print(len(P), "executions planned")
    else:
        run(a[1:])
