PYTHON ?= python3

.PHONY: replay extended figures nature-figures check test test-extended

replay:
	$(PYTHON) -B reproduce/evaluate_coupling.py

extended:
	$(PYTHON) -B reproduce/evaluate_extended.py

figures:
	$(PYTHON) -B reproduce/make_assets.py

nature-figures:
	$(PYTHON) -B scripts/build_nature_figures.py

check:
	$(PYTHON) -B reproduce/check_draft.py

test-extended:
	$(PYTHON) -B -m unittest reproduce/test_extended.py

test: test-extended
	PYTHONPATH=reproduce $(PYTHON) -B -m unittest \
		uav_joint_assurance_20261028.test_joint \
		uav_tase_manuscript_20261028.analysis.test_gate_comparison \
		uav_tase_manuscript_20261028.analysis.test_gate_pareto

.PHONY: verify
verify:
	"$(PYTHON)" -B reproduce/verify_replays.py
