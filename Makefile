# AIX-PE development commands (docs/05_simulation_framework.md, README.md). Tools: verilator >= 5.020, cmake >= 3.16, a C++17 compiler,
# python >= 3.10 with numpy and pyyaml, pytest; for synth / formal: yosys, yosys-smtbmc, z3.
PYTHON ?= python3
CONFIG ?= config/baseline.yaml
NAME   := $(shell $(PYTHON) -c "import yaml,sys; print(yaml.safe_load(open('$(CONFIG)'))['name'])" 2>/dev/null)
JOBS   ?= 6
PE11 := protocol pe1_1 pe1_1-quick pe1_2 pe1_2-quick pe1_3 pe1_3-quick pe1_4 pe1_4-quick
PE14C := pe1_4c pe1_4c-regression pe1_4c-l1-unit pe1_4c-dma-in pe1_4c-bidir pe1_4c-protocol pe1_4c-formal pe1_4c-bugs pe1_4c-analytic pe1_4c-model pe1_4c-dse-reduced pe1_4c-dse-target pe1_4c-synth pe1_4c-paths pe1_4c-profile pe1_4c-reports
.PHONY: $(PE11) $(PE14C) pe1_5a pe1_5a-reports pe1_5b pe1_5b-reports pe1_5c pe1_5c-reports help configure build build-sv lint provenance test unit integration regress regress-legacy benchmark profile reproduce synth synth-all formal formal-full docs clean distclean

help:
	@echo "make configure|build [CONFIG=config/x.yaml] [TRACE=1]   parameters and C++ simulator build/<name>/pe_sim"
	@echo "make lint          Verilator lint of both tops, every configuration"
	@echo "make test          provenance, unit and integration tests (C++ harness vs SV bench vs models, committed workloads)"
	@echo "make regress       reduced-scale RTL regression: 90 runs at 8x8 through both harnesses"
	@echo "make benchmark     baseline workloads: cycles and host simulation speed of both harnesses"
	@echo "make profile       experiments with the full artifact set -> results/pe0/<experiment>/"
	@echo "make reproduce     the whole baseline reproduction: legacy flow and all suites (long: target scale)"
	@echo "make synth         synthesis smoke jobs;  synth-all: every job"
	@echo "make formal        arbiter proofs + bounded semaphore check (quick);  formal-full: the depth of the aix-arch record"
	@echo "make protocol      contract tests: addressing in three languages, descriptor, monitors, protocol scenarios in both benches"
	@echo "make pe1_1         PE-1.1: every step, writes results/pe1_1/ (long);  pe1_1-quick: what CI runs"
	@echo "make pe1_2         PE-1.2: ingress organisation DSE, writes results/pe1_2/ (long);  pe1_2-quick: what CI runs"
	@echo "make pe1_3         PE-1.3: bidirectional DMA and L0 read arbitration, writes results/pe1_3/ (long);  pe1_3-quick: what CI runs"
	@echo "make pe1_4         PE-1.4: L1 memory subsystem (RTL), unit bench, protocol pair, design space, formal, synthesis; writes results/pe1_4/ (long);  pe1_4-quick: what CI runs"
	@echo "make pe1_4c        PE-1.4 closure: the final pass and the reports; writes results/pe1_4_closure/ (hours). Separate steps: pe1_4c-regression -l1-unit -dma-in -bidir -protocol -formal -bugs -analytic -model -dse-reduced -dse-target -synth -paths -profile -reports"
	@echo "make clean         build directories"

configure:
	cmake -S . -B build/$(NAME)$(if $(TRACE),_trace) -DPE_CONFIG=$(abspath $(CONFIG)) -DPE_TRACE=$(if $(TRACE),ON,OFF)
build: configure
	cmake --build build/$(NAME)$(if $(TRACE),_trace) -j 8
	@echo "simulator: build/$(NAME)$(if $(TRACE),_trace)/pe_sim"
build-sv:
	$(PYTHON) tools/pe_run.py build $(CONFIG) --sv
lint:
	$(PYTHON) tools/lint.py
provenance:
	$(PYTHON) tools/migrate.py check
unit:
	$(PYTHON) -m pytest tests/unit -q
integration:
	$(PYTHON) -m pytest tests/integration -q
