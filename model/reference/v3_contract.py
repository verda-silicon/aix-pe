"""Reference checker of the closed path (PE-1.4 closure, docs/39): DMA contract version 3 on the L1 port contract version 2.

check(stimulus text, log lines, hardware) -> list of findings (empty = the log obeys the contract).

It has its own model of both memories and of the outstanding descriptors. It is given the stimulus (what the issuer asked for and when the
resets came) and the transaction log of a bench (what the hardware did), and decides from those two alone:
  refusal      a descriptor is refused exactly when it is illegal, with the code of clause VA-2 (the lowest that applies); a duplicate identifier
               is judged against the descriptors that are outstanding at that moment
  outcomes     every accepted descriptor has exactly one outcome, in acceptance order, unless the PE was reset before (the issuer is reset with it)
  OK           every word of the descriptor was written to its destination before the outcome: direction 0 by L0 write grants with the data
               of the L1 source and the byte mask of the valid bytes (clause PW-3); direction 1 by L1 commits
  ABORTED      only after a link abort; the words written are a subset of the descriptor's and each is whole
  memory       no write outside an outstanding descriptor's destination; the final images are the initial images with exactly the logged
               writes applied (so every byte outside a transfer is unchanged, and an interrupted destination is old or new word by word)
  link         nothing is accepted while the link is down; an abort for every reset of the L1 alone that finds the link up; no link error
  monitors     no violation
"""
import re


def phys(u, g, o, nb):
    return ((u >> g) * nb) + o + (u & ((1 << g) - 1))


def parse(text):
    S = dict(I=[], O=[], R=[], W={}, M={}, S={}, Y=(0, 0, 0, 0), Z=100000, T=(8, 0))
    for l in text.splitlines():
        p = l.split()
        if not p: continue
        if p[0] == "I": S["I"].append(dict(zip(("nb", "base", "words", "last", "glg", "g0", "l1", "id"), map(int, p[1:]))))
        elif p[0] == "O": S["O"].append(dict(zip(("nb", "base", "words", "last", "glg", "g0", "l1", "id", "dep"), map(int, p[1:]))))
        elif p[0] == "R": S["R"].append(tuple(map(int, p[1:])))
        elif p[0] == "W": S["W"][int(p[1])] = (int(p[2]), int(p[3]))
        elif p[0] == "M": S["M"][int(p[1])] = bytes.fromhex(p[2])[::-1]
        elif p[0] == "S": S["S"][int(p[1])] = bytes.fromhex(p[2])[::-1]
        elif p[0] == "T": S["T"] = (int(p[1]), int(p[2]))
    return S


def code(d, hw, win, outstanding, direction):
    """the refusal code of a descriptor (0: legal). direction 0: into L0; 1: out of L0"""
    WB, NB, DEPTH = hw["L0WB"], hw["L0NB"], hw["L0DEPTH"]
    maskg = hw["L0MASKG"] if direction == 0 else hw["L1MASKG"]
    cap = hw["L1NB"] * hw["L1DEPTH"]
    lo, hi = win[0], min(win[1], cap)
    nbl = NB.bit_length() - 1
    w = d["l1"] // WB
    if d["words"] == 0: return 1
    if d["l1"] % WB: return 2
    if d["last"] > WB or (maskg > 1 and d["last"] % maskg): return 3
    if w < lo or w + d["words"] > hi: return 4
    if d["id"] in outstanding: return 5
    if d["glg"] > nbl or d["g0"] + (1 << d["glg"]) > NB or ((d["base"] + d["words"] - 1) >> d["glg"]) >= DEPTH: return 7
    return 0


