// PE-2 final targeted formal activity (docs/171): environment of the instrumented engine copy at the CANDIDATE engine parameters (NC = 2, NCB = 1, CARB = 1, NBW = 2, TW = 8).
// Same assumptions as formal/pe2_pd/pd_top.sv (E-1 to E-5 of docs/132): job shapes inside the contract at acceptance (a_shape0, a_shape1: in particular 1 <= k <= KMAX: the
// open obligation IO-K, assumed here and NOT discharged by being assumed), registered out_ready, operand write ports tied off, reset in the first cycle (a_reset; PD_RST_FREE:
// free afterwards). The properties are in formal/pe2_pd/mx_stream_inst.vh (unchanged). Verification harness: no functional RTL.
module fc_top #(parameter R = 4, parameter C = 4, parameter KMAX = 4, parameter RW = 3, parameter CW = 3, parameter KW = 3, parameter TW = 8, parameter W = 48,
                parameter NC = 2, parameter NCB = 1, parameter CARB = 1, parameter NBW = 2) (
  input wire clk, input wire rst_n,
  input wire mode_req, input wire [1:0] start, input wire shared_b1,
  input wire [RW:0] m0, input wire [KW:0] k0, input wire [CW:0] n0, input wire [RW:0] m1, input wire [KW:0] k1, input wire [CW:0] n1,
  input wire [1:0] a_ctx, input wire [1:0] b_ctx, input wire [TW-1:0] tag0, input wire [TW-1:0] tag1,
  input wire [1:0] stall, input wire [1:0] ordy_d
);
  reg [1:0] out_ready;
  always @(posedge clk or negedge rst_n) if (!rst_n) out_ready <= 2'b00; else out_ready <= ordy_d;
  wire [1:0] ready, busy, done, out_valid; wire mode, out_last; wire [RW-1:0] out_row; wire [C*32-1:0] out_data; wire [TW-1:0] out_tag;
  wire [RW-1:0] o1r; wire [C*32-1:0] o1d; wire o1l; wire [TW-1:0] o1t; wire [3:0] a_use, b_use;
  mx_stream #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .CW(CW), .KW(KW), .PART(1), .NC(NC), .TW(TW), .W(W), .NBW(NBW), .NCB(NCB), .CARB(CARB)) dut (
    .clk(clk), .rst_n(rst_n), .wa_valid(1'b0), .wa_ctx(1'b0), .wa_first(1'b0), .wa_row({RW{1'b0}}), .wa_seg(1'b0), .wa_cnt({(KW+1){1'b0}}), .wa_data({(KMAX*16){1'b0}}),
    .wb_valid({(2*NBW){1'b0}}), .wb_ctx({(2*NBW){1'b0}}), .wb_first({(2*NBW){1'b0}}), .wb_k({(2*NBW*KW){1'b0}}), .wb_data({(2*NBW*C*16){1'b0}}),
    .mode_req(mode_req), .start(start), .shared_b1(shared_b1), .m0(m0), .k0(k0), .n0(n0), .m1(m1), .k1(k1), .n1(n1), .a_ctx(a_ctx), .b_ctx(b_ctx), .tag0(tag0), .tag1(tag1),
    .ready(ready), .busy(busy), .done(done), .mode(mode), .stall(stall),
    .out_valid(out_valid), .out_ready(out_ready), .out_row(out_row), .out_data(out_data), .out_last(out_last), .out_tag(out_tag),
    .out1_row(o1r), .out1_data(o1d), .out1_last(o1l), .out1_tag(o1t), .a_use(a_use), .b_use(b_use));
  reg init = 1'b1;
  always @(posedge clk) init <= 1'b0;
  always @(posedge clk) begin
`ifdef PD_RST_FREE
    a_reset: assume (!init || !rst_n);
`else
    a_reset: assume (rst_n == !init);
`endif
    a_shape0: assume (!start[0] || (m0 >= 1 && m0 <= (mode_req ? R / 2 : R) && k0 >= 1 && k0 <= KMAX && n0 >= 1 && n0 <= C));
    a_shape1: assume (!start[1] || (m1 >= 1 && m1 <= R / 2 && k1 >= 1 && k1 <= KMAX && n1 >= 1 && n1 <= C));
  end
endmodule