test: provenance unit protocol integration
regress:
	$(PYTHON) tools/reproduce.py suites regress --jobs $(JOBS)
regress-legacy:
	$(PYTHON) tools/reproduce.py legacy phase4 regress
benchmark:
	$(PYTHON) tools/benchmark.py
profile:
	$(PYTHON) tools/profile_set.py
reproduce:
	$(PYTHON) tools/reproduce.py legacy
	$(PYTHON) tools/reproduce.py suites --jobs $(JOBS)
	$(PYTHON) tools/reproduce.py summary
synth:
	$(PYTHON) synth/run.py --group smoke
synth-all:
	$(PYTHON) synth/run.py --all
formal:
	$(PYTHON) formal/run.py --quick
formal-full:
	$(PYTHON) formal/run.py
protocol:
	$(PYTHON) -m pytest tests/protocol -q
pe1_1:
	$(PYTHON) tools/pe1_1.py all
pe1_1-quick:
	$(PYTHON) tools/pe1_1.py quick
pe1_2:
	$(PYTHON) tools/pe1_2.py all
pe1_2-quick:
	$(PYTHON) tools/pe1_2.py quick
pe1_3:
	$(PYTHON) tools/pe1_3.py
pe1_3-quick:
	$(PYTHON) tools/pe1_3.py quick
pe1_4:
	$(PYTHON) tools/pe1_4.py
pe1_4-quick:
	$(PYTHON) tools/pe1_4.py quick
# ---- PE-1.4 closure (docs/37 to docs/49): results/pe1_4_closure/, beside results/pe1_4/ which no target here writes. The separate commands of section 19 of the plan
pe1_4c:                 # the final pass: every record of the closure again, three streams (hours); then the reports
	$(PYTHON) tools/pe1_4c_final.py sim & $(PYTHON) tools/pe1_4c_final.py formal & $(PYTHON) tools/pe1_4c_final.py synth & wait
	$(PYTHON) tools/pe1_4c_final.py merge
	$(MAKE) pe1_4c-reports
pe1_4c-regression:      # historical regression: the 186 cases of PE-0 and PE-1.3 in both harnesses
	$(PYTHON) tools/pe1_4c_final.py sim --only regression
pe1_4c-l1-unit:         # L1 unit tests: version 1 against its record, version 2, the stand-alone SystemVerilog harness
	$(PYTHON) tools/pe1_4c_final.py sim --only unit_v1 unit_v2 l1_sv
pe1_4c-dma-in:          # DMA-IN controller: its invariants and the end-to-end check; its protocol scenarios are part of pe1_4c-protocol
	$(PYTHON) formal/pe1_4c.py --only dmain --out build/pe1_4c_formal_dmain
pe1_4c-bidir:           # bidirectional integration on the closed path: the experiment lists of PE-1.4 with DMAC = 1
	$(PYTHON) tools/pe1_4c_workloads.py reduced heldout target target_added --jobs $(JOBS)
pe1_4c-protocol:        # protocol differential tests: C++ and SystemVerilog benches, identical logs
	$(PYTHON) tools/pe1_4c_protocol.py
pe1_4c-formal:          # every formal set (earlier phases included; their records are restored)
	$(PYTHON) tools/pe1_4c_final.py formal
pe1_4c-bugs:            # the eighteen required seeded-bug categories, simulation and formal
	$(PYTHON) tools/pe1_4c_bugs.py --out results/pe1_4_closure/seeded_bugs.json
pe1_4c-analytic:        # analytical DSE: bounds and the staging estimate against the RTL
	$(PYTHON) tools/pe1_4c_model.py analytic
pe1_4c-model:           # cycle-model DSE: calibration and held-out validation
	$(PYTHON) tools/pe1_4c_model.py s1 && $(PYTHON) tools/pe1_4c_model.py wl
pe1_4c-dse-reduced:     # reduced-scale RTL DSE (16 x 16)
	$(PYTHON) tools/pe1_4c_dse.py run e1r e2r --jobs $(JOBS)
pe1_4c-dse-target:      # target-scale RTL DSE (64 x 64): widths, capacity, classes, held-out set, arbitration
	$(PYTHON) tools/pe1_4c_dse.py run e1t e2t e4c e4h e4p --jobs $(JOBS)
