// End-to-end testbench for pe_top: replays tb/pe/vec.txt (tb/pe/gen.py). The testbench plays the three stubs: the control
// processor (pushes instructions), the DMA engines (serves LD and ST instructions when the RTL issues them, after a random
// delay) and the reader of forwarded rows. Every STORE is compared bit for bit with the functional ISA simulator's result.
module tb_pe;
  timeunit 1ns; timeprecision 1ps;       // the #0.1 input delays below must not round to zero
  parameter R = 8, C = 8, KMAX = 16, RW = 4, CW = 4, KW = 5, SEED = 1, F = 4, FW = 3;
  localparam LD = (KMAX > C) ? KMAX : C;
  localparam IDW = 4, AW = 6, IW = 6*(IDW+9) + 48;
  localparam MAXI = 2048, MAXT = 1024;
  logic clk = 0, rst_n = 0;
  always #1 clk = ~clk;
  logic [3:0] push_v = 0; logic [IW-1:0] push_data = 0; wire [3:0] push_ready;
  wire [1:0] ext_valid; wire [31:0] ext_tag; logic [1:0] ext_done = 0;
  logic dma_we = 0, dma_pad = 0; logic [AW-1:0] dma_row = 0; logic [LD*16-1:0] dma_data = 0;
  logic rd_pad = 0; logic [AW-1:0] rd_row = 0; wire [C*32-1:0] rd_data;
  logic [1:0] sink_stall = 0; wire idle, sem_ovf; wire [1:0] mx_busy;
  pe_top #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .CW(CW), .KW(KW), .F(F), .FW(FW)) dut (.*);

  logic [IW-1:0] qi [0:3][0:MAXI-1]; int qn [0:3]; int qp [0:3];
  int lpad [0:MAXT-1], lbase [0:MAXT-1], lrows [0:MAXT-1]; logic [LD*16-1:0] ldat [0:MAXT-1][0:31];
  int spad [0:MAXT-1], sbase [0:MAXT-1], srows [0:MAXT-1], scols [0:MAXT-1]; logic [C*32-1:0] sexp [0:MAXT-1][0:31];
  int fd, code, a0, a1, a2, a3, a4, errors = 0, cycles = 0, stores_done = 0, loads_done = 0, rows_checked = 0, nstores = 0, ninstr = 0;
  int both_busy = 0, stall_cycles = 0;
  logic [31:0] w3, w2, w1, w0, yv; logic [15:0] dv; string cmd;
  logic [31:0] lfsr = 32'h1234567;
  function automatic int rnd(int n); lfsr = lfsr * 32'd1664525 + 32'd1013904223; return int'({lfsr[15:0], lfsr[31:16]} % n); endfunction

  always @(posedge clk) begin
    cycles <= cycles + 1;
    if (&mx_busy) both_busy <= both_busy + 1;
    if (|sink_stall) stall_cycles <= stall_cycles + 1;
    if (sem_ovf) begin errors++; $display("ERROR: semaphore overflow"); end
  end
  // sink backpressure
  always @(posedge clk) #0.1 sink_stall = (SEED != 0) ? {rnd(4) == 0, rnd(3) == 0} : 2'b00;

  // control-processor stub: push instructions, queues in random order
  initial begin : cp
    int q;
    wait (rst_n); @(posedge clk);
    forever begin
      q = rnd(4);
      #0.1 push_v = 0;
      if (qp[q] < qn[q] && push_ready[q] && rnd(3) != 0) begin push_v[q] = 1; push_data = qi[q][qp[q]]; qp[q]++; end
      @(posedge clk);
    end
  end
  // DMA load stub
  initial begin : ld
    int t;
    forever begin
      @(posedge clk);
      if (ext_valid[0]) begin
        t = int'(ext_tag[15:0]);
        repeat (rnd(12)) @(posedge clk);
        for (int r = 0; r < lrows[t]; r++) begin
          #0.1 dma_we = 1; dma_pad = lpad[t][0]; dma_row = AW'(lbase[t] + r); dma_data = ldat[t][r];
          @(posedge clk);
        end
        #0.1 dma_we = 0; ext_done[0] = 1; @(posedge clk); #0.1 ext_done[0] = 0; loads_done++;
      end
    end
  end
  // DMA store stub (and reader of the forwarding buffer)
  initial begin : st
    int t;
    forever begin
      @(posedge clk);
      if (ext_valid[1]) begin
        t = int'(ext_tag[31:16]);
        repeat (rnd(6)) @(posedge clk);
        for (int r = 0; r < srows[t]; r++) begin
          #0.1 rd_pad = spad[t][0]; rd_row = AW'(sbase[t] + r); #0.1;
          for (int j = 0; j < scols[t]; j++) if (rd_data[j*32 +: 32] !== sexp[t][r][j*32 +: 32]) begin
            errors++;
            if (errors < 10) $display("ERROR: store %0d row %0d col %0d: got %08x expected %08x", t, r, j, rd_data[j*32 +: 32], sexp[t][r][j*32 +: 32]);
          end
          rows_checked++;
          @(posedge clk);
        end
        #0.1 ext_done[1] = 1; @(posedge clk); #0.1 ext_done[1] = 0; stores_done++;
      end
    end
  end

  initial begin
    lfsr = 32'h1234567 + SEED;
    for (int q = 0; q < 4; q++) begin qn[q] = 0; qp[q] = 0; end
    fd = $fopen("tb/pe/vec.txt", "r");
    if (fd == 0) begin $display("cannot open tb/pe/vec.txt"); $finish; end
    while (!$feof(fd)) begin
      code = $fscanf(fd, "%s", cmd);
      if (code != 1) break;
      if (cmd == "I") begin
        code = $fscanf(fd, "%h %h %h %h %h", a0, w3, w2, w1, w0);
        qi[a0][qn[a0]] = IW'({w3, w2, w1, w0}); qn[a0]++; ninstr++;
      end else if (cmd == "D") begin
        code = $fscanf(fd, "%h %h %h %h", a0, a1, a2, a3); lpad[a0] = a1; lbase[a0] = a2; lrows[a0] = a3;
      end else if (cmd == "R") begin
        code = $fscanf(fd, "%h %h", a0, a1);
        for (int j = 0; j < LD; j++) begin code = $fscanf(fd, "%h", dv); ldat[a0][a1][j*16 +: 16] = dv; end
      end else if (cmd == "S") begin
        code = $fscanf(fd, "%h %h %h %h %h", a0, a1, a2, a3, a4); spad[a0] = a1; sbase[a0] = a2; srows[a0] = a3; scols[a0] = a4; nstores++;
      end else if (cmd == "E") begin
        code = $fscanf(fd, "%h %h", a0, a1);
        for (int j = 0; j < C; j++) begin code = $fscanf(fd, "%h", yv); sexp[a0][a1][j*32 +: 32] = yv; end
      end
    end
    repeat (4) @(posedge clk); #0.1 rst_n = 1;
    while (stores_done < nstores || !idle) begin
      @(posedge clk);
      if (cycles > 3_000_000) begin $display("ERROR: timeout (%0d of %0d stores)", stores_done, nstores); errors++; break; end
    end
    $display("tb_pe: %0d instructions, %0d stores (%0d rows) checked, %0d loads, %0d cycles, both partitions busy %0d cycles, %0d sink-stall cycles, %0d errors",
             ninstr, stores_done, rows_checked, loads_done, cycles, both_busy, stall_cycles, errors);
    $display("RESULT: %s", (errors == 0 && stores_done == nstores && nstores > 0) ? "PASS" : "FAIL");
    $finish;
  end
endmodule
