# Deadline-constrained corridor admission

Use the full gyr-z/matlab checkout. From quantum_avionics/reproduce, with Python 3.12 in a fresh virtual environment, run

    python -m pip install -r requirements.txt
    python verify_replays.py

The verifier uses the local packages in this directory and the adjacent supplementary/data archive. It writes regenerated historical evidence under quantum_avionics/rerun/data. The signed tests use temporary SQLite journals and ephemeral Ed25519 keys. No quantum backend or flight hardware is required.

| Program | Evidence |
| --- | --- |
| numerical_replay.py | Sections VI-A to VI-D and S11. Flight counts, eligibility bounds, paired service paths, delay map and finite quantum bounds |
| signed_integration.py | Sections VI-D, VI-E and S7. Each provider runs 785 positive cases, seven symmetric refusals, a negative precommit and restart tests with 0, 32 and 256 copies |
| prepare_evidence.py | Regenerates the matched-wrapper comparison from archived service data |
| handover_model.py | Enumerates the two-domain state model and mutations |
| check_draft.py | Checks the historical frozen grid and staged results |

The two text files in expected_results record stdout. Numeric tolerances are 1e-9 relative and 1e-15 absolute. A symmetric count of zero means none of the seven previously vetoed candidates started. Restart rows give domain, backlog, whether epoch comparison was removed, and whether the stale start succeeded.

The delay_map_pp.csv values are quantum minus randomized-priority minimum entry rates in percentage points. The delay columns refer to signed release, with no_release representing isolation. The current heatmap is ../figures/fig2_delay_map.tex. Earlier figure numbers refer to the original comparisons. Run the separate MATLAB study from the repository root with run_geofence_1d.m.
