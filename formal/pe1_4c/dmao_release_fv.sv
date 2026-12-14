// Formal harness of the source release of rtl/dma/l0_dma_out.v (PE-1.4 closure; plan sections 3.4 and 13.5; rule MO6). FORMAL ONLY. Bounded.
// The read-out engine of PE-1.3 is unchanged; PE-1.3 proved its data and completion (CP5) and had no property on the release of the source.
// Environment: descriptors free (legal or not), the L0 interconnect grants any read lane in any cycle, responses return in any cycle on any
// lane, the L1 accepts the write request and takes egress words in any cycle, no acknowledgment (completion is not the subject here).
//   S1  the source of a descriptor is released (sr_valid) only in a cycle in which a read lane is granted, and exactly when the number of
//       read grants since the descriptor started reaches its length: never before the last read of the region is granted
//   S2  with the identifier of that descriptor, once per descriptor, in descriptor order
// What "granted" means for the memory: the bank registers the word in the cycle of the grant (rtl/memory/l0_bank.v and rtl/l1/l1_bank.v: `if (re)
// q <= mem[a]`), so a write of the region from the NEXT cycle on cannot change what was read, at every read latency. With a memory that samples its
// array later than the grant the release would have to move; that is a macro question recorded in docs/41.
module dmao_release_fv #(parameter NB = 2, parameter WB = 1, parameter DEPTH = 4, parameter AWD = 3, parameter NLO = 2, parameter ISS = 0, parameter ORW = 4, parameter NO = 2, parameter TGW = 2, parameter DQ = 2, parameter CQ = 2, parameter LW = 3) (input wire clk);
  localparam LBW = $clog2(WB + 1), OW = $clog2(NO + 1), IDW = 2, NQ = 4;
  (* anyseq *) reg t_valid; (* anyseq *) reg [AWD-1:0] t_base; (* anyseq *) reg [LW-1:0] t_words; (* anyseq *) reg [LBW-1:0] t_last; (* anyseq *) reg [3:0] t_glg; (* anyseq *) reg [7:0] t_g0; (* anyseq *) reg [IDW-1:0] t_id;
  (* anyseq *) reg [NLO-1:0] rq_grant; (* anyseq *) reg [NLO-1:0] rs_valid; (* anyseq *) reg [NLO*TGW-1:0] rs_tag; (* anyseq *) reg [NLO*WB*8-1:0] rs_data; (* anyseq *) reg h_ready; (* anyseq *) reg [OW-1:0] e_take_a;
  reg f_init = 1'b1; always @(posedge clk) f_init <= 1'b0;
  wire rst_n = !f_init;
  wire t_ready, t_err, h_valid, d_valid, sr_valid, busy; wire [NLO-1:0] rq_valid; wire [OW-1:0] e_count; wire [IDW-1:0] sr_id, d_id;
  wire [NLO-1:0] gr = rq_grant & rq_valid;
  l0_dma_out #(.NB(NB), .WB(WB), .DEPTH(DEPTH), .AWD(AWD), .NLO(NLO), .ISS(ISS), .ORW(ORW), .EGQ(0), .NO(NO), .TGW(TGW), .DQ(DQ), .CQ(CQ), .LW(LW), .L1AW(8), .IDW(IDW), .EPW(2)) dut (.clk(clk), .rst_n(rst_n), .cfg_epoch(2'd0),
    .t_valid(t_valid), .t_ready(t_ready), .t_err(t_err), .t_base(t_base), .t_words(t_words), .t_last(t_last), .t_glg(t_glg), .t_g0(t_g0), .t_l1(8'd0), .t_id(t_id),
    .rq_valid(rq_valid), .rq_addr(), .rq_tag(), .rq_grant(rq_grant), .rs_valid(rs_valid), .rs_tag(rs_tag), .rs_data(rs_data),
    .h_valid(h_valid), .h_ready(h_ready), .h_addr(), .h_words(), .h_last(), .h_id(), .h_epoch(), .e_count(e_count), .e_data(), .e_take((e_take_a < e_count) ? e_take_a : e_count),
    .k_valid(1'b0), .k_id({IDW{1'b0}}), .k_epoch(2'd0), .d_valid(d_valid), .d_id(d_id), .sr_valid(sr_valid), .sr_id(sr_id), .busy(busy), .o_occ(), .o_resv(), .o_cwait(), .o_drop(), .o_kerr(), .o_eglevel());
  // the accepted descriptors, oldest first; the read grants of the oldest one whose source is not released
  reg [NQ*LW-1:0] qn; reg [NQ*IDW-1:0] qi; reg [1:0] qh, qt; reg [2:0] qc; reg [LW:0] gcnt;
  wire acc = t_valid && t_ready && !t_err && rst_n;
  integer l; reg [LW:0] gnow;
  always @* begin gnow = gcnt; for (l = 0; l < NLO; l = l + 1) gnow = gnow + gr[l]; end
  always @(posedge clk) if (!rst_n) begin qh <= 0; qt <= 0; qc <= 0; gcnt <= 0; end else begin
    if (acc) begin qn[qt*LW +: LW] <= t_words; qi[qt*IDW +: IDW] <= t_id; qt <= qt + 1'b1; end
    qc <= qc + (acc ? 1'b1 : 1'b0) - (sr_valid ? 1'b1 : 1'b0);
    if (sr_valid) begin qh <= qh + 1'b1; gcnt <= 0; end else gcnt <= gnow;
  end
  initial begin qh = 0; qt = 0; qc = 0; gcnt = 0; end
  always @* if (rst_n) begin
    assume (qc < 3'd4);                                                                // the harness holds four descriptors; the engine at most DQ + CQ
    if (sr_valid) begin
      assert (qc != 0);
      assert (|gr);                                                                    // S1: in the cycle of a grant
      assert (gnow == {1'b0, qn[qh*LW +: LW]});                                        // S1: the last one of the descriptor
      assert (sr_id == qi[qh*IDW +: IDW]);                                             // S2
    end
    if (qc != 0) assert (gnow <= {1'b0, qn[qh*LW +: LW]});                             // no read grant beyond the descriptor before its release
    cover (sr_valid && qn[qh*LW +: LW] == 3'd3);
    cover (sr_valid && qh == 2'd1);
  end
endmodule
