#!/usr/bin/env python3
"""Protocol scenarios of PE-1.5 stage d (experiment XD2; docs/61 section 4, docs/65 section 9): validated configuration and region ownership on the closed path.

    python3 tools/pe1_5d_protocol.py [scenario ...] [--only-cpp] [--point NAME]      -> results/pe1_5d/protocol/

For every hardware point and scenario a stimulus file is written here; the C++ driver sim/cpp/own_proto_sim.cpp and the SystemVerilog bench
sim/sv/protocol/tb_own.sv replay it on the same top (rtl/matrix_subsystem_top.sv, L1CFGV = 1, L1OWN = 1); the two transaction logs must be identical byte
for byte; and the log is checked against the EXPECTATIONS of the scenario, which are written here from the contract (docs/60), clause by clause: the answer
of every control operation, the code of every request, the outcome of every descriptor, the memories at the end. The matrix engine is idle.
Every scenario names the obligation rows (FD..) and clauses it is a directed test of. Two scenarios show an EXPECTED ALIAS: what happens when a token
holder does not discard a token as clause TK-2 requires (the hardware cannot tell; docs/65 section 4).
"""
import filecmp, hashlib, json, os, shutil, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
import gen_params as GP, pe_run as P  # noqa: E402

OUT = os.path.join(ROOT, "results", "pe1_5f2" if "--f2" in sys.argv else "pe1_5f" if "--f" in sys.argv else "pe1_5d1", "protocol")      # results/pe1_5d/protocol is the closed record of stage d (review stop 3)
DEV = GP.load(os.path.join(ROOT, "config", "pe14c_dev.yaml"))["rtl"]
OWN = dict(L1CFGV=1, L1OWN=1)
BASE = {
    "dev_4_entries_gw2": dict(OWN, L1OWNR=4, L1OWNGW=2),                                                # the closed development point; a small generation width so that it wraps
    "1rw_latency_2_8_entries_bypass": dict(OWN, L1OWNR=8, L1OWNGW=2, L1TP=0, L1RLAT=2, L1NB=4, L1DEPTH=4096, DOBYP=1, DIOQ=4),
}
# PE-1.5d.1: every hardware point in the four combinations of the registered interfaces (docs/60 section 18.2); "comb" is the reference of stage d
MODES = {"comb": {}, "pr": dict(L1OWNPR=1), "rc": dict(L1OWNRC=1), "pr_rc": dict(L1OWNPR=1, L1OWNRC=1)}
STAGE_F = "--f" in sys.argv      # PE-1.5 stage f: the registered request boundary (docs/60 section 19), alone and with registered control -> results/pe1_5f/protocol
if STAGE_F:
    MODES = {"rb": dict(L1OWNRB=1), "rc_rb": dict(L1OWNRC=1, L1OWNRB=1)}
STAGE_F2 = "--f2" in sys.argv      # PE-1.5 stage f.2 (docs/81): the candidate (registered control) at the reduced scale, at read latency 4 and with L1ORG = 1; the boundary with a client that changes its request -> results/pe1_5f2/protocol
POINTS = {f"{b}__{m}": dict(v, **mv) for b, v in BASE.items() for m, mv in MODES.items()}
if STAGE_F2:
    B0 = next(iter(BASE.values())); RCM = dict(L1OWNRC=1)
    POINTS = {"candidate": dict(B0, **RCM), "candidate_latency_4": dict(B0, L1RLAT=4, **RCM), "candidate_1rw_latency_4": dict(B0, L1TP=0, L1RLAT=4, **RCM), "candidate_org1": dict(B0, L1ORG=1, **RCM),
              "candidate_org1_latency_4": dict(B0, L1ORG=1, L1RLAT=4, **RCM), "boundary_rc_rb": dict(B0, L1OWNRB=1, **RCM), "boundary_rc_rb_latency_4": dict(B0, L1OWNRB=1, L1RLAT=4, **RCM)}
ACQ, SEAL, REL, QRY = 0, 1, 2, 3
OWNER, STATE, TOKEN, BOUNDS, OVERLAP, BUSY, INUSE = 8, 9, 10, 11, 12, 13, 14
FREE, WRITING, SEALED, RETIRING = 0, 1, 2, 3
OK, ABORTED, DENIED = 0, 1, 3


def hexw(b):
    return bytes(b)[::-1].hex()


def wdata(ident, i, WB):
    """word i of port 1's write with this identifier, as both benches make it"""
    return bytes((ident * 31 + i * 7 + b + 1) & 255 for b in range(WB))


class Log:
    def __init__(self, lines, hw):
        self.L = [l.split() for l in lines]; self.hw = hw
    def ev(self, k):
        return [l for l in self.L if l[0] == k]
    def ra(self, i):
        """the cycle in which control operation i was accepted"""
        return next(int(l[1]) for l in self.ev("ra") if int(l[2]) == i)
    def rc(self, i):
        """(cycle of the answer, err, code, state, generation) of control operation i"""
        r = [l for l in self.ev("rc") if int(l[2]) == i]
        return tuple(int(x) for x in (r[0][1], r[0][3], r[0][4], r[0][5], r[0][6])) if r else None
    def xq(self, i):
        r = [l for l in self.ev("xq") if int(l[2]) == i]
        return (int(r[0][1]), int(r[0][3])) if r else None
    def iout(self):
        return [(int(l[2]), int(l[3])) for l in self.ev("iout")]
    def oout(self):
        return [(int(l[2]), int(l[3]), int(l[4])) for l in self.ev("oout")]
    def l0(self, a):
        return next(l[2] for l in self.ev("M") if int(l[1]) == a)
    def l1(self, word):
        WB = self.hw["L0WB"]; m = {int(l[1]): int(l[2], 16) for l in self.ev("L")}
        return bytes(m.get(word * WB + b, 0) for b in range(WB))
    def states(self, entry):
        """the successive states of a table entry"""
        s, out = FREE, [FREE]      # after the reset every entry is FREE
        for l in self.ev("own"):
            v = (int(l[2], 16) >> (2 * entry)) & 3
            if v != s:
                out.append(v); s = v
        return out
    def gens(self, entry):
        g = self.hw["L1OWNGW"]
        return [(int(l[3], 16) >> (g * entry)) & ((1 << g) - 1) for l in self.ev("own")]
    def cyc(self, k, pred=lambda l: True):
        return [int(l[1]) for l in self.ev(k) if pred(l)]


