// PE-2 Stage 4.4 (docs/290 section 2, docs/287 section 4; M-7 at 16 x 16): the masked-input ONE-TRANSITION relation of formal/pe2_s42/rel1_top.sv (lemma M7-L1), unchanged
// in its masks, with the operand write ports LIVE and SHARED: both copies receive the same writes (writes are not refused or masked inputs; the Stage 4.2 model tied them to
// zero). Copy u0 (A) gets the inputs; copy u1 (B) the same inputs with every REFUSED or NOT-READY start, every REFUSED configuration action and every REFUSED acknowledgment
// removed. The observer formal/pe2_s44/m7_obs.sv (inserted by tools/pe2_s44_m7.py) assumes the two copies' states equal in cycle 0 and asserts ONE component in cycle 1
// (S44_M7_CTL / _MEM / _ARR / _BUF) or the state-function outputs in cycle 0 (S44_M7_OUT). The refusal diagnostics cf_refused, st_refused, ack_refused differ by construction
// (the response to a masked input) and are never compared. S44_M7_CANARY: B also loses ACCEPTED configuration actions (negative control; it must fail on STATE).
// Verification harness: no functional RTL.
// Stage 4.4 review (M-7 finding F1): the operand write ports are TIED TO ZERO in both copies, as in the target relation M7-T (formal/pe2_s4/rel_top.sv) and in the
// lifecycle proof e2_lc2 (formal/pe2_s4/fc_top_p.sv): the assumed lifecycle list is established only for that environment. The port list is kept, unused.
module m7_top #(parameter R = 4, parameter C = 4, parameter KMAX = 4, parameter RW = 3, parameter CW = 3, parameter KW = 3, parameter TW = 8, parameter W = 56,
                parameter NC = 2, parameter NCB = 1, parameter CARB = 1, parameter NBW = 2, parameter OW = 98 + 2*(RW + 1 + TW)) (
  input wire clk,
  input wire mode_req, input wire [1:0] start, input wire shared_b1,
  input wire [RW:0] m0, input wire [KW:0] k0, input wire [CW:0] n0, input wire [RW:0] m1, input wire [KW:0] k1, input wire [CW:0] n1,
  input wire [1:0] a_ctx, input wire [1:0] b_ctx, input wire [TW-1:0] tag0, input wire [TW-1:0] tag1,
  input wire [1:0] stall, input wire [1:0] out_ready,
  input wire [1:0] uref, input wire [1:0] abort, input wire [1:0] cf_op, input wire cf_part, input wire cf_axis,
  input wire [((RW > CW) ? RW : CW):0] cf_idx, input wire [7:0] cf_val, input wire [RW:0] cf_m, input wire [CW:0] cf_n,
  input wire [3:0] pos, input wire [15:0] kt0, input wire [15:0] kt1, input wire [1:0] ack,
  input wire wa_valid, input wire wa_ctx, input wire wa_first, input wire [RW-1:0] wa_row, input wire wa_seg, input wire [KW:0] wa_cnt, input wire [KMAX*16-1:0] wa_data,
  input wire [2*NBW-1:0] wb_valid, input wire [2*NBW-1:0] wb_ctx, input wire [2*NBW-1:0] wb_first, input wire [2*NBW*KW-1:0] wb_k, input wire [2*NBW*C*16-1:0] wb_data
);
  wire [1:0] A_st_ref, A_ack_ok, A_ack_ref, B_start, B_ack; wire A_cf_ok, A_cf_ref; wire [1:0] B_cfop;
`ifdef S44_M7_CANARY
  assign B_cfop = (A_cf_ref || A_cf_ok) ? 2'b00 : cf_op;          // NEGATIVE CONTROL of the relation: an ACCEPTED action is removed as well
`else
  assign B_cfop = A_cf_ref ? 2'b00 : cf_op;                         // copy B: a REFUSED configuration action is not presented
