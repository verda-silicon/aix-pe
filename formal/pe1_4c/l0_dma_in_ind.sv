// Formal wrapper of rtl/dma/l0_dma_in.v (PE-1.4 closure). FORMAL ONLY. Every input free; the invariant is stated inside the module (FORMAL_DMAI).
module l0_dma_in_ind #(parameter NB = 2, parameter WB = 2, parameter DEPTH = 4, parameter AWD = 3, parameter NWL = 2, parameter DQ = 3, parameter OQ = 2, parameter LW = 4, parameter MASKG = 1, parameter IDW = 2, parameter WAW = 3) (input wire clk);
  localparam MKW = WB / MASKG, CW = $clog2(NWL + 1), LBW = $clog2(WB + 1);
  (* anyseq *) reg rst_any; (* anyseq *) reg link_up; (* anyseq *) reg lkab; (* anyseq *) reg [WAW:0] cfg_wlo; (* anyseq *) reg [WAW:0] cfg_whi;
  (* anyseq *) reg t_valid; (* anyseq *) reg [AWD-1:0] t_base; (* anyseq *) reg [LW-1:0] t_words; (* anyseq *) reg [LBW-1:0] t_last; (* anyseq *) reg [3:0] t_glg; (* anyseq *) reg [7:0] t_g0; (* anyseq *) reg [31:0] t_l1; (* anyseq *) reg [IDW-1:0] t_id;
  (* anyseq *) reg rq_ready; (* anyseq *) reg rq_err; (* anyseq *) reg [CW-1:0] s_count; (* anyseq *) reg [NWL*WB*8-1:0] s_data; (* anyseq *) reg [NWL-1:0] w_grant; (* anyseq *) reg c_ready;
  reg f_init = 1'b1; always @(posedge clk) f_init <= 1'b0;
  wire rst_n = !f_init && !rst_any;
  always @* assume (s_count <= NWL);
  wire t_ready, t_err, rq_valid, c_valid, d_valid, busy, lk_err; wire [2:0] t_code; wire [31:0] rq_addr; wire [15:0] rq_words; wire [LBW-1:0] rq_last; wire [CW-1:0] s_take;
  wire [NWL-1:0] w_valid; wire [NWL*AWD-1:0] w_addr; wire [NWL*WB*8-1:0] w_data; wire [NWL*MKW-1:0] w_mask; wire [IDW-1:0] c_id; wire [1:0] c_status; wire [23:0] o_owed;
  l0_dma_in #(.NB(NB), .WB(WB), .DEPTH(DEPTH), .AWD(AWD), .NWL(NWL), .DQ(DQ), .OQ(OQ), .LW(LW), .MASKG(MASKG), .IDW(IDW), .WAW(WAW)) dut (.clk(clk), .rst_n(rst_n), .link_up(link_up), .lkab(lkab), .cfg_wlo(cfg_wlo), .cfg_whi(cfg_whi),
    .t_valid(t_valid), .t_ready(t_ready), .t_err(t_err), .t_code(t_code), .t_base(t_base), .t_words(t_words), .t_last(t_last), .t_glg(t_glg), .t_g0(t_g0), .t_l1(t_l1), .t_id(t_id),
    .rq_valid(rq_valid), .rq_ready(rq_ready), .rq_err(rq_err), .rq_addr(rq_addr), .rq_words(rq_words), .rq_last(rq_last), .s_count(s_count), .s_data(s_data), .s_take(s_take),
    .w_valid(w_valid), .w_addr(w_addr), .w_data(w_data), .w_mask(w_mask), .w_grant(w_grant), .c_valid(c_valid), .c_ready(c_ready), .c_id(c_id), .c_status(c_status), .d_valid(d_valid), .busy(busy), .lk_err(lk_err),
    .o_out(), .o_iss(), .o_owed(o_owed));
endmodule
