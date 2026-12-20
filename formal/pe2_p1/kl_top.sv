// PE-2 Stage 4.9 P1a (owner's decision docs/317; preregistration docs/318): the TWO-COPY environment of the D-K' evidence KL-1 and KL-2. Built from
// formal/pe2_s4/fc_top_p.sv (its ports, its registered out_ready, its tied operand write ports, its engine connection; checked by tests/unit/test_pe2_p1_plan.py): two
// engine copies u0, u1 share every input. Exactly one of:
//   P1_KL1   u0 = E2 (mx_stream_p), u1 = the D-K' intermediate (mx_stream_pk), the same starts, NA-K assumed (a_shape0 / a_shape1 of fc_top_p.sv unchanged): legal-shape
//            cycle identity with E2 (KL-1)
//   P1_KL2   u0 = u1 = mx_stream_pk; u1 sees only the starts whose shape is legal (start & lg); no shape assumption: refusal and frame (KL-2)
//   P1_KL2C  as P1_KL2 with u0 = u1 = E2: the control (E2 accepts an illegal non-reference SINGLE, so the frame or the refusal must fail)
// lg[p]: the start of p is inside the NA-K domain (the predicate text of fc_top_p.sv lines 40-41). The observer formal/pe2_p1/kl_obs.sv is inserted by the runner.
// Verification harness: no functional RTL.
`ifdef P1_KL1
`define KLU0 mx_stream_p
`define KLU1 mx_stream_pk
`endif
`ifdef P1_KL2
`define KLU0 mx_stream_pk
`define KLU1 mx_stream_pk
`endif
`ifdef P1_KL2C
`define KLU0 mx_stream_p
`define KLU1 mx_stream_p
`endif
module kl_top #(parameter R = 4, parameter C = 4, parameter KMAX = 4, parameter RW = 3, parameter CW = 3, parameter KW = 3, parameter TW = 8, parameter W = 56,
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
  wire [1:0] lg = {(m1 >= 1 && m1 <= R / 2 && k1 >= 1 && k1 <= KMAX && n1 >= 1 && n1 <= C), (m0 >= 1 && m0 <= (mode_req ? R / 2 : R) && k0 >= 1 && k0 <= KMAX && n0 >= 1 && n0 <= C)};
`ifdef P1_KL1
  wire [1:0] start_b = start;
`else
  wire [1:0] start_b = start & lg;
