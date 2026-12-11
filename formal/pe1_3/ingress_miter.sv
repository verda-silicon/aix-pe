// Sequential equivalence miter of the ingress organisations A (rtl/dma/l0_ingress.v, the golden reference, imported and unchanged) and C
// (rtl/dma/l0_ingress_lanes.v, STYLE 0) at equal capacity (PE-1.3a, docs/24). FORMAL ONLY.
// Both get the same inputs in every cycle: an arbitrary legal offer (count at most the port, any data), an arbitrary configured width (at most the
// port) and an arbitrary consumption (at most what is presented). Compared in every cycle: the accepted word count, the presented word count,
// the free space, the level, and every presented word. Reset: with RESETS = 1 the reset may also be asserted in any later cycle (both sides
// then start again empty, and must agree from there).
// The INDUCTIVE proof is compositional, in two checks that together hold in every reachable state and not only within a bound:
//   INDUCT = 1  the lemma, by induction (k = 1). Asserted: the control comparison (accepted count, presented count, free space, level);
//               A's invariants (rp, wp inside the array; wp = rp + level modulo the array; level at most the array); C's lane invariants
//               (stated inside the module, `ifdef FORMAL_LANES); and the queue mapping for ONE array slot p of A that is arbitrary and
//               constant: if slot p holds queue entry k = p - rp (below the level), then C's lane (rl + k) mod NL holds the same word at depth
//               ri[lane] + k div NL. A word is written once into its slot in either organisation and does not move, so the statement for
//               one arbitrary slot is inductive, and as p is arbitrary it holds for every slot.
//   INDUCT = 2  the presented words from the lemma. Assumed: the mapping for the first NO queue entries (INDUCT = 1 proves it for every slot,
//               so for these) and A's invariants.
//               Asserted: every presented word of A equals C's. A statement about one state: no bound and no induction hypothesis enter.
// The bounded check (INDUCT = 0) compares everything directly, with resets in any cycle; its depth is small because the solver has to reason
// about two differently organised memories without the mapping.
// A's state is read through `l0_ingress_exposed`, a copy of rtl/dma/l0_ingress.v made by formal/pe1_3.py that differs from it only by three
// observation outputs (the script checks that nothing else differs). C's state is read through its FORMAL_EXPOSE outputs.
module ingress_miter #(parameter WB = 1, parameter QW = 8, parameter NI = 2, parameter NO = 2, parameter RESETS = 0, parameter INDUCT = 0,
                       parameter NL = (NI > NO) ? NI : NO, parameter DP = QW / NL, parameter AW = (QW > 1) ? $clog2(QW) : 1, parameter CW = $clog2(QW + 1), parameter IW = $clog2(NI + 1),
                       parameter OW = $clog2(NO + 1), parameter LW = (NL > 1) ? $clog2(NL) : 1, parameter DW = (DP > 1) ? $clog2(DP) : 1) (
  input wire clk, input wire rst_n, input wire [IW-1:0] cfg_pw, input wire [IW-1:0] i_count, input wire [NI*WB*8-1:0] i_data, input wire [OW-1:0] o_take
);
  wire [IW-1:0] ta, tc; wire [CW-1:0] fa, fc, la, lc; wire [OW-1:0] ca, cc; wire [NO*WB*8-1:0] da, dc;
  wire [AW-1:0] a_rp, a_wp; wire [QW*WB*8-1:0] a_mem; wire [LW-1:0] c_rl; wire [NL*DW-1:0] c_ri; wire [NL*DP*WB*8-1:0] c_mem;
  l0_ingress_exposed #(.WB(WB), .QW(QW), .NI(NI), .NO(NO)) a (.clk(clk), .rst_n(rst_n), .cfg_pw(cfg_pw), .i_count(i_count), .i_data(i_data), .i_take(ta), .free(fa), .o_count(ca), .o_data(da), .o_take(o_take), .level(la),
    .f_rp(a_rp), .f_wp(a_wp), .f_mem(a_mem));
  l0_ingress_lanes #(.WB(WB), .QW(QW), .NI(NI), .NO(NO), .STYLE(0), .NL(NL)) c (.clk(clk), .rst_n(rst_n), .cfg_pw(cfg_pw), .i_count(i_count), .i_data(i_data), .i_take(tc), .free(fc), .o_count(cc), .o_data(dc), .o_take(o_take), .level(lc),
    .f_rl(c_rl), .f_ri(c_ri), .f_mem(c_mem));
  reg f_init = 1'b1;
  always @(posedge clk) f_init <= 1'b0;
  always @(*) begin
    if (f_init) assume (!rst_n);
    if (RESETS == 0 && !f_init) assume (rst_n);
    assume (i_count <= NI && cfg_pw <= NI && o_take <= ca);
  end
  (* anyconst *) reg [AW-1:0] f_p;                // the arbitrary constant slot of the lemma
  integer j, k; reg [LW-1:0] ln; reg [DW:0] dx; reg [AW:0] ax, kk;      // narrow arithmetic with compare-and-subtract wraps (no dividers for the solver)
  reg map_all;                                    // the mapping for the queue entries that can be presented, the first NO (INDUCT = 2: assumed; part 1 proves it for every entry)
  always @(*) begin
    map_all = 1'b1;
    for (k = 0; k < NO; k = k + 1) if (k < la) begin
      ln = c_rl + k;                              // modulo NL: a power of two
      dx = {1'b0, c_ri[ln*DW +: DW]} + ((k / NL) % DP); if (dx >= DP) dx = dx - DP;
      ax = {1'b0, a_rp} + k; if (ax >= QW) ax = ax - QW;
      if (a_mem[ax[AW-1:0]*WB*8 +: WB*8] != c_mem[(ln*DP + dx[DW-1:0])*WB*8 +: WB*8]) map_all = 1'b0;
    end
  end
  wire a_inv = (a_rp < QW) && (a_wp < QW) && (la <= QW) && (a_wp == (({1'b0, a_rp} + la >= QW) ? ({1'b0, a_rp} + la - QW) : ({1'b0, a_rp} + la)));
  always @(*) begin
    if (INDUCT == 1) assume (f_p < QW);
    if (INDUCT == 2) assume (map_all && a_inv && la == lc);
  end
  always @(*) if (!f_init && rst_n) begin
    if (INDUCT != 2) begin
      assert (ta == tc);                            // accepted word count
      assert (ca == cc);                            // available output word count
      assert (fa == fc);                            // free space
      assert (la == lc);                            // occupancy
    end
    if (INDUCT != 1) for (j = 0; j < NO; j = j + 1) if (j < ca && j < cc) assert (da[j*WB*8 +: WB*8] == dc[j*WB*8 +: WB*8]);      // valid output data
    if (INDUCT == 1) begin
      assert (a_inv);
      kk = (f_p >= a_rp) ? ({1'b0, f_p} - a_rp) : ({1'b0, f_p} + QW - a_rp);      // the queue entry in slot p
      if (kk < la) begin
        ln = c_rl + kk[LW-1:0];
        dx = {1'b0, c_ri[ln*DW +: DW]} + (kk >> LW); if (dx >= DP) dx = dx - DP;
        assert (a_mem[f_p*WB*8 +: WB*8] == c_mem[(ln*DP + dx[DW-1:0])*WB*8 +: WB*8]);
      end
    end
  end
endmodule
