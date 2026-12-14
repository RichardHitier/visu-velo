"""deploy/update.sh, run for real with a fake Python that records its
environment instead of calling intervals.icu."""

import os
import subprocess
from pathlib import Path

from velo_tools.journal import current_season_file

UPDATE_SH = Path(__file__).parent.parent / "deploy" / "update.sh"

# Stands for $PYTHON: prints the key it got and, as download_intervals.py
# would, writes the --output file (4th argument) that update.sh moves in
FAKE_PYTHON = """#!/usr/bin/env bash
echo "$1 key=${INTERVALS_API_KEY:-none}"
if [[ $1 == download_intervals.py ]]; then touch "$4"; fi
"""


def run_update(tmp_path, env_file_text=None, **env):
    """Run update.sh on an empty current season ODS in tmp_path; return
    its result. env_file_text is written as the keys file, if given."""
    python = tmp_path / "python"
    python.write_text(FAKE_PYTHON)
    python.chmod(0o755)
    current_season_file(tmp_path).touch()
    env_file = tmp_path / "intervals.env"
    if env_file_text is not None:
        env_file.write_text(env_file_text)
    clean = {
        k: v for k, v in os.environ.items() if not k.startswith("INTERVALS_")
    }
    return subprocess.run(
        [str(UPDATE_SH)],
        env={
            **clean,
            "PYTHON": str(python),
            "VISU_VELO_ODS_DIR": str(tmp_path),
            "VISU_VELO_ENV_FILE": str(env_file),
            **env,
        },
        capture_output=True,
        text=True,
        timeout=30,
    )


def test_update_loads_the_keys_file(tmp_path):
    result = run_update(
        tmp_path, "INTERVALS_API_KEY=from-file\nINTERVALS_ATHLETE_ID=i1\n"
    )
    assert result.returncode == 0, result.stderr
    assert "download_intervals_tracks.py key=from-file" in result.stdout
    assert "download_intervals.py key=from-file" in result.stdout
    assert "draw_season_charts.py key=from-file" in result.stdout


def test_update_keeps_the_environment_keys_without_a_keys_file(tmp_path):
    result = run_update(tmp_path, INTERVALS_API_KEY="from-shell")
    assert result.returncode == 0, result.stderr
    assert "download_intervals.py key=from-shell" in result.stdout


def test_update_from_the_button_does_not_wait_for_another_update(tmp_path):
    lock = tmp_path / ".update.lock"
    holder = subprocess.Popen(["flock", str(lock), "sleep", "10"])
    try:
        for _ in range(50):  # until the holder has the lock
            if subprocess.run(["flock", "-n", str(lock), "true"]).returncode:
                break
        result = run_update(tmp_path, VISU_VELO_UPDATE_NOWAIT="1")
    finally:
        holder.kill()
    assert result.returncode == 75
    assert "Another update is running." in result.stderr
    assert "download_intervals.py" not in result.stdout
