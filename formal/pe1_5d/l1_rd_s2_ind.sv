// PE-1.5 stage f.2 (docs/81 section 6): the harness of formal/pe1_4 for this channel, with the flush free (a flush of at least the read latency: the guard's guarantee, assumed in the module's block); the lane-ownership lemma is in the module's formal block.
// Formal wrapper of rtl/l1/l1_rd.v for the inductive check of its reservation invariant (PE-1.4, requirement F1). FORMAL ONLY.
// Everything is free: requests (any address, any length up to 65,535 words, any last-byte count), the consumer's takes (up to what is
// offered), the grants (any subset of the lanes that ask), the response data, the runtime limits. What is assumed of the responses is
// stated inside l1_rd.v (FORMAL_L1): a granted read returns after FRLAT cycles with its tag. The assertions are those inside l1_rd.v.
module l1_rd_s2_ind #(parameter WB = 1, parameter NI = 2, parameter NLR = 2, parameter RQ = 2, parameter RB = 4, parameter AW = 3, parameter FRLAT = 1) (input wire clk);
  localparam TGW = (RB > 1) ? $clog2(RB) : 1, IW = $clog2(NI + 1), LBW = $clog2(WB + 1);
  (* anyseq *) reg rst_any; (* anyseq *) reg rq_valid; (* anyseq *) reg [31:0] rq_addr; (* anyseq *) reg [15:0] rq_words; (* anyseq *) reg [LBW-1:0] rq_last; (* anyseq *) reg [IW-1:0] take_a; (* anyseq *) reg [NLR-1:0] g_a;
  (* anyseq *) reg [NLR-1:0] ls_valid; (* anyseq *) reg [NLR*TGW-1:0] ls_tag; (* anyseq *) reg [NLR*WB*8-1:0] ls_data;
  (* anyseq *) reg [IW-1:0] cfg_iw; (* anyseq *) reg [7:0] cfg_rmax;
  (* anyseq *) reg fl_any;      // (stage f.2) the port's flush in any cycle, of at least the read latency (assumed inside the module's formal block)
  reg f_init = 1'b1; always @(posedge clk) f_init <= 1'b0;
  wire rst_n = !f_init && !rst_any;
  wire rq_ready; wire [IW-1:0] ig_count; wire [NI*WB*8-1:0] ig_data; wire [NLR-1:0] lq_valid; wire [NLR*AW-1:0] lq_addr; wire [NLR*TGW-1:0] lq_tag;
  wire [7:0] o_rout; wire [TGW:0] o_occ, o_infl; wire o_wwin, o_warb, o_wlink, st_illegal;
  always @* assume (take_a <= ig_count);
  l1_rd #(.WB(WB), .NI(NI), .NLR(NLR), .RQ(RQ), .RB(RB), .AW(AW), .FRLAT(FRLAT)) dut (.clk(clk), .rst_n(rst_n), .flush(fl_any), .cfg_iw(cfg_iw), .cfg_rmax(cfg_rmax), .rq_valid(rq_valid), .rq_ready(rq_ready), .rq_addr(rq_addr), .rq_words(rq_words), .rq_last(rq_last),
    .ig_count(ig_count), .ig_data(ig_data), .ig_take(take_a), .lq_valid(lq_valid), .lq_addr(lq_addr), .lq_tag(lq_tag), .lq_grant(g_a & lq_valid), .ls_valid(ls_valid), .ls_tag(ls_tag), .ls_data(ls_data),
    .o_rout(o_rout), .o_occ(o_occ), .o_infl(o_infl), .o_wwin(o_wwin), .o_warb(o_warb), .o_wlink(o_wlink), .st_illegal(st_illegal));
endmodule
