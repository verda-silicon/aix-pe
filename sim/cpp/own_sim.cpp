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
template <class T> static void setkey(T& s, const u64* k) { s = (T)k[0]; }                                     // a key vector of at most 64 bits
template <std::size_t N> static void setkey(VlWide<N>& s, const u64* k) { for (std::size_t i = 0; i < N; i++) s[i] = (uint32_t)(k[i / 2] >> (32 * (i % 2))); }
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
    { // the key of a request (PR = 1): its range, per port {hi, lo}
      u64 rk[4] = {0, 0, 0, 0}, wk[4] = {0, 0, 0, 0}; const u64 xm = (1ull << XW_) - 1;
      for (int p = 0; p < NP_; p++) { u64 kr = ((v[7] >> (p * XW_)) & xm) << XW_ | ((v[6] >> (p * XW_)) & xm), kwv = ((v[12] >> (p * XW_)) & xm) << XW_ | ((v[11] >> (p * XW_)) & xm);
        int lo = p * 2 * XW_; rk[lo / 64] |= kr << (lo % 64); if (lo % 64 + 2 * XW_ > 64) rk[lo / 64 + 1] |= kr >> (64 - lo % 64); wk[lo / 64] |= kwv << (lo % 64); if (lo % 64 + 2 * XW_ > 64) wk[lo / 64 + 1] |= kwv >> (64 - lo % 64); }
      setkey(t->rd_key, rk); setkey(t->wr_key, wk); }
    t->rd_acc = 0; t->wr_acc = 0; t->eval();
    t->rd_acc = (u64)t->rd_ok & v[8]; t->wr_acc = (u64)t->wr_ok & v[13] & ~(u64)t->wr_hold; t->eval();      // a held write is not accepted (the front's wiring; PE-1.5d.1)
    std::printf("%llx %llx %llx %llx %llx %llx %llx %llx %llx", (u64)t->rd_ok, (u64)t->rd_code, (u64)t->wr_ok, (u64)t->wr_code, (u64)t->rc_ready, (u64)t->rc_err, (u64)t->rc_code, (u64)t->rc_state, (u64)t->rc_gout);
    std::printf(" %llx %llx %llx %llx", (u64)t->rd_vld, (u64)t->wr_vld, (u64)t->wr_hold, (u64)t->rc_rvalid);
    t->clk = 1; t->eval(); t->clk = 0; t->eval();
    std::printf(" %llx %llx %llx\n", (u64)t->o_state, (u64)t->o_gen, (u64)t->o_used); std::fflush(stdout);
  }
  t->final(); delete t;
  return 0;
}
