// PE-2 stage 1 (docs/132): formal OBSERVER of the EXISTING streaming matrix engine rtl/matrix/mx_stream.v (unmodified; instantiated from the read-only
// snapshot of the pin). It states interface guarantees later stages rely on, over the engine's PORTS only, with ghost bookkeeping of the accepted jobs.
// It is a verification harness: no functional RTL. Reduced size (R = C = 4, KMAX = 4). Operand write ports are tied off: the properties are about job
// control; operand DATA is left arbitrary (the buffers are uninitialized memories), numerics are covered by simulation, not here.
module mxs_fv #(parameter R = 4, parameter C = 4, parameter KMAX = 4, parameter RW = 3, parameter CW = 3, parameter KW = 3, parameter TW = 4) (
  input wire clk, input wire rst_n,
  input wire mode_req, input wire [1:0] start, input wire shared_b1,
  input wire [RW:0] m0, input wire [KW:0] k0, input wire [CW:0] n0, input wire [RW:0] m1, input wire [KW:0] k1, input wire [CW:0] n1,
  input wire [1:0] a_ctx, input wire [1:0] b_ctx, input wire [TW-1:0] tag0, input wire [TW-1:0] tag1,
  input wire [1:0] stall, input wire [1:0] ordy_d
);
  reg [1:0] out_ready;                                   // "out_ready must come from registered state" (mx_stream.v header): a register of a free input
  always @(posedge clk or negedge rst_n) if (!rst_n) out_ready <= 2'b00; else out_ready <= ordy_d;
  wire [1:0] ready, busy, done, out_valid; wire mode, out_last; wire [RW-1:0] out_row; wire [C*32-1:0] out_data; wire [TW-1:0] out_tag;
  wire [RW-1:0] o1r; wire [C*32-1:0] o1d; wire o1l; wire [TW-1:0] o1t; wire [3:0] a_use, b_use;
  mx_stream #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .CW(CW), .KW(KW), .PART(1), .NC(2), .TW(TW)) dut (
    .clk(clk), .rst_n(rst_n), .wa_valid(1'b0), .wa_ctx(1'b0), .wa_first(1'b0), .wa_row({RW{1'b0}}), .wa_seg(1'b0), .wa_cnt({(KW+1){1'b0}}), .wa_data({(KMAX*16){1'b0}}),
    .wb_valid(2'b00), .wb_ctx(2'b00), .wb_first(2'b00), .wb_k({(2*KW){1'b0}}), .wb_data({(2*C*16){1'b0}}),
    .mode_req(mode_req), .start(start), .shared_b1(shared_b1), .m0(m0), .k0(k0), .n0(n0), .m1(m1), .k1(k1), .n1(n1), .a_ctx(a_ctx), .b_ctx(b_ctx), .tag0(tag0), .tag1(tag1),
    .ready(ready), .busy(busy), .done(done), .mode(mode), .stall(stall),
    .out_valid(out_valid), .out_ready(out_ready), .out_row(out_row), .out_data(out_data), .out_last(out_last), .out_tag(out_tag),
    .out1_row(o1r), .out1_data(o1d), .out1_last(o1l), .out1_tag(o1t), .a_use(a_use), .b_use(b_use));
  // ---- ghost: the accepted, not yet completed jobs of each partition, in acceptance order
  wire [1:0] acc = start & ready;
  wire [1:0] fire = out_valid & out_ready;
  wire [1:0] fin = fire & {2{out_last}};
  reg [TW-1:0] qt [0:7]; reg [RW:0] qm [0:7];            // index {p, slot[1:0]}
  reg [1:0] wp [0:1]; reg [1:0] rp [0:1]; reg [2:0] cnt [0:1]; reg [RW:0] rc [0:1];
  reg seen_full, seen_done;
  integer p;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    for (p = 0; p < 2; p = p + 1) begin wp[p] <= 0; rp[p] <= 0; cnt[p] <= 0; rc[p] <= 0; end
    seen_full <= 1'b0; seen_done <= 1'b0;
  end else begin
    for (p = 0; p < 2; p = p + 1) begin
      if (acc[p]) begin qt[{p[0], wp[p]}] <= p ? tag1 : tag0; qm[{p[0], wp[p]}] <= p ? m1 : m0; wp[p] <= wp[p] + 2'd1; end
      if (fin[p]) begin rp[p] <= rp[p] + 2'd1; rc[p] <= 0; end else if (fire[p]) rc[p] <= rc[p] + 1'b1;
      cnt[p] <= cnt[p] + (acc[p] ? 3'd1 : 3'd0) - (fin[p] ? 3'd1 : 3'd0);
    end
    if (acc[0] && !mode_req && m0 > R / 2) seen_full <= 1'b1;
    if (|done) seen_done <= 1'b1;
  end
  reg init = 1'b1;
  always @(posedge clk) init <= 1'b0;
  reg live = 1'b0;                                       // two consecutive cycles out of reset: $past values are of a running engine
  always @(posedge clk) live <= rst_n && !init;
  always @(posedge clk) begin
`ifdef S1_RST_FREE
    a_reset: assume (!init || !rst_n);                   // reset in the first cycle; afterwards rst_n is FREE (resets at any time)
`else
    a_reset: assume (rst_n == !init);                    // reset in the first cycle only
`endif
    a_shape0: assume (!start[0] || (m0 >= 1 && m0 <= (mode_req ? R / 2 : R) && k0 >= 1 && k0 <= KMAX && n0 >= 1 && n0 <= C));
    a_shape1: assume (!start[1] || (m1 >= 1 && m1 <= R / 2 && k1 >= 1 && k1 <= KMAX && n1 >= 1 && n1 <= C));
    if (!init && rst_n) begin
      g_onehot:  assert (!(out_valid[0] && out_valid[1]));
      g_bound0:  assert (cnt[0] <= 3'd3);
      g_bound1:  assert (cnt[1] <= 3'd3);
      g_tag0:    assert (!fire[0] || (cnt[0] != 0 && out_tag == qt[{1'b0, rp[0]}]));
      g_tag1:    assert (!fire[1] || (cnt[1] != 0 && out_tag == qt[{1'b1, rp[1]}]));
      g_last0:   assert (!fire[0] || (out_last == (rc[0] + 1'b1 == qm[{1'b0, rp[0]}])));
      g_last1:   assert (!fire[1] || (out_last == (rc[1] + 1'b1 == qm[{1'b1, rp[1]}])));
      g_busy0:   assert ((cnt[0] != 0) == busy[0]);
      g_busy1:   assert ((cnt[1] != 0) == busy[1]);
      g_quiet0:  assert (busy[0] || !out_valid[0]);
      g_quiet1:  assert (busy[1] || !out_valid[1]);
      g_ready1:  assert (!ready[1] || mode_req);
      if (live) begin
        g_done0: assert (done[0] == $past(fin[0]));
        g_done1: assert (done[1] == $past(fin[1]));
        g_mode:  assert (mode == $past(mode) || $past(|acc));
      end else begin
        g_reset: assert (busy == 2'b00 && done == 2'b00 && out_valid == 2'b00 && cnt[0] == 0 && cnt[1] == 0);   // first cycle out of ANY reset
      end
`ifdef S1_CANARY
      p_canary: assert (!done[0]);                       // deliberately false: a job can complete. Must be FOUND
`endif
      c_full_done:  cover (done[0] && seen_full);
      c_p1_done:    cover (done[1]);
      c_two_out:    cover (cnt[0] >= 3'd2);
      c_mode_back:  cover (seen_done && live && mode != $past(mode));
      c_backpress:  cover (live && fire[0] && $past(out_valid[0] && !out_ready[0]));
`ifdef S1_RST_FREE
      c_rst_midjob: cover (!live && $past(busy[0], 2));  // a reset that hit a busy engine
`endif
    end
  end
endmodule
