"""PE-2 Stage 4.4 package M-2 (owner's decision docs/290 section 2: MA-1, 150 s; plan docs/287 section 2; preregistration docs/291): output-data correspondence at 4 x 4.

    L1a  the control relation ESTABLISHED by e2_pm2m (Stage 4.1, 4 x 4): ASSUMED (named a_* in formal/pe2_s44/m2_obs.sv), never re-proved
    L1b  s44_m2_l1b_*  the reference write ports and the cell-array inputs equal (asserted); its control unshares bufA (u1 reads its OWN operand buffer A): must fail on e_cin
    L3   s44_m2_l3_*   the snapshot refinement mapping and the converter scale at a symbolic slot / row / column (asserted), L1b assumed
    O    s44_m2_o_*    the converter row selection of an offered row identical in the two engines (asserted), L1b assumed
The observable data out_data[j] = (j < sn[slot_g]) ? win2f32(acc of cell (prow, j), ebase_j, flags of cell (prow, j)) : 0 in both engines. Equal sn and slot_g (L1a, O), equal prow
(O), equal ebase (L3) and equal accumulator / flags of the selected cell then give equal out_data; the last is the composition step: the cells are the pinned mx_cell in both
engines (instance correspondence, STR, 3 sizes), with equal inputs and enables (L1b) and equal valid / first control (L1a) in every cycle. Under the control abstraction the cell data
and the converter output are free, so that step is not inside a solver model."""
import json, os, re, shutil, time
import pe2_s42_formal as T

V, CP, F, S4, FR = T.V, T.CP, T.F, T.S4, T.FR
ALLOC = "MA-1"; CAP = 150
F44 = "formal/pe2_s44/"; OBS = F44 + "m2_obs.sv"
SRC = [OBS]
BUILD = os.path.join(T.ROOT, "build", T.STAGE, "formal44", "m2")
NEG_OK = {"m2l1b": {"u_obs.e_cin"}, "m2l3": {"u_obs.p_canary"}, "m2o": {"u_obs.p_canary"}}
NEG_MUST = {"m2l1b": {"u_obs.e_cin"}}
PM2M = ["e2_pm2m_base_4x4k4", "e2_pm2m_ind_4x4k4__r2"]           # L1a: the accepted Stage 4.1 proof of the control relation at 4 x 4
L1A = ["u_obs.a_data", "u_obs.a_out", "u_obs.a_scalar", "u_obs.a_job", "u_obs.a_row", "u_obs.a_col", "u_obs.a_cell", "u_obs.a_ref", "u_obs.a_tied"]


def share(text, shared):
    """as tools/pe2_s42_formal.py share_memories, for the memories in `shared` (u1's reads of them read u0's copy); u1's write ports of rra / rrb are removed. -> (text, ports, nrd)"""
    L = text.split("\n"); drop = set(); ports = {}; nrd = 0
    for (i, j, typ, name, par, con) in T.rtlil_cells(text):
        mid = par.get("MEMID", "")
        for x in shared:
            if typ.startswith("$memrd") and mid == f'"\\\\u1.{x}"':
                for k in range(i, j):
                    if L[k].startswith("    parameter \\MEMID"): L[k] = f'    parameter \\MEMID "\\\\u0.{x}"'; nrd += 1
        for x in ("rra", "rrb"):
            if typ.startswith("$memwr") and mid in (f'"\\\\u0.{x}"', f'"\\\\u1.{x}"'):
                e = mid[4]; assert (e, x) not in ports, ("more than one write port", e, x); ports[(e, x)] = (con["EN"], con["ADDR"], con["DATA"])
                if e == "1": drop |= set(range(i, j + 1))
    assert sorted(ports) == [("0", "rra"), ("0", "rrb"), ("1", "rra"), ("1", "rrb")], sorted(ports)
    return "\n".join(l for k, l in enumerate(L) if k not in drop), ports, nrd


