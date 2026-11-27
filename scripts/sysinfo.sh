#!/usr/bin/env bash
# sysinfo.sh - print a JSON snapshot of the REAL host (memory, CPU, disk, processes).
# Usage: sysinfo.sh [N_PROCESSES]   (default 8). Consumed by osim/bridge.py.
N="${1:-8}"
case "$N" in ''|*[!0-9]*) echo '{"error":"N must be a positive integer"}'; exit 2;; esac

meminfo() { awk -v k="$1:" '$1==k {print $2; exit}' /proc/meminfo 2>/dev/null; }
mt=$(meminfo MemTotal); mf=$(meminfo MemFree); ma=$(meminfo MemAvailable)
st=$(meminfo SwapTotal); sf=$(meminfo SwapFree)
cpus=$(nproc 2>/dev/null || echo 1)
load=$(awk '{print $1}' /proc/loadavg 2>/dev/null || echo 0)
host=$(hostname 2>/dev/null | tr -cd 'A-Za-z0-9_.-')
kern=$(uname -sr 2>/dev/null | tr -cd 'A-Za-z0-9_. -')
read -r dtotal dused <<<"$(df -Pk / 2>/dev/null | awk 'NR==2 {print $2, $3}')"

printf '{"hostname":"%s","kernel":"%s","cpus":%s,"load1":%s,' "${host:-unknown}" "${kern:-unknown}" "${cpus:-1}" "${load:-0}"
printf '"mem_total_kb":%s,"mem_free_kb":%s,"mem_available_kb":%s,' "${mt:-0}" "${mf:-0}" "${ma:-0}"
printf '"swap_total_kb":%s,"swap_free_kb":%s,"disk_total_kb":%s,"disk_used_kb":%s,"processes":[' \
       "${st:-0}" "${sf:-0}" "${dtotal:-0}" "${dused:-0}"
# pid, nice, elapsed seconds, cpu seconds, command  (sorted by cpu time, top N)
ps -eo pid=,ni=,etimes=,times=,comm= --sort=-times 2>/dev/null | head -n "$N" | \
awk 'BEGIN{first=1}
     { gsub(/[^A-Za-z0-9_.\/:-]/,"",$5); ni=($2=="-"?0:$2);
       if(!first) printf ","; first=0;
       printf "{\"pid\":%s,\"nice\":%s,\"elapsed\":%s,\"cpu\":%s,\"name\":\"%s\"}", $1, ni, $3, $4, $5 }'
printf ']}\n'
