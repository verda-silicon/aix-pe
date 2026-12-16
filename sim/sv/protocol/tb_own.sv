// tb_own: protocol-level driver of rtl/matrix_subsystem_top.sv with VALIDATED CONFIGURATION and REGION OWNERSHIP (PE-1.5 stage d, docs/60), in SystemVerilog.
// It is sim/sv/protocol/tb_v3.sv (unchanged; the bench of the closure) with the stimulus and the log extended. The same stimulus file, the same driver rules and
// the same transaction log as sim/cpp/own_proto_sim.cpp (the rules and the log format are described there). The two logs must be identical byte for byte.
// Build with the parameters of the hardware point (-G, as for the top) and -DPE_SIM_PROBES -DPE_PROTOCOL_MONITORS -DPE_L1_MODEL.
module tb_own;
  timeunit 1ns; timeprecision 1ps;
  parameter R = 8, C = 8, KMAX = 16, RW = 4, CW = 4, KW = 5, NC = 2, F = 4, FW = 3, TW = 10, NP = 1, BW = 0, PF = 1, BWR = 1, TOPO = 0, DENSE = 0;
  parameter L0NB = 4, L0WB = 8, L0DEPTH = 64, L0RLAT = 1, L0TP = 1, L0MAP = 0, L0RB = 6, L0ARB = 0, L0ACC = 1, L0FIX = 0, L0MASKG = 1, L0RDW = 0, NCB = 1, CARB = 0, DMA = 0, GVU = 0;
  parameter L0RARB = 0, L0RBND = 8, INGQ = 0, INGNI = 16, INGORG = 0, L0WBND = 0, L0WARB = 0, L0WFIX = 0;
  parameter L0RX = 0, L0RPOL = 0, DMAO = 0, DOISS = 0, DONL = 4, DORW = 16, DOEGQ = 0, DONO = 4, DMADQ = 2, DODQ = 2, DOCQ = 4;
  // PE-1.4: with L1 = 1 the L1 memory subsystem (RTL) is on the two links in the place of the behavioural model; of the L line only the widths and the outstanding limits apply
  parameter L1 = 0, L1NB = 8, L1DEPTH = 512, L1MASKG = 1, L1TP = 1, L1RLAT = 1, L1NP = 1, L1NLR = 4, L1NLW = 4, L1RQ = 4, L1WQ = 4, L1RB = 16, L1WF = 16, L1POL = 1, L1BND = 16;
  parameter L1CV = 2, DMAC = 1, DIDQ = 4, DIOQ = 2, L1ORG = 0;      // PE-1.4 closure: this bench is for the closed path only
  parameter L1CFGV = 1, L1OWN = 1, L1OWNR = 8, L1OWNGW = 4, DOBYP = 0, L1OWNPR = 0, L1OWNRC = 0, L1OWNRB = 0;      // PE-1.5d
  localparam OWRW = (L1OWNR > 1) ? $clog2(L1OWNR) : 1, OWTK = OWRW + L1OWNGW, OWPW = (L1NP > 1) ? $clog2(L1NP) : 1;
  localparam LD = (KMAX > C) ? KMAX : C, BWE = (BW == 0) ? LD : BW, BUSB = BWE * 2;
  localparam L0NL = (BUSB / L0WB < 1 ? 1 : BUSB / L0WB) + ((L0FIX != 0) ? 0 : 1), L0AWD = $clog2(L0NB * L0DEPTH), L0NWL = (C*4 + L0WB - 1) / L0WB;
  localparam L0NWC = 2 + ((DMA != 0) ? 1 : 0) + ((GVU != 0) ? 1 : 0), L0NWX = L0NWC * L0NWL, L0MKW = L0WB / L0MASKG, BGX = (L0NWC - 1) * L0NWL, NWORDS = L0NB * L0DEPTH;
  localparam DCW = $clog2(L0NWL + 1), IGW = $clog2(INGNI + 1), IGC = (INGQ > 0) ? $clog2(INGQ + 1) : 1, GVW = $clog2(((L0NL > L0NWL) ? L0NL : L0NWL) + 1), L0TGW = (L0RB > 1) ? $clog2(L0RB) : 1;
  localparam L0NWW = $clog2(L0NL + 1), L0SHW = (L0WB > 1) ? $clog2(L0WB) : 1, L0NBW = $clog2(BUSB + 1), DOLB = $clog2(L0WB + 1), DOOW = $clog2(DONO + 1), DOSC = $clog2(DORW + 1);
  localparam SWW = (KMAX / ((BWE < KMAX) ? BWE : KMAX) > 1) ? $clog2(KMAX / ((BWE < KMAX) ? BWE : KMAX)) : 1, PWW = $clog2(PF + 1), MW = 4 + KW + SWW + (KW + 1) + PWW + 3;
  localparam L0NCL = NP + ((GVU != 0) ? 1 : 0) + ((DMAO != 0) ? 1 : 0);
  localparam L1AW1 = ((L1NB * L1DEPTH > 1) ? $clog2(L1NB * L1DEPTH) : 1) + 1, L1XP = (L1NP > 1) ? L1NP - 1 : 1;
  localparam ND = 1024, NR = 64, NPRE = 16384;
  logic clk = 0, rst_n = 0, l1_rst_n = 0; bit clk_en = 1; always #1 if (clk_en) clk = ~clk;
  wire [IGW-1:0] ig_take; wire [IGC-1:0] ig_free, ig_level;
  logic [1:0] cfg_prw = 0, cfg_pdm = 1, cfg_pgc = 2, cfg_pgi = 2, cfg_rpm = 0, cfg_rpgc = 1, cfg_rpgi = 3, cfg_rpd = 2; logic [IGW-1:0] cfg_pw = 1; logic [GVW-1:0] gcfg_vl = 1;
  logic it_valid = 0; logic [L0AWD-1:0] it_base = 0; logic [15:0] it_words = 0; logic [DOLB-1:0] it_last = 0; logic [3:0] it_glg = 0; logic [7:0] it_g0 = 0; logic [31:0] it_l1 = 0; logic [7:0] it_id = 0;
  wire it_ready, it_err; wire [2:0] it_code; wire ic_valid; wire [7:0] ic_id; wire [1:0] ic_status; logic ic_ready = 1;
  logic ot_valid = 0; logic [L0AWD-1:0] ot_base = 0; logic [15:0] ot_words = 0; logic [DOLB-1:0] ot_last = 0; logic [3:0] ot_glg = 0; logic [7:0] ot_g0 = 0; logic [31:0] ot_l1 = 0; logic [7:0] ot_id = 0;
  wire ot_ready, ot_err; wire [2:0] ot_code; wire oc_valid; wire [7:0] oc_id; wire [1:0] oc_status; logic oc_ready = 1;
  logic [L1NP*L1AW1-1:0] cfg_l1wlo = 0, cfg_l1whi = 0;
  // PE-1.5d: configuration updates, tokens, port 1's requests and control channel, the region table
  logic [L1NP-1:0] cfg_l1v = 0, cfg_l1m = 0; wire [L1NP-1:0] cfg_l1ok, cfg_l1err; logic [OWTK-1:0] it_tok = 0, ot_tok = 0; logic ot_seal = 0; wire oc_sealed;
  logic [L1XP-1:0] xs_fl_req = 0, xs_rq_valid = 0, xs_wq_valid = 0, xs_rc_valid = 0; logic [L1XP*32-1:0] xs_rq_addr = 0, xs_wq_addr = 0; logic [L1XP*16-1:0] xs_rq_words = 0, xs_wq_words = 0; logic [L1XP*OWTK-1:0] xs_rq_tok = 0, xs_wq_tok = 0;
  logic [L1XP*8-1:0] xs_wq_id = 0; logic [L1XP*2-1:0] xs_wq_epoch = 0, xs_rc_op = 0; logic [L1XP*DOOW-1:0] xs_eg_count = 0; logic [L1XP*DONO*L0WB*8-1:0] xs_eg_data = 0;
  logic [L1XP*OWRW-1:0] xs_rc_ent = 0; logic [L1XP*L1AW1-1:0] xs_rc_lo = 0, xs_rc_hi = 0; logic [L1XP*OWPW-1:0] xs_rc_wr = 0; logic [L1XP*L1NP-1:0] xs_rc_rdm = 0; logic [L1XP*L1OWNGW-1:0] xs_rc_gen = 0;
  wire [L1XP-1:0] xs_rq_ready, xs_wq_ready, xs_rq_err, xs_wq_err, xs_k_valid, xs_rc_ready, xs_rc_err, xs_fl_done, xs_rc_rvalid; wire [L1XP*3-1:0] xs_rq_code, xs_wq_code; wire [L1XP*4-1:0] xs_rq_code4, xs_wq_code4, xs_rc_code;
  wire [L1XP*IGW-1:0] xs_ig_count; wire [L1XP*INGNI*L0WB*8-1:0] xs_ig_data; wire [L1XP*DOOW-1:0] xs_eg_take; wire [L1XP*8-1:0] xs_k_id; wire [L1XP*2-1:0] xs_k_epoch, xs_epoch, xs_rc_state; wire [L1XP*L1OWNGW-1:0] xs_rc_gout;
  wire [L1OWNR*2-1:0] own_state; wire [L1OWNR*L1OWNGW-1:0] own_gen; wire [OWRW:0] own_used; wire own_ovf, og_mismatch, do_await;
  wire [L1XP*IGW-1:0] xs_ig_take = xs_ig_count;      // port 1 takes every word it is offered
  logic l1_bd_we = 0; logic [31:0] l1_bd_addr = 0; logic [L0WB*8-1:0] l1_bd_wdata = 0; wire [7:0] l1_bd_rdata;
  wire dm_done, dm_busy, od_done, osr_valid, do_busy, l1_k_valid, lk_up, lk_abort, lk_error; wire [7:0] od_id, osr_id, l1_k_id, lk_aborts; wire [1:0] l1_k_epoch; wire [L1NP-1:0] l1_open;
  wire [DONL-1:0] oq_valid, oq_grant; wire [DONL*L0AWD-1:0] oq_addr;
  wire [3:0] l1_cm_count; wire [4*32-1:0] l1_cm_addr; wire [4*8-1:0] l1_cm_bytes;
  wire [L0NWX-1:0] wr_valid, wr_ready; wire [L0NWX*L0AWD-1:0] wr_addr; wire [L0NWX*L0WB*8-1:0] wr_data; wire [L0NWX*L0MKW-1:0] wr_mask;
  wire [16*18-1:0] pm_viol; wire [32*18-1:0] pm_cnt; wire [16*6-1:0] pm2_viol; wire [32*6-1:0] pm2_cnt; wire [16*8-1:0] pm3_viol;
  logic bd_we = 0; logic [L0AWD-1:0] bd_addr = 0; logic [L0WB*8-1:0] bd_wdata = 0; wire [L0WB*8-1:0] bd_rdata;
  matrix_subsystem_top #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .CW(CW), .KW(KW), .NC(NC), .F(F), .FW(FW), .TW(TW), .NP(NP), .BW(BW), .PF(PF), .BWR(BWR), .TOPO(TOPO), .DENSE(DENSE), .L0NB(L0NB), .L0WB(L0WB), .L0DEPTH(L0DEPTH),
    .L0RLAT(L0RLAT), .L0TP(L0TP), .L0MAP(L0MAP), .L0RB(L0RB), .L0ARB(L0ARB), .L0ACC(L0ACC), .L0FIX(L0FIX), .L0MASKG(L0MASKG), .L0RDW(L0RDW), .NCB(NCB), .CARB(CARB), .DMA(DMA), .GVU(GVU), .L0RARB(L0RARB), .L0RBND(L0RBND),
    .INGQ(INGQ), .INGNI(INGNI), .INGORG(INGORG), .L0WBND(L0WBND), .L0WARB(L0WARB), .L0WFIX(L0WFIX),
    .L0RX(L0RX), .L0RPOL(L0RPOL), .DMAO(DMAO), .DOISS(DOISS), .DONL(DONL), .DORW(DORW), .DOEGQ(DOEGQ), .DONO(DONO), .DMADQ(DMADQ), .DODQ(DODQ), .DOCQ(DOCQ),
    .L1(L1), .L1NB(L1NB), .L1DEPTH(L1DEPTH), .L1MASKG(L1MASKG), .L1TP(L1TP), .L1RLAT(L1RLAT), .L1NP(L1NP), .L1NLR(L1NLR), .L1NLW(L1NLW), .L1RQ(L1RQ), .L1WQ(L1WQ), .L1RB(L1RB), .L1WF(L1WF), .L1POL(L1POL), .L1BND(L1BND),
    .L1CV(L1CV), .L1ORG(L1ORG), .DMAC(DMAC), .DIDQ(DIDQ), .DIOQ(DIOQ), .L1CFGV(L1CFGV), .L1OWN(L1OWN), .L1OWNR(L1OWNR), .L1OWNGW(L1OWNGW), .DOBYP(DOBYP), .L1OWNPR(L1OWNPR), .L1OWNRC(L1OWNRC), .L1OWNRB(L1OWNRB)) dut (.clk(clk), .rst_n(rst_n), .l1_rst_n(l1_rst_n),
    .d_valid('0), .d_nw('0), .d_addr('0), .d_shift('0), .d_nbytes('0), .d_meta('0), .mode_req(1'b0), .start(2'b0), .shared_b1(1'b0), .m0('0), .m1('0), .k0('0), .k1('0), .n0('0), .n1('0), .a_ctx(2'b0), .b_ctx(2'b0), .tag0('0), .tag1('0), .stall(2'b0),
    .wd_valid(2'b0), .wd_base('0), .wd_stride('0), .wd_nbytes('0), .cfg_bf(2'b0), .cfg_resglg(4'($clog2(L0NB))), .cfg_resg0(8'd0), .cfg_prw(cfg_prw), .cfg_pdm(cfg_pdm), .cfg_pgc(cfg_pgc), .cfg_pgi(cfg_pgi), .cfg_wurg((FW+1)'((F + 1) / 2)),
    .dt_valid(1'b0), .dt_base('0), .dt_words('0), .dt_glg('0), .dt_g0('0), .ds_count('0), .ds_data('0),
    .ig_count('0), .ig_data('0), .cfg_pw(cfg_pw), .cfg_dmalanes(DCW'(L0NWL)), .ig_take(ig_take), .ig_free(ig_free), .ig_level(ig_level), .dm_done(dm_done), .dm_busy(dm_busy),
    .cfg_rpm(cfg_rpm), .cfg_rpgc(cfg_rpgc), .cfg_rpgi(cfg_rpgi), .cfg_rpd(cfg_rpd), .cfg_epoch(2'd0), .ot_valid(ot_valid), .ot_base(ot_base), .ot_words(ot_words), .ot_last(ot_last), .ot_glg(ot_glg), .ot_g0(ot_g0), .ot_l1(ot_l1), .ot_id(ot_id),
    .ot_ready(ot_ready), .ot_err(ot_err), .ot_code(ot_code), .oh_ready(1'b0), .eg_take('0), .ok_valid(1'b0), .ok_id('0), .ok_epoch('0), .od_done(od_done), .od_id(od_id), .osr_valid(osr_valid), .osr_id(osr_id), .do_busy(do_busy), .oq_valid(oq_valid), .oq_grant(oq_grant), .oq_addr(oq_addr),
    .gt_valid(1'b0), .gt_op('0), .gt_base('0), .gt_words('0), .gt_glg('0), .gt_g0('0), .gt_crit(1'b0), .gcfg_vl(gcfg_vl), .gcfg_gap(8'd0),
    .bg_valid('0), .bg_addr('0), .bg_data('0), .bg_mask('0),
    .wr_valid(wr_valid), .wr_ready(wr_ready), .wr_addr(wr_addr), .wr_data(wr_data), .wr_mask(wr_mask),
    .pm_viol(pm_viol), .pm_cnt(pm_cnt), .pm2_viol(pm2_viol), .pm2_cnt(pm2_cnt), .pm3_viol(pm3_viol),
    .l1q_valid(1'b0), .l1q_addr('0), .l1q_words('0), .l1q_last('0), .cfg_l1iw({L1NP{IGW'(INGNI)}}), .cfg_l1ew({L1NP{DOOW'(DONO)}}), .cfg_l1rmax({L1NP{8'd255}}), .cfg_l1wmax({L1NP{8'd255}}), .cfg_l1pri('0),
    .xs_rq_valid(xs_rq_valid), .xs_rq_ready(xs_rq_ready), .xs_rq_addr(xs_rq_addr), .xs_rq_words(xs_rq_words), .xs_rq_last('0), .xs_ig_count(xs_ig_count), .xs_ig_data(xs_ig_data), .xs_ig_take(xs_ig_take),
    .xs_wq_valid(xs_wq_valid), .xs_wq_ready(xs_wq_ready), .xs_wq_addr(xs_wq_addr), .xs_wq_words(xs_wq_words), .xs_wq_last('0), .xs_wq_id(xs_wq_id), .xs_wq_epoch(xs_wq_epoch), .xs_eg_count(xs_eg_count), .xs_eg_data(xs_eg_data), .xs_eg_take(xs_eg_take),
    .xs_k_valid(xs_k_valid), .xs_k_id(xs_k_id), .xs_k_epoch(xs_k_epoch), .xs_fl_done(xs_fl_done), .xs_epoch(xs_epoch), .xs_rq_err(xs_rq_err), .xs_rq_code(xs_rq_code), .xs_wq_err(xs_wq_err), .xs_wq_code(xs_wq_code),
    .cfg_l1v(cfg_l1v), .cfg_l1m(cfg_l1m), .cfg_l1ok(cfg_l1ok), .cfg_l1err(cfg_l1err), .it_tok(it_tok), .ot_tok(ot_tok), .ot_seal(ot_seal), .oc_sealed(oc_sealed),
    .xs_rq_tok(xs_rq_tok), .xs_wq_tok(xs_wq_tok), .xs_rq_code4(xs_rq_code4), .xs_wq_code4(xs_wq_code4), .xs_rc_valid(xs_rc_valid), .xs_rc_ready(xs_rc_ready), .xs_rc_op(xs_rc_op), .xs_rc_ent(xs_rc_ent), .xs_rc_lo(xs_rc_lo), .xs_rc_hi(xs_rc_hi),
    .xs_rc_wr(xs_rc_wr), .xs_rc_rdm(xs_rc_rdm), .xs_rc_gen(xs_rc_gen), .xs_rc_rvalid(xs_rc_rvalid), .xs_rc_err(xs_rc_err), .xs_rc_code(xs_rc_code), .xs_rc_state(xs_rc_state), .xs_rc_gout(xs_rc_gout),
    .own_state(own_state), .own_gen(own_gen), .own_used(own_used), .own_ovf(own_ovf), .og_mismatch(og_mismatch), .do_await(do_await),
    .l1s_en(1'b0), .l1s_rlen('0), .l1s_wlen('0), .l1s_gap('0), .l1s_base('0), .l1s_span('0), .l1s_w('0),
    .l1_on(1'b1), .l1_rlat(8'd1), .l1_wlat(8'd1), .l1_klat(8'd1), .l1_clat(8'd1), .l1_iw(IGW'(INGNI)), .l1_ew(DOOW'(DONO)), .l1_cw(4'd4), .l1_shared(1'b0), .l1_sw(4'd4), .l1_rmax(8'd4), .l1_wmax(8'd4), .l1_wfifo(16'd64),
    .l1_credit(1'b0), .l1_cred(16'd0), .l1_ion(16'd0), .l1_iper(16'd0), .l1_ithr(8'd0), .l1_iseed(32'd1), .l1_eon(16'd0), .l1_eper(16'd0), .l1_ethr(8'd0), .l1_eseed(32'd1),
    .l1_estall_at(32'd0), .l1_estall_len(32'd0), .l1_flush(1'b1), .l1_rq_valid(1'b0), .l1_rq_addr('0), .l1_rq_words('0), .l1_rq_last('0),
    .l1_bd_we(l1_bd_we), .l1_bd_addr(l1_bd_addr), .l1_bd_wdata(l1_bd_wdata), .l1_bd_rdata(l1_bd_rdata), .l1_k_valid(l1_k_valid), .l1_k_id(l1_k_id), .l1_k_epoch(l1_k_epoch),
    .l1_cm_count(l1_cm_count), .l1_cm_addr(l1_cm_addr), .l1_cm_bytes(l1_cm_bytes),
    .cfg_l1wlo(cfg_l1wlo), .cfg_l1whi(cfg_l1whi), .it_valid(it_valid), .it_ready(it_ready), .it_err(it_err), .it_code(it_code), .it_base(it_base), .it_words(it_words), .it_last(it_last), .it_glg(it_glg), .it_g0(it_g0),
    .it_l1(it_l1), .it_id(it_id), .ic_valid(ic_valid), .ic_ready(ic_ready), .ic_id(ic_id), .ic_status(ic_status), .oc_valid(oc_valid), .oc_ready(oc_ready), .oc_id(oc_id), .oc_status(oc_status),
    .lk_up(lk_up), .lk_abort(lk_abort), .lk_error(lk_error), .lk_aborts(lk_aborts), .xs_fl_req(xs_fl_req), .l1_open(l1_open),
    .bd_we(bd_we), .bd_addr(bd_addr), .bd_wdata(bd_wdata), .bd_rdata(bd_rdata));
  // ---------------------------------------------------------------- stimulus
  int ni = 0, no = 0, nr = 0, npm = 0, nps = 0;
  int i_nb [ND], i_base [ND], i_words [ND], i_last [ND], i_glg [ND], i_g0 [ND], i_id [ND]; longint i_l1 [ND];
  int q_nb [ND], q_base [ND], q_words [ND], q_last [ND], q_glg [ND], q_g0 [ND], q_id [ND], q_dep [ND]; longint q_l1 [ND];
  int i_tok [ND], q_tok [ND], q_seal [ND];
  int nk = 0, nx = 0, ng = 0, nf = 0, xi = 0, gi = 0, p1_q = 0, last_ev = 0; int x_seen = -1;
  int k_cyc [ND], k_port [ND], k_man [ND]; longint k_lo [ND], k_hi [ND];
  int x_nb [ND], x_w [ND], x_words [ND], x_tok [ND], x_id [ND]; longint x_addr [ND];
  int g_nb [ND], g_op [ND], g_ent [ND], g_wr [ND], g_rdm [ND], g_gen [ND]; longint g_lo [ND], g_hi [ND];
  int f_cyc [NR], f_len [NR];
  int gfl [$];      // control operations accepted and not answered
  int wq_id [$], wq_words [$], wq_sent [$];      // the accepted writes of port 1 whose words are not all sent
  bit n_x = 0, n_g = 0; logic [63:0] own_s = 0, own_g = 0;
  int r_cyc [NR], r_len [NR], r_who [NR];
  int pm_a [NPRE]; longint ps_a [NPRE]; logic [L0WB*8-1:0] pm_w [NPRE], ps_w [NPRE];
  int cf [10] = '{4, 0, 2, 1, 3, 2, 0, 1, 3, 2}; int maxcyc = 100000, settle = 8, yv [4] = '{0, 0, 0, 0}; longint l1top = 0; longint wlo [8], whi [8];
  string stimfile, outfile; int lg;
  int cyc = 0, di = 0, oi = 0, ri = 0, idle = 0, rst_left = 0, rst_who = 0, live_i = 0, live_o = 0, up_q = 0, open_q = 0, boot = 0; bit fin = 0;
  bit iok [ND]; int iq [$];
  task automatic load;
    int fd, code, p; string cmd; logic [L0WB*8-1:0] wv; longint a, b;
    fd = $fopen(stimfile, "r");
    if (fd == 0) begin $display("cannot open %s", stimfile); $finish; end
    while (!$feof(fd)) begin
      code = $fscanf(fd, "%s", cmd);
      if (code != 1) break;
      if (cmd == "C") for (int i = 0; i < 10; i++) code = $fscanf(fd, "%d", cf[i]);
      else if (cmd == "Z") code = $fscanf(fd, "%d", maxcyc);
      else if (cmd == "T") code = $fscanf(fd, "%d %d", settle, l1top);
      else if (cmd == "M") begin code = $fscanf(fd, "%d %h", pm_a[npm], wv); pm_w[npm] = wv; npm++; end
      else if (cmd == "S") begin code = $fscanf(fd, "%d %h", ps_a[nps], wv); ps_w[nps] = wv; nps++; end
      else if (cmd == "I") begin code = $fscanf(fd, "%d %d %d %d %d %d %d %d %d", i_nb[ni], i_base[ni], i_words[ni], i_last[ni], i_glg[ni], i_g0[ni], i_l1[ni], i_id[ni], i_tok[ni]); ni++; end
      else if (cmd == "O") begin code = $fscanf(fd, "%d %d %d %d %d %d %d %d %d %d %d", q_nb[no], q_base[no], q_words[no], q_last[no], q_glg[no], q_g0[no], q_l1[no], q_id[no], q_dep[no], q_tok[no], q_seal[no]); no++; end
      else if (cmd == "K") begin code = $fscanf(fd, "%d %d %d %d %d", k_cyc[nk], k_port[nk], k_lo[nk], k_hi[nk], k_man[nk]); if (k_cyc[nk] > last_ev) last_ev = k_cyc[nk]; nk++; end
      else if (cmd == "X") begin code = $fscanf(fd, "%d %d %d %d %d %d", x_nb[nx], x_w[nx], x_addr[nx], x_words[nx], x_tok[nx], x_id[nx]); nx++; end
      else if (cmd == "G") begin code = $fscanf(fd, "%d %d %d %d %d %d %d %d", g_nb[ng], g_op[ng], g_ent[ng], g_lo[ng], g_hi[ng], g_wr[ng], g_rdm[ng], g_gen[ng]); ng++; end
      else if (cmd == "F") begin code = $fscanf(fd, "%d %d", f_cyc[nf], f_len[nf]); if (f_cyc[nf] + f_len[nf] > last_ev) last_ev = f_cyc[nf] + f_len[nf]; nf++; end
      else if (cmd == "R") begin code = $fscanf(fd, "%d %d %d", r_cyc[nr], r_len[nr], r_who[nr]); nr++; end
      else if (cmd == "Y") for (int i = 0; i < 4; i++) code = $fscanf(fd, "%d", yv[i]);
    end
    $fclose(fd);
  endtask
  // the inputs of cycle cyc + 1, by the driver rules
  task automatic decide_drive;
    automatic int c1 = cyc + 1; automatic bit n_rst, n_it, n_ot;
    n_rst = !(rst_left > 0 && rst_who[0]);
    rst_n <= n_rst; l1_rst_n <= !(rst_left > 0 && rst_who[1]);
    ic_ready <= (yv[1] == 0) || (c1 % yv[1]) < yv[0]; oc_ready <= (yv[3] == 0) || (c1 % yv[3]) < yv[2];
    n_it = n_rst && di < ni && c1 >= i_nb[di];
    n_ot = n_rst && oi < no && c1 >= q_nb[oi] && (q_dep[oi] < 0 || iok[q_dep[oi]]);
    it_valid <= n_it;
    if (n_it) begin it_base <= L0AWD'(i_base[di]); it_words <= 16'(i_words[di]); it_last <= DOLB'(i_last[di]); it_glg <= 4'(i_glg[di]); it_g0 <= 8'(i_g0[di]); it_l1 <= 32'(i_l1[di]); it_id <= 8'(i_id[di]); end
    ot_valid <= n_ot;
    if (n_ot) begin ot_base <= L0AWD'(q_base[oi]); ot_words <= 16'(q_words[oi]); ot_last <= DOLB'(q_last[oi]); ot_glg <= 4'(q_glg[oi]); ot_g0 <= 8'(q_g0[oi]); ot_l1 <= 32'(q_l1[oi]); ot_id <= 8'(q_id[oi]); ot_tok <= OWTK'(q_tok[oi]); ot_seal <= 1'(q_seal[oi]); end
    if (n_it) it_tok <= OWTK'(i_tok[di]);
    // the L1 side: not touched by a reset of the PE
    begin
      automatic logic [L1NP-1:0] v = '0; automatic bit fl = 0; automatic int n = 0; automatic logic [L1XP*DONO*L0WB*8-1:0] dw = '0;
      for (int k = 0; k < nk; k++) if (k_cyc[k] == c1) begin
        v[k_port[k]] = 1'b1; cfg_l1wlo[k_port[k]*L1AW1 +: L1AW1] <= L1AW1'(k_lo[k]); cfg_l1whi[k_port[k]*L1AW1 +: L1AW1] <= L1AW1'(k_hi[k]); cfg_l1m[k_port[k]] <= 1'(k_man[k]); end
      cfg_l1v <= v;
      for (int k = 0; k < nf; k++) begin if (c1 >= f_cyc[k] && c1 < f_cyc[k] + f_len[k]) fl = 1; if (c1 == f_cyc[k]) begin wq_id.delete(); wq_words.delete(); wq_sent.delete(); end end
      xs_fl_req[0] <= fl;
      n_x = xi < nx && c1 >= x_nb[xi]; n_g = gi < ng && c1 >= g_nb[gi];
      xs_rq_valid[0] <= n_x && x_w[xi] == 0; xs_wq_valid[0] <= n_x && x_w[xi] == 1;
      if (n_x) begin
        if (x_w[xi] == 0) begin xs_rq_addr[31:0] <= 32'(x_addr[xi] + ((x_id[xi] != 0 && x_seen != xi) ? L0WB : 0)); x_seen = xi;      // (stage f.2) a client that changes its request while it is offered
        xs_rq_words[15:0] <= 16'(x_words[xi]); xs_rq_tok[OWTK-1:0] <= OWTK'(x_tok[xi]); end
        else begin xs_wq_addr[31:0] <= 32'(x_addr[xi]); xs_wq_words[15:0] <= 16'(x_words[xi]); xs_wq_tok[OWTK-1:0] <= OWTK'(x_tok[xi]); xs_wq_id[7:0] <= 8'(x_id[xi]); xs_wq_epoch[1:0] <= xs_epoch[1:0]; end
      end
      xs_rc_valid[0] <= n_g;
      if (n_g) begin xs_rc_op[1:0] <= 2'(g_op[gi]); xs_rc_ent[OWRW-1:0] <= OWRW'(g_ent[gi]); xs_rc_lo[L1AW1-1:0] <= L1AW1'(g_lo[gi]); xs_rc_hi[L1AW1-1:0] <= L1AW1'(g_hi[gi]); xs_rc_wr[OWPW-1:0] <= OWPW'(g_wr[gi]); xs_rc_rdm[L1NP-1:0] <= L1NP'(g_rdm[gi]);
        xs_rc_gen[L1OWNGW-1:0] <= L1OWNGW'(g_gen[gi]); end
      if (wq_id.size() != 0) begin n = wq_words[0] - wq_sent[0]; if (n > DONO) n = DONO; end
      for (int x = 0; x < DONO; x++) for (int b = 0; b < L0WB; b++) dw[(x*L0WB + b)*8 +: 8] = (x < n) ? 8'((wq_id[0] * 31 + (wq_sent[0] + x) * 7 + b + 1) & 255) : 8'd0;
      xs_eg_count[DOOW-1:0] <= DOOW'(n); xs_eg_data <= dw;
    end
  endtask
  always @(posedge clk) begin
    boot++;
    if (boot <= npm) begin bd_we <= 1'b1; bd_addr <= L0AWD'(pm_a[boot-1]); bd_wdata <= pm_w[boot-1]; end
    else if (boot <= npm + nps) begin bd_we <= 1'b0; l1_bd_we <= 1'b1; l1_bd_addr <= 32'(ps_a[boot-1-npm]); l1_bd_wdata <= ps_w[boot-1-npm]; end
    else if (boot <= npm + nps + 4) begin bd_we <= 1'b0; l1_bd_we <= 1'b0; end
    else if (boot == npm + nps + 5) begin rst_n <= 1'b1; l1_rst_n <= 1'b1; end      // the resets are released after this edge; nothing is offered yet
    else if (boot == npm + nps + 6) decide_drive();                                   // the inputs of cycle 1
    else if (!fin) begin
      automatic bit all;
      cyc++;
      if (rst_n) begin
        if (int'(lk_up) != up_q) begin up_q = int'(lk_up); $fdisplay(lg, "up %0d %0d", cyc, up_q); end
        if (lk_abort) $fdisplay(lg, "ab %0d", cyc);
        if (it_valid && it_ready) begin if (it_err) $fdisplay(lg, "ierr %0d %0d %0d", cyc, di, it_code); else begin $fdisplay(lg, "iacc %0d %0d", cyc, di); iq.push_back(di); live_i++; end di++; end
        if (ic_valid && ic_ready) begin $fdisplay(lg, "iout %0d %0d %0d", cyc, ic_id, ic_status);
          if (iq.size() != 0) begin if (ic_status == 2'd0) iok[iq[0]] = 1; void'(iq.pop_front()); end live_i--; end
        if (ot_valid && ot_ready) begin if (ot_err) $fdisplay(lg, "oerr %0d %0d %0d", cyc, oi, ot_code); else begin $fdisplay(lg, "oacc %0d %0d", cyc, oi); live_o++; end oi++; end
        if (oc_valid && oc_ready) begin $fdisplay(lg, "oout %0d %0d %0d %0d", cyc, oc_id, oc_status, oc_sealed); live_o--; end
        if (int'(ig_take) > 0) $fdisplay(lg, "ltake %0d %0d", cyc, ig_take);
        for (int x = 0; x < L0NWX; x++) if (wr_valid[x] && wr_ready[x]) $fdisplay(lg, "wr %0d %0d %0d %h %0h", cyc, x / L0NWL, wr_addr[x*L0AWD +: L0AWD], wr_data[x*L0WB*8 +: L0WB*8], wr_mask[x*L0MKW +: L0MKW]);
        if (dm_done) $fdisplay(lg, "ddone %0d", cyc);
        if (l1_k_valid) $fdisplay(lg, "kack %0d %0d %0d", cyc, l1_k_id, l1_k_epoch);
        if (od_done) $fdisplay(lg, "odone %0d %0d", cyc, od_id);
        for (int l = 0; l < DONL; l++) if (oq_valid[l] && oq_grant[l]) $fdisplay(lg, "ord %0d %0d %0d", cyc, l, oq_addr[l*L0AWD +: L0AWD]);
        if (osr_valid) $fdisplay(lg, "osr %0d %0d", cyc, osr_id);
      end
      if (int'(l1_open[0]) != open_q) begin open_q = int'(l1_open[0]); $fdisplay(lg, "open %0d %0d", cyc, open_q); end
      for (int x = 0; x < int'(l1_cm_count); x++) $fdisplay(lg, "cm %0d %0d %0d", cyc, l1_cm_addr[x*32 +: 32], l1_cm_bytes[x*8 +: 8]);
      // ---- the L1 side: port 1, configuration, the region table
      if (int'(l1_open[1]) != p1_q) begin p1_q = int'(l1_open[1]); $fdisplay(lg, "p1 %0d %0d", cyc, p1_q); end
      for (int p = 0; p < L1NP; p++) if (cfg_l1v[p]) $fdisplay(lg, "cfg %0d %0d %0d", cyc, p, cfg_l1ok[p]);
      if (n_x) begin
        automatic bit rdy = x_w[xi] ? xs_wq_ready[0] : xs_rq_ready[0]; automatic bit e = x_w[xi] ? xs_wq_err[0] : xs_rq_err[0];
        automatic int c4 = x_w[xi] ? int'(xs_wq_code4[3:0]) : int'(xs_rq_code4[3:0]); automatic int c3 = x_w[xi] ? int'(xs_wq_code[2:0]) : int'(xs_rq_code[2:0]);
        if (rdy) begin $fdisplay(lg, "xq %0d %0d %0d", cyc, xi, e ? ((c4 != 0) ? c4 : c3) : 0); if (!e && x_w[xi]) begin wq_id.push_back(x_id[xi]); wq_words.push_back(x_words[xi]); wq_sent.push_back(0); end xi++; end
      end
      if (int'(xs_eg_take[DOOW-1:0]) > 0) begin
        $fdisplay(lg, "xw %0d %0d", cyc, xs_eg_take[DOOW-1:0]);
        if (wq_id.size() != 0) begin wq_sent[0] += int'(xs_eg_take[DOOW-1:0]); if (wq_sent[0] >= wq_words[0]) begin void'(wq_id.pop_front()); void'(wq_words.pop_front()); void'(wq_sent.pop_front()); end end
      end
      if (xs_k_valid[0]) $fdisplay(lg, "xk %0d %0d", cyc, xs_k_id[7:0]);
      for (int x = 0; x < int'(xs_ig_count[IGW-1:0]); x++) $fdisplay(lg, "xd %0d %h", cyc, xs_ig_data[x*L0WB*8 +: L0WB*8]);
      if (n_g && xs_rc_ready[0]) begin $fdisplay(lg, "ra %0d %0d", cyc, gi); gfl.push_back(gi); gi++; end
      if (xs_rc_rvalid[0] && gfl.size() != 0) begin $fdisplay(lg, "rc %0d %0d %0d %0d %0d %0d", cyc, gfl[0], xs_rc_err[0], xs_rc_code[3:0], xs_rc_state[1:0], xs_rc_gout[L1OWNGW-1:0]); void'(gfl.pop_front()); end
      if (!l1_open[1] || !l1_rst_n) gfl.delete();
      if (64'(own_state) != own_s || 64'(own_gen) != own_g) begin own_s = 64'(own_state); own_g = 64'(own_gen); $fdisplay(lg, "own %0d %0h %0h", cyc, own_s, own_g); end
      if (rst_left > 0) begin rst_left--; if (rst_left == 0 && rst_who[0]) begin iq.delete(); live_i = 0; live_o = 0; up_q = 0; end
        if (rst_left == 0 && rst_who[1]) begin wq_id.delete(); wq_words.delete(); wq_sent.delete(); end end
      else if (ri < nr && cyc + 1 >= r_cyc[ri]) begin rst_left = r_len[ri]; rst_who = r_who[ri]; $fdisplay(lg, "reset %0d %0d %0d", cyc + 1, r_len[ri], r_who[ri]); ri++; end
      else begin
        all = di == ni && oi == no && ri == nr && live_i == 0 && live_o == 0 && !dm_busy && !do_busy && int'(ig_level) == 0 && lk_up && xi == nx && gi == ng && gfl.size() == 0 && wq_id.size() == 0 && cyc > last_ev;
        idle = all ? idle + 1 : 0;
        if (idle >= settle) fin = 1;
      end
      if (cyc >= maxcyc) begin $fdisplay(lg, "timeout %0d", cyc); fin = 1; end
      decide_drive();
    end
  end
  initial begin
    if (!$value$plusargs("stim=%s", stimfile) || !$value$plusargs("out=%s", outfile)) begin $display("+stim and +out are required"); $finish; end
    for (int p = 0; p < 8; p++) begin wlo[p] = 0; whi[p] = L1NB * L1DEPTH; end
    load();
    cfg_pw = IGW'(cf[0]); cfg_prw = 2'(cf[1]); cfg_pdm = 2'(cf[2]); cfg_pgc = 2'(cf[3]); cfg_pgi = 2'(cf[4]); gcfg_vl = GVW'(cf[5]); cfg_rpm = 2'(cf[6]); cfg_rpgc = 2'(cf[7]); cfg_rpgi = 2'(cf[8]); cfg_rpd = 2'(cf[9]);
    lg = $fopen(outfile, "w");
    wait (fin);
    @(negedge clk); clk_en = 0;                              // after the last edge has taken effect; the clock stops for the memory read-out
    for (int a = 0; a < NWORDS; a++) begin bd_addr = L0AWD'(a); #0.001; $fdisplay(lg, "M %0d %h", a, bd_rdata); end
    for (longint a = 0; a < l1top; a++) begin l1_bd_addr = 32'(a); #0.001; if (l1_bd_rdata != 8'd0) $fdisplay(lg, "L %0d %h", a, l1_bd_rdata); end
    $fdisplay(lg, "LK %0d %0d", lk_aborts, lk_error);
    $fdisplay(lg, "FAULT %0d %0d", own_ovf, og_mismatch);
    for (int i = 0; i < 18; i++) $fdisplay(lg, "PROTO %0d %0d %0d", i, pm_cnt[i*32 +: 32], pm_viol[i*16 +: 16]);
    for (int i = 0; i < 6; i++) $fdisplay(lg, "PROTO2 %0d %0d %0d", i, pm2_cnt[i*32 +: 32], pm2_viol[i*16 +: 16]);
    for (int i = 0; i < 8; i++) $fdisplay(lg, "PROTO3 %0d 0 %0d", i, pm3_viol[i*16 +: 16]);
    $fdisplay(lg, "end %0d", cyc);
    $fclose(lg);
    $display("tb_own: %0d cycles, log %s", cyc, outfile);
    $finish;
  end
endmodule