`endif
  wire [1:0] ready_a, busy_a, done_a, out_valid_a; wire mode_a, out_last_a; wire [RW-1:0] out_row_a; wire [C*32-1:0] out_data_a; wire [TW-1:0] out_tag_a;
  wire [RW-1:0] o1r_a; wire [C*32-1:0] o1d_a; wire o1l_a; wire [TW-1:0] o1t_a; wire [3:0] a_use_a, b_use_a;
  wire cf_ok_a, cf_refused_a; wire [1:0] st_refused_a, lc_fail_a, abt_done_a, slk_valid_a; wire [3:0] cfg_state_a; wire [15:0] slk_row_a, slk_col_a;
  wire [1:0] ack_ok_a, ack_refused_a; wire [3:0] prod_state_a; wire [31:0] ka_state_a;
  wire [1:0] ready_b, busy_b, done_b, out_valid_b; wire mode_b, out_last_b; wire [RW-1:0] out_row_b; wire [C*32-1:0] out_data_b; wire [TW-1:0] out_tag_b;
  wire [RW-1:0] o1r_b; wire [C*32-1:0] o1d_b; wire o1l_b; wire [TW-1:0] o1t_b; wire [3:0] a_use_b, b_use_b;
  wire cf_ok_b, cf_refused_b; wire [1:0] st_refused_b, lc_fail_b, abt_done_b, slk_valid_b; wire [3:0] cfg_state_b; wire [15:0] slk_row_b, slk_col_b;
  wire [1:0] ack_ok_b, ack_refused_b; wire [3:0] prod_state_b; wire [31:0] ka_state_b;
  `KLU0 #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .CW(CW), .KW(KW), .PART(1), .NC(NC), .TW(TW), .W(W), .NBW(NBW), .NCB(NCB), .CARB(CARB)) u0 (
    .clk(clk), .rst_n(rst_n), .wa_valid(1'b0), .wa_ctx(1'b0), .wa_first(1'b0), .wa_row({RW{1'b0}}), .wa_seg(1'b0), .wa_cnt({(KW+1){1'b0}}), .wa_data({(KMAX*16){1'b0}}),
    .wb_valid({(2*NBW){1'b0}}), .wb_ctx({(2*NBW){1'b0}}), .wb_first({(2*NBW){1'b0}}), .wb_k({(2*NBW*KW){1'b0}}), .wb_data({(2*NBW*C*16){1'b0}}),
    .mode_req(mode_req), .start(start), .shared_b1(shared_b1), .m0(m0), .k0(k0), .n0(n0), .m1(m1), .k1(k1), .n1(n1), .a_ctx(a_ctx), .b_ctx(b_ctx), .tag0(tag0), .tag1(tag1),
    .ready(ready_a), .busy(busy_a), .done(done_a), .mode(mode_a), .stall(stall),
    .out_valid(out_valid_a), .out_ready(out_ready), .out_row(out_row_a), .out_data(out_data_a), .out_last(out_last_a), .out_tag(out_tag_a),
    .out1_row(o1r_a), .out1_data(o1d_a), .out1_last(o1l_a), .out1_tag(o1t_a), .a_use(a_use_a), .b_use(b_use_a),
    .uref(uref), .abort(abort), .cf_op(cf_op), .cf_part(cf_part), .cf_axis(cf_axis), .cf_idx(cf_idx), .cf_val(cf_val), .cf_m(cf_m), .cf_n(cf_n),
    .cf_ok(cf_ok_a), .cf_refused(cf_refused_a), .st_refused(st_refused_a), .lc_fail(lc_fail_a), .abt_done(abt_done_a), .cfg_state(cfg_state_a), .slk_valid(slk_valid_a), .slk_row(slk_row_a), .slk_col(slk_col_a),
    .pos(pos), .kt0(kt0), .kt1(kt1), .ack(ack), .ack_ok(ack_ok_a), .ack_refused(ack_refused_a), .prod_state(prod_state_a), .ka_state(ka_state_a));
  `KLU1 #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .CW(CW), .KW(KW), .PART(1), .NC(NC), .TW(TW), .W(W), .NBW(NBW), .NCB(NCB), .CARB(CARB)) u1 (
    .clk(clk), .rst_n(rst_n), .wa_valid(1'b0), .wa_ctx(1'b0), .wa_first(1'b0), .wa_row({RW{1'b0}}), .wa_seg(1'b0), .wa_cnt({(KW+1){1'b0}}), .wa_data({(KMAX*16){1'b0}}),
    .wb_valid({(2*NBW){1'b0}}), .wb_ctx({(2*NBW){1'b0}}), .wb_first({(2*NBW){1'b0}}), .wb_k({(2*NBW*KW){1'b0}}), .wb_data({(2*NBW*C*16){1'b0}}),
    .mode_req(mode_req), .start(start_b), .shared_b1(shared_b1), .m0(m0), .k0(k0), .n0(n0), .m1(m1), .k1(k1), .n1(n1), .a_ctx(a_ctx), .b_ctx(b_ctx), .tag0(tag0), .tag1(tag1),
    .ready(ready_b), .busy(busy_b), .done(done_b), .mode(mode_b), .stall(stall),
    .out_valid(out_valid_b), .out_ready(out_ready), .out_row(out_row_b), .out_data(out_data_b), .out_last(out_last_b), .out_tag(out_tag_b),
    .out1_row(o1r_b), .out1_data(o1d_b), .out1_last(o1l_b), .out1_tag(o1t_b), .a_use(a_use_b), .b_use(b_use_b),
    .uref(uref), .abort(abort), .cf_op(cf_op), .cf_part(cf_part), .cf_axis(cf_axis), .cf_idx(cf_idx), .cf_val(cf_val), .cf_m(cf_m), .cf_n(cf_n),
    .cf_ok(cf_ok_b), .cf_refused(cf_refused_b), .st_refused(st_refused_b), .lc_fail(lc_fail_b), .abt_done(abt_done_b), .cfg_state(cfg_state_b), .slk_valid(slk_valid_b), .slk_row(slk_row_b), .slk_col(slk_col_b),
    .pos(pos), .kt0(kt0), .kt1(kt1), .ack(ack), .ack_ok(ack_ok_b), .ack_refused(ack_refused_b), .prod_state(prod_state_b), .ka_state(ka_state_b));
  // no reset assumption: rst_n is a free input shared by both copies (the observer assumes equal states in cycle 0, any equal pair, so the check is not from reset)
`ifdef P1_KL1
  always @(posedge clk) begin
    a_shape0: assume (!start[0] || (m0 >= 1 && m0 <= (mode_req ? R / 2 : R) && k0 >= 1 && k0 <= KMAX && n0 >= 1 && n0 <= C));
    a_shape1: assume (!start[1] || (m1 >= 1 && m1 <= R / 2 && k1 >= 1 && k1 <= KMAX && n1 >= 1 && n1 <= C));
  end
`endif
endmodule
