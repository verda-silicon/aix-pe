// PE-2 Stage 4.4 M-8 property groups of ENG-P (decision docs/290 section 2; preregistration docs/291). Included by a generated line before `endmodule` of a copy of
// pe2/stage4/rtl/mx_stream_p.v, AFTER formal/pe2_s4/engp_props.vh and formal/pe2_s42/s42_props.vh. Assertions, assumptions, covers and verification ghosts that only
// READ engine signals: nothing here drives a signal of the engine. Every property is guarded by rst_n and carries a trailing tag `// [name]`.
// Groups (define = asserted; define_A = assumed as an established lemma at a size where it is established):
//   S44_M8T  drain timing and ownership (the Stage 4.2 S42_M8 safety lines, one group per obligation, docs/287 section 5): a final row has been passed by the slot's
//            first term; the newer wavefront never overtakes the older slot's final rows; the newer job owns only drained rows; the product slot is never the older
//   S44_M8A  abort cleanup: the rank of a squashed slot never increases, decreases in every enabled cycle while the slots ahead are squashed and with every drained row;
//            a conflict never blocks a squashed draining slot (assumes S44_M8T)
//   S44_M8K  cleanup identity: the slot of a pending cleanup is never reused while the cleanup is pending
//   S44_M8L  LAST CONTRIBUTION (the drain-timing premise of M-4 / M-5 finalization, docs/290 section 2): a final, undrained row of the draining slot has had the LAST term
//            of the slot's current block pass every one of its cells: at each position of the symbolic row the token processed last is that term (index = the block's
//            end index = the product's cumulative launched K). Assumes S44_M8T, S42_DR, S42_M5H; asserts S42_M5C with it (the model defines S42_M5C)
//   S44_CANARY adds the group's deliberately false assertion (negative control), tag [p_canary44].
`ifdef S44_M8T
`define S44_M8TL assert
`define S44_M8T_ON
`endif
`ifdef S44_M8T_A
`define S44_M8TL assume
`define S44_M8T_ON
`endif
`ifdef S44_M8T_ON
  wire [RW:0] s44_fpw [0:3]; wire s44_hjs [0:1];                     // first-term progress per slot and the head job's slot per partition (exported)
`endif
`ifdef S44_M8L
  // ---------------------------------------------------------------- last-contribution ghosts at module level: slot tags along the row chain and along the symbolic row
  reg [3:0] s44_gen4 = 4'b0;                                          // per slot {p, q}: a generation bit toggled at each SINGLE / FIRST launch into the slot
  reg [1:0] s44_nw = 2'b00;                                           // per partition: the slot of the last launch (the head's job)
  wire [1:0] s44_tag0 = {s44_nw[0], s44_gen4[{1'b0, s44_nw[0]}]}, s44_tag1 = {s44_nw[1], s44_gen4[{1'b1, s44_nw[1]}]};      // the head's tag per partition
  (* mem2reg *) reg [1:0] s44_sr [0:R-1];                             // tag of the token presented at row gi (rows >= 1; a bubble keeps the tag before it)
  wire [1:0] s44_srx [0:R-1];
  (* mem2reg *) reg [1:0] s44_sq [0:C-1];                             // tag of the token the symbolic row's cell j processed last
  reg [3:0] s44_v = 4'b0;                                             // per slot: launched since the last mode change (the ghosts below are meaningful)
  genvar s44k;
  generate for (s44k = 0; s44k < R; s44k = s44k + 1) begin : s44_srg
    if (s44k == 0) begin : g0 assign s44_srx[s44k] = s44_tag0; end
    else begin : gs assign s44_srx[s44k] = ((s44k == H) && (PART != 0) && mode) ? s44_tag1 : s44_sr[s44k]; end
  end endgenerate
  integer s44a;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
      for (s44a = 0; s44a < R; s44a = s44a + 1) s44_sr[s44a] <= 2'b0;
      for (s44a = 0; s44a < C; s44a = s44a + 1) s44_sq[s44a] <= 2'b0;
      s44_gen4 <= 4'b0; s44_nw <= 2'b0; s44_v <= 4'b0;
    end else begin
      for (s44a = 1; s44a < R; s44a = s44a + 1) if (en[(s44a >= H) ? 1 : 0]) s44_sr[s44a] <= s44_srx[s44a-1];
      if (en42) for (s44a = 0; s44a < C; s44a = s44a + 1) s44_sq[s44a] <= (s44a == 0) ? (s42_avi ? s44_srx[s42_i] : s44_sq[0]) : s44_sq[s44a-1];
      if (mode_flush) s44_v <= 4'b0;
      for (s44a = 0; s44a < 2; s44a = s44a + 1) if (launch_ok[s44a]) begin
        s44_nw[s44a] <= pcl[s44a] ? psl[s44a] : wsl[s44a];
        if (!pcl[s44a]) begin s44_gen4[{s44a[0], wsl[s44a]}] <= ~s44_gen4[{s44a[0], wsl[s44a]}]; if (!mode_flush) s44_v[{s44a[0], wsl[s44a]}] <= 1'b1; end
      end
    end
  wire [RW:0] s44_lri = (mode && s42_i >= H) ? s42_i - H : s42_i;     // local row of the symbolic row, and its partition
  wire s44_phi = mode && (s42_i >= H) && (PART != 0);
`endif
  // ---------------------------------------------------------------- per partition
  genvar s44p, s44q, s44r, s44l;
  generate
    for (s44p = 0; s44p < 2; s44p = s44p + 1) begin : s44_part
      wire [1:0]  ps = pst[2*s44p +: 2];
      wire [1:0]  sD = {s44p[0], dsl[s44p]};
      wire [1:0]  sO = {s44p[0], ~dsl[s44p]};
      localparam [1:0] sA = 2*s44p, sB = 2*s44p + 1;
