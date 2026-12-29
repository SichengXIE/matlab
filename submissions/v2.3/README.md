# Quantum UAV v2.3 — submission revision

This revision updates the manuscript and figure labels. The simulation inputs, code and numerical outputs are unchanged. The project repository is [gyr-z/Quantum-Authentication-on-UAV](https://github.com/gyr-z/Quantum-Authentication-on-UAV). Use the manifest provided here for this copy. The earlier uav-v2.3 tag has a different manifest.

Open [the manuscript and supplement](manuscript/v2.3/Draf-v2.3.pdf). This package uses a single guide at its root. All commands start from the archive or repository root.

## Verify the replay files

From the extracted archive root, compare the first digest with the one in Supplementary Section S11-F, then verify the files.

~~~sh
shasum -a 256 manuscript/v2.3/REPLAY.sha256
shasum -a 256 -c manuscript/v2.3/REPLAY.sha256
~~~

The manifest covers the replay code, evidence and figure assets. It excludes itself, the two manuscript PDFs, the main manuscript source and the two Markdown guides.

## Recompute the results

Use Python 3.12 in a clean environment with the pinned numerical libraries.

~~~sh
python -m pip install -r quantum_avionics/reproduce/requirements.txt
python -B manuscript/v2.3/reproduce.py
~~~

The driver works in a temporary copy. Full verification takes several minutes. Add --quick to reuse only the integrated flight inputs and still perform the remaining checks. A complete run ends with PASS v2.3 including integration. Numerical output comparisons for the new models are byte-exact. Other architectures and math libraries can change last digits. Inspect differences before use.

All current experiments are in manuscript/v2.3. Times ending in _ms are milliseconds. Other quantities use SI units except pitch in degrees.

- timeline.py and regimes.py model one subscribed proof downlink before onboard issuance, then 4 ms local work and 1 ms on the bus. check_regimes.py compares a separate paired simulation and all 40 cells of Fig. 2. validate_boundaries.py tests both adjacent milliseconds at 60 crossover points using quadrature orders four and eight.
- provider_times.py replays Table II with a common 500 ms horizon and checks the longer completion counts of Table S11.
- profiles.py uses the baseline random streams for the 200,000 missions per destination in Table III. Only its new issue and receipt tests score entry. stress_grid.py evaluates Table S16 over 1,080 proof-delay assignments. controls.py checks the separate 1,152-input FCC experiment, matched geometry tests and timestamp boundaries. The latter grid deliberately holds issued permits.
- flight/simulate.py and crossing.py produce grid.csv and fine.csv from a model-based one-step prediction. A delayed sample is taken at effect time. The interpolated root is an offline check. stress.py adds the fixed-rate forward-tilt tests. sensitivity.py adds three alternative response schedules. No flight calibration is implied.
- flight/phase.py and compare_envelopes.py compute the Profile 1 minus priority gaps in percentage points. verify.py checks 500 sampled domain gaps. signed.py uses an eight-qubit acceptance fixture, two domains, two resolutions and 120 cases per schedule. It queues both event orders at T minus 1 ms, T and T plus 1 ms. Missing proofs leave the trip armed. signed.json uses counts per domain and per schedule. Reopening the journals tests clean restart and epoch changes.
- flight/clock_checks.py injects four receiver/source clock pairs at either receipt or the final effect check. It uses two domains and the two step sizes on the reference flight grid. Grid and fine CSV files include 92 ms effect samples in addition to the nominal 96 ms samples. The 7,680 signed interface probes hold cruise traces fixed. A final veto on a crossing trace counts as an unauthorized reach.
- flight/timing_checks.py verifies constant-speed crossing boundaries, counts missed effects under hypothetical delays with fixed pulse times, checks the release-time shift, and generates delay_rows.tex and clock_rows.tex for Tables S19 and S20. The maps use zero navigation offset and instantaneous logical effects. No post-veto flight dynamics are inferred.

## Frozen comparisons

The quantum_avionics tree and manuscript/v2.3/baseline provide reference adapters, input streams, expected results and regression tests. The driver overlays the baseline only in a disposable tree. Earlier numerical replays retain their original timing for regression. Do not use their printed entry rates to reconstruct v2.3. The archived evidence does not replace regenerated 6-DoF or wireless results.

## Host measurements

persistence.json contains 72 macOS ARM64 probes with SQLite fullfsync off and on. The driver checks archived distributions and regenerates the plot. It does not repeat measurements or establish power-loss behavior. To run a separate host experiment use python -B manuscript/v2.3/persistence.py > new-probes.json on a compatible host.

## Typesetting

Use pdfLaTeX with IEEEtran, standalone and TikZ. The compiled figures are included. To rebuild in a disposable copy run

~~~sh
set -e
cd manuscript/v2.3
python -B figures.py
python -B flight/plot.py > flight/wind.tex
pdflatex -halt-on-error faults.tex
pdflatex -halt-on-error service.tex
(cd flight && pdflatex -halt-on-error wind.tex)
for pass in 1 2 3
do
  TEXINPUTS=..: pdflatex -halt-on-error Draf-v2.3.tex
done
~~~

The revision record is manuscript/v2.3/REVISION-v2.3.md. Only Draf-v2.3-anonymous.pdf suppresses names. Build it by changing the anonymous switch to true in a disposable source copy. The complete archive includes identifying material.
