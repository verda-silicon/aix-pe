# 06. Workload format `aix-pe-workload`, version 1

One JSON file (optionally gzip) describes one run for all three simulation layers. `tools/workload.py` reads and writes it and
converts the run files of the SV bench in both directions (`from_legacy`, `to_legacy`); `python3 tools/workload.py info <file>`.

**This is not an instruction set.** A tile is the macro-operation the PE's sequencer issues to the matrix engine (dimensions, operand
blocks, mode), as in aix-arch; descriptors keep the semantics of the RTL interfaces they are driven into. Nothing in `sim` is
architectural: those are commands to the simulation harness.

```jsonc
{
  "format": "aix-pe-workload", "version": 1,
  "id": "...", "description": "...",
  "source": {                       // where the workload comes from; the cycle model needs suite + config_id
    "repository": "...", "commit": "...", "suite": "regress", "config_id": "...", "generator": "...",
    "categories": ["..."], "held_out": false,
    "expected_cycles": 612          // the RTL result aix-arch recorded for this run (null if none)
  },
  "hardware": { "R": 8, "C": 8, "KMAX": 16, "F": 4, "NC": 2, "L0NB": 4, ... },   // every rtl parameter of config/schema.yaml; must equal the build
  "sim": {                          // SIMULATION COMMANDS
    "seed": 1, "max_cycles": 300000,
    "options": { "prof": 6, "cyc": 1, "dmamb": 32000, "dmalanes": 2, "dmacap": 256, "prw": 0, "pdm": 2, "pgc": 1, "pgi": 3,
                 "lkmode": 3, "lkpw": 2, "stall": 1, ... }                       // run options, docs/05
  },
  "operands": {                     // operand blocks, BF16, row-major hex (4 digits per element)
    "A": [ { "id": 0, "m": 8, "k": 16, "data": "bf4b3f4d..." } ],
    "B": [ { "id": 0, "k": 16, "n": 8, "data": "..." } ]
  },
  "tiles": [ {                      // in issue order per partition; ids consecutive from 0
    "id": 0, "segment": 0,          // segments run one after the other (a mode change between FULL and SPLIT needs a new segment)
    "partition": 0, "full": 1,      // FULL: partition 0, the whole array. SPLIT (full = 0): partition 0 or 1, half the rows each
    "shared_b": 0,                  // SPLIT partition 1 reads partition 0's B buffer (shared weights)
    "m": 8, "k": 16, "n": 8, "a": 0, "b": 0,          // tile dimensions, operand blocks
    "arrival": 0,                   // cycles the tile is held back after it becomes the next one
    "result_base": 256, "result_stride": 4, "result_nbytes": 32,   // where its rows go: logical word of row 0, words per row, bytes per row
    "expected": "44a0da00..."       // m x n binary32 results, row-major hex (8 digits) - the functional reference
  } ],
  "dependencies": { "A": [[block, tile]], "B": [] },   // an operand block that is the result of an earlier tile (a chain)
  "memory_image": [ [word_address, "hex word"] ],      // L0 contents before the run (most significant byte first)
  "operand_schedule": [ { "kind": "A", "block": 0, "beat": 0, "shift": 0, "nbytes": 32, "words": [0, 1] } ],   // where each feeder beat of each block lies in L0
  "dma": {                          // present with hardware.DMA
    "transfers": [ { "id": 0, "kind": "A", "block": 0, "slot": 0, "base": 0, "words": 16, "glg": 2, "g0": 0,
                     "after_tile": -1,      // may start when this tile has been accepted (-1: at once)
                     "initial": 0,          // 1: the block is already in the image
                     "payload_bytes": 256, "data_offset": 0 } ],
    "data": [ "hex word", ... ]             // the source stream, in transfer order
  },
  "vector": {                       // present with hardware.GVU: operations of the synthetic memory client
    "loop": 0,                      // 1: the list repeats while tiles are outstanding
    "operations": [ { "id": 0, "op": 7,     // bit 0 read s0, bit 1 read s1, bit 2 write d, bit 3 function variant
                      "s0": 256, "s1": 452, "d": 516, "words": 16, "glg": [2, 2, 2], "g0": [0, 0, 0],
                      "after_tile": 0, "not_before_cycle": 0, "critical": 1 } ],
    "tile_needs": [ [tile, operation] ]     // the tile waits for this operation (its operand is the operation's result)
  }
}
```

Addresses are L0 word addresses (`L0MAP = 0`: bank = address mod `L0NB`). A region with `glg`, `g0` maps logical word `u` to
`(u >> glg) * L0NB + g0 + (u mod 2^glg)`: a group of `2^glg` banks starting at bank `g0`.

What the format can express and where: FULL and SPLIT modes (`full`, `partition`, `segment`), operand addresses (`operand_schedule`),
tile dimensions, DMA transfers, dependencies (`dependencies`, `after_tile`, `tile_needs`), expected output (`expected`; the final memory
follows from it), randomized backpressure (`sim.options.stall` with `sim.seed`), simulation limits (`max_cycles`), the hardware
configuration (`hardware`) and the initial memory image.

## Converter

- `from_legacy(run, workdir)`: `<id>.vec`, `.sched`, `.l0img`, `.resmap`, `.dma`, `.gvu` and the run dictionary of the aix-arch harness
  (parameters, options, seed) to a workload.
- `to_legacy(workload, dir)`: the same files again and the plusargs; this is how the SV bench is given a workload file.
- The round trip is exact (`tests/unit/test_workload.py::test_round_trip_through_the_bench_files`).

`tools/suites.py` generates the workloads of the aix-arch suites with the unchanged generator and its seeds; fifteen of them are
committed under `tests/workloads/` (`index.json` lists what each covers).
