// SIMULATION TOP - NOT HARDWARE AS A WHOLE. Unit bench of the DMA read-out path of PE-1.3 (docs/25, docs/26; tools/dmao_unit.py):
//   hardware under test:  rtl/memory/l0_banked_rx.v (with l0_rarb and the banks), rtl/dma/l0_dma_out.v (with its egress FIFO)
//   behavioural models:   two synthetic read clients (sim/models/rd_traffic.sv: client 0 stands for the matrix readers, client 1 for the
//                         vector client) and the L1 model (sim/models/l1_model.sv; its write side only)
// The banks are preloaded with a function of the address (word a, byte b: (a * 131 + b * 17 + 7) ^ (a >> 3)), so that every word that
// reaches L1 can be checked. No L0 write client is active.
module dmao_unit_top #(parameter NB = 4, parameter WB = 8, parameter DEPTH = 64, parameter RLAT = 1, parameter MAP = 0, parameter NL = 4, parameter RPOL = 0, parameter RBND = 8,
                       parameter ISS = 0, parameter NLO = 4, parameter ORW = 16, parameter EGQ = 0, parameter NO = 4, parameter DQ = 2, parameter CQ = 4, parameter ASEL = 1,
                       parameter AWD = $clog2(NB * DEPTH), parameter TGW = (ORW > 8) ? $clog2(ORW) : 3, parameter TL = 2 * NL + NLO, parameter LBW = $clog2(WB + 1), parameter OW = $clog2(NO + 1),
                       parameter SCW = $clog2(ORW + 1)) (
  input  wire clk, input wire rst_n,
  input  wire [1:0] t_en, input wire [7:0] t_nw, input wire [31:0] t_gap, input wire [2*AWD-1:0] t_base, input wire [31:0] t_span, input wire [31:0] t_stride, input wire [63:0] t_beats,
  input  wire [1:0] cfg_rp0, input wire [1:0] cfg_rp1, input wire [1:0] cfg_rpd, input wire [1:0] cfg_epoch,
  input  wire [7:0] cfg_wlat, input wire [7:0] cfg_klat, input wire [OW-1:0] cfg_ew, input wire [3:0] cfg_cw, input wire [7:0] cfg_wmax, input wire [15:0] cfg_wfifo,
  input  wire [15:0] cfg_eon, input wire [15:0] cfg_eper, input wire [7:0] cfg_ethr, input wire [31:0] cfg_eseed, input wire [31:0] cfg_estall_at, input wire [31:0] cfg_estall_len,
  input  wire ot_valid, input wire [AWD-1:0] ot_base, input wire [15:0] ot_words, input wire [LBW-1:0] ot_last, input wire [3:0] ot_glg, input wire [7:0] ot_g0, input wire [31:0] ot_l1, input wire [7:0] ot_id,
  output wire ot_ready, output wire ot_err, output wire od_done, output wire [7:0] od_id, output wire osr_valid, output wire [7:0] osr_id, output wire do_busy,
  output wire [TL-1:0] g_valid, output wire [TL-1:0] g_grant, output wire [OW-1:0] eg_count, output wire [OW-1:0] eg_take, output wire oh_fire, output wire k_valid, output wire [7:0] k_id,
  output wire [SCW-1:0] do_occ, output wire [SCW-1:0] do_resv, output wire do_cwait, output wire do_drop, output wire do_kerr, output wire [SCW+7:0] do_eglevel,
  output wire [63:0] ts_beats, output wire [63:0] ts_wait, output wire [31:0] ts_maxwait, output wire [1:0] ts_idle,
  output wire [3:0] cm_count, output wire es_unavail, output wire es_fifo, output wire es_nohdr,
  input  wire [31:0] bd_addr, output wire [7:0] bd_rdata
);
  wire [TL-1:0] rq_valid, rq_grant, rs_valid; wire [TL*AWD-1:0] rq_addr; wire [TL*TGW-1:0] rq_tag, rs_tag; wire [TL*WB*8-1:0] rs_data;
  wire [NB-1:0] b_rd, b_wr, b_conf, b_wwc; wire [NB*8-1:0] w_age; wire [NB*3-1:0] b_rreq, b_rgnt; wire [0:0] wr_ready;
  assign g_valid = rq_valid; assign g_grant = rq_grant;
  genvar gt;
  generate for (gt = 0; gt < 2; gt = gt + 1) begin : g_t
    rd_traffic #(.NL(NL), .AWD(AWD)) u (.clk(clk), .rst_n(rst_n), .cfg_en(t_en[gt]), .cfg_nw(t_nw[gt*4 +: 4]), .cfg_gap(t_gap[gt*16 +: 16]), .cfg_base(t_base[gt*AWD +: AWD]), .cfg_span(t_span[gt*16 +: 16]),
      .cfg_stride(t_stride[gt*16 +: 16]), .cfg_beats(t_beats[gt*32 +: 32]), .rq_valid(rq_valid[gt*NL +: NL]), .rq_addr(rq_addr[gt*NL*AWD +: NL*AWD]), .rq_grant(rq_grant[gt*NL +: NL]),
      .o_beats(ts_beats[gt*32 +: 32]), .o_wait(ts_wait[gt*32 +: 32]), .o_maxwait(ts_maxwait[gt*16 +: 16]), .o_idle(ts_idle[gt]));
    assign rq_tag[gt*NL*TGW +: NL*TGW] = '0;
  end endgenerate
  l0_banked_rx #(.NB(NB), .WB(WB), .DEPTH(DEPTH), .AWD(AWD), .RLAT(RLAT), .TP(1), .MAP(MAP), .NRC(2), .NL(NL), .NX(NLO), .TGW(TGW), .NWC(1), .NWL(1), .RPOL(RPOL), .RBND(RBND)) u_l0 (.clk(clk), .rst_n(rst_n),
    .rq_valid(rq_valid), .rq_addr(rq_addr), .rq_tag(rq_tag), .rq_grant(rq_grant), .rs_valid(rs_valid), .rs_tag(rs_tag), .rs_data(rs_data), .rd_pri({cfg_rpd, cfg_rp1, cfg_rp0}),
    .wr_valid(1'b0), .wr_addr({AWD{1'b0}}), .wr_data({(WB*8){1'b0}}), .wr_mask({WB{1'b0}}), .wr_ready(wr_ready), .wr_urg(1'b0), .wr_pri(2'b0), .w_age(w_age), .b_rd(b_rd), .b_wr(b_wr), .b_conf(b_conf), .b_wwc(b_wwc),
    .b_rreq(b_rreq), .b_rgnt(b_rgnt));
  wire oh_valid, oh_ready; wire [31:0] oh_addr; wire [15:0] oh_words; wire [LBW-1:0] oh_last; wire [7:0] oh_id; wire [1:0] oh_epoch, k_epoch; wire [NO*WB*8-1:0] eg_data;
  assign oh_fire = oh_valid && oh_ready;
  l0_dma_out #(.NB(NB), .WB(WB), .DEPTH(DEPTH), .AWD(AWD), .NLO(NLO), .ISS(ISS), .ORW(ORW), .EGQ(EGQ), .NO(NO), .TGW(TGW), .DQ(DQ), .CQ(CQ), .ASEL(ASEL)) u_do (.clk(clk), .rst_n(rst_n), .cfg_epoch(cfg_epoch),
    .t_valid(ot_valid), .t_ready(ot_ready), .t_err(ot_err), .t_base(ot_base), .t_words(ot_words), .t_last(ot_last), .t_glg(ot_glg), .t_g0(ot_g0), .t_l1(ot_l1), .t_id(ot_id),
    .rq_valid(rq_valid[TL-1 -: NLO]), .rq_addr(rq_addr[TL*AWD-1 -: NLO*AWD]), .rq_tag(rq_tag[TL*TGW-1 -: NLO*TGW]), .rq_grant(rq_grant[TL-1 -: NLO]),
    .rs_valid(rs_valid[TL-1 -: NLO]), .rs_tag(rs_tag[TL*TGW-1 -: NLO*TGW]), .rs_data(rs_data[TL*WB*8-1 -: NLO*WB*8]),
    .h_valid(oh_valid), .h_ready(oh_ready), .h_addr(oh_addr), .h_words(oh_words), .h_last(oh_last), .h_id(oh_id), .h_epoch(oh_epoch),
    .e_count(eg_count), .e_data(eg_data), .e_take(eg_take), .k_valid(k_valid), .k_id(k_id), .k_epoch(k_epoch),
    .d_valid(od_done), .d_id(od_id), .sr_valid(osr_valid), .sr_id(osr_id), .busy(do_busy), .o_occ(do_occ), .o_resv(do_resv), .o_cwait(do_cwait), .o_drop(do_drop), .o_kerr(do_kerr), .o_eglevel(do_eglevel));
  wire [2:0] nc0; wire [4*WB*8-1:0] nc1; wire nc2; wire [4*32-1:0] nc3; wire [4*8-1:0] nc4; wire nc5, nc6; wire [15:0] nc7; wire [7:0] nc8, nc9;
  l1_model #(.WB(WB), .NI(4), .NO(NO), .AW(18)) u_l1 (.clk(clk), .rst_n(rst_n), .cfg_rlat(8'd1), .cfg_wlat(cfg_wlat), .cfg_klat(cfg_klat), .cfg_clat(8'd1), .cfg_iw(3'd0), .cfg_ew(cfg_ew), .cfg_cw(cfg_cw), .cfg_shared(1'b0), .cfg_sw(4'd0),
    .cfg_rmax(8'd0), .cfg_wmax(cfg_wmax), .cfg_wfifo(cfg_wfifo), .cfg_credit(1'b0), .cfg_cred(16'd0), .cfg_ion(16'd0), .cfg_iper(16'd0), .cfg_ithr(8'd0), .cfg_iseed(32'd1),
    .cfg_eon(cfg_eon), .cfg_eper(cfg_eper), .cfg_ethr(cfg_ethr), .cfg_eseed(cfg_eseed), .cfg_estall_at(cfg_estall_at), .cfg_estall_len(cfg_estall_len), .cfg_flush(1'b1),
    .rq_valid(1'b0), .rq_ready(nc2), .rq_addr(32'd0), .rq_words(16'd0), .rq_last({LBW{1'b0}}), .ig_count(nc0), .ig_data(nc1), .ig_take(3'd0), .ds_take(3'd0),
    .wq_valid(oh_valid), .wq_ready(oh_ready), .wq_addr(oh_addr), .wq_words(oh_words), .wq_last(oh_last), .wq_id(oh_id), .wq_epoch(oh_epoch),
    .eg_count(eg_count), .eg_data(eg_data), .eg_take(eg_take), .k_valid(k_valid), .k_id(k_id), .k_epoch(k_epoch),
    .bd_we(1'b0), .bd_addr(bd_addr), .bd_wdata({(WB*8){1'b0}}), .bd_rdata(bd_rdata), .cm_count(cm_count), .cm_addr(nc3), .cm_bytes(nc4), .es_unavail(es_unavail), .es_fifo(es_fifo), .es_nohdr(es_nohdr),
    .is_unavail(nc5), .is_credit(nc6), .o_wfifo(nc7), .o_wout(nc8), .o_rout(nc9));
  genvar gb;
  generate for (gb = 0; gb < NB; gb = gb + 1) begin : g_init
    integer i, a, b;
    initial for (i = 0; i < DEPTH; i = i + 1) begin
      a = (MAP == 0) ? (i * NB + gb) : (gb * DEPTH + i);
      for (b = 0; b < WB; b = b + 1) u_l0.g_bank[gb].u.mem[i][b*8 +: 8] = ((a * 131 + b * 17 + 7) ^ (a >> 3)) & 8'hFF;
    end
  end endgenerate
endmodule
