"""Cycle-exact reference models of the DMA ingress organisations of PE-1.2 (docs/22_pe1_2_ingress_dse.md).

    Ingress(org, QW, NI, NO)   .comb(count, pw) -> (take, free, o_count, o_words, level)      what the buffer shows in a cycle
                               .clock(words, take, o_take)                                    the clock edge
    run(org, QW, NI, NO, stimulus) -> per-cycle trace and statistics, with a downstream that takes min(presented, service[c]) words

All five keep the stream in order. They differ in how much room they report and how many words they present:
    A generalized FIFO, C banked circular buffer, D per-lane skid buffers:   room = QW - level,  presented = min(level, NO)
        (C and D are organisations of the SAME behaviour as A: at equal QW they are cycle-identical to it; they differ in hardware)
    B fixed-lane FIFO (frames of NI slots), E limited rotation (frames of NI / 2):   room = free frames x G,
        presented = the rest of the head frame, then the next frame while fewer than ceil(NO / G) frames are open, at most NO
Evidence class of what is computed here: FUNCTIONAL / CYCLE reference (not hardware).
"""
from collections import deque

ORGS = {0: "A", 1: "B", 2: "C", 3: "D", 4: "E"}
NAMES = dict(A="generalized FIFO (reference)", B="fixed-lane FIFO", C="banked circular buffer", D="per-lane skid buffers", E="limited lane rotation")


def frame_size(org, NI):
    return NI if org == 1 else max(1, NI // 2) if org == 4 else None


class Ingress:
    def __init__(self, org, QW, NI, NO):
        self.org, self.QW, self.NI, self.NO = org, QW, NI, NO
        self.G = frame_size(org, NI)
        if self.G:
            assert QW % self.G == 0 and NO <= 2 * self.G
            self.NF, self.NFP = QW // self.G, -(-NO // self.G)
            self.frames, self.ho = deque(), 0          # frames: lists of words; ho: words of the head frame already taken
        else:
            assert org == 0 or (QW % max(NI, NO) == 0)
            self.q = deque()

    def level(self):
        return (sum(len(f) for f in self.frames) - self.ho) if self.G else len(self.q)

    def comb(self, count, pw):
        if self.G:
            room = (self.NF - len(self.frames)) * self.G
            head = [w for i, f in enumerate(list(self.frames)[:self.NFP]) for w in (f[self.ho:] if i == 0 else f)]
        else:
            room = self.QW - len(self.q)
            head = list(self.q)
        take = min(count, pw, room)
        return take, min(room, self.QW), min(len(head), self.NO), head[:self.NO], self.level()

    def clock(self, words, take, o_take):
        if self.G:
            for _ in range(o_take):                    # the reader takes the first o_take presented words
                self.ho += 1
                if self.ho == len(self.frames[0]):
                    self.frames.popleft(); self.ho = 0
            for i in range(0, take, self.G):
                self.frames.append(list(words[i:min(take, i + self.G)]))
        else:
            for _ in range(o_take):
                self.q.popleft()
            self.q.extend(words[:take])

    def padding(self):
        """word slots that cannot be used because of partly filled frames (framed organisations)"""
        return sum(self.G - len(f) for f in self.frames) if self.G else 0


def run(org, QW, NI, NO, offers, service, pw, words=None, hold=True, max_cycles=1000000):
    """A stream of `words` words through the buffer. offers[c mod len]: what the sender has available in cycle c (at most pw; with `hold` an
    offer is never withdrawn, CT4); service[c mod len]: how many words the downstream can take in cycle c (bank grants).
    -> dict(cycles, trace [(count, take, o_count, o_take, level)], latency of every word, statistics)"""
    b = Ingress(org, QW, NI, NO)
    n = words if words is not None else 256
    sent = got = c = held = 0
    acc_cycle, lat, tr = deque(), [], []
    st = dict(link_backpressure_cycles=0, hol_cycles=0, starved_cycles=0, level_sum=0, level_max=0, padding_sum=0, full_cycles=0, beats=0, partial_beats=0)
    while got < n and c < max_cycles:
        avail = min(offers[c % len(offers)], pw, n - sent)
        count = min(max(avail, held if hold else 0), NI, n - sent)
        take, free, o_count, o_words, level = b.comb(count, pw)
        o_take = min(o_count, service[c % len(service)])
        assert o_words[:o_take] == list(range(got, got + o_take)), "stream order broken"
        tr.append((count, take, o_count, o_take, level))
        st["link_backpressure_cycles"] += count > take
        st["hol_cycles"] += o_count < min(level, NO) and service[c % len(service)] > o_count      # words are stored and the reader has lanes, but they are not presented
        st["starved_cycles"] += level == 0 and service[c % len(service)] > 0
        st["level_sum"] += level; st["level_max"] = max(st["level_max"], level); st["padding_sum"] += b.padding(); st["full_cycles"] += free == 0
        st["beats"] += take > 0; st["partial_beats"] += 0 < take < NI
        for _ in range(o_take):
            lat.append(c - acc_cycle.popleft())
        acc_cycle.extend([c] * take)
        b.clock(list(range(sent, sent + take)), take, o_take)
        held = count - take
        sent += take; got += o_take; c += 1
    st.update(cycles=c, words=got, complete=got == n, words_per_cycle=round(got / c, 4) if c else 0, latency_mean=round(sum(lat) / len(lat), 3) if lat else None, latency_max=max(lat) if lat else None,
              level_mean=round(st["level_sum"] / c, 3) if c else 0, padding_mean=round(st["padding_sum"] / c, 3) if c else 0)
    return dict(trace=tr, **st)
