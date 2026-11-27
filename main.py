#!/usr/bin/env python3
"""OSim entry point.  No arguments -> interactive menu.  See README.md."""
import argparse
import sys
from pathlib import Path

from osim import app
from osim.errors import OSimError
from osim.logger import get_logger
from osim.validation import (load_json, validate_banker, validate_disk, validate_refs,
                             validate_request_vector, validate_sizes)

log = get_logger("main")
D = app.DATA


def build_parser():
    p = argparse.ArgumentParser(prog="main.py", description="OSim - OS resource-management simulator")
    sub = p.add_subparsers(dest="cmd")
    s = sub.add_parser("schedule", help="CPU scheduling")
    s.add_argument("--input", default=D / "processes.json")
    s.add_argument("--algo", default="all", help="fcfs|sjf|srtf|priority|priority-p|rr|all")
    s.add_argument("--quantum", type=int, default=None)
    m = sub.add_parser("memory", help="page replacement / partition allocation / Belady")
    m.add_argument("--input", default=D / "memory.json")
    m.add_argument("--mode", choices=["pages", "alloc", "belady"], default="pages")
    m.add_argument("--algo", default="all", help="fifo|lru|opt|clock|all")
    m.add_argument("--frames", type=int, default=None)
    d = sub.add_parser("deadlock", help="Banker's algorithm and detection")
    d.add_argument("--input", default=D / "deadlock.json")
    d.add_argument("--mode", choices=["banker", "detect"], default="banker")
    d.add_argument("--request", nargs="+", metavar="PID/N", help="e.g. --request P1 1 0 2")
    k = sub.add_parser("disk", help="disk scheduling")
    k.add_argument("--input", default=D / "disk.json")
    k.add_argument("--algo", default="all", help="fcfs|sstf|scan|cscan|look|clook|all")
    sub.add_parser("analyze", help="full comparison + charts + report")
    sub.add_parser("snapshot", help="live system snapshot via Bash")
    sub.add_parser("live", help="schedule the host's real processes (Bash bridge)")
    sub.add_parser("logs", help="activity-log summary via Bash")
    sub.add_parser("menu", help="interactive menu (default)")
    return p


def dispatch(a):
    if a.cmd in (None, "menu"):
        return app.main_menu()
    if a.cmd == "schedule":
        procs, q = app.load_processes(a.input)
        return app.do_schedule(procs, a.algo, a.quantum if a.quantum is not None else q)
    if a.cmd == "memory":
        cfg = load_json(a.input)
        if a.mode == "pages":
            return app.do_memory(validate_refs(cfg.get("reference_string")), a.frames if a.frames is not None else cfg.get("frames", 3), a.algo)
        if a.mode == "belady":
            return app.do_belady(validate_refs(cfg.get("belady_reference_string")))
        return app.do_alloc(validate_sizes(cfg.get("partitions"), "partitions"),
                            validate_sizes(cfg.get("process_sizes"), "process_sizes"))
    if a.cmd == "deadlock":
        cfg = load_json(a.input)
        if a.mode == "detect":
            return app.do_detection(cfg.get("detection_scenarios", []))
        state = validate_banker(cfg.get("banker"))
        reqs = [(r["pid"], validate_request_vector(r["request"], len(state.available)))
                for r in cfg["banker"].get("requests", [])]
        if a.request:
            vec = validate_request_vector(a.request[1:], len(state.available))
            reqs = [(a.request[0], vec)]
        return app.do_banker(state, reqs)
    if a.cmd == "disk":
        size, head, reqs, direction = validate_disk(load_json(a.input))
        return app.do_disk(size, head, reqs, direction, a.algo)
    if a.cmd == "analyze":
        return app.do_analysis()
    if a.cmd == "snapshot":
        return app.do_snapshot()
    if a.cmd == "live":
        return app.do_live_schedule()
    if a.cmd == "logs":
        return app.do_logs()


def main(argv=None):
    args = build_parser().parse_args(argv)
    log.info("command: %s", " ".join(sys.argv[1:]) or "menu")
    try:
        dispatch(args)
        return 0
    except OSimError as exc:
        log.warning("%s: %s", type(exc).__name__, exc)
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return 130
    except Exception:
        log.exception("unexpected failure")
        print("Unexpected internal error - see outputs/logs/osim.log", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
