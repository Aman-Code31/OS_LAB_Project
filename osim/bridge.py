"""Python <-> Bash integration. Runs scripts from ./scripts via subprocess with a
timeout and turns every failure into BridgeError (callers can fall back)."""
import json
import subprocess
from pathlib import Path

from .errors import BridgeError
from .logger import get_logger
from .models import Process

log = get_logger("bridge")
SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def run_script(name, *args, timeout=15):
    script = SCRIPTS / name
    if not script.is_file():
        raise BridgeError(f"helper script missing: {name}")
    try:
        cp = subprocess.run(["bash", str(script), *map(str, args)], capture_output=True,
                            text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise BridgeError(f"{name} timed out after {timeout}s") from None
    except OSError as exc:
        raise BridgeError(f"cannot execute bash: {exc}") from None
    log.info("bash %s %s -> rc=%d", name, " ".join(map(str, args)), cp.returncode)
    if cp.returncode != 0 and name != "log_summary.sh":
        raise BridgeError(f"{name} failed (rc={cp.returncode}): {cp.stderr.strip() or cp.stdout.strip()}")
    return cp.stdout


def system_snapshot(n_procs=8):
    out = run_script("sysinfo.sh", n_procs)
    try:
        data = json.loads(out)
    except json.JSONDecodeError:
        raise BridgeError("sysinfo.sh returned malformed JSON") from None
    if "error" in data:
        raise BridgeError(data["error"])
    return data


def live_processes(n=6, snapshot=None):
    """Turn the host's busiest processes into a scheduling workload.

    Mapping (synthetic but deterministic):
      arrival  = start order scaled onto 0..10      (older process arrives first)
      burst    = CPU seconds, clamped to 1..30
      priority = nice value shifted to 0..39        (lower = more important)
    """
    snap = snapshot or system_snapshot(n)
    rows = snap.get("processes", [])[:n]
    if not rows:
        raise BridgeError("no live processes were reported by the host")
    max_et = max(r["elapsed"] for r in rows) or 1
    procs = []
    for i, r in enumerate(rows, 1):
        procs.append(Process(f"{r['name'][:8] or 'proc'}#{r['pid']}",
                             round((max_et - r["elapsed"]) / max_et * 10),
                             max(1, min(30, int(r["cpu"]))),
                             max(0, min(39, int(r["nice"]) + 20))))
    return procs


def log_summary():
    return run_script("log_summary.sh")
