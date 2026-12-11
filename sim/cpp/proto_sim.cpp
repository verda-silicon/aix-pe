// proto_sim: protocol-level driver of rtl/matrix_subsystem_top.sv with the matrix engine idle (docs/18_protocol_verification.md).
// It replays a STIMULUS FILE written by tools/protocol.py and writes a TRANSACTION LOG. The SystemVerilog bench sim/sv/protocol/tb_proto.sv
// does exactly the same from the same file; the two logs must be identical, and model/reference/memory_contract.py checks the log against
// the contract. Nothing is random here: every decision is in the stimulus file.
//
// Driver rules (the same in both benches; one decision per channel per cycle, from what was sampled at the last clock edge):
//   DMA descriptors, vector descriptors, external writes: item i is offered from its `not before` cycle on and HELD, unchanged, until taken (RV).
//   A vector descriptor with a dependency is offered only after the DMA descriptor it names has COMPLETED (dependency release, MO5).
//   Link into the ingress buffer: in cycle c the sender offers min(pattern[c mod period], words left) words, and never fewer than the words it
//   offered in the cycle before and that were not taken: an offer is not withdrawn; the oldest untaken word is first (CT4).
//   Reset: at the cycle of an R line rst_n goes low for `len` cycles and the epoch ends; the next epoch starts with its own lists (docs/15, reset).
// Log, one line per event, at the cycle of the clock edge that ended it:
//   dacc c i | ltake c n | dtake c n | hol c presented level | wr c client addr data mask | ddone c | gacc c i | rd c addr | rdata c lane data | gdone c | reset c len | M addr data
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
#include "protocol_monitor.hpp"

static constexpr int clog2c(long long x) { int r = 0; while ((1LL << r) < x) r++; return r; }
using namespace P;
constexpr int LD_ = (KMAX > C) ? KMAX : C, BWE = (BW == 0) ? LD_ : BW, BUSB = BWE * 2;
constexpr int L0NL = (BUSB / L0WB < 1 ? 1 : BUSB / L0WB) + ((L0FIX != 0) ? 0 : 1), L0AWD = clog2c((long long)L0NB * L0DEPTH), L0NWL = (C * 4 + L0WB - 1) / L0WB;
constexpr int L0NWC = 2 + (DMA ? 1 : 0) + (GVU ? 1 : 0), L0NWX = L0NWC * L0NWL, L0MKW = L0WB / L0MASKG, BGX = (L0NWC - 1) * L0NWL, WBITS = L0WB * 8, NWORDS = L0NB * L0DEPTH;

struct Desc { int nb, base, words, glg, g0; };
struct Ext { int nb, addr; Word w; };
struct Vop { int nb, op, s0, s1, d, words, crit, dep; };
struct Epoch { std::vector<int> pat; std::vector<Desc> D; std::vector<Word> W; std::vector<Ext> X; std::vector<Vop> G; int rst_cyc = -1, rst_len = 0; };

static void hexw(FILE* f, const Word& w) { for (int b = L0WB - 1; b >= 0; b--) std::fprintf(f, "%02x", w.b[b]); }

