// v3_sim: protocol-level driver of rtl/matrix_subsystem_top.sv on the CLOSED path of the PE-1.4 closure (docs/39): DMA contract version 3
// (DMAC = 1: DMA-IN source controller, read-out guard, link controller) on the L1 memory subsystem with port contract version 2 (L1CV = 2).
// The matrix engine, the vector client and the external writer are idle. It replays a STIMULUS FILE written by tools/pe1_4c_protocol.py and
// writes a TRANSACTION LOG. The SystemVerilog bench sim/sv/protocol/tb_v3.sv does exactly the same from the same file; the two logs must be
// identical, and model/reference/v3_contract.py checks the log against the contract with its own model of both memories.
// Nothing is random here: every decision is in the stimulus file.
//
// Stimulus lines:
//   Z <max cycles>     T <idle cycles before the end> <L1 bytes to dump>     C <ten configuration values, as tools/bidir.py>
//   W <port> <lo> <hi>          the window of an L1 port in word addresses
//   M <addr> <hex>              an L0 word before the run          S <byte addr> <hex>      an L1 word before the run
//   I <not before> <base> <words> <last> <glg> <g0> <l1> <id>          a direction-0 descriptor (the whole record)
//   O <not before> <base> <words> <last> <glg> <g0> <l1> <id> <dep>    a read-out descriptor; offered only after the OK outcome of I number dep (-1: none)
//   R <cycle> <len> <who>       a reset from that cycle for len cycles: who 1 the PE alone, 2 the L1 alone, 3 both
//   Y <ion> <iper> <oon> <oper> the outcome channels are taken in the first `on` of every `per` cycles (per 0: always)
// Driver rules (one decision per channel per cycle, from what was sampled at the last clock edge; every offer is HELD until taken):
//   a descriptor is offered from its `not before` cycle on, the next one when it was accepted or refused. During a reset of the PE nothing is
//   offered; the issuer is reset with the PE: it goes on with the next descriptor of its list and expects no outcome of the ones before.
// Log, one line per event, at the cycle of the clock edge that ended it:
//   iacc c i | ierr c i code | iout c id status | oacc c i | oerr c i code | oout c id status | ltake c n | wr c client addr data mask | ddone c |
//   cm c addr bytes | kack c id epoch | odone c id | ord c lane addr | osr c id | ab c | up c v | open c v | reset c len who | M addr data | L addr byte | LK aborts error |
//   PROTO .. | PROTO2 .. | PROTO3 .. | end c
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
constexpr int L0AWD = clog2c((long long)L0NB * L0DEPTH), L0NWL = (C * 4 + L0WB - 1) / L0WB;
constexpr int L0NWC = 2 + (DMA ? 1 : 0) + (GVU ? 1 : 0), L0NWX = L0NWC * L0NWL, L0MKW = L0WB / L0MASKG, WBITS = L0WB * 8, NWORDS = L0NB * L0DEPTH;
constexpr int L1AW1 = (((long long)L1NB * L1DEPTH > 1) ? clog2c((long long)L1NB * L1DEPTH) : 1) + 1;

struct Desc { int nb, base, words, last, glg, g0; long l1; int id, dep; };
struct Rst { int cyc, len, who; };
struct Pre { long addr; Word w; };

static void hexw(FILE* f, const Word& w) { for (int b = L0WB - 1; b >= 0; b--) std::fprintf(f, "%02x", w.b[b]); }

