#!/usr/bin/env bash
# run.sh - single entry point for the OSim project (Bash front-end).
#   ./run.sh [menu|all|demo|test|snapshot|logs|screenshots|setup|clean|help]
set -u
cd "$(dirname "$0")" || exit 1
PY="${PYTHON:-python3}"

check_env() {
  command -v "$PY" >/dev/null 2>&1 || { echo "ERROR: python3 not found. Install Python 3.8+."; exit 127; }
  "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3,8) else 1)' \
    || { echo "ERROR: Python 3.8 or newer is required."; exit 1; }
  "$PY" -c 'import matplotlib' 2>/dev/null \
    || echo "WARNING: matplotlib missing - charts will be skipped (run ./run.sh setup)."
  mkdir -p outputs/{traces,charts,logs,reports} screenshots
}

usage() {
cat <<USAGE
OSim - OS Resource Management Simulator
  ./run.sh            interactive menu (default)
  ./run.sh all        full analysis: tables + charts + auto report
  ./run.sh demo       regenerate every output trace in outputs/traces/
  ./run.sh test       run the unit-test suite (saves outputs/traces/14_tests.txt)
  ./run.sh snapshot   live system snapshot via scripts/sysinfo.sh
  ./run.sh logs       activity-log summary via scripts/log_summary.sh
  ./run.sh screenshots  render screenshots/*.png from the traces
  ./run.sh setup      install Python dependencies (pip)
  ./run.sh clean      delete generated outputs and caches
USAGE
}

cmd="${1:-menu}"
case "$cmd" in
  menu)        check_env; exec "$PY" main.py menu ;;
  all)         check_env; "$PY" main.py analyze ;;
  demo)        check_env; bash scripts/demo.sh ;;
  test)        check_env; mkdir -p outputs/traces
               OSIM_LOG_DIR="$(mktemp -d)" "$PY" -m unittest discover -s tests -t . -v 2>&1 | tee outputs/traces/14_tests.txt
               exit "${PIPESTATUS[0]}" ;;
  snapshot)    check_env; "$PY" main.py snapshot ;;
  logs)        check_env; "$PY" main.py logs ;;
  screenshots) check_env; "$PY" tools/make_screenshots.py ;;
  setup)       "$PY" -m pip install -r requirements.txt || "$PY" -m pip install --break-system-packages -r requirements.txt ;;
  clean)       rm -rf outputs/charts/* outputs/reports/* outputs/traces/* outputs/logs/*.log screenshots/*.png
               find . -name __pycache__ -type d -prune -exec rm -rf {} + ; echo "cleaned." ;;
  help|-h|--help) usage ;;
  *)           echo "Unknown command: $cmd"; usage; exit 2 ;;
esac
