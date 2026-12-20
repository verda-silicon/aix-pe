// PE-2 Stage 4.7 formal properties of ENG-P / E2 (owner's decision docs/304; preregistration docs/305). Included by a generated line before `endmodule` of a copy of
// pe2/stage4/rtl/mx_stream_p.v, AFTER formal/pe2_s4/engp_props.vh, formal/pe2_s42/s42_props.vh, formal/pe2_s47/s47_pre.vh and formal/pe2_s45/s45_props.vh. Assertions,
// assumptions, covers and verification ghosts that only READ engine signals: nothing here drives a signal of the engine. A new file: no line of an earlier file moves.
// Groups:
//   S47_M5Q   M-5 I-l, reformulation Q-1 of docs/301 section 2.1 (single selection, combinational): the symbolic row r* and the symbolic position l* are also given
//             one-hot (s47_ro, s47_lo: anyconst, tied to r* and l* by assumption); the row r* of v_h / f_h is selected ONCE per cycle by an AND-OR over the rows, and
//             the cell bits by an AND-OR over the positions. The I-l block of formal/pe2_s45/s45_props.vh lines 198-244 is restated below with exactly these reads
//             in place of its five dynamically indexed reads (s45_vl, s45_fl, s45_vl1, s45_fl1, s45_f0i) and of s45_avi; every other token is renamed s45_ -> s47_ only
//             (tests/unit/test_pe2_s47_plan.py checks the restatement line by line). The I-r lines at r* stay those of s45_props.vh (ASSUMED, s47_pre.vh)
//   S47_M5QX  CR-1 (docs/301 section 2.1): the Q-1 selections beside the original dynamic reads of s45_props.vh (S45_Q_ON), l* the same symbol (s47_l = s45_l);
//             asserted equal in EVERY cycle (unguarded: the equalities are combinational and hold in reset as well)
//   S47_CANARY adds or applies the group's deliberate error (negative control): in S47_M5Q the off-by-one line [p_canary47]; in S47_M5QX a wrong cell selection
//             (s47_vl read at l* - 1), which CR-1 must detect
//   S47_CANARYR (S47_M5QX only, review R-13 finding 7): a wrong ROW selection (ro tied to the row after r*), which CR-1 must detect
`ifdef S47_M5Q
`define S47_SEL_ON
`endif
`ifdef S47_M5QX
`define S47_SEL_ON
`endif
// ==================================================================== Q-1: one-hot symbols and the single selection (shared by S47_M5Q and S47_M5QX)
`ifdef S47_SEL_ON
`ifdef S47_M5QX
  wire [CW:0] s47_l = s45_l;                                                                 // CR-1: the position of the original reads
`else
  (* anyconst *) reg [CW:0] s47_l;                                                           // the symbolic position l* (as s45_l of S45_M5L)
  always @(posedge clk) a_l47: assume (s47_l < C);
`endif
  (* anyconst *) reg [R-1:0] s47_ro;                                                         // r* one-hot
  (* anyconst *) reg [C:0] s47_lo;                                                           // l* one-hot
  always @(posedge clk) begin
`ifdef S47_CANARYR
    assume ($onehot(s47_ro) && s47_ro[(s45_r == R - 1) ? 0 : s45_r + 1]);                      // deliberately WRONG: the row after r* (the CR-1 row control)  // [q_ro_c]
`else
    assume ($onehot(s47_ro) && s47_ro[s45_r]);                                               // [q_ro] exactly one bit, the bit r*: a function of r*, no constraint on r*
`endif
    assume ($onehot(s47_lo) && s47_lo[s47_l]);                                               // [q_lo] exactly one bit, the bit l*: a function of l*, no constraint on l*
  end
  wire [C:0] s47_lo1 = s47_lo >> 1;                                                          // l* - 1 one-hot for l* >= 1; zero for l* = 0
  wire [R*(C+1)-1:0] s47_vm, s47_fm;                                                         // row g of v_h / f_h masked by ro[g]
  genvar s47g;
  generate for (s47g = 0; s47g < R; s47g = s47g + 1) begin : s47_sel
    assign s47_vm[s47g*(C+1) +: C+1] = {(C+1){s47_ro[s47g]}} & s45_vh[s47g*(C+1) +: C+1];
    assign s47_fm[s47g*(C+1) +: C+1] = {(C+1){s47_ro[s47g]}} & s45_fh[s47g*(C+1) +: C+1];
  end endgenerate
  reg [C:0] s47_vrow, s47_frow; integer s47_k;                                               // the symbolic row r* of v_h / f_h: the OR of the masked rows
  always @* begin
    s47_vrow = 0; s47_frow = 0;
    for (s47_k = 0; s47_k < R; s47_k = s47_k + 1) begin s47_vrow = s47_vrow | s47_vm[s47_k*(C+1) +: C+1]; s47_frow = s47_frow | s47_fm[s47_k*(C+1) +: C+1]; end
  end
  wire s47_avr = |(s47_ro & s45_av);                                                         // rv[r*]              (s45_avi)
`ifdef S47_M5QX
`ifdef S47_CANARY
  wire s47_vl = |(s47_lo1 & s47_vrow);                                                       // deliberately WRONG: the cell at l* - 1 (the CR-1 control)
`else
  wire s47_vl = |(s47_lo & s47_vrow);
