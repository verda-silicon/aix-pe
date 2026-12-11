// dmao_sim: unit bench of the DMA read-out path (sim/top/dmao_unit_top.sv) against its cycle model (model/cycle/dmao_model.py), PE-1.3.
// Everything is in the arguments (key=value); nothing is random here. Descriptor i is offered from its `not before` cycle on and held until
// taken. One line per cycle in which anything happened:
//   c cycle valid grant eg_count eg_take flags occ resv eglevel      (valid / grant: all read lanes, hex; flags: bit 0 descriptor accepted,
//   1 refused, 2 L1 write request taken, 3 acknowledgment, 4 completion, 5 source released, 6 response dropped, 7 acknowledgment ignored,
//   8 a word waited for a slot)
// then the statistics of the two traffic clients, a checksum of the L1 image and the cycle count. tools/dmao_unit.py compares all of it.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <string>
#include <vector>
#include "Vdmao_unit_top.h"
#include "verilated.h"
#include "bits.h"
struct D { long nb, base, words, last, glg, g0, l1, id; };
int main(int argc, char** argv) {
  std::map<std::string, std::string> A; std::vector<D> ds;
  for (int i = 1; i < argc; i++) { std::string a = argv[i]; auto p = a.find('='); if (p == std::string::npos) continue; A[a.substr(0, p)] = a.substr(p + 1); }
  auto I = [&](const char* k, long d) { return A.count(k) ? std::strtol(A[k].c_str(), nullptr, 0) : d; };
  { std::string s = A["D"]; size_t p = 0; while (p < s.size()) { size_t e = s.find(';', p); if (e == std::string::npos) e = s.size(); D d{}; long* f[8] = {&d.nb, &d.base, &d.words, &d.last, &d.glg, &d.g0, &d.l1, &d.id};
      std::string it = s.substr(p, e - p); size_t q = 0; for (int k = 0; k < 8; k++) { *f[k] = std::strtol(it.c_str() + q, nullptr, 0); q = it.find(':', q); if (q == std::string::npos) break; q++; } ds.push_back(d); p = e + 1; } }
  const int AWD = (int)I("AWD", 8), NL = (int)I("NL", 4), NLO = (int)I("NLO", 4), TL = 2 * NL + NLO;
  VerilatedContext ctx; Vdmao_unit_top t(&ctx);
  auto tick = [&]() { t.clk = 1; t.eval(); t.clk = 0; t.eval(); };
  t.rst_n = 0; t.clk = 0;
  t.t_en = I("t0_en", 0) | (I("t1_en", 0) << 1); t.t_nw = I("t0_nw", 1) | (I("t1_nw", 1) << 4); t.t_gap = I("t0_gap", 0) | (I("t1_gap", 0) << 16);
  S(t.t_base, 0, AWD, I("t0_base", 0)); S(t.t_base, AWD, AWD, I("t1_base", 0));
  t.t_span = I("t0_span", 16) | (I("t1_span", 16) << 16); t.t_stride = I("t0_stride", 1) | (I("t1_stride", 1) << 16); t.t_beats = (uint64_t)I("t0_beats", 0) | ((uint64_t)I("t1_beats", 0) << 32);
  t.cfg_rp0 = I("rp0", 0); t.cfg_rp1 = I("rp1", 1); t.cfg_rpd = I("rpd", 2); t.cfg_epoch = 0;
  t.cfg_wlat = I("wlat", 1); t.cfg_klat = I("klat", 1); t.cfg_ew = I("ew", 4); t.cfg_cw = I("cw", 4); t.cfg_wmax = I("wmax", 4); t.cfg_wfifo = I("wfifo", 64);
  t.cfg_eon = I("eon", 0); t.cfg_eper = I("eper", 0); t.cfg_ethr = I("ethr", 0); t.cfg_eseed = I("eseed", 1); t.cfg_estall_at = I("estall_at", 0); t.cfg_estall_len = I("estall_len", 0);
  t.ot_valid = 0; t.bd_addr = 0; t.eval(); tick(); tick(); t.rst_n = 1;
  size_t di = 0; int done = 0, refused = 0; long maxc = I("max", 200000), c = 0; bool fin = false;
  for (; c < maxc && !fin; c++) {
    bool off = di < ds.size() && c >= ds[di].nb;
    t.ot_valid = off;
    if (off) { const D& d = ds[di]; t.ot_base = d.base; t.ot_words = d.words; t.ot_last = d.last; t.ot_glg = d.glg; t.ot_g0 = d.g0; t.ot_l1 = d.l1; t.ot_id = d.id; }
    t.eval();
    int fl = 0;
    if (t.ot_valid && t.ot_ready) { fl |= t.ot_err ? 2 : 1; if (t.ot_err) refused++; di++; }
    if (t.oh_fire) fl |= 4; if (t.k_valid) fl |= 8; if (t.od_done) { fl |= 16; done++; } if (t.osr_valid) fl |= 32; if (t.do_drop) fl |= 64; if (t.do_kerr) fl |= 128; if (t.do_cwait) fl |= 256;
    unsigned long long gv = G(t.g_valid, 0, TL), gg = G(t.g_grant, 0, TL);
    if (gv || fl || t.eg_count || (int)t.do_occ || (int)t.do_resv || (int)t.do_eglevel)
      std::printf("c %ld %llx %llx %d %d %d %d %d %d\n", c, gv, gg, (int)t.eg_count, (int)t.eg_take, fl, (int)t.do_occ, (int)t.do_resv, (int)t.do_eglevel);
    tick();
    t.eval();
    bool tr_idle = (!I("t0_beats", 0) || (t.ts_idle & 1)) && (!I("t1_beats", 0) || (t.ts_idle & 2));
    if (di == ds.size() && done + refused == (int)ds.size() && !t.do_busy && tr_idle) fin = true;
  }
  std::printf("T %u %u %u %u %u %u\n", (unsigned)G(t.ts_beats, 0, 32), (unsigned)G(t.ts_wait, 0, 32), (unsigned)G(t.ts_maxwait, 0, 16), (unsigned)G(t.ts_beats, 32, 32), (unsigned)G(t.ts_wait, 32, 32), (unsigned)G(t.ts_maxwait, 16, 16));
  for (int k = 0; k < 4; k++) tick();                      // the last commits of the L1 model
  uint64_t h = 1469598103934665603ull; long top = I("l1top", 4096);
  for (long a = 0; a < top; a++) { t.bd_addr = a; t.eval(); h = (h ^ (uint8_t)t.bd_rdata) * 1099511628211ull; }
  std::printf("L %016llx\nE %ld %d %d %d\n", (unsigned long long)h, c, done, refused, fin ? 1 : 0);
  t.final();
  return 0;
}