def scenarios(hw):
    WB, NB, N = hw["L0WB"], hw["L0NB"], hw["L0NB"] * hw["L0DEPTH"]
    lg = NB.bit_length() - 1
    CAP = hw["L1NB"] * hw["L1DEPTH"]
    RW = max(1, (hw["L1OWNR"] - 1).bit_length()); GW = hw["L1OWNGW"]
    RBm = hw.get("L1OWNRB", 0)      # the registered request boundary: a request is answered one cycle after it is first offered, like PR, and at most every second cycle
    PR, RC = hw.get("L1OWNPR", 0) or RBm, hw.get("L1OWNRC", 0)      # a request is accepted PR cycles after it is first offered; a control operation is linearized RC cycles after its acceptance
    tok = lambda e, g: e | ((g % (1 << GW)) << RW)
    pre = {a: bytes(((a * 5 + b * 3) & 0xFF) | 1 for b in range(WB)) for a in range(N)}      # all of L0 nonzero before the run
    S = {}

    def add(name, rows, what, K=None, G=(), X=(), I=(), O=(), R=(), F=(), checks=(), maxcyc=4000, settle=16, alias=False):
        K = [(1, 0, 0, CAP, 0), (1, 1, 0, CAP, 1)] if K is None else K
        T = ["C 4 0 2 1 3 2 0 1 3 2", f"Z {maxcyc}", f"T {settle} {600 * WB}", "Y 0 0 0 0"] + [f"M {a} {hexw(w)}" for a, w in sorted(pre.items())]
        for k, rowsl in (("K", K), ("G", G), ("X", X), ("I", I), ("O", O), ("R", R), ("F", F)):
            T += [k + " " + " ".join(map(str, r)) for r in rowsl]
        S[name] = dict(rows=rows, what=what, text="\n".join(T) + "\n", checks=list(checks), alias=alias)

    I_ = lambda nb, base, words, l1w, ident, t: (nb, base, words, 0, lg, 0, l1w * WB, ident, t)
    O_ = lambda nb, base, words, l1w, ident, t, seal=0, dep=-1: (nb, base, words, 0, lg, 0, l1w * WB, ident, dep, t, seal)
    Xw = lambda nb, w, words, t, ident: (nb, 1, w * WB, words, t, ident)
    Xr = lambda nb, w, words, t: (nb, 0, w * WB, words, t, 0)
    G_ = lambda nb, op, e, lo=0, hi=0, wr=0, rdm=0, gen=0: (nb, op, e, lo, hi, wr, rdm, gen)
    no_fault = ("no sticky fault, no monitor violation", lambda L: L.ev("FAULT") == [["FAULT", "0", "0"]] and all(l[3] == "0" for l in L.L if l[0].startswith("PROTO")))
    no_abort = ("the link never aborts and has no error", lambda L: not L.ev("ab") and L.ev("LK") == [["LK", "0", "0"]])
    l0_is = lambda base, ident, n: (f"L0 words {base} .. {base + n - 1} hold the words of write {ident}", lambda L: all(L.l0(base + i) == hexw(wdata(ident, i, WB)) for i in range(n)))
    l0_kept = lambda base, n: (f"L0 words {base} .. {base + n - 1} are unchanged", lambda L: all(L.l0(base + i) == hexw(pre[base + i]) for i in range(n)))
    l1_is_l0 = lambda w, base, n: (f"L1 words {w} .. {w + n - 1} hold L0 words {base} ..", lambda L: all(L.l1(w + i) == pre[base + i] for i in range(n)))
    l1_zero = lambda w, n: (f"L1 words {w} .. {w + n - 1} were never written", lambda L: all(L.l1(w + i) == bytes(WB) for i in range(n)))

    # ---- 1
    add("arena_lifecycle", "FD2, FD3, FD7; AQ-1, AQ-2, AQ-4, PM-2, PM-3, VP-1",
        "an operand arena: acquired by the system side, written, read by the PE BEFORE the seal (DENIED, nothing written to L0) while its writer reads its own committed words (allowed: visibility is not permission), sealed, "
        "read by the PE (OK), released; the entry FREE with the next generation",
        G=[G_(8, ACQ, 0, 0, 64, 1, 0b01), G_(90, SEAL, 0, gen=0), G_(200, REL, 0, gen=0), G_(230, QRY, 0)],
        X=[Xw(12, 0, 16, tok(0, 0), 5), Xr(60, 0, 16, tok(0, 0)), Xw(110, 16, 4, tok(0, 0), 6)],
        I=[I_(40, 0, 16, 0, 1, tok(0, 0)), I_(120, 32, 16, 0, 2, tok(0, 0))],
        checks=[("ACQUIRE accepted, generation 0", lambda L: L.rc(0)[1:] == (0, 0, FREE, 0)), ("the refill is accepted", lambda L: L.xq(0)[1] == 0),
                ("the PE's transfer before the seal ends DENIED, the one after it OK", lambda L: L.iout() == [(1, DENIED), (2, OK)]),
                ("the writer's read of its WRITING arena is accepted and returns the committed words", lambda L: L.xq(1)[1] == 0 and [l[2] for l in L.ev("xd")] == [hexw(wdata(5, i, WB)) for i in range(16)]),
                ("a write after the seal is refused STATE", lambda L: L.xq(2)[1] == STATE), ("SEAL and RELEASE accepted", lambda L: L.rc(1)[1] == 0 and L.rc(2)[1] == 0),
                ("the entry: WRITING, SEALED, RETIRING, FREE", lambda L: L.states(0) == [FREE, WRITING, SEALED, RETIRING, FREE]), ("QUERY: FREE, generation 1", lambda L: L.rc(3)[3:] == (FREE, 1)),
                ("no L0 write before the seal", lambda L: min(L.cyc("wr")) > L.rc(1)[0]), l0_kept(0, 16), l0_is(32, 5, 16), no_fault, no_abort])
    # ---- 2
    add("result_arena_seal_by_completion", "FD18; AQ-3, AQ-8, CT-5, PM-6",
        "a result arena written by the PE: a read-out without the flag does not seal; the last one, with the flag, seals at its completion and the drain is accepted only then. Second generation: the arena is RELEASED "
        "while a flagged read-out is outstanding: the read-out completes OK, its seal is refused, the RETIRING arena never returns to SEALED",
        G=[G_(8, ACQ, 1, 100, 228, 0, 0b10), G_(140, REL, 1, gen=0), G_(170, ACQ, 1, 100, 228, 0, 0b10), G_(186, REL, 1, gen=1)],
        X=[Xr(15, 100, 8, tok(1, 0)), Xr(100, 100, 16, tok(1, 0))],
        O=[O_(12, 0, 8, 100, 1, tok(1, 0)), O_(12, 8, 8, 108, 2, tok(1, 0), seal=1), O_(178, 64, 96, 100, 3, tok(1, 1), seal=1)],
        checks=[("outcomes: OK not sealed, OK sealed, OK not sealed (released meanwhile)", lambda L: L.oout() == [(1, OK, 0), (2, OK, 1), (3, OK, 0)]),
                ("the drain before the seal is refused STATE, after it accepted", lambda L: L.xq(0)[1] == STATE and L.xq(1)[1] == 0),
                ("the drain returns the L0 words", lambda L: [l[2] for l in L.ev("xd")] == [hexw(pre[i]) for i in range(16)]),
                ("the RELEASE of the second generation is accepted while read-out 3 is outstanding", lambda L: L.rc(3)[1] == 0 and L.rc(3)[0] < L.cyc("oout", lambda l: l[2] == "3")[0]),
                ("the entry: W, S, R, F, W, R, F: never SEALED in the second generation", lambda L: L.states(1) == [FREE, WRITING, SEALED, RETIRING, FREE, WRITING, RETIRING, FREE]),
                ("the entry is FREE only after read-out 3 completed", lambda L: L.cyc("own")[-1] > L.cyc("odone", lambda l: l[2] == "3")[0]), l1_is_l0(100, 64, 96), no_fault, no_abort])
    # ---- 3
    add("seal_with_another_writer_outstanding", "FD18, FD3; AQ-3",
        "two read-outs into one arena are authorized together; the first carries the seal flag and completes while the second is still writing: nothing is sealed and its outcome says so; a later flagged read-out seals",
        G=[G_(8, ACQ, 0, 300, 428, 0, 0b10)], X=[Xr(140, 300, 4, tok(0, 0))],
        O=[O_(12, 0, 4, 300, 1, tok(0, 0), seal=1), O_(12, 16, 80, 304, 2, tok(0, 0)), O_(100, 100, 4, 400, 3, tok(0, 0), seal=1)],
        checks=[("outcomes: OK not sealed; OK; OK sealed", lambda L: L.oout() == [(1, OK, 0), (2, OK, 0), (3, OK, 1)]),
                ("read-out 2 was authorized before read-out 1 completed", lambda L: L.cyc("kack")[0] > L.cyc("oacc")[1]), ("the entry: WRITING until the last seal", lambda L: L.states(0) == [FREE, WRITING, SEALED]),
                ("the drain after the seal is accepted", lambda L: L.xq(0)[1] == 0), l1_is_l0(300, 0, 4), l1_is_l0(304, 16, 80), l1_is_l0(400, 100, 4), no_fault, no_abort])
    # ---- 4
    add("release_with_a_write_outstanding_and_reuse", "FD4, FD12, FD13, FD14; AQ-4, AQ-5, RG-2, TK-4, CT-3",
        "an arena is RELEASED while a long refill of it is outstanding: the release is accepted at once, the arena RETIRES; an ACQUIRE that overlaps it is refused OVERLAP, one of its entry INUSE; the refill commits all its "
        "words into the retiring range; then the entry is FREE with the next generation, the range is acquired by another entry, and requests with the old token are refused",
        G=[G_(8, ACQ, 0, 0, 128, 1, 0b01), G_(16, REL, 0, gen=0), G_(18, ACQ, 1, 64, 192, 1, 0b01), G_(20, ACQ, 0, 300, 364, 1, 0b01), G_(100, ACQ, 1, 64, 192, 1, 0b01), G_(104, ACQ, 0, 300, 364, 1, 0b01)],
        X=[Xw(12, 0, 128, tok(0, 0), 9), Xw(90, 0, 4, tok(0, 0), 10), Xw(110, 300, 4, tok(0, 0), 11), Xw(114, 300, 4, tok(0, 1), 12)],
        checks=[("the RELEASE is accepted while the refill is outstanding", lambda L: L.rc(1)[1] == 0 and L.rc(1)[0] < L.cyc("xk")[0]),
                ("overlapping ACQUIRE: OVERLAP; ACQUIRE of the retiring entry: INUSE", lambda L: L.rc(2)[1:3] == (1, OVERLAP) and L.rc(3)[1:3] == (1, INUSE)),
                ("after the retirement both are accepted; entry 0 has generation 1", lambda L: L.rc(4)[1] == 0 and L.rc(5)[1] == 0 and L.rc(5)[4] == 1),
                ("the entry is FREE only after the refill's acknowledgment", lambda L: [c for c, l in zip(L.cyc("own"), L.ev("own")) if (int(l[2], 16) & 3) == FREE and c > 16][0] > L.cyc("xk")[0]),
                ("all 128 words of the refill are in the retiring range", lambda L: all(L.l1(i) == wdata(9, i, WB) for i in range(128))),
                ("a write with the old token: STATE while the entry is FREE, TOKEN after it was acquired again; with the new token accepted", lambda L: (L.xq(1)[1], L.xq(2)[1], L.xq(3)[1]) == (STATE, TOKEN, 0)), no_fault, no_abort])
    # ---- 5
    add("manager_flush_with_the_pe_writing", "FD12, FD20; RS-3, PM-6, AQ-5",
        "the manager (port 1) is flushed while a read-out of the PE into its arena is outstanding: the arena retires at once, the PE's read-out is not disturbed and ends OK with every word committed, the entry is FREE "
        "only then; the manager, open again without a new configuration (a port flush keeps the pending one), acquires the range again",
        G=[G_(8, ACQ, 2, 200, 328, 0, 0b10), G_(120, ACQ, 2, 200, 328, 0, 0b10)], O=[O_(12, 0, 120, 200, 1, tok(2, 0), seal=1)], F=[(22, 3)],
        checks=[("the read-out ends OK; its seal is refused (the arena was retiring)", lambda L: L.oout() == [(1, OK, 0)]), ("the entry: WRITING, RETIRING, FREE, WRITING", lambda L: L.states(2) == [FREE, WRITING, RETIRING, FREE, WRITING]),
                ("it retires in the cycle after the manager's port closes", lambda L: L.cyc("own")[1] <= L.cyc("p1", lambda l: l[2] == "0")[0] + 1),
                ("FREE only after the PE's completion", lambda L: L.cyc("own")[2] > L.cyc("odone")[0]), ("the second ACQUIRE is accepted with generation 1", lambda L: L.rc(1)[1] == 0 and L.rc(1)[4] == 1), l1_is_l0(200, 0, 120), no_fault, no_abort])
    # ---- 6
    add("denied_is_isolated", "FD10, FD15, FD16; RF-3, DA-2, DA-4",
        "descriptors with a wrong token between descriptors with the right one, in both directions and pipelined: each ends DENIED, the others OK; a denied read-out reads no L0 word, releases no source and commits "
        "nothing, whether it meets the engine busy or idle; a denied transfer writes no L0 word; the link never aborts",
        G=[G_(8, ACQ, 0, 0, 64, 1, 0b01), G_(40, SEAL, 0, gen=0), G_(8, ACQ, 1, 100, 228, 0, 0b10)],
        X=[Xw(12, 0, 48, tok(0, 0), 3)],
        I=[I_(50, 0, 16, 0, 1, tok(0, 0)), I_(50, 16, 16, 16, 2, tok(0, 1)), I_(50, 32, 16, 32, 3, tok(0, 0)), I_(50, 48, 8, 0, 4, tok(1, 0)), I_(50, 56, 8, 100, 5, tok(0, 0))],
        O=[O_(50, 100, 16, 100, 11, tok(1, 0)), O_(50, 120, 16, 120, 12, tok(1, 1)), O_(50, 140, 16, 140, 13, tok(1, 0)), O_(50, 160, 8, 0, 14, tok(0, 0)), O_(50, 170, 8, 30, 15, tok(1, 0)), O_(200, 180, 8, 100, 16, tok(1, 1))],
        checks=[("transfers: OK, DENIED (TOKEN), OK, DENIED (the PE is no reader of entry 1), DENIED (BOUNDS: outside entry 0)", lambda L: L.iout() == [(1, OK), (2, DENIED), (3, OK), (4, DENIED), (5, DENIED)]),
                ("read-outs: OK, DENIED, OK, DENIED (the PE is no writer of entry 0), DENIED (BOUNDS), and DENIED for one that finds the engine idle", lambda L: L.oout() == [(11, OK, 0), (12, DENIED, 0), (13, OK, 0), (14, DENIED, 0), (15, DENIED, 0), (16, DENIED, 0)]),
                ("L0 reads of the read-out engine: exactly the 32 words of the two authorized read-outs", lambda L: len(L.ev("ord")) == 32), ("source releases: read-outs 11 and 13 only", lambda L: [int(l[2]) for l in L.ev("osr")] == [11, 13]),
                ("L0 writes: exactly the 32 words of the two authorized transfers", lambda L: len(L.ev("wr")) == 32),
                l0_is(0, 3, 16), l0_kept(16, 16), l0_kept(48, 16), l1_is_l0(100, 100, 16), l1_zero(120, 16), l1_is_l0(140, 140, 16), ("L1 words 30 .. 37 keep the refill's words", lambda L: all(L.l1(30 + i) == wdata(3, 30 + i, WB) for i in range(8))), no_fault, no_abort])
    # ---- 7
    add("invalid_configuration_and_boundaries", "FD8, FD17, FD21; CF-1 to CF-7; finding F-1",
        "a limit beyond the capacity is offered before the ports open: rejected, the port stays closed until a valid update (finding F-1: no window the two sides could disagree about). Invalid updates during traffic "
        "change nothing. A descriptor that reaches beyond the capacity is refused at admission, never late. The empty window AT the capacity is valid: the port opens and refuses everything with RANGE. "
        "(Port 1 is the manager here: its flush, needed to change its window, retires its arena, clause RS-3)",
        K=[(1, 0, 0, CAP + 8, 0), (1, 1, 0, CAP, 1), (20, 0, 0, CAP, 0), (60, 0, 0, CAP + 1, 0), (62, 1, 9, 3, 1), (64, 0, CAP + 1, CAP + 1, 0), (150, 1, CAP, CAP, 1), (190, 1, 0, CAP, 1)],
        G=[G_(26, ACQ, 0, CAP - 64, CAP, 1, 0b01), G_(52, SEAL, 0, gen=0), G_(232, QRY, 0)],
        X=[Xw(30, CAP - 64, 32, tok(0, 0), 7), Xw(172, 0, 4, tok(0, 0), 8), Xr(214, CAP - 64, 4, tok(0, 0))],
        I=[I_(56, 0, 32, CAP - 64, 1, tok(0, 0)), I_(70, 40, 8, CAP - 4, 2, tok(0, 0))], F=[(154, 4), (194, 4)],
        checks=[("the updates: invalid, valid, valid, invalid, invalid, invalid, valid (empty at the capacity), valid", lambda L: [int(l[3]) for l in L.ev("cfg")] == [0, 1, 1, 0, 0, 0, 1, 1]),
                ("port 0 opens only after its valid update", lambda L: L.cyc("open", lambda l: l[2] == "1")[0] > 20), ("the transfer during the invalid updates ends OK", lambda L: L.iout() == [(1, OK)]),
                ("the descriptor that leaves the capacity is refused at admission with RANGE", lambda L: [(int(l[2]), int(l[3])) for l in L.ev("ierr")] == [(1, 4)]),
                ("the disabled port refuses with RANGE", lambda L: L.xq(1)[1] == 4), ("the manager's flush retired its arena: afterwards its token is refused STATE and the entry is FREE with generation 1", lambda L: L.xq(2)[1] == STATE and L.rc(2)[3:] == (FREE, 1)),
                ("the arena retired when the manager's port closed, not at the invalid updates", lambda L: L.states(0) == [FREE, WRITING, SEALED, RETIRING, FREE] and L.cyc("own")[2] > 150), l0_is(0, 7, 32), no_fault, no_abort])
    # ---- 8
    add("l1_reset_while_the_pe_survives", "FD6, FD5; RS-4, RS-7, RS-8, TK-2, TK-3",
        "the L1 is reset while the PE holds a token and a transfer is outstanding: the link aborts and the transfer ends ABORTED; every entry is FREE with generation zero; no port opens before a new valid configuration; "
        "the token of generation 1 is refused afterwards (STATE, then TOKEN). EXPECTED ALIAS: a token of generation 0, kept from before the reset against clause TK-2, is accepted again once the entry is acquired and sealed",
        K=[(1, 0, 0, CAP, 0), (1, 1, 0, CAP, 1), (130, 0, 0, CAP, 0), (130, 1, 0, CAP, 1)],
        G=[G_(8, ACQ, 0, 0, 128, 1, 0b01), G_(12, REL, 0, gen=0), G_(20, ACQ, 0, 0, 128, 1, 0b01), G_(70, SEAL, 0, gen=1), G_(150, ACQ, 0, 0, 128, 1, 0b01), G_(180, SEAL, 0, gen=0)],
        X=[Xw(24, 0, 128, tok(0, 1), 4), Xw(154, 0, 16, tok(0, 0), 6)],
        I=[I_(74, 0, 120, 0, 1, tok(0, 1)), I_(140, 128, 8, 0, 2, tok(0, 1)), I_(160, 136, 8, 0, 3, tok(0, 1)), I_(190, 144, 8, 0, 4, tok(0, 0))], R=[(84, 4, 2)], alias=True,
        checks=[("the transfer in progress ends ABORTED; with the stale token DENIED twice; EXPECTED ALIAS: the generation-0 token is accepted", lambda L: L.iout() == [(1, ABORTED), (2, DENIED), (3, DENIED), (4, OK)]),
                ("the link aborted once, without a link error", lambda L: len(L.ev("ab")) == 1 and L.ev("LK") == [["LK", "1", "0"]]),
                ("after the reset the table is empty: every state FREE, every generation zero", lambda L: next(l for l in L.ev("own") if int(l[1]) >= 84)[2:] == ["0", "0"]),
                ("no port opens between the reset and the new configuration", lambda L: all(c > 130 for c in L.cyc("open", lambda l: l[2] == "1")[1:]) and all(c > 130 for c in L.cyc("p1", lambda l: l[2] == "1")[1:])),
                ("the ACQUIRE after the reset returns generation 0", lambda L: L.rc(4)[1] == 0 and L.rc(4)[4] == 0), l0_is(144, 6, 8), no_fault])
    # ---- 9
    add("generation_wraparound", "FD5; TK-2, TK-3",
        "an entry is acquired and released 2^GW times (generation width 2: four times): a token one, two or three generations old is refused TOKEN. EXPECTED ALIAS: the token of the first generation, kept against clause "
        "TK-2, names the fifth generation and is accepted",
        G=[g for k in range(4) for g in (G_(8 + 12 * k, ACQ, 3, 500, 532, 1, 0b01), G_(12 + 12 * k, REL, 3, gen=k))] + [G_(60, ACQ, 3, 500, 532, 1, 0b01)],
        X=[Xw(64, 500, 4, tok(3, 3), 1), Xw(66, 500, 4, tok(3, 2), 2), Xw(68, 500, 4, tok(3, 1), 3), Xw(70, 500, 4, tok(3, 0), 4)], alias=True,
        checks=[("four generations 0 .. 3, then 0 again", lambda L: [L.rc(2 * k)[4] for k in range(5)] == [0, 1, 2, 3, 0]), ("tokens one to three generations old: TOKEN", lambda L: [L.xq(i)[1] for i in range(3)] == [TOKEN] * 3),
                ("EXPECTED ALIAS: the token of the first generation is accepted in the fifth", lambda L: L.xq(3)[1] == 0), no_fault, no_abort])
    # ---- 10
    add("seal_busy_and_same_cycle_release", "FD19, FD3; AQ-2, CT-1, CT-3, CT-6",
        "a SEAL while a refill of the arena is outstanding is refused BUSY and accepted after the acknowledgment. A RELEASE presented in the very cycle in which a new refill of the arena is accepted: both are "
        "accepted, the refill counts as outstanding, commits all its words, and the entry is FREE only after it",
        G=[G_(8, ACQ, 0, 0, 64, 1, 0b01), G_(14, SEAL, 0, gen=0), G_(50, SEAL, 0, gen=0), G_(60, ACQ, 1, 64, 128, 1, 0b01), G_(70 + PR - RC, REL, 1, gen=0)],
        X=[Xw(12, 0, 48, tok(0, 0), 2), Xw(70, 64, 40, tok(1, 0), 3)],
        checks=[("SEAL: BUSY while the refill is outstanding, accepted afterwards", lambda L: L.rc(1)[1:3] == (1, BUSY) and L.rc(2)[1] == 0 and L.rc(1)[0] < L.cyc("xk")[0] < L.rc(2)[0]),
                ("the RELEASE takes effect in the very cycle in which the refill is accepted, and both are accepted", lambda L: L.rc(4)[1] == 0 and L.xq(1)[1] == 0 and L.ra(4) + RC == L.xq(1)[0]),
                ("entry 1: WRITING, RETIRING, FREE only after the refill's acknowledgment", lambda L: L.states(1) == [FREE, WRITING, RETIRING, FREE] and L.cyc("own")[-1] > L.cyc("xk")[1]),
                ("the refill accepted with the RELEASE committed all its words", lambda L: all(L.l1(64 + i) == wdata(3, i, WB) for i in range(40))), no_fault, no_abort])
    # ---- 11
    add("pe_reset_with_regions", "FD6; RS-2, RS-5, OR-5",
        "the PE is reset while its read-out into an arena is outstanding: the L1 side and the region table are not reset; the arena stays WRITING (its writer was reset, its manager was not) until the manager releases it; "
        "the words committed before the reset stay; after the reset the PE writes the arena again with the same token and seals it",
        G=[G_(8, ACQ, 0, 0, 128, 0, 0b10), G_(60, QRY, 0)], O=[O_(12, 0, 120, 0, 1, tok(0, 0), seal=1), O_(70, 128, 16, 0, 2, tok(0, 0), seal=1)], R=[(20, 3, 1)],
        X=[Xr(110, 0, 16, tok(0, 0))],
        checks=[("the entry is still WRITING, generation 0, after the PE's reset", lambda L: L.rc(1)[3:] == (WRITING, 0)), ("the read-out after the reset ends OK and seals", lambda L: L.oout() == [(2, OK, 1)]),
                ("the entry: WRITING, then SEALED: no retirement", lambda L: L.states(0) == [FREE, WRITING, SEALED]), ("the drain returns the words of the second read-out", lambda L: [l[2] for l in L.ev("xd")] == [hexw(pre[128 + i]) for i in range(16)]), no_fault])
    # ---- 12
    add("managing_right_and_control_refusals", "FD1, FD4; AQ-1, AQ-2, AQ-4, CF-8, RG-3",
        "a port without the managing right cannot acquire (OWNER); after a flush and a configuration with the right it can. The refusals of the control channel: an empty or out-of-capacity range (RANGE), a SEAL by a "
        "port that is not the writer (OWNER), a RELEASE with a wrong generation (TOKEN), a SEAL and a RELEASE of a FREE entry (STATE), a second SEAL (STATE), an ACQUIRE of an entry in use (INUSE)",
        K=[(1, 0, 0, CAP, 0), (1, 1, 0, CAP, 0), (30, 1, 0, CAP, 1)], F=[(34, 3)],
        G=[G_(8, ACQ, 0, 0, 64, 1, 0b01), G_(50, ACQ, 0, 64, 64, 1, 0b01), G_(52, ACQ, 0, CAP - 8, CAP + 8, 1, 0b01), G_(54, ACQ, 0, 0, 64, 0, 0b10), G_(56, SEAL, 0, gen=0), G_(58, REL, 0, gen=1), G_(60, SEAL, 1, gen=0),
           G_(62, REL, 1, gen=0), G_(64, ACQ, 0, 100, 164, 1, 0b01), G_(66, ACQ, 1, 100, 164, 1, 0b01), G_(68, SEAL, 1, gen=0), G_(70, SEAL, 1, gen=0), G_(72, REL, 0, gen=0), G_(74, REL, 1, gen=0)],
        checks=[("without the managing right: OWNER", lambda L: L.rc(0)[1:3] == (1, OWNER)), ("an empty range and a range beyond the capacity: RANGE", lambda L: L.rc(1)[1:3] == (1, 4) and L.rc(2)[1:3] == (1, 4)),
                ("with the right: accepted (writer the PE)", lambda L: L.rc(3)[1] == 0), ("SEAL by a port that is not the writer: OWNER", lambda L: L.rc(4)[1:3] == (1, OWNER)), ("RELEASE with a wrong generation: TOKEN", lambda L: L.rc(5)[1:3] == (1, TOKEN)),
                ("SEAL and RELEASE of a FREE entry: STATE", lambda L: L.rc(6)[1:3] == (1, STATE) and L.rc(7)[1:3] == (1, STATE)), ("ACQUIRE of an entry in use: INUSE", lambda L: L.rc(8)[1:3] == (1, INUSE)),
                ("ACQUIRE, SEAL accepted; a second SEAL: STATE", lambda L: L.rc(9)[1] == 0 and L.rc(10)[1] == 0 and L.rc(11)[1:3] == (1, STATE)), ("both released", lambda L: L.rc(12)[1] == 0 and L.rc(13)[1] == 0), no_fault, no_abort])
    # ---- 13 (PE-1.5d.1, FR1, FR3, FR4)
    c0 = 40
    add("release_in_the_cycle_a_request_is_first_offered", "FR1, FR3, FR4; RP-3, CT-3",
        "a refill is first offered in the very cycle in which the RELEASE of its arena takes effect. Combinational check: the refill is accepted in that cycle and counted (CT-3). Registered check: its verdict is "
        "computed in that cycle and is stale at once, the refill is NOT accepted on it and is refused STATE; the entry retires without it and is acquired again by ANOTHER writer; a request with the old "
        "token is then refused",
        G=[G_(8, ACQ, 0, 0, 64, 1, 0b01), G_(c0 - RC, REL, 0, gen=0), G_(c0 + 30, ACQ, 0, 0, 64, 0, 0b10), G_(c0 + 50, QRY, 0)],
        X=[Xw(c0, 0, 8, tok(0, 0), 5), Xw(c0 + 40, 0, 8, tok(0, 0), 6)],
        checks=[("the RELEASE is accepted", lambda L: L.rc(1)[1] == 0),
                ("the refill: accepted in the cycle of the RELEASE (combinational check) or refused STATE on the state the RELEASE left (registered check); never accepted later", lambda L: L.xq(0) == ((c0 + 1, STATE) if RBm else (c0 + 3, STATE) if PR else (c0, 0))),      # registered: the entry changes twice (RETIRING, then FREE with nothing outstanding), a verdict is computed after each, the third is valid
                ("with the registered check nothing of the refill is committed", lambda L: (not PR) or all(L.l1(i) == bytes(WB) for i in range(8))),
                ("the entry is acquired again for another writer; the old token is refused (OWNER: port 1 is no longer its writer)", lambda L: L.rc(2)[1] == 0 and L.rc(2)[4] == 1 and L.xq(1)[1] == OWNER),
                ("QUERY: WRITING, generation 1", lambda L: L.rc(3)[3:] == (WRITING, 1)), no_fault, no_abort])
    # ---- 14 (FR7)
    add("seal_in_the_cycle_a_write_would_be_accepted", "FR7; RC-4, CT-3, OI-11",
        "a SEAL takes effect in the very cycle in which a write of its arena would be accepted, with no write outstanding. Combinational control: the write is accepted and the SEAL is refused BUSY. Registered "
        "control: the write is HELD for that cycle, the SEAL succeeds, and the write then meets a SEALED arena and is refused STATE. In both the arena is never SEALED with a write of it accepted",
        G=[G_(8, ACQ, 0, 0, 64, 1, 0b01), G_(c0 + PR - RC, SEAL, 0, gen=0), G_(c0 + 40, QRY, 0)], X=[Xw(c0, 0, 8, tok(0, 0), 5)],
        checks=[("the SEAL and the write: BUSY and accepted (combinational control), or accepted and refused STATE (registered control)", lambda L: (L.rc(1)[1:3], L.xq(0)[1]) == (((0, 0), STATE) if RC else ((1, BUSY), 0))),
                ("the state afterwards: SEALED with nothing written (registered control) or WRITING with the words committed", lambda L: (L.rc(2)[3] == SEALED and all(L.l1(i) == bytes(WB) for i in range(8))) if RC else (L.rc(2)[3] == WRITING and all(L.l1(i) == wdata(5, i, WB) for i in range(8)))),
                ("with registered control the held write is answered one cycle after the SEAL took effect", lambda L: (not RC) or L.xq(0)[0] == L.ra(1) + RC + 1 + (0 if RBm else PR)), no_fault, no_abort])      # the registered check needs one more cycle for a new verdict; the registered boundary decides in the next cycle (RB-6)
    # ---- 15 (XR5: request-level measurements; the expectations are the contract's numbers RP-5 and RC-5)
    add("request_and_control_rates", "XR5; RP-5, RC-5",
        "authorization latency of an isolated request, sustained rate of back-to-back DISTINCT and of back-to-back IDENTICAL requests of port 1, latency of a control operation",
        G=[G_(8, ACQ, 0, 0, 64, 1, 0b11), G_(20, SEAL, 0, gen=0)] + [G_(60, QRY, 0)] * 4,
        X=[Xr(30, 0, 1, tok(0, 0))] + [Xr(40, k, 1, tok(0, 0)) for k in range(1, 5)] + [Xr(50, 9, 1, tok(0, 0))] * 4,
        checks=[("an isolated request is accepted PR cycles after it is first offered", lambda L: L.xq(0) == (30 + PR, 0)),
                ("back-to-back distinct requests: one every 1 + PR cycles", lambda L: [L.xq(k)[0] - L.xq(k - 1)[0] for k in range(2, 5)] == [1 + PR] * 3),
                ("back-to-back identical requests: one per cycle after the first (with the registered boundary: every second cycle, RB-5)", lambda L: [L.xq(k)[0] - L.xq(k - 1)[0] for k in range(6, 9)] == [1 + RBm] * 3),
                ("a control operation is answered 2 RC cycles after its acceptance; back-to-back operations are accepted one per cycle", lambda L: all(L.rc(k)[0] - L.ra(k) == 2 * RC for k in range(6)) and [L.ra(k) - L.ra(k - 1) for k in range(3, 6)] == [1] * 3), no_fault, no_abort])
    # ---- stage f.2 (docs/80 item 3): the port contract (docs/39) has NO rule that a client keeps its request unchanged while it is offered, so a change is legal. With the
    # combinational request path a changed request is simply another request, answered in its cycle; with the registered request boundary the slot must not answer
    # the old one (RB-3, RB-4). Directed coverage at the boundary's points: the client presents the NEXT word's address in the first cycle, then its real request
    if RBm:
        add("request_changed_while_offered", "RB-3, RB-4",
            "port 1, writer of a WRITING arena, has written four distinct words; it then offers a read that presents the address of word 2 in its first cycle and of word 1 from the second cycle on. Nothing is answered "
            "in the cycle in which the slot holds the old address; the read is answered one cycle after its final form was first presented and returns word 1",
            G=[G_(8, ACQ, 0, 0, 64, 1, 0b01)], X=[Xw(20, 0, 4, tok(0, 0), 5), (60, 0, 1 * WB, 1, tok(0, 0), 1)],
            checks=[("the write is accepted", lambda L: L.xq(0)[1] == 0), ("the read is answered two cycles after it is first offered: one cycle after its final form", lambda L: L.xq(1) == (62, 0)),
                    ("it returns the word of the address presented at the handshake, not of the address in the slot the cycle before", lambda L: [l[2] for l in L.ev("xd")] == [hexw(wdata(5, 1, WB))]), no_fault, no_abort])
    return S


