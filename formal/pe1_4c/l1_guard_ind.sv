// Formal wrapper of rtl/l1/l1_guard.v (PE-1.4 closure). FORMAL ONLY. Every input of the guard is free; the invariant is stated inside the module
// (FORMAL_L1). The reset is free after the first cycle.
module l1_guard_ind #(parameter WB = 2, parameter AW = 3, parameter CAPW = 8, parameter MASKG = 1, parameter RLAT = 2, parameter WQ = 2) (input wire clk);
  localparam LBW = $clog2(WB + 1);
  (* anyseq *) reg rst_any; (* anyseq *) reg fl_req; (* anyseq *) reg [AW:0] cfg_wlo; (* anyseq *) reg [AW:0] cfg_whi;
  (* anyseq *) reg rq_valid; (* anyseq *) reg [31:0] rq_addr; (* anyseq *) reg [15:0] rq_words; (* anyseq *) reg [LBW-1:0] rq_last;
  (* anyseq *) reg wq_valid; (* anyseq *) reg [31:0] wq_addr; (* anyseq *) reg [15:0] wq_words; (* anyseq *) reg [LBW-1:0] wq_last; (* anyseq *) reg [7:0] wq_id; (* anyseq *) reg [1:0] wq_epoch;
  (* anyseq *) reg c_rq_ready; (* anyseq *) reg c_wq_ready; (* anyseq *) reg k_valid;
  reg f_init = 1'b1; always @(posedge clk) f_init <= 1'b0;
  wire rst_n = !f_init && !rst_any;
  wire fl_done, rq_ready, rq_err, wq_ready, wq_err, c_rq_valid, c_wq_valid, flush, o_open, st_refused; wire [1:0] p_epoch; wire [2:0] rq_code, wq_code; wire [AW:0] o_wlo, o_whi;
  l1_guard #(.WB(WB), .AW(AW), .CAPW(CAPW), .MASKG(MASKG), .RLAT(RLAT), .WQ(WQ)) dut (.clk(clk), .rst_n(rst_n), .fl_req(fl_req), .fl_done(fl_done), .p_epoch(p_epoch), .cfg_wlo(cfg_wlo), .cfg_whi(cfg_whi),
    .rq_valid(rq_valid), .rq_ready(rq_ready), .rq_err(rq_err), .rq_code(rq_code), .rq_addr(rq_addr), .rq_words(rq_words), .rq_last(rq_last),
    .wq_valid(wq_valid), .wq_ready(wq_ready), .wq_err(wq_err), .wq_code(wq_code), .wq_addr(wq_addr), .wq_words(wq_words), .wq_last(wq_last), .wq_id(wq_id), .wq_epoch(wq_epoch),
    .c_rq_valid(c_rq_valid), .c_rq_ready(c_rq_ready), .c_wq_valid(c_wq_valid), .c_wq_ready(c_wq_ready), .k_valid(k_valid), .flush(flush), .o_open(o_open), .o_wlo(o_wlo), .o_whi(o_whi), .st_refused(st_refused));
endmodule
