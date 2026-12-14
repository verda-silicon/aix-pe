"""Reference checker of the bidirectional DMA contract (version 2, docs/25_bidirectional_dma.md) on the transaction logs of the protocol
benches sim/cpp/bidir_sim.cpp and sim/sv/protocol/tb_bidir.sv. It knows the stimulus and the contract, not the RTL.

    check(stimulus text, log lines, hardware, expectations) -> list of findings (empty: the log obeys the contract)

What is checked, per epoch (an epoch ends at a reset):
  read-out   every legal descriptor is accepted and every illegal one refused, in order; one L1 write request per accepted descriptor, in
             order; the words on the egress stream are, in order, the L0 words the descriptors name (L0 as the FUNCTIONAL reference gives it:
             preload, the transfers into L0 the descriptor depends on); every word is committed in L1 at its address with its valid bytes
  completion in descriptor order, exactly once, in the cycle of an acknowledgment that names the descriptor and the current epoch, never
             before the descriptor's last word was committed; none for a refused descriptor; none across a reset
  source     `source released` once per descriptor, in order, in the cycle of its last read grant; its read grants are its words
  reservation stored + reserved never above the response capacity; no response dropped; no acknowledgment ignored (unless expected)
  legality   no word is written while a read-out descriptor reads it (unless the scenario is declared illegal)
  images     the final L0 image and the final L1 image against the functional reference
  monitors   the RTL contract monitors report nothing (unless expected)
"""


def parse(text, WB):
    S = dict(C=None, L=None, M=[], S=[], E=[])
    for l in text.splitlines():
        t = l.split()
        if not t:
            continue
        if t[0] in "CL":
            S[t[0]] = [int(x) for x in t[1:]]
        elif t[0] in "MS":
            S[t[0]].append((int(t[1]), bytes.fromhex(t[2].zfill(2 * WB))[::-1]))
        elif t[0] == "E":
            S["E"].append(dict(D=[], O=[], X=[], G=[], B=None, R=None))
        elif t[0] == "D":
            S["E"][-1]["D"].append(dict(zip(("nb", "base", "words", "glg", "g0", "l1"), map(int, t[1:]))))
        elif t[0] == "O":
            S["E"][-1]["O"].append(dict(zip(("nb", "base", "words", "last", "glg", "g0", "l1", "id", "dep"), map(int, t[1:]))))
        elif t[0] == "X":
            S["E"][-1]["X"].append((int(t[1]), int(t[2]), bytes.fromhex(t[3].zfill(2 * WB))[::-1]))
        elif t[0] == "G":
            S["E"][-1]["G"].append([int(x) for x in t[1:]])
        elif t[0] == "B":
            S["E"][-1]["B"] = [int(x) for x in t[1:]]
        elif t[0] == "R":
            S["E"][-1]["R"] = (int(t[1]), int(t[2]))
    return S


def illegal(o, hw):
    nbl = hw["L0NB"].bit_length() - 1
    return o["words"] == 0 or o["glg"] > nbl or o["g0"] + (1 << o["glg"]) > hw["L0NB"] or o["last"] > hw["L0WB"] or ((o["base"] + o["words"] - 1) >> o["glg"]) >= hw["L0DEPTH"]


