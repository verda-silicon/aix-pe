// PE-2 Stage 4.5 formal properties of ENG-P / E2 (owner's decision docs/295; preregistration docs/296). Included by a generated line before `endmodule` of a copy of
// pe2/stage4/rtl/mx_stream_p.v, AFTER formal/pe2_s4/engp_props.vh and formal/pe2_s42/s42_props.vh. Assertions, assumptions, covers and verification ghosts that only
// READ engine signals: nothing here drives a signal of the engine. Every property is guarded by rst_n and carries a trailing tag `// [name]`. A new file, so that no
// line of an earlier property file moves (the recorded models embed their line numbers).
// Groups (define = asserted; define_A = assumed as an established lemma at a size where it is established):
//   S45_LW    LC-W (docs/295 section 3): with the lifecycle list asserted (S4_LC) on the live-write top formal/pe2_s45/fc_top_lw.sv: two write-specific covers and the
//             discriminating control (a block maximum never changes: true with the write ports tied, false with live writes)
//   S45_ILK0  ILK-0 (docs/295 section 5): partition 1 holds staged, head or slot work only in SPLIT. A separate reachability lemma: no lifecycle list, no other lemma
//   S45_I2    I-2 local write decode (docs/295 section 5): at a symbolic entry, an operand-buffer entry and a block maximum change only by a write that targets them, and
//             a targeted buffer entry receives the written element; on the live-write top, no lifecycle list (a structural fact)
//   S45_M5R   M-5 I-r (docs/295 section 4, docs/292 section 1): the row-chain term-index properties of S42_M5C at ONE symbolic row r* (sliced ghosts), with the same
//             properties at r* - 1 ASSUMED (index induction; base r* = 0)
//   S45_M5L   M-5 I-l: the symbolic-row and cell properties of S42_M5C at ONE symbolic position l* of the symbolic row i = r* (cell column j = l*), with the I-r
//             properties at i ASSUMED (established by S45_M5R at every row) and the same properties at l* - 1 ASSUMED (base l* = 0)
//   S45_M5X   M-5 structural correspondence (4 x 4, 16 x 16): the full ghost arrays of S42_M5C (copied verbatim, prefix s45f_) beside the sliced ghosts; the free predecessor
//             ghosts tied to the full ghosts; the sliced ghosts asserted equal to the full ones at r*, r* - 1, l*, l* - 1
//   S45_CANARY adds the group's deliberately false assertion (negative control), tag [p_canary45].
  reg s45_lv2 = 1'b0; always @(posedge clk) s45_lv2 <= s4_live && rst_n;   // the two previous cycles were outside reset
// ==================================================================== LC-W: covers and control on the live-write top (the list itself is S4_LC)
`ifdef S45_LW
  reg s45_chg = 1'b0;                                                  // the A block maximum of row 0 of the context named by partition 0's staged job changed while it was staged
  reg [7:0] s45_mx0 = 8'd0;
  always @(posedge clk) begin
    s45_mx0 <= ea_max[0];
    if (!rst_n || !pv[0]) s45_chg <= 1'b0;
    else if (wa_valid[0] && (((NC > 1) && wa_ctx[0]) == pac[0]) && wa_row[RW-1:0] == 0) s45_chg <= 1'b1;
  end
  always @(posedge clk) if (rst_n) begin
    cover (pv[0] && pu[0] && pst[1:0] == PS_LIVE && wa_valid[0] && (((NC > 1) && wa_ctx[0]) == pac[0]));   // [c_lw_wr]: a write into the A context named by a staged reference-using product block
    cover (launch_bad[0] && s45_chg);                                  // [c_lw_lb]: a launch check fails after a write changed a maximum the staged job reads
`ifdef S45_CANARY
    if (s4_live) assert (ea_max[0] == s45_mx0);                        // deliberately false with live writes (true with the write ports tied)  // [p_canary45]
`endif
  end
`endif
// ==================================================================== ILK-0: partition 1 holds work only in SPLIT
`ifdef S45_ILK0
`define S45_ILKL assert
`define S45_ILK_ON
`endif
`ifdef S45_ILK0_A
`define S45_ILKL assume
`define S45_ILK_ON
`endif
`ifdef S45_ILK_ON
  always @(posedge clk) if (rst_n) begin
    `S45_ILKL (!pv[1] || mode);                                         // [ilk0_p]
    `S45_ILKL (!hv[1] || mode);                                         // [ilk0_h]
    `S45_ILKL (!(sv[2] || sv[3]) || mode);                              // [ilk0_s]
