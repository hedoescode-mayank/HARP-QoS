"""Tests for scenario configs, matrix runner dry-run, and shell script syntax (T-E)."""
from __future__ import annotations

import subprocess
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]


def test_scenarios_yaml_covers_must_matrix():
    cfg = yaml.safe_load((REPO / "configs" / "scenarios.yaml").read_text(encoding="utf-8"))
    for arm in ("A0", "A1", "A1s", "A2", "A2s", "A3"):
        assert arm in cfg["arms"]
    for sc in ("S1-DL", "S1-UL", "S1x", "S2", "S3", "S4", "S5"):
        assert sc in cfg["scenarios"]


def test_all_shell_scripts_pass_bash_syntax():
    scripts = sorted((REPO / "scripts").glob("*.sh"))
    assert scripts
    for s in scripts:
        proc = subprocess.run(["bash", "-n", str(s)], capture_output=True, text=True, check=False)
        assert proc.returncode == 0, f"bash -n failed on {s}: {proc.stderr}"


def test_run_matrix_dry_run_deterministic_and_prereg_guard():
    cmd = ["bash", str(REPO / "scripts" / "run_matrix.sh"), "--mode", "smoke", "--tier", "must", "--dry-run"]
    r1 = subprocess.run(cmd, capture_output=True, text=True, check=False)
    r2 = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert r1.returncode == 0, r1.stderr
    assert r1.stdout == r2.stdout
    assert "S1x" in r1.stdout and "A2s" in r1.stdout and "A3" in r1.stdout

    # Test seeds MUST fail without the required pre-registration tag
    r_test = subprocess.run(
        [
            "bash",
            str(REPO / "scripts" / "run_matrix.sh"),
            "--mode",
            "test",
            "--tier",
            "must",
            "--prereg-tag",
            "missing-prereg-tag",
            "--dry-run",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r_test.returncode != 0
    assert "missing-prereg-tag" in (r_test.stdout + r_test.stderr)
