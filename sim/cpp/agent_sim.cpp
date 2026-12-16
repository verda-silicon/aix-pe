// Unit bench of rtl/sys/sys_agent.v (PE-1.5 stage e, XE5): a cycle driver. One line of hexadecimal numbers per step on standard input: a flag (0: evaluate only,
// 1: evaluate and clock) and the inputs in the order below; one line of outputs per step. The two-step cycle lets the Python side (tools/agent_unit.py: the
// software, an L1 port and an external service, all random) answer the agent's combinational outputs within the cycle. Built with WB = 1 (a word is a byte).
#include "Vsys_agent.h"
#include <cstdio>
#include <cstring>
typedef unsigned long long u64;
int main() {
  Vsys_agent* t = new Vsys_agent; char line[4096];
  t->clk = 0; t->rst_n = 0; t->eval();
  while (std::fgets(line, sizeof line, stdin)) {
    u64 v[40]; int n = 0; char* s = std::strtok(line, " \n");
    while (s && n < 40) { v[n++] = std::strtoull(s, nullptr, 16); s = std::strtok(nullptr, " \n"); }
    if (n < 38) continue;
    int i = 1;
    t->rst_n = v[i++]; t->o_valid = v[i++]; t->o_kind = v[i++]; t->o_addr = v[i++]; t->o_words = v[i++]; t->o_tok = v[i++]; t->o_tag = v[i++]; t->o_lo = v[i++]; t->o_hi = v[i++]; t->o_wr = v[i++]; t->o_rdm = v[i++];
    t->r_ready = v[i++]; t->rq_ready = v[i++]; t->rq_err = v[i++]; t->rq_code = v[i++]; t->ig_count = v[i++]; t->ig_data = v[i++];
    t->wq_ready = v[i++]; t->wq_err = v[i++]; t->wq_code = v[i++]; t->p_epoch = v[i++]; t->eg_take = v[i++]; t->k_valid = v[i++];
    t->rc_ready = v[i++]; t->rc_rvalid = v[i++]; t->rc_err = v[i++]; t->rc_code = v[i++]; t->rc_state = v[i++]; t->rc_gout = v[i++];
    t->cfg_ok = v[i++]; t->cfg_err = v[i++]; t->fl_done = v[i++]; t->p_open = v[i++]; t->x_ready = v[i++]; t->xi_count = v[i++]; t->xi_data = v[i++]; t->xo_take = v[i++];
    t->eval();
    std::printf("%llx %llx %llx %llx %llx %llx %llx", (u64)t->o_ready, (u64)t->r_valid, (u64)t->r_tag, (u64)t->r_status, (u64)t->r_code, (u64)t->r_state, (u64)t->r_gen);
    std::printf(" %llx %llx %llx %llx %llx", (u64)t->rq_valid, (u64)t->rq_addr, (u64)t->rq_words, (u64)t->rq_tok, (u64)t->ig_take);
    std::printf(" %llx %llx %llx %llx %llx %llx %llx", (u64)t->wq_valid, (u64)t->wq_addr, (u64)t->wq_words, (u64)t->wq_tok, (u64)t->wq_id, (u64)t->eg_count, (u64)t->eg_data);
    std::printf(" %llx %llx %llx %llx %llx %llx %llx %llx", (u64)t->rc_valid, (u64)t->rc_op, (u64)t->rc_ent, (u64)t->rc_lo, (u64)t->rc_hi, (u64)t->rc_wr, (u64)t->rc_rdm, (u64)t->rc_gen);
    std::printf(" %llx %llx %llx %llx %llx", (u64)t->cfg_valid, (u64)t->cfg_wlo, (u64)t->cfg_whi, (u64)t->cfg_manage, (u64)t->fl_req);
    std::printf(" %llx %llx %llx %llx %llx %llx %llx %llx", (u64)t->x_valid, (u64)t->x_dir, (u64)t->x_words, (u64)t->x_tag, (u64)t->x_flush, (u64)t->xi_take, (u64)t->xo_count, (u64)t->xo_data);
    std::printf(" %llx %llx %llx %llx %llx %llx\n", (u64)t->o_crw, (u64)t->o_crr, (u64)t->o_fw, (u64)t->o_fr, (u64)t->o_wcred, (u64)t->o_wresp); std::fflush(stdout);
    if (v[0]) { t->clk = 1; t->eval(); t->clk = 0; t->eval(); }
  }
  t->final(); delete t; return 0;
}
