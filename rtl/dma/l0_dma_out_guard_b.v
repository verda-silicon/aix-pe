// Guard of the DMA read-out engine, VARIANT B: ownership (PE-1.5d; docs/60 sections 5 and 7, docs/61 mechanisms M4 and M6). EXPERIMENTAL.
// In front of the descriptor port of rtl/dma/l0_dma_out_b.v. It is rtl/dma/l0_dma_out_guard.v (PE-1.4 closure, unchanged and still the default) with:
//
//   token, seal flag   a descriptor carries a token (`g_tok`: entry in the low bits, generation above) and a seal flag (`g_seal`); both are kept with
//                      its identifier until its outcome.
//   DENIED             the engine reports a descriptor whose L1 request was refused for ownership (`x_valid`, `x_id`). It ends DENIED, status 3, in
//                      its place in the acceptance order. Admission (the checks of docs/39 below, unchanged) is not authorization (clause DA-4).
//   seal by completion a descriptor with the seal flag that ends OK issues ONE region control operation SEAL with its token on the control channel of
//                      the PE's port (`rc_*`; clause CT-5) before its outcome is delivered. `c_sealed`: the L1 accepted it. It is refused, and the
//                      region stays as it is, while another write request of the region is outstanding (BUSY: another authorized writer descriptor
//                      is still writing, AQ-3) or when the region is no longer WRITING (STATE: released meanwhile, AQ-8). ABORTED and DENIED seal
//                      nothing. A link abort drops the seals not yet issued: those outcomes say OK, not sealed.
//   outcome            (c_*) in acceptance order: 0 OK, 1 ABORTED, 3 DENIED; `c_sealed`.
// Table: [hd, sp) reportable, [sp, fn) finished and waiting for the seal step, [fn, tl) live.
module l0_dma_out_guard_b #(parameter NB = 4, parameter WB = 8, parameter DEPTH = 64, parameter AWD = 8, parameter LW = 16, parameter MASKG = 1, parameter IDW = 8, parameter WAW = 10,
                            parameter NT = 7,                                  // table: at least DQ + CQ + 1 of the engine (queued, started, and the authorized one)
                            parameter RW = 3, parameter GW = 4, parameter TKW = RW + GW,
                            parameter LBW = $clog2(WB + 1), parameter SBW = (WB > 1) ? $clog2(WB) : 1, parameter NTW = (NT > 1) ? $clog2(NT) : 1, parameter NBL = (NB > 1) ? $clog2(NB) : 0) (
  input  wire clk, input wire rst_n,
  input  wire link_up, input wire lkab,
  input  wire [WAW:0] cfg_wlo, input wire [WAW:0] cfg_whi,
  // the issuer's side
  input  wire g_valid, output wire g_ready, output wire g_err, output wire [2:0] g_code,
  input  wire [AWD-1:0] g_base, input wire [LW-1:0] g_words, input wire [LBW-1:0] g_last, input wire [3:0] g_glg, input wire [7:0] g_g0, input wire [31:0] g_l1, input wire [IDW-1:0] g_id,
  input  wire [TKW-1:0] g_tok, input wire g_seal,
  // the engine's side
  output wire t_valid, input wire t_ready, input wire t_err, input wire d_valid, input wire [IDW-1:0] d_id, input wire x_valid, input wire [IDW-1:0] x_id,
  output wire c_valid, input wire c_ready, output wire [IDW-1:0] c_id, output wire [1:0] c_status, output wire c_sealed,
  // region control: SEAL with the token of the descriptor at the seal step
  output wire rc_valid, input wire rc_ready, input wire rc_rvalid, input wire rc_err, output wire [RW-1:0] rc_ent, output wire [GW-1:0] rc_gen,      // rc_rvalid: the answer (the acceptance itself, or later: docs/60 clause RC-5)
  // observation: descriptors accepted and not reported; sticky: the engine refused, completed or denied something the guard did not expect
  output wire [NTW:0] o_out, output reg st_mismatch
);
  generate
    if (NT < 1 || (WB & (WB - 1)) != 0 || (WB % MASKG) != 0 || (NB & (NB - 1)) != 0 || AWD > LW || LW > 16) begin : g_illegal PE_ILLEGAL_PARAMETERS_l0_dma_out_guard_b u(); end
  endgenerate
  reg [IDW-1:0] qi [0:NT-1]; reg [1:0] qs [0:NT-1]; reg [TKW-1:0] qk [0:NT-1]; reg [NT-1:0] qf, qd, qz;      // seal flag, denied, sealed
  reg [NTW-1:0] hd, sp, fn, tl; reg [NTW:0] n_tot, n_fin, n_rdy;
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
  assign c_valid = rst_n && (n_rdy != 0); assign c_id = qi[hd]; assign c_status = qs[hd]; assign c_sealed = qz[hd];
  wire pop = c_valid && c_ready;
  assign o_out = n_tot;
  // the denial of this cycle, by identifier (identifiers of the descriptors in the table are pairwise distinct)
  reg [NT-1:0] xm; reg x_hit; integer xe; reg [NTW-1:0] xx;
  always @* begin
    xm = {NT{1'b0}}; x_hit = 1'b0; xx = fn;
    for (xe = 0; xe < NT; xe = xe + 1) begin if (xe < n_tot - n_fin && x_valid && qi[xx] == x_id) begin xm[xx] = 1'b1; x_hit = 1'b1; end xx = nxt(xx); end
  end
  // the oldest live descriptor ends: DENIED if it was denied (it has reached the head of the live ones), else OK at the engine's completion
  wire live = (n_tot != n_fin);
  wire den_fin = live && qd[fn];
  wire fin_ok = d_valid && live && !qd[fn];
  wire fin = den_fin || fin_ok;
  // the seal step of the oldest finished descriptor that is not reportable yet
  wire pend = (n_fin != n_rdy);
  wire need = pend && qf[sp] && (qs[sp] == 2'd0);
  reg sw;                                              // the seal was accepted and its answer is awaited (registered control operations)
  assign rc_valid = need && !sw && link_up && !lkab; assign rc_ent = qk[sp][RW-1:0]; assign rc_gen = qk[sp][TKW-1:RW];
  wire rsp = rc_rvalid && (sw || (rc_valid && rc_ready));
  wire step = pend && (!need || rsp);
  wire fast = fin && !pend && (den_fin || !qf[fn]);      // nothing waits before it and it needs no seal: reportable at once
  integer e; reg [NTW-1:0] ex;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    hd <= {NTW{1'b0}}; sp <= {NTW{1'b0}}; fn <= {NTW{1'b0}}; tl <= {NTW{1'b0}}; n_tot <= {(NTW+1){1'b0}}; n_fin <= {(NTW+1){1'b0}}; n_rdy <= {(NTW+1){1'b0}}; st_mismatch <= 1'b0;
    qf <= {NT{1'b0}}; qd <= {NT{1'b0}}; qz <= {NT{1'b0}}; sw <= 1'b0;
  end else begin
    if (lkab || rsp) sw <= 1'b0; else if (rc_valid && rc_ready) sw <= 1'b1;
    if ((push && t_err) || (d_valid && (!live || d_id != qi[fn] || qd[fn])) || (x_valid && !x_hit)) st_mismatch <= 1'b1;
    if (pop) hd <= nxt(hd);
    if (lkab) begin
      // every live descriptor ends: DENIED if it was denied, OK if the engine completes it in this very cycle, else ABORTED. Seals not issued are dropped
      ex = fn;
      for (e = 0; e < NT; e = e + 1) begin if (e < n_tot - n_fin) qs[ex] <= (qd[ex] || xm[ex]) ? 2'd3 : (e == 0 && fin_ok) ? 2'd0 : 2'd1; ex = nxt(ex); end
      ex = sp;
      for (e = 0; e < NT; e = e + 1) begin if (e < n_tot - n_rdy) qz[ex] <= 1'b0; ex = nxt(ex); end
      fn <= tl; sp <= tl; n_fin <= n_tot - (pop ? 1'b1 : 1'b0); n_rdy <= n_tot - (pop ? 1'b1 : 1'b0); n_tot <= n_tot - (pop ? 1'b1 : 1'b0);
    end else begin
      qd <= qd | xm;
      if (push) begin qi[tl] <= g_id; qk[tl] <= g_tok; qf[tl] <= g_seal; qd[tl] <= 1'b0; qz[tl] <= 1'b0; tl <= nxt(tl); end
      if (fin) begin qs[fn] <= den_fin ? 2'd3 : 2'd0; fn <= nxt(fn); end
      if (step) begin qz[sp] <= need && !rc_err; sp <= nxt(sp); end
      else if (fast) sp <= nxt(sp);
      n_tot <= n_tot + (push ? 1'b1 : 1'b0) - (pop ? 1'b1 : 1'b0);
      n_fin <= n_fin + (fin ? 1'b1 : 1'b0) - (pop ? 1'b1 : 1'b0);
      n_rdy <= n_rdy + ((step || fast) ? 1'b1 : 1'b0) - (pop ? 1'b1 : 1'b0);
    end
  end
`ifdef FORMAL_OGB
  // PE-1.5d (formal/pe1_5d.py, group guardb). An inductive invariant with every input free (descriptors with any token and seal flag, the engine's ready, refusal,
  // completion and denial, the link, the control channel's answers, the issuer). ASSUMED of the engine behind it (rtl/dma/l0_dma_out_b.v): it completes only a
  // descriptor it was given and has not completed (PE-1.3, CP5).
  //   Q1  the table: [hd, sp) reportable, [sp, fn) finished, [fn, tl) live, consistent with the three counts; never more than NT accepted and not reported
  //   Q2  the identifiers of the descriptors accepted and not reported are pairwise distinct (clause ID-2)
  //   Q3  what reaches the engine is legal, including its L1 destination (as O3 of the original guard)
  //   Q4  a descriptor ends OK only in a cycle in which the engine completes one, and DENIED only if the engine reported its refusal for ownership
  //   Q5  a seal is asked only for a descriptor that ended OK with the seal flag, once, before its outcome; `sealed` is reported only with OK and the flag (AQ-3)
  integer f, g; reg [NTW-1:0] fx, fy; reg [NT-1:0] f_xq;       // f_xq: the engine reported this live descriptor as refused for ownership (a record of the denial events)
  // written from the engine's report alone (identifier against identifier), not from the logic above that marks the table
  integer fq; reg [NTW-1:0] fqx;
  always @(posedge clk or negedge rst_n) if (!rst_n) f_xq <= {NT{1'b0}}; else if (lkab) f_xq <= {NT{1'b0}}; else begin
    fqx = fn; for (fq = 0; fq < NT; fq = fq + 1) begin if (fq < n_tot - n_fin && x_valid && qi[fqx] == x_id) f_xq[fqx] <= 1'b1; fqx = nxt(fqx); end
    if (push) f_xq[tl] <= 1'b0;
  end
  always @* if (rst_n) begin
    assume (!d_valid || n_tot != n_fin);
    assert (hd < NT && sp < NT && fn < NT && tl < NT && n_tot <= NT && n_fin <= n_tot && n_rdy <= n_fin);                                    // Q1
    assert ((({4'd0, hd} + {4'd0, n_rdy}) % NT) == {4'd0, sp} && (({4'd0, hd} + {4'd0, n_fin}) % NT) == {4'd0, fn} && (({4'd0, hd} + {4'd0, n_tot}) % NT) == {4'd0, tl});
    fx = hd;                                                                                                                               // Q2
    for (f = 0; f < NT; f = f + 1) begin
      fy = nxt(fx);
      for (g = f + 1; g < NT; g = g + 1) begin if (g < n_tot) assert (qi[fx] != qi[fy]); fy = nxt(fy); end
      fx = nxt(fx);
    end
    if (t_valid) begin                                                                                                                     // Q3
      assert (link_up && g_words != {LW{1'b0}} && (WB == 1 || g_l1[SBW-1:0] == {SBW{1'b0}}) && {{(32-LBW){1'b0}}, g_last} <= WB && (MASKG == 1 || (g_last % MASKG) == 0));
      assert ({1'b0, g_w} >= {{(32-WAW){1'b0}}, cfg_wlo} && g_lend <= {{(32-WAW){1'b0}}, cfg_whi});
      fx = hd; for (f = 0; f < NT; f = f + 1) begin if (f < n_tot) assert (qi[fx] != g_id); fx = nxt(fx); end
    end
    assert (!(g_err && t_valid));
    assert (!c_valid || n_rdy != 0);
    assert (!fin_ok || d_valid);                                                                                                           // Q4
    fx = fn; for (f = 0; f < NT; f = f + 1) begin if (f < n_tot - n_fin) assert (qd[fx] == f_xq[fx]); fx = nxt(fx); end                     //     a live descriptor is marked denied exactly if the engine said so
    if (den_fin) assert (f_xq[fn]);
    if (rc_valid) assert (pend && qf[sp] && qs[sp] == 2'd0 && link_up && !lkab && !sw);
    if (sw) assert (pend && qf[sp] && qs[sp] == 2'd0);                                                                                  //     one seal per descriptor: while its answer is awaited no second one is asked                                                           // Q5
    fx = hd; for (f = 0; f < NT; f = f + 1) begin if (f < n_rdy && qz[fx]) assert (qs[fx] == 2'd0 && qf[fx]); fx = nxt(fx); end
    fx = sp; for (f = 0; f < NT; f = f + 1) begin if (f < n_tot - n_rdy) assert (!qz[fx]); fx = nxt(fx); end                                //     nothing is sealed before its seal step
    if (c_valid && c_sealed) assert (c_status == 2'd0);
    cover (n_tot == NT); cover (lkab && n_tot != n_fin); cover (lkab && pend);                    // an abort with live descriptors; with a seal not yet issued
    cover (c_valid && c_ready && c_status == 2'd3); cover (c_valid && c_ready && c_sealed); cover (rc_valid && rc_ready && rc_err);
    cover (x_valid && x_hit && !xm[fn]);                                                           // a descriptor is denied while an OLDER one is still live: its outcome waits its turn
    cover (den_fin && pend);                                                                       // a DENIED outcome behind a seal that is still being issued
    cover (fast && fin_ok); cover (step && !need); cover (c_valid && c_ready && c_status == 2'd1);
  end
`endif
endmodule
