// Streaming matrix engine (phase 5.1, docs/50): the phase-4 array (mx_cell, win2f32, the row cut, FULL / SPLIT) with a
// control that lets consecutive tiles of a partition overlap. rtl/mx/mx_engine.v is the unchanged serialized baseline.
//
//   Compute - drain overlap (NC = 1 or 2). No second accumulator bank. A row of accumulators is one context, owned by
//   a job from the cycle its first product enters the row until the row has been drained. Row i of a job is final
//   k + n - 1 enabled cycles after the job's first product, plus i; the next job is launched exactly then, so its
//   wavefront enters row i in the cycle row i of the previous job is drained (or later). If the drain is held up
//   (backpressure, converter arbitration) the partition is stalled before the new wavefront would overwrite an owned
//   row: `own` is the ownership bit per row, `conflict` the stall. Two jobs of a partition can be in flight (one
//   computing, one draining or still crossing the array); each has a job slot with its shape, tag and a snapshot of
//   the block exponent maxima, so that the operand buffers may be reloaded while the job still drains.
//   Initiation interval with operands available and an unblocked drain: k + n - 1 cycles (baseline: load + k + 2m + n - 1).
//
//   Load - compute - drain overlap (NC = 2). Two contexts per operand buffer (A rows, B0, B1). A start names the A
//   and B context it reads; `a_use` / `b_use` report the contexts still being read (or named by an accepted job), so
//   the sequencer loads the next tile into the other context while the current one computes. Reusing a context
//   without reloading it is operand residency (weights, activations or both).
//
// Job hand-off: `start` is accepted into a one-entry staging register per partition whenever it is empty (`ready`);
// the engine launches the staged job itself. `done` pulses when the job's last row has been accepted on the output
// stream (as in the baseline), rows carry the job's `out_tag`. The mode changes only when nothing is staged or in flight.
// `out_ready` must come from registered state (it reaches the cell enables through `conflict`).
module mx_stream #(parameter R = 8, parameter C = 8, parameter KMAX = 16, parameter W = 48, parameter S = 24,
                   parameter RW = 4, parameter CW = 4, parameter KW = 5,
                   parameter PART = 1,        // 0: fixed array (no cut, no partition 1)
                   parameter NC = 2,          // operand contexts per buffer: 1 (compute - drain overlap only) or 2
                   parameter TW = 8) (
  input  wire clk, input wire rst_n,
  // operand slices
  input  wire ld_valid, input wire [1:0] ld_sel,              // 0: A row, 1: B0 row, 2: B1 row
  input  wire ld_ctx,                                         // context written (ignored when NC = 1)
  input  wire ld_first,                                       // first row of a B block: restart the column maxima
  input  wire [KW-1:0] ld_idx, input wire [KW:0] ld_cnt,      // A: physical row, valid elements; B: k index, valid columns
  input  wire [((KMAX > C) ? KMAX : C)*16-1:0] ld_data,
  // jobs
  input  wire mode_req, input wire [1:0] start, input wire shared_b1,
  input  wire [RW:0] m0, input wire [KW:0] k0, input wire [CW:0] n0,
  input  wire [RW:0] m1, input wire [KW:0] k1, input wire [CW:0] n1,
  input  wire [1:0] a_ctx, input wire [1:0] b_ctx,            // per partition: operand contexts the job reads
  input  wire [TW-1:0] tag0, input wire [TW-1:0] tag1,
  output wire [1:0] ready, output wire [1:0] busy, output reg [1:0] done, output reg mode,
  input  wire [1:0] stall,
  // result streams (shared data bus, one-hot valid)
  output wire [1:0] out_valid, input wire [1:0] out_ready, output wire [RW-1:0] out_row, output wire [C*32-1:0] out_data,
  output wire out_last, output wire [TW-1:0] out_tag,
  // operand contexts in use: a_use[2*h + c] rows of half h (0: rows < R/2), b_use[2*b + c] buffer B<b>
  output wire [3:0] a_use, output wire [3:0] b_use
);
  localparam H = R / 2;
  localparam LD = (KMAX > C) ? KMAX : C;
  localparam CDW = KW + CW + 2;
  // ---------------------------------------------------------------- operand preparation and buffers
  function [18:0] prep;                      // BF16 -> {sgn, m[7:0], ee[7:0], nan, inf}
    input [15:0] x;
    reg [7:0] e; reg [6:0] fr; reg nan, inf;
    begin
      e = x[14:7]; fr = x[6:0];
      nan = (e == 8'hFF) && (fr != 7'd0); inf = (e == 8'hFF) && (fr == 7'd0);
      prep = (nan || inf) ? {x[15], 8'd0, 8'd1, nan, inf} : {x[15], (e != 8'd0), fr, (e == 8'd0) ? 8'd1 : e, 2'b00};
    end
  endfunction
  reg [18:0] bufA  [0:NC*R*KMAX-1];          // [ctx][row][k]
  reg [18:0] bufB0 [0:NC*KMAX*C-1];          // [ctx][k][col]
  reg [18:0] bufB1 [0:NC*KMAX*C-1];
  reg [7:0]  ea_max  [0:NC*R-1];
  reg [7:0]  eb_max0 [0:NC*C-1];
  reg [7:0]  eb_max1 [0:NC*C-1];
  wire lc = (NC > 1) && ld_ctx;
  integer lj; reg [18:0] pv_; reg [7:0] mx;
  always @(posedge clk) if (ld_valid) begin
    if (ld_sel == 2'd0) begin
      mx = 8'd1;
      for (lj = 0; lj < KMAX; lj = lj + 1) begin
        pv_ = prep(ld_data[lj*16 +: 16]);
        bufA[(lc*R + ld_idx)*KMAX + lj] <= pv_;
        if (lj < ld_cnt && pv_[9:2] > mx) mx = pv_[9:2];
      end
      ea_max[lc*R + ld_idx] <= mx;
    end else begin
      for (lj = 0; lj < C; lj = lj + 1) begin
        pv_ = prep(ld_data[lj*16 +: 16]);
        if (ld_sel == 2'd1) begin
          bufB0[(lc*KMAX + ld_idx)*C + lj] <= pv_;
          eb_max0[lc*C + lj] <= (ld_first || pv_[9:2] > eb_max0[lc*C + lj]) ? ((ld_first && pv_[9:2] < 8'd1) ? 8'd1 : pv_[9:2]) : eb_max0[lc*C + lj];
        end else begin
          bufB1[(lc*KMAX + ld_idx)*C + lj] <= pv_;
          eb_max1[lc*C + lj] <= (ld_first || pv_[9:2] > eb_max1[lc*C + lj]) ? ((ld_first && pv_[9:2] < 8'd1) ? 8'd1 : pv_[9:2]) : eb_max1[lc*C + lj];
        end
      end
    end
  end
  // ---------------------------------------------------------------- staging, head feeders, job slots
  // staging (one accepted job per partition, not yet launched)
  reg [1:0] pv; reg [RW:0] pm [0:1]; reg [KW:0] pk [0:1]; reg [CW:0] pn [0:1]; reg [1:0] pac, pbc; reg psh; reg [TW-1:0] ptag [0:1];
  // head feeder (row 0 / column 0 of the partition): element index hk of a job of hkl elements
  reg [1:0] hv; reg [KW:0] hk [0:1]; reg [KW:0] hkl [0:1]; reg [RW:0] hm [0:1]; reg [1:0] hac, hbc; reg hsh;
  // job slots: index 2*p + s; a slot is valid from launch until the job's last row is drained
  reg [3:0] sv; reg [RW:0] sm [0:3]; reg [CW:0] sn [0:3]; reg [TW-1:0] stag [0:3];
  reg [CDW-1:0] scd [0:3];                   // enabled cycles until row 0 is final
  reg [RW:0] sel [0:3];                      // rows final so far, minus one (valid when scd = 0)
  reg [7:0] sea [0:4*R-1]; reg [7:0] seb [0:4*C-1];           // exponent maxima of the job's blocks (snapshot at launch)
  reg [1:0] wsl, dsl;                        // per partition: slot allocated next, slot draining (the older job)
  reg [RW:0] dr [0:1];                       // drain pointer of the draining slot
  reg [R-1:0] own;                           // accumulator row ownership: a job's products are in the row and not yet drained
  wire [1:0] slot_w0 = {1'b0, wsl[0]}, slot_w1 = {1'b1, wsl[1]};
  wire [1:0] slot_d0 = {1'b0, dsl[0]}, slot_d1 = {1'b1, dsl[1]};
  wire [1:0] slot_n0 = {1'b0, ~wsl[0]}, slot_n1 = {1'b1, ~wsl[1]};   // newest launched job
  wire all_idle = (pv == 2'b00) && (hv == 2'b00) && (sv == 4'b0000);
  wire mode_ok = (mode_req == mode) || all_idle;
  assign ready[0] = !pv[0] && mode_ok && ((PART != 0) || !mode_req);
  assign ready[1] = (PART != 0) && !pv[1] && mode_ok && mode_req;
  assign busy = {pv[1] | hv[1] | sv[2] | sv[3], pv[0] | hv[0] | sv[0] | sv[1]};
  // stall: an enabled step would write a first product into a row another job still owns
  wire [1:0] row_fire;
  wire [RW:0] prow;
  wire [R-1:0] tokfirst, rowconf;
  wire [1:0] conflict;
  wire [1:0] enp = {!stall[1] && !conflict[1], !stall[0] && !conflict[0]};   // per partition
  wire [1:0] en = {mode ? enp[1] : enp[0], enp[0]};                           // per half of the array
  // launch: the slot is free and the previous job's row 0 becomes final in the next enabled cycle (or is already)
  wire [1:0] launch;
  assign launch[0] = pv[0] && enp[0] && !sv[slot_w0] && (!sv[slot_n0] || scd[slot_n0] <= 1) && (!hv[0] || hk[0] + 1'b1 == hkl[0]);
  assign launch[1] = pv[1] && enp[1] && !sv[slot_w1] && (!sv[slot_n1] || scd[slot_n1] <= 1) && (!hv[1] || hk[1] + 1'b1 == hkl[1]);
  integer p, q, r_;
  reg [1:0] qs;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    pv <= 2'b00; hv <= 2'b00; sv <= 4'b0000; wsl <= 2'b00; dsl <= 2'b00; done <= 2'b00; mode <= 1'b0; own <= {R{1'b0}};
    pac <= 2'b00; pbc <= 2'b00; psh <= 1'b0; hac <= 2'b00; hbc <= 2'b00; hsh <= 1'b0;
    for (p = 0; p < 2; p = p + 1) begin
      pm[p] <= 0; pk[p] <= 0; pn[p] <= 0; ptag[p] <= 0; hk[p] <= 0; hkl[p] <= 0; hm[p] <= 0; dr[p] <= 0;
    end
    for (q = 0; q < 4; q = q + 1) begin sm[q] <= 0; sn[q] <= 0; stag[q] <= 0; scd[q] <= 0; sel[q] <= 0; end
  end else begin
    done <= 2'b00;
    // accept into staging
    if (start[0] && ready[0]) begin
      pv[0] <= 1'b1; pm[0] <= m0; pk[0] <= k0; pn[0] <= n0; pac[0] <= (NC > 1) && a_ctx[0]; pbc[0] <= (NC > 1) && b_ctx[0]; ptag[0] <= tag0; mode <= mode_req;
    end
    if (start[1] && ready[1]) begin
      pv[1] <= 1'b1; pm[1] <= m1; pk[1] <= k1; pn[1] <= n1; pac[1] <= (NC > 1) && a_ctx[1]; pbc[1] <= (NC > 1) && b_ctx[1]; ptag[1] <= tag1; mode <= mode_req;
      psh <= shared_b1;
    end
    for (p = 0; p < 2; p = p + 1) begin
      // head feeder
      if (enp[p] && hv[p]) begin
        if (hk[p] + 1'b1 == hkl[p]) hv[p] <= 1'b0; else hk[p] <= hk[p] + 1'b1;
      end
      // slot timers (enabled time of the partition)
      for (q = 0; q < 2; q = q + 1) begin
        qs = {p[0], q[0]};
        if (sv[qs] && enp[p]) begin
          if (scd[qs] != 0) scd[qs] <= scd[qs] - 1'b1;
          else if (sel[qs] + 1'b1 != sm[qs]) sel[qs] <= sel[qs] + 1'b1;
        end
      end
      // drain of the older slot
      if (row_fire[p]) begin
        qs = {p[0], dsl[p]};
        if (dr[p] + 1'b1 == sm[qs]) begin sv[qs] <= 1'b0; dsl[p] <= ~dsl[p]; dr[p] <= 0; done[p] <= 1'b1; end
        else dr[p] <= dr[p] + 1'b1;
      end
      // launch
      if (launch[p]) begin
        qs = {p[0], wsl[p]};
        pv[p] <= 1'b0; hv[p] <= 1'b1; hk[p] <= 0; hkl[p] <= pk[p]; hm[p] <= pm[p]; hac[p] <= pac[p]; hbc[p] <= pbc[p];
        if (p == 1) hsh <= psh;
        sv[qs] <= 1'b1; sm[qs] <= pm[p]; sn[qs] <= pn[p]; stag[qs] <= ptag[p]; scd[qs] <= pk[p] + pn[p] - 1'b1; sel[qs] <= 0;
        wsl[p] <= ~wsl[p];
      end
    end
    // ownership: taken when a first product enters the row, released when the row is drained (taking wins)
    for (r_ = 0; r_ < R; r_ = r_ + 1) begin
      if (tokfirst[r_] && en[(r_ >= H) ? 1 : 0]) own[r_] <= 1'b1;
      else if ((|row_fire) && prow == r_) own[r_] <= 1'b0;
    end
  end
  // exponent maxima of the launched job (no reset: written at launch, read only while the slot is valid)
  integer p2, r2, c2;                        // loop variables of this block only (shared ones give Yosys conflicting drivers)
  always @(posedge clk) begin
    for (p2 = 0; p2 < 2; p2 = p2 + 1) if (launch[p2]) begin
      for (r2 = 0; r2 < R; r2 = r2 + 1) sea[{p2[0], wsl[p2]}*R + r2] <= ea_max[pac[p2]*R + r2];
      for (c2 = 0; c2 < C; c2 = c2 + 1)
        seb[{p2[0], wsl[p2]}*C + c2] <= (p2 == 1 && !psh) ? eb_max1[pbc[p2]*C + c2] : eb_max0[pbc[p2]*C + c2];
    end
  end
  // ---------------------------------------------------------------- feeders: the head's stream delayed along rows and columns
  function [5:0] sat63; input [8:0] x; begin sat63 = (x > 9'd63) ? 6'd63 : x[5:0]; end endfunction
  function [18:0] bundle;                    // buffer entry + block maximum -> cell operand bundle
    input [18:0] e; input [7:0] emax;
    reg zero;
    begin
      zero = (e[17:10] == 8'd0) && !e[1] && !e[0];
      bundle = {e[18], e[17:10], sat63({1'b0, emax} - {1'b0, e[9:2]}), e[1], e[0], zero, 1'b0};
    end
  endfunction
  wire [18:0] a_h [0:R-1][0:C];              // a_h[i][j]: input of cell (i, j) from the left
  wire [18:0] b_v [0:R][0:C-1];              // b_v[i][j]: input of cell (i, j) from above
  wire [18:0] b_o [0:R-1][0:C-1];            // b_o[i][j]: b leaving cell (i, j) downward
  wire [18:0] cut_w [0:C-1];                 // partition 1's own B stream, injected at the cut row in SPLIT
  wire        v_h [0:R-1][0:C];
  wire        f_h [0:R-1][0:C];
  wire signed [W-1:0] acc_w [0:R-1][0:C-1];
  wire [2:0]  flg_w [0:R-1][0:C-1];
  // row chain: {valid, element index, rows of the job, A context} as presented to row gi
  wire        xv [0:R-1]; wire [KW:0] xk [0:R-1]; wire [RW:0] xm [0:R-1]; wire xc [0:R-1];
  // column chains (one per partition): {valid, element index, B context}
  wire        y0v [0:C-1]; wire [KW:0] y0k [0:C-1]; wire y0c [0:C-1];
  wire        y1v [0:C-1]; wire [KW:0] y1k [0:C-1]; wire y1c [0:C-1]; wire y1s [0:C-1];      // partition 1 also carries `shared`
  wire [R-1:0] rv;                           // row gi is being fed (valid and inside the job's rows)
  wire [R-1:0] rc;                           // its A context
  wire [C-1:0] u0, u0c, u1, u1c, u1s;        // column chain stages valid, their context, shared
  genvar gi, gj;
  generate
    for (gi = 0; gi < R; gi = gi + 1) begin : g_row
      wire        pp   = mode && (gi >= H);                      // partition of the row
      wire [RW:0] lrow = pp ? (gi - H) : gi;
      if (gi == 0) begin : g_head
        assign xv[gi] = hv[0]; assign xk[gi] = hk[0]; assign xm[gi] = hm[0]; assign xc[gi] = hac[0];
      end else begin : g_stage
        reg sv_; reg [KW:0] sk_; reg [RW:0] sm_; reg sc_;
        always @(posedge clk or negedge rst_n) if (!rst_n) begin sv_ <= 1'b0; sk_ <= 0; sm_ <= 0; sc_ <= 1'b0; end
          else if (en[(gi >= H) ? 1 : 0]) begin sv_ <= xv[gi-1]; sk_ <= xk[gi-1]; sm_ <= xm[gi-1]; sc_ <= xc[gi-1]; end
        if (gi == H && PART != 0) begin : g_cut
          assign xv[gi] = mode ? hv[1] : sv_; assign xk[gi] = mode ? hk[1] : sk_;
          assign xm[gi] = mode ? hm[1] : sm_; assign xc[gi] = mode ? hac[1] : sc_;
        end else begin : g_thru
          assign xv[gi] = sv_; assign xk[gi] = sk_; assign xm[gi] = sm_; assign xc[gi] = sc_;
        end
      end
      wire av = xv[gi] && (lrow < xm[gi]);
      assign rv[gi] = av; assign rc[gi] = xc[gi];
      assign tokfirst[gi] = av && (xk[gi] == 0);
      assign rowconf[gi] = tokfirst[gi] && own[gi] && !((|row_fire) && prow == gi);
      assign a_h[gi][0] = bundle(bufA[(xc[gi]*R + gi)*KMAX + xk[gi][KW-1:0]], ea_max[xc[gi]*R + gi]);
      assign v_h[gi][0] = av;
      assign f_h[gi][0] = (xk[gi] == 0);
      for (gj = 0; gj < C; gj = gj + 1) begin : g_col
        wire [2:0] fl;
        mx_cell #(.W(W), .S(S)) u_cell (.clk(clk), .rst_n(rst_n), .en(en[(gi >= H) ? 1 : 0]),
          .a_in(a_h[gi][gj]), .b_in(b_v[gi][gj]), .v_in(v_h[gi][gj]), .first_in(f_h[gi][gj]),
          .a_q(a_h[gi][gj+1]), .b_q(b_o[gi][gj]), .v_q(v_h[gi][gj+1]), .first_q(f_h[gi][gj+1]),
          .acc(acc_w[gi][gj]), .f_nan(fl[2]), .f_pinf(fl[1]), .f_ninf(fl[0]));
        assign flg_w[gi][gj] = fl;
        // the partition boundary: in SPLIT the lower half takes its own B stream, in FULL the upper half's B flows through
        assign b_v[gi+1][gj] = ((gi + 1 == H) && mode && (PART != 0)) ? cut_w[gj] : b_o[gi][gj];
      end
    end
    for (gj = 0; gj < C; gj = gj + 1) begin : g_bfeed
      if (gj == 0) begin : g_head
        assign y0v[gj] = hv[0]; assign y0k[gj] = hk[0]; assign y0c[gj] = hbc[0];
        assign y1v[gj] = hv[1]; assign y1k[gj] = hk[1]; assign y1c[gj] = hbc[1]; assign y1s[gj] = hsh;
      end else begin : g_stage
        reg s0v; reg [KW:0] s0k; reg s0c; reg s1v; reg [KW:0] s1k; reg s1c; reg s1s;
        always @(posedge clk or negedge rst_n) if (!rst_n) begin s0v <= 1'b0; s0k <= 0; s0c <= 1'b0; end
          else if (enp[0]) begin s0v <= y0v[gj-1]; s0k <= y0k[gj-1]; s0c <= y0c[gj-1]; end
        always @(posedge clk or negedge rst_n) if (!rst_n) begin s1v <= 1'b0; s1k <= 0; s1c <= 1'b0; s1s <= 1'b0; end
          else if (enp[1]) begin s1v <= y1v[gj-1]; s1k <= y1k[gj-1]; s1c <= y1c[gj-1]; s1s <= y1s[gj-1]; end
        assign y0v[gj] = s0v; assign y0k[gj] = s0k; assign y0c[gj] = s0c;
        assign y1v[gj] = s1v; assign y1k[gj] = s1k; assign y1c[gj] = s1c; assign y1s[gj] = s1s;
      end
      assign u0[gj] = y0v[gj]; assign u0c[gj] = y0c[gj]; assign u1[gj] = y1v[gj]; assign u1c[gj] = y1c[gj]; assign u1s[gj] = y1s[gj];
      wire [18:0] top  = bundle(bufB0[(y0c[gj]*KMAX + y0k[gj][KW-1:0])*C + gj], eb_max0[y0c[gj]*C + gj]);
      wire [18:0] cut  = y1s[gj] ? bundle(bufB0[(y1c[gj]*KMAX + y1k[gj][KW-1:0])*C + gj], eb_max0[y1c[gj]*C + gj])
                             : bundle(bufB1[(y1c[gj]*KMAX + y1k[gj][KW-1:0])*C + gj], eb_max1[y1c[gj]*C + gj]);
      assign b_v[0][gj] = top;
      assign cut_w[gj] = (PART != 0) ? cut : 19'b0;
    end
  endgenerate
  wire [R-1:0] lowmask = {{(R-H){1'b0}}, {H{1'b1}}};
  assign conflict[0] = |(rowconf & (mode ? lowmask : {R{1'b1}}));
  assign conflict[1] = mode && (|(rowconf & ~lowmask));
  // operand contexts in use: named by a staged job, being read by a head, or still being read down the chains
  wire [1:0] st_a0 = {pv[0] && pac[0], pv[0] && !pac[0]} | {hv[0] && hac[0], hv[0] && !hac[0]};      // partition 0's staged / head job, per context
  wire [1:0] st_a1 = {pv[1] && pac[1], pv[1] && !pac[1]} | {hv[1] && hac[1], hv[1] && !hac[1]};
  assign a_use[1:0] = st_a0 | {|(rv & rc & lowmask), |(rv & ~rc & lowmask)};
  assign a_use[3:2] = (mode ? st_a1 : st_a0) | {|(rv & rc & ~lowmask), |(rv & ~rc & ~lowmask)};
  wire [1:0] st_b0 = {pv[0] && pbc[0], pv[0] && !pbc[0]} | {hv[0] && hbc[0], hv[0] && !hbc[0]} | {|(u0 & u0c), |(u0 & ~u0c)};
  wire [1:0] st_b1 = {pv[1] && pbc[1], pv[1] && !pbc[1]};                                             // staged in partition 1
  wire [1:0] rd_s1 = {|(u1 & u1s & u1c), |(u1 & u1s & ~u1c)};                                         // partition 1 reading B0 (shared)
  wire [1:0] rd_b1 = {|(u1 & ~u1s & u1c), |(u1 & ~u1s & ~u1c)};                                       // partition 1 reading B1
  assign b_use[1:0] = st_b0 | (psh ? st_b1 : 2'b00) | rd_s1;
  assign b_use[3:2] = (psh ? 2'b00 : st_b1) | rd_b1;
  // ---------------------------------------------------------------- drain: shared converter bank, two streams
  reg rr;
  wire [1:0] want = {sv[slot_d1] && scd[slot_d1] == 0 && dr[1] <= sel[slot_d1], sv[slot_d0] && scd[slot_d0] == 0 && dr[0] <= sel[slot_d0]};
  wire g = (want == 2'b11) ? rr : want[1];                     // partition granted the converters this cycle
  always @(posedge clk or negedge rst_n) if (!rst_n) rr <= 1'b0; else if (|row_fire) rr <= ~g;
  wire [1:0] slot_g = g ? slot_d1 : slot_d0;
  assign prow = (g ? (H + dr[1]) : dr[0]);                     // physical row being drained
  assign out_valid = {want[1] && g, want[0] && !g};
  assign row_fire = out_valid & out_ready;
  assign out_row = g ? dr[1][RW-1:0] : dr[0][RW-1:0];
  assign out_last = (g ? dr[1] : dr[0]) + 1'b1 == sm[slot_g];
  assign out_tag = stag[slot_g];
  generate
    for (gj = 0; gj < C; gj = gj + 1) begin : g_conv
      reg signed [W-1:0] a_sel; reg [2:0] f_sel; reg [7:0] ea_sel;
      integer r;
      always @* begin
        a_sel = {W{1'b0}}; f_sel = 3'b0; ea_sel = 8'd1;
        for (r = 0; r < R; r = r + 1) if (prow == r) begin a_sel = acc_w[r][gj]; f_sel = flg_w[r][gj]; ea_sel = sea[slot_g*R + r]; end
      end
      wire [7:0] eb_sel = seb[slot_g*C + gj];
      wire signed [10:0] ebase = $signed({3'b0, ea_sel}) + $signed({3'b0, eb_sel}) - 11'sd268 - S;
      wire [31:0] y;
      win2f32 #(.W(W)) u_conv (.acc(a_sel), .ebase(ebase), .f_nan(f_sel[2]), .f_pinf(f_sel[1]), .f_ninf(f_sel[0]), .y(y));
      assign out_data[gj*32 +: 32] = (gj < sn[slot_g]) ? y : 32'b0;
    end
  endgenerate
endmodule