`ifdef S44_M8T_ON
      reg [RW:0] fp [0:1];                                            // rows the first term of the job in slot {p, s} has passed (saturating at sm): ghost (as S42_M8)
      reg hjs = 1'b0;
      integer fq;
      always @(posedge clk or negedge rst_n) if (!rst_n) begin fp[0] <= 0; fp[1] <= 0; hjs <= 1'b0; end else begin
        for (fq = 0; fq < 2; fq = fq + 1) begin
          if (launch_ok[s44p] && !pcl[s44p] && wsl[s44p] == fq) fp[fq] <= 0;
          else if (enp[s44p] && sv[{s44p[0], fq[0]}] && fp[fq] != sm[{s44p[0], fq[0]}]) fp[fq] <= fp[fq] + 1'b1;
        end
        if (launch_ok[s44p] && !pcl[s44p]) hjs <= wsl[s44p];
      end
      wire [RW:0] fpD = fp[dsl[s44p]], fpO = fp[~dsl[s44p]];
      assign s44_fpw[2*s44p] = fp[0]; assign s44_fpw[2*s44p + 1] = fp[1]; assign s44_hjs[s44p] = hjs;
      always @(posedge clk) if (rst_n) begin
        `S44_M8TL (!sv[sD] || (fpD <= sm[sD]));                                                             // [m8t_fp_d]
        `S44_M8TL (!sv[sO] || (fpO <= sm[sO]));                                                             // [m8t_fp_o]
        `S44_M8TL (!(sv[sD] && scd[sD] == 0) || fpD >= sel[sD] + 1'b1);                                      // [m8t_fs_d] a final row has been passed by the first term
        `S44_M8TL (!(sv[sO] && scd[sO] == 0) || fpO >= sel[sO] + 1'b1);                                      // [m8t_fs_o]
        `S44_M8TL (!(sv[sD] && sv[sO]) || (scd[sD] == 0 && (fpO <= sel[sD] || sel[sD] + 1'b1 == sm[sD])));   // [m8t_ts] the newer wavefront never overtakes the older slot's final rows
        `S44_M8TL (!(sv[sD] && sv[sO]) || fpO <= dr[s44p]);                                                  // [m8t_x] the newer job owns only rows the older one has drained
        `S44_M8TL (!(sv[sD] && sv[sO]) || hjs == ~dsl[s44p] || !hv[s44p] || hn[s44p]);                        // [m8t_hjs]
        `S44_M8TL (!(pv[s44p] && ppos[2*s44p +: 2] == P_SINGLE) || ps == PS_IDLE);                           // [m8t_single]
        `S44_M8TL (!(ps != PS_IDLE && pslv[s44p] && sv[sO]) || psl[s44p] == ~dsl[s44p]);                    // [m8t_pnew] a live product's slot is never the older of two valid slots
      end
`ifdef S44_M8T
      always @(posedge clk) if (rst_n) begin
        cover (sv[sD] && sv[sO] && scd[sD] == 0 && fpO != 0);                                               // [c_m8t_two]: a newer wavefront behind the older slot's final rows
`ifdef S44_CANARY
        assert (!(sv[sD] && sv[sO] && fpO != 0));                                                         // deliberately false  // [p_canary44]
`endif
      end
`endif
`endif
`ifdef S44_M8A
      // rank of a squashed slot: countdown + undrained rows + rows not yet final, of itself and of the slot ahead of it (as S42_M8)
      wire [31:0] rk1D = scd[sD] + (sm[sD] - dr[s44p]) + (sm[sD] - 1'b1 - sel[sD]);
      wire [31:0] rk2O = scd[sO] + sm[sO] + (sm[sO] - 1'b1 - sel[sO]);
      wire [31:0] rkA = (sA == sD) ? rk1D : rk1D + rk2O, rkB = (sB == sD) ? rk1D : rk1D + rk2O;
      always @(posedge clk) if (rst_n) begin
        if (s4_live) begin
          assert (!($past(sv[sA] && sq[sA]) && sv[sA]) || rkA <= $past(rkA));                               // [m8a_r1_a] the rank never increases
          assert (!($past(sv[sB] && sq[sB]) && sv[sB]) || rkB <= $past(rkB));                               // [m8a_r1_b]
          assert (!($past(sv[sA] && sq[sA] && sv[sD] && sq[sD] && enp[s44p]) && sv[sA]) || rkA < $past(rkA)); // [m8a_r2_a] strict decrease in an enabled cycle while the slots ahead are squashed
          assert (!($past(sv[sB] && sq[sB] && sv[sD] && sq[sD] && enp[s44p]) && sv[sB]) || rkB < $past(rkB)); // [m8a_r2_b]
          assert (!($past(sv[sA] && sq[sA] && row_fire[s44p]) && sv[sA]) || rkA < $past(rkA));             // [m8a_r3_a] strict decrease with every drained row
          assert (!($past(sv[sB] && sq[sB] && row_fire[s44p]) && sv[sB]) || rkB < $past(rkB));             // [m8a_r3_b]
        end
        assert (!(conflict[s44p] && sv[sD] && sq[sD]) || row_fire[s44p]);                                   // [m8a_c] a conflict never blocks a squashed draining slot
        cover (sv[sD] && sq[sD] && sv[sO] && row_fire[s44p]);                                               // [c_m8a_sqdr]: a squashed older slot drains while a newer slot is valid
`ifdef S44_CANARY
        assert (!(sv[sD] && sq[sD] && row_fire[s44p]));                                                     // deliberately false  // [p_canary44]
`endif
      end
`endif
`ifdef S44_M8K
      always @(posedge clk) if (rst_n) begin
        if (s4_live) assert (!($past(rpr[s44p] || cln[s44p]) && (rpr[s44p] || cln[s44p])) || psl[s44p] == $past(psl[s44p]));   // [m8k_psl] the identity of a pending cleanup is never reused
        cover (rret[s44p]);                                                                                 // [c_m8k_rret]
`ifdef S44_CANARY
        assert (!rret[s44p]);                                                                               // deliberately false  // [p_canary44]
`endif
      end
`endif
`ifdef S44_M8L
      // ------------------------------------------------------------ last contribution: per slot q of the partition
      reg [16:0] kE [0:1];                                            // end index of the slot's current block (= the product's cumulative launched K): S42_M5H's g_lk at its launch
      reg [CW:0] bn [0:1]; reg [RW:0] bm [0:1];                       // columns and rows of the slot's current block
      reg [RW:0] ft [0:1];                                            // rows the first term of the slot's job has passed, saturating at R (not at sm, unlike fp)
      integer kq;
      always @(posedge clk or negedge rst_n) if (!rst_n) begin kE[0] <= 0; kE[1] <= 0; bn[0] <= 0; bn[1] <= 0; bm[0] <= 0; bm[1] <= 0; ft[0] <= 0; ft[1] <= 0; end else begin
        for (kq = 0; kq < 2; kq = kq + 1) begin
          if (launch_ok[s44p] && !pcl[s44p] && wsl[s44p] == kq) ft[kq] <= 0;
          else if (enp[s44p] && sv[{s44p[0], kq[0]}] && ft[kq] != R) ft[kq] <= ft[kq] + 1'b1;
          if (launch_ok[s44p] && ((pcl[s44p] ? psl[s44p] : wsl[s44p]) == kq)) begin
            kE[kq] <= pcl[s44p] ? s42_part[s44p].g_lk + {{(16-KW){1'b0}}, pk[s44p]} : {{(16-KW){1'b0}}, pk[s44p]};
            bn[kq] <= pn[s44p]; bm[kq] <= pm[s44p];
          end
        end
      end
      wire [16:0] hkl17 = {{(16-KW){1'b0}}, hkl[s44p]}, hk17 = {{(16-KW){1'b0}}, hk[s44p]};
      always @(posedge clk) if (rst_n) begin
        assert (kE[s44_nw[s44p]] == s42_part[s44p].g_lk);                                                   // [m8l_kg] the head's block ends at the launched K
        assert (!hv[s44p] || s42_chd[s44p] + (hkl17 - 17'd1 - hk17) == kE[s44_nw[s44p]]);                    // [m8l_chd] while emitting: head index + remaining terms = end index
        assert (!pv[s44p] || pn[s44p] != 0);                                                                // [m8l_pn] (review R-9 B3)
        assert (!(pslv[s44p] && ps == PS_LIVE) || (sm[{s44p[0], psl[s44p]}] == cm[s44p] && sn[{s44p[0], psl[s44p]}] == cn[s44p]));   // [m8l_pshape] (review R-9 B4)
        assert (!(pslv[s44p] && (ps == PS_LIVE || ps == PS_FINAL)) || s44_nw[s44p] == psl[s44p]);           // [m8l_nw] (review R-9 section 5 (b)) a live product's slot is the head's job's
        assert (hv[s44p] || !s44_v[{s44p[0], s44_nw[s44p]}] || s42_hl[s44p] == kE[s44_nw[s44p]]);                 // [m8l_hl] (review R-9 B2: guarded by the mode-change validity) after the emission: the last emitted index is the end index
      end
      for (s44q = 0; s44q < 2; s44q = s44q + 1) begin : s44_sl
        localparam [1:0] S = 2*s44p + s44q, O = 2*s44p + 1 - s44q;
        wire vS = s44_v[S] && sv[S] && (s44p == 0 || (mode && PART != 0));
        wire hd = !(hv[s44p] && s44_nw[s44p] == s44q);                  // the head is not emitting this slot's block
        wire [1:0] tS = {s44q[0], s44_gen4[S]}, tO = {~s44q[0], s44_gen4[O]};
        wire newer = (dsl[s44p] == s44q) && sv[O] && s44_v[O];           // the other slot holds a newer job
        wire [16:0] n17 = {{(16-CW){1'b0}}, bn[s44q]}, scd17 = scd[S], sel17 = {{(16-RW){1'b0}}, sel[S]};
        wire aok = vS && hd && bn[s44q] != 0 && scd17 + 17'd1 <= n17;  // the age is defined (the last term has been emitted)
        wire [16:0] age = (scd17 != 0) ? n17 - 17'd1 - scd17 : n17 - 17'd1 + sel17;      // enabled cycles since the last term was emitted (saturates with sel)
        always @(posedge clk) if (rst_n) begin
          assert (!(vS && !hd) || (scd17 == hkl17 - hk17 + n17 - 17'd1 && bn[s44q] != 0));                     // [m8l_emit] while emitting: the exact countdown (review R-9 B3: N != 0)
          assert (!(vS && hd) || (bn[s44q] != 0 && scd17 + 17'd1 <= n17));                                    // [m8l_done] after the emission: at most N - 1
          assert (!vS || (bn[s44q] == sn[S] && bm[s44q] == sm[S]));                                           // [m8l_shape] the block's shape is the slot's
          assert (!(sv[S] && (s44p == 0 || (mode && PART != 0))) || s44_v[S]);                                // [m8l_v] (review R-9 section 5 (a)) a valid slot was launched after the last mode change
          assert (!(vS && newer) || s44_fpw[O] == ((ft[~s44q] < sm[O]) ? ft[~s44q] : sm[O]));                 // [m8l_ft] fp = min(ft, sm) for the newer slot
        end
        for (s44r = 0; s44r < R; s44r = s44r + 1) begin : s44_rw
          wire mine = (s44p == 0) ? (!mode || s44r < H) : (mode && s44r >= H);
          wire [RW:0] lr = (mode && s44r >= H) ? s44r - H : s44r;
          wire [16:0] lr17 = {{(16-RW){1'b0}}, lr};
          always @(posedge clk) if (rst_n) begin
            assert (!(aok && mine && age + 17'd1 >= lr17 && lr < bm[s44q]) ||
                    (s44_srx[s44r] == tS && s42_cx[s44r] == kE[s44q]) || (newer && s44_srx[s44r] == tO && lr <= ft[~s44q]));   // [m8l_row] the row chain behind the last term
          end
        end
        for (s44l = 0; s44l < C; s44l = s44l + 1) begin : s44_cl
          wire [16:0] l17 = s44l;
          wire here = (s44_phi == s44p[0]) && (s44p == 0 || (mode && PART != 0));
          always @(posedge clk) if (rst_n) begin
            assert (!(aok && here && age >= {{(16-RW){1'b0}}, s44_lri} + l17 && s44_lri < bm[s44q] && s44l < bn[s44q]) ||
                    (s44_sq[s44l] == tS && s42_q[s44l] == kE[s44q]) || (newer && s44_sq[s44l] == tO && s44_lri < ft[~s44q] && s44_lri < sm[O]));   // [m8l_cell] cells passed by the last term
            assert (!(vS && here && dsl[s44p] == s44q && scd[S] == 0 && s44_lri <= sel[S] && dr[s44p] <= s44_lri && s44_lri < sm[S] && s44l < sn[S]) ||
                    (s44_sq[s44l] == tS && s42_q[s44l] == kE[s44q]));                                         // [m8l_last] THE LEMMA: a final undrained row's cells have processed the block's last term
          end
        end
        always @(posedge clk) if (rst_n) begin
          cover (vS && (s44_phi == s44p[0]) && dsl[s44p] == s44q && row_fire[s44p] && dr[s44p] == s44_lri && s44_lri < sm[S] && s42_j < sn[S]);   // [c_m8l_drain]: a final row of the symbolic row drains
`ifdef S44_CANARY
          assert (!(vS && (s44_phi == s44p[0]) && dsl[s44p] == s44q && row_fire[s44p] && dr[s44p] == s44_lri && s44_lri < sm[S]));   // deliberately false  // [p_canary44]
`endif
        end
      end
`endif
    end
  endgenerate
// (review R-9 M-8 finding B1) the per-row first-term and ownership lines of S42_M8 (s42_props.vh lines 219-252), restated in M8-T
`ifdef S44_M8T_ON
  // ---------------------------------------------------------------- M-8 per row: the slot of the job of the token at row gi (ghost); first terms and ownership
  wire s44_js [0:R-1]; (* mem2reg *) reg s44_jr [0:R-1];
  integer s44u;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin for (s44u = 0; s44u < R; s44u = s44u + 1) s44_jr[s44u] <= 1'b0; end
    else for (s44u = 1; s44u < R; s44u = s44u + 1) if (!mode_flush && en[(s44u >= H) ? 1 : 0]) s44_jr[s44u] <= s44_js[s44u-1];
  genvar s44w;
  generate for (s44w = 0; s44w < R; s44w = s44w + 1) begin : s44_ow
    wire hd1 = (s44w == H) && (PART != 0) && mode;
    if (s44w == 0) begin : g0 assign s44_js[s44w] = s44_hjs[0]; end
    else begin : gs assign s44_js[s44w] = hd1 ? s44_hjs[1] : s44_jr[s44w]; end
    wire        rp = mode && (s44w >= H);                                 // partition of the row
    wire [RW:0] lr = rp ? s44w - H : s44w;
    wire [1:0]  sJ = {rp, s44_js[s44w]};                                  // slot of the token's job
    wire [1:0]  sDr = {rp, dsl[rp]}, sOr = {rp, ~dsl[rp]};
    wire [RW:0] fD = s44_fpw[sDr], fO = s44_fpw[sOr];
    always @(posedge clk) if (rst_n) begin
      `S44_M8TL (!tokfirst[s44w] || (sv[sJ] && s44_fpw[sJ] == lr && xm[s44w] == sm[sJ]));                     // [m8t_f] a first term at row gi is the first term of a valid slot whose wavefront is at gi
      `S44_M8TL (own[s44w] == ((sv[sDr] && dr[rp] <= lr && lr < fD && lr < sm[sDr]) || (sv[sOr] && lr < fO && lr < sm[sOr])));   // [m8t_own] ownership of the row
    end
  end endgenerate
  // (review R-7 finding 4) the converse of m8_f: a valid slot whose wavefront has not left its rows has its first term at the wavefront row
  wire [R-1:0] s44_jsv; wire [R*(RW+1)-1:0] s44_xmv;
  generate for (s44w = 0; s44w < R; s44w = s44w + 1) begin : s44_jx
    assign s44_jsv[s44w] = s44_js[s44w]; assign s44_xmv[s44w*(RW+1) +: RW+1] = xm[s44w];
  end endgenerate
  genvar s44z;
  generate for (s44z = 0; s44z < 4; s44z = s44z + 1) begin : s44_fc
    wire [RW:0] fz = s44_fpw[s44z]; wire [RW:0] pr = (s44z >= 2) ? H + fz : fz;   // physical row of the wavefront
    always @(posedge clk) if (rst_n) begin
      `S44_M8TL (!(sv[s44z] && fz < sm[s44z] && (s44z < 2 || mode)) || (tokfirst[pr] && s44_jsv[pr] == s44z[0] && s44_xmv[pr*(RW+1) +: RW+1] == sm[s44z]));      // [m8t_fc]
    end
  end endgenerate
`endif
