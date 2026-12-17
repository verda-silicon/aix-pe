// PE-2 stage 2 (docs/139): CONTROL-PRESERVATION miter of the streaming matrix engine mx_stream at W = 56 against W = 48, both the UNMODIFIED pinned
// module (instantiated from the read-only snapshot), reduced size R = C = 4, KMAX = 4. The two engines receive the same job-control inputs; the operand
// write ports are tied off as in the stage 1 observer and the operand DATA of the two engines is independent and arbitrary (uninitialized buffers).
// Asserted: every control output is equal in every cycle. Result DATA is not compared here (it depends on the arbitrary operands): its equality is
// composed from the cell and converter lemmas (cell_eq.sv, conv_eq.sv) and checked in simulation. A verification harness: no functional RTL.
module mxs_eq #(parameter R = 4, parameter C = 4, parameter KMAX = 4, parameter RW = 3, parameter CW = 3, parameter KW = 3, parameter TW = 4) (
  input wire clk, input wire rst_n,
  input wire mode_req, input wire [1:0] start, input wire shared_b1,
  input wire [RW:0] m0, input wire [KW:0] k0, input wire [CW:0] n0, input wire [RW:0] m1, input wire [KW:0] k1, input wire [CW:0] n1,
  input wire [1:0] a_ctx, input wire [1:0] b_ctx, input wire [TW-1:0] tag0, input wire [TW-1:0] tag1,
  input wire [1:0] stall, input wire [1:0] ordy_d
);
  reg [1:0] out_ready;                                   // registered, as the engine requires
  always @(posedge clk or negedge rst_n) if (!rst_n) out_ready <= 2'b00; else out_ready <= ordy_d;
  genvar g;
  wire [1:0] ready [0:1], busy [0:1], done [0:1], out_valid [0:1]; wire mode [0:1], out_last [0:1], o1l [0:1];
  wire [RW-1:0] out_row [0:1], o1r [0:1]; wire [TW-1:0] out_tag [0:1], o1t [0:1]; wire [3:0] a_use [0:1], b_use [0:1];
  generate for (g = 0; g < 2; g = g + 1) begin : e
    wire [C*32-1:0] od, o1d;
    mx_stream #(.R(R), .C(C), .KMAX(KMAX), .W(g ? 56 : 48), .S(24), .RW(RW), .CW(CW), .KW(KW), .PART(1), .NC(2), .TW(TW)) dut (
      .clk(clk), .rst_n(rst_n), .wa_valid(1'b0), .wa_ctx(1'b0), .wa_first(1'b0), .wa_row({RW{1'b0}}), .wa_seg(1'b0), .wa_cnt({(KW+1){1'b0}}), .wa_data({(KMAX*16){1'b0}}),
      .wb_valid(2'b00), .wb_ctx(2'b00), .wb_first(2'b00), .wb_k({(2*KW){1'b0}}), .wb_data({(2*C*16){1'b0}}),
      .mode_req(mode_req), .start(start), .shared_b1(shared_b1), .m0(m0), .k0(k0), .n0(n0), .m1(m1), .k1(k1), .n1(n1), .a_ctx(a_ctx), .b_ctx(b_ctx), .tag0(tag0), .tag1(tag1),
      .ready(ready[g]), .busy(busy[g]), .done(done[g]), .mode(mode[g]), .stall(stall),
      .out_valid(out_valid[g]), .out_ready(out_ready), .out_row(out_row[g]), .out_data(od), .out_last(out_last[g]), .out_tag(out_tag[g]),
      .out1_row(o1r[g]), .out1_data(o1d), .out1_last(o1l[g]), .out1_tag(o1t[g]), .a_use(a_use[g]), .b_use(b_use[g]));
  end endgenerate
  reg init = 1'b1;
  always @(posedge clk) init <= 1'b0;
  reg live = 1'b0;
  always @(posedge clk) live <= rst_n && !init;
  reg seen_full = 1'b0, seen_done = 1'b0;
  always @(posedge clk) begin
    if (start[0] && ready[0][0] && !mode_req && m0 > R / 2 && rst_n) seen_full <= 1'b1;
    if (|done[0] && rst_n) seen_done <= 1'b1;
  end
  always @(posedge clk) begin
`ifdef S2_RST_FREE
    a_reset: assume (!init || !rst_n);                   // reset in the first cycle; afterwards rst_n is FREE
`else
    a_reset: assume (rst_n == !init);
`endif
    a_shape0: assume (!start[0] || (m0 >= 1 && m0 <= (mode_req ? R / 2 : R) && k0 >= 1 && k0 <= KMAX && n0 >= 1 && n0 <= C));
    a_shape1: assume (!start[1] || (m1 >= 1 && m1 <= R / 2 && k1 >= 1 && k1 <= KMAX && n1 >= 1 && n1 <= C));
    if (!init) begin
      e_ready: assert (ready[1] == ready[0]);
      e_busy:  assert (busy[1] == busy[0]);
      e_done:  assert (done[1] == done[0]);
      e_mode:  assert (mode[1] == mode[0]);
      e_valid: assert (out_valid[1] == out_valid[0]);
      e_row:   assert (out_row[1] == out_row[0] && o1r[1] == o1r[0]);
      e_last:  assert (out_last[1] == out_last[0] && o1l[1] == o1l[0]);
      e_tag:   assert (out_tag[1] == out_tag[0] && o1t[1] == o1t[0]);
      e_use:   assert (a_use[1] == a_use[0] && b_use[1] == b_use[0]);
`ifdef S2_CANARY
      p_canary: assert (!done[1][0]);                    // deliberately false: a job of the 56-bit engine can complete. Must be FOUND
`endif
      c_full_done: cover (done[1][0] && seen_full);
      c_p1_done:   cover (done[1][1]);
      c_mode_back: cover (seen_done && live && mode[1] != $past(mode[1]));
      c_backpress: cover (live && out_valid[1][0] && out_ready[0] && $past(out_valid[1][0] && !out_ready[0]));
`ifdef S2_RST_FREE
      c_rst_midjob: cover (!live && $past(busy[1][0], 2));
`endif
    end
  end
endmodule
