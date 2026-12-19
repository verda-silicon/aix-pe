// PE-2 Stage 4.4 (docs/290 section 2, docs/291; plan docs/287 section 2): observer of the M-2 product machine formal/pe2_s4/pm2_top.sv (u0 = ENG-R, u1 = ENG-P with its
// product inputs at zero and the established lifecycle list assumed), inserted by tools/pe2_s44_m2.py into the flattened model in which u1 READS u0's copies of the memories both
// engines fill identically (ea_max, rra, rrb, bufA, bufB0, bufB1; the Stage 4.2 construction of tools/pe2_s42_formal.py) and u1's reference write ports are removed and compared.
//   L1a (every mode, ASSUMED, named a_*): the relation ESTABLISHED by e2_pm2m_base_4x4k4 + e2_pm2m_ind_4x4k4__r2 (Stage 4.1, formal/pe2_s4/pm_obs.sv on the same machine with
//       ea_max / rra / rrb compared instead of shared): data reaching the launch comparison (every cycle), outputs, scalar control, job registers, row chain, column chain, cell
//       valid / first, refinement registers, ENG-P's product registers held at zero (outside reset). The vectors are those of pm_obs.sv's groups (same classification).
//   M2_L1B (model m2l1b): ASSERTED the reference write ports equal (e_wport) and the operand bundles and enables entering the cell array equal (e_cin).
//   M2_L3  (model m2l3):  L1b ASSUMED (named b_*); ASSERTED at a symbolic slot s, physical row r, column c: the snapshot refinement mapping and the converter scale of an offered row.
//   M2_O   (model m2o):   L1b ASSUMED; ASSERTED for an offered row: the converter row selection identical (prow, slot_g of the two engines).
// It drives nothing but the addresses of the memory reads the runner inserts for it. Verification harness: no functional RTL.
module m2_obs #(parameter NO = 1, parameter NS = 1, parameter NA = 1, parameter NR = 1, parameter NC = 1, parameter NL = 1, parameter NX = 1, parameter ND = 1, parameter NZ = 1,
                parameter NW = 1, parameter NI = 1, parameter R = 4, parameter C = 4, parameter RW = 3, parameter CW = 3) (
  input wire clk, input wire rst_n,
  input wire [NO-1:0] ao, input wire [NO-1:0] bo, input wire [NS-1:0] as, input wire [NS-1:0] bs, input wire [NA-1:0] aa, input wire [NA-1:0] ba,
  input wire [NR-1:0] ar, input wire [NR-1:0] br, input wire [NC-1:0] ac, input wire [NC-1:0] bc, input wire [NL-1:0] al, input wire [NL-1:0] bl,
  input wire [NX-1:0] ax, input wire [NX-1:0] bx, input wire [ND-1:0] ad, input wire [ND-1:0] bd, input wire [NZ-1:0] z,
  input wire [NW-1:0] aw, input wire [NW-1:0] bw,                  // the reference write ports {EN, ADDR, DATA} of rra and rrb: u0's, and u1's (removed from the model)
  input wire [NI-1:0] ai, input wire [NI-1:0] bi,                  // the cell-array inputs
  input wire d0, input wire d1, input wire md,
  input wire [3:0] sv, input wire [3:0] su, input wire [3:0] sq, input wire [1:0] ov, input wire [1:0] slot_g, input wire [RW:0] prow,
  input wire [1:0] slot_gp, input wire [RW:0] prowp,                // ENG-P's row selection (M2_O)
  input wire [C*11-1:0] eb_r, input wire [C*11-1:0] eb_p,
  input wire [7:0] sea_r, input wire [7:0] sea_p, input wire [7:0] seb_r, input wire [7:0] seb_p, input wire [7:0] rra_v, input wire [7:0] rrb_v,
  output wire [31:0] a_sea, output wire [31:0] a_seb, output wire [31:0] a_rra, output wire [31:0] a_rrb
);
  localparam H = R / 2;
  (* anyconst *) reg [1:0] s; (* anyconst *) reg [RW:0] r; (* anyconst *) reg [CW:0] c;
  assign a_sea = s * R + r; assign a_seb = s * C + c;
  assign a_rra = (s[1] == 1'b0) ? r : R + r - H; assign a_rrb = (s[1] == 1'b0) ? c : C + c;
  wire [10:0] ebr = eb_r[c*11 +: 11], ebp = eb_p[c*11 +: 11];
  wire [7:0] ref_a = (s[1] == 1'b0) ? rra_v : ((r >= H) ? rra_v : 8'd1);
  always @(posedge clk) begin
    // L1a: established (e2_pm2m, 4 x 4), assumed
    a_data: assume (ad == bd);
    if (rst_n) begin
      a_out:    assume (ao == bo);
      a_scalar: assume (as == bs);
      a_job:    assume (aa == ba);
      a_row:    assume (ar == br);
      a_col:    assume (ac == bc);
      a_cell:   assume (al == bl);
      a_ref:    assume (ax == bx);
      a_tied:   assume (z == {NZ{1'b0}});
    end
`ifdef M2_L1B
    if (rst_n) begin
      e_wport: assert (aw == bw);
      e_cin:   assert (ai == bi);
      c_done:  cover (d0);                                         // the assumptions admit a completed job and SPLIT service (vacuity of L1a)
      c_split: cover (md && d1);
    end
`else
    if (rst_n) begin
      b_wport: assume (aw == bw);                                  // L1b, established by s44_m2_l1b_* at the size
      b_cin:   assume (ai == bi);
    end
`endif
`ifdef M2_L3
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
`endif
`ifdef M2_O
    if (rst_n) begin
      o_sel:  assert (ov == 2'b00 || (prow == prowp && slot_g == slot_gp));   // the converter of both engines reads the same physical row of the same slot
      c_o:    cover (ov[1] && md);
`ifdef S42_CANARY
      p_canary: assert (ov == 2'b00 || prow == {RW+1{1'b0}});                 // deliberately false: some offered row is not physical row 0
`endif
    end
`endif
  end
endmodule
