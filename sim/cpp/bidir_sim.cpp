// bidir_sim: protocol-level driver of rtl/matrix_subsystem_top.sv with both DMA directions, the behavioural L1 model on the two links, the
// vector client, the external writer and operand-reader beats, the matrix engine idle (PE-1.3, docs/25, docs/18).
// It replays a STIMULUS FILE written by tools/bidir.py and writes a TRANSACTION LOG. The SystemVerilog bench sim/sv/protocol/tb_bidir.sv
// does exactly the same from the same file; the two logs must be identical, and model/reference/bidir_contract.py checks the log against
// contract version 2. Nothing is random here: every decision is in the stimulus file or in the L1 model's explicit state.
//
// Driver rules (one decision per channel per cycle, from what was sampled at the last clock edge; every offer is HELD until taken):
//   D  a DMA-in descriptor and its L1 read request are offered together from the `not before` cycle on; the next pair when both were taken.
//   O  a read-out descriptor is offered from its `not before` cycle on, and only after the DMA-in descriptor it names has completed.
//   G, X  vector descriptors and external writes as in proto_sim.   B  operand-reader beats: beat k of `count` (words base + (k * stride + j)
//   mod span) from cycle `start` on, `gap` idle cycles after each acceptance.
//   R  reset for `len` cycles from the given cycle; the epoch ends, the epoch number of the L1 link goes up by one.
// Log, one line per event, at the cycle of the clock edge that ended it:
//   dacc c i | racc c i | ltake c n | dtake c n | wr c client addr data mask | ddone c | oacc c i | oerr c i | ohdr c id | ord c lane addr | ew c data |
//   cm c addr bytes | kack c id epoch | odone c id | osr c id | kign c | drop c | brd c lane addr | bacc c k | gacc c i | rd c addr | rdata c lane data | gdone c |
//   reset c len | M addr data | L addr byte | RSV max | PROTO .. | PROTO2 ..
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
constexpr int LD_ = (KMAX > C) ? KMAX : C, BWE = (BW == 0) ? LD_ : BW, BUSB = BWE * 2;
constexpr int L0NL = (BUSB / L0WB < 1 ? 1 : BUSB / L0WB) + ((L0FIX != 0) ? 0 : 1), L0AWD = clog2c((long long)L0NB * L0DEPTH), L0NWL = (C * 4 + L0WB - 1) / L0WB;
constexpr int L0NWC = 2 + (DMA ? 1 : 0) + (GVU ? 1 : 0), L0NWX = L0NWC * L0NWL, L0MKW = L0WB / L0MASKG, BGX = (L0NWC - 1) * L0NWL, WBITS = L0WB * 8, NWORDS = L0NB * L0DEPTH;
constexpr int L0NWW = clog2c(L0NL + 1), L0NBW = clog2c(BUSB + 1);

struct Desc { int nb, base, words, glg, g0, l1; };
struct Out { int nb, base, words, last, glg, g0, l1, id, dep; };
struct Ext { int nb, addr; Word w; };
struct Vop { int nb, op, s0, s1, d, words, crit, dep; };
struct Epoch { std::vector<Desc> D; std::vector<Out> O; std::vector<Ext> X; std::vector<Vop> G; int b_start = 0, b_count = 0, b_nw = 1, b_gap = 0, b_base = 0, b_span = 1, b_stride = 1, rst_cyc = -1, rst_len = 0; };
struct Pre { int addr; Word w; };

static void hexw(FILE* f, const Word& w) { for (int b = L0WB - 1; b >= 0; b--) std::fprintf(f, "%02x", w.b[b]); }

