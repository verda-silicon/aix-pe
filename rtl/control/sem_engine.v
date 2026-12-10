// Semaphore / dependency engine (docs/44). N counting semaphores of W bits.
//   Queue heads: Q queues each present one macro-instruction with up to 3 Pre fields {valid, id, count}. A head issues when
//     every valid Pre holds S[id] >= count, no higher-priority queue that issues this cycle names the same id in a
//     decrementing Pre (so one signal is never consumed twice), and update ports remain for its decrements.
//     Issue is combinational on the counter values at the start of the cycle; the decrements are applied at the clock edge.
//     A Pre with count 0 is a pure wait (no decrement, no port).
//   Posts: completions enqueue {id, count} into a FIFO of depth P (post_ready back-pressures the completing engine).
//     Each cycle the oldest posts are applied through the update ports left over by the decrements (decrements first:
//     an issued instruction must take its tokens in the cycle it issues). COMBINE = 1 merges an incoming post into a
//     queued entry with the same id (same-ID update combining), which bounds the FIFO occupancy by the live ids.
//   BANKED = 1: update port u serves only ids with id % U == u (each counter listens to one port instead of U); a post
//     whose bank port is taken this cycle waits, as do younger posts behind it (order preserved).
//   Counters saturate at all-ones and raise `ovf` (sticky); underflow cannot occur (issue requires S >= count).
// Semantics are those of the macro-instruction model: a Post becomes visible to Pres the cycle after it is applied.
module sem_engine #(parameter N = 16, parameter IDW = 4, parameter W = 16, parameter Q = 5, parameter U = 4,
                    parameter P = 8, parameter PW = 4, parameter COMBINE = 1, parameter BANKED = 0, parameter PI = 2) (
  input  wire clk, input wire rst_n,
  input  wire [Q-1:0] hv, input wire [Q*3-1:0] pre_v, input wire [Q*3*IDW-1:0] pre_id, input wire [Q*3*8-1:0] pre_cnt,
  output reg  [Q-1:0] issue,
  input  wire [PI-1:0] post_v, input wire [PI*IDW-1:0] post_id, input wire [PI*8-1:0] post_cnt, output wire post_ready,
  input  wire cp_we, input wire [IDW-1:0] cp_id, input wire [W-1:0] cp_data,
  input  wire [IDW-1:0] rd_id, output wire [W-1:0] rd_data,
  output reg  ovf, output wire [PW:0] fifo_level
);
  reg [W-1:0] s [0:N-1];
  reg [IDW-1:0] f_id [0:P-1]; reg [7:0] f_cnt [0:P-1]; reg [PW:0] f_n;
  assign rd_data = s[rd_id];
  assign fifo_level = f_n;
  assign post_ready = (f_n + PI <= P);
  // ---------------------------------------------------------------- issue
  integer q, k, i2, i, e;      // one loop variable per always block: i2 (issue), e (posts), i / j / m (state)
  reg [N-1:0] claimed; reg ok; reg [7:0] nd; reg [7:0] ports_used;
  reg [U-1:0] bank_used;
  reg [N*9-1:0] dec;                         // per-semaphore decrement this cycle
  always @* begin
    claimed = {N{1'b0}}; ports_used = 8'd0; bank_used = {U{1'b0}}; dec = {(N*9){1'b0}}; issue = {Q{1'b0}};
    for (q = 0; q < Q; q = q + 1) begin
      ok = hv[q]; nd = 8'd0;
      for (k = 0; k < 3; k = k + 1) if (pre_v[q*3+k]) begin
        if (s[pre_id[(q*3+k)*IDW +: IDW]] < {{(W-8){1'b0}}, pre_cnt[(q*3+k)*8 +: 8]}) ok = 1'b0;
        if (pre_cnt[(q*3+k)*8 +: 8] != 8'd0) begin
          if (claimed[pre_id[(q*3+k)*IDW +: IDW]]) ok = 1'b0;
          if (BANKED != 0 && bank_used[pre_id[(q*3+k)*IDW +: IDW] % U]) ok = 1'b0;
          nd = nd + 8'd1;
        end
      end
      // two decrementing Pres of one instruction on the same id (or the same bank) are not allowed to issue together
      for (k = 0; k < 3; k = k + 1) for (i2 = k + 1; i2 < 3; i2 = i2 + 1)
        if (pre_v[q*3+k] && pre_v[q*3+i2] && pre_cnt[(q*3+k)*8 +: 8] != 0 && pre_cnt[(q*3+i2)*8 +: 8] != 0 &&
            ((pre_id[(q*3+k)*IDW +: IDW] == pre_id[(q*3+i2)*IDW +: IDW]) ||
             (BANKED != 0 && (pre_id[(q*3+k)*IDW +: IDW] % U) == (pre_id[(q*3+i2)*IDW +: IDW] % U)))) ok = 1'b0;
      if (ports_used + nd > U) ok = 1'b0;
      issue[q] = ok;
      if (ok) begin
        ports_used = ports_used + nd;
        for (k = 0; k < 3; k = k + 1) if (pre_v[q*3+k] && pre_cnt[(q*3+k)*8 +: 8] != 8'd0) begin
          claimed[pre_id[(q*3+k)*IDW +: IDW]] = 1'b1;
          bank_used[pre_id[(q*3+k)*IDW +: IDW] % U] = 1'b1;
          dec[pre_id[(q*3+k)*IDW +: IDW]*9 +: 9] = {1'b0, pre_cnt[(q*3+k)*8 +: 8]};
        end
      end
    end
  end
  // ---------------------------------------------------------------- posts applied this cycle: the oldest FIFO entries
  reg [PW:0] take; reg [7:0] pu; reg [U-1:0] bu; reg stop; reg [N-1:0] tk;
  reg [N*9-1:0] inc;
  always @* begin
    take = 0; pu = ports_used; bu = bank_used; stop = 1'b0; inc = {(N*9){1'b0}}; tk = {N{1'b0}};
    for (e = 0; e < P; e = e + 1) if (e < f_n && !stop) begin
      if (pu >= U || (BANKED != 0 && bu[f_id[e] % U]) || claimed[f_id[e]] || tk[f_id[e]]) stop = 1'b1;   // a counter takes one update per cycle
      else begin
        take = take + 1'b1; pu = pu + 8'd1; bu[f_id[e] % U] = 1'b1; tk[f_id[e]] = 1'b1;
        inc[f_id[e]*9 +: 9] = {1'b0, f_cnt[e]};
      end
    end
  end
  // ---------------------------------------------------------------- state update
  reg [W+1:0] nxt; reg merged; reg [PW:0] wn; integer j, m;
  reg [IDW-1:0] n_id [0:P-1]; reg [7:0] n_cnt [0:P-1];
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    for (i = 0; i < N; i = i + 1) s[i] <= {W{1'b0}};
    for (i = 0; i < P; i = i + 1) begin f_id[i] <= {IDW{1'b0}}; f_cnt[i] <= 8'd0; end
    f_n <= 0; ovf <= 1'b0;
  end else begin
    for (i = 0; i < N; i = i + 1) begin
      nxt = {2'b0, s[i]} + {{(W-7){1'b0}}, inc[i*9 +: 9]} - {{(W-7){1'b0}}, dec[i*9 +: 9]};
      if (cp_we && cp_id == i) s[i] <= cp_data;
      else if (nxt[W+1:W] != 2'b00) begin s[i] <= {W{1'b1}}; ovf <= 1'b1; end
      else s[i] <= nxt[W-1:0];
    end
    // FIFO: drop the `take` oldest entries, then append (or merge) the incoming posts in port order
    wn = f_n - take;
    for (i = 0; i < P; i = i + 1) begin n_id[i] = (i + take < P) ? f_id[i + take] : {IDW{1'b0}}; n_cnt[i] = (i + take < P) ? f_cnt[i + take] : 8'd0; end
    for (j = 0; j < PI; j = j + 1) if (post_v[j] && post_ready) begin
      merged = 1'b0;
      if (COMBINE != 0) for (m = 0; m < P; m = m + 1)
        if (!merged && m < wn && n_id[m] == post_id[j*IDW +: IDW] && n_cnt[m] <= 8'd255 - post_cnt[j*8 +: 8]) begin
          n_cnt[m] = n_cnt[m] + post_cnt[j*8 +: 8]; merged = 1'b1;
        end
      if (!merged) begin n_id[wn] = post_id[j*IDW +: IDW]; n_cnt[wn] = post_cnt[j*8 +: 8]; wn = wn + 1'b1; end
    end
    for (i = 0; i < P; i = i + 1) begin f_id[i] <= n_id[i]; f_cnt[i] <= n_cnt[i]; end
    f_n <= wn;
  end
`ifdef FORMAL
  // bounded properties (yosys-smtbmc). Ghost accounting: tokens accepted as Posts and tokens taken by issued instructions
  // are counted from the interface (issue, pre_*, post_*), NOT from the engine's own decrement vector, so an engine that
  // issues two instructions against one token is caught.
  reg [23:0] g_post, g_dec; reg f_past;
  reg [23:0] sum_s, sum_f, d_now, p_now;
  integer fa, fq, fk, fb, fc;
  always @* begin
    sum_s = 0; sum_f = 0; d_now = 0; p_now = 0;
    for (fa = 0; fa < N; fa = fa + 1) sum_s = sum_s + s[fa];
    for (fa = 0; fa < P; fa = fa + 1) if (fa < f_n) sum_f = sum_f + f_cnt[fa];
    for (fa = 0; fa < PI; fa = fa + 1) if (post_v[fa] && post_ready) p_now = p_now + post_cnt[fa*8 +: 8];
    for (fq = 0; fq < Q; fq = fq + 1) for (fk = 0; fk < 3; fk = fk + 1) if (issue[fq] && pre_v[fq*3+fk]) d_now = d_now + pre_cnt[(fq*3+fk)*8 +: 8];
  end
  always @(posedge clk or negedge rst_n) if (!rst_n) begin g_post <= 0; g_dec <= 0; f_past <= 1'b0; end
    else begin g_post <= g_post + p_now; g_dec <= g_dec + d_now; f_past <= 1'b1; end
  reg f_init = 1'b1;
  always @(posedge clk) f_init <= 1'b0;
  always @* if (f_init) assume (!rst_n); else assume (rst_n);
  always @(posedge clk) if (rst_n) begin
    assume (!cp_we);                                            // the CP write port is an initialisation path, outside the invariant
    if (f_past && !ovf) assert (sum_s + sum_f + g_dec == g_post);            // conservation: no lost update, no duplicate consumption
    for (fb = 0; fb < Q; fb = fb + 1) for (fc = 0; fc < 3; fc = fc + 1)
      if (issue[fb] && pre_v[fb*3+fc]) assert (s[pre_id[(fb*3+fc)*IDW +: IDW]] >= pre_cnt[(fb*3+fc)*8 +: 8]);   // no premature issue
    for (fb = 0; fb < N; fb = fb + 1) begin
      assert (dec[fb*9 +: 9] <= s[fb]);                                       // no underflow
      assert (!(inc[fb*9 +: 9] != 9'd0 && dec[fb*9 +: 9] != 9'd0));           // a counter takes one update per cycle
    end
    assert (f_n <= P);
  end
`endif
endmodule