def build_cpp(cfg, overlay=None):
    """overlay: a directory whose files replace the RTL files of the same name (a seeded bug); built in a directory of its own"""
    d = os.path.join(P.BUILD, GP.load(cfg)["name"] + "_ownproto" + ("_" + os.path.basename(overlay) if overlay else ""))
    r = subprocess.run(["cmake", "-S", ROOT, "-B", d, f"-DPE_CONFIG={os.path.abspath(cfg)}", "-DPE_TOOL=own_proto_sim", "-DPE_TRACE=OFF", f"-DPE_OVERLAY={overlay or ''}"], capture_output=True, text=True)
    if r.returncode == 0:
        r = subprocess.run(["cmake", "--build", d, "-j", "8"], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stdout[-3500:] + r.stderr[-2500:])
    return os.path.join(d, "own_proto_sim")


def build_sv(cfg):
    c = GP.load(cfg)
    d = os.path.join(P.BUILD, c["name"] + "_ownproto", "sv")
    exe, stamp = os.path.join(d, "sim"), os.path.join(d, "stamp")
    srcs = ["sim/sv/protocol/tb_own.sv", "sim/models/l1_model.sv", "sim/models/l1_sys_traffic.sv", "sim/models/l1_rtl_obs.sv", "sim/models/l1_client_open.sv"] + P.rtl_files() + \
           [l.strip() for l in open(os.path.join(ROOT, "rtl", "interfaces", "files_sim.f")) if l.startswith("rtl/")]
    newest = max(os.path.getmtime(os.path.join(ROOT, s)) for s in srcs + [os.path.relpath(cfg, ROOT)])
    if not (os.path.exists(exe) and os.path.exists(stamp) and os.path.getmtime(stamp) >= newest):
        cmd = ["verilator"] + P.SV_FLAGS + ["--unroll-count", "4096", "--unroll-stmts", "1000000", "-DPE_SIM_PROBES", "-DPE_PROTOCOL_MONITORS", "-DPE_L1_MODEL"] + [f"-G{k}={v}" for k, v in GP.generics(c).items() if not k.startswith(("SA", "SYSA"))] + \
              ["--Mdir", d, "--top-module", "tb_own"] + [os.path.join(ROOT, s) for s in srcs] + ["-o", "sim"]
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("verilator (tb_own) failed:\n" + "\n".join(l for l in (r.stdout + r.stderr).splitlines() if "%Error" in l or "error:" in l)[-3000:])
        open(stamp, "w").write(" ".join(cmd))
    return exe


