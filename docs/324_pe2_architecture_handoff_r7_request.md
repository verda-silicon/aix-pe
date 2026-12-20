# 324. PE-2 handoff to the Architecture owner: request for dispositions of AQ-2b, AQ-3, AQ-5 to AQ-10 (for r7)

> Status: **HANDOFF** (owner, docs/322 S49-4). To the Architecture owner (aix-arch). From PE-2 at `pe2/stage4.10`.
> - **Baseline read:** aix-arch `docs/163`, `docs/164` at `ee1295cf` (r6).
> - **Sent with it:** docs/319 (contracts r3, in full) and docs/321 section 4 (the outstanding handoff table).
> - aix-arch is read-only to the PE; this document is the transmission record, and the owner delivers it.
> - **M2-A1 r3, M2-A2 and D-A / DF-1 remain PROPOSALS:** M-2 is unamended and OPEN, and no E3 design that presupposes their approval is implemented (docs/322 section 4).

## 1. What is sent

| document | content |
|---|---|
| docs/319 section 1 | **M2-A1 r3**, the change table of docs/313 against CTN-1 to CTN-5 and CLB-1 to CLB-6:<br>• `fin` controlling; the X-6 restriction "no `fin[0] && fin[1]` cycle"; X-6b = CTN-4 (ii);<br>• the CLB-2 propagation set with `rret`;<br>• the CLB-3 shared-port merge item withdrawn;<br>• CLB-4 for FULL after SPLIT; `out_ready` / `stall` cycle-timed; the abort rule (d-1) kept;<br>• C-LDR named as premise (CLB-5) |
| docs/319 section 2 | **M2-A2:** r6's prepared text (`docs/163` section 4) adopted as the controlling draft; regime F confined to abort (CLP-9); the additions of AQ-8 |
| docs/319 section 3 | **D-A** (regime F with the slot-identity bit `xs` and a registered per-row gated `mx_cell` reset) and **DF-1** (fault cleanup under CLP-5): the five-point stale-term argument (local asynchronous reset; accumulator and flag clearing; live new work preserved; row ownership; operand propagation) |
| docs/321 section 4 | the outstanding handoff table: AQ-1 and AQ-2 answered by r6; AQ-4 superseded by r6's prepared M2-A2 |

## 2. Dispositions requested

| # | question | PE position meanwhile | where argued |
|---|---|---|---|
| **AQ-2b** | **Shared-port collisions after a contention.** M2-A1 r3 withdraws the shared-port merge from the permitted differences (CLB-3: no other path from p's timing to q's). May the comparator **exclude** sequences in which, from t₀, the two partitions' shared-port transactions (configuration port, shared loader ports) collide in the replay? Or must such sequences stay under cycle identity? | M2-A1 r3 claims no such sequence. They stay under cycle identity, or are a non-conformance | docs/319 section 1 (CLB-3 row) |
| **AQ-3** | **Odd R.** DKS-3 sets partition 1's SPLIT limit to R − H, while DKS-4 requires equality with NA-K's `a_shape1` (R / 2). For odd R these differ. Confirm the even-R restriction, or state the bound for odd R | D-K′ restricted to even R when PART ≠ 0, checked at elaboration; P1a-R evidence is even-R only | docs/314 section 1.1; `pe2/stage4.7/dk/mx_stream_pk.v` |
| **AQ-5** | **The gated cell reset.** D-A and DF-1 clear cell rows by gating `mx_cell`'s reset input with a registered per-row clear, leaving `mx_cell` unchanged. Is this within the converter / arithmetic boundary? And what reset-domain review (recovery and removal against `clk`) does the Architecture require? | design proposal; not implemented | docs/319 sections 3.2, 3.3 |
| **AQ-6** | **DF-1 out-of-order retirement.** DF-1 retires the faulted (newer) slot while an older slot still drains. Confirm that E4-64 ("product record released") and BRA-10 (retirement not before the last row's acceptance) are read per job: the faulted product has no accepted rows, and the older job's retirement is unchanged | CLP-5 condition argued: no token of the faulted product exists after the invalidation cycle | docs/319 section 3.5; docs/314 section 3.4 |
| **AQ-7** | **The end of abort cleanup when new work exists.** CUD-1 ends cleanup with "p idle". After an abort, a new start may be accepted, so p may never be idle. D-A reads the end as "no aborted work remains". Confirm | that reading | docs/314 sections 3.2, 3.3 |
| **AQ-8** | **M2-A2 additions:**<br>(a) `out_data` / `out1_data` in cycles without an offer may differ after regime F;<br>(b) HSR-3 (c)'s R is taken modulo the accumulators of rows no slot owns;<br>(c) q's mode-changing start, accepted after p's earlier idleness, is in the propagation chain | not recorded | docs/319 section 2 |
| **AQ-9** | **The DO-A realization.** SQR (accepted in direction by r6, CLP-3) or D-A (decoupled invalidation, preferred by the PE owner in docs/311 section 4): which does the Architecture require E3 to evidence? | both proposals; nothing implemented | docs/319 section 3; docs/307 |
| **AQ-10** | **The `xs` slot-identity bit.** It is new engine state (one register per row-chain stage) for D-A and DF-1. Is it within the E3 delta the Architecture expects? | design proposal | docs/319 section 3.2 |

## 3. What the PE does not do meanwhile

- **No PE action is taken on a disposition before it is given.**
  - M-2 stays OPEN.
  - M2-A1 r3 and M2-A2 are not recorded as criterion amendments.
  - D-A, DF-1 and SQR are not built.
- **The P1a-R / P1b work** (docs/323) runs in parallel and does not depend on these answers.
  - It is confined to the D-K′ intermediate and the even-R domain (AQ-3).
