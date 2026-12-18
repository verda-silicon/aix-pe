// PE-2 Stage 3 VERIFICATION CODE (docs/227, groups S-C, S-D, S-E): directed bench of ENG-R (mx_stream_r, through a generated copy that includes the monitors).
// It executes a script (+script=<file>), one command per line, and writes a log (+out=<prefix>.log). The expected results are computed and compared by
// tools/pe2_s3_directed.py; this bench only drives, records, and checks the acceptance flag each command carries. Commands (integers decimal, data hexadecimal):
//   A ctx row k  w0 .. w(k-1)            one A row (segment 0, `first`), physical row
//   B buf ctx k0 nrows first  rows x C words   nrows B rows k0 .. (one per bank port; k0 a multiple of NBW)
//   W part axis idx val exp              WRITE;   K part m n exp   COMMIT;   L part exp   CLEAR      (exp: 1 accepted, 0 refused)
//   S part uref m k n actx bctx shared mode tag exp     start, held until the partition is ready; exp 1 accepted, 0 refused
//   T uref0 m0 k0 n0 a0 b0 tag0 uref1 m1 k1 n1 a1 b1 sh tag1      both partitions started in SPLIT, each held until accepted
//   X part  abort;   R  reset;   D n  idle n cycles;   Q part kind  wait for done (0) / lc_fail (1) / abt_done (2) of the partition, or all idle (3)
//   G s0 s1  expected configuration states (9: any);   P pct  backpressure percentage from here on;   E  end
module tb_s3;
  parameter R = 8, C = 8, KMAX = 16, RW = 4, CW = 4, KW = 5, TW = 10, W = 56, NBW = 1, CARB = 0, NCB = 1;
  localparam XW = ((RW > CW) ? RW : CW) + 1;
  logic clk = 0, rst_n = 0; always #5 clk = ~clk;
  logic [0:0] wa_valid = 0, wa_ctx = 0, wa_first = 0; logic [RW-1:0] wa_row = 0; logic [0:0] wa_seg = 0; logic [KW:0] wa_cnt = 0; logic [KMAX*16-1:0] wa_data = 0;
  logic [2*NBW-1:0] wb_valid = 0, wb_ctx = 0, wb_first = 0; logic [2*NBW*KW-1:0] wb_k = 0; logic [2*NBW*C*16-1:0] wb_data = 0;
  logic mode_req = 0; logic [1:0] start = 0; logic shared_b1 = 0;
  logic [RW:0] m0 = 0, m1 = 0; logic [KW:0] k0 = 0, k1 = 0; logic [CW:0] n0 = 0, n1 = 0; logic [1:0] a_ctx = 0, b_ctx = 0; logic [TW-1:0] tag0 = 0, tag1 = 0;
  logic [1:0] stall = 0; logic [1:0] out_ready = 0;
  logic [1:0] uref = 0, abort = 0, cf_op = 0; logic cf_part = 0, cf_axis = 0; logic [XW-1:0] cf_idx = 0; logic [7:0] cf_val = 0; logic [RW:0] cf_m = 0; logic [CW:0] cf_n = 0;
  wire [1:0] ready, busy, done, out_valid; wire mode, out_last; wire [RW-1:0] out_row, out1_row; wire [C*32-1:0] out_data, out1_data; wire [TW-1:0] out_tag, out1_tag; wire out1_last;
  wire [3:0] a_use, b_use, cfg_state; wire cf_ok, cf_refused; wire [1:0] st_refused, lc_fail, abt_done, slk_valid; wire [15:0] slk_row, slk_col;
  mx_stream_r #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .CW(CW), .KW(KW), .TW(TW), .W(W), .NBW(NBW), .CARB(CARB), .NCB(NCB)) dut (.*);
  integer fd, lg, cyc = 0, errors = 0, bp = 0, n, i, j, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, a12, a13, a14, a15, to; string cmd, sfile, pfx; reg [31:0] lfsr = 32'h1234567; reg [15:0] wd;
  always @(posedge clk) cyc <= cyc + 1;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin out_ready <= 2'b00; lfsr <= 32'h1234567; end      // out_ready comes from registered state
    else begin lfsr <= {lfsr[30:0], lfsr[31] ^ lfsr[21] ^ lfsr[1] ^ lfsr[0]}; out_ready <= ((lfsr[7:0] % 100) < bp) ? 2'b00 : 2'b11; end
  always @(posedge clk) if (rst_n) begin                             // record every accepted row and every indication
    for (int p = 0; p < 2; p++) if (out_valid[p] && out_ready[p]) begin
      $fwrite(lg, "ROW %0d %0d %0d %0d %0d", cyc, p, out_tag, out_row, out_last);
      for (int c = 0; c < C; c++) $fwrite(lg, " %08x", out_data[c*32 +: 32]);
      $fwrite(lg, "\n");
    end
    for (int p = 0; p < 2; p++) begin
      if (done[p]) $fwrite(lg, "DONE %0d %0d\n", cyc, p);
      if (lc_fail[p]) $fwrite(lg, "LCFAIL %0d %0d\n", cyc, p);
      if (abt_done[p]) $fwrite(lg, "ABTDONE %0d %0d\n", cyc, p);
      if (st_refused[p]) $fwrite(lg, "STREFUSED %0d %0d\n", cyc, p);
      if (slk_valid[p]) $fwrite(lg, "SLK %0d %0d %0d %0d\n", cyc, p, slk_row[p*8 +: 8], slk_col[p*8 +: 8]);
    end
    if (&out_valid && NCB != 2) begin errors++; $fwrite(lg, "ERROR %0d two streams valid\n", cyc); end
  end
  integer seen [0:2][0:1]; integer used [0:2][0:1];             // indications are counted, so that a wait cannot miss a pulse that came before it
  initial for (int a = 0; a < 3; a++) for (int b = 0; b < 2; b++) begin seen[a][b] = 0; used[a][b] = 0; end
  always @(posedge clk) if (rst_n) for (int p = 0; p < 2; p++) begin
    if (done[p]) seen[0][p] = seen[0][p] + 1;
    if (lc_fail[p]) seen[1][p] = seen[1][p] + 1;
    if (abt_done[p]) seen[2][p] = seen[2][p] + 1;
  end
  logic [1:0] acc2;
  initial begin
    if (!$value$plusargs("script=%s", sfile) || !$value$plusargs("out=%s", pfx)) begin $display("RESULT: FAIL no script"); $finish; end
    void'($value$plusargs("bp=%d", bp));
    fd = $fopen(sfile, "r"); lg = $fopen({pfx, ".log"}, "w");
    repeat (3) @(negedge clk); rst_n = 1; @(negedge clk);
    while ($fscanf(fd, "%s", cmd) == 1) begin
      if (cmd == "A") begin
        n = $fscanf(fd, "%d %d %d", a1, a2, a3); wa_data = 0;
        for (i = 0; i < a3; i++) begin n = $fscanf(fd, "%h", wd); wa_data[i*16 +: 16] = wd; end
        @(negedge clk); wa_valid = 1; wa_ctx = a1[0]; wa_first = 1; wa_row = a2[RW-1:0]; wa_seg = 0; wa_cnt = a3[KW:0]; @(negedge clk); wa_valid = 0;
      end else if (cmd == "B") begin
        n = $fscanf(fd, "%d %d %d %d %d", a1, a2, a3, a4, a5); wb_data = 0; wb_valid = 0; wb_ctx = 0; wb_first = 0; wb_k = 0;
        for (i = 0; i < a4; i++) begin
          a6 = a1 * NBW + ((a3 + i) % NBW);
          wb_valid[a6] = 1; wb_ctx[a6] = a2[0]; wb_first[a6] = a5[0]; wb_k[a6*KW +: KW] = KW'(a3 + i);
          for (j = 0; j < C; j++) begin n = $fscanf(fd, "%h", wd); wb_data[(a6*C + j)*16 +: 16] = wd; end
        end
        @(negedge clk); wb_valid = 0;
      end else if (cmd == "W" || cmd == "K" || cmd == "L") begin
        if (cmd == "W") begin n = $fscanf(fd, "%d %d %d %d %d", a1, a2, a3, a4, a5); @(negedge clk); cf_op = 1; cf_part = a1[0]; cf_axis = a2[0]; cf_idx = a3[XW-1:0]; cf_val = a4[7:0]; end
        else if (cmd == "K") begin n = $fscanf(fd, "%d %d %d %d", a1, a2, a3, a5); @(negedge clk); cf_op = 2; cf_part = a1[0]; cf_m = a2[RW:0]; cf_n = a3[CW:0]; end
        else begin n = $fscanf(fd, "%d %d", a1, a5); @(negedge clk); cf_op = 3; cf_part = a1[0]; end
        #1; if (cf_ok != (a5 != 0) || cf_refused != (a5 == 0)) begin errors++; $fwrite(lg, "ERROR %0d %s part %0d: accepted %0d refused %0d, expected accepted %0d\n", cyc, cmd, a1, cf_ok, cf_refused, a5); end
        $fwrite(lg, "CF %0d %s %0d %0d\n", cyc, cmd, a1, cf_ok);
        @(negedge clk); cf_op = 0;
      end else if (cmd == "S") begin
        n = $fscanf(fd, "%d %d %d %d %d %d %d %d %d %d %d", a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11);
        @(negedge clk); mode_req = a9[0]; uref[a1] = a2[0]; a_ctx[a1] = a6[0]; b_ctx[a1] = a7[0];
        if (a1 == 0) begin m0 = a3[RW:0]; k0 = a4[KW:0]; n0 = a5[CW:0]; tag0 = a10[TW-1:0]; end else begin m1 = a3[RW:0]; k1 = a4[KW:0]; n1 = a5[CW:0]; tag1 = a10[TW-1:0]; shared_b1 = a8[0]; end
        start[a1] = 1; to = 0; #1;
        while (!ready[a1] && to < 200000) begin @(negedge clk); #1; to++; end
        if (!ready[a1]) begin errors++; $fwrite(lg, "ERROR %0d start part %0d never ready\n", cyc, a1); end
        else begin
          if (st_refused[a1] != (a11 == 0)) begin errors++; $fwrite(lg, "ERROR %0d start part %0d: refused %0d, expected accepted %0d\n", cyc, a1, st_refused[a1], a11); end
          $fwrite(lg, "START %0d %0d %0d %0d\n", cyc, a1, a10, !st_refused[a1]);
        end
        @(negedge clk); start[a1] = 0; uref[a1] = 0;
      end else if (cmd == "T") begin
        n = $fscanf(fd, "%d %d %d %d %d %d %d %d %d %d %d %d %d %d %d", a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, a12, a13, a14, a15);
        @(negedge clk); mode_req = 1; uref = {a8[0], a1[0]}; m0 = a2[RW:0]; k0 = a3[KW:0]; n0 = a4[CW:0]; a_ctx = {a12[0], a5[0]}; b_ctx = {a13[0], a6[0]}; tag0 = a7[TW-1:0];
        m1 = a9[RW:0]; k1 = a10[KW:0]; n1 = a11[CW:0]; shared_b1 = a14[0]; tag1 = a15[TW-1:0]; start = 2'b11; to = 0; #1;
        while (start != 2'b00 && to < 200000) begin
          acc2 = start & ready;                                    // both partitions may be taken in one cycle
          if (acc2 != 2'b00) begin
            for (i = 0; i < 2; i++) if (acc2[i]) begin
              if (st_refused[i]) begin errors++; $fwrite(lg, "ERROR %0d split start part %0d refused\n", cyc, i); end
              $fwrite(lg, "START %0d %0d %0d %0d\n", cyc, i, i ? a15 : a7, !st_refused[i]);
            end
            @(negedge clk); start = start & ~acc2; uref = uref & ~acc2; #1;
          end else begin @(negedge clk); #1; to++; end
        end
      end else if (cmd == "X") begin n = $fscanf(fd, "%d", a1); @(negedge clk); abort[a1] = 1; @(negedge clk); abort = 0; $fwrite(lg, "ABORT %0d %0d\n", cyc, a1);
      end else if (cmd == "R") begin @(negedge clk); rst_n = 0; start = 0; cf_op = 0; abort = 0; for (int a = 0; a < 3; a++) for (int b = 0; b < 2; b++) used[a][b] = seen[a][b]; $fwrite(lg, "RESET %0d\n", cyc); repeat (2) @(negedge clk); rst_n = 1; @(negedge clk);
      end else if (cmd == "D") begin n = $fscanf(fd, "%d", a1); repeat (a1) @(negedge clk);
      end else if (cmd == "P") begin n = $fscanf(fd, "%d", a1); bp = a1;
      end else if (cmd == "Q") begin
        n = $fscanf(fd, "%d %d", a1, a2); to = 0;
        while (to < 400000 && !((a2 < 3 && seen[a2][a1] > used[a2][a1]) || (a2 == 3 && busy == 2'b00))) begin @(posedge clk); #1; to++; end
        if (a2 < 3 && seen[a2][a1] > used[a2][a1]) used[a2][a1] = used[a2][a1] + 1;
        if (to >= 400000) begin errors++; $fwrite(lg, "ERROR %0d wait kind %0d part %0d timed out\n", cyc, a2, a1); end
      end else if (cmd == "G") begin
        n = $fscanf(fd, "%d %d", a1, a2); @(negedge clk);
        if ((a1 != 9 && cfg_state[1:0] != a1[1:0]) || (a2 != 9 && cfg_state[3:2] != a2[1:0])) begin errors++; $fwrite(lg, "ERROR %0d configuration state %0d %0d, expected %0d %0d\n", cyc, cfg_state[1:0], cfg_state[3:2], a1, a2); end
        $fwrite(lg, "STATE %0d %0d %0d\n", cyc, cfg_state[1:0], cfg_state[3:2]);
      end else if (cmd == "E") begin
        to = 0; while (busy != 2'b00 && to < 400000) begin @(posedge clk); to++; end
        repeat (20) @(negedge clk);
        $fwrite(lg, "END %0d errors %0d busy %0d\n", cyc, errors, busy); $fclose(lg);
        if (errors == 0) $display("RESULT: PASS"); else $display("RESULT: FAIL %0d", errors);
        $finish;
      end else begin $display("RESULT: FAIL unknown command %s", cmd); $finish; end
    end
    $display("RESULT: FAIL script ended without E"); $finish;
  end
endmodule
