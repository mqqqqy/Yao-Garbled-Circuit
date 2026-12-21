#!/usr/bin/env bash
# Run on a Linux ECS instance after login. No resource provisioning, sudo, or data upload.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
command -v git >/dev/null || { echo "Please install git first."; exit 1; }
if command -v python3.12 >/dev/null; then PY=python3.12; else PY=python3; fi
command -v "$PY" >/dev/null || { echo "Python 3 is required."; exit 1; }
"$PY" -c 'import sys; assert sys.version_info >= (3, 9), "Python 3.9+ required; 3.12 recommended"'
if ! git diff --quiet || ! git diff --cached --quiet; then
  echo "Tracked files have uncommitted changes; use a clean checkout for reproducibility."
  exit 1
fi
stamp="$(date -u +%Y%m%dT%H%M%S%NZ)"
out="results/huawei_ecs/$stamp"
mkdir -p "$out"
git rev-parse HEAD > "$out/commit.txt"
{
  date -u
  uname -srm
  "$PY" --version
  printf 'Logical CPU count: '; getconf _NPROCESSORS_ONLN
  grep '^MemTotal:' /proc/meminfo || true
  for f in sys_vendor product_name; do
    if [ -r "/sys/class/dmi/id/$f" ]; then
      printf '%s: ' "$f"; cat "/sys/class/dmi/id/$f"
    fi
  done
} | tee "$out/host.txt"
# Isolated venv; don't modify the system Python.
"$PY" -m venv .venv-deploy
.venv-deploy/bin/python -m pip install -r requirements.txt 2>&1 | tee "$out/install.log"
.venv-deploy/bin/python -m unittest -v 2>&1 | tee "$out/test.log"
.venv-deploy/bin/python yao_gc.py --alice 25 --bob 30 --bits 8 | tee "$out/demo.json"
.venv-deploy/bin/python benchmark.py --bits 8 16 32 64 --repeats 10 --out "$out" | tee "$out/benchmark.log"
cat "$out/summary.csv"
printf '\nEvidence directory: %s\n' "$out"
printf 'Verify the instance in the Huawei console; this script alone does not prove the hosting provider.\n'
