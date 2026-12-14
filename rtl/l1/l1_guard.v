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
    if (RLAT < 1 || RLAT > 2 || WQ < 1 || WQ > 128 || (WB & (WB - 1)) != 0 || (WB % MASKG) != 0 || CAPW < 1 || CAPW > (1 << AW)) begin : g_illegal PE_ILLEGAL_PARAMETERS_l1_guard u(); end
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
endmodule
