"""Phase 5.2.3 compiler track (docs/53): the memory contract of the banked L0 and three small tools that use it.

This is the first piece of hardware / compiler co-design infrastructure, not a compiler back end:

  `contract`        the machine-readable description of what the L0 and the operand feeder require of a program
                    (capacity, banks, address map, ports, granularity, latency, throughput, operand layout and B packing
                    rules, supported access patterns). Written as JSON; everything below reads only the contract.
  `layout`          places the operand tensors of a workload in L0 under a policy:
                      row_major   rows packed back to back, no alignment (the conventional layout)
                      padded      every A row and every B beat starts on a beat boundary (row stride padded)
                      bank_aware  padded, and the operands use only three quarters of the banks (the last quarter is left
                                  to whoever writes L0 at the same time)
                      swizzle     padded, with consecutive words spread over the banks by address arithmetic (what a
                                  blocked address map needs to behave like an interleaved one)
  `schedule`        the operand-load schedule: for every beat of every operand block, the L0 words to read, the byte
                    shift and the byte count. tb/mx/tb_mxs.sv executes this file directly (+sched=...).
  `estimate`        bank-conflict estimate of a schedule without simulating: words per bank per beat, cycles a beat
                    needs, the beat rate the L0 can sustain, contract violations.
  `image`           the L0 contents (word address -> bytes) for the bench's preload.

Phase 5.2.4a (docs/54) adds the write side: `contract(..., write=...)` describes the write clients (lanes, physical write
width, banks written per cycle, write / write arbitration, masks) and the result layout rules; `results_of` gives the
result regions of a workload; `layout(..., results=...)` places them (rows on word boundaries, optionally in their own
group of banks) and aliases the A block of a chained tile to its producer's result region; `resmap` is the per-tile
destination the bench hands to the result writer.

Evidence class: ANALYTICAL (estimates) and tool output; the RTL runs that execute the schedules are RTL_SIMULATED.
"""
from __future__ import annotations

import math

ELEM = 2                      # bytes of a BF16 element


