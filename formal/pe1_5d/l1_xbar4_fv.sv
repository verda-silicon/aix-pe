// PE-1.5 stage f.2 (AC-74): formal/pe1_4/l1_xbar_fv.sv with the response model extended from two to four read stages; nothing else changed.
// Formal harness of rtl/l1/l1_xbar.v (PE-1.4, docs/32, requirement F7). FORMAL ONLY.
// Symbolic lanes: every lane request (valid, address, tag; write data and mask) is free in every cycle, as is the oldest-lane pointer of
// every write channel. Nothing is assumed about how long a lane waits or whether it keeps asking: the properties below are about one
// cycle's grants and about the response of a grant.
//   A1  a grant goes only to a lane that asks; per bank at most one read grant and one write grant; a 1RW bank (TP = 0) makes one access
//   A2  work conserving: a bank some lane asks for reads (1R1W) / is accessed (1RW); a bank nobody asks for is idle
//   A3  within the granted write channel the lane is the first, in cyclic order from that channel's pointer, that asks for the bank
//   A4  the response of a read grant comes exactly RLAT cycles after it, on that lane, with the tag of the grant; no other response exists
//   A5  for one symbolic word address: the response of a read granted for it carries the word as it was at the grant (a write of the
//       same cycle is not seen); the word changes only by a granted write for it, under that write's mask
module l1_xbar4_fv #(parameter NB = 2, parameter DEPTH = 2, parameter WB = 1, parameter MASKG = 1, parameter TP = 1, parameter RLAT = 1, parameter NP = 2, parameter NLR = 2, parameter NLW = 2,
                    parameter TGW = 2, parameter POL = 1, parameter BND = 4,
                    parameter DATA = 1) (input wire clk);      // DATA = 0: without A5 (the harness's copy of the word is not tied to the bank in an arbitrary state: A5 is a bounded check)
  localparam AW = $clog2(NB * DEPTH), TR = NP * NLR, TW = NP * NLW, MKW = WB / MASKG, BWD = (NB > 1) ? $clog2(NB) : 1, FWW = (NLW > 1) ? $clog2(NLW) : 1, NCA = 2 * NP;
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
  function [BWD-1:0] bk; input [AW-1:0] a; begin bk = (NB > 1) ? a[BWD-1:0] : 1'b0; end endfunction
  // ---- one cycle's grants
  integer b, x, p, l, c; reg [7:0] nr, nw, pos, best; reg anyr, anyw, found;
  always @* if (rst_n) begin
    assert ((rq_grant & ~rq_valid) == 0); assert ((wr_grant & ~wr_valid) == 0);
    for (b = 0; b < NB; b = b + 1) begin
      nr = 0; nw = 0; anyr = 1'b0; anyw = 1'b0;
      for (x = 0; x < TR; x = x + 1) begin if (rq_grant[x] && bk(rq_addr[x*AW +: AW]) == b) nr = nr + 1; if (rq_valid[x] && bk(rq_addr[x*AW +: AW]) == b) anyr = 1'b1; end
      for (x = 0; x < TW; x = x + 1) begin if (wr_grant[x] && bk(wr_addr[x*AW +: AW]) == b) nw = nw + 1; if (wr_valid[x] && bk(wr_addr[x*AW +: AW]) == b) anyw = 1'b1; end
      assert (nr <= 1 && nw <= 1);
      assert (b_rd[b] == (nr == 1) && b_wr[b] == (nw == 1));
      if (TP == 0) begin assert (nr + nw <= 1); assert ((nr + nw == 1) == (anyr || anyw)); end
      else begin assert ((nr == 1) == anyr); assert ((nw == 1) == anyw); end
      // the write lane of a channel: the first in cyclic order from its pointer
      for (p = 0; p < NP; p = p + 1) begin
        found = 1'b0; best = 0;
        for (c = 0; c < NLW; c = c + 1) begin
          l = (NLW == 1) ? 0 : ((wr_first[p*FWW +: FWW] + c) % NLW);
          if (!found && wr_valid[p*NLW + l] && bk(wr_addr[(p*NLW + l)*AW +: AW]) == b) begin found = 1'b1; best = l; end
        end
        for (l = 0; l < NLW; l = l + 1) if (wr_grant[p*NLW + l] && bk(wr_addr[(p*NLW + l)*AW +: AW]) == b) assert (found && best == l);
      end
    end
  end
  // ---- responses, and the contents of one word
  reg [TR-1:0] g1, g2, g3, g4; reg [TR*TGW-1:0] t1, t2, t3, t4; reg [TR-1:0] h1, h2, h3, h4; reg [TR*WB*8-1:0] d1, d2, d3, d4; reg [WB*8-1:0] fm; reg fm_known; reg past;
  integer i, m; reg [WB*8-1:0] nxt;
  always @(posedge clk) begin
    past <= rst_n;
    if (!rst_n) begin g1 <= 0; g2 <= 0; g3 <= 0; g4 <= 0; end else begin g1 <= rq_grant; g2 <= g1; g3 <= g2; g4 <= g3; end
    t1 <= rq_tag; t2 <= t1; t3 <= t2; t4 <= t3;
    for (i = 0; i < TR; i = i + 1) begin h1[i] <= (rq_addr[i*AW +: AW] == fa) && fm_known; d1[i*WB*8 +: WB*8] <= fm; end
    h2 <= h1; d2 <= d1; h3 <= h2; d3 <= d2; h4 <= h3; d4 <= d3;
    // the symbolic word: known from its first complete write on (the bank contents are not reset)
    nxt = fm;
    if (rst_n) for (i = 0; i < TW; i = i + 1) if (wr_grant[i] && wr_addr[i*AW +: AW] == fa) begin
      for (m = 0; m < WB; m = m + 1) if (wr_mask[i*MKW + m / MASKG]) nxt[m*8 +: 8] = wr_data[i*WB*8 + m*8 +: 8];
      if (&wr_mask[i*MKW +: MKW]) fm_known <= 1'b1;
    end
    fm <= nxt;
  end
  initial begin fm_known = 1'b0; past = 1'b0; g1 = 0; g2 = 0; g3 = 0; g4 = 0; end
  wire [TR-1:0] gl = (RLAT == 1) ? g1 : (RLAT == 2) ? g2 : (RLAT == 3) ? g3 : g4; wire [TR*TGW-1:0] tl = (RLAT == 1) ? t1 : (RLAT == 2) ? t2 : (RLAT == 3) ? t3 : t4; wire [TR-1:0] hl = (RLAT == 1) ? h1 : (RLAT == 2) ? h2 : (RLAT == 3) ? h3 : h4; wire [TR*WB*8-1:0] dl = (RLAT == 1) ? d1 : (RLAT == 2) ? d2 : (RLAT == 3) ? d3 : d4;
  integer k;
  always @* if (rst_n && past) begin
    assert (rs_valid == gl);
    for (k = 0; k < TR; k = k + 1) if (gl[k]) begin
      assert (rs_tag[k*TGW +: TGW] == tl[k*TGW +: TGW]);
      if (DATA != 0 && hl[k]) assert (rs_data[k*WB*8 +: WB*8] == dl[k*WB*8 +: WB*8]);
    end
  end
endmodule
