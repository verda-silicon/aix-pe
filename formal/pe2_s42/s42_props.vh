// PE-2 Stage 4.2 formal properties of ENG-P (decision docs/282; preregistration docs/283). Included by a generated line before `endmodule` of a copy of
// pe2/stage4/rtl/mx_stream_p.v, AFTER formal/pe2_s4/engp_props.vh (whose lifecycle list `S4_L is assumed through S4_ANY). Assertions, assumptions on constants declared
// HERE, covers, and ghost registers that only READ engine signals: nothing in this file drives a signal of the engine. A separate file, so that no line of
// engp_props.vh moves (the recorded models embed its line numbers). Every property is guarded by rst_n. Properties carry a trailing tag `// [name]`.
// Groups (define = asserted; define_A = assumed as an established lemma; a group is assumed only at a size where it is established):
//   S42_DR   (M6-L0) drain pointer and slot bounds: dr < sm of the draining slot, sel < sm, sm and pm within the partition's rows, the drain order of the two slots
//   S42_M5H  (M-5, T-K1 head) the head's term index within its job: launched-K ghost, the block end, the continuation offset of CONT / LAST blocks, <= 32768
//   S42_M5C  (M-5, T-K1 chain and cell) per-token term-index ghosts along the row chain and along the row of a symbolic cell; the cell's term count since `first`
//            equals the index of the last term it accumulated (no duplicate, no skipped, no stale term) and is at most 32768 (premise B-4 of the cell bound)
//   S42_M8   (M-8) drain timing and ownership of the partition's rows; per squashed slot a rank that never increases, decreases in every enabled cycle while
//            the slots ahead are squashed and in every cycle with a drained row; a conflict never blocks a squashed draining slot
//   S42_M6A  (M6-L2) association: a ghost copy of the references taken at the acceptance equals them while IN USE; the s41_sca hold lines ASSUMED (established)
//   S42_M6D  (M6-L1) derivation, one assertion per converter column
//   S42_M6F  (M6-L3) frame conditions of the retained snapshots;  S42_M6SF  (M6-L3) a slot is allocated only when free
//   S42_ILK  (D-3) every buffer context read (rows fed, column-chain stages, staged and head jobs) is reported in use by a_use / b_use in the same cycle
//   S42_M11C (M-11) reachability covers of the other partition's lifecycle events
//   S42_CANARY adds the group's deliberately false assertion (negative control).
`ifdef S42_DR
`define S42_DRL assert
`define S42_DR_ON
`endif
`ifdef S42_DR_A
`define S42_DRL assume
`define S42_DR_ON
`endif
`ifdef S42_M5H
`define S42_M5HL assert
`define S42_M5H_ON
`endif
`ifdef S42_M5H_A
`define S42_M5HL assume
`define S42_M5H_ON
`endif
  localparam [16:0] S42_KMAXP = 17'd32768;
  // ---------------------------------------------------------------- per-partition properties and the heads' ghosts
  wire [16:0] s42_chd [0:1]; wire [16:0] s42_hl [0:1]; wire [RW:0] s42_hgm [0:1];      // head term index, last emitted index, rows of the last launched job (ghosts)
  genvar s42p, s42c;
  wire [RW:0] s42_fpw [0:3]; wire s42_hjs [0:1];                    // M-8 ghosts exported per slot / partition
  generate
    for (s42p = 0; s42p < 2; s42p = s42p + 1) begin : s42_part
      wire [1:0]  ps = pst[2*s42p +: 2];
      wire [RW:0] rw42 = (s42p == 1 || mode) ? H : R;                // rows of the partition in the current mode
      wire [1:0]  sD = {s42p[0], dsl[s42p]};                          // draining (older) slot
      wire [1:0]  sO = {s42p[0], ~dsl[s42p]};                         // the other slot (newer when valid)
      localparam [1:0] sA = 2*s42p, sB = 2*s42p + 1;
      wire        lvf = (ps == PS_LIVE) || (ps == PS_FINAL);
