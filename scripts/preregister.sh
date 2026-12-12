#!/usr/bin/env bash
# Records SHA-256 of the pre-registered analysis plan and seeds (docs/09_EXPERIMENTS.md, P7-2).
# Usage: scripts/preregister.sh [--tag]
set -euo pipefail
cd "$(dirname "$0")/.."

sha256sum configs/analysis_plan.yaml configs/seeds.yaml configs/scenarios.yaml 2>/dev/null || \
  sha256sum configs/analysis_plan.yaml configs/seeds.yaml

if [ "${1:-}" = "--tag" ]; then
  if git rev-parse prereg-v1 >/dev/null 2>&1; then
    echo "Tag prereg-v1 already exists at $(git rev-parse prereg-v1)"
  else
    git -c user.name="HARP-QoS Agent" -c user.email="harp-qos@local" tag -a prereg-v1 -m "Pre-registered analysis plan before test seeds (101..110)"
    echo "Created tag prereg-v1 at $(git rev-parse prereg-v1)"
  fi
fi
