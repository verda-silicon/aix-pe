// PE-2 Stage 4.2 (docs/283, M-11 part B and the reduction of part A): ONE-STEP UNWINDING of SPLIT partition independence. Two copies u0, u1 of ENG-P (each with the
// established lifecycle list and the drain lemma S42_DR assumed, through its instrumented copy) in SPLIT, from two ARBITRARY states that agree on the observed partition
// P's state (assumed in cycle 0 by formal/pe2_s42/m11u_obs.sv, which the runner inserts; the other partition Q's state, the arbiter pointer and the unused cut-row stage
// are free and independent in the two copies). Inputs:
//   P's own inputs                      EQUAL in the two copies (starts and their fields, references flag, position, declared K, abort, acknowledgment, stall, output ready;
//                                       for P = 1 also shared_b1)
//   the configuration-action bus         an action FOR P is presented identically in both copies; anything else on the bus (an action for Q, or none) is free per copy
//   the operand write ports              writes whose destination is P's (A rows of P's half; for P = 0 buffer B0; for P = 1 buffers B1 and B0, the B0 shared through
//                                       shared_b1) are EQUAL; every other write is free per copy (D-3: the loader's destination selection and the a_use / b_use interlock
//                                       are UPSTREAM obligations; this model takes the loader's ownership of destinations as the stated environment assumption)
//   Q's inputs                          FREE and independent per copy: any product, abort, fault, acknowledgment, configuration, backpressure, stall of Q
//   mode request                        1 in both (SPLIT, no mode change: a mode change is a boundary of both partitions, M11-L2)
//   the converter grant                  the observer ASSUMES P's out_valid equal in the two copies: the grant schedule of P is held fixed (timing interference through the
//                                       shared converter is the only remaining channel, and it is exactly this one)
// Asserted by the observer: P's state equal in cycle 1, P's outputs equal in cycles 0 and 1 (P's out_valid is assumed equal, so its comparison is trivial; the converter
// scale of P's served row is not an output here: it is a function of P's compared state - snapshots, references, slot and drain pointer). B0 use (b_use[1:0]) is the union of
// both partitions and is not compared for P = 0. By induction over cycles this is: two executions with the same P input sequence
// and the same P grant schedule have equal P state and outputs forever, whatever Q does. Verification harness: no functional RTL.
module m11u_top #(parameter R = 4, parameter C = 4, parameter KMAX = 4, parameter RW = 3, parameter CW = 3, parameter KW = 3, parameter TW = 8, parameter W = 56,
                  parameter NC = 2, parameter NCB = 1, parameter CARB = 1, parameter NBW = 2, parameter P = 0) (
  input wire clk,
  input wire [1:0] start_a, start_b, input wire shared_b1_a, shared_b1_b,
  input wire [RW:0] m0_a, m0_b, m1_a, m1_b, input wire [KW:0] k0_a, k0_b, k1_a, k1_b, input wire [CW:0] n0_a, n0_b, n1_a, n1_b,
  input wire [1:0] a_ctx_a, a_ctx_b, b_ctx_a, b_ctx_b, input wire [TW-1:0] tag0_a, tag0_b, tag1_a, tag1_b,
  input wire [1:0] stall_a, stall_b, out_ready_a, out_ready_b,
  input wire [1:0] uref_a, uref_b, abort_a, abort_b, cf_op_a, cf_op_b, input wire cf_part_a, cf_part_b, cf_axis_a, cf_axis_b,
  input wire [((RW > CW) ? RW : CW):0] cf_idx_a, cf_idx_b, input wire [7:0] cf_val_a, cf_val_b, input wire [RW:0] cf_m_a, cf_m_b, input wire [CW:0] cf_n_a, cf_n_b,
  input wire [3:0] pos_a, pos_b, input wire [15:0] kt0_a, kt0_b, kt1_a, kt1_b, input wire [1:0] ack_a, ack_b,
  input wire wa_valid_a, wa_valid_b, wa_ctx_a, wa_ctx_b, wa_first_a, wa_first_b, input wire [RW-1:0] wa_row_a, wa_row_b, input wire wa_seg_a, wa_seg_b,
  input wire [KW:0] wa_cnt_a, wa_cnt_b, input wire [KMAX*16-1:0] wa_data_a, wa_data_b,
  input wire [2*NBW-1:0] wb_valid_a, wb_valid_b, wb_ctx_a, wb_ctx_b, wb_first_a, wb_first_b, input wire [2*NBW*KW-1:0] wb_k_a, wb_k_b, input wire [2*NBW*C*16-1:0] wb_data_a, wb_data_b
);
  localparam H = R / 2;
  wire rst_n = 1'b1;
  wire [1:0] rdy [0:1], bsy [0:1], dn [0:1], ov [0:1]; wire md [0:1], ol [0:1], o1l [0:1]; wire [RW-1:0] orow [0:1], o1r [0:1]; wire [TW-1:0] ot [0:1], o1t [0:1]; wire [3:0] au [0:1], bu [0:1];
  wire [C*32-1:0] od [0:1], o1d [0:1]; wire cfok [0:1], cfrf [0:1]; wire [1:0] str [0:1], lcf [0:1], abd [0:1], slv [0:1], acko [0:1], ackr [0:1]; wire [3:0] cfs [0:1], prs [0:1];
  wire [15:0] slr [0:1], slc [0:1]; wire [31:0] kas [0:1];
  mx_stream_p #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .CW(CW), .KW(KW), .PART(1), .NC(NC), .TW(TW), .W(W), .NBW(NBW), .NCB(NCB), .CARB(CARB)) u0 (
    .clk(clk), .rst_n(rst_n), .wa_valid(wa_valid_a), .wa_ctx(wa_ctx_a), .wa_first(wa_first_a), .wa_row(wa_row_a), .wa_seg(wa_seg_a), .wa_cnt(wa_cnt_a), .wa_data(wa_data_a),
    .wb_valid(wb_valid_a), .wb_ctx(wb_ctx_a), .wb_first(wb_first_a), .wb_k(wb_k_a), .wb_data(wb_data_a),
    .mode_req(1'b1), .start(start_a), .shared_b1(shared_b1_a), .m0(m0_a), .k0(k0_a), .n0(n0_a), .m1(m1_a), .k1(k1_a), .n1(n1_a), .a_ctx(a_ctx_a), .b_ctx(b_ctx_a), .tag0(tag0_a), .tag1(tag1_a),
    .ready(rdy[0]), .busy(bsy[0]), .done(dn[0]), .mode(md[0]), .stall(stall_a), .out_valid(ov[0]), .out_ready(out_ready_a), .out_row(orow[0]), .out_data(od[0]), .out_last(ol[0]), .out_tag(ot[0]),
    .out1_row(o1r[0]), .out1_data(o1d[0]), .out1_last(o1l[0]), .out1_tag(o1t[0]), .a_use(au[0]), .b_use(bu[0]),
    .uref(uref_a), .abort(abort_a), .cf_op(cf_op_a), .cf_part(cf_part_a), .cf_axis(cf_axis_a), .cf_idx(cf_idx_a), .cf_val(cf_val_a), .cf_m(cf_m_a), .cf_n(cf_n_a),
    .cf_ok(cfok[0]), .cf_refused(cfrf[0]), .st_refused(str[0]), .lc_fail(lcf[0]), .abt_done(abd[0]), .cfg_state(cfs[0]), .slk_valid(slv[0]), .slk_row(slr[0]), .slk_col(slc[0]),
    .pos(pos_a), .kt0(kt0_a), .kt1(kt1_a), .ack(ack_a), .ack_ok(acko[0]), .ack_refused(ackr[0]), .prod_state(prs[0]), .ka_state(kas[0]));
  mx_stream_p #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .CW(CW), .KW(KW), .PART(1), .NC(NC), .TW(TW), .W(W), .NBW(NBW), .NCB(NCB), .CARB(CARB)) u1 (
    .clk(clk), .rst_n(rst_n), .wa_valid(wa_valid_b), .wa_ctx(wa_ctx_b), .wa_first(wa_first_b), .wa_row(wa_row_b), .wa_seg(wa_seg_b), .wa_cnt(wa_cnt_b), .wa_data(wa_data_b),
    .wb_valid(wb_valid_b), .wb_ctx(wb_ctx_b), .wb_first(wb_first_b), .wb_k(wb_k_b), .wb_data(wb_data_b),
    .mode_req(1'b1), .start(start_b), .shared_b1(shared_b1_b), .m0(m0_b), .k0(k0_b), .n0(n0_b), .m1(m1_b), .k1(k1_b), .n1(n1_b), .a_ctx(a_ctx_b), .b_ctx(b_ctx_b), .tag0(tag0_b), .tag1(tag1_b),
    .ready(rdy[1]), .busy(bsy[1]), .done(dn[1]), .mode(md[1]), .stall(stall_b), .out_valid(ov[1]), .out_ready(out_ready_b), .out_row(orow[1]), .out_data(od[1]), .out_last(ol[1]), .out_tag(ot[1]),
    .out1_row(o1r[1]), .out1_data(o1d[1]), .out1_last(o1l[1]), .out1_tag(o1t[1]), .a_use(au[1]), .b_use(bu[1]),
    .uref(uref_b), .abort(abort_b), .cf_op(cf_op_b), .cf_part(cf_part_b), .cf_axis(cf_axis_b), .cf_idx(cf_idx_b), .cf_val(cf_val_b), .cf_m(cf_m_b), .cf_n(cf_n_b),
    .cf_ok(cfok[1]), .cf_refused(cfrf[1]), .st_refused(str[1]), .lc_fail(lcf[1]), .abt_done(abd[1]), .cfg_state(cfs[1]), .slk_valid(slv[1]), .slk_row(slr[1]), .slk_col(slc[1]),
    .pos(pos_b), .kt0(kt0_b), .kt1(kt1_b), .ack(ack_b), .ack_ok(acko[1]), .ack_refused(ackr[1]), .prod_state(prs[1]), .ka_state(kas[1]));
  // P's outputs (compared by the observer through the nets below): with P not served, the shared result bus shows Q's row and is not P's
  wire cfp_a = (cf_op_a != 2'd0) && (cf_part_a == P), cfp_b = (cf_op_b != 2'd0) && (cf_part_b == P);
  wire [7:0] po_a = {rdy[0][P], bsy[0][P], acko[0][P], ackr[0][P], str[0][P], cfp_a && cfok[0], cfp_a && cfrf[0], ov[0][P]};
  wire [7:0] po_b = {rdy[1][P], bsy[1][P], acko[1][P], ackr[1][P], str[1][P], cfp_b && cfok[1], cfp_b && cfrf[1], ov[1][P]};
  wire [RW+TW:0] pbus_a = ov[0][P] ? {orow[0], ol[0], ot[0]} : 0, pbus_b = ov[1][P] ? {orow[1], ol[1], ot[1]} : 0;
  wire [1:0] ps_a = prs[0][2*P +: 2], ps_b = prs[1][2*P +: 2], cs_a = cfs[0][2*P +: 2], cs_b = cfs[1][2*P +: 2], au_a = au[0][2*P +: 2], au_b = au[1][2*P +: 2];
  wire [15:0] ka_a = kas[0][16*P +: 16], ka_b = kas[1][16*P +: 16];
  wire [1:0] bu_a = (P == 1) ? bu[0][3:2] : 2'b00, bu_b = (P == 1) ? bu[1][3:2] : 2'b00;      // b_use[1:0] reports buffer B0 for both partitions (a union): not P's alone
  wire [40+RW+TW:0] pout_a = {po_a, pbus_a, ps_a, cs_a, au_a, ka_a, bu_a}, pout_b = {po_b, pbus_b, ps_b, cs_b, au_b, ka_b, bu_b};
  wire gnt_a = ov[0][P], gnt_b = ov[1][P];
  reg init = 1'b1;
  always @(posedge clk) init <= 1'b0;
  wire wa_p_a = wa_valid_a && ((P == 0) ? (wa_row_a < H) : (wa_row_a >= H)), wa_p_b = wa_valid_b && ((P == 0) ? (wa_row_b < H) : (wa_row_b >= H));
  integer wp; reg wb_eq;
  always @* begin                                                   // writes into P's B buffers are equal: B0 (ports 0 .. NBW - 1) always, B1 (ports NBW .. 2 NBW - 1) for P = 1
    wb_eq = 1'b1;
    for (wp = 0; wp < 2*NBW; wp = wp + 1) if (wp < NBW || P == 1)
      if (wb_valid_a[wp] != wb_valid_b[wp] || (wb_valid_a[wp] && (wb_ctx_a[wp] != wb_ctx_b[wp] || wb_first_a[wp] != wb_first_b[wp] || wb_k_a[wp*KW +: KW] != wb_k_b[wp*KW +: KW] || wb_data_a[wp*C*16 +: C*16] != wb_data_b[wp*C*16 +: C*16]))) wb_eq = 1'b0;
  end
  always @(posedge clk) begin
    a_shape0: assume (!start_a[0] || (m0_a >= 1 && m0_a <= H && k0_a >= 1 && k0_a <= KMAX && n0_a >= 1 && n0_a <= C));
    a_shape0b: assume (!start_b[0] || (m0_b >= 1 && m0_b <= H && k0_b >= 1 && k0_b <= KMAX && n0_b >= 1 && n0_b <= C));
    a_shape1: assume (!start_a[1] || (m1_a >= 1 && m1_a <= H && k1_a >= 1 && k1_a <= KMAX && n1_a >= 1 && n1_a <= C));
    a_shape1b: assume (!start_b[1] || (m1_b >= 1 && m1_b <= H && k1_b >= 1 && k1_b <= KMAX && n1_b >= 1 && n1_b <= C));
    a_split: assume (md[0] && md[1]);                                // SPLIT in both copies (the mode request is 1: it stays)
    a_pin: assume (start_a[P] == start_b[P] && uref_a[P] == uref_b[P] &&
`ifndef S42_CANARY
                   abort_a[P] == abort_b[P] &&                     // NEGATIVE CONTROL (S42_CANARY): P's abort is free per copy, so P's inputs differ: the relation must fail
`endif
                    ack_a[P] == ack_b[P] && stall_a[P] == stall_b[P] && out_ready_a[P] == out_ready_b[P] &&
                   a_ctx_a[P] == a_ctx_b[P] && b_ctx_a[P] == b_ctx_b[P] && pos_a[2*P +: 2] == pos_b[2*P +: 2] &&
                   ((P == 0) ? (m0_a == m0_b && k0_a == k0_b && n0_a == n0_b && tag0_a == tag0_b && kt0_a == kt0_b)
                             : (m1_a == m1_b && k1_a == k1_b && n1_a == n1_b && tag1_a == tag1_b && kt1_a == kt1_b && shared_b1_a == shared_b1_b)));
    a_pcf: assume (cfp_a == cfp_b && (!cfp_a || (cf_op_a == cf_op_b && cf_axis_a == cf_axis_b && cf_idx_a == cf_idx_b && cf_val_a == cf_val_b && cf_m_a == cf_m_b && cf_n_a == cf_n_b)));
    a_pwa: assume (wa_p_a == wa_p_b && (!wa_p_a || (wa_ctx_a == wa_ctx_b && wa_first_a == wa_first_b && wa_row_a == wa_row_b && wa_seg_a == wa_seg_b && wa_cnt_a == wa_cnt_b && wa_data_a == wa_data_b)));
    a_pwb: assume (wb_eq);
    a_wrow: assume ((!wa_valid_a || wa_row_a < R) && (!wa_valid_b || wa_row_b < R));      // (review R-7 finding 2) the loader writes rows of the array only: E2 does not range-check wa_row, a row >= R would alias into the other context
    if (!init) c_qact: cover (abort_a[1-P] && !abort_b[1-P] && ps_a == 2'd1);          // Q aborted in one copy only while P has a live product
  end
endmodule
