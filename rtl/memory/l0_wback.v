// Result writeback into the banked L0 (phase 5.2.4a, docs/54): one write client of rtl/l0/l0_banked.v.
//   Rows of C binary32 results arrive from the result path (rtl/fwd/drain_fwd.v, valid / ready, partition and last
//   flag). The writer holds ONE row in a register, presents its words on NWL = ceil(4 C / WB) write lanes (lane j is
//   word j of the row) and keeps every word valid until its bank has granted it. The words of a row may be granted in
//   different cycles (partial row writes); the row is committed when the last of them is granted, and the next row is
//   taken in that same cycle, so an unobstructed writer moves one row per cycle.
//   Where a tile's rows go is given by a destination descriptor per tile, queued per partition in the order the
//   partition's tiles drain: the word address of row 0, the row stride in words, and the bytes of a row (4 N for
//   binary32 results, 2 N when the result path converts to BF16). Result rows start on a word boundary (a rule of the
//   memory contract), so there is no shifter; the last word of a row is written with a byte mask of MASKG-byte groups.
//   Result space: descriptors and rows count LOGICAL words u. With `cfg_glg` = log2(banks) and `cfg_g0` = 0 the physical
//   word is u. A bank-aware layout keeps the results in a group of 2^cfg_glg consecutive banks starting at cfg_g0 (the
//   banks the operands leave free): physical word = (u >> cfg_glg) * NB + cfg_g0 + (u mod 2^cfg_glg), which is wiring and
//   one small shift (NB is a power of two); a row then has several words in one bank and takes several cycles.
//   `c_valid` pulses in the cycle in which the last word of a tile's last row is granted: the tile's results are in the
//   memory from the next cycle on, and a read granted from the next cycle on returns them. That pulse, not the drain
//   of the last accumulator row, is the tile's architectural completion.
// Nothing is dropped or duplicated: `r_ready` is low while the row register holds ungranted words, and a row without a
// destination descriptor is not taken.
module l0_wback #(parameter C = 8, parameter NB = 4, parameter WB = 8, parameter AWD = 8, parameter MASKG = 1, parameter DQ = 4, parameter SW = 8,
                  parameter NWL = (C*4 + WB - 1) / WB, parameter NBW = $clog2(C*4 + 1), parameter DQW = (DQ > 1) ? $clog2(DQ) : 1,
                  parameter MKW = WB / MASKG) (
  input  wire clk, input wire rst_n,
  input  wire [1:0] cfg_bf16,                 // per partition: the rows carry BF16 in the low half of every element
  input  wire [3:0] cfg_glg, input wire [7:0] cfg_g0,      // the result space: log2 of its banks, its first bank
  input  wire [1:0] t_valid, output wire [1:0] t_ready,
  input  wire [2*AWD-1:0] t_base, input wire [2*SW-1:0] t_stride, input wire [2*NBW-1:0] t_nbytes,
  input  wire r_valid, output wire r_ready, input wire r_part, input wire r_last, input wire [C*32-1:0] r_data,
  output wire [NWL-1:0] w_valid, output wire [NWL*AWD-1:0] w_addr, output wire [NWL*WB*8-1:0] w_data,
  output wire [NWL*MKW-1:0] w_mask, input wire [NWL-1:0] w_grant,
  output wire c_valid, output wire c_part,   // a tile's results are committed
  output wire rc_valid,                      // the row in the register is committed
  output wire busy
);
  // ---------------------------------------------------------------- destination descriptors, per partition
  reg [AWD-1:0] qb [0:2*DQ-1]; reg [SW-1:0] qs [0:2*DQ-1]; reg [NBW-1:0] qn [0:2*DQ-1];
  reg [DQW:0] qc [0:1]; reg [DQW-1:0] qr [0:1], qw [0:1];
  reg [AWD-1:0] run [0:1]; reg [1:0] first;
  assign t_ready = {qc[1] != DQ, qc[0] != DQ};
  wire [AWD-1:0] hb = qb[r_part*DQ + qr[r_part]];
  wire [SW-1:0]  hs = qs[r_part*DQ + qr[r_part]];
  wire [NBW-1:0] hn = qn[r_part*DQ + qr[r_part]];
  // ---------------------------------------------------------------- the row register
  reg v, last, part; reg [NWL-1:0] pend; reg [AWD-1:0] base; reg [NBW-1:0] nby; reg [NWL*WB*8-1:0] dat;
  wire all_done = ((pend & ~w_grant) == {NWL{1'b0}});
  assign r_ready = (qc[r_part] != 0) && (!v || all_done);
  wire take = r_valid && r_ready;
  wire [AWD-1:0] a = first[r_part] ? hb : run[r_part];
  reg [NWL*WB*8-1:0] packed_; reg [NWL-1:0] lanes; integer j;
  always @* begin
    packed_ = {(NWL*WB*8){1'b0}};
    if (cfg_bf16[r_part]) begin for (j = 0; j < C; j = j + 1) packed_[j*16 +: 16] = r_data[j*32 +: 16]; end
    else packed_[C*32-1:0] = r_data;
    for (j = 0; j < NWL; j = j + 1) lanes[j] = (j * WB < hn);
  end
  integer p;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    v <= 1'b0; last <= 1'b0; part <= 1'b0; pend <= {NWL{1'b0}}; base <= {AWD{1'b0}}; nby <= {NBW{1'b0}}; first <= 2'b11;
    for (p = 0; p < 2; p = p + 1) begin qc[p] <= 0; qr[p] <= 0; qw[p] <= 0; run[p] <= {AWD{1'b0}}; end
  end else begin
    for (p = 0; p < 2; p = p + 1) begin
      if (t_valid[p] && t_ready[p]) begin
        qb[p*DQ + qw[p]] <= t_base[p*AWD +: AWD]; qs[p*DQ + qw[p]] <= t_stride[p*SW +: SW]; qn[p*DQ + qw[p]] <= t_nbytes[p*NBW +: NBW];
        qw[p] <= (qw[p] == DQ-1) ? {DQW{1'b0}} : qw[p] + 1'b1;
      end
      if (take && r_last && r_part == p) qr[p] <= (qr[p] == DQ-1) ? {DQW{1'b0}} : qr[p] + 1'b1;
      qc[p] <= qc[p] + ((t_valid[p] && t_ready[p]) ? 1'b1 : 1'b0) - ((take && r_last && r_part == p) ? 1'b1 : 1'b0);
    end
    if (take) begin
      v <= 1'b1; last <= r_last; part <= r_part; pend <= lanes; base <= a; nby <= hn; dat <= packed_;
      run[r_part] <= a + hs; first[r_part] <= r_last;
    end else if (v) begin
      pend <= pend & ~w_grant;
      if (all_done) v <= 1'b0;
    end
  end
  genvar gl, gm;
  generate
    for (gl = 0; gl < NWL; gl = gl + 1) begin : g_lane
      assign w_valid[gl] = v && pend[gl];
      wire [AWD-1:0] u = base + gl;
      assign w_addr[gl*AWD +: AWD] = ((u >> cfg_glg) * NB) + cfg_g0 + (u & ~({AWD{1'b1}} << cfg_glg));
      assign w_data[gl*WB*8 +: WB*8] = dat[gl*WB*8 +: WB*8];
      for (gm = 0; gm < MKW; gm = gm + 1) begin : g_m assign w_mask[gl*MKW + gm] = ((gl*WB + gm*MASKG) < nby); end
    end
  endgenerate
  assign rc_valid = v && all_done;
  assign c_valid = v && last && all_done;
  assign c_part = part;
  assign busy = v;
endmodule