def l0_config(NB, WB, capacity, RLAT=1, TP=1, MAP=0, ARB=0, ACC=1, FIXED=0, RB=6, MASKG=1, RDW=0) -> dict:
    assert capacity % (NB * WB) == 0
    return dict(NB=NB, WB=WB, DEPTH=capacity // (NB * WB), capacity=capacity, RLAT=RLAT, TP=TP, MAP=MAP, ARB=ARB, ACC=ACC, FIXED=FIXED, RB=RB, MASKG=MASKG, RDW=RDW)


def lanes(l0, bus_bytes):
    """word lanes of a reader: the words of one beat, one more if beats may start inside a word"""
    return bus_bytes // l0["WB"] + (0 if l0["FIXED"] else 1)


def write_lanes(l0, C):
    """write lanes of the result writer: the words of one row of C binary32 results"""
    return -(-4 * C // l0["WB"])


def contract(l0, array, feeder, write=None) -> dict:
    """array: {R, C, KMAX}; feeder: {BW (elements per beat), PF, BWR, NP}; write (phase 5.2.4a): {clients: [names],
    WARB, WFIX, format: "f32" | "bf16", group: None | [banks of the result regions]}."""
    ct = _contract(l0, array, feeder)
    if write is None:
        return ct
    nwl = write_lanes(l0, array["C"])
    ncl = len(write["clients"])
    grp = write.get("group")
    ct["schema"] = "aix-l0-memory-contract/0.2"
    ct["write"] = dict(
        clients=list(write["clients"]), lanes_per_client=nwl, physical_write_bytes_per_cycle_per_client=nwl * l0["WB"], bank_word_bytes=l0["WB"],
        writes_per_bank_per_cycle=1.0 / l0["ACC"], banks_written_per_cycle_max=min(l0["NB"], ncl * nwl),
        aggregate_write_bytes_per_cycle_max=min(l0["NB"], ncl * nwl) * l0["WB"] / l0["ACC"],
        shares_port_with_reads=not l0["TP"], mask_granularity_bytes=l0["MASKG"],
        write_write_arbitration={0: "lowest client first", 1: "round robin over the clients", 2: "highest client first"}[write.get("WARB", 0)] + "; within a client the lowest lane",
        lane_wiring="write lane j reaches only banks with bank mod lanes = j" if write.get("WFIX") else "every write lane reaches every bank",
        rule="a bank takes one write per cycle whatever its port type: two words for the same bank are written in successive cycles")
    ct["result_layout"] = dict(
        element="binary32, 4 bytes, little endian" if write.get("format", "f32") == "f32" else "BF16, 2 bytes, little endian (converted by the result path)",
        row=f"one row of N results; a row starts on a word boundary and occupies a slot of {nwl} words ({nwl * l0['WB']} bytes); bytes above the row are not written (byte mask)",
        address="logical word u of the result space -> bank = first bank + u mod group banks, index = u div group banks" if grp else "word addresses, rows of consecutive words",
        bank_group=grp, row_slot_words=nwl,
        visibility="a tile is complete when the last word of its last row is written; a read of that word is correct from the next cycle on; a tile that reads a result is not loaded before its producer is complete",
        chaining="a BF16 result region is a valid A block: M rows of N elements, one row per beat" if write.get("format") == "bf16" else "binary32 results are not an operand format")
    ct["supported_access_patterns"] = ct["supported_access_patterns"][:2] + [f"word writes with a byte mask from {ncl} write clients of {nwl} lanes each"] + ct["supported_access_patterns"][3:] + \
        ["result rows written while operands are read", "a tile that reads another tile's result (after its commit)"]
    return ct


def _contract(l0, array, feeder) -> dict:
    bus = ELEM * feeder["BW"]
    nl = lanes(l0, bus)
    return dict(
        schema="aix-l0-memory-contract/0.1",
        l0=dict(capacity_bytes=l0["capacity"], banks=l0["NB"], bank_word_bytes=l0["WB"], bank_depth_words=l0["DEPTH"], word_addresses=l0["NB"] * l0["DEPTH"],
                address_to_bank={0: "interleaved: bank = word mod banks, index = word div banks", 1: "blocked: bank = word div depth, index = word mod depth"}[l0["MAP"]],
                address_map=l0["MAP"], bank_ports="1R1W: one read and one write per bank and cycle" if l0["TP"] else "single port: one access (read or write) per bank and cycle",
                bank_port_type="1R1W" if l0["TP"] else "SP", same_address_read_during_write="new data" if l0["RDW"] else "old data", read_latency_cycles=l0["RLAT"],
                accesses_per_bank_per_cycle=1.0 / l0["ACC"], aggregate_read_bytes_per_cycle=l0["NB"] * l0["WB"] / l0["ACC"],
                write_granularity_bytes=l0["WB"], write_mask_granularity_bytes=l0["MASKG"], read_granularity_bytes=l0["WB"],
                arbitration={0: "read first", 1: "write first", 2: "alternate"}[l0["ARB"]] if not l0["TP"] else "none needed between read and write"),
        reader=dict(lanes=nl, outstanding_beats=l0["RB"], lane_wiring="lane j reaches only banks with bank mod lanes = j" if l0["FIXED"] else "every lane reaches every bank",
                    beat_latency_cycles=l0["RLAT"] + 2, beats_per_cycle_without_conflict=1.0),
        feeder=dict(ports=feeder.get("NP", 1), bus_elements=feeder["BW"], bus_bytes=bus, b_rows_per_beat=feeder["PF"], b_rows_written_per_cycle=feeder["BWR"]),
        array=dict(R=array["R"], C=array["C"], KMAX=array["KMAX"]),
        operand_layout=dict(
            element="BF16, 2 bytes, little endian", a_block="M rows of K elements; a row is read in ceil(K / bus elements) beats, each beat one contiguous run of bytes",
            b_block="K rows; every row occupies a slot of C elements (2 C bytes) whatever N is, columns N .. C-1 zero",
            b_packing=f"a B beat is {feeder['PF']} consecutive rows = one contiguous run of {feeder['PF']} x 2C bytes; the block starts at row 0 and beats do not straddle blocks",
            alignment="every beat must start on a word of a bank with bank mod lanes = 0 and on a word boundary" if l0["FIXED"] else
                      "none required; a beat that does not start on a word boundary reads one word more, and words of one beat that fall in the same bank are read in successive cycles",
            beat_words_max=nl),
        supported_access_patterns=["sequential beats of one block (operand load)", "several blocks outstanding in one reader (up to the slot count)", "word writes with a byte mask from one writer",
                                   "reads and writes of different banks in the same cycle", "reads and writes of the same bank in the same cycle (1R1W only)"])


# ---------------------------------------------------------------- tensors of a workload

def tensors_of(jobs, C) -> list[dict]:
    """The operand blocks a workload loads: one tensor per distinct A and B block (jobs as model.aixv2.p522_model.jobs_of or the workload builder).
    The A block of a chained tile (`src`: the tile that produces it) is marked; it has no storage of its own."""
    T, seen = [], set()
    for j in jobs:
        for kind, bid, rows, cols, slot in (("A", j["a"], j["m"], j["k"], j["k"]), ("B", j["b"], j["k"], j["n"], C)):
            if (kind, bid) not in seen:
                seen.add((kind, bid))
                T.append(dict(kind=kind, block=bid, rows=rows, cols=cols, slot=slot, part=j["part"], payload_bytes=ELEM * rows * cols))
                if kind == "A" and j.get("src") is not None:
                    T[-1]["src"] = j["src"]
    return T


def results_of(jobs, fmt="f32", pool=3) -> dict:
    """The result regions of a workload: {regions: [tensor], of: {tile: region}}. Results that nobody reads cycle through a
    pool of `pool` regions per partition and shape (as the operand pools: they must fit in L0); the results of a chain
    alternate between two regions per partition (the consumer has loaded its operand before the region is written again)."""
    elem = 4 if fmt == "f32" else 2
    prod = {j["src"] for j in jobs if j.get("src") is not None}
    R, of, ids, cnt = [], {}, {}, {}
    for j in jobs:
        ch = j["tile"] in prod
        c = cnt.get((j["part"], ch, j["m"], j["n"]), 0); cnt[(j["part"], ch, j["m"], j["n"])] = c + 1
        key = (j["part"], ch, j["m"], j["n"], c % (2 if ch else pool))
        if key not in ids:
            ids[key] = len(R)
            R.append(dict(kind="R", block=len(R), rows=j["m"], cols=j["n"], elem=elem, part=j["part"], payload_bytes=elem * j["m"] * j["n"], chained=ch))
        of[j["tile"]] = ids[key]
    return dict(regions=R, of=of, format=fmt)


# ---------------------------------------------------------------- layout

def _phys(u, l0, group, swz):
    """logical word u of an address space -> physical word address. group: the banks the space may use (None: all)."""
    NB, D = l0["NB"], l0["DEPTH"]
    if group is None and not swz:
        return u
    g = group if group is not None else list(range(NB))
    bank, idx = g[u % len(g)], u // len(g)
    return (idx * NB + bank) if l0["MAP"] == 0 else (bank * D + idx)


def layout(tensors, ct, policy="row_major", group=None, base_word=0, results=None, rgroup=None) -> dict:
    """-> {placements: {(kind, block): {...}}, words_used, ...}. The address space is a bump allocator over logical bytes.
    results (results_of): the result regions are placed after the operands, every row on a boundary of the result writer's
    row slot; rgroup: the banks of the result regions (a power of two of consecutive banks; None: the operands' space)."""
    l0c, WB = ct["l0"], ct["l0"]["bank_word_bytes"]
    l0 = dict(NB=l0c["banks"], DEPTH=l0c["bank_depth_words"], MAP=l0c["address_map"])
    bus = ct["feeder"]["bus_bytes"]
    pf = ct["feeder"]["b_rows_per_beat"]
    swz = policy == "swizzle"
    if policy == "bank_aware" and group is None:
        group = list(range(l0["NB"] * 3 // 4))          # three quarters of the banks for the operands, the last quarter for the writer
    if policy not in ("bank_aware",):
        group = group if policy == "swizzle" else None
    cur = base_word * WB
    P = {}
    align = lambda x, a: (x + a - 1) // a * a
    for t in tensors:
        if t.get("src") is not None:              # a chained A block lives in its producer's result region
            continue
        if t["kind"] == "A":
            row = ELEM * t["cols"]
            stride = row if policy == "row_major" else align(row, bus)
        else:
            stride = ELEM * t["slot"]                 # the B slot is part of the contract in every policy
        base = cur if policy == "row_major" else align(cur, bus if t["kind"] == "A" else bus * max(1, (pf * ELEM * t["slot"]) // bus))
        size = stride * t["rows"]
        P[(t["kind"], t["block"])] = dict(t, base=base, stride=stride, size=size, group=group, swizzle=swz)
        cur = base + size
    cap_words = l0["NB"] * l0["DEPTH"] * (len(group) / l0["NB"] if group is not None else 1)
    op_bytes = cur - base_word * WB
    rinfo = None
    if results is not None:
        slot = ct["write"]["lanes_per_client"] * WB
        if rgroup is not None:
            assert l0["MAP"] == 0 and len(rgroup) & (len(rgroup) - 1) == 0 and rgroup == list(range(rgroup[0], rgroup[0] + len(rgroup))), "a result group is a power of two of consecutive banks, interleaved map"
            assert group is not None and not set(group) & set(rgroup), "the operands must leave the result banks free"
            rcur, rg = 0, rgroup
        else:
            assert not swz and (group is None or l0["MAP"] == 0)
            rcur, rg = align(cur, slot), group
            if rg is not None:
                assert len(rg) & (len(rg) - 1) == 0 and rg == list(range(rg[0], rg[0] + len(rg)))
        r0 = rcur
        for t in results["regions"]:
            P[("R", t["block"])] = dict(t, base=rcur, stride=slot, size=slot * t["rows"], group=rg, swizzle=False)
            rcur += slot * t["rows"]
        for t in tensors:
            if t.get("src") is not None:
                rp = P[("R", results["of"][t["src"]])]
                assert slot == bus and rp["elem"] == ELEM and (rp["rows"], rp["cols"]) == (t["rows"], t["cols"]), "a chained A block is a BF16 result region with one row per beat"
                P[("A", t["block"])] = dict(t, base=rp["base"], stride=slot, size=rp["size"], group=rg, swizzle=False, alias=("R", rp["block"]))
        rinfo = dict(row_slot_bytes=slot, bytes_allocated=rcur - r0, payload_bytes=sum(t["payload_bytes"] for t in results["regions"]), regions=len(results["regions"]), group=rgroup,
                     first_word=r0 // WB, words_used=(rcur - r0) // WB, separate_space=rgroup is not None)
        if rgroup is None:
            cur = rcur
    used_words = math.ceil(cur / WB) - base_word
    fits = used_words <= cap_words
    if rinfo and rgroup is not None:
        fits = fits and rinfo["words_used"] <= l0["DEPTH"] * len(rgroup)
    own = [t for t in tensors if t.get("src") is None]
    return dict(policy=policy, placements=P, bytes_allocated=op_bytes, payload_bytes=sum(t["payload_bytes"] for t in own), words_used=used_words,
                capacity_words=int(cap_words), fits=fits, utilization=sum(t["payload_bytes"] for t in own) / max(1, op_bytes),
                share_of_capacity=used_words / cap_words, group=group, l0=l0, WB=WB, results=rinfo)


def resmap(lay, results, jobs) -> dict:
    """The result writer's destinations: {tiles: {tile: {base (logical word of row 0), stride (words), nbytes, banks: [[bank of every word] per row]}}, glg, g0, deps}.
    The writer maps logical word u to the physical word (u >> glg) * banks + g0 + (u mod 2^glg); without a group that is u itself."""
    WB, l0 = lay["WB"], lay["l0"]
    grp = lay["results"]["group"] if lay["results"]["separate_space"] else None
    anyp = next(pl for k, pl in lay["placements"].items() if k[0] == "R")
    g = anyp["group"]
    glg, g0 = (int(math.log2(len(g))), g[0]) if g is not None else (int(math.log2(l0["NB"])), 0)
    assert g is not None or l0["NB"] & (l0["NB"] - 1) == 0
    T = {}
    for j in jobs:
        pl = lay["placements"][("R", results["of"][j["tile"]])]
        nby = pl["elem"] * j["n"]
        nw = -(-nby // WB)
        rows = []
        for r in range(j["m"]):
            words = [_phys(pl["base"] // WB + r * (pl["stride"] // WB) + i, l0, pl["group"], False) for i in range(nw)]
            rows.append([(w % l0["NB"]) if l0["MAP"] == 0 else (w // l0["DEPTH"]) for w in words])
        T[j["tile"]] = dict(base=pl["base"] // WB, stride=pl["stride"] // WB, nbytes=nby, words=nw, banks=rows, region=pl["block"])
    deps = {("A", j["a"]): j["src"] for j in jobs if j.get("src") is not None}
    return dict(tiles=T, glg=glg, g0=g0, deps=deps, format=results["format"])


def write_resmap(rm, path):
    """the file tb/mx/tb_mxs.sv reads with +resmap: R tile base stride nbytes; D kind block producer-tile"""
    with open(path, "w") as fh:
        for t, d in sorted(rm["tiles"].items()):
            fh.write(f"R {t} {d['base']} {d['stride']} {d['nbytes']}\n")
        for (kind, blk), src in sorted(rm["deps"].items()):
            fh.write(f"D {kind} {blk} {src}\n")


def _beats_of(pl, ct):
    """byte extents (offset in the tensor's layout, bytes) of the beats of one block, in the feeder's order"""
    bw, pf = ct["feeder"]["bus_elements"], ct["feeder"]["b_rows_per_beat"]
    out = []
    if pl["kind"] == "A":
        aw = min(bw, ct["array"]["KMAX"])
        for r in range(pl["rows"]):
            for s in range(math.ceil(pl["cols"] / aw)):
                out.append((r * pl["stride"] + s * aw * ELEM, ELEM * min(aw, pl["cols"] - s * aw)))
    else:
        rb = max(1, min(pf, bw // pl["slot"]))
        for k in range(0, pl["rows"], rb):
            out.append((k * pl["stride"], ELEM * pl["slot"] * min(rb, pl["rows"] - k)))
    return out


def schedule(lay, ct) -> dict:
    """-> {(kind, block): [beat]}; beat = dict(words=[physical word addresses], shift, nbytes, banks=[...])."""
    WB, l0 = lay["WB"], lay["l0"]
    S, viol = {}, []
    nl = ct["reader"]["lanes"]
    fixed = "only" in ct["reader"]["lane_wiring"]
    for key, pl in lay["placements"].items():
        if pl["kind"] == "R":
            continue
        L = []
        for off, nby in _beats_of(pl, ct):
            a = pl["base"] + off
            w0, w1 = a // WB, (a + nby - 1) // WB
            words = [_phys(u, l0, pl["group"], pl["swizzle"]) for u in range(w0, w1 + 1)]
            banks = [(w % l0["NB"]) if l0["MAP"] == 0 else (w // l0["DEPTH"]) for w in words]
            L.append(dict(words=words, shift=a % WB, nbytes=nby, banks=banks))
            if len(words) > nl:
                viol.append(f"{key}: a beat needs {len(words)} words, the reader has {nl} lanes")
            if fixed and (a % WB or any(b % nl != i for i, b in enumerate(banks))):
                viol.append(f"{key}: beat at byte {a} is not aligned to the fixed lane wiring")
        S[key] = L
    return dict(beats=S, violations=sorted(set(viol)))


def estimate(sched, ct, write_words_per_cycle=0.0, write_banks=None) -> dict:
    """Bank conflicts of a schedule without simulating. A beat whose words fall into the same bank n times needs n cycles
    of that bank. With single-port banks a writer takes its share of the banks it writes."""
    l0 = ct["l0"]
    NB, acc = l0["banks"], 1.0 / l0["accesses_per_bank_per_cycle"]
    per_bank = [0] * NB
    beats = extra = words = mis = 0
    worst = 1
    for L in sched["beats"].values():
        for b in L:
            beats += 1; words += len(b["words"]); mis += bool(b["shift"])
            mult = {}
            for k in b["banks"]:
                mult[k] = mult.get(k, 0) + 1; per_bank[k] += 1
            m = max(mult.values())
            worst = max(worst, m); extra += m - 1
    load = [x / beats for x in per_bank] if beats else [0] * NB      # word reads per beat on each bank
    wr = [0.0] * NB
    if write_words_per_cycle and l0["bank_port_type"] == "SP":
        wb = write_banks if write_banks is not None else list(range(NB))
        for k in wb:
            wr[k] = write_words_per_cycle / len(wb)
    # Beats leave in order, so a beat with n words in one bank costs n cycles of the stream (serial); across beats the
    # reader overlaps requests, so the stream is also bound by the busiest bank's share of the port time left by the writer.
    serial = acc * (beats + extra) / beats if beats else 1.0
    bank = max([0.0] + [load[k] * acc / max(1e-9, 1.0 - wr[k] * acc) for k in range(NB) if load[k] > 0])
    cyc = max(1.0, serial, bank)
    return dict(beats=beats, words=words, words_per_beat=words / beats if beats else 0, beats_not_word_aligned=mis, extra_cycles_same_bank=extra, worst_words_in_one_bank=worst,
                bank_load_words_per_beat=[round(x, 4) for x in load], sustainable_beats_per_cycle=1.0 / cyc, cycles_per_beat=cyc, violations=sched["violations"])


def image(lay, blocks) -> dict:
    """blocks: {(kind, block): rows of element values (uint16)} -> {physical word address: bytes(WB)}"""
    WB, l0 = lay["WB"], lay["l0"]
    mem = {}
    for key, pl in lay["placements"].items():
        if pl["kind"] == "R":                      # a result region starts with stale data (never zero: a read before the commit must be visible)
            for a in range(pl["base"], pl["base"] + pl["size"]):
                u, o = divmod(a, WB)
                mem.setdefault(_phys(u, l0, pl["group"], False), bytearray(WB))[o] = 0xA5 ^ (a * 29 & 0xFF) | 1
            continue
        if pl.get("alias"):
            continue
        rows = blocks[key]
        for r, row in enumerate(rows):
            a = pl["base"] + r * pl["stride"]
            for c, v in enumerate(row):
                for i, byte in enumerate((int(v) & 0xFF, (int(v) >> 8) & 0xFF)):
                    u, o = divmod(a + ELEM * c + i, WB)
                    w = _phys(u, l0, pl["group"], pl["swizzle"])
                    mem.setdefault(w, bytearray(WB))[o] = byte
    return mem


def write_files(sched, mem, sched_path, img_path, WB):
    """the two files tb/mx/tb_mxs.sv reads: +sched (S kind block beat nw shift nbytes addr...) and +l0img (W addr hex, most significant byte first)"""
    with open(sched_path, "w") as fh:
        for (kind, blk), L in sorted(sched["beats"].items()):
            for i, b in enumerate(L):
                fh.write(f"S {kind} {blk} {i} {len(b['words'])} {b['shift']} {b['nbytes']} " + " ".join(str(w) for w in b["words"]) + "\n")
    with open(img_path, "w") as fh:
        for w in sorted(mem):
            fh.write(f"W {w} {bytes(reversed(mem[w])).hex()}\n")
