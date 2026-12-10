// Deterministic-stimulus test of drain_fwd (PE-1.1, docs/20_pe1_1_engineering_closure.md). NEW in aix-pe.
//
// The DUT, the scoreboard, the checks and the three operating modes of the sinks are those of tb_fwd.sv (the phase-4 bench, kept
// unchanged beside this file as historical evidence). What differs is where the stimulus comes from:
//   tb_fwd.sv      draws from a pseudo-random FUNCTION WITH A SIDE EFFECT, called inside && and ?: expressions. How often such a call is
//                  evaluated differs between simulator versions, so the same source gives different stimulus (docs/20).
//   tb_fwd_det.sv  reads an explicitly generated stream (tools/fwd_stimulus.py): one record per test, one row record per row, one 32-bit
//                  draw per clock cycle. Exactly one draw is consumed per cycle, whatever the DUT or the conditions do; no function with
//                  a side effect is called anywhere; every decision is a plain expression of the draw.
// The stream is a NEW stimulus: its statistics (rows, stall cycles) are not comparable with those of tb_fwd.sv and replace none of them.
// Output: the summary line of tb_fwd.sv, and "STIM hash <h> draws <n>": a hash of every input value applied to the DUT in every cycle.
module tb_fwd_det;
  timeunit 1ns; timeprecision 1ps;
  parameter C = 8, F = 4, FW = 3, RW = 4, TESTS = 200, MAXROWS = 12, NDRAW = 262144;
  logic clk = 0, rst_n = 0; always #1 clk = ~clk;
  logic [1:0] in_valid = 0; wire [1:0] in_ready; logic [RW-1:0] in0_row = 0, in1_row = 0; logic [1:0] in_last = 0;
  logic [C*32-1:0] in0_data = 0, in1_data = 0; logic [3:0] cfg_op = 0; logic [1:0] cfg_bf16 = 0, cfg_fwd = 0;
  wire l0_valid, gvu_valid; logic l0_ready = 0, gvu_ready = 0; wire out_part; wire [RW-1:0] out_row; wire out_last; wire [C*32-1:0] out_data; wire [FW:0] level;
  drain_fwd #(.C(C), .F(F), .FW(FW), .RW(RW)) dut (.*);
  int errors = 0, rows_out = 0, max_level = 0, cyc = 0, stall_cycles = 0;
  logic [C*32-1:0] exp_q [0:1][$]; int nrows [0:1]; int sent [0:1]; int got [0:1];
  // the explicit stimulus stream
  logic [15:0] s_test [0:TESTS-1];                 // {n1[3:0], n0[3:0], fwd[1:0], bf16[1:0], op[3:0]}
  logic [C*32-1:0] s_row [0:TESTS*2*MAXROWS-1];    // row r of stream p of test t at (t * 2 + p) * MAXROWS + r
  logic [31:0] s_draw [0:NDRAW-1];                 // one per clock cycle of the stimulus loop
  int nd = 0; logic [63:0] sh = 64'hcbf29ce484222325;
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
  function automatic logic [63:0] mix(input logic [63:0] h, input logic [31:0] x); return (h ^ {32'd0, x}) * 64'h00000100000001b3; endfunction      // pure: no state
  // checker (as tb_fwd.sv), and the hash of what the DUT is given in every cycle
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
    if (rst_n) begin
      automatic logic [63:0] h = sh;
      h = mix(h, {16'd0, cfg_op, cfg_bf16, cfg_fwd, in_valid, in_last, l0_ready, gvu_ready, 2'b0});
      h = mix(h, {24'd0, in0_row, in1_row});
      for (int j = 0; j < C; j++) begin h = mix(h, in_valid[0] ? in0_data[j*32 +: 32] : 32'd0); h = mix(h, in_valid[1] ? in1_data[j*32 +: 32] : 32'd0); end
      sh = h;
    end
  end
  string f_tests, f_rows, f_draws;
  initial begin
    if (!$value$plusargs("tests=%s", f_tests) || !$value$plusargs("rows=%s", f_rows) || !$value$plusargs("draws=%s", f_draws)) begin $display("ERROR: +tests +rows +draws are required"); $display("RESULT: FAIL"); $finish; end
    $readmemh(f_tests, s_test); $readmemh(f_rows, s_row); $readmemh(f_draws, s_draw);
    repeat (3) @(posedge clk); rst_n = 1;
    for (int t = 0; t < TESTS; t++) begin
      automatic int mode = t % 5;                       // 0: free sinks, 1: random, 2: L0 mostly stalled, 3: GVU mostly stalled, 4: bursts
      automatic logic [15:0] st = s_test[t];
      #0.1 cfg_op = st[3:0]; cfg_bf16 = st[5:4]; cfg_fwd = st[7:6];
      nrows[0] = int'(st[11:8]); nrows[1] = int'(st[15:12]); sent[0] = 0; sent[1] = 0; got[0] = 0; got[1] = 0;
      while (sent[0] < nrows[0] || sent[1] < nrows[1] || exp_q[0].size() != 0 || exp_q[1].size() != 0) begin
        automatic logic a0, a1; automatic logic [31:0] d; automatic logic w0, w1;
        @(posedge clk);
        a0 = in_valid[0] && in_ready[0]; a1 = in_valid[1] && in_ready[1];
        if (a0) begin exp_q[0].push_back(model(in0_data, cfg_op[1:0], cfg_bf16[0])); sent[0]++; end
        if (a1) begin exp_q[1].push_back(model(in1_data, cfg_op[3:2], cfg_bf16[1])); sent[1]++; end
        #0.1;
        if (nd >= NDRAW) begin $display("ERROR: the stimulus stream is exhausted"); errors++; break; end
        d = s_draw[nd]; nd++;                           // exactly one draw per cycle
        w0 = (mode == 4) || (d[7:0] % 3 != 0); w1 = (mode == 4) || (d[15:8] % 3 != 0);
        if (a0 || !in_valid[0]) begin                 // a presented row is held until it is accepted
          in_valid[0] = (sent[0] < nrows[0]) & w0;
          if (in_valid[0]) begin in0_data = s_row[(t*2 + 0)*MAXROWS + sent[0]]; in0_row = sent[0][RW-1:0]; in_last[0] = (sent[0] + 1 == nrows[0]); end
        end
        if (a1 || !in_valid[1]) begin
          in_valid[1] = (sent[1] < nrows[1]) & w1;
          if (in_valid[1]) begin in1_data = s_row[(t*2 + 1)*MAXROWS + sent[1]]; in1_row = sent[1][RW-1:0]; in_last[1] = (sent[1] + 1 == nrows[1]); end
        end
        l0_ready  = (mode == 0) | ((mode == 2) ? (d[19:16] == 0) : d[16]);
        gvu_ready = (mode == 0) | ((mode == 3) ? (d[27:24] == 0) : d[24]);
        if (cyc > 2_000_000) begin $display("ERROR: timeout (no progress)"); errors++; break; end
      end
      #0.1 in_valid = 0;
      if (got[0] != nrows[0] || got[1] != nrows[1]) begin errors++; $display("ERROR: test %0d row counts %0d/%0d %0d/%0d", t, got[0], nrows[0], got[1], nrows[1]); end
    end
    $display("STIM hash %016x draws %0d", sh, nd);
    $display("tb_fwd: %0d tests, %0d rows, max FIFO level %0d of %0d, %0d sink-stall cycles, %0d cycles, %0d errors", TESTS, rows_out, max_level, F, stall_cycles, cyc, errors);
    $display("RESULT: %s", (errors == 0 && rows_out > 0) ? "PASS" : "FAIL");
    $finish;
  end
endmodule
