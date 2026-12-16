- **Total cycles:** each variant costs 3 to 4 cycles per run, both together 7 to 8, on runs of 9,500 to 51,000 cycles: +0.02 % and +0.04 %. On the two short
  held-out workloads (945 and 2,376 cycles) the same handful of cycles is +0.24 % to +0.54 %. At 2 entries the largest figure is the same workload as in stage d
  (`kx64_result_heavy`: one result arena; +191 cycles against +165 with the reference).
- **Authorization latency and sustained throughput:** one cycle per NEW request with the registered check, none without it; distinct requests back to back go from
  one per cycle to one every two cycles per port and direction; identical ones stay at one per cycle. The PE issues one L1 request per descriptor and a
  descriptor takes many cycles, so this limit never bound in a workload run.
- **Short-descriptor latency and source-buffer holding time:** with the registered check a descriptor's L1 request is accepted one cycle later, so with the engine
  variant B its reads start one cycle later when the read stage is idle; the source is released at the last read grant as before. In a busy pipeline the request
  runs a descriptor ahead and nothing is added.
- **Control operations:** two cycles from acceptance to answer with registered control. A side effect worth knowing: the harness's manager no longer gets its
  first ACQUIRE of a reused entry refused. The answer of the RELEASE comes two cycles after its acceptance, and by then the entry has retired (0 retries in the
  registered-control runs, against one per reuse with the reference). The cycles are the same; a wasted control operation per reuse is gone.
- **Matrix wait:** no change beyond the cycles above.
