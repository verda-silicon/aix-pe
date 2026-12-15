// PE-1.5a, FA10 (acceptance criterion AC-49): the address map of the L1 as implemented in rtl/l1/l1_xbar.v. FORMAL ONLY.
// DOMAIN. The map is WORD-addressed: a lane request carries a word address w of AW = log2(NB * DEPTH) bits. (The byte address of a request is turned into
// a word address in rtl/l1/l1_guard.v and the channels by a shift of log2(WB); the guard refuses a byte address that is not a multiple of the word and
// a run that is not inside the capacity. That conversion is not the subject here.) Because NB and DEPTH are powers of two (anything else is refused at
// elaboration), every AW-bit value is a word address inside the capacity.
// One read lane and one write lane, both free in every cycle. The banks are the stand-in formal/pe1_5a/l1_bank_addr_stub.sv, which reports how it was
// addressed. The harness computes bank and row with / and %, NOT with the bit slices of the RTL.
//   M1  arithmetic lemma: for two word addresses w1 != w2, (w1 mod NB, w1 div NB) != (w2 mod NB, w2 div NB); the row is < DEPTH, the bank < NB; and
//       (w div NB) * NB + (w mod NB) = w  (the map is injective and in range)
//   M2  write decode of the RTL: a granted write of word address w raises the write enable of bank (w mod NB) and of no other bank, and that bank is
//       written at row (w div NB) (the stand-in compares its row address with the row the harness put into the data)
//   M3  read decode of the RTL: a granted read of w raises the read enable of bank (w mod NB) only; RLAT cycles later the lane's response is the report
//       {1, row} of a bank that WAS read at row (w div NB): the row is right and the response is taken from the bank that was read
//   M2 and M3 say that the RTL's decode IS the map of M1, so the RTL's decode is injective and in range for the parameter values of the check.
// Nothing is claimed for a blocked or XOR map (they do not exist: scope amendment SA-3) or for a bank count or depth that is not a power of two.
module amap_fv #(parameter NB = 2, parameter DEPTH = 2, parameter WB = 2, parameter TP = 0, parameter RLAT = 2, parameter TGW = 2) (input wire clk);
  localparam AW = (NB * DEPTH > 1) ? $clog2(NB * DEPTH) : 1, DW = (DEPTH > 1) ? $clog2(DEPTH) : 1;
  (* anyseq *) reg rq_valid; (* anyseq *) reg [AW-1:0] rq_addr; (* anyseq *) reg [TGW-1:0] rq_tag;
  (* anyseq *) reg wr_valid; (* anyseq *) reg [AW-1:0] wr_addr; (* anyseq *) reg [3:0] cfg_pri; (* anyseq *) reg rst_any;
  (* anyconst *) reg [AW-1:0] w1; (* anyconst *) reg [AW-1:0] w2;
  reg f_init = 1'b1; always @(posedge clk) f_init <= 1'b0;
  wire rst_n = !f_init && !rst_any;
  wire rq_grant, rs_valid, wr_grant; wire [TGW-1:0] rs_tag; wire [WB*8-1:0] rs_data; wire [NB-1:0] b_rd, b_wr; wire [NB*2-1:0] b_req, b_gnt;
  // the harness's own arithmetic
  wire [31:0] r_bank = rq_addr % NB, r_row = rq_addr / NB, w_bank = wr_addr % NB, w_row = wr_addr / NB;
  wire [WB*8-1:0] wr_data = w_row[WB*8-1:0];
  l1_xbar #(.NB(NB), .WB(WB), .DEPTH(DEPTH), .MASKG(1), .TP(TP), .RLAT(RLAT), .NP(1), .NLR(1), .NLW(1), .TGW(TGW), .POL(1), .BND(4)) dut (.clk(clk), .rst_n(rst_n),
    .rq_valid(rq_valid), .rq_addr(rq_addr), .rq_tag(rq_tag), .rq_grant(rq_grant), .rs_valid(rs_valid), .rs_tag(rs_tag), .rs_data(rs_data),
    .wr_valid(wr_valid), .wr_addr(wr_addr), .wr_data(wr_data), .wr_mask({WB{1'b1}}), .wr_first(1'b0), .wr_grant(wr_grant), .cfg_pri(cfg_pri),
    .b_rd(b_rd), .b_wr(b_wr), .b_req(b_req), .b_gnt(b_gnt));
  // ---- M1
  always @* begin
    assert ((w1 / NB) < DEPTH && (w1 % NB) < NB);
    assert ((w1 / NB) * NB + (w1 % NB) == w1);
    if (w1 != w2) assert ((w1 % NB) != (w2 % NB) || (w1 / NB) != (w2 / NB));
  end
  // ---- M2, M3
  reg [RLAT-1:0] gv; reg [RLAT*32-1:0] gr; reg [RLAT*TGW-1:0] gt; integer i;
  initial gv = 0;
  always @(posedge clk) begin
    gv <= !rst_n ? {RLAT{1'b0}} : (RLAT == 1) ? rq_grant : {gv[RLAT-2:0], rq_grant};
    gr <= (RLAT == 1) ? r_row : {gr[(RLAT-1)*32-1:0], r_row}; gt <= (RLAT == 1) ? rq_tag : {gt[(RLAT-1)*TGW-1:0], rq_tag};
  end
  reg past; initial past = 1'b0; always @(posedge clk) past <= rst_n;
  always @* if (rst_n) begin
    if (wr_grant) assert (wr_valid && b_wr == ({{(NB-1){1'b0}}, 1'b1} << w_bank)); else assert (b_wr == {NB{1'b0}});
    if (rq_grant) assert (rq_valid && b_rd == ({{(NB-1){1'b0}}, 1'b1} << r_bank)); else assert (b_rd == {NB{1'b0}});
    if (past) begin
      assert (rs_valid == gv[RLAT-1]);
      if (gv[RLAT-1]) begin assert (rs_tag == gt[(RLAT-1)*TGW +: TGW]); assert (rs_data == {{(WB*8-DW-1){1'b0}}, 1'b1, gr[(RLAT-1)*32 +: DW]}); end
    end
    cover (wr_grant && w_bank == NB - 1 && w_row == DEPTH - 1);
    cover (past && rs_valid && rs_data[DW-1:0] == DEPTH - 1);
  end
  always @* if (!rst_n) begin assume (!rq_valid); assume (!wr_valid); end
endmodule
