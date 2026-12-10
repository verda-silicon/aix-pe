// Bit-field access to Verilator ports of any width (CData ... QData are integers, wider ports are VlWide<N> of 32-bit words).
#pragma once
#include <array>
#include <cstdint>
#include <cstring>
#include <string>
#include <type_traits>
#include "verilated.h"

static inline uint64_t wbits(const uint32_t* w, int lo, int n) {
  uint64_t v = 0;
  for (int i = 0; i < n;) {
    int b = lo + i, take = 32 - (b & 31); if (take > n - i) take = n - i;
    uint64_t part = (w[b >> 5] >> (b & 31)) & ((take == 32) ? 0xFFFFFFFFull : ((1ull << take) - 1));
    v |= part << i; i += take;
  }
  return v;
}
static inline void wset(uint32_t* w, int lo, int n, uint64_t v) {
  for (int i = 0; i < n;) {
    int b = lo + i, take = 32 - (b & 31); if (take > n - i) take = n - i;
    uint32_t m = ((take == 32) ? 0xFFFFFFFFu : ((1u << take) - 1)) << (b & 31);
    w[b >> 5] = (w[b >> 5] & ~m) | ((uint32_t)((v >> i) << (b & 31)) & m); i += take;
  }
}
template <std::size_t N> static inline uint64_t G(const VlWide<N>& s, int lo, int n) { return wbits(s.data(), lo, n); }
template <class T, typename = typename std::enable_if<std::is_integral<T>::value>::type> static inline uint64_t G(T s, int lo, int n) {
  return (n >= 64) ? ((uint64_t)s >> lo) : (((uint64_t)s >> lo) & ((1ull << n) - 1));
}
template <std::size_t N> static inline void S(VlWide<N>& s, int lo, int n, uint64_t v) { wset(s.data(), lo, n, v); }
template <class T, typename = typename std::enable_if<std::is_integral<T>::value>::type> static inline void S(T& s, int lo, int n, uint64_t v) {
  uint64_t m = (n >= 64) ? ~0ull : ((1ull << n) - 1);
  s = (T)(((uint64_t)s & ~(m << lo)) | ((v & m) << lo));
}

// One L0 word (up to 64 bytes); byte 0 is the least significant.
struct Word {
  std::array<uint8_t, 64> b{};
  bool eq(const Word& o, int nb) const { return std::memcmp(b.data(), o.b.data(), nb) == 0; }
};
template <class P> static inline Word getw(const P& s, int bitlo, int nb) { Word w; for (int i = 0; i < nb; i++) w.b[i] = (uint8_t)G(s, bitlo + 8 * i, 8); return w; }
template <class P> static inline void setw(P& s, int bitlo, int nb, const Word& w) { for (int i = 0; i < nb; i++) S(s, bitlo + 8 * i, 8, w.b[i]); }
static inline Word hexword(const std::string& h, int nb) {      // most significant digit first, as %h prints
  Word w; int n = (int)h.size();
  for (int i = 0; i < nb; i++) {
    int hi = n - 2 * i - 2, lo = n - 2 * i - 1; unsigned v = 0;
    auto d = [&](int x) -> unsigned { if (x < 0) return 0; char c = h[x]; return (c <= '9') ? c - '0' : (c | 32) - 'a' + 10; };
    v = (d(hi) << 4) | d(lo); w.b[i] = (uint8_t)v;
  }
  return w;
}
