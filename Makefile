.PHONY: test demo doctor sim-alu sim-mac sim-rv32 baseline-alu
export PYTHONPATH := $(CURDIR)/src
PYTHON ?= python3
test:
	$(PYTHON) -m pytest -q
demo:
	$(PYTHON) -m siliconguard.cli demo
doctor:
	$(PYTHON) -m siliconguard.cli doctor
sim-alu:
	$(PYTHON) -m siliconguard.cli simulate --design sg_alu32 --output evidence/sim-alu
sim-mac:
	$(PYTHON) -m siliconguard.cli simulate --design sg_mac --output evidence/sim-mac
baseline-alu:
	$(PYTHON) -m siliconguard.cli baseline --design sg_alu32 --dockerized --output evidence/baseline-alu
sim-rv32:
	$(PYTHON) -m siliconguard.cli simulate --design sg_rv32 --output evidence/sim-rv32
