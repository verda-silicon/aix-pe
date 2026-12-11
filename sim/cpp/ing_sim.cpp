// ing_sim: unit bench of one ingress organisation (rtl/dma/l0_ingress_sel.v) against its reference model (docs/22_pe1_2_ingress_dse.md).
// A stream of numbered words goes through the buffer: the sender has offers[c mod n] words available in cycle c and never withdraws an
// offer (CT4); the downstream takes min(presented, service[c mod n]) words. One line per cycle: count take o_count o_take level free.
// The data are checked here (word number = its position in the stream: order, no loss, no duplication); the per-cycle trace is compared
// with model/reference/ingress_models.py by tools/ingress_unit.py and must be identical.
#include <cstdio>
#include <cstdlib>
#include <vector>
#include "Vl0_ingress_sel.h"
#include "verilated.h"
#include "bits.h"
#ifndef P_WB
#error "build with -DP_WB -DP_NI -DP_NO"
#endif
int main(int argc, char** argv) {
  if (argc < 5) { std::printf("usage: ing_sim words pw offers(comma) service(comma)\n"); return 2; }
  int n = std::atoi(argv[1]), pw = std::atoi(argv[2]);
  auto list = [](const char* s) { std::vector<int> v; for (const char* p = s; *p;) { v.push_back(std::atoi(p)); while (*p && *p != ',') p++; if (*p) p++; } return v; };
  std::vector<int> off = list(argv[3]), srv = list(argv[4]);
  VerilatedContext ctx; Vl0_ingress_sel t(&ctx);
  auto tick = [&]() { t.clk = 1; t.eval(); t.clk = 0; t.eval(); };
  t.rst_n = 0; t.cfg_pw = pw; t.i_count = 0; t.o_take = 0; t.clk = 0; t.eval(); tick(); tick(); t.rst_n = 1;
  int sent = 0, got = 0, held = 0, errors = 0;
  for (int c = 0; got < n && c < 1000000; c++) {
    int avail = off[c % off.size()]; if (avail > pw) avail = pw; if (avail > n - sent) avail = n - sent;
    int count = avail > held ? avail : held; if (count > P_NI) count = P_NI; if (count > n - sent) count = n - sent;
    t.i_count = count;
    for (int k = 0; k < P_NI; k++) for (int b = 0; b < P_WB; b++) S(t.i_data, (k * P_WB + b) * 8, 8, (b < 4) ? (((unsigned)(sent + k) >> (8 * b)) & 0xFF) : ((sent + k) * 7 + b) & 0xFF);
    t.o_take = 0; t.eval();
    int take = t.i_take, oc = t.o_count, lv = t.level, fr = t.free;
    int ot = oc < srv[c % srv.size()] ? oc : srv[c % srv.size()];
    for (int j = 0; j < ot; j++) {
      unsigned w = 0; for (int b = 0; b < 4 && b < P_WB; b++) w |= (unsigned)G(t.o_data, (j * P_WB + b) * 8, 8) << (8 * b);
      unsigned want = (unsigned)(got + j); if (P_WB < 4) want &= (1u << (8 * P_WB)) - 1;
      if (w != want) errors++;
      for (int b = 4; b < P_WB; b++) if ((unsigned)G(t.o_data, (j * P_WB + b) * 8, 8) != (unsigned)(((got + j) * 7 + b) & 0xFF)) errors++;
    }
    t.o_take = ot; t.eval();
    if ((int)t.i_take != take) errors++;                       // the acceptance must not depend on the take of the same cycle (room is computed before the take)
    std::printf("%d %d %d %d %d %d\n", count, take, oc, ot, lv, fr);
    tick();
    held = count - take; sent += take; got += ot;
  }
  std::printf("END %d %d %d\n", sent, got, errors);
  return (errors == 0 && got == n) ? 0 : 1;
}
