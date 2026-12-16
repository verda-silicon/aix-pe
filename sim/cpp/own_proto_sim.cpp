// own_proto_sim: protocol-level driver of rtl/matrix_subsystem_top.sv with VALIDATED CONFIGURATION and REGION OWNERSHIP (PE-1.5 stage d, docs/60; L1CFGV = 1,
// L1OWN = 1 on the closed path of the PE-1.4 closure). It is sim/cpp/v3_sim.cpp (unchanged; the driver of the closure) with the stimulus and the log extended.
// The SystemVerilog bench sim/sv/protocol/tb_own.sv does exactly the same from the same file; the two logs must be identical byte for byte, and
// tools/pe1_5d_protocol.py checks the log against what the contract says of each scenario. Nothing is random: every decision is in the stimulus file.
//
// Stimulus lines (Z, T, C, M, S, R, Y as v3_sim):
//   K <cycle> <port> <lo> <hi> <manage>                                a configuration update of an L1 port, presented in that one cycle
//   I <not before> <base> <words> <last> <glg> <g0> <l1> <id> <tok>    a direction-0 descriptor with its token (entry in the low bits, generation above)
//   O <not before> <base> <words> <last> <glg> <g0> <l1> <id> <dep> <tok> <seal>      a read-out descriptor with its token and seal flag
//   X <not before> <w> <byte addr> <words> <tok> <id>                  a request of L1 port 1: w = 0 a read (every word offered is taken), 1 a write (its words follow
//                                                                      on the port's stream: byte b of word i of the write with identifier id is (31 id + 7 i + b + 1) mod 256)
//   G <not before> <op> <entry> <lo> <hi> <writer> <reader mask> <gen> a region control operation of port 1: op 0 ACQUIRE, 1 SEAL, 2 RELEASE, 3 QUERY
//   F <cycle> <len>                                                    the flush request of port 1, from that cycle for len cycles
// Driver rules as v3_sim; in addition: the X lines are offered in their order, one at a time, each from its `not before` cycle and held until answered; the same for
// the G lines. They belong to the L1 side: a reset of the PE does not touch them. The words of the accepted writes are offered in order, as many as the port takes.
// A flush of port 1 and a reset of the L1 drop the words not yet sent.
// Log, in addition to v3_sim (oout has a fourth field: sealed):
//   p1 c v | cfg c port ok | xq c index code | xw c n | xk c id | xd c word | rc c index err code state gen | own c states generations
//   (xq: 0 accepted, else the refusal code: 1 to 7 of docs/39, 8 OWNER, 9 STATE, 10 TOKEN, 11 BOUNDS; rc: the answer of the control operation)
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "Vmatrix_subsystem_top.h"
#include "verilated.h"
#if VM_TRACE_FST
#include "verilated_fst_c.h"
#endif
#include "bits.h"
#include "pe_params.h"

static constexpr int clog2c(long long x) { int r = 0; while ((1LL << r) < x) r++; return r; }
using namespace P;
constexpr int OWRW = (L1OWNR > 1) ? clog2c(L1OWNR) : 1, OWTK = OWRW + L1OWNGW, OWPW = (L1NP > 1) ? clog2c(L1NP) : 1, XOW = clog2c(DONO + 1), XIW = clog2c(INGNI + 1);
constexpr int L0AWD = clog2c((long long)L0NB * L0DEPTH), L0NWL = (C * 4 + L0WB - 1) / L0WB;
constexpr int L0NWC = 2 + (DMA ? 1 : 0) + (GVU ? 1 : 0), L0NWX = L0NWC * L0NWL, L0MKW = L0WB / L0MASKG, WBITS = L0WB * 8, NWORDS = L0NB * L0DEPTH;
constexpr int L1AW1 = (((long long)L1NB * L1DEPTH > 1) ? clog2c((long long)L1NB * L1DEPTH) : 1) + 1;

struct Desc { int nb, base, words, last, glg, g0; long l1; int id, dep, tok, seal; };
struct Kcf { int cyc, port; long lo, hi; int man; };
struct Xrq { int nb, w; long addr; int words, tok, id; };
struct Gop { int nb, op, ent; long lo, hi; int wr, rdm, gen; };
struct Ffl { int cyc, len; };
struct Wq { int id, words, sent; };
struct Rst { int cyc, len, who; };
struct Pre { long addr; Word w; };

