// l1_sim: unit bench of the L1 memory subsystem (sim/top/l1_unit_top.sv), PE-1.4 (docs/32). A transaction scoreboard with its own byte
// model of the memory; nothing is random here: the stimulus file (tools/l1_unit.py) holds every decision, generators have explicit state.
//
//   l1_sim <stimulus file> key=value ...        keys: the hardware parameters of the build (NP NB DEPTH WB NI NO NLR NLW RQ WQ RB WF), log=1
// Stimulus lines:
//   Z <max cycles>
//   C <port> <iw> <ew> <rmax> <wmax> <level of the read channel> <level of the write channel>
//   B <port> <read: width on per thr seed> <write: width on per thr seed eager>       the consumer of the read stream, the producer of the write stream
//        width: words per cycle; on / per: available in the first `on` of every `per` cycles (per 0: always); thr: unavailable with probability thr / 256
//        eager 1: write words are offered from the cycle their request is presented (not only after it was accepted)
//   O <index> <port> <R|W> <byte address> <words> <last bytes> <id> <epoch> <not before cycle> <gap> <check at ack> <n deps> <dep> ...
//        requests of a port and kind are presented in index order; one is presented when its dependencies are complete (a read: its last
//        word was taken; a write: acknowledged), the cycle is at least `not before`, and `gap` cycles have passed since the previous
//        acceptance on that channel. The data of write op i, word w, byte b is wbyte(i, w, b); the memory starts as ibyte(a, b) of word a.
//   X <cycle> <length>      the reset is active from that cycle for that many cycles (everything in flight is dropped; see docs/32)
// Port contract version 2 (build with CV=2, docs/39):
//   W <port> <lo> <hi>      the port's address window in words (default: the whole capacity)
//   F <port> <cycle> <hold> a flush of that port from that cycle: the client side of the port goes quiet (as a client in reset does) and holds fl_req until
//                            `hold` cycles after fl_done; the other ports go on. Checked: fl_done within RLAT + 1 cycles; the port silent while not open; every
//                            word of a cancelled write holds its old or its new contents, whole; the epoch is one more when the port opens again
//   every port is opened by the handshake before the first request and after every reset. A request the bench's own model finds illegal (no words,
//   alignment, last bytes, outside the window, an identifier that is outstanding, an epoch that is not the port's: an op's epoch field is added to the
//   port's) must be REFUSED with that code and must change nothing; a legal one must not be refused.
// Scoreboard: a read's expected words are the model memory at its acceptance (the generator orders conflicting requests by dependencies);
// a write changes the model at its acceptance. Checked: every word of every read stream (data, order, count); every acknowledgment (order,
// identifier, epoch; with `check at ack`: the bank contents of the request's words at that cycle); the monitors; every limit and
// capacity; the sticky illegal flag; the complete final image.
#include <cstdio>
#include <cstdlib>
#include <algorithm>
#include <cstring>
#include <deque>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <vector>
#include "Vl1_unit_top.h"
#include "verilated.h"
#include "bits.h"

static inline uint8_t ibyte(long a, int b) { return (uint8_t)(((a * 131 + b * 17 + 7) ^ (a >> 3)) & 0xFF); }
static inline uint8_t wbyte(long op, long w, int b) { return (uint8_t)((((op + 1) * 151 + w * 31 + b * 13 + 5) ^ ((w >> 2) + (op >> 1))) & 0xFF); }
struct Op { int idx, port, kind; long addr, words, last, id, epoch, nb, gap; int chk; std::vector<int> deps; long acc = -1, first = -1, done = -1, lasttk = -1; long got = 0; std::vector<uint8_t> exp; int xc = 0; long sent = 0; };
struct Fl { int port; long at, hold; long lo = -1, hi = -1; int cfg_only = 0; };
struct Lk { int w = 4, on = 0, per = 0, thr = 0; uint32_t s = 1; };
static inline uint32_t xs(uint32_t x) { x ^= x << 13; x ^= x >> 17; x ^= x << 5; return x; }
struct St { long sum = 0, mx = 0, mn = -1, n = 0; void add(long v) { sum += v; n++; if (v > mx) mx = v; if (mn < 0 || v < mn) mn = v; } };