def build_m2x(ident):
    """m2l1b[_canary]:<size> | m2l3[_canary]:<size> | m2o[_canary]:<size>"""
    v, size = ident.split(":"); canary = v.endswith("_canary"); v = v.replace("_canary", ""); work = os.path.join(BUILD, ident.replace(":", "_")); t0 = time.time()
    if os.path.exists(work): shutil.rmtree(work)
    os.makedirs(work); mode = {"m2l1b": "M2_L1B", "m2l3": "M2_L3", "m2o": "M2_O"}[v]
    defs = ["S4_ANY", mode] + (["S42_CANARY"] if canary and v != "m2l1b" else []); d = " ".join("-D" + x for x in defs); r_, c_, k_ = T.SIZES[size]; q = F.params(size)
    shared = tuple(x for x in T.SHARED_MEM if not (canary and v == "m2l1b" and x == "bufA"))       # the L1b control: bufA NOT shared (u1 reads its own, never-written copy)
    il = os.path.join(work, "base.il"); js = os.path.join(work, "base.json"); rb = os.path.join(work, "rb.json"); f = []
    FR.ys(f"read_verilog -formal -sv {d} {S4.F4}pm2_top.sv {F.ENGR} {T.inst42()} {T.STUBS}\nchparam {' '.join(f'-set {a} {b}' for a, b in q.items())} pm_top\nhierarchy -top pm_top\nproc\nwrite_json {rb}\n"
          f"flatten\nrename -top pm_top\nwrite_rtlil -readable {il}\n", work, "base")
    par = CP.parse_yosys_json(rb); os.remove(rb)
    aj = os.path.join(work, "audit.json")                           # write-port audit on the unedited netlist (as Stage 4.2): no write port of a never-written memory remains
    FR.ys(f"read_rtlil {il}\nsetattr -set keep 1 t:$memrd*\nopt -full\nmemory_collect\nopt -full\nwrite_json {aj}\n", work, "audit")
    am = json.load(open(aj))["modules"]["pm_top"]; os.remove(aj)
    wr = {c["parameters"]["MEMID"].lstrip("\\"): c["connections"].get("WR_EN", []) for c in am["cells"].values() if c["type"].startswith("$mem_v2")}
    for x in T.NEVER_WRITTEN:
        for e in ("u0", "u1"):
            if f"{e}.{x}" not in wr: f.append(f"{ident}: WRITE PORT AUDIT: memory {e}.{x} absent")
            elif any(b != "0" for b in wr[f"{e}.{x}"]): f.append(f"{ident}: WRITE PORT AUDIT: a write enable of {e}.{x} is not the constant 0")
    text, ports, nrd = share(open(il).read(), shared); open(il, "w").write(text)
    rd_rt = {x: sum(1 for c in T.rtlil_cells(text) if c[2].startswith("$memrd") and c[4].get("MEMID") == f'"\\\\u0.{x}"') for x in shared}
    left_u1 = {x: sum(1 for c in T.rtlil_cells(text) if c[2].startswith("$memrd") and c[4].get("MEMID") == f'"\\\\u1.{x}"') for x in T.SHARED_MEM}
    if nrd == 0 or any(n == 0 for n in rd_rt.values()): f.append(f"{ident}: shared-memory reads missing: {rd_rt}")
    if any(left_u1[x] for x in shared): f.append(f"{ident}: a read of u1's copy of a shared memory remains: {left_u1}")
    if canary and v == "m2l1b" and not left_u1["bufA"]: f.append(f"{ident}: the control does not read u1's own bufA")
    FR.ys(f"read_rtlil {il}\nwrite_json {js}\n", work, "json")
    mod = json.load(open(js))["modules"]["pm_top"]; os.remove(js)
    reg, ffq, pub = T.ff_registers(mod); reg = {n: len(b) for n, b in reg.items()}
    grp = {k: [] for k in ("s", "a", "r", "c", "l", "x", "d", "z")}; bad = []
    DATA = r"^(eb_max0|eb_max1)(\[\d+\])?$"                         # the B block maxima (registers); ea_max, rra, rrb are shared memories
    cls = lambda s: "s" if s in F.CTRL_SCALAR else "a" if re.match(F.CTRL_ARRAY, s) else "r" if re.match(F.CTRL_ROW, s) else "c" if re.match(F.CTRL_COL, s) else "l" if re.match(F.CTRL_CELL, s) else "x" if re.match(S4.REFR, s) else "d" if re.match(DATA, s) else None
    for n in sorted(reg):
        if n.startswith("u0.") and cls(n[3:]):
            if reg.get("u1." + n[3:]) != reg[n]: bad.append(f"{n}: no counterpart of the same width in u1")
            grp[cls(n[3:])].append((n[3:], reg[n]))
        elif n.startswith("u1.") and re.match(S4.PRODR, n[3:]): grp["z"].append((n[3:], reg[n]))
    miss = [s for s in F.CTRL_SCALAR if s not in [x[0] for x in grp["s"]]] + [s for s in ("cst", "pu", "hu", "su", "sq", "wra", "wrb") if s not in [x[0] for x in grp["x"]]]
    if bad or miss: f.append(f"{ident}: register selection: " + "; ".join((bad + [f"expected register not found: {m}" for m in miss])[:8]))
    nets = mod["netnames"]; outs = [(o, len(nets["u0." + o]["bits"])) for o in F.OUTS]
    ro = ("cf_ok", "cf_refused", "st_refused", "lc_fail", "abt_done", "cfg_state", "slk_valid", "slk_row", "slk_col"); outs += [(o, len(nets["u0." + o]["bits"])) for o in ro if "u0." + o in nets]
    if len(outs) != len(F.OUTS) + len(ro): f.append(f"{ident}: compared outputs missing")
    vg = lambda pre, L: "{ " + " ".join(f"\\{pre}{s}" for s, _ in reversed(L)) + " }" if L else "1'0"; wd = lambda L: max(1, sum(w for _, w in L))
    cin = [f"a_h[{i * (c_ + 1)}]" for i in range(r_)] + [f"v_h[{i * (c_ + 1)}]" for i in range(r_)] + [f"f_h[{i * (c_ + 1)}]" for i in range(r_)] + [f"b_v[{j}]" for j in range(c_)] + [f"cut_w[{j}]" for j in range(c_)] + ["en"]
    for x in cin:
        for e in ("u0.", "u1."):
            if e + x not in nets: f.append(f"{ident}: cell-input net {e + x} not found")
    cin = [x for x in cin if "u0." + x in nets and "u1." + x in nets]; ciw = [(x, len(nets["u0." + x]["bits"])) for x in cin]
    wp = lambda e: "{ " + " ".join(" ".join(ports[(e, x)]) for x in ("rra", "rrb")) + " }"
    P = dict(NO=wd(outs), NS=wd(grp["s"]), NA=wd(grp["a"]), NR=wd(grp["r"]), NC=wd(grp["c"]), NL=wd(grp["l"]), NX=wd(grp["x"]), ND=wd(grp["d"]), NZ=wd(grp["z"]), NW=2 * (8 + 32 + 8), NI=wd(ciw), R=r_, C=c_, RW=q["RW"], CW=q["CW"])
    con = dict(clk="\\clk", rst_n="\\rst_n", ao=vg("u0.", outs), bo=vg("u1.", outs), z=vg("u1.", grp["z"]), d0="\\u0.done [0]", d1="\\u0.done [1]", md="\\u0.mode", aw=wp("0"), bw=wp("1"), ai=vg("u0.", ciw), bi=vg("u1.", ciw))
    for g_, a_, b_ in (("s", "as", "bs"), ("a", "aa", "ba"), ("r", "ar", "br"), ("c", "ac", "bc"), ("l", "al", "bl"), ("x", "ax", "bx"), ("d", "ad", "bd")):
        con[a_] = vg("u0.", grp[g_]); con[b_] = vg("u1.", grp[g_])
    extra = []
    for nm, w in (("a_sea", 32), ("a_seb", 32), ("a_rra", 32), ("a_rrb", 32)): extra.append(f"  wire width {w} \\obs_{nm}"); con[nm] = f"\\obs_{nm}"
    rd = []
    for port, mem, addr in (("sea_r", "u0.sea", "a_sea"), ("sea_p", "u1.sea", "a_sea"), ("seb_r", "u0.seb", "a_seb"), ("seb_p", "u1.seb", "a_seb"), ("rra_v", "u0.rra", "a_rra"), ("rrb_v", "u0.rrb", "a_rrb")):
        extra.append(f"  wire width 8 \\obs_{port}"); con[port] = f"\\obs_{port}"
        rd.append(T.cell_text(f"\\obs_rd_{port}", "$memrd", {"MEMID": f'"\\\\{mem}"', "ABITS": 32, "WIDTH": 8, "CLK_ENABLE": "1'0", "CLK_POLARITY": "1'1", "TRANSPARENT": "1'0"},
                              {"CLK": "1'x", "EN": "1'1", "ADDR": f"\\obs_{addr}", "DATA": f"\\obs_{port}"}))
    for p_, n_ in (("sv", "u1.sv"), ("su", "u1.su"), ("sq", "u1.sq"), ("slot_g", "u0.slot_g"), ("prow", "u0.prow"), ("slot_gp", "u1.slot_g"), ("prowp", "u1.prow")): con[p_] = f"\\{n_}"
    con["ov"] = "\\u0.out_valid"; con["eb_r"] = "{ " + " ".join(f"\\u0.g_conv[{j}].ebase" for j in reversed(range(c_))) + " }"; con["eb_p"] = "{ " + " ".join(f"\\u1.g_conv[{j}].ebase" for j in reversed(range(c_))) + " }"
    for n_ in ("u1.sv", "u1.su", "u1.sq", "u0.slot_g", "u0.prow", "u1.slot_g", "u1.prow", "u0.out_valid") + tuple(f"u{e}.g_conv[{j}].ebase" for e in (0, 1) for j in range(c_)):
        if n_ not in nets: f.append(f"{ident}: net {n_} not found")
    cell = "\n".join(extra + rd + [T.cell_text("\\u_obs", "\\m2_obs", P, con)])
    el, model = T.two_copy_finish(ident, work, il, d, OBS, "pm_top", cell, f, t0)
    named = sorted(a for a in el["assumes"] if "props.vh:" not in a)
    want = sorted(["a_reset", "a_shape0", "a_shape1", "u1.a_ixr", "u1.a_ixc"] + L1A + ([] if v == "m2l1b" else ["u_obs.b_wport", "u_obs.b_cin"]) + (["u_obs.a_r", "u_obs.a_c"] if v == "m2l3" else []))
    if named != want: f.append(f"{ident}: NAMED ASSUMPTIONS {named}, expected {want}")
    na = {"m2l1b": 2, "m2l3": 3, "m2o": 1}[v] + (1 if canary and v != "m2l1b" else 0)
    exp = dict(asserts=na, assumes=len(want) + 2 * T.NLIST, covers={"m2l1b": 2, "m2l3": 1, "m2o": 1}[v])
    for kk in exp:
        if len(el[kk]) != exp[kk]: f.append(f"{ident}: PROPERTY COUNT {kk}: expected {exp[kk]}, elaborated {len(el[kk])}")
    label = h = "-"
    try:
        rbm = dict(par); rbm.pop("pm_top", None); eng = [("mx_stream_r", rbm.pop("mx_stream_r"))]
        recs = F.records(dict({k: x for k, x in rbm.items() if k != "mx_stream_p"}, **dict(eng)), size, mods=("mx_stream_r",)) + F.records({"mx_stream_r": rbm["mx_stream_p"]}, size); h, label = CP.combine(recs)
    except CP.Refused as e: f.append(f"{ident}: CONFIGURATION REFUSED: {str(e)[-300:]}")
    return dict(model=model, sha=CP.sha(model), el={kk: len(x) for kk, x in el.items()}, label=label, hash=h, cuts=[], defines=defs + (["UNSHARE_bufA"] if canary and v == "m2l1b" else []), size=size, findings=f,
                kind="props", compared_bits=P, shared_reads_retargeted=nrd)


