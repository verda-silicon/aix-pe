**What this validates and what it does not.** RTL-CORRELATED after this stage: the reference mode (the workload's tile order, two contexts, single-job
tiles, the candidate's memory side and the stand-in agent) at 8 x 8, 16 x 16 and 64 x 64, for steady service, request latency 64 to 256 with 4 or 8
shared credits, single-port banks at latency 64, and (weakly) a gated interface at 64 x 64. NOT validated: 32 x 32 (two development runs, both exact
after calibration, which is not validation); binding credits (2) at long latency were in development only, where the model is high by up to 8.7 %;
read latency other than 1; more than two in-flight operations per direction on RTL at reduced scale; anything with the vector client.
**The one constant.** `SYS_START = 30` was calibrated on the 36 development runs (docs/106 addition 2) and frozen before the holdout runs were compared;
V2 itself is unchanged, and without the constant it would have failed the per-scale threshold at 8 x 8 on development data (3.19 %). Its physical
attribution (the candidate's start-up before the system side's first operation) is by reading, not traced in a waveform.
**The weak class.** On a gated interface the model is low by 6.5 % and 8.4 % on two of four holdout runs and exact on the other two; the development
runs showed the same class with the stall causes split wrongly (waiting for operands against waiting for read-outs). It is inside the 10 % threshold and
is reported as the model's weakest validated class, not repaired after the holdout.
**Scales are different designs.** 8 x 8, 16 x 16, 32 x 32 and 64 x 64 here have words of 8, 16, 32 and 64 bytes and operand buffers of the same KMAX;
the L1 of the capacity-bound instances was reduced by configuration (64, 128 and 256 words per bank). Agreement at a reduced scale is evidence about the
model at that scale; nothing is inferred from it about 64 x 64.
**Mapping to AC-73 (no upgrade).** These are the first runs of the PE-1.5 candidate at reduced scale with independent content checks of L0 and L1 on
every run: 10 + 8 at 8 x 8, 14 + 10 at 16 x 16, 2 at 32 x 32, all passing. They are evidence that can be MAPPED to the reduced-scale half of AC-73;
AC-73 stays PARTIALLY SATISFIED until the owner decides.
