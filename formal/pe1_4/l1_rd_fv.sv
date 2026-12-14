// Formal harness of rtl/l1/l1_rd.v (PE-1.4, docs/32, requirements F1 to F3, F11). FORMAL ONLY.
// Environment: read requests are free (any address, 0 to MAXW words, any count of valid last bytes up to WB, in any cycle); the stream's
// consumer takes any number of the offered words; a lane request is granted or not, freely, in every cycle; a granted read returns after
// RLAT cycles on its lane with its tag, and its data is the word of a symbolic constant memory at the requested address (what l1_xbar is
// shown to do, l1_xbar_fv A4 and A5); with RESETS = 1 a reset comes in any cycle.
//   B1  a response finds its place reserved and empty (no drop, no overwrite); a granted read's place is free; stored + in flight never
//       exceeds RB (asserted inside l1_rd.v under FORMAL_L1)                                                                        (F1)
//   B2  reference model of the stream: every offered word is the memory word of the next owed position of the oldest request, with the
//       bytes behind the valid bytes of a last word zero; never more words offered than owed; the offer never exceeds the widths   (F2)
//   B3  requests accepted and not completely sent never exceed min(RQ, cfg_rmax); nothing is accepted at the limit                  (F3)
//   B4  in a reset: no ready, no offered word. After it the reference is empty, so B2 forbids any word of the time before         (F11)
module l1_rd_fv #(parameter WB = 1, parameter NI = 2, parameter NLR = 2, parameter RQ = 2, parameter RB = 4, parameter AW = 3, parameter RLAT = 1, parameter RESETS = 0, parameter MAXW = 5) (input wire clk);
  localparam TGW = (RB > 1) ? $clog2(RB) : 1, IW = $clog2(NI + 1), LBW = $clog2(WB + 1), NW = 1 << AW, QW = (RQ > 1) ? $clog2(RQ) : 1, SH = $clog2(WB);
  (* anyseq *) reg rst_any; (* anyseq *) reg rq_valid; (* anyseq *) reg [AW-1:0] rq_wa; (* anyseq *) reg [15:0] rq_words; (* anyseq *) reg [LBW-1:0] rq_last; (* anyseq *) reg [IW-1:0] take_a; (* anyseq *) reg [NLR-1:0] g_a;
  (* anyconst *) reg [IW-1:0] cfg_iw; (* anyconst *) reg [7:0] cfg_rmax; (* anyconst *) reg [NW*WB*8-1:0] rom;
  reg f_init = 1'b1; always @(posedge clk) f_init <= 1'b0;
  wire rst_n = !f_init && !(RESETS != 0 && rst_any);
  wire rq_ready; wire [IW-1:0] ig_count; wire [NI*WB*8-1:0] ig_data; wire [NLR-1:0] lq_valid; wire [NLR*AW-1:0] lq_addr; wire [NLR*TGW-1:0] lq_tag;
  wire [7:0] o_rout; wire [TGW:0] o_occ, o_infl; wire o_wwin, o_warb, o_wlink, st_illegal;
  wire [NLR-1:0] lq_grant = g_a & lq_valid;
  wire [IW-1:0] ig_take = take_a;
  always @* begin assume (take_a <= ig_count); assume (rq_words <= MAXW); assume (rq_last <= WB); end
  // the memory behind the lanes: latency RLAT, the tag of the grant
  reg [NLR-1:0] v1, v2; reg [NLR*TGW-1:0] t1, t2; reg [NLR*AW-1:0] a1, a2;
  always @(posedge clk) begin if (!rst_n) begin v1 <= 0; v2 <= 0; end else begin v1 <= lq_grant; v2 <= v1; end t1 <= lq_tag; t2 <= t1; a1 <= lq_addr; a2 <= a1; end
  initial begin v1 = 0; v2 = 0; end
  wire [NLR-1:0] ls_valid = (RLAT == 1) ? v1 : v2; wire [NLR*TGW-1:0] ls_tag = (RLAT == 1) ? t1 : t2; wire [NLR*AW-1:0] ls_a = (RLAT == 1) ? a1 : a2;
  reg [NLR*WB*8-1:0] ls_data; integer j;
  always @* for (j = 0; j < NLR; j = j + 1) ls_data[j*WB*8 +: WB*8] = rom[ls_a[j*AW +: AW]*WB*8 +: WB*8];
  l1_rd #(.WB(WB), .NI(NI), .NLR(NLR), .RQ(RQ), .RB(RB), .AW(AW)) dut (.clk(clk), .rst_n(rst_n), .flush(1'b0), .cfg_iw(cfg_iw), .cfg_rmax(cfg_rmax), .rq_valid(rq_valid), .rq_ready(rq_ready), .rq_addr({{(32-AW-SH){1'b0}}, rq_wa} << SH),
    .rq_words(rq_words), .rq_last(rq_last), .ig_count(ig_count), .ig_data(ig_data), .ig_take(ig_take), .lq_valid(lq_valid), .lq_addr(lq_addr), .lq_tag(lq_tag), .lq_grant(lq_grant), .ls_valid(ls_valid), .ls_tag(ls_tag), .ls_data(ls_data),
    .o_rout(o_rout), .o_occ(o_occ), .o_infl(o_infl), .o_wwin(o_wwin), .o_warb(o_warb), .o_wlink(o_wlink), .st_illegal(st_illegal));
  // ---- B1: stated inside l1_rd.v (FORMAL_L1), where the store is
  // ---- B2: the reference. Requests owed, oldest first, as packed vectors (no memory: the walk below reads an entry chosen by the entry before)
  reg [RQ*AW-1:0] ga; reg [RQ*16-1:0] gn; reg [RQ*LBW-1:0] gl; reg [QW-1:0] gh, gt; reg [QW:0] gc; reg [15:0] go;
  function [QW-1:0] nx; input [QW-1:0] q; begin nx = (q == RQ - 1) ? {QW{1'b0}} : q + 1'b1; end endfunction
  reg [QW-1:0] e; reg [QW:0] n; reg [15:0] o; reg [AW-1:0] wa; reg [WB*8-1:0] ex; integer i, bb; reg [LBW-1:0] lb;
  reg [QW-1:0] e2; reg [QW:0] n2; reg [15:0] o2; integer i2;
  wire acc = rq_valid && rq_ready && rst_n;
  always @* if (rst_n) begin
    assert (ig_count <= NI && ig_count <= cfg_iw);
    e = gh; n = gc; o = go;
    for (i = 0; i < NI; i = i + 1) if (i < ig_count) begin
      assert (n != 0);
      wa = ga[e*AW +: AW] + o[AW-1:0]; ex = rom[wa*WB*8 +: WB*8]; lb = gl[e*LBW +: LBW];
      for (bb = 0; bb < WB; bb = bb + 1) if (o == gn[e*16 +: 16] - 16'd1 && lb != 0 && bb >= lb) ex[bb*8 +: 8] = 8'h00;
      if (n != 0) assert (ig_data[i*WB*8 +: WB*8] == ex);
      o = o + 16'd1;
      if (o == gn[e*16 +: 16]) begin o = 16'd0; e = nx(e); n = n - 1'b1; end
    end
    // ---- B3
    assert (gc == o_rout[QW:0] && o_rout <= RQ && (o_rout <= cfg_rmax || cfg_rmax == 0));
    if (o_rout >= RQ || o_rout >= cfg_rmax) assert (!rq_ready);
  end else begin
    assert (!rq_ready && ig_count == 0);      // B4
  end
  always @(posedge clk) if (!rst_n) begin gh <= 0; gt <= 0; gc <= 0; go <= 0; end else begin
    e2 = gh; n2 = gc; o2 = go;
    for (i2 = 0; i2 < NI; i2 = i2 + 1) if (i2 < ig_take && n2 != 0) begin
      o2 = o2 + 16'd1;
      if (o2 == gn[e2*16 +: 16]) begin o2 = 16'd0; e2 = nx(e2); n2 = n2 - 1'b1; end
    end
    if (acc && rq_words != 0) begin ga[gt*AW +: AW] <= rq_wa; gn[gt*16 +: 16] <= rq_words; gl[gt*LBW +: LBW] <= rq_last; gt <= nx(gt); n2 = n2 + 1'b1; end
    gh <= e2; gc <= n2; go <= o2;
  end
  initial begin gh = 0; gt = 0; gc = 0; go = 0; end
endmodule
