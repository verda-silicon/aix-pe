// Contract monitors of the subsystem as seen from C++ (docs/15, docs/18): the RTL monitors of rtl/interfaces/ bound in matrix_subsystem_top
// under PE_PROTOCOL_MONITORS. Index, name, rule family, and who the PRODUCER on that channel is (so that a violation can be attributed).
#pragma once
#include <cstdint>
#include <cstdio>
#include "bits.h"

struct ProtoChannel { const char* name; const char* rule; const char* producer; const char* counts; };
static const ProtoChannel PROTO_CHANNELS[18] = {
  {"reader_to_feeder_beat", "RV", "rtl:l0_reader", "beats"},
  {"engine_to_result_fifo_p0", "RV", "rtl:mx_stream", "rows"},
  {"engine_to_result_fifo_p1", "RV", "rtl:mx_stream", "rows"},
  {"result_fifo_to_writer", "RV", "rtl:drain_fwd", "rows"},
  {"write_lanes_client0_result_writer", "RV", "rtl:l0_wback", "words"},
  {"write_lanes_client1", "RV", "rtl:l0_dma or l0_vsyn or harness (client order)", "words"},
  {"write_lanes_client2", "RV", "rtl:l0_vsyn or harness (client order)", "words"},
  {"write_lanes_client3", "RV", "harness:external writer", "words"},
  {"read_lanes_feeder", "RV", "rtl:l0_reader", "words"},
  {"read_lanes_vector_client", "RV", "rtl:l0_vsyn", "words"},
  {"dma_source_stream_consumer", "CT1-2", "rtl:l0_dma (consumer)", "words"},
  {"dma_source_stream_producer", "CT4", "rtl:l0_ingress or harness:abstract link", "words"},
  {"link_to_ingress_consumer", "CT1-3", "rtl:l0_ingress (consumer)", "words"},
  {"link_to_ingress_producer", "CT4", "harness:link model", "words"},
  {"dma_descriptor_completion", "CP", "rtl:l0_dma", "completions"},
  {"beat_descriptors", "RV", "harness:sequencer", "descriptors"},
  {"dma_descriptors", "RV", "harness:DMA scheduler", "descriptors"},
  {"vector_descriptors", "RV", "harness:vector list", "descriptors"},
};

template <class V, class C> static inline long proto_report(const V& viol, const C& cnt, FILE* f) {
  long total = 0;
  for (int i = 0; i < 18; i++) {
    unsigned v = (unsigned)G(viol, i * 16, 16); unsigned long long n = G(cnt, i * 32, 32);
    std::fprintf(f, "PROTO %s rule %s producer \"%s\" %s %llu violations %u\n", PROTO_CHANNELS[i].name, PROTO_CHANNELS[i].rule, PROTO_CHANNELS[i].producer, PROTO_CHANNELS[i].counts, n, v);
    total += v;
  }
  return total;
}
