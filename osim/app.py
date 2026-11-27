"""Action layer shared by the interactive menu and the command-line interface."""
import sys
from pathlib import Path

from . import analysis, bridge, deadlock, memory, reporting as rp, scheduler, storage
from .errors import BridgeError, OSimError, ValidationError
from .logger import LOG_FILE, get_logger
from .validation import (load_json, to_int, validate_banker, validate_detection,
                         validate_disk, validate_frames, validate_processes,
                         validate_quantum, validate_refs, validate_request_vector,
                         validate_sizes)

log = get_logger("app")
DATA = Path(__file__).resolve().parent.parent / "data"
OUT = Path(__file__).resolve().parent.parent / "outputs"


# ------------------------------- scheduling -------------------------------
def do_schedule(procs, algo="all", quantum=4, show_gantt=True, echo=print):
    quantum = validate_quantum(quantum)
    results = scheduler.run_all(procs, quantum) if algo == "all" else \
        [scheduler.run_algorithm(algo, procs, quantum)]
    if show_gantt or len(results) == 1:
        for r in results:
            echo(rp.schedule_report(r) + "\n")
    hdr = ["Algorithm", "Avg WT", "Avg TAT", "Avg RT", "CPU util", "Throughput", "Ctx sw"]
    echo(rp.format_table(hdr, [r.summary_row() for r in results], "== Comparison summary =="))
    return results


def load_processes(path):
    cfg = load_json(path)
    if not isinstance(cfg, dict) or "processes" not in cfg:
        raise ValidationError(f"{path}: expected an object with a 'processes' list")
    return validate_processes(cfg["processes"]), cfg.get("quantum", 4)


# --------------------------------- memory ---------------------------------
def do_memory(refs, frames, algo="all", show_steps=True, echo=print):
    frames = validate_frames(frames)
    algos = list(memory.PAGE_ALGOS) if algo == "all" else [algo]
    results = [memory.run_page_algorithm(a, refs, frames) for a in algos]
    for r in results:
        echo(rp.page_report(r, show_steps=show_steps and len(refs) <= 40) + "\n")
    rows = [[r.algorithm, r.faults, r.hits, f"{r.fault_rate:.1f}%", f"{r.hit_ratio:.1f}%"]
            for r in results]
    echo(rp.format_table(["Algorithm", "Faults", "Hits", "Fault rate", "Hit ratio"], rows,
                         f"== Page replacement summary ({frames} frames, {len(refs)} refs) =="))
    return results


def do_belady(refs, echo=print):
    rows = []
    fifo = memory.fault_curve(refs, "fifo", 7)
    lru = memory.fault_curve(refs, "lru", 7)
    for f in range(1, 8):
        flag = "<-- ANOMALY (more frames, more faults)" if f > 1 and fifo[f - 1] > fifo[f - 2] else ""
        rows.append([f, fifo[f - 1], lru[f - 1], flag])
    echo(rp.format_table(["Frames", "FIFO faults", "LRU faults", "Note"], rows,
                         "== Belady's anomaly demonstration =="))


def do_alloc(partitions, sizes, echo=print):
    results = memory.allocate_all(partitions, sizes)
    for r in results:
        echo(rp.alloc_report(r) + "\n")
    return results


# -------------------------------- deadlock --------------------------------
def do_banker(state, requests, echo=print):
    res = deadlock.banker_safety(state)
    echo(rp.safety_report(state, res))
    for pid, vec in requests:
        r = deadlock.banker_request(state, pid, vec)
        echo(f"\nRequest {pid} {vec}: {'GRANTED' if r.granted else 'DENIED'} - {r.reason}")
        if r.safety and r.granted:
            echo("  safe sequence after grant: <" + ", ".join(r.safety.sequence) + ">")


def do_detection(scenarios, echo=print):
    for sc in scenarios:
        st, req = validate_detection(sc)
        d = deadlock.detect_deadlock(st, req)
        echo(f"Scenario: {sc.get('name', '(unnamed)')}\n  available={st.available}")
        echo("  RESULT: " + (f"DEADLOCK among {', '.join(d.deadlocked)}" if d.has_deadlock
                              else "no deadlock; completion order <" + ", ".join(d.finish_order) + ">"))


# ---------------------------------- disk ----------------------------------
def do_disk(size, head, reqs, direction, algo="all", echo=print):
    algos = list(storage.DISK_ALGOS) if algo == "all" else [algo]
    results = [storage.run_disk_algorithm(a, head, reqs, size, direction) for a in algos]
    for r in results:
        echo(rp.disk_report(r, size) + "\n")
    echo(rp.format_table(["Algorithm", "Total movement", "Avg seek"],
                         [[r.algorithm, r.total_movement, f"{r.avg_seek:.2f}"] for r in results],
                         f"== Disk scheduling summary (head={head}, size={size}, dir={direction}) =="))
    return results


