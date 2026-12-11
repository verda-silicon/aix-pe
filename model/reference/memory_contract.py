"""Executable reference of the memory subsystem interface contract (spec/memory_contract.yaml, spec/dma_descriptor.yaml; docs/15 to 17).

    address mapping     l0_bank(w, hw), region_word(u, glg, g0, hw), byte_address(a, hw), check_region(...)
    DMA descriptor      pack / unpack / validate (version 1)
    physical link       PhysicalLink: a sender that obeys the link contract (never offers more than the width)
    check_log           a transaction log of the protocol benches (sim/cpp/proto_sim.cpp, sim/sv/protocol/tb_proto.sv) against the contract

Evidence class of what is computed here: FUNCTIONAL-SIMULATED (a reference, not hardware).
"""
import os

import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CONTRACT = yaml.safe_load(open(os.path.join(ROOT, "spec", "memory_contract.yaml")))
DESCRIPTOR = yaml.safe_load(open(os.path.join(ROOT, "spec", "dma_descriptor.yaml")))


class ContractError(ValueError):
    pass


def _log2(x):
    if x < 1 or x & (x - 1):
        raise ContractError(f"{x} is not a power of two")
    return x.bit_length() - 1


# ---------------------------------------------------------------- addressing
def l0_words(hw):
    return hw["L0NB"] * hw["L0DEPTH"]


def l0_address_bits(hw):
    return max(1, (l0_words(hw) - 1).bit_length())


