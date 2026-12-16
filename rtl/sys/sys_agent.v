// System-side agent of an L1 port (PE-1.5 stage e, experiment XE5; docs/72 section 1, docs/73). EXPERIMENTAL. A STAND-IN: not a NoC, not a routing fabric,
// not a command processor, not an HBM or external memory controller. It does not know any plan: it executes the operations it is given and reports each one.
//
//   software side   operations (o_*, ready / valid) and responses (r_*, ready / valid, one per accepted operation, with the operation's tag).
//                     0 REFILL   external source -> L1 range [o_addr, + o_words), token o_tok       1 DRAIN    L1 range -> external sink
//                     2 ACQUIRE  3 SEAL  4 RELEASE  5 QUERY   (entry and generation in o_tok; range, writer, readers in o_lo, o_hi, o_wr, o_rdm)
//                     6 FLUSH    flush the L1 port (every operation in flight ends ABORTED)          7 CONFIGURE  window o_lo, o_hi, managing right o_wr[0]
//                   Three classes, each executed in the order given: refills, drains, control (2 to 7). The classes do not wait for one another:
//                   what must wait for what is software's (it holds an operation back until its dependencies are answered).
//                   Response status: 0 OK, 1 ABORTED, 2 REFUSED (a code of docs/39 in r_code), 3 DENIED (ownership, code 8 to 11 in r_code); for a control
//                   operation r_code, r_state, r_gen are the control channel's answer (status 2 with its code when it was refused).
//   L1 side         one port of rtl/l1 (docs/39) with tokens and the region control channel (docs/60); the control answer is taken at `rc_rvalid`.
//   external side   request channel (x_valid / x_ready: direction, words, tag), a data stream in (xi_*, count / take) and a data stream out (xo_*), in request
//                   order per direction; `x_flush`: the external side drops what it holds for this agent (a flush or an L1 reset).
//
//   AUTHORIZATION BEFORE EXTERNAL EFFECT   a data operation first has its L1 request accepted (the authorization of docs/60 clause DA-1); only then is its
//                   external request issued. An operation the L1 refuses has asked nothing of the external side and holds no credit.
//   CREDITS         the right to have one external request outstanding: taken when the external request is accepted, returned when the operation's last word
//                   has moved. CR in all. CRM = 0 FIXED: CR / 2 for refills, the rest for drains. 1 SHARED: one pool. 2 SHARED WITH A RESERVE: one pool, but
//                   the last free credit is kept for the direction that holds none.
//   limits          at most FW refills and FR drains in flight (L1 request accepted, response not yet delivered); queues of OPQ operations per class; RSQ responses.
//   abort           a FLUSH operation, or the L1's reset seen on the port (its flush done without a request of this agent): every operation in flight is
//                   answered ABORTED (one that had completed: OK), the credits are returned, `x_flush` is raised, and the port's flush handshake is done.
// Nothing here orders operations by content, predicts, or retries: a DENIED or REFUSED operation is answered and forgotten; retrying is software's (docs/60 RF-2).
module sys_agent #(parameter WB = 8, parameter NI = 4, parameter NO = 4, parameter OPQ = 4, parameter RSQ = 4, parameter FW = 2, parameter FR = 2, parameter CR = 4, parameter CRM = 1, parameter RSRR = 0,
                   parameter TKW = 7, parameter RW = 3, parameter GW = 4, parameter AW1 = 16, parameter PW = 1, parameter NP = 2, parameter TGW = 8,
                   parameter IW = $clog2(NI + 1), parameter OW = $clog2(NO + 1), parameter QW = (OPQ > 1) ? $clog2(OPQ) : 1, parameter SW = (RSQ > 1) ? $clog2(RSQ) : 1,
                   parameter FWW = (FW > 1) ? $clog2(FW) : 1, parameter FRW = (FR > 1) ? $clog2(FR) : 1, parameter CW = $clog2(CR + 1)) (
  input  wire clk, input wire rst_n,
  // software
  input  wire o_valid, output wire o_ready, input wire [2:0] o_kind, input wire [31:0] o_addr, input wire [15:0] o_words, input wire [TKW-1:0] o_tok, input wire [TGW-1:0] o_tag,
  input  wire [AW1-1:0] o_lo, input wire [AW1-1:0] o_hi, input wire [PW-1:0] o_wr, input wire [NP-1:0] o_rdm,
  output wire r_valid, input wire r_ready, output wire [TGW-1:0] r_tag, output wire [1:0] r_status, output wire [3:0] r_code, output wire [1:0] r_state, output wire [GW-1:0] r_gen,
  // the L1 port
  output wire rq_valid, input wire rq_ready, input wire rq_err, input wire [3:0] rq_code, output wire [31:0] rq_addr, output wire [15:0] rq_words, output wire [TKW-1:0] rq_tok,
  input  wire [IW-1:0] ig_count, input wire [NI*WB*8-1:0] ig_data, output wire [IW-1:0] ig_take,
  output wire wq_valid, input wire wq_ready, input wire wq_err, input wire [3:0] wq_code, output wire [31:0] wq_addr, output wire [15:0] wq_words, output wire [TKW-1:0] wq_tok,
  output wire [7:0] wq_id, output wire [1:0] wq_epoch, input wire [1:0] p_epoch,
  output wire [OW-1:0] eg_count, output wire [NO*WB*8-1:0] eg_data, input wire [OW-1:0] eg_take, input wire k_valid,
  output wire rc_valid, input wire rc_ready, input wire rc_rvalid, input wire rc_err, input wire [3:0] rc_code, input wire [1:0] rc_state, input wire [GW-1:0] rc_gout,
  output wire [1:0] rc_op, output wire [RW-1:0] rc_ent, output wire [AW1-1:0] rc_lo, output wire [AW1-1:0] rc_hi, output wire [PW-1:0] rc_wr, output wire [NP-1:0] rc_rdm, output wire [GW-1:0] rc_gen,
  output wire cfg_valid, output wire [AW1-1:0] cfg_wlo, output wire [AW1-1:0] cfg_whi, output wire cfg_manage, input wire cfg_ok, input wire cfg_err,
  output wire fl_req, input wire fl_done, input wire p_open,
  // external
  output wire x_valid, input wire x_ready, output wire x_dir, output wire [15:0] x_words, output wire [TGW-1:0] x_tag, output wire x_flush,
  input  wire [OW-1:0] xi_count, input wire [NO*WB*8-1:0] xi_data, output wire [OW-1:0] xi_take,
  output wire [IW-1:0] xo_count, output wire [NI*WB*8-1:0] xo_data, input wire [IW-1:0] xo_take,
  // observation: credits held by refills and by drains; operations in flight; an operation waits for a credit; for a place in the response queue
  output wire [CW-1:0] o_crw, output wire [CW-1:0] o_crr, output wire [FWW:0] o_fw, output wire [FRW:0] o_fr, output wire o_wcred, output wire o_wresp
);
  generate if (OPQ < 1 || RSQ < 2 || FW < 1 || FR < 1 || CR < 1 || (CRM == 0 && CR < 2) || (CRM == 2 && CR < 2) || CRM > 2 || NP < 1) begin : g_illegal PE_ILLEGAL_PARAMETERS_sys_agent u(); end endgenerate
  localparam [1:0] ST_OK = 2'd0, ST_AB = 2'd1, ST_REF = 2'd2, ST_DEN = 2'd3;
  // ---------------------------------------------------------------- the three operation queues
  localparam OB = 3 + 32 + 16 + TKW + TGW + 2 * AW1 + PW + NP;
  wire [OB-1:0] o_all = {o_rdm, o_wr, o_hi, o_lo, o_tag, o_tok, o_words, o_addr, o_kind};
  wire [1:0] o_cls = (o_kind == 3'd0) ? 2'd0 : (o_kind == 3'd1) ? 2'd1 : 2'd2;
  reg [OB-1:0] q [0:3*OPQ-1]; reg [QW-1:0] qh [0:2]; reg [QW-1:0] qt [0:2]; reg [QW:0] qn [0:2];
  assign o_ready = rst_n && (qn[o_cls] != OPQ);
  wire push = o_valid && o_ready;
  wire [OB-1:0] hw = q[0*OPQ + qh[0]], hr = q[1*OPQ + qh[1]], hc = q[2*OPQ + qh[2]];      // the oldest refill, drain, control operation
  // fields of an operation record
  `define K(x) x[2:0]
  `define A(x) x[34:3]
  `define N(x) x[50:35]
  `define T(x) x[51 +: TKW]
  `define G(x) x[51+TKW +: TGW]
  `define LO(x) x[51+TKW+TGW +: AW1]
  `define HI(x) x[51+TKW+TGW+AW1 +: AW1]
  `define WR(x) x[51+TKW+TGW+2*AW1 +: PW]
  `define RD(x) x[51+TKW+TGW+2*AW1+PW +: NP]
  // ---------------------------------------------------------------- operations in flight, per direction: a table in order
  //   [rs, xr) data done or acknowledged: waiting for the response   [xr .. dt) ...   positions: rs <= ak <= dt <= xr <= tl (refills); rs <= dt <= xr <= tl (drains)
  reg [TGW-1:0] wt [0:FW-1]; reg [15:0] wn [0:FW-1]; reg [FWW-1:0] w_rs, w_ak, w_dt, w_xr, w_tl; reg [FWW:0] wc_all, wc_ak, wc_dt, wc_xr;      // counts from rs: to tl, to ak, to dt, to xr
  reg [TGW-1:0] rt [0:FR-1]; reg [15:0] rn [0:FR-1]; reg [FRW-1:0] r_rs, r_dt, r_xr, r_tl; reg [FRW:0] rc_all, rc_dt, rc_xr;
  reg [15:0] w_rem, r_rem;                              // words of the data-phase head still to move
  reg [CW-1:0] crw, crr;                                // credits held
  reg ab;                                               // the abort sweep
  function [FWW-1:0] nw; input [FWW-1:0] x; begin nw = (x == FW - 1) ? {FWW{1'b0}} : x + 1'b1; end endfunction
  function [FRW-1:0] nr; input [FRW-1:0] x; begin nr = (x == FR - 1) ? {FRW{1'b0}} : x + 1'b1; end endfunction
  // refusal of a data operation at its L1 request: answered from a holding place (one per direction)
  reg hw_v, hr_v; reg [TGW-1:0] hw_t, hr_t; reg [1:0] hw_s, hr_s; reg [3:0] hw_c, hr_c;
  // ---------------------------------------------------------------- stage A: the L1 request (the authorization)
  assign wq_valid = rst_n && !ab && p_open && (qn[0] != 0) && (wc_all != FW) && !hw_v;
  assign wq_addr = `A(hw); assign wq_words = `N(hw); assign wq_tok = `T(hw); assign wq_id = {{(8-TGW){1'b0}}, `G(hw)}; assign wq_epoch = p_epoch;
  assign rq_valid = rst_n && !ab && p_open && (qn[1] != 0) && (rc_all != FR) && !hr_v;
  assign rq_addr = `A(hr); assign rq_words = `N(hr); assign rq_tok = `T(hr);
  wire w_fire = wq_valid && wq_ready, r_fire = rq_valid && rq_ready;
  wire w_auth = w_fire && !wq_err, r_auth = r_fire && !rq_err;
  // ---------------------------------------------------------------- stage B: the external request, with a credit
  wire [CW:0] ctot = {1'b0, crw} + {1'b0, crr};
  wire w_cok = (CRM == 0) ? (crw < CR / 2) : (CRM == 1) ? (ctot < CR) : ({1'b0, ctot} + 1'b1 + ((crr == 0) ? 1'b1 : 1'b0) <= CR);
  wire r_cok = (CRM == 0) ? (crr < CR - CR / 2) : (CRM == 1) ? (ctot < CR) : ({1'b0, ctot} + 1'b1 + ((crw == 0) ? 1'b1 : 1'b0) <= CR);
  wire w_want = (wc_xr != wc_all), r_want = (rc_xr != rc_all);      // an authorized operation without its external request
  reg xrr;                                              // which direction asked last (the two alternate when both can go)
  wire w_can = w_want && w_cok, r_can = r_want && r_cok;
  wire x_sel = (w_can && r_can) ? xrr : r_can;          // 0 refill, 1 drain
  assign x_valid = rst_n && !ab && (w_can || r_can); assign x_dir = x_sel; assign x_words = x_sel ? rn[r_xr] : wn[w_xr]; assign x_tag = x_sel ? rt[r_xr] : wt[w_xr];
  wire x_fire = x_valid && x_ready;
  assign o_wcred = !ab && ((w_want && !w_cok) || (r_want && !r_cok));
  // ---------------------------------------------------------------- stage C: the data
  wire w_data = (wc_dt != wc_xr);                       // a refill with its external request granted: its words pass from the external stream to the L1
  wire [OW-1:0] w_lim = (w_rem < xi_count) ? w_rem[OW-1:0] : xi_count;
  assign eg_count = (w_data && !ab) ? w_lim : {OW{1'b0}}; assign eg_data = xi_data; assign xi_take = (eg_take < eg_count) ? eg_take : eg_count;
  wire w_last = w_data && !ab && ({{(16-OW){1'b0}}, xi_take} == w_rem) && (w_rem != 16'd0);
  wire r_data = (rc_dt != rc_xr);
  wire [IW-1:0] r_lim = (r_rem < ig_count) ? r_rem[IW-1:0] : ig_count;
  assign xo_count = (r_data && !ab) ? r_lim : {IW{1'b0}}; assign xo_data = ig_data; assign ig_take = (xo_take < xo_count) ? xo_take : xo_count;
  wire r_last = r_data && !ab && ({{(16-IW){1'b0}}, ig_take} == r_rem) && (r_rem != 16'd0);
  // ---------------------------------------------------------------- stage D: acknowledgment (refills), then the responses
  wire w_ack = k_valid && (wc_ak != wc_dt);             // the L1 acknowledges in order: the oldest refill whose words have all moved (also in the first cycle of an abort, in which the port is still open: that refill is complete)
  // control
  reg c_wait, c_fl; wire [2:0] ck = `K(hc);
  wire c_is_rc = (ck >= 3'd2 && ck <= 3'd5);
  reg hc_v; reg [TGW-1:0] hc_t; reg [1:0] hc_s, hc_st; reg [3:0] hc_c; reg [GW-1:0] hc_g;
  assign rc_valid = rst_n && !ab && p_open && (qn[2] != 0) && c_is_rc && !c_wait && !hc_v;
  assign rc_op = ck[1:0] - 2'd2; assign rc_ent = `T(hc); assign rc_gen = hc[51 + RW +: GW]; assign rc_lo = `LO(hc); assign rc_hi = `HI(hc); assign rc_wr = `WR(hc); assign rc_rdm = `RD(hc);
  wire c_acc = rc_valid && rc_ready; wire c_ans = rc_rvalid && (c_wait || c_acc);
  assign cfg_valid = rst_n && !ab && (qn[2] != 0) && (ck == 3'd7) && !hc_v; assign cfg_wlo = `LO(hc); assign cfg_whi = `HI(hc); assign cfg_manage = hc[51+TKW+TGW+2*AW1];
  wire c_cfg = cfg_valid && (cfg_ok || cfg_err);
  wire c_flush = (qn[2] != 0) && (ck == 3'd6) && !hc_v && !ab && !c_fl;      // a FLUSH operation at the head: the abort sweep starts
  // the L1's reset seen on the port: its flush is done although this agent did not ask (docs/39 FL-5)
  reg fq, opq_; wire l1rst = fl_done && !fq && opq_;
  assign fl_req = fq; assign x_flush = ab;
  wire c_abt = (l1rst && !ab) && (c_wait || (c_acc && !c_ans));
  wire sweep_done = ab && (wc_all == 0) && (rc_all == 0) && !hw_v && !hr_v && fl_done;
  // ---------------------------------------------------------------- the response queue; one response enters per cycle
  reg [TGW+2+4+2+GW-1:0] rs [0:RSQ-1]; reg [SW-1:0] rsh, rst_; reg [SW:0] rsn;
  wire rs_room = (rsn != RSQ);
  wire w_done_head = (wc_all != 0) && (ab || wc_ak != 0);            // the oldest refill in flight can be answered: acknowledged, or aborted
  wire r_done_head = (rc_all != 0) && (ab || rc_dt != 0);
  // priority: control answer, refusals, refill, drain
  // RSRR = 0 (stage e, the reference): a fixed order: control answer, refusals, refill, drain. A stream of control answers and refusals can then keep a finished
  //   refill's or drain's response waiting without bound (found by the progress lemmas of stage f: formal/pe1_5d.py, group prog).
  // RSRR = 1 (stage f): round robin over the five sources from the one after the source served last: a source that is ready waits at most 4 cycles with room.
  reg [2:0] s_p; wire [4:0] s_av = {r_done_head, w_done_head, hr_v, hw_v, hc_v};
  reg [4:0] s_oh; integer si; reg [3:0] sx;
  always @* begin
    s_oh = 5'd0;
    if (RSRR != 0) begin for (si = 4; si >= 0; si = si - 1) begin sx = {1'b0, s_p} + si[3:0]; if (sx >= 4'd5) sx = sx - 4'd5; if (s_av[sx[2:0]]) s_oh = 5'd1 << sx[2:0]; end end
    else s_oh = s_av[0] ? 5'd1 : s_av[1] ? 5'd2 : s_av[2] ? 5'd4 : s_av[3] ? 5'd8 : s_av[4] ? 5'd16 : 5'd0;
  end
  wire s_c = s_oh[0], s_hw = s_oh[1], s_hr = s_oh[2], s_w = s_oh[3], s_r = s_oh[4];
  wire s_any = rs_room && (|s_oh);
  wire [1:0] w_st = (wc_ak != 0 || w_ack) ? ST_OK : ST_AB,      // (an acknowledgment of this very cycle counts)
             r_st = (rc_dt != 0) ? ST_OK : ST_AB;
  wire [TGW+2+4+2+GW-1:0] s_rec = s_c ? {hc_g, hc_st, hc_c, hc_s, hc_t} : s_hw ? {{GW{1'b0}}, 2'd0, hw_c, hw_s, hw_t} : s_hr ? {{GW{1'b0}}, 2'd0, hr_c, hr_s, hr_t} :
                                  s_w ? {{GW{1'b0}}, 2'd0, 4'd0, w_st, wt[w_rs]} : {{GW{1'b0}}, 2'd0, 4'd0, r_st, rt[r_rs]};
  assign r_valid = rst_n && (rsn != 0); assign {r_gen, r_state, r_code, r_status, r_tag} = rs[rsh];
  wire r_pop = r_valid && r_ready;
  assign o_wresp = !rs_room && (s_c || hw_v || hr_v || w_done_head || r_done_head);
  assign o_crw = crw; assign o_crr = crr; assign o_fw = wc_all; assign o_fr = rc_all;
  wire w_resp = s_any && s_w, r_resp = s_any && s_r;
  integer i;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    for (i = 0; i < 3; i = i + 1) begin qh[i] <= {QW{1'b0}}; qt[i] <= {QW{1'b0}}; qn[i] <= {(QW+1){1'b0}}; end
    w_rs <= 0; w_ak <= 0; w_dt <= 0; w_xr <= 0; w_tl <= 0; wc_all <= 0; wc_ak <= 0; wc_dt <= 0; wc_xr <= 0; r_rs <= 0; r_dt <= 0; r_xr <= 0; r_tl <= 0; rc_all <= 0; rc_dt <= 0; rc_xr <= 0;
    w_rem <= 16'd0; r_rem <= 16'd0; crw <= {CW{1'b0}}; crr <= {CW{1'b0}}; ab <= 1'b0; hw_v <= 1'b0; hr_v <= 1'b0; hc_v <= 1'b0; c_wait <= 1'b0; c_fl <= 1'b0; xrr <= 1'b0; fq <= 1'b0; opq_ <= 1'b0;
    rsh <= {SW{1'b0}}; rst_ <= {SW{1'b0}}; rsn <= {(SW+1){1'b0}}; s_p <= 3'd0;
  end else begin
    opq_ <= p_open;
    // the operation queues
    if (push) begin q[o_cls*OPQ + qt[o_cls]] <= o_all; qt[o_cls] <= (qt[o_cls] == OPQ - 1) ? {QW{1'b0}} : qt[o_cls] + 1'b1; end
    begin : pops
      reg [2:0] pp; pp = {(c_ans || c_cfg || (c_fl && sweep_done) || c_abt), r_fire, w_fire};
      for (i = 0; i < 3; i = i + 1) begin
        if (pp[i]) qh[i] <= (qh[i] == OPQ - 1) ? {QW{1'b0}} : qh[i] + 1'b1;
        qn[i] <= qn[i] + ((push && o_cls == i) ? 1'b1 : 1'b0) - (pp[i] ? 1'b1 : 1'b0);
      end
    end
    // stage A
    if (w_fire && wq_err) begin hw_v <= 1'b1; hw_t <= `G(hw); hw_s <= wq_code[3] ? ST_DEN : ST_REF; hw_c <= wq_code; end
    if (r_fire && rq_err) begin hr_v <= 1'b1; hr_t <= `G(hr); hr_s <= rq_code[3] ? ST_DEN : ST_REF; hr_c <= rq_code; end
    if (w_auth) begin wt[w_tl] <= `G(hw); wn[w_tl] <= `N(hw); w_tl <= nw(w_tl); end
    if (r_auth) begin rt[r_tl] <= `G(hr); rn[r_tl] <= `N(hr); r_tl <= nr(r_tl); end
    // stage B
    if (x_fire) begin
      xrr <= !x_sel;
      if (!x_sel) begin if (wc_dt == wc_xr) w_rem <= wn[w_xr]; w_xr <= nw(w_xr); end      // it becomes the data-phase head at once if none is
      else begin if (rc_dt == rc_xr) r_rem <= rn[r_xr]; r_xr <= nr(r_xr); end
    end
    // stage C
    if (w_data && !ab) begin
      if (w_last) begin w_dt <= nw(w_dt); if (wc_dt + 1'b1 != wc_xr + ((x_fire && !x_sel) ? 1'b1 : 1'b0)) w_rem <= wn[nw(w_dt)]; else w_rem <= 16'd0; end
      else w_rem <= w_rem - {{(16-OW){1'b0}}, xi_take};
    end
    if (r_data && !ab) begin
      if (r_last) begin r_dt <= nr(r_dt); if (rc_dt + 1'b1 != rc_xr + ((x_fire && x_sel) ? 1'b1 : 1'b0)) r_rem <= rn[nr(r_dt)]; else r_rem <= 16'd0; end
      else r_rem <= r_rem - {{(16-IW){1'b0}}, ig_take};
    end
    // a refill whose external request is granted in the cycle its predecessor's last word moves, or when no refill is in its data phase: its length is loaded above;
    // the case "granted now, and the head finishes now" loads it here
    if (x_fire && !x_sel && w_last && wc_dt + 1'b1 == wc_xr) w_rem <= wn[w_xr];
    if (x_fire && x_sel && r_last && rc_dt + 1'b1 == rc_xr) r_rem <= rn[r_xr];
    if (w_ack) w_ak <= nw(w_ak);
    // the counts (positions from the oldest in flight)
    wc_all <= wc_all + (w_auth ? 1'b1 : 1'b0) - (w_resp ? 1'b1 : 1'b0);
    wc_xr <= wc_xr + ((x_fire && !x_sel) ? 1'b1 : 1'b0) - ((w_resp && wc_xr != 0) ? 1'b1 : 1'b0);
    wc_dt <= wc_dt + (w_last ? 1'b1 : 1'b0) - ((w_resp && wc_dt != 0) ? 1'b1 : 1'b0);
    wc_ak <= wc_ak + (w_ack ? 1'b1 : 1'b0) - ((w_resp && (wc_ak != 0 || w_ack)) ? 1'b1 : 1'b0);
    rc_all <= rc_all + (r_auth ? 1'b1 : 1'b0) - (r_resp ? 1'b1 : 1'b0);
    rc_xr <= rc_xr + ((x_fire && x_sel) ? 1'b1 : 1'b0) - ((r_resp && rc_xr != 0) ? 1'b1 : 1'b0);
    rc_dt <= rc_dt + (r_last ? 1'b1 : 1'b0) - ((r_resp && rc_dt != 0) ? 1'b1 : 1'b0);
    if (w_resp) w_rs <= nw(w_rs);
    if (r_resp) r_rs <= nr(r_rs);
    // credits: taken at the external request, returned with the last word
    crw <= crw + ((x_fire && !x_sel) ? 1'b1 : 1'b0) - (w_last ? 1'b1 : 1'b0);
    crr <= crr + ((x_fire && x_sel) ? 1'b1 : 1'b0) - (r_last ? 1'b1 : 1'b0);
    // control
    if (c_acc && !c_ans) c_wait <= 1'b1;
    if (c_ans) begin c_wait <= 1'b0; hc_v <= 1'b1; hc_t <= `G(hc); hc_s <= rc_err ? ST_REF : ST_OK; hc_c <= rc_code; hc_st <= rc_state; hc_g <= rc_gout; end
    if (c_cfg) begin hc_v <= 1'b1; hc_t <= `G(hc); hc_s <= cfg_err ? ST_REF : ST_OK; hc_c <= cfg_err ? 4'd15 : 4'd0; hc_st <= 2'd0; hc_g <= {GW{1'b0}}; end
    // the responses
    if (s_any) begin
      rs[rst_] <= s_rec; rst_ <= (rst_ == RSQ - 1) ? {SW{1'b0}} : rst_ + 1'b1;
      if (s_c) hc_v <= 1'b0;
      if (s_hw) hw_v <= 1'b0;
      if (s_hr) hr_v <= 1'b0;
    end
    if (s_any) s_p <= s_oh[0] ? 3'd1 : s_oh[1] ? 3'd2 : s_oh[2] ? 3'd3 : s_oh[3] ? 3'd4 : 3'd0;
    if (r_pop) rsh <= (rsh == RSQ - 1) ? {SW{1'b0}} : rsh + 1'b1;
    rsn <= rsn + (s_any ? 1'b1 : 1'b0) - (r_pop ? 1'b1 : 1'b0);
    // abort: a FLUSH operation, or the L1's reset
    if (c_flush || (l1rst && !ab)) begin
      ab <= 1'b1; fq <= 1'b1; c_fl <= c_flush && !l1rst; c_wait <= 1'b0;      // an abort that an L1 reset starts does not serve a FLUSH operation that reaches the head in the same cycle: it is done afterwards
      // what is in flight ends: nothing more moves; the credits are returned; positions collapse so that only "acknowledged" (OK) and the rest (ABORTED) remain
      crw <= {CW{1'b0}}; crr <= {CW{1'b0}}; w_rem <= 16'd0; r_rem <= 16'd0;
      wc_xr <= wc_all + (w_auth ? 1'b1 : 1'b0) - (w_resp ? 1'b1 : 1'b0);
      // the position pointers of the stages go to the end of the table: what is in it is finished, one way or the other, and the next operation starts behind it
      w_xr <= w_auth ? nw(w_tl) : w_tl; w_dt <= w_auth ? nw(w_tl) : w_tl; w_ak <= w_auth ? nw(w_tl) : w_tl;
      rc_xr <= rc_all + (r_auth ? 1'b1 : 1'b0) - (r_resp ? 1'b1 : 1'b0); r_xr <= r_auth ? nr(r_tl) : r_tl; r_dt <= r_auth ? nr(r_tl) : r_tl;
      // a control operation whose answer is awaited is answered ABORTED (the L1's reset cancelled it; it is not issued again: retrying is software's)
      if (c_abt) begin hc_v <= 1'b1; hc_t <= `G(hc); hc_s <= ST_AB; hc_c <= 4'd0; hc_st <= 2'd0; hc_g <= {GW{1'b0}}; end
    end
    if (sweep_done) begin
      ab <= 1'b0; fq <= 1'b0; c_fl <= 1'b0;
      if (c_fl) begin hc_v <= 1'b1; hc_t <= `G(hc); hc_s <= ST_OK; hc_c <= 4'd0; hc_st <= 2'd0; hc_g <= {GW{1'b0}}; end
    end
  end
  `undef K
  `undef A
  `undef N
  `undef T
  `undef G
  `undef LO
  `undef HI
  `undef WR
  `undef RD
`ifdef FORMAL_AGT
  // PE-1.5 stage e (formal/pe1_5d.py, group agent; docs/72: FE4, FE6). An inductive invariant with EVERY input free: the software, the L1 port (readies, refusals with
  // any code, words, acknowledgments, control answers at any time, flush done and open in any pattern) and the external service. Nothing is assumed.
  //   A1  FE4, CREDIT CONSERVATION: the credits held by refills are exactly the refills whose external request is granted and whose words have not all moved; the
  //       same for drains; never more than CR in all (FIXED: never more than its share per direction); none is held during an abort. So no credit is counted
  //       twice and none is lost over a completion, a refusal, a flush or an L1 reset
  //   A2  the stages of the operations in flight are ordered: acknowledged <= words moved <= external request granted <= authorized <= the limit
  //   A3  FE6, OPERATION CONSERVATION: operations taken = responses formed + operations queued + in flight + refusals and control answers waiting for their place
  //   A4  AUTHORIZATION BEFORE EXTERNAL EFFECT: an external request is offered only for an operation whose L1 request was accepted and that has none; a refused
  //       operation takes no credit (the credits change only at an external grant and at a last word)
  //   A5  the queues: never more than their capacity; pointers and counts agree
  reg f_init = 1'b1; always @(posedge clk) f_init <= 1'b0;
  always @(*) if (f_init) assume (!rst_n); else assume (rst_n);
  reg [7:0] f_in, f_out; reg f_pv; reg [CW-1:0] f_crw, f_crr; reg f_xw, f_xr, f_wl, f_rl, f_ab0;
  always @(posedge clk) if (!rst_n) begin f_in <= 8'd0; f_out <= 8'd0; f_pv <= 1'b0; end else begin
    f_in <= f_in + (push ? 8'd1 : 8'd0); f_out <= f_out + (s_any ? 8'd1 : 8'd0);
    f_pv <= 1'b1; f_crw <= crw; f_crr <= crr; f_xw <= x_fire && !x_sel; f_xr <= x_fire && x_sel; f_wl <= w_last; f_rl <= r_last; f_ab0 <= c_flush || (l1rst && !ab);
  end
  wire [7:0] f_held = {{(7-QW){1'b0}}, qn[0]} + {{(7-QW){1'b0}}, qn[1]} + {{(7-QW){1'b0}}, qn[2]} + {{(7-FWW){1'b0}}, wc_all} + {{(7-FRW){1'b0}}, rc_all} + {7'd0, hw_v} + {7'd0, hr_v} + {7'd0, hc_v};
  always @(*) if (!f_init) begin
    // A1
    if (!ab) begin assert ({1'b0, crw} == wc_xr - wc_dt); assert ({1'b0, crr} == rc_xr - rc_dt); end else assert (crw == 0 && crr == 0);
    assert ({1'b0, crw} + {1'b0, crr} <= CR);
    if (CRM == 0) assert (crw <= CR / 2 && crr <= CR - CR / 2);
    // A2
    assert (wc_ak <= wc_dt && wc_dt <= wc_xr && wc_xr <= wc_all && wc_all <= FW);
    assert (rc_dt <= rc_xr && rc_xr <= rc_all && rc_all <= FR);
    if (ab) assert (wc_xr == wc_all && rc_xr == rc_all);      // during the sweep nothing waits for an external request any more
    // A3
    assert (f_in - f_out == f_held);
    // A4
    if (x_valid) assert (!ab && (x_sel ? (rc_xr != rc_all) : (wc_xr != wc_all)));
    if (f_pv && !f_ab0 && !ab) begin assert (crw == f_crw + (f_xw ? 1'b1 : 1'b0) - (f_wl ? 1'b1 : 1'b0)); assert (crr == f_crr + (f_xr ? 1'b1 : 1'b0) - (f_rl ? 1'b1 : 1'b0)); end
    // A5
    assert (qn[0] <= OPQ && qn[1] <= OPQ && qn[2] <= OPQ && rsn <= RSQ && qh[0] < OPQ && qh[1] < OPQ && qh[2] < OPQ && rsh < RSQ && rst_ < RSQ);
    assert ((({4'd0, rsh} + {4'd0, rsn}) % RSQ) == {4'd0, rst_});
    assert (!(c_wait && hc_v)); assert (s_p < 3'd5);
    for (i = 0; i < 3; i = i + 1) assert ((({4'd0, qh[i]} + {4'd0, qn[i]}) % OPQ) == {4'd0, qt[i]} && qt[i] < OPQ);
    if (c_wait) assert (qn[2] != 0 && c_is_rc && !ab);          // a control answer is awaited only for the control operation at the head, and not during an abort
    if (c_fl) assert (ab && qn[2] != 0 && ck == 3'd6 && !c_wait && !hc_v);      // an abort a FLUSH operation started: that operation is at the head until the sweep is done
    if (ab) assert (fq);
    // reachability
    cover (s_any && s_w && w_st == ST_OK); cover (s_any && s_r && r_st == ST_OK); cover (s_any && s_hw && hw_s == ST_DEN); cover (s_any && s_hr && hr_s == ST_REF);
    cover (s_any && s_w && w_st == ST_AB); cover (s_any && s_c && hc_s == ST_AB); cover (o_wcred); cover (o_wresp); cover (sweep_done && c_fl); cover (l1rst && !ab && wc_all != 0);
    cover (crw + crr == CR); cover (x_fire && w_last); cover (w_ack && ab);
  end
`ifdef FORMAL_AGT_PROG
  // BOUNDED PROGRESS under cooperation (docs/73 section 2.4: X1, S1, a cooperative port; a bounded check from reset, NOT a liveness proof): while the agent holds
  // anything, a response is formed at least every PROGN + 1 cycles. The parties cooperate: the L1 answers every request in its cycle (accepting or refusing, free),
  // has read words ready, takes write words, acknowledges a refill the cycle after its last word, answers a control operation two cycles after accepting it, a
  // configuration at once, and completes a flush one cycle after the request; the external service grants at once and moves words at once; software takes responses.
  localparam PROGN = `FORMAL_AGT_PROG;
  reg f_flq, f_c1, f_c2; reg [5:0] f_stall;
  always @(posedge clk) if (!rst_n) begin f_flq <= 1'b0; f_c1 <= 1'b0; f_c2 <= 1'b0; f_stall <= 6'd0; end else begin
    f_flq <= fl_req; f_c1 <= c_acc; f_c2 <= f_c1; f_stall <= (f_held != 0 && !s_any) ? f_stall + 6'd1 : 6'd0;
  end
  always @(*) if (!f_init) begin
    assume (rq_ready && wq_ready && rc_ready && x_ready && r_ready && !cfg_err && cfg_ok == cfg_valid);
    assume (fl_done == f_flq && p_open == (!fl_req && !f_flq));
    assume (rc_rvalid == f_c2 && k_valid == (wc_ak != wc_dt));
    assume (xi_count != 0 && eg_take == eg_count && ig_count != 0 && xo_take == xo_count);
    if (o_valid && o_kind <= 3'd1) assume (o_words >= 16'd1 && o_words <= 16'd3);
    assert (f_stall <= PROGN);
    cover (f_stall == PROGN);
    cover (f_stall == 6'd1); cover (f_stall == 6'd2); cover (f_stall == 6'd3); cover (f_stall == 6'd4); cover (f_stall == 6'd5); cover (f_stall == 6'd6); cover (f_stall == 6'd7);      // stage f: which stalls are reachable at all
  end
`endif
`ifdef FORMAL_AGT_LEM
  // PE-1.5 stage f (docs/77 section 5; formal/pe1_5d.py, group prog): LOCAL PROGRESS LEMMAS of the agent, each by induction. They are CONDITIONAL statements: every
  // lemma names the environmental assumption it needs (none, for most), and the assumptions are switched on one by one by FORMAL_AGT_LEM bits so that no lemma is
  // proved under an assumption it does not name. Unconditional SAFETY is the block above (A1 to A5) and assumes nothing.
  //   G1  (L-zero) a data phase can always move: while a refill (drain) is in its data phase and there is no abort, words remain to be moved
  //   G2  (no assumption) the external request alternates: a direction that can go and whose request the service would take is not passed over twice running
  //   G3  (X-data, L-data) in its data phase a refill (drain) moves at least one word per cycle: its data phase lasts at most its length in cycles
  //   G5  (no assumption; RSRR = 1) responses: a finished refill, a finished drain, a refusal or a control answer is passed over in at most GB = 4 cycles in which the
  //       response queue has room. With RSRR = 0 (the fixed order) there is NO such bound for a refill or a drain: the expected counterexample
  //   G7  (no assumption) the abort sweep forms one response in every cycle with room while anything is in flight or held, and nothing new is authorized during it
  localparam GL = `FORMAL_AGT_LEM;      // bit 0: assume X-data and L-data (for G3)
  localparam GB = `FORMAL_AGT_GB;       // the bound tried for G5
  reg [15:0] f_wph, f_rph; reg [3:0] f_g [0:4]; reg f_xpw, f_xpr; integer fg;
  function [FWW-1:0] f_wi; input integer j; integer t; begin t = w_rs + j; if (t >= FW) t = t - FW; f_wi = t[FWW-1:0]; end endfunction      // the j-th refill in flight, from the oldest
  function [FRW-1:0] f_ri; input integer j; integer t; begin t = r_rs + j; if (t >= FR) t = t - FR; f_ri = t[FRW-1:0]; end endfunction
  function [3:0] f_dist; input [2:0] src; begin f_dist = (src >= s_p) ? {1'b0, src} - {1'b0, s_p} : {1'b0, src} + 4'd5 - {1'b0, s_p}; end endfunction      // places from the pointer to a source
  always @(posedge clk) if (!rst_n) begin f_wph <= 16'd0; f_rph <= 16'd0; for (fg = 0; fg < 5; fg = fg + 1) f_g[fg] <= 4'd0; f_xpw <= 1'b0; f_xpr <= 1'b0; end else begin
    f_wph <= (w_data && !ab && !w_last) ? f_wph + 16'd1 : 16'd0; f_rph <= (r_data && !ab && !r_last) ? f_rph + 16'd1 : 16'd0;      // cycles of the current data phase so far
    for (fg = 0; fg < 5; fg = fg + 1) f_g[fg] <= (s_av[fg] && rs_room && !s_oh[fg]) ? ((f_g[fg] == 4'd15) ? 4'd15 : f_g[fg] + 4'd1) : 4'd0;      // cycles with room in which a ready source was passed over
    f_xpw <= w_can && x_ready && !(x_fire && !x_sel); f_xpr <= r_can && x_ready && !(x_fire && x_sel);      // passed over although it could go
  end
  always @(*) if (!f_init) begin
    if (GL & 1) assume (xi_count != 0 && eg_take == eg_count && ig_count != 0 && xo_take == xo_count);
    // L-zero, ASSUMED for G1 (a guarantee of the L1's guard, docs/39 code 1): the L1 never accepts a request of zero words. Without it a zero-length operation is
    // authorized and its data phase never ends: the agent does not check the length itself
    if (w_fire && wq_words == 16'd0) assume (wq_err);
    if (r_fire && rq_words == 16'd0) assume (rq_err);
    // G1
    if (w_data && !ab) assert (w_rem != 16'd0);
    if (r_data && !ab) assert (r_rem != 16'd0);
    // what makes G1 inductive: outside an abort the stage pointers are the oldest entry plus the stage counts, and every operation in flight has a length
    if (!ab) begin
      assert (f_wi(wc_xr) == w_xr);
      assert (f_wi(wc_dt) == w_dt);
      assert (f_wi(wc_all) == w_tl && w_rs < FW);
      assert (f_ri(rc_xr) == r_xr && f_ri(rc_dt) == r_dt && f_ri(rc_all) == r_tl && r_rs < FR);
      for (fg = 0; fg < FW; fg = fg + 1) if (fg < wc_all) assert (wn[f_wi(fg)] != 16'd0);
      for (fg = 0; fg < FR; fg = fg + 1) if (fg < rc_all) assert (rn[f_ri(fg)] != 16'd0);
    end
    else begin      // during an abort the stage pointers stand at the end of the table (nothing more moves); the table's end is still the oldest entry plus the number in flight
      assert (w_xr == w_tl && w_dt == w_tl && f_wi(wc_all) == w_tl && w_rs < FW);
      assert (r_xr == r_tl && r_dt == r_tl && f_ri(rc_all) == r_tl && r_rs < FR);
    end
    // G2
    if (f_xpw && w_can && x_ready) assert (x_fire && !x_sel);
    if (f_xpr && r_can && x_ready) assert (x_fire && x_sel);
    // G3
    if (GL & 1) begin
      if (w_data && !ab) assert (xi_take != 0);
      if (r_data && !ab) assert (ig_take != 0);
    end
    // G5
    for (fg = 0; fg < 5; fg = fg + 1) begin
      assert (f_g[fg] <= GB);
      if (RSRR != 0 && f_g[fg] != 4'd0) assert (f_g[fg] + f_dist(fg[2:0]) <= 4'd4);      // what makes the bound inductive: a passed-over source is that much nearer to the pointer
    end
    // G7
    if (ab && rs_room && (wc_all != 0 || rc_all != 0 || hw_v || hr_v || hc_v)) assert (s_any);
    if (ab) assert (!wq_valid && !rq_valid && !rc_valid && !x_valid && !cfg_valid);
    cover (f_g[3] == GB); cover (f_g[4] == GB); cover (f_g[0] == GB); cover (ab && s_any); cover (f_xpw); cover (f_xpr);
  end
`endif
`ifdef FORMAL_AGT_POT
  // PE-1.5 stage f.2 (docs/81 section 6; formal/pe1_5d.py, group progress): a MACHINE-CHECKED COMPOSED BOUND for the oldest refill and the oldest drain in flight,
  // by induction (for unbounded time), not by search depth. A POTENTIAL is computed from the agent's state: an upper bound on the cycles until the oldest refill
  // (drain) in flight is answered, the sum of what its remaining stages can still take: external request (at most 2 cycles: the directions alternate, lemma G2),
  // data (one word per cycle, G3, at most its remaining words), acknowledgment (1), response (the round-robin distance, G5). Shown: the potential falls by at least
  // one in every cycle in which that operation stays the oldest; so with the age of the oldest (cycles since it became the oldest): age + potential <= bound.
  // CONDITIONAL on the service assumptions below, each named; unconditional safety (A1 to A5) is proved elsewhere without them.
  //   request legality   L-zero and A-len: data operations have 1 to NM words
  //   external service   X-req: an external request is taken in the cycle it is offered; X-data: the external side offers and takes a word in every cycle
  //   the L1's interface L-data: it takes and offers a word in every cycle; L-ack: it acknowledges a refill in the cycle after its last word; L-open: the port stays
  //                      open, no L1 reset; L-req: it answers a request in the cycle it is offered (accepting or refusing, freely)
  //   software           S-take: it takes a response in the cycle it is offered; S-noflush: it gives no FLUSH operation (the abort sweep has its own lemma, G7)
  //   sizing             CR >= FW + FR: then credits cannot bind (PROVED below, not assumed)
  localparam NM = `FORMAL_AGT_POT;
  function [QW-1:0] f_qi; input integer c; input integer j; integer t; begin t = qh[c] + j; if (t >= OPQ) t = t - OPQ; f_qi = t[QW-1:0]; end endfunction      // the j-th queued operation of a class
  localparam BW_ = NM + 8, BR_ = NM + 7;
  reg [7:0] f_wage, f_rage;
  wire [7:0] f_px_w = (r_can && xrr) ? 8'd2 : 8'd1, f_px_r = (w_can && !xrr) ? 8'd2 : 8'd1;
  wire [7:0] f_phi_w = (wc_ak != 0) ? {4'd0, f_dist(3'd3)} + 8'd1 : (wc_dt != 0) ? 8'd6 : (wc_xr != 0) ? w_rem[7:0] + 8'd6 : f_px_w + NM + 8'd6;
  wire [7:0] f_phi_r = (rc_dt != 0) ? {4'd0, f_dist(3'd4)} + 8'd1 : (rc_xr != 0) ? r_rem[7:0] + 8'd5 : f_px_r + NM + 8'd5;
  always @(posedge clk) if (!rst_n) begin f_wage <= 8'd0; f_rage <= 8'd0; end else begin
    f_wage <= (wc_all != 0 && !w_resp) ? f_wage + 8'd1 : 8'd0; f_rage <= (rc_all != 0 && !r_resp) ? f_rage + 8'd1 : 8'd0;
  end
  always @(*) if (!f_init) begin
    // the service assumptions
    assume (x_ready && r_ready && wq_ready && rq_ready && rc_ready);                                    // X-req, S-take, L-req
    assume (p_open && !fl_done);                                                                        // L-open
    assume (k_valid == (wc_ak != wc_dt));                                                               // L-ack
    if (o_valid) assume (o_kind != 3'd6);                                                               // S-noflush
    if (o_valid && o_kind <= 3'd1) assume (o_words >= 16'd1 && o_words <= NM);                          // A-len
    // what follows from them
    assert (!ab && !fq && rsn <= 1);
    for (fg = 0; fg < FW; fg = fg + 1) if (fg < wc_all) assert (wn[f_wi(fg)] <= NM);
    for (fg = 0; fg < FR; fg = fg + 1) if (fg < rc_all) assert (rn[f_ri(fg)] <= NM);
    assert (w_rem <= NM && r_rem <= NM);
    for (fg = 0; fg < OPQ; fg = fg + 1) begin      // the queued refills and drains have legal lengths (A-len held when they were given)
      if (fg < qn[0]) assert (q[0*OPQ + f_qi(0, fg)][50:35] >= 16'd1 && q[0*OPQ + f_qi(0, fg)][50:35] <= NM);
      if (fg < qn[1]) assert (q[1*OPQ + f_qi(1, fg)][50:35] >= 16'd1 && q[1*OPQ + f_qi(1, fg)][50:35] <= NM);
      if (fg < qn[2]) assert (q[2*OPQ + f_qi(2, fg)][2:0] != 3'd6);      // no FLUSH operation is queued (S-noflush held when they were given)
    end
    if (CR >= FW + FR && CRM == 1) begin if (w_want) assert (w_cok); if (r_want) assert (r_cok); end      // credits cannot bind in this sizing
    // the composed bound
    if (wc_all != 0) assert (f_wage + f_phi_w <= BW_);
    if (rc_all != 0) assert (f_rage + f_phi_r <= BR_);
    cover (wc_all != 0 && f_wage == NM + 3); cover (rc_all != 0 && f_rage == NM + 2); cover (w_resp && f_wage >= 8'd5); cover (r_resp && f_rage >= 8'd4);
  end
`endif
`ifdef FORMAL_AGT_POTD
  // PE-1.5 stage f.3 (docs/86 section 5, step 1; formal/pe1_5d.py, group progd): the bound of FORMAL_AGT_POT with BOUNDED, NONZERO service delays, by induction.
  // The zero-delay assumptions are replaced, one per interface, by a bound DD on the consecutive cycles in which the interface is ASKED and does not serve:
  //   X-req(DD)   the external request is offered and not taken                       S-take(DD)  a response is offered and not taken
  //   L-ack(DD)   a refill has all its words in the L1 and is not acknowledged        W-move(DD)  a refill is in its data phase and no word moves (the external
  //   R-move(DD)  a drain is in its data phase and no word moves                                  stream does not offer, or the L1 does not take)
  // Unchanged: L-open (the port stays open, no L1 reset), S-noflush, A-len (1 to NMD words), L-zero. The L1's request handshake (L-req) is NOT assumed here: the
  // bound is for operations in flight, which have passed it. PROVED, not assumed: the response queue is without room for at most DD + 1 consecutive cycles.
  // The potential of the oldest refill (drain) is the zero-delay potential phi (service steps still needed) scaled: PSI = (DD + 2) phi + (DD + 1 - sigma), sigma the
  // stall count of the interface its present phase waits for. PSI falls by at least one in EVERY cycle: in a cycle without service sigma rises, in a cycle with
  // service phi falls. Hence age + PSI <= (DD + 2) B + DD + 1: a FINITE bound, linear in DD. Tightness is NOT claimed.
  localparam DD = `FORMAL_AGT_POTD; localparam NMD = `FORMAL_AGT_NM;
  localparam [11:0] BWD_ = NMD + 8, BRD_ = NMD + 7;
  function [QW-1:0] d_qi; input integer c; input integer j; integer t; begin t = qh[c] + j; if (t >= OPQ) t = t - OPQ; d_qi = t[QW-1:0]; end endfunction
  reg [11:0] d_wage, d_rage; reg [3:0] t_x, t_sr, t_rm, t_k, t_dw, t_dr; integer dg;
  // (with delays the other direction may become able to go WHILE this one waits for the external service: the alternation bit alone says whether it can pass once)
  wire [11:0] d_px_w = xrr ? 12'd2 : 12'd1, d_px_r = !xrr ? 12'd2 : 12'd1;
  wire [11:0] d_phi_w = (wc_ak != 0) ? {8'd0, f_dist(3'd3)} + 12'd1 : (wc_dt != 0) ? 12'd6 : (wc_xr != 0) ? w_rem[11:0] + 12'd6 : d_px_w + NMD + 12'd6;
  wire [11:0] d_phi_r = (rc_dt != 0) ? {8'd0, f_dist(3'd4)} + 12'd1 : (rc_xr != 0) ? r_rem[11:0] + 12'd5 : d_px_r + NMD + 12'd5;
  wire [3:0] d_sg_w = (wc_ak != 0) ? t_rm : (wc_dt != 0) ? t_k : (wc_xr != 0) ? t_dw : t_x;
  wire [3:0] d_sg_r = (rc_dt != 0) ? t_rm : (rc_xr != 0) ? t_dr : t_x;
  `define SAT4(c, x) ((c) ? (((x) == 4'd15) ? 4'd15 : (x) + 4'd1) : 4'd0)
  always @(posedge clk) if (!rst_n) begin d_wage <= 12'd0; d_rage <= 12'd0; t_x <= 4'd0; t_sr <= 4'd0; t_rm <= 4'd0; t_k <= 4'd0; t_dw <= 4'd0; t_dr <= 4'd0; end else begin
    d_wage <= (wc_all != 0 && !w_resp) ? d_wage + 12'd1 : 12'd0; d_rage <= (rc_all != 0 && !r_resp) ? d_rage + 12'd1 : 12'd0;
    t_x <= `SAT4(x_valid && !x_ready, t_x); t_sr <= `SAT4(r_valid && !r_ready, t_sr); t_rm <= `SAT4(!rs_room, t_rm);
    t_k <= `SAT4((wc_ak != wc_dt) && !k_valid, t_k); t_dw <= `SAT4(w_data && !ab && xi_take == 0, t_dw); t_dr <= `SAT4(r_data && !ab && ig_take == 0, t_dr);
  end
  always @(*) if (!f_init) begin
    // the bounded-service assumptions, one per interface
    assume (t_x <= DD);                                                                                 // X-req(DD)
    assume (t_sr <= DD);                                                                                // S-take(DD)
    assume (t_k <= DD);                                                                                 // L-ack(DD)
    assume (t_dw <= DD);                                                                                // W-move(DD)
    assume (t_dr <= DD);                                                                                // R-move(DD)
    assume (p_open && !fl_done);                                                                        // L-open
    if (o_valid) assume (o_kind != 3'd6);                                                               // S-noflush
    if (o_valid && o_kind <= 3'd1) assume (o_words >= 16'd1 && o_words <= NMD);                         // A-len
    // what follows from them
    assert (!ab && !fq);
    if (!rs_room) assert (t_rm <= t_sr);      // no room -> the queue is full -> a response is offered; it was not taken in any of the cycles counted
    assert (t_rm <= DD + 1);
    for (dg = 0; dg < FW; dg = dg + 1) if (dg < wc_all) assert (wn[f_wi(dg)] <= NMD);
    for (dg = 0; dg < FR; dg = dg + 1) if (dg < rc_all) assert (rn[f_ri(dg)] <= NMD);
    assert (w_rem <= NMD && r_rem <= NMD);
    for (dg = 0; dg < OPQ; dg = dg + 1) begin
      if (dg < qn[0]) assert (q[0*OPQ + d_qi(0, dg)][50:35] >= 16'd1 && q[0*OPQ + d_qi(0, dg)][50:35] <= NMD);
      if (dg < qn[1]) assert (q[1*OPQ + d_qi(1, dg)][50:35] >= 16'd1 && q[1*OPQ + d_qi(1, dg)][50:35] <= NMD);
      if (dg < qn[2]) assert (q[2*OPQ + d_qi(2, dg)][2:0] != 3'd6);
    end
    if (CR >= FW + FR && CRM == 1) begin if (w_want) assert (w_cok); if (r_want) assert (r_cok); end
    // the composed bound with delays
    if (wc_all != 0) assert (d_wage + (DD + 2) * d_phi_w + (DD + 1) - {8'd0, d_sg_w} <= (DD + 2) * BWD_ + DD + 1);
    if (rc_all != 0) assert (d_rage + (DD + 2) * d_phi_r + (DD + 1) - {8'd0, d_sg_r} <= (DD + 2) * BRD_ + DD + 1);
    cover (w_resp && d_wage >= (DD + 1) * 12'd4); cover (r_resp && d_rage >= (DD + 1) * 12'd3);      // operations that were delayed in several phases and are answered
    cover (t_rm == DD + 1); cover (t_dw == DD); cover (t_k == DD); cover (t_x == DD);
  end
`endif
`endif
endmodule
