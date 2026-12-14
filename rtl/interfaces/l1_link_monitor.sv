// Monitor of the L1 side of one L1 port (PE-1.4, docs/31): the obligations the present DMA engines place on an L1 and cannot check
// themselves (the (a) alternatives of the proposed L1 / DMA contract clauses, aix-arch research/pe-r0 L1_DMA_CONTRACT_PROPOSED.md).
// SIMULATION AND FORMAL ONLY. It observes; it drives nothing. Data and order of the read stream are checked by the benches and by the
// formal harness, which know the memory contents; this monitor checks what the link alone shows.
//   0  E-1 (a)        the read stream never offers more words than the accepted read requests still owe
//   1  C-4            more read requests accepted and not completely delivered than the stated limit `lim_r`
//   2  C-3            the L1 takes a word that was not offered, or one that no accepted write request expects
//   3  O-3 (a), E-3, I-1, I-3   an acknowledgment with no request outstanding, or whose identifier or epoch is not the oldest request's
//   4  T-1            an acknowledgment before the last word of the oldest request was taken
//   5  C-4            more write requests accepted and not acknowledged than the stated limit `lim_w`
//   6  R-1            a ready, an offered word, a taken word or an acknowledgment while the reset is active
//   7  C-4            a request accepted although the limit was reached
// A read request with no words is accepted and owed nothing; a write request with no words is acknowledged in its turn.
module l1_link_monitor #(parameter NI = 4, parameter NO = 4, parameter QD = 8, parameter IW = $clog2(NI + 1), parameter OW = $clog2(NO + 1),
                         parameter QW = (QD > 1) ? $clog2(QD) : 1) (
  input wire clk, input wire rst_n,
  input wire rq_valid, input wire rq_ready, input wire [15:0] rq_words, input wire [IW-1:0] ig_count, input wire [IW-1:0] ig_take,
  input wire wq_valid, input wire wq_ready, input wire [15:0] wq_words, input wire [7:0] wq_id, input wire [1:0] wq_epoch,
  input wire [OW-1:0] eg_count, input wire [OW-1:0] eg_take, input wire k_valid, input wire [7:0] k_id, input wire [1:0] k_epoch,
  input wire [7:0] lim_r, input wire [7:0] lim_w,
  output reg [16*8-1:0] viol, output reg [31:0] n_rq, output reg [31:0] n_wq, output reg [31:0] n_k
);
  // read side: words each accepted request still owes, oldest first
  reg [16:0] r_rem [0:QD-1]; reg [QW-1:0] r_h, r_t; reg [QW:0] r_n; reg [23:0] r_owed;
  // write side: words each accepted request still expects; identifier and epoch; `w_p`: the request the next taken word belongs to
  reg [16:0] w_rem [0:QD-1]; reg [7:0] w_id [0:QD-1]; reg [1:0] w_ep [0:QD-1]; reg [QW-1:0] w_h, w_t, w_p; reg [QW:0] w_n, w_pn; reg [23:0] w_owed;
  function [QW-1:0] nx; input [QW-1:0] p; begin nx = (p == QD - 1) ? {QW{1'b0}} : p + 1'b1; end endfunction
  wire r_acc = rq_valid && rq_ready, w_acc = wq_valid && wq_ready;
  reg [7:0] bad;
  always @* begin
    bad = 8'd0;
    if (rst_n) begin
      bad[0] = ({{(24-IW){1'b0}}, ig_count} > r_owed);
      bad[1] = ({{(8-QW-1){1'b0}}, r_n} > lim_r);
      bad[2] = (eg_take > eg_count) || ({{(24-OW){1'b0}}, eg_take} > w_owed);
      bad[3] = k_valid && (w_n == 0 || k_id != w_id[w_h] || k_epoch != w_ep[w_h]);
      bad[4] = k_valid && (w_n != 0) && (w_rem[w_h] != 17'd0);
      bad[5] = ({{(8-QW-1){1'b0}}, w_n} > lim_w);
      bad[7] = (r_acc && {{(8-QW-1){1'b0}}, r_n} >= lim_r) || (w_acc && {{(8-QW-1){1'b0}}, w_n} >= lim_w);
    end else bad[6] = rq_ready || wq_ready || (ig_count != 0) || (eg_take != 0) || k_valid;
  end
  integer i, j; reg [QW-1:0] p; reg [QW:0] pn; reg [QW:0] rn; reg [QW-1:0] rh;
  reg [16:0] r_rem_n [0:QD-1]; reg [16:0] w_rem_n [0:QD-1];
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    r_h <= {QW{1'b0}}; r_t <= {QW{1'b0}}; r_n <= {(QW+1){1'b0}}; r_owed <= 24'd0;
    w_h <= {QW{1'b0}}; w_t <= {QW{1'b0}}; w_p <= {QW{1'b0}}; w_n <= {(QW+1){1'b0}}; w_pn <= {(QW+1){1'b0}}; w_owed <= 24'd0;
    for (i = 0; i < QD; i = i + 1) begin r_rem[i] <= 17'd0; w_rem[i] <= 17'd0; end
  end else begin
    // read stream: the words taken leave the oldest requests
    for (i = 0; i < QD; i = i + 1) r_rem_n[i] = r_rem[i];
    rh = r_h; rn = r_n;
    for (i = 0; i < NI; i = i + 1) if (i < ig_take && rn != 0) begin
      r_rem_n[rh] = r_rem_n[rh] - 17'd1;
      if (r_rem_n[rh] == 17'd0) begin rh = nx(rh); rn = rn - 1'b1; end
    end
    if (r_acc && rq_words != 16'd0) begin r_rem_n[r_t] = {1'b0, rq_words}; r_t <= nx(r_t); rn = rn + 1'b1; end
    for (i = 0; i < QD; i = i + 1) r_rem[i] <= r_rem_n[i];
    r_h <= rh; r_n <= rn;
    r_owed <= r_owed + ((r_acc) ? {8'd0, rq_words} : 24'd0) - {{(24-IW){1'b0}}, ig_take};
    // write stream: the words taken belong to the accepted requests in order; requests with no words are passed over
    for (i = 0; i < QD; i = i + 1) w_rem_n[i] = w_rem[i];
    p = w_p; pn = w_pn;
    for (i = 0; i < NO; i = i + 1) if (i < eg_take) begin
      for (j = 0; j < QD; j = j + 1) if (pn != 0 && w_rem_n[p] == 17'd0) begin p = nx(p); pn = pn - 1'b1; end
      if (pn != 0) w_rem_n[p] = w_rem_n[p] - 17'd1;
    end
    if (w_acc) begin w_rem_n[w_t] = {1'b0, wq_words}; w_id[w_t] <= wq_id; w_ep[w_t] <= wq_epoch; w_t <= nx(w_t); pn = pn + 1'b1; end
    for (i = 0; i < QD; i = i + 1) w_rem[i] <= w_rem_n[i];
    if (k_valid && w_n != 0) begin
      w_h <= nx(w_h);
      if (p == w_h && pn != 0) begin p = nx(p); pn = pn - 1'b1; end      // the acknowledged request leaves; the word pointer does not stay on it
    end
    w_p <= p; w_pn <= pn;
    w_n <= w_n + (w_acc ? 1'b1 : 1'b0) - ((k_valid && w_n != 0) ? 1'b1 : 1'b0);
    w_owed <= w_owed + (w_acc ? {8'd0, wq_words} : 24'd0) - {{(24-OW){1'b0}}, eg_take};
  end
`ifdef FORMAL
  always @* begin viol = {(16*8){1'b0}}; n_rq = 32'd0; n_wq = 32'd0; n_k = 32'd0; end
  always @(posedge clk) assert (bad == 8'd0);
`else
  integer c;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin n_rq <= 32'd0; n_wq <= 32'd0; n_k <= 32'd0; if (bad[6] && viol[6*16 +: 16] != 16'hFFFF) viol[6*16 +: 16] <= viol[6*16 +: 16] + 16'd1; end
  else begin
    for (c = 0; c < 8; c = c + 1) if (bad[c] && viol[c*16 +: 16] != 16'hFFFF) viol[c*16 +: 16] <= viol[c*16 +: 16] + 16'd1;
    n_rq <= n_rq + (r_acc ? 32'd1 : 32'd0); n_wq <= n_wq + (w_acc ? 32'd1 : 32'd0); n_k <= n_k + (k_valid ? 32'd1 : 32'd0);
  end
  initial viol = {(16*8){1'b0}};
`endif
endmodule
