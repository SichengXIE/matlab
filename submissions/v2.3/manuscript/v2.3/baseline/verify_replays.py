"""Run from a checkout of SichengXIE/matlab. Fail on missing or changed outputs."""
import math
import re
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parent
number = re.compile(r'[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?')


def run(name):
    return subprocess.check_output([sys.executable, '-EB', name + '.py'],
                                   cwd=here, text=True)


for name in ('numerical_replay', 'signed_integration', 'extension_checks',
             'check_complementary', 'check_paced_approach'):
    actual = run(name)
    expected = (here / 'expected_results' / (name.removeprefix('check_') + '.txt')).read_text()
    if number.sub('#', actual).split() != number.sub('#', expected).split():
        raise ValueError(name + ' output structure changed')
    for a, b in zip(number.findall(actual), number.findall(expected), strict=True):
        if not math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=1e-15):
            raise ValueError(f'{name}: got {a}, expected {b}')
    print('PASS', name, flush=True)

for name, artifact in [('prepare_evidence', 'matched_wrapper_ablation.json'),
                       ('handover_model', 'handover_model.json')]:
    run(name)
    if (root / 'rerun/data' / artifact).read_bytes() != (root / 'supplementary/data' / artifact).read_bytes():
        raise ValueError(artifact + ' differs from archive')
    print('PASS', name)
print(run('check_draft'))