def check(text, log, hw, expect=None):
    expect = expect or {}
    WB, NB = hw["L0WB"], hw["L0NB"]
    S = parse(text, WB)
    phys = lambda u, g, g0: (u >> g) * NB + g0 + (u & ((1 << g) - 1))
    F = []
    # ---- functional reference of L0 and L1
    l1 = {}
    for a, w in S["S"]:
        for b in range(WB):
            l1[a + b] = w[b]
    mem = {a: bytes(w) for a, w in S["M"]}
    zero = bytes(WB)
    ep_log, rst_at = [[]], -1
    tail = []
    for l in log:
        t = l.split()
        if t[0] in ("M", "L", "RSV", "PROTO", "PROTO2", "PROTO3", "end"):
            tail.append(t)
        elif t[0] == "reset":
            ep_log.append([]); rst_at = int(t[1])
        elif t[0] == "cm" and len(ep_log) > 1 and int(t[1]) <= rst_at and not ep_log[-1]:      # committed at the edge before the reset: the log line comes one cycle later
            ep_log[-2].append(t)
        else:
            ep_log[-1].append(t)
    if len(ep_log) != len(S["E"]):
        F.append(f"{len(ep_log)} epochs in the log, {len(S['E'])} in the stimulus")
    if any(t[0] == "timeout" for e in ep_log for t in e):
        F.append("timeout")
    hazards, carry = 0, []                              # carry: words an L1 that does not flush still commits after a reset (NOT a legal L1; expect ignored_acks)
    for ei, (E, T) in enumerate(zip(S["E"], ep_log)):
        lastep = ei == len(S["E"]) - 1
        m_after = [dict(mem)]                           # L0 after 0, 1, ... transfers of this epoch (in descriptor order)
        for d in E["D"]:
            m = dict(m_after[-1])
            for j in range(d["words"]):
                m[phys(d["base"] + j, d["glg"], d["g0"])] = bytes(l1.get(d["l1"] + j * WB + b, 0) for b in range(WB))
            m_after.append(m)
        ev = lambda k: [t for t in T if t[0] == k]
        ddone = len(ev("ddone"))
        if lastep and (len(ev("dacc")) != len(E["D"]) or ddone != len(E["D"]) or len(ev("racc")) != len(E["D"])):
            F.append(f"epoch {ei}: {len(ev('dacc'))} transfers into L0 accepted, {ddone} complete, {len(E['D'])} listed")
        # read-out descriptors
        acc = [(int(t[1]), int(t[2])) for t in T if t[0] in ("oacc", "oerr")]
        for (c, i), t in zip(acc, [t for t in T if t[0] in ("oacc", "oerr")]):
            if (t[0] == "oerr") != illegal(E["O"][i], hw):
                F.append(f"epoch {ei}: descriptor {i} {'refused' if t[0] == 'oerr' else 'accepted'} although it is {'legal' if not illegal(E['O'][i], hw) else 'illegal'}")
        if [i for _, i in acc] != list(range(len(acc))) or (lastep and len(acc) != len(E["O"])):
            F.append(f"epoch {ei}: read-out descriptors accepted {[i for _, i in acc]} of {len(E['O'])}")
        legal = [(c, E["O"][i]) for (c, i) in acc if not illegal(E["O"][i], hw)]
        hdr = [int(t[2]) for t in ev("ohdr")]
        if hdr != [o["id"] for _, o in legal][:len(hdr)] or (lastep and len(hdr) != len(legal)):
            F.append(f"epoch {ei}: L1 write requests {hdr}, descriptors {[o['id'] for _, o in legal]}")
        want_w, want_cm, bounds = [], [], []
        for c, o in legal:
            src = m_after[min(max(o["dep"] + 1, 0), len(m_after) - 1)]
            for k in range(o["words"]):
                w = src.get(phys(o["base"] + k, o["glg"], o["g0"]), zero)
                nb = o["last"] if (k == o["words"] - 1 and o["last"]) else WB
                want_w.append(w); want_cm.append((o["l1"] + k * WB, nb))
            bounds.append(len(want_w))
        got_w = [bytes.fromhex(t[2])[::-1] for t in ev("ew")]
        if not expect.get("skip_data") and (got_w != want_w[:len(got_w)] or (lastep and len(got_w) != len(want_w))):
            k = next((i for i, (a, b) in enumerate(zip(got_w, want_w)) if a != b), min(len(got_w), len(want_w)))
            F.append(f"epoch {ei}: egress stream differs from the reference at word {k} ({len(got_w)} words, {len(want_w)} expected)")
        cms = [(int(t[1]), int(t[2]), int(t[3])) for t in T if t[0] == "cm"]
        old = len(cms) - len(want_cm) if (carry and lastep) else min(len(carry), len(cms)) if carry else 0
        if old > 0:                                     # commits of the epoch before: in its order, with its data
            if [(a, n) for _, a, n in cms[:old]] != [(a, n) for a, n, _ in carry[:old]]:
                F.append(f"epoch {ei}: {old} commits after the reset are not the words the L1 model had taken before it")
            for (c, a, n), (_, _, w) in zip(cms[:old], carry[:old]):
                for b in range(n):
                    l1[a + b] = w[b]
            cms = cms[old:]
        cyc_of = None
        if hw.get("L1"):      # PE-1.4, the L1 as RTL: it writes the words of a request oldest first per bank, not in one order over all banks. Commits are matched by address and byte count to the words the L1 took
            cyc_of, used, badc = {}, [False] * len(want_cm), False
            for c, a, n in cms:
                k = next((i for i in range(min(len(want_cm), len(got_w))) if not used[i] and want_cm[i] == (a, n)), None)
                if k is None:
                    badc = True; break
                used[k] = True; cyc_of[k] = c
            if badc or (lastep and len(cms) != len(want_cm)):
                F.append(f"epoch {ei}: L1 commits differ from the reference ({len(cms)} commits, {len(want_cm)} expected)")
            for k in sorted(cyc_of):      # two words for one address are written in stream order (the same bank): the later one remains
                a, n = want_cm[k]
                for b in range(n):
                    l1[a + b] = want_w[k][b]
        else:
            if [(a, n) for _, a, n in cms] != want_cm[:len(cms)] or (lastep and len(cms) != len(want_cm)):
                F.append(f"epoch {ei}: L1 commits differ from the reference ({len(cms)} commits, {len(want_cm)} expected)")
            for (c, a, n), w in zip(cms, want_w):
                for b in range(n):
                    l1[a + b] = w[b]
        carry = [(a, n, w) for (a, n), w in zip(want_cm, want_w)][len(cms):len(got_w)] if expect.get("ignored_acks") else []      # taken by L1 and not yet committed at the reset
        # completion
        dn = [(int(t[1]), int(t[2])) for t in ev("odone")]
        acks = {(int(t[1]), int(t[2]), int(t[3])) for t in ev("kack")}
        if [i for _, i in dn] != [o["id"] for _, o in legal][:len(dn)] or (lastep and len(dn) != len(legal)):
            F.append(f"epoch {ei}: completions {[i for _, i in dn]}, descriptors {[o['id'] for _, o in legal]} (order, exactly once)")
        for n, (c, i) in enumerate(dn):
            if (c, i, ei & 3) not in acks:
                F.append(f"epoch {ei}: descriptor {i} completed in cycle {c} without an acknowledgment of the current epoch")
            if cyc_of is not None:
                if n < len(bounds) and any(k not in cyc_of or cyc_of[k] > c for k in range(bounds[n - 1] if n else 0, bounds[n])):
                    F.append(f"epoch {ei}: descriptor {i} completed in cycle {c} before its last word was committed")
            elif n < len(bounds) and (len(cms) < bounds[n] or cms[bounds[n] - 1][0] > c):
                F.append(f"epoch {ei}: descriptor {i} completed in cycle {c} before its last word was committed")
        # source release and read grants
        sr = [(int(t[1]), int(t[2])) for t in ev("osr")]
        if [i for _, i in sr] != [o["id"] for _, o in legal][:len(sr)] or (lastep and len(sr) != len(legal)):
            F.append(f"epoch {ei}: source releases {[i for _, i in sr]}")
        ords = [(int(t[1]), int(t[3])) for t in ev("ord")]
        pos = 0
        for n, (c, i) in enumerate(sr):
            o = legal[n][1]
            mine = ords[pos:pos + o["words"]]; pos += o["words"]
            if sorted(a for _, a in mine) != sorted(phys(o["base"] + k, o["glg"], o["g0"]) for k in range(o["words"])) or (mine and mine[-1][0] != c):
                F.append(f"epoch {ei}: read grants of descriptor {i} are not its words, or its source was not released with the last grant")
            for t in T:                                 # a write into the region while it is read
                if t[0] == "wr" and legal[n][0] <= int(t[1]) <= c and int(t[3]) in {a for _, a in mine}:
                    hazards += 1
        if ev("drop") and not expect.get("drops"):
            F.append(f"epoch {ei}: {len(ev('drop'))} responses dropped")
        if bool(ev("kign")) != bool(expect.get("ignored_acks", False) and ei > 0):
            F.append(f"epoch {ei}: {len(ev('kign'))} acknowledgments ignored, expected {'some' if expect.get('ignored_acks') and ei > 0 else 'none'}")
        # the L0 image after this epoch: transfers that completed are in; of a transfer cut by a reset, the words written
        mem = m_after[ddone] if not lastep else m_after[-1]
        for t in T:
            if t[0] == "wr" and int(t[2]) == 2 and not lastep:      # words of a DMA transfer the reset cut: committed words stay
                mem[int(t[3])] = bytes.fromhex(t[4])[::-1]
        for nbx, a, w in E["X"]:
            if lastep or any(t[0] == "wr" and int(t[3]) == a and bytes.fromhex(t[4])[::-1] == w for t in T):
                mem[a] = w
    if bool(hazards) != bool(expect.get("hazards", False)):
        F.append(f"{hazards} writes into a region that is being read out, expected {'some' if expect.get('hazards') else 'none'}")
    # ---- final images, reservation, monitors
    got = {int(t[1]): bytes.fromhex(t[2])[::-1] for t in tail if t[0] == "M"}
    bad = [a for a in got if got[a] != mem.get(a, zero)]
    if bad and not expect.get("hazards"):
        F.append(f"final L0 image: {len(bad)} words differ from the functional reference (first: word {bad[0]})")
    gl = {int(t[1]): int(t[2], 16) for t in tail if t[0] == "L"}
    top = S["L"][25]
    badl = [a for a in range(top) if gl.get(a, 0) != l1.get(a, 0)]
    if badl and not expect.get("skip_data"):
        F.append(f"final L1 image: {len(badl)} bytes differ from the functional reference (first: byte {badl[0]})")
    rsv = next((int(t[1]) for t in tail if t[0] == "RSV"), None)
    if rsv is None or rsv > hw["DORW"]:
        F.append(f"stored + reserved reached {rsv}, the response capacity is {hw['DORW']}")
    viol = sum(int(t[3]) for t in tail if t[0] in ("PROTO", "PROTO2", "PROTO3"))
    if bool(viol) != bool(expect.get("monitor_violations", False)):
        F.append(f"{viol} violations reported by the RTL contract monitors")
    return F
