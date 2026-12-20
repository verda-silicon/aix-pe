// PE-2 Stage 4.8 formal properties of ENG-P / E2 (owner's decision docs/311; preregistration docs/312). Included by a generated line before `endmodule` of a copy of
// pe2/stage4/rtl/mx_stream_p.v, AFTER the Stage 4, 4.2, 4.4 (M-8), 4.5 and 4.6 property files. Assertions, assumptions and covers that only READ engine signals. A new
// file: no line of an earlier file moves.
// Groups:
//   S48_SHP / S48_SHP_A  RF-1b (docs/306 section 1): a staged job has at least one column and one element: the premise of M8-T's m8t_fs_d that the Stage 4.7 trace
//             showed missing (a staged n = 0 makes row 0 final at launch). The [m8l_pn] statement of m8_props.vh:147 and the k analogue of [xk_pv]; asserted jointly
//             with M8-T (S48_SHP) or assumed where RF-1b has established it (S48_SHP_A)
//   S48_XKC0 / S48_XKC1 / S48_XKC2  the three XK-0 covers of s46_props.vh lines 49-51, statements unchanged, ONE per model (docs/306 section 3), with XK-0 assumed
`ifdef S48_SHP
`define S48_SHPL assert
`define S48_SHP_ON
`endif
`ifdef S48_SHP_A
`define S48_SHPL assume
`define S48_SHP_ON
`endif
`ifdef S48_SHP_ON
  genvar s48p;
  generate for (s48p = 0; s48p < 2; s48p = s48p + 1) begin : s48_sp
    always @(posedge clk) if (rst_n) begin
      `S48_SHPL (!pv[s48p] || pn[s48p] != 0);                             // [shp_pn] a staged job has at least one column (m8_props.vh:147 [m8l_pn])
      `S48_SHPL (!pv[s48p] || pk[s48p] != 0);                             // [shp_pk] a staged job has at least one element (as [xk_pv])
    end
  end endgenerate
`endif
`ifdef S48_XKC0
  always @(posedge clk) if (rst_n) cover (pv[0] && pk[0] == KMAX);                 // [c_xk_pk]  (s46_props.vh:49, unchanged)
`endif
`ifdef S48_XKC1
  always @(posedge clk) if (rst_n) cover (xv[1] && xk[1] != 0);                    // [c_xk_row] (s46_props.vh:50, unchanged)
`endif
`ifdef S48_XKC2
  always @(posedge clk) if (rst_n) cover (mode && y1v[1] && y1k[1] != 0);          // [c_xk_col] (s46_props.vh:51, unchanged)
`endif