def l0_bank(w, hw):
    """word address -> (bank, index in the bank)"""
    if not 0 <= w < l0_words(hw):
        raise ContractError(f"word address {w} outside L0 (0 .. {l0_words(hw) - 1})")
    return (w % hw["L0NB"], w // hw["L0NB"]) if hw.get("L0MAP", 0) == 0 else (w // hw["L0DEPTH"], w % hw["L0DEPTH"])


def l0_word(bank, index, hw):
    """the inverse of l0_bank"""
    if not (0 <= bank < hw["L0NB"] and 0 <= index < hw["L0DEPTH"]):
        raise ContractError(f"bank {bank} / index {index} outside L0")
    return index * hw["L0NB"] + bank if hw.get("L0MAP", 0) == 0 else bank * hw["L0DEPTH"] + index


def region_word(u, glg, g0, hw):
    """logical word u of a region of 2^glg consecutive banks starting at bank g0 -> word address"""
    nb = hw["L0NB"]
    if glg > _log2(nb) or g0 + (1 << glg) > nb or g0 < 0:
        raise ContractError(f"region of 2^{glg} banks from bank {g0} does not fit {nb} banks")
    if u < 0:
        raise ContractError("negative logical word")
    w = (u >> glg) * nb + g0 + (u & ((1 << glg) - 1))
    if w >= l0_words(hw):
        raise ContractError(f"logical word {u} of region (glg {glg}, g0 {g0}) is word {w}, beyond L0")
    return w


def byte_address(a, hw):
    """byte address in L0 -> (word address, byte offset in the word, mask bit of that byte)"""
    if not 0 <= a < l0_words(hw) * hw["L0WB"]:
        raise ContractError(f"byte address {a} outside L0")
    return a // hw["L0WB"], a % hw["L0WB"], (a % hw["L0WB"]) // hw.get("L0MASKG", 1)


def check_transfer(byte_base, nbytes, hw):
    """a transfer must start on a word boundary; its last word may be partial -> (first word, words, bytes in the last word)"""
    if byte_base % hw["L0WB"]:
        raise ContractError(f"transfer at byte {byte_base} is not word aligned ({hw['L0WB']} bytes): unaligned transfers are rejected by the contract")
    if nbytes < 1:
        raise ContractError("empty transfer")
    words = -(-nbytes // hw["L0WB"])
    if byte_base // hw["L0WB"] + words > l0_words(hw):
        raise ContractError("transfer runs beyond L0")
    return byte_base // hw["L0WB"], words, nbytes - (words - 1) * hw["L0WB"]


def mask_for(nbytes_in_word, hw):
    """write mask of a word of which the first n bytes are written (MASKG-byte groups)"""
    g = hw.get("L0MASKG", 1)
    return (1 << (-(-nbytes_in_word // g))) - 1


def region_words(base, words, glg, g0, hw):
    """the word addresses a descriptor writes, in order; raises if the region is illegal"""
    if words < 1:
        raise ContractError("a descriptor names at least one word")
    out = [region_word(base + i, glg, g0, hw) for i in range(words)]
    if len(set(out)) != len(out):
        raise ContractError("region maps two logical words to one address")
    return out


# ---------------------------------------------------------------- descriptor
FIELDS = {f["name"]: f for f in DESCRIPTOR["fields"]}


def pack(d):
    v = 0
    for n, f in FIELDS.items():
        x = d.get(n, 1 if n == "version" else 255 if n == "dependency_id" else 0)
        if not 0 <= x < (1 << f["width"]):
            raise ContractError(f"descriptor field {n} = {x} does not fit {f['width']} bits")
        if "legal" in f and x not in f["legal"]:
            raise ContractError(f"descriptor field {n} = {x}: only {f['legal']} is defined in version {DESCRIPTOR['version']}")
        v |= x << f["lsb"]
    return v


def unpack(v):
    return {n: (v >> f["lsb"]) & ((1 << f["width"]) - 1) for n, f in FIELDS.items()}


def validate(d, hw):
    """-> the word addresses of the transfer; raises ContractError for anything the contract rejects"""
    if unpack(pack(d))["version"] != DESCRIPTOR["version"]:
        raise ContractError("descriptor version")
    if d["destination_address"] >= (1 << l0_address_bits(hw)):
        raise ContractError("destination address wider than the L0 address")
    return region_words(d["destination_address"], d["transfer_length"], d.get("region_glg", 0), d.get("region_g0", 0), hw)


def rtl_ports(d):
    """the fields l0_dma takes"""
    return {f["port"]: d.get(n, 0) for n, f in FIELDS.items() if f["status"] == "rtl"}


# ---------------------------------------------------------------- physical link
class PhysicalLink:
    """A sender on the DMA link that obeys the contract: per cycle it offers at most `width` words (never a burst beyond the width).
    kind: steady | gated (on / period) | credit (bursty production into an upstream queue). pattern(n) -> what the sender has available in each
    of n cycles; the driver adds the closed-loop rule of the contract: words offered and not taken stay offered (CT4), also when a window closes."""

    def __init__(self, width, kind="steady", on=1, period=1, burst=None, queue=None, draws=None):
        self.width, self.kind, self.on, self.period, self.burst, self.queue, self.draws = width, kind, on, period, burst or width, queue or 4 * width, draws

    def pattern(self, n):
        out, q = [], 0
        for c in range(n):
            if self.kind == "steady":
                o = self.width
            elif self.kind == "gated":
                o = self.width if (c % self.period) < self.on else 0
            elif self.kind == "credit":
                q = min(self.queue, q + (self.burst if (c % self.period) < self.on else 0))
                o = min(self.width, q); q -= o
            elif self.kind == "random":
                o = self.draws[c % len(self.draws)] % (self.width + 1)
            else:
                raise ContractError(self.kind)
            assert o <= self.width
            out.append(o)
        return out


# ---------------------------------------------------------------- transaction log of the protocol benches
def parse_stimulus(path):
    E, cfg = [], dict(lkpw=1, maxcyc=100000)
    for line in open(path):
        f = line.split()
        if not f:
            continue
        c = f[0]
        if c == "C":
            cfg.update(zip(("lkpw", "prw", "pdm", "pgc", "pgi", "vl"), map(int, f[1:7])))
        elif c == "Z":
            cfg["maxcyc"] = int(f[1])
        elif c == "E":
            E.append(dict(pat=[], D=[], W=[], X=[], G=[], reset=None))
        elif c == "P":
            E[-1]["pat"] = [int(x) for x in f[2:2 + int(f[1])]]
        elif c == "D":
            E[-1]["D"].append(dict(zip(("nb", "base", "words", "glg", "g0"), map(int, f[1:6]))))
        elif c == "W":
            E[-1]["W"].append(f[1].lower())
        elif c == "X":
            E[-1]["X"].append(dict(nb=int(f[1]), addr=int(f[2]), data=f[3].lower()))
        elif c == "G":
            E[-1]["G"].append(dict(zip(("nb", "op", "s0", "s1", "d", "words", "crit", "dep"), map(int, f[1:9]))))
        elif c == "R":
            E[-1]["reset"] = (int(f[1]), int(f[2]))
    return cfg, E


def check_log(stim_path, log_path, hw, expect_hazards=False, expect_sender_over_width=False):
    """-> dict(violations=[...], ...). Every rule checked here is named by its identifier in spec/memory_contract.yaml."""
    cfg, E = parse_stimulus(stim_path)
    V, ev, mem_final, proto, end = [], [], {}, {}, None
    for line in open(log_path):
        f = line.split()
        if f[0] == "M":
            mem_final[int(f[1])] = f[2]
        elif f[0] == "PROTO":
            proto[int(f[1])] = (int(f[2]), int(f[3]))
        elif f[0] == "end":
            end = int(f[1])
        else:
            ev.append(f)
    WB, nwl = hw["L0WB"], (hw["C"] * 4 + hw["L0WB"] - 1) // hw["L0WB"]
    c_dma, c_gvu, c_ext = 1, 2 if hw["GVU"] else None, 2 + hw["DMA"] + hw["GVU"] - 1 + 0
    c_ext = 1 + hw["DMA"] + hw["GVU"]
    zero = "0" * (2 * WB)
    mem, pending = {}, []            # model memory: a write committed in cycle c is visible to a read granted in cycle c + 1 or later
    e, di, lsent, ndone, xi, in_reset_until = 0, 0, 0, 0, 0, -1
    exp = {}                         # DMA: address -> (data, descriptor) of the accepted, incomplete descriptors
    dq = []                          # accepted descriptors in order: [index, words left]
    woff = 0                         # stream offset of the next accepted descriptor's first word
    grants = {}                      # (cycle, lane order) of read grants, for the data check
    rdq = []                         # read grants in order: (cycle, addr, hazard)
    stats = dict(descriptors_accepted=0, descriptors_completed=0, dma_words_committed=0, link_words_accepted=0, external_writes=0, vector_reads=0, vector_writes=0, hazards=0, resets=0, max_link_words_per_cycle=0, cycles=end)
    hazards, last_cycle, done_cycle, held = [], 0, {}, 0
    by_cycle = {}
    for f in ev:
        by_cycle.setdefault(int(f[1]), []).append(f)
    for c in sorted(by_cycle):
        evs = by_cycle[c]
        if c <= in_reset_until:
            V.append(f"cycle {c}: {evs[0][0]} during reset")
        wr_now = {int(f[3]) for f in evs if f[0] == "wr"}
        for f in evs:
            k = f[0]
            if k == "reset":
                ln = int(f[2]); in_reset_until = c + ln - 1; stats["resets"] += 1
                if E[e]["reset"] != (c, ln):
                    V.append(f"cycle {c}: reset not in the stimulus")
                e += 1; di = lsent = ndone = xi = woff = 0; exp, dq, rdq, done_cycle = {}, [], [], {}
            elif k == "dacc":
                i = int(f[2])
                if i != di or i >= len(E[e]["D"]):
                    V.append(f"cycle {c}: descriptor {i} accepted, {di} expected (RV1 / ordering)"); continue
                d = E[e]["D"][i]
                if c < d["nb"]:
                    V.append(f"cycle {c}: descriptor {i} accepted before it was offered")
                try:
                    addrs = region_words(d["base"], d["words"], d["glg"], d["g0"], hw)
                except ContractError as x:
                    V.append(f"descriptor {i}: {x}"); addrs = []
                for j, a in enumerate(addrs):
                    if a in exp:
                        V.append(f"descriptor {i} overlaps an incomplete descriptor at word {a}")
                    exp[a] = (E[e]["W"][woff + j], i)
                dq.append([i, d["words"]]); woff += d["words"]; di += 1; stats["descriptors_accepted"] += 1
                if len(dq) > 3:
                    V.append(f"cycle {c}: {len(dq)} descriptors outstanding (CP4)")
            elif k == "ltake":
                n = int(f[2]); stats["link_words_accepted"] += n; stats["max_link_words_per_cycle"] = max(stats["max_link_words_per_cycle"], n)
                off = E[e]["pat"][c % len(E[e]["pat"])] if E[e]["pat"] else 0
                off = max(min(off, len(E[e]["W"]) - lsent), held)      # an offer is held until taken (CT4): never fewer than what was left over
                if n > cfg["lkpw"]:
                    V.append(f"cycle {c}: {n} words accepted on a link of width {cfg['lkpw']} (CT2)")
                if n > off:
                    V.append(f"cycle {c}: {n} words accepted, {off} offered (CT1)")
                lsent += n
            elif k == "wr":
                cl, a, data = int(f[2]), int(f[3]), f[4]
                if cl == c_dma:
                    stats["dma_words_committed"] += 1
                    if a not in exp:
                        V.append(f"cycle {c}: DMA committed word {a}, which no outstanding descriptor names (CP2)")
                    else:
                        want, i = exp.pop(a)
                        if want != data:
                            V.append(f"cycle {c}: DMA data at word {a} (data integrity)")
                        if not dq or dq[0][0] != i:
                            V.append(f"cycle {c}: a word of descriptor {i} committed while descriptor {dq[0][0] if dq else None} is the oldest (CP3)")
                        else:
                            dq[0][1] -= 1
                elif cl == c_ext:
                    stats["external_writes"] += 1
                    if xi >= len(E[e]["X"]) or E[e]["X"][xi]["addr"] != a or E[e]["X"][xi]["data"] != data or c < E[e]["X"][xi]["nb"]:
                        V.append(f"cycle {c}: external write {xi} (RV / ordering)")
                    xi += 1
                else:
                    stats["vector_writes"] += 1
                pending.append((c, a, data))
            elif k == "ddone":
                stats["descriptors_completed"] += 1
                if not dq:
                    V.append(f"cycle {c}: completion without an outstanding descriptor (CP1)")
                else:
                    i, left = dq.pop(0)
                    done_cycle[i] = c
                    if left != 0:
                        V.append(f"cycle {c}: descriptor {i} completed with {left} words not committed (CP1)")
                    if not any(g[0] == "wr" and int(g[2]) == c_dma for g in evs):
                        V.append(f"cycle {c}: completion in a cycle without a commit (CP1)")
            elif k == "gacc":
                i = int(f[2]); stats["dependent_releases"] = stats.get("dependent_releases", 0)
                if i < len(E[e]["G"]) and E[e]["G"][i].get("dep", -1) >= 0:
                    stats["dependent_releases"] += 1
                    if done_cycle.get(E[e]["G"][i]["dep"], 1 << 30) >= c:
                        V.append(f"cycle {c}: vector operation {i} released before the completion of DMA descriptor {E[e]['G'][i]['dep']} (MO5)")
            elif k == "rd":
                a = int(f[2]); stats["vector_reads"] += 1
                hz = a in wr_now
                if hz:
                    hazards.append((c, a)); stats["hazards"] += 1
                rdq.append((c, a, hz, mem.get(a, zero)))
            elif k == "rdata":
                # responses come back RLAT cycles after the grant; within a cycle in lane order = grant order of that cycle (lanes are served lowest first)
                g = next((x for x in rdq if x[0] == c - hw["L0RLAT"]), None)
                if g is None:
                    V.append(f"cycle {c}: read response without a grant {hw['L0RLAT']} cycles earlier")
                else:
                    rdq.remove(g)
                    if not g[2] and f[3] != g[3]:
                        V.append(f"cycle {c}: read of word {g[1]} granted in cycle {g[0]} returned {f[3]}, the contract says {g[3]} (MO2)")
            elif k == "hol":
                stats["head_of_line_cycles"] = stats.get("head_of_line_cycles", 0) + 1
            elif k == "timeout":
                V.append(f"timeout at cycle {c}")
        # what the sender offered in this cycle and the ingress did not take stays offered in the next one
        if c > in_reset_until and e < len(E):
            o_ = E[e]["pat"][c % len(E[e]["pat"])] if E[e]["pat"] else 0
            taken = sum(int(f[2]) for f in evs if f[0] == "ltake")
            held = min(hw.get("INGNI", 16), max(min(o_, len(E[e]["W"]) - (lsent - taken)), held)) - taken
        else:
            held = 0
        for (cc, a, data) in pending:      # commits of this cycle become visible to reads granted from the next cycle on
            mem[a] = data
        pending = []
        last_cycle = c
    if exp:
        if E[-1]["reset"] is None and e == len(E) - 1:
            V.append(f"{len(exp)} words of accepted descriptors were never committed (no loss)")
    if e == len(E) - 1 and (di != len(E[e]["D"]) or dq):
        V.append(f"last epoch: {di} of {len(E[e]['D'])} descriptors accepted, {len(dq)} incomplete")
    if e == len(E) - 1 and xi != len(E[e]["X"]):
        V.append(f"last epoch: {xi} of {len(E[e]['X'])} external writes committed")
    bad = [a for a in range(l0_words(hw)) if mem_final.get(a) != mem.get(a, zero)]
    if bad:
        V.append(f"final memory: {len(bad)} words differ from the committed writes (first: word {bad[0]})")
    over = any(v > cfg["lkpw"] for ep in E for v in ep["pat"])
    if over and not expect_sender_over_width:
        V.append("the sender offers more words in a cycle than the link is wide (physical link contract)")
    if hazards and not expect_hazards:
        V.append(f"{len(hazards)} same-address read / write collisions (MO1), first at cycle {hazards[0][0]} word {hazards[0][1]}")
    mon = {i: v for i, (n, v) in proto.items() if v}
    if mon:
        V.append(f"RTL contract monitors report violations on channels {sorted(mon)}")
    stats.update(monitor_transfers={i: n for i, (n, v) in proto.items() if n}, monitor_violations=mon, sender_over_width=over, hazard_list=hazards[:8])
    return dict(violations=V, passed=not V, **stats)
