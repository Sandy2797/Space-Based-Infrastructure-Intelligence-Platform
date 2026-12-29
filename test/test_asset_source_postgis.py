"""Use a disposable Docker cluster on the hosted Linux backend test job."""
import os
import subprocess
import sys

import pytest


@pytest.mark.skipif(
    os.getenv("GITHUB_ACTIONS") != "true" or os.getenv("GITHUB_JOB") != "tests"
    or os.getenv("RUNNER_ENVIRONMENT") != "github-hosted" or sys.platform != "linux",
    reason="Run python scripts/verify_asset_source_postgis.py locally with Docker",
)
@pytest.mark.parametrize("module", [
    "verify_asset_source_postgis", "verify_asset_postgis", "verify_permit_postgis",
])
def test_isolated_postgis_workflow(module):
    # Only inspect this new, never-started template to locate the PostGIS image.
    template = subprocess.check_output(
        ["docker", "create", "postgis/postgis:16-3.4"], text=True, timeout=180
    ).strip()
    try:
        subprocess.run([
            sys.executable, "-c",
            "import sys; sys.path.insert(0, 'scripts'); "
            "import verify_permit_postgis as sandbox; "
            "sandbox.SOURCE = sys.argv[1]; "
            "import importlib; importlib.import_module(sys.argv[2]).main()", template, module
        ], check=True, timeout=240)
    finally:
        subprocess.run(["docker", "rm", "--volumes", template], check=True, timeout=60)