pe1_4c-synth:           # generic synthesis of the closure's modules, widths, organisations and policies
	$(PYTHON) synth/pe1_4c.py
pe1_4c-paths:           # critical-path table (from the synthesis record)
	$(PYTHON) tools/pe1_4c_cost_report.py
pe1_4c-profile:         # raw profiling: representative traces, timelines and a waveform
	$(PYTHON) tools/pe1_4c_artifacts.py
pe1_4c-reports:         # report generation: docs/41, 43 to 48 and the acceptance record
	$(PYTHON) tools/pe1_4c_report.py && $(PYTHON) tools/pe1_4c_org_report.py && $(PYTHON) tools/pe1_4c_e_report.py && $(PYTHON) tools/pe1_4c_model_report.py && $(PYTHON) tools/pe1_4c_cost_report.py && $(PYTHON) tools/pe1_4c_pareto.py && $(PYTHON) tools/pe1_4c_acceptance.py
# ---- PE-1.5a, the formal carry-over (docs/54, docs/55): results/pe1_5a/. Verification only; rtl/ is that of the tag pe1_4-closure
pe1_5a:                 # every check of the stage (about half an hour with six side by side), the assumption-guarantee matrix, the report
	$(PYTHON) formal/pe1_5a.py --jobs 6
	$(MAKE) pe1_5a-reports
pe1_5a-reports:         # the matrix check and docs/55 from the results
	$(PYTHON) tools/pe1_5a_ag.py
	$(PYTHON) tools/pe1_5a_report.py
# ---- PE-1.5b, the modelling framework (docs/56, docs/57, docs/58): results/pe1_5b/. No RTL is designed or changed; the RTL of the tag pe1_4-closure is simulated
pe1_5b:                 # calibration, the DV and H2 runs on RTL and model, analytical layer, attribution, sweeps, ranking, the example, the reports
	$(PYTHON) tools/pe1_5b.py matrix && $(PYTHON) tools/pe1_5b.py cal
	$(PYTHON) tools/pe1_5b.py rtl DV --jobs 8 && $(PYTHON) tools/pe1_5b.py validate DV
	$(PYTHON) tools/pe1_5b.py rtl H2 --jobs 8 && $(PYTHON) tools/pe1_5b.py validate H2      # refused unless results/pe1_5b/freeze.json is committed and the frozen files are unchanged
	$(PYTHON) tools/pe1_5b.py analytic && $(PYTHON) tools/pe1_5b.py attribution
	$(PYTHON) tools/pe1_5b.py sweep XB2 XB3 XB4 XB5 XB6 && $(PYTHON) tools/pe1_5b.py rank && $(PYTHON) tools/pe1_5b.py example
	$(MAKE) pe1_5b-reports
pe1_5b-reports:         # docs/57 and docs/58 from the results
	$(PYTHON) tools/pe1_5b_report.py
# ---- PE-1.5c, capacity-aware residency (docs/59): results/pe1_5c/. The new planner (model/planner/) beside the imported one; plans executed on the RTL in xc4
pe1_5c:
	$(PYTHON) tools/pe1_5c.py xc1 && $(PYTHON) tools/pe1_5c.py xc0 && $(PYTHON) tools/pe1_5c.py xc23 && $(PYTHON) tools/pe1_5c.py xc4 --jobs 8 && $(PYTHON) tools/pe1_5c.py xc5 && $(PYTHON) tools/pe1_5c.py summary
	$(MAKE) pe1_5c-reports
pe1_5c-reports:         # docs/59 from the results
	$(PYTHON) tools/pe1_5c_report.py
docs:
	$(PYTHON) tools/report.py
