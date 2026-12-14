// BEHAVIOURAL MODEL - NOT HARDWARE. A deterministic traffic source for one L1 port other than the PE's (PE-1.4, docs/32): a PROXY for
// "something on the system side uses the L1 while the PE works". It says nothing about any interconnect, host or workload; it exists to
// load a second port and to check what it reads. Nothing in this file is synthesized.
//
// Pattern (attention-like PROXY: a region that grows by short appended writes and is read in long runs):
//   writes: `cfg_wlen` words appended at the write position of the region [cfg_base, cfg_base + cfg_span words), one write request at a time,
//           `cfg_gap` cycles after the acknowledgment of the one before. The data of word a in pass p is a function of (a, p).
//   reads:  `cfg_rlen` words (or the acknowledged prefix, if shorter) from a position that walks through the acknowledged prefix, one read
//           request at a time; every word is compared with the function. Reads and writes are in flight together, on disjoint words.
//   When the region is full the source waits until nothing is in flight and starts the next pass at the start of the region.
// `errors`: read words that differ, words nobody asked for, acknowledgments with another identifier. Words are taken and offered at
// `cfg_w` per cycle at most. State changes by non-blocking assignments only.
module l1_sys_traffic #(parameter WB = 8, parameter NI = 4, parameter NO = 4, parameter IW = $clog2(NI + 1), parameter OW = $clog2(NO + 1), parameter LBW = $clog2(WB + 1)) (
  input  wire clk, input wire rst_n,
  input  wire cfg_en, input wire [15:0] cfg_rlen, input wire [15:0] cfg_wlen, input wire [15:0] cfg_gap, input wire [31:0] cfg_base, input wire [31:0] cfg_span, input wire [3:0] cfg_w,
  output wire rq_valid, input wire rq_ready, output wire [31:0] rq_addr, output wire [15:0] rq_words, output wire [LBW-1:0] rq_last,
  input  wire [IW-1:0] ig_count, input wire [NI*WB*8-1:0] ig_data, output wire [IW-1:0] ig_take,
  output wire wq_valid, input wire wq_ready, output wire [31:0] wq_addr, output wire [15:0] wq_words, output wire [LBW-1:0] wq_last, output wire [7:0] wq_id, output wire [1:0] wq_epoch,
  output reg  [OW-1:0] eg_count, output reg [NO*WB*8-1:0] eg_data, input wire [OW-1:0] eg_take,
  input  wire k_valid, input wire [7:0] k_id, input wire [1:0] k_epoch,
  output reg [31:0] errors, output reg [31:0] n_reads, output reg [31:0] n_writes, output reg [31:0] w_read, output reg [31:0] w_written
);
  function [WB*8-1:0] dat; input [31:0] a; input [31:0] p; integer b; begin for (b = 0; b < WB; b = b + 1) dat[b*8 +: 8] = (a * 37 + b * 11 + p * 101 + 3); end endfunction
  integer wp, wack, rp, pass, gapc;          // write position, acknowledged prefix, read position (words in the region); pass; cycles until the next write
  reg w_req, w_fly, r_req, r_fly; integer w_n, w_sent, w_a, r_n, r_got, r_a; reg [7:0] w_idn;
  wire full = (wp + cfg_wlen > cfg_span);
  wire [15:0] rl = (wack < cfg_rlen) ? wack[15:0] : cfg_rlen;
  assign wq_valid = rst_n && w_req; assign wq_addr = cfg_base + w_a * WB; assign wq_words = w_n[15:0]; assign wq_last = {LBW{1'b0}}; assign wq_id = w_idn; assign wq_epoch = 2'd0;
  assign rq_valid = rst_n && r_req; assign rq_addr = cfg_base + r_a * WB; assign rq_words = r_n[15:0]; assign rq_last = {LBW{1'b0}};
  wire [IW-1:0] wlim = (cfg_w < NI) ? IW'(cfg_w) : IW'(NI);
  assign ig_take = (ig_count < wlim) ? ig_count : wlim;
  integer oi, left;
  always @* begin
    left = (w_fly || w_req) ? (w_n - w_sent) : 0;
    eg_count = (w_fly && rst_n) ? ((left < cfg_w) ? ((left < NO) ? OW'(left) : OW'(NO)) : ((cfg_w < NO) ? OW'(cfg_w) : OW'(NO))) : {OW{1'b0}};
    eg_data = {(NO*WB*8){1'b0}};
    for (oi = 0; oi < NO; oi = oi + 1) if (oi < eg_count) eg_data[oi*WB*8 +: WB*8] = dat(cfg_base / WB + w_a + w_sent + oi, pass);
  end
  integer ii, e_n;
  always @(posedge clk) begin
    if (!rst_n) begin
      wp <= 0; wack <= 0; rp <= 0; pass <= 0; gapc <= 0; w_req <= 1'b0; w_fly <= 1'b0; r_req <= 1'b0; r_fly <= 1'b0; w_n <= 0; w_sent <= 0; w_a <= 0; r_n <= 0; r_got <= 0; r_a <= 0; w_idn <= 8'd0;
      errors <= 32'd0; n_reads <= 32'd0; n_writes <= 32'd0; w_read <= 32'd0; w_written <= 32'd0;
    end else if (cfg_en) begin
      e_n = 0;
      // ---- writes
      if (gapc != 0) gapc <= gapc - 1;
      if (!w_req && !w_fly && gapc == 0) begin
        if (!full) begin w_req <= 1'b1; w_a <= wp; w_n <= cfg_wlen; w_sent <= 0; w_idn <= w_idn + 8'd1; end
        else if (!r_req && !r_fly) begin wp <= 0; wack <= 0; rp <= 0; pass <= pass + 1; end      // the next pass
      end
      if (w_req && wq_ready) begin w_req <= 1'b0; w_fly <= 1'b1; end
      if (w_fly) begin w_sent <= w_sent + eg_take; w_written <= w_written + eg_take; end
      if (k_valid) begin
        if (!w_fly || k_id != w_idn || w_sent + eg_take != w_n) e_n = e_n + 1;
        w_fly <= 1'b0; wp <= wp + w_n; wack <= wp + w_n; gapc <= cfg_gap; n_writes <= n_writes + 32'd1;
      end
      // ---- reads, inside the acknowledged prefix
      if (!r_req && !r_fly && wack != 0 && !(full && !w_fly && !w_req)) begin r_req <= 1'b1; r_n <= rl; r_got <= 0; r_a <= (rp + rl > wack) ? 0 : rp; end
      if (r_req && rq_ready) begin r_req <= 1'b0; r_fly <= 1'b1; end
      for (ii = 0; ii < NI; ii = ii + 1) if (ii < ig_take) begin
        if (!r_fly || r_got + ii >= r_n) e_n = e_n + 1;
        else if (ig_data[ii*WB*8 +: WB*8] != dat(cfg_base / WB + r_a + r_got + ii, pass)) e_n = e_n + 1;
      end
      if (r_fly) begin
        r_got <= r_got + ig_take; w_read <= w_read + ig_take;
        if (r_got + ig_take == r_n) begin r_fly <= 1'b0; rp <= r_a + r_n; n_reads <= n_reads + 32'd1; end
      end else if (ig_take != 0) e_n = e_n + 1;
      errors <= errors + e_n;
    end
  end
  initial begin wp = 0; wack = 0; rp = 0; pass = 0; gapc = 0; w_req = 0; w_fly = 0; r_req = 0; r_fly = 0; w_n = 0; w_sent = 0; w_a = 0; r_n = 0; r_got = 0; r_a = 0; w_idn = 0; errors = 0; n_reads = 0; n_writes = 0; w_read = 0; w_written = 0; end
endmodule
