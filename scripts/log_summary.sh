#!/usr/bin/env bash
# log_summary.sh - summarise the OSim activity log with awk/grep.
# Usage: log_summary.sh [logfile]
LOG="${1:-$(cd "$(dirname "$0")/.." && pwd)/outputs/logs/osim.log}"
if [ ! -s "$LOG" ]; then echo "No log entries found at: $LOG"; exit 1; fi
echo "=== OSim activity log summary: $LOG ==="
echo "Total entries : $(wc -l < "$LOG")"
echo; echo "--- entries by level ---"
awk -F' \\| ' '{gsub(/ /,"",$2); c[$2]++} END{for(k in c) printf "  %-8s %d\n", k, c[k]}' "$LOG" | sort
echo; echo "--- entries by module ---"
awk -F' \\| ' '{gsub(/ /,"",$3); c[$3]++} END{for(k in c) printf "  %-18s %d\n", k, c[k]}' "$LOG" | sort
echo; echo "--- last 5 warnings/errors ---"
grep -E '\| (WARNING|ERROR)' "$LOG" | tail -n 5 | sed 's/^/  /' || true
[ "${PIPESTATUS[0]}" -eq 0 ] || echo "  (none)"
