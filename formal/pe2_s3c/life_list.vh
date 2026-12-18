// PE-2 Stage 3 targeted closure (docs/234), group L: the fourteen LIFECYCLE properties of one partition, written ONCE. `S3C_K is `assert` where the group is proved (model L) and
// `assume` where the proved group is used as a hypothesis (model IX, after L is established). The text is that of the scalar properties of formal/pe2_s3/engr_props.vh
// (Q-2, Q-3, Q-4, Q-5, Q-6 of obligation F-4; the gate and the failure indication of F-3), unchanged except the name of the "live" flag.
        `S3C_K (st < CF_COMMITTED || (cm[s3p] >= 1 && cm[s3p] <= rows && cn[s3p] >= 1 && cn[s3p] <= C));                                   // q2_shape
        `S3C_K (st != CF_EMPTY || (wra[s3p*R +: R] == {R{1'b0}} && wrb[s3p*C +: C] == {C{1'b0}}));                                          // q5_empty: completeness aggregation, EMPTY means no mark at all
        `S3C_K ((st == CF_INUSE) == (stg || l0 || l1));                                                                                     // q6_inuse: IN USE exactly while one reference-using job of the partition is staged or live
        `S3C_K (!(stg && l0) && !(stg && l1) && !(l0 && l1));                                                                               // q6_one
        `S3C_K (!stg || (pm[s3p] == cm[s3p] && pn[s3p] == cn[s3p]));                                                                        // q6_shape
        `S3C_K (!(acc[s3p] && !uref[s3p]) || st == CF_EMPTY);                                                                               // q6_plain
        `S3C_K (s3p == 0 || mode || st == CF_EMPTY);                                                                                        // q6_split
        `S3C_K (!(launch_ok[s3p] && pu[s3p]) || st == CF_INUSE);                                                                            // q7_gate (F-3): launch authorization
        if (s3c_live) begin
          `S3C_K (!($past(st) >= CF_COMMITTED && st >= CF_COMMITTED) || (cm[s3p] == $past(cm[s3p]) && cn[s3p] == $past(cn[s3p])));          // q3_state
          `S3C_K (st == $past(st) || $past(cause));                                                                                         // q4_state: the state changes only by a cause of this partition; a refused action is not one
          `S3C_K ((cm[s3p] == $past(cm[s3p]) && cn[s3p] == $past(cn[s3p])) || $past(cf_ok && cf_op == 2'd2 && cf_part == s3p));             // q4_cm
          `S3C_K (!$past(abort[s3p]) || st == CF_EMPTY);                                                                                    // q5_abort
          `S3C_K (lc_fail[s3p] == $past(launch_bad[s3p]));                                                                                  // q7_fail (F-3)
        end
        if ($past(!rst_n)) begin `S3C_K (st == CF_EMPTY); end                                                                               // q5_reset
