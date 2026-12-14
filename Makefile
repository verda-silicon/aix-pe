# AIX-PE development commands (docs/05_simulation_framework.md, README.md). Tools: verilator >= 5.020, cmake >= 3.16, a C++17 compiler,
# python >= 3.10 with numpy and pyyaml, pytest; for synth / formal: yosys, yosys-smtbmc, z3.
PYTHON ?= python3
CONFIG ?= config/baseline.yaml
NAME   := $(shell $(PYTHON) -c "import yaml,sys; print(yaml.safe_load(open('$(CONFIG)'))['name'])" 2>/dev/null)
JOBS   ?= 6
PE11 := protocol pe1_1 pe1_1-quick pe1_2 pe1_2-quick pe1_3 pe1_3-quick pe1_4 pe1_4-quick
.PHONY: $(PE11) help configure build build-sv lint provenance test unit integration regress regress-legacy benchmark profile reproduce synth synth-all formal formal-full docs clean distclean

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
docs:
	$(PYTHON) tools/report.py
clean:
	rm -rf build legacy/tb/obj_* legacy/tb/*_work legacy/tb/*.log legacy/formal/*.log
distclean: clean
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
