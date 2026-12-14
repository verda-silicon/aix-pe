// Guard of the DMA read-out engine (PE-1.4 closure, docs/39: DMA contract version 3). EXPERIMENTAL.
// In front of the descriptor port of rtl/dma/l0_dma_out.v (PE-1.3, unchanged). It adds what direction 1 lacked for the closed subsystem:
//
//   validation   a descriptor is checked in the cycle it is offered, for everything the engine checks (no words, illegal bank region, a run that
//                leaves L0, more valid bytes than a word) and for what it does not: the L1 destination (alignment; inside the port's window
//                [cfg_wlo, cfg_whi) of word addresses, in 33-bit arithmetic on the whole address, never wrapped), the mask granule of a partial
//                last word, and an identifier that is already outstanding. An illegal descriptor is REFUSED (`g_err` with g_valid && g_ready,
//                and a code as in rtl/dma/l0_dma_in.v): it does not reach the engine. So the L1 never receives an illegal write request from
//                this side; if it refuses one all the same, that is a link error (rtl/dma/dma_link.v).
//   identifiers  the identifiers of the descriptors accepted and not reported, in order (the engine holds at most DQ queued and CQ started).
//   outcome      (c_*, ready / valid) one per accepted descriptor, in acceptance order: 0 OK (the engine's completion: the acknowledgment
//                of the last commit in L1), 1 ABORTED.
//   abort        (one cycle, from the link controller) every descriptor that is not complete ends ABORTED; one that completes in that very
//                cycle is OK. The engine itself is cleared by the link's local reset in the following cycle.
// A descriptor is accepted only while the link is up.
module l0_dma_out_guard #(parameter NB = 4, parameter WB = 8, parameter DEPTH = 64, parameter AWD = 8, parameter LW = 16, parameter MASKG = 1, parameter IDW = 8, parameter WAW = 10,
                          parameter NT = 6,                                  // table: at least DQ + CQ of the engine
                          parameter LBW = $clog2(WB + 1), parameter SBW = (WB > 1) ? $clog2(WB) : 1, parameter NTW = (NT > 1) ? $clog2(NT) : 1, parameter NBL = (NB > 1) ? $clog2(NB) : 0) (
  input  wire clk, input wire rst_n,
  input  wire link_up, input wire lkab,
  input  wire [WAW:0] cfg_wlo, input wire [WAW:0] cfg_whi,
  // the issuer's side
  input  wire g_valid, output wire g_ready, output wire g_err, output wire [2:0] g_code,
  input  wire [AWD-1:0] g_base, input wire [LW-1:0] g_words, input wire [LBW-1:0] g_last, input wire [3:0] g_glg, input wire [7:0] g_g0, input wire [31:0] g_l1, input wire [IDW-1:0] g_id,
  // the engine's side
  output wire t_valid, input wire t_ready, input wire t_err, input wire d_valid, input wire [IDW-1:0] d_id,
  output wire c_valid, input wire c_ready, output wire [IDW-1:0] c_id, output wire [1:0] c_status,
  // observation: descriptors accepted and not reported; sticky: the engine refused or completed something the guard did not expect
  output wire [NTW:0] o_out, output reg st_mismatch
);
  generate
    if (NT < 1 || (WB & (WB - 1)) != 0 || (WB % MASKG) != 0 || (NB & (NB - 1)) != 0 || AWD > LW || LW > 16) begin : g_illegal PE_ILLEGAL_PARAMETERS_l0_dma_out_guard u(); end
  endgenerate
  reg [IDW-1:0] qi [0:NT-1]; reg [1:0] qs [0:NT-1];
  reg [NTW-1:0] hd, fn, tl; reg [NTW:0] n_tot, n_fin;      // [hd, fn) finished, [fn, tl) live
  function [NTW-1:0] nxt; input [NTW-1:0] x; begin nxt = (x == NT - 1) ? {NTW{1'b0}} : x + 1'b1; end endfunction
  wire [31:0] g_w = g_l1 >> $clog2(WB);
  wire [32:0] g_lend = {1'b0, g_w} + {{(33-LW){1'b0}}, g_words};
  wire [LW:0] g_end = {1'b0, {(LW-AWD){1'b0}}, g_base} + {1'b0, g_words} - 1'b1;
  wire v_zero = (g_words == {LW{1'b0}});
  wire v_align = (WB > 1) && (g_l1[SBW-1:0] != {SBW{1'b0}});
  wire v_last = ({{(32-LBW){1'b0}}, g_last} > WB) || (MASKG > 1 && (g_last % MASKG) != 0);
  wire v_range = ({1'b0, g_w} < {{(32-WAW){1'b0}}, cfg_wlo}) || (g_lend > {{(32-WAW){1'b0}}, cfg_whi});
  wire v_region = (g_glg > NBL) || ({1'b0, g_g0} + (9'd1 << g_glg) > NB) || ((g_end >> g_glg) >= DEPTH);
  reg v_dup; integer vd; reg [NTW-1:0] vx;
  always @* begin
    v_dup = 1'b0; vx = hd;
    for (vd = 0; vd < NT; vd = vd + 1) begin if (vd < n_tot && qi[vx] == g_id) v_dup = 1'b1; vx = nxt(vx); end
  end
  wire bad = v_zero || v_align || v_last || v_range || v_dup || v_region;
  assign g_code = v_zero ? 3'd1 : v_align ? 3'd2 : v_last ? 3'd3 : v_range ? 3'd4 : v_dup ? 3'd5 : v_region ? 3'd7 : 3'd0;
  assign g_ready = rst_n && link_up && !lkab && t_ready && (n_tot != NT);      // not in the cycle of an abort (as rtl/dma/l0_dma_in.v)
  assign g_err = g_valid && g_ready && bad;
  assign t_valid = g_valid && link_up && (n_tot != NT) && !bad && !lkab;
  wire push = t_valid && t_ready;
  assign c_valid = rst_n && (n_fin != 0); assign c_id = qi[hd]; assign c_status = qs[hd];
  wire pop = c_valid && c_ready;
  assign o_out = n_tot;
  wire fin = d_valid && (n_tot != n_fin);
  integer e; reg [NTW-1:0] ex;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    hd <= {NTW{1'b0}}; fn <= {NTW{1'b0}}; tl <= {NTW{1'b0}}; n_tot <= {(NTW+1){1'b0}}; n_fin <= {(NTW+1){1'b0}}; st_mismatch <= 1'b0;
  end else begin
    if ((push && t_err) || (d_valid && (n_tot == n_fin || d_id != qi[fn]))) st_mismatch <= 1'b1;
    if (pop) hd <= nxt(hd);
    if (lkab) begin
      ex = fn;
      for (e = 0; e < NT; e = e + 1) begin if (e < n_tot - n_fin) qs[ex] <= (e == 0 && fin) ? 2'd0 : 2'd1; ex = nxt(ex); end
      fn <= tl; n_fin <= n_tot - (pop ? 1'b1 : 1'b0); n_tot <= n_tot - (pop ? 1'b1 : 1'b0);
    end else begin
      if (push) begin qi[tl] <= g_id; tl <= nxt(tl); end
      if (fin) begin qs[fn] <= 2'd0; fn <= nxt(fn); end
      n_tot <= n_tot + (push ? 1'b1 : 1'b0) - (pop ? 1'b1 : 1'b0);
      n_fin <= n_fin + (fin ? 1'b1 : 1'b0) - (pop ? 1'b1 : 1'b0);
    end
  end
endmodule
