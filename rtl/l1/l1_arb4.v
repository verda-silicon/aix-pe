// Bank arbiter R4 of the L1: an urgent bit and round robin (PE-1.4 closure, package E4; section 10 of the plan: "a lightweight urgent-bit plus
// round-robin policy"). EXPERIMENTAL: selected by l1_xbar with POL = 4; the policies R0 to R3 are rtl/memory/l0_rarb.v, unchanged.
//   The ports of rtl/memory/l0_rarb.v. A client is URGENT in a cycle if its level `pri` is 0 (levels may change from cycle to cycle). The bank goes
//   to the first urgent client that asks, counted from the pointer; if no urgent client asks, to the first client that asks, counted from the
//   pointer. The pointer is the client after the one granted last. There is no age and no counter: the state is the pointer.
//   What can be said about waiting (FORMAL, formal/pe1_4c.py; under: the bank is used in every cycle in which somebody asks, a request persists
//   until granted): a client that asks and is urgent is granted within NC - 1 cycles of becoming urgent (every grant in between goes to an urgent
//   client between the pointer and it). A client that is not urgent has NO bound while urgent clients keep asking: unlike R3, nothing here ages.
//   If no client is ever urgent, or all always are, this is R1.
module l1_arb4 #(parameter NC = 4, parameter PW = 2, parameter CW = (NC > 1) ? $clog2(NC) : 1) (
  input  wire clk, input wire rst_n,
  input  wire [NC-1:0] req, input wire [NC*PW-1:0] pri, input wire fire,
  output reg  [NC-1:0] sel
);
  generate if (NC < 1) begin : g_illegal PE_ILLEGAL_PARAMETERS_l1_arb4 u(); end endgenerate
  reg [CW-1:0] ptr;
  reg [NC-1:0] urg; integer u;
  always @* for (u = 0; u < NC; u = u + 1) urg[u] = (pri[u*PW +: PW] == {PW{1'b0}});
  wire any_u = |(req & urg);
  integer i, c; reg found;
  always @* begin
    sel = {NC{1'b0}}; found = 1'b0;
    for (i = 0; i < NC; i = i + 1) begin
      c = (ptr + i) % NC;
      if (!found && req[c] && (urg[c] || !any_u)) begin found = 1'b1; sel[c] = 1'b1; end
    end
  end
  integer k;
  always @(posedge clk or negedge rst_n) if (!rst_n) ptr <= {CW{1'b0}};
  else if (fire) for (k = 0; k < NC; k = k + 1) if (sel[k]) ptr <= (k == NC - 1) ? {CW{1'b0}} : k[CW-1:0] + 1'b1;
`ifdef FORMAL_RARB
  // Safety; and the bound FBND for the clients named in FMASK on f_uage (the cycles a client has asked AND been urgent without a grant), or with
  // FNU = 1 on f_age (the cycles it has asked, urgent or not: expected to fail). FFREE: the bank may also not be used although somebody asks.
  parameter FBND = 0; parameter FMASK = 0; parameter FFREE = 0; parameter FNU = 0;
  reg f_init = 1'b1; reg f_past = 1'b0; reg [NC-1:0] f_req, f_gnt; reg [7:0] f_age [0:NC-1], f_uage [0:NC-1];
  integer f;
  always @(posedge clk) begin
    f_init <= 1'b0; f_past <= rst_n; f_req <= req; f_gnt <= fire ? sel : {NC{1'b0}};
    for (f = 0; f < NC; f = f + 1) begin
      f_age[f] <= (!rst_n || !req[f] || (fire && sel[f])) ? 8'd0 : (f_age[f] == 8'hFF) ? 8'hFF : f_age[f] + 8'd1;
      f_uage[f] <= (!rst_n || !req[f] || !urg[f] || (fire && sel[f])) ? 8'd0 : (f_uage[f] == 8'hFF) ? 8'hFF : f_uage[f] + 8'd1;
    end
  end
  always @* if (f_init) assume (!rst_n); else assume (rst_n);
  always @* if (rst_n) begin
    if (FFREE == 0) assume (fire == (|req)); else if (fire) assume (|req);
    if (f_past) for (f = 0; f < NC; f = f + 1) if (f_req[f] && !f_gnt[f]) assume (req[f]);
    assert ((sel & ~req) == {NC{1'b0}});
    assert ((sel & (sel - 1'b1)) == {NC{1'b0}});
    assert ((|req) == (|sel));
    assert (!any_u || (sel & urg) != {NC{1'b0}});                         // an urgent client that asks is never passed by one that is not
    if (FFREE == 0 && !f_init) begin
      assert (ptr < NC);
      for (f = 0; f < NC; f = f + 1) if ((FMASK >> f) & 1) assert ((FNU ? f_age[f] : f_uage[f]) <= FBND);
      // what makes the bound inductive: an urgent waiting client is at most NC - 1 - (its urgent age) places behind the pointer
      if (!FNU) for (f = 0; f < NC; f = f + 1) assert (f_uage[f] + ((f + NC - ptr) % NC) <= NC - 1);
    end
  end
`endif
endmodule
