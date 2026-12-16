// Port guard of the L1 memory subsystem (PE-1.4 closure, docs/39: L1 port contract version 2). One per port, in front of its two channels.
// EXPERIMENTAL: nothing here is a selected organisation.
//
//   State of the port (clauses FL-1 to FL-9):
//     HELD      the cycle after the L1's reset: fl_done = 1. With the reset itself and the CLOSED state that follows, a client samples fl_done = 1
//               at least twice without having asked for it: that is how it learns of an L1 reset (clause FL-5). It does not have to answer for the
//               port to go on: a handshake that waited for the client's fl_req here would deadlock against a client that had already raised and
//               dropped fl_req while the L1 was still in reset (found by the protocol scenarios of the closure and corrected)
//     OPEN      requests are accepted, data moves
//     FLUSHING  fl_req was seen: `flush` empties both channels; RLAT cycles, after which no response of a read granted before can still return
//     CLOSED    fl_done = 1; when fl_req = 0 is seen the port opens: its epoch is incremented and its window latched
//   `flush` is high in every state but OPEN. The bound from fl_req to fl_done (RLAT + 1 cycles) needs nothing from the client or from another port.
//
//   Validation (clauses VA-1 to VA-6): a request is checked in the cycle it is offered. A request that is not legal is REFUSED: `*_err` with
//   valid && ready and a code; it does not reach the channel, so it enters no queue, causes no bank access and is never answered.
//     1 ZERO   no words                      2 ALIGN  the byte address is not a multiple of the word
//     3 LAST   more valid bytes in the last word than a word has, or (write) not a multiple of the mask granule
//     4 RANGE  the run is not inside the port's window [w_lo, w_hi) of word addresses: computed in 33 bits from the whole 32-bit address, never wrapped
//     5 DUPID  (write) the identifier equals that of a write request of this port that is accepted and not acknowledged
//     6 EPOCH  (write) the epoch is not the port's
//   The lowest code that applies is reported. Ready depends on registered state only (the channel's ready and the port state).
//   The window is latched when the port opens (word addresses; a limit beyond the capacity is latched as the capacity), so it changes only on a quiescent port.
//   A window is access containment; it says nothing about ownership.
module l1_guard #(parameter WB = 8, parameter AW = 10, parameter CAPW = 1024, parameter MASKG = 1, parameter RLAT = 1, parameter WQ = 4, parameter EPW = 2,
                  parameter LBW = $clog2(WB + 1), parameter SBW = (WB > 1) ? $clog2(WB) : 1, parameter QPW = (WQ > 1) ? $clog2(WQ) : 1) (
  input  wire clk, input wire rst_n,
  input  wire fl_req, output wire fl_done, output wire [EPW-1:0] p_epoch,
  input  wire [AW:0] cfg_wlo, input wire [AW:0] cfg_whi,
  // the client's side
  input  wire rq_valid, output wire rq_ready, output wire rq_err, output wire [2:0] rq_code, input wire [31:0] rq_addr, input wire [15:0] rq_words, input wire [LBW-1:0] rq_last,
  input  wire wq_valid, output wire wq_ready, output wire wq_err, output wire [2:0] wq_code, input wire [31:0] wq_addr, input wire [15:0] wq_words, input wire [LBW-1:0] wq_last,
  input  wire [7:0] wq_id, input wire [EPW-1:0] wq_epoch,
  // the channels' side
  output wire c_rq_valid, input wire c_rq_ready, output wire c_wq_valid, input wire c_wq_ready, input wire k_valid,
  output wire flush,
  // observation: the port is open; the window in use; sticky: a request was refused
  output wire o_open, output wire [AW:0] o_wlo, output wire [AW:0] o_whi, output reg st_refused
);
  generate
    if (RLAT < 1 || RLAT > 4 || WQ < 1 || WQ > 128 || (WB & (WB - 1)) != 0 || (WB % MASKG) != 0 || CAPW < 1 || CAPW > (1 << AW)) begin : g_illegal PE_ILLEGAL_PARAMETERS_l1_guard u(); end
  endgenerate
  localparam [1:0] S_HELD = 2'd0, S_OPEN = 2'd1, S_FLUSH = 2'd2, S_CLOSED = 2'd3;
  reg [1:0] st; reg [1:0] dr; reg [EPW-1:0] ep; reg [AW:0] wlo, whi;
  wire open = (st == S_OPEN);
  assign flush = !open; assign fl_done = (st == S_HELD) || (st == S_CLOSED); assign p_epoch = ep;
  assign o_open = open; assign o_wlo = wlo; assign o_whi = whi;
  // ---- validation: read
  wire [31:0] r_w = rq_addr >> $clog2(WB);
  wire [32:0] r_end = {1'b0, r_w} + {17'd0, rq_words};
  wire r_zero = (rq_words == 16'd0);
  wire r_align = (WB > 1) && (rq_addr[SBW-1:0] != {SBW{1'b0}});
  wire r_last = ({{(32-LBW){1'b0}}, rq_last} > WB);
  wire r_range = ({1'b0, r_w} < {{(32-AW){1'b0}}, wlo}) || (r_end > {{(32-AW){1'b0}}, whi});
  wire r_bad = r_zero || r_align || r_last || r_range;
  assign rq_code = r_zero ? 3'd1 : r_align ? 3'd2 : r_last ? 3'd3 : r_range ? 3'd4 : 3'd0;
  assign rq_ready = rst_n && open && c_rq_ready;
  assign rq_err = rq_valid && rq_ready && r_bad;
  assign c_rq_valid = rq_valid && open && !r_bad;
  // ---- validation: write
  reg [7:0] oi [0:WQ-1]; reg [WQ-1:0] ov; reg [QPW-1:0] oh, ot;      // identifiers of the write requests accepted and not acknowledged (acknowledgments are in order)
  reg w_dup; integer d;
  always @* begin w_dup = 1'b0; for (d = 0; d < WQ; d = d + 1) if (ov[d] && oi[d] == wq_id) w_dup = 1'b1; end
  wire [31:0] w_w = wq_addr >> $clog2(WB);
  wire [32:0] w_end = {1'b0, w_w} + {17'd0, wq_words};
  wire w_zero = (wq_words == 16'd0);
  wire w_align = (WB > 1) && (wq_addr[SBW-1:0] != {SBW{1'b0}});
  wire w_last = ({{(32-LBW){1'b0}}, wq_last} > WB) || (MASKG > 1 && (wq_last % MASKG) != 0);
  wire w_range = ({1'b0, w_w} < {{(32-AW){1'b0}}, wlo}) || (w_end > {{(32-AW){1'b0}}, whi});
  wire w_epoch = (wq_epoch != ep);
  wire w_bad = w_zero || w_align || w_last || w_range || w_dup || w_epoch;
  assign wq_code = w_zero ? 3'd1 : w_align ? 3'd2 : w_last ? 3'd3 : w_range ? 3'd4 : w_dup ? 3'd5 : w_epoch ? 3'd6 : 3'd0;
  assign wq_ready = rst_n && open && c_wq_ready;
  assign wq_err = wq_valid && wq_ready && w_bad;
  assign c_wq_valid = wq_valid && open && !w_bad;
  wire w_acc = c_wq_valid && c_wq_ready;
  // ---- state
  wire [AW:0] capw = CAPW;
  integer i;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    st <= S_HELD; dr <= 2'd0; ep <= {EPW{1'b0}}; wlo <= {(AW+1){1'b0}}; whi <= {(AW+1){1'b0}}; st_refused <= 1'b0; ov <= {WQ{1'b0}}; oh <= {QPW{1'b0}}; ot <= {QPW{1'b0}};
  end else begin
    case (st)
      S_HELD:   st <= S_CLOSED;
      S_OPEN:   if (fl_req) begin st <= S_FLUSH; dr <= RLAT[1:0] - 2'd1; end
      S_FLUSH:  if (dr == 2'd0) st <= S_CLOSED; else dr <= dr - 2'd1;
      default:  if (!fl_req) begin st <= S_OPEN; ep <= ep + 1'b1; wlo <= cfg_wlo; whi <= (cfg_whi > capw) ? capw : cfg_whi; end
    endcase
    if (rq_err || wq_err) st_refused <= 1'b1;
    if (!open) begin ov <= {WQ{1'b0}}; oh <= {QPW{1'b0}}; ot <= {QPW{1'b0}}; end
    else begin
      if (w_acc) begin oi[ot] <= wq_id; ov[ot] <= 1'b1; ot <= (ot == WQ - 1) ? {QPW{1'b0}} : ot + 1'b1; end
      if (k_valid) begin ov[oh] <= 1'b0; oh <= (oh == WQ - 1) ? {QPW{1'b0}} : oh + 1'b1; end
    end
  end
`ifdef FORMAL_L1
  // PE-1.4 closure (formal/pe1_4c.py, group guard). An inductive invariant of this module with every input free (requests, the flush request, the window
  // inputs, the channels' readies). ASSUMED of the channel behind it, and shown there (rtl/l1/l1_wr.v, its counting invariant): it accepts a write request
  // only while fewer than WQ are outstanding, and it acknowledges only a request that is outstanding, oldest first.
  //   G1  what reaches a channel is legal: words, alignment, valid bytes, and the whole run inside the latched window, which lies inside the capacity
  //       (so no address beyond the capacity can reach a channel, and none is ever wrapped: clauses VA-1, VA-3, VA-4)
  //   G2  a write request that reaches the channel carries the port's epoch and an identifier that no outstanding write request has (EP-1, ID-3)
  //   G3  the identifiers of the outstanding write requests are pairwise distinct (live transaction identity uniqueness)
  //   G4  the port is flushed exactly while it is not open; a flush lasts RLAT cycles; fl_done exactly in HELD and CLOSED (FL-1 to FL-3)
  //   G5  the epoch changes only when the port opens, by one; the window changes only then (FL-4, FL-9)
  integer f, g; reg [QPW:0] f_n; reg [WQ-1:0] f_in; reg [QPW-1:0] f_x;
  reg f_pv; reg [1:0] f_st; reg [EPW-1:0] f_ep; reg [AW:0] f_lo, f_hi; reg f_flreq; reg [1:0] f_fl;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin f_pv <= 1'b0; f_fl <= 2'd0; end else begin
    f_pv <= 1'b1; f_st <= st; f_ep <= ep; f_lo <= wlo; f_hi <= whi; f_flreq <= fl_req;
    f_fl <= (st == S_OPEN && fl_req) ? 2'd0 : (st == S_FLUSH) ? f_fl + 2'd1 : 2'd0;
  end
  always @* if (rst_n) begin
    f_n = {(QPW+1){1'b0}}; for (f = 0; f < WQ; f = f + 1) f_n = f_n + ov[f];
    assume (!c_wq_ready || f_n < WQ);
    assume (!k_valid || (open && f_n != 0));
    // the table: the valid entries are the f_n entries from oh on, and ot is behind them
    f_in = {WQ{1'b0}}; f_x = oh;
    for (f = 0; f < WQ; f = f + 1) begin if (f < f_n) f_in[f_x] = 1'b1; f_x = (f_x == WQ - 1) ? {QPW{1'b0}} : f_x + 1'b1; end
    assert (oh < WQ && ot < WQ && f_in == ov && ((oh + f_n) % WQ) == ot);
    assert (open || f_n == 0 || st == S_FLUSH);
    for (f = 0; f < WQ; f = f + 1) for (g = 0; g < WQ; g = g + 1) if (f < g) assert (!(ov[f] && ov[g] && oi[f] == oi[g]));                       // G3
    assert (whi <= capw);
    if (c_rq_valid) begin                                                                                                                         // G1
      assert (open && rq_words != 16'd0 && (WB == 1 || rq_addr[SBW-1:0] == {SBW{1'b0}}) && {{(32-LBW){1'b0}}, rq_last} <= WB);
      assert ({1'b0, r_w} >= {{(32-AW){1'b0}}, wlo} && r_end <= {{(32-AW){1'b0}}, whi} && r_end <= {{(32-AW){1'b0}}, capw});
    end
    if (c_wq_valid) begin                                                                                                                         // G1, G2
      assert (open && wq_words != 16'd0 && (WB == 1 || wq_addr[SBW-1:0] == {SBW{1'b0}}) && {{(32-LBW){1'b0}}, wq_last} <= WB && (MASKG == 1 || (wq_last % MASKG) == 0));
      assert ({1'b0, w_w} >= {{(32-AW){1'b0}}, wlo} && w_end <= {{(32-AW){1'b0}}, whi} && w_end <= {{(32-AW){1'b0}}, capw});
      assert (wq_epoch == ep);
      for (f = 0; f < WQ; f = f + 1) assert (!(ov[f] && oi[f] == wq_id));
    end
    assert (!(rq_err && c_rq_valid) && !(wq_err && c_wq_valid));
    assert (flush == !open && fl_done == (st == S_HELD || st == S_CLOSED));                                                                       // G4
    assert (st != S_FLUSH || ({1'b0, f_fl} + {1'b0, dr} == RLAT - 1));
    if (f_pv) begin
      if (f_st == S_OPEN && f_flreq) assert (st == S_FLUSH);
      if (f_st == S_FLUSH) assert (st == S_CLOSED || (st == S_FLUSH && f_fl != 2'd0));      // with the relation above: a flush lasts RLAT cycles, never more
      if (f_st == S_CLOSED && st == S_OPEN) assert (ep == f_ep + 1'b1);                                                                           // G5
      else assert (ep == f_ep && wlo == f_lo && whi == f_hi);
    end
  end
`ifdef FORMAL_GFL
  // PE-1.5 stage f.3 (docs/86 section 4): the DISCHARGE of the read channel's flush assumption. The monitor is the read channel's (rtl/l1/l1_rd.v, FORMAL_L1:
  // f_flc, f_flq, f_fr), copied line by line and fed by this module's `flush`. ASSERTED: when a flush ends it lasted at least RLAT cycles, or `flush` has been
  // high without interruption since the reset (HELD, then CLOSED: nothing was granted before a reset). The three lines below it tie the monitor to the state.
  reg [2:0] g_flc; reg g_flq; reg g_fr;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin g_flc <= 3'd0; g_flq <= 1'b0; g_fr <= 1'b1; end else begin g_flq <= flush; g_flc <= !flush ? 3'd0 : (g_flc == 3'd7) ? 3'd7 : g_flc + 3'd1; if (!flush) g_fr <= 1'b0; end
  always @* if (rst_n) begin
    if (g_flq && !flush) assert (g_flc >= RLAT || g_fr);                                         // THE STATEMENT the read channel assumes
    if (st == S_HELD) assert (g_fr);
    if (st == S_FLUSH) assert (!g_fr && ({1'b0, g_flc} + {2'd0, dr} == RLAT - 1));
    if (st == S_CLOSED) assert (g_fr || g_flc >= RLAT);
    cover (g_flq && !flush && g_fr && g_flc < RLAT);                                              // the legal early opening after a reset (reachable with RLAT >= 3)
    cover (g_flq && !flush && !g_fr);
  end
`endif
  // reachability (formal/pe1_4c.py, cover runs): the table full; a flush that finds write requests outstanding; the epoch wrapped; every refusal code; a
  // refusal and an acceptance side by side; the window latched as the capacity
  reg f_wrapped; always @(posedge clk or negedge rst_n) if (!rst_n) f_wrapped <= 1'b0; else if (f_pv && f_ep == {EPW{1'b1}} && ep == {EPW{1'b0}}) f_wrapped <= 1'b1;
  always @* if (rst_n) begin
    cover (f_n == WQ);
    cover (st == S_FLUSH && f_n != 0);
    cover (f_wrapped && open);
    cover (rq_err && rq_code == 3'd1); cover (rq_err && rq_code == 3'd4);
    if (WB > 1) begin cover (rq_err && rq_code == 3'd2); cover (rq_err && rq_code == 3'd3); end      // with one-byte words no address is misaligned and no count of valid bytes too large
    cover (wq_err && wq_code == 3'd1); cover (wq_err && wq_code == 3'd4); cover (wq_err && wq_code == 3'd5); cover (wq_err && wq_code == 3'd6);
    cover (rq_err && c_wq_valid && c_wq_ready);
    cover (open && whi == capw && cfg_whi > capw);
    cover (open && k_valid && c_wq_valid && c_wq_ready);
  end
`endif
endmodule
