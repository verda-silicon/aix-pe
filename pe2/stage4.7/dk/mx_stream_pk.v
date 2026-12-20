// D-K' INTERMEDIATE SOURCE CANDIDATE (PE-2 Stage 4.7, owner's decision docs/304 section 3; specification docs/307 section 3, reviewed by R-14 before this file was
// written). NOT BUILT, NOT SIMULATED, NOT FORMALLY EXECUTED under this release; nothing instantiates it. It is pe2/stage4/rtl/mx_stream_p.v (E2, b1e0f11, unchanged and
// immutable) with exactly the D-K' delta: the module is renamed mx_stream_pk; an elaboration-time parameter check; the wire shp_ok (the whole legal PE shape of a
// presented start: 1 <= m <= rows of the partition in the requested mode (partition 1: R - H; Stage 4.8), 1 <= k <= KMAX, 1 <= n <= C, compared on the whole presented fields); and shp_ok conjoined
// into pos_ok for every position. tests/unit/test_pe2_s47_dk_candidate.py checks that no other line differs. The E2 header follows.
// Stage 4 product-capable streaming matrix engine ENG-P (PE-2, isolated and reversible; governing contract S4C r3: docs/255 + docs/263 + docs/266 section 2 + docs/268;
// architecture-side contract aix-arch docs/139, E4 revision 3, at 4f6c7f9b). It is pe2/stage3/rtl/mx_stream_r.v (ENG-R, unchanged and immutable) with:
//   persistent products: a start carries a POSITION (SINGLE, FIRST, CONT, LAST), a FIRST also the declared total KT; the blocks of a product accumulate into the same
//     accumulators (only the first term of the FIRST initializes), nothing is converted or drained before the LAST has launched; one product per partition, so two in SPLIT;
//   local legality at acceptance: block length for every reference-enabled start, declared total, cumulative K (accepted K: `ka`), position, shape and tag;
//   a product state per partition (IDLE, LIVE, FINAL, ERROR), separate from the reference configuration state; a failed launch check of a product block is held as ERROR
//     until an acknowledgment or an abort has been given AND nothing of the product remains; no start and no configuration action is accepted in ERROR;
//   the output scale of reference-using work derived directly from the protected references (the per-slot snapshot is kept for work without references).
// With `pos`, `ack` at zero this module is ENG-R for legal shapes (a reference-enabled start with an illegal block length is refused here; S4C AM-3).
// mx_cell and win2f32 are used unchanged. Nothing instantiates this module outside verification; no production default is changed. The ENG-R header follows.
// Stage 3 refined streaming matrix engine ENG-R (PE-2, isolated and reversible; governing contract docs/226; numerical contract aix-arch docs/120 E3-1 to E3-61).
// It is rtl/matrix/mx_stream.v (unchanged, and still the production engine) with: a reference configuration per partition (WRITE, COMMIT, CLEAR; per-index
// completeness; atomic refusal), reference-using jobs (alignment and output scale from the references instead of the block maxima; a launch check against
// the block maxima of the data loaded), a job abort, and error / slack indications. mx_cell and win2f32 are used unchanged. With every refinement input at
// zero this module behaves as mx_stream, cycle for cycle. Nothing instantiates it outside verification; no production default is changed.
// The original header follows.
// Streaming matrix engine (phase 5.1, docs/50): the phase-4 array (mx_cell, win2f32, the row cut, FULL / SPLIT) with a
// control that lets consecutive tiles of a partition overlap. rtl/mx/mx_engine.v is the unchanged serialized baseline.
//
//   Compute - drain overlap (NC = 1 or 2). No second accumulator bank. A row of accumulators is one context, owned by
//   a job from the cycle its first product enters the row until the row has been drained. Row i of a job is final
//   k + n - 1 enabled cycles after the job's first product, plus i; the next job is launched exactly then, so its
//   wavefront enters row i in the cycle row i of the previous job is drained (or later). If the drain is held up
//   (backpressure, converter arbitration) the partition is stalled before the new wavefront would overwrite an owned
//   row: `own` is the ownership bit per row, `conflict` the stall. Two jobs of a partition can be in flight (one
//   computing, one draining or still crossing the array); each has a job slot with its shape, tag and a snapshot of
//   the block exponent maxima, so that the operand buffers may be reloaded while the job still drains.
//   Initiation interval with operands available and an unblocked drain: k + n - 1 cycles (baseline: load + k + 2m + n - 1).
//
//   Load - compute - drain overlap (NC = 2). Two contexts per operand buffer (A rows, B0, B1). A start names the A
//   and B context it reads; `a_use` / `b_use` report the contexts still being read (or named by an accepted job), so
//   the sequencer loads the next tile into the other context while the current one computes. Reusing a context
//   without reloading it is operand residency (weights, activations or both).
//
//   Operand buffer write side (phase 5.2.2, docs/52). The buffers are written through explicit write ports: A in
//   segments of AW elements of one row, B in whole rows, NBW rows per cycle into banks by k. With the default
//   parameters (AW = KMAX, one A port, one B row per cycle) this is the phase-5.1 slice write. What turns bus beats
//   into these writes (bus width, B packing, staging, port topology) is rtl/mx/mx_feed.v; nothing else in the engine
//   depends on it.
//
// Job hand-off: `start` is accepted into a one-entry staging register per partition whenever it is empty (`ready`);
// the engine launches the staged job itself. `done` pulses when the job's last row has been accepted on the output
// stream (as in the baseline), rows carry the job's `out_tag`. The mode changes only when nothing is staged or in flight.
// `out_ready` must come from registered state (it reaches the cell enables through `conflict`).
module mx_stream_pk #(parameter R = 8, parameter C = 8, parameter KMAX = 16, parameter W = 48, parameter S = 24,
                   parameter RW = 4, parameter CW = 4, parameter KW = 5,
                   parameter PART = 1,        // 0: fixed array (no cut, no partition 1)
                   parameter NC = 2,          // operand contexts per buffer: 1 (compute - drain overlap only) or 2
                   parameter TW = 8,
                   // operand buffer write side (phase 5.2.2, docs/52; rtl/mx/mx_feed.v drives it)
                   parameter AW = KMAX,       // elements of one A row written per cycle by a write port (KMAX must be a multiple)
                   parameter NAW = 1,         // A write ports: 1 (reaches every row) or 2 (port h reaches the rows of half h only)
                   parameter NBW = 1,         // B rows written per cycle into one B buffer: bank q holds the rows with k mod NBW = q
                   parameter SW = 1,          // bits of the A segment index: max(1, log2(KMAX / AW))
                   // result drain (phase 5.2.4c, docs/56): experimental candidates, the defaults are the phase-5.1 engine
                   parameter NCB = 1,         // converter banks: 1 (shared by the partitions) or 2 (one per partition, both may drain a row in a cycle)
                   parameter CARB = 0) (      // shared bank, both partitions have a final row: 0 alternate row by row, 1 stay with the partition last served
  input  wire clk, input wire rst_n,
  // operand buffer write ports. A: one segment (AW elements) of one row of one context. B: one row (C elements) per
  // bank; index b * NBW + q = buffer B<b>, bank q. `first` restarts the block exponent maximum of the row (A) or of
  // the columns (B); the following segments / rows of the block accumulate into it.
  input  wire [NAW-1:0] wa_valid, input wire [NAW-1:0] wa_ctx, input wire [NAW-1:0] wa_first,
  input  wire [NAW*RW-1:0] wa_row,                            // physical row
  input  wire [NAW*SW-1:0] wa_seg, input wire [NAW*(KW+1)-1:0] wa_cnt,      // segment of the row; valid elements in it
  input  wire [NAW*AW*16-1:0] wa_data,
  input  wire [2*NBW-1:0] wb_valid, input wire [2*NBW-1:0] wb_ctx, input wire [2*NBW-1:0] wb_first,
  input  wire [2*NBW*KW-1:0] wb_k,                            // k index of the row (k mod NBW = q)
  input  wire [2*NBW*C*16-1:0] wb_data,
  // jobs
  input  wire mode_req, input wire [1:0] start, input wire shared_b1,
  input  wire [RW:0] m0, input wire [KW:0] k0, input wire [CW:0] n0,
  input  wire [RW:0] m1, input wire [KW:0] k1, input wire [CW:0] n1,
  input  wire [1:0] a_ctx, input wire [1:0] b_ctx,            // per partition: operand contexts the job reads
  input  wire [TW-1:0] tag0, input wire [TW-1:0] tag1,
  output wire [1:0] ready, output wire [1:0] busy, output reg [1:0] done, output reg mode,
  input  wire [1:0] stall,
  // result streams (shared data bus, one-hot valid)
  output wire [1:0] out_valid, input wire [1:0] out_ready, output wire [RW-1:0] out_row, output wire [C*32-1:0] out_data,
  output wire out_last, output wire [TW-1:0] out_tag,
  // the row of partition 1 when it has its own converter bank (NCB = 2; otherwise a copy of the shared bus)
  output wire [RW-1:0] out1_row, output wire [C*32-1:0] out1_data, output wire out1_last, output wire [TW-1:0] out1_tag,
  // operand contexts in use: a_use[2*h + c] rows of half h (0: rows < R/2), b_use[2*b + c] buffer B<b>
  output wire [3:0] a_use, output wire [3:0] b_use,
  // ---- Stage 3 refinement (docs/226). Tied off (all inputs below at zero) the engine is mx_stream.
  input  wire [1:0] uref,                                     // per partition, with `start`: the job uses the partition's committed references
  input  wire [1:0] abort,                                    // per partition: drop the staged job, expose nothing further of the jobs in flight, empty the configuration
  input  wire [1:0] cf_op,                                    // reference-configuration action: 0 none, 1 WRITE, 2 COMMIT, 3 CLEAR (one per cycle)
  input  wire cf_part, input wire cf_axis,                    // partition; axis of a WRITE: 0 row, 1 column
  input  wire [((RW > CW) ? RW : CW):0] cf_idx, input wire [7:0] cf_val,
  input  wire [RW:0] cf_m, input wire [CW:0] cf_n,            // shape of a COMMIT
  output wire cf_ok, output wire cf_refused,                  // the action of this cycle is accepted / refused (a refusal has no effect)
  output wire [1:0] st_refused,                               // a start presented to a ready partition is refused (configuration state): not accepted, no effect
  output reg  [1:0] lc_fail,                                  // pulse: the launch check of an accepted reference-using job failed; the job is dropped
  output reg  [1:0] abt_done,                                 // pulse: an aborted job in flight has gone
  output wire [3:0] cfg_state,                                // per partition [2p+1:2p]: 0 EMPTY, 1 OPEN, 2 COMMITTED, 3 IN USE
  output reg  [1:0] slk_valid, output reg [15:0] slk_row, output reg [15:0] slk_col,     // at the launch of a reference-using job: largest row / column slack ([8p+7:8p])
  // ---- Stage 4 products (S4C r3). Tied off (pos = 0, ack = 0) the engine is ENG-R for legal shapes.
  input  wire [3:0] pos,                                      // per partition [2p+1:2p], with `start`: 0 SINGLE, 1 FIRST, 2 CONT, 3 LAST
  input  wire [15:0] kt0, input wire [15:0] kt1,              // with a FIRST: the declared total K of the product (2 .. 32768)
  input  wire [1:0] ack,                                      // per partition: acknowledge a held product error (requests its cleanup)
  output wire [1:0] ack_ok, output wire [1:0] ack_refused,    // the acknowledgment of this cycle is accepted (an error is held) / refused (no effect)
  output wire [3:0] prod_state,                               // per partition [2p+1:2p]: 0 IDLE, 1 LIVE, 2 FINAL, 3 ERROR
  output wire [31:0] ka_state                                 // per partition [16p+15:16p]: accepted K of the live product (status; never a result)
);
  localparam H = R / 2;
  localparam CDW = KW + CW + 2;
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
  reg [18:0] bufA  [0:NC*R*KMAX-1];          // [ctx][row][k]
  reg [18:0] bufB0 [0:NC*KMAX*C-1];          // [ctx][k][col]
  reg [18:0] bufB1 [0:NC*KMAX*C-1];
  reg [7:0]  ea_max  [0:NC*R-1];
  reg [7:0]  eb_max0 [0:NC*C-1];
  reg [7:0]  eb_max1 [0:NC*C-1];
  localparam LBW = (NBW > 1) ? $clog2(NBW) : 1;
  integer wp, lj, lc_, lrow, lk; reg [18:0] pv_; reg [7:0] mx; reg rst_;
  always @(posedge clk) begin
    // A: a write port writes AW consecutive elements of one row; a row of K elements takes ceil(K / AW) cycles
    for (wp = 0; wp < NAW; wp = wp + 1) if (wa_valid[wp]) begin
      lc_ = ((NC > 1) && wa_ctx[wp]) ? 1 : 0;
      lrow = (NAW == 2) ? (wp * H + (wa_row[wp*RW +: RW] % H)) : wa_row[wp*RW +: RW];
      mx = wa_first[wp] ? 8'd1 : ea_max[lc_*R + lrow];
      for (lj = 0; lj < AW; lj = lj + 1) begin
        pv_ = prep(wa_data[(wp*AW + lj)*16 +: 16]);
        if (wa_seg[wp*SW +: SW] * AW + lj < KMAX) bufA[(lc_*R + lrow)*KMAX + wa_seg[wp*SW +: SW] * AW + lj] <= pv_;
        if (lj < wa_cnt[wp*(KW+1) +: (KW+1)] && pv_[9:2] > mx) mx = pv_[9:2];
      end
      ea_max[lc_*R + lrow] <= mx;
    end
    // B: up to NBW rows per buffer and cycle, one per bank
    for (wp = 0; wp < 2*NBW; wp = wp + 1) if (wb_valid[wp]) begin
      lc_ = ((NC > 1) && wb_ctx[wp]) ? 1 : 0;
      lk = (NBW > 1) ? ((wb_k[wp*KW +: KW] / NBW) * NBW + (wp % NBW)) : wb_k[wp*KW +: KW];
      for (lj = 0; lj < C; lj = lj + 1) begin
        pv_ = prep(wb_data[(wp*C + lj)*16 +: 16]);
        if (wp < NBW) bufB0[(lc_*KMAX + lk)*C + lj] <= pv_; else bufB1[(lc_*KMAX + lk)*C + lj] <= pv_;
      end
    end
    // block exponent maxima of the B columns: restart at the first row of a block, then the maximum over the rows written
    for (lc_ = 0; lc_ < NC; lc_ = lc_ + 1) for (lj = 0; lj < C; lj = lj + 1) begin
      mx = eb_max0[lc_*C + lj]; rst_ = 1'b0;
      for (wp = 0; wp < NBW; wp = wp + 1) if (wb_valid[wp] && (((NC > 1) && wb_ctx[wp]) == (lc_ != 0)) && wb_first[wp]) begin mx = 8'd1; rst_ = 1'b1; end
      for (wp = 0; wp < NBW; wp = wp + 1) if (wb_valid[wp] && (((NC > 1) && wb_ctx[wp]) == (lc_ != 0))) begin
        pv_ = prep(wb_data[(wp*C + lj)*16 +: 16]); rst_ = 1'b1;
        if (pv_[9:2] > mx) mx = pv_[9:2];
      end
      if (rst_) eb_max0[lc_*C + lj] <= mx;
      mx = eb_max1[lc_*C + lj]; rst_ = 1'b0;
      for (wp = NBW; wp < 2*NBW; wp = wp + 1) if (wb_valid[wp] && (((NC > 1) && wb_ctx[wp]) == (lc_ != 0)) && wb_first[wp]) begin mx = 8'd1; rst_ = 1'b1; end
      for (wp = NBW; wp < 2*NBW; wp = wp + 1) if (wb_valid[wp] && (((NC > 1) && wb_ctx[wp]) == (lc_ != 0))) begin
        pv_ = prep(wb_data[(wp*C + lj)*16 +: 16]); rst_ = 1'b1;
        if (pv_[9:2] > mx) mx = pv_[9:2];
      end
      if (rst_) eb_max1[lc_*C + lj] <= mx;
    end
  end
  // ---------------------------------------------------------------- staging, head feeders, job slots
  // staging (one accepted job per partition, not yet launched)
  reg [1:0] pv; reg [RW:0] pm [0:1]; reg [KW:0] pk [0:1]; reg [CW:0] pn [0:1]; reg [1:0] pac, pbc; reg psh; reg [TW-1:0] ptag [0:1];
  // head feeder (row 0 / column 0 of the partition): element index hk of a job of hkl elements
  reg [1:0] hv; reg [KW:0] hk [0:1]; reg [KW:0] hkl [0:1]; reg [RW:0] hm [0:1]; reg [1:0] hac, hbc; reg hsh;
  // job slots: index 2*p + s; a slot is valid from launch until the job's last row is drained
  reg [3:0] sv; reg [RW:0] sm [0:3]; reg [CW:0] sn [0:3]; reg [TW-1:0] stag [0:3];
  reg [CDW-1:0] scd [0:3];                   // enabled cycles until row 0 is final
  reg [RW:0] sel [0:3];                      // rows final so far, minus one (valid when scd = 0)
  reg [7:0] sea [0:4*R-1]; reg [7:0] seb [0:4*C-1];           // exponent maxima of the job's blocks (snapshot at launch)
  reg [1:0] wsl, dsl;                        // per partition: slot allocated next, slot draining (the older job)
  reg [RW:0] dr [0:1];                       // drain pointer of the draining slot
  reg [R-1:0] own;                           // accumulator row ownership: a job's products are in the row and not yet drained
  // ---- Stage 3: reference configuration per partition, and which jobs use it
  localparam CF_EMPTY = 2'd0, CF_OPEN = 2'd1, CF_COMMITTED = 2'd2, CF_INUSE = 2'd3;
  reg [3:0] cst;                             // state of partition p in cst[2p+1:2p]
  reg [7:0] rra [0:2*R-1]; reg [7:0] rrb [0:2*C-1];           // references: row i of partition p at p*R + i, column j at p*C + j (no reset: read only where marked written)
  reg [2*R-1:0] wra; reg [2*C-1:0] wrb;      // written marks, per index (never a count)
  reg [RW:0] cm [0:1]; reg [CW:0] cn [0:1];  // committed shape
  reg [1:0] pu, hu; reg [3:0] su, sq;        // staged / head / slot job uses references; slot squashed by an abort
  wire [1:0] cfg_ok, acc, launch_ok, launch_bad, end_ref;
  reg  [1:0] chk_ok;
  // ---- Stage 4: product state per partition
  localparam PS_IDLE = 2'd0, PS_LIVE = 2'd1, PS_FINAL = 2'd2, PS_ERROR = 2'd3;
  localparam P_SINGLE = 2'd0, P_FIRST = 2'd1, P_CONT = 2'd2, P_LAST = 2'd3;
  localparam [15:0] KPRODUCT_MAX = 16'd32768;
  reg [3:0] pst;                             // product state of partition p in pst[2p+1:2p]
  reg [15:0] pkt [0:1]; reg [15:0] pka [0:1]; reg [TW-1:0] prtag [0:1];      // declared total, accepted K, local product tag
  reg [3:0] ppos;                            // position of the staged block
  reg [1:0] hn;                              // the head's block is a CONT or LAST: its first term does not initialize
  reg [1:0] psl, pslv, cln;                  // slot of the partition's product; that slot is valid; cleanup of a faulted product requested
  reg [3:0] snf;                             // slot of a product whose LAST has not launched: its rows are not offered
  wire [1:0] ps0 = pst[1:0], ps1 = pst[3:2];
  wire [1:0] pos0 = pos[1:0], pos1 = pos[3:2];
  wire prod_idle = (pst == 4'b0000);
  wire [1:0] pret;                           // the partition's product slot retires in this cycle (its last row is accepted or discarded)
  reg  [1:0] rpr;                            // Stage 4.1 AM-31: the reference storage stays protected after the abort of a LIVE or FINAL product until its squashed slot has gone
  wire [1:0] rret;                           // ... that slot retires in this cycle
  wire [1:0] slot_w0 = {1'b0, wsl[0]}, slot_w1 = {1'b1, wsl[1]};
  wire [1:0] slot_d0 = {1'b0, dsl[0]}, slot_d1 = {1'b1, dsl[1]};
  wire [1:0] slot_n0 = {1'b0, ~wsl[0]}, slot_n1 = {1'b1, ~wsl[1]};   // newest launched job
  wire all_idle = (pv == 2'b00) && (hv == 2'b00) && (sv == 4'b0000);
  wire mode_ok = (mode_req == mode) || (all_idle && prod_idle);      // the mode changes only with nothing staged or in flight and every product IDLE (AM-22)
  // A mode change empties the row chain. The tail of a finished job's element stream is still travelling down the rows
  // below its last one when the job is drained (m + n <= R); after a change from FULL to SPLIT those stages would be read
  // with the row numbering of partition 1 and count as valid rows of a tile that does not exist (phase 5.2.2, docs/52).
  wire mode_flush = (acc[0] || acc[1]) && (mode_req != mode);
  assign ready[0] = !pv[0] && mode_ok && ((PART != 0) || !mode_req);
  assign ready[1] = (PART != 0) && !pv[1] && mode_ok && mode_req;
  // a start is accepted only if the configuration state allows it: without references in EMPTY; with references in COMMITTED for exactly the start's shape and mode
  wire [1:0] cfg_s;                           // the Stage 3 condition of a start that opens work (SINGLE, FIRST)
  assign cfg_s[0] = uref[0] ? (cst[1:0] == CF_COMMITTED && m0 == cm[0] && n0 == cn[0] && mode_req == mode) : (cst[1:0] == CF_EMPTY);
  assign cfg_s[1] = uref[1] ? (cst[3:2] == CF_COMMITTED && m1 == cm[1] && n1 == cn[1] && mode_req == mode) : (cst[3:2] == CF_EMPTY);
  // Stage 4 local legality, decided on the whole fields as presented and before any use (AM-2 to AM-4). No sum can wrap: ka <= 32768 and k < 2^(KW+1), in 17 bits.
  wire [1:0] klen_ok = {(k1 != 0) && (k1 <= KMAX), (k0 != 0) && (k0 <= KMAX)};
  wire [1:0] kt_ok = {(kt1 >= 16'd2) && (kt1 <= KPRODUCT_MAX) && ({{(15-KW){1'b0}}, k1} < kt1), (kt0 >= 16'd2) && (kt0 <= KPRODUCT_MAX) && ({{(15-KW){1'b0}}, k0} < kt0)};
  wire [16:0] ksum0 = {1'b0, pka[0]} + {{(16-KW){1'b0}}, k0}, ksum1 = {1'b0, pka[1]} + {{(16-KW){1'b0}}, k1};
  wire [1:0] assoc = {uref[1] && (mode_req == mode) && (m1 == cm[1]) && (n1 == cn[1]) && (tag1 == prtag[1]), uref[0] && (mode_req == mode) && (m0 == cm[0]) && (n0 == cn[0]) && (tag0 == prtag[0])};
  wire [1:0] pos_ok;
  // D-K' (docs/307 section 3.1): the whole legal PE shape on the whole presented fields; constants are untyped parameters, so each comparison is at least 32 bits wide
  wire [1:0] shp_ok = {(m1 != 0) && (m1 <= (R - H)) && (k1 != 0) && (k1 <= KMAX) && (n1 != 0) && (n1 <= C),
                       (m0 != 0) && (m0 <= (((PART != 0) && mode_req) ? H : R)) && (k0 != 0) && (k0 <= KMAX) && (n0 != 0) && (n0 <= C)};
  // D-K' representability (docs/307 section 3.1, review R-14 finding B2): every bound must be representable in its presented field; elaboration fails otherwise
  // Stage 4.8 (docs/311 section 3, aix-arch docs/161 DKS-3 / DKS-4): partition 1 has R - H rows; the parameter domain requires R even when PART != 0, so that R - H = H = R / 2 (NA-K's bound)
  generate if ((R > (1 << (RW + 1)) - 1) || (C > (1 << (CW + 1)) - 1) || (KMAX > (1 << (KW + 1)) - 1) || ((PART != 0) && (R % 2 != 0))) begin : g_dk_param_check
    D_K_PRIME_FIELD_WIDTH_TOO_NARROW u_fail ();
  end endgenerate
  assign pos_ok[0] = shp_ok[0] && ((pos0 == P_SINGLE) ? ((ps0 == PS_IDLE) && cfg_s[0] && (!uref[0] || klen_ok[0]))
                   : (pos0 == P_FIRST)  ? ((ps0 == PS_IDLE) && uref[0] && cfg_s[0] && klen_ok[0] && kt_ok[0])
                   : ((ps0 == PS_LIVE) && assoc[0] && klen_ok[0] && ((pos0 == P_CONT) ? (ksum0 < {1'b0, pkt[0]}) : (ksum0 == {1'b0, pkt[0]}))));
  assign pos_ok[1] = shp_ok[1] && ((pos1 == P_SINGLE) ? ((ps1 == PS_IDLE) && cfg_s[1] && (!uref[1] || klen_ok[1]))
                   : (pos1 == P_FIRST)  ? ((ps1 == PS_IDLE) && uref[1] && cfg_s[1] && klen_ok[1] && kt_ok[1])
                   : ((ps1 == PS_LIVE) && assoc[1] && klen_ok[1] && ((pos1 == P_CONT) ? (ksum1 < {1'b0, pkt[1]}) : (ksum1 == {1'b0, pkt[1]}))));
  assign cfg_ok = ~abort & pos_ok;
  wire [1:0] pcl = {ppos[3], ppos[1]};        // the staged block is a CONT or LAST
  assign ack_ok = ack & {ps1 == PS_ERROR, ps0 == PS_ERROR};
  assign ack_refused = ack & ~ack_ok;
  assign prod_state = pst;
  assign ka_state = {pka[1], pka[0]};
  assign acc = start & ready & cfg_ok;
  assign st_refused = start & ready & ~cfg_ok;
  assign busy = {pv[1] | hv[1] | sv[2] | sv[3], pv[0] | hv[0] | sv[0] | sv[1]};
  // stall: an enabled step would write a first product into a row another job still owns
  wire [1:0] row_fire;
  wire [RW:0] prow, prow0, prow1;
  wire [R-1:0] tokfirst, rowconf;
  wire [1:0] conflict;
  wire [1:0] enp = {!stall[1] && !conflict[1], !stall[0] && !conflict[0]};   // per partition
  wire [1:0] en = {mode ? enp[1] : enp[0], enp[0]};                           // per half of the array
  // launch: the slot is free and the previous job's row 0 becomes final in the next enabled cycle (or is already)
  wire [1:0] launch;
  // a CONT or LAST continues in the rows its product already owns: it needs no slot and follows the previous block's last element directly
  assign launch[0] = pv[0] && enp[0] && (pcl[0] || (!sv[slot_w0] && (!sv[slot_n0] || scd[slot_n0] <= 1))) && (!hv[0] || hk[0] + 1'b1 == hkl[0]);
  assign launch[1] = pv[1] && enp[1] && (pcl[1] || (!sv[slot_w1] && (!sv[slot_n1] || scd[slot_n1] <= 1))) && (!hv[1] || hk[1] + 1'b1 == hkl[1]);
  assign launch_ok  = launch & ~abort & (~pu | chk_ok);
  assign launch_bad = launch & ~abort & pu & ~chk_ok;
  integer p, q, r_;
  reg [1:0] qs;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    pv <= 2'b00; hv <= 2'b00; sv <= 4'b0000; wsl <= 2'b00; dsl <= 2'b00; done <= 2'b00; mode <= 1'b0; own <= {R{1'b0}};
    pac <= 2'b00; pbc <= 2'b00; psh <= 1'b0; hac <= 2'b00; hbc <= 2'b00; hsh <= 1'b0;
    pu <= 2'b00; hu <= 2'b00; su <= 4'b0000; sq <= 4'b0000; lc_fail <= 2'b00; abt_done <= 2'b00;
    pst <= 4'b0000; ppos <= 4'b0000; hn <= 2'b00; psl <= 2'b00; pslv <= 2'b00; cln <= 2'b00; snf <= 4'b0000; rpr <= 2'b00;
    for (p = 0; p < 2; p = p + 1) begin
      pkt[p] <= 16'd0; pka[p] <= 16'd0; prtag[p] <= 0;
      pm[p] <= 0; pk[p] <= 0; pn[p] <= 0; ptag[p] <= 0; hk[p] <= 0; hkl[p] <= 0; hm[p] <= 0; dr[p] <= 0;
    end
    for (q = 0; q < 4; q = q + 1) begin sm[q] <= 0; sn[q] <= 0; stag[q] <= 0; scd[q] <= 0; sel[q] <= 0; end
  end else begin
    done <= 2'b00; lc_fail <= launch_bad; abt_done <= 2'b00;
    // accept into staging
    if (acc[0]) begin
      pu[0] <= uref[0]; ppos[1:0] <= pos0;
      if (pos0 == P_FIRST) begin pst[1:0] <= PS_LIVE; pkt[0] <= kt0; pka[0] <= {{(15-KW){1'b0}}, k0}; prtag[0] <= tag0; end
      else if (pos0 != P_SINGLE) pka[0] <= ksum0[15:0];
      pv[0] <= 1'b1; pm[0] <= m0; pk[0] <= k0; pn[0] <= n0; pac[0] <= (NC > 1) && a_ctx[0]; pbc[0] <= (NC > 1) && b_ctx[0]; ptag[0] <= tag0; mode <= mode_req;
    end
    if (acc[1]) begin
      pu[1] <= uref[1]; ppos[3:2] <= pos1;
      if (pos1 == P_FIRST) begin pst[3:2] <= PS_LIVE; pkt[1] <= kt1; pka[1] <= {{(15-KW){1'b0}}, k1}; prtag[1] <= tag1; end
      else if (pos1 != P_SINGLE) pka[1] <= ksum1[15:0];
      pv[1] <= 1'b1; pm[1] <= m1; pk[1] <= k1; pn[1] <= n1; pac[1] <= (NC > 1) && a_ctx[1]; pbc[1] <= (NC > 1) && b_ctx[1]; ptag[1] <= tag1; mode <= mode_req;
      psh <= shared_b1;
    end
    for (p = 0; p < 2; p = p + 1) begin
      // head feeder
      if (enp[p] && hv[p]) begin
        if (hk[p] + 1'b1 == hkl[p]) hv[p] <= 1'b0; else hk[p] <= hk[p] + 1'b1;
      end
      // slot timers (enabled time of the partition)
      for (q = 0; q < 2; q = q + 1) begin
        qs = {p[0], q[0]};
        if (sv[qs] && enp[p]) begin
          if (scd[qs] != 0) scd[qs] <= scd[qs] - 1'b1;
          else if (sel[qs] + 1'b1 != sm[qs]) sel[qs] <= sel[qs] + 1'b1;
        end
      end
      // drain of the older slot
      if (row_fire[p]) begin
        qs = {p[0], dsl[p]};
        if (dr[p] + 1'b1 == sm[qs]) begin
          sv[qs] <= 1'b0; dsl[p] <= ~dsl[p]; dr[p] <= 0; if (sq[qs]) abt_done[p] <= 1'b1; else done[p] <= 1'b1;
          if (pslv[p] && psl[p] == dsl[p]) begin             // the last row of the partition's product slot has gone: retirement, or the end of a cleanup
            pslv[p] <= 1'b0;
            if (!sq[qs] || cln[p]) begin pst[p*2 +: 2] <= PS_IDLE; cln[p] <= 1'b0; end
          end
        end
        else dr[p] <= dr[p] + 1'b1;
      end
      if (rret[p]) rpr[p] <= 1'b0;                          // AM-31: the aborted product's squashed slot has gone
      // a faulted product: the acknowledgment requests the cleanup; ERROR lasts until nothing of the product remains. In the cycle in which the product's slot
      // retires the retirement above decides (correction after the non-author review of docs/272: an acknowledgment or abort in that cycle set the cleanup flag again)
      if (ack_ok[p] && !cln[p] && !pret[p]) begin
        if (pslv[p]) begin cln[p] <= 1'b1; sq[{p[0], psl[p]}] <= 1'b1; end
        else pst[p*2 +: 2] <= PS_IDLE;
      end
      // launch (a reference-using job only if its launch check holds; otherwise it is dropped)
      if (launch_bad[p]) begin pv[p] <= 1'b0; if (ppos[p*2 +: 2] != P_SINGLE) pst[p*2 +: 2] <= PS_ERROR; end
      if (abort[p]) begin
        // a LIVE or FINAL product is discarded with the abort; a faulted one stays in ERROR until its slot has gone (immediately if it never had one)
        // a LIVE or FINAL product is discarded and its slot is no longer the product's (it runs out as aborted work)
        if (pst[p*2 +: 2] == PS_ERROR && pslv[p]) begin if (!pret[p]) cln[p] <= 1'b1; end
        else begin pst[p*2 +: 2] <= PS_IDLE; cln[p] <= 1'b0; pslv[p] <= 1'b0; if (pslv[p] && !pret[p]) rpr[p] <= 1'b1; end      // AM-31: the aborted product's slot may still consume the references
        pv[p] <= 1'b0;
        if (sv[{p[0], 1'b0}]) sq[{p[0], 1'b0}] <= 1'b1;
        if (sv[{p[0], 1'b1}]) sq[{p[0], 1'b1}] <= 1'b1;
      end
      if (launch_ok[p]) begin
        hu[p] <= pu[p]; hn[p] <= pcl[p];
        pv[p] <= 1'b0; hv[p] <= 1'b1; hk[p] <= 0; hkl[p] <= pk[p]; hm[p] <= pm[p]; hac[p] <= pac[p]; hbc[p] <= pbc[p];
        if (p == 1) hsh <= psh;
        if (!pcl[p]) begin                                    // SINGLE or FIRST: a new slot
          qs = {p[0], wsl[p]};
          su[qs] <= pu[p]; sq[qs] <= 1'b0; snf[qs] <= (ppos[p*2 +: 2] == P_FIRST);
          sv[qs] <= 1'b1; sm[qs] <= pm[p]; sn[qs] <= pn[p]; stag[qs] <= ptag[p]; scd[qs] <= pk[p] + pn[p] - 1'b1; sel[qs] <= 0;
          wsl[p] <= ~wsl[p];
          if (ppos[p*2 +: 2] == P_FIRST) begin psl[p] <= wsl[p]; pslv[p] <= 1'b1; end
        end else begin                                        // CONT or LAST: the product's slot follows the block just launched
          qs = {p[0], psl[p]};
          scd[qs] <= pk[p] + pn[p] - 1'b1; sel[qs] <= 0;
          if (ppos[p*2 +: 2] == P_LAST) begin snf[qs] <= 1'b0; pst[p*2 +: 2] <= PS_FINAL; end
        end
      end
    end
    // ownership: taken when a first product enters the row, released when the row is drained (taking wins)
    for (r_ = 0; r_ < R; r_ = r_ + 1) begin
      if (tokfirst[r_] && en[(r_ >= H) ? 1 : 0]) own[r_] <= 1'b1;
      else if ((row_fire[0] && prow0 == r_) || (row_fire[1] && prow1 == r_)) own[r_] <= 1'b0;
    end
  end
  // exponent maxima of the launched job without references (no reset: written at launch, read only while the slot is valid and does not use references)
  integer p2, r2, c2;                        // loop variables of this block only (shared ones give Yosys conflicting drivers)
  always @(posedge clk) begin
    for (p2 = 0; p2 < 2; p2 = p2 + 1) if (launch_ok[p2] && !pu[p2]) begin      // Stage 4: the snapshot serves work WITHOUT references only
      for (r2 = 0; r2 < R; r2 = r2 + 1)
        sea[{p2[0], wsl[p2]}*R + r2] <= ea_max[pac[p2]*R + r2];
      for (c2 = 0; c2 < C; c2 = c2 + 1)
        seb[{p2[0], wsl[p2]}*C + c2] <= (p2 == 1 && !psh) ? eb_max1[pbc[p2]*C + c2] : eb_max0[pbc[p2]*C + c2];
    end
  end
  // ---------------------------------------------------------------- feeders: the head's stream delayed along rows and columns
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
  // row chain: {valid, element index, rows of the job, A context} as presented to row gi
  wire        xv [0:R-1]; wire [KW:0] xk [0:R-1]; wire [RW:0] xm [0:R-1]; wire xc [0:R-1]; wire xu [0:R-1]; wire xn [0:R-1];      // xu: the job uses references; xn: the block is a CONT or LAST (its first term adds)
  // column chains (one per partition): {valid, element index, B context}
  wire        y0v [0:C-1]; wire [KW:0] y0k [0:C-1]; wire y0c [0:C-1]; wire y0u [0:C-1]; wire y1u [0:C-1];
  wire        y1v [0:C-1]; wire [KW:0] y1k [0:C-1]; wire y1c [0:C-1]; wire y1s [0:C-1];      // partition 1 also carries `shared`
  wire [R-1:0] rv;                           // row gi is being fed (valid and inside the job's rows)
  wire [R-1:0] rc;                           // its A context
  wire [R-1:0] rdeep;                        // ... by a job that also has rows in the lower half
  wire [C-1:0] u0, u0c, u1, u1c, u1s;        // column chain stages valid, their context, shared
  genvar gi, gj;
  generate
    for (gi = 0; gi < R; gi = gi + 1) begin : g_row
      wire        pp   = mode && (gi >= H);                      // partition of the row
      wire [RW:0] lrow = pp ? (gi - H) : gi;
      if (gi == 0) begin : g_head
        assign xv[gi] = hv[0]; assign xk[gi] = hk[0]; assign xm[gi] = hm[0]; assign xc[gi] = hac[0]; assign xu[gi] = hu[0]; assign xn[gi] = hn[0];
      end else begin : g_stage
        reg sv_; reg [KW:0] sk_; reg [RW:0] sm_; reg sc_; reg su_; reg sn_;
        always @(posedge clk or negedge rst_n) if (!rst_n) begin sv_ <= 1'b0; sk_ <= 0; sm_ <= 0; sc_ <= 1'b0; su_ <= 1'b0; sn_ <= 1'b0; end
          else if (mode_flush) sv_ <= 1'b0;
          else if (en[(gi >= H) ? 1 : 0]) begin sv_ <= xv[gi-1]; sk_ <= xk[gi-1]; sm_ <= xm[gi-1]; sc_ <= xc[gi-1]; su_ <= xu[gi-1]; sn_ <= xn[gi-1]; end
        if (gi == H && PART != 0) begin : g_cut
          assign xv[gi] = mode ? hv[1] : sv_; assign xk[gi] = mode ? hk[1] : sk_;
          assign xm[gi] = mode ? hm[1] : sm_; assign xc[gi] = mode ? hac[1] : sc_; assign xu[gi] = mode ? hu[1] : su_; assign xn[gi] = mode ? hn[1] : sn_;
        end else begin : g_thru
          assign xv[gi] = sv_; assign xk[gi] = sk_; assign xm[gi] = sm_; assign xc[gi] = sc_; assign xu[gi] = su_; assign xn[gi] = sn_;
        end
      end
      wire av = xv[gi] && (lrow < xm[gi]);
      assign rv[gi] = av; assign rc[gi] = xc[gi]; assign rdeep[gi] = av && (xm[gi] > H);
      assign tokfirst[gi] = av && (xk[gi] == 0) && !xn[gi];      // only the first term of a SINGLE or FIRST initializes the row and takes its ownership
      assign rowconf[gi] = tokfirst[gi] && own[gi] && !((row_fire[0] && prow0 == gi) || (row_fire[1] && prow1 == gi));
      assign a_h[gi][0] = bundle(bufA[(xc[gi]*R + gi)*KMAX + xk[gi][KW-1:0]], xu[gi] ? rra[(pp ? R : 0) + lrow[RW-1:0]] : ea_max[xc[gi]*R + gi]);
      assign v_h[gi][0] = av;
      assign f_h[gi][0] = (xk[gi] == 0) && !xn[gi];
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
      if (gj == 0) begin : g_head
        assign y0v[gj] = hv[0]; assign y0k[gj] = hk[0]; assign y0c[gj] = hbc[0]; assign y0u[gj] = hu[0];
        assign y1v[gj] = hv[1]; assign y1k[gj] = hk[1]; assign y1c[gj] = hbc[1]; assign y1s[gj] = hsh; assign y1u[gj] = hu[1];
      end else begin : g_stage
        reg s0v; reg [KW:0] s0k; reg s0c; reg s1v; reg [KW:0] s1k; reg s1c; reg s1s; reg s0u, s1u;
        always @(posedge clk or negedge rst_n) if (!rst_n) begin s0v <= 1'b0; s0k <= 0; s0c <= 1'b0; s0u <= 1'b0; end
          else if (enp[0]) begin s0v <= y0v[gj-1]; s0k <= y0k[gj-1]; s0c <= y0c[gj-1]; s0u <= y0u[gj-1]; end
        always @(posedge clk or negedge rst_n) if (!rst_n) begin s1v <= 1'b0; s1k <= 0; s1c <= 1'b0; s1s <= 1'b0; s1u <= 1'b0; end
          else if (enp[1]) begin s1v <= y1v[gj-1]; s1k <= y1k[gj-1]; s1c <= y1c[gj-1]; s1s <= y1s[gj-1]; s1u <= y1u[gj-1]; end
        assign y0v[gj] = s0v; assign y0k[gj] = s0k; assign y0c[gj] = s0c; assign y0u[gj] = s0u;
        assign y1v[gj] = s1v; assign y1k[gj] = s1k; assign y1c[gj] = s1c; assign y1s[gj] = s1s; assign y1u[gj] = s1u;
      end
      assign u0[gj] = y0v[gj]; assign u0c[gj] = y0c[gj]; assign u1[gj] = y1v[gj]; assign u1c[gj] = y1c[gj]; assign u1s[gj] = y1s[gj];
      wire [18:0] top  = bundle(bufB0[(y0c[gj]*KMAX + y0k[gj][KW-1:0])*C + gj], y0u[gj] ? rrb[gj] : eb_max0[y0c[gj]*C + gj]);
      wire [18:0] cut  = y1s[gj] ? bundle(bufB0[(y1c[gj]*KMAX + y1k[gj][KW-1:0])*C + gj], y1u[gj] ? rrb[C + gj] : eb_max0[y1c[gj]*C + gj])
                             : bundle(bufB1[(y1c[gj]*KMAX + y1k[gj][KW-1:0])*C + gj], y1u[gj] ? rrb[C + gj] : eb_max1[y1c[gj]*C + gj]);
      assign b_v[0][gj] = top;
      assign cut_w[gj] = (PART != 0) ? cut : 19'b0;
    end
  endgenerate
  wire [R-1:0] lowmask = {{(R-H){1'b0}}, {H{1'b1}}};
  assign conflict[0] = |(rowconf & (mode ? lowmask : {R{1'b1}}));
  assign conflict[1] = mode && (|(rowconf & ~lowmask));
  // operand contexts in use: named by a staged job, being read by a head, or still being read down the chains
  wire [1:0] st_a0 = {pv[0] && pac[0], pv[0] && !pac[0]} | {hv[0] && hac[0], hv[0] && !hac[0]};      // partition 0's staged / head job, per context
  wire [1:0] st_a1 = {pv[1] && pac[1], pv[1] && !pac[1]} | {hv[1] && hac[1], hv[1] && !hac[1]};
  assign a_use[1:0] = st_a0 | {|(rv & rc & lowmask), |(rv & ~rc & lowmask)};
  // in FULL mode the rows of the lower half belong to partition 0's job from the moment its stream enters the array, if the job
  // has rows there: while the stream is still in the upper rows (a job with k < R / 2 has left the head by then) the lower half
  // is not free either (phase 5.2.2, docs/52)
  assign a_use[3:2] = (mode ? st_a1 : (st_a0 | {|(rdeep & rc & lowmask), |(rdeep & ~rc & lowmask)})) | {|(rv & rc & ~lowmask), |(rv & ~rc & ~lowmask)};
  wire [1:0] st_b0 = {pv[0] && pbc[0], pv[0] && !pbc[0]} | {hv[0] && hbc[0], hv[0] && !hbc[0]} | {|(u0 & u0c), |(u0 & ~u0c)};
  wire [1:0] st_b1 = {pv[1] && pbc[1], pv[1] && !pbc[1]};                                             // staged in partition 1
  wire [1:0] rd_s1 = {|(u1 & u1s & u1c), |(u1 & u1s & ~u1c)};                                         // partition 1 reading B0 (shared)
  wire [1:0] rd_b1 = {|(u1 & ~u1s & u1c), |(u1 & ~u1s & ~u1c)};                                       // partition 1 reading B1
  assign b_use[1:0] = st_b0 | (psh ? st_b1 : 2'b00) | rd_s1;
  assign b_use[3:2] = (psh ? 2'b00 : st_b1) | rd_b1;
  // ---------------------------------------------------------------- drain: converter bank(s), two streams
  // NCB = 1: one bank of C converters; when both partitions have a final row the bank serves one of them per cycle.
  // NCB = 2: partition 1 has a bank of its own; both streams can be valid in one cycle and each has its own bus.
  reg rr;
  // a product's rows are not final before its LAST has launched (snf); a squashed slot is released without being offered
  wire [1:0] want = {sv[slot_d1] && scd[slot_d1] == 0 && dr[1] <= sel[slot_d1] && (!snf[slot_d1] || sq[slot_d1]), sv[slot_d0] && scd[slot_d0] == 0 && dr[0] <= sel[slot_d0] && (!snf[slot_d0] || sq[slot_d0])};
  wire [1:0] sqd = {sq[slot_d1], sq[slot_d0]};                 // the draining job was aborted: its rows are discarded, not offered
  wire [1:0] want_n = want & ~sqd;
  wire g = (want_n == 2'b11) ? rr : want_n[1];                 // partition granted the shared converters this cycle
  always @(posedge clk or negedge rst_n) if (!rst_n) rr <= 1'b0; else if (|(out_valid & out_ready)) rr <= (CARB != 0) ? g : ~g;
  assign prow0 = dr[0];
  assign prow1 = H + dr[1];
  assign out_valid = (NCB == 2) ? want_n : {want_n[1] && g, want_n[0] && !g};
  assign row_fire = (out_valid & out_ready) | (want & sqd);
  wire sela = (NCB == 2) ? 1'b0 : g;                           // the partition bank A serves
  wire [1:0] slot_g = sela ? slot_d1 : slot_d0;
  assign prow = sela ? prow1 : prow0;                          // physical row at bank A
  assign out_row = sela ? dr[1][RW-1:0] : dr[0][RW-1:0];
  assign out_last = (sela ? dr[1] : dr[0]) + 1'b1 == sm[slot_g];
  assign out_tag = stag[slot_g];
  generate
    for (gj = 0; gj < C; gj = gj + 1) begin : g_conv
      reg signed [W-1:0] a_sel; reg [2:0] f_sel; reg [7:0] ea_sel;
      integer r;
      always @* begin
        a_sel = {W{1'b0}}; f_sel = 3'b0; ea_sel = 8'd1;
        for (r = 0; r < R; r = r + 1) if (prow == r) begin
          a_sel = acc_w[r][gj]; f_sel = flg_w[r][gj];
          // reference-using work: the scale is derived directly from the protected references of the partition served (S4C R-5, AM-10)
          ea_sel = !su[slot_g] ? sea[slot_g*R + r] : !sela ? rra[r] : (r >= H) ? rra[R + r - H] : 8'd1;
        end
      end
      wire [7:0] eb_sel = su[slot_g] ? rrb[(sela ? C : 0) + gj] : seb[slot_g*C + gj];
      wire signed [10:0] ebase = $signed({3'b0, ea_sel}) + $signed({3'b0, eb_sel}) - 11'sd268 - S;
      wire [31:0] y;
      win2f32 #(.W(W)) u_conv (.acc(a_sel), .ebase(ebase), .f_nan(f_sel[2]), .f_pinf(f_sel[1]), .f_ninf(f_sel[0]), .y(y));
      assign out_data[gj*32 +: 32] = (gj < sn[slot_g]) ? y : 32'b0;
    end
    if (NCB == 2) begin : g_bank1
      assign out1_row = dr[1][RW-1:0];
      assign out1_last = dr[1] + 1'b1 == sm[slot_d1];
      assign out1_tag = stag[slot_d1];
      for (gj = 0; gj < C; gj = gj + 1) begin : g_conv1
        reg signed [W-1:0] a_sel; reg [2:0] f_sel; reg [7:0] ea_sel;
        integer r;
        always @* begin
          a_sel = {W{1'b0}}; f_sel = 3'b0; ea_sel = 8'd1;
          for (r = H; r < R; r = r + 1) if (prow1 == r) begin a_sel = acc_w[r][gj]; f_sel = flg_w[r][gj]; ea_sel = su[slot_d1] ? rra[R + r - H] : sea[slot_d1*R + r]; end
        end
        wire [7:0] eb_sel = su[slot_d1] ? rrb[C + gj] : seb[slot_d1*C + gj];
        wire signed [10:0] ebase = $signed({3'b0, ea_sel}) + $signed({3'b0, eb_sel}) - 11'sd268 - S;
        wire [31:0] y;
        win2f32 #(.W(W)) u_conv (.acc(a_sel), .ebase(ebase), .f_nan(f_sel[2]), .f_pinf(f_sel[1]), .f_ninf(f_sel[0]), .y(y));
        assign out1_data[gj*32 +: 32] = (gj < sn[slot_d1]) ? y : 32'b0;
      end
    end else begin : g_nobank1
      assign out1_row = out_row; assign out1_last = out_last; assign out1_tag = out_tag; assign out1_data = out_data;
    end
  endgenerate
  // ---------------------------------------------------------------- Stage 3: launch check, slack, reference configuration (docs/226 section 3.2)
  // launch check of the staged job of partition p: every reference of its rows / columns is at least the block maximum of the data loaded
  integer ci, cj; reg [7:0] cmx; reg [7:0] sra [0:1]; reg [7:0] srb [0:1];
  always @* begin
    for (ci = 0; ci < 2; ci = ci + 1) begin
      chk_ok[ci] = 1'b1; sra[ci] = 8'd0; srb[ci] = 8'd0;
      for (cj = 0; cj < R; cj = cj + 1) if ((ci == 0 || cj < H) && cj < pm[ci]) begin
        cmx = ea_max[pac[ci]*R + ((ci == 0) ? cj : (H + cj))];
        if (rra[ci*R + cj] < cmx) chk_ok[ci] = 1'b0; else if (rra[ci*R + cj] - cmx > sra[ci]) sra[ci] = rra[ci*R + cj] - cmx;
      end
      for (cj = 0; cj < C; cj = cj + 1) if (cj < pn[ci]) begin
        cmx = (ci == 1 && !psh) ? eb_max1[pbc[ci]*C + cj] : eb_max0[pbc[ci]*C + cj];
        if (rrb[ci*C + cj] < cmx) chk_ok[ci] = 1'b0; else if (rrb[ci*C + cj] - cmx > srb[ci]) srb[ci] = rrb[ci*C + cj] - cmx;
      end
    end
  end
  // the job that uses the configuration has ended: its last row was accepted (an aborted job ended the configuration at the abort)
  assign pret[0] = row_fire[0] && (dr[0] + 1'b1 == sm[slot_d0]) && pslv[0] && (psl[0] == dsl[0]);
  assign pret[1] = row_fire[1] && (dr[1] + 1'b1 == sm[slot_d1]) && pslv[1] && (psl[1] == dsl[1]);
  assign rret[0] = row_fire[0] && (dr[0] + 1'b1 == sm[slot_d0]) && rpr[0] && (psl[0] == dsl[0]);
  assign rret[1] = row_fire[1] && (dr[1] + 1'b1 == sm[slot_d1]) && rpr[1] && (psl[1] == dsl[1]);
  assign end_ref[0] = row_fire[0] && (dr[0] + 1'b1 == sm[slot_d0]) && su[slot_d0] && !sq[slot_d0];
  assign end_ref[1] = row_fire[1] && (dr[1] + 1'b1 == sm[slot_d1]) && su[slot_d1] && !sq[slot_d1];
  // one configuration action per cycle, decided from the action and the engine's own state; a refused action has no effect
  wire        cp = cf_part;
  wire [1:0]  cs = cp ? cst[3:2] : cst[1:0];
  wire        c_exists = !cp || (mode && (PART != 0));
  wire [RW:0] c_rows = (cp || mode) ? H : R;                   // row range of the partition in the current mode
  wire        c_blocked = abort[cp] || mode_flush || launch_bad[cp] || end_ref[cp] || (acc[cp] && uref[cp]) || ((cp ? ps1 : ps0) == PS_ERROR) || rpr[cp];      // Stage 4: no configuration action in ERROR (AM-8); Stage 4.1 AM-31: none while an aborted product's slot remains
  wire        c_inrange = cf_axis ? (cf_idx < C) : (cf_idx < c_rows);
  wire        c_written = c_inrange && (cf_axis ? wrb[cp*C + cf_idx] : wra[cp*R + cf_idx]);
  wire        w_ok = (cs == CF_EMPTY || cs == CF_OPEN) && c_exists && c_inrange && (cf_val >= 8'd1) && (cf_val <= 8'd254) && !c_written;
  reg         set_ok; integer si;
  always @* begin                                              // the written set is EXACTLY rows 0 .. m - 1 and columns 0 .. n - 1
    set_ok = 1'b1;
    for (si = 0; si < R; si = si + 1) if (wra[cp*R + si] != (si < cf_m)) set_ok = 1'b0;
    for (si = 0; si < C; si = si + 1) if (wrb[cp*C + si] != (si < cf_n)) set_ok = 1'b0;
  end
  wire        k_ok = (cs == CF_OPEN) && c_exists && (cf_m >= 1) && (cf_m <= c_rows) && (cf_n >= 1) && (cf_n <= C) && set_ok;
  wire        l_ok = (cs != CF_INUSE);
  assign cf_ok = !c_blocked && ((cf_op == 2'd1 && w_ok) || (cf_op == 2'd2 && k_ok) || (cf_op == 2'd3 && l_ok));
  assign cf_refused = (cf_op != 2'd0) && !cf_ok;
  assign cfg_state = cst;
  integer fp;
  always @(posedge clk) if (cf_ok && cf_op == 2'd1) begin
    if (cf_axis) rrb[cp*C + cf_idx] <= cf_val; else rra[cp*R + cf_idx] <= cf_val;
  end
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    cst <= 4'b0000; wra <= {(2*R){1'b0}}; wrb <= {(2*C){1'b0}}; cm[0] <= 0; cm[1] <= 0; cn[0] <= 0; cn[1] <= 0; slk_valid <= 2'b00; slk_row <= 16'd0; slk_col <= 16'd0;
  end else begin
    slk_valid <= launch_ok & pu;
    for (fp = 0; fp < 2; fp = fp + 1) begin
      if (launch_ok[fp] && pu[fp]) begin slk_row[fp*8 +: 8] <= sra[fp]; slk_col[fp*8 +: 8] <= srb[fp]; end
      if (abort[fp] || mode_flush || launch_bad[fp] || end_ref[fp]) begin
        cst[fp*2 +: 2] <= CF_EMPTY; wra[fp*R +: R] <= {R{1'b0}}; wrb[fp*C +: C] <= {C{1'b0}};
      end else if (acc[fp] && uref[fp]) cst[fp*2 +: 2] <= CF_INUSE;
      else if (cf_ok && cp == fp) begin
        if (cf_op == 2'd1) begin
          cst[fp*2 +: 2] <= CF_OPEN;
          if (cf_axis) wrb[fp*C + cf_idx] <= 1'b1; else wra[fp*R + cf_idx] <= 1'b1;
        end else if (cf_op == 2'd2) begin cst[fp*2 +: 2] <= CF_COMMITTED; cm[fp] <= cf_m; cn[fp] <= cf_n; end
        else begin cst[fp*2 +: 2] <= CF_EMPTY; wra[fp*R +: R] <= {R{1'b0}}; wrb[fp*C +: C] <= {C{1'b0}}; end
      end
    end
  end
endmodule
