// Address mapping and descriptor layout of rtl/interfaces/mem_contract_pkg.sv against vectors written by the Python reference
// (tests/protocol/test_address_mapping.py). One line per vector; prints the number of mismatches.
module tb_addr;
  import mem_contract_pkg::*;
  string f; int fd, code, bad = 0, n = 0; string cmd;
  initial begin
    if (!$value$plusargs("vec=%s", f)) begin $display("+vec is required"); $finish; end
    fd = $fopen(f, "r");
    while (!$feof(fd)) begin
      code = $fscanf(fd, "%s", cmd);
      if (code != 1) break;
      if (cmd == "B") begin automatic int w, nb, depth, map, bank, index; code = $fscanf(fd, "%d %d %d %d %d %d", w, nb, depth, map, bank, index);
        n++; if (l0_bank(w, nb, depth, map) != bank || l0_index(w, nb, depth, map) != index || !l0_legal(w, nb, depth)) bad++; end
      else if (cmd == "R") begin automatic int u, glg, g0, nb, depth, w; code = $fscanf(fd, "%d %d %d %d %d %d", u, glg, g0, nb, depth, w);
        n++; if (region_word(u, glg, g0, nb, depth) != w) bad++; end
      else if (cmd == "Y") begin automatic int a, wb, w, o; code = $fscanf(fd, "%d %d %d %d", a, wb, w, o);
        n++; if (byte_word(a, wb) != w || byte_offset(a, wb) != o) bad++; end
      else if (cmd == "P") begin automatic logic [127:0] v; automatic dma_descriptor_t d; automatic int glg, g0, len, dst, id, dep, comp, pri;
        code = $fscanf(fd, "%h %d %d %d %d %d %d %d %d", v, pri, glg, g0, len, dst, id, dep, comp); d = dma_descriptor_t'(v);
        n++; if (int'(d.priority_or_criticality) != pri || int'(d.region_glg) != glg || int'(d.region_g0) != g0 || int'(d.transfer_length) != len || int'(d.destination_address) != dst || int'(d.descriptor_id) != id ||
                 int'(d.dependency_id) != dep || int'(d.completion_id) != comp || !descriptor_legal(d)) bad++; end
    end
    $display("tb_addr: %0d vectors, %0d mismatches", n, bad);
    $finish;
  end
endmodule
