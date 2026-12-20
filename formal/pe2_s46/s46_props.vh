// PE-2 Stage 4.6 formal properties of ENG-P / E2 (owner's decision docs/299; preregistration docs/300). Included by a generated line before `endmodule` of a copy of
// pe2/stage4/rtl/mx_stream_p.v, AFTER formal/pe2_s4/engp_props.vh, formal/pe2_s42/s42_props.vh and (single-engine models) formal/pe2_s44/m8_props.vh and
// formal/pe2_s45/s45_props.vh. Assertions, assumptions and covers that only READ engine signals: nothing here drives a signal of the engine, and nothing here is
// outside an `ifdef` (no ghost register exists unless its group is selected). Every property is guarded by rst_n and carries a trailing tag `// [name]`. A new file,
// so that no line of an earlier property file moves (the recorded models embed their line numbers).
// Groups (define = asserted; define_A = assumed as an established lemma at a size where it is established):
//   S46_XK0   XK-0 (docs/299 section 3; docs/298 section 2.2, review R-11): every element index the engine holds is inside the block. A separate reachability lemma:
//             no lifecycle list, no other lemma; environment assumptions a_reset, a_shape0, a_shape1 (NA-K) and the legal live-write indices L-1a only
//   S46_I2C   the new I-2 negative control (docs/299 section 4): beside the unchanged S45_I2 lines, a deliberately false comparison of a targeted A entry with the
//             NEIGHBOURING element of the write, selected by `^ 1` (no division or remainder; docs/300 section 6), tag [p_canary46]
// ==================================================================== XK-0: element indices inside the block
`ifdef S46_XK0
`define S46_XKL assert
`define S46_XK_ON
`endif
`ifdef S46_XK0_A
`define S46_XKL assume
`define S46_XK_ON
`endif
`ifdef S46_XK_ON
  genvar s46p, s46g;
  generate for (s46p = 0; s46p < 2; s46p = s46p + 1) begin : s46_xp
    always @(posedge clk) if (rst_n) begin
      `S46_XKL (!pv[s46p] || pk[s46p] >= 1);                              // [xk_pv]  a staged job has at least one element (review R-11 finding 1)
      `S46_XKL (pk[s46p] <= KMAX);                                       // [xk_pk]  the staged block length is at most KMAX
      `S46_XKL (hkl[s46p] <= KMAX);                                      // [xk_hkl] the head's block length is at most KMAX
      `S46_XKL (hk[s46p] < KMAX);                                        // [xk_hk]  the head's element index is inside the block storage
      `S46_XKL (!hv[s46p] || hk[s46p] < hkl[s46p]);                      // [xk_hv]  a valid head stops at its last element
    end
  end endgenerate
  generate for (s46g = 0; s46g < R; s46g = s46g + 1) begin : s46_xr
    always @(posedge clk) if (rst_n) begin
      `S46_XKL (xk[s46g] < KMAX);                                        // [xk_row] every row-chain stage, valid or not (the A buffer read uses xk[KW-1:0])
    end
  end endgenerate
  generate if (PART != 0 && H >= 1) begin : s46_xh                      // review R-12 finding 1: in SPLIT the cut mux drives xk[H] from hk[1], so row H's stage register
    always @(posedge clk) if (rst_n) begin                                // is not constrained by [xk_row]; mode_flush keeps it, and a change to FULL would expose it
      `S46_XKL (g_row[H].g_stage.sk_ < KMAX);                            // [xk_sh]  row H's own stage register, in either mode
    end
  end endgenerate
  generate for (s46g = 0; s46g < C; s46g = s46g + 1) begin : s46_xc
    always @(posedge clk) if (rst_n) begin
      `S46_XKL (y0k[s46g] < KMAX);                                       // [xk_y0]  partition 0's column chain, valid or not
      `S46_XKL (y1k[s46g] < KMAX);                                       // [xk_y1]  partition 1's column chain, valid or not
    end
  end endgenerate
`ifdef S46_XK0
  always @(posedge clk) if (rst_n) begin
    cover (pv[0] && pk[0] == KMAX);                                       // [c_xk_pk]  a staged block of exactly KMAX elements (the bound is reached)
    cover (xv[1] && xk[1] != 0);                                          // [c_xk_row] a valid row-chain token past the head with a nonzero index
    cover (mode && y1v[1] && y1k[1] != 0);                                // [c_xk_col] partition 1's column chain in SPLIT with a nonzero index
  end
`endif
`endif
// ==================================================================== I-2: the new negative control (with S45_I2, without S45_CANARY)
`ifdef S46_I2C
  reg [18:0] s46_pdx;
  always @(posedge clk) s46_pdx <= prep(wa_data[(s45_el ^ 32'd1)*16 +: 16]);
  always @(posedge clk) if (rst_n && s4_live) begin
    assert (!s45_pta || s45_va == s46_pdx);                               // deliberately false: a targeted A entry compared with the NEIGHBOURING element  // [p_canary46]
  end
`endif
