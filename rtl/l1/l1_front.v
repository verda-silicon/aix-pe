// Front of the L1 ports (PE-1.5d; docs/60: ownership contract version 1, docs/61: mechanisms M1, M3, M5). EXPERIMENTAL; nothing here is selected.
// Between the clients of the L1 and rtl/l1/l1_top.v (port contract version 2, unchanged). Wiring and two instances:
//
//   CFGV = 1   per port rtl/l1/l1_cfg.v: a window reaches the port's guard only as a VALID configuration update; an invalid one is rejected and
//              changes nothing; a port without one does not open. `a_wlo`, `a_whi`: the active window, for the PE's controllers.
//   CFGV = 0   the window inputs go to the guard as before (latched at opening, a limit beyond the capacity latched as the capacity).
//   OWN = 1    rtl/l1/l1_own.v. Every request carries a token (entry, generation). A request that the guard would refuse (docs/39, codes 1 to 6) is
//              refused by the guard with that code, as before. A request that passes those checks and is not permitted by the ownership table is
//              refused HERE: `rq_err` / `wq_err` with a code 8 to 11; it does not reach the guard, so it enters no queue, takes no slot and causes
//              no bank access. `ready` is the guard's: a refusal never lowers it and nothing waits here.
//              The end of a read request (its last word taken) is found by counting the words the client takes; of a write request it is the
//              acknowledgment. Those events and the acceptances drive the outstanding counts of the table.
//   OWN = 0    requests pass unchanged; the codes are the guard's; the control channel is never ready.
// PE-1.5d.1 (docs/60 section 18.2): PR = 1, RC = 1 register the permission check and the control operations in rtl/l1/l1_own.v. The clients' `ready` is then
// taken HERE (`rq_ready`, `wq_ready`): the guard's ready, lowered in a cycle without a valid verdict for the presented request (PR) and, for a write of an entry whose
// SEAL is linearized in that cycle, for that one cycle (RC). With both 0 it is the guard's ready, unchanged. `rc_rvalid`: the answer of a control operation.
// PE-1.5 stage f (docs/60 section 19, clauses RB-1 to RB-11): RB = 1, the REGISTERED REQUEST BOUNDARY. Per port and direction one slot holds the request the client
// presented in the cycle before (byte address, length, token). The guard (`g_rq_addr`, `g_rq_words`, `g_wq_addr`, `g_wq_words`) and the table get the SLOT; a request
// is answered only in a cycle in which the slot is valid and equal to what the client presents, and is decided on the state of that cycle: no verdict and no
// permission is stored, so none can go stale. After a handshake the slot is invalid for one cycle. RB = 0: `g_*` are the client's fields and nothing changes.
// Codes are 4 bits here: 0 to 7 as docs/39, 8 OWNER, 9 STATE, 10 TOKEN, 11 BOUNDS.
module l1_front #(parameter NP = 2, parameter WB = 8, parameter AW = 10, parameter CAPW = 1024, parameter RQ = 4, parameter WQ = 4, parameter NI = 4,
                  parameter CFGV = 0, parameter OWN = 0, parameter R = 8, parameter GW = 4, parameter PR = 0, parameter RC = 0, parameter RB = 0,
                  parameter IW = $clog2(NI + 1), parameter RW = (R > 1) ? $clog2(R) : 1, parameter PW = (NP > 1) ? $clog2(NP) : 1, parameter TKW = RW + GW,
                  parameter RQF = RQ + 2,                                              // read requests not ended here: the channel's RQ and those whose end is still being counted
                  parameter FW = (RQF > 1) ? $clog2(RQF) : 1, parameter SW = 16 + FW + 2) (
  input  wire clk, input wire rst_n,
  // configuration (client side) and what the guards get
  input  wire [NP-1:0] cfg_valid, input wire [NP*(AW+1)-1:0] cfg_wlo, input wire [NP*(AW+1)-1:0] cfg_whi, input wire [NP-1:0] cfg_manage, output wire [NP-1:0] cfg_ok, output wire [NP-1:0] cfg_err,
  input  wire [NP-1:0] fl_req, output wire [NP-1:0] i_fl_req, output wire [NP*(AW+1)-1:0] i_cfg_wlo, output wire [NP*(AW+1)-1:0] i_cfg_whi,
  output wire [NP*(AW+1)-1:0] a_wlo, output wire [NP*(AW+1)-1:0] a_whi,
  // requests: the client's (with tokens), what the guards get, what the guards answer
  input  wire [NP-1:0] rq_valid, input wire [NP*32-1:0] rq_addr, input wire [NP*16-1:0] rq_words, input wire [NP*TKW-1:0] rq_tok, output wire [NP-1:0] rq_err, output wire [NP*4-1:0] rq_code,
  input  wire [NP-1:0] wq_valid, input wire [NP*32-1:0] wq_addr, input wire [NP*16-1:0] wq_words, input wire [NP*TKW-1:0] wq_tok, output wire [NP-1:0] wq_err, output wire [NP*4-1:0] wq_code,
  output wire [NP-1:0] rq_ready, output wire [NP-1:0] wq_ready, output wire [NP-1:0] rc_rvalid,
  output wire [NP*32-1:0] g_rq_addr, output wire [NP*16-1:0] g_rq_words, output wire [NP*32-1:0] g_wq_addr, output wire [NP*16-1:0] g_wq_words,      // what the guards get (RB)
  output wire [NP-1:0] i_rq_valid, input wire [NP-1:0] i_rq_ready, input wire [NP-1:0] i_rq_err, input wire [NP*3-1:0] i_rq_code,
  output wire [NP-1:0] i_wq_valid, input wire [NP-1:0] i_wq_ready, input wire [NP-1:0] i_wq_err, input wire [NP*3-1:0] i_wq_code,
  input  wire [NP-1:0] o_open, input wire [NP-1:0] fl_done, input wire [NP-1:0] k_valid, input wire [NP*IW-1:0] ig_count, input wire [NP*IW-1:0] ig_take,
  // region control, one channel per port
  input  wire [NP-1:0] rc_valid, output wire [NP-1:0] rc_ready, input wire [NP*2-1:0] rc_op, input wire [NP*RW-1:0] rc_ent, input wire [NP*(AW+1)-1:0] rc_lo, input wire [NP*(AW+1)-1:0] rc_hi,
  input  wire [NP*PW-1:0] rc_wr, input wire [NP*NP-1:0] rc_rdm, input wire [NP*GW-1:0] rc_gen,
  output wire [NP-1:0] rc_err, output wire [NP*4-1:0] rc_code, output wire [NP*2-1:0] rc_state, output wire [NP*GW-1:0] rc_gout,
  // observation: the table; sticky: more read requests not ended than the counting has places for (cannot happen: the bound is argued at RQF)
  output wire [R*2-1:0] o_state, output wire [R*GW-1:0] o_gen, output wire [RW:0] o_used, output reg st_ovf
`ifdef FORMAL_ALIGN
  , output wire [NP*8-1:0] f_wqn, output wire [NP*8-1:0] f_rqn, output wire [NP*8-1:0] f_en      // formal only (stage f.2): the table's counts and the read-end tracker's
`endif
`ifdef FORMAL_RDJ
  // formal only (PE-1.5 stage f.3, docs/86 section 3): the read-end tracker and the table's watched read, observed; no logic
  , output wire [NP*FW-1:0] fj_eh, output wire [NP*FW-1:0] fj_et, output wire [NP*RQF*SW-1:0] fj_ce, output wire [NP*SW-1:0] fj_snt, output wire [NP*SW-1:0] fj_acp, output wire [NP-1:0] fj_rend, output wire [NP-1:0] fj_racc,
    output wire [PW-1:0] fj_fp, output wire fj_grv, output wire fj_pick, output wire [7:0] fj_grpos, output wire [AW:0] fj_grlo, output wire [AW:0] fj_grhi
`endif
);
  localparam SH = (WB > 1) ? $clog2(WB) : 0;
  wire [NP-1:0] manage; wire [NP-1:0] rd_ok, wr_ok, rd_acc, wr_acc, rd_end, rd_vld, wr_vld, wr_hold; wire [NP*4-1:0] rd_oc, wr_oc;
  wire [NP*33-1:0] rd_lo, rd_hi, wr_lo, wr_hi; wire [NP*RW-1:0] rd_ent, wr_ent; wire [NP*GW-1:0] rd_gen, wr_gen;
  wire [NP*48-1:0] rd_key, wr_key;      // the request as presented: byte address and length (the token is compared beside it)
  reg [NP-1:0] ovf;
  genvar gp;
