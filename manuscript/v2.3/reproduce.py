"""Rebuild numerical evidence in a temporary checkout. Never replace archived data."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

SRC = Path(__file__).resolve().parent

def check(src, name, data):
    if data != (src / name).read_bytes():
        raise ValueError(f"Output differs from {src / name}")
    print("PASS", name, flush=True)

def run(folder, script, *args, policy="envelope"):
    print("Running", script, *args, policy if script == "signed" else "", flush=True)
    return subprocess.run([sys.executable, "-EB", script + ".py", *args], cwd=folder,
                          check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE if script == "stress" else None,
                          env=dict(os.environ, UAV_REPLAY_POLICY=policy))

def verify(work, quick):
    draft = work / "manuscript/v2.3"
    flight = draft / "flight"
    original = SRC / "flight"
    replay = work / "quantum_avionics/reproduce"
    shutil.copytree(SRC.parents[1] / "quantum_avionics", replay.parent,
                    ignore=shutil.ignore_patterns("rerun", "__pycache__", ".git"))
    shutil.copytree(SRC / "baseline", replay, dirs_exist_ok=True)
    shutil.copytree(SRC, draft, ignore=shutil.ignore_patterns("flight", "__pycache__"))
    flight.mkdir()
    for path in original.glob("*.py"):
        shutil.copy2(path, flight)
    if quick:
        for path in original.glob("*.csv"):
            if path.name != "phase.csv":
                shutil.copy2(path, flight)
    else:
        for script, name, args in [("simulate","grid.csv",()), ("simulate","fine.csv",(".001",)),
                                   ("stress","scalar_pitch.csv",()), ("sensitivity","sensitivity.csv",())]:
            result = run(flight,script,*args)
            check(original,name,result.stdout)
            (flight/name).write_bytes(result.stdout)
            if script == "stress":
                check(original,"portal.txt",result.stderr)
    print(run(replay,"verify_replays").stdout.decode(),flush=True)
    for script, name in [("provider_times","provider_times.txt"),("controls","controls.txt"),("stress_grid","stress_grid.txt"),("regimes","regimes.txt"),("check_regimes","paired.txt"),("profiles","profiles.txt")]:
        check(SRC,name,run(draft,script).stdout)
    print(run(draft,"validate_boundaries").stdout.decode(),flush=True)
    run(draft,"figures")
    for name in ("service.tex","faults.tex"):
        check(SRC,name,(draft/name).read_bytes())
    check(original,"summary.txt",run(flight,"phase").stdout)
    check(original,"phase.csv",(flight/"phase.csv").read_bytes())
    data = run(flight,"compare_envelopes").stdout
    check(original,"sensitivity.txt",data)
    (flight/"sensitivity.txt").write_bytes(data)
    check(original,"wind.tex",run(flight,"plot").stdout)
    data=run(flight,"clock_checks").stdout
    check(original,"clock.csv",data)
    (flight/"clock.csv").write_bytes(data)
    check(original,"timing.txt",run(flight,"timing_checks").stdout)
    for name in ("clock_rows.tex","delay_rows.tex"):
        check(original,name,(flight/name).read_bytes())
    for policy in ("envelope","compact","serial","serial_compact"):
        data=run(flight,"signed",policy=policy).stdout
        check(original,"signed.json",data)
        (flight/"signed.json").write_bytes(data)
    print(run(flight,"verify").stdout.decode(),flush=True)
    print("PASS v2.3", "using stored flight traces" if quick else "including integration")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick",action="store_true",help="reuse archived trajectories")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        verify(Path(tmp),args.quick)
