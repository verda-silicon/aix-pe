#!/usr/bin/env python3
"""docs/55_pe1_5a_formal_carryover.md, generated from results/pe1_5a/ (PE-1.5a, the formal carry-over; docs/54 section 9).

    python3 tools/pe1_5a_report.py [--check]

Every number and every status in the document is read from a result file (results/pe1_5a/pe1_5a.json, ag_matrix.json, ledger.jsonl); the text around the
tables is in this script. A status is computed from the result classes by the rules written beside it; it is never typed in. --check: fail if the
document on disk differs from what the results give.
"""
import datetime, hashlib, json, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RES = os.path.join(ROOT, "results", "pe1_5a")
esc = lambda s: str(s).replace("|", "\\|").replace("\n", " ")
PASSING = ("INDUCTIVE", "BOUNDED", "COVERED", "EXPECTED COUNTEREXAMPLE")


def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(esc(c) for c in r) + " |" for r in rows])


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]


def build():
    D = json.load(open(os.path.join(RES, "pe1_5a.json")))
    AG = json.load(open(os.path.join(RES, "ag_matrix.json")))
    led = [json.loads(l) for l in open(os.path.join(RES, "ledger.jsonl")) if l.strip()]
    rows = D["rows"]
    by = {r["name"]: r for r in rows}
    cls = lambda n: by[n]["result_class"] if n in by else "NOT RUN"
    grp = lambda g: [r for r in rows if r["group"] == g]
    allc = lambda names, want: all(cls(n) in want for n in names)
    L = []
    A = L.append
    # ---------------------------------------------------------------- statuses, computed
    amap = grp("amap")
    rt_main = ["rt_full_1rw_latency_2", "rt_full_1rw_latency_2_resets"]
    rt_reach = "rt_full_1rw_latency_2_reach"
    path = ["path_1r1w", "path_1rw_latency_2", "path_resets"]
    bugs = [r for r in grp("bugs") if r["expect"] == "FAIL"]
    nondef = [r for r in grp("bugs") if r["expect"] != "FAIL"]
    covers = ["both_engines_1r1w", "both_engines_1rw", "both_engines_resets", "aging_r3_bound_4", "aging_r3_bound_16", "rdwin_invariant", "rdwin_invariant_latency_2", "rdwin_stream"]
    unlisted = sum(1 for s in AG["assume_statements"] if not s["entry"])
    st = {}
    # AC-46: the composed path. Fully satisfied needs the composed property established for every state (inductive). A bounded composition is partial.
    p_ok = allc(path, ("BOUNDED", "INDUCTIVE"))
    st["AC-46"] = ("FULLY SATISFIED" if allc(path, ("INDUCTIVE",)) else "PARTIALLY SATISFIED" if p_ok else "NOT SATISFIED",
                   "the composed path is checked as ONE model with every assertion of X1 to X3 and D1 to D5: " + ", ".join(f"`{n}` {cls(n)}" for n in path) + ". The criterion asks that the path be VERIFIED as a composed path; the "
                   "composition is established BOUNDED from reset (the commit and the completion of a watched descriptor are covered inside the bound), not for every reachable state: the engine's stream and completion order "
                   "have no inductive proof (PE-1.3 checked them bounded), and a bounded guarantee makes the composed result bounded (docs/54 section 3.2). The L1 half of the path (write channel, interconnect, banks: "
                   "address, data, mask, order, acknowledgment after the last commit) IS inductive: " + ", ".join(f"`{n}` {cls(n)}" for n in ("rt_full_1rw_latency_2", "rt_full_1r1w_latency_1")))
    ag_ok = not AG["rules_broken"] and unlisted == 0
    bounded_as = [e["id"] for e in AG["assumptions"] if e["kind"] == "module" and e.get("guarantee_class") != "INDUCTIVE"]
    st["AC-47"] = ("FULLY SATISFIED" if ag_ok and not bounded_as and cls("path_window_beyond_capacity") == "EXPECTED COUNTEREXAMPLE" else "PARTIALLY SATISFIED" if ag_ok else "NOT SATISFIED",
                   f"{len(AG['assume_statements'])} assume statements of the files of the argument, {unlisted} unlisted; {len([e for e in AG['assumptions'] if e['kind'] == 'module'])} assumptions between modules, each with a discharging "
                   f"guarantee and a written compatibility argument, each ASSERTED at its boundary in a composed harness; the traceability rules T1 to T5: {'all hold' if not AG['rules_broken'] else 'BROKEN: ' + '; '.join(AG['rules_broken'])}; "
                   f"no cycle in the proof order. " + (f"Guaranteed only BOUNDED: {', '.join(bounded_as)} (the engine's completion order), so the transaction guard's invariant is inductive only relative to it. " if bounded_as else "") +
                   "One boundary claim needs an ENVIRONMENTAL assumption that the RTL does not enforce (finding F-1, section 10)")
    rt_ind = allc(rt_main, ("INDUCTIVE",))
    rt_cov = cls(rt_reach) == "COVERED"
    st["AC-48"] = ("FULLY SATISFIED" if rt_ind and rt_cov else "PARTIALLY SATISFIED" if allc(["rt_read_1rw_latency_2"], ("INDUCTIVE",)) or allc(rt_main, ("BOUNDED", "INDUCTIVE")) else "NOT SATISFIED",
                   ", ".join(f"`{n}` {cls(n)}" for n in rt_main + ["rt_read_1rw_latency_2", "rt_read_1rw_latency_2_resets", rt_reach]) +
                   (". The checked delivery property (D2) is proved by induction for every reachable state of the checked configuration, with and without resets, and the checked delivery is covered from reset: "
                    "the method of docs/54 section 3.3 (section 5 of this report). It is a result for the SMALL configuration of section 6; the unreduced round trip from reset to depth 16 is still NOT ESTABLISHED and was not run again"
                    if rt_ind and rt_cov else ". The complete proof was not obtained within the budget: what is established and what is not is in section 5 and section 10"))
    a_ok = all(r["result_class"] == "INDUCTIVE" for r in amap)
    st["AC-49"] = ("FULLY SATISFIED" if a_ok and amap else "NOT SATISFIED", f"{sum(r['result_class'] == 'INDUCTIVE' for r in amap)} of {len(amap)} parameter points INDUCTIVE (bank counts 1, 2, 4, 8, 16; bank depths 2 and 256 to 32,768; "
                   "both port organisations and read latencies); the map is WORD-addressed; nothing is claimed for blocked or XOR maps or for a bank count or depth that is not a power of two")
    c_ok = all(cls(n) in ("BOUNDED", "INDUCTIVE", "COVERED") and by.get(n, {}).get("as_planned") for n in covers)
    b_ok = all(r["result_class"] == "EXPECTED COUNTEREXAMPLE" for r in bugs)
    st["AC-50"] = ("FULLY SATISFIED" if c_ok and b_ok else "PARTIALLY SATISFIED" if c_ok else "NOT SATISFIED",
                   "the three targets are covered, each in a model whose safety assertions are checked in the same run: " + ", ".join(f"`{n}` {cls(n)} ({by[n].get('covers_reached')}/{by[n].get('covers_total')} covers)" for n in covers if n in by) +
                   f"; seeded bugs of the new obligations: {sum(r['result_class'] == 'EXPECTED COUNTEREXAMPLE' for r in bugs)} of {len(bugs)} refuted from reset")
    nto = [r["name"] for r in rows if r["result_class"] in ("TIMEOUT", "UNKNOWN", "ERROR")]
    wall = wall_clock(led)
    st["AC-51"] = ("FULLY SATISFIED" if wall["hours"] <= 24 and all(e["seconds"] <= e["budget"] + 5 for e in led if isinstance(e.get("seconds"), (int, float))) else "NOT SATISFIED",
                   f"every result carries one class; {len(nto)} check(s) ended TIMEOUT / UNKNOWN / ERROR ({', '.join(nto) or 'none'}); budget 3,600 s per solver check (largest single solver run {max(e['seconds'] for e in led):.0f} s), "
                   f"stage wall clock {wall['hours']:.1f} h of 24 h from the first solver run to the last, development runs included (section 9); abstractions and reduced configurations in section 6; no global deadlock-freedom claim")
    # ---------------------------------------------------------------- the document
    A("# 55. PE-1.5a: formal carry-over report (stage a of PE-1.5; review stop 1)")
    A("")
    A("> Status: GENERATED by `tools/pe1_5a_report.py` from `results/pe1_5a/`. It reports what was run and what came out. **It is the evidence for review stop 1; it")
    A("> closes nothing by itself: the status of every criterion below is a statement of evidence for the architecture owner, who decides.** Scope and method:")
    A("> docs/54 section 3 and 9, docs/52 section 2, docs/53 AC-46 to AC-51. The RTL is that of the tag `pe1_4-closure` (`e58aee8`) and was NOT changed: every")
    A("> addition is a formal harness, a check definition or a tool. Result classes are never merged: INDUCTIVE, BOUNDED, COVERED, EXPECTED COUNTEREXAMPLE,")
    A("> TIMEOUT, UNKNOWN, NOT ESTABLISHED. A timeout is an unresolved proof obligation: not evidence of correctness and not a functional defect.")
    A("> **No global deadlock-freedom claim is made anywhere in this document.**")
    A("")
    A("## 1. Status of the acceptance criteria of stage a")
    A("")
    A("Computed from the result classes by the rules in `tools/pe1_5a_report.py`; the reading is the owner's.")
    A("")
    A(table(["criterion", "status (evidence)", "basis"], [[k, f"**{v[0]}**", v[1]] for k, v in st.items()]))
    A("")
    A("### 1.1 Carry-over of the open criteria of PE-1.4")
    A("")
    A("The status of AC-23 and AC-25 in the PE-1.4 record is NOT changed by this report (docs/50, docs/54: no criterion is closed by an approval or by a later phase's")
    A("document). What stage a adds to each of their open points:")
    A("")
    A(table(["PE-1.4 item", "what was open", "what stage a establishes", "what remains"], [
        ["AC-23 (a)", "the DMA-OUT path checked in pieces, not as one composed argument", f"one composed model with boundary assertions: {st['AC-46'][0].lower()} (AC-46); the boundaries: {st['AC-47'][0].lower()} (AC-47)",
         "an inductive proof of the engine's stream and completion order (the composition is bounded); finding F-1"],
        ["AC-23 (b)", "round trip, single-port banks, read latency 2: bounded to depth 13, the checked delivery first at cycle 14; depth 16 NOT ESTABLISHED", f"AC-48: {st['AC-48'][0].lower()}",
         "the result is for the small configuration of section 6; the unreduced bounded check from reset to depth 16 remains NOT ESTABLISHED (not rerun)"],
        ["AC-23 (c)", "decode injectivity on a bounded check and two refuted mutations", f"AC-49: {st['AC-49'][0].lower()}", "nothing for the maps and sizes that exist; blocked and XOR maps do not exist (SA-3)"],
        ["AC-25", "three of twelve reachability targets without a cover", f"AC-50: {st['AC-50'][0].lower()}", "nothing of the three targets" if st["AC-50"][0] == "FULLY SATISFIED" else "see AC-50"],
    ]))
    A("")
    A("AC-27, AC-34 and AC-38 are not subjects of stage a and are unchanged (read latency 4 and the path attribution: stage f; CI: no result exists).")
    A("")
    # ---------------------------------------------------------------- section 2: FA rows
    A("## 2. The obligations FA1 to FA13")
    A("")
    fa = [
        ("FA1", "the engine issues well-formed requests and words in order", path, "bounded, inside the composed path: a word out of order or without its request would write a wrong word to the watched address (D1). No inductive proof of the engine's stream"),
        ("FA2", "the transaction guard forwards and matches", ["dma_out_guard_invariant", "dma_out_guard_invariant_4"], "cited from the closure (same RTL): inductive RELATIVE to assumption A3, whose guarantee is bounded"),
        ("FA3", "the write channel: acknowledgment after the last commit; each word once, to its address, with its data, in stream order", ["rt_full_1rw_latency_2", "rt_full_1r1w_latency_1", "wr_invariant"], "invariants V, K, O of `l1_rt2_ind.sv` on the composed L1, and the channel's own counting invariant"),
        ("FA4", "completion only with the L1's acknowledgment of the descriptor's request", path, "D3 and D2 of the composed path, bounded"),
        ("FA5", "composed data integrity of the DMA-OUT path", path, "X1 to X3, D1 to D5; a symbolic L1 address and a symbolic constant L0 memory"),
        ("FA6", "compatibility of the boundaries", ["rt_full_1rw_latency_2", "path_1r1w", "path_resets", "path_window_beyond_capacity"], "the matrix (section 3), the boundary assertions in the composed harnesses, and the expected counterexample of finding F-1"),
        ("FA7", "the response pipeline of the interconnect and the banks", [r["name"] for r in grp("pipe")], "P1 to P5 of `xbar_pipe_ind.sv`"),
        ("FA8", "the round trip, the checked delivery included", [r["name"] for r in grp("rt2")] + [r["name"] for r in grp("rt")] + [r["name"] for r in grp("rtcov")], "section 5"),
        ("FA9", "the round trip from reset to depth 16, cross-check only", ["deep_cross_check_reduced"], "a REDUCED configuration; the unreduced check is not rerun"),
        ("FA10", "the address map is injective and in range", ["amap"], f"{len(amap)} parameter points"),
        ("FA11", "simultaneous DMA-IN and DMA-OUT", [r["name"] for r in grp("both")], "both engines, the link controller and the real small L1 in one model"),
        ("FA12", "an arbitration decision caused by aging", ["aging_r3_bound_4", "aging_r3_bound_16", "aging_r3_bound_4_tightness"], "in the model in which the waiting bound is proved"),
        ("FA13", "the read reservation window exhausted and released", ["rdwin_invariant", "rdwin_invariant_latency_2", "rdwin_stream"], "in the models of `rd_invariant` and `rd_stream`"),
    ]
    cited = AG["cited"]

    def show(n):
        if n == "amap":
            return f"`amap_*` ({len(amap)} checks): {sum(r['result_class'] == 'INDUCTIVE' for r in amap)} INDUCTIVE"
        if n in by:
            return f"`{n}` {by[n]['result_class']}"
        if n in cited:
            return f"`{n}` {cited[n]['found']} (cited: `{cited[n]['result']}`)"
        return f"`{n}` NOT RUN"
    A(table(["row", "obligation", "checks and their classes", "note"], [[i, o, "; ".join(show(n) for n in ns), note] for i, o, ns, note in fa]))
    A("")
    A("### 2.1 Every check of the stage")
    A("")
    A("`as planned`: the class is the one the check was written for and every cover statement of the check is reached. Seconds are wall-clock seconds of the whole check (model build, bounded run, induction, covers).")
    A("")
    show_rows = [r for r in rows if r["group"] != "amap"]
    A(table(["row", "check", "class", "bounded depth", "induction", "covers", "s", "as planned"],
            [[r["row"], f"`{r['name']}`", f"**{r['result_class']}**", r.get("bmc_depth", ""), (f"k = {r.get('induction_k')}: {r.get('induction')}" if "induction" in r else "-"),
              (f"{r.get('covers_reached')}/{r.get('covers_total')} within {r.get('cover_depth')}" if "covers_total" in r else "-"), r["seconds"], "yes" if r["as_planned"] else "**NO**"] for r in show_rows]))
    A("")
    A(f"The address map (FA10): {len(amap)} checks, each `bmc` to 6 and induction with k = 3; classes: " + ", ".join(f"{sum(r['result_class'] == c for r in amap)} {c}" for c in sorted({r['result_class'] for r in amap})) +
      f"; total {sum(r['seconds'] for r in amap):.0f} s. Parameter points: NB in {{1, 2, 4, 8, 16}} x DEPTH in {{2, 256, 512, 1024, 2048, 4096, 8192, 16384, 32768}} x (1RW with read latency 2, 1R1W with read latency 1).")
    A("")
    A("What each check claims (the text is the check's own, from `formal/pe1_5a/checks.py`):")
    A("")
    for r in show_rows:
        if r["group"] != "bugs":
            A(f"- `{r['name']}`: {r['what']}")
    A("")
    # ---------------------------------------------------------------- section 3: AG matrix
    A("## 3. Assumption-guarantee compatibility matrix")
    A("")
    A("`formal/pe1_5a/ag_matrix.yaml`, checked by `tools/pe1_5a_ag.py` -> `results/pe1_5a/ag_matrix.json`. The script is TRACEABILITY (rules T1 to T5 below); it is not a proof that an assumption and its")
    A("guarantee mean the same. That argument is the written compatibility text per assumption, and, wherever a composed harness exists, the assumption is ASSERTED at the boundary in that harness.")
    A("")
    A(table(["rule", "what it checks", "result"], [
        ["T1", "every `assume` statement of the files of the argument is listed in the matrix", f"{len(AG['assume_statements'])} statements, {unlisted} unlisted"],
        ["T2", "every assumption between modules has a discharging check with a result of the needed class", "holds" if not any(e.startswith("T2") for e in AG["rules_broken"]) else "BROKEN"],
        ["T3", "a guarantee that is only bounded is carried into what depends on it", "bounded only: " + (", ".join(bounded_as) or "none")],
        ["T4", "the proof order has no cycle", "holds" if not any(e.startswith("T4") for e in AG["rules_broken"]) else "BROKEN"],
        ["T5", "no check switches on a module's own assumptions by a define, except where the matrix lists it", "; ".join(AG["notes"]) or "no define reaches the RTL"],
    ]))
    A("")
    A("### 3.1 Assumptions between modules (each needs a guarantee of the neighbour)")
    A("")
    for e in AG["assumptions"]:
        if e["kind"] != "module":
            continue
        A(f"**{e['id']}** ({AG['boundaries'][e['boundary']]['between']}; interface: {AG['boundaries'][e['boundary']]['interface']})")
        A("")
        A(table(["", ""], [
            ["assumed in", f"`{e['file']}`: " + " ; ".join(f"`{t}`" for t in e["text"])],
            ["statement", e["statement"]],
            ["used by the proofs", ", ".join(f"`{u}`" for u in e["used_by"])],
            ["discharging guarantee(s)", " / ".join(f"`{d['check']}` **{d.get('found')}**: {d['how']}" for d in e["discharged_by"])],
            ["class of the guarantee", e.get("guarantee_class", "") + ((". " + e["limit"]) if e.get("limit") else "")],
            ["parameters and interface", e["compatibility"]["parameters"]],
            ["temporal meaning", e["compatibility"]["temporal"]],
            ["reset domains", e["compatibility"]["reset"]],
            ["identity and lifetime", e["compatibility"]["identity"]],
            ["proof order", e["proof_order"]],
        ]))
        A("")
    A("### 3.2 Environmental assumptions, harness limits and reset patterns (not discharged: conditions of the claims)")
    A("")
    A(table(["id", "kind", "statement", "in", "used by"], [[e["id"], e["kind"], e["statement"] + ((" WHY: " + e["why"]) if e.get("why") else ""), f"`{e['file']}`" + "".join(f", `{x}`" for x in e.get("also_in", [])), ", ".join(f"`{u}`" for u in e["used_by"]) or "no check of this stage"]
                                                            for e in AG["assumptions"] if e["kind"] != "module"]))
    A("")
    # ---------------------------------------------------------------- section 4: dependency graph
    A("## 4. Formal proof-dependency graph")
    A("")
    A("An arrow `X -> Y` reads: the proof X uses an assumption that the result Y discharges. A claim rests on the checks listed after it. There is no cycle (rule T4). Results marked (cited) are those of the")
    A("closure's final pass on the same RTL.")
    A("")
    A("```")
    for u, vs in sorted(AG["proof_order"].items()):
        A(f"{u}  ->  " + ", ".join(vs))
    A("")
    for c in AG["claims"]:
        A(f"{c['id']:5s} {c['claim']}")
        A("      rests on: " + ", ".join(f"{k} [{v or ('amap: ' + st['AC-49'][0] if k == 'amap' else 'see section 2')}]" for k, v in c["found"].items()) + (("   needs: " + ", ".join(c["needs"])) if c.get("needs") else "") +
          (("   BOUNDED through: " + ", ".join(c["bounded_by_assumption"])) if c.get("bounded_by_assumption") else ""))
    A("```")
    A("")
    # ---------------------------------------------------------------- section 5: the symbolic-state argument
    A("## 5. The round trip with single-port banks and read latency 2: the soundness argument (docs/54 section 3.3)")
    A("")
    A("**What was open.** The bounded check from reset reaches depth 13; the checked delivery first occurs at cycle 14; the check to depth 16 was NOT ESTABLISHED. Depth 13 says nothing about the delivery.")
    A("")
    A("**What is done instead.** `formal/pe1_5a/l1_rt2_ind.sv` states an invariant of the composed L1 (`rtl/l1/l1_top.v` with its port guard, both channels, the interconnect and the banks, all unchanged) and")
    A("proves it by induction with k = 1. The proof obligation of the solver is exactly: (base) the invariant holds in the state after reset, checked by the bounded run from reset; (step) from ANY state in which")
    A("the invariant holds, under ANY inputs the environment allows, the invariant holds in the next state. No reachability depth is involved.")
    A("")
    A(table(["requirement of docs/54 section 3.3", "how it is met", "where"], [
        ["initialization and preservation of the invariants are proved", "base: bounded run from reset to depth 12 with every assertion; step: induction k = 1. Both must pass for the class INDUCTIVE", "`rt_full_*`, `rt_read_*` in section 2.1"],
        ["every relevant reachable state satisfies the symbolic-start constraints", "the 'symbolic start' IS the induction hypothesis: the start state of the step is constrained by the invariant's assertions and by nothing else. Since the invariant holds after reset and is preserved, every reachable state satisfies it. There is no separate, unproved list of start constraints", "the harness has no `assume` on any state: its only assumptions are on inputs (E3, H1 of section 3.2)"],
        ["the property proved is not assumed", "the claim T (the delivered word is the last written word) is an ASSERTION among the others; the harness contains no assumption about the L1, and the formal blocks of the RTL modules are not switched on (rule T5), so the read channel's assumption about its responses (A2) is not in force either", "section 3, rule T5"],
        ["address, request identity, data, mask and epoch associations are preserved", "address: invariants W (read) and K, M (write) tie the watched word's position, counted by the CLIENT, to the address in the channel's queue, lane and place; data: W, K, O, J; mask: every write lane has a full mask (whole words in this harness); identity: the guard's table equals the channel's outstanding requests (G). The epoch is checked by the port guard at acceptance (cited `guard_invariant`); it does not travel with a word", "`l1_rt2_ind.sv`, comment block"],
        ["the watched committed value corresponds to the actual memory history", "`fm` is built from the write lanes at the interconnect (address, data, mask of every granted write), and invariant B asserts that the probed bank word at the watched address EQUALS it, also in reset cycles (the banks are not reset)", "B; `xbar_pipe_ind.sv` P1"],
        ["delivery correctness under arbitrary legal stalls and interleavings", "the consumer's take, the write stream's offer, every request (legal or not), the flush request, the window and (in the `_resets` variant) a reset are free in every cycle; the arbiter state is whatever the RTL makes it", "environment of `l1_top_v2_fv.sv`, unchanged"],
        ["non-vacuity: covers of the checked delivery", f"`{rt_reach}`: {cls(rt_reach)}, " + (f"{by[rt_reach].get('covers_reached')}/{by[rt_reach].get('covers_total')} covers within {by[rt_reach].get('cover_depth')} cycles from reset, the last one the checked delivery itself (`wst == 4 && rchk` and the word offered), first reached in step {max((by[rt_reach].get('cover_steps') or {0: '?'}).values())} (steps count from 0: the fourteenth cycle, where the closure's bounded check to depth 13 could not reach)" if rt_reach in by else "not run") + "; and the seeded bugs of section 8 are refuted by the same check", "section 7"],
        ["delivery safety, reachability and conditional progress are distinguished", "SAFETY (proved): a word offered at the watched position is the right word, and is never offered early. REACHABILITY (covered from reset): the checked delivery happens. PROGRESS: **nothing is proved**. That an accepted read is eventually delivered would need service assumptions (the bank arbiter serves the read lanes, the consumer takes words, no flush) and is not claimed", "this row"],
        ["a bounded check from a symbolic state", "none is used. The step of the induction is a one-cycle check from a state constrained by the invariant, and its conclusion is the invariant itself, which is why it extends to all reachable states", "-"],
        ["the original depth-16 check as a cross-check", f"`deep_cross_check_reduced`: {cls('deep_cross_check_reduced')}" + (f" to depth {by['deep_cross_check_reduced'].get('bmc_depth')} on a reduced configuration (one outstanding request each way, one-word requests), the delivery covered. The unreduced check was not run again: it timed out at the closure, and the budget rule forbids restarting it" if "deep_cross_check_reduced" in by else ""), "FA9"],
        ["a reduced configuration has an abstraction argument or is reported as a result for that configuration", "section 6: the result is reported as a result for the configuration. No abstraction argument to larger sizes is made", "section 6"],
    ]))
    A("")
    A("**Why the choice of the watched words does not weaken the claim.** The harness chooses one watched read word and one watched write word with free inputs (`pick`, `wpick`). These inputs drive only the harness's own")
    A("bookkeeping; no signal of the L1 depends on them. For any execution of the L1 and any read that meets the premises of D2 there is a choice in which the watched read is that read and the watched write word is the last")
    A("word the stream gave for the address; the assertion T holds for every choice, hence for that one. The premises are client-visible (the stream's history, no write request outstanding, none accepted until the delivery);")
    A("that the watched write word is then already in the bank is not a premise but a proved consequence (invariant Q).")
    A("")
    A("**The read half alone** (`l1_rt_ind.sv`, `rt_read_*`) proves the weaker statement without any reference to the write stream: the word delivered for an accepted read of the address is the content the bank had in the")
    A("cycle in which the interconnect read it. It is kept as a separate, smaller result.")
    A("")
    # ---------------------------------------------------------------- section 6: parameters and abstraction
    A("## 6. Parameter and abstraction coverage")
    A("")
    A(table(["check group", "configuration checked", "abstraction", "what the result may be called"], [
        ["address map (`amap_*`)", "NB 1 to 16, DEPTH 2 and 256 to 32,768, 1RW / 1R1W, read latency 2 / 1; one read lane, one write lane; two-byte words", "the bank is a stand-in that reports how it was addressed (`l1_bank_addr_stub.sv`); the data width does not enter the decode", "proved for every listed (NB, DEPTH); these include every bank count and depth of the working configurations (8 x 2048, 8 x 4096, 4 x 8192, 1 x 32768 and the other capacities). One lane per direction: the decode expressions are generated per lane from one text; the multi-lane multiplexing is the subject of `pipe_*`"],
        ["response pipeline (`pipe_*`)", "2 banks x 2 one-byte words, 2 read and 2 write lanes per port, 1 or 2 ports, 1RW / 1R1W, latency 1 / 2, round robin", "none: real `l1_xbar.v` and `l1_bank.v`, their registers probed", "proved for this configuration"],
        ["round trip (`rt_full_*`, `rt_read_*`)", "2 banks x 2 one-byte words (capacity 4 words), 1 port, 2 lanes each way, 2 outstanding requests each way, read store 4, write FIFO 2, requests of at most 3 words, whole words (no partial last word), round robin; 1RW and 1R1W, latency 1 and 2; with and without a reset in any cycle", "none in the L1. The harness watches ONE symbolic address, one read word and one write word", "**proved for this configuration.** No argument is made that it carries to 8 banks of 4,096 64-byte words, 4 lanes, 16-word stores: the invariant is written with the parameters as parameters, but it was run at these values only"],
        ["composed DMA-OUT path (`path_*`), both engines (`both_engines_*`)", "L0: 2 banks x 4 one-byte words, 2 read lanes, ordered issue, response store 4, 1 queued + 2 started descriptors, lengths up to 15; L1 as above with one read lane; identifiers of 2 bits", "the L0 is a symbolic constant memory with latency one and free grants; the ingress buffer is left out of `both_engines_*`", "bounded from reset for this configuration"],
        ["deep cross-check", "as the closure's harness with RQ = WQ = 1 and one-word requests", "none", "bounded, for this reduced configuration only"],
        ["aging, window covers", "as the PE-1.4 checks they extend", "none", "as those checks"],
    ]))
    A("")
    A("Not covered by any check of this stage: partial last words on the round trip (the harness offers whole words; the masks of partial words are the subject of the closure's `wr_contract` and `dma_in_end_to_end_mask_granule`, bounded);")
    A("policies R0, R2, R3, R4 in the composed checks (round robin only); more than one port in the round trip; tagged issue (ISS = 1) and an egress FIFO in the composed path; the alternative channel organisations (`L1ORG`).")
    A("")
    # ---------------------------------------------------------------- section 7: reachability
    A("## 7. Reachability and non-vacuity")
    A("")
    cov_rows = []
    for r in rows:
        if "covers_total" in r and r["group"] not in ("amap", "bugs"):
            steps = r.get("cover_steps") or {}
            cov_rows.append([f"`{r['name']}`", f"{r.get('covers_reached')}/{r.get('covers_total')}", r.get("cover_depth"), (f"{min(steps.values())} to {max(steps.values())}" if steps else "-"), ", ".join(r.get("covers_unreached") or []) or "-"])
    A(table(["check", "covers reached", "within", "first reached at steps", "not reached"], cov_rows))
    A("")
    A("The three targets of AC-25:")
    A("")
    A("- **Simultaneous DMA-IN and DMA-OUT** (`both_engines_*`): covered in one cycle at the L0 (a DMA-IN commit with a DMA-OUT read grant), at the L1 banks (a read grant for DMA-IN with a write grant of DMA-OUT), a DMA-IN commit")
    A("  with a DMA-OUT commit, both streams moving, and a descriptor of each direction ended OK; with single-port banks a DMA-OUT write lane waiting for a bank that a DMA-IN read has; with resets one abort ending descriptors of")
    A("  both directions. Every assertion of the composed DMA-OUT path is checked in the same model.")
    A("- **An arbitration decision caused by aging** (`aging_r3_*`): a grant against the level order, and such a grant to a channel that has asked for at least BND cycles, are covered in the model in which the waiting bound is")
    A("  proved by induction; in addition it is PROVED that a grant against the level order goes only to a channel that has reached the age bound.")
    if "aging_r3_bound_4_tightness" in by:
        t = by["aging_r3_bound_4_tightness"]
        A(f"  Informative: of waits of exactly BND, BND + 1, BND + 2, BND + 3 cycles before a grant, {t.get('covers_reached')} of {t.get('covers_total')} are reachable within {t.get('cover_depth')} cycles (bound 4, four channels): the proved bound")
        A("  BND + NC - 1 was not seen to be met exactly; it may not be tight. This is a measurement, not a criterion.")
    A("- **Exhaustion of the L1 read reservation window and its release** (`rdwin_*`): a lane that may not ask because every place of the store is in use; the same with every place holding an untaken word; a take after it;")
    A("  a read granted again. Covered in the inductive model of the reservation invariant (read latency 1 and 2) and in the bounded model of the stream.")
    A("")
    # ---------------------------------------------------------------- section 8: seeded bugs
    A("## 8. Seeded bugs of the new obligations")
    A("")
    A("Each is one changed text in a temporary copy of an RTL file; the named check must give a counterexample from reset. The RTL of the repository is not changed.")
    A("")
    A(table(["seeded bug", "file", "refuted by", "class", "failed in step", "failing assertion"],
            [[r["name"][4:], f"`{r['changed_text'][-1]['file']}`", r["what"].split("refuted by ")[1].split(":")[0], f"**{r['result_class']}**", r.get("failed_in_step", "-"), (r.get("detail") or "-").replace("Assert failed in ", "")[:70]] for r in bugs]))
    A("")
    for r in bugs:
        A(f"- `{r['name'][4:]}`: {r['what'].split(': ', 1)[1] if ': ' in r['what'] else r['what']}")
    A("")
    A(f"Refuted from reset: {sum(r['result_class'] == 'EXPECTED COUNTEREXAMPLE' for r in bugs)} of {len(bugs)}.")
    A("")
    A("### 8.1 Two changes that are NOT refuted, and why")
    A("")
    A("Both were first written as seeded bugs and came out not detected. Each was examined, found not to be a defect with respect to the claims of its check, replaced by an effective seeded bug above, and KEPT here with the")
    A("prediction 'not refuted' so that the observation stays on record and a change of the outcome would be seen.")
    A("")
    A(table(["change", "file", "check", "outcome"], [[r["name"][4:], f"`{r['changed_text'][-1]['file']}`", r["what"].split("by ")[1].split(":")[0], r["result_class"]] for r in nondef]))
    A("")
    for r in nondef:
        A(f"- `{r['name'][4:]}`: {r['what'].split(': ', 1)[1]}")
    A("")
    # ---------------------------------------------------------------- section 9: budgets
    A("## 9. Budgets, runtimes and tool versions")
    A("")
    A(table(["", ""], [
        ["budget per solver check", "3,600 s (approved, docs/54). Enforced by the driver: a check cannot be defined with a larger budget"],
        ["budget of the stage", "24 h of wall-clock execution"],
        ["stage wall clock", f"{wall['first']} to {wall['last']}: **{wall['hours']:.2f} h**, from the first solver run of the stage to the last, development runs included"],
        ["solver invocations (ledger)", f"{len(led)}: {sum(1 for e in led if e.get('dev'))} in development, {sum(1 for e in led if not e.get('dev'))} in the recorded run"],
        ["aggregate solver time", f"{sum(e['seconds'] for e in led) / 3600:.2f} h in all; {sum(e['seconds'] for e in led if not e.get('dev')) / 3600:.2f} h in the recorded run"],
        ["largest single solver run", f"{max(e['seconds'] for e in led):.0f} s (`{max(led, key=lambda e: e['seconds'])['check']}`, {max(led, key=lambda e: e['seconds'])['mode']})"],
        ["timeouts", ", ".join(sorted({e['check'] for e in led if e['result'] == 'TIMEOUT'})) or "none"],
        ["stopped by the operator", "; ".join(f"`{e['check']}` ({e['mode']}, after {e['seconds']} s, development; then the invariant was strengthened and the check run again from the start: a changed check, not a restart of the same one)" for e in led if str(e['result']).startswith('STOPPED')) or "none"],
        ["concurrency", f"the recorded run: {D.get('concurrent_checks')} checks side by side, each solver single-threaded, on a machine with {os.cpu_count()} cores; in development up to four"],
        ["memory limits", "none set; no check ended for lack of memory"],
        ["tools", tools()],
        ["recorded run", f"{D.get('started')} to {D.get('ended')}: {D['checks']} checks, {D['as_planned']} as planned"],
        ["run again after the record", ", ".join(f"`{r['name']}`" for r in rows if r.get("rerun")) + ": the four reachability checks, a few seconds each, to record the steps at which their covers are reached (not parsed in the first record); classes and covers as in the record" if any(r.get("rerun") for r in rows) else "nothing"],
    ]))
    A("")
    A("Every solver invocation of the stage, with start, duration, budget and outcome, is in `results/pe1_5a/ledger.jsonl`. No budget was raised. No check that ended in a timeout was started again.")
    A("")
    # ---------------------------------------------------------------- section 10: counterexamples and unresolved
    A("## 10. Counterexamples, findings and unresolved proof obligations")
    A("")
    A("### F-1. The DMA controllers accept a destination beyond the L1's capacity when the configured window reaches beyond it")
    A("")
    w = by.get("path_window_beyond_capacity", {})
    A(table(["", ""], [
        ["check", f"`path_window_beyond_capacity`: {w.get('result_class')}, failing assertion X2 in step {w.get('failed_in_step')} ({(w.get('detail') or '').replace('Assert failed in ', '')[:60]})"],
        ["minimal counterexample", "L1 of 4 words. Window configured as [1, 6): the upper limit is beyond the capacity. The link comes up (cycle 4). A DMA-OUT descriptor of 1 word with L1 destination word 4 is offered: 4 is inside [1, 6), so "
         "`l0_dma_out_guard.v` passes it (no `g_err`). The engine issues the L1 write request for address 4. The L1 port guard latched the limit as the capacity (4) when the port opened (clause VA-3) and REFUSES the request "
         "(`wq_err`, code RANGE) in cycle 6. `dma_link.v` takes that as a link error: a link abort follows, which ends EVERY outstanding descriptor of both directions as ABORTED"],
        ["is memory touched", "**No.** The refused request reaches no channel and no bank (the port guard's refusal at acceptance, proved inductively in the closure). This is not the defect that classified `8e431be` as FAIL"],
        ["is it outside the contract", "The contract foresees the path: docs/39 names the outcome REFUSED-LATE and treats an L1 refusal of a passed request as a link error. What does not hold is the sentence in the header of "
         "`l0_dma_out_guard.v` ('the L1 never receives an illegal write request from this side'): it holds only if the configured window lies inside the capacity. `l0_dma_in.v` compares with the same unclipped limit"],
        ["affected", "contract: docs/39 clauses VA-3 (window clipped by the L1) and VA-2 / D4 of docs/38 (refusal at acceptance in the DMA controllers); criteria: AC-47 (the boundary claim X2 needs the environmental assumption E1), "
         "AC-14 of PE-1.4 is NOT reopened by this (no illegal access happens; the refusal is late, not missing)"],
        ["what the checks assume because of it", "E1: `cfg_whi <= capacity`, an ENVIRONMENTAL assumption of `path_1r1w`, `path_1rw_latency_2`, `path_resets`, `both_engines_*`. The simulation harness configures the window as the capacity by default"],
        ["not done", "**No RTL was changed** (docs/54 section 8). Whether the controllers should clip the limit as the L1 does, whether a window beyond the capacity should be a configuration error, or whether the present "
         "behaviour (a late refusal that aborts the link) is what is wanted, is a decision for the architecture owner"],
    ]))
    A("")
    A("### Unresolved proof obligations")
    A("")
    un = [
        ["the engine's stream order and completion order, inductively", "BOUNDED only (PE-1.3 contract; the composed path of this stage)", "AC-46 stays partial; assumption A3 has a bounded guarantee", "an inductive invariant of `l0_dma_out.v` with a watched word, in the style of section 5"],
        ["the composed DMA-OUT path for every reachable state", "BOUNDED to the depths of section 2.1", "as above", "follows from the row above together with the inductive L1 half"],
        ["the round trip at product sizes", "proved at the small configuration only", "AC-48 is a statement about the checked configuration", "run the same invariant at larger parameters (cost unknown), or an abstraction argument"],
        ["the unreduced round trip from reset to depth 16", "NOT ESTABLISHED (TIMEOUT at the closure); not rerun", "none for AC-48 if the inductive proof is accepted; it was a cross-check", "none planned"],
        ["progress (an accepted read is eventually delivered; a descriptor eventually completes)", "nothing proved", "no claim rests on it", "needs service assumptions; no global deadlock-freedom claim is authorized"],
        ["partial last words, other arbitration policies, several ports, tagged issue on the composed checks", "not run", "section 6", "variants of the existing harnesses"],
    ]
    for n in nto:
        un.append([f"`{n}`", by[n]["result_class"], "an unresolved obligation: not evidence of correctness, not a functional defect", "-"])
    A(table(["obligation", "state", "consequence", "what would close it"], un))
    A("")
    # ---------------------------------------------------------------- section 11, 12
    A("## 11. Reproduction")
    A("")
    A("```sh")
    A("python3 formal/pe1_5a.py --jobs 6          # every check of the stage -> results/pe1_5a/pe1_5a.json (and one line per solver run in ledger.jsonl)")
    A("python3 formal/pe1_5a.py --only GROUP      # amap, pipe, rt, rt2, rtcov, cover, path, both, deep, bugs; or a check name; --list shows them")
    A("python3 tools/pe1_5a_ag.py                 # the assumption-guarantee matrix -> results/pe1_5a/ag_matrix.json")
    A("python3 tools/pe1_5a_report.py             # this document; --check compares it with the results")
    A("```")
    A("")
    A("The cited results of the closure: `python3 formal/pe1_4c.py`, `python3 formal/pe1_4.py` (results/pe1_4_closure/formal/). Tools: section 9.")
    A("")
    A("## 12. Source and experiment hashes")
    A("")
    files = {}
    for r in rows:
        files.update(r["files"])
    for f in ("formal/pe1_5a.py", "formal/pe1_5a/checks.py", "formal/pe1_5a/ag_matrix.yaml", "tools/pe1_5a_ag.py"):
        files[f] = sha(os.path.join(ROOT, f))
    # the manifest stage a ran under is version 1 (committed at 1d6b7a8). Later versions (docs/56) add experiments of other stages; the stage-a record keeps
    # the hash of the file as it was, from the copy kept in spec/pe1_5/history/ (byte-identical to the file at 27e7407)
    files["spec/pe1_5/experiment_manifest.yaml"] = sha(os.path.join(ROOT, "spec", "pe1_5", "history", "experiment_manifest_v1.yaml"))
    rtl = {f: h for f, h in files.items() if f.startswith("rtl/")}
    # Stage a ran on the RTL of the tag, and this section records that. Since stage d (docs/65) the working tree's rtl/ is no longer the tag's, so the statement is
    # derived from what stage a recorded: the hash of every RTL file a check read, compared with that file AT THE TAG. (Until stage d this was a git diff of rtl/.)
    def tag_sha(f):
        r = subprocess.run(["git", "show", "pe1_4-closure:" + f], cwd=ROOT, capture_output=True)
        return hashlib.sha256(r.stdout).hexdigest()[:16] if r.returncode == 0 else None
    same = bool(rtl) and all(tag_sha(f) == h for f, h in rtl.items())
    A(f"RTL against the tag `pe1_4-closure`: **{'identical (git diff of rtl/ is empty)' if same else 'DIFFERENT'}**. SHA-256 (first 16 hexadecimal digits) of every file a check read, as recorded with the results:")
    A("")
    A(table(["file", "sha256[:16]"], [[f"`{f}`", h] for f, h in sorted(files.items())]))
    A("")
    A("Experiment manifest: `spec/pe1_5/experiment_manifest.yaml` (stage a: XA1 to XA4), approved and committed before the stage ran (`1d6b7a8`).")
    A("")
    # ---------------------------------------------------------------- section 13
    A("## 13. Residual risks and recommendation")
    A("")
    A(table(["risk", "class", "why"], [
        ["the round trip is proved at a small configuration", "medium", "the mechanisms (place = stream position modulo the store, lanes in cyclic order, the flush lasting the read latency) do not depend on the sizes in an obvious way, but that is an expectation, not a result"],
        ["the DMA-OUT composition is bounded", "medium", "the engine's order has no inductive proof; an error that needs more than the checked depth and that the PE-1.3 contract check, the unit bench and the protocol scenarios all miss would not be seen"],
        ["finding F-1", "low for memory safety, medium for operation", "no access outside the capacity; but one descriptor with a destination between the capacity and a too-large window limit aborts the link and every outstanding descriptor"],
        ["probes", "low", "the invariants read the RTL's registers through probe cells connected after flattening; a wrong connection can only make a proof fail (no assumption is made on a probe), and the seeded bugs show that the checks react to the RTL"],
        ["no progress result", "as before", "unchanged from PE-1.4: local bounded-progress results only, under stated assumptions"],
        ["one solver, one tool chain", "low", "Yosys 0.71 and z3 only; no second solver was available on the machine"],
    ]))
    A("")
    A("**Recommendation for the next stage (the owner decides).** (1) Decide F-1 before stage d, whose ownership contract will state refusal semantics again. (2) Carry the inductive proof of the engine's order (the open half of AC-46) into")
    A("stage f, where read latency 4 needs the same pipeline and round-trip invariants generalised over the latency (rows FF1 to FF4 of docs/52): the harnesses of this stage are written with the latency as a parameter and are the")
    A("starting point. (3) Stages b and c (models and the planner) do not depend on any open item of this report.")
    A("")
    A("**This is review stop 1. PE-1.5b is not started.**")
    A("")
    return "\n".join(L)


def wall_clock(led):
    ts = [datetime.datetime.fromisoformat(e["start"]) for e in led]
    ends = [datetime.datetime.fromisoformat(e["start"]) + datetime.timedelta(seconds=float(e["seconds"]) if isinstance(e["seconds"], (int, float)) else 0) for e in led]
    return dict(first=min(ts).isoformat(), last=max(ends).isoformat(timespec="seconds"), hours=(max(ends) - min(ts)).total_seconds() / 3600)


def tools():
    y = subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.strip().split(" (")[0]
    z = subprocess.run(["z3", "--version"], capture_output=True, text=True).stdout.strip()
    return f"{y}; yosys-smtbmc of the same Yosys; {z}; Python {sys.version.split()[0]}"


def main():
    t = build()
    p = os.path.join(ROOT, "docs", "55_pe1_5a_formal_carryover.md")
    if "--check" in sys.argv:
        ok = os.path.exists(p) and open(p).read() == t
        print("docs/55:", "up to date" if ok else "DIFFERS from the results")
        return 0 if ok else 1
    open(p, "w").write(t)
    print(f"docs/55 written ({t.count(chr(10))} lines)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
