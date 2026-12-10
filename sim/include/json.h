// Minimal JSON reader for workload files (objects, arrays, strings, integers, reals, true / false / null). No dependency.
#pragma once
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

struct Json {
  enum Kind { Null, Bool, Num, Str, Arr, Obj } kind = Null;
  double num = 0; long long inum = 0; bool b = false; std::string str;
  std::vector<Json> arr; std::map<std::string, Json> obj;
  bool has(const std::string& k) const { return kind == Obj && obj.count(k); }
  const Json& at(const std::string& k) const {
    auto it = obj.find(k);
    if (kind != Obj || it == obj.end()) throw std::runtime_error("workload: missing key '" + k + "'");
    return it->second;
  }
  const Json& operator[](size_t i) const { return arr.at(i); }
  size_t size() const { return kind == Arr ? arr.size() : obj.size(); }
  long long i() const { if (kind != Num) throw std::runtime_error("workload: number expected"); return inum; }
  const std::string& s() const { if (kind != Str) throw std::runtime_error("workload: string expected"); return str; }
  long long geti(const std::string& k, long long d) const { return has(k) ? at(k).i() : d; }
};

class JsonParser {
  const std::string& t; size_t p = 0;
  void ws() { while (p < t.size() && (t[p] == ' ' || t[p] == '\n' || t[p] == '\t' || t[p] == '\r')) p++; }
  [[noreturn]] void fail(const char* m) { throw std::runtime_error(std::string("JSON: ") + m + " at offset " + std::to_string(p)); }
  Json value() {
    ws(); Json j;
    if (p >= t.size()) fail("unexpected end");
    char c = t[p];
    if (c == '{') {
      j.kind = Json::Obj; p++; ws();
      if (t[p] == '}') { p++; return j; }
      for (;;) {
        ws(); Json k = value(); if (k.kind != Json::Str) fail("key expected");
        ws(); if (t[p] != ':') fail("':' expected"); p++;
        j.obj.emplace(k.str, value()); ws();
        if (t[p] == ',') { p++; continue; }
        if (t[p] == '}') { p++; return j; }
        fail("',' or '}' expected");
      }
    }
    if (c == '[') {
      j.kind = Json::Arr; p++; ws();
      if (t[p] == ']') { p++; return j; }
      for (;;) {
        j.arr.push_back(value()); ws();
        if (t[p] == ',') { p++; continue; }
        if (t[p] == ']') { p++; return j; }
        fail("',' or ']' expected");
      }
    }
    if (c == '"') {
      j.kind = Json::Str; p++;
      while (p < t.size() && t[p] != '"') {
        if (t[p] == '\\') { p++; char e = t[p]; j.str += (e == 'n') ? '\n' : (e == 't') ? '\t' : e; p++; }
        else j.str += t[p++];
      }
      p++; return j;
    }
    if (!t.compare(p, 4, "true")) { j.kind = Json::Bool; j.b = true; p += 4; return j; }
    if (!t.compare(p, 5, "false")) { j.kind = Json::Bool; p += 5; return j; }
    if (!t.compare(p, 4, "null")) { p += 4; return j; }
    char* e = nullptr; j.kind = Json::Num; j.num = std::strtod(t.c_str() + p, &e);
    if (e == t.c_str() + p) fail("value expected");
    j.inum = std::strtoll(t.c_str() + p, nullptr, 10); p = e - t.c_str(); return j;
  }
 public:
  explicit JsonParser(const std::string& text) : t(text) {}
  Json parse() { Json j = value(); ws(); if (p != t.size()) fail("trailing text"); return j; }
};

inline std::string read_file(const std::string& path) {
  FILE* f = std::fopen(path.c_str(), "rb");
  if (!f) throw std::runtime_error("cannot open " + path);
  std::string s; char buf[1 << 16]; size_t n;
  while ((n = std::fread(buf, 1, sizeof buf, f)) > 0) s.append(buf, n);
  std::fclose(f); return s;
}
