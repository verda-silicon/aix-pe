// PE-2 Stage 4.1 (docs/275 T4; criteria M-7 and the refusal part of M-4): TWO-RUN relation of ENG-P. Copy A (u0) gets the inputs; copy B (u1) gets the same inputs with every
// REFUSED or NOT-READY start, every REFUSED configuration action and every REFUSED acknowledgment removed (presented as nothing). Compared by formal/pe2_s4/pm_obs.sv: every
// register of the two copies equal in every cycle (the unreset data registers from a common arbitrary start, asserted in every cycle). S4_RELCANARY: copy B also loses ACCEPTED
// configuration actions (negative control of the relation). Covers: each refusal class occurs. Verification harness: no functional RTL.
module pm_top #(parameter R = 4, parameter C = 4, parameter KMAX = 4, parameter RW = 3, parameter CW = 3, parameter KW = 3, parameter TW = 8, parameter W = 56,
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
  wire [1:0] A_st_ref, A_ack_ok, A_ack_ref, B_start, B_ack; wire A_cf_ok, A_cf_ref; wire [1:0] B_cfop;
`ifdef S4_RELCANARY
  assign B_cfop = (A_cf_ref || A_cf_ok) ? 2'b00 : cf_op;          // NEGATIVE CONTROL of the relation: an ACCEPTED action is removed as well
`else
  assign B_cfop = A_cf_ref ? 2'b00 : cf_op;                         // copy B: a REFUSED configuration action is not presented
`endif
  assign B_start = start & rdy[0] & ~A_st_ref;                      // copy B: a refused or not-ready start is not presented
  assign B_ack = ack & A_ack_ok;                                    // copy B: a refused acknowledgment is not presented

  reg [1:0] out_ready;
  always @(posedge clk or negedge rst_n) if (!rst_n) out_ready <= 2'b00; else out_ready <= ordy_d;
  wire [1:0] rdy [0:1], bsy [0:1], dn [0:1], ov [0:1]; wire md [0:1], ol [0:1], o1l [0:1]; wire [RW-1:0] orow [0:1], o1r [0:1]; wire [TW-1:0] ot [0:1], o1t [0:1]; wire [3:0] au [0:1], bu [0:1];
  wire [C*32-1:0] od0, od1, o1d0, o1d1;
  mx_stream_p #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .CW(CW), .KW(KW), .PART(1), .NC(NC), .TW(TW), .W(W), .NBW(NBW), .NCB(NCB), .CARB(CARB)) u0 (
    .clk(clk), .rst_n(rst_n), .wa_valid(1'b0), .wa_ctx(1'b0), .wa_first(1'b0), .wa_row({RW{1'b0}}), .wa_seg(1'b0), .wa_cnt({(KW+1){1'b0}}), .wa_data({(KMAX*16){1'b0}}),
    .wb_valid({(2*NBW){1'b0}}), .wb_ctx({(2*NBW){1'b0}}), .wb_first({(2*NBW){1'b0}}), .wb_k({(2*NBW*KW){1'b0}}), .wb_data({(2*NBW*C*16){1'b0}}),
    .mode_req(mode_req), .start(start), .shared_b1(shared_b1), .m0(m0), .k0(k0), .n0(n0), .m1(m1), .k1(k1), .n1(n1), .a_ctx(a_ctx), .b_ctx(b_ctx), .tag0(tag0), .tag1(tag1),
    .ready(rdy[0]), .busy(bsy[0]), .done(dn[0]), .mode(md[0]), .stall(stall), .out_valid(ov[0]), .out_ready(out_ready), .out_row(orow[0]), .out_data(od0), .out_last(ol[0]), .out_tag(ot[0]),
    .out1_row(o1r[0]), .out1_data(o1d0), .out1_last(o1l[0]), .out1_tag(o1t[0]), .a_use(au[0]), .b_use(bu[0]),
    .uref(uref), .abort(abort), .cf_op(cf_op), .cf_part(cf_part), .cf_axis(cf_axis), .cf_idx(cf_idx), .cf_val(cf_val), .cf_m(cf_m), .cf_n(cf_n),
    .cf_ok(A_cf_ok), .cf_refused(A_cf_ref), .st_refused(A_st_ref), .lc_fail(), .abt_done(), .cfg_state(), .slk_valid(), .slk_row(), .slk_col(),
    .pos(pos), .kt0(kt0), .kt1(kt1), .ack(ack), .ack_ok(A_ack_ok), .ack_refused(A_ack_ref), .prod_state(), .ka_state());
  mx_stream_p #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .CW(CW), .KW(KW), .PART(1), .NC(NC), .TW(TW), .W(W), .NBW(NBW), .NCB(NCB), .CARB(CARB)) u1 (
    .clk(clk), .rst_n(rst_n), .wa_valid(1'b0), .wa_ctx(1'b0), .wa_first(1'b0), .wa_row({RW{1'b0}}), .wa_seg(1'b0), .wa_cnt({(KW+1){1'b0}}), .wa_data({(KMAX*16){1'b0}}),
    .wb_valid({(2*NBW){1'b0}}), .wb_ctx({(2*NBW){1'b0}}), .wb_first({(2*NBW){1'b0}}), .wb_k({(2*NBW*KW){1'b0}}), .wb_data({(2*NBW*C*16){1'b0}}),
    .mode_req(mode_req), .start(B_start), .shared_b1(shared_b1), .m0(m0), .k0(k0), .n0(n0), .m1(m1), .k1(k1), .n1(n1), .a_ctx(a_ctx), .b_ctx(b_ctx), .tag0(tag0), .tag1(tag1),
    .ready(rdy[1]), .busy(bsy[1]), .done(dn[1]), .mode(md[1]), .stall(stall), .out_valid(ov[1]), .out_ready(out_ready), .out_row(orow[1]), .out_data(od1), .out_last(ol[1]), .out_tag(ot[1]),
    .out1_row(o1r[1]), .out1_data(o1d1), .out1_last(o1l[1]), .out1_tag(o1t[1]), .a_use(au[1]), .b_use(bu[1]),
    .uref(uref), .abort(abort), .cf_op(B_cfop), .cf_part(cf_part), .cf_axis(cf_axis), .cf_idx(cf_idx), .cf_val(cf_val), .cf_m(cf_m), .cf_n(cf_n),
    .cf_ok(), .cf_refused(), .st_refused(), .lc_fail(), .abt_done(), .cfg_state(), .slk_valid(), .slk_row(), .slk_col(),
    .pos(pos), .kt0(kt0), .kt1(kt1), .ack(B_ack), .ack_ok(), .ack_refused(), .prod_state(), .ka_state());
  reg init = 1'b1;
  always @(posedge clk) init <= 1'b0;
  always @(posedge clk) begin
    a_reset: assume (!init || !rst_n);                             // reset in the first cycle, free afterwards
    a_shape0: assume (!start[0] || (m0 >= 1 && m0 <= (mode_req ? R / 2 : R) && k0 >= 1 && k0 <= KMAX && n0 >= 1 && n0 <= C));
    a_shape1: assume (!start[1] || (m1 >= 1 && m1 <= R / 2 && k1 >= 1 && k1 <= KMAX && n1 >= 1 && n1 <= C));
    if (rst_n) begin
      c_rel_start: cover (A_st_ref[0]);                              // each refusal class occurs: a refused start
      c_rel_cf:    cover (A_cf_ref);                                 // a refused configuration action
      c_rel_ack:   cover (A_ack_ref[0]);                             // a refused acknowledgment
      c_rel_nr:    cover (start[0] && !rdy[0][0]);                   // a not-ready start of partition 0
    end
  end
endmodule
