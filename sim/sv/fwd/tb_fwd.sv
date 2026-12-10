// Randomized test of drain_fwd: two streams with random gaps, random per-test operation / BF16 / forward configuration,
// random sink backpressure including long stalls. A scoreboard computes the expected rows (same operation functions),
// checks order per partition, destination, data, that nothing is lost or duplicated, and that the FIFO never exceeds F.
module tb_fwd;
  timeunit 1ns; timeprecision 1ps;       // the #0.1 input delays must not round to zero (they do without a time unit, and then race with the clock edge on some Verilator versions)
  parameter C = 8, F = 4, FW = 3, RW = 4, TESTS = 200;
  logic clk = 0, rst_n = 0; always #1 clk = ~clk;
  logic [1:0] in_valid = 0; wire [1:0] in_ready; logic [RW-1:0] in0_row = 0, in1_row = 0; logic [1:0] in_last = 0;
  logic [C*32-1:0] in0_data = 0, in1_data = 0; logic [3:0] cfg_op = 0; logic [1:0] cfg_bf16 = 0, cfg_fwd = 0;
  wire l0_valid, gvu_valid; logic l0_ready = 0, gvu_ready = 0; wire out_part; wire [RW-1:0] out_row; wire out_last; wire [C*32-1:0] out_data; wire [FW:0] level;
  drain_fwd #(.C(C), .F(F), .FW(FW), .RW(RW)) dut (.*);
  int errors = 0, rows_out = 0, max_level = 0, cyc = 0, stall_cycles = 0;
  logic [C*32-1:0] exp_q [0:1][$]; int nrows [0:1]; int sent [0:1]; int got [0:1];
  logic [31:0] seed = 32'h1234567;
  function automatic logic [31:0] rnd(); seed = seed * 32'd1664525 + 32'd1013904223; return {seed[15:0], seed[31:16]}; endfunction  // high-order bits first: the low bits of an LCG have short periods
  function automatic logic [31:0] bf(input logic [31:0] x); logic [16:0] r;
    if (x[30:23] == 8'hFF && x[22:0] != 0) return 32'h00007FC0;
    r = {1'b0, x[31:16]} + ((x[15] && (x[14:0] != 0 || x[16])) ? 17'd1 : 17'd0); return {16'd0, r[15:0]};
  endfunction
  function automatic logic [C*32-1:0] model(input logic [C*32-1:0] d, input logic [1:0] op, input logic b);
    logic [C*32-1:0] o; logic [31:0] v;
    for (int j = 0; j < C; j++) begin
      v = d[j*32 +: 32];
      if (op == 1) v = (v[31] && !(v[30:23] == 8'hFF && v[22:0] != 0)) ? 32'd0 : v;
      if (op == 2) v = {~v[31], v[30:0]};
      o[j*32 +: 32] = b ? bf(v) : v;
    end
    return o;
  endfunction
  function automatic logic [C*32-1:0] rnd_row(); logic [C*32-1:0] d; logic [31:0] r;
    for (int j = 0; j < C; j++) begin
      r = rnd();
      case (rnd() % 12) 0: r = 32'h7FC00001; 1: r = 32'h80000000; 2: r = {r[31:16], 16'h8000}; 3: r = {r[31:17], 17'h18000}; 4: r = 32'hFF800000; default: ; endcase
      d[j*32 +: 32] = r;
    end
    return d;
  endfunction
  // checker
  always @(posedge clk) begin
    cyc <= cyc + 1;
    if (int'(level) > max_level) max_level = int'(level);
    if (int'(level) > F) begin errors++; $display("ERROR: FIFO level %0d > %0d", level, F); end
    if (l0_valid && gvu_valid) begin errors++; $display("ERROR: both sinks valid"); end
    if ((l0_valid && l0_ready) || (gvu_valid && gvu_ready)) begin
      automatic int p = out_part;
      if ((gvu_valid && !cfg_fwd[p]) || (l0_valid && cfg_fwd[p])) begin errors++; $display("ERROR: wrong destination"); end
      if (exp_q[p].size() == 0) begin errors++; $display("ERROR: unexpected row from partition %0d", p); end
      else begin
        if (out_data !== exp_q[p][0]) begin errors++; if (errors < 8) $display("ERROR: data mismatch part %0d row %0d", p, out_row); end
        if (int'(out_row) != got[p] % (1 << RW)) begin errors++; $display("ERROR: row order part %0d: %0d vs %0d", p, out_row, got[p]); end
        void'(exp_q[p].pop_front());
      end
      got[p]++; rows_out++;
    end
    if ((l0_valid && !l0_ready) || (gvu_valid && !gvu_ready)) stall_cycles++;
  end
  initial begin
    repeat (3) @(posedge clk); rst_n = 1;
    for (int t = 0; t < TESTS; t++) begin
      automatic int mode = t % 5;                       // 0: free sinks, 1: random, 2: L0 mostly stalled, 3: GVU mostly stalled, 4: bursts
      #0.1 cfg_op = rnd() % 16; cfg_bf16 = rnd() % 4; cfg_fwd = (t % 3 == 0) ? 2'b10 : rnd() % 4;
      if (cfg_op[1:0] == 3) cfg_op[1:0] = 0; if (cfg_op[3:2] == 3) cfg_op[3:2] = 0;
      nrows[0] = 1 + rnd() % 12; nrows[1] = (t % 4 == 1) ? 0 : 1 + rnd() % 12; sent[0] = 0; sent[1] = 0; got[0] = 0; got[1] = 0;
      while (sent[0] < nrows[0] || sent[1] < nrows[1] || exp_q[0].size() != 0 || exp_q[1].size() != 0) begin
        automatic logic a0, a1;
        @(posedge clk);
        a0 = in_valid[0] && in_ready[0]; a1 = in_valid[1] && in_ready[1];
        if (a0) begin exp_q[0].push_back(model(in0_data, cfg_op[1:0], cfg_bf16[0])); sent[0]++; end
        if (a1) begin exp_q[1].push_back(model(in1_data, cfg_op[3:2], cfg_bf16[1])); sent[1]++; end
        #0.1;
        if (a0 || !in_valid[0]) begin                 // a presented row is held until it is accepted
          in_valid[0] = (sent[0] < nrows[0]) && (mode == 4 ? 1 : (rnd() % 3 != 0));
          if (in_valid[0]) begin in0_data = rnd_row(); in0_row = sent[0][RW-1:0]; in_last[0] = (sent[0] + 1 == nrows[0]); end
        end
        if (a1 || !in_valid[1]) begin
          in_valid[1] = (sent[1] < nrows[1]) && (mode == 4 ? 1 : (rnd() % 3 != 0));
          if (in_valid[1]) begin in1_data = rnd_row(); in1_row = sent[1][RW-1:0]; in_last[1] = (sent[1] + 1 == nrows[1]); end
        end
        l0_ready  = (mode == 0) ? 1 : (mode == 2) ? (rnd() % 16 == 0) : (rnd() % 2);
        gvu_ready = (mode == 0) ? 1 : (mode == 3) ? (rnd() % 16 == 0) : (rnd() % 2);
        if (cyc > 2_000_000) begin $display("ERROR: timeout (no progress)"); errors++; break; end
      end
      #0.1 in_valid = 0;
      if (got[0] != nrows[0] || got[1] != nrows[1]) begin errors++; $display("ERROR: test %0d row counts %0d/%0d %0d/%0d", t, got[0], nrows[0], got[1], nrows[1]); end
    end
    $display("tb_fwd: %0d tests, %0d rows, max FIFO level %0d of %0d, %0d sink-stall cycles, %0d cycles, %0d errors", TESTS, rows_out, max_level, F, stall_cycles, cyc, errors);
    $display("RESULT: %s", (errors == 0 && rows_out > 0) ? "PASS" : "FAIL");
    $finish;
  end
endmodule
