// SIMULATION ONLY - NOT HARDWARE. Observation of the L1 memory subsystem (rtl/l1/l1_top.v) for the benches (PE-1.4, docs/32): it counts, it drives nothing
// that the design reads. Instantiated by rtl/matrix_subsystem_top.sv in a simulation build with the L1 RTL, in the place of the outputs the behavioural L1
// model gives the harness.
//   commit observation: per write lane of port 0 granted its bank in the cycle before, in lane order: byte address and valid bytes (the first four; the
//     count is of all). The bank holds the word from the cycle after the grant.
//   statistics per port (32 bits each): 0 words read, 1 words written, 2 read requests, 3 write requests, 4 acknowledgments, 5 cycles a read lane waited for
//     the window of the reorder store, 6 for its bank, 7 the read stream waited for the link, 8 a write lane waited for its bank, 9 words offered and the FIFO
//     full, 10 words offered and no request, 11 maximum of stored + in-flight words of the reorder store, 12 maximum FIFO level, 13 / 14 maximum outstanding
//     read / write requests, 15 illegal-request flag. Then, once: bank reads, bank writes.
module l1_rtl_obs #(parameter NP = 1, parameter NB = 8, parameter NLW = 4, parameter AW = 10, parameter MKW = 8, parameter MASKG = 1, parameter WB = 8, parameter IW = 3, parameter OW = 3, parameter TGW = 4, parameter FPW = 4) (
  input wire clk, input wire rst_n,
  input wire [NLW-1:0] wvalid, input wire [NLW-1:0] wgrant, input wire [NLW*AW-1:0] waddr, input wire [NLW*MKW-1:0] wmask,
  input wire [NP*IW-1:0] ig_take, input wire [NP*OW-1:0] eg_take, input wire [NP-1:0] rq_fire, input wire [NP-1:0] wq_fire, input wire [NP-1:0] k_valid,
  input wire [NP-1:0] rwwin, input wire [NP-1:0] rwarb, input wire [NP-1:0] rwlink, input wire [NP-1:0] wwarb, input wire [NP-1:0] es_fifo, input wire [NP-1:0] es_nohdr,
  input wire [NP*(TGW+1)-1:0] rocc, input wire [NP*(TGW+1)-1:0] rinfl, input wire [NP*(FPW+1)-1:0] wfifo, input wire [NP*8-1:0] rout, input wire [NP*8-1:0] wout, input wire [NP-1:0] illegal,
  input wire [NB-1:0] b_rd, input wire [NB-1:0] b_wr,
  output wire [3:0] cm_count, output wire [4*32-1:0] cm_addr, output wire [4*8-1:0] cm_bytes, output wire [NP*16*32+64-1:0] cnt
);
  reg [3:0] cmc; reg [4*32-1:0] cma; reg [4*8-1:0] cmb; integer ci, cj; reg [3:0] cmn; reg [7:0] cnb;
  always @(posedge clk) begin
    cmn = 4'd0;
    for (ci = 0; ci < NLW; ci = ci + 1) if (wvalid[ci] && wgrant[ci]) begin
      cnb = 8'd0; for (cj = 0; cj < MKW; cj = cj + 1) if (wmask[ci*MKW + cj]) cnb = cnb + 8'(MASKG);
      if (cmn < 4'd4) begin cma[cmn[1:0]*32 +: 32] <= 32'(waddr[ci*AW +: AW]) << $clog2(WB); cmb[cmn[1:0]*8 +: 8] <= cnb; end
      cmn = cmn + 4'd1;
    end
    cmc <= rst_n ? cmn : 4'd0;
  end
  assign cm_count = cmc; assign cm_addr = cma; assign cm_bytes = cmb;
  reg [31:0] sc [0:NP*16-1]; reg [31:0] sbr, sbw; integer sp_, sk_, sb_; reg [31:0] v_;
  always @(posedge clk) if (!rst_n) begin for (sk_ = 0; sk_ < NP*16; sk_ = sk_ + 1) sc[sk_] <= 32'd0; sbr <= 32'd0; sbw <= 32'd0; end else begin
    for (sp_ = 0; sp_ < NP; sp_ = sp_ + 1) begin
      sc[sp_*16 + 0] <= sc[sp_*16 + 0] + 32'(ig_take[sp_*IW +: IW]); sc[sp_*16 + 1] <= sc[sp_*16 + 1] + 32'(eg_take[sp_*OW +: OW]);
      sc[sp_*16 + 2] <= sc[sp_*16 + 2] + 32'(rq_fire[sp_]); sc[sp_*16 + 3] <= sc[sp_*16 + 3] + 32'(wq_fire[sp_]); sc[sp_*16 + 4] <= sc[sp_*16 + 4] + 32'(k_valid[sp_]);
      sc[sp_*16 + 5] <= sc[sp_*16 + 5] + 32'(rwwin[sp_]); sc[sp_*16 + 6] <= sc[sp_*16 + 6] + 32'(rwarb[sp_]); sc[sp_*16 + 7] <= sc[sp_*16 + 7] + 32'(rwlink[sp_]); sc[sp_*16 + 8] <= sc[sp_*16 + 8] + 32'(wwarb[sp_]);
      sc[sp_*16 + 9] <= sc[sp_*16 + 9] + 32'(es_fifo[sp_]); sc[sp_*16 + 10] <= sc[sp_*16 + 10] + 32'(es_nohdr[sp_]);
      v_ = 32'(rocc[sp_*(TGW+1) +: TGW+1]) + 32'(rinfl[sp_*(TGW+1) +: TGW+1]); if (v_ > sc[sp_*16 + 11]) sc[sp_*16 + 11] <= v_;
      v_ = 32'(wfifo[sp_*(FPW+1) +: FPW+1]); if (v_ > sc[sp_*16 + 12]) sc[sp_*16 + 12] <= v_;
      v_ = 32'(rout[sp_*8 +: 8]); if (v_ > sc[sp_*16 + 13]) sc[sp_*16 + 13] <= v_;
      v_ = 32'(wout[sp_*8 +: 8]); if (v_ > sc[sp_*16 + 14]) sc[sp_*16 + 14] <= v_;
      sc[sp_*16 + 15] <= 32'(illegal[sp_]);
    end
    v_ = 32'd0; for (sb_ = 0; sb_ < NB; sb_ = sb_ + 1) v_ = v_ + 32'(b_rd[sb_]); sbr <= sbr + v_;
    v_ = 32'd0; for (sb_ = 0; sb_ < NB; sb_ = sb_ + 1) v_ = v_ + 32'(b_wr[sb_]); sbw <= sbw + v_;
  end
  genvar gs;
  generate for (gs = 0; gs < NP*16; gs = gs + 1) begin : g_sc assign cnt[gs*32 +: 32] = sc[gs]; end endgenerate
  assign cnt[NP*16*32 +: 32] = sbr; assign cnt[NP*16*32 + 32 +: 32] = sbw;
endmodule