# ------------------------------ system helpers ------------------------------
def do_snapshot(echo=print):
    s = bridge.system_snapshot(8)
    used = s["mem_total_kb"] - s["mem_available_kb"]
    echo(rp.format_table(["Property", "Value"], [
        ["Host / kernel", f"{s['hostname']} / {s['kernel']}"],
        ["CPU cores / load(1m)", f"{s['cpus']} / {s['load1']}"],
        ["Memory total / used (MB)", f"{s['mem_total_kb'] // 1024} / {used // 1024}"],
        ["Swap total (MB)", s["swap_total_kb"] // 1024],
        ["Root disk used / total (GB)", f"{s['disk_used_kb'] / 1048576:.1f} / {s['disk_total_kb'] / 1048576:.1f}"],
    ], "== Live system snapshot (collected by scripts/sysinfo.sh) =="))
    rows = [[p["pid"], p["name"], p["nice"], p["elapsed"], p["cpu"]] for p in s["processes"]]
    echo(rp.format_table(["PID", "Command", "Nice", "Elapsed s", "CPU s"], rows, "Top processes by CPU time"))
    return s


def do_live_schedule(quantum=4, echo=print):
    snap = bridge.system_snapshot(6)
    procs = bridge.live_processes(6, snap)
    echo("Live processes mapped to a scheduling workload (arrival/burst/priority are derived):")
    echo(rp.format_table(["PID", "Arrival", "Burst", "Priority"],
                         [[p.pid, p.arrival, p.burst, p.priority] for p in procs]))
    return do_schedule(procs, "all", quantum, show_gantt=False, echo=echo)


def do_logs(echo=print):
    echo(bridge.log_summary())


def do_analysis(echo=print):
    text, obs = analysis.run_all(echo=echo)
    echo(text)
    echo("\n== Key observations ==")
    for o in obs:
        echo(" * " + o)
    echo(f"\nCharts  -> {OUT / 'charts'}\nReports -> {OUT / 'reports'}")
    return obs


# --------------------------------- menu ---------------------------------
class Quit(Exception):
    pass


def _input(prompt):
    try:
        value = input(prompt).strip()
        if not sys.stdin.isatty():  # scripted session: echo so traces are readable
            print(value)
        return value
    except (EOFError, KeyboardInterrupt):
        print()
        raise Quit()


def ask(prompt, parse, retries=5):
    """Prompt until parse() accepts the answer (max `retries` bad attempts)."""
    for _ in range(retries):
        raw = _input(prompt)
        try:
            return parse(raw)
        except ValidationError as exc:
            log.warning("invalid console input %r: %s", raw, exc)
            print(f"  ! {exc} - please try again")
    raise ValidationError("too many invalid attempts")


def ask_choice(title, options):
    print(f"\n=== {title} ===")
    for key, label in options:
        print(f"  {key}) {label}")
    valid = {k for k, _ in options}
    def parse(raw):
        if raw not in valid:
            raise ValidationError(f"'{raw}' is not a menu option")
        return raw
    return ask("Select> ", parse)


def _one_of(raw, options, label):
    """Case-insensitive membership test; returns the canonical option."""
    canon = {o.lower(): o for o in options}
    if raw.lower() not in canon:
        raise ValidationError(f"unknown {label} '{raw}' (choose from {', '.join(options)})")
    return canon[raw.lower()]


def _int_list(raw, name, lo=0, hi=None):
    parts = raw.replace(",", " ").split()
    if not parts:
        raise ValidationError(f"{name}: enter at least one number")
    return [to_int(p, name, lo, hi) for p in parts]


def _enter_processes():
    n = ask("Number of processes (1-20): ", lambda r: to_int(r, "count", 1, 20))
    rows = []
    for i in range(1, n + 1):
        def parse(raw, i=i):
            v = raw.replace(",", " ").split()
            if len(v) not in (2, 3):
                raise ValidationError("enter: arrival burst [priority]")
            return {"pid": f"P{i}", "arrival": v[0], "burst": v[1], "priority": v[2] if len(v) == 3 else 0}
        rows.append(ask(f"P{i} -> arrival burst [priority]: ", parse))
    return validate_processes(rows)


def menu_scheduling():
    while True:
        c = ask_choice("CPU Scheduling", [
            ("1", "Compare ALL algorithms on sample data"), ("2", "Run ONE algorithm on sample data"),
            ("3", "Enter processes manually"), ("4", "Use LIVE processes from this machine (Bash)"),
            ("0", "Back")])
        if c == "0":
            return
        log.info("menu: scheduling option %s", c)
        if c == "4":
            do_live_schedule(); continue
        if c == "3":
            procs, quantum = _enter_processes(), 4
        else:
            procs, quantum = load_processes(DATA / "processes.json")
        quantum = ask(f"Time quantum for Round Robin [{quantum}]: ",
                      lambda r, q=quantum: validate_quantum(r or q))
        algo = "all"
        if c == "2":
            algo = ask(f"Algorithm ({'/'.join(scheduler.ALGORITHMS)}): ",
                       lambda r: _one_of(r, list(scheduler.ALGORITHMS), "algorithm"))
        do_schedule(procs, algo, quantum)


def menu_memory():
    cfg = load_json(DATA / "memory.json")
    while True:
        c = ask_choice("Memory Management", [
            ("1", "Page replacement - compare FIFO/LRU/OPT/Clock (sample)"),
            ("2", "Page replacement - enter my own reference string"),
            ("3", "Belady's anomaly demonstration"),
            ("4", "Partition allocation - first/best/worst/next fit"), ("0", "Back")])
        if c == "0":
            return
        log.info("menu: memory option %s", c)
        if c in ("1", "2"):
            refs = validate_refs(cfg["reference_string"]) if c == "1" else \
                ask("Reference string (numbers): ", lambda r: validate_refs(_int_list(r, "page", 0, 10000)))
            frames = ask(f"Number of frames (1-64) [{cfg['frames']}]: ",
                         lambda r: validate_frames(r or cfg["frames"]))
            do_memory(refs, frames)
        elif c == "3":
            do_belady(validate_refs(cfg["belady_reference_string"]))
        else:
            do_alloc(validate_sizes(cfg["partitions"], "partitions"),
                     validate_sizes(cfg["process_sizes"], "process_sizes"))


def menu_deadlock():
    cfg = load_json(DATA / "deadlock.json")
    state = validate_banker(cfg["banker"])
    while True:
        c = ask_choice("Deadlock Handling", [
            ("1", "Banker's safety check + sample requests"),
            ("2", "Make my own resource request"), ("3", "Deadlock detection scenarios"),
            ("0", "Back")])
        if c == "0":
            return
        log.info("menu: deadlock option %s", c)
        if c == "1":
            do_banker(state, [(r["pid"], r["request"]) for r in cfg["banker"]["requests"]])
        elif c == "2":
            print("Processes:", ", ".join(state.pids), "| available:", state.available)
            pid = ask("Process id: ", lambda r: _one_of(r, state.pids, "process"))
            vec = ask(f"Request vector ({len(state.available)} numbers): ",
                      lambda r: validate_request_vector(_int_list(r, "request"), len(state.available)))
            do_banker(state, [(pid, vec)])
        else:
            do_detection(cfg["detection_scenarios"])


def menu_storage():
    size, head, reqs, d = validate_disk(load_json(DATA / "disk.json"))
    while True:
        c = ask_choice("Storage / Disk Scheduling", [
            ("1", "Compare ALL algorithms on sample queue"),
            ("2", "Enter my own queue"), ("0", "Back")])
        if c == "0":
            return
        log.info("menu: storage option %s", c)
        if c == "2":
            s = ask("Disk size in cylinders (2-1000000): ", lambda r: to_int(r, "disk size", 2, 10 ** 6))
            h = ask(f"Head position (0-{s - 1}): ", lambda r: to_int(r, "head", 0, s - 1))
            q = ask("Requests (numbers): ", lambda r: _int_list(r, "request", 0, s - 1))
            dr = ask("Direction (up/down): ", lambda r: _one_of(r, ["up", "down"], "direction"))
            do_disk(s, h, q, dr)
        else:
            do_disk(size, head, reqs, d)


def safe_run(fn, *a, **kw):
    """Run an action; report expected errors cleanly and log unexpected ones."""
    try:
        return fn(*a, **kw)
    except Quit:
        raise
    except OSimError as exc:
        log.warning("%s: %s", type(exc).__name__, exc)
        print(f"\nError: {exc}")
    except Exception:
        log.exception("unexpected failure in %s", getattr(fn, "__name__", fn))
        print(f"\nUnexpected error - details written to {LOG_FILE}")


def main_menu():
    log.info("interactive session started")
    print("\n" + "=" * 60 + "\n  OSim - Operating System Resource Management Simulator\n" + "=" * 60)
    try:
        while True:
            c = safe_run(ask_choice, "MAIN MENU", [
                ("1", "CPU scheduling"), ("2", "Memory management"),
                ("3", "Deadlock handling"), ("4", "Storage / disk scheduling"),
                ("5", "Run FULL analysis (tables + charts + report)"),
                ("6", "Live system snapshot (Bash)"), ("7", "Activity-log summary (Bash)"),
                ("0", "Exit")])
            if c in (None, "0"):
                break
            actions = {"1": menu_scheduling, "2": menu_memory, "3": menu_deadlock,
                       "4": menu_storage, "5": do_analysis, "6": do_snapshot, "7": do_logs}
            safe_run(actions[c])
    except Quit:
        pass
    log.info("interactive session ended")
    print("Goodbye!")