`endif
  assign B_start = start & rdy[0] & ~A_st_ref;                      // copy B: a refused or not-ready start is not presented
  assign B_ack = ack & A_ack_ok;                                    // copy B: a refused acknowledgment is not presented

  wire rst_n = 1'b1;                                                // no reset: from an arbitrary state
  wire [1:0] rdy [0:1], bsy [0:1], dn [0:1], ov [0:1]; wire md [0:1], ol [0:1], o1l [0:1]; wire [RW-1:0] orow [0:1], o1r [0:1]; wire [TW-1:0] ot [0:1], o1t [0:1]; wire [3:0] au [0:1], bu [0:1];
  wire [C*32-1:0] od0, od1, o1d0, o1d1; wire B_cf_ok; wire [1:0] B_ack_ok, lcf [0:1], abd [0:1], slv [0:1]; wire [3:0] cfs [0:1], prs [0:1]; wire [15:0] slr [0:1], slc [0:1]; wire [31:0] kas [0:1];
  // compared outputs (the refusal diagnostics cf_refused, st_refused, ack_refused differ by construction and are not compared; out_data is free on the abstraction)
  wire [OW-1:0] out_a = {rdy[0], bsy[0], dn[0], ov[0], md[0], orow[0], ol[0], ot[0], o1r[0], o1l[0], o1t[0], au[0], bu[0], A_cf_ok, A_ack_ok, lcf[0], abd[0], cfs[0], slv[0], slr[0], slc[0], prs[0], kas[0]};
  wire [OW-1:0] out_b = {rdy[1], bsy[1], dn[1], ov[1], md[1], orow[1], ol[1], ot[1], o1r[1], o1l[1], o1t[1], au[1], bu[1], B_cf_ok, B_ack_ok, lcf[1], abd[1], cfs[1], slv[1], slr[1], slc[1], prs[1], kas[1]};
  mx_stream_p #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .CW(CW), .KW(KW), .PART(1), .NC(NC), .TW(TW), .W(W), .NBW(NBW), .NCB(NCB), .CARB(CARB)) u0 (
    .clk(clk), .rst_n(rst_n), .wa_valid(1'b0), .wa_ctx(1'b0), .wa_first(1'b0), .wa_row({RW{1'b0}}), .wa_seg(1'b0), .wa_cnt({(KW+1){1'b0}}), .wa_data({(KMAX*16){1'b0}}),
    .wb_valid({(2*NBW){1'b0}}), .wb_ctx({(2*NBW){1'b0}}), .wb_first({(2*NBW){1'b0}}), .wb_k({(2*NBW*KW){1'b0}}), .wb_data({(2*NBW*C*16){1'b0}}),
    .mode_req(mode_req), .start(start), .shared_b1(shared_b1), .m0(m0), .k0(k0), .n0(n0), .m1(m1), .k1(k1), .n1(n1), .a_ctx(a_ctx), .b_ctx(b_ctx), .tag0(tag0), .tag1(tag1),
    .ready(rdy[0]), .busy(bsy[0]), .done(dn[0]), .mode(md[0]), .stall(stall), .out_valid(ov[0]), .out_ready(out_ready), .out_row(orow[0]), .out_data(od0), .out_last(ol[0]), .out_tag(ot[0]),
    .out1_row(o1r[0]), .out1_data(o1d0), .out1_last(o1l[0]), .out1_tag(o1t[0]), .a_use(au[0]), .b_use(bu[0]),
    .uref(uref), .abort(abort), .cf_op(cf_op), .cf_part(cf_part), .cf_axis(cf_axis), .cf_idx(cf_idx), .cf_val(cf_val), .cf_m(cf_m), .cf_n(cf_n),
    .cf_ok(A_cf_ok), .cf_refused(A_cf_ref), .st_refused(A_st_ref), .lc_fail(lcf[0]), .abt_done(abd[0]), .cfg_state(cfs[0]), .slk_valid(slv[0]), .slk_row(slr[0]), .slk_col(slc[0]),
    .pos(pos), .kt0(kt0), .kt1(kt1), .ack(ack), .ack_ok(A_ack_ok), .ack_refused(A_ack_ref), .prod_state(prs[0]), .ka_state(kas[0]));
  mx_stream_p #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .CW(CW), .KW(KW), .PART(1), .NC(NC), .TW(TW), .W(W), .NBW(NBW), .NCB(NCB), .CARB(CARB)) u1 (
    .clk(clk), .rst_n(rst_n), .wa_valid(1'b0), .wa_ctx(1'b0), .wa_first(1'b0), .wa_row({RW{1'b0}}), .wa_seg(1'b0), .wa_cnt({(KW+1){1'b0}}), .wa_data({(KMAX*16){1'b0}}),
    .wb_valid({(2*NBW){1'b0}}), .wb_ctx({(2*NBW){1'b0}}), .wb_first({(2*NBW){1'b0}}), .wb_k({(2*NBW*KW){1'b0}}), .wb_data({(2*NBW*C*16){1'b0}}),
    .mode_req(mode_req), .start(B_start), .shared_b1(shared_b1), .m0(m0), .k0(k0), .n0(n0), .m1(m1), .k1(k1), .n1(n1), .a_ctx(a_ctx), .b_ctx(b_ctx), .tag0(tag0), .tag1(tag1),
    .ready(rdy[1]), .busy(bsy[1]), .done(dn[1]), .mode(md[1]), .stall(stall), .out_valid(ov[1]), .out_ready(out_ready), .out_row(orow[1]), .out_data(od1), .out_last(ol[1]), .out_tag(ot[1]),
    .out1_row(o1r[1]), .out1_data(o1d1), .out1_last(o1l[1]), .out1_tag(o1t[1]), .a_use(au[1]), .b_use(bu[1]),
    .uref(uref), .abort(abort), .cf_op(B_cfop), .cf_part(cf_part), .cf_axis(cf_axis), .cf_idx(cf_idx), .cf_val(cf_val), .cf_m(cf_m), .cf_n(cf_n),
    .cf_ok(B_cf_ok), .cf_refused(), .st_refused(), .lc_fail(lcf[1]), .abt_done(abd[1]), .cfg_state(cfs[1]), .slk_valid(slv[1]), .slk_row(slr[1]), .slk_col(slc[1]),
    .pos(pos), .kt0(kt0), .kt1(kt1), .ack(B_ack), .ack_ok(B_ack_ok), .ack_refused(), .prod_state(prs[1]), .ka_state(kas[1]));
  reg init = 1'b1;
  always @(posedge clk) init <= 1'b0;
  always @(posedge clk) begin
    a_shape0: assume (!start[0] || (m0 >= 1 && m0 <= (mode_req ? R / 2 : R) && k0 >= 1 && k0 <= KMAX && n0 >= 1 && n0 <= C));
    a_shape1: assume (!start[1] || (m1 >= 1 && m1 <= R / 2 && k1 >= 1 && k1 <= KMAX && n1 >= 1 && n1 <= C));
  end
endmodule
