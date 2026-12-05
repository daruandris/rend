"""Isolated Python-input crash/hang detection (protects the pytest process)."""

import os
import subprocess
import sys
from pathlib import Path


def test_malformed_csv_and_config_corpus_completes_in_separate_process(tmp_path):
    """A segfault, forced process exit or hang fails this test without killing pytest.

    We intentionally do not launch the Rust binary or a native FE simulation.
    """
    program = r"""
import math, random, tempfile, warnings
from pathlib import Path
from rend.config import DeformationRange, SearchConfig
from rend.input_validation import InputDataWarning, validate_csv
rng = random.Random(302119)
with tempfile.TemporaryDirectory() as d:
    path = Path(d) / 'fuzz.csv'
    choices = ['0','1','1.1','NaN','inf','-3','', 'e+22', 'xyz','1e400']
    for i in range(400):
        value = rng.choice(choices)
        path.write_text('TestType,Tag,Stretch_1,Stress_1\n'
                        + f'uniaxial,a,{value},{rng.choice(choices)}\n',
                        encoding='utf-8')
        try:
            with warnings.catch_warnings():
                warnings.simplefilter('ignore', InputDataWarning)
                validate_csv(path, profile='incompressible_isotropic',
                             is_compressible=False, config={})
        except (ValueError, OSError):
            pass
        try:
            SearchConfig(subset_size=rng.randint(-500,500))
            DeformationRange(rng.choice([1, 0, -1]), rng.choice([1, 0, -1]))
        except ValueError:
            pass
print('COMPLETED')
"""
    python_wrapper = Path(__file__).resolve().parents[1]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(python_wrapper / "src")
    env["MPLBACKEND"] = "Agg"
    result = subprocess.run(
        [sys.executable, "-c", program],
        cwd=python_wrapper,
        capture_output=True,
        text=True,
        timeout=15,
        env=env,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "COMPLETED"
