// Memory addressing and DMA descriptor of the interface contract, in SystemVerilog (spec/memory_contract.yaml, spec/dma_descriptor.yaml).
// Constant functions and one packed structure: no logic, no state, nothing to synthesize unless a module calls a function. The same
// definitions exist in Python and C++; tests/protocol/test_address_mapping.py runs all three on the same vectors.
// Explicit signal bundles are used on the RTL's ports instead of SystemVerilog interfaces (Yosys does not elaborate interfaces).
package mem_contract_pkg;
  // word address -> bank and index.  map 0: interleaved (bank = w mod nb), map 1: blocked (bank = w div depth)
  function automatic int l0_bank(input int w, input int nb, input int depth, input int map); return (map == 0) ? (w % nb) : (w / depth); endfunction
  function automatic int l0_index(input int w, input int nb, input int depth, input int map); return (map == 0) ? (w / nb) : (w % depth); endfunction
  function automatic bit l0_legal(input int w, input int nb, input int depth); return (w >= 0) && (w < nb * depth); endfunction
  // logical word u of a region of 2^glg consecutive banks starting at bank g0 -> word address; -1 if the region or the word is illegal
  function automatic int region_word(input int u, input int glg, input int g0, input int nb, input int depth);
    int w;
    if (u < 0 || g0 < 0 || (1 << glg) > nb || g0 + (1 << glg) > nb) return -1;
    w = (u >> glg) * nb + g0 + (u & ((1 << glg) - 1));
    return (w < nb * depth) ? w : -1;
  endfunction
  function automatic int byte_word(input int a, input int wb); return a / wb; endfunction
  function automatic int byte_offset(input int a, input int wb); return a % wb; endfunction
  // DMA descriptor, version 1 (128 bits; field order = bit order, first field in the most significant bits)
  typedef struct packed {
    logic [7:0]  reserved;
    logic [7:0]  completion_id;
    logic [7:0]  dependency_id;
    logic [7:0]  descriptor_id;
    logic [31:0] source_address;
    logic [23:0] destination_address;
    logic [15:0] transfer_length;
    logic [7:0]  region_g0;
    logic [3:0]  region_glg;
    logic [1:0]  priority_or_criticality;
    logic [1:0]  destination_memory_space;
    logic [1:0]  source_memory_space;
    logic [1:0]  transfer_direction;
    logic [3:0]  version;
  } dma_descriptor_t;
  function automatic bit descriptor_legal(input dma_descriptor_t d);
    return d.version == 4'd1 && d.transfer_direction == 2'd0 && d.source_memory_space == 2'd0 && d.destination_memory_space == 2'd0 && d.transfer_length != 16'd0;
  endfunction
endpackage
