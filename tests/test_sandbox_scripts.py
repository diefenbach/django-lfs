"""Tests of bin/setup and bin/run: which environment they run the sandbox in.

Both scripts run in a copy of the repository's layout without git (so bin/setup does not register the merge driver),
with a stand-in for uv on the PATH that records its arguments: uv is the boundary to the outside here.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def checkout(tmp_path: Path) -> Path:
    """Return a directory with bin/setup and bin/run and a uv on the PATH that logs its calls to uv.log."""
    (tmp_path / "bin").mkdir()
    for script in ("setup", "run"):
        shutil.copy2(ROOT / "bin" / script, tmp_path / "bin" / script)
    stub = tmp_path / "stub"
    stub.mkdir()
    (stub / "uv").write_text(f'#!/bin/sh\necho "$*" >> {tmp_path / "uv.log"}\n')
    (stub / "uv").chmod(0o755)
    return tmp_path


def run(checkout: Path, script: str, **env: str) -> list[str]:
    """Run ``bin/<script>`` with ``env`` and return the uv calls it made."""
    environ = {k: v for k, v in os.environ.items() if k not in ("VIRTUAL_ENV", "SANDBOX_APPS")}
    environ["PATH"] = f"{checkout / 'stub'}{os.pathsep}{environ['PATH']}"
    subprocess.run([checkout / "bin" / script], env=environ | env, check=True, capture_output=True)  # noqa: S603
    return (checkout / "uv.log").read_text().splitlines()


@pytest.mark.parametrize("script", ["setup", "run"])
def test_uses_the_projects_environment_although_another_one_is_active(checkout: Path, script: str) -> None:
    """With another project's venv activated in the shell, the sandbox must still run with this checkout's code."""
    calls = run(checkout, script, VIRTUAL_ENV="/elsewhere/.venv")

    runs = [call for call in calls if call.startswith("run ")]
    assert runs
    assert all("--active" not in call.split() for call in runs), runs


@pytest.mark.parametrize("script", ["setup", "run"])
def test_with_add_ons_uses_the_environment_of_the_outer_uv_run(checkout: Path, script: str) -> None:
    """``SANDBOX_APPS=... uv run --with-editable ../addon bin/run``: the add-on is only in the outer run's environment."""
    calls = run(checkout, script, VIRTUAL_ENV="/uv/builds/.tmp", SANDBOX_APPS="lfs_carousel")

    runs = [call for call in calls if call.startswith("run ")]
    assert runs
    assert all("--active" in call.split() for call in runs), runs
