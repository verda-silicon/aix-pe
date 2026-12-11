// tb_proto: protocol-level driver of rtl/matrix_subsystem_top.sv with the matrix engine idle, in SystemVerilog (docs/18_protocol_verification.md).
// The same stimulus file, the same driver rules and the same transaction log as sim/cpp/proto_sim.cpp (the rules and the log format are
// described there). The two logs must be identical byte for byte. Nothing is random: every decision is in the stimulus file.
// Build with the parameters of the hardware point (-G, as for the top) and -DPE_SIM_PROBES -DPE_PROTOCOL_MONITORS.
module tb_proto;
  timeunit 1ns; timeprecision 1ps;
  parameter R = 8, C = 8, KMAX = 16, RW = 4, CW = 4, KW = 5, NC = 2, F = 4, FW = 3, TW = 10, NP = 1, BW = 0, PF = 1, BWR = 1, TOPO = 0, DENSE = 0;
  parameter L0NB = 4, L0WB = 8, L0DEPTH = 64, L0RLAT = 1, L0TP = 1, L0MAP = 0, L0RB = 6, L0ARB = 0, L0ACC = 1, L0FIX = 0, L0MASKG = 1, L0RDW = 0, NCB = 1, CARB = 0, DMA = 0, GVU = 0;
  parameter L0RARB = 0, L0RBND = 8, INGQ = 0, INGNI = 16, INGORG = 0, L0WBND = 0, L0WARB = 0, L0WFIX = 0;
  parameter L0RX = 0, L0RPOL = 0, DMAO = 0, DOISS = 0, DONL = 4, DORW = 16, DOEGQ = 0, DONO = 4, DMADQ = 2, DODQ = 2, DOCQ = 4;      // PE-1.3: passed to the top; this bench does not drive the read-out engine (sim/sv/protocol/tb_bidir.sv does)
  localparam LD = (KMAX > C) ? KMAX : C, BWE = (BW == 0) ? LD : BW, BUSB = BWE * 2;
  localparam L0NL = (BUSB / L0WB < 1 ? 1 : BUSB / L0WB) + ((L0FIX != 0) ? 0 : 1), L0AWD = $clog2(L0NB * L0DEPTH), L0NWL = (C*4 + L0WB - 1) / L0WB;
  localparam L0NWC = 2 + ((DMA != 0) ? 1 : 0) + ((GVU != 0) ? 1 : 0), L0NWX = L0NWC * L0NWL, L0MKW = L0WB / L0MASKG, BGX = (L0NWC - 1) * L0NWL, NWORDS = L0NB * L0DEPTH;
  localparam DCW = $clog2(L0NWL + 1), IGW = $clog2(INGNI + 1), IGC = (INGQ > 0) ? $clog2(INGQ + 1) : 1, GVW = $clog2(((L0NL > L0NWL) ? L0NL : L0NWL) + 1), L0TGW = (L0RB > 1) ? $clog2(L0RB) : 1;
  localparam NE = 8, ND = 256, NWD = 16384, NX = 1024, NG = 256, NPAT = 256;
  logic clk = 0, rst_n = 0; bit clk_en = 1; always #1 if (clk_en) clk = ~clk;
  // the inputs this bench drives; everything else of the top is tied to zero
  logic dt_valid = 0; logic [L0AWD-1:0] dt_base = 0; logic [15:0] dt_words = 0; logic [3:0] dt_glg = 0; logic [7:0] dt_g0 = 0; wire dt_ready;
  logic [IGW-1:0] ig_count = 0; logic [INGNI*L0WB*8-1:0] ig_data = 0; wire [IGW-1:0] ig_take; wire [IGC-1:0] ig_free, ig_level;
  logic gt_valid = 0; logic [3:0] gt_op = 0; logic [3*L0AWD-1:0] gt_base = 0; logic [15:0] gt_words = 0; logic [11:0] gt_glg = 0; logic [23:0] gt_g0 = 0; logic gt_crit = 0; wire gt_ready;
  logic [L0NWL-1:0] bg_valid = 0; logic [L0NWL*L0AWD-1:0] bg_addr = 0; logic [L0NWL*L0WB*8-1:0] bg_data = 0; logic [L0NWL*L0MKW-1:0] bg_mask = 0;
  logic [1:0] cfg_prw = 0, cfg_pdm = 1, cfg_pgc = 2, cfg_pgi = 2; logic [IGW-1:0] cfg_pw = 1; logic [GVW-1:0] gcfg_vl = 1;
  wire [DCW-1:0] ds_take, dq_count; wire dm_done, dm_busy, gv_done, gv_busy;
  wire [L0NWX-1:0] wr_valid, wr_ready; wire [L0NWX*L0AWD-1:0] wr_addr; wire [L0NWX*L0WB*8-1:0] wr_data; wire [L0NWX*L0MKW-1:0] wr_mask;
  wire [L0NL-1:0] gq_valid, gq_grant, gs_valid; wire [L0NL*L0AWD-1:0] gq_addr; wire [L0NL*L0WB*8-1:0] gs_data;
  wire [16*18-1:0] pm_viol; wire [32*18-1:0] pm_cnt;
  logic bd_we = 0; logic [L0AWD-1:0] bd_addr = 0; wire [L0WB*8-1:0] bd_rdata;
  matrix_subsystem_top #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .CW(CW), .KW(KW), .NC(NC), .F(F), .FW(FW), .TW(TW), .NP(NP), .BW(BW), .PF(PF), .BWR(BWR), .TOPO(TOPO), .DENSE(DENSE), .L0NB(L0NB), .L0WB(L0WB), .L0DEPTH(L0DEPTH),
    .L0RLAT(L0RLAT), .L0TP(L0TP), .L0MAP(L0MAP), .L0RB(L0RB), .L0ARB(L0ARB), .L0ACC(L0ACC), .L0FIX(L0FIX), .L0MASKG(L0MASKG), .L0RDW(L0RDW), .NCB(NCB), .CARB(CARB), .DMA(DMA), .GVU(GVU), .L0RARB(L0RARB), .L0RBND(L0RBND),
    .INGQ(INGQ), .INGNI(INGNI), .INGORG(INGORG), .L0WBND(L0WBND), .L0WARB(L0WARB), .L0WFIX(L0WFIX),
    .L0RX(L0RX), .L0RPOL(L0RPOL), .DMAO(DMAO), .DOISS(DOISS), .DONL(DONL), .DORW(DORW), .DOEGQ(DOEGQ), .DONO(DONO), .DMADQ(DMADQ), .DODQ(DODQ), .DOCQ(DOCQ)) dut (.clk(clk), .rst_n(rst_n),
    .d_valid('0), .d_nw('0), .d_addr('0), .d_shift('0), .d_nbytes('0), .d_meta('0), .mode_req(1'b0), .start(2'b0), .shared_b1(1'b0), .m0('0), .m1('0), .k0('0), .k1('0), .n0('0), .n1('0), .a_ctx(2'b0), .b_ctx(2'b0), .tag0('0), .tag1('0), .stall(2'b0),
    .wd_valid(2'b0), .wd_base('0), .wd_stride('0), .wd_nbytes('0), .cfg_bf(2'b0), .cfg_resglg(4'($clog2(L0NB))), .cfg_resg0(8'd0), .cfg_prw(cfg_prw), .cfg_pdm(cfg_pdm), .cfg_pgc(cfg_pgc), .cfg_pgi(cfg_pgi), .cfg_wurg((FW+1)'((F + 1) / 2)),
    .dt_valid(dt_valid), .dt_base(dt_base), .dt_words(dt_words), .dt_glg(dt_glg), .dt_g0(dt_g0), .dt_ready(dt_ready), .ds_count('0), .ds_data('0), .ds_take(ds_take),
    .ig_count(ig_count), .ig_data(ig_data), .cfg_pw(cfg_pw), .cfg_dmalanes(DCW'(L0NWL)), .ig_take(ig_take), .ig_free(ig_free), .ig_level(ig_level), .dm_done(dm_done), .dm_busy(dm_busy), .dq_count(dq_count),
    .gt_valid(gt_valid), .gt_op(gt_op), .gt_base(gt_base), .gt_words(gt_words), .gt_glg(gt_glg), .gt_g0(gt_g0), .gt_crit(gt_crit), .gcfg_vl(gcfg_vl), .gcfg_gap(8'd0), .gt_ready(gt_ready), .gv_done(gv_done), .gv_busy(gv_busy),
    .bg_valid(bg_valid), .bg_addr(bg_addr), .bg_data(bg_data), .bg_mask(bg_mask),
    .wr_valid(wr_valid), .wr_ready(wr_ready), .wr_addr(wr_addr), .wr_data(wr_data), .wr_mask(wr_mask), .gq_valid(gq_valid), .gq_grant(gq_grant), .gs_valid(gs_valid), .gq_addr(gq_addr), .gs_data(gs_data),
    .cfg_rpm(2'b0), .cfg_rpgc(2'b0), .cfg_rpgi(2'b0), .cfg_rpd(2'b0), .cfg_epoch(2'b0), .ot_valid(1'b0), .ot_base('0), .ot_words('0), .ot_last('0), .ot_glg('0), .ot_g0('0), .ot_l1('0), .ot_id('0), .oh_ready(1'b0), .eg_take('0), .ok_valid(1'b0), .ok_id('0), .ok_epoch('0),
    .pm_viol(pm_viol), .pm_cnt(pm_cnt), .bd_we(bd_we), .bd_addr(bd_addr), .bd_wdata('0), .bd_rdata(bd_rdata));
  // ---------------------------------------------------------------- stimulus
  int nE = 0, e_np [NE], e_nd [NE], e_nw [NE], e_nx [NE], e_ng [NE], e_rc [NE], e_rl [NE];
  int pat [NE][NPAT]; int d_nb [NE][ND], d_base [NE][ND], d_words [NE][ND], d_glg [NE][ND], d_g0 [NE][ND];
  logic [L0WB*8-1:0] w_w [NE][NWD]; int x_nb [NE][NX], x_addr [NE][NX]; logic [L0WB*8-1:0] x_w [NE][NX];
  int g_nb [NE][NG], g_op [NE][NG], g_s0 [NE][NG], g_s1 [NE][NG], g_d [NE][NG], g_words [NE][NG], g_crit [NE][NG], g_dep [NE][NG];
  int o_lkpw = 1, o_prw = 0, o_pdm = 1, o_pgc = 2, o_pgi = 2, o_vl = 1, maxcyc = 100000;
  string stimfile, outfile; int lg;
  int e = 0, cyc = 0, di = 0, gi = 0, xi = 0, lsent = 0, ndone = 0, ngdone = 0, idle = 0, rst_left = 0, boot = 0; bit fin = 0;
  task automatic load;
    int fd, code, n, v; string cmd; logic [L0WB*8-1:0] wv;
    fd = $fopen(stimfile, "r");
    if (fd == 0) begin $display("cannot open %s", stimfile); $finish; end
    while (!$feof(fd)) begin
      code = $fscanf(fd, "%s", cmd);
      if (code != 1) break;
      if (cmd == "C") code = $fscanf(fd, "%d %d %d %d %d %d", o_lkpw, o_prw, o_pdm, o_pgc, o_pgi, o_vl);
      else if (cmd == "Z") code = $fscanf(fd, "%d", maxcyc);
      else if (cmd == "E") begin e_np[nE] = 0; e_nd[nE] = 0; e_nw[nE] = 0; e_nx[nE] = 0; e_ng[nE] = 0; e_rc[nE] = -1; e_rl[nE] = 0; nE++; end
      else if (cmd == "P") begin code = $fscanf(fd, "%d", n); for (int i = 0; i < n; i++) begin code = $fscanf(fd, "%d", v); pat[nE-1][i] = v; end e_np[nE-1] = n; end
      else if (cmd == "D") begin n = e_nd[nE-1]; code = $fscanf(fd, "%d %d %d %d %d", d_nb[nE-1][n], d_base[nE-1][n], d_words[nE-1][n], d_glg[nE-1][n], d_g0[nE-1][n]); e_nd[nE-1]++; end
      else if (cmd == "W") begin code = $fscanf(fd, "%h", wv); w_w[nE-1][e_nw[nE-1]] = wv; e_nw[nE-1]++; end
      else if (cmd == "X") begin n = e_nx[nE-1]; code = $fscanf(fd, "%d %d %h", x_nb[nE-1][n], x_addr[nE-1][n], wv); x_w[nE-1][n] = wv; e_nx[nE-1]++; end
      else if (cmd == "G") begin n = e_ng[nE-1]; code = $fscanf(fd, "%d %d %d %d %d %d %d %d", g_nb[nE-1][n], g_op[nE-1][n], g_s0[nE-1][n], g_s1[nE-1][n], g_d[nE-1][n], g_words[nE-1][n], g_crit[nE-1][n], g_dep[nE-1][n]); e_ng[nE-1]++; end
      else if (cmd == "R") code = $fscanf(fd, "%d %d", e_rc[nE-1], e_rl[nE-1]);
    end
    $fclose(fd);
  endtask
  // the inputs of cycle cyc + 1, by the driver rules
  task automatic decide_drive;
    automatic int c1 = cyc + 1, left, av, n, held;
    if (rst_left > 0) begin rst_n <= 1'b0; dt_valid <= 1'b0; gt_valid <= 1'b0; bg_valid <= '0; ig_count <= '0; ig_data <= '0; return; end
    rst_n <= 1'b1;
    if (di < e_nd[e] && c1 >= d_nb[e][di]) begin dt_valid <= 1'b1; dt_base <= L0AWD'(d_base[e][di]); dt_words <= 16'(d_words[e][di]); dt_glg <= 4'(d_glg[e][di]); dt_g0 <= 8'(d_g0[e][di]); end else dt_valid <= 1'b0;
    if (GVU != 0 && gi < e_ng[e] && c1 >= g_nb[e][gi] && ndone > g_dep[e][gi]) begin      // dep: released by the completion of that DMA descriptor (-1: none)
      gt_valid <= 1'b1; gt_op <= 4'(g_op[e][gi]); gt_words <= 16'(g_words[e][gi]); gt_crit <= 1'(g_crit[e][gi]); gt_base <= {L0AWD'(g_d[e][gi]), L0AWD'(g_s1[e][gi]), L0AWD'(g_s0[e][gi])};
      gt_glg <= {3{4'($clog2(L0NB))}}; gt_g0 <= '0;
    end else gt_valid <= 1'b0;
    if (xi < e_nx[e] && c1 >= x_nb[e][xi]) begin bg_valid[0] <= 1'b1; bg_addr[L0AWD-1:0] <= L0AWD'(x_addr[e][xi]); bg_data[L0WB*8-1:0] <= x_w[e][xi]; bg_mask[L0MKW-1:0] <= '1; end else bg_valid[0] <= 1'b0;
    left = e_nw[e] - lsent; av = (e_np[e] == 0) ? 0 : pat[e][c1 % e_np[e]];
    held = int'(ig_count) - int'(ig_take);                     // offered in the cycle that just ended and not taken: stays offered (CT4)
    if (!rst_n || held < 0) held = 0;
    n = (INGQ != 0) ? ((av < left) ? av : left) : 0;
    if (n < held) n = held;
    if (n > INGNI) n = INGNI;
    ig_count <= IGW'(n);
    for (int x = 0; x < INGNI; x++) ig_data[x*L0WB*8 +: L0WB*8] <= (x < n) ? w_w[e][lsent + x] : '0;
  endtask
  always @(posedge clk) begin
    boot++;
    if (boot == 4) rst_n <= 1'b1;                           // the reset is released after this edge; nothing is offered yet
    else if (boot == 5) decide_drive();                     // the inputs of cycle 1
    else if (boot >= 6 && !fin) begin
      automatic bit all;
      cyc++;
      if (rst_n) begin
        if (dt_valid && dt_ready) begin $fdisplay(lg, "dacc %0d %0d", cyc, di); di++; end
        if (int'(ig_take) > 0) begin $fdisplay(lg, "ltake %0d %0d", cyc, ig_take); lsent += int'(ig_take); end
        if (int'(ds_take) > 0) $fdisplay(lg, "dtake %0d %0d", cyc, ds_take);
        if (int'(dq_count) < ((int'(ig_level) < L0NWL) ? int'(ig_level) : L0NWL)) $fdisplay(lg, "hol %0d %0d %0d", cyc, dq_count, ig_level);
        for (int x = 0; x < L0NWX; x++) if (wr_valid[x] && wr_ready[x]) $fdisplay(lg, "wr %0d %0d %0d %h %0h", cyc, x / L0NWL, wr_addr[x*L0AWD +: L0AWD], wr_data[x*L0WB*8 +: L0WB*8], wr_mask[x*L0MKW +: L0MKW]);
        if (bg_valid[0] && wr_ready[BGX]) xi++;
        if (dm_done) begin $fdisplay(lg, "ddone %0d", cyc); ndone++; end
        if (gt_valid && gt_ready) begin $fdisplay(lg, "gacc %0d %0d", cyc, gi); gi++; end
        for (int l = 0; l < L0NL; l++) if (gq_valid[l] && gq_grant[l]) $fdisplay(lg, "rd %0d %0d", cyc, gq_addr[l*L0AWD +: L0AWD]);
        for (int l = 0; l < L0NL; l++) if (gs_valid[l]) $fdisplay(lg, "rdata %0d %0d %h", cyc, l, gs_data[l*L0WB*8 +: L0WB*8]);
        if (gv_done) begin $fdisplay(lg, "gdone %0d", cyc); ngdone++; end
      end
      if (rst_left > 0) begin rst_left--; if (rst_left == 0) begin e++; di = 0; gi = 0; xi = 0; lsent = 0; ndone = 0; ngdone = 0; end end
      else if (e_rc[e] >= 0 && cyc + 1 == e_rc[e]) begin rst_left = e_rl[e]; $fdisplay(lg, "reset %0d %0d", cyc + 1, e_rl[e]); end
      else if (e == nE - 1) begin
        all = di == e_nd[e] && ndone == e_nd[e] && xi == e_nx[e] && ((GVU == 0) || (gi == e_ng[e] && ngdone == e_ng[e])) && !dm_busy && !gv_busy && int'(ig_level) == 0;
        idle = all ? idle + 1 : 0;
        if (idle >= 8) fin = 1;
      end
      if (cyc >= maxcyc) begin $fdisplay(lg, "timeout %0d", cyc); fin = 1; end
      decide_drive();
    end
  end
  initial begin
    if (!$value$plusargs("stim=%s", stimfile) || !$value$plusargs("out=%s", outfile)) begin $display("+stim and +out are required"); $finish; end
    load();
    cfg_prw = 2'(o_prw); cfg_pdm = 2'(o_pdm); cfg_pgc = 2'(o_pgc); cfg_pgi = 2'(o_pgi); cfg_pw = IGW'(o_lkpw); gcfg_vl = GVW'(o_vl);
    lg = $fopen(outfile, "w");
    wait (fin);
    @(negedge clk); clk_en = 0;                              // after the last edge has taken effect; the clock stops for the memory read-out
    for (int a = 0; a < NWORDS; a++) begin bd_addr = L0AWD'(a); #0.001; $fdisplay(lg, "M %0d %h", a, bd_rdata); end
    for (int i = 0; i < 18; i++) $fdisplay(lg, "PROTO %0d %0d %0d", i, pm_cnt[i*32 +: 32], pm_viol[i*16 +: 16]);
    $fdisplay(lg, "end %0d", cyc);
    $fclose(lg);
    $display("tb_proto: %0d cycles, log %s", cyc, outfile);
    $finish;
  end
endmodule