`ifdef S45_ILK0
    cover (mode && (sv[2] || sv[3]) && !mode_req && start[0] && !ready[0]);   // [c_ilk0]: a FULL start is presented, and not accepted, while partition 1 has a valid (draining) slot (review R-10)
`endif
  end
`ifdef S45_ILK0
`ifdef S45_CANARY
  reg s45_q1a = 1'b0, s45_q1b = 1'b0;                                   // partition 1 had a valid slot one / two cycles ago
  always @(posedge clk) begin s45_q1a <= rst_n && (sv[2] || sv[3]); s45_q1b <= s45_q1a; end
  always @(posedge clk) if (rst_n && s45_lv2) assert (!s45_q1b || mode);   // deliberately false: the mode CAN drop two cycles after partition 1's last slot  // [p_canary45]
`endif
`endif
`endif
// ==================================================================== I-2: local write decode at a symbolic entry (live-write top; legal indices assumed there)
`ifdef S45_I2
  (* anyconst *) reg s45_ac;                                            // A: context, row, element
  (* anyconst *) reg [RW-1:0] s45_ar;
  (* anyconst *) reg [KW-1:0] s45_ak;
  (* anyconst *) reg s45_bs;                                            // B: buffer (0: B0, 1: B1), context, k, column
  (* anyconst *) reg s45_bc;
  (* anyconst *) reg [KW-1:0] s45_bk;
  (* anyconst *) reg [CW-1:0] s45_bl;
  always @(posedge clk) begin
    a_i2r: assume (s45_ar < R && s45_ak < KMAX && s45_bk < KMAX && s45_bl < C && (NC > 1 || (!s45_ac && !s45_bc)));
  end
  wire [31:0] s45_ia = ((s45_ac ? 1 : 0) * R + s45_ar) * KMAX + s45_ak;  // the entry's address, written out from the declared layout [ctx][row][k] / [ctx][k][col]
  wire [31:0] s45_ib = ((s45_bc ? 1 : 0) * KMAX + s45_bk) * C + s45_bl;
  wire [18:0] s45_va = bufA[s45_ia];
  wire [18:0] s45_vb = s45_bs ? bufB1[s45_ib] : bufB0[s45_ib];
  wire [7:0]  s45_ma = ea_max[(s45_ac ? 1 : 0) * R + s45_ar];
  wire [7:0]  s45_mb = s45_bs ? eb_max1[(s45_bc ? 1 : 0) * C + s45_bl] : eb_max0[(s45_bc ? 1 : 0) * C + s45_bl];
  // the targeting rule of the upstream interface (docs/52; E2 lines 59-68): A port 0 writes elements seg*AW .. seg*AW+AW-1 of one row of one context; B port wp writes
  // row k = wb_k of buffer B<wp / NBW>, context wb_ctx (legal: k mod NBW = wp mod NBW, assumed by the top)
  wire [31:0] s45_sg = wa_seg[SW-1:0] * AW;
  wire s45_ta = wa_valid[0] && (((NC > 1) && wa_ctx[0]) == s45_ac) && (wa_row[RW-1:0] == s45_ar) && (s45_ak >= s45_sg) && (s45_ak < s45_sg + AW);
  wire [31:0] s45_el = s45_ak - s45_sg;
`ifdef S45_CANARY
  wire [18:0] s45_da = prep(wa_data[((s45_el + 1) % AW)*16 +: 16]);     // negative control: the NEIGHBOURING element
`else
  wire [18:0] s45_da = prep(wa_data[s45_el*16 +: 16]);