int main(int argc, char** argv) {
  std::string stim, out, trace;
  for (int i = 1; i < argc; i++) { std::string a = argv[i]; if (a == "--stim" && i + 1 < argc) stim = argv[++i]; else if (a == "--out" && i + 1 < argc) out = argv[++i]; else if (a == "--trace" && i + 1 < argc) trace = argv[++i]; }
  if (stim.empty() || out.empty()) { std::printf("usage: v3_sim --stim FILE --out LOG [--trace FILE.fst]\n"); return 2; }
  if (DMAC == 0 || L1CV != 2) { std::printf("v3_sim needs a build with DMAC = 1 and L1CV = 2\n"); return 2; }
  std::vector<Desc> I, O; std::vector<Rst> R; std::vector<Pre> PM, PS; int cf[10] = {4, 0, 2, 1, 3, 2, 0, 1, 3, 2}, maxcyc = 100000, settle = 8, yv[4] = {0, 0, 0, 0}; long l1top = 0;
  std::vector<long> wlo(L1NP, 0), whi(L1NP, (long)L1NB * L1DEPTH);
  FILE* f = std::fopen(stim.c_str(), "r"); if (!f) { std::printf("cannot open %s\n", stim.c_str()); return 2; }
  char cmd[8], hx[512];
  while (std::fscanf(f, "%7s", cmd) == 1) {
    if (cmd[0] == 'C') { for (int i = 0; i < 10; i++) if (std::fscanf(f, "%d", &cf[i]) != 1) return 2; }
    else if (cmd[0] == 'Z') { if (std::fscanf(f, "%d", &maxcyc) != 1) return 2; }
    else if (cmd[0] == 'T') { if (std::fscanf(f, "%d %ld", &settle, &l1top) != 2) return 2; }
    else if (cmd[0] == 'W') { int p; long a, b; if (std::fscanf(f, "%d %ld %ld", &p, &a, &b) != 3) return 2; wlo[p] = a; whi[p] = b; }
    else if (cmd[0] == 'M') { Pre p; if (std::fscanf(f, "%ld %511s", &p.addr, hx) != 2) return 2; p.w = hexword(hx, L0WB); PM.push_back(p); }
    else if (cmd[0] == 'S') { Pre p; if (std::fscanf(f, "%ld %511s", &p.addr, hx) != 2) return 2; p.w = hexword(hx, L0WB); PS.push_back(p); }
    else if (cmd[0] == 'I') { Desc d; d.dep = -1; if (std::fscanf(f, "%d %d %d %d %d %d %ld %d", &d.nb, &d.base, &d.words, &d.last, &d.glg, &d.g0, &d.l1, &d.id) != 8) return 2; I.push_back(d); }
    else if (cmd[0] == 'O') { Desc d; if (std::fscanf(f, "%d %d %d %d %d %d %ld %d %d", &d.nb, &d.base, &d.words, &d.last, &d.glg, &d.g0, &d.l1, &d.id, &d.dep) != 9) return 2; O.push_back(d); }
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
      S(t->cfg_l1wlo, p * L1AW1, L1AW1, wlo[p]); S(t->cfg_l1whi, p * L1AW1, L1AW1, whi[p]); }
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
  auto drive = [&]() {      // the inputs of the cycle that begins now
    t->rst_n = n_rst; t->l1_rst_n = n_l1rst; t->ic_ready = n_icr; t->oc_ready = n_ocr;
    t->it_valid = n_it;
    if (n_it) { const Desc& d = I[di]; t->it_base = d.base; t->it_words = d.words; t->it_last = d.last; t->it_glg = d.glg; t->it_g0 = d.g0; t->it_l1 = (uint32_t)d.l1; t->it_id = d.id; }
    t->ot_valid = n_ot;
    if (n_ot) { const Desc& o = O[oi]; t->ot_base = o.base; t->ot_words = o.words; t->ot_last = o.last; t->ot_glg = o.glg; t->ot_g0 = o.g0; t->ot_l1 = (uint32_t)o.l1; t->ot_id = o.id; }
  };
  auto decide = [&]() {     // what to offer in cycle cyc + 1
    int c1 = cyc + 1;
    n_rst = !(rst_left > 0 && (rst_who & 1)); n_l1rst = !(rst_left > 0 && (rst_who & 2));
    n_icr = (yv[1] == 0) || (c1 % yv[1]) < yv[0]; n_ocr = (yv[3] == 0) || (c1 % yv[3]) < yv[2];
    if (!n_rst) { n_it = n_ot = false; return; }
    n_it = di < (int)I.size() && c1 >= I[di].nb;
    n_ot = oi < (int)O.size() && c1 >= O[oi].nb && (O[oi].dep < 0 || iok[O[oi].dep]);
  };
  t->rst_n = 1; t->l1_rst_n = 1; t->clk = 1; eval(); t->clk = 0; eval();      // the resets are released; nothing is offered yet
  decide(); drive(); eval();                                                    // the inputs of cycle 1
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
      if (t->oc_valid && t->oc_ready) { std::fprintf(lg, "oout %d %d %d\n", cyc, (int)t->oc_id, (int)t->oc_status); live_o--; }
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
    // ---- resets, end
    if (rst_left > 0) { rst_left--; if (rst_left == 0 && (rst_who & 1)) { iq.clear(); live_i = live_o = 0; up_q = 0; } }
    else if (ri < (int)R.size() && cyc + 1 >= R[ri].cyc) { rst_left = R[ri].len; rst_who = R[ri].who; std::fprintf(lg, "reset %d %d %d\n", cyc + 1, R[ri].len, R[ri].who); ri++; }
    else {
      bool all = di == (int)I.size() && oi == (int)O.size() && ri == (int)R.size() && live_i == 0 && live_o == 0 && !t->dm_busy && !t->do_busy && (int)t->ig_level == 0 && t->lk_up;
      idle = all ? idle + 1 : 0;
      if (idle >= settle) fin = true;
    }
    if (cyc >= maxcyc) { std::fprintf(lg, "timeout %d\n", cyc); fin = true; }
    decide();
    t->clk = 1; eval(); drive(); t->clk = 0; eval();
  }
  for (int a = 0; a < NWORDS; a++) { t->bd_addr = a; t->eval(); std::fprintf(lg, "M %d ", a); hexw(lg, getw(t->bd_rdata, 0, L0WB)); std::fprintf(lg, "\n"); }
  for (long a = 0; a < l1top; a++) { t->l1_bd_addr = a; t->eval(); if ((int)t->l1_bd_rdata != 0) std::fprintf(lg, "L %ld %02x\n", a, (int)t->l1_bd_rdata); }
  std::fprintf(lg, "LK %d %d\n", (int)t->lk_aborts, (int)t->lk_error);
  for (int i = 0; i < 18; i++) std::fprintf(lg, "PROTO %d %llu %u\n", i, (unsigned long long)G(t->pm_cnt, i * 32, 32), (unsigned)G(t->pm_viol, i * 16, 16));
  for (int i = 0; i < 6; i++) std::fprintf(lg, "PROTO2 %d %llu %u\n", i, (unsigned long long)G(t->pm2_cnt, i * 32, 32), (unsigned)G(t->pm2_viol, i * 16, 16));
  for (int i = 0; i < 8; i++) std::fprintf(lg, "PROTO3 %d 0 %u\n", i, (unsigned)G(t->pm3_viol, i * 16, 16));
  std::fprintf(lg, "end %d\n", cyc);
  std::fclose(lg);
#if VM_TRACE_FST
  if (tfp) tfp->close();
#endif
  t->final();
  std::printf("v3_sim: %d cycles, log %s\n", cyc, out.c_str());
  return 0;
}