# Seeded bugs in simulation (docs/61 VD rows; docs/65 section 9): the changed text, and the scenario whose expectations must then fail. The same changes are refuted
# formally (formal/pe1_5d/checks.py); here they are built into the C++ bench.
BUGS = [
    ("seal_revives_retiring", "rtl/l1/l1_own.v", "(wrp[c_x] != x_p) ? 4'd8 : (st[c_x] != S_WR) ? 4'd9 : (c_gen != gen[c_x]) ? 4'd10 : (c_wout", "(wrp[c_x] != x_p) ? 4'd8 : (st[c_x] == S_SEAL) ? 4'd9 : (c_gen != gen[c_x]) ? 4'd10 : (c_wout",
     "result_arena_seal_by_completion", "a completion carrying the seal flag seals a RETIRING region"),
    ("request_accepted_with_a_release_not_counted", "rtl/l1/l1_own.v", "iw = wr_acc[p] && (wr_ent[p*RW +: RW] == n);", "iw = wr_acc[p] && (wr_ent[p*RW +: RW] == n) && !(c_do && c_op == OP_REL && c_x == n);",
     "seal_busy_and_same_cycle_release", "a RELEASE concurrent with a newly authorized request: the request is not counted, the entry is FREE under it"),
    ("free_without_waiting", "rtl/l1/l1_own.v", "else if (st[n] == S_RET && zero) begin", "else if (st[n] == S_RET) begin", "release_with_a_write_outstanding_and_reuse", "a RETIRING entry becomes FREE whatever is outstanding (the final count decrement is not waited for)"),
    ("retiring_left_out_of_overlap", "rtl/l1/l1_own.v", "if (st[b] != S_FREE && lo[b] < c_hi && c_lo < hi[b]) c_ovl = 1'b1;", "if ((st[b] == S_WR || st[b] == S_SEAL) && lo[b] < c_hi && c_lo < hi[b]) c_ovl = 1'b1;",
     "release_with_a_write_outstanding_and_reuse", "reuse of a range while old requests can still complete: RETIRING left out of the overlap check"),
    ("reads_before_authorization", "rtl/dma/l0_dma_out_b.v", "wire start = rfree && (av || (BYP != 0 && h_acc));", "wire start = rfree && (av || (qc != 0 && !av));", "denied_is_isolated", "source release before successful authorization"),
    ("denial_for_the_oldest", "rtl/dma/l0_dma_out_guard_b.v", "if (xe < n_tot - n_fin && x_valid && qi[xx] == x_id) begin", "if (xe == 0 && n_tot != n_fin && x_valid) begin", "denied_is_isolated", "DENIED after a committed effect: the outcome DENIED for a descriptor that is writing"),
    ("denied_is_a_link_error", "rtl/dma/l0_dma_in.v", "assign lk_err = issue && rq_err && !den;", "assign lk_err = issue && rq_err;", "denied_is_isolated", "a refusal for ownership aborts the link"),
    ("configuration_survives_the_l1_reset", "rtl/l1/l1_front.v", "l1_cfg #(.AW(AW), .CAPW(CAPW)) u_c (.clk(clk), .rst_n(rst_n),", "l1_cfg #(.AW(AW), .CAPW(CAPW)) u_c (.clk(clk), .rst_n(1'b1),",
     "l1_reset_while_the_pe_survives", "an L1 reset while a token-bearing PE survives: the pending configuration is not cleared, the ports open again without a new one"),
    ("invalid_update_closes_the_port", "rtl/l1/l1_cfg.v", "assign g_fl_req = fl_req || !pv;", "assign g_fl_req = fl_req || !pv || cfg_err;", "invalid_configuration_and_boundaries", "an invalid configuration update affects unrelated transactions"),
    ("read_state_term_dropped", "rtl/l1/l1_own.v", "!r_own ? 4'd8 : !r_st ? 4'd9 : (g != gen[rx])", "!r_own ? 4'd8 : (g != gen[rx])", "arena_lifecycle", "permission escalation: a reader reads a WRITING region"),
    ("generation_not_incremented", "rtl/l1/l1_own.v", "begin st[n] <= S_FREE; gen[n] <= gen[n] + 1'b1; end", "begin st[n] <= S_FREE; end", "generation_wraparound", "token reuse alias: the generation is not incremented"),
    ("seal_with_write_outstanding", "rtl/l1/l1_own.v", "(c_gen != gen[c_x]) ? 4'd10 : (c_wout || c_wsame) ? 4'd13 : 4'd0;", "(c_gen != gen[c_x]) ? 4'd10 : 4'd0;", "seal_with_another_writer_outstanding", "release before completion: a seal while a write is outstanding"),
    ("acquire_without_managing_right", "rtl/l1/l1_own.v", "!(c_lo < c_hi && c_hi <= capw) ? 4'd4 : (!p_manage[x_p] || !c_wrok) ? 4'd8 : c_ovl", "!(c_lo < c_hi && c_hi <= capw) ? 4'd4 : c_ovl", "managing_right_and_control_refusals", "an ACQUIRE accepted from a port without the managing right"),
]


