"""Temporary integration branch only. Reuse the CI job's cached PostGIS image."""
import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.skipif(
    os.getenv("GITHUB_ACTIONS") != "true" or os.getenv("GITHUB_JOB") != "tests",
    reason="Run scripts/rehearse_21f.py directly for local Docker verification",
)
def test_combined_postgis_rehearsal():
    root = Path(__file__).resolve().parents[1]
    # Use a new process to keep the suite's SQLite dependency overrides isolated.
    subprocess.run([sys.executable, "scripts/rehearse_21f.py"], cwd=root,
                   check=True, timeout=240)
