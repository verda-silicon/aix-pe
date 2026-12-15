// Unit bench of rtl/l1/l1_own.v (PE-1.5d, experiment XD1): a cycle driver. One line of hexadecimal numbers per cycle on standard input, in the order
// of IN below; one line per cycle on standard output: the combinational answers of that cycle, then the table after the clock edge.
// A request that is presented (bit of rd_present / wr_present) is accepted in that cycle exactly if the module says it is permitted: that is what the
// L1's port does (rtl/l1/l1_top_own.v). The stimulus and the expected answers come from tools/own_unit.py and the reference checker
// model/reference/own_contract.py; nothing is decided here.
#include "Vl1_own.h"
#include <cinttypes>
#include <cstdio>
#include <cstring>
typedef unsigned long long u64;
int main() {
  Vl1_own* t = new Vl1_own;
  char line[2048];
  t->clk = 0; t->rst_n = 0; t->eval();
  while (std::fgets(line, sizeof line, stdin)) {
    u64 v[24]; int n = 0; char* s = std::strtok(line, " \n");
    while (s && n < 24) { v[n++] = std::strtoull(s, nullptr, 16); s = std::strtok(nullptr, " \n"); }
    if (n < 24) continue;
    t->rst_n = v[0]; t->p_open = v[1]; t->p_fldone = v[2]; t->p_manage = v[3];
    t->rd_ent = v[4]; t->rd_gen = v[5]; t->rd_lo = v[6]; t->rd_hi = v[7];
    t->wr_ent = v[9]; t->wr_gen = v[10]; t->wr_lo = v[11]; t->wr_hi = v[12];
    t->rd_end = v[14]; t->wr_end = v[15];
    t->rc_valid = v[16]; t->rc_op = v[17]; t->rc_ent = v[18]; t->rc_lo = v[19]; t->rc_hi = v[20]; t->rc_wr = v[21]; t->rc_rdm = v[22]; t->rc_gen = v[23];
    t->rd_acc = 0; t->wr_acc = 0; t->eval();
    t->rd_acc = (u64)t->rd_ok & v[8]; t->wr_acc = (u64)t->wr_ok & v[13]; t->eval();
    std::printf("%llx %llx %llx %llx %llx %llx %llx %llx %llx", (u64)t->rd_ok, (u64)t->rd_code, (u64)t->wr_ok, (u64)t->wr_code, (u64)t->rc_ready, (u64)t->rc_err, (u64)t->rc_code, (u64)t->rc_state, (u64)t->rc_gout);
    t->clk = 1; t->eval(); t->clk = 0; t->eval();
    std::printf(" %llx %llx %llx\n", (u64)t->o_state, (u64)t->o_gen, (u64)t->o_used);
  }
  t->final(); delete t;
  return 0;
}
