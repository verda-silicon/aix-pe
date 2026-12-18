// PE-2 Stage 3 (docs/227, obligation F-1; acceptance A-3): PRODUCT MACHINE of the existing engine rtl/matrix/mx_stream.v (u0, pinned, unmodified) and the refined engine
// rtl/matrix/mx_stream_r.v TIED OFF (u1: every refinement input at zero), on the control abstraction (formal/pe2_pd/stubs.sv: valid / first pipeline kept, data free).
// Same inputs to both. Asserted in every cycle outside reset: every control output equal; every pair of corresponding control registers equal; the refinement's own registers
// of u1 at their reset values. The assertion set is its own induction hypothesis. Operand and exponent memories are not compared: they are arbitrary and independent in the two
// instances and reach only data (the converter scale), which the abstraction leaves free. Verification harness: no functional RTL.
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
  always @(posedge clk) if (rst_n) begin
    // ---- control outputs
    o_ready: assert (rdy[0] == rdy[1]); o_busy: assert (bsy[0] == bsy[1]); o_done: assert (dn[0] == dn[1]); o_mode: assert (md[0] == md[1]); o_valid: assert (ov[0] == ov[1]);
    o_row: assert (orow[0] == orow[1]); o_last: assert (ol[0] == ol[1]); o_tag: assert (ot[0] == ot[1]); o_row1: assert (o1r[0] == o1r[1]); o_last1: assert (o1l[0] == o1l[1]); o_tag1: assert (o1t[0] == o1t[1]);
    o_ause: assert (au[0] == au[1]); o_buse: assert (bu[0] == bu[1]);
    // ---- control registers, pairwise
    r_pv: assert (u0.pv == u1.pv); r_pac: assert (u0.pac == u1.pac); r_pbc: assert (u0.pbc == u1.pbc); r_psh: assert (u0.psh == u1.psh); r_hv: assert (u0.hv == u1.hv); r_hac: assert (u0.hac == u1.hac);
    r_hbc: assert (u0.hbc == u1.hbc); r_hsh: assert (u0.hsh == u1.hsh); r_sv: assert (u0.sv == u1.sv); r_wsl: assert (u0.wsl == u1.wsl); r_dsl: assert (u0.dsl == u1.dsl); r_own: assert (u0.own == u1.own);
    r_rr: assert (u0.rr == u1.rr);
    // ---- the refinement's own registers of the tied-off engine stay at their reset values
    t_cst: assert (u1.cst == 4'b0000); t_pu: assert (u1.pu == 2'b00); t_hu: assert (u1.hu == 2'b00); t_su: assert (u1.su == 4'b0000); t_sq: assert (u1.sq == 4'b0000);
    t_wra: assert (u1.wra == {(2*R){1'b0}}); t_wrb: assert (u1.wrb == {(2*C){1'b0}}); t_lc: assert (u1.lc_fail == 2'b00); t_abt: assert (u1.abt_done == 2'b00);
`ifdef S3_CANARY
    p_canary: assert (!dn[0][0]);                                  // deliberately false: a job can complete
`endif
    c_done: cover (dn[0][0] && dn[1][0]);
    c_p1:   cover (md[0] && dn[0][1]);
  end
  genvar fp, fi, fj;
  generate
    for (fp = 0; fp < 2; fp = fp + 1) begin : f_p
      always @(posedge clk) if (rst_n) begin
        assert (u0.pm[fp] == u1.pm[fp]); assert (u0.pk[fp] == u1.pk[fp]); assert (u0.pn[fp] == u1.pn[fp]); assert (u0.ptag[fp] == u1.ptag[fp]);
        assert (u0.hk[fp] == u1.hk[fp]); assert (u0.hkl[fp] == u1.hkl[fp]); assert (u0.hm[fp] == u1.hm[fp]); assert (u0.dr[fp] == u1.dr[fp]);
      end
    end
    for (fp = 0; fp < 4; fp = fp + 1) begin : f_s
      always @(posedge clk) if (rst_n) begin
        assert (u0.sm[fp] == u1.sm[fp]); assert (u0.sn[fp] == u1.sn[fp]); assert (u0.stag[fp] == u1.stag[fp]); assert (u0.scd[fp] == u1.scd[fp]); assert (u0.sel[fp] == u1.sel[fp]);
      end
    end
    for (fi = 1; fi < R; fi = fi + 1) begin : f_row
      always @(posedge clk) if (rst_n) begin
        assert (u0.g_row[fi].g_stage.sv_ == u1.g_row[fi].g_stage.sv_); assert (u0.g_row[fi].g_stage.sk_ == u1.g_row[fi].g_stage.sk_);
        assert (u0.g_row[fi].g_stage.sm_ == u1.g_row[fi].g_stage.sm_); assert (u0.g_row[fi].g_stage.sc_ == u1.g_row[fi].g_stage.sc_);
        assert (u1.g_row[fi].g_stage.su_ == 1'b0);
      end
    end
    for (fj = 1; fj < C; fj = fj + 1) begin : f_col
      always @(posedge clk) if (rst_n) begin
        assert (u0.g_bfeed[fj].g_stage.s0v == u1.g_bfeed[fj].g_stage.s0v); assert (u0.g_bfeed[fj].g_stage.s0k == u1.g_bfeed[fj].g_stage.s0k); assert (u0.g_bfeed[fj].g_stage.s0c == u1.g_bfeed[fj].g_stage.s0c);
        assert (u0.g_bfeed[fj].g_stage.s1v == u1.g_bfeed[fj].g_stage.s1v); assert (u0.g_bfeed[fj].g_stage.s1k == u1.g_bfeed[fj].g_stage.s1k); assert (u0.g_bfeed[fj].g_stage.s1c == u1.g_bfeed[fj].g_stage.s1c);
        assert (u0.g_bfeed[fj].g_stage.s1s == u1.g_bfeed[fj].g_stage.s1s);
        assert (u1.g_bfeed[fj].g_stage.s0u == 1'b0); assert (u1.g_bfeed[fj].g_stage.s1u == 1'b0);
      end
    end
    for (fi = 0; fi < R; fi = fi + 1) begin : f_cr
      for (fj = 0; fj < C; fj = fj + 1) begin : f_cc
        always @(posedge clk) if (rst_n) begin
          assert (u0.g_row[fi].g_col[fj].u_cell.v_r == u1.g_row[fi].g_col[fj].u_cell.v_r); assert (u0.g_row[fi].g_col[fj].u_cell.f_r == u1.g_row[fi].g_col[fj].u_cell.f_r);
        end
      end
    end
  endgenerate
endmodule
