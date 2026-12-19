// PE-2 Stage 4 (docs/272, criterion M-12): the product-capable engine with ONLY its control, status, refinement and product outputs connected and EVERY input free.
// It is formal/pe2_s3f/ctl_top_rf.sv with the Stage 4 ports added; the module name is kept so that the recorded structural comparison (tools/pe2_cc.py, the closure of
// tools/pe2_fc_struct.py) applies unchanged. Verification harness: no functional RTL.
module ctl_top_c #(parameter R = 4, parameter C = 4, parameter KMAX = 4, parameter RW = 3, parameter CW = 3, parameter KW = 3, parameter TW = 8, parameter W = 48,
                   parameter NC = 2, parameter NCB = 1, parameter CARB = 1, parameter NBW = 2) (
  input wire clk, input wire rst_n,
  input wire wa_valid, input wire wa_ctx, input wire wa_first, input wire [RW-1:0] wa_row, input wire wa_seg, input wire [KW:0] wa_cnt, input wire [KMAX*16-1:0] wa_data,
  input wire [2*NBW-1:0] wb_valid, input wire [2*NBW-1:0] wb_ctx, input wire [2*NBW-1:0] wb_first, input wire [2*NBW*KW-1:0] wb_k, input wire [2*NBW*C*16-1:0] wb_data,
  input wire mode_req, input wire [1:0] start, input wire shared_b1,
  input wire [RW:0] m0, input wire [KW:0] k0, input wire [CW:0] n0, input wire [RW:0] m1, input wire [KW:0] k1, input wire [CW:0] n1,
  input wire [1:0] a_ctx, input wire [1:0] b_ctx, input wire [TW-1:0] tag0, input wire [TW-1:0] tag1, input wire [1:0] stall, input wire [1:0] out_ready,
  input wire [1:0] uref, input wire [1:0] abort, input wire [1:0] cf_op, input wire cf_part, input wire cf_axis,
  input wire [((RW > CW) ? RW : CW):0] cf_idx, input wire [7:0] cf_val, input wire [RW:0] cf_m, input wire [CW:0] cf_n,
  input wire [3:0] pos, input wire [15:0] kt0, input wire [15:0] kt1, input wire [1:0] ack,
  output wire [1:0] ack_ok, output wire [1:0] ack_refused, output wire [3:0] prod_state, output wire [31:0] ka_state,
  output wire [1:0] ready, output wire [1:0] busy, output wire [1:0] done, output wire mode, output wire [1:0] out_valid, output wire [RW-1:0] out_row, output wire out_last,
  output wire [TW-1:0] out_tag, output wire [RW-1:0] out1_row, output wire out1_last, output wire [TW-1:0] out1_tag, output wire [3:0] a_use, output wire [3:0] b_use,
  output wire cf_ok, output wire cf_refused, output wire [1:0] st_refused, output wire [1:0] lc_fail, output wire [1:0] abt_done, output wire [3:0] cfg_state,
  output wire [1:0] slk_valid, output wire [15:0] slk_row, output wire [15:0] slk_col
);
  mx_stream_p #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .CW(CW), .KW(KW), .PART(1), .NC(NC), .TW(TW), .W(W), .NBW(NBW), .NCB(NCB), .CARB(CARB)) dut (
    .clk(clk), .rst_n(rst_n), .wa_valid(wa_valid), .wa_ctx(wa_ctx), .wa_first(wa_first), .wa_row(wa_row), .wa_seg(wa_seg), .wa_cnt(wa_cnt), .wa_data(wa_data),
    .wb_valid(wb_valid), .wb_ctx(wb_ctx), .wb_first(wb_first), .wb_k(wb_k), .wb_data(wb_data),
    .mode_req(mode_req), .start(start), .shared_b1(shared_b1), .m0(m0), .k0(k0), .n0(n0), .m1(m1), .k1(k1), .n1(n1), .a_ctx(a_ctx), .b_ctx(b_ctx), .tag0(tag0), .tag1(tag1),
    .ready(ready), .busy(busy), .done(done), .mode(mode), .stall(stall), .out_valid(out_valid), .out_ready(out_ready), .out_row(out_row), .out_last(out_last), .out_tag(out_tag),
    .out1_row(out1_row), .out1_last(out1_last), .out1_tag(out1_tag), .a_use(a_use), .b_use(b_use),
    .uref(uref), .abort(abort), .cf_op(cf_op), .cf_part(cf_part), .cf_axis(cf_axis), .cf_idx(cf_idx), .cf_val(cf_val), .cf_m(cf_m), .cf_n(cf_n),
    .cf_ok(cf_ok), .cf_refused(cf_refused), .st_refused(st_refused), .lc_fail(lc_fail), .abt_done(abt_done), .cfg_state(cfg_state), .slk_valid(slk_valid), .slk_row(slk_row), .slk_col(slk_col),
    .pos(pos), .kt0(kt0), .kt1(kt1), .ack(ack), .ack_ok(ack_ok), .ack_refused(ack_refused), .prod_state(prod_state), .ka_state(ka_state));
endmodule
