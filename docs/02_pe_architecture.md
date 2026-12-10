# 02. PE architecture and what of it exists

## Intended long-term structure (PROPOSED as a whole)

```text
                NoC / External Interface            PROPOSED   no RTL here
                          |
                     L1 Memory                      PROPOSED   no RTL (capacity is an ASSUMPTION, docs/04)
                          |
                     DMA Engine                     PARTLY     l0_ingress + l0_dma: the L0 write side only
                          |
                    Banked L0                       RTL        l0_banked, l0_warb, l0_reader; banks are a behavioural model
                    /       \
            Operand Feeder   GVU                    RTL / STAND-IN   mx_feed is RTL; l0_vsyn imitates a vector unit's memory traffic
                  |
           Operand Contexts                         RTL        inside mx_stream (two contexts per buffer); their MANAGER is not RTL
                  |
       Partitionable Matrix Engine                  RTL        mx_stream, mx_cell
                  |
        Accumulator / Converter                     RTL        mx_stream (converter), win2f32
                  |
           Result / Epilogue                        RTL / FIXED   drain_fwd: FIFO + a fixed epilogue register; not programmable
                  |
         Writeback / Forwarding                     RTL / TIED OFF   l0_wback; the forward port of drain_fwd is tied off
```

The command processor, instruction queues and semaphore engine coordinate asynchronous execution. Of these, the semaphore engine and
four instruction queues exist as RTL - in the phase-4 `pe_top`, for the phase-4 engine. No command processor exists.

## Two integration boundaries, kept apart

There are two tops, and PE-0 does not merge them (that is PE-2 and PE-7):

### `rtl/matrix_subsystem_top.sv` - the streaming matrix / L0 subsystem (new wiring, validated modules)

```text
                    d_* beat descriptors                tile issue (start, m k n, contexts, tag)
                          |                                   |
   +----------------------v-----------------+      +----------v-----------+
   | l0_reader x NP   (beat assembly)       |----->| mx_feed -> mx_stream |  operand contexts, array, converter
   +------^---------------------------------+ ld_* +----------+-----------+
          | read lanes                                        | out_* (accumulator rows)
   +------+---------------------------------+      +----------v-----------+
   | l0_banked: NB banks (l0_bank, 1R1W)    |      | drain_fwd            |  result FIFO (F rows)
   |   read arbitration, l0_warb per bank   |      +----------+-----------+
   +--^--------^-----------^--------^-------+                 | rows
      | writes | writes    | r / w  | writes       +----------v-----------+
      |        |           |        +--------------| l0_wback             |<-- wd_* result destination per tile
      |   +----+-----+ +---+------+                +----------------------+
      |   | l0_dma   | | l0_vsyn  |<-- gt_* synthetic vector operations
      |   +----^-----+ +----------+
      |        | words
      |   +----+-------+
      |   | l0_ingress |<-- ig_* physical refill link (or ds_* : abstract link, no buffer)
      |   +------------+<-- dt_* DMA transfer descriptors
      +-- bg_* external write client (lowest priority)
```

Everything that drives the left and top edges is **not RTL**: the tile sequencer with its operand-context bookkeeping, the DMA
scheduler, the refill link and whatever is upstream of it, the list of vector operations. In simulation these are the C++ harness
(`sim/cpp/pe_sim.cpp`) or, in the reference flow, the SV bench (`sim/sv/mx/tb_mxs.sv`). Both are behavioural stand-ins with explicit
interfaces (docs/05); they are not hardware and nothing about their cost or timing is claimed.

The module contains no logic of its own beyond continuous assignments the bench already had (concatenating the write clients, the
two-bit priority levels, the FIFO urgency threshold, the lane limit at the ingress buffer's output). Under `PE_SIM_PROBES` it also has
simulation-only probes of engine state and a backdoor to the bank contents; a synthesis or lint run without that define sees none of it.

Fixed in this top: streaming engine (not `mx_engine`), banked L0, result writeback present. Optional by parameter: DMA, ingress
buffer, synthetic vector client. The phase-4 engine, the bench's ideal operand source and its ideal result sink are reachable only
from the SV bench.

### `rtl/pe_top.v` - the phase-4 minimum PE (unchanged)

`mx_engine` (serialized), `drain_fwd`, `sem_engine`, four in-order instruction queues, two matrix sequencers; L0 pads are behavioural
memories; no DMA, no vector unit, no control processor (its own header says so). It executes macro-instructions end to end at 8x8 and
is validated by `tb_pe` (legacy flow). It does not contain the streaming engine, the feeder, the banked L0 or the writeback path.

## Implemented versus not implemented

| Subsystem | Status in this repository |
|---|---|
| Matrix compute cells, partitionable streaming engine, operand contexts (storage and ownership bits), accumulator conversion | implemented RTL, validated (RTL-SIMULATED) |
| Operand feeder; L0 reader | implemented RTL, validated |
| Banked L0 interconnect, read / write arbitration (W0 to W3, round robin, FIFO-aware), bounded wait | implemented RTL, validated; the write arbiter's local properties FORMALLY-VERIFIED |
| L0 SRAM | behavioural model behind a macro-shaped interface; no macro |
| Result FIFO, writeback into L0 | implemented RTL, validated |
| DMA | experimental RTL: transfer descriptor to L0 words, and an ingress buffer. No L1 side, no read-out direction, no addressing of anything but L0 |
| Synthetic vector traffic | experimental RTL traffic generator. **Not** a vector unit; executes no vector instruction |
| Semaphore engine, instruction queues | implemented RTL, validated - integrated only with the phase-4 engine |
| Tile sequencer / operand-context manager for the streaming engine | behavioural (C++ / SV) |
| DMA scheduler, refill link, upstream queue, credits | behavioural (C++ / SV) |
| L1, RVV GVU, programmable epilogue, persistent K-blocking, matrix-vector forwarding, command processor, NoC | not implemented (PROPOSED; docs/12) |

Full inventory: docs/03.