# PE-1.5d.1: seeded bugs of the registered interfaces, built at the point with both registered
# PE-1.5 stage f: seeded bugs of the registered request boundary (docs/77 section 1)
BUGS_RB = [
    ("commit_without_the_equality", "rtl/l1/l1_front.v", "assign r_m = sr_v && rq_valid[gp] && (sr_a == rq_addr[gp*32 +: 32]) && (sr_n == rq_words[gp*16 +: 16]) && (sr_t == rq_tok[gp*TKW +: TKW]);", "assign r_m = sr_v && rq_valid[gp];",
     "request_changed_while_offered", "a request that changed since the cycle before is committed with the OLD address, length and token (a stale request: RB-3)"),
    ("slot_stays_valid_after_a_handshake", "rtl/l1/l1_front.v", "sr_v <= rq_valid[gp] && !rq_ready[gp]; sw_v <= wq_valid[gp] && !wq_ready[gp];", "sr_v <= rq_valid[gp]; sw_v <= wq_valid[gp];",
     "request_and_control_rates", "the slot stays valid after a handshake: identical requests are answered every cycle, against RB-5 (the rate the contract states)"),
    ("write_token_not_registered", "rtl/l1/l1_front.v", "assign e_wa = sw_a; assign e_wn = sw_n; assign e_wt = sw_t;", "assign e_wa = sw_a; assign e_wn = sw_n; assign e_wt = wq_tok[gp*TKW +: TKW] ^ {{(TKW-1){1'b0}}, !sw_v};",
     None, "the table is given a token that is not the slot's in a cycle without a valid slot (a split decision); harmless while RB-3 holds: expected to be detected only together with another fault"),
    ("boundary_ignores_the_seal_hold", "rtl/l1/l1_front.v", "wire r_go = rd_vld[gp] && r_m, w_go = wr_vld[gp] && !wr_hold[gp] && w_m;", "wire r_go = rd_vld[gp] && r_m, w_go = wr_vld[gp] && w_m;",
     "seal_in_the_cycle_a_write_would_be_accepted", "a write is accepted in the linearization cycle of the SEAL of its region (RB-6, RC-4)"),
]
BUGS_REG = [
    ("verdict_not_invalidated", "rtl/l1/l1_own.v", "      if (pw_v[p] && w_same[p]) begin if ({1'b0, pw_e[p]} < R && chg[pw_e[p]]) pw_v[p] <= 1'b0; end", "      if (pw_v[p] && w_same[p]) begin end",
     "release_in_the_cycle_a_request_is_first_offered", "time of check to time of use: a write verdict survives a change of its entry"),
    ("verdict_valid_in_the_cycle_of_the_change", "rtl/l1/l1_own.v", "        pw_v[p] <= !({1'b0, wr_ent[p*RW +: RW]} < R && chg[wr_ent[p*RW +: RW]]); end", "        pw_v[p] <= 1'b1; end",
     "release_in_the_cycle_a_request_is_first_offered", "a verdict computed in the cycle in which its entry changes is kept"),
    ("seal_hold_removed", "rtl/l1/l1_own.v", "assign wr_hold[gp] = (RC != 0) && x_v && (c_op == OP_SEAL) && (wr_ent[gp*RW +: RW] == c_e);", "assign wr_hold[gp] = 1'b0;",
     "seal_in_the_cycle_a_write_would_be_accepted", "SEAL pending while a write arrives: the write is not held, so the SEAL succeeds beside an accepted write"),
    ("answer_one_cycle_early", "rtl/l1/l1_own.v", "assign rc_rvalid[gp] = rs_v[gp]; assign rc_err[gp] = rs_v[gp] && rs_err;", "assign rc_rvalid[gp] = x_v && (x_p == gp); assign rc_err[gp] = rs_v[gp] && rs_err;",
     "request_and_control_rates", "the answer of a control operation is given in its linearization cycle with the registers of the operation before"),
]