int main(int argc, char** argv) {
  std::string stim, out, trace;
  for (int i = 1; i < argc; i++) { std::string a = argv[i]; if (a == "--stim" && i + 1 < argc) stim = argv[++i]; else if (a == "--out" && i + 1 < argc) out = argv[++i]; else if (a == "--trace" && i + 1 < argc) trace = argv[++i]; }
  if (stim.empty() || out.empty()) { std::printf("usage: proto_sim --stim FILE --out LOG [--trace FILE.fst]\n"); return 2; }
  std::vector<Epoch> E; int lkpw = 1, prw = 0, pdm = 1, pgc = 2, pgi = 2, vl = 1, maxcyc = 100000;
  FILE* f = std::fopen(stim.c_str(), "r"); if (!f) { std::printf("cannot open %s\n", stim.c_str()); return 2; }
  char cmd[8], hx[512];
  while (std::fscanf(f, "%7s", cmd) == 1) {
    if (cmd[0] == 'C') { if (std::fscanf(f, "%d %d %d %d %d %d", &lkpw, &prw, &pdm, &pgc, &pgi, &vl) != 6) return 2; }
    else if (cmd[0] == 'Z') { if (std::fscanf(f, "%d", &maxcyc) != 1) return 2; }
    else if (cmd[0] == 'E') E.emplace_back();
    else if (cmd[0] == 'P') { int n, v; if (std::fscanf(f, "%d", &n) != 1) return 2; for (int i = 0; i < n; i++) { if (std::fscanf(f, "%d", &v) != 1) return 2; E.back().pat.push_back(v); } }
    else if (cmd[0] == 'D') { Desc d; if (std::fscanf(f, "%d %d %d %d %d", &d.nb, &d.base, &d.words, &d.glg, &d.g0) != 5) return 2; E.back().D.push_back(d); }
    else if (cmd[0] == 'W') { if (std::fscanf(f, "%511s", hx) != 1) return 2; E.back().W.push_back(hexword(hx, L0WB)); }
    else if (cmd[0] == 'X') { Ext x; if (std::fscanf(f, "%d %d %511s", &x.nb, &x.addr, hx) != 3) return 2; x.w = hexword(hx, L0WB); E.back().X.push_back(x); }
    else if (cmd[0] == 'G') { Vop g; if (std::fscanf(f, "%d %d %d %d %d %d %d %d", &g.nb, &g.op, &g.s0, &g.s1, &g.d, &g.words, &g.crit, &g.dep) != 8) return 2; E.back().G.push_back(g); }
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
  t->cfg_prw = prw; t->cfg_pdm = pdm; t->cfg_pgc = pgc; t->cfg_pgi = pgi; t->cfg_wurg = (F + 1) / 2; t->cfg_pw = lkpw; t->cfg_dmalanes = L0NWL; t->gcfg_vl = vl; t->gcfg_gap = 0;
  t->cfg_resglg = clog2c(L0NB); t->rst_n = 0; t->clk = 0; t->bd_we = 0; eval();
  for (int i = 0; i < 4; i++) { t->clk = 1; eval(); t->clk = 0; eval(); }
  int e = 0, cyc = 0, di = 0, gi = 0, xi = 0, lsent = 0, ndone = 0, ngdone = 0, idle = 0, rst_left = 0;
  // next-cycle inputs
  bool n_dt = false, n_gt = false, n_bg = false, n_rst = true; int n_ig = 0;
  auto drive = [&]() {      // the inputs of the cycle that begins now
    Epoch& ep = E[e];
    t->rst_n = n_rst;
    t->dt_valid = n_dt;
    if (n_dt) { const Desc& d = ep.D[di]; t->dt_base = d.base; t->dt_words = d.words; t->dt_glg = d.glg; t->dt_g0 = d.g0; }
    t->ig_count = n_ig;
    for (int x = 0; x < INGNI; x++) setw(t->ig_data, x * WBITS, L0WB, (x < n_ig) ? ep.W[lsent + x] : Word());
    t->gt_valid = n_gt;
    if (n_gt) { const Vop& g = ep.G[gi]; t->gt_op = g.op; t->gt_words = g.words; t->gt_crit = g.crit; S(t->gt_base, 0, L0AWD, g.s0); S(t->gt_base, L0AWD, L0AWD, g.s1); S(t->gt_base, 2 * L0AWD, L0AWD, g.d);
              for (int s = 0; s < 3; s++) { S(t->gt_glg, s * 4, 4, clog2c(L0NB)); S(t->gt_g0, s * 8, 8, 0); } }
    S(t->bg_valid, 0, 1, n_bg);
    if (n_bg) { const Ext& x = ep.X[xi]; S(t->bg_addr, 0, L0AWD, x.addr); setw(t->bg_data, 0, L0WB, x.w); S(t->bg_mask, 0, L0MKW, ~0ull); }
  };
  auto decide = [&]() {     // what to offer in cycle cyc + 1
    Epoch& ep = E[e]; int c1 = cyc + 1;
    if (rst_left > 0) { n_rst = false; n_dt = n_gt = n_bg = false; n_ig = 0; return; }
    n_rst = true;
    n_dt = di < (int)ep.D.size() && c1 >= ep.D[di].nb;
    n_gt = (GVU != 0) && gi < (int)ep.G.size() && c1 >= ep.G[gi].nb && ndone > ep.G[gi].dep;      // dep: released by the completion of that DMA descriptor (-1: no dependency)
    n_bg = xi < (int)ep.X.size() && c1 >= ep.X[xi].nb;
    int left = (int)ep.W.size() - lsent, av = ep.pat.empty() ? 0 : ep.pat[c1 % ep.pat.size()];
    int held = (int)t->ig_count - (int)t->ig_take;                 // words offered in the cycle that just ended and not taken: they stay offered (CT4)
    if (!t->rst_n || held < 0) held = 0;
    n_ig = (INGQ != 0) ? ((av < left) ? av : left) : 0;
    if (n_ig < held) n_ig = held;
    if (n_ig > INGNI) n_ig = INGNI;
  };
  t->rst_n = 1; t->clk = 1; eval(); t->clk = 0; eval();          // the reset is released; nothing is offered yet
  decide(); drive(); eval();                                      // the inputs of cycle 1
  bool fin = false;
  while (!fin) {
    cyc++;
    Epoch& ep = E[e];
    // ---- what happened in the cycle that just ended
    if (t->rst_n) {
      if (t->dt_valid && t->dt_ready) { std::fprintf(lg, "dacc %d %d\n", cyc, di); di++; }
      if ((int)t->ig_take > 0) { std::fprintf(lg, "ltake %d %d\n", cyc, (int)t->ig_take); lsent += (int)t->ig_take; }
      if ((int)t->ds_take > 0) std::fprintf(lg, "dtake %d %d\n", cyc, (int)t->ds_take);
      { int lv = (int)t->ig_level, pres = (int)t->dq_count; if (pres < ((lv < L0NWL) ? lv : L0NWL)) std::fprintf(lg, "hol %d %d %d\n", cyc, pres, lv); }      // stored words not presented although the output has lanes
      for (int x = 0; x < L0NWX; x++) if (G(t->wr_valid, x, 1) && G(t->wr_ready, x, 1)) {
        std::fprintf(lg, "wr %d %d %d ", cyc, x / L0NWL, (int)G(t->wr_addr, x * L0AWD, L0AWD)); hexw(lg, getw(t->wr_data, x * WBITS, L0WB)); std::fprintf(lg, " %llx\n", (unsigned long long)G(t->wr_mask, x * L0MKW, L0MKW));
      }
      if (G(t->bg_valid, 0, 1) && G(t->wr_ready, BGX, 1)) xi++;
      if (t->dm_done) { std::fprintf(lg, "ddone %d\n", cyc); ndone++; }
      if (t->gt_valid && t->gt_ready) { std::fprintf(lg, "gacc %d %d\n", cyc, gi); gi++; }
      for (int l = 0; l < L0NL; l++) if (G(t->gq_valid, l, 1) && G(t->gq_grant, l, 1)) std::fprintf(lg, "rd %d %d\n", cyc, (int)G(t->gq_addr, l * L0AWD, L0AWD));
      for (int l = 0; l < L0NL; l++) if (G(t->gs_valid, l, 1)) { std::fprintf(lg, "rdata %d %d ", cyc, l); hexw(lg, getw(t->gs_data, l * WBITS, L0WB)); std::fprintf(lg, "\n"); }
      if (t->gv_done) { std::fprintf(lg, "gdone %d\n", cyc); ngdone++; }
    }
    // ---- reset, epochs, end
    if (rst_left > 0) { rst_left--; if (rst_left == 0) { e++; di = gi = xi = lsent = ndone = ngdone = 0; } }
    else if (ep.rst_cyc >= 0 && cyc + 1 == ep.rst_cyc) { rst_left = ep.rst_len; std::fprintf(lg, "reset %d %d\n", cyc + 1, ep.rst_len); }
    else if (e == (int)E.size() - 1) {
      bool all = di == (int)ep.D.size() && ndone == (int)ep.D.size() && xi == (int)ep.X.size() && ((GVU == 0) || (gi == (int)ep.G.size() && ngdone == (int)ep.G.size())) && !t->dm_busy && !t->gv_busy && (int)t->ig_level == 0;
      idle = all ? idle + 1 : 0;
      if (idle >= 8) fin = true;
    }
    if (cyc >= maxcyc) { std::fprintf(lg, "timeout %d\n", cyc); fin = true; }
    decide();
    t->clk = 1; eval(); drive(); t->clk = 0; eval();
  }
  for (int a = 0; a < NWORDS; a++) { t->bd_addr = a; t->eval(); std::fprintf(lg, "M %d ", a); hexw(lg, getw(t->bd_rdata, 0, L0WB)); std::fprintf(lg, "\n"); }
  for (int i = 0; i < 18; i++) std::fprintf(lg, "PROTO %d %llu %u\n", i, (unsigned long long)G(t->pm_cnt, i * 32, 32), (unsigned)G(t->pm_viol, i * 16, 16));
  std::fprintf(lg, "end %d\n", cyc);
  std::fclose(lg);
#if VM_TRACE_FST
  if (tfp) tfp->close();
#endif
  t->final();
  std::printf("proto_sim: %d cycles, log %s\n", cyc, out.c_str());
  return 0;
}