int main(int argc, char** argv) {
  if (argc < 2) { std::fprintf(stderr, "usage: l1_sim <stimulus> key=value ...\n"); return 2; }
  std::map<std::string, long> A;
  for (int i = 2; i < argc; i++) { std::string a = argv[i]; auto p = a.find('='); if (p != std::string::npos) A[a.substr(0, p)] = std::strtol(a.c_str() + p + 1, nullptr, 0); }
  auto I = [&](const char* k, long d) { return A.count(k) ? A[k] : d; };
  const int NP = I("NP", 1), NB = I("NB", 4), DEPTH = I("DEPTH", 64), WB = I("WB", 8), NI = I("NI", 4), NO = I("NO", 4), NLR = I("NLR", 4), NLW = I("NLW", 4), RQ = I("RQ", 4), WQ = I("WQ", 4), RB = I("RB", 16), WF = I("WF", 16);
  auto clog2 = [](long x) { int n = 0; while ((1L << n) < x) n++; return n; };
  const int IW = clog2(NI + 1), OW = clog2(NO + 1), LBW = clog2(WB + 1), TGW = RB > 1 ? clog2(RB) : 1, FPW = WF > 1 ? clog2(WF) : 1, NCA = 2 * NP;
  const long CAP = (long)NB * DEPTH;
  const bool logev = I("log", 0);
  const int CV = I("CV", 1), MASKG = I("MASKG", 1), RLAT = I("RLAT", 1), AW1 = (CAP > 1 ? clog2(CAP) : 1) + 1;
  std::vector<long> wlo(NP, 0), whi(NP, CAP), wraw(NP, CAP); std::vector<Fl> fls;
  long maxc = 200000; std::vector<Op> ops; std::vector<Lk> lr(NP), lw(NP); std::vector<int> eager(NP, 0);
  std::vector<int> c_iw(NP, NI), c_ew(NP, NO), c_rmax(NP, 255), c_wmax(NP, 255), c_pr(NP, 0), c_pw(NP, 0);
  std::vector<std::pair<long, long>> resets;
  { std::ifstream f(argv[1]); if (!f) { std::fprintf(stderr, "cannot open %s\n", argv[1]); return 2; } std::string line;
    while (std::getline(f, line)) { std::istringstream s(line); std::string c; if (!(s >> c)) continue;
      if (c == "Z") s >> maxc;
      else if (c == "C") { int p; s >> p; s >> c_iw[p] >> c_ew[p] >> c_rmax[p] >> c_wmax[p] >> c_pr[p] >> c_pw[p]; }
      else if (c == "B") { int p; s >> p; s >> lr[p].w >> lr[p].on >> lr[p].per >> lr[p].thr >> lr[p].s >> lw[p].w >> lw[p].on >> lw[p].per >> lw[p].thr >> lw[p].s >> eager[p]; lr[p].s |= 1; lw[p].s |= 1; }
      else if (c == "X") { long a, b; s >> a >> b; resets.push_back({a, b}); }
      else if (c == "W") { int p; s >> p; s >> wlo[p] >> wraw[p]; whi[p] = wraw[p] > CAP ? CAP : wraw[p]; }      // the model: a limit beyond the capacity is the capacity (clause VA-3); the input keeps the value given
      else if (c == "F") { Fl f; s >> f.port >> f.at >> f.hold; if (!(s >> f.lo >> f.hi)) { f.lo = f.hi = -1; } fls.push_back(f); }      // optionally a new window, latched when the port opens again
      else if (c == "G") { Fl f; f.cfg_only = 1; s >> f.port >> f.at >> f.lo >> f.hi; f.hold = 0; fls.push_back(f); }      // the window inputs change while the port is open: must have no effect
      else if (c == "O") { Op o; std::string k; int nd; s >> o.idx >> o.port >> k >> o.addr >> o.words >> o.last >> o.id >> o.epoch >> o.nb >> o.gap >> o.chk >> nd; o.kind = (k == "W"); for (int i = 0; i < nd; i++) { int d; s >> d; o.deps.push_back(d); } ops.push_back(o); }
    } }
  std::vector<uint8_t> M(CAP * WB);
  for (long a = 0; a < CAP; a++) for (int b = 0; b < WB; b++) M[a * WB + b] = ibyte(a, b);
  VerilatedContext ctx; Vl1_unit_top t(&ctx);
  auto tick = [&]() { t.clk = 1; t.eval(); t.clk = 0; t.eval(); };
  t.rst_n = 0; t.clk = 0; t.bd_we = 0; t.bd_addr = 0;
  for (int p = 0; p < NP; p++) { S(t.cfg_iw, p * IW, IW, c_iw[p]); S(t.cfg_ew, p * OW, OW, c_ew[p]); S(t.cfg_rmax, p * 8, 8, c_rmax[p]); S(t.cfg_wmax, p * 8, 8, c_wmax[p]); S(t.cfg_pri, p * 2, 2, c_pr[p]); S(t.cfg_pri, (NP + p) * 2, 2, c_pw[p]); }
  t.eval(); tick();
  for (long a = 0; a < CAP; a++) { t.bd_we = 1; t.bd_addr = a; Word w; for (int b = 0; b < WB; b++) w.b[b] = M[a * WB + b]; setw(t.bd_wdata, 0, WB, w); tick(); }
  t.bd_we = 0; tick(); t.rst_n = 1;
  long errors = 0; auto err = [&](const char* f, long a = 0, long b = 0, long c = 0) { if (errors < 20) { std::printf("X "); std::printf(f, a, b, c); std::printf("\n"); } errors++; };
  // version 2: the handshake that opens every port (before the first request and after a reset of the L1): fl_req, fl_done, fl_req low, fl_done low
  auto open_all = [&]() { if (CV != 2) return;
    for (int p = 0; p < NP; p++) { S(t.cfg_wlo, p * AW1, AW1, wlo[p]); S(t.cfg_whi, p * AW1, AW1, wraw[p]); S(t.fl_req, p, 1, 1); S(t.rq_valid, p, 1, 0); S(t.wq_valid, p, 1, 0); S(t.ig_take, p * IW, IW, 0); S(t.eg_count, p * OW, OW, 0); }
    t.eval(); int g = 0; auto all = [&](int v) { for (int p = 0; p < NP; p++) if ((int)G(t.fl_done, p, 1) != v) return false; return true; };
    for (int p = 0; p < NP; p++) if (!G(t.fl_done, p, 1)) err("port %ld: fl_done is not high after the reset of the L1", p);
    tick(); tick(); tick(); if (!all(1)) err("a port opened although fl_req is high");
    for (int p = 0; p < NP; p++) S(t.fl_req, p, 1, 0); t.eval();
    while (!all(0) && g++ < 20) tick(); if (!all(0)) err("a port did not open after fl_req was dropped"); };
  open_all();
  // per port and kind: the ops in index order
  std::vector<std::vector<int>> chan(2 * NP); for (size_t i = 0; i < ops.size(); i++) chan[ops[i].port * 2 + ops[i].kind].push_back((int)i);
  std::vector<size_t> nxt(2 * NP, 0); std::vector<long> lastacc(2 * NP, -1000000);
  std::map<int, int> byidx; for (size_t i = 0; i < ops.size(); i++) byidx[ops[i].idx] = (int)i;
  std::vector<std::deque<int>> rdq(NP), wkq(NP), wtq(NP);            // reads accepted and not delivered; writes accepted and not acknowledged; writes whose words the L1 still has to take
  std::vector<std::deque<Word>> wpend(NP); std::vector<int> held(NP, 0); std::vector<long> wfed(NP, 0);      // words the producer may offer; offered and not taken; ops whose words are in wpend
  std::vector<size_t> wfeed(NP, 0);
  std::vector<St> s_first(NP), s_rdone(NP), s_wack(NP), s_wtail(NP);
  std::vector<long> rwords(NP, 0), wwords(NP, 0), c_rwwin(NP, 0), c_rwarb(NP, 0), c_rwlink(NP, 0), c_wwarb(NP, 0), c_fifo(NP, 0), c_nohdr(NP, 0), mx_rstore(NP, 0), mx_wfifo(NP, 0), mx_rout(NP, 0), mx_wout(NP, 0), ill(NP, 0);
  std::vector<long> arbw(NCA, 0), lastdone(NP, -1), arbrun(NB * NCA, 0), arbmax(NCA, 0); long bank_rd = 0, bank_wr = 0, bank_both = 0;
  size_t ndone = 0; long c = 0; bool fin = false; int rst_left = 0; size_t ri = 0; long nreset = 0;
  auto complete = [&](int oi) { return ops[oi].done >= 0; };
  auto fill = [&](int p, int oi) { Op& o = ops[oi]; for (long w = 0; w < o.words; w++) { Word x; for (int b = 0; b < WB; b++) x.b[b] = wbyte(o.idx, w, b); wpend[p].push_back(x); } };
  std::vector<std::deque<int>> rst_wk(NP);
  std::vector<int> fst(NP, 0); std::vector<long> fat(NP, 0), fhold(NP, 0), fep(NP, 0), refused(NP * 8, 0), n_flush(NP, 0), canc_r(NP, 0), canc_w(NP, 0), fl_max(NP, 0); size_t fi = 0;
  std::sort(fls.begin(), fls.end(), [](const Fl& a, const Fl& b) { return a.at < b.at; });
  // a write that a flush or a reset cancelled: every word of it holds its old contents or the contents after one of the cancelled writes of the port, whole (clauses OR-5, OR-6); then the model takes what the bank holds
  auto cancelled_writes = [&](int p, long cyc) { std::map<long, std::vector<Word>> cand;
    for (int oi : wkq[p]) { Op& o = ops[oi]; long wa = o.addr / WB;
      for (long w = 0; w < o.words; w++) { long a = (wa + w) % CAP; auto& v = cand[a];
        if (v.empty()) { Word x; for (int b = 0; b < WB; b++) x.b[b] = o.exp[w * WB + b]; v.push_back(x); }
        Word n = v.back(); for (int b = 0; b < WB; b++) if (!(w == o.words - 1 && o.last != 0 && b >= o.last)) n.b[b] = wbyte(o.idx, w, b); v.push_back(n); } }
    for (auto& kv : cand) { t.bd_addr = kv.first; t.eval(); Word x = getw(t.bd_rdata, 0, WB); bool ok = false;
      for (auto& v : kv.second) if (!std::memcmp(v.b.data(), x.b.data(), WB)) ok = true;
      if (!ok) err("cycle %ld port %ld: after a cancelled write, word %ld holds neither its old nor its new contents", cyc, p, kv.first);
      for (int b = 0; b < WB; b++) M[kv.first * WB + b] = x.b[b]; } };
  for (; c < maxc && !fin; c++) {
    // ---- a reset: everything in flight is dropped; the bench forgets its unfinished requests (they count as complete, and are not checked)
    if (ri < resets.size() && c == resets[ri].first) { rst_left = (int)resets[ri].second; ri++; nreset++;
      for (int p = 0; p < NP; p++) {
        for (int oi : rdq[p]) { ops[oi].done = c; ndone++; }
        // a write dropped by the reset may have committed some of its words: the model keeps what the bank holds (read back after the reset)
        for (int oi : wkq[p]) { ops[oi].done = c; ndone++; }
        canc_r[p] += (long)rdq[p].size(); canc_w[p] += (long)wkq[p].size(); rst_wk[p] = wkq[p]; fst[p] = 0;
        rdq[p].clear(); wkq[p].clear(); wtq[p].clear(); wpend[p].clear(); held[p] = 0; wfeed[p] = nxt[p * 2 + 1];
      } }
    if (rst_left > 0) { t.rst_n = 0; for (int p = 0; p < NP; p++) { S(t.rq_valid, p, 1, 0); S(t.wq_valid, p, 1, 0); S(t.ig_take, p * IW, IW, 0); S(t.eg_count, p * OW, OW, 0); } t.eval(); tick(); rst_left--;
      if (rst_left == 0) { t.rst_n = 1; t.eval();
        if (CV == 2) { for (int p = 0; p < NP; p++) { std::swap(wkq[p], rst_wk[p]); cancelled_writes(p, c); wkq[p].clear(); rst_wk[p].clear(); } }
        for (long a = 0; a < CAP; a++) { t.bd_addr = a; t.eval(); Word w = getw(t.bd_rdata, 0, WB); for (int b = 0; b < WB; b++) M[a * WB + b] = w.b[b]; }
        open_all(); }
      continue; }
    // ---- version 2: flushes of single ports
    while (CV == 2 && fi < fls.size() && fls[fi].at <= c) { int p = fls[fi].port;
      if (fls[fi].cfg_only) { S(t.cfg_wlo, p * AW1, AW1, fls[fi].lo); S(t.cfg_whi, p * AW1, AW1, fls[fi].hi); fi++; continue; }
      if (fst[p] == 0) { if (fls[fi].lo >= 0) { wlo[p] = fls[fi].lo; wraw[p] = fls[fi].hi; whi[p] = wraw[p] > CAP ? CAP : wraw[p]; } S(t.cfg_wlo, p * AW1, AW1, wlo[p]); S(t.cfg_whi, p * AW1, AW1, wraw[p]); fst[p] = 1; fat[p] = c; fhold[p] = fls[fi].hold; fep[p] = G(t.p_epoch, p * 2, 2); n_flush[p]++;
        for (int oi : rdq[p]) { ops[oi].done = c; ndone++; }      // a cancelled write counts as complete only when the flush is done and the model has taken what the bank holds: until then nothing that depends on it is issued on another port
        canc_r[p] += (long)rdq[p].size(); canc_w[p] += (long)wkq[p].size(); rst_wk[p] = wkq[p];
        rdq[p].clear(); wkq[p].clear(); wtq[p].clear(); wpend[p].clear(); held[p] = 0; wfeed[p] = nxt[p * 2 + 1];
        if (logev) std::printf("f %ld %d\n", c, p); } fi++; }
    for (int p = 0; p < NP; p++) if (fst[p]) { S(t.rq_valid, p, 1, 0); S(t.wq_valid, p, 1, 0); S(t.ig_take, p * IW, IW, 0); S(t.eg_count, p * OW, OW, 0); S(t.fl_req, p, 1, fst[p] != 3); }
    // ---- requests
    std::vector<int> pr(NP, -1), pw(NP, -1);
    for (int p = 0; p < NP; p++) for (int k = 0; k < 2; k++) {
      if (fst[p]) continue;
      int ch = p * 2 + k; int oi = (nxt[ch] < chan[ch].size()) ? chan[ch][nxt[ch]] : -1; bool el = false;
      if (oi >= 0) { Op& o = ops[oi]; el = (c >= o.nb) && (c - lastacc[ch] >= o.gap + 1 || lastacc[ch] < 0); for (int d : o.deps) if (!complete(byidx[d])) el = false; }
      if (el && CV == 2) { Op& o = ops[oi]; long wa = o.addr / WB; bool dup = false; if (k) for (int x : wkq[p]) if (ops[x].id == o.id) dup = true;
        o.xc = (o.words == 0) ? 1 : (o.addr % WB) ? 2 : (o.last > WB || (k && MASKG > 1 && (o.last % MASKG))) ? 3 : (wa < wlo[p] || wa + o.words > whi[p]) ? 4 : (k && dup) ? 5 : (k && (o.epoch & 3)) ? 6 : 0; }
      if (k == 0) { S(t.rq_valid, p, 1, el); if (el) { Op& o = ops[oi]; S(t.rq_addr, p * 32, 32, o.addr); S(t.rq_words, p * 16, 16, o.words); S(t.rq_last, p * LBW, LBW, o.last); pr[p] = oi; } }
      else { S(t.wq_valid, p, 1, el); if (el) { Op& o = ops[oi]; S(t.wq_addr, p * 32, 32, o.addr); S(t.wq_words, p * 16, 16, o.words); S(t.wq_last, p * LBW, LBW, o.last); S(t.wq_id, p * 8, 8, o.id); o.sent = (CV == 2) ? ((G(t.p_epoch, p * 2, 2) + o.epoch) & 3) : o.epoch; S(t.wq_epoch, p * 2, 2, o.sent); pw[p] = oi;
          if (eager[p] && wfeed[p] == nxt[ch] && !o.xc) { fill(p, oi); wfeed[p]++; } } }
    }
    // ---- the write streams: what the producer offers (never less than what it offered and was not taken)
    std::vector<int> off(NP, 0);
    for (int p = 0; p < NP; p++) {
      if (fst[p]) { off[p] = 0; continue; }
      Lk& l = lw[p]; bool av = (l.per == 0 || (c % l.per) < l.on) && !(l.thr && ((l.s >> 8) & 0xFF) < (uint32_t)l.thr); l.s = xs(l.s);
      int n = av ? l.w : 0; if (n > NO) n = NO; if (n > (int)wpend[p].size()) n = (int)wpend[p].size(); if (n < held[p]) n = held[p];
      off[p] = n; S(t.eg_count, p * OW, OW, n);
      for (int i = 0; i < NO; i++) { Word z; setw(t.eg_data, (p * NO + i) * WB * 8, WB, i < n ? wpend[p][i] : z); }
    }
    t.eval();
    // ---- the read streams: what the consumer takes
    for (int p = 0; p < NP; p++) {
      if (fst[p]) continue;
      Lk& l = lr[p]; bool av = (l.per == 0 || (c % l.per) < l.on) && !(l.thr && ((l.s >> 8) & 0xFF) < (uint32_t)l.thr); l.s = xs(l.s);
      int cnt = (int)G(t.ig_count, p * IW, IW), n = av ? l.w : 0; if (n > cnt) n = cnt;
      S(t.ig_take, p * IW, IW, n);
      if (cnt > c_iw[p] || cnt > NI) err("cycle %ld port %ld: the read stream offers more words than its width", c, p);
      for (int i = 0; i < cnt; i++) {            // every offered word is compared (offered words must be right, taken or not)
        size_t qi = 0; long pos = i; int oi = -1;
        for (; qi < rdq[p].size(); qi++) { Op& o = ops[rdq[p][qi]]; long left = o.words - o.got; if (pos < left) { oi = rdq[p][qi]; pos += o.got; break; } pos -= left; }
        if (oi < 0) { err("cycle %ld port %ld: a word is offered that no read request owes", c, p); break; }
        Word w = getw(t.ig_data, (p * NI + i) * WB * 8, WB);
        if (std::memcmp(w.b.data(), ops[oi].exp.data() + pos * WB, WB)) err("cycle %ld: read op %ld word %ld differs from the expected data", c, ops[oi].idx, pos);
      }
      for (int i = 0; i < n; i++) { Op& o = ops[rdq[p].front()]; if (o.got == 0) { o.first = c; s_first[p].add(c - o.acc); } o.got++; rwords[p]++;
        if (o.got == o.words) { o.done = c; ndone++; lastdone[p] = c; s_rdone[p].add(c - o.acc); if (logev) std::printf("d %ld %d %d\n", c, p, o.idx); rdq[p].pop_front(); } }
    }
    t.eval();
    // ---- handshakes of this cycle
    for (int p = 0; p < NP; p++) {
      if (fst[p]) {      // the flush of this port: silent from the cycle after the request; done within RLAT + 1 cycles; old or new contents; reopened with the next epoch
        bool dn = G(t.fl_done, p, 1);
        if (c > fat[p] && (fst[p] != 3 || dn) && (G(t.rq_ready, p, 1) || G(t.wq_ready, p, 1) || G(t.ig_count, p * IW, IW) || G(t.eg_take, p * OW, OW) || G(t.k_valid, p, 1) || G(t.o_open, p, 1))) err("cycle %ld port %ld: the port is not silent during its flush", c, p);
        if (fst[p] == 1) { if (dn) { if (c - fat[p] > RLAT + 1) err("cycle %ld port %ld: fl_done %ld cycles after fl_req", c, p, c - fat[p]); if (c - fat[p] > fl_max[p]) fl_max[p] = c - fat[p];
            std::swap(wkq[p], rst_wk[p]); cancelled_writes(p, c); for (int oi : wkq[p]) { ops[oi].done = c; ndone++; } wkq[p].clear(); rst_wk[p].clear(); fst[p] = 2; fat[p] = c; }
          else if (c - fat[p] > RLAT + 1) { err("cycle %ld port %ld: no fl_done %ld cycles after fl_req", c, p, c - fat[p]); for (int oi : rst_wk[p]) { ops[oi].done = c; ndone++; } rst_wk[p].clear(); fst[p] = 2; fat[p] = c; } }
        else if (fst[p] == 2) { if (!dn) err("cycle %ld port %ld: fl_done fell while fl_req is high", c, p); if (c - fat[p] >= fhold[p]) fst[p] = 3; }
        else if (!dn) { if ((long)G(t.p_epoch, p * 2, 2) != ((fep[p] + 1) & 3)) err("cycle %ld port %ld: the epoch after the flush is not one more", c, p); fst[p] = 0; lastacc[p * 2] = lastacc[p * 2 + 1] = -1000000; }
        continue; }
      for (int k = 0; k < 2 && CV == 2; k++) { int oi = k ? pw[p] : pr[p]; if (oi < 0) continue; Op& o = ops[oi];      // version 2: refusal exactly when the model says so, with its code
        bool rdy = k ? G(t.wq_ready, p, 1) : G(t.rq_ready, p, 1), e = k ? G(t.wq_err, p, 1) : G(t.rq_err, p, 1); long cd = k ? G(t.wq_code, p * 3, 3) : G(t.rq_code, p * 3, 3);
        if (!rdy) { if (e) err("cycle %ld port %ld: a refusal without ready", c, p); continue; }
        if (o.xc) { if (!e || cd != o.xc) err("cycle %ld: op %ld should be refused with code %ld", c, o.idx, o.xc); refused[p * 8 + o.xc]++;
          o.acc = c; o.done = c; ndone++; lastacc[p * 2 + k] = c; nxt[p * 2 + k]++; if (k && wfeed[p] < nxt[p * 2 + 1]) wfeed[p] = nxt[p * 2 + 1]; if (logev) std::printf("r %ld %d %d %d\n", c, p, o.idx, o.xc);
          if (k) pw[p] = -1; else pr[p] = -1; }
        else if (e) err("cycle %ld: op %ld is legal and was refused with code %ld", c, o.idx, cd); }
      if (pr[p] >= 0 && G(t.rq_ready, p, 1)) { Op& o = ops[pr[p]]; o.acc = c; lastacc[p * 2] = c; nxt[p * 2]++;
        if (logev) std::printf("a %ld %d R %d\n", c, p, o.idx);
        if (o.words == 0) { o.done = c; ndone++; }
        else { o.exp.resize(o.words * WB); long wa = o.addr / WB;
          for (long w = 0; w < o.words; w++) for (int b = 0; b < WB; b++) o.exp[w * WB + b] = (w == o.words - 1 && o.last != 0 && b >= o.last) ? 0 : M[((wa + w) % CAP) * WB + b];
          rdq[p].push_back(pr[p]); } }
      if (pw[p] >= 0 && G(t.wq_ready, p, 1)) { Op& o = ops[pw[p]]; o.acc = c; lastacc[p * 2 + 1] = c; nxt[p * 2 + 1]++;
        if (logev) std::printf("a %ld %d W %d\n", c, p, o.idx);
        long wa = o.addr / WB;
        if (CV == 2) { o.exp.resize(o.words * WB); for (long w = 0; w < o.words; w++) for (int b = 0; b < WB; b++) o.exp[w * WB + b] = M[((wa + w) % CAP) * WB + b]; }
        for (long w = 0; w < o.words; w++) for (int b = 0; b < WB; b++) if (!(w == o.words - 1 && o.last != 0 && b >= o.last)) M[((wa + w) % CAP) * WB + b] = wbyte(o.idx, w, b);
        wkq[p].push_back(pw[p]); if (o.words) wtq[p].push_back(pw[p]);
        if (wfeed[p] < nxt[p * 2 + 1]) { fill(p, pw[p]); wfeed[p]++; } }
      int tk = (int)G(t.eg_take, p * OW, OW);
      if (tk > off[p]) { err("cycle %ld port %ld: the L1 took %ld words that were not offered", c, p, tk - off[p]); tk = off[p]; }
      for (int i = 0; i < tk; i++) { wpend[p].pop_front(); wwords[p]++;
        if (wtq[p].empty()) { err("cycle %ld port %ld: the L1 took a word no accepted write request expects", c, p); break; }
        Op& o = ops[wtq[p].front()]; o.got++; if (o.got == o.words) { o.lasttk = c; wtq[p].pop_front(); } }
      held[p] = off[p] - tk;
      if (G(t.k_valid, p, 1)) {
        if (wkq[p].empty()) err("cycle %ld port %ld: an acknowledgment with no write request outstanding", c, p);
        else { Op& o = ops[wkq[p].front()]; wkq[p].pop_front();
          if ((long)G(t.k_id, p * 8, 8) != o.id || (long)G(t.k_epoch, p * 2, 2) != o.sent) err("cycle %ld: the acknowledgment of write op %ld carries another identifier or epoch", c, o.idx);
          if (o.got != o.words) err("cycle %ld: write op %ld acknowledged before its last word was taken", c, o.idx);
          if (o.chk) { long wa = o.addr / WB;      // committed means readable: the bank contents now
            for (long w = 0; w < o.words; w++) { t.bd_addr = (wa + w) % CAP; t.eval(); Word x = getw(t.bd_rdata, 0, WB);
              for (int b = 0; b < WB; b++) if (!(w == o.words - 1 && o.last != 0 && b >= o.last) && x.b[b] != wbyte(o.idx, w, b)) { err("cycle %ld: write op %ld acknowledged, word %ld is not in the bank", c, o.idx, w); break; } } }
          o.done = c; ndone++; lastdone[p] = c; s_wack[p].add(c - o.acc); if (o.words) s_wtail[p].add(c - o.lasttk); if (logev) std::printf("k %ld %d %d\n", c, p, o.idx); } }
      // ---- statistics and limits
      long ro = G(t.o_rout, p * 8, 8), wo = G(t.o_wout, p * 8, 8), st = G(t.o_rocc, p * (TGW + 1), TGW + 1) + G(t.o_rinfl, p * (TGW + 1), TGW + 1), ff = G(t.o_wfifo, p * (FPW + 1), FPW + 1);
      if (ro > mx_rout[p]) mx_rout[p] = ro; if (wo > mx_wout[p]) mx_wout[p] = wo; if (st > mx_rstore[p]) mx_rstore[p] = st; if (ff > mx_wfifo[p]) mx_wfifo[p] = ff;
      if (ro > RQ || ro > c_rmax[p]) err("cycle %ld port %ld: %ld read requests outstanding", c, p, ro);
      if (wo > WQ || wo > c_wmax[p]) err("cycle %ld port %ld: %ld write requests outstanding", c, p, wo);
      if (st > RB) err("cycle %ld port %ld: %ld words stored or in flight in the reorder store", c, p, st);
      if (ff > WF) err("cycle %ld port %ld: %ld words in the receive FIFO", c, p, ff);
      c_rwwin[p] += G(t.o_rwwin, p, 1); c_rwarb[p] += G(t.o_rwarb, p, 1); c_rwlink[p] += G(t.o_rwlink, p, 1); c_wwarb[p] += G(t.o_wwarb, p, 1); c_fifo[p] += G(t.es_fifo, p, 1); c_nohdr[p] += G(t.es_nohdr, p, 1);
      ill[p] = G(t.st_illegal, p, 1);
    }
    for (int b = 0; b < NB; b++) { int r = G(t.b_rd, b, 1), w = G(t.b_wr, b, 1); bank_rd += r; bank_wr += w; bank_both += (r && w);
      for (int x = 0; x < NCA; x++) { bool w = G(t.b_req, b * NCA + x, 1) && !G(t.b_gnt, b * NCA + x, 1); if (w) { arbw[x]++; if (++arbrun[b * NCA + x] > arbmax[x]) arbmax[x] = arbrun[b * NCA + x]; } else arbrun[b * NCA + x] = 0; } }
    tick();
    bool idle = (ndone == ops.size());
    for (int p = 0; p < NP; p++) if (held[p] || !wpend[p].empty()) idle = false;
    for (int p = 0; p < NP; p++) if (fst[p]) idle = false;
    if (idle && ri >= resets.size() && fi >= fls.size()) fin = true;
  }
  for (int k = 0; k < 4; k++) tick();
  // ---- the final image against the model; the monitors
  long wrong = 0; uint64_t h = 1469598103934665603ull;
  for (long a = 0; a < CAP; a++) { t.bd_addr = a; t.eval(); Word x = getw(t.bd_rdata, 0, WB); for (int b = 0; b < WB; b++) { h = (h ^ x.b[b]) * 1099511628211ull; if (x.b[b] != M[a * WB + b]) wrong++; } }
  if (wrong) err("final image: %ld bytes differ from the model", wrong);
  long lmv = 0, ctv = 0;
  for (int p = 0; p < NP; p++) { for (int k = 0; k < 8; k++) { long v = G(t.lm_viol, (p * 8 + k) * 16, 16); if (v) { err("port %ld: link monitor check %ld violated %ld times", p, k, v); lmv += v; } }
    for (int k = 0; k < 3; k++) { long v = G(t.ct_viol, (p * 3 + k) * 16, 16); if (v) { err("port %ld: count / take monitor %ld violated %ld times", p, k, v); ctv += v; } } }
  if (!fin) err("not finished after %ld cycles (%ld of %ld requests complete)", c, (long)ndone, (long)ops.size());
  for (int p = 0; p < NP; p++) {
    auto pst = [&](const char* n, St& s) { std::printf("R p%d_%s_n %ld\nR p%d_%s_min %ld\nR p%d_%s_sum %ld\nR p%d_%s_max %ld\n", p, n, s.n, p, n, s.mn < 0 ? 0 : s.mn, p, n, s.sum, p, n, s.mx); };
    std::printf("R p%d_read_words %ld\nR p%d_write_words %ld\nR p%d_last_complete_cycle %ld\n", p, rwords[p], p, wwords[p], p, lastdone[p]);
    pst("read_first_word_latency", s_first[p]); pst("read_complete_latency", s_rdone[p]); pst("write_ack_latency", s_wack[p]); pst("write_last_word_to_ack", s_wtail[p]);
    std::printf("R p%d_read_window_wait_cycles %ld\nR p%d_read_bank_wait_cycles %ld\nR p%d_read_link_wait_cycles %ld\nR p%d_write_bank_wait_cycles %ld\nR p%d_write_fifo_full_cycles %ld\nR p%d_write_no_request_cycles %ld\n", p, c_rwwin[p], p, c_rwarb[p], p, c_rwlink[p], p, c_wwarb[p], p, c_fifo[p], p, c_nohdr[p]);
    std::printf("R p%d_read_store_max %ld\nR p%d_write_fifo_max %ld\nR p%d_read_outstanding_max %ld\nR p%d_write_outstanding_max %ld\nR p%d_illegal %ld\n", p, mx_rstore[p], p, mx_wfifo[p], p, mx_rout[p], p, mx_wout[p], p, ill[p]);
    if (CV == 2) { std::printf("R p%d_flushes %ld\nR p%d_cancelled_reads %ld\nR p%d_cancelled_writes %ld\nR p%d_flush_done_cycles_max %ld\n", p, n_flush[p], p, canc_r[p], p, canc_w[p], p, fl_max[p]);
      for (int k = 1; k < 7; k++) std::printf("R p%d_refused_code%d %ld\n", p, k, refused[p * 8 + k]); }
    std::printf("R p%d_read_arbitration_wait_max %ld\nR p%d_write_arbitration_wait_max %ld\n", p, arbmax[p], p, arbmax[NP + p]);      // the longest run of cycles a channel asked one bank without being granted
    std::printf("R p%d_read_arbitration_wait_bank_cycles %ld\nR p%d_write_arbitration_wait_bank_cycles %ld\n", p, arbw[p], p, arbw[NP + p]);
  }
  std::printf("R bank_reads %ld\nR bank_writes %ld\nR bank_read_and_write_cycles %ld\nR resets %ld\nR monitor_violations %ld\nR final_image_wrong_bytes %ld\n", bank_rd, bank_wr, bank_both, nreset, lmv + ctv, wrong);
  std::printf("L %016llx\nE %ld %d %ld\n", (unsigned long long)h, c, fin ? 1 : 0, errors);
  t.final();
  return errors ? 1 : 0;
}
