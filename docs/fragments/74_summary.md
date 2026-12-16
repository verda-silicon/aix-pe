**Outcome in one paragraph.** Stage e built a parameterized system-side agent in RTL (a stand-in, with its software and its external service as simulation
models), wrote the resource-dependency graph before trying policies, and measured urgency and credits through the agent in the provisional interface
configuration of the refinement. **The agent works and is cheap** (12 to 26 cycles per run against the ideal agent; about 1,070 flip-flops; its conservation
properties inductive with every input free). **Shared credits beat a fixed split** (a fixed split costs up to 33 % when credits are scarce), and a reserve
costs nothing measurable at 3 credits while giving each direction a guarantee; no mode is adopted. **Retirement-aware urgency has no effect, and static
priority for the PE can cost 12 %: a negative result; no priority mechanism is adopted.** Wrong hints break nothing. The scheduling model agrees with the RTL
agent within a few tenths of a percent for latencies up to 64 cycles, a shared link and non-binding credits, and is outside its validated domain at a latency
of 256 cycles. **Unfavourable or open:** two formal checks of the agent's bounded progress TIMED OUT (NOT ESTABLISHED); AC-70 is only partly covered (no
saturating system port); denial and retry through the agent are shown in the unit bench only; every composition remains bounded; the three timeouts of stage d
remain unresolved; no CI result. Nothing is frozen; no PASS is declared; stage f is not started.

All 115 workload runs (48 + 40 + 18, and 9 additional ones recorded with their reason before execution; cap 150) pass every content check.