`endif
  wire s45_tma = wa_valid[0] && (((NC > 1) && wa_ctx[0]) == s45_ac) && (wa_row[RW-1:0] == s45_ar);
  reg s45_tb, s45_tmb; reg [18:0] s45_db; integer s45_w;
  always @* begin
    s45_tb = 1'b0; s45_tmb = 1'b0; s45_db = 19'd0;
    for (s45_w = 0; s45_w < 2*NBW; s45_w = s45_w + 1) if (wb_valid[s45_w] && ((s45_w >= NBW) == s45_bs) && (((NC > 1) && wb_ctx[s45_w]) == s45_bc)) begin
      s45_tmb = 1'b1;
      if (wb_k[s45_w*KW +: KW] == s45_bk) begin s45_tb = 1'b1; s45_db = prep(wb_data[(s45_w*C + s45_bl)*16 +: 16]); end
    end
  end
  reg [18:0] s45_pva, s45_pvb, s45_pda, s45_pdb; reg [7:0] s45_pma, s45_pmb; reg s45_pta, s45_ptb, s45_ptma, s45_ptmb;
  always @(posedge clk) begin
    s45_pva <= s45_va; s45_pvb <= s45_vb; s45_pma <= s45_ma; s45_pmb <= s45_mb; s45_pda <= s45_da; s45_pdb <= s45_db;
    s45_pta <= s45_ta; s45_ptb <= s45_tb; s45_ptma <= s45_tma; s45_ptmb <= s45_tmb;
  end
  always @(posedge clk) if (rst_n && s4_live) begin
    assert (s45_va == s45_pva || s45_pta);                              // [i2_fa] an A entry changes only by a write that targets it
    assert (!s45_pta || s45_va == s45_pda);                             // a targeted A entry receives its element (under S45_CANARY: the neighbouring element, the control)  // [i2_ea]
    assert (s45_vb == s45_pvb || s45_ptb);                              // [i2_fb]
    assert (!s45_ptb || s45_vb == s45_pdb);                             // [i2_eb]
    assert (s45_ma == s45_pma || s45_ptma);                             // [i2_fma] a row's A block maximum changes only by a write to that row and context
    assert (s45_mb == s45_pmb || s45_ptmb);                             // [i2_fmb] a column's B block maximum changes only by a write to that buffer and context
  end
`endif
// ==================================================================== M-5 index induction: the sliced row ghosts (shared by S45_M5R, S45_M5L, S45_M5X)
`ifdef S45_M5R
`define S45_M5_ON
`define S45_PR assert
`endif
`ifdef S45_M5L
`define S45_M5_ON
`define S45_Q_ON
`define S45_PR assume
`endif
`ifdef S45_M5X
`define S45_M5_ON
`define S45_Q_ON
`endif
`ifdef S45_M5_ON
  (* anyconst *) reg [RW:0] s45_r;                                      // the symbolic row index r* (in S45_M5L / S45_M5X also the symbolic row i of the cell)
  always @(posedge clk) a_r45: assume (s45_r < R);
  wire [RW:0] s45_r1 = s45_r - 1'b1, s45_r2 = s45_r - 2'd2;            // r* - 1, r* - 2 (meaningful for r* >= 1, r* >= 2)
  // the engine's row chain, packed (read only)
  wire [R-1:0] s45_xv, s45_f, s45_av; wire [R*(RW+1)-1:0] s45_xmv; wire [R*(C+1)-1:0] s45_vh, s45_fh;
  genvar s45g, s45h;
  generate for (s45g = 0; s45g < R; s45g = s45g + 1) begin : s45_rw
    assign s45_xv[s45g] = xv[s45g]; assign s45_f[s45g] = (xk[s45g] == 0) && !xn[s45g]; assign s45_av[s45g] = rv[s45g]; assign s45_xmv[s45g*(RW+1) +: RW+1] = xm[s45g];
    for (s45h = 0; s45h <= C; s45h = s45h + 1) begin : s45_c
      assign s45_vh[s45g*(C+1) + s45h] = v_h[s45g][s45h]; assign s45_fh[s45g*(C+1) + s45h] = f_h[s45g][s45h];
    end
  end endgenerate
  // a row is fed by a head (row 0; row H in SPLIT) or by its register stage (S42_M5C lines 301-307: s42_cx / s42_gm)
  wire s45_h0 = (s45_r == 0) || (s45_r == H && mode && PART != 0), s45_h1 = (s45_r1 == 0) || (s45_r1 == H && mode && PART != 0), s45_h2 = (s45_r2 == 0) || (s45_r2 == H && mode && PART != 0);
  wire [16:0] s45_hc0 = hv[0] ? s42_chd[0] : s42_hl[0], s45_hc1 = hv[1] ? s42_chd[1] : s42_hl[1];
  wire [RW:0] s45_hm0 = hv[0] ? hm[0] : s42_hgm[0], s45_hm1 = hv[1] ? hm[1] : s42_hgm[1];
  wire [16:0] s45_x = $anyseq; wire [RW:0] s45_xmg = $anyseq;            // the ghost of row r* - 2 when that row is a register stage: FREE (constrained only by the assumption)
  reg [16:0] s45_gp = 17'd0, s45_gc = 17'd0; reg [RW:0] s45_gpm = 0, s45_gcm = 0;      // the ghosts of rows r* - 1 and r* (the registers s42_cr / s42_mr at those rows)
  wire [16:0] s45_c2 = s45_h2 ? ((s45_r2 == 0) ? s45_hc0 : s45_hc1) : s45_x;
  wire [RW:0] s45_m2 = s45_h2 ? ((s45_r2 == 0) ? s45_hm0 : s45_hm1) : s45_xmg;
  wire [16:0] s45_c1 = s45_h1 ? ((s45_r1 == 0) ? s45_hc0 : s45_hc1) : s45_gp;
  wire [RW:0] s45_m1 = s45_h1 ? ((s45_r1 == 0) ? s45_hm0 : s45_hm1) : s45_gpm;
  wire [16:0] s45_c0 = s45_h0 ? ((s45_r == 0) ? s45_hc0 : s45_hc1) : s45_gc;
  wire [RW:0] s45_m0 = s45_h0 ? ((s45_r == 0) ? s45_hm0 : s45_hm1) : s45_gcm;
  // the update of s42_cr[k] / s42_mr[k] (S42_M5C lines 294-296) at k = r* - 1 and k = r*
  always @(posedge clk or negedge rst_n) if (!rst_n) begin s45_gp <= 17'd0; s45_gpm <= 0; s45_gc <= 17'd0; s45_gcm <= 0; end
    else if (mode_flush) begin s45_gp <= 17'd0; s45_gpm <= 0; s45_gc <= 17'd0; s45_gcm <= 0; end
    else begin
      if (en[(s45_r1 >= H) ? 1 : 0]) begin s45_gp <= s45_c2; s45_gpm <= s45_m2; end
      if (en[(s45_r >= H) ? 1 : 0]) begin s45_gc <= s45_c1; s45_gcm <= s45_m1; end
    end
  // the engine at rows r*, r* - 1, r* - 2
  wire s45_v0 = s45_xv[s45_r], s45_v1 = s45_xv[s45_r1], s45_v2 = s45_xv[s45_r2];
  wire s45_f0 = s45_f[s45_r], s45_f1 = s45_f[s45_r1], s45_f2 = s45_f[s45_r2];
  wire [RW:0] s45_xm0 = s45_xmv[s45_r*(RW+1) +: RW+1], s45_xm1 = s45_xmv[s45_r1*(RW+1) +: RW+1];
  wire s45_p0 = (s45_r != 0) && !(s45_r == H && mode && PART != 0);                          // the pair (r* - 1, r*) is a chain pair (not across the cut in SPLIT)
  wire s45_p1 = (s45_r != 0) && (s45_r1 != 0) && !(s45_r1 == H && mode && PART != 0);        // the pair (r* - 2, r* - 1)
  wire [16:0] s45_hl1 = (s45_r1 == 0) ? s42_hl[0] : s42_hl[1], s45_hl2 = (s45_r2 == 0) ? s42_hl[0] : s42_hl[1];
