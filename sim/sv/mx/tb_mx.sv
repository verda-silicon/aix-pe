// Self-checking testbench for mx_engine: replays tb/mx/vec.txt (tb/mx/gen.py), drives random stalls and output
// backpressure, and compares every output row bit for bit with the model. Prints "RESULT: PASS|FAIL".
module tb_mx;
  timeunit 1ns; timeprecision 1ps;       // the #0.1 input delays must not round to zero (they do without a time unit, and then race with the clock edge on some Verilator versions)
  parameter R = 8, C = 8, KMAX = 16, RW = 4, CW = 4, KW = 5;
  localparam LD = (KMAX > C) ? KMAX : C;
  localparam H = R / 2;
  logic clk = 0, rst_n = 0;
  always #1 clk = ~clk;
  logic ld_valid = 0; logic [1:0] ld_sel = 0; logic ld_first = 0; logic [KW-1:0] ld_idx = 0; logic [KW:0] ld_cnt = 0; logic [LD*16-1:0] ld_data = 0;
  logic mode_req = 0; logic [1:0] start = 0; logic shared_b1 = 0;
  logic [RW:0] m0 = 0, m1 = 0; logic [KW:0] k0 = 0, k1 = 0; logic [CW:0] n0 = 0, n1 = 0;
  wire [1:0] ready, busy, done, out_valid; wire mode; logic [1:0] stall = 0, out_ready = 0;
  wire [RW-1:0] out_row; wire [C*32-1:0] out_data; wire out_last;
  mx_engine #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .CW(CW), .KW(KW)) dut (.*);

  logic [31:0] exp [0:1][0:R-1][0:C-1];
  int fd, code, errors = 0, rows_checked = 0, jobs = 0, rounds = 0, cycles = 0, probe_fail = 0;
  int got_rows [0:1]; int need [0:1]; int ncol [0:1];
  logic [15:0] lfsr = 16'hACE1; logic rnd_on = 0;
  string cmd;
  int a_sel, a_first, a_idx, a_cnt, e_part, e_row, s_mode, s_sh, s_v0, s_m0, s_k0, s_n0, s_v1, s_m1, s_k1, s_n1, s_seed, s_probe;
  logic [15:0] dv; logic [31:0] yv;
  logic [1:0] pend; int wait1; int jstart = 0, jm_l = 0, jk_l = 0, jn_l = 0; logic meas = 0;

  always @(posedge clk) begin
    cycles <= cycles + 1;
    lfsr <= {lfsr[14:0], lfsr[15] ^ lfsr[13] ^ lfsr[12] ^ lfsr[10]};
    stall <= rnd_on ? {lfsr[3] & lfsr[7], lfsr[5] & lfsr[9]} : 2'b00;
    out_ready <= rnd_on ? {lfsr[1] | lfsr[11], lfsr[2] | lfsr[6]} : 2'b11;
    // output checker
    for (int p = 0; p < 2; p++) if (out_valid[p] && out_ready[p]) begin
      if (int'(out_row) != got_rows[p]) begin errors++; $display("ERROR: partition %0d row order: got %0d expected %0d", p, out_row, got_rows[p]); end
      for (int j = 0; j < ncol[p]; j++) if (out_data[j*32 +: 32] !== exp[p][out_row][j]) begin
        errors++;
        if (errors < 12) $display("ERROR: round %0d partition %0d row %0d col %0d: got %08x expected %08x", rounds, p, out_row, j, out_data[j*32 +: 32], exp[p][out_row][j]);
      end
      if (out_last != (got_rows[p] + 1 == need[p])) begin errors++; $display("ERROR: out_last"); end
      got_rows[p] <= got_rows[p] + 1; rows_checked++;
    end
    if (start[0] && ready[0]) jstart <= cycles;
    if (done[0] && meas && !mode) $display("JOB %0d %0d %0d %0d", jm_l, jk_l, jn_l, cycles - jstart);
    if (&out_valid) begin errors++; $display("ERROR: two streams valid on the shared bus"); end
  end

  initial begin
    repeat (4) @(posedge clk); rst_n = 1; @(posedge clk);
    fd = $fopen("tb/mx/vec.txt", "r");
    if (fd == 0) begin $display("cannot open tb/mx/vec.txt"); $finish; end
    while (!$feof(fd)) begin
      code = $fscanf(fd, "%s", cmd);
      if (code != 1) break;
      if (cmd == "L") begin
        code = $fscanf(fd, "%h %h %h %h", a_sel, a_first, a_idx, a_cnt);
        for (int j = 0; j < LD; j++) begin code = $fscanf(fd, "%h", dv); ld_data[j*16 +: 16] = dv; end
        ld_sel = a_sel[1:0]; ld_first = a_first[0]; ld_idx = a_idx[KW-1:0]; ld_cnt = a_cnt[KW:0]; ld_valid = 1;
        @(posedge clk); #0.1 ld_valid = 0;
      end else if (cmd == "E") begin
        code = $fscanf(fd, "%h %h", e_part, e_row);
        for (int j = 0; j < C; j++) begin code = $fscanf(fd, "%h", yv); exp[e_part][e_row][j] = yv; end
      end else if (cmd == "S") begin
        code = $fscanf(fd, "%h %h %h %h %h %h %h %h %h %h %h %h", s_mode, s_sh, s_v0, s_m0, s_k0, s_n0, s_v1, s_m1, s_k1, s_n1, s_seed, s_probe);
        rounds++; jm_l = s_m0; jk_l = s_k0; jn_l = s_n0; meas = (s_seed == 0);
        got_rows[0] = 0; got_rows[1] = 0; need[0] = s_v0 ? s_m0 : 0; need[1] = s_v1 ? s_m1 : 0; ncol[0] = s_n0; ncol[1] = s_n1;
        rnd_on = (s_seed != 0); if (s_seed != 0) lfsr = s_seed[15:0];
        mode_req = s_mode[0]; shared_b1 = s_sh[0];
        m0 = s_m0[RW:0]; k0 = s_k0[KW:0]; n0 = s_n0[CW:0]; m1 = s_m1[RW:0]; k1 = s_k1[KW:0]; n1 = s_n1[CW:0];
        pend = {s_v1[0], s_v0[0]}; wait1 = int'(s_seed[3:0]);       // partition 1 starts a few cycles after partition 0
        while (pend != 0) begin
          #0.1 start = {pend[1] && (wait1 == 0), pend[0]};
          @(posedge clk);
          if (start[0] && ready[0]) begin pend[0] = 0; jobs++; end
          if (start[1] && ready[1]) begin pend[1] = 0; jobs++; end
          if (wait1 > 0) wait1--;
        end
        #0.1 start = 0;
        if (s_probe != 0) begin       // partition 1 runs alone in SPLIT: a FULL-mode start must be refused while it is busy
          mode_req = 0; #0.1;
          if (busy[1] && ready[0]) begin probe_fail++; $display("ERROR: mode change accepted while partition 1 is busy"); end
          mode_req = 1;
        end
        while ((got_rows[0] < need[0]) || (got_rows[1] < need[1]) || (busy != 0)) begin
          @(posedge clk);
          if (cycles > 5_000_000) begin $display("ERROR: timeout in round %0d", rounds); errors++; break; end
        end
        rnd_on = 0; @(posedge clk);
      end
    end
    errors += probe_fail;
    $display("tb_mx: %0d rounds, %0d jobs, %0d rows checked, %0d errors, %0d cycles", rounds, jobs, rows_checked, errors, cycles);
    $display("RESULT: %s", (errors == 0 && rows_checked > 0) ? "PASS" : "FAIL");
    $finish;
  end
endmodule
