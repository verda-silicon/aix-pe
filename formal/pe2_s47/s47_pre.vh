// PE-2 Stage 4.7 (owner's decision docs/304; preregistration docs/305): define prelude. Included by a generated line AFTER formal/pe2_s42/s42_props.vh and BEFORE
// formal/pe2_s45/s45_props.vh in a copy of pe2/stage4/rtl/mx_stream_p.v. It defines nothing but preprocessor macros, so that the Stage 4.5 file (unchanged) elaborates
// exactly the blocks the Stage 4.7 models need:
//   S47_M5Q   (Q-1, docs/301 section 2.1): the Stage 4.5 row slice S45_M5_ON and the I-r lines at the symbolic row ASSUMED (S45_PR = assume, as in S45_M5L), WITHOUT
//             S45_Q_ON: the Stage 4.5 cell-position block with its five dynamically indexed reads is not elaborated; formal/pe2_s47/s47_props.vh restates it over Q-1
//   S47_M5QX  (CR-1): the Stage 4.5 row slice and cell-position block (S45_M5_ON, S45_Q_ON: the original reads s45_vl, s45_fl, s45_vl1, s45_fl1, s45_f0i, s45_avi) and
//             no Stage 4.5 property; formal/pe2_s47/s47_props.vh asserts the Q-1 selections equal to them
`ifdef S47_M5Q
`define S45_M5_ON
`define S45_PR assume
`endif
`ifdef S47_M5QX
`define S45_M5_ON
`define S45_Q_ON
`endif