`endif
// -------------------------------------------------------------------- I-r: the row properties at r* (asserted in S45_M5R, assumed in S45_M5L) and at r* - 1 (assumed in S45_M5R)
`ifdef S45_PR
  always @(posedge clk) if (rst_n) begin
    `S45_PR (!(s45_v0 && s45_f0) || s45_c0 == 17'd1);                                        // [m5r_vf]  (m5_vf at r*)
    `S45_PR (!s45_v0 || s45_m0 == s45_xm0);                                                  // [m5r_vm]  (m5_vm)
    `S45_PR (s45_c0 <= S42_KMAXP);                                                           // [m5r_cb]  (m5_cb)
    `S45_PR (!(s45_p0 && s45_v1 && !s45_f1) || (s45_c1 == s45_c0 + 17'd1 && s45_m1 == s45_m0));      // [m5r_chv] (m5_ch_v at the pair (r* - 1, r*))
    `S45_PR (!(s45_p0 && !s45_v1) || (s45_c1 == s45_c0 && s45_m1 == s45_m0));                // [m5r_chb] (m5_ch_b)
    `S45_PR (!(s45_r != 0 && s45_h1) || s45_hl1 == s45_c0);                                  // [m5r_hs]  (m5_hs0 at r* = 1, m5_hs1 at r* = H + 1 in SPLIT)
  end
`endif
`ifdef S45_M5R
`ifndef S45_NOPRED                                                                           // the control S45_NOPRED drops the predecessor assumption: the step must then fail (review R-10)
  always @(posedge clk) if (rst_n && s45_r != 0) begin                                       // the same six properties at r* - 1: ASSUMED (proved by this model at the index r* - 1)
    assume (!(s45_v1 && s45_f1) || s45_c1 == 17'd1);                                         // [m5r_vf_p]
    assume (!s45_v1 || s45_m1 == s45_xm1);                                                   // [m5r_vm_p]
    assume (s45_c1 <= S42_KMAXP);                                                            // [m5r_cb_p]
    assume (!(s45_p1 && s45_v2 && !s45_f2) || (s45_c2 == s45_c1 + 17'd1 && s45_m2 == s45_m1));       // [m5r_chv_p]
    assume (!(s45_p1 && !s45_v2) || (s45_c2 == s45_c1 && s45_m2 == s45_m1));                 // [m5r_chb_p]
    assume (!(s45_r1 != 0 && s45_h2) || s45_hl2 == s45_c1);                                  // [m5r_hs_p]
  end
`endif
  always @(posedge clk) if (rst_n) begin
    cover (s45_p0 && s45_v1 && !s45_f1 && mode && s45_r == H + 1);                           // [c_m5r_split]: a continuing pair below partition 1's head in SPLIT
    cover (s45_p0 && s45_v1 && !s45_f1 && !mode && s45_r == H);                              // [c_m5r_cut]: a continuing pair across the cut row in FULL
`ifdef S45_CANARY
    assert (!(s45_p0 && s45_v1 && !s45_f1) || s45_c1 == s45_c0 + 17'd2);                     // deliberately false: the index off by one  // [p_canary45]
`endif
  end
`endif
// ==================================================================== M-5 I-l: the symbolic row i = r*, position l*, cell (i, l*)
`ifdef S45_Q_ON
  (* anyconst *) reg [CW:0] s45_l;
  always @(posedge clk) a_l45: assume (s45_l < C);
  wire [CW:0] s45_l1 = s45_l - 1'b1;
  wire s45_en = en[(s45_r >= H) ? 1 : 0];
  wire s45_avi = s45_av[s45_r];
  wire [RW:0] s45_lr = (mode && s45_r >= H) ? s45_r - H : s45_r;
  wire s45_rci = (s45_lr < s45_m0);                                                          // s42_rc at row i
  wire s45_vl = s45_vh[s45_r*(C+1) + s45_l], s45_fl = s45_fh[s45_r*(C+1) + s45_l];           // v_h[i][l*], f_h[i][l*]: the inputs of cell (i, l*)
  wire s45_vl1 = s45_vh[s45_r*(C+1) + s45_l1], s45_fl1 = s45_fh[s45_r*(C+1) + s45_l1];
  wire s45_f0i = s45_fh[s45_r*(C+1)];                                                        // f_h[i][0]
  wire [16:0] s45_y = $anyseq;                                                               // the ghost of position l* - 2 (when l* >= 2): FREE
  reg [16:0] s45_qp = 17'd0, s45_qc = 17'd0, s45_n = 17'd0;                                  // s42_q[l* - 1], s42_q[l*]; s42_n of cell (i, l*)
  // the update of s42_q / s42_n (S42_M5C lines 336-348) at positions l* - 1 and l*, cell column j = l*
  always @(posedge clk or negedge rst_n) if (!rst_n) begin s45_qp <= 17'd0; s45_qc <= 17'd0; s45_n <= 17'd0; end
    else if (s45_en) begin
      s45_qp <= (s45_l1 == 0) ? (s45_avi ? s45_c0 : s45_qp) : s45_y;
      s45_qc <= (s45_l == 0) ? (s45_avi ? s45_c0 : s45_qc) : s45_qp;
      if (s45_vl) s45_n <= s45_fl ? 17'd1 : s45_n + 17'd1;
    end
`endif
`ifdef S45_M5L
  always @(posedge clk) if (rst_n) begin
    assert (!(s45_l == 0 && s45_avi && !s45_f0i) || s45_c0 == s45_qc + 17'd1);               // [m5l_inv] (m5_in_v)
    assert (!(s45_l == 0 && !s45_v0 && s45_rci) || s45_c0 == s45_qc);                        // [m5l_inb] (m5_in_b)
    assert (!(s45_l != 0 && s45_vl && s45_fl) || s45_qp == 17'd1);                           // [m5l_qf]  (m5_q_f at the pair (l* - 1, l*))
    assert (!(s45_l != 0 && s45_vl && !s45_fl) || s45_qp == s45_qc + 17'd1);                 // [m5l_qv]  (m5_q_v)
    assert (!(s45_l != 0 && !s45_vl) || s45_qp == s45_qc);                                   // [m5l_qb]  (m5_q_b)
    assert (s45_qc <= S42_KMAXP);                                                            // [m5l_qbd] (m5_qb at l*)
    assert (s45_n == s45_qc);                                                                // [m5l_n]   (m5_n at j = l*)
    assert (!(s45_en && s45_vl && !s45_fl) || s45_n < S42_KMAXP);                            // [m5l_terms] (m5_terms: premise B-4 of the cell bound at cell (i, l*))
  end
  always @(posedge clk) if (rst_n && s45_l != 0) begin                                       // the same five position properties at l* - 1: ASSUMED (proved by this model at l* - 1)
    assume (!(s45_l1 == 0 && s45_avi && !s45_f0i) || s45_c0 == s45_qp + 17'd1);              // [m5l_inv_p]
    assume (!(s45_l1 == 0 && !s45_v0 && s45_rci) || s45_c0 == s45_qp);                       // [m5l_inb_p]
    assume (!(s45_l1 != 0 && s45_vl1 && s45_fl1) || s45_y == 17'd1);                         // [m5l_qf_p]
    assume (!(s45_l1 != 0 && s45_vl1 && !s45_fl1) || s45_y == s45_qp + 17'd1);               // [m5l_qv_p]
    assume (!(s45_l1 != 0 && !s45_vl1) || s45_y == s45_qp);                                  // [m5l_qb_p]
    assume (s45_qp <= S42_KMAXP);                                                            // [m5l_qbd_p]
  end
  always @(posedge clk) if (rst_n) begin
    cover (s45_en && s45_vl && !s45_fl && s45_n > KMAX);                                     // [c_m5l]: the cell accumulates a term beyond one block
`ifdef S45_CANARY
    assert (!(s45_l != 0 && s45_vl && !s45_fl) || s45_qp == s45_qc + 17'd2);                 // deliberately false: the index off by one  // [p_canary45]
`endif
  end
`endif
// ==================================================================== M-5 structural correspondence: the full ghosts of S42_M5C beside the slices (reduced sizes)
`ifdef S45_M5X
  // ---- copy of s42_props.vh lines 291-296, 301-307, 333-348 with the renamings s42_ -> s45f_, s42_i -> s45_r, s42_j -> s45_l, s42_vh -> s45_vh, s42_fh -> s45_fh, en42 -> s45_en, loop variables s42k/g/m/l -> s45fk/fg/fm/fl (equivalent wires; checked by tests/unit/test_pe2_s45_plan.py)
  wire [16:0] s45f_cx [0:R-1]; wire [RW:0] s45f_gm [0:R-1];
  (* mem2reg *) reg [16:0] s45f_cr [0:R-1]; (* mem2reg *) reg [RW:0] s45f_mr [0:R-1];
  integer s45fk;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin for (s45fk = 0; s45fk < R; s45fk = s45fk + 1) begin s45f_cr[s45fk] <= 17'd0; s45f_mr[s45fk] <= 0; end end
    else if (mode_flush) begin for (s45fk = 0; s45fk < R; s45fk = s45fk + 1) begin s45f_cr[s45fk] <= 17'd0; s45f_mr[s45fk] <= 0; end end
    else for (s45fk = 1; s45fk < R; s45fk = s45fk + 1) if (en[(s45fk >= H) ? 1 : 0]) begin s45f_cr[s45fk] <= s45f_cx[s45fk-1]; s45f_mr[s45fk] <= s45f_gm[s45fk-1]; end
  genvar s45fg;
  generate for (s45fg = 0; s45fg < R; s45fg = s45fg + 1) begin : s45f_ch
    wire hd1 = (s45fg == H) && (PART != 0) && mode;
    if (s45fg == 0) begin : g0
      assign s45f_cx[s45fg] = hv[0] ? s42_chd[0] : s42_hl[0]; assign s45f_gm[s45fg] = hv[0] ? hm[0] : s42_hgm[0];
    end else begin : gs
      assign s45f_cx[s45fg] = hd1 ? (hv[1] ? s42_chd[1] : s42_hl[1]) : s45f_cr[s45fg];
      assign s45f_gm[s45fg] = hd1 ? (hv[1] ? hm[1] : s42_hgm[1]) : s45f_mr[s45fg];
    end
  end endgenerate
  (* mem2reg *) reg [16:0] s45f_q [0:C-1]; reg [16:0] s45f_n = 17'd0;
  wire [16:0] s45f_cxi = s45f_cx[s45_r];
  wire s45f_avi = rv[s45_r];
  wire [16:0] s45f_gin [0:C-1];
  genvar s45fm;
  generate for (s45fm = 0; s45fm < C; s45fm = s45fm + 1) begin : s45f_qi
    if (s45fm == 0) begin : q0 assign s45f_gin[s45fm] = s45f_avi ? s45f_cxi : s45f_q[0]; end
    else begin : qn assign s45f_gin[s45fm] = s45f_q[s45fm-1]; end
  end endgenerate
  wire s45f_vin = s45_vh[s45_r*(C+1) + s45_l], s45f_fin = s45_fh[s45_r*(C+1) + s45_l];
  integer s45fl;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin for (s45fl = 0; s45fl < C; s45fl = s45fl + 1) s45f_q[s45fl] <= 17'd0; s45f_n <= 17'd0; end
    else if (s45_en) begin
      for (s45fl = 0; s45fl < C; s45fl = s45fl + 1) s45f_q[s45fl] <= s45f_gin[s45fl];
      if (s45f_vin) s45f_n <= s45f_fin ? 17'd1 : s45f_n + 17'd1;
    end
  // ---- end of the copy
  always @(posedge clk) if (rst_n) begin
    assume (s45_r < 2 || (s45_x == s45f_cx[s45_r2] && s45_xmg == s45f_gm[s45_r2]));           // [m5x_tx] the free predecessor ghost IS the full ghost of row r* - 2
    assume (s45_l < 2 || s45_y == s45f_q[s45_l - 2'd2]);                                     // [m5x_ty] ... of position l* - 2
    assert (s45_c0 == s45f_cx[s45_r] && s45_m0 == s45f_gm[s45_r]);                           // [m5x_c0]
    assert (s45_r == 0 || (s45_c1 == s45f_cx[s45_r1] && s45_m1 == s45f_gm[s45_r1]));         // [m5x_c1]
    assert (s45_r == 0 || (s45_gc == s45f_cr[s45_r] && s45_gcm == s45f_mr[s45_r]));          // [m5x_gc]
    assert (s45_r < 2 || (s45_gp == s45f_cr[s45_r1] && s45_gpm == s45f_mr[s45_r1]));         // [m5x_gp]
    assert (s45_qc == s45f_q[s45_l] && s45_n == s45f_n);                                     // [m5x_qc]
    assert (s45_l == 0 || s45_qp == s45f_q[s45_l1]);                                         // [m5x_qp]
  end
`endif