`ifdef FORMAL_RDJ
  genvar gce;
`endif
  generate
    for (gp = 0; gp < NP; gp = gp + 1) begin : g_p
      if (CFGV != 0) begin : g_cfg
        l1_cfg #(.AW(AW), .CAPW(CAPW)) u_c (.clk(clk), .rst_n(rst_n), .cfg_valid(cfg_valid[gp]), .cfg_wlo(cfg_wlo[gp*(AW+1) +: AW+1]), .cfg_whi(cfg_whi[gp*(AW+1) +: AW+1]), .cfg_manage(cfg_manage[gp]),
          .cfg_ok(cfg_ok[gp]), .cfg_err(cfg_err[gp]), .fl_req(fl_req[gp]), .g_open(o_open[gp]), .g_fl_req(i_fl_req[gp]), .g_wlo(i_cfg_wlo[gp*(AW+1) +: AW+1]), .g_whi(i_cfg_whi[gp*(AW+1) +: AW+1]),
          .a_manage(manage[gp]), .a_wlo(a_wlo[gp*(AW+1) +: AW+1]), .a_whi(a_whi[gp*(AW+1) +: AW+1]), .o_has(), .o_pm());
      end else begin : g_nocfg
        assign cfg_ok[gp] = 1'b0; assign cfg_err[gp] = 1'b0; assign i_fl_req[gp] = fl_req[gp]; assign i_cfg_wlo[gp*(AW+1) +: AW+1] = cfg_wlo[gp*(AW+1) +: AW+1]; assign i_cfg_whi[gp*(AW+1) +: AW+1] = cfg_whi[gp*(AW+1) +: AW+1];
        assign manage[gp] = cfg_manage[gp]; assign a_wlo[gp*(AW+1) +: AW+1] = cfg_wlo[gp*(AW+1) +: AW+1]; assign a_whi[gp*(AW+1) +: AW+1] = cfg_whi[gp*(AW+1) +: AW+1];
      end
      // the request the checks see (e_*): the client's (RB = 0) or the slot's (RB = 1); r_m, w_m: it can be answered in this cycle as far as the boundary goes
      wire [31:0] e_ra, e_wa; wire [15:0] e_rn, e_wn; wire [TKW-1:0] e_rt, e_wt; wire r_m, w_m;
      if (RB != 0) begin : g_rb
        reg sr_v, sw_v; reg [31:0] sr_a, sw_a; reg [15:0] sr_n, sw_n; reg [TKW-1:0] sr_t, sw_t;
        always @(posedge clk or negedge rst_n) if (!rst_n) begin sr_v <= 1'b0; sw_v <= 1'b0; end
        else begin sr_v <= rq_valid[gp] && !rq_ready[gp]; sw_v <= wq_valid[gp] && !wq_ready[gp]; end      // RB-1: invalid in the cycle after a handshake
        always @(posedge clk) begin sr_a <= rq_addr[gp*32 +: 32]; sr_n <= rq_words[gp*16 +: 16]; sr_t <= rq_tok[gp*TKW +: TKW]; sw_a <= wq_addr[gp*32 +: 32]; sw_n <= wq_words[gp*16 +: 16]; sw_t <= wq_tok[gp*TKW +: TKW]; end
        assign r_m = sr_v && rq_valid[gp] && (sr_a == rq_addr[gp*32 +: 32]) && (sr_n == rq_words[gp*16 +: 16]) && (sr_t == rq_tok[gp*TKW +: TKW]);      // RB-3
        assign w_m = sw_v && wq_valid[gp] && (sw_a == wq_addr[gp*32 +: 32]) && (sw_n == wq_words[gp*16 +: 16]) && (sw_t == wq_tok[gp*TKW +: TKW]);
        assign e_ra = sr_a; assign e_rn = sr_n; assign e_rt = sr_t; assign e_wa = sw_a; assign e_wn = sw_n; assign e_wt = sw_t;
      end else begin : g_norb
        assign r_m = 1'b1; assign w_m = 1'b1;
        assign e_ra = rq_addr[gp*32 +: 32]; assign e_rn = rq_words[gp*16 +: 16]; assign e_rt = rq_tok[gp*TKW +: TKW]; assign e_wa = wq_addr[gp*32 +: 32]; assign e_wn = wq_words[gp*16 +: 16]; assign e_wt = wq_tok[gp*TKW +: TKW];
      end
      assign g_rq_addr[gp*32 +: 32] = e_ra; assign g_rq_words[gp*16 +: 16] = e_rn; assign g_wq_addr[gp*32 +: 32] = e_wa; assign g_wq_words[gp*16 +: 16] = e_wn;
      wire [31:0] r_w = e_ra >> SH; wire [31:0] w_w = e_wa >> SH;
      assign rd_lo[gp*33 +: 33] = {1'b0, r_w}; assign rd_hi[gp*33 +: 33] = {1'b0, r_w} + {17'd0, e_rn};
      assign wr_lo[gp*33 +: 33] = {1'b0, w_w}; assign wr_hi[gp*33 +: 33] = {1'b0, w_w} + {17'd0, e_wn};
      assign rd_key[gp*48 +: 48] = {e_rn, e_ra}; assign wr_key[gp*48 +: 48] = {e_wn, e_wa};
      assign rd_ent[gp*RW +: RW] = e_rt[RW-1:0]; assign rd_gen[gp*GW +: GW] = e_rt[RW +: GW];
      assign wr_ent[gp*RW +: RW] = e_wt[RW-1:0]; assign wr_gen[gp*GW +: GW] = e_wt[RW +: GW];
      if (OWN != 0) begin : g_own
        wire r_leg = (i_rq_code[gp*3 +: 3] != 3'd0), w_leg = (i_wq_code[gp*3 +: 3] != 3'd0);       // the guard's verdict on what is offered: it does not depend on valid
        wire r_go = rd_vld[gp] && r_m, w_go = wr_vld[gp] && !wr_hold[gp] && w_m;                                   // the request can be answered in this cycle (always, with PR = 0 and RC = 0)
        assign rq_ready[gp] = i_rq_ready[gp] && r_go; assign wq_ready[gp] = i_wq_ready[gp] && w_go;
        wire r_den = rq_valid[gp] && i_rq_ready[gp] && r_go && !r_leg && !rd_ok[gp];
        wire w_den = wq_valid[gp] && i_wq_ready[gp] && w_go && !w_leg && !wr_ok[gp];
        // PR = 0 (the reference): a request the guard would refuse goes to the guard, which refuses it with its code. PR = 1: only a permitted request goes to the guard,
        // and the guard's verdict is used for the code of a refusal alone: the guard's own check is then not in front of the channel's valid a second time
        assign i_rq_valid[gp] = rq_valid[gp] && r_go && ((PR != 0) ? rd_ok[gp] : (r_leg || rd_ok[gp])); assign i_wq_valid[gp] = wq_valid[gp] && w_go && ((PR != 0) ? wr_ok[gp] : (w_leg || wr_ok[gp]));
        assign rq_err[gp] = i_rq_err[gp] || r_den || ((PR != 0) && rq_valid[gp] && i_rq_ready[gp] && r_go && r_leg && !rd_ok[gp]); assign wq_err[gp] = i_wq_err[gp] || w_den || ((PR != 0) && wq_valid[gp] && i_wq_ready[gp] && w_go && w_leg && !wr_ok[gp]);
        assign rq_code[gp*4 +: 4] = r_leg ? {1'b0, i_rq_code[gp*3 +: 3]} : rd_oc[gp*4 +: 4]; assign wq_code[gp*4 +: 4] = w_leg ? {1'b0, i_wq_code[gp*3 +: 3]} : wr_oc[gp*4 +: 4];
        assign rd_acc[gp] = rq_valid[gp] && i_rq_ready[gp] && r_go && !r_leg && rd_ok[gp]; assign wr_acc[gp] = wq_valid[gp] && i_wq_ready[gp] && w_go && !w_leg && wr_ok[gp];
        // the end of the oldest read request: stream positions (words accepted; words taken), both wrap; one end per cycle
        reg [SW-1:0] ce [0:RQF-1]; reg [FW-1:0] eh, et; reg [FW:0] en; reg [SW-1:0] acp, snt;
        wire [IW-1:0] tk = (ig_take[gp*IW +: IW] < ig_count[gp*IW +: IW]) ? ig_take[gp*IW +: IW] : ig_count[gp*IW +: IW];
        wire [SW-1:0] dd = snt - ce[eh];
        assign rd_end[gp] = (en != {(FW+1){1'b0}}) && !dd[SW-1] && !fl_done[gp];
`ifdef FORMAL_ALIGN
        assign f_en[gp*8 +: 8] = en;
`endif
`ifdef FORMAL_RDJ
        assign fj_eh[gp*FW +: FW] = eh; assign fj_et[gp*FW +: FW] = et; assign fj_snt[gp*SW +: SW] = snt; assign fj_acp[gp*SW +: SW] = acp; assign fj_rend[gp] = rd_end[gp]; assign fj_racc[gp] = rd_acc[gp];
        for (gce = 0; gce < RQF; gce = gce + 1) begin : g_fjce assign fj_ce[(gp*RQF + gce)*SW +: SW] = ce[gce]; end
`endif
        always @(posedge clk or negedge rst_n) if (!rst_n) begin eh <= {FW{1'b0}}; et <= {FW{1'b0}}; en <= {(FW+1){1'b0}}; acp <= {SW{1'b0}}; snt <= {SW{1'b0}}; ovf[gp] <= 1'b0; end
        else if (fl_done[gp]) begin eh <= {FW{1'b0}}; et <= {FW{1'b0}}; en <= {(FW+1){1'b0}}; acp <= {SW{1'b0}}; snt <= {SW{1'b0}}; end
        else begin
          if (rd_acc[gp]) begin
            ce[et] <= acp + {{(SW-16){1'b0}}, e_rn}; acp <= acp + {{(SW-16){1'b0}}, e_rn}; et <= (et == RQF - 1) ? {FW{1'b0}} : et + 1'b1;
            if (en == RQF && !rd_end[gp]) ovf[gp] <= 1'b1;
          end
          if (rd_end[gp]) eh <= (eh == RQF - 1) ? {FW{1'b0}} : eh + 1'b1;
          en <= en + (rd_acc[gp] ? 1'b1 : 1'b0) - (rd_end[gp] ? 1'b1 : 1'b0);
          snt <= snt + {{(SW-IW){1'b0}}, tk};
        end
      end else begin : g_noown
        assign i_rq_valid[gp] = rq_valid[gp] && r_m; assign i_wq_valid[gp] = wq_valid[gp] && w_m; assign rq_err[gp] = i_rq_err[gp]; assign wq_err[gp] = i_wq_err[gp];
        assign rq_ready[gp] = i_rq_ready[gp] && r_m; assign wq_ready[gp] = i_wq_ready[gp] && w_m;
        assign rq_code[gp*4 +: 4] = {1'b0, i_rq_code[gp*3 +: 3]}; assign wq_code[gp*4 +: 4] = {1'b0, i_wq_code[gp*3 +: 3]};
        assign rd_acc[gp] = 1'b0; assign wr_acc[gp] = 1'b0; assign rd_end[gp] = 1'b0;
        always @(posedge clk or negedge rst_n) if (!rst_n) ovf[gp] <= 1'b0;
      end
`ifdef FORMAL_RB
      // PE-1.5 stage f (formal/pe1_5d.py, group rb; docs/77 section 1: FB1, FB2). The front alone; the guard's answers, the clients and the control channel free.
      //   FB1  a request reaches the guard, the table or the client's handshake ONLY in a cycle in which the slot is valid and EQUAL to the request the client
      //        presents: what is decided is the presented request, on the signals of that cycle (no stale request, no stale permission: none is stored);
      //        the client's handshake, the guard's handshake and the table's acceptance are ONE event: none duplicated, none lost
      //   FB2  after a handshake the slot is invalid: no handshake in two consecutive cycles (RB-5); a held request is decided again from an unchanged slot
      if (RB != 0) begin : g_frb
        reg f_i = 1'b1; reg f_rf, f_wf, f_rh, f_wh; reg [31:0] f_ra, f_wa; reg [15:0] f_rn, f_wn; reg [TKW-1:0] f_rt, f_wt;
        wire rf = rq_valid[gp] && rq_ready[gp], wf = wq_valid[gp] && wq_ready[gp];
        always @(posedge clk) begin f_i <= 1'b0; f_rf <= rf && rst_n; f_wf <= wf && rst_n; f_rh <= rst_n && rq_valid[gp] && !rq_ready[gp]; f_wh <= rst_n && wq_valid[gp] && !wq_ready[gp];
          f_ra <= rq_addr[gp*32 +: 32]; f_rn <= rq_words[gp*16 +: 16]; f_rt <= rq_tok[gp*TKW +: TKW]; f_wa <= wq_addr[gp*32 +: 32]; f_wn <= wq_words[gp*16 +: 16]; f_wt <= wq_tok[gp*TKW +: TKW]; end
        always @(*) if (!f_i && rst_n) begin
          // FB1
          if (i_rq_valid[gp] || rq_ready[gp] || rd_acc[gp] || rq_err[gp]) assert (rq_valid[gp] && r_m && e_ra == rq_addr[gp*32 +: 32] && e_rn == rq_words[gp*16 +: 16] && e_rt == rq_tok[gp*TKW +: TKW]);
          if (i_wq_valid[gp] || wq_ready[gp] || wr_acc[gp] || wq_err[gp]) assert (wq_valid[gp] && w_m && e_wa == wq_addr[gp*32 +: 32] && e_wn == wq_words[gp*16 +: 16] && e_wt == wq_tok[gp*TKW +: TKW]);
          assert (g_rq_addr[gp*32 +: 32] == e_ra && g_rq_words[gp*16 +: 16] == e_rn && g_wq_addr[gp*32 +: 32] == e_wa && g_wq_words[gp*16 +: 16] == e_wn);      // the guard and the table decide on the same fields
          if (i_rq_valid[gp] && i_rq_ready[gp]) assert (rf);      // the guard's handshake is the client's
          if (i_wq_valid[gp] && i_wq_ready[gp]) assert (wf);
          if (rd_acc[gp]) assert (rf && i_rq_valid[gp] && !rq_err[gp]);      // the table counts exactly an accepted, permitted handshake
          if (wr_acc[gp]) assert (wf && i_wq_valid[gp] && !wq_err[gp]);
          if (rf && !rq_err[gp]) assert (i_rq_valid[gp] && i_rq_ready[gp]);      // an accepted request is not lost: it reached the guard in this cycle
          if (wf && !wq_err[gp]) assert (i_wq_valid[gp] && i_wq_ready[gp]);
          // FB2
          if (f_rf) assert (!r_m && !rq_ready[gp] && !i_rq_valid[gp]);
          if (f_wf) assert (!w_m && !wq_ready[gp] && !i_wq_valid[gp]);
          if (r_m) assert (f_rh && f_ra == rq_addr[gp*32 +: 32] && f_rn == rq_words[gp*16 +: 16] && f_rt == rq_tok[gp*TKW +: TKW]);      // the request has been presented, unchanged, since the cycle before
          if (w_m) assert (f_wh && f_wa == wq_addr[gp*32 +: 32] && f_wn == wq_words[gp*16 +: 16] && f_wt == wq_tok[gp*TKW +: TKW]);
          cover (rf && !rq_err[gp]); cover (rf && rq_err[gp]); cover (wf && !wq_err[gp]); cover (wf && wq_err[gp]);
          cover (f_rh && rq_valid[gp] && !r_m);      // the client changed its request: nothing is answered in this cycle
          cover (f_wh && wq_valid[gp] && w_m && !wq_ready[gp]);      // a matching write that is not answered (the guard not ready, or held)
        end
      end
`endif
    end
    if (OWN != 0) begin : g_tab
      l1_own #(.NP(NP), .R(R), .GW(GW), .AW(AW), .CAPW(CAPW), .RQ(RQF), .WQ(WQ), .XW(33), .PR(PR), .RC(RC), .KW(48)) u_own (.rd_key(rd_key), .wr_key(wr_key), .rd_vld(rd_vld), .wr_vld(wr_vld), .wr_hold(wr_hold), .rc_rvalid(rc_rvalid), .clk(clk), .rst_n(rst_n), .p_open(o_open), .p_fldone(fl_done), .p_manage(manage),
        .rd_ent(rd_ent), .rd_gen(rd_gen), .rd_lo(rd_lo), .rd_hi(rd_hi), .rd_ok(rd_ok), .rd_code(rd_oc), .rd_acc(rd_acc), .rd_end(rd_end),
        .wr_ent(wr_ent), .wr_gen(wr_gen), .wr_lo(wr_lo), .wr_hi(wr_hi), .wr_ok(wr_ok), .wr_code(wr_oc), .wr_acc(wr_acc), .wr_end(k_valid),
        .rc_valid(rc_valid), .rc_ready(rc_ready), .rc_op(rc_op), .rc_ent(rc_ent), .rc_lo(rc_lo), .rc_hi(rc_hi), .rc_wr(rc_wr), .rc_rdm(rc_rdm), .rc_gen(rc_gen),
        .rc_err(rc_err), .rc_code(rc_code), .rc_state(rc_state), .rc_gout(rc_gout), .o_state(o_state), .o_gen(o_gen), .o_used(o_used)
`ifdef FORMAL_ALIGN
        , .f_wqn(f_wqn), .f_rqn(f_rqn)
`endif
`ifdef FORMAL_RDJ
        , .fj_fp(fj_fp), .fj_grv(fj_grv), .fj_pick(fj_pick), .fj_grpos(fj_grpos), .fj_grlo(fj_grlo), .fj_grhi(fj_grhi)
`endif
        );
    end else begin : g_notab
      assign rd_ok = {NP{1'b1}}; assign wr_ok = {NP{1'b1}}; assign rd_oc = {(NP*4){1'b0}}; assign wr_oc = {(NP*4){1'b0}};
      assign rd_vld = {NP{1'b1}}; assign wr_vld = {NP{1'b1}}; assign wr_hold = {NP{1'b0}}; assign rc_rvalid = {NP{1'b0}};
      assign rc_ready = {NP{1'b0}}; assign rc_err = {NP{1'b0}}; assign rc_code = {(NP*4){1'b0}}; assign rc_state = {(NP*2){1'b0}}; assign rc_gout = {(NP*GW){1'b0}};
      assign o_state = {(R*2){1'b0}}; assign o_gen = {(R*GW){1'b0}}; assign o_used = {(RW+1){1'b0}};
    end
  endgenerate
  always @* st_ovf = |ovf;
  generate if (RB != 0 && PR != 0) begin : g_illegal PE_ILLEGAL_PARAMETERS_l1_front_RB_with_PR u(); end endgenerate
endmodule