def bugs(out=OUT, pt=None, only=None, record="seeded_bugs.json"):
    pt = pt or next(iter(POINTS)); hw = dict(DEV, **POINTS[pt]); cfg = P.config_for(hw); S = scenarios(hw)
    rows = []
    for name, fn, old, new, scen, what in (only or BUGS):
        ov = os.path.join(P.BUILD, "ownproto_bugs", name); shutil.rmtree(ov, ignore_errors=True); os.makedirs(ov)
        txt = open(os.path.join(ROOT, fn)).read(); assert txt.count(old) == 1, (name, txt.count(old))
        open(os.path.join(ov, os.path.basename(fn)), "w").write(txt.replace(old, new))
        cpp = build_cpp(cfg, overlay=ov)
        failed = {}
        for sn, sc in S.items():
            stim = os.path.join(ov, sn + ".stim"); open(stim, "w").write(sc["text"]); lc = os.path.join(ov, sn + ".log")
            r = subprocess.run([cpp, "--stim", stim, "--out", lc], capture_output=True, text=True)
            L = Log(open(lc).read().splitlines(), hw) if r.returncode == 0 and os.path.exists(lc) else None
            bad = ["the run ends"] if L is None or any(l[0] == "timeout" for l in L.L) else []
            for w_, f_ in sc["checks"]:
                try:
                    ok = L is not None and bool(f_(L))
                except Exception:
                    ok = False
                if not ok:
                    bad.append(w_)
            if bad:
                failed[sn] = bad
        rows.append(dict(bug=name, file=fn, old=old, new=new, what=what, directed_scenario=scen, detected_by_the_directed_scenario=(scen in failed) if scen else None, scenarios_that_fail=sorted(failed), expectations_not_met={k: v[:3] for k, v in failed.items()}))
        print(("detected    " if failed else "NOT DETECTED"), name, "| directed:", scen, "->", "fails" if scen in failed else "passes" if scen else "-", "| all failing:", len(failed))
    json.dump(dict(evidence="RTL-SIMULATED (C++ bench): each change is built into rtl/ by an overlay; the expectations of the scenarios are evaluated on its log", point=pt, bugs=len(rows), detected=sum(1 for r in rows if r["scenarios_that_fail"]), rows=rows),
              open(os.path.join(out, record), "w"), indent=1)
    return rows


