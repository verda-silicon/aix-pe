// Write arbiter of one L0 bank (phase 5.2.4e.1, docs/59): priority levels with an optional bound on waiting.
//   NWC clients. In a cycle a client either asks for this bank (`req`) or does not; a client keeps asking until it is
//   granted (its lane holds the word). `pri` gives each client a level, 0 first; the levels may change from cycle to
//   cycle (the vector-unit client's level follows the criticality of its operation in progress).
//   `sel` is the client that gets the bank if the bank writes in this cycle (one bit, or none if nobody asks);
//   `fire` says that it did.
//   age[c]: the cycles client c has asked without a grant, saturating; cleared when it is granted or does not ask.
//   WBND = 0: the lowest level wins, ties to the lowest client.
//   WBND > 0: a client whose age has reached WBND goes before every level; among such clients the oldest wins, ties to
//   the lowest client. If the bank writes in every cycle in which somebody asks (a 1R1W bank that accepts every cycle),
//   no client waits longer than WBND + NWC - 1 cycles, whatever the levels are and however the other clients ask:
//   at most NWC - 1 clients can be at least as old, and each of them leaves the set when it is granted.
//   That bound is asserted under FORMAL (formal/warb.py); it does not hold for a bank that is busy with reads or does
//   not accept every cycle, where the wait is the bank's and not the arbitration's.
module l0_warb #(parameter NWC = 3, parameter PW = 2, parameter WBND = 0, parameter AGW = 8) (
  input  wire clk, input wire rst_n,
  input  wire [NWC-1:0] req, input wire [NWC*PW-1:0] pri, input wire fire,
  output reg  [NWC-1:0] sel, output wire [NWC*AGW-1:0] age_o
);
  reg [AGW-1:0] age [0:NWC-1];
  integer c; reg found; reg [PW:0] bl; reg [AGW-1:0] ba; reg bp;
  reg [31:0] bx;
  always @* begin
    // the best client: promoted before not promoted; among promoted the greatest age; among the others the lowest level; then the lowest index
    found = 1'b0; bx = 0; bl = 0; ba = 0; bp = 1'b0;
    for (c = 0; c < NWC; c = c + 1) if (req[c]) begin
      if (!found) begin found = 1'b1; bx = c; bl = {1'b0, pri[c*PW +: PW]}; ba = age[c]; bp = (WBND != 0) && (age[c] >= WBND); end
      else if ((WBND != 0) && (age[c] >= WBND)) begin
        if (!bp || age[c] > ba) begin bx = c; bl = {1'b0, pri[c*PW +: PW]}; ba = age[c]; bp = 1'b1; end
      end else if (!bp && {1'b0, pri[c*PW +: PW]} < bl) begin bx = c; bl = {1'b0, pri[c*PW +: PW]}; ba = age[c]; end
    end
    sel = {NWC{1'b0}};
    if (found) sel[bx] = 1'b1;
  end
  integer i;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    for (i = 0; i < NWC; i = i + 1) age[i] <= {AGW{1'b0}};
  end else begin
    for (i = 0; i < NWC; i = i + 1) begin
      if (!req[i] || (fire && sel[i])) age[i] <= {AGW{1'b0}};
      else if (age[i] != {AGW{1'b1}}) age[i] <= age[i] + 1'b1;
    end
  end
  genvar gc;
  generate
    for (gc = 0; gc < NWC; gc = gc + 1) begin : g_age assign age_o[gc*AGW +: AGW] = age[gc]; end
  endgenerate
`ifdef FORMAL
  // the bank writes whenever somebody asks; a client that asks keeps asking until it is granted
  reg f_past = 1'b0; reg [NWC-1:0] f_req; reg [NWC-1:0] f_gnt; reg [AGW-1:0] f_age [0:NWC-1];
  integer f;
  always @(posedge clk) begin
    f_past <= rst_n; f_req <= req; f_gnt <= fire ? sel : {NWC{1'b0}};
    for (f = 0; f < NWC; f = f + 1) f_age[f] <= age[f];
  end
  reg f_init = 1'b1;
  always @(posedge clk) f_init <= 1'b0;
  always @* if (f_init) assume (!rst_n);          // the first cycle is a reset cycle
  always @* if (rst_n) begin
`ifndef FORMAL_FREE
    assume (fire == (|req));                      // FORMAL_FREE: the bank may also not write (busy, or a read has it): the bound does not apply, everything else does
`else
    if (fire) assume (|req);
`endif
    if (f_past) for (f = 0; f < NWC; f = f + 1) if (f_req[f] && !f_gnt[f]) assume (req[f]);
    // one client at most, and only one that asks
    assert ((sel & ~req) == {NWC{1'b0}});
    assert ((sel & (sel - 1'b1)) == {NWC{1'b0}});
    assert ((|req) == (|sel));
    for (f = 0; f < NWC; f = f + 1) begin
`ifndef FORMAL_FREE
      if (WBND != 0) assert (age[f] <= WBND + NWC - 1);              // the bound on waiting
`endif
      if (f_past && f_req[f] && !f_gnt[f]) assert ((f_age[f] == {AGW{1'b1}}) ? (age[f] == {AGW{1'b1}}) : (age[f] == f_age[f] + 1'b1));      // an age grows by one while the client waits and stays at its maximum (no wrap)
      if (f_past && (!f_req[f] || f_gnt[f])) assert (age[f] == {AGW{1'b0}});                                    // and is cleared by a grant
    end
  end
`endif
endmodule