int main(int argc, char** argv) {
  std::string stim, out, trace;
  for (int i = 1; i < argc; i++) { std::string a = argv[i]; if (a == "--stim" && i + 1 < argc) stim = argv[++i]; else if (a == "--out" && i + 1 < argc) out = argv[++i]; else if (a == "--trace" && i + 1 < argc) trace = argv[++i]; }
  if (stim.empty() || out.empty()) { std::printf("usage: bidir_sim --stim FILE --out LOG [--trace FILE.fst]\n"); return 2; }
  std::vector<Epoch> E; std::vector<Pre> PM, PS; int cf[10] = {4, 0, 2, 1, 3, 2, 0, 1, 3, 2}, maxcyc = 100000; long L[27] = {};
  FILE* f = std::fopen(stim.c_str(), "r"); if (!f) { std::printf("cannot open %s\n", stim.c_str()); return 2; }
  char cmd[8], hx[512];
  while (std::fscanf(f, "%7s", cmd) == 1) {
    if (cmd[0] == 'C') { for (int i = 0; i < 10; i++) if (std::fscanf(f, "%d", &cf[i]) != 1) return 2; }
    else if (cmd[0] == 'Z') { if (std::fscanf(f, "%d", &maxcyc) != 1) return 2; }
    else if (cmd[0] == 'L') { for (int i = 0; i < 27; i++) if (std::fscanf(f, "%ld", &L[i]) != 1) return 2; }
    else if (cmd[0] == 'M') { Pre p; if (std::fscanf(f, "%d %511s", &p.addr, hx) != 2) return 2; p.w = hexword(hx, L0WB); PM.push_back(p); }
    else if (cmd[0] == 'S') { Pre p; if (std::fscanf(f, "%d %511s", &p.addr, hx) != 2) return 2; p.w = hexword(hx, L0WB); PS.push_back(p); }
    else if (cmd[0] == 'E') E.emplace_back();
    else if (cmd[0] == 'D') { Desc d; if (std::fscanf(f, "%d %d %d %d %d %d", &d.nb, &d.base, &d.words, &d.glg, &d.g0, &d.l1) != 6) return 2; E.back().D.push_back(d); }
    else if (cmd[0] == 'O') { Out o; if (std::fscanf(f, "%d %d %d %d %d %d %d %d %d", &o.nb, &o.base, &o.words, &o.last, &o.glg, &o.g0, &o.l1, &o.id, &o.dep) != 9) return 2; E.back().O.push_back(o); }
    else if (cmd[0] == 'X') { Ext x; if (std::fscanf(f, "%d %d %511s", &x.nb, &x.addr, hx) != 3) return 2; x.w = hexword(hx, L0WB); E.back().X.push_back(x); }
    else if (cmd[0] == 'G') { Vop g; if (std::fscanf(f, "%d %d %d %d %d %d %d %d", &g.nb, &g.op, &g.s0, &g.s1, &g.d, &g.words, &g.crit, &g.dep) != 8) return 2; E.back().G.push_back(g); }
    else if (cmd[0] == 'B') { Epoch& e = E.back(); if (std::fscanf(f, "%d %d %d %d %d %d %d", &e.b_start, &e.b_count, &e.b_nw, &e.b_gap, &e.b_base, &e.b_span, &e.b_stride) != 7) return 2; }
    else if (cmd[0] == 'R') { if (std::fscanf(f, "%d %d", &E.back().rst_cyc, &E.back().rst_len) != 2) return 2; }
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
  // static configuration; everything of the engine idle
  t->cfg_pw = cf[0]; t->cfg_prw = cf[1]; t->cfg_pdm = cf[2]; t->cfg_pgc = cf[3]; t->cfg_pgi = cf[4]; t->gcfg_vl = cf[5]; t->cfg_rpm = cf[6]; t->cfg_rpgc = cf[7]; t->cfg_rpgi = cf[8]; t->cfg_rpd = cf[9];
  t->cfg_wurg = (F + 1) / 2; t->cfg_dmalanes = L0NWL; t->gcfg_gap = 0; t->cfg_resglg = clog2c(L0NB); t->cfg_epoch = 0;
  t->l1_on = 1; t->l1_rlat = L[0]; t->l1_wlat = L[1]; t->l1_klat = L[2]; t->l1_clat = L[3]; t->l1_iw = L[4]; t->l1_ew = L[5]; t->l1_cw = L[6]; t->l1_shared = L[7]; t->l1_sw = L[8]; t->l1_rmax = L[9]; t->l1_wmax = L[10];
  // PE-1.4: with the L1 memory subsystem as RTL (parameter L1) only the widths and the outstanding limits of the L line apply
  { const int IGWd = clog2c(INGNI + 1), OWd = clog2c(DONO + 1); for (int p = 0; p < L1NP; p++) { S(t->cfg_l1iw, p * IGWd, IGWd, L[4]); S(t->cfg_l1ew, p * OWd, OWd, L[5]); S(t->cfg_l1rmax, p * 8, 8, L[9]); S(t->cfg_l1wmax, p * 8, 8, L[10]); } t->cfg_l1pri = 0; t->l1q_valid = 0; t->l1s_en = 0; }
  t->l1_wfifo = L[11]; t->l1_credit = L[12]; t->l1_cred = L[13]; t->l1_ion = L[14]; t->l1_iper = L[15]; t->l1_ithr = L[16]; t->l1_iseed = L[17]; t->l1_eon = L[18]; t->l1_eper = L[19]; t->l1_ethr = L[20]; t->l1_eseed = L[21];
  t->l1_estall_at = L[22]; t->l1_estall_len = L[23]; t->l1_flush = L[24];
  const long l1top = L[25], settle = L[26];
  t->rst_n = 0; t->clk = 0; t->bd_we = 0; t->l1_bd_we = 0; eval();
  for (auto& p : PM) { t->bd_we = 1; t->bd_addr = p.addr; setw(t->bd_wdata, 0, L0WB, p.w); t->clk = 1; eval(); t->clk = 0; eval(); }
  t->bd_we = 0;
  for (auto& p : PS) { t->l1_bd_we = 1; t->l1_bd_addr = p.addr; setw(t->l1_bd_wdata, 0, L0WB, p.w); t->clk = 1; eval(); t->clk = 0; eval(); }
  t->l1_bd_we = 0;
  for (int i = 0; i < 4; i++) { t->clk = 1; eval(); t->clk = 0; eval(); }
  int e = 0, cyc = 0, di = 0, oi = 0, gi = 0, xi = 0, bk = 0, bgap = 0, ndone = 0, nodone = 0, noerr = 0, ngdone = 0, idle = 0, rst_left = 0, rsvmax = 0;
  bool dt_done = false, rq_done = false;
  // next-cycle inputs
  bool n_dt = false, n_rq = false, n_ot = false, n_gt = false, n_bg = false, n_bt = false, n_rst = true;
  auto drive = [&]() {      // the inputs of the cycle that begins now
    Epoch& ep = E[e];
    t->rst_n = n_rst; t->cfg_epoch = e & 3;
    t->dt_valid = n_dt; t->l1_rq_valid = n_rq;
    if (n_dt || n_rq) { const Desc& d = ep.D[di]; t->dt_base = d.base; t->dt_words = d.words; t->dt_glg = d.glg; t->dt_g0 = d.g0; t->l1_rq_addr = d.l1; t->l1_rq_words = d.words; t->l1_rq_last = 0; }
    t->ot_valid = n_ot;
    if (n_ot) { const Out& o = ep.O[oi]; t->ot_base = o.base; t->ot_words = o.words; t->ot_last = o.last; t->ot_glg = o.glg; t->ot_g0 = o.g0; t->ot_l1 = o.l1; t->ot_id = o.id; }
    t->gt_valid = n_gt;
    if (n_gt) { const Vop& g = ep.G[gi]; t->gt_op = g.op; t->gt_words = g.words; t->gt_crit = g.crit; S(t->gt_base, 0, L0AWD, g.s0); S(t->gt_base, L0AWD, L0AWD, g.s1); S(t->gt_base, 2 * L0AWD, L0AWD, g.d);
              for (int s = 0; s < 3; s++) { S(t->gt_glg, s * 4, 4, clog2c(L0NB)); S(t->gt_g0, s * 8, 8, 0); } }
    S(t->bg_valid, 0, 1, n_bg);
    if (n_bg) { const Ext& x = ep.X[xi]; S(t->bg_addr, 0, L0AWD, x.addr); setw(t->bg_data, 0, L0WB, x.w); S(t->bg_mask, 0, L0MKW, ~0ull); }
    S(t->d_valid, 0, 1, n_bt);
    if (n_bt) { S(t->d_nw, 0, L0NWW, ep.b_nw); S(t->d_nbytes, 0, L0NBW, ep.b_nw * L0WB); for (int j = 0; j < L0NL; j++) S(t->d_addr, j * L0AWD, L0AWD, ep.b_base + ((bk * ep.b_stride + j) % ep.b_span)); }
  };
  auto decide = [&]() {     // what to offer in cycle cyc + 1
    Epoch& ep = E[e]; int c1 = cyc + 1;
    if (rst_left > 0) { n_rst = false; n_dt = n_rq = n_ot = n_gt = n_bg = n_bt = false; return; }
    n_rst = true;
    bool dnow = (DMA != 0) && di < (int)ep.D.size() && c1 >= ep.D[di].nb;
    n_dt = dnow && !dt_done; n_rq = dnow && !rq_done;
    n_ot = (DMAO != 0) && oi < (int)ep.O.size() && c1 >= ep.O[oi].nb && ndone > ep.O[oi].dep;
    n_gt = (GVU != 0) && gi < (int)ep.G.size() && c1 >= ep.G[gi].nb && ndone > ep.G[gi].dep;
    n_bg = xi < (int)ep.X.size() && c1 >= ep.X[xi].nb;
    n_bt = bk < ep.b_count && c1 >= ep.b_start && bgap == 0;
  };
  t->rst_n = 1; t->clk = 1; eval(); t->clk = 0; eval();          // the reset is released; nothing is offered yet
  decide(); drive(); eval();                                      // the inputs of cycle 1
  bool fin = false;
  while (!fin) {
    cyc++;
    Epoch& ep = E[e];
    // ---- what happened in the cycle that just ended
    if (t->rst_n) {
      if (t->dt_valid && t->dt_ready) { std::fprintf(lg, "dacc %d %d\n", cyc, di); dt_done = true; }
      if (t->l1_rq_valid && t->l1_rq_ready) { std::fprintf(lg, "racc %d %d\n", cyc, di); rq_done = true; }
      if (dt_done && rq_done) { di++; dt_done = rq_done = false; }
      if ((int)t->ig_take > 0) std::fprintf(lg, "ltake %d %d\n", cyc, (int)t->ig_take);
      if ((int)t->ds_take > 0) std::fprintf(lg, "dtake %d %d\n", cyc, (int)t->ds_take);
      for (int x = 0; x < L0NWX; x++) if (G(t->wr_valid, x, 1) && G(t->wr_ready, x, 1)) {
        std::fprintf(lg, "wr %d %d %d ", cyc, x / L0NWL, (int)G(t->wr_addr, x * L0AWD, L0AWD)); hexw(lg, getw(t->wr_data, x * WBITS, L0WB)); std::fprintf(lg, " %llx\n", (unsigned long long)G(t->wr_mask, x * L0MKW, L0MKW));
      }
      if (G(t->bg_valid, 0, 1) && G(t->wr_ready, BGX, 1)) xi++;
      if (t->dm_done) { std::fprintf(lg, "ddone %d\n", cyc); ndone++; }
      if (t->ot_valid && t->ot_ready) { std::fprintf(lg, "%s %d %d\n", t->ot_err ? "oerr" : "oacc", cyc, oi); if (t->ot_err) noerr++; oi++; }
      if (t->oh_valid && t->l1_oh_ready) std::fprintf(lg, "ohdr %d %d\n", cyc, (int)t->oh_id);
      for (int l = 0; l < DONL; l++) if (G(t->oq_valid, l, 1) && G(t->oq_grant, l, 1)) std::fprintf(lg, "ord %d %d %d\n", cyc, l, (int)G(t->oq_addr, l * L0AWD, L0AWD));
      for (int x = 0; x < (int)t->l1_eg_take; x++) { std::fprintf(lg, "ew %d ", cyc); hexw(lg, getw(t->eg_data, x * WBITS, L0WB)); std::fprintf(lg, "\n"); }
      if (t->l1_k_valid) std::fprintf(lg, "kack %d %d %d\n", cyc, (int)t->l1_k_id, (int)t->l1_k_epoch);
      if (t->od_done) { std::fprintf(lg, "odone %d %d\n", cyc, (int)t->od_id); nodone++; }
      if (t->osr_valid) std::fprintf(lg, "osr %d %d\n", cyc, (int)t->osr_id);
      if (t->do_kerr) std::fprintf(lg, "kign %d\n", cyc);
      if (t->do_drop) std::fprintf(lg, "drop %d\n", cyc);
      if ((int)t->do_occ + (int)t->do_resv > rsvmax) rsvmax = (int)t->do_occ + (int)t->do_resv;
      for (int l = 0; l < L0NL; l++) if (G(t->rq_valid, l, 1) && G(t->rq_grant, l, 1)) std::fprintf(lg, "brd %d %d %d\n", cyc, l, (int)G(t->mq_addr, l * L0AWD, L0AWD));
      if (G(t->d_valid, 0, 1) && G(t->d_ready, 0, 1)) { std::fprintf(lg, "bacc %d %d\n", cyc, bk); bk++; bgap = ep.b_gap; } else if (bgap > 0) bgap--;
      if (t->gt_valid && t->gt_ready) { std::fprintf(lg, "gacc %d %d\n", cyc, gi); gi++; }
      for (int l = 0; l < L0NL; l++) if (G(t->gq_valid, l, 1) && G(t->gq_grant, l, 1)) std::fprintf(lg, "rd %d %d\n", cyc, (int)G(t->gq_addr, l * L0AWD, L0AWD));
      for (int l = 0; l < L0NL; l++) if (G(t->gs_valid, l, 1)) { std::fprintf(lg, "rdata %d %d ", cyc, l); hexw(lg, getw(t->gs_data, l * WBITS, L0WB)); std::fprintf(lg, "\n"); }
      if (t->gv_done) { std::fprintf(lg, "gdone %d\n", cyc); ngdone++; }
    }
    for (int x = 0; x < (int)t->l1_cm_count; x++) std::fprintf(lg, "cm %d %u %d\n", cyc, (unsigned)G(t->l1_cm_addr, x * 32, 32), (int)G(t->l1_cm_bytes, x * 8, 8));      // also during a reset of the PE (an L1 with its own reset domain)
    // ---- reset, epochs, end
    if (rst_left > 0) { rst_left--; if (rst_left == 0) { e++; di = oi = gi = xi = bk = bgap = ndone = nodone = noerr = ngdone = 0; dt_done = rq_done = false; } }
    else if (ep.rst_cyc >= 0 && cyc + 1 == ep.rst_cyc) { rst_left = ep.rst_len; std::fprintf(lg, "reset %d %d\n", cyc + 1, ep.rst_len); }
    else if (e == (int)E.size() - 1) {
      bool all = di == (int)ep.D.size() && ndone == (int)ep.D.size() && xi == (int)ep.X.size() && ((GVU == 0) || (gi == (int)ep.G.size() && ngdone == (int)ep.G.size())) && !t->dm_busy && !t->gv_busy && (int)t->ig_level == 0 &&
                 oi == (int)ep.O.size() && nodone + noerr == (int)ep.O.size() && !t->do_busy && bk == ep.b_count && (int)t->rd_slots == 0;
      idle = all ? idle + 1 : 0;
      if (idle >= settle) fin = true;
    }
    if (cyc >= maxcyc) { std::fprintf(lg, "timeout %d\n", cyc); fin = true; }
    decide();
    t->clk = 1; eval(); drive(); t->clk = 0; eval();
  }
  for (int a = 0; a < NWORDS; a++) { t->bd_addr = a; t->eval(); std::fprintf(lg, "M %d ", a); hexw(lg, getw(t->bd_rdata, 0, L0WB)); std::fprintf(lg, "\n"); }
  for (long a = 0; a < l1top; a++) { t->l1_bd_addr = a; t->eval(); if ((int)t->l1_bd_rdata != 0) std::fprintf(lg, "L %ld %02x\n", a, (int)t->l1_bd_rdata); }
  std::fprintf(lg, "RSV %d\n", rsvmax);
  for (int i = 0; i < 18; i++) std::fprintf(lg, "PROTO %d %llu %u\n", i, (unsigned long long)G(t->pm_cnt, i * 32, 32), (unsigned)G(t->pm_viol, i * 16, 16));
  for (int i = 0; i < 6; i++) std::fprintf(lg, "PROTO2 %d %llu %u\n", i, (unsigned long long)G(t->pm2_cnt, i * 32, 32), (unsigned)G(t->pm2_viol, i * 16, 16));
  if (L1 != 0) for (int i = 0; i < 8; i++) std::fprintf(lg, "PROTO3 %d 0 %u\n", i, (unsigned)G(t->pm3_viol, i * 16, 16));      // PE-1.4: the L1 link monitor (docs/31)
  std::fprintf(lg, "end %d\n", cyc);
  std::fclose(lg);
#if VM_TRACE_FST
  if (tfp) tfp->close();
#endif
  t->final();
  std::printf("bidir_sim: %d cycles, log %s\n", cyc, out.c_str());
  return 0;
}