def run(points=None, names=None, only_cpp=False, out=OUT, verbose=False):
    os.makedirs(out, exist_ok=True)
    rows = []
    for pt, over in POINTS.items():
        if points and pt not in points:
            continue
        hw = dict(DEV, **over)
        cfg = P.config_for(hw)
        S = scenarios(hw)
        work = os.path.join(P.BUILD, "ownproto", pt)
        shutil.rmtree(work, ignore_errors=True); os.makedirs(work)
        cpp = build_cpp(cfg)
        sv = None if only_cpp else build_sv(cfg)
        first = pt == next(iter(POINTS))
        for name, sc in S.items():
            if names and name not in names:
                continue
            stim = os.path.join(out, f"{name}.stim") if first else os.path.join(work, f"{name}.stim")
            open(stim, "w").write(sc["text"])
            lc, ls = os.path.join(work, f"{name}.cpp.log"), os.path.join(work, f"{name}.sv.log")
            subprocess.run([cpp, "--stim", stim, "--out", lc], capture_output=True, text=True, check=True)
            same = None
            if sv:
                r = subprocess.run([sv, f"+stim={stim}", f"+out={ls}"], cwd=ROOT, capture_output=True, text=True)
                same = r.returncode == 0 and os.path.exists(ls) and filecmp.cmp(lc, ls, shallow=False)
            lines = open(lc).read().splitlines()
            if first:
                shutil.copy(lc, os.path.join(out, f"{name}.log"))
            L = Log(lines, hw); res = []
            if any(l[0] == "timeout" for l in L.L):
                res.append(dict(expectation="the run ends", holds=False))
            for what, fn in sc["checks"]:
                try:
                    ok = bool(fn(L))
                except Exception as e:      # an expectation that cannot be evaluated (an event it names is not in the log) does not hold
                    ok = False; what = f"{what} [{type(e).__name__}]"
                res.append(dict(expectation=what, holds=ok))
            bad = [r["expectation"] for r in res if not r["holds"]]
            row = dict(point=pt, scenario=name, rows=sc["rows"], what=sc["what"], shows_an_expected_alias=sc["alias"], cycles=int(lines[-1].split()[1]), cpp_equals_sv=same, expectations=res, failed=bad, passed=not bad and same is not False,
                       stimulus_sha256=hashlib.sha256(sc["text"].encode()).hexdigest()[:16], log_sha256=hashlib.sha256(open(lc, "rb").read()).hexdigest()[:16],
                       control_operations=len(L.ev("rc")), requests_port_1=len(L.ev("xq")), refused_port_1=sum(1 for l in L.ev("xq") if l[3] != "0"), outcomes_ok=sum(1 for l in L.ev("iout") + L.ev("oout") if l[3] == "0"),
                       outcomes_aborted=sum(1 for l in L.ev("iout") + L.ev("oout") if l[3] == "1"), outcomes_denied=sum(1 for l in L.ev("iout") + L.ev("oout") if l[3] == "3"), link_aborts=len(L.ev("ab")))
            rows.append(row)
            if not row["passed"] or verbose:
                print("FAIL" if not row["passed"] else "ok  ", pt, name, "cpp = sv:", same, bad[:4])
    ok = sum(r["passed"] for r in rows)
    print(f"{len(rows)} protocol runs under ownership ({len({r['point'] for r in rows})} hardware points, {len({r['scenario'] for r in rows})} scenarios): {ok} pass" + ("" if only_cpp else f", C++ and SV logs identical in {sum(r['cpp_equals_sv'] is True for r in rows)}") +
          f"; {sum(len(r['expectations']) for r in rows)} expectations, {sum(len(r['failed']) for r in rows)} not met; outcomes OK {sum(r['outcomes_ok'] for r in rows)}, ABORTED {sum(r['outcomes_aborted'] for r in rows)}, DENIED {sum(r['outcomes_denied'] for r in rows)}")
    if not names and not points:
        json.dump(dict(evidence="RTL-SIMULATED" + ("" if only_cpp else " in two benches (C++ and SystemVerilog), logs identical") + "; every log checked against the scenario's expectations, written from the contract (docs/60)",
                       points={k: dict(DEV, **v) for k, v in POINTS.items()}, runs=len(rows), passed=ok, rows=rows), open(os.path.join(out, "protocol.json"), "w"), indent=1)
    return rows


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "bugs":
        os.makedirs(OUT, exist_ok=True)
        rows = bugs(pt="boundary_rc_rb", only=BUGS_RB, record="seeded_bugs_boundary.json") if STAGE_F2 else bugs(pt="dev_4_entries_gw2__rc_rb", only=BUGS_RB, record="seeded_bugs_boundary.json") if STAGE_F else bugs() + bugs(pt="dev_4_entries_gw2__pr_rc", only=BUGS_REG, record="seeded_bugs_registered.json")
        sys.exit(0 if all(r["scenarios_that_fail"] or r["directed_scenario"] is None for r in rows) and all(r["detected_by_the_directed_scenario"] is not False for r in rows) else 1)
    pts = [a[a.index("--point") + 1]] if "--point" in a else None
    names = [x for i, x in enumerate(a) if not x.startswith("-") and x != "bugs" and (i == 0 or a[i - 1] != "--point")]
    rows = run(points=pts, names=names or None, only_cpp="--only-cpp" in a, verbose="-v" in a)
    sys.exit(0 if rows and all(r["passed"] for r in rows) else 1)
