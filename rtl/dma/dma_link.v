// Link controller of the PE's L1 port (PE-1.4 closure, docs/39 section 2: clauses FL-6, AB-1 to AB-4, EP-3). EXPERIMENTAL.
// The client side of the flush handshake of one L1 port (rtl/l1/l1_guard.v), and the one place that decides that the link is up.
//
//   REQ   from the PE's reset, and after every abort: fl_req = 1 until fl_done = 1 is seen
//   REL   fl_req = 0 until fl_done = 0 is seen: the port has opened (its epoch was incremented, its window latched)
//   RUN   `link_up`: the DMA controllers may issue. If fl_done = 1 is seen here the L1 was reset (clause FL-5): `abort` in that cycle.
//         A link error reported by a controller (`lk_err`: the L1 refused a request the controller had passed) aborts in the following cycle.
//   `abort` (one cycle) ends every outstanding descriptor of both directions as ABORTED (the controllers), and `lrst_n` is low in the
//   cycle after it: the local reset of the blocks that have no abort input of their own (the read-out engine, the ingress buffer). It is
//   generated from a flip-flop, so it changes only at a clock edge; the PE's own reset passes through it unchanged.
// The controller issues nothing itself and has no knowledge of descriptors. No new transaction can be issued before the flush has completed:
// `link_up` is high in RUN only (clause FL-6).
module dma_link (
  input  wire clk, input wire rst_n,
  input  wire fl_done, input wire lk_err,
  output wire fl_req, output wire link_up, output wire lkab, output wire lrst_n,
  // observation: sticky link error; aborts so far (saturating)
  output reg st_lkerr, output reg [7:0] o_aborts
);
  localparam [1:0] S_REQ = 2'd0, S_REL = 2'd1, S_RUN = 2'd2;
  reg [1:0] st; reg err_q, ab_q;
  assign fl_req = (st == S_REQ);
  assign link_up = (st == S_RUN);
  assign lkab = (st == S_RUN) && (fl_done || err_q);
  assign lrst_n = rst_n && !ab_q;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin st <= S_REQ; err_q <= 1'b0; ab_q <= 1'b0; st_lkerr <= 1'b0; o_aborts <= 8'd0; end
  else begin
    err_q <= lk_err && (st == S_RUN) && !lkab;
    ab_q <= lkab;
    if (lk_err) st_lkerr <= 1'b1;
    case (st)
      S_REQ:   if (fl_done) st <= S_REL;
      S_REL:   if (!fl_done) st <= S_RUN;
      default: if (lkab) begin st <= S_REQ; if (o_aborts != 8'hFF) o_aborts <= o_aborts + 8'd1; end
    endcase
  end
endmodule
