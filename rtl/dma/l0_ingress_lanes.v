// DMA ingress buffer, lane organisations (PE-1.2 candidates C and D; docs/22_pe1_2_ingress_dse.md). EXPERIMENTAL: a candidate, not a selection.
// Same ports, same contract and same stream order as rtl/dma/l0_ingress.v (candidate A): CT1 to CT3 on the input, the first min(level, NO)
// words presented in order on the output, a word accepted in cycle t presented in t + 1 at the earliest, room computed before the take.
//
// Organisation: NL lanes (banks) of DP words. Word number n of the stream lies in lane n mod NL: words go to the lanes round robin, so
//   - every lane takes at most one word per cycle and gives at most one (NI, NO <= NL): a lane is a one-write one-read store, where
//     candidate A writes NI and reads NO words of one array per cycle;
//   - the stream order is the lane order: nothing is reordered, no head entry is bypassed. A word that is not taken stays the head of
//     its lane and blocks the words behind it in every lane, exactly as in a single FIFO.
//   STYLE = 0  candidate C, banked circular buffer: each lane is a small circular memory with its own write and read index.
//   STYLE = 1  candidate D, per-lane skid buffers: each lane is a shift register of DP entries (DP = 2: one register and one skid);
//              the head of a lane is always entry 0, so there is no read multiplexer inside a lane.
// The words in the lanes differ by at most one, so the room of the buffer is QW - level words whatever the beat sizes were.
module l0_ingress_lanes #(parameter WB = 8, parameter QW = 16, parameter NI = 4, parameter NO = 4, parameter STYLE = 0,
                          parameter NL = 4,          // lanes: a power of two, NI <= NL, NO <= NL, QW a multiple
                          parameter DP = QW / NL, parameter LW = (NL > 1) ? $clog2(NL) : 1, parameter DW = (DP > 1) ? $clog2(DP) : 1, parameter DC = $clog2(DP + 1),
                          parameter CW = $clog2(QW + 1), parameter IW = $clog2(NI + 1), parameter OW = $clog2(NO + 1)) (
  input  wire clk, input wire rst_n,
  input  wire [IW-1:0] cfg_pw,
  input  wire [IW-1:0] i_count, input wire [NI*WB*8-1:0] i_data, output wire [IW-1:0] i_take, output wire [CW-1:0] free,
  output wire [OW-1:0] o_count, output wire [NO*WB*8-1:0] o_data, input wire [OW-1:0] o_take, output wire [CW-1:0] level
`ifdef FORMAL_EXPOSE
  // formal only (formal/pe1_3/ingress_miter.sv): the state, for the queue mapping of the equivalence proof. Observation; nothing reads it back.
  , output wire [LW-1:0] f_rl, output wire [NL*DW-1:0] f_ri, output wire [NL*DP*WB*8-1:0] f_mem
`endif
);
  // PE-1.3: an instance with illegal lane count, port widths, capacity or pointer widths does not elaborate (the same checks: tools/gen_params.py)
  generate if (NL < 1 || (NL & (NL - 1)) != 0 || NI < 1 || NO < 1 || NI > NL || NO > NL || QW < NL || QW % NL != 0 || DP != QW / NL || (1 << LW) < NL || (1 << DW) < DP || (1 << CW) <= QW || (STYLE != 0 && STYLE != 1)) begin : g_illegal
    PE_ILLEGAL_PARAMETERS_l0_ingress_lanes u(); end endgenerate
  reg [CW-1:0] cnt; reg [LW-1:0] wl, rl;             // words stored; the lane of the next word in, of the next word out
  assign level = cnt;
  assign free = QW - cnt;
  wire [IW-1:0] lim = (i_count < cfg_pw) ? i_count : cfg_pw;
  assign i_take = ({{(CW){1'b0}}, lim} < {{(IW){1'b0}}, free}) ? lim : free[IW-1:0];
  assign o_count = (cnt < NO) ? cnt[OW-1:0] : NO;
  reg [WB*8-1:0] mem [0:NL*DP-1];                    // lane l, entry d at l * DP + d
  reg [DW-1:0] wi [0:NL-1], ri [0:NL-1];             // STYLE 0: write and read index of each lane
  reg [DC-1:0] lc [0:NL-1];                          // STYLE 1: words in each lane
  wire [WB*8-1:0] head [0:NL-1];
  genvar gl, go;
  generate
    for (gl = 0; gl < NL; gl = gl + 1) begin : g_lane
      wire [LW-1:0] ki = gl[LW-1:0] - wl, ko = gl[LW-1:0] - rl;        // which input word this lane takes, which output word it gives (round robin from wl / rl)
      wire push = ({{(IW){1'b0}}, ki} < {{(LW){1'b0}}, i_take}), pop = ({{(OW){1'b0}}, ko} < {{(LW){1'b0}}, o_take});
      wire [WB*8-1:0] din = i_data[ki*WB*8 +: WB*8];
      integer d;
      if (STYLE == 0) begin : g_c
        assign head[gl] = mem[gl*DP + ri[gl]];
        always @(posedge clk) if (push) mem[gl*DP + wi[gl]] <= din;
        always @(posedge clk or negedge rst_n) if (!rst_n) begin wi[gl] <= {DW{1'b0}}; ri[gl] <= {DW{1'b0}}; end
        else begin
          if (push) wi[gl] <= (wi[gl] == DP - 1) ? {DW{1'b0}} : wi[gl] + 1'b1;
          if (pop) ri[gl] <= (ri[gl] == DP - 1) ? {DW{1'b0}} : ri[gl] + 1'b1;
        end
      end else begin : g_d
        assign head[gl] = mem[gl*DP];
        wire [DC-1:0] at = lc[gl] - (pop ? 1'b1 : 1'b0);             // where a new word lands after the shift
        always @(posedge clk) for (d = 0; d < DP; d = d + 1) begin
          if (push && at == d) mem[gl*DP + d] <= din;
          else if (pop && d + 1 < DP) mem[gl*DP + d] <= mem[gl*DP + d + 1];
        end
        always @(posedge clk or negedge rst_n) if (!rst_n) lc[gl] <= {DC{1'b0}};
        else lc[gl] <= lc[gl] + (push ? 1'b1 : 1'b0) - (pop ? 1'b1 : 1'b0);
      end
    end
    for (go = 0; go < NO; go = go + 1) begin : g_out
      wire [LW-1:0] lo = rl + go;
      assign o_data[go*WB*8 +: WB*8] = head[lo];
    end
  endgenerate
  always @(posedge clk or negedge rst_n) if (!rst_n) begin wl <= {LW{1'b0}}; rl <= {LW{1'b0}}; cnt <= {CW{1'b0}}; end
  else begin
    if (NL > 1) begin wl <= wl + i_take[LW-1:0]; rl <= rl + o_take[LW-1:0]; end      // modulo NL (a power of two); one lane: the pointers stay 0 (PE-1.3: with NL = 1 the one-bit pointers wrapped wrongly; NL = 1 was never built in PE-1.2)
    cnt <= cnt + i_take - o_take;
  end
`ifdef FORMAL_EXPOSE
  assign f_rl = rl;
  genvar fe, fd_;
  generate
    for (fe = 0; fe < NL; fe = fe + 1) begin : f_x
      assign f_ri[fe*DW +: DW] = (STYLE == 0) ? ri[fe] : {DW{1'b0}};
      for (fd_ = 0; fd_ < DP; fd_ = fd_ + 1) begin : f_m assign f_mem[(fe*DP + fd_)*WB*8 +: WB*8] = mem[fe*DP + fd_]; end
    end
  endgenerate
`endif
`ifdef FORMAL_LANES
  // Structural invariants of the control state, for an INDUCTIVE proof (formal/contracts.py, check ingress_lanes_invariants_*): they hold in
  // every reachable state, not only within a bound. Environment: the reader takes no more than is presented; the offer and the configured width are at most the port width.
  //   the level never exceeds the slots; the lane pointers differ by the level; lane number k after the read lane holds ceil((level - k) / NL)
  //   words, so the lanes differ by at most one word and none overflows or underflows.
  // They do not state the order of the DATA: that is the bounded check of formal/contracts/ingress_contract.sv.
  reg f_init = 1'b1;
  always @(posedge clk) f_init <= 1'b0;
  always @(*) if (f_init) assume (!rst_n); else assume (rst_n);
  always @(*) assume (o_take <= o_count && i_count <= NI && cfg_pw <= NI);
  wire [LW-1:0] f_d = wl - rl;
  genvar fl;
  generate
    for (fl = 0; fl < NL; fl = fl + 1) begin : f_lane
      wire [LW-1:0] f_k = fl[LW-1:0] - rl;
      wire [CW:0] f_fill = ({1'b0, cnt} + NL - 1 - {{(CW+1-LW){1'b0}}, f_k}) / NL;      // ceil((cnt - k) / NL), 0 when cnt <= k
      if (STYLE == 0) begin : f_c
        wire [DW:0] f_diff = (wi[fl] >= ri[fl]) ? (wi[fl] - ri[fl]) : (DP + wi[fl] - ri[fl]);
        always @(*) if (!f_init) begin
          assert (wi[fl] < DP && ri[fl] < DP);
          assert (f_fill <= DP);
          assert (f_diff == ((f_fill == DP) ? 0 : f_fill));
        end
      end else begin : f_d
        always @(*) if (!f_init) assert (lc[fl] == f_fill[DC-1:0] && f_fill <= DP);
      end
    end
  endgenerate
  always @(*) if (!f_init) begin
    assert (cnt <= QW);
    assert (f_d == cnt[LW-1:0]);
    assert (i_take <= NI && {1'b0, cnt} + i_take <= QW);      // never accepts beyond its room
    assert (o_count <= NO && o_count <= cnt);
  end
`endif
endmodule
