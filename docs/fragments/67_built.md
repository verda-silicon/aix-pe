All of it is behind parameters whose defaults are the subsystem of the tag `pe1_4-closure` (section 6 shows that the defaults reproduce the records).

| parameter (top) | default | stage-d working value | what it is |
|---|---|---|---|
| `L1CFGV` | 0 | 1 | validated configuration (mechanism M1) |
| `L1OWN` | 0 | 1 | region ownership (M2 to M7); needs `DMAC = 1`, `L1CV = 2`, a second L1 port |
| `L1OWNR` | 8 | 8; swept 2, 4, 8, 16 | table entries; an entry is an arena. NOT a decision |
| `L1OWNGW` | 4 | 4; 1 and 2 in formal and protocol runs | generation width. NOT a decision |
| `DOBYP` | 0 | 0 and 1 measured | read-out engine variant B: start in the cycle of the authorization |

| file | new or changed | what |
|---|---|---|
| `rtl/l1/l1_cfg.v` | new | M1: a window reaches a port guard only as a VALID update; an invalid one is answered with an error and changes nothing; no opening without one; the active copy the PE's controllers read |
| `rtl/l1/l1_own.v` | new | M2, M3, M5, M7: the table (state, range, generation, manager, writer, readers), the permission check by index, the outstanding counts per entry and port, retirement, one control operation per cycle |
| `rtl/l1/l1_front.v` | new | between the clients and `rtl/l1/l1_top.v`: the two modules above, the refusal with codes 8 to 11 in front of the guard, the end of a read request counted from the words the client takes |
| `rtl/dma/l0_dma_out_b.v` | new | M6: the read-out engine with the L1 request one descriptor AHEAD of the reads (Option B). A copy of the PE-1.3 engine with the changed places marked |
| `rtl/dma/l0_dma_out_guard_b.v` | new | M4, M6: token and seal flag per descriptor, the outcome DENIED, the seal by completion as one control operation of port 0 |
| `rtl/dma/l0_dma_in.v` | changed, `OWN = 0` unchanged | the token with the L1 read request; a refusal for ownership ends the descriptor DENIED and is not a link error |
| `rtl/matrix_subsystem_top.sv` | changed, defaults unchanged | parameters, pins, the front between the clients and the L1, the variants B when `L1OWN = 1`; the simulation-only completion monitors count from authorization when `L1OWN = 1` |
| `rtl/l1/l1_top.v`, `l1_guard.v`, the channels, the interconnect, `rtl/dma/l0_dma_out.v`, `l0_dma_out_guard.v`, `dma_link.v`, the matrix engine | **byte-identical to the tag** | `tests/unit/test_pe1_5a.py` pins exactly which files differ |

There is no hardware scheduler: the table refuses or accepts; it holds no request, waits for nothing and orders nothing. Sealed-up-to marks and a per-block table are
not implemented (docs/65 section 6).

**Option B as built.** The preflight (docs/66) stands. A descriptor leaves the engine's queue when its ONE L1 write request is answered. Accepted: it is authorized
and waits in a one-descriptor slot for the read stage. Refused for ownership: it is dropped there, having read nothing, reserved nothing and released nothing,
and the guard reports DENIED in acceptance order. The read stage, the reservation of the response store and the early source release at the last read grant are
the PE-1.3 engine's, text for text. No interface towards the L0 changed and no dependency cycle was added. The measured cost is in sections 7 and 8.
