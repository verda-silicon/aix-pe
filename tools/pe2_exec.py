#!/usr/bin/env python3
"""Shared FAIL-FAST execution policy for simulation, formal and synthesis runners (owner's decision docs/230 section 3; policy document docs/231).

It exists because one defect has repeated: a batch went on after its first unexpected failure (four of six counted elaboration passes lost in the provenance work
package, docs/208; 43 simulation runs lost in one batch in Stage 3, docs/228 section 9). A runner hands this module a list of JOBS; the module, not the runner, decides
what is started.

    preflight      BEFORE anything is started: names unique and never started before (no retry), every limit inside its allocation's per-job maximum, every
                   prerequisite named and ordered, every allocation known, and the runner's own infrastructure checks (tools present, sources present, ...).
                   One finding: NOTHING is started; the findings are recorded.
    attempt        one line is written BEFORE a job is started. A started job is counted whatever happens to it, also when the process dies.
    classes        PASS | EXPECTED_NEGATIVE (a negative control that was found, as required) | DUT_FAILURE (the check ran to a verdict against the design: a property
                   failed or a comparison differed; never relabelled as infrastructure) | NEGATIVE_CONTROL_FAILED (a negative control that was NOT found: the
                   harness is blind) | VACUOUS (a cover that was not reached: the check proves nothing) | TIMEOUT | INFRA_FAILURE (build, audit, provenance refusal, tool error, crash: says nothing about the design)
                   | NOT_RUN (never started; with the reason).
    stopping       POLICY 2, DEPENDENCY-AWARE (owner's decision docs/243 section 3; docs/244). It replaces policy 1 (docs/231), under which a DUT_FAILURE or TIMEOUT stopped the
                   job's whole allocation: on 2026-12-18 one timeout thereby prevented four independent checks of the same allocation from running (docs/241).
                     INFRA_FAILURE, NEGATIVE_CONTROL_FAILED, VACUOUS   the WHOLE BATCH stops at once (the infrastructure or the harness cannot be trusted): every later job
                                                                       is recorded NOT_RUN and no process is started for it.
                     TIMEOUT, DUT_FAILURE                              the attempt is final. Every job that needs its successful result, directly or through other jobs,
                                                                       is NOT_RUN. INDEPENDENT jobs continue, in the same allocation too, within the allocation's budget.
                     budget exhaustion                                 a job whose limit does not fit what is left of its allocation is NOT_RUN (BUDGET_EXHAUSTED), with its
                                                                       dependents; a later independent job that fits still runs. Nothing is moved between allocations.
    prerequisite   dependencies are EXPLICIT: every job carries `needs` (possibly empty); preflight refuses a batch with a job that does not. A job is started only if
                   every job it needs has class PASS or EXPECTED_NEGATIVE in this ledger.
    not-run lines  carry a reason class: PREFLIGHT_REFUSED | BATCH_STOPPED | PREREQUISITE | BUDGET_EXHAUSTED.
    budget         per allocation, separate and non-transferable: a job is started only if used + its limit <= the allocation's total. Used = cost of every result,
                   and the FULL limit of an attempt that has no result.
    no retry       this module has no retry entry. A name that has an attempt line is refused at preflight; a rerun is a NEW name in a plan a human committed.
    closed stages  a stage whose budgets have expired is listed in CLOSED; its runners call closed() first and start nothing.

The module starts no process itself and knows no tool: `prepare` and `execute` are the runner's callables. Pure Python; its self-tests (tests/unit/test_pe2_exec.py) use
mock processes only."""
import json, os, time

PASS, NEG, DUT, VAC, TMO, INFRA, NOT_RUN, NEGF = "PASS", "EXPECTED_NEGATIVE", "DUT_FAILURE", "VACUOUS", "TIMEOUT", "INFRA_FAILURE", "NOT_RUN", "NEGATIVE_CONTROL_FAILED"
POLICY = "pe2-exec-2: dependency-aware stopping (docs/244)"
GOOD = (PASS, NEG)
CLOSED = {"pe2_s3": "docs/230 section 2: the unused Stage 3 budgets of docs/226 section 8 have expired; nothing further is run under them. New work: a committed plan run through tools/pe2_exec.py",
          "pe2_s3c": "docs/237 section 1: the unused budgets of the targeted closure (docs/230) have expired", "pe2_s3f": "docs/243 section 1: the unused budgets of the final completion (docs/237) have expired"}


