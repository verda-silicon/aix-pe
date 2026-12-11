// BEHAVIOURAL MODEL - NOT HARDWARE. A configurable, deterministic model of the L1 memory and of the link between L1 and a PE, for the
// PE-1.3 experiments (docs/25_bidirectional_dma.md, section "Behavioural L1 model"). Nothing in this file is synthesized, nothing in it says
// anything about an L1 implementation, and no result obtained with it is a property of L1 hardware. One file, instantiated by the C++
// harness and by the SystemVerilog benches alike, so that its decisions cannot differ between them. Every decision is a function of the
// configuration inputs, of explicit generator state and of what the PE did: no simulator random function is used.
//
// Storage: 2^AW bytes, byte addressed, with a backdoor (bd_*).
//
// Read side (L1 -> PE, the source of a DMA transfer into L0):
//   read request (rq_*, ready / valid): byte address, words, valid bytes of the last word (0 = all; the rest of the last word is sent as
//   zero). At most cfg_rmax requests are accepted and not yet sent completely. The words of a request can be sent from cfg_rlat cycles after
//   its acceptance, after the words of the requests before it, in order, without gaps between requests.
//   link (ig_*, count / take, CT1 to CT4): at most cfg_iw words per cycle; an offered word that was not taken stays offered (CT4).
//   Availability: a window (cfg_ion cycles of every cfg_iper; cfg_iper = 0: always) and a seeded throttle (a cycle is unavailable with
//   probability cfg_ithr / 256). Credits (cfg_credit = 1): a word is offered only against a credit; cfg_cred credits at reset; a credit
//   returns cfg_clat cycles after the PE's DMA took the word out of its ingress buffer (`ds_take`).
// Write side (PE -> L1, the destination of a DMA read-out):
//   write request (wq_*, ready / valid): byte address, words, valid bytes of the last word, identifier, epoch. At most cfg_wmax requests
//   are accepted and not yet acknowledged (the outstanding-request limit).
//   link (eg_*, count / take): the model takes at most cfg_ew words per cycle, never more than offered, than the free places of its receive
//   FIFO (cfg_wfifo words: physical FIFO capacity, apart from the outstanding-request limit) or than the accepted requests still expect.
//   Availability: a window (cfg_eon of cfg_eper), a seeded throttle (cfg_ethr / 256) and one long stall (cfg_estall_len cycles from cycle
//   cfg_estall_at).
//   commit: a word is written to the storage cfg_wlat cycles after it was taken, in order, at most cfg_cw words per cycle; of the last word
//   of a request only the valid bytes. The acknowledgment of a request (k_*) is given cfg_klat cycles after its last word was committed.
// Bandwidth: independent (cfg_shared = 0), or one link shared by the two directions (cfg_shared = 1): at most cfg_sw words per cycle in
//   one direction per cycle; the direction alternates and a direction with nothing to send gives its cycle to the other; an ingress offer
//   that was not taken keeps the link (CT4).
// Reset: with cfg_flush = 1 everything in flight is dropped at reset (the contract of docs/15: nothing in flight survives). With
//   cfg_flush = 0 the write side has its own reset domain: words it took keep being committed and acknowledged across a reset of the PE.
//   That is NOT a legal L1 under the contract; it exists to show that the PE does not take an acknowledgment of an earlier epoch.
module l1_model #(parameter WB = 8, parameter NI = 4, parameter NO = 4, parameter AW = 20, parameter RQ = 16, parameter FQ = 256, parameter NCM = 4,
                  parameter IW = $clog2(NI + 1), parameter OW = $clog2(NO + 1), parameter LBW = $clog2(WB + 1), parameter DCW = 3) (
  input  wire clk, input wire rst_n,
  input  wire [7:0] cfg_rlat, input wire [7:0] cfg_wlat, input wire [7:0] cfg_klat, input wire [7:0] cfg_clat,
  input  wire [IW-1:0] cfg_iw, input wire [OW-1:0] cfg_ew, input wire [3:0] cfg_cw, input wire cfg_shared, input wire [3:0] cfg_sw,
  input  wire [7:0] cfg_rmax, input wire [7:0] cfg_wmax, input wire [15:0] cfg_wfifo,
  input  wire cfg_credit, input wire [15:0] cfg_cred,
  input  wire [15:0] cfg_ion, input wire [15:0] cfg_iper, input wire [7:0] cfg_ithr, input wire [31:0] cfg_iseed,
  input  wire [15:0] cfg_eon, input wire [15:0] cfg_eper, input wire [7:0] cfg_ethr, input wire [31:0] cfg_eseed,
  input  wire [31:0] cfg_estall_at, input wire [31:0] cfg_estall_len, input wire cfg_flush,
  input  wire rq_valid, output wire rq_ready, input wire [31:0] rq_addr, input wire [15:0] rq_words, input wire [LBW-1:0] rq_last,
  output reg  [IW-1:0] ig_count, output reg [NI*WB*8-1:0] ig_data, input wire [IW-1:0] ig_take, input wire [DCW-1:0] ds_take,
  input  wire wq_valid, output wire wq_ready, input wire [31:0] wq_addr, input wire [15:0] wq_words, input wire [LBW-1:0] wq_last, input wire [7:0] wq_id, input wire [1:0] wq_epoch,
  input  wire [OW-1:0] eg_count, input wire [NO*WB*8-1:0] eg_data, output reg [OW-1:0] eg_take,
  output wire k_valid, output wire [7:0] k_id, output wire [1:0] k_epoch,
  input  wire bd_we, input wire [31:0] bd_addr, input wire [WB*8-1:0] bd_wdata, output wire [7:0] bd_rdata,      // backdoor: a write stores WB bytes from bd_addr on; a read returns one byte
  // observation: words committed in this cycle (address and valid bytes of each); why the model did not take / offer although it could have
  output reg  [3:0] cm_count, output reg [NCM*32-1:0] cm_addr, output reg [NCM*8-1:0] cm_bytes,
  output wire es_unavail, output wire es_fifo, output wire es_nohdr, output wire is_unavail, output wire is_credit, output wire [15:0] o_wfifo, output wire [7:0] o_wout, output wire [7:0] o_rout
);
  reg [7:0] mem [0:(1<<AW)-1];
  integer ii; initial for (ii = 0; ii < (1 << AW); ii = ii + 1) mem[ii] = 8'h00;
  assign bd_rdata = mem[bd_addr[AW-1:0]];
  reg [31:0] cyc, tick;                              // cycles since the reset was released; cycles since the start of the simulation (never reset)
  initial tick = 32'd0;
  function [31:0] xs; input [31:0] x; reg [31:0] y; begin y = x ^ (x << 13); y = y ^ (y >> 17); xs = y ^ (y << 5); end endfunction
  reg [31:0] ilf, elf;
  wire [31:0] c1 = cyc;
  wire i_win = (cfg_iper == 0 || (c1 % cfg_iper) < cfg_ion) && !(cfg_ithr != 0 && ilf[15:8] < cfg_ithr);
  wire e_win = (cfg_eper == 0 || (c1 % cfg_eper) < cfg_eon) && !(cfg_ethr != 0 && elf[15:8] < cfg_ethr) && !(cfg_estall_len != 0 && c1 >= cfg_estall_at && c1 < cfg_estall_at + cfg_estall_len);
  // ---------------------------------------------------------------- read side
  reg [31:0] ra [0:RQ-1]; reg [15:0] rn [0:RQ-1]; reg [LBW-1:0] rl [0:RQ-1]; reg [31:0] rt [0:RQ-1];
  integer rh, rtl_, rc;                              // head, tail, count of the read requests; words of the head already sent
  integer roff; integer held; integer cred;
  reg [7:0] cq [0:255]; integer cqi;                 // credits on their way back: cq[k] return in k cycles
  assign rq_ready = rst_n && (rc < cfg_rmax) && (rc < RQ);
  assign o_rout = rc[7:0];
  integer w, q, o, n, bb, lim, av, tot, lastb; reg i_have;
  reg [1:0] turn; wire ig_keeps = (held > 0);
  always @* begin
    // the words that can be offered now: those of the requests whose latency has passed, in order
    av = 0; q = rh; o = roff; n = rc;
    for (w = 0; w < NI; w = w + 1) if (n > 0 && tick >= rt[q]) begin
      av = av + 1; o = o + 1;
      if (o == rn[q]) begin o = 0; q = (q + 1) % RQ; n = n - 1; end
    end
    i_have = (av > 0);
  end
  wire eg_wants = (eg_count != 0) && e_win;
  wire ig_slot = !cfg_shared || ig_keeps || (i_have && i_win && (turn[0] == 1'b0 || !eg_wants));
  always @* begin
    lim = cfg_iw; if (cfg_shared && cfg_sw < lim) lim = cfg_sw;
    tot = (i_win && ig_slot) ? ((av < lim) ? av : lim) : 0;
    if (cfg_credit && tot > cred) tot = (cred > 0) ? cred : 0;
    if (tot < held) tot = held;
    if (tot > NI) tot = NI;
    ig_count = rst_n ? tot[IW-1:0] : {IW{1'b0}};
    ig_data = {(NI*WB*8){1'b0}};
    q = rh; o = roff;
    for (w = 0; w < NI; w = w + 1) if (w < tot) begin
      lastb = (o == rn[q] - 1 && rl[q] != 0) ? rl[q] : WB;
      for (bb = 0; bb < WB; bb = bb + 1) ig_data[(w*WB + bb)*8 +: 8] = (bb < lastb) ? mem[(ra[q] + o*WB + bb) & ((1 << AW) - 1)] : 8'h00;
      o = o + 1;
      if (o == rn[q]) begin o = 0; q = (q + 1) % RQ; end
    end
  end
  assign is_unavail = i_have && !(i_win && ig_slot);
  assign is_credit = i_have && i_win && ig_slot && cfg_credit && (cred < ((av < lim) ? av : lim));
  // ---------------------------------------------------------------- write side
  reg [31:0] wa [0:RQ-1]; reg [15:0] wn [0:RQ-1]; reg [LBW-1:0] wl [0:RQ-1]; reg [7:0] wi_ [0:RQ-1]; reg [1:0] we_ [0:RQ-1];
  integer wh, wt, wc;                                // requests that still expect words: head, tail, count; words of the head already taken
  integer woff; integer wout;                        // requests accepted and not acknowledged
  reg [WB*8-1:0] fd [0:FQ-1]; reg [31:0] fa [0:FQ-1]; reg [7:0] fb [0:FQ-1]; reg ff [0:FQ-1]; reg [7:0] fi [0:FQ-1]; reg [1:0] fe [0:FQ-1]; reg [31:0] ft [0:FQ-1];
  integer fh, ftl, fc;                               // receive FIFO: words taken and not committed
  reg [7:0] ki [0:RQ-1]; reg [1:0] ke [0:RQ-1]; reg [31:0] kt [0:RQ-1]; integer kh, ktl, kc;
  assign wq_ready = rst_n && (wout < cfg_wmax) && (wc < RQ) && (kc + wc < RQ);
  assign o_wfifo = fc[15:0]; assign o_wout = wout[7:0];
  integer ex, eq, eo, en, et, room;
  always @* begin
    ex = 0; eq = wh; eo = woff; en = wc;               // words the accepted requests still expect, up to the port
    for (et = 0; et < NO; et = et + 1) if (en > 0) begin ex = ex + 1; eo = eo + 1; if (eo == wn[eq]) begin eo = 0; eq = (eq + 1) % RQ; en = en - 1; end end
    room = cfg_wfifo - fc; if (room > FQ - fc) room = FQ - fc;
    et = eg_count; if (et > cfg_ew) et = cfg_ew; if (cfg_shared && et > cfg_sw) et = cfg_sw;
    if (et > room) et = (room > 0) ? room : 0;
    if (et > ex) et = ex;
    if (!e_win || (cfg_shared && ig_slot && (ig_keeps || i_have && i_win)) || !rst_n) et = 0;
    eg_take = et[OW-1:0];
  end
  assign es_unavail = (eg_count != 0) && (!e_win || (cfg_shared && ig_slot && (ig_keeps || i_have && i_win)));
  assign es_fifo = (eg_count != 0) && e_win && (room <= 0);
  assign es_nohdr = (eg_count != 0) && e_win && (room > 0) && (ex == 0);
  assign k_valid = (kc > 0) && (tick >= kt[kh]) && (cfg_flush ? rst_n : 1'b1);
  assign k_id = ki[kh]; assign k_epoch = ke[kh];
  // The clocked part. Every state variable is read here as it was before the edge and written with a non-blocking assignment, so that a
  // reader in another process (the PE, a bench) never sees a value of the cycle after: the n_* variables are local scratch.
  integer x, y, z, nb, cmn; reg lastw;
  integer n_rh, n_rtl, n_rc, n_roff, n_cred, n_wh, n_wt, n_wc, n_woff, n_wout, n_fh, n_ftl, n_fc, n_kh, n_ktl, n_kc, ci_;
  always @(posedge clk) begin
    tick <= tick + 32'd1;
    if (bd_we) for (z = 0; z < WB; z = z + 1) mem[(bd_addr + z) & ((1 << AW) - 1)] <= bd_wdata[z*8 +: 8];
    cm_count <= 4'd0;
    n_rh = rh; n_rtl = rtl_; n_rc = rc; n_roff = roff; n_cred = cred; n_wh = wh; n_wt = wt; n_wc = wc; n_woff = woff; n_wout = wout; n_fh = fh; n_ftl = ftl; n_fc = fc; n_kh = kh; n_ktl = ktl; n_kc = kc;
    // ---- commits and acknowledgments: also across a reset of the PE when cfg_flush = 0
    if (rst_n || !cfg_flush) begin
      cmn = 0;
      for (x = 0; x < NCM; x = x + 1) if (x < cfg_cw && fc - cmn > 0 && tick >= ft[(fh + cmn) % FQ]) begin
        y = (fh + cmn) % FQ;
        for (z = 0; z < WB; z = z + 1) if (z < fb[y]) mem[(fa[y] + z) & ((1 << AW) - 1)] <= fd[y][z*8 +: 8];
        cm_addr[x*32 +: 32] <= fa[y]; cm_bytes[x*8 +: 8] <= fb[y];
        if (ff[y]) begin ki[n_ktl] <= fi[y]; ke[n_ktl] <= fe[y]; kt[n_ktl] <= tick + {24'd0, cfg_klat}; n_ktl = (n_ktl + 1) % RQ; n_kc = n_kc + 1; end
        cmn = cmn + 1;
      end
      cm_count <= cmn[3:0];
      n_fh = (n_fh + cmn) % FQ; n_fc = n_fc - cmn;
      if (k_valid) begin n_kh = (n_kh + 1) % RQ; n_kc = n_kc - 1; n_wout = n_wout - 1; end
    end
    if (!rst_n) begin
      cyc <= 32'd0; ilf <= cfg_iseed | 32'd1; elf <= cfg_eseed | 32'd1; turn <= 2'd0; held <= 0;
      n_rh = 0; n_rtl = 0; n_rc = 0; n_roff = 0; n_cred = cfg_cred;
      for (x = 0; x < 256; x = x + 1) cq[x] <= 8'd0;
      n_wh = 0; n_wt = 0; n_wc = 0; n_woff = 0;
      if (cfg_flush) begin n_fh = 0; n_ftl = 0; n_fc = 0; n_kh = 0; n_ktl = 0; n_kc = 0; n_wout = 0; end
    end else begin
      cyc <= cyc + 32'd1; ilf <= xs(ilf); elf <= xs(elf); turn <= turn + 2'd1;
      // ---- read side: a new request; the words taken; credits
      if (rq_valid && rq_ready) begin ra[n_rtl] <= rq_addr; rn[n_rtl] <= rq_words; rl[n_rtl] <= rq_last; rt[n_rtl] <= tick + {24'd0, cfg_rlat}; n_rtl = (n_rtl + 1) % RQ; n_rc = n_rc + 1; end
      held <= ig_count - ig_take;
      for (x = 0; x < NI; x = x + 1) if (x < ig_take) begin n_roff = n_roff + 1; if (n_roff == rn[n_rh]) begin n_roff = 0; n_rh = (n_rh + 1) % RQ; n_rc = n_rc - 1; end end
      n_cred = n_cred - ig_take + cq[0];
      ci_ = (cfg_clat == 0) ? 0 : cfg_clat - 1;
      for (x = 0; x < 256; x = x + 1) cq[x] <= ((x < 255) ? cq[x+1] : 8'd0) + ((ds_take != 0 && x == ci_) ? {5'd0, ds_take} : 8'd0);
      // ---- write side: a new request; the words taken go into the receive FIFO with their address
      for (x = 0; x < NO; x = x + 1) if (x < eg_take) begin
        lastw = (n_woff == wn[n_wh] - 1);
        fd[n_ftl] <= eg_data[x*WB*8 +: WB*8]; fa[n_ftl] <= wa[n_wh] + n_woff * WB; fb[n_ftl] <= (lastw && wl[n_wh] != 0) ? {{(8-LBW){1'b0}}, wl[n_wh]} : WB; ff[n_ftl] <= lastw; fi[n_ftl] <= wi_[n_wh]; fe[n_ftl] <= we_[n_wh];
        ft[n_ftl] <= tick + {24'd0, cfg_wlat};
        n_ftl = (n_ftl + 1) % FQ; n_fc = n_fc + 1; n_woff = n_woff + 1;
        if (lastw) begin n_woff = 0; n_wh = (n_wh + 1) % RQ; n_wc = n_wc - 1; end
      end
      if (wq_valid && wq_ready) begin wa[n_wt] <= wq_addr; wn[n_wt] <= wq_words; wl[n_wt] <= wq_last; wi_[n_wt] <= wq_id; we_[n_wt] <= wq_epoch; n_wt = (n_wt + 1) % RQ; n_wc = n_wc + 1; n_wout = n_wout + 1; end
    end
    rh <= n_rh; rtl_ <= n_rtl; rc <= n_rc; roff <= n_roff; cred <= n_cred; wh <= n_wh; wt <= n_wt; wc <= n_wc; woff <= n_woff; wout <= n_wout; fh <= n_fh; ftl <= n_ftl; fc <= n_fc; kh <= n_kh; ktl <= n_ktl; kc <= n_kc;
  end
  initial begin rh = 0; rtl_ = 0; rc = 0; roff = 0; held = 0; cred = 0; wh = 0; wt = 0; wc = 0; woff = 0; wout = 0; fh = 0; ftl = 0; fc = 0; kh = 0; ktl = 0; kc = 0; cyc = 0; ilf = 1; elf = 1; turn = 0; cm_count = 0; cm_addr = 0; cm_bytes = 0; end
endmodule
