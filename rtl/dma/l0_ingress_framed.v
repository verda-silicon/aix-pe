// DMA ingress buffer, framed organisations (PE-1.2 candidates B and E; docs/22_pe1_2_ingress_dse.md). EXPERIMENTAL: a candidate, not a selection.
// Same ports, same contract and same stream order as rtl/dma/l0_ingress.v (candidate A).
//
// Organisation: the storage is NF frames of G word slots. A beat is written from slot 0 of a frame: input word k always goes to slot
// k mod G (of the frame at the write pointer, or of the next one). Each frame records how many of its slots hold words (metadata).
//   G = NI      candidate B, fixed-lane FIFO: a beat is one frame; input word k goes to lane k, with no multiplexer on the write data.
//   G = NI / 2  candidate E, limited lane rotation: a beat is one or two frames; a slot takes input word s or s + G (two-way multiplexer).
// The price of the fixed input position:
//   - a beat of fewer than G words leaves the rest of its frame empty: PADDING. The room of the buffer is counted in free frames
//     (free = free frames x G words), so the usable capacity depends on the sizes of the beats; with one-word beats it is QW / G words;
//   - the output presents the words of the oldest NFP = ceil(NO / G) frames only, in order (the rest of the head frame, then the next):
//     words in later frames wait although the reader has lanes free: HEAD-OF-LINE BLOCKING. Nothing is reordered or bypassed.
module l0_ingress_framed #(parameter WB = 8, parameter QW = 16, parameter NI = 4, parameter NO = 4,
                           parameter G = NI,          // word slots of a frame; QW a multiple; NO <= 2 G
                           parameter NF = QW / G, parameter FW = (NF > 1) ? $clog2(NF) : 1, parameter FC = $clog2(NF + 1), parameter GW = $clog2(G + 1),
                           parameter CW = $clog2(QW + 1), parameter IW = $clog2(NI + 1), parameter OW = $clog2(NO + 1)) (
  input  wire clk, input wire rst_n,
  input  wire [IW-1:0] cfg_pw,
  input  wire [IW-1:0] i_count, input wire [NI*WB*8-1:0] i_data, output wire [IW-1:0] i_take, output wire [CW-1:0] free,
  output wire [OW-1:0] o_count, output wire [NO*WB*8-1:0] o_data, input wire [OW-1:0] o_take, output wire [CW-1:0] level
);
  localparam NFP = (NO + G - 1) / G;                 // frames the output can present in a cycle (1 or 2)
  reg [WB*8-1:0] mem [0:NF*G-1];                     // frame f, slot s at f * G + s
  reg [GW-1:0] fc [0:NF-1];                          // metadata: words in each frame
  reg [FW-1:0] wf, rf; reg [FC-1:0] nfr;             // write frame, read frame, frames in use
  reg [GW-1:0] ho;                                   // words of the head frame already taken
  reg [CW-1:0] cnt;                                  // words stored
  assign level = cnt;
  wire [FC-1:0] ff = NF - nfr;
  wire [CW:0] room = ff * G;
  assign free = room[CW-1:0];
  wire [IW-1:0] lim = (i_count < cfg_pw) ? i_count : cfg_pw;
  assign i_take = ({{(CW+1){1'b0}}, lim} < {{(IW){1'b0}}, room}) ? lim : room[IW-1:0];
  wire [1:0] nfw = (i_take == 0) ? 2'd0 : (i_take > G) ? 2'd2 : 2'd1;      // frames this beat fills
  function [FW-1:0] fwrap; input [FW:0] x; begin fwrap = (x >= NF) ? (x - NF) : x[FW-1:0]; end endfunction
  wire [FW-1:0] wf1 = fwrap({1'b0, wf} + 1'b1), rf1 = fwrap({1'b0, rf} + 1'b1);
  // output: the rest of the head frame, then (NFP = 2) the next frame
  wire [GW-1:0] r0 = (nfr != 0) ? (fc[rf] - ho) : {GW{1'b0}};
  wire [GW-1:0] r1 = (NFP > 1 && nfr > 1) ? fc[rf1] : {GW{1'b0}};
  localparam XW = ((GW > OW) ? GW : OW) + 1;         // wide enough for a count of two frames and for a take
  wire [XW-1:0] rs = r0 + r1;
  wire [XW-1:0] oc = (rs < NO) ? rs : NO;
  assign o_count = oc[OW-1:0];
  genvar go;
  generate
    for (go = 0; go < NO; go = go + 1) begin : g_out
      wire in0 = (go < r0);
      wire [GW:0] s0 = ho + go, s1 = go - r0;
      assign o_data[go*WB*8 +: WB*8] = in0 ? mem[rf*G + s0[GW-1:0]] : mem[rf1*G + s1[GW-1:0]];
    end
  endgenerate
  wire [XW-1:0] ot = o_take, r0x = r0;
  wire pop0 = (r0 != 0) && (ot >= r0x);              // the head frame is emptied
  wire pop1 = pop0 && (r1 != 0) && (ot == rs);       // and the next one too
  wire [XW-1:0] hn = pop1 ? {XW{1'b0}} : pop0 ? (ot - r0x) : (ho + ot);
  integer k;
  always @(posedge clk) for (k = 0; k < NI; k = k + 1) if (k < i_take) mem[((k < G) ? wf : wf1)*G + (k % G)] <= i_data[k*WB*8 +: WB*8];
  always @(posedge clk) begin
    if (nfw != 0) fc[wf] <= (i_take > G) ? G[GW-1:0] : i_take[GW-1:0];
    if (nfw == 2'd2) fc[wf1] <= i_take[GW-1:0] - G[GW-1:0];
  end
  always @(posedge clk or negedge rst_n) if (!rst_n) begin wf <= {FW{1'b0}}; rf <= {FW{1'b0}}; nfr <= {FC{1'b0}}; ho <= {GW{1'b0}}; cnt <= {CW{1'b0}}; end
  else begin
    wf <= (nfw == 2'd2) ? fwrap({1'b0, wf1} + 1'b1) : (nfw == 2'd1) ? wf1 : wf;
    rf <= pop1 ? fwrap({1'b0, rf1} + 1'b1) : pop0 ? rf1 : rf;
    nfr <= nfr + nfw - (pop1 ? 2'd2 : pop0 ? 2'd1 : 2'd0);
    ho <= hn[GW-1:0];
    cnt <= cnt + i_take - o_take;
  end
endmodule
