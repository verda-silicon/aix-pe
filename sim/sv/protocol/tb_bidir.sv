// tb_bidir: protocol-level driver of rtl/matrix_subsystem_top.sv with both DMA directions and the behavioural L1 model, in SystemVerilog
// (PE-1.3, docs/25, docs/18). The same stimulus file, the same driver rules and the same transaction log as sim/cpp/bidir_sim.cpp (the rules
// and the log format are described there). The two logs must be identical byte for byte. Nothing is random: every decision is in the
// stimulus file or in the explicit state of the L1 model.
// Build with the parameters of the hardware point (-G, as for the top) and -DPE_SIM_PROBES -DPE_PROTOCOL_MONITORS -DPE_L1_MODEL.
module tb_bidir;
  timeunit 1ns; timeprecision 1ps;
  parameter R = 8, C = 8, KMAX = 16, RW = 4, CW = 4, KW = 5, NC = 2, F = 4, FW = 3, TW = 10, NP = 1, BW = 0, PF = 1, BWR = 1, TOPO = 0, DENSE = 0;
  parameter L0NB = 4, L0WB = 8, L0DEPTH = 64, L0RLAT = 1, L0TP = 1, L0MAP = 0, L0RB = 6, L0ARB = 0, L0ACC = 1, L0FIX = 0, L0MASKG = 1, L0RDW = 0, NCB = 1, CARB = 0, DMA = 0, GVU = 0;
  parameter L0RARB = 0, L0RBND = 8, INGQ = 0, INGNI = 16, INGORG = 0, L0WBND = 0, L0WARB = 0, L0WFIX = 0;
  parameter L0RX = 0, L0RPOL = 0, DMAO = 0, DOISS = 0, DONL = 4, DORW = 16, DOEGQ = 0, DONO = 4, DMADQ = 2, DODQ = 2, DOCQ = 4;
  // PE-1.4: with L1 = 1 the L1 memory subsystem (RTL) is on the two links in the place of the behavioural model; of the L line only the widths and the outstanding limits apply
  parameter L1 = 0, L1NB = 8, L1DEPTH = 512, L1MASKG = 1, L1TP = 1, L1RLAT = 1, L1NP = 1, L1NLR = 4, L1NLW = 4, L1RQ = 4, L1WQ = 4, L1RB = 16, L1WF = 16, L1POL = 1, L1BND = 16;
  localparam LD = (KMAX > C) ? KMAX : C, BWE = (BW == 0) ? LD : BW, BUSB = BWE * 2;
  localparam L0NL = (BUSB / L0WB < 1 ? 1 : BUSB / L0WB) + ((L0FIX != 0) ? 0 : 1), L0AWD = $clog2(L0NB * L0DEPTH), L0NWL = (C*4 + L0WB - 1) / L0WB;
  localparam L0NWC = 2 + ((DMA != 0) ? 1 : 0) + ((GVU != 0) ? 1 : 0), L0NWX = L0NWC * L0NWL, L0MKW = L0WB / L0MASKG, BGX = (L0NWC - 1) * L0NWL, NWORDS = L0NB * L0DEPTH;
  localparam DCW = $clog2(L0NWL + 1), IGW = $clog2(INGNI + 1), IGC = (INGQ > 0) ? $clog2(INGQ + 1) : 1, GVW = $clog2(((L0NL > L0NWL) ? L0NL : L0NWL) + 1), L0TGW = (L0RB > 1) ? $clog2(L0RB) : 1;
  localparam L0NWW = $clog2(L0NL + 1), L0SHW = (L0WB > 1) ? $clog2(L0WB) : 1, L0NBW = $clog2(BUSB + 1), DOLB = $clog2(L0WB + 1), DOOW = $clog2(DONO + 1), DOSC = $clog2(DORW + 1);
  localparam SWW = (KMAX / ((BWE < KMAX) ? BWE : KMAX) > 1) ? $clog2(KMAX / ((BWE < KMAX) ? BWE : KMAX)) : 1, PWW = $clog2(PF + 1), MW = 4 + KW + SWW + (KW + 1) + PWW + 3;
  localparam L0NCL = NP + ((GVU != 0) ? 1 : 0) + ((DMAO != 0) ? 1 : 0);
  localparam NE = 8, ND = 256, NX = 1024, NG = 256, NPRE = 8192;
  logic clk = 0, rst_n = 0; bit clk_en = 1; always #1 if (clk_en) clk = ~clk;
  logic dt_valid = 0; logic [L0AWD-1:0] dt_base = 0; logic [15:0] dt_words = 0; logic [3:0] dt_glg = 0; logic [7:0] dt_g0 = 0; wire dt_ready;
  wire [IGW-1:0] ig_take; wire [IGC-1:0] ig_free, ig_level;
  logic gt_valid = 0; logic [3:0] gt_op = 0; logic [3*L0AWD-1:0] gt_base = 0; logic [15:0] gt_words = 0; logic [11:0] gt_glg = 0; logic [23:0] gt_g0 = 0; logic gt_crit = 0; wire gt_ready;
  logic [L0NWL-1:0] bg_valid = 0; logic [L0NWL*L0AWD-1:0] bg_addr = 0; logic [L0NWL*L0WB*8-1:0] bg_data = 0; logic [L0NWL*L0MKW-1:0] bg_mask = 0;
  logic [1:0] cfg_prw = 0, cfg_pdm = 1, cfg_pgc = 2, cfg_pgi = 2, cfg_rpm = 0, cfg_rpgc = 1, cfg_rpgi = 3, cfg_rpd = 2, cfg_epoch = 0; logic [IGW-1:0] cfg_pw = 1; logic [GVW-1:0] gcfg_vl = 1;
  logic ot_valid = 0; logic [L0AWD-1:0] ot_base = 0; logic [15:0] ot_words = 0; logic [DOLB-1:0] ot_last = 0; logic [3:0] ot_glg = 0; logic [7:0] ot_g0 = 0; logic [31:0] ot_l1 = 0; logic [7:0] ot_id = 0; wire ot_ready, ot_err;
  logic [NP-1:0] d_valid = 0; logic [NP*L0NWW-1:0] d_nw = 0; logic [NP*L0NL*L0AWD-1:0] d_addr = 0; logic [NP*L0NBW-1:0] d_nbytes = 0; wire [NP-1:0] d_ready;
  logic l1_rq_valid = 0; logic [31:0] l1_rq_addr = 0; logic [15:0] l1_rq_words = 0; wire l1_rq_ready;
  logic [7:0] l1_rlat = 1, l1_wlat = 1, l1_klat = 1, l1_clat = 1, l1_rmax = 4, l1_wmax = 4, l1_ithr = 0, l1_ethr = 0; logic [IGW-1:0] l1_iw = 1; logic [DOOW-1:0] l1_ew = 1; logic [3:0] l1_cw = 4, l1_sw = 4;
  logic l1_shared = 0, l1_credit = 0, l1_flush = 1; logic [15:0] l1_wfifo = 64, l1_cred = 0, l1_ion = 0, l1_iper = 0, l1_eon = 0, l1_eper = 0; logic [31:0] l1_iseed = 1, l1_eseed = 1, l1_estall_at = 0, l1_estall_len = 0;
  logic l1_bd_we = 0; logic [31:0] l1_bd_addr = 0; logic [L0WB*8-1:0] l1_bd_wdata = 0; wire [7:0] l1_bd_rdata;
  wire [DCW-1:0] ds_take, dq_count; wire dm_done, dm_busy, gv_done, gv_busy, od_done, osr_valid, do_busy, do_kerr, do_drop, oh_valid, l1_oh_ready, l1_k_valid;
  wire [7:0] od_id, osr_id, oh_id, l1_k_id; wire [1:0] l1_k_epoch; wire [DOOW-1:0] l1_eg_take; wire [DONO*L0WB*8-1:0] eg_data; wire [DOSC-1:0] do_occ, do_resv;
  wire [DONL-1:0] oq_valid, oq_grant; wire [DONL*L0AWD-1:0] oq_addr; wire [3:0] l1_cm_count; wire [4*32-1:0] l1_cm_addr; wire [4*8-1:0] l1_cm_bytes;
  wire [L0NWX-1:0] wr_valid, wr_ready; wire [L0NWX*L0AWD-1:0] wr_addr; wire [L0NWX*L0WB*8-1:0] wr_data; wire [L0NWX*L0MKW-1:0] wr_mask;
  wire [L0NL-1:0] gq_valid, gq_grant, gs_valid; wire [L0NL*L0AWD-1:0] gq_addr; wire [L0NL*L0WB*8-1:0] gs_data;
  wire [NP*L0NL-1:0] rq_valid, rq_grant; wire [NP*L0NL*L0AWD-1:0] mq_addr; wire [NP*(L0TGW+1)-1:0] rd_slots;
  wire [16*18-1:0] pm_viol; wire [32*18-1:0] pm_cnt; wire [16*6-1:0] pm2_viol; wire [32*6-1:0] pm2_cnt; wire [16*8-1:0] pm3_viol;
  logic bd_we = 0; logic [L0AWD-1:0] bd_addr = 0; logic [L0WB*8-1:0] bd_wdata = 0; wire [L0WB*8-1:0] bd_rdata;
  matrix_subsystem_top #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .CW(CW), .KW(KW), .NC(NC), .F(F), .FW(FW), .TW(TW), .NP(NP), .BW(BW), .PF(PF), .BWR(BWR), .TOPO(TOPO), .DENSE(DENSE), .L0NB(L0NB), .L0WB(L0WB), .L0DEPTH(L0DEPTH),
    .L0RLAT(L0RLAT), .L0TP(L0TP), .L0MAP(L0MAP), .L0RB(L0RB), .L0ARB(L0ARB), .L0ACC(L0ACC), .L0FIX(L0FIX), .L0MASKG(L0MASKG), .L0RDW(L0RDW), .NCB(NCB), .CARB(CARB), .DMA(DMA), .GVU(GVU), .L0RARB(L0RARB), .L0RBND(L0RBND),
    .INGQ(INGQ), .INGNI(INGNI), .INGORG(INGORG), .L0WBND(L0WBND), .L0WARB(L0WARB), .L0WFIX(L0WFIX),
    .L0RX(L0RX), .L0RPOL(L0RPOL), .DMAO(DMAO), .DOISS(DOISS), .DONL(DONL), .DORW(DORW), .DOEGQ(DOEGQ), .DONO(DONO), .DMADQ(DMADQ), .DODQ(DODQ), .DOCQ(DOCQ),
    .L1(L1), .L1NB(L1NB), .L1DEPTH(L1DEPTH), .L1MASKG(L1MASKG), .L1TP(L1TP), .L1RLAT(L1RLAT), .L1NP(L1NP), .L1NLR(L1NLR), .L1NLW(L1NLW), .L1RQ(L1RQ), .L1WQ(L1WQ), .L1RB(L1RB), .L1WF(L1WF), .L1POL(L1POL), .L1BND(L1BND)) dut (.clk(clk), .rst_n(rst_n),
    .d_valid(d_valid), .d_nw(d_nw), .d_addr(d_addr), .d_shift('0), .d_nbytes(d_nbytes), .d_meta('0), .d_ready(d_ready), .mode_req(1'b0), .start(2'b0), .shared_b1(1'b0), .m0('0), .m1('0), .k0('0), .k1('0), .n0('0), .n1('0), .a_ctx(2'b0), .b_ctx(2'b0), .tag0('0), .tag1('0), .stall(2'b0),
    .wd_valid(2'b0), .wd_base('0), .wd_stride('0), .wd_nbytes('0), .cfg_bf(2'b0), .cfg_resglg(4'($clog2(L0NB))), .cfg_resg0(8'd0), .cfg_prw(cfg_prw), .cfg_pdm(cfg_pdm), .cfg_pgc(cfg_pgc), .cfg_pgi(cfg_pgi), .cfg_wurg((FW+1)'((F + 1) / 2)),
    .dt_valid(dt_valid), .dt_base(dt_base), .dt_words(dt_words), .dt_glg(dt_glg), .dt_g0(dt_g0), .dt_ready(dt_ready), .ds_count('0), .ds_data('0), .ds_take(ds_take),
    .ig_count('0), .ig_data('0), .cfg_pw(cfg_pw), .cfg_dmalanes(DCW'(L0NWL)), .ig_take(ig_take), .ig_free(ig_free), .ig_level(ig_level), .dm_done(dm_done), .dm_busy(dm_busy), .dq_count(dq_count),
    .cfg_rpm(cfg_rpm), .cfg_rpgc(cfg_rpgc), .cfg_rpgi(cfg_rpgi), .cfg_rpd(cfg_rpd), .cfg_epoch(cfg_epoch), .ot_valid(ot_valid), .ot_base(ot_base), .ot_words(ot_words), .ot_last(ot_last), .ot_glg(ot_glg), .ot_g0(ot_g0), .ot_l1(ot_l1), .ot_id(ot_id),
    .ot_ready(ot_ready), .ot_err(ot_err), .oh_valid(oh_valid), .oh_ready(1'b0), .oh_id(oh_id), .eg_data(eg_data), .eg_take('0), .ok_valid(1'b0), .ok_id('0), .ok_epoch('0), .od_done(od_done), .od_id(od_id), .osr_valid(osr_valid), .osr_id(osr_id),
    .do_busy(do_busy), .do_occ(do_occ), .do_resv(do_resv), .do_drop(do_drop), .do_kerr(do_kerr), .oq_valid(oq_valid), .oq_grant(oq_grant), .oq_addr(oq_addr),
    .gt_valid(gt_valid), .gt_op(gt_op), .gt_base(gt_base), .gt_words(gt_words), .gt_glg(gt_glg), .gt_g0(gt_g0), .gt_crit(gt_crit), .gcfg_vl(gcfg_vl), .gcfg_gap(8'd0), .gt_ready(gt_ready), .gv_done(gv_done), .gv_busy(gv_busy),
    .bg_valid(bg_valid), .bg_addr(bg_addr), .bg_data(bg_data), .bg_mask(bg_mask), .rq_valid(rq_valid), .rq_grant(rq_grant), .mq_addr(mq_addr), .rd_slots(rd_slots),
    .wr_valid(wr_valid), .wr_ready(wr_ready), .wr_addr(wr_addr), .wr_data(wr_data), .wr_mask(wr_mask), .gq_valid(gq_valid), .gq_grant(gq_grant), .gs_valid(gs_valid), .gq_addr(gq_addr), .gs_data(gs_data),
    .pm_viol(pm_viol), .pm_cnt(pm_cnt), .pm2_viol(pm2_viol), .pm2_cnt(pm2_cnt), .pm3_viol(pm3_viol),
    .l1q_valid(1'b0), .l1q_addr('0), .l1q_words('0), .l1q_last('0), .cfg_l1iw({L1NP{l1_iw}}), .cfg_l1ew({L1NP{l1_ew}}), .cfg_l1rmax({L1NP{l1_rmax}}), .cfg_l1wmax({L1NP{l1_wmax}}), .cfg_l1pri('0),
    .xs_rq_valid('0), .xs_rq_addr('0), .xs_rq_words('0), .xs_rq_last('0), .xs_ig_take('0), .xs_wq_valid('0), .xs_wq_addr('0), .xs_wq_words('0), .xs_wq_last('0), .xs_wq_id('0), .xs_wq_epoch('0), .xs_eg_count('0), .xs_eg_data('0),
    .l1s_en(1'b0), .l1s_rlen('0), .l1s_wlen('0), .l1s_gap('0), .l1s_base('0), .l1s_span('0), .l1s_w('0),
    .l1_on(1'b1), .l1_rlat(l1_rlat), .l1_wlat(l1_wlat), .l1_klat(l1_klat), .l1_clat(l1_clat), .l1_iw(l1_iw), .l1_ew(l1_ew), .l1_cw(l1_cw), .l1_shared(l1_shared), .l1_sw(l1_sw), .l1_rmax(l1_rmax), .l1_wmax(l1_wmax), .l1_wfifo(l1_wfifo),
    .l1_credit(l1_credit), .l1_cred(l1_cred), .l1_ion(l1_ion), .l1_iper(l1_iper), .l1_ithr(l1_ithr), .l1_iseed(l1_iseed), .l1_eon(l1_eon), .l1_eper(l1_eper), .l1_ethr(l1_ethr), .l1_eseed(l1_eseed),
    .l1_estall_at(l1_estall_at), .l1_estall_len(l1_estall_len), .l1_flush(l1_flush), .l1_rq_valid(l1_rq_valid), .l1_rq_ready(l1_rq_ready), .l1_rq_addr(l1_rq_addr), .l1_rq_words(l1_rq_words), .l1_rq_last('0),
    .l1_bd_we(l1_bd_we), .l1_bd_addr(l1_bd_addr), .l1_bd_wdata(l1_bd_wdata), .l1_bd_rdata(l1_bd_rdata), .l1_eg_take(l1_eg_take), .l1_oh_ready(l1_oh_ready), .l1_k_valid(l1_k_valid), .l1_k_id(l1_k_id), .l1_k_epoch(l1_k_epoch),
    .l1_cm_count(l1_cm_count), .l1_cm_addr(l1_cm_addr), .l1_cm_bytes(l1_cm_bytes),
    .bd_we(bd_we), .bd_addr(bd_addr), .bd_wdata(bd_wdata), .bd_rdata(bd_rdata));
  // ---------------------------------------------------------------- stimulus
  int nE = 0, e_nd [NE], e_no [NE], e_nx [NE], e_ng [NE], e_rc [NE], e_rl [NE], b_start [NE], b_count [NE], b_nw [NE], b_gap [NE], b_base [NE], b_span [NE], b_stride [NE];
  int d_nb [NE][ND], d_base [NE][ND], d_words [NE][ND], d_glg [NE][ND], d_g0 [NE][ND], d_l1 [NE][ND];
  int q_nb [NE][ND], q_base [NE][ND], q_words [NE][ND], q_last [NE][ND], q_glg [NE][ND], q_g0 [NE][ND], q_l1 [NE][ND], q_id [NE][ND], q_dep [NE][ND];
  int x_nb [NE][NX], x_addr [NE][NX]; logic [L0WB*8-1:0] x_w [NE][NX];
  int g_nb [NE][NG], g_op [NE][NG], g_s0 [NE][NG], g_s1 [NE][NG], g_d [NE][NG], g_words [NE][NG], g_crit [NE][NG], g_dep [NE][NG];
  int npm = 0, nps = 0, pm_a [NPRE], ps_a [NPRE]; logic [L0WB*8-1:0] pm_w [NPRE], ps_w [NPRE];
  int cf [10] = '{4, 0, 2, 1, 3, 2, 0, 1, 3, 2}; longint lc [27]; int maxcyc = 100000;
  string stimfile, outfile; int lg;
  int e = 0, cyc = 0, di = 0, oi = 0, gi = 0, xi = 0, bk = 0, bgap = 0, ndone = 0, nodone = 0, noerr = 0, ngdone = 0, idle = 0, rst_left = 0, boot = 0, rsvmax = 0; bit fin = 0, dt_done = 0, rq_done = 0;
  task automatic load;
    int fd, code, n; string cmd; logic [L0WB*8-1:0] wv;
    fd = $fopen(stimfile, "r");
    if (fd == 0) begin $display("cannot open %s", stimfile); $finish; end
    while (!$feof(fd)) begin
      code = $fscanf(fd, "%s", cmd);
      if (code != 1) break;
      if (cmd == "C") for (int i = 0; i < 10; i++) code = $fscanf(fd, "%d", cf[i]);
      else if (cmd == "Z") code = $fscanf(fd, "%d", maxcyc);
      else if (cmd == "L") for (int i = 0; i < 27; i++) code = $fscanf(fd, "%d", lc[i]);
      else if (cmd == "M") begin code = $fscanf(fd, "%d %h", pm_a[npm], wv); pm_w[npm] = wv; npm++; end
      else if (cmd == "S") begin code = $fscanf(fd, "%d %h", ps_a[nps], wv); ps_w[nps] = wv; nps++; end
      else if (cmd == "E") begin e_nd[nE] = 0; e_no[nE] = 0; e_nx[nE] = 0; e_ng[nE] = 0; e_rc[nE] = -1; e_rl[nE] = 0; b_start[nE] = 0; b_count[nE] = 0; b_nw[nE] = 1; b_gap[nE] = 0; b_base[nE] = 0; b_span[nE] = 1; b_stride[nE] = 1; nE++; end
      else if (cmd == "D") begin n = e_nd[nE-1]; code = $fscanf(fd, "%d %d %d %d %d %d", d_nb[nE-1][n], d_base[nE-1][n], d_words[nE-1][n], d_glg[nE-1][n], d_g0[nE-1][n], d_l1[nE-1][n]); e_nd[nE-1]++; end
      else if (cmd == "O") begin n = e_no[nE-1]; code = $fscanf(fd, "%d %d %d %d %d %d %d %d %d", q_nb[nE-1][n], q_base[nE-1][n], q_words[nE-1][n], q_last[nE-1][n], q_glg[nE-1][n], q_g0[nE-1][n], q_l1[nE-1][n], q_id[nE-1][n], q_dep[nE-1][n]); e_no[nE-1]++; end
      else if (cmd == "X") begin n = e_nx[nE-1]; code = $fscanf(fd, "%d %d %h", x_nb[nE-1][n], x_addr[nE-1][n], wv); x_w[nE-1][n] = wv; e_nx[nE-1]++; end
      else if (cmd == "G") begin n = e_ng[nE-1]; code = $fscanf(fd, "%d %d %d %d %d %d %d %d", g_nb[nE-1][n], g_op[nE-1][n], g_s0[nE-1][n], g_s1[nE-1][n], g_d[nE-1][n], g_words[nE-1][n], g_crit[nE-1][n], g_dep[nE-1][n]); e_ng[nE-1]++; end
      else if (cmd == "B") code = $fscanf(fd, "%d %d %d %d %d %d %d", b_start[nE-1], b_count[nE-1], b_nw[nE-1], b_gap[nE-1], b_base[nE-1], b_span[nE-1], b_stride[nE-1]);
      else if (cmd == "R") code = $fscanf(fd, "%d %d", e_rc[nE-1], e_rl[nE-1]);
    end
    $fclose(fd);
  endtask
  // the inputs of cycle cyc + 1, by the driver rules
  task automatic decide_drive;
    automatic int c1 = cyc + 1; automatic bit dnow;
    cfg_epoch <= 2'(e);
    if (rst_left > 0) begin rst_n <= 1'b0; dt_valid <= 1'b0; l1_rq_valid <= 1'b0; ot_valid <= 1'b0; gt_valid <= 1'b0; bg_valid <= '0; d_valid <= '0; return; end
    rst_n <= 1'b1;
    dnow = (DMA != 0) && di < e_nd[e] && c1 >= d_nb[e][di];
    dt_valid <= dnow && !dt_done; l1_rq_valid <= dnow && !rq_done;
    if (dnow) begin dt_base <= L0AWD'(d_base[e][di]); dt_words <= 16'(d_words[e][di]); dt_glg <= 4'(d_glg[e][di]); dt_g0 <= 8'(d_g0[e][di]); l1_rq_addr <= 32'(d_l1[e][di]); l1_rq_words <= 16'(d_words[e][di]); end
    if (DMAO != 0 && oi < e_no[e] && c1 >= q_nb[e][oi] && ndone > q_dep[e][oi]) begin
      ot_valid <= 1'b1; ot_base <= L0AWD'(q_base[e][oi]); ot_words <= 16'(q_words[e][oi]); ot_last <= DOLB'(q_last[e][oi]); ot_glg <= 4'(q_glg[e][oi]); ot_g0 <= 8'(q_g0[e][oi]); ot_l1 <= 32'(q_l1[e][oi]); ot_id <= 8'(q_id[e][oi]);
    end else ot_valid <= 1'b0;
    if (GVU != 0 && gi < e_ng[e] && c1 >= g_nb[e][gi] && ndone > g_dep[e][gi]) begin
      gt_valid <= 1'b1; gt_op <= 4'(g_op[e][gi]); gt_words <= 16'(g_words[e][gi]); gt_crit <= 1'(g_crit[e][gi]); gt_base <= {L0AWD'(g_d[e][gi]), L0AWD'(g_s1[e][gi]), L0AWD'(g_s0[e][gi])};
      gt_glg <= {3{4'($clog2(L0NB))}}; gt_g0 <= '0;
    end else gt_valid <= 1'b0;
    if (xi < e_nx[e] && c1 >= x_nb[e][xi]) begin bg_valid[0] <= 1'b1; bg_addr[L0AWD-1:0] <= L0AWD'(x_addr[e][xi]); bg_data[L0WB*8-1:0] <= x_w[e][xi]; bg_mask[L0MKW-1:0] <= '1; end else bg_valid[0] <= 1'b0;
    if (bk < b_count[e] && c1 >= b_start[e] && bgap == 0) begin
      d_valid[0] <= 1'b1; d_nw[L0NWW-1:0] <= L0NWW'(b_nw[e]); d_nbytes[L0NBW-1:0] <= L0NBW'(b_nw[e] * L0WB);
      for (int j = 0; j < L0NL; j++) d_addr[j*L0AWD +: L0AWD] <= L0AWD'(b_base[e] + ((bk * b_stride[e] + j) % b_span[e]));
    end else d_valid[0] <= 1'b0;
  endtask
  always @(posedge clk) begin
    boot++;
    if (boot <= npm) begin bd_we <= 1'b1; bd_addr <= L0AWD'(pm_a[boot-1]); bd_wdata <= pm_w[boot-1]; end
    else if (boot <= npm + nps) begin bd_we <= 1'b0; l1_bd_we <= 1'b1; l1_bd_addr <= 32'(ps_a[boot-1-npm]); l1_bd_wdata <= ps_w[boot-1-npm]; end
    else if (boot <= npm + nps + 4) begin bd_we <= 1'b0; l1_bd_we <= 1'b0; end
    else if (boot == npm + nps + 5) rst_n <= 1'b1;         // the reset is released after this edge; nothing is offered yet
    else if (boot == npm + nps + 6) decide_drive();          // the inputs of cycle 1
    else if (!fin) begin
      automatic bit all;
      cyc++;
      if (rst_n) begin
        if (dt_valid && dt_ready) begin $fdisplay(lg, "dacc %0d %0d", cyc, di); dt_done = 1; end
        if (l1_rq_valid && l1_rq_ready) begin $fdisplay(lg, "racc %0d %0d", cyc, di); rq_done = 1; end
        if (dt_done && rq_done) begin di++; dt_done = 0; rq_done = 0; end
        if (int'(ig_take) > 0) $fdisplay(lg, "ltake %0d %0d", cyc, ig_take);
        if (int'(ds_take) > 0) $fdisplay(lg, "dtake %0d %0d", cyc, ds_take);
        for (int x = 0; x < L0NWX; x++) if (wr_valid[x] && wr_ready[x]) $fdisplay(lg, "wr %0d %0d %0d %h %0h", cyc, x / L0NWL, wr_addr[x*L0AWD +: L0AWD], wr_data[x*L0WB*8 +: L0WB*8], wr_mask[x*L0MKW +: L0MKW]);
        if (bg_valid[0] && wr_ready[BGX]) xi++;
        if (dm_done) begin $fdisplay(lg, "ddone %0d", cyc); ndone++; end
        if (ot_valid && ot_ready) begin $fdisplay(lg, "%s %0d %0d", ot_err ? "oerr" : "oacc", cyc, oi); if (ot_err) noerr++; oi++; end
        if (oh_valid && l1_oh_ready) $fdisplay(lg, "ohdr %0d %0d", cyc, oh_id);
        for (int l = 0; l < DONL; l++) if (oq_valid[l] && oq_grant[l]) $fdisplay(lg, "ord %0d %0d %0d", cyc, l, oq_addr[l*L0AWD +: L0AWD]);
        for (int x = 0; x < int'(l1_eg_take); x++) $fdisplay(lg, "ew %0d %h", cyc, eg_data[x*L0WB*8 +: L0WB*8]);
        if (l1_k_valid) $fdisplay(lg, "kack %0d %0d %0d", cyc, l1_k_id, l1_k_epoch);
        if (od_done) begin $fdisplay(lg, "odone %0d %0d", cyc, od_id); nodone++; end
        if (osr_valid) $fdisplay(lg, "osr %0d %0d", cyc, osr_id);
        if (do_kerr) $fdisplay(lg, "kign %0d", cyc);
        if (do_drop) $fdisplay(lg, "drop %0d", cyc);
        if (int'(do_occ) + int'(do_resv) > rsvmax) rsvmax = int'(do_occ) + int'(do_resv);
        for (int l = 0; l < L0NL; l++) if (rq_valid[l] && rq_grant[l]) $fdisplay(lg, "brd %0d %0d %0d", cyc, l, mq_addr[l*L0AWD +: L0AWD]);
        if (d_valid[0] && d_ready[0]) begin $fdisplay(lg, "bacc %0d %0d", cyc, bk); bk++; bgap = b_gap[e]; end else if (bgap > 0) bgap--;
        if (gt_valid && gt_ready) begin $fdisplay(lg, "gacc %0d %0d", cyc, gi); gi++; end
        for (int l = 0; l < L0NL; l++) if (gq_valid[l] && gq_grant[l]) $fdisplay(lg, "rd %0d %0d", cyc, gq_addr[l*L0AWD +: L0AWD]);
        for (int l = 0; l < L0NL; l++) if (gs_valid[l]) $fdisplay(lg, "rdata %0d %0d %h", cyc, l, gs_data[l*L0WB*8 +: L0WB*8]);
        if (gv_done) begin $fdisplay(lg, "gdone %0d", cyc); ngdone++; end
      end
      for (int x = 0; x < int'(l1_cm_count); x++) $fdisplay(lg, "cm %0d %0d %0d", cyc, l1_cm_addr[x*32 +: 32], l1_cm_bytes[x*8 +: 8]);
      if (rst_left > 0) begin rst_left--; if (rst_left == 0) begin e++; di = 0; oi = 0; gi = 0; xi = 0; bk = 0; bgap = 0; ndone = 0; nodone = 0; noerr = 0; ngdone = 0; dt_done = 0; rq_done = 0; end end
      else if (e_rc[e] >= 0 && cyc + 1 == e_rc[e]) begin rst_left = e_rl[e]; $fdisplay(lg, "reset %0d %0d", cyc + 1, e_rl[e]); end
      else if (e == nE - 1) begin
        all = di == e_nd[e] && ndone == e_nd[e] && xi == e_nx[e] && ((GVU == 0) || (gi == e_ng[e] && ngdone == e_ng[e])) && !dm_busy && !gv_busy && int'(ig_level) == 0 &&
              oi == e_no[e] && nodone + noerr == e_no[e] && !do_busy && bk == b_count[e] && int'(rd_slots) == 0;
        idle = all ? idle + 1 : 0;
        if (idle >= int'(lc[26])) fin = 1;
      end
      if (cyc >= maxcyc) begin $fdisplay(lg, "timeout %0d", cyc); fin = 1; end
      decide_drive();
    end
  end
  initial begin
    if (!$value$plusargs("stim=%s", stimfile) || !$value$plusargs("out=%s", outfile)) begin $display("+stim and +out are required"); $finish; end
    load();
    cfg_pw = IGW'(cf[0]); cfg_prw = 2'(cf[1]); cfg_pdm = 2'(cf[2]); cfg_pgc = 2'(cf[3]); cfg_pgi = 2'(cf[4]); gcfg_vl = GVW'(cf[5]); cfg_rpm = 2'(cf[6]); cfg_rpgc = 2'(cf[7]); cfg_rpgi = 2'(cf[8]); cfg_rpd = 2'(cf[9]);
    l1_rlat = 8'(lc[0]); l1_wlat = 8'(lc[1]); l1_klat = 8'(lc[2]); l1_clat = 8'(lc[3]); l1_iw = IGW'(lc[4]); l1_ew = DOOW'(lc[5]); l1_cw = 4'(lc[6]); l1_shared = 1'(lc[7]); l1_sw = 4'(lc[8]); l1_rmax = 8'(lc[9]); l1_wmax = 8'(lc[10]);
    l1_wfifo = 16'(lc[11]); l1_credit = 1'(lc[12]); l1_cred = 16'(lc[13]); l1_ion = 16'(lc[14]); l1_iper = 16'(lc[15]); l1_ithr = 8'(lc[16]); l1_iseed = 32'(lc[17]); l1_eon = 16'(lc[18]); l1_eper = 16'(lc[19]); l1_ethr = 8'(lc[20]);
    l1_eseed = 32'(lc[21]); l1_estall_at = 32'(lc[22]); l1_estall_len = 32'(lc[23]); l1_flush = 1'(lc[24]);
    lg = $fopen(outfile, "w");
    wait (fin);
    @(negedge clk); clk_en = 0;                              // after the last edge has taken effect; the clock stops for the memory read-out
    for (int a = 0; a < NWORDS; a++) begin bd_addr = L0AWD'(a); #0.001; $fdisplay(lg, "M %0d %h", a, bd_rdata); end
    for (int a = 0; a < int'(lc[25]); a++) begin l1_bd_addr = 32'(a); #0.001; if (l1_bd_rdata != 8'd0) $fdisplay(lg, "L %0d %h", a, l1_bd_rdata); end
    $fdisplay(lg, "RSV %0d", rsvmax);
    for (int i = 0; i < 18; i++) $fdisplay(lg, "PROTO %0d %0d %0d", i, pm_cnt[i*32 +: 32], pm_viol[i*16 +: 16]);
    for (int i = 0; i < 6; i++) $fdisplay(lg, "PROTO2 %0d %0d %0d", i, pm2_cnt[i*32 +: 32], pm2_viol[i*16 +: 16]);
    if (L1 != 0) for (int i = 0; i < 8; i++) $fdisplay(lg, "PROTO3 %0d 0 %0d", i, pm3_viol[i*16 +: 16]);      // PE-1.4: the L1 link monitor (docs/31)
    $fdisplay(lg, "end %0d", cyc);
    $fclose(lg);
    $display("tb_bidir: %0d cycles, log %s", cyc, outfile);
    $finish;
  end
endmodule
