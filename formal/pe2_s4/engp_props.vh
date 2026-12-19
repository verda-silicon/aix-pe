// PE-2 Stage 4 formal properties of ENG-P (preregistration docs/272; contract S4C r3, docs/268; matrix docs/269). Included by ONE generated line before `endmodule` of a copy
// of pe2/stage4/rtl/mx_stream_p.v. Assertions, assumptions on two constants declared HERE, covers, and wires / ghost registers that only READ engine signals: nothing in
// this file drives a signal of the engine. Every property is guarded by rst_n. One define selects the group proved in a model; S4_CANARY adds one false assertion.
// Properties inside the per-partition generate carry their name as a trailing tag `// [name]` (a label would be the same cell name in both instances); the solver
// reports them by file and line.
//   S4_LC   lifecycle: reference configuration state against jobs and slots (the Stage 3 group, restated for products), product state against staging and slots,
//           no row and no completion of a product before FINAL (M-3, M-9; LT-2, LT-3)
//   S4_K    K accounting and local legality: acceptance conditions (combinational), the chain 1 <= KA <= KT <= 32768, KA = KT exactly in FINAL (M-4)
//   S4_SC   reference lifetime and scale association: references and marks unchanged while protected; the scale of an offered reference-using row is the stored reference
//           of the partition served; a ghost copy taken at acceptance equals the references for as long as they are protected; the snapshot of a slot without references
//           changes only at a launch into that slot, which requires the slot free (M-6: LT-1, direct derivation, retained snapshot). Group S4_LC is ASSUMED.
//   S4_FL   failed launch and held error: post-failure state, ERROR for product blocks and no state for a standalone job, nothing accepted in ERROR, the mode locked while
//           any product is not IDLE, ERROR left only to IDLE and only by a completed cleanup, acknowledgment only in ERROR (M-8). Group S4_LC is ASSUMED.
  reg s4_live = 1'b0; always @(posedge clk) s4_live <= rst_n;     // the previous cycle was outside reset
  (* anyconst *) reg [RW:0] s4_ir;                                // symbolic logical row index; symbolic column index
  (* anyconst *) reg [CW:0] s4_ic;
  always @(posedge clk) begin
    a_ixr: assume (s4_ir < R);
    a_ixc: assume (s4_ic < C);
  end
  wire [C*11-1:0] s4_eb;
  genvar s4g;
  generate for (s4g = 0; s4g < C; s4g = s4g + 1) begin : s4_e
    assign s4_eb[s4g*11 +: 11] = g_conv[s4g].ebase;
  end endgenerate
  wire signed [10:0] s4_ebx = s4_eb[s4_ic*11 +: 11];              // the scale presented to the converter of the symbolic column
  genvar s4p;
  generate
    for (s4p = 0; s4p < 2; s4p = s4p + 1) begin : s4_part
      wire [1:0]  st = cst[2*s4p +: 2];                            // reference configuration state
      wire [1:0]  ps = pst[2*s4p +: 2];                            // product state
      wire [1:0]  pp = ppos[2*s4p +: 2];                           // position of the staged block
      wire [RW:0] rows = (s4p == 1 || mode) ? H : R;
      wire        stg = pv[s4p] && pu[s4p];
      localparam [1:0] sA = 2*s4p, sB = 2*s4p + 1;
      wire [1:0]  sD = {s4p[0], dsl[s4p]};                         // draining slot
      wire [1:0]  sP = {s4p[0], psl[s4p]};                         // the slot recorded for the partition's product
      wire        pown = pslv[s4p] && sv[sP] && !sq[sP];           // the product has a live slot
      wire        held = (ps == PS_ERROR);
      // a live reference-using job in a slot; the slot of a faulted product is not one (its configuration was emptied by the fault)
      wire        l0 = sv[sA] && su[sA] && !sq[sA] && !(held && pslv[s4p] && psl[s4p] == 1'b0);
      wire        l1 = sv[sB] && su[sB] && !sq[sB] && !(held && pslv[s4p] && psl[s4p] == 1'b1);
      wire        cause = abort[s4p] || mode_flush || launch_bad[s4p] || end_ref[s4p] || (acc[s4p] && uref[s4p]) || (cf_ok && cf_part == s4p);
      wire [1:0]  posn = pos[2*s4p +: 2];
      wire [KW:0] kk = s4p ? k1 : k0; wire [15:0] kt = s4p ? kt1 : kt0; wire [RW:0] mm = s4p ? m1 : m0; wire [CW:0] nn = s4p ? n1 : n0; wire [TW-1:0] tg = s4p ? tag1 : tag0;
      wire [31:0] kwide = {{(31-KW){1'b0}}, kk}; wire [31:0] kawide = {16'b0, pka[s4p]}; wire [31:0] ktwide = {16'b0, pkt[s4p]};      // the legality conditions restated in 32 bits
      wire        rin = (s4p == 0 || s4_ir < H);
      wire [7:0]  vr = rra[s4p*R + s4_ir]; wire [7:0] vc = rrb[s4p*C + s4_ic];
      wire        mr = wra[s4p*R + s4_ir], mc = wrb[s4p*C + s4_ic];
      // ------------------------------------------------------------ the lifecycle list: asserted in the S4_LC model, assumed in the S4_SC and S4_FL models
`ifdef S4_LC
`define S4_L assert
`else
`define S4_L assume
`endif
`ifdef S4_ANY
      always @(posedge clk) if (rst_n) begin
        `S4_L (st < CF_COMMITTED || (cm[s4p] >= 1 && cm[s4p] <= rows && cn[s4p] >= 1 && cn[s4p] <= C));                 // l_shape
        `S4_L (st != CF_EMPTY || (wra[s4p*R +: R] == {R{1'b0}} && wrb[s4p*C +: C] == {C{1'b0}}));                        // l_empty
        `S4_L ((st == CF_INUSE) == (stg || l0 || l1));                                                                   // l_inuse: IN USE exactly while reference-using work of the partition is staged or live
        `S4_L (!(l0 && l1));                                                                                             // l_one_slot (LT-3)
        `S4_L (!(stg && (l0 || l1)) || (pp[1] && ps == PS_LIVE));                                                        // l_one: staged beside a live slot only as a CONT or LAST of the live product
        `S4_L (!stg || (pm[s4p] == cm[s4p] && pn[s4p] == cn[s4p]));                                                      // l_stg_shape
        `S4_L (!(acc[s4p] && !uref[s4p]) || st == CF_EMPTY);                                                             // l_plain
        `S4_L (s4p == 0 || mode || st == CF_EMPTY);                                                                      // l_split
        `S4_L (!(launch_ok[s4p] && pu[s4p]) || st == CF_INUSE);                                                          // l_gate
        // product state against staging and slots
        `S4_L (!pslv[s4p] || sv[sP]);                                                                                    // p_slot_valid
        `S4_L (!pslv[s4p] || su[sP]);                                                                                   // p_slot_su (Stage 4.1: strengthening found by e2_lc_ind_4x4k4__trace): a product's slot is reference-using
        `S4_L (ps != PS_IDLE || !pown);                                                                                  // p_idle
        `S4_L (ps != PS_IDLE || !pv[s4p] || pp == P_SINGLE);                                                             // p_idle_stg
        `S4_L (!pv[s4p] || pp == P_SINGLE || (ps == PS_LIVE && pu[s4p]));                                                // p_stg_live
        `S4_L (ps != PS_LIVE || st == CF_INUSE);                                                                         // p_live_inuse
        `S4_L (ps != PS_LIVE || ((pv[s4p] && pp == P_FIRST) != pown));                                                   // p_live_first_xor_slot
        `S4_L (ps != PS_LIVE || !pown || (snf[sP] && su[sP]));                                                           // p_live_slot
        `S4_L (ps != PS_FINAL || (st == CF_INUSE && pown && su[sP] && !snf[sP] && !pv[s4p]));                            // p_final
        `S4_L (ps != PS_ERROR || (st == CF_EMPTY && !pv[s4p]));                                                          // p_error
        `S4_L (ps != PS_ERROR || !pown || snf[sP]);                                                                      // p_error_slot: the rows of a faulted product stay not offerable
        `S4_L (!cln[s4p] || (ps == PS_ERROR && pslv[s4p] && sq[sP]));                                                    // p_cleanup
        `S4_L (!(sv[sA] && snf[sA] && !sq[sA]) || (pslv[s4p] && psl[s4p] == 1'b0 && ps != PS_IDLE && ps != PS_FINAL));   // p_snf_a: a slot whose rows are not offerable is the product's
        `S4_L (!(sv[sB] && snf[sB] && !sq[sB]) || (pslv[s4p] && psl[s4p] == 1'b1 && ps != PS_IDLE && ps != PS_FINAL));   // p_snf_b
        `S4_L (!hv[s4p] || !hn[s4p] || hu[s4p]);  // p_head
        `S4_L (!rpr[s4p] || (st == CF_EMPTY && ps == PS_IDLE && !pslv[s4p] && sv[sP] && sq[sP] && su[sP]));      // (review: `!pv` and `snf` removed, both false on legal paths)      // Stage 4.1 AM-31: protection only while the aborted product's squashed slot remains
        `S4_L (!rpr[s4p] || !(cf_ok && cf_part == s4p));                                                                 // Stage 4.1 AM-31: no configuration action accepted while it is set                                                                         // p_head: a continuing block uses references
        if (s4_live) begin
          `S4_L (!($past(st) >= CF_COMMITTED && st >= CF_COMMITTED) || (cm[s4p] == $past(cm[s4p]) && cn[s4p] == $past(cn[s4p])));      // l_shape_stable
          `S4_L (st == $past(st) || $past(cause));                                                                       // l_cause
          `S4_L (!$past(abort[s4p]) || st == CF_EMPTY);                                                                  // l_abort
          `S4_L (lc_fail[s4p] == $past(launch_bad[s4p]));                                                                // l_fail
        end
        if ($past(!rst_n)) begin `S4_L (st == CF_EMPTY && ps == PS_IDLE); end                                            // l_reset
      end
`endif
`ifdef S4_LC
      // what the list is for (M-9; K-8; KI-3): a row of the partition's product is offered, and its completion signalled, only in FINAL
      always @(posedge clk) if (rst_n) begin
        assert (!(out_valid[s4p] && pslv[s4p] && psl[s4p] == dsl[s4p]) || ps == PS_FINAL);  // [m9_row]
        assert (!out_valid[s4p] || (!snf[sD] && !sq[sD]));  // [m9_snf]
        assert (!(out_valid[s4p] && su[sD]) || st == CF_INUSE);          // LT-2: a reference-using row is offered only while the configuration is protected  // [lt2_ref]
        if (s4_live) begin
          assert (!done[s4p] || !$past(pslv[s4p] && psl[s4p] == dsl[s4p]) || ($past(ps) == PS_FINAL && ps != PS_FINAL));  // [m9_done]
          assert (ps == $past(ps) || !(($past(ps) == PS_IDLE && ps != PS_LIVE) || ($past(ps) == PS_LIVE && ps == PS_LIVE) || ($past(ps) == PS_FINAL && ps != PS_IDLE) || ($past(ps) == PS_ERROR && ps != PS_IDLE)));      // legal transitions only (L-9)  // [m3_tr1]
          assert (!($past(ps) == PS_IDLE && ps == PS_LIVE) || $past(acc[s4p] && posn == P_FIRST));  // [m3_live]
          assert (!($past(ps) == PS_LIVE && ps == PS_FINAL) || $past(launch_ok[s4p] && pp == P_LAST));  // [m3_fin]
          assert (!($past(ps) != PS_ERROR && ps == PS_ERROR) || ($past(ps) == PS_LIVE && $past(launch_bad[s4p])));  // [m3_err]
        end
        cover (ps == PS_FINAL && out_valid[s4p]);  // [c_final]
        cover (ps == PS_ERROR && pown);  // [c_error]
        cover (pst == {PS_LIVE, PS_LIVE});  // [c_two]
`ifdef S4_CANARY
        assert (!(out_valid[s4p] && pslv[s4p] && psl[s4p] == dsl[s4p]) || ps == PS_LIVE);       // deliberately false  // [p_canary]
`endif
      end
`endif
`ifdef S4_K
      always @(posedge clk) if (rst_n) begin
        // acceptance conditions, restated independently of the engine's expressions and in 32-bit arithmetic (CMB: hold in every state)
        assert (!(acc[s4p] && posn == P_FIRST) || (uref[s4p] && ps == PS_IDLE && st == CF_COMMITTED && mm == cm[s4p] && nn == cn[s4p] && mode_req == mode && kwide >= 1 && kwide <= KMAX && kt >= 16'd2 && kt <= 16'd32768 && kwide < {16'b0, kt}));  // [k_first]
        assert (!(acc[s4p] && posn == P_CONT) || (uref[s4p] && ps == PS_LIVE && mm == cm[s4p] && nn == cn[s4p] && tg == prtag[s4p] && mode_req == mode && kwide >= 1 && kwide <= KMAX && kawide + kwide < ktwide));  // [k_cont]
        assert (!(acc[s4p] && posn == P_LAST) || (uref[s4p] && ps == PS_LIVE && mm == cm[s4p] && nn == cn[s4p] && tg == prtag[s4p] && mode_req == mode && kwide >= 1 && kwide <= KMAX && kawide + kwide == ktwide));  // [k_last]
        assert (!(acc[s4p] && posn == P_SINGLE) || (ps == PS_IDLE && (uref[s4p] ? (st == CF_COMMITTED && mm == cm[s4p] && nn == cn[s4p] && mode_req == mode && kwide >= 1 && kwide <= KMAX) : (st == CF_EMPTY))));  // [k_single]
        assert (!abort[s4p] || !acc[s4p]);  // [k_abort]
        // the chain (IND)
        assert (ps == PS_IDLE || ps == PS_ERROR || (pkt[s4p] >= 16'd2 && pkt[s4p] <= 16'd32768 && pka[s4p] >= 16'd1 && pka[s4p] <= pkt[s4p]));  // [k_chain]
        assert (ps != PS_FINAL || pka[s4p] == pkt[s4p]);  // [k_final]
        assert (!(ps == PS_LIVE && pv[s4p] && pp == P_LAST) || pka[s4p] == pkt[s4p]);  // [k_last_stg]
        assert (!(ps == PS_LIVE && !(pv[s4p] && pp == P_LAST)) || pka[s4p] < pkt[s4p]);  // [k_open]
        assert (!s4_live || !($past(ps) == PS_LIVE && ps == PS_FINAL) || $past(pv[s4p] && pp == P_LAST));  // [k_fin_from]
        if (s4_live) begin
          // accounts move only by acceptance (K-6, K-10): a refused or not-ready start changes neither
          assert (pka[s4p] == $past(pka[s4p]) || $past(acc[s4p] && posn != P_SINGLE));  // [k_ka]
          assert (!$past(acc[s4p] && posn == P_FIRST) || (pka[s4p] == {{(15-KW){1'b0}}, $past(kk)} && pkt[s4p] == $past(kt) && prtag[s4p] == $past(tg)));  // [k_ka_first]
          assert (!$past(acc[s4p] && posn[1]) || ({16'b0, pka[s4p]} == $past(kawide + kwide) && pkt[s4p] == $past(pkt[s4p])));  // [k_ka_next]
          assert ((pkt[s4p] == $past(pkt[s4p]) && prtag[s4p] == $past(prtag[s4p])) || $past(acc[s4p] && posn == P_FIRST));  // [k_kt]
        end
        cover (ps == PS_LIVE && pkt[s4p] == 16'd32768);                  // the hard ceiling itself is an accepted declared total  // [c_k_max]
        cover (ps == PS_FINAL);  // [c_k_final]
        cover (acc[s4p] && posn == P_CONT);  // [c_k_cont]
`ifdef S4_CANARY
        assert (ps != PS_FINAL || pka[s4p] < pkt[s4p]);                 // deliberately false  // [p_canary]
`endif
      end
`endif
`ifdef S4_SC
      // Stage 4.1 (docs/275 T7): the timed-out combined model is split into four models: SCA lifetime, SCB derivation, SCC association (ghost), SCD retained snapshot
      reg [7:0] g_vr, g_vc;                                       // ghost: the references of the symbolic row and column when the configuration became protected
      always @(posedge clk) if (acc[s4p] && uref[s4p] && st == CF_COMMITTED) begin g_vr <= vr; g_vc <= vc; end
      wire [7:0] sna = sea[sA*R + s4_ir], snb = sea[sB*R + s4_ir], snca = seb[sA*C + s4_ic], sncb = seb[sB*C + s4_ic];      // snapshots read through wires: $past is of a wire, never of an indexed read
      always @(posedge clk) if (rst_n) begin
        if (s4_live) begin
          // LT-1: no reference value and no mark changes while the configuration is IN USE or a product error is held
`ifdef S4_SCA
          cover (s4_live && $past(st) == CF_INUSE && st == CF_INUSE && $past(cf_op) != 2'd0 && $past(cf_part) == s4p);  // [c_sca]: a configuration action presented while the configuration is protected
`endif
`ifdef S4_SCA
          assert (!($past(st) == CF_INUSE || $past(held)) || !rin || (vr == $past(vr)));  // [sc_hold_r]
`endif
`ifdef S4_SCA
          assert (!($past(st) == CF_INUSE || $past(held)) || (vc == $past(vc)));  // [sc_hold_c]
`endif
`ifdef S4_SCA
          assert (!($past(st) == CF_INUSE && st == CF_INUSE) || (mr == $past(mr) && mc == $past(mc)));  // [sc_hold_m]
`endif
          // a reference changes only by an accepted WRITE to that index
`ifdef S4_SCA
          assert (vr == $past(vr) || $past(cf_ok && cf_op == 2'd1 && cf_part == s4p && !cf_axis && cf_idx == s4_ir));  // [sc_write_r]
`endif
`ifdef S4_SCA
          assert (vc == $past(vc) || $past(cf_ok && cf_op == 2'd1 && cf_part == s4p && cf_axis && cf_idx == s4_ic));  // [sc_write_c]
`endif
          // retained snapshot of work WITHOUT references: a slot's snapshot changes only at a launch into that slot of work without references
`ifdef S4_SCD
        cover (launch_ok[s4p] && !pu[s4p] && !pcl[s4p]);  // [c_scd]: a launch of work without references (a snapshot is taken)
`endif
`ifdef S4_SCD
          assert (sna == $past(sna) || $past(launch_ok[s4p] && !pu[s4p] && !pcl[s4p] && wsl[s4p] == 1'b0));  // [sc_snap_a]
`endif
`ifdef S4_SCD
          assert (snb == $past(snb) || $past(launch_ok[s4p] && !pu[s4p] && !pcl[s4p] && wsl[s4p] == 1'b1));  // [sc_snap_b]
`endif
`ifdef S4_SCD
          assert (snca == $past(snca) || $past(launch_ok[s4p] && !pu[s4p] && !pcl[s4p] && wsl[s4p] == 1'b0));  // [sc_snap_ca]
`endif
`ifdef S4_SCD
          assert (sncb == $past(sncb) || $past(launch_ok[s4p] && !pu[s4p] && !pcl[s4p] && wsl[s4p] == 1'b1));  // [sc_snap_cb]
`endif
        end
`ifdef S4_SCD
        assert (!(launch_ok[s4p] && !pcl[s4p]) || !sv[{s4p[0], wsl[s4p]}]);          // a slot is allocated only when free: its snapshot is not replaced while it is valid  // [sc_slot_free]
`endif
        // ghost equality: for as long as the configuration is protected the references are those of the acceptance (IND)
`ifdef S4_SCC
        assert (st != CF_INUSE || ((!rin || vr == g_vr) && vc == g_vc));  // [sc_ghost]
`endif
        // direct derivation (CMB): the scale of an offered row of reference-using work is formed from the stored references of the partition served, at that row and column
`ifdef S4_SCB
        assert (!(out_valid[s4p] && su[sD] && dr[s4p] == s4_ir && rin && s4_ic < sn[sD]) || s4_ebx == $signed({3'b0, vr}) + $signed({3'b0, vc}) - 11'sd268 - 11'sd24);  // [sc_scale]
`endif
        // consequence asserted directly: the scale of an offered reference-using row is that of the references at acceptance
`ifdef S4_SCC
        assert (!(out_valid[s4p] && su[sD] && dr[s4p] == s4_ir && rin && s4_ic < sn[sD]) || s4_ebx == $signed({3'b0, g_vr}) + $signed({3'b0, g_vc}) - 11'sd268 - 11'sd24);  // [sc_assoc]
`endif
`ifdef S4_SCC
        cover (out_valid[s4p] && su[sD] && dr[s4p] == s4_ir && ps == PS_FINAL);  // [c_sc_row]
`endif
`ifdef S4_SCB
        cover (out_valid[s4p] && su[sD] && ps == PS_IDLE);  // [c_sc_single]
`endif
`ifdef S4_CANARY
        assert (!(out_valid[s4p] && su[sD]) || s4_ebx == 11'sd0);       // deliberately false  // [p_canary]
`endif
      end
`endif
`ifdef S4_GH
      // Stage 4.1 (docs/275 T5) verification-only ghosts; they read engine signals only
      reg [1:0] g_rel = 2'd0;   // releases of the product slot since the product's FIRST was accepted (pslv falling)
      reg       g_inv = 1'b0;   // the current (or last) product was invalidated (fault of one of its blocks, or abort while LIVE / FINAL / ERROR)
      reg       g_bad = 1'b0;   // one of the product's blocks failed its launch check
      reg       g_first = 1'b0; // a FIRST was accepted and its product has not ended
      reg g_pq = 1'b0; always @(posedge clk) g_pq <= pslv[s4p]; reg g_fq = 1'b0; always @(posedge clk) g_fq <= rst_n && acc[s4p] && posn == P_FIRST; always @(posedge clk) if (!rst_n || g_fq) g_rel <= 2'd0; else if (s4_live && g_pq && !pslv[s4p] && g_rel != 2'd3) g_rel <= g_rel + 2'd1; reg [0:0] g_sl = 1'b0; reg g_slv = 1'b0;      // g_pq (amendment 5): ONE previous-slot-flag register for the release count and gh_rel_pending; the slot index of the product, captured at its FIRST's launch
      always @(posedge clk) if (!rst_n) begin g_inv <= 1'b0; g_bad <= 1'b0; g_first <= 1'b0; g_slv <= 1'b0; end else begin
        if (ps == PS_IDLE && s4_live && $past(ps) != PS_IDLE) g_first <= 1'b0;      // (cleared first: a FIRST accepted in the same cycle wins)
        if (acc[s4p] && posn == P_FIRST) begin g_inv <= 1'b0; g_bad <= 1'b0; g_first <= 1'b1; g_slv <= 1'b0; end
        else begin
          // (amendment 7: the release count g_rel has its own update, on the g_pq line)
          if ((launch_bad[s4p] && pp != P_SINGLE) || (abort[s4p] && ps != PS_IDLE)) g_inv <= 1'b1;
          if (launch_bad[s4p] && pp != P_SINGLE) g_bad <= 1'b1;
        end
        if (launch_ok[s4p] && !pcl[s4p] && pp == P_FIRST) begin g_sl <= wsl[s4p]; g_slv <= 1'b1; end
        if (g_slv && row_fire[s4p] && dsl[s4p] == g_sl && dr[s4p] + 1'b1 == sm[{s4p[0], g_sl}]) g_slv <= 1'b0;
      end
      wire g_slot_out = g_slv && out_valid[s4p] && dsl[s4p] == g_sl;                       // a row of the product's slot is offered
      reg g_ab = 1'b0; reg [0:0] g_absl = 1'b0;   // AM-31 ghost: an aborted LIVE / FINAL product's squashed slot remains (independent of the engine's own flag)
      always @(posedge clk) if (!rst_n) g_ab <= 1'b0; else begin
        if (abort[s4p] && (ps == PS_LIVE || ps == PS_FINAL) && pslv[s4p] && !pret[s4p]) begin g_ab <= 1'b1; g_absl <= psl[s4p]; end
        else if (g_ab && row_fire[s4p] && dsl[s4p] == g_absl && dr[s4p] + 1'b1 == sm[{s4p[0], g_absl}]) g_ab <= 1'b0;
      end
      always @(posedge clk) if (rst_n) begin
        assert (g_rel <= 2'd1);  // [gh_release_once]: the product's slot is released at most once per product
        assert (!(pv[s4p] && pp == P_FIRST) || (!g_pq && !pslv[s4p])); assert (ps != PS_IDLE || !pslv[s4p]); assert (!(pv[s4p] && pp == P_FIRST && !g_fq) || g_rel == 2'd0); assert (g_rel == 2'd0 || !pslv[s4p]);  // [gh_first_noslot] (amendment 9), [gh_idle_noslot], [gh_staged_first] (amendment 7, from review R-4: strengthening, asserted); [gh_rel_slot]: (strengthening) after the release the product has no slot
        assert (!(s4_live && g_pq && !pslv[s4p]) || g_rel == 2'd0);  // [gh_rel_pending]: (strengthening) a release not yet counted
        assert (!g_slv || (g_sl == psl[s4p] && sv[{s4p[0], g_sl}] && (pslv[s4p] || rpr[s4p])));  // [gh_sl]: (strengthening) the ghost slot is the product's slot
        assert (!g_bad || g_inv);  // [gh_bad_inv]: (strengthening)
        assert (ps != PS_ERROR || (g_bad && g_inv));  // [gh_err]: (strengthening) ERROR only for a product with a faulted block
        assert (ps == PS_IDLE || g_first);  // [gh_first]: (strengthening)
        assert (!(ps == PS_LIVE || ps == PS_FINAL) || !g_inv);  // [gh_valid]: (strengthening) a LIVE or FINAL product is not invalidated
        assert (!g_ab || rpr[s4p]);  // [gh_am31]: AM-31: while an aborted product's squashed slot remains, the reference storage is protected
        assert (!g_ab || (g_absl == psl[s4p] && sv[{s4p[0], g_absl}] && sq[{s4p[0], g_absl}]));  // [gh_am31_slot]: (strengthening)
        assert (!g_ab || !(cf_ok && cf_part == s4p));  // [gh_am31_cf]: AM-31: no configuration action is accepted then
        assert (!(g_inv && g_slot_out));  // [gh_no_row_invalid]: no row of an invalidated product is ever offered
        assert (!(g_inv && g_slv && sv[{s4p[0], g_sl}]) || sq[{s4p[0], g_sl}] || (ps == PS_ERROR && !cln[s4p]));  // [gh_squash]: an invalidated product's slot is squashed (or the error awaits its cleanup request)
        assert (!(done[s4p] && s4_live && $past(g_slv && row_fire[s4p] && dsl[s4p] == g_sl && dr[s4p] + 1'b1 == sm[{s4p[0], g_sl}])) || ($past(g_first) && !$past(g_bad) && !$past(g_inv)));  // [gh_history]: a completion of the product only if its FIRST was accepted, no block faulted and it was not invalidated
        if (s4_live) begin
          assert (!$past(ack_ok[s4p] && !pslv[s4p]) || ps == PS_IDLE);  // [gh_ack_noslot]: an accepted acknowledgment with no slot ends the error at once
          assert (!$past(ack_ok[s4p] && pslv[s4p] && !pret[s4p] && !cln[s4p]) || (cln[s4p] && ps == PS_ERROR));  // [gh_ack_kept]: an accepted acknowledgment is not lost: the cleanup request is recorded
          assert (!$past(cln[s4p]) || cln[s4p] || ps == PS_IDLE || $past(abort[s4p]));  // [gh_cln_kept]: a cleanup request ends only with IDLE
          end
        cover (ack_ok[s4p] && abort[s4p]);  // [c_gh_ack_abort]: acknowledgment and abort in the same cycle
        cover (pret[s4p] && (ack[s4p] || abort[s4p]) && ps == PS_ERROR);  // [c_gh_ret_simul]: the faulted product's slot retires in the cycle of an acknowledgment or abort
        cover (rret[s4p] && cf_op != 2'd0 && cf_part == s4p);  // [c_gh_rpr_end]: the protection ends in a cycle with a configuration action presented
`ifdef S4_CANARY
        assert (g_rel == 2'd0);  // [p_canary]
`endif
      end
`endif
`ifdef S4_FL
      always @(posedge clk) if (rst_n) begin
        // nothing is accepted in ERROR, and nothing bypasses it (CMB)
        assert (!held || !acc[s4p]);  // [fl_no_start]
        assert (!held || !(cf_ok && cf_part == s4p));  // [fl_no_cfg]
        assert (pst == 4'b0000 || !mode_flush);                       // the mode changes only with every product IDLE (AM-22)  // [fl_mode]
        assert (ack_ok[s4p] == (ack[s4p] && held) && ack_refused[s4p] == (ack[s4p] && !held));  // [fl_ack]
        if (s4_live) begin
          // post-failure state (REL, from any state): the block dropped, the configuration EMPTY with its marks cleared, the indication; ERROR for a product block, no state for a standalone job
          assert (!$past(launch_bad[s4p]) || (st == CF_EMPTY && wra[s4p*R +: R] == {R{1'b0}} && wrb[s4p*C +: C] == {C{1'b0}} && !pv[s4p] && lc_fail[s4p]));  // [fl_post]
          assert (!$past(launch_bad[s4p] && pp != P_SINGLE) || ps == PS_ERROR);  // [fl_post_prod]
          assert (!$past(launch_bad[s4p] && pp == P_SINGLE) || ps == $past(ps));  // [fl_post_single]
          assert (!$past(launch_bad[s4p]) || ((sv[sA] ? $past(sv[sA]) : 1'b1) && (sv[sB] ? $past(sv[sB]) : 1'b1) && (!hv[s4p] || $past(hv[s4p]))));      // no slot and no head activity is created by a failed launch  // [fl_no_slot]
          // ERROR is left only to IDLE, and only by a completed cleanup: a request with no slot of the product, or the end of the product's squashed slot after a request
          assert (!($past(held) && !held) || (ps == PS_IDLE && ($past((ack[s4p] || abort[s4p]) && !pslv[s4p]) || $past(cln[s4p] && row_fire[s4p] && psl[s4p] == dsl[s4p] && dr[s4p] + 1'b1 == sm[sD]))));  // [fl_leave]
          assert (!($past(held) && !$past(ack[s4p]) && !$past(abort[s4p]) && !$past(cln[s4p])) || held);       // without a cleanup request the error is held  // [fl_hold]
          assert (!$past(held && (ack[s4p] || abort[s4p]) && pslv[s4p]) || (sq[$past(sP)] || !sv[$past(sP)]));      // a cleanup request squashes the product's slot: its rows are never offered  // [fl_squash]
        end
        cover (held && pslv[s4p] && sv[sP]);  // [c_fl_err]
        cover (s4_live && $past(held) && !held && $past(cln[s4p]));  // [c_fl_clean]
`ifdef S4_CANARY
        assert (!$past(launch_bad[s4p]) || ps == PS_IDLE);              // deliberately false  // [p_canary]
`endif
      end
`endif
    end
  endgenerate
