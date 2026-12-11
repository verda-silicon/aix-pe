// Read arbiter of one L0 bank (PE-1.3, docs/26_l0_read_arbitration.md). EXPERIMENTAL: four candidate policies, none selected.
//   NC read clients. In a cycle a client either asks for this bank (`req`: one of its lanes holds a request for a word of the bank) or does
//   not; a client keeps asking until it is granted. `sel` is the client that gets the bank if the bank reads in this cycle (one bit, or none
//   if nobody asks); `fire` says that it did. Within the client the interconnect serves the lowest lane that asks.
//   POL = 0  R0  the policy of rtl/memory/l0_banked.v (RARB = 0) for any number of clients: the lowest client first, or the highest first
//                while the pointer bit is set; the bit flips after every grant that another client was also asking for.
//   POL = 1  R1  round robin: the client after the one granted last is first.
//   POL = 2  R2  static priority: the lowest client first (the matrix readers are the lowest clients).
//   POL = 3  R3  priority levels with a bound on waiting: the lowest level `pri` first (levels may change from cycle to cycle); a client
//                that has asked for BND cycles goes before every level, the oldest first. This is rtl/memory/l0_warb.v, instantiated unchanged.
// What can be said about waiting (FORMAL, formal/rarb.py; each under: the bank reads in every cycle in which somebody asks, and a request
// persists until granted): R1 NC - 1 cycles; R3 BND + NC - 1 cycles; R2 nothing for any client but the first; R0 one cycle with two
// clients and nothing for a middle client with three or more.
module l0_rarb #(parameter NC = 3, parameter POL = 0, parameter BND = 8, parameter PW = 2, parameter AGW = 8,
                 parameter CW = (NC > 1) ? $clog2(NC) : 1) (
  input  wire clk, input wire rst_n,
  input  wire [NC-1:0] req, input wire [NC*PW-1:0] pri, input wire fire,
  output reg  [NC-1:0] sel
);
`ifdef FORMAL_RARB
  // Safety, and the bound FBND on waiting for the clients named in FMASK, under the two assumptions of the header (formal/pe1_3.py). FFREE: the
  // bank may also not read although somebody asks (it is busy): safety only. f_age[c]: the cycles client c has asked without a grant.
  parameter FBND = 0; parameter FMASK = 0; parameter FFREE = 0;
  reg f_init = 1'b1; reg f_past = 1'b0; reg [NC-1:0] f_req, f_gnt; reg [7:0] f_age [0:NC-1];
  integer f;
  always @(posedge clk) begin
    f_init <= 1'b0; f_past <= rst_n; f_req <= req; f_gnt <= fire ? sel : {NC{1'b0}};
    for (f = 0; f < NC; f = f + 1) f_age[f] <= (!rst_n || !req[f] || (fire && sel[f])) ? 8'd0 : (f_age[f] == 8'hFF) ? 8'hFF : f_age[f] + 8'd1;
  end
  always @* if (f_init) assume (!rst_n); else assume (rst_n);
  always @* if (rst_n) begin
    if (FFREE == 0) assume (fire == (|req)); else if (fire) assume (|req);
    if (f_past) for (f = 0; f < NC; f = f + 1) if (f_req[f] && !f_gnt[f]) assume (req[f]);
    assert ((sel & ~req) == {NC{1'b0}});
    assert ((sel & (sel - 1'b1)) == {NC{1'b0}});
    assert ((|req) == (|sel));
    if (FFREE == 0 && !f_init) for (f = 0; f < NC; f = f + 1) if ((FMASK >> f) & 1) assert (f_age[f] <= FBND);
  end
`endif
  generate
    if (POL < 0 || POL > 3 || NC < 1 || (POL == 3 && (BND < 1 || BND + NC > (1 << AGW)))) begin : g_illegal PE_ILLEGAL_PARAMETERS_l0_rarb u(); end
    if (POL == 3) begin : g_r3
      wire [NC-1:0] s; wire [NC*AGW-1:0] ag;
      l0_warb #(.NWC(NC), .PW(PW), .WBND(BND), .AGW(AGW)) u (.clk(clk), .rst_n(rst_n), .req(req), .pri(pri), .fire(fire), .sel(s), .age_o(ag));
      always @* sel = s;
`ifdef FORMAL_RARB
      // what makes the bound inductive: the ages of this file's observer are the arbiter's own ages
      integer fa_;
      always @* if (rst_n && !f_init && FFREE == 0) for (fa_ = 0; fa_ < NC; fa_ = fa_ + 1) assert (f_age[fa_] == {{(8-AGW){1'b0}}, ag[fa_*AGW +: AGW]});      // (with a bank free to refuse, ages saturate at different widths: the relation is needed for the bound only)
`endif
    end else begin : g_r012
      reg rev; reg [CW-1:0] ptr;
      integer i, c; reg found;
      always @* begin
        sel = {NC{1'b0}}; found = 1'b0;
        for (i = 0; i < NC; i = i + 1) begin
          c = (POL == 0) ? (rev ? NC - 1 - i : i) : (POL == 1) ? ((ptr + i) % NC) : i;
          if (!found && req[c]) begin found = 1'b1; sel[c] = 1'b1; end
        end
      end
      integer k;
      always @(posedge clk or negedge rst_n) if (!rst_n) begin rev <= 1'b0; ptr <= {CW{1'b0}}; end
      else if (fire) begin
        if ((req & ~sel) != {NC{1'b0}}) rev <= ~rev;
        for (k = 0; k < NC; k = k + 1) if (sel[k]) ptr <= (k == NC - 1) ? {CW{1'b0}} : k[CW-1:0] + 1'b1;
      end
`ifdef FORMAL_RARB
      // what makes the bounds inductive.  R1: a waiting client is at most NC - 1 - age places behind the pointer (every grant moves the pointer
      // towards it).  R0 with two clients: a client that has waited one cycle is the first of the order now.
      integer fb_;
      always @* if (rst_n && !f_init && FFREE == 0) begin
        if (POL == 1) begin
          assert (ptr < NC);
          for (fb_ = 0; fb_ < NC; fb_ = fb_ + 1) assert (f_age[fb_] + ((fb_ + NC - ptr) % NC) <= NC - 1);
        end
        if (POL == 0 && NC == 2) for (fb_ = 0; fb_ < NC; fb_ = fb_ + 1) assert (f_age[fb_] == 0 || (f_age[fb_] == 1 && fb_ == (rev ? NC - 1 : 0)));
      end
`endif
    end
  endgenerate
endmodule
