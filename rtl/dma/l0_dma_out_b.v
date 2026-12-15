// DMA read-out engine of the banked L0, VARIANT B: descriptor authorization at the L1 request (PE-1.5d, docs/60 section 7, docs/66). EXPERIMENTAL.
// A copy of rtl/dma/l0_dma_out.v (PE-1.3, unchanged and still the default engine) with ONE change: the L1 write request of a descriptor is no longer
// presented when its reads start, it runs AHEAD of them.
//
//   request stage   the oldest queued descriptor presents its L1 write request with its token (h_*, `h_tok`), straight from the queue. When the L1
//                   accepts it the descriptor is AUTHORIZED (clause DA-1) and moves to a one-descriptor slot. When the L1 refuses it (`h_ref` with
//                   h_valid && h_ready) it is dropped here: it has read nothing, reserved nothing, released nothing and has no place in the table
//                   of started descriptors; `x_valid` / `x_id` report it when the refusal was for ownership (`h_den`): the guard ends it DENIED.
//   read stage      takes the authorized descriptor when the one before it has issued its last read, as before. Everything from there on is the
//                   original engine: the reads, the reservation of the response store, the source release at the last grant (`sr_valid`, which is
//                   therefore after authorization and still independent of the destination's completion), the egress stream, the completion.
//   BYP = 1         a descriptor whose request is accepted while the read stage is free starts its reads in that same cycle (as the original
//                   engine does); BYP = 0 (default): it starts in the cycle after, from the slot, and the L1's answer does not reach the read stage
//                   combinationally. The difference is one cycle for a descriptor that finds the engine idle and none in a busy pipeline.
// So nothing of a descriptor has an effect before its request is accepted (DA-2), and the request of descriptor n + 1 is presented while descriptor
// n is read. Below: the original text; the changed places are marked "variant B".
//
// DMA read-out engine of the banked L0 (PE-1.3, docs/25_bidirectional_dma.md). EXPERIMENTAL: two candidate issue organisations, none selected.
// A read client of the L0 interconnect that moves runs of L0 words to L1 in the order of their descriptors.
//
//   descriptor (t_*)   a run of `t_words` LOGICAL words of a bank region (first word, 2^glg consecutive banks from bank g0: the mapping of
//                      rtl/dma/l0_dma.v), the number of valid bytes of the last word (`t_last`, 0 = all), the L1 byte address of the
//                      destination and an identifier. A descriptor with no words, an illegal region, a run that leaves L0 or more valid bytes
//                      than a word has is REFUSED in the cycle it is accepted (`t_err` with `t_valid && t_ready`): it is not queued, moves
//                      nothing and gives no completion. DQ descriptors can be queued; they are executed in order, one at a time.
//   L1 write request   (h_*, ready / valid) one per descriptor when it starts: address, words, valid bytes of the last word, identifier and
//                      the epoch `cfg_epoch`. The words of the descriptors follow on the egress stream in the same order, without gaps.
//   read lanes         NLO lanes to the interconnect (request / grant; the word comes back on the lane some cycles after the grant with its
//                      tag). A word is requested only after a slot of the response store was RESERVED for it: stored + reserved <= capacity
//                      at all times, so a response always has a place and the memory is never backpressured.
//     ISS = 0 ordered issue: stream word n uses lane n mod NLO and the lane's own circular store of ORW / NLO words. A lane's responses
//             return in the order of its grants (all banks have one latency); lanes are independent, and the store is read round robin,
//             which is the stream order. No tags.
//     ISS = 1 tagged issue: a word takes any free lane; its tag is the slot of a reorder buffer of ORW words reserved for it in stream
//             order; a response is written to the slot its tag names; the buffer is drained from its head while the head slots are valid.
//     A response nobody is waiting for (ISS 0: the lane has nothing in flight; ISS 1: the slot is not in flight) is dropped (`o_drop`).
//     After a reset nothing is in flight, so a response that survived the reset somewhere is not taken.
//   egress stream      (e_*, count / take, CT1 to CT4 as on the ingress link) up to NO words per cycle in stream order. EGQ > 0 puts
//                      candidate C of PE-1.2 (rtl/dma/l0_ingress_lanes.v, unchanged) between the response store and the link as an ordered
//                      egress FIFO of EGQ words; EGQ = 0 presents the head of the response store directly.
//   commit             (k_*) the destination acknowledges a descriptor when its last word is committed. The engine completes a descriptor
//                      (`d_valid`, `d_id`) in the cycle in which the acknowledgment arrives, and only if it names the oldest descriptor
//                      that is not complete, carries the current epoch and all words of that descriptor have left on the egress stream;
//                      any other acknowledgment is ignored (`o_kerr`). Completions are in descriptor order. At most CQ descriptors are
//                      started and not complete.
//   source released    (`sr_valid`, `sr_id`) the last read of a descriptor was granted: from the next cycle on its L0 region may be
//                      written again. This is NOT completion and releases nothing that waits for the data at the destination.
// The engine does not know what a region holds: that a region is not written while it is read out is the schedule's obligation (MO1, MO5).
module l0_dma_out_b #(parameter NB = 4, parameter WB = 8, parameter DEPTH = 64, parameter AWD = 8, parameter NLO = 4, parameter ISS = 0, parameter ORW = 16,
                    parameter EGQ = 0, parameter NO = 4, parameter TGW = 4, parameter DQ = 2, parameter CQ = 4, parameter LW = 16,
                    parameter L1AW = 32, parameter IDW = 8, parameter EPW = 2,
                    parameter TKW = 1, parameter BYP = 0,                  // variant B: token width; start in the cycle of the acceptance
                    parameter ASEL = 1,                                    // lane address: 1 selected among the precomputed addresses of the next NLO words; 0 computed after the selection (as rtl/dma/l0_dma.v does). The same function; docs/19
                    parameter LBW = $clog2(WB + 1), parameter OW = $clog2(NO + 1), parameter SCW = $clog2(ORW + 1),
                    parameter DP = (ISS == 0) ? ORW / NLO : ORW,               // ISS 0: words per lane store
                    parameter LNW = (NLO > 1) ? $clog2(NLO) : 1, parameter DPW = (DP > 1) ? $clog2(DP) : 1, parameter DPC = $clog2(DP + 1),
                    parameter RXW = (ORW > 1) ? $clog2(ORW) : 1, parameter NBL = (NB > 1) ? $clog2(NB) : 0,
                    parameter DQW = (DQ > 1) ? $clog2(DQ) : 1, parameter CQW = (CQ > 1) ? $clog2(CQ) : 1, parameter SW = LW + 4) (
  input  wire clk, input wire rst_n,
  input  wire [EPW-1:0] cfg_epoch,
  input  wire t_valid, output wire t_ready, output wire t_err,
  input  wire [AWD-1:0] t_base, input wire [LW-1:0] t_words, input wire [LBW-1:0] t_last, input wire [3:0] t_glg, input wire [7:0] t_g0,
  input  wire [L1AW-1:0] t_l1, input wire [IDW-1:0] t_id, input wire [TKW-1:0] t_tok,
  output wire [NLO-1:0] rq_valid, output wire [NLO*AWD-1:0] rq_addr, output wire [NLO*TGW-1:0] rq_tag, input wire [NLO-1:0] rq_grant,
  input  wire [NLO-1:0] rs_valid, input wire [NLO*TGW-1:0] rs_tag, input wire [NLO*WB*8-1:0] rs_data,
  output wire h_valid, input wire h_ready, output wire [L1AW-1:0] h_addr, output wire [LW-1:0] h_words, output wire [LBW-1:0] h_last,
  output wire [IDW-1:0] h_id, output wire [EPW-1:0] h_epoch,
  output wire [TKW-1:0] h_tok, input wire h_ref, input wire h_den, output wire x_valid, output wire [IDW-1:0] x_id,      // variant B
  output wire [OW-1:0] e_count, output wire [NO*WB*8-1:0] e_data, input wire [OW-1:0] e_take,
  input  wire k_valid, input wire [IDW-1:0] k_id, input wire [EPW-1:0] k_epoch,
  output wire d_valid, output wire [IDW-1:0] d_id, output wire sr_valid, output wire [IDW-1:0] sr_id, output wire busy,
  // observation (nothing here feeds back): words stored in the response store, slots reserved and not yet filled, a word of the descriptor in
  // progress could not be issued for lack of a free slot, a response was dropped, an acknowledgment was ignored, words in the egress FIFO
  output wire [SCW-1:0] o_occ, output wire [SCW-1:0] o_resv, output wire o_cwait, output wire o_drop, output wire o_kerr, output wire [SCW+7:0] o_eglevel,
  output wire o_await                                  // variant B: the read stage is free and a queued descriptor waits for the L1 to accept its request
);
  generate
    if (NLO < 1 || (NLO & (NLO - 1)) != 0 || NO < 1 || ORW < 1 || DQ < 1 || CQ < 1 || (1 << AWD) < NB * DEPTH || (NB & (NB - 1)) != 0 || AWD > LW ||
        (ISS == 0 && (ORW % NLO != 0 || NO > NLO)) || (ISS == 1 && ((1 << TGW) < ORW || NO > ORW)) || (ISS != 0 && ISS != 1) ||
        (EGQ != 0 && (EGQ % NO != 0 || (NO & (NO - 1)) != 0))) begin : g_illegal PE_ILLEGAL_PARAMETERS_l0_dma_out_b u(); end
  endgenerate
  // Parameter safety (review of the PE-1.4 closure, plan section 3.3; no behaviour changes): the test "all words of the oldest descriptor have left" is the sign of
  // a difference of stream positions (hd, below) and is right only while the words of the later started descriptors that may have left stay below 2^(SW-1).
  // With CQ started descriptors of up to 2^LW - 1 words that needs (CQ - 1) * (2^LW - 1) < 2^(SW-1): CQ at most 9 with SW = LW + 4. More is refused here.
  generate if ((CQ - 1) * ((1 << LW) - 1) >= (1 << (SW - 1))) begin : g_illegal_cq PE_ILLEGAL_PARAMETERS_l0_dma_out_b_CQ_too_large_for_the_stream_position u(); end endgenerate
  // ---------------------------------------------------------------- descriptor queue
  reg [AWD-1:0] qb [0:DQ-1]; reg [LW-1:0] qn [0:DQ-1]; reg [LBW-1:0] ql [0:DQ-1]; reg [3:0] qg [0:DQ-1]; reg [7:0] qo [0:DQ-1]; reg [L1AW-1:0] qa [0:DQ-1]; reg [IDW-1:0] qi [0:DQ-1];
  reg [TKW-1:0] qk [0:DQ-1];
  reg [DQW:0] qc; reg [DQW-1:0] qr, qw;
  wire [LW:0] t_end = {1'b0, {(LW-AWD){1'b0}}, t_base} + {1'b0, t_words} - 1'b1;               // the last logical word
  wire t_bad = (t_words == 0) || (t_glg > NBL) || ({1'b0, t_g0} + (9'd1 << t_glg) > NB) || ({{(32-LBW){1'b0}}, t_last} > WB) || ((t_end >> t_glg) >= DEPTH);
  assign t_ready = (qc != DQ);
  assign t_err = t_valid && t_ready && t_bad;
  wire push = t_valid && t_ready && !t_bad;
  // ---------------------------------------------------------------- the descriptor in progress and the read lanes
  reg act; reg [AWD-1:0] cur; reg [LW-1:0] left; reg [3:0] glg; reg [7:0] g0; reg [IDW-1:0] aid;
  reg [NLO-1:0] lv; reg [AWD-1:0] la [0:NLO-1]; reg [RXW-1:0] lt [0:NLO-1];
  wire [NLO-1:0] free = ~lv | rq_grant;
  function [AWD-1:0] phys; input [AWD-1:0] u; input [3:0] g; input [7:0] o;
    begin phys = ((u >> g) * NB) + o + (u & ~({AWD{1'b1}} << g)); end endfunction
  reg [LNW-1:0] il;                                    // ISS 0: the lane of the next word to issue
  reg [DPC-1:0] sc [0:NLO-1]; reg [2:0] fl [0:NLO-1];  // ISS 0, per lane: words stored, reads granted whose word has not arrived
  reg [RXW-1:0] hp, tp; reg [SCW-1:0] ac;              // ISS 1: head and tail of the reorder buffer, slots allocated
  reg [ORW-1:0] rv, rf;                                // ISS 1, per slot: valid, in flight
  // The words issued in this cycle. Position l of the issue order is lane (il + l) mod NLO with ordered issue and lane l with tagged issue;
  // fr[l]: position l takes a word, kr[l]: which word of this cycle (0 first). Then the same per lane: fill, kof.
  // ASEL = 1 (the implementation): everything that does not depend on this cycle's grants is prepared from registers - whether a lane's
  //   store has a free slot (hroom), whether more than c words are left and the reorder buffer has room for word c (lim) - and the grants
  //   only decide which positions are free. Ordered issue fills a PREFIX of the positions (word l at position l); tagged issue fills the
  //   first free positions (word number = free positions before it).
  // ASEL = 0: the same function written as rtl/dma/l0_dma.v writes it, one position after the other (kept for the depth comparison of docs/19).
  integer l, k; reg stop; reg cw; reg [NLO-1:0] fill, fr, okr, frr, hroom, lim, pre; reg [LNW:0] kr [0:NLO-1]; reg [LNW:0] kof [0:NLO-1];
  reg [LNW-1:0] jr, lr; reg [LNW:0] cnt_;
  always @* begin
    for (l = 0; l < NLO; l = l + 1) begin
      hroom[l] = (ISS == 0) ? ({1'b0, sc[l]} + fl[l] + lv[l] < DP) : 1'b1;
      lim[l] = (left > l) && ((ISS == 0) || ({1'b0, ac} + l < ORW));
    end
    for (l = 0; l < NLO; l = l + 1) begin
      jr = (ISS == 0 && NLO > 1) ? (il + l) : l;                    // modulo NLO: a power of two
      frr[l] = free[jr];
      okr[l] = free[jr] && hroom[jr];
    end
    fr = {NLO{1'b0}}; cw = 1'b0; k = 0; stop = 1'b0;
    if (ASEL != 0) begin
      cnt_ = 0;
      for (l = 0; l < NLO; l = l + 1) begin
        pre[l] = (l == 0) ? 1'b1 : (pre[(l == 0) ? 0 : l - 1] && okr[(l == 0) ? 0 : l - 1]);      // every earlier position takes a word
        if (ISS == 0) begin
          kr[l] = l;
          fr[l] = act && lim[l] && pre[l] && okr[l];
          if (act && lim[l] && pre[l] && frr[l] && !okr[l]) cw = 1'b1;
        end else begin
          kr[l] = cnt_;
          fr[l] = act && frr[l] && lim[cnt_[LNW-1:0]] && (cnt_ < NLO);
          if (act && frr[l] && (cnt_ < NLO) && (left > cnt_) && !lim[cnt_[LNW-1:0]]) cw = 1'b1;
          cnt_ = cnt_ + frr[l];
        end
      end
      for (l = 0; l < NLO; l = l + 1) k = k + fr[l];
    end else begin
      for (l = 0; l < NLO; l = l + 1) begin
        kr[l] = k;
        if (ISS == 0) begin
          if (!stop && act && k < left && okr[l]) begin fr[l] = 1'b1; k = k + 1; end
          else begin if (!stop && act && k < left && frr[l]) cw = 1'b1; stop = 1'b1; end
        end else begin
          if (act && k < left && frr[l] && ({1'b0, ac} + k < ORW)) begin fr[l] = 1'b1; k = k + 1; end
          else if (act && k < left && frr[l]) cw = 1'b1;
        end
      end
    end
    for (l = 0; l < NLO; l = l + 1) begin
      lr = (ISS == 0 && NLO > 1) ? (l - il) : l;                    // the position of lane l in the issue order
      fill[l] = fr[lr]; kof[l] = kr[lr];
    end
  end
  // the L0 addresses of the next NLO words of the descriptor in progress, from registers only (ASEL = 1: a lane takes one of them)
  reg [AWD-1:0] pa_ [0:NLO-1]; integer pi_;
  always @* for (pi_ = 0; pi_ < NLO; pi_ = pi_ + 1) pa_[pi_] = (ASEL != 0) ? phys(cur + pi_[AWD-1:0], glg, g0) : {AWD{1'b0}};
  wire [LNW:0] nfill = k[LNW:0];
  assign o_cwait = cw;
  wire done_iss = act && (left == 0) && ((lv & ~rq_grant) == {NLO{1'b0}});
  assign sr_valid = done_iss; assign sr_id = aid;
  // ---------------------------------------------------------------- L1 write request, descriptors started and not complete
  // variant B: the request of the oldest queued descriptor, from the queue; the slot of the authorized descriptor (av)
  reg av; reg [AWD-1:0] ab; reg [LW-1:0] an; reg [3:0] ag; reg [7:0] ao; reg [IDW-1:0] ai;
  assign h_valid = (qc != 0) && !av; assign h_addr = qa[qr]; assign h_words = qn[qr]; assign h_last = ql[qr]; assign h_id = qi[qr]; assign h_epoch = cfg_epoch; assign h_tok = qk[qr];
  wire h_fire = h_valid && h_ready;                    // the request is answered: accepted or refused
  wire h_acc = h_fire && !h_ref;                       // AUTHORIZED
  assign x_valid = h_fire && h_ref && h_den; assign x_id = qi[qr];
  reg [IDW-1:0] ci [0:CQ-1]; reg [SW-1:0] ce [0:CQ-1]; reg [CQW:0] cc; reg [CQW-1:0] cr, cwp;
  reg [SW-1:0] spos, sent;                             // stream position: words of the descriptors started; words that left on the egress stream (both wrap)
  wire [SW-1:0] hd = sent - ce[cr];
  wire comp = (cc != 0) && k_valid && (k_id == ci[cr]) && (k_epoch == cfg_epoch) && !hd[SW-1];
  assign d_valid = comp; assign d_id = ci[cr];
  assign o_kerr = k_valid && !comp;
  wire rfree = (!act || done_iss) && (cc != CQ);       // the read stage can take a descriptor
  wire start = rfree && (av || (BYP != 0 && h_acc));   // variant B: only an authorized one
  wire [AWD-1:0] s_b = av ? ab : qb[qr]; wire [LW-1:0] s_n = av ? an : qn[qr]; wire [3:0] s_g = av ? ag : qg[qr]; wire [7:0] s_o = av ? ao : qo[qr]; wire [IDW-1:0] s_i = av ? ai : qi[qr];
  assign busy = act || (qc != 0) || (cc != 0) || av;
  assign o_await = !act && !av && (qc != 0) && !h_ready;
  // ---------------------------------------------------------------- response store and its ordered output
  wire [OW-1:0] s_count; wire [NO*WB*8-1:0] s_data; wire [OW-1:0] s_take;
  reg [NLO-1:0] rok; integer r;
  always @* for (r = 0; r < NLO; r = r + 1) rok[r] = rs_valid[r] && ((ISS == 0) ? (fl[r] != 0) : (({{(32-TGW){1'b0}}, rs_tag[r*TGW +: TGW]} < ORW) && rf[rs_tag[r*TGW +: TGW] % ORW]));
  assign o_drop = |(rs_valid & ~rok);
  genvar gl, go;
  generate
    for (gl = 0; gl < NLO; gl = gl + 1) begin : g_rq
      assign rq_valid[gl] = lv[gl]; assign rq_addr[gl*AWD +: AWD] = la[gl];
      assign rq_tag[gl*TGW +: TGW] = (ISS == 0) ? {TGW{1'b0}} : {{(TGW){1'b0}}, lt[gl]};
    end
    if (ISS == 0) begin : g_o
      reg [WB*8-1:0] mem [0:NLO*DP-1]; reg [DPW-1:0] wi [0:NLO-1], ri [0:NLO-1]; reg [LNW-1:0] rl;
      reg [OW-1:0] sn; reg st; integer a;
      always @* begin sn = 0; st = 1'b0; for (a = 0; a < NO; a = a + 1) if (!st && sc[(rl + a) % NLO] != 0) sn = sn + 1'b1; else st = 1'b1; end
      assign s_count = sn;
      for (go = 0; go < NO; go = go + 1) begin : g_out
        wire [LNW-1:0] lo = rl + go;
        assign s_data[go*WB*8 +: WB*8] = mem[lo*DP + ri[lo]];
      end
      // one process for all lanes (every lane writes its own entries only)
      reg [NLO-1:0] pop; integer pl_, ql_;
      always @* for (pl_ = 0; pl_ < NLO; pl_ = pl_ + 1) pop[pl_] = (((pl_ + NLO - rl) % NLO) < s_take);
      always @(posedge clk) for (ql_ = 0; ql_ < NLO; ql_ = ql_ + 1) if (rok[ql_]) mem[ql_*DP + wi[ql_]] <= rs_data[ql_*WB*8 +: WB*8];
      integer gq_;
      always @(posedge clk or negedge rst_n) if (!rst_n) begin
        for (gq_ = 0; gq_ < NLO; gq_ = gq_ + 1) begin wi[gq_] <= {DPW{1'b0}}; ri[gq_] <= {DPW{1'b0}}; sc[gq_] <= {DPC{1'b0}}; fl[gq_] <= 3'd0; end
      end else begin
        for (gq_ = 0; gq_ < NLO; gq_ = gq_ + 1) begin
          if (rok[gq_]) wi[gq_] <= (wi[gq_] == DP - 1) ? {DPW{1'b0}} : wi[gq_] + 1'b1;
          if (pop[gq_]) ri[gq_] <= (ri[gq_] == DP - 1) ? {DPW{1'b0}} : ri[gq_] + 1'b1;
          sc[gq_] <= sc[gq_] + (rok[gq_] ? 1'b1 : 1'b0) - (pop[gq_] ? 1'b1 : 1'b0);
          fl[gq_] <= fl[gq_] + ((lv[gq_] && rq_grant[gq_]) ? 1'b1 : 1'b0) - (rok[gq_] ? 1'b1 : 1'b0);
        end
      end
      always @(posedge clk or negedge rst_n) if (!rst_n) rl <= {LNW{1'b0}}; else if (NLO > 1) rl <= rl + s_take[LNW-1:0];
      reg [SCW-1:0] oc, orv; integer b;
      always @* begin oc = 0; orv = 0; for (b = 0; b < NLO; b = b + 1) begin oc = oc + sc[b]; orv = orv + fl[b] + lv[b]; end end
      assign o_occ = oc; assign o_resv = orv;
      always @(posedge clk or negedge rst_n) if (!rst_n) begin hp <= {RXW{1'b0}}; tp <= {RXW{1'b0}}; ac <= {SCW{1'b0}}; rv <= {ORW{1'b0}}; rf <= {ORW{1'b0}}; end
    end else begin : g_t
      reg [WB*8-1:0] rob [0:ORW-1];
      function [RXW-1:0] wrap; input [RXW:0] x; begin wrap = (x >= ORW) ? (x - ORW) : x[RXW-1:0]; end endfunction
      reg [OW-1:0] sn; reg st; integer a;
      always @* begin sn = 0; st = 1'b0; for (a = 0; a < NO; a = a + 1) if (!st && rv[wrap({1'b0, hp} + a)]) sn = sn + 1'b1; else st = 1'b1; end
      assign s_count = sn;
      for (go = 0; go < NO; go = go + 1) begin : g_out assign s_data[go*WB*8 +: WB*8] = rob[wrap({1'b0, hp} + go)]; end
      integer m, mw_;                             // one loop variable per process
      always @(posedge clk) for (mw_ = 0; mw_ < NLO; mw_ = mw_ + 1) if (rok[mw_]) rob[rs_tag[mw_*TGW +: TGW] % ORW] <= rs_data[mw_*WB*8 +: WB*8];
      always @(posedge clk or negedge rst_n) if (!rst_n) begin hp <= {RXW{1'b0}}; tp <= {RXW{1'b0}}; ac <= {SCW{1'b0}}; rv <= {ORW{1'b0}}; rf <= {ORW{1'b0}}; end
      else begin
        for (m = 0; m < NLO; m = m + 1) begin
          if (lv[m] && rq_grant[m]) rf[lt[m]] <= 1'b1;
          if (rok[m]) begin rf[rs_tag[m*TGW +: TGW] % ORW] <= 1'b0; rv[rs_tag[m*TGW +: TGW] % ORW] <= 1'b1; end
        end
        for (m = 0; m < NO; m = m + 1) if (m < s_take) rv[wrap({1'b0, hp} + m)] <= 1'b0;
        hp <= wrap({1'b0, hp} + s_take); tp <= wrap({1'b0, tp} + nfill); ac <= ac + nfill - s_take;
      end
      reg [SCW-1:0] oc; integer b;
      always @* begin oc = 0; for (b = 0; b < ORW; b = b + 1) oc = oc + rv[b]; end
      assign o_occ = oc; assign o_resv = ac - oc;
      integer gz_;
      always @(posedge clk or negedge rst_n) if (!rst_n) for (gz_ = 0; gz_ < NLO; gz_ = gz_ + 1) begin sc[gz_] <= {DPC{1'b0}}; fl[gz_] <= 3'd0; end
    end
    // ---------------------------------------------------------------- ordered egress FIFO (candidate C, unchanged) or none
    if (EGQ != 0) begin : g_eg
      wire [$clog2(EGQ+1)-1:0] fr, lvq;
      l0_ingress_lanes #(.WB(WB), .QW(EGQ), .NI(NO), .NO(NO), .STYLE(0), .NL(NO)) u (.clk(clk), .rst_n(rst_n), .cfg_pw(NO[OW-1:0]), .i_count(s_count), .i_data(s_data), .i_take(s_take), .free(fr),
        .o_count(e_count), .o_data(e_data), .o_take(e_take), .level(lvq));
      assign o_eglevel = {{(SCW+8){1'b0}}, lvq};
    end else begin : g_noeg
      assign e_count = s_count; assign e_data = s_data; assign s_take = e_take; assign o_eglevel = {(SCW+8){1'b0}};
    end
  endgenerate
  // ---------------------------------------------------------------- state
  integer i;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    qc <= 0; qr <= 0; qw <= 0; act <= 1'b0; cur <= {AWD{1'b0}}; left <= {LW{1'b0}}; glg <= 4'd0; g0 <= 8'd0; aid <= {IDW{1'b0}}; lv <= {NLO{1'b0}}; il <= {LNW{1'b0}};
    av <= 1'b0; cc <= 0; cr <= 0; cwp <= 0; spos <= {SW{1'b0}}; sent <= {SW{1'b0}};
  end else begin
    if (push) begin
      qb[qw] <= t_base; qn[qw] <= t_words; ql[qw] <= t_last; qg[qw] <= t_glg; qo[qw] <= t_g0; qa[qw] <= t_l1; qi[qw] <= t_id; qk[qw] <= t_tok;
      qw <= (qw == DQ-1) ? {DQW{1'b0}} : qw + 1'b1;
    end
    // variant B: a descriptor leaves the queue when its request is answered; into the slot if it was accepted and does not start at once
    qc <= qc + (push ? 1'b1 : 1'b0) - (h_fire ? 1'b1 : 1'b0);
    if (h_fire) qr <= (qr == DQ-1) ? {DQW{1'b0}} : qr + 1'b1;
    if (h_acc && !start) begin av <= 1'b1; ab <= qb[qr]; an <= qn[qr]; ag <= qg[qr]; ao <= qo[qr]; ai <= qi[qr]; end
    else if (start && av) av <= 1'b0;
    if (start) begin
      act <= 1'b1; cur <= s_b; left <= s_n; glg <= s_g; g0 <= s_o; aid <= s_i;
      ci[cwp] <= s_i; ce[cwp] <= spos + {{(SW-LW){1'b0}}, s_n}; spos <= spos + {{(SW-LW){1'b0}}, s_n};
      cwp <= (cwp == CQ-1) ? {CQW{1'b0}} : cwp + 1'b1;
    end else begin
      if (done_iss) act <= 1'b0;
      else if (act) begin cur <= cur + nfill; left <= left - nfill; end
    end
    if (comp) cr <= (cr == CQ-1) ? {CQW{1'b0}} : cr + 1'b1;
    cc <= cc + (start ? 1'b1 : 1'b0) - (comp ? 1'b1 : 1'b0);
    sent <= sent + e_take;
    if (NLO > 1) il <= il + nfill[LNW-1:0];
    for (i = 0; i < NLO; i = i + 1) begin
      if (fill[i]) begin lv[i] <= 1'b1; la[i] <= (ASEL != 0) ? pa_[kof[i][LNW-1:0]] : phys(cur + {{(AWD){1'b0}}, kof[i]}, glg, g0); lt[i] <= ({1'b0, tp} + kof[i] >= ORW) ? (tp + kof[i] - ORW) : (tp + kof[i]); end
      else if (rq_grant[i]) lv[i] <= 1'b0;
    end
  end
`ifdef FORMAL_DMAO
  // Invariants of the reservation and of the control state, for an INDUCTIVE proof (formal/dmao.py). Environment: a lane is granted only
  // when it asks; the link takes no more than is presented. NOTHING is assumed about the responses: any lane may carry a response with any
  // tag in any cycle, asked for or not.
  reg f_init = 1'b1;
  always @(posedge clk) f_init <= 1'b0;
  always @(*) if (f_init) assume (!rst_n); else assume (rst_n);
  always @(*) assume ((rq_grant & ~rq_valid) == {NLO{1'b0}} && e_take <= e_count);
  integer f; reg [SCW:0] f_all; reg [SCW:0] f_lv;
  always @(*) begin f_lv = 0; for (f = 0; f < NLO; f = f + 1) f_lv = f_lv + lv[f]; end
  generate
    if (ISS == 0) begin : f_o
      genvar fg;
      for (fg = 0; fg < NLO; fg = fg + 1) begin : f_lane
        wire [DPW:0] f_diff = (g_o.wi[fg] >= g_o.ri[fg]) ? (g_o.wi[fg] - g_o.ri[fg]) : (DP + g_o.wi[fg] - g_o.ri[fg]);
        always @(*) if (!f_init) begin
          assert ({1'b0, sc[fg]} + fl[fg] + lv[fg] <= DP);                       // stored + reserved <= capacity, per lane
          assert (g_o.wi[fg] < DP && g_o.ri[fg] < DP);
          assert (f_diff == ((sc[fg] == DP) ? 0 : sc[fg]));                      // the lane's indices agree with its count: no overflow, no underflow
        end
      end
      always @(*) if (!f_init) assert (s_count <= NO);
    end else begin : f_t
      integer g; reg f_bad; reg [SCW:0] f_rf, f_rv;
      always @(*) begin
        f_bad = 1'b0; f_rf = 0; f_rv = 0;
        for (g = 0; g < ORW; g = g + 1) begin
          f_rf = f_rf + rf[g]; f_rv = f_rv + rv[g];
          if ((rv[g] || rf[g]) && !((g >= hp) ? (g - hp < ac) : (g + ORW - hp < ac))) f_bad = 1'b1;       // valid and in-flight slots lie in the allocated window
          if (rv[g] && rf[g]) f_bad = 1'b1;
        end
        for (g = 0; g < NLO; g = g + 1) if (lv[g] && (lt[g] >= ORW || rv[lt[g]] || rf[lt[g]] || !((lt[g] >= hp) ? (lt[g] - hp < ac) : (lt[g] + ORW - hp < ac)))) f_bad = 1'b1;
        for (g = 0; g < NLO; g = g + 1) for (f = 0; f < g; f = f + 1) if (lv[g] && lv[f] && lt[g] == lt[f]) f_bad = 1'b1;       // a slot is reserved for one word
      end
      always @(*) if (!f_init) begin
        assert (ac <= ORW);                                                      // stored + reserved <= capacity
        assert (hp < ORW && tp < ORW);
        assert (tp == ((hp + ac >= ORW) ? (hp + ac - ORW) : (hp + ac)));
        assert (!f_bad);
        assert (f_rf + f_rv + f_lv <= ac);                                       // every request and every word in flight holds a slot of its own
        assert (s_count <= NO);
      end
    end
  endgenerate
  // variant B: authorizations and starts. f_ga: descriptors authorized and not started (the slot). A start is never without an authorization
  reg f_ga; always @(posedge clk) if (!rst_n) f_ga <= 1'b0; else f_ga <= f_ga + (h_acc ? 1'b1 : 1'b0) - (start ? 1'b1 : 1'b0);
  always @(*) if (!f_init) begin
    assert (f_ga == av);                                                         // the slot holds exactly the authorized descriptor that has not started
    assert (!(start && !av && !h_acc));                                          // DA-2: the reads of a descriptor never start before its request is accepted
    assert (!(h_acc && av));                                                     // no second authorization while the slot is taken
    assert (!h_valid || (qc != 0 && !av));
    assert (!(x_valid && h_acc));                                                // a refused descriptor is not authorized
    if (BYP == 0) assert (!(start && h_fire));                                   // without the bypass the L1's answer does not start a read in the same cycle
    cover (x_valid); cover (h_acc && act); cover (start && sr_valid); cover (av && !rfree);
  end
  always @(*) if (!f_init) begin
    assert (qc <= DQ && cc <= CQ);
    assert (!(d_valid && cc == 0));                                              // no completion without a started descriptor
    if (!act) assert (lv == {NLO{1'b0}});
  end
`endif
endmodule
