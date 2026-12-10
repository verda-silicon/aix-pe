// Partitionable matrix engine: an R x C systolic array of mx_cell with operand buffers, a row-cut partition boundary at
// R/2, per-partition control, and a shared drain / convert stage with two output streams.
//   mode 0 (FULL)   one job over rows 0..R-1 (partition 0's controller; B flows through the cut)
//   mode 1 (SPLIT)  two independently scheduled jobs on rows 0..R/2-1 and R/2..R-1; partition 1 takes its B operand from
//                   its own buffer (independent weights) or from partition 0's buffer (shared_b1: shared weights, read at
//                   partition 1's own time)
// A job computes out[m][n] = A[m][k] x B[k][n] in the fixed-window format and returns binary32 rows on its output stream.
// Operands are loaded as slices: an A row (up to KMAX elements) or a B row (C elements) per write; the block's exponent
// maxima are collected while loading. `stall` freezes a partition (clock enable), `out_ready` back-pressures its drain.
// The mode changes only while both partitions are idle; a start that would change it is held (ready low).
// Reduced-scale default parameters; the same RTL elaborates at R = 64, C = 64.
module mx_engine #(parameter R = 8, parameter C = 8, parameter KMAX = 16, parameter W = 48, parameter S = 24,
                   parameter RW = 4, parameter CW = 4, parameter KW = 5,
                   parameter PART = 1) (      // PART = 0: fixed array (no cut mux, no second B buffer, no second controller)
  input  wire clk, input wire rst_n,
  // operand slices
  input  wire ld_valid, input wire [1:0] ld_sel,              // 0: A row, 1: B0 row, 2: B1 row
  input  wire ld_first,                                       // first row of a B block: restart the column maxima
  input  wire [KW-1:0] ld_idx, input wire [KW:0] ld_cnt,      // A: row index, valid elements; B: k index, valid columns
  input  wire [((KMAX > C) ? KMAX : C)*16-1:0] ld_data,
  // jobs
  input  wire mode_req, input wire [1:0] start, input wire shared_b1,
  input  wire [RW:0] m0, input wire [KW:0] k0, input wire [CW:0] n0,
  input  wire [RW:0] m1, input wire [KW:0] k1, input wire [CW:0] n1,
  output wire [1:0] ready, output wire [1:0] busy, output reg [1:0] done, output reg mode,
  input  wire [1:0] stall,
  // result streams (shared data bus, one-hot valid)
  output wire [1:0] out_valid, input wire [1:0] out_ready, output wire [RW-1:0] out_row, output wire [C*32-1:0] out_data,
  output wire out_last
);
  localparam H = R / 2;
  localparam LD = (KMAX > C) ? KMAX : C;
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
  reg [18:0] bufA  [0:R*KMAX-1];
  reg [18:0] bufB0 [0:KMAX*C-1];
  reg [18:0] bufB1 [0:KMAX*C-1];
  reg [7:0]  ea_max [0:R-1];
  reg [7:0]  eb_max0 [0:C-1];
  reg [7:0]  eb_max1 [0:C-1];
  integer li, lj; reg [18:0] pv; reg [7:0] mx;
  always @(posedge clk) if (ld_valid) begin
    if (ld_sel == 2'd0) begin
      mx = 8'd1;
      for (lj = 0; lj < KMAX; lj = lj + 1) begin
        pv = prep(ld_data[lj*16 +: 16]);
        bufA[ld_idx*KMAX + lj] <= pv;
        if (lj < ld_cnt && pv[9:2] > mx) mx = pv[9:2];
      end
      ea_max[ld_idx] <= mx;
    end else begin
      for (lj = 0; lj < C; lj = lj + 1) begin
        pv = prep(ld_data[lj*16 +: 16]);
        if (ld_sel == 2'd1) begin
          bufB0[ld_idx*C + lj] <= pv;
          eb_max0[lj] <= (ld_first || pv[9:2] > eb_max0[lj]) ? ((ld_first && pv[9:2] < 8'd1) ? 8'd1 : pv[9:2]) : eb_max0[lj];
        end else begin
          bufB1[ld_idx*C + lj] <= pv;
          eb_max1[lj] <= (ld_first || pv[9:2] > eb_max1[lj]) ? ((ld_first && pv[9:2] < 8'd1) ? 8'd1 : pv[9:2]) : eb_max1[lj];
        end
      end
    end
  end
  // ---------------------------------------------------------------- per-partition control
  localparam IDLE = 2'd0, RUN = 2'd1, DRAIN = 2'd2;
  reg [1:0] st [0:1];
  reg [KW+RW+CW:0] t [0:1];
  reg [RW:0] jm [0:1]; reg [KW:0] jk [0:1]; reg [CW:0] jn [0:1];
  reg [RW:0] dr [0:1];
  reg sh1;
  wire [1:0] idle = {st[1] == IDLE, st[0] == IDLE};
  assign busy = ~idle;
  wire mode_ok = (mode_req == mode) || (&idle);
  assign ready[0] = idle[0] && mode_ok && ((PART != 0) || !mode_req);
  assign ready[1] = (PART != 0) && idle[1] && mode_ok && mode_req;   // partition 1 exists only in SPLIT
  wire [1:0] en = {mode ? ((st[1] == RUN) && !stall[1]) : ((st[0] == RUN) && !stall[0]), (st[0] == RUN) && !stall[0]};
  wire [KW+RW+CW:0] tlast0 = jk[0] + jm[0] + jn[0] - 3;        // last product of cell (m-1, n-1) is at step k-1 + m-1 + n-1
  wire [KW+RW+CW:0] tlast1 = jk[1] + jm[1] + jn[1] - 3;
  wire [1:0] row_fire;                                         // a drained row is accepted
  integer p;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    st[0] <= IDLE; st[1] <= IDLE; t[0] <= 0; t[1] <= 0; dr[0] <= 0; dr[1] <= 0; done <= 2'b00; mode <= 1'b0; sh1 <= 1'b0;
    jm[0] <= 0; jm[1] <= 0; jk[0] <= 0; jk[1] <= 0; jn[0] <= 0; jn[1] <= 0;
  end else begin
    done <= 2'b00;
    if (start[0] && ready[0]) begin st[0] <= RUN; t[0] <= 0; jm[0] <= m0; jk[0] <= k0; jn[0] <= n0; mode <= mode_req; dr[0] <= 0; end
    if (start[1] && ready[1]) begin st[1] <= RUN; t[1] <= 0; jm[1] <= m1; jk[1] <= k1; jn[1] <= n1; mode <= mode_req; dr[1] <= 0; sh1 <= shared_b1; end
    for (p = 0; p < 2; p = p + 1) begin
      if (st[p] == RUN && !stall[p]) begin
        if (t[p] == (p ? tlast1 : tlast0)) st[p] <= DRAIN; else t[p] <= t[p] + 1'b1;
      end
      if (st[p] == DRAIN && row_fire[p]) begin
        if (dr[p] + 1'b1 == jm[p]) begin st[p] <= IDLE; done[p] <= 1'b1; end
        dr[p] <= dr[p] + 1'b1;
      end
    end
  end
  // ---------------------------------------------------------------- feeders (staggered reads of the operand buffers)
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
  genvar gi, gj;
  generate
    for (gi = 0; gi < R; gi = gi + 1) begin : g_row
      // partition and local row index of physical row gi
      wire       pp   = mode && (gi >= H);
      wire [RW:0] lrow = pp ? (gi - H) : gi;
      wire [KW+RW+CW+1:0] ka = {1'b0, t[pp]} - {{(KW+CW+1){1'b0}}, lrow};
      wire       av   = (st[pp] == RUN) && !ka[KW+RW+CW+1] && (ka < jk[pp]) && (lrow < jm[pp]);
      assign a_h[gi][0] = bundle(bufA[gi*KMAX + ka[KW-1:0]], ea_max[gi]);
      assign v_h[gi][0] = av;
      assign f_h[gi][0] = (ka == 0);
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
      wire [KW+RW+CW+1:0] kb0 = {1'b0, t[0]} - gj;
      wire [KW+RW+CW+1:0] kb1 = {1'b0, t[1]} - gj;
      wire [18:0] top  = bundle(bufB0[kb0[KW-1:0]*C + gj], eb_max0[gj]);
      wire [18:0] cut  = sh1 ? bundle(bufB0[kb1[KW-1:0]*C + gj], eb_max0[gj]) : bundle(bufB1[kb1[KW-1:0]*C + gj], eb_max1[gj]);
      assign b_v[0][gj] = top;
      assign cut_w[gj] = (PART != 0) ? cut : 19'b0;
    end
  endgenerate
  // ---------------------------------------------------------------- drain: shared converter bank, two streams
  reg rr;
  wire [1:0] want = {st[1] == DRAIN, st[0] == DRAIN};
  wire g = (want == 2'b11) ? rr : want[1];                     // partition granted the converters this cycle
  always @(posedge clk or negedge rst_n) if (!rst_n) rr <= 1'b0; else if (|row_fire) rr <= ~g;
  wire [RW:0] prow = (g ? (H + dr[1]) : dr[0]);                // physical row being drained
  assign out_valid = {want[1] && g, want[0] && !g};
  assign row_fire = out_valid & out_ready;
  assign out_row = g ? dr[1][RW-1:0] : dr[0][RW-1:0];
  assign out_last = g ? (dr[1] + 1'b1 == jm[1]) : (dr[0] + 1'b1 == jm[0]);
  generate
    for (gj = 0; gj < C; gj = gj + 1) begin : g_conv
      reg signed [W-1:0] a_sel; reg [2:0] f_sel; reg [7:0] ea_sel;
      integer r;
      always @* begin
        a_sel = {W{1'b0}}; f_sel = 3'b0; ea_sel = 8'd1;
        for (r = 0; r < R; r = r + 1) if (prow == r) begin a_sel = acc_w[r][gj]; f_sel = flg_w[r][gj]; ea_sel = ea_max[r]; end
      end
      wire [7:0] eb_sel = (g && !sh1) ? eb_max1[gj] : eb_max0[gj];
      wire signed [10:0] ebase = $signed({3'b0, ea_sel}) + $signed({3'b0, eb_sel}) - 11'sd268 - S;
      wire [31:0] y;
      win2f32 #(.W(W)) u_conv (.acc(a_sel), .ebase(ebase), .f_nan(f_sel[2]), .f_pinf(f_sel[1]), .f_ninf(f_sel[0]), .y(y));
      assign out_data[gj*32 +: 32] = (gj < (g ? jn[1] : jn[0])) ? y : 32'b0;
    end
  endgenerate
endmodule
