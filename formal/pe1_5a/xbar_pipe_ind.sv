// PE-1.5a, FA7 (acceptance criterion AC-48): the response pipeline of rtl/l1/l1_xbar.v with the banks rtl/l1/l1_bank.v, as an INDUCTIVE invariant. FORMAL ONLY.
// The RTL is unchanged. The driver connects the probe wires p_* to the registers of the flattened design (formal/pe1_5a.py, `probes`):
//   p_mem  the words of every bank; p_q1, p_q2 the banks' two output registers; p_v, p_t, p_k per read lane: the valid, tag and bank pipelines of the lane.
// Environment: every lane request (valid, address, tag; write data and mask), the oldest-lane pointers, the levels and a reset are free in every cycle.
// One symbolic word address `fa`. The harness keeps the HISTORY of that word as the bank port sees it: `fm` is the word after the granted writes for `fa`,
// under their masks, and is known from the first complete write on (the banks are not reset).
//   P1  the bank word at `fa` IS the history: p_mem[fa] = fm                                   (the watched value is the actual memory content)
//   P2  the lane pipelines of the RTL hold exactly the grants of the last RLAT cycles, with their tags and banks
//   P3  a read granted for `fa` is in the output register of fa's bank: after one cycle in q1, after two in q2, with the word as it was AT THE GRANT
//   P4  what the port sees: a response exists exactly RLAT cycles after a grant, on that lane, with the tag of the grant; the response of a read granted
//       for `fa` carries the word as it was at the grant (a write of the same cycle is not seen)
//   P5  a single-port bank (TP = 0) is never read and written in one cycle
module xbar_pipe_ind #(parameter NB = 2, parameter DEPTH = 2, parameter WB = 1, parameter MASKG = 1, parameter TP = 0, parameter RLAT = 2, parameter NP = 1, parameter NLR = 2, parameter NLW = 2,
                       parameter TGW = 2, parameter POL = 1, parameter BND = 4) (input wire clk);
  localparam AW = $clog2(NB * DEPTH), TR = NP * NLR, TW = NP * NLW, MKW = WB / MASKG, BWD = (NB > 1) ? $clog2(NB) : 1, DW = (DEPTH > 1) ? $clog2(DEPTH) : 1, FWW = (NLW > 1) ? $clog2(NLW) : 1, NCA = 2 * NP;
  (* anyseq *) reg [TR-1:0] rq_valid; (* anyseq *) reg [TR*AW-1:0] rq_addr; (* anyseq *) reg [TR*TGW-1:0] rq_tag;
  (* anyseq *) reg [TW-1:0] wr_valid; (* anyseq *) reg [TW*AW-1:0] wr_addr; (* anyseq *) reg [TW*WB*8-1:0] wr_data; (* anyseq *) reg [TW*MKW-1:0] wr_mask; (* anyseq *) reg [NP*FWW-1:0] wr_first;
  (* anyseq *) reg [NCA*2-1:0] cfg_pri; (* anyseq *) reg rst_any;
  (* anyconst *) reg [AW-1:0] fa;
  reg f_init = 1'b1; always @(posedge clk) f_init <= 1'b0;
  wire rst_n = !f_init && !rst_any;
  always @* if (!rst_n) begin assume (rq_valid == 0); assume (wr_valid == 0); end      // a channel in reset holds no lane request (l1_rd, l1_wr)
  wire [TR-1:0] rq_grant, rs_valid; wire [TR*TGW-1:0] rs_tag; wire [TR*WB*8-1:0] rs_data; wire [TW-1:0] wr_grant;
  wire [NB-1:0] b_rd, b_wr; wire [NB*NCA-1:0] b_req, b_gnt;
  l1_xbar #(.NB(NB), .WB(WB), .DEPTH(DEPTH), .MASKG(MASKG), .TP(TP), .RLAT(RLAT), .NP(NP), .NLR(NLR), .NLW(NLW), .TGW(TGW), .POL(POL), .BND(BND)) dut (.*);
  // ---- probes. Each probe is the output of a buffer cell (pb_*) whose input the driver connects to the named register of the unchanged RTL. A probe
  //      left unconnected would be a free value and could only make an assertion FAIL: no assumption is made on a probe anywhere
  wire [NB*DEPTH*WB*8-1:0] p_mem; (* anyseq *) reg [NB*DEPTH*WB*8-1:0] pf_p_mem; \$pos #(.A_SIGNED(0), .A_WIDTH(NB*DEPTH*WB*8), .Y_WIDTH(NB*DEPTH*WB*8)) pb_p_mem (.A(pf_p_mem), .Y(p_mem)); wire [NB*WB*8-1:0] p_q1; (* anyseq *) reg [NB*WB*8-1:0] pf_p_q1; \$pos #(.A_SIGNED(0), .A_WIDTH(NB*WB*8), .Y_WIDTH(NB*WB*8)) pb_p_q1 (.A(pf_p_q1), .Y(p_q1)); wire [NB*WB*8-1:0] p_q2; (* anyseq *) reg [NB*WB*8-1:0] pf_p_q2; \$pos #(.A_SIGNED(0), .A_WIDTH(NB*WB*8), .Y_WIDTH(NB*WB*8)) pb_p_q2 (.A(pf_p_q2), .Y(p_q2));
  wire [TR*RLAT-1:0] p_v; (* anyseq *) reg [TR*RLAT-1:0] pf_p_v; \$pos #(.A_SIGNED(0), .A_WIDTH(TR*RLAT), .Y_WIDTH(TR*RLAT)) pb_p_v (.A(pf_p_v), .Y(p_v)); wire [TR*RLAT*TGW-1:0] p_t; (* anyseq *) reg [TR*RLAT*TGW-1:0] pf_p_t; \$pos #(.A_SIGNED(0), .A_WIDTH(TR*RLAT*TGW), .Y_WIDTH(TR*RLAT*TGW)) pb_p_t (.A(pf_p_t), .Y(p_t)); wire [TR*RLAT*BWD-1:0] p_k; (* anyseq *) reg [TR*RLAT*BWD-1:0] pf_p_k; \$pos #(.A_SIGNED(0), .A_WIDTH(TR*RLAT*BWD), .Y_WIDTH(TR*RLAT*BWD)) pb_p_k (.A(pf_p_k), .Y(p_k));
  function [BWD-1:0] bk; input [AW-1:0] a; begin bk = (NB > 1) ? a[BWD-1:0] : 1'b0; end endfunction
  function [DW-1:0] rw; input [AW-1:0] a; begin rw = (DEPTH > 1) ? (a >> ((NB > 1) ? BWD : 0)) : 1'b0; end endfunction
  wire [BWD-1:0] fb = bk(fa); wire [DW-1:0] fr = rw(fa);
  wire [WB*8-1:0] m_fa = p_mem[(fb * DEPTH + fr) * WB * 8 +: WB*8];
  // ---- the history of the word, and the harness's own record of the grants
  reg [WB*8-1:0] fm; reg fm_known; reg [TR-1:0] g1, g2, h1, h2; reg [TR*TGW-1:0] t1, t2; reg [TR*AW-1:0] a1, a2; reg [TR*WB*8-1:0] d1, d2;
  integer i, m; reg [WB*8-1:0] nxt;
  always @(posedge clk) begin
    if (!rst_n) begin g1 <= 0; g2 <= 0; end else begin g1 <= rq_grant; g2 <= g1; end
    t1 <= rq_tag; t2 <= t1; a1 <= rq_addr; a2 <= a1;
    for (i = 0; i < TR; i = i + 1) begin h1[i] <= (rq_addr[i*AW +: AW] == fa) && fm_known; d1[i*WB*8 +: WB*8] <= fm; end
    h2 <= h1; d2 <= d1;
    if (!rst_n) begin h1 <= 0; h2 <= 0; end
    nxt = fm;
    for (i = 0; i < TW; i = i + 1) if (wr_grant[i] && wr_addr[i*AW +: AW] == fa) begin
      for (m = 0; m < WB; m = m + 1) if (wr_mask[i*MKW + m / MASKG]) nxt[m*8 +: 8] = wr_data[i*WB*8 + m*8 +: 8];
      if (&wr_mask[i*MKW +: MKW]) fm_known <= 1'b1;
    end
    fm <= nxt;
  end
  initial begin fm_known = 1'b0; g1 = 0; g2 = 0; h1 = 0; h2 = 0; end
  integer x;
  always @* begin
    if (fm_known) assert (m_fa == fm);                                                                                               // P1
    if (rst_n) for (x = 0; x < TR; x = x + 1) begin      // (in a reset cycle the RTL's valid bits are already clear and the record of the harness is cleared at the edge)
      assert (p_v[x*RLAT] == g1[x]);
      if (h1[x]) assert (a1[x*AW +: AW] == fa); if (h2[x]) assert (a2[x*AW +: AW] == fa);      // the harness's own record: marked reads are reads of the word                                                                                                 // P2
      if (g1[x]) begin assert (p_t[x*RLAT*TGW +: TGW] == t1[x*TGW +: TGW]); assert (p_k[x*RLAT*BWD +: BWD] == bk(a1[x*AW +: AW])); end
      if (g1[x] && h1[x]) assert (p_q1[fb*WB*8 +: WB*8] == d1[x*WB*8 +: WB*8]);                                                       // P3
      if (RLAT == 2) begin
        assert (p_v[x*RLAT + 1] == g2[x]);
        if (g2[x]) begin assert (p_t[x*RLAT*TGW + TGW +: TGW] == t2[x*TGW +: TGW]); assert (p_k[x*RLAT*BWD + BWD +: BWD] == bk(a2[x*AW +: AW])); end
        if (g2[x] && h2[x]) assert (p_q2[fb*WB*8 +: WB*8] == d2[x*WB*8 +: WB*8]);
      end
    end
    if (TP == 0) assert ((b_rd & b_wr) == {NB{1'b0}});                                                                                // P5
  end
  wire [TR-1:0] gl = (RLAT == 1) ? g1 : g2; wire [TR*TGW-1:0] tl = (RLAT == 1) ? t1 : t2; wire [TR-1:0] hl = (RLAT == 1) ? h1 : h2; wire [TR*WB*8-1:0] dl = (RLAT == 1) ? d1 : d2;
  always @* if (rst_n) begin                                                                                                          // P4
    assert (rs_valid == gl);
    for (x = 0; x < TR; x = x + 1) if (gl[x]) begin
      assert (rs_tag[x*TGW +: TGW] == tl[x*TGW +: TGW]);
      if (hl[x]) assert (rs_data[x*WB*8 +: WB*8] == dl[x*WB*8 +: WB*8]);
    end
    // reachability: a read of the word answered after it was written; two reads of one bank in consecutive cycles, the second for the word; a read of the
    // word granted in the cycle of a write to another word of its bank's neighbour
    cover (|(gl & hl));
    cover (g2[0] && g1[1] && h1[1] && bk(a2[0 +: AW]) == fb);
    cover (|(g1 & h1) && |wr_grant && fm_known);
  end
endmodule
