// Address mapping and descriptor layout of sim/include/memory_contract.hpp against vectors written by the Python reference.
#include <cstdio>
#include <cstring>
#include "memory_contract.hpp"
int main(int argc, char** argv) {
  FILE* f = std::fopen(argv[1], "r"); if (!f) return 2;
  char c[8]; int n = 0, bad = 0;
  while (std::fscanf(f, "%7s", c) == 1) {
    if (c[0] == 'B') { int w, nb, depth, map, bank, index, b, i; if (std::fscanf(f, "%d %d %d %d %d %d", &w, &nb, &depth, &map, &bank, &index) != 6) return 2; mc::Hw h{nb, depth, 8, map, 1}; mc::l0_bank(w, h, b, i); n++; bad += (b != bank || i != index); }
    else if (c[0] == 'R') { int u, glg, g0, nb, depth, w, got; if (std::fscanf(f, "%d %d %d %d %d %d", &u, &glg, &g0, &nb, &depth, &w) != 6) return 2; mc::Hw h{nb, depth, 8, 0, 1};
      try { got = mc::region_word(u, glg, g0, h); } catch (const mc::ContractError&) { got = -1; } n++; bad += (got != w); }
    else if (c[0] == 'Y') { int a, wb, w, o, gw, go, gm; if (std::fscanf(f, "%d %d %d %d", &a, &wb, &w, &o) != 4) return 2; mc::Hw h{1 << 12, 1 << 12, wb, 0, 1}; mc::byte_address(a, h, gw, go, gm); n++; bad += (gw != w || go != o); }
    else if (c[0] == 'P') { char hx[64]; unsigned pri, glg, g0, len, dst, id, dep, comp; if (std::fscanf(f, "%63s %u %u %u %u %u %u %u %u", hx, &pri, &glg, &g0, &len, &dst, &id, &dep, &comp) != 9) return 2;
      mc::Descriptor d; d.priority = pri; d.glg = glg; d.g0 = g0; d.length = len; d.dst = dst; d.id = id; d.dependency = dep; d.completion = comp;
      uint64_t lo, hi; mc::pack(d, lo, hi); char got[64]; std::snprintf(got, sizeof got, "%016llx%016llx", (unsigned long long)hi, (unsigned long long)lo);
      mc::Descriptor u = mc::unpack(lo, hi); n++; bad += (std::strcmp(got, hx) != 0 || u.length != len || u.dst != dst || u.dependency != dep); }
  }
  std::printf("addr_test: %d vectors, %d mismatches\n", n, bad);
  return bad ? 1 : 0;
}