BUILDERS = {"m2l1b": build_m2x, "m2l3": build_m2x, "m2o": build_m2x}


def plan(j, lc, est):
    s = "4x4k4"; base = PM2M + lc(s); l1b = est("s44_m2_l1b")(s) + ["s44_m2_l1b_cover_4x4k4", "s44_m2_l1b_canary_4x4k4"]     # review R-9 (M-2): L3 / O only after the L1b control is FOUND and its cover reached
    j("s44_m2_l1b_base_4x4k4", ALLOC, f"m2l1b:{s}", "bmc", 4, 12, base)
    j("s44_m2_l1b_ind_4x4k4", ALLOC, f"m2l1b:{s}", "induction", 2, 12, ["s44_m2_l1b_base_4x4k4"] + base)
    j("s44_m2_l1b_cover_4x4k4", ALLOC, f"m2l1b:{s}", "cover", 14, 12, base)
    j("s44_m2_l1b_canary_4x4k4", ALLOC, f"m2l1b_canary:{s}", "bmc", 6, 8, base, expect="NEGATIVE")
    j("s44_m2_l3_base_4x4k4", ALLOC, f"m2l3:{s}", "bmc", 6, 22, base + l1b)
    j("s44_m2_l3_ind_4x4k4", ALLOC, f"m2l3:{s}", "induction", 2, 22, ["s44_m2_l3_base_4x4k4"] + base + l1b)
    j("s44_m2_l3_cover_4x4k4", ALLOC, f"m2l3:{s}", "cover", 14, 10, base + l1b)
    j("s44_m2_l3_canary_4x4k4", ALLOC, f"m2l3_canary:{s}", "bmc", 14, 14, base + l1b, expect="NEGATIVE")
    j("s44_m2_o_base_4x4k4", ALLOC, f"m2o:{s}", "bmc", 4, 8, base + l1b)
    j("s44_m2_o_ind_4x4k4", ALLOC, f"m2o:{s}", "induction", 2, 10, ["s44_m2_o_base_4x4k4"] + base + l1b)
    j("s44_m2_o_cover_4x4k4", ALLOC, f"m2o:{s}", "cover", 14, 8, base + l1b)
    j("s44_m2_o_canary_4x4k4", ALLOC, f"m2o_canary:{s}", "bmc", 12, 8, base + l1b, expect="NEGATIVE")