static void hexw(FILE* f, const Word& w) { for (int b = L0WB - 1; b >= 0; b--) std::fprintf(f, "%02x", w.b[b]); }

int main(int argc, char** argv) {
  std::string stim, out, trace;
  for (int i = 1; i < argc; i++) { std::string a = argv[i]; if (a == "--stim" && i + 1 < argc) stim = argv[++i]; else if (a == "--out" && i + 1 < argc) out = argv[++i]; else if (a == "--trace" && i + 1 < argc) trace = argv[++i]; }
  if (stim.empty() || out.empty()) { std::printf("usage: own_proto_sim --stim FILE --out LOG [--trace FILE.fst]\n"); return 2; }
  if (DMAC == 0 || L1CV != 2 || L1OWN == 0 || L1CFGV == 0 || L1NP < 2) { std::printf("own_proto_sim needs a build with DMAC = 1, L1CV = 2, L1CFGV = 1, L1OWN = 1 and two L1 ports\n"); return 2; }
  std::vector<Desc> I, O; std::vector<Rst> R; std::vector<Kcf> K; std::vector<Xrq> X; std::vector<Gop> Gs; std::vector<Ffl> Fs; std::vector<Pre> PM, PS; int cf[10] = {4, 0, 2, 1, 3, 2, 0, 1, 3, 2}, maxcyc = 100000, settle = 8, yv[4] = {0, 0, 0, 0}; long l1top = 0;
  FILE* f = std::fopen(stim.c_str(), "r"); if (!f) { std::printf("cannot open %s\n", stim.c_str()); return 2; }
  char cmd[8], hx[512];
  while (std::fscanf(f, "%7s", cmd) == 1) {
    if (cmd[0] == 'C') { for (int i = 0; i < 10; i++) if (std::fscanf(f, "%d", &cf[i]) != 1) return 2; }
    else if (cmd[0] == 'Z') { if (std::fscanf(f, "%d", &maxcyc) != 1) return 2; }
    else if (cmd[0] == 'T') { if (std::fscanf(f, "%d %ld", &settle, &l1top) != 2) return 2; }
    else if (cmd[0] == 'M') { Pre p; if (std::fscanf(f, "%ld %511s", &p.addr, hx) != 2) return 2; p.w = hexword(hx, L0WB); PM.push_back(p); }
    else if (cmd[0] == 'S') { Pre p; if (std::fscanf(f, "%ld %511s", &p.addr, hx) != 2) return 2; p.w = hexword(hx, L0WB); PS.push_back(p); }
    else if (cmd[0] == 'I') { Desc d; d.dep = -1; d.seal = 0; if (std::fscanf(f, "%d %d %d %d %d %d %ld %d %d", &d.nb, &d.base, &d.words, &d.last, &d.glg, &d.g0, &d.l1, &d.id, &d.tok) != 9) return 2; I.push_back(d); }
    else if (cmd[0] == 'O') { Desc d; if (std::fscanf(f, "%d %d %d %d %d %d %ld %d %d %d %d", &d.nb, &d.base, &d.words, &d.last, &d.glg, &d.g0, &d.l1, &d.id, &d.dep, &d.tok, &d.seal) != 11) return 2; O.push_back(d); }
    else if (cmd[0] == 'K') { Kcf k; if (std::fscanf(f, "%d %d %ld %ld %d", &k.cyc, &k.port, &k.lo, &k.hi, &k.man) != 5) return 2; K.push_back(k); }
    else if (cmd[0] == 'X') { Xrq x; if (std::fscanf(f, "%d %d %ld %d %d %d", &x.nb, &x.w, &x.addr, &x.words, &x.tok, &x.id) != 6) return 2; X.push_back(x); }
    else if (cmd[0] == 'G') { Gop g; if (std::fscanf(f, "%d %d %d %ld %ld %d %d %d", &g.nb, &g.op, &g.ent, &g.lo, &g.hi, &g.wr, &g.rdm, &g.gen) != 8) return 2; Gs.push_back(g); }
    else if (cmd[0] == 'F') { Ffl x; if (std::fscanf(f, "%d %d", &x.cyc, &x.len) != 2) return 2; Fs.push_back(x); }
    else if (cmd[0] == 'R') { Rst r; if (std::fscanf(f, "%d %d %d", &r.cyc, &r.len, &r.who) != 3) return 2; R.push_back(r); }
    else if (cmd[0] == 'Y') { for (int i = 0; i < 4; i++) if (std::fscanf(f, "%d", &yv[i]) != 1) return 2; }
    else { std::printf("stimulus: unknown line %s\n", cmd); return 2; }
  }
  std::fclose(f);
  VerilatedContext* ctx = new VerilatedContext; ctx->commandArgs(argc, argv);
  Vmatrix_subsystem_top* t = new Vmatrix_subsystem_top(ctx);
  uint64_t simtime = 0;
#if VM_TRACE_FST
  VerilatedFstC* tfp = nullptr;
  if (!trace.empty()) { ctx->traceEverOn(true); tfp = new VerilatedFstC; t->trace(tfp, 99); tfp->open(trace.c_str()); }
#endif
  auto eval = [&]() { t->eval();
#if VM_TRACE_FST
    if (tfp) tfp->dump(simtime);
#endif
    simtime++; };
  FILE* lg = std::fopen(out.c_str(), "w"); if (!lg) return 2;
  // static configuration; everything of the engine, the vector client and the external writer idle
  t->cfg_pw = cf[0]; t->cfg_prw = cf[1]; t->cfg_pdm = cf[2]; t->cfg_pgc = cf[3]; t->cfg_pgi = cf[4]; t->gcfg_vl = cf[5]; t->cfg_rpm = cf[6]; t->cfg_rpgc = cf[7]; t->cfg_rpgi = cf[8]; t->cfg_rpd = cf[9];
  t->cfg_wurg = (F + 1) / 2; t->cfg_dmalanes = L0NWL; t->gcfg_gap = 0; t->cfg_resglg = clog2c(L0NB); t->cfg_epoch = 0;
  t->l1_on = 1; t->l1_flush = 1; t->l1q_valid = 0; t->l1s_en = 0; t->l1_rq_valid = 0; t->xs_fl_req = 0;
  { const int IGWd = clog2c(INGNI + 1), OWd = clog2c(DONO + 1);
    for (int p = 0; p < L1NP; p++) { S(t->cfg_l1iw, p * IGWd, IGWd, INGNI); S(t->cfg_l1ew, p * OWd, OWd, DONO); S(t->cfg_l1rmax, p * 8, 8, 255); S(t->cfg_l1wmax, p * 8, 8, 255);
      S(t->cfg_l1wlo, p * L1AW1, L1AW1, 0); S(t->cfg_l1whi, p * L1AW1, L1AW1, 0); }
    t->cfg_l1v = 0; t->cfg_l1m = 0; t->xs_rq_valid = 0; t->xs_wq_valid = 0; t->xs_rc_valid = 0; t->xs_eg_count = 0; t->xs_ig_take = 0; t->it_tok = 0; t->ot_tok = 0; t->ot_seal = 0;
    t->cfg_l1pri = 0; }
  t->rst_n = 0; t->l1_rst_n = 0; t->clk = 0; t->bd_we = 0; t->l1_bd_we = 0; t->it_valid = 0; t->ot_valid = 0; t->ic_ready = 1; t->oc_ready = 1; eval();
  for (auto& p : PM) { t->bd_we = 1; t->bd_addr = p.addr; setw(t->bd_wdata, 0, L0WB, p.w); t->clk = 1; eval(); t->clk = 0; eval(); }
  t->bd_we = 0;
  for (auto& p : PS) { t->l1_bd_we = 1; t->l1_bd_addr = p.addr; setw(t->l1_bd_wdata, 0, L0WB, p.w); t->clk = 1; eval(); t->clk = 0; eval(); }
  t->l1_bd_we = 0;
  for (int i = 0; i < 4; i++) { t->clk = 1; eval(); t->clk = 0; eval(); }
  int cyc = 0, di = 0, oi = 0, ri = 0, idle = 0, rst_left = 0, rst_who = 0, live_i = 0, live_o = 0, up_q = 0, open_q = 0;
  std::vector<char> iok(I.size(), 0);      // direction-0 descriptors whose OK outcome was seen (for the dependencies of read-out descriptors)
  std::vector<int> iq;                      // indices of the accepted direction-0 descriptors whose outcome is owed, in order
  bool n_it = false, n_ot = false, n_rst = true, n_l1rst = true, n_icr = true, n_ocr = true;
  std::vector<int> gfl;      // control operations accepted and not answered
  int x_seen = -1; int xi = 0, gi = 0, p1_q = 0, last_ev = 0, n_cfgv = 0, n_epoch = 0; bool n_x = false, n_g = false, n_fl = false; std::vector<Wq> wq; unsigned long long own_s = 0, own_g = 0;
  std::vector<long> k_lo(L1NP, 0), k_hi(L1NP, 0); std::vector<int> k_m(L1NP, 0);
  for (auto& k : K) if (k.cyc > last_ev) last_ev = k.cyc;
  for (auto& x : Fs) if (x.cyc + x.len > last_ev) last_ev = x.cyc + x.len;
  auto drive = [&]() {      // the inputs of the cycle that begins now
    t->rst_n = n_rst; t->l1_rst_n = n_l1rst; t->ic_ready = n_icr; t->oc_ready = n_ocr;
    t->it_valid = n_it;
    if (n_it) { const Desc& d = I[di]; t->it_base = d.base; t->it_words = d.words; t->it_last = d.last; t->it_glg = d.glg; t->it_g0 = d.g0; t->it_l1 = (uint32_t)d.l1; t->it_id = d.id; }
    t->ot_valid = n_ot;
    if (n_ot) { const Desc& o = O[oi]; t->ot_base = o.base; t->ot_words = o.words; t->ot_last = o.last; t->ot_glg = o.glg; t->ot_g0 = o.g0; t->ot_l1 = (uint32_t)o.l1; t->ot_id = o.id; t->ot_tok = o.tok; t->ot_seal = o.seal; }
    if (n_it) t->it_tok = I[di].tok;
    // the L1 side: configuration updates, port 1's flush, its request, its control operation, the words of its accepted writes
    t->cfg_l1v = n_cfgv; { int m = 0; for (int p = 0; p < L1NP; p++) { S(t->cfg_l1wlo, p * L1AW1, L1AW1, k_lo[p]); S(t->cfg_l1whi, p * L1AW1, L1AW1, k_hi[p]); m |= k_m[p] << p; } t->cfg_l1m = m; }
    S(t->xs_fl_req, 0, 1, n_fl);
    S(t->xs_rq_valid, 0, 1, n_x && X[xi].w == 0); S(t->xs_wq_valid, 0, 1, n_x && X[xi].w == 1);
    if (n_x) { const Xrq& x = X[xi];
      // (stage f.2) a READ record with a nonzero identifier is a client that CHANGES its request while it is offered: in the first cycle it presents the next word's address
      bool glitch = x.w == 0 && x.id != 0 && x_seen != xi; x_seen = xi;
      if (x.w == 0) { S(t->xs_rq_addr, 0, 32, (uint64_t)(x.addr + (glitch ? L0WB : 0))); S(t->xs_rq_words, 0, 16, x.words); S(t->xs_rq_last, 0, clog2c(L0WB + 1), 0); S(t->xs_rq_tok, 0, OWTK, x.tok); }
      else { S(t->xs_wq_addr, 0, 32, (uint64_t)x.addr); S(t->xs_wq_words, 0, 16, x.words); S(t->xs_wq_last, 0, clog2c(L0WB + 1), 0); S(t->xs_wq_tok, 0, OWTK, x.tok); S(t->xs_wq_id, 0, 8, x.id); S(t->xs_wq_epoch, 0, 2, n_epoch); } }
    S(t->xs_rc_valid, 0, 1, n_g);
    if (n_g) { const Gop& g = Gs[gi]; S(t->xs_rc_op, 0, 2, g.op); S(t->xs_rc_ent, 0, OWRW, g.ent); S(t->xs_rc_lo, 0, L1AW1, g.lo); S(t->xs_rc_hi, 0, L1AW1, g.hi); S(t->xs_rc_wr, 0, OWPW, g.wr); S(t->xs_rc_rdm, 0, L1NP, g.rdm); S(t->xs_rc_gen, 0, L1OWNGW, g.gen); }
    { int n = 0; if (!wq.empty()) { n = wq[0].words - wq[0].sent; if (n > DONO) n = DONO; }
      S(t->xs_eg_count, 0, XOW, n);
      for (int x = 0; x < DONO; x++) { Word w; for (int b = 0; b < L0WB; b++) w.b[b] = (x < n) ? (uint8_t)((wq[0].id * 31 + (wq[0].sent + x) * 7 + b + 1) & 255) : 0; setw(t->xs_eg_data, x * WBITS, L0WB, w); } }
  };
  auto takes = [&]() { S(t->xs_ig_take, 0, XIW, (int)G(t->xs_ig_count, 0, XIW)); t->eval(); };      // port 1 takes every word it is offered (combinational, as the SV bench's assign)
  auto decide = [&]() {     // what to offer in cycle cyc + 1
    int c1 = cyc + 1;
    n_rst = !(rst_left > 0 && (rst_who & 1)); n_l1rst = !(rst_left > 0 && (rst_who & 2));
    n_icr = (yv[1] == 0) || (c1 % yv[1]) < yv[0]; n_ocr = (yv[3] == 0) || (c1 % yv[3]) < yv[2];
    if (!n_rst) { n_it = n_ot = false; return; }
    n_it = di < (int)I.size() && c1 >= I[di].nb;
    n_ot = oi < (int)O.size() && c1 >= O[oi].nb && (O[oi].dep < 0 || iok[O[oi].dep]);
  };
  auto decide_l1 = [&]() {  // the L1 side in cycle cyc + 1: not touched by a reset of the PE
    int c1 = cyc + 1;
    n_cfgv = 0; for (auto& k : K) if (k.cyc == c1) { n_cfgv |= 1 << k.port; k_lo[k.port] = k.lo; k_hi[k.port] = k.hi; k_m[k.port] = k.man; }
    n_fl = false; for (auto& x : Fs) { if (c1 >= x.cyc && c1 < x.cyc + x.len) n_fl = true; if (c1 == x.cyc) wq.clear(); }
    n_x = xi < (int)X.size() && c1 >= X[xi].nb; n_g = gi < (int)Gs.size() && c1 >= Gs[gi].nb;
    n_epoch = (int)G(t->xs_epoch, 0, 2);
  };
  t->rst_n = 1; t->l1_rst_n = 1; t->clk = 1; eval(); t->clk = 0; eval();      // the resets are released; nothing is offered yet
  decide(); decide_l1(); drive(); eval(); takes();                              // the inputs of cycle 1
  bool fin = false;
  while (!fin) {
    cyc++;
    // ---- what happened in the cycle that just ended
    if (t->rst_n) {
      if ((int)t->lk_up != up_q) { up_q = (int)t->lk_up; std::fprintf(lg, "up %d %d\n", cyc, up_q); }      // the link state first: what follows in this cycle happened under it
      if (t->lk_abort) std::fprintf(lg, "ab %d\n", cyc);
      if (t->it_valid && t->it_ready) { if (t->it_err) std::fprintf(lg, "ierr %d %d %d\n", cyc, di, (int)t->it_code); else { std::fprintf(lg, "iacc %d %d\n", cyc, di); iq.push_back(di); live_i++; } di++; }
      if (t->ic_valid && t->ic_ready) { std::fprintf(lg, "iout %d %d %d\n", cyc, (int)t->ic_id, (int)t->ic_status);
        if (!iq.empty()) { if (t->ic_status == 0) iok[iq.front()] = 1; iq.erase(iq.begin()); } live_i--; }
      if (t->ot_valid && t->ot_ready) { if (t->ot_err) std::fprintf(lg, "oerr %d %d %d\n", cyc, oi, (int)t->ot_code); else { std::fprintf(lg, "oacc %d %d\n", cyc, oi); live_o++; } oi++; }
      if (t->oc_valid && t->oc_ready) { std::fprintf(lg, "oout %d %d %d %d\n", cyc, (int)t->oc_id, (int)t->oc_status, (int)t->oc_sealed); live_o--; }
      if ((int)t->ig_take > 0) std::fprintf(lg, "ltake %d %d\n", cyc, (int)t->ig_take);
      for (int x = 0; x < L0NWX; x++) if (G(t->wr_valid, x, 1) && G(t->wr_ready, x, 1)) {
        std::fprintf(lg, "wr %d %d %d ", cyc, x / L0NWL, (int)G(t->wr_addr, x * L0AWD, L0AWD)); hexw(lg, getw(t->wr_data, x * WBITS, L0WB)); std::fprintf(lg, " %llx\n", (unsigned long long)G(t->wr_mask, x * L0MKW, L0MKW));
      }
      if (t->dm_done) std::fprintf(lg, "ddone %d\n", cyc);
      if (t->l1_k_valid) std::fprintf(lg, "kack %d %d %d\n", cyc, (int)t->l1_k_id, (int)t->l1_k_epoch);
      if (t->od_done) std::fprintf(lg, "odone %d %d\n", cyc, (int)t->od_id);
      for (int l = 0; l < DONL; l++) if (G(t->oq_valid, l, 1) && G(t->oq_grant, l, 1)) std::fprintf(lg, "ord %d %d %d\n", cyc, l, (int)G(t->oq_addr, l * L0AWD, L0AWD));
      if (t->osr_valid) std::fprintf(lg, "osr %d %d\n", cyc, (int)t->osr_id);
    }
    if ((int)G(t->l1_open, 0, 1) != open_q) { open_q = (int)G(t->l1_open, 0, 1); std::fprintf(lg, "open %d %d\n", cyc, open_q); }
    for (int x = 0; x < (int)t->l1_cm_count; x++) std::fprintf(lg, "cm %d %u %d\n", cyc, (unsigned)G(t->l1_cm_addr, x * 32, 32), (int)G(t->l1_cm_bytes, x * 8, 8));      // the L1 commits also while the PE is in reset
    // ---- the L1 side: port 1, configuration, the region table
    if ((int)G(t->l1_open, 1, 1) != p1_q) { p1_q = (int)G(t->l1_open, 1, 1); std::fprintf(lg, "p1 %d %d\n", cyc, p1_q); }
    for (int p = 0; p < L1NP; p++) if (G(t->cfg_l1v, p, 1)) std::fprintf(lg, "cfg %d %d %d\n", cyc, p, (int)G(t->cfg_l1ok, p, 1));
    if (n_x) { const Xrq& x = X[xi]; bool rdy = x.w ? G(t->xs_wq_ready, 0, 1) : G(t->xs_rq_ready, 0, 1);
      if (rdy) { bool e = x.w ? G(t->xs_wq_err, 0, 1) : G(t->xs_rq_err, 0, 1); int c4 = (int)(x.w ? G(t->xs_wq_code4, 0, 4) : G(t->xs_rq_code4, 0, 4)), c3 = (int)(x.w ? G(t->xs_wq_code, 0, 3) : G(t->xs_rq_code, 0, 3));
        std::fprintf(lg, "xq %d %d %d\n", cyc, xi, e ? (c4 ? c4 : c3) : 0); if (!e && x.w) wq.push_back(Wq{x.id, x.words, 0}); xi++; } }
    { int tk = (int)G(t->xs_eg_take, 0, XOW); if (tk > 0) { std::fprintf(lg, "xw %d %d\n", cyc, tk); if (!wq.empty()) { wq[0].sent += tk; if (wq[0].sent >= wq[0].words) wq.erase(wq.begin()); } } }
    if (G(t->xs_k_valid, 0, 1)) std::fprintf(lg, "xk %d %d\n", cyc, (int)G(t->xs_k_id, 0, 8));
    { int n = (int)G(t->xs_ig_count, 0, XIW); for (int x = 0; x < n; x++) { std::fprintf(lg, "xd %d ", cyc); hexw(lg, getw(t->xs_ig_data, x * WBITS, L0WB)); std::fprintf(lg, "\n"); } }
    if (n_g && G(t->xs_rc_ready, 0, 1)) { std::fprintf(lg, "ra %d %d\n", cyc, gi); gfl.push_back(gi); gi++; }      // accepted; answered at xs_rc_rvalid (the same cycle, or two later: clause RC-5)
    if (G(t->xs_rc_rvalid, 0, 1) && !gfl.empty()) { std::fprintf(lg, "rc %d %d %d %d %d %d\n", cyc, gfl[0], (int)G(t->xs_rc_err, 0, 1), (int)G(t->xs_rc_code, 0, 4), (int)G(t->xs_rc_state, 0, 2), (int)G(t->xs_rc_gout, 0, L1OWNGW)); gfl.erase(gfl.begin()); }
    if (!G(t->l1_open, 1, 1) || !t->l1_rst_n) gfl.clear();      // an operation of a port that closed is cancelled: no answer (RC-3)
    { unsigned long long s_ = G(t->own_state, 0, L1OWNR * 2), g_ = G(t->own_gen, 0, L1OWNR * L1OWNGW); if (s_ != own_s || g_ != own_g) { own_s = s_; own_g = g_; std::fprintf(lg, "own %d %llx %llx\n", cyc, s_, g_); } }
    // ---- resets, end
    if (rst_left > 0) { rst_left--; if (rst_left == 0 && (rst_who & 1)) { iq.clear(); live_i = live_o = 0; up_q = 0; } if (rst_left == 0 && (rst_who & 2)) wq.clear(); }
    else if (ri < (int)R.size() && cyc + 1 >= R[ri].cyc) { rst_left = R[ri].len; rst_who = R[ri].who; std::fprintf(lg, "reset %d %d %d\n", cyc + 1, R[ri].len, R[ri].who); ri++; }
    else {
      bool all = di == (int)I.size() && oi == (int)O.size() && ri == (int)R.size() && live_i == 0 && live_o == 0 && !t->dm_busy && !t->do_busy && (int)t->ig_level == 0 && t->lk_up && xi == (int)X.size() && gi == (int)Gs.size() && gfl.empty() && wq.empty() && cyc > last_ev;
      idle = all ? idle + 1 : 0;
      if (idle >= settle) fin = true;
    }
    if (cyc >= maxcyc) { std::fprintf(lg, "timeout %d\n", cyc); fin = true; }
    decide(); decide_l1();
    t->clk = 1; eval(); drive(); t->clk = 0; eval(); takes();
  }
  for (int a = 0; a < NWORDS; a++) { t->bd_addr = a; t->eval(); std::fprintf(lg, "M %d ", a); hexw(lg, getw(t->bd_rdata, 0, L0WB)); std::fprintf(lg, "\n"); }
  for (long a = 0; a < l1top; a++) { t->l1_bd_addr = a; t->eval(); if ((int)t->l1_bd_rdata != 0) std::fprintf(lg, "L %ld %02x\n", a, (int)t->l1_bd_rdata); }
  std::fprintf(lg, "LK %d %d\n", (int)t->lk_aborts, (int)t->lk_error);
  std::fprintf(lg, "FAULT %d %d\n", (int)t->own_ovf, (int)t->og_mismatch);
  for (int i = 0; i < 18; i++) std::fprintf(lg, "PROTO %d %llu %u\n", i, (unsigned long long)G(t->pm_cnt, i * 32, 32), (unsigned)G(t->pm_viol, i * 16, 16));
  for (int i = 0; i < 6; i++) std::fprintf(lg, "PROTO2 %d %llu %u\n", i, (unsigned long long)G(t->pm2_cnt, i * 32, 32), (unsigned)G(t->pm2_viol, i * 16, 16));
  for (int i = 0; i < 8; i++) std::fprintf(lg, "PROTO3 %d 0 %u\n", i, (unsigned)G(t->pm3_viol, i * 16, 16));
  std::fprintf(lg, "end %d\n", cyc);
  std::fclose(lg);
#if VM_TRACE_FST
  if (tfp) tfp->close();
#endif
  t->final();
  std::printf("own_proto_sim: %d cycles, log %s\n", cyc, out.c_str());
  return 0;
}
