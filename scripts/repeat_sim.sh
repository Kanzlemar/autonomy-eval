#!/usr/bin/env bash
# Flies the sim mission N times, each against a fresh PX4 SITL built once, and keeps each ULog as
# artifacts/run_<i>.ulg. The runs differ only by whatever PX4 SITL itself varies between starts; no seed is set.
# Usage (from the repo root, after ./px4 is cloned and built): bash scripts/repeat_sim.sh N
set -euo pipefail

N="${1:?usage: repeat_sim.sh N}"
mkdir -p artifacts

for i in $(seq 1 "$N"); do
  echo "== run $i of $N"

  # Each run starts from PX4's defaults, not the parameters the last run left behind.
  # Unverified path: the stored parameter file is assumed to sit under build/**/rootfs/eeprom.
  find px4/build -path '*rootfs/eeprom/*' -type f -delete 2>/dev/null || true

  touch "marker_$i"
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

  # Keep going to the stop-and-copy step even if the flight fails, so its log is still saved.
  rc=0
  python3 scripts/px4_fly_mission.py || rc=$?

  # Stop SITL so PX4 closes its log file before it is copied: ask px4 nicely, wait, then stop make.
  stop_fail=0
  pkill -INT -x px4 || true
  for _ in $(seq 1 12); do pgrep -x px4 > /dev/null || break; sleep 5; done
  if pgrep -x px4 > /dev/null; then
    echo "px4 ignored SIGINT in run $i; forcing it down (its log may be cut off)"
    stop_fail=1
    pkill -KILL -x px4 || true
    sleep 5
  fi
  kill "$(cat sitl.pid)" 2>/dev/null || true
  pkill -f jmavsim || true
  for _ in $(seq 1 12); do pgrep -f jmavsim > /dev/null || break; sleep 5; done
  if pgrep -f jmavsim > /dev/null; then
    echo "jmavsim survived run $i; forcing it down"
    pkill -KILL -f jmavsim || true
    sleep 2
  fi

  # Only a log written after this run's marker counts; an older log is never copied in its place.
  f=$(find px4/build -name '*.ulg' -type f -newer "marker_$i" -printf '%T@ %p\n' | sort -n | tail -1 | cut -d' ' -f2-)
  if [ -z "$f" ]; then echo "no new .ulg under px4/build for run $i"; exit 1; fi
  cp "$f" "artifacts/run_$i.ulg"
  echo "run $i: kept $f"

  if [ "$rc" -ne 0 ]; then echo "flight $i failed (exit $rc); its log is kept"; exit "$rc"; fi
  if [ "$stop_fail" -eq 1 ]; then echo "px4 survived run $i; its log may be cut off"; exit 1; fi
done

ls -la artifacts
