#!/usr/bin/env bash
# Flies the sim mission N times, each against a fresh PX4 SITL built once, and keeps each ULog as
# artifacts/run_<i>.ulg. The runs differ only by whatever PX4 SITL itself varies between starts; no seed is set.
# Usage (from the repo root, after ./px4 is cloned and built): bash scripts/repeat_sim.sh N
set -euo pipefail

N="${1:?usage: repeat_sim.sh N}"
mkdir -p artifacts

for i in $(seq 1 "$N"); do
  echo "== run $i of $N"
  (
    cd px4
    HEADLESS=1 nohup make px4_sitl jmavsim > "../sitl_run$i.log" 2>&1 &
    echo $! > ../sitl.pid
  )

  for _ in $(seq 1 120); do
    if grep -q "Ready for takeoff" "sitl_run$i.log" 2>/dev/null; then break; fi
    if ! kill -0 "$(cat sitl.pid)" 2>/dev/null; then
      echo "make exited before SITL was ready in run $i"; tail -60 "sitl_run$i.log"; exit 1
    fi
    sleep 5
  done
  if ! grep -q "Ready for takeoff" "sitl_run$i.log"; then
    echo "SITL did not report ready in run $i"; tail -60 "sitl_run$i.log"; exit 1
  fi

  python3 scripts/px4_fly_mission.py

  # Stop SITL so PX4 closes its log file before it is copied.
  pkill -INT -x px4 || true
  sleep 10
  kill "$(cat sitl.pid)" 2>/dev/null || true
  pkill -f jmavsim || true
  sleep 5

  f=$(find px4/build -name '*.ulg' -type f -printf '%T@ %p\n' | sort -n | tail -1 | cut -d' ' -f2-)
  if [ -z "$f" ]; then echo "no .ulg under px4/build after run $i"; exit 1; fi
  cp "$f" "artifacts/run_$i.ulg"
  echo "run $i: kept $f"
done

ls -la artifacts
