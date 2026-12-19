// PE-2 Stage 4.2 (docs/283, M-2 output-data correspondence): observer of the product machine formal/pe2_s4/pm2_top.sv (u0 = ENG-R, u1 = ENG-P with its product inputs at zero
// and the established lifecycle list assumed), inserted by tools/pe2_s42_formal.py into the flattened model, in which u1 READS u0's copies of the memories that both engines
// fill identically (ea_max, rra, rrb, bufA, bufB0, bufB1: G-mem holds by construction; see the runner) and u1's two reference write ports are removed and compared here.
//   S42 M2-L1 (define absent: model s42_m2s)  ASSERTED: every control, status, refinement and output register / net of the two engines equal (the groups of pm_obs.sv); the two
//            reference write ports equal; the operand bundles and enables entering the cell array equal (a_h[i][0], v_h[i][0], f_h[i][0] of every row, b_v[0][j] and the cut-row
//            bundle cut_w[j] of every column, en). The block maxima of B (registers) equal in every cycle (from equal arbitrary values at cycle 0).
//   S42_PM2D M2-L3 (model s42_m2d)            the M2-L1 relation ASSUMED (established by s42_m2s at the same size); ASSERTED at a symbolic slot s, physical row r and column c: the
//            snapshot refinement mapping (a slot without references: ENG-R's snapshot = ENG-P's; a live reference-using slot: ENG-R's snapshot = the references ENG-P
//            reads), and for an offered row of slot s at row r the converter scale of column c equal in the two engines.
// It drives nothing but the addresses of the memory reads the runner inserts for it. Verification harness: no functional RTL.
module pm2s_obs #(parameter NO = 1, parameter NS = 1, parameter NA = 1, parameter NR = 1, parameter NC = 1, parameter NL = 1, parameter NX = 1, parameter ND = 1, parameter NZ = 1,
                  parameter NW = 1, parameter NI = 1, parameter R = 4, parameter C = 4, parameter RW = 3, parameter CW = 3) (
  input wire clk, input wire rst_n,
  input wire [NO-1:0] ao, input wire [NO-1:0] bo, input wire [NS-1:0] as, input wire [NS-1:0] bs, input wire [NA-1:0] aa, input wire [NA-1:0] ba,
  input wire [NR-1:0] ar, input wire [NR-1:0] br, input wire [NC-1:0] ac, input wire [NC-1:0] bc, input wire [NL-1:0] al, input wire [NL-1:0] bl,
  input wire [NX-1:0] ax, input wire [NX-1:0] bx, input wire [ND-1:0] ad, input wire [ND-1:0] bd, input wire [NZ-1:0] z,
  input wire [NW-1:0] aw, input wire [NW-1:0] bw,                  // the reference write ports {EN, ADDR, DATA} of rra and rrb: u0's, and u1's (removed from the model)
  input wire [NI-1:0] ai, input wire [NI-1:0] bi,                  // the cell-array inputs
  input wire d0, input wire d1, input wire md,
  // M2-L3 (S42_PM2D)
  input wire [3:0] sv, input wire [3:0] su, input wire [3:0] sq, input wire [1:0] ov, input wire [1:0] slot_g, input wire [RW:0] prow,
  input wire [C*11-1:0] eb_r, input wire [C*11-1:0] eb_p,
  input wire [7:0] sea_r, input wire [7:0] sea_p, input wire [7:0] seb_r, input wire [7:0] seb_p, input wire [7:0] rra_v, input wire [7:0] rrb_v,
  output wire [31:0] a_sea, output wire [31:0] a_seb, output wire [31:0] a_rra, output wire [31:0] a_rrb
);
  localparam H = R / 2;
  reg init = 1'b1; always @(posedge clk) init <= 1'b0;
  (* anyconst *) reg [1:0] s; (* anyconst *) reg [RW:0] r; (* anyconst *) reg [CW:0] c;
  assign a_sea = s * R + r; assign a_seb = s * C + c;
  assign a_rra = (s[1] == 1'b0) ? r : R + r - H; assign a_rrb = (s[1] == 1'b0) ? c : C + c;
  wire [10:0] ebr = eb_r[c*11 +: 11], ebp = eb_p[c*11 +: 11];
  wire [7:0] ref_a = (s[1] == 1'b0) ? rra_v : ((r >= H) ? rra_v : 8'd1);
`ifdef S42_PM2D
`define S42_G assume
`else
`define S42_G assert
`endif
  always @(posedge clk) begin
    if (init) a_init_data: assume (ad == bd);                     // the two engines start from the same arbitrary B block maxima (cycle 0 only)
    e_data: `S42_G (ad == bd);
    if (rst_n) begin
      e_out:    `S42_G (ao == bo);
      e_scalar: `S42_G (as == bs);
      e_job:    `S42_G (aa == ba);
      e_row:    `S42_G (ar == br);
      e_col:    `S42_G (ac == bc);
      e_cell:   `S42_G (al == bl);
      e_ref:    `S42_G (ax == bx);
      e_tied:   `S42_G (z == {NZ{1'b0}});
      e_wport:  `S42_G (aw == bw);
      e_cin:    `S42_G (ai == bi);
    end
`ifdef S42_PM2D
    a_r: assume (r < R); a_c: assume (c < C);
    if (rst_n) begin
      l3_plain: assert (!(sv[s] && !su[s]) || (sea_r == sea_p && seb_r == seb_p));
      l3_ref:   assert (!(sv[s] && su[s] && !sq[s]) || (sea_r == ref_a && seb_r == rrb_v));
      l3_scale: assert (!(ov != 2'b00 && slot_g == s && prow == r) || ebr == ebp);
      c_l3:     cover (ov != 2'b00 && slot_g == s && prow == r && su[s]);
`ifdef S42_CANARY
      p_canary: assert (!(sv[s] && su[s] && !sq[s]) || sea_r == sea_p);            // deliberately false: ENG-P does not take a snapshot for reference-using work
`endif
    end
`else
`ifdef S42_CANARY
    if (rst_n) p_canary: assert (!d0);                             // deliberately false: a job completes
`endif
    if (rst_n) c_done: cover (d0);
    if (rst_n) c_split: cover (md && d1);
`endif
  end
endmodule
