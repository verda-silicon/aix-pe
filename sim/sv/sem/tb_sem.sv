// Replays tb/sem/vec.txt against sem_engine and compares issue, post_ready, FIFO level, a counter read and the overflow
// flag every cycle with the reference model. Also checks, independently of the model, that an issued instruction's Pres
// were satisfied by the counters visible in that cycle (no premature issue).
module tb_sem;
  timeunit 1ns; timeprecision 1ps;       // the #0.1 input delays must not round to zero (they do without a time unit, and then race with the clock edge on some Verilator versions)
  parameter N = 16, IDW = 4, U = 4, P = 8, PW = 4, PI = 2, COMBINE = 1, BANKED = 0;
  localparam Q = 5, W = 16;
  logic clk = 0, rst_n = 0; always #1 clk = ~clk;
  logic [Q-1:0] hv = 0; logic [Q*3-1:0] pre_v = 0; logic [Q*3*IDW-1:0] pre_id = 0; logic [Q*3*8-1:0] pre_cnt = 0; wire [Q-1:0] issue;
  logic [PI-1:0] post_v = 0; logic [PI*IDW-1:0] post_id = 0; logic [PI*8-1:0] post_cnt = 0; wire post_ready;
  logic cp_we = 0; logic [IDW-1:0] cp_id = 0; logic [W-1:0] cp_data = 0; logic [IDW-1:0] rd_id = 0; wire [W-1:0] rd_data; wire ovf; wire [PW:0] fifo_level;
  sem_engine #(.N(N), .IDW(IDW), .W(W), .Q(Q), .U(U), .P(P), .PW(PW), .COMBINE(COMBINE), .BANKED(BANKED), .PI(PI)) dut (.*);
  int fd, code, errors = 0, cyc = 0, issues = 0, x, v, i, n, e_issue, e_ready, e_lvl, e_rd, e_ovf;
  initial begin
    repeat (3) @(posedge clk); rst_n = 1; @(posedge clk);
    fd = $fopen("tb/sem/vec.txt", "r");
    while (!$feof(fd)) begin
      code = $fscanf(fd, "%h", x); if (code != 1) break;
      #0.1 hv = x[Q-1:0];
      for (int q = 0; q < Q; q++) for (int k = 0; k < 3; k++) begin
        code = $fscanf(fd, "%h %h %h", v, i, n);
        pre_v[q*3+k] = v[0]; pre_id[(q*3+k)*IDW +: IDW] = i[IDW-1:0]; pre_cnt[(q*3+k)*8 +: 8] = n[7:0];
      end
      code = $fscanf(fd, "%h", x); post_v = x[PI-1:0];
      for (int j = 0; j < PI; j++) begin code = $fscanf(fd, "%h %h", i, n); post_id[j*IDW +: IDW] = i[IDW-1:0]; post_cnt[j*8 +: 8] = n[7:0]; end
      code = $fscanf(fd, "%h %h %h %h", v, i, n, x); cp_we = v[0]; cp_id = i[IDW-1:0]; cp_data = n[W-1:0]; rd_id = x[IDW-1:0];
      code = $fscanf(fd, "%h %h %h %h %h", e_issue, e_ready, e_lvl, e_rd, e_ovf);
      #0.5;
      if (issue !== e_issue[Q-1:0] || post_ready !== e_ready[0] || int'(fifo_level) != e_lvl || rd_data !== e_rd[W-1:0] || ovf !== e_ovf[0]) begin
        errors++;
        if (errors < 10) $display("ERROR cycle %0d: issue %b/%b ready %b/%b level %0d/%0d rd %0h/%0h ovf %b/%b", cyc, issue, e_issue[Q-1:0], post_ready, e_ready[0], fifo_level, e_lvl, rd_data, e_rd, ovf, e_ovf[0]);
      end
      for (int q = 0; q < Q; q++) if (issue[q]) begin
        issues++;
        for (int k = 0; k < 3; k++) if (pre_v[q*3+k] && dut.s[pre_id[(q*3+k)*IDW +: IDW]] < W'(pre_cnt[(q*3+k)*8 +: 8])) begin errors++; $display("ERROR: premature issue q%0d", q); end
      end
      @(posedge clk); cyc++;
    end
    $display("tb_sem: %0d cycles, %0d issues, %0d errors", cyc, issues, errors);
    $display("RESULT: %s", (errors == 0 && issues > 0) ? "PASS" : "FAIL");
    $finish;
  end
endmodule
