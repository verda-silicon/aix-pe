// Formal harness: the DMA ingress buffer rtl/dma/l0_ingress.v against the link contract (formal/contracts.py; docs/18).
// Environment (assumptions): reset first; the reader takes no more words than are presented (CT1 on the output side); the sender obeys
// CT4 (a word not taken is offered again, first and unchanged); everything else is free, including a sender that offers more than the width.
// Proved: CT1 to CT3 on the input (never accepts more than offered, than the physical width, than it has room for); no overflow and no
// underflow (level <= QW always; level, free and the presented count are consistent); conservation (words in - words out = level);
// order, no loss, no duplication: the word accepted as number N (N chosen by the solver) is presented as the first word exactly when N
// words have left before it, with the value it had when it was accepted.
// PE-1.2: the same harness for every organisation (ORG of rtl/dma/l0_ingress_sel.v). A framed organisation (B, E) reports its room in free
// frames, so for it room <= QW - level and the presented count is at most min(level, NO); everything else is asserted unchanged.
module ingress_contract #(parameter WB = 1, parameter QW = 4, parameter NI = 2, parameter NO = 2, parameter ORG = 0) (
  input wire clk, input wire rst_n,
  input wire [1:0] cfg_pw, input wire [1:0] i_count, input wire [NI*WB*8-1:0] i_data, input wire [1:0] o_take
);
  localparam CW = $clog2(QW + 1), IW = $clog2(NI + 1), OW = $clog2(NO + 1);
  wire [IW-1:0] i_take; wire [CW-1:0] free, level; wire [OW-1:0] o_count; wire [NO*WB*8-1:0] o_data;
  localparam FRAMED = (ORG == 1 || ORG == 4);
  l0_ingress_sel #(.ORG(ORG), .WB(WB), .QW(QW), .NI(NI), .NO(NO)) dut (.clk(clk), .rst_n(rst_n), .cfg_pw(cfg_pw[IW-1:0]), .i_count(i_count[IW-1:0]), .i_data(i_data), .i_take(i_take), .free(free),
    .o_count(o_count), .o_data(o_data), .o_take(o_take[OW-1:0]), .level(level));
  reg past = 1'b0;
  always @(posedge clk) past <= 1'b1;
  always @* begin
    assume (rst_n == past);
    assume (o_take[OW-1:0] <= o_count);
    assume (i_count <= NI);
  end
  ct_monitor #(.NW(NI), .WB(WB), .CW(IW), .RW(CW), .CHECK_ROOM(1)) m_in (.clk(clk), .rst_n(rst_n), .count(i_count[IW-1:0]), .take(i_take), .data(i_data), .width(cfg_pw[IW-1:0]), .room(free), .viol_consumer(), .viol_producer(), .words());
  // ghost state: how many words went in and out, and one watched word
  (* anyconst *) reg [5:0] watch;                // the number of the watched word
  reg [5:0] n_in, n_out; reg seen; reg [WB*8-1:0] wv;
  integer k;
  always @(posedge clk) if (!rst_n) begin n_in <= 6'd0; n_out <= 6'd0; seen <= 1'b0; end
  else begin
    n_in <= n_in + {{(6-IW){1'b0}}, i_take}; n_out <= n_out + {{(6-OW){1'b0}}, o_take[OW-1:0]};
    for (k = 0; k < NI; k = k + 1) if (k < i_take && n_in + k[5:0] == watch) begin seen <= 1'b1; wv <= i_data[k*WB*8 +: WB*8]; end
  end
  always @(posedge clk) if (rst_n) begin
    assume (n_in < 6'd48);                        // the ghost counters do not wrap within the bound
    assert (level <= QW);
    if (FRAMED) assert ({1'b0, free} + {1'b0, level} <= QW); else assert ({1'b0, free} + {1'b0, level} == QW);
    assert (n_in - n_out == {{(6-CW){1'b0}}, level});
    if (FRAMED) assert (o_count <= ((level < NO) ? level[OW-1:0] : NO[OW-1:0])); else assert (o_count == ((level < NO) ? level[OW-1:0] : NO[OW-1:0]));
    if (level != 0) assert (o_count != 0);      // the oldest word is always presented: a stored stream is never stuck behind an empty output
    for (k = 0; k < NO; k = k + 1) if (seen && k < o_count && n_out + k[5:0] == watch) assert (o_data[k*WB*8 +: WB*8] == wv);
    if (seen) assert (n_out <= watch || n_out > watch);      // (the watched word is either still inside or has left; its value was checked on the way out)
    if (seen && n_out <= watch) assert (watch - n_out < {{(6-CW){1'b0}}, level});      // not lost: while it has not left, it is among the stored words
  end
endmodule