`endif
`else
  wire s47_vl = |(s47_lo & s47_vrow);                                                        // v_h[r*][l*]         (s45_vl)
`endif
  wire s47_fl = |(s47_lo & s47_frow);                                                        // f_h[r*][l*]         (s45_fl)
  wire s47_vl1 = |(s47_lo1 & s47_vrow), s47_fl1 = |(s47_lo1 & s47_frow);                     // v_h, f_h[r*][l* - 1] (s45_vl1, s45_fl1; meaningful for l* >= 1)
  wire s47_f0 = s47_frow[0];                                                                 // f_h[r*][0]          (s45_f0i)
`endif
// ==================================================================== CR-1: the Q-1 selections equal the original reads (reduced sizes)
`ifdef S47_M5QX
  always @(posedge clk) begin
    assert (s47_vl == s45_vl && s47_fl == s45_fl);                                           // [cr_l]
    assert (s45_l == 0 || (s47_vl1 == s45_vl1 && s47_fl1 == s45_fl1));                       // [cr_l1]
    assert (s47_f0 == s45_f0i);                                                              // [cr_f0]
    assert (s47_avr == s45_avi);                                                             // [cr_av]
  end
`endif
// ==================================================================== Q-1 I-l: the restatement of s45_props.vh lines 198-244 over the Q-1 reads
`ifdef S47_M5Q
  wire [CW:0] s47_l1 = s47_l - 1'b1;
  wire s47_en = en[(s45_r >= H) ? 1 : 0];
  wire [RW:0] s47_lr = (mode && s45_r >= H) ? s45_r - H : s45_r;
  wire s47_rci = (s47_lr < s45_m0);                                                          // s42_rc at row i
  wire [16:0] s47_y = $anyseq;                                                               // the ghost of position l* - 2 (when l* >= 2): FREE
  reg [16:0] s47_qp = 17'd0, s47_qc = 17'd0, s47_n = 17'd0;                                  // s42_q[l* - 1], s42_q[l*]; s42_n of cell (i, l*)
  // the update of s42_q / s42_n (S42_M5C lines 336-348) at positions l* - 1 and l*, cell column j = l*
  always @(posedge clk or negedge rst_n) if (!rst_n) begin s47_qp <= 17'd0; s47_qc <= 17'd0; s47_n <= 17'd0; end
    else if (s47_en) begin
      s47_qp <= (s47_l1 == 0) ? (s47_avr ? s45_c0 : s47_qp) : s47_y;
      s47_qc <= (s47_l == 0) ? (s47_avr ? s45_c0 : s47_qc) : s47_qp;
      if (s47_vl) s47_n <= s47_fl ? 17'd1 : s47_n + 17'd1;
    end
  always @(posedge clk) if (rst_n) begin
    assert (!(s47_l == 0 && s47_avr && !s47_f0) || s45_c0 == s47_qc + 17'd1);                // [m5q_inv] (m5l_inv)
    assert (!(s47_l == 0 && !s45_v0 && s47_rci) || s45_c0 == s47_qc);                        // [m5q_inb] (m5l_inb)
    assert (!(s47_l != 0 && s47_vl && s47_fl) || s47_qp == 17'd1);                           // [m5q_qf]  (m5l_qf)
    assert (!(s47_l != 0 && s47_vl && !s47_fl) || s47_qp == s47_qc + 17'd1);                 // [m5q_qv]  (m5l_qv)
    assert (!(s47_l != 0 && !s47_vl) || s47_qp == s47_qc);                                   // [m5q_qb]  (m5l_qb)
    assert (s47_qc <= S42_KMAXP);                                                            // [m5q_qbd] (m5l_qbd)
    assert (s47_n == s47_qc);                                                                // [m5q_n]   (m5l_n)
    assert (!(s47_en && s47_vl && !s47_fl) || s47_n < S42_KMAXP);                            // [m5q_terms] (m5l_terms)
  end
  always @(posedge clk) if (rst_n && s47_l != 0) begin                                       // the same five position properties at l* - 1: ASSUMED (proved by this model at l* - 1)
    assume (!(s47_l1 == 0 && s47_avr && !s47_f0) || s45_c0 == s47_qp + 17'd1);              // [m5q_inv_p]
    assume (!(s47_l1 == 0 && !s45_v0 && s47_rci) || s45_c0 == s47_qp);                       // [m5q_inb_p]
    assume (!(s47_l1 != 0 && s47_vl1 && s47_fl1) || s47_y == 17'd1);                         // [m5q_qf_p]
    assume (!(s47_l1 != 0 && s47_vl1 && !s47_fl1) || s47_y == s47_qp + 17'd1);               // [m5q_qv_p]
    assume (!(s47_l1 != 0 && !s47_vl1) || s47_y == s47_qp);                                  // [m5q_qb_p]
    assume (s47_qp <= S42_KMAXP);                                                            // [m5q_qbd_p]
  end
  always @(posedge clk) if (rst_n) begin
    cover (s47_en && s47_vl && !s47_fl && s47_n > KMAX);                                     // [c_m5q]: the cell accumulates a term beyond one block
`ifdef S47_CANARY
    assert (!(s47_l != 0 && s47_vl && !s47_fl) || s47_qp == s47_qc + 17'd2);                 // deliberately false: the index off by one  // [p_canary47]
`endif
  end
`endif
