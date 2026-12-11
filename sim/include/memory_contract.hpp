// Memory addressing and DMA descriptor of the interface contract, in C++ (spec/memory_contract.yaml, spec/dma_descriptor.yaml; docs/15, docs/16).
// The same functions exist in Python (model/reference/memory_contract.py) and SystemVerilog (rtl/interfaces/mem_contract_pkg.sv);
// tests/protocol/test_address_mapping.py runs all three on the same vectors.
#pragma once
#include <cstdint>
#include <stdexcept>

namespace mc {
struct Hw { int nb, depth, wb, map, maskg; };
struct ContractError : std::runtime_error { using std::runtime_error::runtime_error; };
inline int log2i(int x) { int r = 0; while ((1 << r) < x) r++; if ((1 << r) != x) throw ContractError("not a power of two"); return r; }
inline int l0_words(const Hw& h) { return h.nb * h.depth; }
inline void l0_bank(int w, const Hw& h, int& bank, int& index) {
  if (w < 0 || w >= l0_words(h)) throw ContractError("word address outside L0");
  if (h.map == 0) { bank = w % h.nb; index = w / h.nb; } else { bank = w / h.depth; index = w % h.depth; }
}
inline int region_word(int u, int glg, int g0, const Hw& h) {
  if (glg > log2i(h.nb) || g0 < 0 || g0 + (1 << glg) > h.nb || u < 0) throw ContractError("illegal region");
  int w = (u >> glg) * h.nb + g0 + (u & ((1 << glg) - 1));
  if (w >= l0_words(h)) throw ContractError("logical word beyond L0");
  return w;
}
inline void byte_address(int a, const Hw& h, int& word, int& offset, int& mask_bit) {
  if (a < 0 || a >= l0_words(h) * h.wb) throw ContractError("byte address outside L0");
  word = a / h.wb; offset = a % h.wb; mask_bit = offset / h.maskg;
}
// DMA descriptor, version 1: 128 bits as two 64-bit halves {hi, lo}
struct Descriptor { unsigned version = 1, direction = 0, src_space = 0, dst_space = 0, priority = 0, glg = 0, g0 = 0, length = 0, dst = 0, src = 0, id = 0, dependency = 255, completion = 0; };
inline void pack(const Descriptor& d, uint64_t& lo, uint64_t& hi) {
  if (d.direction != 0 || d.src_space != 0 || d.dst_space != 0) throw ContractError("only direction 0, link stream to L0, is defined in version 1");
  if (d.version > 15 || d.priority > 3 || d.glg > 15 || d.g0 > 255 || d.length > 0xFFFF || d.dst > 0xFFFFFF || d.id > 255 || d.dependency > 255 || d.completion > 255) throw ContractError("descriptor field out of range");
  lo = (uint64_t)d.version | ((uint64_t)d.direction << 4) | ((uint64_t)d.src_space << 6) | ((uint64_t)d.dst_space << 8) | ((uint64_t)d.priority << 10) | ((uint64_t)d.glg << 12) | ((uint64_t)d.g0 << 16) |
       ((uint64_t)d.length << 24) | ((uint64_t)d.dst << 40);
  hi = (uint64_t)d.src | ((uint64_t)d.id << 32) | ((uint64_t)d.dependency << 40) | ((uint64_t)d.completion << 48);
}
inline Descriptor unpack(uint64_t lo, uint64_t hi) {
  Descriptor d; d.version = lo & 15; d.direction = (lo >> 4) & 3; d.src_space = (lo >> 6) & 3; d.dst_space = (lo >> 8) & 3; d.priority = (lo >> 10) & 3; d.glg = (lo >> 12) & 15; d.g0 = (lo >> 16) & 255;
  d.length = (lo >> 24) & 0xFFFF; d.dst = (lo >> 40) & 0xFFFFFF; d.src = hi & 0xFFFFFFFFu; d.id = (hi >> 32) & 255; d.dependency = (hi >> 40) & 255; d.completion = (hi >> 48) & 255;
  return d;
}
}