class Closed(SystemExit):
    pass


class Infra(Exception):
    """raised by a runner's prepare / execute for a failure that says nothing about the design"""


def closed(stage):
    """first statement of a runner of a stage: refuses to start anything if the stage is closed"""
    if stage in CLOSED:
        raise Closed(f"{stage}: CLOSED. {CLOSED[stage]}")


def classify(status, expect="PASS"):
    """raw status of a finished job (PASS | FAIL | TIMEOUT | VACUOUS | anything else) and what the plan expects (PASS, or NEGATIVE for a negative control) -> class"""
    if status == "TIMEOUT":
        return TMO
    if status == "VACUOUS":
        return VAC
    if status not in ("PASS", "FAIL"):
        return INFRA
    if expect == "NEGATIVE":
        return NEG if status == "FAIL" else NEGF
    return PASS if status == "PASS" else DUT


class Batch:
    """allocations: {name: dict(total=..., per_job=...)} in the unit of the kind (formal: solver-seconds; simulation, synthesis: runs)."""

    def __init__(self, stage, path, allocations, clock=time.strftime):
        closed(stage)
        self.stage, self.path, self.alloc, self.clock = stage, path, {k: dict(v) for k, v in allocations.items()}, clock
        os.makedirs(os.path.dirname(path), exist_ok=True)

    # ---------------------------------------------------------------- the ledger: append only
    def lines(self):
        return [json.loads(l) for l in open(self.path)] if os.path.exists(self.path) else []

    def _w(self, event, **kw):
        e = dict(event=event, n=len(self.lines()), time=self.clock("%Y-%m-%dT%H:%M:%S"), **kw)
        with open(self.path, "a") as f:
            f.write(json.dumps(e, sort_keys=True) + "\n"); f.flush(); os.fsync(f.fileno())
        return e

    def started(self):
        return [e["name"] for e in self.lines() if e["event"] == "attempt"]

    def results(self):
        return {e["name"]: e for e in self.lines() if e["event"] == "result"}

    def used(self, allocation):
        res = self.results()
        return round(sum((res[e["name"]]["cost"] if e["name"] in res else e["limit"]) for e in self.lines() if e["event"] == "attempt" and e["allocation"] == allocation), 3)

    # ---------------------------------------------------------------- preflight
    def preflight(self, jobs, checks=()):
        """-> findings (empty: the batch may start). `checks`: the runner's infrastructure checks, callables returning a list of findings."""
        f = []; names = [j["name"] for j in jobs]; before = set(self.started()); seen = set()
        for j in jobs:
            n = j["name"]
            if names.count(n) > 1 and n not in seen:
                f.append(f"{n}: named twice in the batch")
            if n in before:
                f.append(f"{n}: already started once; a name is never started again (no retry)")
            a = self.alloc.get(j.get("allocation"))
            if a is None:
                f.append(f"{n}: unknown allocation {j.get('allocation')!r}")
            elif not (0 <= j["limit"] <= a["per_job"]):
                f.append(f"{n}: limit {j['limit']} outside the allocation's per-job maximum {a['per_job']}")
            if j.get("expect", "PASS") not in ("PASS", "NEGATIVE"):
                f.append(f"{n}: expect must be PASS or NEGATIVE")
            if not isinstance(j.get("needs"), (list, tuple)):
                f.append(f"{n}: no explicit `needs` (dependencies must be stated, also when there are none)")
            for d in j.get("needs") or ():
                if d not in seen and self.results().get(d, {}).get("class") not in GOOD:
                    f.append(f"{n}: prerequisite {d} is neither earlier in the batch nor established in the ledger")
            seen.add(n)
        for c in checks:
            try:
                f += list(c() or [])
            except Exception as e:                                  # a preflight check that cannot run is itself a finding
                f.append(f"preflight check {getattr(c, '__name__', c)} raised {type(e).__name__}: {e}")
        self._w("preflight", jobs=names, findings=f, outcome="OK" if not f else "REFUSED: nothing started")
        return f

    # ---------------------------------------------------------------- the batch
    def run(self, jobs, checks=(), log=print):
        """every job ONCE, in the order given. -> {name: class}"""
        out = {}
        if self.preflight(jobs, checks):
            for j in jobs:
                out[j["name"]] = NOT_RUN; self._w("not_run", name=j["name"], allocation=j.get("allocation"), reason="preflight refused the batch", reason_class="PREFLIGHT_REFUSED")
            log("PREFLIGHT REFUSED THE BATCH: nothing started"); return out
        stop_batch = None
        for j in jobs:
            n, a = j["name"], j["allocation"]; why = rc = None
            dep = [d for d in j["needs"] if (out.get(d) or self.results().get(d, {}).get("class")) not in GOOD]
            if stop_batch:
                why, rc = f"batch stopped at {stop_batch}", "BATCH_STOPPED"
            elif dep:                                               # transitive: a job that was not run is not established either
                why, rc = "prerequisite not established: " + ", ".join(f"{d} ({out.get(d) or self.results().get(d, {}).get('class') or 'no result'})" for d in dep), "PREREQUISITE"
            elif self.used(a) + j["limit"] > self.alloc[a]["total"]:
                why, rc = f"allocation {a}: used {self.used(a)} + limit {j['limit']} > {self.alloc[a]['total']}", "BUDGET_EXHAUSTED"
            if why:
                out[n] = NOT_RUN; self._w("not_run", name=n, allocation=a, reason=why, reason_class=rc); log(n, NOT_RUN, rc, why); continue
            self._w("attempt", name=n, allocation=a, limit=j["limit"], kind=j.get("kind"), expect=j.get("expect", "PASS"), essential=j.get("essential", True), info=j.get("info", {}))
            t0 = time.time(); status, cost, data = "ERROR", 0, {}
            try:
                ctx = j["prepare"]() if j.get("prepare") else None
                status, cost, data = j["execute"](ctx)
            except Infra as e:
                status, data = "ERROR", dict(error=f"Infra: {e}"[-1500:])
            except Exception as e:                                  # anything unforeseen in the runner is infrastructure, never a verdict on the design
                status, data = "ERROR", dict(error=f"{type(e).__name__}: {e}"[-1500:])
            cls = classify(status, j.get("expect", "PASS")); out[n] = cls
            self._w("result", name=n, allocation=a, status=status, cost=cost, wall=round(time.time() - t0, 1), **{"class": cls}, data=data)
            log(n, cls, status, cost, str(data.get("error") or data.get("detail") or "")[:300])
            if cls in (INFRA, NEGF, VAC):
                stop_batch = f"{n} ({cls})"; self._w("batch_stopped", at=n, **{"class": cls}); log("BATCH STOPPED at", n)
            elif cls in (DUT, TMO):                                 # final for this job; only what depends on it is affected (the `dep` test above)
                self._w("attempt_final", at=n, **{"class": cls}, dependents_not_run=sorted(self._dependents(jobs, n))); log(n, "FINAL:", cls, "- independent jobs continue")
        return out

    @staticmethod
    def _dependents(jobs, name):
        """every job of the batch that needs `name`, directly or through other jobs"""
        hit = {name}; grew = True
        while grew:
            grew = False
            for j in jobs:
                if j["name"] not in hit and set(j["needs"]) & hit:
                    hit.add(j["name"]); grew = True
        return hit - {name}

    # ---------------------------------------------------------------- accounting
    def accounting(self):
        """per allocation: every attempt, by class; the cost used; what was not run. An attempt without a result is INCOMPLETE and costs its full limit."""
        L = self.lines(); res = self.results(); acc = {}
        for a, v in self.alloc.items():
            att = [e for e in L if e["event"] == "attempt" and e["allocation"] == a]; by = {}
            for e in att:
                c = res[e["name"]]["class"] if e["name"] in res else "INCOMPLETE"; by[c] = by.get(c, 0) + 1
            acc[a] = dict(total=v["total"], per_job=v["per_job"], attempts=len(att), by_class=by, used=self.used(a), longest=max([res[e["name"]]["cost"] for e in att if e["name"] in res] or [0]),
                          not_run=sorted({e["name"] for e in L if e["event"] == "not_run" and e.get("allocation") == a} - {e["name"] for e in att}))
        return acc
