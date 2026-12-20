// PE-2 Stage 4.9 P1a (owner's decision docs/317; preregistration docs/318): the single-engine environment of the D-K' intermediate pe2/stage4.7/dk/mx_stream_pk.v.
// It is formal/pe2_s4/fc_top_p.sv (its header below unchanged) with exactly two differences: the engine instantiated is mx_stream_pk, and under P1_NOSHAPE the job-shape
// assumptions a_shape0 / a_shape1 (NA-K) are left out: the shape fields are free in every cycle (KL-0). Checked line by line by tests/unit/test_pe2_p1_plan.py.
// PE-2 Stage 4 (docs/272): environment of an instrumented copy of the product-capable engine pe2/stage4/rtl/mx_stream_p.v. It is formal/pe2_s3/fc_top_r.sv (same module
// name, same assumptions: job shapes inside the contract at acceptance, i.e. the NAMED ASSUMPTION NA-K, IO-K open; registered out_ready; operand write ports tied off; reset
// in the first cycle, PD_RST_FREE: free afterwards) with the Stage 4 inputs FREE as well: any position, any declared total, any acknowledgment, in any cycle.
// Verification harness: no functional RTL.
module fc_top #(parameter R = 4, parameter C = 4, parameter KMAX = 4, parameter RW = 3, parameter CW = 3, parameter KW = 3, parameter TW = 8, parameter W = 56,
                parameter NC = 2, parameter NCB = 1, parameter CARB = 1, parameter NBW = 2) (
  input wire clk, input wire rst_n,
  input wire mode_req, input wire [1:0] start, input wire shared_b1,
  input wire [RW:0] m0, input wire [KW:0] k0, input wire [CW:0] n0, input wire [RW:0] m1, input wire [KW:0] k1, input wire [CW:0] n1,
  input wire [1:0] a_ctx, input wire [1:0] b_ctx, input wire [TW-1:0] tag0, input wire [TW-1:0] tag1,
  input wire [1:0] stall, input wire [1:0] ordy_d,
  input wire [1:0] uref, input wire [1:0] abort, input wire [1:0] cf_op, input wire cf_part, input wire cf_axis,
  input wire [((RW > CW) ? RW : CW):0] cf_idx, input wire [7:0] cf_val, input wire [RW:0] cf_m, input wire [CW:0] cf_n,
  input wire [3:0] pos, input wire [15:0] kt0, input wire [15:0] kt1, input wire [1:0] ack
);
  reg [1:0] out_ready;
  always @(posedge clk or negedge rst_n) if (!rst_n) out_ready <= 2'b00; else out_ready <= ordy_d;
  wire [1:0] ready, busy, done, out_valid; wire mode, out_last; wire [RW-1:0] out_row; wire [C*32-1:0] out_data; wire [TW-1:0] out_tag;
  wire [RW-1:0] o1r; wire [C*32-1:0] o1d; wire o1l; wire [TW-1:0] o1t; wire [3:0] a_use, b_use;
  wire cf_ok, cf_refused; wire [1:0] st_refused, lc_fail, abt_done, slk_valid; wire [3:0] cfg_state; wire [15:0] slk_row, slk_col;
  wire [1:0] ack_ok, ack_refused; wire [3:0] prod_state; wire [31:0] ka_state;
  mx_stream_pk #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .CW(CW), .KW(KW), .PART(1), .NC(NC), .TW(TW), .W(W), .NBW(NBW), .NCB(NCB), .CARB(CARB)) dut (
    .clk(clk), .rst_n(rst_n), .wa_valid(1'b0), .wa_ctx(1'b0), .wa_first(1'b0), .wa_row({RW{1'b0}}), .wa_seg(1'b0), .wa_cnt({(KW+1){1'b0}}), .wa_data({(KMAX*16){1'b0}}),
    .wb_valid({(2*NBW){1'b0}}), .wb_ctx({(2*NBW){1'b0}}), .wb_first({(2*NBW){1'b0}}), .wb_k({(2*NBW*KW){1'b0}}), .wb_data({(2*NBW*C*16){1'b0}}),
    .mode_req(mode_req), .start(start), .shared_b1(shared_b1), .m0(m0), .k0(k0), .n0(n0), .m1(m1), .k1(k1), .n1(n1), .a_ctx(a_ctx), .b_ctx(b_ctx), .tag0(tag0), .tag1(tag1),
    .ready(ready), .busy(busy), .done(done), .mode(mode), .stall(stall),
    .out_valid(out_valid), .out_ready(out_ready), .out_row(out_row), .out_data(out_data), .out_last(out_last), .out_tag(out_tag),
    .out1_row(o1r), .out1_data(o1d), .out1_last(o1l), .out1_tag(o1t), .a_use(a_use), .b_use(b_use),
    .uref(uref), .abort(abort), .cf_op(cf_op), .cf_part(cf_part), .cf_axis(cf_axis), .cf_idx(cf_idx), .cf_val(cf_val), .cf_m(cf_m), .cf_n(cf_n),
    .cf_ok(cf_ok), .cf_refused(cf_refused), .st_refused(st_refused), .lc_fail(lc_fail), .abt_done(abt_done), .cfg_state(cfg_state), .slk_valid(slk_valid), .slk_row(slk_row), .slk_col(slk_col),
    .pos(pos), .kt0(kt0), .kt1(kt1), .ack(ack), .ack_ok(ack_ok), .ack_refused(ack_refused), .prod_state(prod_state), .ka_state(ka_state));
  reg init = 1'b1;
  always @(posedge clk) init <= 1'b0;
  always @(posedge clk) begin
`ifdef PD_RST_FREE
    a_reset: assume (!init || !rst_n);
`else
    a_reset: assume (rst_n == !init);
`endif
`ifndef P1_NOSHAPE
    a_shape0: assume (!start[0] || (m0 >= 1 && m0 <= (mode_req ? R / 2 : R) && k0 >= 1 && k0 <= KMAX && n0 >= 1 && n0 <= C));
    a_shape1: assume (!start[1] || (m1 >= 1 && m1 <= R / 2 && k1 >= 1 && k1 <= KMAX && n1 >= 1 && n1 <= C));
`endif
`ifdef S3_NOABORT
    a_noabort: assume (abort == 2'b00);
`endif
  end
endmodule