def check(text, log, hw):
    S = parse(text)
    WB, NB = hw["L0WB"], hw["L0NB"]
    NWL = (hw["C"] * 4 + WB - 1) // WB
    mkw, maskg0 = WB // hw["L0MASKG"], hw["L0MASKG"]
    win = S["W"].get(0, (0, hw["L1NB"] * hw["L1DEPTH"]))
    F = []
    def bad(m):
        if len(F) < 12: F.append(m)
    L0 = {}                                    # word address -> bytearray
    for a, w in S["M"].items(): L0[a] = bytearray(w)
    L1 = {}                                    # byte address -> value
    for a, w in S["S"].items():
        for b in range(WB): L1[a + b] = w[b]
    l0w = lambda a: L0.setdefault(a, bytearray(WB))
    l1b = lambda a: L1.get(a, 0)
    out_i, out_o = [], []                     # outstanding: dict(i, d, need: {l0 addr: (data, mask bytes)} or {l1 byte addr}, done: set())
    up, aborted_pending, n_ab, n_l1only_resets_up = False, False, 0, 0
    seen_i, seen_o = 0, 0
    dying_o = []
    ev = [l.split() for l in log]
    final_m, final_l = {}, {}
    resets = {}                                # cycle -> (len, who)
    for p in ev:
        if p[0] == "reset": resets[int(p[1])] = (int(p[2]), int(p[3]))
    for p in ev:
        k = p[0]
        if k == "iacc" or k == "ierr":
            c, i = int(p[1]), int(p[2]); d = S["I"][i]
            if i != seen_i: bad(f"cycle {c}: direction-0 descriptor {i} decided out of order (expected {seen_i})")
            seen_i = i + 1
            exp = code(d, hw, win, {x["d"]["id"] for x in out_i}, 0)
            if not up: bad(f"cycle {c}: a direction-0 descriptor was decided while the link is down")
            if k == "ierr":
                if exp != int(p[3]): bad(f"cycle {c}: descriptor {i} refused with code {p[3]}, the contract says {exp}")
            else:
                if exp: bad(f"cycle {c}: descriptor {i} accepted, the contract refuses it with code {exp}")
                need = {}
                for n in range(d["words"]):
                    src = bytes(l1b(d["l1"] + n * WB + b) for b in range(WB))
                    lastw = (n == d["words"] - 1 and d["last"] != 0)
                    need[phys(d["base"] + n, d["glg"], d["g0"], NB)] = (src, d["last"] if lastw else WB)
                out_i.append(dict(i=i, d=d, need=need, done=set()))
        elif k == "oacc" or k == "oerr":
            c, i = int(p[1]), int(p[2]); d = S["O"][i]
            if i != seen_o: bad(f"cycle {c}: read-out descriptor {i} decided out of order (expected {seen_o})")
            seen_o = i + 1
            exp = code(d, hw, win, {x["d"]["id"] for x in out_o}, 1)
            if not up: bad(f"cycle {c}: a read-out descriptor was decided while the link is down")
            if k == "oerr":
                if exp != int(p[3]): bad(f"cycle {c}: read-out descriptor {i} refused with code {p[3]}, the contract says {exp}")
            else:
                if exp: bad(f"cycle {c}: read-out descriptor {i} accepted, the contract refuses it with code {exp}")
                nbytes = (d["words"] - 1) * WB + (d["last"] or WB)
                out_o.append(dict(i=i, d=d, nbytes=nbytes, done=set(), src={phys(d["base"] + n, d["glg"], d["g0"], NB) for n in range(d["words"])}, rd=set(), rdlast=None))
        elif k == "wr":
            c, client, a = int(p[1]), int(p[2]), int(p[3]); data = bytes.fromhex(p[4])[::-1]; mask = int(p[5], 16)
            if client != 1: bad(f"cycle {c}: an L0 write of client {client} (only the DMA writes in these scenarios)"); continue
            # the writer finishes one descriptor before it starts the next; a descriptor whose outcome is owed but whose words are all written is skipped
            cand = next((y for y in out_i if len(y["done"]) < len(y["need"]) and y.get("ab", c) == c), None)      # an aborted descriptor writes nothing more after the cycle of the abort (lanes granted in that cycle are committed; the others are withdrawn)
            if cand is None or a not in cand["need"] or a in cand["done"]:
                bad(f"cycle {c}: L0 word {a} written; it is not an unwritten word of the oldest unfinished descriptor"); 
            else:
                src, nb_ = cand["need"][a]
                expmask = sum(1 << m for m in range(mkw) if m * maskg0 < nb_)
                if mask != expmask: bad(f"cycle {c}: L0 word {a} written with mask {mask:x}, expected {expmask:x} ({nb_} valid bytes)")
                if data[:nb_] != src[:nb_]: bad(f"cycle {c}: L0 word {a} written with other data than its L1 source")
                cand["done"].add(a)
            w = l0w(a)
            for m in range(mkw):
                if (mask >> m) & 1:
                    for b in range(m * maskg0, (m + 1) * maskg0): w[b] = data[b]
        elif k == "cm":
            c, a, n = int(p[1]), int(p[2]), int(p[3])
            hit = None
            for y in out_o + dying_o:      # dying: outstanding when the PE was reset; a lane granted in the first cycle of the flush still commits (clause FL-2)
                d = y["d"]
                if d["l1"] <= a and a + n <= d["l1"] + y["nbytes"] and (a - d["l1"]) % WB == 0: hit = y; break
            if hit is None: bad(f"cycle {c}: L1 bytes {a} .. {a + n - 1} committed outside every outstanding read-out descriptor")
            else:
                d = hit["d"]; nw = (a - d["l1"]) // WB
                if nw in hit["done"]: bad(f"cycle {c}: word {nw} of read-out descriptor {hit['i']} committed twice")
                hit["done"].add(nw)
                if n != (d["last"] if (nw == d["words"] - 1 and d["last"]) else WB): bad(f"cycle {c}: {n} bytes committed for word {nw} of read-out descriptor {hit['i']}")
                src = l0w(phys(d["base"] + nw, d["glg"], d["g0"], NB))
                for b in range(n): L1[a + b] = src[b]
        elif k == "ord":                       # an L0 read grant of the read-out engine: a word of an outstanding read-out descriptor, each once
            c, a = int(p[1]), int(p[3])
            y = next((y for y in out_o if a in y["src"] and a not in y["rd"]), None)
            if y is None: bad(f"cycle {c}: L0 word {a} read out; it is not an unread word of an outstanding read-out descriptor")
            else: y["rd"].add(a); y["rdlast"] = c
        elif k == "osr":                       # source release: in the cycle of the descriptor's last read grant, never earlier (rule MO6; plan section 3.4)
            c, ident = int(p[1]), int(p[2])
            y = next((y for y in out_o if y["d"]["id"] == ident and not y.get("released")), None)
            if y is None: bad(f"cycle {c}: source release for identifier {ident} with no such descriptor outstanding")
            else:
                y["released"] = True
                if y["rd"] != y["src"]: bad(f"cycle {c}: source of identifier {ident} released with {len(y['rd'])} of {len(y['src'])} words read")
                elif y["rdlast"] != c: bad(f"cycle {c}: source of identifier {ident} released, its last read grant was in cycle {y['rdlast']}")
        elif k == "iout" or k == "oout":
            c, ident, st = int(p[1]), int(p[2]), int(p[3])
            q = out_i if k == "iout" else out_o
            if not q: bad(f"cycle {c}: an outcome ({k}) with no descriptor outstanding"); continue
            y = q.pop(0)
            if y["d"]["id"] != ident: bad(f"cycle {c}: outcome for identifier {ident}, the oldest outstanding descriptor has {y['d']['id']}")
            total = len(y["need"]) if k == "iout" else y["d"]["words"]
            if st == 0 and len(y["done"]) != total: bad(f"cycle {c}: {k} OK for identifier {ident} with {len(y['done'])} of {total} words written")
            if k == "oout" and st == 0 and not y.get("released"): bad(f"cycle {c}: read-out descriptor {ident} completed before its source was released")
            if st == 1 and not y.get("ab"): bad(f"cycle {c}: {k} ABORTED for identifier {ident} without a link abort")
            if st == 0 and y.get("ab") and len(y["done"]) != total: bad(f"cycle {c}: {k} OK after an abort with words missing")
            if st not in (0, 1): bad(f"cycle {c}: {k} status {st} (a link error was not expected)")
        elif k == "ab":
            n_ab += 1
            for y in out_i + out_o: y.setdefault("ab", int(p[1]))
        elif k == "up":
            up = p[2] == "1"
            if up: dying_o = []      # the port was flushed and has opened again: nothing of before can commit
        elif k == "reset":
            c, ln, who = int(p[1]), int(p[2]), int(p[3])
            if who & 1:                        # the PE and with it the issuer: nothing is owed any more
                dying_o = list(out_o); out_i.clear(); out_o.clear(); up = False
            elif up: n_l1only_resets_up += 1
        elif k == "M": final_m[int(p[1])] = bytes.fromhex(p[2])[::-1]
        elif k == "L": final_l[int(p[1])] = int(p[2], 16)
        elif k == "LK":
            if int(p[2]): bad("the link reports an error (the L1 refused a request a controller had passed)")
            if int(p[1]) != n_ab: bad(f"the link counts {p[1]} aborts, the log has {n_ab}")
        elif k.startswith("PROTO"):
            if int(p[3]): bad(f"monitor {k} {p[1]}: {p[3]} violations")
        elif k == "timeout": bad(f"not finished after {p[1]} cycles")
    if n_ab != n_l1only_resets_up: bad(f"{n_ab} link aborts for {n_l1only_resets_up} resets of the L1 alone with the link up")
    if out_i or out_o: bad(f"{len(out_i)} direction-0 and {len(out_o)} read-out descriptors without an outcome at the end")
    if seen_i != len(S["I"]) or seen_o != len(S["O"]): bad(f"{seen_i} of {len(S['I'])} direction-0 and {seen_o} of {len(S['O'])} read-out descriptors were decided")
    for a, w in final_m.items():
        if bytes(l0w(a)) != w: bad(f"final L0 word {a} is not the initial image with the logged writes applied"); break
    top = S["T"][1]
    for a in range(top):
        if l1b(a) != final_l.get(a, 0): bad(f"final L1 byte {a} is {final_l.get(a, 0):02x}, the model has {l1b(a):02x}"); break
    return F