`ifdef S42_DR_ON
      always @(posedge clk) if (rst_n) begin
        `S42_DRL (!pv[s42p] || (pm[s42p] >= 1 && pm[s42p] <= rw42));                                          // [dr_pm]
        `S42_DRL (!sv[sA] || (sm[sA] >= 1 && sm[sA] <= rw42 && sel[sA] < sm[sA]));                            // [dr_sm_a]
        `S42_DRL (!sv[sB] || (sm[sB] >= 1 && sm[sB] <= rw42 && sel[sB] < sm[sB]));                            // [dr_sm_b]
        `S42_DRL (!(sv[sA] && scd[sA] != 0) || sel[sA] == 0);                                                 // [dr_selz_a]
        `S42_DRL (!(sv[sB] && scd[sB] != 0) || sel[sB] == 0);                                                 // [dr_selz_b]
        `S42_DRL (!sv[sD] || dr[s42p] < sm[sD]);                                                              // [dr_lt] (M6-L0)
        `S42_DRL (sv[sD] || dr[s42p] == 0);                                                                   // [dr_zero]
        `S42_DRL (!(sv[sD] && scd[sD] != 0) || dr[s42p] == 0);                                                // [dr_wait]
        `S42_DRL (!(sv[sD] && scd[sD] == 0) || dr[s42p] <= sel[sD] + 1'b1);                                   // [dr_sel]
        `S42_DRL (!(sv[sD] && snf[sD] && !sq[sD]) || dr[s42p] == 0);                                          // [dr_snf]
        `S42_DRL (!sv[sO] || sv[sD]);                                                                         // [dr_order] the newer slot is valid only behind a valid draining slot
        `S42_DRL (sv[sD] || wsl[s42p] == dsl[s42p]);                                                          // [dr_w_empty]
        `S42_DRL (!(sv[sD] && !sv[sO]) || wsl[s42p] != dsl[s42p]);                                            // [dr_w_one]
        `S42_DRL (!(sv[sD] && sv[sO]) || wsl[s42p] == dsl[s42p]);                                             // [dr_w_two]
`ifdef S42_DR
        cover (row_fire[s42p] && dr[s42p] != 0 && dr[s42p] + 1'b1 == sm[sD]);                                 // [c_dr_last]: the last row of a job with more than one row drains
        cover (sv[sA] && sv[sB] && scd[sD] == 0);                                                             // [c_dr_two]
`ifdef S42_CANARY
        assert (!sv[sD] || dr[s42p] + 1'b1 < sm[sD]);                                                         // deliberately false  // [p_canary]
`endif
`endif
      end
`endif
`ifdef S42_M5H_ON
      // ------------------------------------------------------------ head ghosts (verification only)
      reg [16:0] g_lk = 17'd0, g_off = 17'd0, h_last = 17'd0; reg [RW:0] hgm = 0;
      wire [16:0] pk17 = {{(16-KW){1'b0}}, pk[s42p]}, hk17 = {{(16-KW){1'b0}}, hk[s42p]}, hkl17 = {{(16-KW){1'b0}}, hkl[s42p]};
      wire [16:0] c_head = g_off + hk17 + 17'd1;                      // index of the head's term within its job (1 = the job's first term)
      always @(posedge clk or negedge rst_n) if (!rst_n) begin g_lk <= 17'd0; g_off <= 17'd0; h_last <= 17'd0; hgm <= 0; end else begin
        if (launch_ok[s42p]) begin
          if (!pcl[s42p]) begin g_lk <= pk17; g_off <= 17'd0; end else begin g_off <= g_lk; g_lk <= g_lk + pk17; end
        end
        if (mode_flush) begin h_last <= 17'd0; hgm <= 0; end
        else begin
          if (enp[s42p] && hv[s42p]) h_last <= c_head;
          if (launch_ok[s42p]) hgm <= pm[s42p];
        end
      end
      assign s42_chd[s42p] = c_head; assign s42_hl[s42p] = h_last; assign s42_hgm[s42p] = hgm;
      always @(posedge clk) if (rst_n) begin
        `S42_M5HL (!pv[s42p] || (pk[s42p] >= 1 && pk[s42p] <= KMAX));                                         // [m5_pk]
        `S42_M5HL (!hv[s42p] || (hk[s42p] < hkl[s42p] && hkl[s42p] >= 1 && hkl[s42p] <= KMAX));               // [m5_hk]
        `S42_M5HL (!hv[s42p] || g_off + hkl17 == g_lk);                                                      // [m5_end] the block ends at the launched K of its job
        `S42_M5HL (g_lk <= S42_KMAXP);                                                                       // [m5_lk]
        `S42_M5HL (!hv[s42p] || hn[s42p] || g_off == 17'd0);                                                  // [m5_nh] a SINGLE or FIRST block starts at index 1
        `S42_M5HL (!(lvf && pslv[s42p]) || g_lk + ((pv[s42p] && pcl[s42p]) ? pk17 : 17'd0) == {1'b0, pka[s42p]});    // [m5_acct] launched K + staged block = accepted K
        `S42_M5HL (!lvf || (pka[s42p] <= pkt[s42p] && pkt[s42p] <= 16'd32768));                               // [m5_kt] (the e2_k chain, restated and proved here)
        `S42_M5HL (!(hv[s42p] && hk[s42p] != 0) || h_last + 17'd1 == c_head);                                 // [m5_hl] consecutive indices within a block
        `S42_M5HL (!(hv[s42p] && hk[s42p] == 0 && hn[s42p]) || h_last == g_off);                              // [m5_hl0] a CONT / LAST block continues its product's index
        `S42_M5HL (!(!hv[s42p] && pslv[s42p] && ps == PS_LIVE) || h_last == g_lk);                            // [m5_wait] between blocks of a live product
        `S42_M5HL (h_last <= S42_KMAXP);                                                                     // [m5_hb]
        `S42_M5HL (!hv[s42p] || hgm == hm[s42p]);                                                             // [m5_hgm]
        `S42_M5HL (!(pv[s42p] && ppos[2*s42p +: 2] == P_SINGLE) || ps == PS_IDLE);                             // [m5_single] (review R-7 finding 6) a staged SINGLE only beside an IDLE product
        `S42_M5HL (ps != PS_IDLE || !pslv[s42p]);                                                              // [m5_idle_noslot] (amendment 11, trace of s42_m5h_ind_4x4k4: gh_idle_noslot of s41_gh4, restated and proved here)
        `S42_M5HL (!(lvf && pslv[s42p]) || hgm == cm[s42p]);                                                  // [m5_hgm_cm] (review R-7 finding 7) the rows ghost of a live product is its committed shape
        `S42_M5HL (!(pv[s42p] && ppos[2*s42p +: 2] == P_FIRST) || !pslv[s42p]);                                // [m5_first] (amendment 13, docs/286, trace of s42_m5h2_ind_4x4k4): implied by gh_first_noslot of s41_gh4 (its second conjunct), restated and proved here
        `S42_M5HL (!(pv[s42p] && ppos[2*s42p +: 2] == P_FIRST) || {1'b0, pka[s42p]} == pk17);                 // [m5_first_k] (amendment 13, docs/286, review R-8 finding 10) a staged FIRST's accepted K is its own block length (E2 lines 270 / 276); NOT implied by s41_gh4: asserted and proved here only
`ifdef S42_M5H
        cover (hv[s42p] && hn[s42p] && hk[s42p] == 0 && lvf);                                                 // [c_m5_cont]: a continuing block starts at the head
        cover (lvf && g_lk > KMAX);                                                                           // [c_m5_lk]: launched K beyond one block
`ifdef S42_CANARY
        assert (g_lk <= KMAX);                                                                                // deliberately false  // [p_canary]
`endif
`endif
      end
`endif
`ifdef S42_M8
      // ------------------------------------------------------------ M-8: drain timing, ownership and the cleanup rank (per partition)
      reg [RW:0] fp [0:1];                                            // rows the first term of the job in slot {p, s} has passed (saturating at sm): ghost
      reg hjs = 1'b0;                                                 // slot of the job whose stream is at the head (set at a SINGLE / FIRST launch)
      integer fq;
      always @(posedge clk or negedge rst_n) if (!rst_n) begin fp[0] <= 0; fp[1] <= 0; hjs <= 1'b0; end else begin
        for (fq = 0; fq < 2; fq = fq + 1) begin
          if (launch_ok[s42p] && !pcl[s42p] && wsl[s42p] == fq) fp[fq] <= 0;
          else if (enp[s42p] && sv[{s42p[0], fq[0]}] && fp[fq] != sm[{s42p[0], fq[0]}]) fp[fq] <= fp[fq] + 1'b1;
        end
        if (launch_ok[s42p] && !pcl[s42p]) hjs <= wsl[s42p];
      end
      wire [RW:0] fpD = fp[dsl[s42p]], fpO = fp[~dsl[s42p]];
      assign s42_fpw[2*s42p] = fp[0]; assign s42_fpw[2*s42p + 1] = fp[1]; assign s42_hjs[s42p] = hjs;
      // rank of a squashed slot: countdown + undrained rows + rows not yet final, of itself and of the slot ahead of it
      wire [31:0] rk1D = scd[sD] + (sm[sD] - dr[s42p]) + (sm[sD] - 1'b1 - sel[sD]);
      wire [31:0] rk2O = scd[sO] + sm[sO] + (sm[sO] - 1'b1 - sel[sO]);
      wire [31:0] rkA = (sA == sD) ? rk1D : rk1D + rk2O, rkB = (sB == sD) ? rk1D : rk1D + rk2O;
      always @(posedge clk) if (rst_n) begin
        assert (!sv[sD] || (fpD <= sm[sD]));                                                                 // [m8_fp_d]
        assert (!sv[sO] || (fpO <= sm[sO]));                                                                 // [m8_fp_o]
        assert (!(sv[sD] && scd[sD] == 0) || fpD >= sel[sD] + 1'b1);                                          // [m8_fs_d] a final row has been passed by the first term
        assert (!(sv[sO] && scd[sO] == 0) || fpO >= sel[sO] + 1'b1);                                          // [m8_fs_o]
        assert (!(sv[sD] && sv[sO]) || (scd[sD] == 0 && (fpO <= sel[sD] || sel[sD] + 1'b1 == sm[sD])));       // [m8_ts] the newer wavefront never overtakes the older slot's final rows
        assert (!(sv[sD] && sv[sO]) || fpO <= dr[s42p]);                                                      // [m8_x] the newer job owns only rows the older one has drained
        assert (!(sv[sD] && sv[sO]) || hjs == ~dsl[s42p] || !hv[s42p] || hn[s42p]);                            // [m8_hjs]
        if (s4_live) begin
          assert (!($past(sv[sA] && sq[sA]) && sv[sA]) || rkA <= $past(rkA));                                 // [m8_r1_a] the rank never increases
          assert (!($past(sv[sB] && sq[sB]) && sv[sB]) || rkB <= $past(rkB));                                 // [m8_r1_b]
          assert (!($past(sv[sA] && sq[sA] && sv[sD] && sq[sD] && enp[s42p]) && sv[sA]) || rkA < $past(rkA));  // [m8_r2_a] strict decrease in an enabled cycle while the slots ahead are squashed
          assert (!($past(sv[sB] && sq[sB] && sv[sD] && sq[sD] && enp[s42p]) && sv[sB]) || rkB < $past(rkB));  // [m8_r2_b]
          assert (!($past(sv[sA] && sq[sA] && row_fire[s42p]) && sv[sA]) || rkA < $past(rkA));               // [m8_r3_a] strict decrease with every drained row
          assert (!($past(sv[sB] && sq[sB] && row_fire[s42p]) && sv[sB]) || rkB < $past(rkB));               // [m8_r3_b]
          assert (!($past(rpr[s42p] || cln[s42p]) && (rpr[s42p] || cln[s42p])) || psl[s42p] == $past(psl[s42p]));   // [m8_psl] the identity of a pending cleanup is never reused
        end
        assert (!(conflict[s42p] && sv[sD] && sq[sD]) || row_fire[s42p]);                                     // [m8_c] a conflict never blocks a squashed draining slot
        assert (!(pv[s42p] && ppos[2*s42p +: 2] == P_SINGLE) || ps == PS_IDLE);                               // [m8_single] (review R-7 confirmation) restated here: needed by m8_pnew
        assert (!(ps != PS_IDLE && pslv[s42p] && sv[sO]) || psl[s42p] == ~dsl[s42p]);                        // [m8_pnew] (review R-7 finding 5) a live product's slot is never the older of two valid slots
        cover (conflict[s42p]);                                                                               // [c_m8_conf]: a conflict (against a non-squashed draining slot: m8_c excludes a squashed one)
        cover (sv[sD] && sq[sD] && sv[sO] && row_fire[s42p]);                                                 // [c_m8_sqdr]: a squashed older slot drains while a newer slot is valid
        cover (rret[s42p]);                                                                                   // [c_m8_rret]
`ifdef S42_CANARY
        assert (!(sv[sD] && sq[sD] && sv[sO] && sq[sO]));                                                     // deliberately false  // [p_canary]
`endif
      end
`endif
`ifdef S42_M6A
      wire [7:0] vr = rra[s42p*R + s4_ir]; wire [7:0] vc = rrb[s42p*C + s4_ic]; wire rin = (s42p == 0 || s4_ir < H);
      wire held = (ps == PS_ERROR); wire [1:0] st = cst[2*s42p +: 2];
      reg [7:0] g2_vr, g2_vc;
`ifdef S42_CANARY
      wire [RW:0] cir = (s4_ir + 1'b1 < rw42) ? s4_ir + 1'b1 : 0;     // negative control: the ghost captures the reference of a DIFFERENT row
      always @(posedge clk) if (acc[s42p] && uref[s42p] && st == CF_COMMITTED) begin g2_vr <= rra[s42p*R + cir]; g2_vc <= vc; end
`else
      always @(posedge clk) if (acc[s42p] && uref[s42p] && st == CF_COMMITTED) begin g2_vr <= vr; g2_vc <= vc; end
`endif
      always @(posedge clk) if (rst_n) begin
        if (s4_live) begin
          assume (!($past(st) == CF_INUSE || $past(held)) || !rin || (vr == $past(vr)));                     // [sc_hold_r] ESTABLISHED (s41_sca, 3 sizes), assumed
          assume (!($past(st) == CF_INUSE || $past(held)) || (vc == $past(vc)));                             // [sc_hold_c] ESTABLISHED, assumed
        end
        assert (st != CF_INUSE || ((!rin || vr == g2_vr) && vc == g2_vc));                                  // [m6_ghost] M6-L2
        cover (st == CF_INUSE && s4_live && $past(st) == CF_INUSE && rin);                                  // [c_m6a]
      end
`endif
`ifdef S42_M6D
      wire [7:0] dvr = rra[s42p*R + s4_ir]; wire drin = (s42p == 0 || s4_ir < H);
      for (s42c = 0; s42c < C; s42c = s42c + 1) begin : s42_dcol
        wire [7:0] dvc = rrb[s42p*C + s42c];
        always @(posedge clk) if (rst_n) begin
`ifdef S42_CANARY
          assert (!(out_valid[s42p] && su[sD] && dr[s42p] == s4_ir && drin && s42c < sn[sD]) || g_conv[s42c].ebase == $signed({3'b0, dvr}) + $signed({3'b0, dvc}) - 11'sd268 - 11'sd25);   // deliberately false  // [p_canary]
`else
          assert (!(out_valid[s42p] && su[sD] && dr[s42p] == s4_ir && drin && s42c < sn[sD]) || g_conv[s42c].ebase == $signed({3'b0, dvr}) + $signed({3'b0, dvc}) - 11'sd268 - 11'sd24);   // [m6_der] M6-L1, per column
`endif
        end
      end
      always @(posedge clk) if (rst_n) cover (out_valid[s42p] && su[sD]);                                    // [c_m6d]
`endif
`ifdef S42_M11C
      // M-11 reachability (from reset, one copy): the other partition's lifecycle events occur while this partition's product is live or its references are protected
      always @(posedge clk) if (rst_n) begin
        cover (mode && abort[1-s42p] && ps == PS_LIVE);                                                      // [c_m11_qabort]
        cover (mode && launch_bad[1-s42p] && ps == PS_LIVE);                                                 // [c_m11_qfault]
        cover (mode && cf_ok && cf_part == 1-s42p && cst[2*s42p +: 2] == CF_INUSE);                         // [c_m11_qcfg]
      end
`endif
`ifdef S42_M6F
      wire [7:0] fsna = sea[sA*R + s4_ir], fsnb = sea[sB*R + s4_ir], fsnca = seb[sA*C + s4_ic], fsncb = seb[sB*C + s4_ic];
      always @(posedge clk) if (rst_n && s4_live) begin
        assert (fsna == $past(fsna) || $past(launch_ok[s42p] && !pu[s42p] && !pcl[s42p] && wsl[s42p] == 1'b0));    // [m6_snap_a]
        assert (fsnb == $past(fsnb) || $past(launch_ok[s42p] && !pu[s42p] && !pcl[s42p] && wsl[s42p] == 1'b1));    // [m6_snap_b]
        assert (fsnca == $past(fsnca) || $past(launch_ok[s42p] && !pu[s42p] && !pcl[s42p] && wsl[s42p] == 1'b0));  // [m6_snap_ca]
        assert (fsncb == $past(fsncb) || $past(launch_ok[s42p] && !pu[s42p] && !pcl[s42p] && wsl[s42p] == 1'b1));  // [m6_snap_cb]
      end
`endif
`ifdef S42_M6SF
      always @(posedge clk) if (rst_n) begin
        assert (!(launch_ok[s42p] && !pcl[s42p]) || !sv[{s42p[0], wsl[s42p]}]);                              // [m6_slot_free]
        cover (launch_ok[s42p] && !pcl[s42p] && sv[{s42p[0], ~wsl[s42p]}]);                                  // [c_m6sf]: a launch beside a valid slot
      end
`endif
    end
  endgenerate
`ifdef S42_M8
  // ---------------------------------------------------------------- M-8 per row: the slot of the job of the token at row gi (ghost); first terms and ownership
  wire s42_js [0:R-1]; (* mem2reg *) reg s42_jr [0:R-1];
  integer s42u;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin for (s42u = 0; s42u < R; s42u = s42u + 1) s42_jr[s42u] <= 1'b0; end
    else for (s42u = 1; s42u < R; s42u = s42u + 1) if (!mode_flush && en[(s42u >= H) ? 1 : 0]) s42_jr[s42u] <= s42_js[s42u-1];
  genvar s42w;
  generate for (s42w = 0; s42w < R; s42w = s42w + 1) begin : s42_ow
    wire hd1 = (s42w == H) && (PART != 0) && mode;
    if (s42w == 0) begin : g0 assign s42_js[s42w] = s42_hjs[0]; end
    else begin : gs assign s42_js[s42w] = hd1 ? s42_hjs[1] : s42_jr[s42w]; end
    wire        rp = mode && (s42w >= H);                                 // partition of the row
    wire [RW:0] lr = rp ? s42w - H : s42w;
    wire [1:0]  sJ = {rp, s42_js[s42w]};                                  // slot of the token's job
    wire [1:0]  sDr = {rp, dsl[rp]}, sOr = {rp, ~dsl[rp]};
    wire [RW:0] fD = s42_fpw[sDr], fO = s42_fpw[sOr];
    always @(posedge clk) if (rst_n) begin
      assert (!tokfirst[s42w] || (sv[sJ] && s42_fpw[sJ] == lr && xm[s42w] == sm[sJ]));                     // [m8_f] a first term at row gi is the first term of a valid slot whose wavefront is at gi
      assert (own[s42w] == ((sv[sDr] && dr[rp] <= lr && lr < fD && lr < sm[sDr]) || (sv[sOr] && lr < fO && lr < sm[sOr])));   // [m8_own] ownership of the row
    end
  end endgenerate
  // (review R-7 finding 4) the converse of m8_f: a valid slot whose wavefront has not left its rows has its first term at the wavefront row
  wire [R-1:0] s42_jsv; wire [R*(RW+1)-1:0] s42_xmv;
  generate for (s42w = 0; s42w < R; s42w = s42w + 1) begin : s42_jx
    assign s42_jsv[s42w] = s42_js[s42w]; assign s42_xmv[s42w*(RW+1) +: RW+1] = xm[s42w];
  end endgenerate
  genvar s42z;
  generate for (s42z = 0; s42z < 4; s42z = s42z + 1) begin : s42_fc
    wire [RW:0] fz = s42_fpw[s42z]; wire [RW:0] pr = (s42z >= 2) ? H + fz : fz;   // physical row of the wavefront
    always @(posedge clk) if (rst_n) begin
      assert (!(sv[s42z] && fz < sm[s42z] && (s42z < 2 || mode)) || (tokfirst[pr] && s42_jsv[pr] == s42z[0] && s42_xmv[pr*(RW+1) +: RW+1] == sm[s42z]));      // [m8_fc]
    end
  end endgenerate
`endif
`ifdef S42_ILK
  // ---------------------------------------------------------------- D-3: completeness of the operand-context interlock (a_use / b_use) against every read of a buffer context
  // A row being fed reads bufA / ea_max of its context; a column-chain stage reads its B buffer and context; a staged or head job names its contexts (launch check, snapshot).
  // Each such context must be reported in use in the same cycle, so that a loader that respects a_use / b_use never writes a context being read. (CMB)
  genvar s42y;
  generate for (s42y = 0; s42y < R; s42y = s42y + 1) begin : s42_ilr
    always @(posedge clk) if (rst_n) begin
`ifdef S42_CANARY
      assert (!rv[s42y] || a_use[2*((s42y >= H) ? 1 : 0) + (rc[s42y] ? 0 : 1)]);                           // deliberately false: the OTHER context  // [p_canary]
`else
      assert (!rv[s42y] || a_use[2*((s42y >= H) ? 1 : 0) + (rc[s42y] ? 1 : 0)]);                           // [ilk_row]
`endif
    end
  end endgenerate
  generate for (s42y = 0; s42y < C; s42y = s42y + 1) begin : s42_ilc
    always @(posedge clk) if (rst_n) begin
      assert (!u0[s42y] || b_use[u0c[s42y] ? 1 : 0]);                                                         // [ilk_b0] partition 0's column chain reads B0
      assert (!(u1[s42y] && u1s[s42y]) || b_use[u1c[s42y] ? 1 : 0]);                                          // [ilk_b0s] partition 1 reading B0 (shared)
      assert (!(u1[s42y] && !u1s[s42y]) || b_use[2 + (u1c[s42y] ? 1 : 0)]);                                   // [ilk_b1]
    end
  end endgenerate
  always @(posedge clk) if (rst_n) begin
    assert (!pv[0] || (a_use[pac[0] ? 1 : 0] && b_use[pbc[0] ? 1 : 0]));                                      // [ilk_stg0] a staged job of partition 0 (its launch check and snapshot read these contexts)
    assert (!(pv[0] && !mode) || a_use[2 + (pac[0] ? 1 : 0)]);                                                // [ilk_stg0f] in FULL its rows may reach the lower half
    assert (!pv[1] || (a_use[2 + (pac[1] ? 1 : 0)] && b_use[(psh ? 0 : 2) + (pbc[1] ? 1 : 0)]));              // [ilk_stg1]
    assert (!hv[0] || (a_use[hac[0] ? 1 : 0] && b_use[hbc[0] ? 1 : 0]));                                      // [ilk_hd0]
    assert (!hv[1] || (a_use[2 + (hac[1] ? 1 : 0)] && b_use[(hsh ? 0 : 2) + (hbc[1] ? 1 : 0)]));              // [ilk_hd1]
    cover (mode && u1[0] && u1s[0] && u0[0]);                                                                 // [c_ilk]: both partitions read B0 in one cycle
  end
`endif
`ifdef S42_M5C
  // ---------------------------------------------------------------- M-5 chain and cell: term-index ghosts along the row chain and along the row of the symbolic cell
  (* anyconst *) reg [RW:0] s42_i;                                    // symbolic physical row; symbolic column
  (* anyconst *) reg [CW:0] s42_j;
  always @(posedge clk) begin
    a_i42: assume (s42_i < R);
    a_j42: assume (s42_j < C);
  end
  wire [16:0] s42_cx [0:R-1]; wire [RW:0] s42_gm [0:R-1];            // ghost of the token presented at row gi: term index (a bubble: the last index before it); rows of its job
  (* mem2reg *) reg [16:0] s42_cr [0:R-1]; (* mem2reg *) reg [RW:0] s42_mr [0:R-1];
  integer s42k;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin for (s42k = 0; s42k < R; s42k = s42k + 1) begin s42_cr[s42k] <= 17'd0; s42_mr[s42k] <= 0; end end
    else if (mode_flush) begin for (s42k = 0; s42k < R; s42k = s42k + 1) begin s42_cr[s42k] <= 17'd0; s42_mr[s42k] <= 0; end end
    else for (s42k = 1; s42k < R; s42k = s42k + 1) if (en[(s42k >= H) ? 1 : 0]) begin s42_cr[s42k] <= s42_cx[s42k-1]; s42_mr[s42k] <= s42_gm[s42k-1]; end
  wire [R*(C+1)-1:0] s42_vh, s42_fh; wire [R-1:0] s42_f, s42_xv, s42_rc;
  genvar s42g, s42h;
  generate
    for (s42g = 0; s42g < R; s42g = s42g + 1) begin : s42_ch
      wire hd1 = (s42g == H) && (PART != 0) && mode;
      if (s42g == 0) begin : g0
        assign s42_cx[s42g] = hv[0] ? s42_chd[0] : s42_hl[0]; assign s42_gm[s42g] = hv[0] ? hm[0] : s42_hgm[0];
      end else begin : gs
        assign s42_cx[s42g] = hd1 ? (hv[1] ? s42_chd[1] : s42_hl[1]) : s42_cr[s42g];
        assign s42_gm[s42g] = hd1 ? (hv[1] ? hm[1] : s42_hgm[1]) : s42_mr[s42g];
      end
      wire [RW:0] lr = (mode && s42g >= H) ? s42g - H : s42g;
      assign s42_f[s42g] = (xk[s42g] == 0) && !xn[s42g]; assign s42_xv[s42g] = xv[s42g]; assign s42_rc[s42g] = (lr < s42_gm[s42g]);
      for (s42h = 0; s42h <= C; s42h = s42h + 1) begin : s42_vf
        assign s42_vh[s42g*(C+1) + s42h] = v_h[s42g][s42h]; assign s42_fh[s42g*(C+1) + s42h] = f_h[s42g][s42h];
      end
      always @(posedge clk) if (rst_n) begin
        assert (!(xv[s42g] && s42_f[s42g]) || s42_cx[s42g] == 17'd1);                                        // [m5_vf] a first term has index 1
        assert (!xv[s42g] || s42_gm[s42g] == xm[s42g]);                                                      // [m5_vm]
        assert (s42_cx[s42g] <= S42_KMAXP);                                                                  // [m5_cb]
      end
      if (s42g != 0) begin : pr                                                                              // the pair (row gi - 1: newer, row gi: older), not across the cut in SPLIT
        always @(posedge clk) if (rst_n && !(s42g == H && mode && PART != 0)) begin
          assert (!(xv[s42g-1] && !s42_f[s42g-1]) || (s42_cx[s42g-1] == s42_cx[s42g] + 17'd1 && s42_gm[s42g-1] == s42_gm[s42g]));   // [m5_ch_v]
          assert (xv[s42g-1] || (s42_cx[s42g-1] == s42_cx[s42g] && s42_gm[s42g-1] == s42_gm[s42g]));        // [m5_ch_b]
        end
      end
    end
  endgenerate
  always @(posedge clk) if (rst_n) begin
    assert (s42_hl[0] == s42_cx[1]);                                                                         // [m5_hs0] the head's last index is that of the token behind it
    assert (!(mode && PART != 0) || s42_hl[1] == s42_cx[H + 1]);                                             // [m5_hs1]
  end
  // the row of the symbolic cell: position j holds the token cell (i, j) processed last; its ghost (a bubble: the last term index before it)
  wire hh42 = (s42_i >= H);                                           // half of the symbolic row
  wire en42 = en[hh42 ? 1 : 0];
  (* mem2reg *) reg [16:0] s42_q [0:C-1]; reg [16:0] s42_n = 17'd0;    // s42_n: the real cell's term count since `first` (the counter of formal/pe2_s4/cell_bound_p.sv)
  wire [16:0] s42_cxi = s42_cx[s42_i];
  wire s42_avi = rv[s42_i];
  wire [16:0] s42_gin [0:C-1];
  genvar s42m;
  generate for (s42m = 0; s42m < C; s42m = s42m + 1) begin : s42_qi
    if (s42m == 0) begin : q0 assign s42_gin[s42m] = s42_avi ? s42_cxi : s42_q[0]; end
    else begin : qn assign s42_gin[s42m] = s42_q[s42m-1]; end
  end endgenerate
  wire s42_vin = s42_vh[s42_i*(C+1) + s42_j], s42_fin = s42_fh[s42_i*(C+1) + s42_j];      // the symbolic cell's inputs (v_h[i][j], f_h[i][j]; v_h[i][0] = rv[i])
  integer s42l;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin for (s42l = 0; s42l < C; s42l = s42l + 1) s42_q[s42l] <= 17'd0; s42_n <= 17'd0; end
    else if (en42) begin
      for (s42l = 0; s42l < C; s42l = s42l + 1) s42_q[s42l] <= s42_gin[s42l];
      if (s42_vin) s42_n <= s42_fin ? 17'd1 : s42_n + 17'd1;
    end
  genvar s42r;
  generate for (s42r = 0; s42r < C; s42r = s42r + 1) begin : s42_qa
    always @(posedge clk) if (rst_n) assert (s42_q[s42r] <= S42_KMAXP);                                       // [m5_qb]
    if (s42r != 0) begin : pr                                                                                // the pair (cell j - 1: newer, cell j: older) of the symbolic row
      always @(posedge clk) if (rst_n) begin
        assert (!(s42_vh[s42_i*(C+1) + s42r] && s42_fh[s42_i*(C+1) + s42r]) || s42_q[s42r-1] == 17'd1);      // [m5_q_f]
        assert (!(s42_vh[s42_i*(C+1) + s42r] && !s42_fh[s42_i*(C+1) + s42r]) || s42_q[s42r-1] == s42_q[s42r] + 17'd1);   // [m5_q_v]
        assert (s42_vh[s42_i*(C+1) + s42r] || s42_q[s42r-1] == s42_q[s42r]);                                // [m5_q_b]
      end
    end
  end endgenerate
  always @(posedge clk) if (rst_n) begin
    assert (!(s42_avi && !s42_fh[s42_i*(C+1)]) || s42_cxi == s42_q[0] + 17'd1);                             // [m5_in_v] the row input against position 0
    assert (!(!s42_xv[s42_i] && s42_rc[s42_i]) || s42_cxi == s42_q[0]);                                     // [m5_in_b]
    assert (s42_n == s42_q[s42_j]);                                                                          // [m5_n] the cell's count is the index of the last term it accumulated
    assert (!(en42 && s42_vin && !s42_fin) || s42_n < S42_KMAXP);                                           // [m5_terms] premise B-4 of the cell bound (a_terms of cb_*)
    cover (en42 && s42_vin && !s42_fin && s42_n > KMAX);                                                    // [c_m5_cell]: a cell accumulates a term beyond one block
`ifdef S42_CANARY
    assert (s42_n <= KMAX);                                                                                  // deliberately false  // [p_canary]
`endif
  end
`endif
