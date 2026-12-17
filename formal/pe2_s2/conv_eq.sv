// PE-2 stage 2 (docs/139): the converter win2f32 at W = 56 against W = 48, both the UNMODIFIED pinned module. Combinational.
// For every 48-bit window value, base exponent and flag combination the 56-bit converter fed with the SIGN-EXTENDED value gives the same binary32.
// A verification harness: no functional RTL.
module conv_eq (input wire signed [47:0] a, input wire signed [10:0] ebase, input wire f_nan, input wire f_pinf, input wire f_ninf, input wire [7:0] hi);
  wire [31:0] y48, y56, y56x;
  win2f32 #(.W(48)) u48 (.acc(a), .ebase(ebase), .f_nan(f_nan), .f_pinf(f_pinf), .f_ninf(f_ninf), .y(y48));
  win2f32 #(.W(56)) u56 (.acc({{8{a[47]}}, a}), .ebase(ebase), .f_nan(f_nan), .f_pinf(f_pinf), .f_ninf(f_ninf), .y(y56));
  wire flags = f_nan | f_pinf | f_ninf;
  always @* begin
    e_conv: assert (y56 == y48);
    c_normal:    cover (!flags && y48[30:23] != 8'h00 && y48[30:23] != 8'hFF && a[47]);       // a negative normal result
    c_subnormal: cover (!flags && y48[30:23] == 8'h00 && y48[22:0] != 23'b0);
    c_overflow:  cover (!flags && y48[30:0] == 31'h7F800000);                                 // overflow to infinity without a flag
    c_top:       cover (!flags && a[46] && !a[47] && y48[30:23] != 8'hFF);                    // the top magnitude bit of the 48-bit window in use
  end
`ifdef S2_CANARY
  win2f32 #(.W(56)) u56x (.acc({hi, a}), .ebase(ebase), .f_nan(f_nan), .f_pinf(f_pinf), .f_ninf(f_ninf), .y(y56x));
  always @* p_canary: assert (y56x == y48);              // deliberately false: upper bits that are not the sign extension change the result. Must be FOUND
`endif
endmodule