clean:
	rm -rf build legacy/tb/obj_* legacy/tb/*_work legacy/tb/*.log legacy/formal/*.log
distclean: clean
	find . -name __pycache__ -type d -prune -exec rm -rf {} +

# PE-1.5 stage d (docs/65, docs/67): validated configuration and region ownership. The formal groups take hours: python3 formal/pe1_5d.py --group GROUP
# results/pe1_5d/ is the CLOSED record of stage d (review stop 3): it is checked, not written again.
pe1_5d:
	python3 tools/pe1_5d_report.py --check

# The refinement PE-1.5d.1 (docs/70, docs/71) -> results/pe1_5d1/
pe1_5d1:
	python3 tools/own_unit.py
	python3 tools/pe1_5d_protocol.py
	python3 tools/pe1_5d_protocol.py bugs
	python3 tools/pe1_5d.py off
	python3 synth/pe1_5d.py --d1
	python3 synth/pe1_5d.py --d1 --depth
	python3 tools/pe1_5d.py perf1
	python3 tools/pe1_5d1_report.py

# Stage e (docs/72 to docs/75) -> results/pe1_5e/. Formal: PE_FORMAL_OUT=results/pe1_5e/formal python3 formal/pe1_5d.py --group agent|ctl|hint|ebugs
pe1_5e:
	python3 tools/agent_unit.py
	python3 tools/pe1_5e.py run XE5
	@echo 'XE1 (urgency) needs the hint, removed in stage f: reproduce it at commit d9e4d31'
	python3 tools/pe1_5e.py run XE3
	python3 tools/pe1_5e.py run XE3B
	python3 tools/pe1_5e.py model
	python3 synth/pe1_5d.py --e --depth
	PE_OFF_OUT=$(CURDIR)/results/pe1_5e python3 tools/pe1_5d.py off
	python3 tools/pe1_5e_report.py

# Stage f, the authorized part (docs/76 to docs/79) -> results/pe1_5f/. Formal: PE_FORMAL_OUT=results/pe1_5f/formal python3 formal/pe1_5d.py --group GROUP
pe1_5f:
	python3 tools/pe1_5d_protocol.py --f
	python3 tools/pe1_5d_protocol.py bugs --f
	python3 synth/pe1_5d.py --f
	python3 synth/pe1_5d.py --f --depth
	python3 tools/agent_unit.py --f
	for l in XF4 XF6 XF6B XF7 XF8 XF9; do python3 tools/pe1_5f.py run $$l; done
	python3 tools/pe1_5f.py model
	PE_OFF_OUT=$(CURDIR)/results/pe1_5f python3 tools/pe1_5d.py off
	python3 tools/pe1_5f_report.py

# Stage f.2 (docs/80 to docs/84) -> results/pe1_5f2/. Formal: PE_FORMAL_OUT=results/pe1_5f2/formal python3 formal/pe1_5d.py --group GROUP
pe1_5f2:
	python3 tools/l1_unit_v2.py --rlat4 --out results/pe1_5f2/l1_unit_v2.json
	python3 tools/pe1_5d_protocol.py --f2
	python3 tools/pe1_5d_protocol.py bugs --f2
	for l in XG1 XG2 XG3 XG4; do python3 tools/pe1_5f2.py run $$l; done
	python3 tools/pe1_5f2.py model
	python3 synth/pe1_5f2.py
	PE_OFF_OUT=$(CURDIR)/results/pe1_5f2 python3 tools/pe1_5d.py off
	python3 tools/pe1_5f2_report.py
	python3 tools/pe1_5_obligations.py

# Stage f.3 (docs/85 to docs/89) -> results/pe1_5f3/. Formal only; the groups and the order of the recorded pass are in docs/86 (additions 3 to 7) and docs/87 section 5
pe1_5f3:
	for g in gfl lane l1svc progd; do PE_FORMAL_OUT=$(CURDIR)/results/pe1_5f3/formal python3 formal/pe1_5d.py --group $$g --jobs 4; done
	PE_FORMAL_OUT=$(CURDIR)/results/pe1_5f3/formal python3 formal/pe1_5d.py --only rdown_1_port --jobs 4
	PE_FORMAL_OUT=$(CURDIR)/results/pe1_5f3/formal python3 formal/pe1_5d.py --only rdown_abs_port --jobs 4
	python3 tools/pe1_5f3_vacuity.py pe1_5f3
	python3 tools/pe1_5_obligations.py; python3 tools/pe1_5_assumptions.py; python3 tools/pe1_5f3_report.py

pe1_5d-reports:
	python3 tools/pe1_5f3_report.py --check
	python3 tools/pe1_5_assumptions.py --check
	python3 tools/pe1_5f2_report.py --check
	python3 tools/pe1_5_obligations.py --check
	python3 tools/pe1_5f_report.py --check
	python3 tools/pe1_5d_report.py --check
	python3 tools/pe1_5d1_report.py --check
	python3 tools/pe1_5e_report.py --check
