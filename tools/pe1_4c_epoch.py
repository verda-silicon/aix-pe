#!/usr/bin/env python3
"""The risk of epoch wraparound without quiescence, demonstrated (PE-1.4 closure; plan section 13.6: "a test or formal counterexample demonstrating
the risk of epoch wraparound when the required quiescence assumption is removed"; docs/39 section 2.2).

    python3 tools/pe1_4c_epoch.py [--out results/pe1_4_closure/epoch_wraparound.json]

Vehicle: the path of contract version 2 (DMAC = 0, config/pe13_dev.yaml) with the BEHAVIOURAL L1 model of PE-1.3 told NOT to flush at a reset of the
PE (its option flush = 0: it keeps committing and acknowledging across the reset; PE-1.3 called that "not a legal L1"). That is exactly a link
without the quiescence that the flush handshake of contract version 3 establishes. The epoch of the link has 2 bits and goes up by one at every reset.

  A  three resets: a read-out descriptor with identifier 5 is issued in epoch 0; its acknowledgment is on its way (the model's acknowledgment latency)
     when the PE is reset three times. In epoch 3 a new descriptor with the same identifier is issued. The old acknowledgment arrives, carries epoch
     0, and is ignored: the epoch does its work.
  B  four resets: the same, but the new descriptor is issued in epoch 4, which the 2-bit epoch presents as 0. The old acknowledgment arrives while the
     new descriptor's last words are not yet committed, carries its identifier and its epoch, and COMPLETES IT. The reference checker of contract
     version 2 reports a completion before the last commit.
  C  the closed path (contract version 3): six resets of the PE with the same identifiers in flight, the port flushed every time, on the RTL L1:
     nothing of before a reset reaches the PE after it (the protocol scenario six_pe_resets_same_identifiers; its result is read from the record).
No width makes B safe: with any number of epoch bits a later reset count repeats the value. What makes C safe is that after the flush nothing of the
old epoch exists.
"""
import json, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
import bidir as B, gen_params as GP, pe_run as P  # noqa: E402
from fwd_stimulus import SplitMix64  # noqa: E402
from model.reference import bidir_contract as BC  # noqa: E402


def stimulus(hw, resets, klat):
    """one read-out descriptor (identifier 5, 4 words) in epoch 0; `resets` resets of the PE; then a read-out descriptor of 24 words with the same identifier"""
    WB, NB = hw["L0WB"], hw["L0NB"]; lg = NB.bit_length() - 1
    g = SplitMix64(1405); rw = lambda: bytes((g.u32() & 0xFF) | 1 for _ in range(WB))
    L = dict(B.LDEF, wlat=12, klat=klat, flush=0, settle=320, ew=min(4, hw["DONO"]), iw=min(4, hw["INGNI"]))
    T = ["C 4 0 2 1 3 2 0 1 3 2", "Z 6000", "L " + " ".join(str(L[k]) for k in B.LDEF)]
    T += [f"M {a} {B.hexw(rw())}" for a in range(96, 176)]
    at = 25
    for e in range(resets + 1):
        T.append("E")
        if e == 0: T.append(f"O 0 96 4 0 {lg} 0 0 5 -1")
        if e == resets: T.append(f"O 0 112 24 0 {lg} 0 {64 * WB} 5 -1")
        if e < resets: T.append(f"R {at} 2"); at += 25
    return "\n".join(T) + "\n"


def run_case(name, resets, klat, work):
    hw = dict(B.DEV); cfg = P.config_for(hw)
    exe = B.build_cpp(cfg)
    text = stimulus(hw, resets, klat)
    stim, log = os.path.join(work, f"{name}.stim"), os.path.join(work, f"{name}.log")
    open(stim, "w").write(text)
    subprocess.run([exe, "--stim", stim, "--out", log], capture_output=True, text=True, check=True)
    lines = open(log).read().splitlines()
    F = BC.check(text, lines, hw, dict(ignored_acks=True))
    cnt = lambda k: sum(1 for l in lines if l.startswith(k + " "))
    od = [l.split() for l in lines if l.startswith("odone ")]; ka = [l.split() for l in lines if l.startswith("kack ")]; rs = [l.split() for l in lines if l.startswith("reset ")]
    return dict(case=name, resets=resets, epoch_of_the_new_descriptor=resets, epoch_as_the_link_shows_it=resets & 3, acknowledgment_latency=klat, completions=[(int(p[1]), int(p[2])) for p in od],
                acknowledgments=[(int(p[1]), int(p[2]), int(p[3])) for p in ka], reset_cycles=[int(p[1]) for p in rs], ignored_acknowledgments=cnt("kign"), findings=F,
                completed_before_its_last_commit=any("before its last word was committed" in f for f in F))


def main():
    a = sys.argv[1:]
    out = a[a.index("--out") + 1] if "--out" in a else os.path.join(ROOT, "results", "pe1_4_closure", "epoch_wraparound.json")
    work = os.path.join(P.BUILD, "pe1_4c_epoch"); os.makedirs(work, exist_ok=True)
    A = run_case("A_three_resets_epoch_3", 3, 105, work)
    Bc = run_case("B_four_resets_epoch_wraps_to_0", 4, 105, work)
    rec = os.path.join(ROOT, "results", "pe1_4_closure", "protocol", "protocol.json")
    C = None
    if os.path.exists(rec):
        rows = [r for r in json.load(open(rec))["rows"] if r["scenario"] == "six_pe_resets_same_identifiers"]
        C = dict(case="C_closed_path_six_resets", runs=len(rows), passed=sum(r["passed"] for r in rows), resets=sum(r["resets_pe"] for r in rows), findings=sum(len(r["findings"]) for r in rows))
    ok = (not A["completed_before_its_last_commit"]) and A["ignored_acknowledgments"] >= 1 and Bc["completed_before_its_last_commit"] and (C is None or (C["runs"] and C["passed"] == C["runs"]))
    doc = dict(what="epoch wraparound without quiescence (plan section 13.6): A the epoch protects while it does not repeat; B it repeats after four resets and a stale acknowledgment completes a new descriptor; "
                    "C with the flush of contract version 3 nothing stale exists", evidence="RTL-SIMULATED (A, B: contract version 2 path with the behavioural L1 model, not flushing: a MODEL of a link without quiescence; C: closed path on the RTL L1)",
               as_expected=bool(ok), A=A, B=Bc, C=C)
    os.makedirs(os.path.dirname(out), exist_ok=True); json.dump(doc, open(out, "w"), indent=1)
    print(f"epoch wraparound: A (3 resets) ignored acknowledgments {A['ignored_acknowledgments']}, early completion {A['completed_before_its_last_commit']}; "
          f"B (4 resets, epoch shows {Bc['epoch_as_the_link_shows_it']}) early completion {Bc['completed_before_its_last_commit']}: {[f for f in Bc['findings'] if 'before its last' in f][:1]}; C {C}; as expected: {ok}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
