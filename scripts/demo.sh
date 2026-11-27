#!/usr/bin/env bash
# demo.sh - regenerate all output traces (called by `./run.sh demo`).
cd "$(dirname "$0")/.." || exit 1
PY="${PYTHON:-python3}"
T=outputs/traces
mkdir -p "$T"; rm -f "$T"/*.txt
: > outputs/logs/osim.log          # start the demo with a fresh activity log
run() { local f="$1"; shift; echo "\$ $*" > "$T/$f"; "$@" >> "$T/$f" 2>&1; echo "[exit code: $?]" >> "$T/$f"; echo "  wrote $T/$f"; }

run 01_cpu_scheduling.txt        $PY main.py schedule --algo all
run 02_memory_page_replacement.txt $PY main.py memory --mode pages --frames 3
run 03_memory_belady.txt         $PY main.py memory --mode belady
run 04_memory_allocation.txt     $PY main.py memory --mode alloc
run 05_deadlock_banker.txt       $PY main.py deadlock --mode banker
run 06_deadlock_detection.txt    $PY main.py deadlock --mode detect
run 07_disk_scheduling.txt       $PY main.py disk --algo all
run 08_full_analysis.txt         $PY main.py analyze

# invalid / boundary inputs -> clean errors, exit code 2, nothing crashes
{
  for f in bad_processes:schedule bad_disk:disk corrupt:schedule bad_banker:deadlock missing_file:disk; do
    file="data/invalid/${f%%:*}.json"; cmd="${f##*:}"
    echo "\$ $PY main.py $cmd --input $file"
    $PY main.py "$cmd" --input "$file" 2>&1; echo "[exit code: $?]"; echo
  done
  echo "\$ $PY main.py schedule --quantum 0";  $PY main.py schedule --quantum 0 2>&1; echo "[exit code: $?]"; echo
  echo "\$ $PY main.py schedule --algo bogus"; $PY main.py schedule --algo bogus 2>&1; echo "[exit code: $?]"; echo
  echo "\$ $PY main.py memory --frames 100";   $PY main.py memory --frames 100 2>&1 | tail -2; echo "[exit code: ${PIPESTATUS[0]}]"
} > "$T/09_validation_errors.txt"; echo "  wrote $T/09_validation_errors.txt"

# scripted interactive session (includes deliberately invalid entries)
{
  echo "\$ printf '<scripted answers>' | python3 main.py menu"
  printf '1\n2\n0\n3\nxyz\nsrtf\n0\n2\n3\n0\n3\n2\nP9\nP1\n1 0\n1 0 2\n0\n4\n1\n0\n7\n0\n' | $PY main.py menu 2>&1
  echo "[exit code: $?]"
} > "$T/10_menu_session.txt"; echo "  wrote $T/10_menu_session.txt"

run 11_system_snapshot.txt       $PY main.py snapshot
run 12_live_process_schedule.txt $PY main.py live
run 13_log_summary.txt           $PY main.py logs
echo "Now running tests ..."; bash run.sh test >/dev/null 2>&1; echo "  wrote $T/14_tests.txt"
echo "Demo complete."
