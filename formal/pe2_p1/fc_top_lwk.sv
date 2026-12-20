// PE-2 Stage 4.10 P1b KL-3 (owner's decision docs/322 S49-3; preregistration docs/325): a copy of formal/pe2_s45/fc_top_lw.sv (the LIVE-WRITE environment, legal
// write indices L-1a; its Stage 4.5 header below unchanged) with exactly two changes (checked by tests/unit/test_pe2_s410b_plan.py): the engine is `P1_ENG (the D-K'
// intermediate mx_stream_pk, or E2 mx_stream_p for the KL-3 control under P1_ENG_E2), and the two job-shape assumptions a_shape0 / a_shape1 (NA-K) are REMOVED (m, k, n free).
`ifdef P1_ENG_E2
`define P1_ENG mx_stream_p
`else
`define P1_ENG mx_stream_pk
`endif
// PE-2 Stage 4.5 (owner's decision docs/295 section 3; preregistration docs/296): the LIVE-WRITE environment of an instrumented copy of E2 (pe2/stage4/rtl/mx_stream_p.v).
// It is formal/pe2_s4/fc_top_p.sv (same module name, same assumptions a_reset, a_shape0, a_shape1, registered out_ready, every Stage 3 / Stage 4 input free) with ONE
// difference: the operand-buffer write ports are FREE inputs in every cycle instead of tied to zero. The only constraint on them is the named assumption L-1a (legal
// write indices: the upstream loader's index legality, aix-arch docs/155 E4-108):
//   a_lw_row  an A write names a physical row of the array (E2 does not range-check wa_row: a row >= R would alias into the other context, docs/283 review R-7 finding 2)
//   a_lw_seg  an A write names a segment inside the row (seg * AW < KMAX: E2 drops the out-of-range elements but still updates the row's block maximum)
//   a_lw_cnt  the valid-element count of an A write is at most AW
//   a_lw_bk   a B write by port wp names a k inside the buffer, in its own bank (k < KMAX, k mod NBW = wp mod NBW: E2 lines 139-141 otherwise write another row)
// Destination ownership (L-1b) and the active-context interlock (L-1c) are retained as upstream obligations but are NOT assumed here: writes to a context that a staged,
// launched or draining job reads are inside this model. The PE's in-use reports (a_use, b_use) are read by nothing. Verification harness: no functional RTL.
module fc_top #(parameter R = 4, parameter C = 4, parameter KMAX = 4, parameter RW = 3, parameter CW = 3, parameter KW = 3, parameter TW = 8, parameter W = 56,
                parameter NC = 2, parameter NCB = 1, parameter CARB = 1, parameter NBW = 2) (
  input wire clk, input wire rst_n,
  input wire mode_req, input wire [1:0] start, input wire shared_b1,
  input wire [RW:0] m0, input wire [KW:0] k0, input wire [CW:0] n0, input wire [RW:0] m1, input wire [KW:0] k1, input wire [CW:0] n1,
  input wire [1:0] a_ctx, input wire [1:0] b_ctx, input wire [TW-1:0] tag0, input wire [TW-1:0] tag1,
  input wire [1:0] stall, input wire [1:0] ordy_d,
  input wire [1:0] uref, input wire [1:0] abort, input wire [1:0] cf_op, input wire cf_part, input wire cf_axis,
  input wire [((RW > CW) ? RW : CW):0] cf_idx, input wire [7:0] cf_val, input wire [RW:0] cf_m, input wire [CW:0] cf_n,
  input wire [3:0] pos, input wire [15:0] kt0, input wire [15:0] kt1, input wire [1:0] ack,
  input wire wa_valid, input wire wa_ctx, input wire wa_first, input wire [RW-1:0] wa_row, input wire wa_seg, input wire [KW:0] wa_cnt, input wire [KMAX*16-1:0] wa_data,
  input wire [2*NBW-1:0] wb_valid, input wire [2*NBW-1:0] wb_ctx, input wire [2*NBW-1:0] wb_first, input wire [2*NBW*KW-1:0] wb_k, input wire [2*NBW*C*16-1:0] wb_data
);
  reg [1:0] out_ready;
  always @(posedge clk or negedge rst_n) if (!rst_n) out_ready <= 2'b00; else out_ready <= ordy_d;
  wire [1:0] ready, busy, done, out_valid; wire mode, out_last; wire [RW-1:0] out_row; wire [C*32-1:0] out_data; wire [TW-1:0] out_tag;
  wire [RW-1:0] o1r; wire [C*32-1:0] o1d; wire o1l; wire [TW-1:0] o1t; wire [3:0] a_use, b_use;
  wire cf_ok, cf_refused; wire [1:0] st_refused, lc_fail, abt_done, slk_valid; wire [3:0] cfg_state; wire [15:0] slk_row, slk_col;
  wire [1:0] ack_ok, ack_refused; wire [3:0] prod_state; wire [31:0] ka_state;
  `P1_ENG #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .CW(CW), .KW(KW), .PART(1), .NC(NC), .TW(TW), .W(W), .NBW(NBW), .NCB(NCB), .CARB(CARB)) dut (
    .clk(clk), .rst_n(rst_n), .wa_valid(wa_valid), .wa_ctx(wa_ctx), .wa_first(wa_first), .wa_row(wa_row), .wa_seg(wa_seg), .wa_cnt(wa_cnt), .wa_data(wa_data),
    .wb_valid(wb_valid), .wb_ctx(wb_ctx), .wb_first(wb_first), .wb_k(wb_k), .wb_data(wb_data),
    .mode_req(mode_req), .start(start), .shared_b1(shared_b1), .m0(m0), .k0(k0), .n0(n0), .m1(m1), .k1(k1), .n1(n1), .a_ctx(a_ctx), .b_ctx(b_ctx), .tag0(tag0), .tag1(tag1),
    .ready(ready), .busy(busy), .done(done), .mode(mode), .stall(stall),
    .out_valid(out_valid), .out_ready(out_ready), .out_row(out_row), .out_data(out_data), .out_last(out_last), .out_tag(out_tag),
    .out1_row(o1r), .out1_data(o1d), .out1_last(o1l), .out1_tag(o1t), .a_use(a_use), .b_use(b_use),
    .uref(uref), .abort(abort), .cf_op(cf_op), .cf_part(cf_part), .cf_axis(cf_axis), .cf_idx(cf_idx), .cf_val(cf_val), .cf_m(cf_m), .cf_n(cf_n),
    .cf_ok(cf_ok), .cf_refused(cf_refused), .st_refused(st_refused), .lc_fail(lc_fail), .abt_done(abt_done), .cfg_state(cfg_state), .slk_valid(slk_valid), .slk_row(slk_row), .slk_col(slk_col),
    .pos(pos), .kt0(kt0), .kt1(kt1), .ack(ack), .ack_ok(ack_ok), .ack_refused(ack_refused), .prod_state(prod_state), .ka_state(ka_state));
  reg init = 1'b1;
  always @(posedge clk) init <= 1'b0;
  integer wp; reg bk_ok;
  always @* begin
    bk_ok = 1'b1;
    for (wp = 0; wp < 2*NBW; wp = wp + 1) if (wb_valid[wp] && !(wb_k[wp*KW +: KW] < KMAX && (wb_k[wp*KW +: KW] % NBW) == (wp % NBW))) bk_ok = 1'b0;
  end
  always @(posedge clk) begin
`ifdef PD_RST_FREE
    a_reset: assume (!init || !rst_n);
`else
    a_reset: assume (rst_n == !init);
`endif
    a_lw_row: assume (!wa_valid || wa_row < R);
    a_lw_seg: assume (!wa_valid || wa_seg * KMAX < KMAX);              // AW = KMAX (E2's default, no AW override in any Stage 4 configuration): segment 0 only
    a_lw_cnt: assume (!wa_valid || wa_cnt <= KMAX);
    a_lw_bk: assume (bk_ok);
`ifdef S3_NOABORT
    a_noabort: assume (abort == 2'b00);
`endif
  end
endmodule
