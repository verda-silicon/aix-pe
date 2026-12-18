// PE-2 Stage 3 (docs/227, obligation F-1; acceptance A-3): PRODUCT MACHINE of the existing engine rtl/matrix/mx_stream.v (u0, pinned, unmodified) and the refined engine
// rtl/matrix/mx_stream_r.v TIED OFF (u1: every refinement input at zero), on the control abstraction (formal/pe2_pd/stubs.sv: valid / first pipeline kept, data free).
// Same inputs to both. This file holds the two instances and the environment assumptions. The comparison is made by the observer formal/pe2_s3/f1_obs.sv, which
// tools/pe2_s3_formal.py connects to the FLATTENED model by one inserted cell (Yosys has no hierarchical references into an instance; the recipe is that of the recorded
// correspondence checks, tools/pe2_fr.py): every control output equal; every pair of corresponding control registers equal; the refinement's own registers of u1 at
// their reset values. The tool lists EVERY register of u0 and refuses to build the model unless each one is either compared or is a named data register (operand
// buffers, exponent maxima and their snapshots: arbitrary and independent in the two instances, reaching only data that the abstraction leaves free).
// Verification harness: no functional RTL.
module f1_top #(parameter R = 4, parameter C = 4, parameter KMAX = 4, parameter RW = 3, parameter CW = 3, parameter KW = 3, parameter TW = 8, parameter W = 56,
                parameter NC = 2, parameter NCB = 1, parameter CARB = 1, parameter NBW = 2) (
  input wire clk, input wire rst_n,
  input wire mode_req, input wire [1:0] start, input wire shared_b1,
  input wire [RW:0] m0, input wire [KW:0] k0, input wire [CW:0] n0, input wire [RW:0] m1, input wire [KW:0] k1, input wire [CW:0] n1,
  input wire [1:0] a_ctx, input wire [1:0] b_ctx, input wire [TW-1:0] tag0, input wire [TW-1:0] tag1,
  input wire [1:0] stall, input wire [1:0] ordy_d
);
  reg [1:0] out_ready;
  always @(posedge clk or negedge rst_n) if (!rst_n) out_ready <= 2'b00; else out_ready <= ordy_d;
  wire [1:0] rdy [0:1], bsy [0:1], dn [0:1], ov [0:1]; wire md [0:1], ol [0:1], o1l [0:1]; wire [RW-1:0] orow [0:1], o1r [0:1]; wire [TW-1:0] ot [0:1], o1t [0:1]; wire [3:0] au [0:1], bu [0:1];
  wire [C*32-1:0] od0, od1, o1d0, o1d1;
  mx_stream #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .CW(CW), .KW(KW), .PART(1), .NC(NC), .TW(TW), .W(W), .NBW(NBW), .NCB(NCB), .CARB(CARB)) u0 (
    .clk(clk), .rst_n(rst_n), .wa_valid(1'b0), .wa_ctx(1'b0), .wa_first(1'b0), .wa_row({RW{1'b0}}), .wa_seg(1'b0), .wa_cnt({(KW+1){1'b0}}), .wa_data({(KMAX*16){1'b0}}),
    .wb_valid({(2*NBW){1'b0}}), .wb_ctx({(2*NBW){1'b0}}), .wb_first({(2*NBW){1'b0}}), .wb_k({(2*NBW*KW){1'b0}}), .wb_data({(2*NBW*C*16){1'b0}}),
    .mode_req(mode_req), .start(start), .shared_b1(shared_b1), .m0(m0), .k0(k0), .n0(n0), .m1(m1), .k1(k1), .n1(n1), .a_ctx(a_ctx), .b_ctx(b_ctx), .tag0(tag0), .tag1(tag1),
    .ready(rdy[0]), .busy(bsy[0]), .done(dn[0]), .mode(md[0]), .stall(stall), .out_valid(ov[0]), .out_ready(out_ready), .out_row(orow[0]), .out_data(od0), .out_last(ol[0]), .out_tag(ot[0]),
    .out1_row(o1r[0]), .out1_data(o1d0), .out1_last(o1l[0]), .out1_tag(o1t[0]), .a_use(au[0]), .b_use(bu[0]));
  mx_stream_r #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .CW(CW), .KW(KW), .PART(1), .NC(NC), .TW(TW), .W(W), .NBW(NBW), .NCB(NCB), .CARB(CARB)) u1 (
    .clk(clk), .rst_n(rst_n), .wa_valid(1'b0), .wa_ctx(1'b0), .wa_first(1'b0), .wa_row({RW{1'b0}}), .wa_seg(1'b0), .wa_cnt({(KW+1){1'b0}}), .wa_data({(KMAX*16){1'b0}}),
    .wb_valid({(2*NBW){1'b0}}), .wb_ctx({(2*NBW){1'b0}}), .wb_first({(2*NBW){1'b0}}), .wb_k({(2*NBW*KW){1'b0}}), .wb_data({(2*NBW*C*16){1'b0}}),
    .mode_req(mode_req), .start(start), .shared_b1(shared_b1), .m0(m0), .k0(k0), .n0(n0), .m1(m1), .k1(k1), .n1(n1), .a_ctx(a_ctx), .b_ctx(b_ctx), .tag0(tag0), .tag1(tag1),
    .ready(rdy[1]), .busy(bsy[1]), .done(dn[1]), .mode(md[1]), .stall(stall), .out_valid(ov[1]), .out_ready(out_ready), .out_row(orow[1]), .out_data(od1), .out_last(ol[1]), .out_tag(ot[1]),
    .out1_row(o1r[1]), .out1_data(o1d1), .out1_last(o1l[1]), .out1_tag(o1t[1]), .a_use(au[1]), .b_use(bu[1]),
    .uref(2'b00), .abort(2'b00), .cf_op(2'b00), .cf_part(1'b0), .cf_axis(1'b0), .cf_idx({(((RW > CW) ? RW : CW) + 1){1'b0}}), .cf_val(8'd0), .cf_m({(RW+1){1'b0}}), .cf_n({(CW+1){1'b0}}),
    .cf_ok(), .cf_refused(), .st_refused(), .lc_fail(), .abt_done(), .cfg_state(), .slk_valid(), .slk_row(), .slk_col());
  reg init = 1'b1;
  always @(posedge clk) init <= 1'b0;
  always @(posedge clk) begin
    a_reset: assume (!init || !rst_n);                             // reset in the first cycle, free afterwards
    a_shape0: assume (!start[0] || (m0 >= 1 && m0 <= (mode_req ? R / 2 : R) && k0 >= 1 && k0 <= KMAX && n0 >= 1 && n0 <= C));
    a_shape1: assume (!start[1] || (m1 >= 1 && m1 <= R / 2 && k1 >= 1 && k1 <= KMAX && n1 >= 1 && n1 <= C));
  end
endmodule
